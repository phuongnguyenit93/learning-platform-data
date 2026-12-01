# Xây dựng biểu mẫu theo khả năng cần yêu cầu thay vì chi tiết hạ tầng

## 1. Đặt vấn đề: developer cần một kết quả, không cần biết toàn bộ control plane

Trong một **Internal Developer Platform (IDP)**, biểu mẫu tự phục vụ thường là nơi developer bắt đầu hành trình tạo dịch vụ, cấp tài nguyên hoặc triển khai ứng dụng. Một biểu mẫu kém có thể yêu cầu họ chọn ngay cloud account, VPC, subnet, instance type, storage class, ingress controller, chart version hoặc hàng chục tham số Terraform. Người dùng có thể hoàn thành các trường đó nhưng vẫn không biết lựa chọn có phù hợp với nhu cầu hay chính sách công ty không.

Hãy bắt đầu từ lời yêu cầu gần với công việc hơn:

> "Tôi cần một cơ sở dữ liệu quan hệ để lưu đơn hàng cho `orders-api` trên staging, dung lượng vừa phải, có sao lưu và chỉ ứng dụng của đội tôi được truy cập."

Câu nói này mô tả **khả năng (capability)** người dùng cần: một dịch vụ cơ sở dữ liệu dùng được, được bảo vệ và vận hành theo tiêu chuẩn. Phần lớn chi tiết về hạ tầng để hiện thực khả năng đó nên được **nền tảng quyết định thông qua template, policy và profile đã được phê chuẩn**.

Đây là tinh thần của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**: xem IDP như một **sản phẩm nội bộ**, giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai theo lộ trình chuẩn (*golden path*), dựa trên service catalog, template, self-service API, guardrail và phép đo trải nghiệm nhà phát triển.

**Nguyên tắc chính:** hỏi developer về **mục đích sử dụng và những ràng buộc kinh doanh/kỹ thuật họ có thể quyết định**, sau đó biến ý định ấy thành cấu hình hạ tầng hợp lệ, có thể kiểm tra và quan sát.

Sau bài học, bạn có thể:

1. Phân biệt biểu mẫu theo **ý định/khả năng** với biểu mẫu lộ tham số nhà cung cấp.
2. Chuyển yêu cầu mơ hồ thành tập câu hỏi ngắn, có giá trị quyết định.
3. Thiết kế catalog năng lực, schema yêu cầu, giá trị mặc định và mức tùy biến phù hợp.
4. Dùng preview, policy, approval và trạng thái bất đồng bộ để tạo self-service an toàn.
5. Đo hiệu quả biểu mẫu bằng **khả năng hoàn thành công việc**, không chỉ số lần gửi form.

## 2. Nhận diện biểu mẫu đang "lộ hạ tầng"

### Cách tiếp cận dễ gặp nhưng gây khó sử dụng

Giả sử đội platform cung cấp chức năng "Create Database" bằng cách đưa nguyên các trường từ cloud provider hoặc Terraform module lên portal:

| Trường trên biểu mẫu hạ tầng | Developer cần biết gì để điền? | Vấn đề |
| --- | --- | --- |
| Cloud account ID / project ID | Sơ đồ tài khoản và quyền ở từng môi trường | Làm lộ chi tiết tổ chức hạ tầng |
| VPC ID, subnet group, security group | Mô hình mạng và phân vùng bảo mật | Dễ chọn sai vùng hoặc cấp quyền quá rộng |
| DB engine version, instance family | Tương thích runtime và hồ sơ hiệu năng | Dễ chọn phiên bản hết hỗ trợ hoặc kích cỡ lãng phí |
| Storage type, IOPS, throughput | Đặc tính lưu trữ của từng nhà cung cấp | Khó ước lượng đúng khi chưa có số liệu |
| Backup window, encryption key, failover | Chính sách backup, dữ liệu và sẵn sàng | Có thể vô tình bỏ qua chuẩn tối thiểu |
| Terraform workspace, module version | Cách nền tảng được triển khai | Khóa UX vào công cụ và topology hiện tại |

Dù mỗi trường có thể hợp lệ trong module hạ tầng, đặt tất cả lên giao diện mặc định khiến developer phải đóng vai cloud engineer. Nhóm platform khó thay đổi kiến trúc nội bộ vì biểu mẫu đã phụ thuộc sâu vào cách hiện thực.

### Chuyển sang câu hỏi theo khả năng

Với cùng nhu cầu, có thể hỏi:

| Câu hỏi hướng tới người dùng | Tác dụng đối với nền tảng |
| --- | --- |
| "Dịch vụ nào sẽ sử dụng database?" | Xác định owner, quyền, vòng đời, liên kết catalog |
| "Sử dụng ở môi trường nào?" | Áp dụng tier policy và quota của dev/staging/production |
| "Dùng cho giao dịch hay phân tích?" | Chọn loại năng lực và profile phù hợp |
| "Quy mô dự kiến?" (nhỏ/vừa/lớn + giải thích) | Chọn sizing profile có giới hạn |
| "Dữ liệu thuộc phân loại nào?" | Áp dụng mã hóa, truy cập, vùng lưu trữ và quy trình review |
| "Cần mức sẵn sàng/khôi phục nào?" | Chọn profile sao lưu, HA và phục hồi được hỗ trợ |
| "Dự kiến sử dụng lâu dài hay tạm thời?" | Gắn TTL và cơ chế dọn dẹp nếu phù hợp |

Đối với đường đi chuẩn, không cần hỏi developer subnet ID, cấu hình encryption hay module Terraform. Những gì cần cho độ an toàn tối thiểu là **quy tắc mặc định của nền tảng**, không phải lựa chọn tùy hứng trên form.

**Lưu ý:** "Ẩn chi tiết hạ tầng" không có nghĩa bỏ qua tác động hoặc tước quyền quyết định. Người dùng vẫn cần xem **giới hạn, giá ước tính, mức bảo vệ, khả năng sẵn sàng, điều kiện approval và những gì thực sự sẽ được tạo**.

## 3. Tư duy theo ý định: kết quả, ràng buộc và quyền lựa chọn

Một yêu cầu tốt thường gồm ba phần:

- **Kết quả mong muốn:** tạo một database, môi trường thử nghiệm, endpoint có HTTPS hoặc triển khai phiên bản ứng dụng.
- **Ràng buộc mà developer biết:** service/owner, environment, phân loại dữ liệu, mức tải dự kiến, thời hạn sử dụng, mức phục hồi, vùng pháp lý nếu có.
- **Chính sách và hiện thực do IDP đảm nhiệm:** cấu hình hạ tầng chi tiết, tiêu chuẩn bảo mật, quota, IAM, networking, backup, monitoring, phương thức triển khai và dọn dẹp.

~~~mermaid
flowchart LR
    Intent["Ý định / công việc cần hoàn thành"] --> Inputs["Câu hỏi theo khả năng"]
    Inputs --> Contract["Capability request"]
    Contract --> Policy["Policy + quota + quyền"]
    Policy --> Planner["Chọn profile / template"]
    Planner --> Resource["Cấp tài nguyên / triển khai"]
    Resource --> Outcome["Kết quả + liên kết + trạng thái"]
~~~

Một câu hỏi nên tồn tại trên form **chỉ khi câu trả lời có thể làm đổi quyết định có ý nghĩa**: lựa chọn capability, profile, quyền, nguy cơ, chi phí hoặc thời gian cấp phát. Nếu giá trị luôn giống nhau trong golden path, hãy đặt default tại backend và cho người dùng xem trong preview.

### Phân biệt ba mức trừu tượng

| Mức | Ví dụ | Người chịu trách nhiệm chính |
| --- | --- | --- |
| **Capability** | "Database quan hệ cho service"; "Preview environment có TTL" | Nhóm platform định nghĩa, developer lựa chọn |
| **Service class / profile** | `standard`, `high-availability`, `ephemeral`; mức dung lượng | Platform công bố lựa chọn, developer chọn khi nhu cầu đòi hỏi |
| **Implementation** | Instance family, database parameter group, chart, network rule, provider API | Controller/template/đội platform thực thi và bảo trì |

Ba mức này cần liên kết bằng hợp đồng có phiên bản. Không nên để tên profile `standard` trôi nghĩa: nếu cùng một tên nhưng thay đổi SLA, backup hoặc phạm vi vùng triển khai thì cần quy trình công bố và tương thích phù hợp.

### Khi nào phải hỏi chi tiết kỹ thuật?

Có những lựa chọn developer thật sự cần quyết định, ví dụ phiên bản PostgreSQL để đảm bảo tương thích ứng dụng, độ trễ tối đa hay vị trí dữ liệu theo quy định. Khi ấy, form có thể cho lựa chọn ở **ngôn ngữ và phạm vi được hỗ trợ**, chẳng hạn "PostgreSQL 16 (được khuyến nghị)" hoặc "Dữ liệu phải nằm trong khu vực X" nếu đó là yêu cầu thực.

Nhưng một trường "Số IOPS?" xuất hiện mặc định với developer chưa từng đo I/O thường không giúp ra quyết định tốt hơn. Có thể mở tùy chọn nâng cao hoặc lối yêu cầu đánh giá hiệu năng khi đã có dữ liệu.

## 4. Khảo sát nhu cầu trước khi thiết kế câu hỏi

Nhiệm vụ của nhóm platform là biến **job to be done** thành một hành trình tối thiểu, rõ ràng và đáng tin cậy.

### Phỏng vấn theo công việc

Không bắt đầu bằng câu hỏi "bạn muốn thêm trường nào trên form?". Hỏi về tình huống thật:

1. Bạn vừa cần kết quả gì? Vì sao cần và thời hạn ra sao?
2. Trước khi tạo tài nguyên, bạn biết chắc những thông tin nào?
3. Bạn thường bị chậm ở bước nào? Có phải đi hỏi người thuộc nhóm vận hành không?
4. Lựa chọn nào bạn muốn tự kiểm soát? Lựa chọn nào bạn mong platform quyết định?
5. Khi gửi xong, điều gì giúp bạn yên tâm resource đã dùng được?
6. Nếu bị từ chối hoặc provision thất bại, bạn cần thông tin gì để sửa?
7. Có sự khác biệt giữa lần làm đầu tiên và lần làm thứ 20 không?

Kết quả cần là danh sách **tác vụ, mục tiêu, đầu vào biết được, ràng buộc và dấu hiệu thành công**.

### Phân nhóm người dùng

**Developer mới** cần ví dụ, ngôn ngữ dễ hiểu và default an toàn. **Developer thành thạo** cần nhập nhanh, khả năng tái sử dụng cấu hình qua CLI/API và có thể xem sâu khi cần. **Owner hoặc operator** cần biết chi phí, vòng đời, policy và tác động. **Automation** cần schema máy đọc được, validation và idempotency.

Cùng một capability có thể có **cùng mô hình yêu cầu** nhưng khác giao diện: form có hướng dẫn trong portal, cờ CLI gọn, JSON qua API, manifest qua Git. Sự khác biệt nằm ở cách nhập, không nằm ở các quy tắc quyết định resource.

## 5. Tạo capability catalog trước khi dựng form

Service catalog trả lời "đã có service nào?"; **capability catalog** trả lời "nền tảng có thể cung cấp những kết quả nào và điều kiện ra sao?". Hai catalog có thể được tích hợp trong một portal, nhưng cần tránh đánh đồng.

Mỗi capability được công bố nên có tối thiểu:

| Trường | Nội dung cần mô tả |
| --- | --- |
| ID và phiên bản | Định danh ổn định, ví dụ `managed-relational-database/v1` |
| Tên dễ hiểu | "Database quan hệ được quản lý" |
| Mục đích | Loại workload phù hợp và giới hạn |
| Đối tượng đủ điều kiện | Team/service, environment, quyền hoặc nhóm người dùng |
| Input domain | Những lựa chọn thực sự cần người yêu cầu quyết định |
| Default/profile | Mức mặc định và các tier được hỗ trợ |
| Guardrails | Quota, mã hóa, network, retention, policy, approval |
| Kết quả bàn giao | Endpoint/tham chiếu, cách nhận secret, dashboard, runbook |
| Vòng đời | Thời gian tạo, TTL, nâng cấp, thay đổi, thu hồi |
| Kênh hỗ trợ | Portal, CLI, API, Git và điều kiện sử dụng |
| Chủ sở hữu | Nhóm platform chịu trách nhiệm support/SLO |
| Mức trưởng thành | Thử nghiệm, hỗ trợ, sắp ngừng hoặc đã ngừng |

Một catalog tốt giảm "quầy hỏi đáp" trước khi người dùng mở form. Nếu capability không được phép ở production, hãy thể hiện rõ giới hạn ngay tại trang chọn, thay vì cho điền 10 trường rồi mới từ chối.

### Phân lớp capability theo kết quả

Ví dụ:

- **Run an application:** khởi tạo service chuẩn, triển khai phiên bản, tạo preview environment.
- **Store data:** database quan hệ, object storage, cache, data retention.
- **Connect services:** queue/topic, service identity, endpoint nội bộ, event subscription.
- **Operate a service:** dashboard, alerting, logs/traces, lịch bảo trì, yêu cầu nâng quota.

Một capability có thể kết hợp nhiều resource kỹ thuật. "Tạo service REST" có thể tạo repository, pipeline, namespace, workload identity, dashboard và manifest GitOps. Người dùng chỉ cần quyết định mục đích và profile, không phải yêu cầu từng thành phần riêng.

## 6. Chuyển capability thành hợp đồng yêu cầu

Biểu mẫu nên là **một cách nhập liệu** cho hợp đồng nghiệp vụ dùng chung. Ví dụ giả định cho yêu cầu database:

~~~yaml
apiVersion: idp.example.internal/v1
kind: CapabilityRequest
metadata:
  name: orders-db
spec:
  capability: managed-relational-database
  capabilityVersion: v1
  serviceRef: team-commerce/orders-api
  environment: staging
  intent:
    workload: transactional
    dataClass: internal
    size: standard
    availability: standard
    backupRetentionDays: 7
  lifecycle:
    purpose: persistent
~~~

Đây là dữ liệu **minh họa**, không phải manifest của một sản phẩm có sẵn. Các giá trị như `standard`, `internal` và `staging` cần được tổ chức định nghĩa trong capability contract.

So với manifest hạ tầng:

~~~yaml
# Minh họa cấu hình nội bộ mà provider adapter có thể sinh ra
resourceKind: database-instance
engine: postgres
engineMajorVersion: "16"
instanceClass: platform-db-standard
storage:
  allocatedGiB: 30
  encrypted: true
network:
  accessibility: private
  allowFromService:
    - team-commerce/orders-api
backup:
  retentionDays: 7
observability:
  defaultDashboards: true
~~~

Các giá trị triển khai ở ví dụ thứ hai là **kết quả một ánh xạ giả định**, không phải cam kết rằng mọi profile `standard` luôn dùng 30 GiB hay PostgreSQL 16. Nền tảng chịu trách nhiệm versioning và đánh giá thay đổi cách ánh xạ.

**Hợp đồng capability là lớp ổn định dành cho người dùng.** Chi tiết triển khai có thể thay đổi khi chuyển cloud provider, tối ưu chi phí hoặc nâng template, miễn là vẫn giữ các cam kết đã công bố và tuân quy trình quản lý thay đổi.

### Các loại input nên ưu tiên

| Loại input | Ví dụ | Lý do cần |
| --- | --- | --- |
| **Ownership** | Service và team sử dụng | Phân quyền, audit, billing, dọn dẹp |
| **Context** | Environment, mục đích sử dụng | Chọn policy tier |
| **Workload** | Transactional, batch, event-driven | Chọn loại capability hợp lý |
| **Demand** | Size profile hoặc khoảng nhu cầu dự kiến | Dự toán tài nguyên và chi phí |
| **Protection** | Data class, yêu cầu availability/recovery | Bảo mật, backup, HA |
| **Lifecycle** | Persistent, temporary, TTL | Giảm tài nguyên bỏ quên |
| **Optional constraints** | Region hợp lệ, version tương thích, dependency | Chỉ hỏi khi ảnh hưởng thực sự tới kết quả |

Tránh đưa vào form các giá trị mà nền tảng có thể suy ra **đáng tin cậy** từ service catalog hoặc identity. Với giá trị có tác động lớn, hãy tự điền và cho người dùng xác nhận.

## 7. Từ capability contract đến schema biểu mẫu

Có hai lớp nên quản lý tách biệt:

1. **Domain schema:** trường hợp lệ, kiểu dữ liệu, ràng buộc, giá trị mặc định, điều kiện phụ thuộc và phiên bản.
2. **UI schema:** nhóm trường, thứ tự, nhãn, mô tả trợ giúp, progressive disclosure, bố cục và cách chọn.

Không nên dùng việc ẩn một input trên UI để thay thế validation ở backend. Schema và policy do backend sở hữu vẫn là nguồn quyết định.

Ví dụ schema đơn giản ở mức domain:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["serviceRef", "environment", "intent"],
  "properties": {
    "serviceRef": {
      "type": "string",
      "minLength": 3,
      "description": "Service sử dụng tài nguyên"
    },
    "environment": {
      "type": "string",
      "enum": ["dev", "staging", "production"]
    },
    "intent": {
      "type": "object",
      "required": ["size", "dataClass"],
      "properties": {
        "size": {
          "type": "string",
          "enum": ["small", "standard", "large"]
        },
        "dataClass": {
          "type": "string",
          "enum": ["public", "internal", "restricted"]
        },
        "backupRetentionDays": {
          "type": "integer",
          "minimum": 1,
          "maximum": 35
        }
      },
      "additionalProperties": false
    }
  },
  "additionalProperties": false
}
~~~

Schema này chỉ minh họa **kiểm tra cấu trúc**. Các quy tắc như `restricted` không được phép trên một vùng cụ thể, `production` yêu cầu khả năng phục hồi cao, hay `team-commerce` còn bao nhiêu quota phải do **policy và dữ liệu vận hành tại thời điểm gửi** quyết định.

Một UI schema giả định:

~~~yaml
form:
  title: "Yêu cầu database cho dịch vụ"
  groups:
    - id: context
      title: "Dịch vụ sử dụng"
      fields:
        - path: serviceRef
          control: service-picker
          source: allowed-services
        - path: environment
          control: select
    - id: needs
      title: "Nhu cầu sử dụng"
      fields:
        - path: intent.size
          control: choice-cards
          help: "Chọn theo lượng sử dụng dự kiến; có thể tăng sau"
        - path: intent.dataClass
          control: select
          help: "Áp dụng quy định xử lý dữ liệu của tổ chức"
        - path: intent.backupRetentionDays
          control: number
          visibility: conditional
  showPreview: true
~~~

`service-picker` và `visibility: conditional` ở đây là cấu hình UI minh họa, không thuộc tiêu chuẩn YAML/JSON Schema phổ quát. Cần chuẩn hóa cách giải nghĩa của renderer và xác thực end-to-end.

### Quy tắc dữ liệu có điều kiện

Chỉ hiện trường khi có ý nghĩa. Chẳng hạn TTL là bắt buộc cho môi trường preview nhưng không cần hỏi với database production lâu dài. Yêu cầu replica count có thể chỉ hiện trong profile nâng cao dành cho workload đặc biệt. **Khi trường đang bị ẩn**, không được giữ âm thầm giá trị cũ gây thay đổi không mong muốn; schema và backend phải quy định cách chuẩn hóa hoặc loại bỏ giá trị ấy.

Mọi mặc định do template hoặc policy quyết định cần hiển thị rõ khi có tác động đến chi phí, bảo mật, retention hay availability. Không suy đoán câu trả lời mà người dùng chưa cho phép, nhất là dữ liệu nhạy cảm hoặc phạm vi quyền.

## 8. Thiết kế hành trình form từ mục tiêu tới kết quả

Một hành trình tạo database theo khả năng có thể chia thành bốn bước có ý nghĩa.

### Bước 1 — Chọn công việc cần hoàn thành

Trên trang service `orders-api`, nút gợi ý "Thêm dữ liệu lưu trữ" đưa người dùng đến các lựa chọn: database quan hệ, cache, object storage, queue. Mỗi lựa chọn mô tả trường hợp sử dụng và giới hạn.

Tránh để người dùng phải đọc tên công cụ hoặc nhà cung cấp như `RDS`, `Aurora`, `Cloud SQL`, `Helm chart` nếu quyết định chính chỉ là "tôi cần lưu dữ liệu quan hệ".

### Bước 2 — Hỏi những nhu cầu tối thiểu

Ví dụ form:

| Nhóm | Trường người dùng thấy | Hành vi gợi ý |
| --- | --- | --- |
| Dịch vụ | "Sử dụng cho" = `orders-api` | Tự chọn từ service context; cho đổi sang service mình có quyền |
| Môi trường | Dev / Staging / Production | Mặc định dựa trên ngữ cảnh; giải thích policy khác nhau |
| Mục đích | Lưu giao dịch / dữ liệu phân tích | Giúp tránh chọn sai loại dịch vụ |
| Quy mô | Nhỏ / Tiêu chuẩn / Tải cao | Mỗi mức có diễn giải tải tham khảo và khả năng nâng cấp |
| Phân loại dữ liệu | Công khai / Nội bộ / Hạn chế | Mỗi mục có ví dụ và liên kết chính sách |
| Sao lưu/khôi phục | Theo profile mặc định hoặc tùy chọn được hỗ trợ | Có giá trị mặc định an toàn và giải thích hệ quả |
| Vòng đời | Lâu dài / Tạm thời + ngày hết hạn | Bắt buộc TTL với tài nguyên ngắn hạn nếu có policy |

Một form tốt thường **ngắn vì chỉ hỏi phần quyết định**, không đơn thuần vì số trường ít. Nếu không đủ thông tin để cấp an toàn, cần hỏi thêm có chủ đích.

### Bước 3 — Xem trước trước khi gửi

Trước khi cấp tài nguyên, hiển thị **kết quả người dùng sẽ nhận**, ví dụ:

> Bạn sẽ nhận một PostgreSQL database được quản lý cho `orders-api` ở staging, truy cập riêng từ service được cấp quyền, có mã hóa lưu trữ, sao lưu 7 ngày và dashboard theo dõi. Ước tính chi phí hàng tháng: khoảng 40–75 đơn vị tiền tệ của tổ chức theo bảng giá hiện tại. Không yêu cầu duyệt thêm nếu trong quota. Thời gian cấp dự kiến được hiển thị khi có dữ liệu vận hành đáng tin cậy.

Chi phí, thời gian và các thông số trên **chỉ là số liệu ví dụ**. Trong sản phẩm thật phải lấy từ hệ thống ước tính thực tế và ghi rõ điều kiện, thời điểm tính. Không hứa chính xác khi chưa có cơ sở.

Preview nên chỉ rõ:
- Tài nguyên và liên kết dự kiến.
- Quyền truy cập, phạm vi network và phân loại dữ liệu.
- Profile và những default quan trọng.
- Chính sách/giới hạn đã kiểm tra; review có bắt buộc không.
- Kết quả sẽ nhận được và các bước cần hoàn thành trước khi sử dụng.
- Lựa chọn sửa lại nhu cầu nếu plan không phù hợp.

### Bước 4 — Gửi và theo dõi tiến trình

Sau khi gửi, thông điệp nên là **"Đã tiếp nhận yêu cầu"**, kèm request/operation ID. Nếu cần review, hiển thị ai/phạm vi nào đang duyệt. Khi đã tạo tài nguyên, trả kết quả: database ID, cách lấy connection reference an toàn, dashboard, hướng dẫn migrate và owner hỗ trợ.

Không chuyển sang trạng thái "Xong" chỉ vì API trả `202 Accepted`.

~~~mermaid
flowchart TD
    A["Từ service catalog hoặc template"] --> B["Chọn capability"]
    B --> C["Điền nhu cầu và ràng buộc"]
    C --> D["Validate và xem trước"]
    D --> E{"Có thể thực hiện?"}
    E -- "Chưa" --> F["Giải thích và chỉnh nhu cầu"]
    F --> C
    E -- "Có" --> G["Submit request"]
    G --> H{"Cần approval?"}
    H -- "Có" --> I["Review và phê duyệt"]
    H -- "Không" --> J["Provision workflow"]
    I --> J
    J --> K["Kiểm tra trạng thái sẵn sàng"]
    K --> L["Bàn giao resource và hướng dẫn"]
~~~

Lưu ý: nếu review bị từ chối hoặc workflow thất bại, phải có nhánh xử lý riêng trong sản phẩm thực. Sơ đồ chỉ mô tả đường thành công chính.

## 9. Giá trị mặc định có chủ đích và progressive disclosure

**Giá trị mặc định tốt** giảm quyết định không cần thiết và tạo lộ trình chuẩn. Nhưng mặc định ẩn hoàn toàn có thể che giấu tác động chi phí hoặc rủi ro.

Ví dụ:

| Quyết định | Mặc định minh họa | Có nên cho đổi? |
| --- | --- | --- |
| Network access | Private, chỉ service được ủy quyền | Chỉ qua lựa chọn được policy hỗ trợ |
| Encryption | Bật theo tiêu chuẩn nền tảng | Thường không cho tắt |
| Logging/metrics | Bật và gắn owner | Không cho tắt khi yêu cầu tuân thủ |
| Environment | Theo service context | Có, trong môi trường user có quyền |
| Backup retention | Theo data class và environment | Có thể tăng/giảm trong giới hạn policy |
| Resource size | Profile nhỏ phù hợp mục đích | Có, qua small/standard/large và giải thích |
| Resource name | Gợi ý từ service + mục đích | Có, nếu không trùng và đúng quy tắc |

**Progressive disclosure** là bộc lộ thêm lựa chọn khi người dùng cần, không phải giấu rủi ro. Có thể dùng ba tầng:

1. **Đường mặc định (guided):** chỉ những input cần cho nhiệm vụ phổ biến.
2. **Tùy chọn nâng cao (advanced):** thông số có liên hệ thực với workload và được policy chấp nhận.
3. **Yêu cầu ngoại lệ (exception):** trường hợp ngoài khả năng catalog, có reviewer và đường hỗ trợ minh bạch.

Ví dụ "storage IOPS tùy chỉnh" có thể thuộc tầng nâng cao khi ứng dụng có dữ liệu đo thực tế. "Cho phép truy cập công khai database production" thường phải qua chính sách ngoại lệ hoặc bị cấm, không nên chỉ là checkbox.

### Quy tắc chống "default bẫy"

- Mọi default phải có **owner và phiên bản**.
- Default ảnh hưởng chi phí, khả năng mất dữ liệu hoặc quyền phải hiển thị trong preview.
- Nếu template đổi default sau khi form đã mở, phải tính lại plan và báo người dùng.
- Người dùng cần biết cách xem cấu hình đã áp dụng và xin thay đổi sau khi cấp.
- Không sử dụng default để suy diễn dữ liệu nhạy cảm mà user chưa xác nhận.
- Default phải kiểm tra được bằng API/CLI giống portal.

## 10. Tách nhu cầu người dùng khỏi hiện thực provisioning

Đường đi từ câu trả lời trên form đến hạ tầng nên được tổ chức thành **các lớp có trách nhiệm rõ ràng**:

~~~mermaid
flowchart TD
    UI["Portal form / CLI / API / Git"] --> Request["Capability Request API"]
    Request --> Schema["Schema + normalization"]
    Schema --> Decision["Identity, quota, policy, approval"]
    Decision --> Plan["Resolver: intent -> platform profile"]
    Plan --> Workflow["Orchestrator / provisioning"]
    Workflow --> Adapter["Provider adapter / IaC / GitOps"]
    Adapter --> Infra["Database / queue / environment / app"]
    Workflow --> Events["Operation status + audit"]
    Events --> UI
~~~

**Form renderer** đảm nhận nhãn, trợ giúp, bố cục và lỗi sớm. **Capability API** nhận yêu cầu chuẩn hóa và xác thực lại. **Policy engine** xác định có đủ điều kiện và có cần approval. **Profile resolver** chuyển ý định thành cấu hình được hỗ trợ. **Provisioner** tạo và quản lý resource. **Operation store** giúp tra lại trạng thái ở tất cả kênh.

### Ví dụ ánh xạ theo môi trường

| Nhu cầu (intent) | Profile được chọn (minh họa) | Chính sách đi kèm |
| --- | --- | --- |
| Database nhỏ cho môi trường dev | `dev-small` | Private network, quota nhỏ, backup theo quy định, có thể có TTL |
| Database standard cho staging | `staging-standard` | Private network, encryption, backup và observability chuẩn |
| Database standard cho production | `production-standard` | HA/backup và review theo mức rủi ro, giám sát vận hành |
| Workload đặc biệt cần throughput cao | `performance-reviewed` | Phải đính kèm bằng chứng tải, review ngân sách và sizing |

Không nên diễn giải bảng như chuẩn toàn ngành. Mỗi IDP tự công bố SLO, chi phí, bảo mật và giới hạn thực tế của từng profile. Với production, nếu hệ thống không cung cấp mức HA được yêu cầu thì phải **từ chối minh bạch hoặc đề xuất capability khác**, không âm thầm hạ cấp.

### Một ví dụ resolver dạng giả mã

~~~text
function resolveProfile(request, actor):
    assertAuthenticated(actor)
    validateRequestSchema(request)

    service = catalog.findOwnedService(request.serviceRef)
    assertCanRequest(actor, service, request.environment)

    policyDecision = policy.evaluate(request, service, actor)
    if policyDecision.denied:
        return denialWithReasonAndRemediation()

    resolved = profiles.match(
        capability = request.capability,
        environment = request.environment,
        workload = request.intent.workload,
        size = request.intent.size,
        dataClass = request.intent.dataClass
    )
    if resolved is null:
        return unsupportedNeedsWithAlternatives()

    plan = calculatePlan(resolved, request, policyDecision)
    return planWithApprovalRequirements(plan)
~~~

Đây là **giả mã kiến trúc**, không phải mã sản xuất. Workflow thật cần versioning, xử lý đồng thời, idempotency, audit, giới hạn tải, chính sách dữ liệu, retry và rollback/cleanup.

## 11. Thiết kế validation theo nhiều lớp

Form tốt giúp người dùng sửa lỗi **trước khi gửi**, nhưng không lấy kết quả validation client làm nguồn quyết định an toàn.

| Lớp validation | Ví dụ | Thời điểm |
| --- | --- | --- |
| **Syntactic** | Tên đúng quy tắc, TTL là số nguyên dương, giá trị trong enum | Khi nhập, hoặc khi đổi trường |
| **Contextual** | Service thuộc team đang chọn, môi trường phù hợp capability | Khi đã có context, trước preview |
| **Policy** | Không vượt quota, encryption bắt buộc, data class hợp lệ | Trên backend lúc plan và lúc thực thi khi cần |
| **Feasibility** | Profile có sẵn, vùng triển khai hỗ trợ, dependency hoạt động | Khi plan và trước provisioning |
| **Post-provision** | Tài nguyên có endpoint và health đạt tiêu chí | Sau khi provision |

Ví dụ lỗi nhập:

> Tên resource đã tồn tại trong service này. Chọn tên khác hoặc mở resource hiện có.

Ví dụ lỗi chính sách:

> Bạn đang yêu cầu profile "large" ở staging nhưng quota hiện tại không đủ. Có thể chọn "standard" hoặc yêu cầu tăng quota. Mã lỗi: `QUOTA_EXCEEDED`.

Ví dụ yêu cầu chưa hỗ trợ:

> Nhu cầu độ trễ và lưu lượng đã nhập nằm ngoài profile được công bố. Nền tảng chưa thể tự động cấp theo lựa chọn này. Mở yêu cầu đánh giá workload kèm kết quả đo tải.

Lỗi cần có **mã ổn định**, field/path liên quan nếu phù hợp, thông báo ngắn, hướng xử lý và operation/request ID khi đã gửi. Portal dùng thông báo gần trường lỗi; CLI và API hiển thị cùng ý nghĩa ở định dạng thích hợp.

### Tránh lỗi sau khi người dùng đã mất công điền

Nếu capability hoàn toàn không khả dụng ở production, hãy nói ngay khi chọn môi trường. Nếu quota có thể kiểm tra trước, hiện cảnh báo ngay ở preview. Tuy nhiên quota và policy có thể thay đổi trước khi thực thi; backend vẫn phải xác nhận lại và xử lý trường hợp *time-of-check to time-of-use*.

## 12. Phê duyệt theo mức rủi ro, không theo độ dài form

Biểu mẫu có thể ngắn nhưng workflow cần guardrail. Ngược lại, yêu cầu nhiều trường không làm hệ thống an toàn hơn.

Một cách phân loại minh họa:

| Loại yêu cầu | Cách xử lý kỳ vọng |
| --- | --- |
| Database dev, kích cỡ nhỏ, trong quota, dữ liệu nội bộ | Tự động kiểm tra policy và cấp |
| Database staging, standard, quyền mạng trong mẫu cho phép | Tự động hoặc review tối thiểu theo chính sách |
| Database production chứa dữ liệu hạn chế | Kiểm tra policy tăng cường, có thể cần security/data-owner approval |
| Yêu cầu ngoài profile, cấu hình công khai hoặc chi phí lớn | Chặn hoặc đưa vào luồng ngoại lệ có giải thích |
| Xóa database có dữ liệu | Kiểm tra quyền, tác động, backup/retention và xác nhận rõ ràng |

Điều quan trọng là **cùng intent, cùng actor, cùng điều kiện** thì có cùng quyết định policy ở portal, CLI, API và Git; tránh tạo lối đi vòng guardrail. Portal có thể ẩn tùy chọn không hợp lệ để giảm nhiễu, nhưng backend vẫn phải kiểm tra mọi request.

Không để approval biến thành "gửi ticket rồi mất dấu". Khi cần review, form phải trả operation ID, danh tính/nhóm review khi có thể hiển thị, trạng thái chờ và liên kết tiến trình.

## 13. API và CLI là bản kiểm chứng thiết kế form

Nếu schema chỉ tồn tại trong code UI, mỗi kênh sẽ dần có quy tắc khác nhau. Nên thiết kế API với các chức năng:

- **Liệt kê capability:** mô tả, input schema, eligibility, profile, giới hạn theo context.
- **Plan/preview:** nhận intent, chuẩn hóa và trả resolved profile, warnings, policy, ước tính.
- **Submit:** tạo yêu cầu idempotent, trả operation ID.
- **Get operation:** trạng thái, tiến trình, approval, lỗi và kết quả.
- **Get resource:** metadata, lifecycle, observed state và các liên kết liên quan.

Ví dụ API mang tính minh họa:

~~~http
POST /v1/capability-requests:plan
Authorization: Bearer <token>
Content-Type: application/json

{
  "capability": "managed-relational-database",
  "serviceRef": "team-commerce/orders-api",
  "environment": "staging",
  "intent": {
    "workload": "transactional",
    "dataClass": "internal",
    "size": "standard",
    "availability": "standard",
    "backupRetentionDays": 7
  }
}
~~~

Phản hồi plan minh họa:

~~~json
{
  "planId": "plan-246",
  "capability": "managed-relational-database",
  "profile": "staging-standard",
  "policy": {
    "decision": "ALLOW",
    "requiresApproval": false
  },
  "summary": {
    "dataAccess": "private",
    "encryption": "enabled",
    "backupRetentionDays": 7
  },
  "warnings": [],
  "expiresAt": "2026-12-01T09:30:00Z"
}
~~~

Plan nên có thời hạn hiệu lực vì quota, chi phí và policy có thể đổi. Khi submit, backend cần xác thực lại các điều kiện quan trọng; không coi plan cũ là giấy phép tự động.

~~~http
POST /v1/capability-requests
Authorization: Bearer <token>
Idempotency-Key: team-commerce-orders-db-staging-001
Content-Type: application/json

{
  "planId": "plan-246",
  "requestName": "orders-db"
}
~~~

Phản hồi:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-246
Content-Type: application/json

{
  "operationId": "op-246",
  "status": "QUEUED",
  "links": {
    "status": "/v1/operations/op-246"
  }
}
~~~

API ví dụ này giả định backend giữ được input và context từ plan ID trong thời gian hiệu lực; một thiết kế khác có thể yêu cầu gửi lại toàn bộ intent. Với cả hai cách, phải quy định rõ cách so khớp **plan/input/policy version**, idempotency, expiry và trường hợp request bị sửa sau preview.

CLI có thể sử dụng cùng hợp đồng:

~~~bash
# Các lệnh minh họa, không phải CLI thực tế
idp capabilities describe managed-relational-database
idp capabilities plan --file database-request.yaml
idp capabilities request --file database-request.yaml
idp operations get op-246 --output json
~~~

**Một chỉ báo kiến trúc tốt:** nếu không thể giải thích cùng form qua một yêu cầu API rõ nghĩa, có thể UI đang chứa quá nhiều logic nghiệp vụ hoặc đang ép người dùng nhập chi tiết implementation.

## 14. Theo dõi trạng thái sau khi gửi cũng thuộc trải nghiệm biểu mẫu

Một form chỉ là điểm khởi đầu. User muốn biết **khi nào kết quả sử dụng được**.

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> REJECTED: Invalid request
    VALIDATING --> WAITING_APPROVAL: Risk review required
    VALIDATING --> QUEUED: Allowed
    WAITING_APPROVAL --> QUEUED: Approved
    WAITING_APPROVAL --> REJECTED: Denied
    QUEUED --> PROVISIONING
    PROVISIONING --> VERIFYING
    VERIFYING --> READY: Checks passed
    PROVISIONING --> FAILED: Provisioning error
    VERIFYING --> FAILED: Health check failed
    READY --> [*]
    FAILED --> [*]
    REJECTED --> [*]
~~~

Kết quả hiển thị theo giai đoạn:

| Trạng thái | User cần biết |
| --- | --- |
| **RECEIVED / VALIDATING** | Đã tiếp nhận input nào, mã yêu cầu |
| **WAITING_APPROVAL** | Vì sao cần duyệt, ai/nhóm nào xử lý, link review |
| **QUEUED** | Đang chờ hệ thống thực hiện, có thể kiểm tra trạng thái |
| **PROVISIONING** | Đang tạo thành phần nào, có cần hành động thêm không |
| **VERIFYING** | Đã cấp xong về mặt kỹ thuật nhưng đang xác minh khả năng sử dụng |
| **READY** | Endpoint/tham chiếu secret, dashboard, tài liệu và owner |
| **FAILED / REJECTED** | Nguyên nhân, bước lỗi, hướng sửa, retry hay liên hệ hỗ trợ |

Trong hệ thống thực còn có thể cần `CANCELLING`, `CANCELLED`, `ROLLING_BACK` hoặc `PARTIAL`. Tên và ý nghĩa trạng thái phải là hợp đồng dùng chung, không được portal đổi nghĩa `READY` so với API.

### Bàn giao kết quả theo khả năng

Nếu capability là "database dùng được", kết quả nên bao gồm:

1. Canonical resource ID, owner và môi trường.
2. Phương thức kết nối **được cấp quyền**, chẳng hạn tham chiếu secret manager hoặc service binding.
3. Cách chạy migration và kiểm tra kết nối.
4. Dashboard/metrics, cảnh báo và runbook.
5. Profile/giới hạn thực tế, cách nâng cấp và trách nhiệm vận hành.
6. Cách thay đổi hoặc thu hồi database theo vòng đời đã công bố.

**Không hiển thị mật khẩu trong trang thành công, log hay output CLI** chỉ để tạo cảm giác tiện lợi. Cách nhận secret nên qua cơ chế bảo mật riêng có audit.

## 15. Những trường hợp cần vượt ra ngoài form mặc định

Capability-oriented forms không giải quyết mọi workload, và không nên ép nhu cầu hợp lệ vào profile không phù hợp.

### 15.1. Nhu cầu chưa rõ

Nếu developer chưa biết workload tạo bao nhiêu query/giây, form có thể cho chọn **profile khởi đầu an toàn** và hướng dẫn đo sau khi triển khai. Nhưng không nên hứa performance cụ thể khi chưa biết dữ liệu. Nếu business SLO là điều kiện bắt buộc, hãy hỏi mục tiêu và đưa vào review có căn cứ.

### 15.2. Workload vượt golden path

Giả sử ứng dụng cần custom replication topology, latency xuyên vùng hoặc isolation đặc biệt. Hãy cung cấp một **luồng ngoại lệ** với thông tin cần thiết: business impact, SLO, dữ liệu đo, yêu cầu bảo mật, owner và khoảng thời gian. Quyết định ngoại lệ phải có lịch sử và khả năng chuyển thành profile chuẩn khi nhu cầu lặp lại.

### 15.3. Tài nguyên đang tồn tại

"Yêu cầu thêm database" khác với "nâng cấp database có dữ liệu". Khi sửa resource tồn tại, biểu mẫu phải hiển thị trạng thái hiện tại, thay đổi dự kiến, downtime có thể xảy ra, tương thích version và kế hoạch backup/rollback. Có thể cần form riêng cho create, resize, rotate, migrate và decommission.

### 15.4. Dữ liệu và quyền nhạy cảm

Khi data class là `restricted`, khả năng đáp ứng, vùng lưu trữ và nhóm được phép xem phải được kiểm tra bằng policy. Không hỏi người dùng "có muốn bật mã hóa không?" nếu mã hóa là bắt buộc. Với một số nhu cầu, câu trả lời phù hợp là "hiện không được hỗ trợ" thay vì cấp resource kém an toàn.

### 15.5. Migration và portability

Nếu IDP thay đổi provider hoặc template, capability contract cho phép giữ ổn định intent. Tuy nhiên portability không được hứa tuyệt đối: phiên bản engine, semantics của backup, consistency hay SLO có thể khác. Nên công bố rõ điều gì được bảo đảm và điều gì cần migration/đánh giá.

## 16. Trải nghiệm biểu mẫu tốt cho nhiều đối tượng

Ngoài domain model, cách trình bày ảnh hưởng trực tiếp tới sự tự tin của developer.

### Thông tin và nhãn trường

- Viết nhãn bằng ngôn ngữ công việc: "Mức tải dự kiến" thay cho "DB instance class".
- Dùng ví dụ ngắn cạnh lựa chọn: "Standard — phù hợp phần lớn dịch vụ staging", kèm giới hạn thực tế.
- Giải thích tại sao cần một trường khó: "Phân loại dữ liệu quyết định yêu cầu lưu trữ và kiểm soát truy cập".
- Với những lựa chọn hiếm, có liên kết tài liệu hoặc nút "Cần thêm khả năng?".
- Giữ thông tin đã nhập khi validation lỗi; đừng bắt người dùng điền lại từ đầu.

### Trợ năng, định dạng và tương thích

Form nên dùng nhãn có thể đọc bằng công nghệ hỗ trợ, quản lý focus khi lỗi, có thông báo trạng thái sau submit, thao tác được bằng bàn phím, không dùng màu sắc làm tín hiệu duy nhất. Các trường số và đơn vị phải nhất quán, ví dụ GiB khác GB; thời gian TTL hiển thị ngày giờ và múi giờ phù hợp. Khi viết nhiều ngôn ngữ, canonical IDs, error codes và input schema phải giữ ổn định.

### Thiết kế cho người dùng nhanh

Có thể lưu cấu hình yêu cầu thành file YAML dùng lại, cung cấp CLI command tương đương hoặc mẫu request API. Cũng có thể cho người dùng nhân bản một yêu cầu trước đó sau khi kiểm tra lại owner, environment, quota và policy hiện hành. **Không tái sử dụng ngầm quyền cũ hoặc giá trị bí mật**.

## 17. Kiểm thử hành vi form bằng các ca thực tế

Một form có thể trông đẹp nhưng vận hành sai khi policy hoặc dữ liệu thay đổi. Nên nghiệm thu theo **kết quả người dùng**.

| Tình huống | Kỳ vọng |
| --- | --- |
| User chọn service mình sở hữu | Service được chọn, default có nguồn, preview tạo được |
| User chọn service không có quyền | Bị từ chối rõ ràng; backend cũng chặn request trực tiếp |
| User chọn environment không hỗ trợ capability | Cảnh báo sớm, nêu lựa chọn khả dụng |
| User đổi data class từ internal sang restricted | Các trường phụ thuộc, profile và approval được tính lại |
| User đổi size sau khi xem preview | Plan cũ không được áp dụng âm thầm |
| Quota bị dùng hết giữa plan và submit | Backend phát hiện và trả hướng sửa |
| Request mạng timeout sau submit | Có cách tra operation và gửi lại an toàn, không tạo resource trùng |
| Workflow tạo resource thất bại một phần | Thấy bước lỗi và cách retry/cleanup, không báo READY |
| Approval bị từ chối | Có lý do, người xử lý và đường điều chỉnh yêu cầu |
| Template/provider profile thay đổi phiên bản | Request cũ được xử lý theo quy tắc tương thích đã công bố |
| Service bị xóa/ngừng hoạt động | Form không tạo orphan resource ngoài vòng đời |
| Form dùng bàn phím/screen reader | Mọi trường và lỗi đều có nhãn, thứ tự focus dễ hiểu |

### Một số tiêu chí Given–When–Then

**Given** developer có quyền trên `orders-api`, **when** mở form từ service catalog, **then** service được điền sẵn và chỉ hiện các environment/capability được hỗ trợ.

**Given** user chọn `restricted` và production, **when** bấm preview, **then** plan phải phản ánh đúng policy, guardrail và approval hoặc từ chối, không dùng profile staging.

**Given** plan đã có nhưng policy vừa đổi, **when** submit, **then** backend phải xác minh lại và trả thông báo có thể hành động nếu plan không còn hợp lệ.

**Given** thao tác tạo database đang chạy, **when** người dùng tải lại trang, **then** vẫn thấy operation ID và trạng thái thật; không tự tạo một yêu cầu khác.

**Given** resource đã READY, **when** mở kết quả, **then** có đường sử dụng, tài liệu và quyền truy cập; không bắt user tự dò cloud console.

## 18. Đo hiệu quả theo kết quả developer nhận được

Bớt trường nhập là tốt nếu developer vẫn đạt được mục tiêu. Vì thế cần đo hành trình **từ lúc nảy sinh nhu cầu tới lúc capability dùng được**.

| Chỉ số | Cách đo gợi ý | Điều có thể phát hiện |
| --- | --- | --- |
| **Form completion rate** | Tỷ lệ bắt đầu form và gửi yêu cầu hợp lệ | Có trường nào làm người dùng bỏ dở? |
| **Time to valid request** | Từ mở form đến khi yêu cầu qua validation | Form có yêu cầu kiến thức hạ tầng quá mức không? |
| **Time to usable capability** | Từ bắt đầu tới trạng thái READY theo tiêu chí công bố | Self-service có giúp hoàn thành công việc thực? |
| **Validation retry rate** | Số lỗi cần sửa mỗi request, phân theo field | Tên trường, default hoặc quy tắc có gây hiểu nhầm? |
| **Unsupported-needs rate** | Tỷ lệ nhu cầu không khớp profile được hỗ trợ | Catalog có thiếu capability quan trọng? |
| **Approval wait time** | Thời gian chờ review theo policy/risk | Phần nào gây nghẽn ngoài form? |
| **Duplicate request rate** | Tỷ lệ cấp trùng do retry/tải lại | Trạng thái và idempotency có tốt? |
| **Support tickets per capability** | Số ticket/100 yêu cầu theo nguyên nhân | Developer còn phải hỏi kỹ sư platform bước nào? |
| **Default override rate** | Tỷ lệ người dùng thay đổi default từng trường | Default có phù hợp nhu cầu thật không? |
| **Developer satisfaction** | Phỏng vấn và khảo sát ngắn sau tác vụ | Người dùng có hiểu lựa chọn và tin kết quả? |

Không nên tự động coi tỷ lệ override cao là xấu: nếu workload khác nhau thì mức tùy chỉnh có thể hợp lý. Cần kết hợp phân tích dữ liệu và phỏng vấn để xác định liệu profile chuẩn thiếu lựa chọn hay hướng dẫn chưa rõ.

Có thể chạy thử nghiệm form dựa trên tác vụ thực: cho một developer mới và một developer thành thạo yêu cầu cùng capability; quan sát số lần phải tra tài liệu, hỏi người khác, chỉnh sau khi submit và thời gian tới kết quả. Không nên chỉ so sánh thời gian "nhấn nút gửi".

## 19. Lộ trình triển khai khả thi cho đội platform

Khi nguồn lực có hạn, đừng bắt đầu bằng một generic form builder hỗ trợ mọi loại hạ tầng. Hãy hoàn thiện **một capability đầu cuối**.

1. **Chọn nhu cầu lặp lại có giá trị cao.** Ví dụ cấp database staging, preview environment hoặc tạo service REST từ template.
2. **Thu thập câu chuyện người dùng.** Xác định input họ biết, quyết định quan trọng, rủi ro, trạng thái hoàn thành và lỗi thường gặp.
3. **Định nghĩa capability contract có version.** Bao gồm schema, profile, default, hạn mức, policy, kết quả bàn giao và lifecycle.
4. **Xây resolver và preview.** Chuyển intent thành plan có thể giải thích và tính lại khi input/context thay đổi.
5. **Tích hợp authorization và policy tại backend.** Không phụ thuộc UI để bảo vệ tài nguyên.
6. **Thiết kế form hướng dẫn.** Chỉ hiện câu hỏi cần thiết, cho xem tác động, điều hướng và trợ năng đầy đủ.
7. **Kết nối workflow bất đồng bộ.** Operation ID, approval, status, retry, cleanup và bàn giao resource.
8. **Xuất hợp đồng ra CLI/API/Git khi phù hợp.** Đảm bảo cùng ý nghĩa và rule.
9. **Đo hành trình và cải thiện.** Tập trung vào tỷ lệ hoàn thành, thời gian dùng được, lỗi, quota, support và ngoại lệ.
10. **Mở rộng capability khi có tín hiệu nhu cầu.** Dùng các pattern đã kiểm chứng, tránh clone form có validation riêng.

### Trách nhiệm sở hữu

**Product owner của IDP** chịu trách nhiệm giá trị và trải nghiệm đầu cuối; **domain owner** định nghĩa khả năng và profile; **security/platform policy owner** quản lý guardrail; **workflow/adapter owner** chịu trách nhiệm trạng thái thực thi; **design/content owner** giữ ngôn ngữ form dễ hiểu; **developer enablement** hướng dẫn và thu phản hồi. Các vai trò có thể do ít người đảm nhiệm, nhưng trách nhiệm phải rõ.

## 20. Bài tập: thiết kế lại biểu mẫu tạo preview environment

Một form hiện tại yêu cầu:

~~~text
Cluster name:
Kubernetes namespace:
Helm release:
Docker registry:
Ingress class:
Service account ARN:
CPU request/limit:
Memory request/limit:
TTL cron expression:
GitOps repo path:
~~~

Developer chỉ muốn **mở môi trường chạy thử PR trong 24 giờ**.

### Phương án form theo capability

**Tên tác vụ:** "Tạo môi trường xem trước cho một thay đổi".

| Trường | Ví dụ | Ghi chú |
| --- | --- | --- |
| Service | `team-commerce/orders-api` | Chọn từ những service được phép |
| Nguồn triển khai | PR #184 hoặc commit SHA | Giới hạn repository liên kết với service |
| Mục đích | Review giao diện / kiểm thử tích hợp | Dùng để chọn profile/cảnh báo dependency |
| Quy mô | Small / Standard | Default từ template |
| Thời hạn | 4 giờ / 24 giờ / 72 giờ | TTL tối đa theo quota và policy |
| Dữ liệu thử nghiệm | Synthetic / sanitized | Không tự sao chép dữ liệu production |
| Quyền truy cập | Nội bộ nhóm / người được mời | Chỉ trong profile bảo mật được hỗ trợ |

**Preview:** tạo namespace cô lập, pipeline deploy, endpoint tạm, dashboard và tự thu hồi khi hết TTL; các thông số hạ tầng được giải quyết nội bộ. **Kết quả:** URL preview, trạng thái health, cách chia sẻ cho reviewer, thời điểm hết hạn và cách thu hồi trước hạn.

### Câu hỏi tự đánh giá

1. Trường nào từ form cũ là **input domain** thực sự phải hỏi?
2. Trường nào thuộc policy/default? Trường nào cần lấy từ service catalog?
3. Khi PR chưa build được image, biểu mẫu nên chặn ngay, cảnh báo hay tạo operation chờ?
4. Khi user muốn TTL 30 ngày vượt quota, nên báo lỗi và gợi ý gì?
5. Hệ thống trả trạng thái nào nếu namespace đã tạo nhưng endpoint chưa sẵn sàng?
6. Thông số nào user nên thấy trong preview dù không phải tự chọn?

Một thiết kế tốt không chỉ xóa đi nhiều input, mà còn làm rõ **ai quyết định, mức bảo đảm, rủi ro và bước tiếp theo**.

## 21. Checklist đánh giá biểu mẫu theo khả năng

- [ ] Tên form bắt đầu từ công việc/kết quả developer mong muốn, không từ tên resource/provider thuần kỹ thuật.
- [ ] Input tập trung vào owner, context, workload, ràng buộc và vòng đời mà người dùng có thể quyết định.
- [ ] Mỗi field có lý do tồn tại; những giá trị suy ra an toàn được tự điền hoặc đặt default có nguồn.
- [ ] Capability, profile, phiên bản, phạm vi hỗ trợ và giới hạn được công bố rõ ràng.
- [ ] UI schema và backend domain schema tách trách nhiệm; backend luôn xác thực lại.
- [ ] Các trường điều kiện hiển thị đúng; không giữ giá trị ẩn gây hiệu ứng bất ngờ.
- [ ] Preview cho thấy kết quả, default quan trọng, quyền, quota, tác động, chi phí ước tính khi có căn cứ.
- [ ] Policy, quota và approval thực thi thống nhất trên portal, CLI, API và Git.
- [ ] Có operation ID, trạng thái bất đồng bộ, thông báo lỗi và hướng retry/khắc phục.
- [ ] Không lộ secret, thông tin nhạy cảm hoặc cấp quyền quá rộng qua form hay kết quả.
- [ ] Có cách chỉnh sửa, nâng cấp, thu hồi và xem vòng đời resource sau khi cấp.
- [ ] Người dùng có thể chuyển sang CLI/API hoặc lưu manifest mà vẫn giữ đúng ý nghĩa yêu cầu.
- [ ] Có kiểm thử end-to-end với ca thiếu quyền, quota thay đổi, lỗi một phần và tài nguyên hết hạn.
- [ ] Có chỉ số đo từ nhu cầu đến capability usable và kênh thu phản hồi developer.

## 22. Kết luận

Biểu mẫu tự phục vụ thành công khi developer có thể diễn đạt **mình cần làm gì**, hiểu các lựa chọn có ý nghĩa, nhìn thấy hậu quả trước khi gửi và nhận được **một capability hoạt động theo tiêu chuẩn**. Việc chọn cấu hình hạ tầng, thực thi policy, provision, theo dõi trạng thái và quản lý vòng đời được IDP đảm nhiệm thông qua những hợp đồng đã định nghĩa.

Đối với một Internal Developer Platform vận hành như sản phẩm nội bộ, biểu mẫu theo khả năng là cách đưa service catalog, template, golden path, self-service API và guardrail tới đúng điểm người dùng cần. Tối ưu không nằm ở số trường ít nhất, mà ở **ít quyết định không cần thiết nhất và tỷ lệ hoàn thành công việc cao nhất**.
