# Ranh giới giữa nền tảng dùng chung và logic nghiệp vụ của ứng dụng

Khi xây dựng **Internal Developer Platform (IDP)**, một quyết định kiến trúc khó nhưng quan trọng là xác định **phần nào nên trở thành khả năng dùng chung của nền tảng** và **phần nào phải nằm trong quyền kiểm soát của nhóm phát triển ứng dụng**. Nếu ranh giới quá hẹp, mỗi nhóm lại tự cấu hình hạ tầng, pipeline, quan sát và chính sách, gây trùng lặp. Nếu ranh giới quá rộng, nền tảng có thể trở thành nơi tập trung logic nghiệp vụ của nhiều sản phẩm, khiến mọi thay đổi phải chờ platform team.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP là **sản phẩm nội bộ** giúp developer tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn. Các thành phần như **service catalog, software template, self-service API, golden path, guardrails và quan sát vận hành** làm việc hiệu quả nhất khi cung cấp **năng lực kỹ thuật dùng chung** mà không chiếm quyền quyết định về **nghiệp vụ, dữ liệu và trải nghiệm khách hàng** của ứng dụng.

Nguyên tắc cốt lõi:

> **Nền tảng chuẩn hóa cách cung cấp và vận hành năng lực kỹ thuật lặp lại; nhóm ứng dụng sở hữu những quyết định làm cho sản phẩm của họ khác biệt.**

Ranh giới này không nhất thiết trùng với ranh giới repository, cluster hoặc team. Có những năng lực nền tảng vận hành dưới dạng dịch vụ riêng, thư viện, API, pipeline hoặc policy; có những quyết định ứng dụng sử dụng hạ tầng dùng chung nhưng vẫn phải được xác định bởi owner nghiệp vụ.

## 1. Vì sao cần phân định ranh giới?

Giả sử tổ chức có mười nhóm backend. Mỗi nhóm tự viết manifest Kubernetes, pipeline CI/CD, dashboard, secret handling, backup và quy ước logging. Những khác biệt này thường không tạo lợi thế cạnh tranh, nhưng tiêu tốn công sức và gây rủi ro cấu hình. Đội Platform Engineering có thể chuẩn hóa chúng qua IDP.

Ngược lại, nếu platform team bắt đầu quyết định quy tắc tính phí, điều kiện duyệt đơn hàng hoặc cách hoàn tiền cho mọi dịch vụ, họ đã đưa **domain logic** của nhiều ứng dụng vào một hệ thống dùng chung. Việc này làm tăng phụ thuộc giữa các nhóm và khiến nền tảng khó thay đổi an toàn.

| Khi ranh giới quá hẹp | Khi ranh giới quá rộng |
| --- | --- |
| Nhiều nhóm xây lại pipeline, template và cơ chế cấp tài nguyên. | Platform phải hiểu chi tiết nghiệp vụ của mọi sản phẩm. |
| Bảo mật và quan sát thiếu nhất quán. | Mọi thay đổi domain phải xếp hàng chờ đội platform. |
| Developer phải học quá nhiều công cụ hạ tầng. | API nền tảng bị biến thành danh sách ngoại lệ của từng ứng dụng. |
| Mỗi dịch vụ có cách vận hành và khôi phục khác nhau. | Một thay đổi dùng chung có thể ảnh hưởng nhiều miền nghiệp vụ không liên quan. |
| Khó đo và cải tiến trải nghiệm phát triển. | Team ứng dụng mất quyền sở hữu kết quả nghiệp vụ và tốc độ thử nghiệm. |

**Mục tiêu không phải dồn mọi thứ về một đội**, mà là đặt **mỗi loại quyết định ở nơi có đủ ngữ cảnh và có trách nhiệm với hậu quả của quyết định đó**.

## 2. Hai câu hỏi để nhận diện trách nhiệm

Khi xuất hiện một chức năng hoặc yêu cầu mới, hãy hỏi:

1. **Phần nào có thể lặp lại giữa nhiều dịch vụ mà không cần biết quy tắc nghiệp vụ?** Đó thường là ứng viên cho platform capability: tạo repository, cấp workload identity, quản lý secrets, dựng pipeline, cấp database theo plan, triển khai hay cung cấp telemetry.
2. **Phần nào chỉ có thể quyết định đúng khi hiểu sản phẩm, khách hàng, dữ liệu hoặc quy tắc của miền nghiệp vụ?** Đó thường là trách nhiệm của ứng dụng: xử lý đơn hàng, tính thuế, chọn mức giá, xác nhận hoàn tiền, lựa chọn dữ liệu cần lưu và ngữ nghĩa trạng thái giao dịch.

Một quy tắc hữu ích là **tách cơ chế (mechanism) khỏi chính sách/ngữ nghĩa quyết định (policy or business decision)**. Tuy vậy, từ “policy” có hai nghĩa:

- **Platform/security policy:** quy định kỹ thuật hoặc quản trị chung như quyền tối thiểu, mã hóa, quota, vùng dữ liệu, kiểm soát thay đổi production. Nền tảng có thể **cưỡng chế** theo chính sách đã được các bên có thẩm quyền phê duyệt.
- **Business policy:** điều kiện giảm giá, thứ tự ưu tiên khách hàng, hạn mức giao dịch theo sản phẩm, quy tắc duyệt nghiệp vụ. Nhóm ứng dụng/domain thường **sở hữu** những quyết định này.

Đội nền tảng có thể cung cấp **cơ chế thực thi policy**, nhưng điều đó không tự biến họ thành chủ sở hữu **ý nghĩa nghiệp vụ** của mọi quy tắc.

## 3. Bản đồ trách nhiệm tổng quan

~~~mermaid
flowchart TB
    subgraph APP["Nhóm ứng dụng: quyết định theo domain"]
      DOMAIN["Business rules và domain model"]
      APPAPI["Application APIs và dữ liệu nghiệp vụ"]
      APPCODE["Code, tests, cấu hình chức năng"]
      APPREL["Service ownership và hành vi production"]
    end
    subgraph CONTRACT["Ranh giới tự phục vụ"]
      REQ["Template / Git / Portal / CLI"]
      PLATFORMAPI["Platform API: capability contracts"]
      POL["IAM, quota, policy, audit"]
    end
    subgraph PLATFORM["Nền tảng dùng chung: cơ chế kỹ thuật"]
      WF["Provisioning và deployment workflows"]
      RUNTIME["Runtime / CI-CD / IaC"]
      OBS["Logging, metrics, tracing primitives"]
      CAT["Service catalog, docs, metadata"]
    end
    APPCODE --> REQ
    APPAPI --> PLATFORMAPI
    REQ --> PLATFORMAPI
    PLATFORMAPI <--> POL
    PLATFORMAPI --> WF
    WF --> RUNTIME
    WF --> OBS
    WF --> CAT
    DOMAIN --> APPCODE
    APPREL -->|"quyết định phiên bản, cấu hình và rollback"| PLATFORMAPI
    OBS -. "tín hiệu vận hành" .-> APPREL
    CAT -. "owner và tài nguyên" .-> APPREL
~~~

Sơ đồ là **mô hình khái niệm**, không phải một kiến trúc triển khai bắt buộc. Có tổ chức dùng PaaS, có tổ chức dùng Kubernetes; có nơi platform vận hành CI/CD tập trung, có nơi application team vận hành pipeline trên hạ tầng do platform chuẩn hóa. Các cơ chế **tạo, cấp tài nguyên, deploy và quan sát** vẫn cần hợp đồng và ranh giới sở hữu rõ ràng.

## 4. So sánh theo lớp kiến trúc

| Lớp | Nền tảng thường cung cấp | Nhóm ứng dụng thường quyết định và sở hữu |
| --- | --- | --- |
| **Khởi tạo service** | Template, cấu trúc tối thiểu, CI mẫu, metadata và chuẩn repo. | Loại ứng dụng phù hợp, domain model, mã nguồn và các tính năng. |
| **Build & CI** | Pipeline building blocks, runner, quản lý artifact, scan và tiêu chuẩn chung. | Bộ kiểm thử nghiệp vụ, chất lượng code, dependency và cách giải quyết lỗi build. |
| **Deploy** | API/CI-CD/GitOps, chiến lược rollout được hỗ trợ, trạng thái và rollback mechanics. | Thời điểm phát hành, độ phù hợp thay đổi, feature flag và chấp nhận rủi ro nghiệp vụ. |
| **Compute/runtime** | Cluster/PaaS, network baseline, workload identity, autoscaling capability. | Sizing đề xuất, hành vi tải, timeout nghiệp vụ, giới hạn phục vụ và cách xử lý lỗi ứng dụng. |
| **Data services** | Cấp database/bucket/queue, backup primitives, secrets, quota và quyền. | Schema, chất lượng dữ liệu, migration, retention nghiệp vụ và dữ liệu nào được phép xử lý. |
| **Security** | IAM, policy as code, audit, secret storage, encryption và kiểm tra cơ bản. | Phân quyền người dùng cuối, kiểm tra nghiệp vụ, phân loại dữ liệu thực tế của service. |
| **Observability** | Telemetry pipeline, dashboard template, alerting framework. | Ngữ nghĩa SLI, cảnh báo nghiệp vụ, trace spans quan trọng và runbook đặc thù. |
| **Catalog** | Cơ chế quản lý service ID, owner, liên kết repo/deployment/resource. | Mô tả service, owner chính xác, dependency thực tế và thông tin vận hành. |
| **Reliability** | Mẫu health check, rollout safety, runtime SLO, cơ chế khôi phục. | SLO ứng dụng theo người dùng, ưu tiên sự cố, rủi ro nghiệp vụ và bản sửa phù hợp. |
| **Support** | Hỗ trợ capability dùng chung, trạng thái workflow và đường escalation. | Điều tra code, dữ liệu, API và những lỗi thuộc miền nghiệp vụ. |

Từ “thường” ở bảng quan trọng: quyền sở hữu thực tế phải được thỏa thuận theo loại dịch vụ, mô hình vận hành và tổ chức. Nếu đội hạ tầng quản trị database như một dịch vụ có quản lý, phần backup/patching có thể nằm ở họ; nếu một nhóm ứng dụng tự vận hành database đặc thù, trách nhiệm sẽ khác.

## 5. Cơ chế dùng chung và quy tắc nghiệp vụ: ví dụ phân rã

Một trường hợp dễ nhầm là **hàng đợi sự kiện (message queue)**. Platform có thể cung cấp queue, topic, quota, retry mechanics và dead-letter queue. Nhưng **ý nghĩa của một sự kiện** như OrderPaid hay RefundApproved, cách diễn giải và xử lý trùng lặp giao dịch thường thuộc domain.

| Nhu cầu | Platform capability | Application/domain responsibility |
| --- | --- | --- |
| Phát sự kiện | Provision topic, IAM producer, telemetry, retention plan. | Nội dung event, thời điểm phát, version schema theo domain, nghiệp vụ khi thất bại. |
| Tiêu thụ sự kiện | Consumer credentials, queue/stream runtime, retry/DLQ primitives. | Xử lý event đúng-nghĩa, idempotency nghiệp vụ, thứ tự xử lý và bù trừ giao dịch. |
| Lưu dữ liệu | PostgreSQL instance, backup, encryption, network và secret reference. | Bảng, khóa, migration, invariant nghiệp vụ và truy vấn. |
| API HTTP | Gateway/TLS/routing, rate-limit capability và logging mặc định. | Endpoint semantics, validation nghiệp vụ, authorization theo bản ghi. |
| Cache | Managed cache, quota và quan sát tài nguyên. | Dữ liệu nào cache, khóa cache, TTL theo tính đúng nghiệp vụ và invalidation. |
| Job chạy định kỳ | Scheduler/workload template, credentials và observability. | Quy tắc chọn dữ liệu, lịch nghiệp vụ, xử lý ngày lễ và tính đúng kết quả. |

### Ví dụ payment processing

Một nhóm thanh toán cần tính **tổng tiền cuối cùng** của một đơn hàng.

**Ứng viên platform:** công cụ build, runtime, database, khóa mã hóa, secret manager, API gateway và hệ thống event delivery.

**Không nên đưa vào platform dùng chung:** bảng giá theo khách hàng, quy tắc áp coupon, kiểm tra hạn mức hoàn tiền, điều kiện ghi nhận doanh thu, trạng thái nghiệp vụ của giao dịch.

Nếu nhiều sản phẩm thật sự chia sẻ cùng một domain thanh toán, tổ chức có thể xây **dịch vụ thanh toán dùng chung**. Nhưng dịch vụ đó là một **domain service** có owner và hợp đồng nghiệp vụ riêng, không tự động là một chức năng của IDP chỉ vì nhiều nhóm cùng sử dụng.

## 6. Domain service dùng chung không đồng nghĩa platform capability

Điểm dễ gây lẫn lộn: cả hai đều “dùng chung”, nhưng mục đích khác nhau.

| Tiêu chí | Platform capability | Shared domain service |
| --- | --- | --- |
| Người tiêu dùng | Developer, pipeline, nhóm vận hành hoặc workload. | Các ứng dụng cần một năng lực nghiệp vụ. |
| Kết quả | Tạo/vận hành phần mềm, tài nguyên và quy trình kỹ thuật. | Thực hiện hành vi nghiệp vụ như tính thuế hoặc kiểm tra tồn kho. |
| Ngôn ngữ hợp đồng | Service, environment, plan, deployment, resource, policy. | Order, payment, invoice, customer, inventory. |
| Người quyết định thay đổi | Platform product owner với hạ tầng/bảo mật/SRE và người dùng nội bộ. | Domain/product owner và các nhóm nghiệp vụ liên quan. |
| Chỉ số | Time to first deployment, provisioning success, DX, platform reliability. | Business correctness, conversion, xử lý đơn hàng, SLO của API nghiệp vụ. |

Ví dụ:

- **Cấp PostgreSQL có backup:** platform capability.
- **Cung cấp tính toán thuế cho nhiều ứng dụng:** domain service dùng chung.
- **Đăng nhập cho developer vào cloud:** thường là năng lực danh tính của nền tảng/IT.
- **Đăng nhập khách hàng vào ứng dụng thương mại:** thường thuộc năng lực sản phẩm hoặc một shared identity domain service được sở hữu rõ ràng.

Một nhóm có thể vận hành cả hai loại dịch vụ, nhưng không nên trộn backlog, contract và ownership đến mức không còn biết ai chịu trách nhiệm ý nghĩa nghiệp vụ.

## 7. Thiết kế ranh giới qua hợp đồng (contract)

Ranh giới bền vững không chỉ nằm trong sơ đồ team. Nó nằm ở **API và hợp đồng đầu vào/đầu ra**. Đội ứng dụng chỉ cần nêu **ý định kỹ thuật có thể khai báo**; platform kiểm tra và hiện thực theo những chính sách đã công bố.

### Một hợp đồng tự phục vụ hợp lý

~~~yaml
# Ví dụ minh họa; không phải chuẩn chung của một sản phẩm IDP.
apiVersion: platform.example.org/v1alpha1
kind: ServiceRequest
metadata:
  name: order-processing-api
spec:
  owner: team-orders
  workloadType: http-service
  environment: staging
  template:
    name: http-api
    version: "4"
  resources:
    database:
      engine: postgresql
      plan: small
    messageQueue:
      plan: standard
  observability:
    profile: default
~~~

Hợp đồng này **không yêu cầu platform hiểu thế nào là “đơn hàng hợp lệ”**. Nó chỉ truyền thông tin cần thiết để tạo workload, tài nguyên, quyền và telemetry cơ bản. Bản ghi cần lưu actor, owner, environment, request ID, policy decision và liên kết resource.

### Hợp đồng không nên trộn quy tắc nghiệp vụ

Ví dụ sau là dấu hiệu platform API đang bị kéo vào miền đơn hàng:

~~~yaml
# Ví dụ thiết kế KHÔNG nên đưa vào một API tạo service chung.
apiVersion: platform.example.org/v1alpha1
kind: ServiceRequest
metadata:
  name: order-processing-api
spec:
  environment: staging
  discountRule: "vip-customer-15-percent"
  refundApprovalThreshold: 5000000
  orderFulfillmentPolicy: "ship-after-payment"
~~~

Các trường về giảm giá, hoàn tiền và điều kiện giao hàng thuộc **ứng dụng hoặc domain service**. Platform API có thể truyền tham chiếu cấu hình chung mà không giải nghĩa business rule, nhưng không nên sở hữu schema chi tiết của mọi miền nghiệp vụ.

### Trả về kết quả rõ nhưng không chiếm quyền ứng dụng

Một API provisioning có thể trả:

~~~json
{
  "requestId": "req-demo-814",
  "status": "succeeded",
  "serviceId": "order-processing-api",
  "environment": "staging",
  "resources": {
    "databaseId": "pg-stg-814",
    "queueId": "mq-stg-814",
    "secretRef": "secret://team-orders/order-processing-api"
  },
  "links": {
    "catalog": "https://platform.example.org/catalog/order-processing-api",
    "deployment": "https://platform.example.org/deployments/dep-814"
  }
}
~~~

Các URL và định danh chỉ là ví dụ. Platform công bố **tài nguyên và trạng thái sử dụng được**; application team phát triển **mô hình dữ liệu, logic xử lý đơn hàng và API nghiệp vụ** trên những tài nguyên đó.

## 8. Abstraction: che bớt chi tiết, không che quyền quyết định quan trọng

Một IDP có thể che cụ thể tên cluster, namespace, module IaC, câu lệnh tạo secret hoặc pipeline nội bộ. Developer muốn “PostgreSQL staging plan small” chứ không nhất thiết phải nhớ provider API hoặc từng tham số Terraform.

Nhưng abstraction cần giữ lại **những thông tin thay đổi hành vi hoặc rủi ro ứng dụng**:

| Có thể được nền tảng chọn mặc định | Cần ứng dụng hiểu hoặc quyết định |
| --- | --- |
| Quy tắc đặt tên namespace và nhãn chi phí. | Mức tải và yêu cầu độ trễ của dịch vụ. |
| Cơ chế cấp workload identity mặc định. | Những external service hoặc dataset mà nghiệp vụ cần truy cập. |
| Cách gắn telemetry collector. | SLI nghiệp vụ và sự kiện nào cần quan sát. |
| Pipeline build/container registry phù hợp. | Cách chạy kiểm thử domain, migration và phát hành tính năng. |
| Cấu hình TLS và network baseline. | Khu vực lưu trữ dữ liệu bắt buộc, mức độ nhạy cảm, yêu cầu cô lập. |
| Profile backup mặc định của plan. | RPO/RTO theo tác động nghiệp vụ, lưu giữ/xóa dữ liệu theo quy định. |

**Abstraction tốt làm giảm quyết định không cần thiết**, không làm biến mất những quyết định mà ứng dụng phải chịu trách nhiệm.

### Paved road và escape hatch

**Golden path** nên tối ưu cho những workload phổ biến. Một batch job cần xử lý GPU hoặc một dịch vụ chịu yêu cầu cách ly đặc biệt có thể không phù hợp với template HTTP tiêu chuẩn.

Khi đó cần cơ chế **ngoại lệ có kiểm soát**: yêu cầu mở rộng plan, capability riêng, mô hình tự vận hành được giám sát hoặc đánh giá kiến trúc/bảo mật. Ép tất cả nhóm vào cùng một mẫu thường dẫn đến “đường ngầm” và cấu hình ngoài quản trị.

## 9. Cơ sở dữ liệu: platform sở hữu hạ tầng, ứng dụng sở hữu ý nghĩa dữ liệu

Ranh giới dữ liệu là nơi có rủi ro cao khi phân công sai.

| Hoạt động | Trách nhiệm thường thuộc platform/DB operations | Trách nhiệm thường thuộc application/domain |
| --- | --- | --- |
| Provision instance | Cấp máy/dịch vụ, network, backup, encryption, IAM, monitoring theo plan. | Khai báo nhu cầu, mức tải, vùng dữ liệu, owner và ràng buộc nghiệp vụ. |
| Thiết kế schema | Có thể cung cấp công cụ migration, quy tắc naming và an toàn thay đổi. | Bảng, khóa, quan hệ dữ liệu và tính đúng domain. |
| Migration | Cung cấp pipeline, cơ chế kiểm tra, thực thi và log. | Viết/kiểm thử migration, tính tương thích schema và khả năng rollback nghiệp vụ. |
| Backup/restore | Công cụ tạo backup, snapshot, phục hồi và kiểm tra định kỳ. | Xác định RPO/RTO phù hợp, xác nhận tính đúng dữ liệu sau phục hồi. |
| Data retention | Cung cấp TTL, policy engine, thao tác xóa/ẩn danh hóa khi có hợp đồng. | Phân loại dữ liệu, thời hạn lưu thực tế, quy tắc pháp lý/nghiệp vụ và xử lý yêu cầu dữ liệu. |
| Query performance | Theo dõi tài nguyên, thông số DB, cảnh báo, khuyến nghị. | Thiết kế truy vấn, index, transaction, truy cập dữ liệu và kiểm thử tải. |
| Xóa tài nguyên | Kiểm tra quyền, backup, dependency và vòng đời ở platform. | Xác nhận không còn dữ liệu cần giữ, các consumer và tác động nghiệp vụ. |

Nếu một developer yêu cầu backup 7 ngày nhưng quy trình nghiệp vụ đòi hỏi giữ hồ sơ dài hơn, platform không thể tự đoán nghĩa vụ dữ liệu. Ngược lại, nhóm ứng dụng cũng không nên tự vô hiệu hóa mã hóa hoặc backup để giảm chi phí khi các kiểm soát chung là bắt buộc.

### Trường hợp cơ sở dữ liệu dùng chung

Một database có thể phục vụ nhiều service hoặc team. **Owner tài nguyên**, **owner schema**, **consumer**, **quyền truy cập** và **người chấp thuận xóa** có thể khác nhau. Service catalog nên biểu diễn các quan hệ này; decommission workflow không được xóa database chỉ vì service tạo yêu cầu đầu tiên bị ngừng.

## 10. Bảo mật: guardrail chung và kiểm soát nghiệp vụ

Security cũng có hai lớp quyết định:

**Platform/shared security controls** bảo vệ hạ tầng và thao tác kỹ thuật: xác thực người gọi API, giới hạn quyền IAM, secrets manager, kiểm tra image, network policy, quota, audit, encryption, chính sách vùng dữ liệu.

**Application/domain security controls** bảo vệ hành vi của sản phẩm: người dùng cuối nào được xem đơn hàng, ai được hoàn tiền, khách hàng nào được truy cập hợp đồng, bản ghi nào bị che thông tin, một thao tác có hợp lệ theo trạng thái giao dịch không.

~~~mermaid
flowchart LR
    USER["Developer / Workload"]
    PAPI["Platform API"]
    IAM["IAM + policy + quota"]
    RUNTIME["Runtime / resource"]
    CLIENT["End-user"]
    APP["Application API"]
    DOMAIN["Business authorization + domain rules"]
    USER --> PAPI --> IAM --> RUNTIME
    CLIENT --> APP --> DOMAIN
    APP --> RUNTIME
~~~

Một lời gọi **“Tạo database staging”** cần được platform kiểm quyền theo team và môi trường. Một lời gọi **“Hoàn tiền cho khách hàng”** cần được ứng dụng/domain kiểm tra danh tính, vai trò nghiệp vụ, hạn mức, trạng thái giao dịch và bằng chứng. Không thể thay business authorization bằng quyền truy cập Kubernetes hoặc cloud IAM.

### Chỗ giao nhau cần hợp tác

- Platform cung cấp **workload identity** và kết nối tới hệ thống danh tính.
- Ứng dụng xác định **quyền dữ liệu và giao dịch** của người dùng cuối.
- Security team đặt tiêu chuẩn kiểm soát tối thiểu, phân loại dữ liệu và đánh giá ngoại lệ.
- Platform cưỡng chế control ở backend/IAM/runtime; application cưỡng chế kiểm tra domain trong API/logic của mình.

**Không nên cho rằng ẩn nút trong portal là đủ**: những chính sách quan trọng phải được cưỡng chế tại điểm có thẩm quyền.

## 11. Quan sát và độ tin cậy: primitive chung, SLO theo ngữ cảnh

IDP có thể cung cấp instrumentation mặc định, đường tới logs, metrics, traces, dashboard template, alert framework, health checks và rollout safety. Nhưng mục tiêu độ tin cậy thực tế phải bám vào **hành vi người dùng** của từng ứng dụng.

| Chủ đề | Nền tảng dùng chung | Nhóm ứng dụng/domain |
| --- | --- | --- |
| Telemetry | Collector, sampling policy cơ bản, lưu trữ, dashboard mẫu. | Business metrics, custom traces, nhãn domain, loại dữ liệu nhạy cảm cần loại khỏi logs. |
| Health | Readiness/liveness template, rollout gates, runtime telemetry. | Điều kiện sẵn sàng thực sự của ứng dụng, dependency nào quan trọng và khi nào không nên nhận traffic. |
| SLO | Công cụ tính SLI/SLO, alert routing, error-budget dashboard. | Chọn SLI/SLO từ nhu cầu người dùng và mức quan trọng của dịch vụ. |
| Incident | Catalog owner, on-call integration, runbook template, hạ tầng phục hồi. | Chẩn đoán code/business data, quyết định mitigation/rollback theo rủi ro sản phẩm. |
| Capacity | Resource plan, quota, autoscaling capability, báo cáo. | Performance profile, thử tải, dự báo tăng trưởng nghiệp vụ. |
| Platform SLO | Độ tin cậy provisioning API, workflow engine, catalog, CI/CD dùng chung. | Không mặc nhiên chịu trách nhiệm SLA của mọi dịch vụ chạy trên nền tảng. |

### Hai SLO khác nhau

Một IDP có thể đặt mục tiêu rằng **99,9% yêu cầu provisioning hợp lệ** được tiếp nhận đúng hợp đồng trong một cửa sổ nhất định. Một ứng dụng orders-api có thể đặt mục tiêu riêng về **tỷ lệ request đặt hàng thành công**. Hai SLO có tác động qua lại nhưng không thể thay thế nhau.

Khi platform API hoạt động bình thường mà orders-api trả lỗi tính toán giá, đó không phải bằng chứng platform đã thất bại. Ngược lại, orders-api có thể đang phục vụ request tốt trong khi workflow tạo service mới bị gián đoạn; khi ấy platform có vấn đề dù ứng dụng hiện tại vẫn ổn.

## 12. Ranh giới thay đổi trong vòng đời: tạo, triển khai, chạy, ngừng hoạt động

Một cách thực tế để phân định trách nhiệm là xem **ai quyết định, ai thực thi và ai chịu trách nhiệm** theo từng thời điểm.

~~~mermaid
sequenceDiagram
    actor Dev as Application Developer
    participant API as Platform API
    participant Pol as Platform Policy
    participant W as Platform Workflow
    participant Infra as CI-CD / IaC / Runtime
    participant Obs as Logs / Metrics / Catalog

    Dev->>API: Chọn template, owner và staging
    API->>Pol: Kiểm tra quyền, quota, môi trường
    alt Không hợp lệ
      Pol-->>API: Từ chối + lý do
      API-->>Dev: Cách sửa hoặc xin ngoại lệ
    else Được phép
      Pol-->>API: Cho phép
      API->>W: Tạo workflow run có request ID
      API-->>Dev: Accepted + trạng thái
      W->>Infra: Tạo repo, cấp resource và deploy
      Infra-->>W: Trạng thái theo bước
      W->>Obs: Đăng ký service, owner, dashboard
      W-->>API: Kết quả verified
      API-->>Dev: Repo, endpoint, resource và logs
      Dev->>Dev: Xây domain logic, test và quyết định release
      Dev->>API: Yêu cầu deploy version mới
      API->>Pol: Kiểm tra policy phát hành
      API->>W: Rollout version đã được duyệt
      W->>Infra: Triển khai và kiểm tra readiness
      Infra-->>W: Deployment healthy hoặc failed
      W-->>Dev: Status và đường phục hồi
    end
~~~

Trong mô hình này:

**Lúc tạo**, platform quyết định cơ chế khởi tạo và thực thi theo hợp đồng; application chọn đúng workload, owner và những tham số có ý nghĩa đối với dịch vụ.

**Lúc phát triển**, application sở hữu code, schema, kiểm thử domain và cách xử lý dữ liệu; platform hỗ trợ pipeline, môi trường, identity và các công cụ.

**Lúc triển khai**, application chịu trách nhiệm quyết định phát hành và ảnh hưởng sản phẩm; platform cung cấp cơ chế rollout/rollback và cưỡng chế guardrails chung.

**Lúc vận hành**, hai bên phối hợp theo nguyên nhân sự cố và hợp đồng hỗ trợ. Nếu lỗi code/logic, application dẫn dắt; nếu workflow cấp resource hoặc runtime dùng chung lỗi, platform dẫn dắt; SRE/security tham gia theo vai trò đã thỏa thuận.

**Lúc ngừng hoạt động**, application xác nhận tác động nghiệp vụ, dữ liệu cần giữ và consumer; platform cung cấp workflow thu hồi, kiểm tra dependency, backup, quyền và audit.

## 13. Một ma trận trách nhiệm để tránh “đẩy ticket”

Các chữ **C** (chủ trách nhiệm), **H** (hợp tác), **T** (thụ hưởng/sử dụng) trong bảng sau chỉ là ký hiệu giảng giải, không phải mẫu RACI bắt buộc. Với mỗi tổ chức phải phân công một owner thực sự theo từng capability và workload.

| Hoạt động | Application team | Platform team | SRE / Security |
| --- | --- | --- | --- |
| Thiết kế domain API và business rule | **C** | T | H khi liên quan yêu cầu tin cậy/bảo mật |
| Định nghĩa input/output của self-service capability | H | **C** | H |
| Cấp database theo plan chuẩn | T: khai báo nhu cầu, owner, dữ liệu | **C:** provisioning và hỗ trợ | H: backup, security, capacity |
| Quyết định schema và migration nghiệp vụ | **C** | H: cung cấp tooling | H khi rủi ro lớn |
| Cung cấp runtime và CI/CD dùng chung | T, đồng sở hữu kiểm thử ứng dụng | **C** theo hợp đồng | H |
| Định nghĩa SLO ứng dụng | **C** | H: dashboard và telemetry | H: phương pháp reliability |
| Sự cố platform API/runner/IaC chung | T: mô tả ảnh hưởng | **C** | H |
| Sự cố do tính sai giá/đơn hàng | **C** | H nếu lỗi có liên quan nền tảng | H |
| Chính sách bảo mật tối thiểu | Tuân thủ và cung cấp ngữ cảnh | C: tích hợp cơ chế thực thi | **C/H:** security định nghĩa control |
| Decommission service và dữ liệu | **C:** xác nhận nghiệp vụ và retention | **C:** thực thi workflow thu hồi kỹ thuật | H |

Những trường có nhiều chữ “C” phải được làm rõ bằng **loại trách nhiệm khác nhau**: application có trách nhiệm **quyết định nghiệp vụ**, platform chịu trách nhiệm **thực hiện an toàn thao tác kỹ thuật**. Cần ghi chúng thành câu cụ thể trong tài liệu, không chỉ dùng chữ viết tắt.

### Cách xác định trách nhiệm trong một sự cố

Ví dụ staging deploy của orders-api thất bại. Không nên mặc định “có Kubernetes nên platform phải xử lý” hoặc “code của ứng dụng nên application tự xử lý mọi thứ”.

Hãy xác định:

1. **Lỗi phát sinh ở đâu?** Pipeline runner, container registry, policy, image, runtime quota, health check hay logic ứng dụng?
2. **Ai sở hữu thành phần lỗi?** Runner dùng chung thuộc platform; migration và mã xử lý đơn hàng thuộc application.
3. **Ai có quyền khôi phục?** Có thể cần platform sửa quota và application sửa cấu hình hoặc rollback phiên bản.
4. **Ai giao tiếp với người bị ảnh hưởng?** Theo incident ownership, không phụ thuộc vào người đầu tiên nhận ticket.

Đội cùng điều tra khi chưa có dữ liệu, nhưng phân quyền xử lý theo **nguyên nhân**, không theo cảm giác rằng một loại công cụ “thuộc DevOps”.

## 14. Đánh giá một khả năng mới nên ở đâu

Khi đề xuất đưa một chức năng vào IDP, có thể dùng **bảy tiêu chí**:

| Tiêu chí | Câu hỏi | Tín hiệu nên đưa vào platform | Tín hiệu nên để ứng dụng/domain sở hữu |
| --- | --- | --- | --- |
| **Khả năng dùng lại** | Nhiều nhóm có cùng nhu cầu về cơ chế không? | Cùng loại provisioning, telemetry, rollout. | Chỉ một miền có quy tắc riêng. |
| **Phụ thuộc domain** | Có cần hiểu hành vi khách hàng để quyết định đúng không? | Không cần, chỉ cần metadata kỹ thuật. | Cần định nghĩa order/payment/fulfillment. |
| **Chuẩn hóa** | Có hợp đồng và giá trị mặc định đủ ổn định không? | Input/output, plan, quota, lỗi rõ. | Quyết định thường thay đổi theo chiến lược sản phẩm. |
| **Kinh tế quy mô** | Làm dùng chung giúp giảm tổng chi phí không? | Giảm nhiều pipeline/CLI/script trùng nhau. | Tập trung hóa tạo nhiều ngoại lệ hơn lợi ích. |
| **Rủi ro** | Có cần control chung được cưỡng chế? | IAM, audit, encryption, network baseline. | Quyết định chấp nhận giao dịch của khách hàng. |
| **Tốc độ thay đổi** | Tính năng được thay đổi đồng bộ hay độc lập? | Cơ chế chung có thể version và hỗ trợ. | Domain cần phát hành độc lập theo roadmap. |
| **Ownership vận hành** | Ai có đủ ngữ cảnh và khả năng hỗ trợ? | Platform có thể cam kết SLO, runbook và hỗ trợ. | Chỉ domain owner hiểu tính đúng của kết quả. |

### Sơ đồ ra quyết định tham khảo

~~~mermaid
flowchart TD
    NEED["Nhu cầu mới"]
    Q1{"Có đòi hỏi hiểu business rules?"}
    DOM["Application hoặc shared domain service sở hữu"]
    Q2{"Lặp lại ở nhiều team và chuẩn hóa được?"}
    APP["Application giữ; platform có thể cung cấp primitives"]
    Q3{"Có contract, owner, quota, policy và lifecycle rõ?"}
    READY["Xây platform capability có version và support"]
    DESIGN["Làm rõ contract + thử nghiệm trước khi mở rộng"]
    NEED --> Q1
    Q1 -->|"Có"| DOM
    Q1 -->|"Không, chủ yếu là cơ chế kỹ thuật"| Q2
    Q2 -->|"Không"| APP
    Q2 -->|"Có"| Q3
    Q3 -->|"Có"| READY
    Q3 -->|"Chưa"| DESIGN
~~~

Sơ đồ chỉ hỗ trợ thảo luận. Không phải chức năng nào có yếu tố domain cũng hoàn toàn loại khỏi platform: platform có thể cung cấp **điểm mở rộng (extension point)** hoặc framework để ứng dụng cắm logic riêng, nhưng owner domain vẫn kiểm soát ý nghĩa và kiểm thử của logic đó.

## 15. Thiết kế extension points thay vì tích lũy ngoại lệ

Một golden path tốt cung cấp **mặc định tốt và ít lựa chọn**, nhưng có điểm mở rộng cho những nhu cầu hợp lệ.

Ví dụ platform cung cấp deploy workflow chuẩn:

- Build và scan artifact.
- Kiểm tra service owner, environment, quota, policy.
- Triển khai theo chiến lược được hỗ trợ.
- Chờ readiness và gửi telemetry.
- Trả trạng thái cùng đường rollback.

Ứng dụng có thể cần chạy **database migration** trước rollout, kiểm tra **contract tests** với dịch vụ phụ thuộc hoặc chạy **business smoke tests** sau deploy.

Thay vì platform team viết logic migration theo từng domain, hãy cung cấp một **hook có hợp đồng**: command/image được khai báo, timeout, quyền hạn, đầu ra, retry policy, audit và điều kiện rollback. Application viết nội dung hook và chịu trách nhiệm tính đúng; platform quản lý cách chạy an toàn.

### Ví dụ manifest minh họa

~~~yaml
# Ví dụ giả định: application tự cung cấp logic smoke test.
apiVersion: platform.example.org/v1alpha1
kind: DeploymentRequest
metadata:
  name: order-processing-api
spec:
  serviceId: order-processing-api
  environment: staging
  artifactDigest: "sha256:0123456789abcdef"
  strategy: rolling
  checks:
    - type: standard-readiness
    - type: application-smoke-test
      command:
        - "./scripts/check-order-flow.sh"
      timeoutSeconds: 120
~~~

Đoạn code chỉ minh họa ý tưởng interface, không phải schema được hỗ trợ sẵn trong mọi IDP. Platform cần validate command/script và giới hạn quyền của bước mở rộng; application phải viết, review và kiểm thử smoke test. **Không nên chạy mã tùy ý với quyền quản trị cloud** chỉ vì nó được khai báo trong manifest.

### Version và tương thích

Khi template hoặc workflow nâng cấp, platform phải xem những service đã dùng version cũ có bị ảnh hưởng không. Những thay đổi như bỏ trường contract, thay semantics timeout hoặc yêu cầu quyền mới có thể làm hỏng nhiều ứng dụng. Cần có version, thông báo deprecation, thử nghiệm tương thích và đường migration.

## 16. Dấu hiệu nền tảng đã vượt ranh giới

| Dấu hiệu | Tác động | Điều chỉnh |
| --- | --- | --- |
| Platform API có trường discount, refund, shipping policy theo từng sản phẩm. | Core platform phụ thuộc vào business rule và roadmap domain. | Chuyển logic sang application/domain service; platform cung cấp primitives. |
| Mỗi yêu cầu thêm tính năng nghiệp vụ phải sửa template/backend chung. | Nút thắt phát hành và tăng rủi ro liên nhóm. | Cung cấp extension points, library hoặc capability đủ tổng quát. |
| Platform team quyết định migration schema mà không hiểu dữ liệu. | Rủi ro lỗi logic, mất dữ liệu hoặc tính tương thích. | App owner viết migration, platform cung cấp cơ chế chạy và kiểm soát. |
| Nền tảng sở hữu mọi alert sản phẩm và phải diễn giải từng chỉ số business. | Alert noise, không có người đủ ngữ cảnh xử lý. | Platform cung cấp observability; domain owner chọn tín hiệu và hành động. |
| Một bảng quy tắc chung chứa ngoại lệ tên của hàng chục service. | Coupling cao, không thể nâng cấp theo domain độc lập. | Định nghĩa profiles dùng chung và phần mở rộng có chủ. |
| Platform nhận mọi incident khi một ứng dụng chạy trên Kubernetes. | Đội nền tảng quá tải, trách nhiệm ứng dụng mờ. | Phân quyền điều tra theo nguyên nhân và runbook. |

### Dấu hiệu platform còn quá mỏng

| Dấu hiệu | Hệ quả | Khả năng nên chuẩn hóa |
| --- | --- | --- |
| Mỗi team tự viết pipeline gần giống nhau. | Lặp lại và khó áp chính sách mới. | Reusable CI templates và deployment capability. |
| Tạo staging database vẫn phải gửi nhiều ticket. | Chờ và thiếu trạng thái. | Self-service provisioning theo plan/quota. |
| Mọi service có cấu hình logging/health khác nhau. | Khó chẩn đoán và hỗ trợ. | Telemetry và health defaults. |
| Không biết ai sở hữu repository hoặc database. | Khó điều tra, tài nguyên mồ côi. | Service catalog và resource ownership metadata. |
| Quyền được cấp thủ công qua chat không có audit. | Rủi ro sai quyền và khó truy vết. | Identity, IAM và approval workflow được quản lý. |

Ranh giới tối ưu thường được khám phá **dần dần qua hành trình và dữ liệu sử dụng**, không chỉ bằng việc phân định trên giấy.

## 17. Đo tác động của ranh giới rõ ràng

Phân quyền trách nhiệm không chỉ để đẹp sơ đồ tổ chức; nó cần giúp developer **tự chủ hơn** mà không làm giảm an toàn hay khả năng vận hành.

| Góc đo | Chỉ số tham khảo | Điều cần hiểu |
| --- | --- | --- |
| **Self-service** | Tỷ lệ tạo service, provisioning, deploy hoàn thành không cần ticket thủ công. | Platform có giải quyết công việc lặp lại không? |
| **Time to first deployment** | p50/p90 thời gian từ yêu cầu hợp lệ đến deployment đầu tiên đạt tiêu chí. | Golden path có giảm thời gian chờ không? |
| **Application autonomy** | Số thay đổi domain có thể phát hành độc lập, số lần chờ platform cho tính năng nghiệp vụ. | Ranh giới có tạo coupling và bottleneck không? |
| **Platform support load** | Tỷ lệ ticket lặp, thời gian hỗ trợ và lỗi capability. | Đội platform có thời gian phát triển sản phẩm thay vì chỉ xử lý yêu cầu? |
| **Reliability** | API/workflow success rate, SLO của platform và service theo owner. | Cả hai lớp có được vận hành đúng cam kết? |
| **Guardrail compliance** | Resource có owner, IAM đúng, audit đầy đủ, quota/backup hợp lệ. | Self-service có giữ an toàn không? |
| **Cognitive load / DX** | Khảo sát mức dễ sử dụng, số công cụ/bước cần nhớ cho hành trình. | Developer có tập trung nhiều hơn vào domain không? |
| **Cost / resource lifecycle** | Tài nguyên mồ côi, chi phí không gắn owner, tỷ lệ thu hồi đúng. | Trách nhiệm tài nguyên có rõ không? |

Chỉ số cần được tính **theo loại hành trình và môi trường**. Ví dụ database staging tự phục vụ khác production có dữ liệu nhạy cảm; không nên coi phê duyệt bắt buộc là một sự cố trải nghiệm chỉ vì nó làm tăng thời gian.

### Hai phép đo bổ trợ

**Đo platform tốt:** một developer có thể khởi tạo service từ template, có database và deploy staging bằng API với thời gian chờ thấp và kết quả đúng chính sách.

**Đo application tự chủ:** cùng developer đó có thể thêm quy tắc xử lý đơn hàng, kiểm thử domain, triển khai và khôi phục bản phát hành **mà không phải yêu cầu platform team viết hoặc phê duyệt business logic**.

Nếu kết quả thứ nhất cải thiện nhưng kết quả thứ hai xấu đi, nền tảng có thể đang tạo phụ thuộc mới thay cho những phụ thuộc cũ.

## 18. Cách thiết lập ranh giới trong tổ chức

Một phương pháp thực hành gồm sáu bước:

1. **Chọn hành trình cụ thể.** Ví dụ “tạo HTTP service với PostgreSQL staging và triển khai phiên bản đầu tiên”.
2. **Tách quyết định kỹ thuật chung khỏi quyết định domain.** Ghi những bước cần hiểu nghiệp vụ và những bước có thể chuẩn hóa dựa trên metadata.
3. **Xác định ownership và source of truth.** Ai sở hữu service, database, deployment, IAM policy, schema dữ liệu, SLO và business rules?
4. **Thiết kế capability contract.** Chỉ đưa input kỹ thuật cần thiết vào platform API, định nghĩa output, trạng thái, lỗi, retry, policy, audit và lifecycle.
5. **Chọn extension points.** Để nhóm ứng dụng đưa logic đặc thù vào workflow qua interface có giới hạn, có version và có khả năng kiểm tra.
6. **Đo và điều chỉnh.** Theo dõi lead time, support load, số lần handoff, tỷ lệ tự phục vụ, độ tin cậy và mức độc lập phát hành của application.

### Bảng thỏa thuận tối thiểu

| Hạng mục | Câu hỏi phải được ghi rõ |
| --- | --- |
| **Capability owner** | Ai chịu trách nhiệm API, template, workflow và tính sẵn sàng? |
| **Service owner** | Ai chịu trách nhiệm logic, dữ liệu, SLO và tác động tới người dùng? |
| **Policy authority** | Ai định nghĩa guardrails và quyết định ngoại lệ? |
| **Input/output contract** | Developer khai báo gì; khi nào kết quả usable? |
| **Failure escalation** | Lỗi code, policy, runtime, cloud hoặc API được chuyển tới đâu? |
| **Change management** | Ai được thay contract; version cũ được hỗ trợ và nâng cấp thế nào? |
| **Decommission** | Ai xác nhận dữ liệu/dependency, ai thực hiện thu hồi và audit? |

Thỏa thuận trách nhiệm cần dễ tìm trong catalog, tài liệu capability và runbook. Nếu chỉ ghi trong sơ đồ tổ chức không được duy trì, khi xảy ra sự cố người dùng vẫn có thể bị chuyển qua lại.

## 19. Bài tập tình huống: một nền tảng bắt đầu ôm quá nhiều việc

Tổ chức A có một IDP cho sáu nhóm ứng dụng. Platform team xây template HTTP service, API cấp PostgreSQL và deploy staging khá tốt. Sau đó, để “chuẩn hóa mọi thứ”, họ thêm các tham số vào workflow tạo service:

- Hạn mức hoàn tiền cho nhóm thanh toán.
- Điều kiện xác nhận đơn hàng cho nhóm thương mại.
- Quy tắc phân loại khách hàng VIP.
- Lịch đối soát kế toán theo khu vực.

Mỗi khi đội nghiệp vụ thay đổi chính sách, platform team phải chỉnh API và redeploy workflow chung. Đồng thời, một số service vẫn tự tạo secret không theo chuẩn và phải yêu cầu SRE qua chat để bật dashboard.

**Yêu cầu:**

1. Phân loại các tính năng trên thành **platform capabilities**, **application/domain responsibilities** và **các vấn đề giao thoa**.
2. Giải thích vì sao tham số hoàn tiền/đối soát đặt trong API tạo service làm tăng coupling và rủi ro phát hành.
3. Thiết kế lại một yêu cầu tạo HTTP service chỉ có metadata kỹ thuật: owner, environment, template, plan, workload identity và observability.
4. Đề xuất extension point cho smoke test hoặc migration mà không yêu cầu platform team hiểu ngữ nghĩa nghiệp vụ.
5. Phân định trách nhiệm khi (a) provisioning PostgreSQL lỗi; (b) mã ứng dụng tính sai tiền; (c) token workload bị cấp quá quyền; (d) dashboard thiếu business metric quan trọng.
6. Chọn bốn chỉ số để chứng minh nền tảng bớt nhận ticket lặp và nhóm ứng dụng phát hành domain logic độc lập hơn.
7. Nêu trường hợp một **shared domain service** thực sự hợp lý, và giải thích vì sao nó vẫn không phải là chức năng core IDP.

**Tiêu chí đánh giá:** lời giải tốt chỉ ra **ai có ngữ cảnh ra quyết định**, **hợp đồng nào phải ổn định**, **cơ chế nào dùng chung**, **cách bảo vệ khỏi cấu hình nguy hiểm** và **ai chịu trách nhiệm vận hành sau khi tạo**.

## 20. Ghi nhớ

- **IDP** là sản phẩm nội bộ cung cấp service catalog, templates, golden paths, self-service API, guardrails và cơ chế vận hành; mục tiêu là giúp developer tập trung vào giá trị sản phẩm.
- **Nền tảng sở hữu cơ chế kỹ thuật dùng chung** như provisioning, runtime, deployment, identity, telemetry primitives và lifecycle trong phạm vi hợp đồng đã công bố.
- **Nhóm ứng dụng/domain sở hữu business logic** như quy tắc giao dịch, mô hình dữ liệu, semantics API, kiểm thử nghiệp vụ và quyết định sản phẩm.
- **Dịch vụ domain dùng chung không tự động là platform capability.** Cần phân biệt hợp đồng nghiệp vụ với hợp đồng kỹ thuật và owner tương ứng.
- **Abstraction tốt** che chi tiết không cần thiết nhưng giữ các lựa chọn tác động đến hành vi, bảo mật và độ tin cậy. Golden path có mặc định tốt và đường ngoại lệ rõ ràng.
- **Guardrails thuộc nhiều lớp**: nền tảng cưỡng chế quyền/quota/IaC, ứng dụng kiểm soát authorization và invariant nghiệp vụ; các bên phối hợp khi rủi ro giao nhau.
- **Ranh giới đúng có thể đo** qua tỷ lệ tự phục vụ, thời gian triển khai, mức độc lập thay đổi domain, độ tin cậy, support load và compliance.

**Câu hỏi tự ôn tập:** Nếu application team muốn thêm quy tắc “đơn hàng trên một ngưỡng tiền phải được phê duyệt” và đồng thời cần một PostgreSQL production mới, **đội nào nên sở hữu từng quyết định**, platform API phải nhận dữ liệu gì, những guardrails nào cần cưỡng chế và làm sao triển khai thay đổi mà không biến IDP thành nơi chứa business rules?
