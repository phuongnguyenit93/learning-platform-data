# Chọn lớp tích hợp tối thiểu đủ phục vụ thay vì tự xây lại mọi hệ thống

> **Chương:** Sản phẩm nền tảng  
> **Phạm vi:** Internal Developer Platform (IDP) trong Platform Engineering.  
> **Trọng tâm:** Thiết kế lớp tích hợp vừa đủ để lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai theo lộ trình chuẩn, đồng thời tận dụng hệ thống hiện có và duy trì chính sách bảo vệ, khả năng vận hành, đo lường trải nghiệm.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao IDP là **sản phẩm trải nghiệm và khả năng tự phục vụ**, không đồng nghĩa với việc tự xây lại Git, CI/CD, Kubernetes, IAM hay hệ thống observability.
2. Xác định đúng **ranh giới tích hợp** theo công việc nhà phát triển, kết quả mong đợi và điều kiện hỗ trợ của nền tảng.
3. So sánh các phương án: liên kết/hướng dẫn, plugin, template, gọi API, workflow orchestration, adapter chuyên biệt và xây dịch vụ mới.
4. Thiết kế lớp tích hợp mỏng với hợp đồng yêu cầu, kiểm tra quyền, trạng thái bất đồng bộ, xử lý lỗi, idempotency và dấu vết kiểm toán.
5. Phân chia trách nhiệm giữa portal/CLI/API, control plane của IDP và các hệ thống chuyên trách bên dưới.
6. Đánh giá chi phí, độ phức tạp, rủi ro, sự phụ thuộc nhà cung cấp và phạm vi lỗi trước khi quyết định xây hay tái sử dụng.
7. Chọn lát cắt kỹ thuật tối thiểu để đưa một **golden path** hoạt động từ đầu đến cuối và có thể đo giá trị với người dùng.
8. Xác định trường hợp cần thêm lớp tích hợp và trường hợp cố tình **không** tạo abstraction mới.

## 1. Tại sao IDP thường bị xây quá mức?

Một tổ chức đã có hệ thống quản lý source code, CI/CD, Infrastructure as Code (IaC), quản lý định danh, cloud hoặc Kubernetes, lưu trữ secret và quan sát hệ thống. Khi xây Internal Developer Platform, nhóm nền tảng có thể bị cuốn vào việc tạo thêm:

- Một pipeline engine mới dù tổ chức đã có CI/CD đủ tốt.
- Một hệ thống quản lý tài nguyên mới lưu trạng thái riêng thay vì dùng cloud API/IaC và cơ chế reconciliation có sẵn.
- Một cơ chế quản lý danh tính hoặc phân quyền riêng, không đồng bộ với hệ thống nguồn.
- Một dashboard log, metrics, traces riêng thay vì liên kết đến công cụ quan sát đang vận hành.
- Một service catalog trùng dữ liệu với CMDB, Git repository hoặc nguồn metadata đã được tổ chức quản trị.
- Một cấu hình template quá tổng quát, cuối cùng trở thành ngôn ngữ lập trình thứ hai mà ít ai hiểu được.

Những thành phần này tạo thêm mã nguồn, quyền truy cập, sự cố, dữ liệu, bản nâng cấp và người trực vận hành. Nhu cầu của lập trình viên ban đầu có thể đơn giản hơn nhiều: **tôi muốn tạo dịch vụ mới theo chuẩn, có môi trường, pipeline, owner, log và cách xử lý lỗi mà không phải biết từng hệ thống phía sau**.

Một IDP tốt giải quyết khoảng cách giữa **mục đích công việc** và **các hệ thống chuyên trách**. Chỉ đầu tư thêm lớp mới ở những chỗ thiếu khả năng thiết yếu hoặc thiếu tích hợp để hoàn tất công việc.

### 1.1. Định nghĩa “lớp tích hợp tối thiểu đủ phục vụ”

Đây là tập nhỏ nhất các giao diện, cơ chế điều phối, chính sách và bằng chứng trạng thái cần để người dùng hoàn tất **một công việc cụ thể** qua những khả năng hiện hữu.

“Tối thiểu” không có nghĩa cắt bỏ kiểm soát bắt buộc. Với một hành trình tự cấp tài nguyên, tối thiểu **vẫn có thể** cần xác thực, phân quyền, quota, audit, chủ sở hữu, trạng thái bất đồng bộ và cách thu hồi. Ngược lại, không nhất thiết cần một portal hoàn chỉnh, một workflow engine mới hoặc một cơ sở dữ liệu trạng thái nếu các hệ thống hiện có đã đáp ứng hợp đồng trải nghiệm.

**Nguyên tắc kiểm tra:** Nếu bỏ thành phần đang định xây đi, người dùng có còn hoàn tất công việc một cách an toàn, có thể hỗ trợ và kiểm chứng kết quả không? Nếu có, hãy nghiêm túc xem xét chưa xây nó.

### 1.2. Phân biệt “có hệ thống” với “có khả năng người dùng cần”

| Hệ thống đang có | Hệ thống vốn làm tốt | Khoảng trống IDP có thể bổ sung |
| --- | --- | --- |
| Git hosting | Repository, version, pull request, quyền theo repo | Khởi tạo repo đúng template và owner, đưa thông tin vào catalog |
| CI/CD | Chạy build, test, release workflow | Cung cấp pipeline mẫu, tham số hóa môi trường, trả trạng thái dễ hiểu |
| IaC engine | Tạo/cập nhật tài nguyên theo cấu hình khai báo | Cho người dùng yêu cầu cấu hình hợp lệ, kiểm soát quota và theo dõi tiến trình |
| Kubernetes/cloud | Lập lịch workload, quản lý hạ tầng, tài nguyên | Giới hạn lựa chọn, áp mặc định an toàn, tra cứu resource theo team |
| IAM/SSO | Danh tính, xác thực, vai trò và chính sách quyền | Ánh xạ quyền hành động self-service tới chính sách đã có |
| Secret manager | Lưu trữ và cung cấp secret có kiểm soát | Trả secret reference, không phát tán giá trị bí mật qua portal/API |
| Observability platform | Thu thập, tìm kiếm telemetry, alert | Tạo dashboard/link/runbook theo template, liên kết với dịch vụ |
| Service catalog | Danh mục component, metadata, owner và liên kết | Bổ sung hành động tạo/mở rộng dịch vụ, giữ metadata đồng bộ |

Bảng này định hướng đánh giá; một công cụ cụ thể có thể đã có chính những khả năng tích hợp đó. Khi đó nên dùng tính năng gốc của công cụ trước khi tạo lớp riêng.

## 2. Xuất phát từ công việc, không từ sơ đồ công nghệ

Chủ đề của sản phẩm nền tảng là **nhà phát triển cần làm gì**, chứ không phải “IDP phải có bao nhiêu microservice”.

Hãy lấy một Jobs to Be Done (JTBD):

> Khi bắt đầu triển khai một dịch vụ HTTP mới, tôi muốn tự tạo repository, cấu hình build/deploy, xin môi trường dev và xem dashboard vận hành theo một lộ trình rõ ràng, để có bản triển khai thử đầu tiên mà không cần gửi nhiều ticket.

Trước khi thiết kế tích hợp, ghi:

| Câu hỏi | Ví dụ |
| --- | --- |
| Người dùng đủ điều kiện? | Nhóm ứng dụng đã onboarding, có quyền tạo dịch vụ HTTP dev/test |
| Kết quả hoàn tất? | Repo có owner, pipeline chạy, deployment thành công, đường xem log hoạt động |
| Điều kiện bắt buộc? | Quota, IAM, policy image, nhãn chi phí, audit, runtime được hỗ trợ |
| Hệ thống sẵn có? | Git hosting, CI/CD engine, IaC modules, cluster, telemetry platform |
| Đang thiếu gì? | Điểm bắt đầu thống nhất, thông số hợp lệ, phối hợp bước và trạng thái |
| Giới hạn? | Chưa hỗ trợ production hoặc workload stateful |
| Thành công được đo? | Tỷ lệ hoàn tất self-service, p75 từ bắt đầu đến deploy thử, lỗi theo bước |

Mô tả này làm lộ ra phần cần tích hợp: **khởi tạo có tham số, gọi các API có sẵn, truyền định danh tài nguyên, ghi metadata, hiển thị trạng thái, đưa lỗi trở về người dùng**. Chưa có bằng chứng phải xây lại hệ thống build hoặc scheduler.

### 2.1. Mô hình từ mục đích đến hiện thực

~~~mermaid
flowchart TD
    A["JTBD: Tạo dịch vụ HTTP chạy trên dev"] --> B["Hợp đồng kết quả + phạm vi"]
    B --> C["Chọn golden path"]
    C --> D["Template mã nguồn / pipeline"]
    C --> E["Cấp môi trường và quyền"]
    C --> F["Đăng ký catalog + dashboard"]
    D --> G["Git + CI/CD hiện có"]
    E --> H["IaC + IAM + cloud hiện có"]
    F --> I["Catalog + observability hiện có"]
    G --> J["Dịch vụ sẵn sàng + bằng chứng"]
    H --> J
    I --> J
~~~

Mỗi mũi tên là điểm cần quyết định: gọi trực tiếp hệ thống bên dưới có đủ không, có cần điều phối, cần lưu thông tin gì và ai chịu trách nhiệm khi thất bại?

## 3. Năm mức tích hợp từ nhẹ đến nặng

Không phải hành động nào cũng cần xây một backend mới. Hãy thử mức ít tốn kém nhất đáp ứng công việc, chính sách và khả năng hỗ trợ.

| Mức | Cách làm | Phù hợp khi | Điều chưa giải quyết |
| --- | --- | --- | --- |
| **1. Hướng dẫn / deep link** | Trang tác vụ dẫn đến công cụ đang có | Người dùng đã có quyền; thao tác đơn giản, ít tham số | Không thống nhất trạng thái giữa các bước |
| **2. Template / plugin / cấu hình** | Mẫu repo, mẫu pipeline, form hoặc plugin chuẩn | Lỗi do lặp cấu hình; công cụ gốc có chức năng đủ tốt | Workflow liên hệ nhiều hệ thống còn rời rạc |
| **3. Gọi API có kiểm soát** | Form/CLI gọi API hiện có qua cơ chế ủy quyền phù hợp | Một hành động có kết quả rõ, ít bước và API đã ổn định | Theo dõi tác vụ kéo dài, rollback nhiều bước |
| **4. Điều phối workflow mỏng** | Điều phối vài thao tác API, kiểm tra policy, trạng thái, bù trừ | Công việc có nhiều bước, phụ thuộc và failure modes | Tăng trách nhiệm vận hành orchestration |
| **5. Xây năng lực mới** | Tạo service hoặc control plane riêng khi thiếu năng lực cốt lõi | Công cụ hiện có không đáp ứng điều kiện bắt buộc hoặc nhiều use case | Chi phí dài hạn, migration, on-call, an toàn |

Càng xuống dưới, chi phí kiểm thử, tích hợp, bảo trì và độ phức tạp càng tăng. Không có quy tắc “luôn chọn mức 1”: một quy trình xử lý quyền hoặc tài nguyên kéo dài phải có giám sát và tính nhất quán có thể cần mức 4.

### 3.1. Ví dụ để tránh xây quá tay

**Nhu cầu:** Khi có incident, người trực muốn mở ngay dashboard của dịch vụ. Nếu catalog có owner và dashboard URL đáng tin cậy, giải pháp có thể chỉ là **một liên kết hành động** trên trang dịch vụ. Chưa cần xây hệ thống tổng hợp metric riêng.

**Nhu cầu:** Khởi tạo repo mới với cấu trúc chuẩn. Nếu Git provider có template repository, API tạo repo và webhook, chỉ cần template, một form nhập metadata và bước đăng ký catalog. Không cần xây một source control service.

**Nhu cầu:** Cấp PostgreSQL dev/test có quota, policy và provisioning bất đồng bộ qua nhiều bước. Có thể cần workflow orchestration, nhưng phần tạo database vẫn nên dựa trên managed service/IaC có sẵn.

### 3.2. Dấu hiệu phải tăng mức tích hợp

Tăng mức độ tích hợp khi có bằng chứng như:

- Người dùng phải chuyển qua nhiều hệ thống và truyền ID/tham số thủ công.
- Các bước có thứ tự, thất bại một phần và cần retry/cleanup.
- Quyền hành động phải được kiểm soát nhất quán ở portal, CLI và API.
- Người dùng cần trạng thái xuyên suốt để biết **công việc đã hoàn tất chưa**.
- Một số chính sách phải áp dụng trước khi gọi công cụ bên dưới.
- Thiếu dấu kiểm toán, owner hoặc đối chiếu trạng thái gây rủi ro vận hành.
- Một lớp dùng lại được có thể giảm đáng kể công sức của nhiều hành trình.

Tăng mức tích hợp vì muốn “kiến trúc trông đầy đủ” không phải lý do đủ mạnh.

## 4. Kiến trúc tham chiếu cho lớp tích hợp mỏng

Một thiết kế thực tế nên phân biệt ba mặt phẳng: **trải nghiệm người dùng**, **quyết định/điều phối**, **thực thi chuyên trách**.

~~~mermaid
flowchart TB
    subgraph UX["Giao diện sản phẩm IDP"]
      P["Portal / Software template"]
      C["CLI / Self-service API client"]
      D["Tài liệu / Service catalog"]
    end
    subgraph IDP["Lớp tích hợp IDP vừa đủ"]
      A["Authn/Authz + kiểm tra điều kiện"]
      B["Hợp đồng request + validation"]
      W["Workflow / status / audit"]
      M["Adapter tích hợp khi cần"]
    end
    subgraph SYSTEMS["Các hệ thống chuyên trách"]
      G["Git / Repository"]
      X["CI/CD / GitOps"]
      I["IaC / Cloud / Kubernetes"]
      S["IAM / Secrets"]
      O["Catalog / Observability"]
    end
    P --> B
    C --> B
    D --> P
    B --> A
    A --> W
    W --> M
    M --> G
    M --> X
    M --> I
    M --> S
    M --> O
~~~

Đây là **sơ đồ khái niệm**, không buộc triển khai từng ô thành một microservice. Với MVP, một plugin portal và một workflow đã có có thể đủ. Ở quy mô lớn, một số thành phần có thể độc lập vì nhu cầu độ tin cậy hoặc an toàn.

### 4.1. Mỗi lớp sở hữu điều gì?

| Lớp | Nên sở hữu | Không nên tự nhiên sở hữu |
| --- | --- | --- |
| Portal/CLI | Tìm chức năng, nhập tham số, hướng dẫn, theo dõi và giải thích kết quả | Logic phê duyệt/quyền chỉ nằm ở client |
| IDP integration | Hợp đồng self-service, xác thực đầu vào, kiểm tra policy, điều phối, audit, trạng thái theo job | Tự thay thế scheduler, repo manager, metric store |
| Adapter | Chuyển ý định sang API/manifest/cấu hình của công cụ chuyên trách | Một business domain model hoàn toàn mới không có người dùng |
| Công cụ chuyên trách | Thực thi công việc chuyên môn, lưu trạng thái nguồn phù hợp | Trải nghiệm hợp nhất toàn bộ golden path nếu đó không phải trách nhiệm của nó |

Nguyên tắc sở hữu dữ liệu: **giữ một nguồn dữ liệu đáng tin cậy cho mỗi loại trạng thái**. IDP có thể lưu ID tác vụ và tham chiếu nhưng không nhất thiết sao chép toàn bộ manifest hạ tầng, build log và biểu đồ telemetry.

### 4.2. “Lớp mỏng” không đo bằng số dòng code

Một plugin chỉ vài trăm dòng nhưng nhúng toàn bộ credential quản trị và không có audit có thể rủi ro hơn một workflow service lớn hơn với kiểm tra quyền đúng. Ngược lại, một hệ thống hàng chục service để bọc vài API đơn giản có thể làm giảm khả năng bảo trì.

Thước đo phù hợp hơn là:

- Số trách nhiệm mới phải vận hành.
- Số nguồn trạng thái và cơ chế đồng bộ mới.
- Số đường cấp quyền, secret và ranh giới tin cậy mới.
- Khả năng thay đổi công cụ phía dưới mà vẫn giữ kết quả người dùng.
- Độ khó sửa lỗi, khôi phục, nâng cấp và chuyển giao.
- Giá trị được chứng minh so với chi phí duy trì.

## 5. Ranh giới xây, mua, tái sử dụng và tích hợp

Mỗi nhóm nền tảng cần một **ma trận năng lực hiện có** trước khi xây. Kết quả có thể là giữ nguyên, cấu hình thêm, tích hợp, mở rộng hoặc thay thế có kế hoạch.

| Nhu cầu của người dùng | Ưu tiên xem xét trước | Khi nào cân nhắc tự xây? |
| --- | --- | --- |
| Tạo repository từ cấu trúc chuẩn | Template repository, API của Git provider | Provider không hỗ trợ quy tắc bắt buộc, cách hiện có không an toàn hoặc không mở rộng được |
| Chạy build, test và deploy | Pipeline template và CI/CD hiện có | Thiếu khả năng thiết yếu, không thể bổ sung qua plugin/action và có chứng cứ rõ |
| Cấp namespace | API Kubernetes / IaC module qua workflow | Cần một contract self-service điều phối và kiểm soát policy trên nhiều hệ thống |
| Quản lý secret | Secret manager và workload identity | Chỉ xây lớp mapping quyền/tham chiếu; rất hiếm khi nên xây kho secret mới |
| Tìm metadata dịch vụ | Catalog, Git metadata, CMDB đang có | Không có nguồn tin cậy cho đối tượng cần quản lý; thay thế có kế hoạch |
| Xem log và metric | Deep link hoặc embedding từ observability | Dữ liệu/định danh cần hợp nhất mà công cụ hiện tại không hỗ trợ |
| Yêu cầu tài nguyên nhiều bước | Workflow engine hiện có, job controller | Chưa có engine đáp ứng trạng thái/retry/reconciliation cần thiết |
| Quản lý định danh | SSO và IAM hiện có | Xây policy mapping hoặc entitlement workflow, không xây lại hệ thống xác thực |

### 5.1. Ma trận quyết định tích hợp

Với mỗi candidate, đánh giá ít nhất:

1. **Mức phù hợp với job:** Công cụ hiện có đã giúp đạt kết quả chưa?
2. **Độ chính xác của ranh giới quyền:** Có thể ủy quyền theo người dùng/nhóm, môi trường và tài nguyên không?
3. **Khả năng quan sát:** Có trạng thái, mã lỗi, event và audit đầy đủ không?
4. **Hợp đồng kỹ thuật:** API/SDK ổn định, version, hạn mức, retry, phân trang và webhook có rõ không?
5. **Chi phí duy trì:** Adapter hoặc wrapper cần cập nhật thế nào khi công cụ đổi?
6. **Độ tin cậy:** Dependency có SLO phù hợp; khi lỗi có đường khôi phục không?
7. **Độ linh hoạt:** Có nhu cầu thực sự phải đổi công cụ hay hỗ trợ nhiều provider không?
8. **Khả năng nghiệm thu:** Có kiểm tra tự động và pilot để chứng minh hành trình hoàn tất không?

Một bản quyết định tốt ghi lại phương án đã cân nhắc, lý do chọn, giả định cần theo dõi và điều kiện xem xét lại.

### 5.2. Tối giản abstraction để tránh khóa vào lớp tự tạo

Abstraction hữu ích khi ổn định theo nhu cầu người dùng. Ví dụ API ở mức ý định:

- “Tạo môi trường dev tiêu chuẩn cho dịch vụ A”.
- “Triển khai phiên bản B vào môi trường test”.
- “Cấp PostgreSQL dev/test trong quota”.
- “Tra cứu owner, dashboard và runbook của dịch vụ C”.

Những hành động này ổn định hơn tên job của CI/CD engine hoặc ID của cloud resource. Tuy nhiên, đừng tạo giao diện tổng quát “Cấp mọi loại resource trên mọi cloud bằng một JSON tùy ý” khi chưa có nhu cầu và cách quản lý các khác biệt.

**Đặt abstraction tại phần người dùng cần ổn định.** Không cố xóa khác biệt thật về backup, loại dữ liệu, consistency, quota, IAM hoặc chi phí chỉ vì muốn một form giống nhau.

## 6. Thiết kế hợp đồng ở cấp hành động của người dùng

Một lớp tích hợp mỏng vẫn cần hợp đồng rõ ràng. Với mỗi self-service action, tối thiểu cần trả lời:

| Thành phần | Câu hỏi |
| --- | --- |
| Intent | Người dùng muốn hoàn thành công việc gì? |
| Eligibility | Ai được gọi, trong môi trường và điều kiện nào? |
| Inputs | Thông tin tối thiểu cần nhập là gì; có thể lấy từ catalog không? |
| Validation | Kiểm tra kiểu, tên, owner, quota, policy và phụ thuộc ra sao? |
| Outputs | Có request ID, resource ID, trạng thái và liên kết đến kết quả không? |
| Completion | Khi nào gọi là READY / DEPLOYED / FAILED? |
| Retry | Thử lại có tạo trùng tài nguyên không? |
| Error | Trả về mã lỗi gì, người dùng có thể sửa thế nào? |
| Audit | Ai yêu cầu, phê duyệt, sửa, hủy và truy cập gì? |
| Lifecycle | Có cập nhật, hủy, xóa, gia hạn và thu hồi không? |
| Support | Owner, runbook, kênh báo sự cố và thời hạn hỗ trợ? |

### 6.1. Đừng đồng nhất trạng thái HTTP với kết quả công việc

Ví dụ thiết kế API giả định:

~~~http
POST /v1/developer-services
Idempotency-Key: team-orders-order-api-dev-v1
Content-Type: application/json

{
  "templateId": "http-service",
  "name": "order-api",
  "owner": "team-orders",
  "environment": "dev",
  "runtime": "java"
}
~~~

Nếu hành trình gồm tạo repository, cấp namespace và triển khai, nó sẽ chạy bất đồng bộ:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/requests/req-17
Content-Type: application/json

{
  "requestId": "req-17",
  "state": "PENDING",
  "statusUrl": "/v1/requests/req-17"
}
~~~

Phản hồi 202 chỉ có nghĩa **hệ thống chấp nhận yêu cầu để xử lý**. Trạng thái hoàn tất phải có bằng chứng, chẳng hạn pipeline chạy thành công và deployment đã healthy.

~~~json
{
  "requestId": "req-17",
  "state": "READY",
  "service": "order-api",
  "owner": "team-orders",
  "repositoryUrl": "https://git.example.org/team-orders/order-api",
  "environment": "dev",
  "deploymentUrl": "https://cd.example.org/apps/order-api-dev",
  "catalogUrl": "https://developer.example.org/catalog/order-api",
  "observabilityUrl": "https://observe.example.org/d/order-api"
}
~~~

Các endpoint và payload trên minh họa thiết kế, **không phải API của một sản phẩm hiện hữu**.

### 6.2. Hợp đồng lỗi phải hỗ trợ hành động

Thay vì “Something went wrong”, người dùng cần hiểu bước nào bị chặn và cách xử lý:

~~~json
{
  "requestId": "req-17",
  "state": "FAILED",
  "failedStep": "provision-namespace",
  "error": {
    "code": "QUOTA_EXCEEDED",
    "message": "Project da vuot quota CPU cho environment dev",
    "action": "Giam cau hinh hoac yeu cau tang quota",
    "documentationUrl": "https://docs.example.org/platform/quotas"
  },
  "completedSteps": [
    "create-repository",
    "register-service"
  ]
}
~~~

Trả trạng thái của các phần đã tạo giúp người dùng và đội hỗ trợ biết có cần cleanup hoặc retry. Tuy nhiên, **không đưa secrets, dữ liệu nhạy cảm hoặc stack trace nội bộ** vào lỗi hiển thị công khai.

## 7. Điều phối workflow: đủ để hoàn thành, không dựng engine thứ hai

Với hành trình nhiều bước, IDP có thể cần điều phối:

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant IDP as IDP API / Workflow
    participant Git as Git Provider
    participant Infra as IaC / Cloud
    participant CD as CI/CD
    participant Cat as Service Catalog
    Dev->>IDP: Yêu cầu tạo dịch vụ HTTP
    IDP->>IDP: Xác thực, quyền, quota, chính sách
    IDP-->>Dev: Request ID + trạng thái PENDING
    IDP->>Git: Tạo repo từ template
    Git-->>IDP: Repository ID
    IDP->>Infra: Cấp namespace theo manifest
    Infra-->>IDP: Namespace READY
    IDP->>CD: Khởi chạy pipeline
    CD-->>IDP: Deploy thành công
    IDP->>Cat: Đăng ký dịch vụ và owner
    Cat-->>IDP: Catalog entry
    IDP-->>Dev: READY + các liên kết
~~~

Đây là luồng đơn giản để học cách thiết kế; một triển khai thực tế cần định nghĩa lại thứ tự và điểm rollback theo dependency. Ví dụ catalog entry có thể tạo sớm với trạng thái onboarding để theo dõi tiến trình, sau đó chuyển thành active khi dịch vụ sẵn sàng.

### 7.1. Trước khi tự làm workflow orchestrator, kiểm tra những gì đã có

Các lựa chọn hiện có có thể gồm:

- Workflow của CI/CD engine.
- Automation/job controller của nền tảng.
- Hệ thống IaC pipeline theo pull request.
- Event-driven function hoặc workflow service do tổ chức đang vận hành.
- Khả năng orchestration tích hợp sẵn trong developer portal.

Đánh giá công cụ sẵn có có hỗ trợ **durable execution, retry, timeout, state, authorization, audit, rollback/compensation, quan sát và version** ở mức cần thiết không. Nếu đã đủ, không cần tạo engine mới.

### 7.2. Lỗi một phần phải có quyết định rõ

Giả sử repository tạo thành công nhưng namespace bị từ chối vì quota. Có hai lựa chọn hợp lệ:

- **Giữ artifact có kiểm soát:** Đánh dấu service là onboarding/failed, chỉ rõ namespace chưa được cấp, cho phép chỉnh quota và resume. Phù hợp khi repository hữu ích và tạo lại gây mất dữ liệu.
- **Compensate (bù trừ):** Xóa các artifact được tạo trong yêu cầu nếu an toàn, được phép và không có dữ liệu người dùng; trả thông tin rõ về kết quả cleanup.

Không áp dụng rollback xóa repository một cách mù quáng khi người dùng đã đẩy code vào. Workflow đa hệ thống thường không có transaction ACID chung; cần thiết kế các bước bù trừ dựa trên tác động và ownership thực tế.

### 7.3. Các tính chất vận hành tối thiểu

| Tính chất | Mục đích | Cách đáp ứng thường gặp |
| --- | --- | --- |
| Idempotency | Retry không tạo trùng | Key theo yêu cầu, ghi mapping request-resource |
| Retry có giới hạn | Vượt qua lỗi tạm thời | Backoff, phân biệt lỗi có thể retry, giới hạn lần |
| Timeout và trạng thái kẹt | Không để request treo vô hạn | Deadline, trạng thái timeout và alert |
| Reconciliation | Đối chiếu trạng thái dự kiến/thực tế | Kiểm tra trạng thái từ provider, sửa lệch khi an toàn |
| Step-level visibility | Biết khâu gây lỗi | Event theo bước, ID hệ thống phụ thuộc |
| Audit | Truy vết người và thay đổi | Actor, action, policy decision, resource reference |
| Cleanup / deprovision | Không tạo tài nguyên mồ côi | Owner, TTL, finalizer hoặc workflow thu hồi phù hợp |
| Rate limiting / quota | Kiểm soát tải và chi phí | Policy nhất quán, backpressure, tránh bão retry |

Một workflow service tự viết phải gánh tất cả những trách nhiệm này; đây là cơ sở quan trọng khi đánh giá có nên xây riêng hay dùng công cụ sẵn có.

## 8. Ranh giới dữ liệu và nguồn sự thật

Mỗi bản sao dữ liệu tạo ra nguy cơ sai lệch. Một IDP thường cần hiển thị hoặc liên kết trạng thái từ nhiều hệ thống nhưng không cần sở hữu toàn bộ dữ liệu của chúng.

| Thông tin | Nguồn sự thật gợi ý | IDP nên làm |
| --- | --- | --- |
| Repository và lịch sử mã nguồn | Git provider | Lưu ref, URL, trạng thái tạo repo |
| Build/deploy run | CI/CD hoặc GitOps engine | Lưu run ID, liên kết và tình trạng tổng hợp |
| Hạ tầng và resource thực tế | Cloud/Kubernetes/IaC state theo quy trình của tổ chức | Tham chiếu resource ID và reconcile |
| Danh tính và nhóm | IAM/SSO | Kiểm tra quyền, không tự giữ password |
| Secret | Secret manager | Lưu secret reference, không lưu giá trị |
| Owner và metadata dịch vụ | Service catalog hoặc nguồn quản lý ownership được chỉ định | Đồng bộ đúng chiều, báo dữ liệu thiếu/sai |
| Metric, log, trace | Observability platform | Deep link, chuẩn hóa tên/label liên quan |
| Request và orchestration state | Workflow engine đã chọn | Tra cứu request ID, bước, lỗi và thời hạn |

**Nguồn sự thật cần được xác định theo từng loại dữ liệu**, không phải luôn theo một công cụ duy nhất. Nếu cần cache hoặc tìm kiếm, công bố dữ liệu có thể trễ bao lâu và xử lý khi cache khác nguồn thế nào.

### 8.1. Khi nào cần lưu state trong lớp tích hợp?

Nên lưu những gì không thể dựng lại an toàn từ provider, chẳng hạn:

- Request ID và idempotency key.
- Người tạo yêu cầu, quyền đã kiểm tra và version hợp đồng.
- Bản đồ quan hệ giữa các artifact sinh ra từ một hành trình.
- Trạng thái từng bước để resume hoặc bù trừ.
- Event kiểm toán và kết quả cuối cùng.
- Thời điểm hết hạn để cảnh báo và thu hồi.

Chỉ lưu khi có mục đích rõ ràng; tránh sao chép toàn bộ repository, manifest, log và metric vào database IDP. Mỗi bản sao sẽ cần lưu trữ, bảo mật, đồng bộ, retention và quy trình xóa.

## 9. Chính sách bảo vệ phải nằm ở ranh giới thực thi đáng tin

Một portal có thể ẩn nút “Deploy production”, nhưng nếu CLI hoặc API phía dưới vẫn cấp quyền tương đương thì đó không phải kiểm soát an toàn.

Các nguyên tắc:

1. **Xác thực bằng hệ thống chung:** SSO, OIDC hoặc cơ chế hiện có; không tạo thêm tài khoản và mật khẩu riêng nếu không có lý do.
2. **Ủy quyền theo hành động và phạm vi:** Nhóm nào có quyền tạo tài nguyên gì, trên environment nào, trong quota nào?
3. **Kiểm tra chính sách phía server và tại điểm thực thi:** Không tin dữ liệu do client gửi; policy phía provider cần là lớp bảo vệ cuối khi khả thi.
4. **Dùng danh tính có quyền tối thiểu:** Tách quyền của IDP cho từng thao tác; tránh token quản trị cluster chung cho mọi yêu cầu.
5. **Không phân phối secret theo đường trả lời thông thường:** Ưu tiên secret reference hoặc workload identity.
6. **Audit xuyên hệ thống:** Biết người yêu cầu, policy được đánh giá, hành động thực thi và tài nguyên chịu ảnh hưởng.
7. **Xử lý ngoại lệ có vòng đời:** Người duyệt, lý do, scope, thời hạn và rà soát định kỳ.

### 9.1. Sơ đồ điểm kiểm soát

~~~mermaid
flowchart LR
    U["Developer / CLI / Portal"] --> I["IDP API"]
    I --> V["Validate input + authz + quota"]
    V --> W["Approved workflow"]
    W --> P["Provider policy enforcement"]
    P --> R["Resource"]
    V -->|Không hợp lệ| E["Lỗi rõ + cách khắc phục"]
    P -->|Từ chối| E
    W --> A["Audit + status"]
    P --> A
~~~

Nếu buộc phải dùng service account mạnh để gọi công cụ chuyên trách, cần giới hạn phạm vi, kiểm tra quyền ở ranh giới đáng tin, ghi dấu kiểm toán và cân nhắc cách provider hỗ trợ impersonation hoặc ủy quyền theo người dùng. Không truyền quyền admin thông qua dữ liệu từ form của người dùng.

### 9.2. Guardrail có thể giúp tích hợp đơn giản hơn

Một workflow chỉ hỗ trợ vài mẫu đã phê duyệt đôi khi an toàn và dễ vận hành hơn một API có tham số tùy ý. Ví dụ offering “PostgreSQL dev/test” cho phép chọn ba kích thước instance, quota cố định và TTL; backend có thể dùng module IaC sẵn có.

Giới hạn có chủ ý giúp thu hẹp tập trường hợp phải kiểm thử, hỗ trợ và bảo trì. Khi nhu cầu đủ lớn, mở rộng offering có kiểm soát thay vì để người dùng nhập manifest bất kỳ.

## 10. Thiết kế adapter đủ mỏng và có thể thay thế

Một adapter tốt dịch **hợp đồng sản phẩm** sang **cách gọi provider**. Nó không cần phơi bày mọi tùy chọn của provider cho người dùng.

Ví dụ tên hàm ở mức ý định:

~~~text
requestDevelopmentEnvironment(service, owner, size, expiresAt)
getProvisioningStatus(requestId)
deprovisionEnvironment(resourceId, reason)
~~~

Bên dưới có thể gọi một IaC pipeline hoặc API cloud. Điểm hợp đồng cần ổn định là đầu vào được phép, định nghĩa thành công và lỗi, owner, quota, vòng đời.

### 10.1. Adapter có trách nhiệm nào?

- Chuyển đổi dữ liệu đầu vào và gắn context đã xác thực.
- Gọi API/SDK hoặc tạo pull request theo cơ chế tổ chức hỗ trợ.
- Ánh xạ trạng thái và lỗi provider thành mã lỗi sản phẩm nhất quán.
- Xử lý rate limit, timeout, retry có giới hạn.
- Trả về reference thay vì sao chép toàn bộ dữ liệu.
- Cung cấp telemetry và correlation ID để tra cứu hai phía.
- Phiên bản hóa khi API provider thay đổi.

### 10.2. Những việc adapter không nên âm thầm làm

- Bỏ qua policy để request thành công.
- Biến lỗi provider thành “success” khi tài nguyên chưa READY.
- Tự tạo secret hoặc tài khoản mà không có owner và kiểm soát.
- Che giấu sự khác biệt thực sự giữa hệ thống production với dev/test.
- Duy trì một bản sao trạng thái không có reconciliation.
- Áp logic nghiệp vụ riêng cho từng nhóm mà không được biểu diễn trong hợp đồng, làm hành vi khó đoán.

### 10.3. Ví dụ contract TypeScript minh họa

~~~typescript
type EnvironmentRequest = {
  serviceId: string;
  ownerTeam: string;
  environment: "dev" | "test";
  size: "small" | "medium";
  expiresAt: string;
};

type ProvisioningResult =
  | { state: "PENDING" | "PROVISIONING"; requestId: string }
  | { state: "READY"; requestId: string; resourceId: string }
  | { state: "FAILED"; requestId: string; code: string; retryable: boolean };

interface EnvironmentProvider {
  request(input: EnvironmentRequest, idempotencyKey: string):
    Promise<ProvisioningResult>;
  getStatus(requestId: string): Promise<ProvisioningResult>;
}
~~~

Đây là giao diện minh họa, chưa đủ cho production: một hệ thống thật phải xác thực context trên server, xử lý trạng thái thu hồi/hủy, version, authorization và cấu hình các giới hạn. Điểm chính là consumer của capability không bị buộc biết API Terraform, Kubernetes hay cloud provider cụ thể.

### 10.4. Đừng thiết kế nhiều adapter khi chỉ có một provider

“Vendor agnostic” nghe hấp dẫn nhưng có chi phí. Nếu tổ chức chỉ vận hành một provider và không có kế hoạch chuyển đổi, hãy xây hợp đồng **theo nhu cầu hiện tại** và giữ adapter đủ tách biệt để thay thế khi cần. Không nhất thiết lập tức viết nhiều implementation giả hoặc một mô hình tổng quát không kiểm chứng.

Khi có hai provider thực với ngữ nghĩa khác nhau, nên kiểm tra riêng những gì không thể trừu tượng hóa: backup, consistency, network, identity, lifecycle, SLO và chi phí. Hợp đồng không nên hứa một mức bảo đảm mà provider yếu hơn không thực hiện được.

## 11. Giữ trải nghiệm thống nhất trên portal, CLI và API

Cùng một khả năng có thể được người dùng truy cập theo ba cách:

| Giao diện | Phù hợp với ai / việc gì | Cần nhất quán |
| --- | --- | --- |
| Portal | Onboarding, khám phá, chọn offering, theo dõi | Quyền, phạm vi, dữ liệu tham số, lỗi và trạng thái |
| CLI | Lập trình viên thao tác lặp lại hoặc cần automation cục bộ | Contract, validation, idempotency và cách lấy status |
| API | Automation từ CI/CD hoặc ứng dụng nội bộ | Quyền và hạn mức như portal, audit và version |

Không nên nhân ba phần logic kiểm soát. Portal và CLI có thể là **client của cùng contract**, trong khi backend sử dụng chính sách chung. Nếu công cụ gốc đã có policy enforcement đáng tin, IDP có thể tái dùng, miễn không tạo đường bỏ qua chính sách.

### 11.1. Service catalog là nơi tìm hành động, không phải kho dữ liệu thứ hai

Một bản ghi “order-api” trong service catalog có thể hiển thị:

- Repository và pipeline hiện có.
- Owner và môi trường.
- Dashboard, runbook và các phụ thuộc.
- Những hành động phù hợp: “Triển khai dev”, “Cấp database test”, “Xem lịch sử thay đổi”, “Yêu cầu tăng quota”.

Khi bấm hành động, IDP chuyển metadata có thể tin cậy sang workflow rồi kiểm tra lại quyền theo context. Không cần tạo bản sao thứ hai của service catalog chỉ để đặt các nút thao tác.

## 12. Tính chi phí toàn vòng đời của lớp tích hợp

Một adapter nhỏ hôm nay có thể trở thành gánh nặng lâu dài nếu phải theo dõi API changes, cấp quyền, xử lý sự cố, phát hành, lưu state và migration.

Dùng mô hình tổng chi phí sở hữu (Total Cost of Ownership — TCO) cho một kỳ đánh giá:

\[
TCO_H =
C_{\text{khám phá}}+
C_{\text{xây}}+
C_{\text{tích hợp}}+
C_{\text{bảo trì},H}+
C_{\text{vận hành},H}+
C_{\text{hỗ trợ},H}+
C_{\text{hạ tầng},H}+
C_{\text{thay đổi},H}
\]

Trong đó \(H\) là kỳ đánh giá (ví dụ 12 hoặc 24 tháng); các khoản phải cùng đơn vị hoặc được quy đổi có căn cứ.

| Phương án | Chi phí ban đầu | Trách nhiệm dài hạn | Rủi ro chính |
| --- | --- | --- | --- |
| Deep link + tài liệu | Thấp | Giữ link, quyền và tài liệu chính xác | Hành trình rời rạc |
| Template + plugin | Thấp đến vừa | Version template, CI/CD, metadata | Drift, lỗi nâng cấp, thiếu lifecycle |
| Adapter API | Vừa | API version, error handling, authz, support | Trạng thái sai lệch, lock-in |
| Orchestration dùng workflow có sẵn | Vừa đến cao | Workflow state, retry, cleanup, vận hành | Lỗi nhiều bước, dependency |
| Workflow engine/control plane tự xây | Cao | Durable execution, state store, SLO, incident, migration | Phức tạp, nhân đôi năng lực sẵn có |

Những mô tả chi phí là tương đối, không phải giá thị trường hoặc quy luật cố định. Việc dùng dịch vụ có sẵn cũng có phí license, giới hạn API và rủi ro phụ thuộc; đánh giá theo nhu cầu thực.

### 12.1. Bài toán “có đáng tạo wrapper mới không?”

Giả sử người dùng cần xem log của dịch vụ. Một deep link từ catalog sang observability mất 2 person-day xây và trung bình 0,5 person-day/tháng duy trì. Một dashboard tổng hợp tùy biến mất 25 person-day xây và 3 person-day/tháng duy trì, chưa tính hạ tầng.

TCO lao động 12 tháng (dữ liệu minh họa):

| Phương án | Xây | Duy trì 12 tháng | Tổng |
| --- | ---: | ---: | ---: |
| Catalog deep link | 2 ngày | 6 ngày | 8 person-day |
| Dashboard tự xây | 25 ngày | 36 ngày | 61 person-day |

Chênh lệch là **53 person-day** trong kịch bản, nhưng không đủ kết luận deep link luôn tốt hơn. Nếu khảo sát chứng minh người dùng phải ghép dữ liệu từ nhiều nguồn mà công cụ hiện có không thể cung cấp, dashboard có thể có tác động xứng đáng. Khi chưa có bằng chứng, bắt đầu từ deep link là lựa chọn giảm rủi ro.

### 12.2. Chi phí ẩn của “một UI hợp nhất”

Mỗi màn hình tùy biến có thể kéo theo:

- Thiết kế permission model và data masking.
- Kết nối API, cache, đồng bộ và retention.
- Trình bày loading, failure, empty state, pagination.
- Kiểm thử chức năng và khả năng truy cập.
- Theo dõi API version, thay đổi schema và sửa lỗi.
- Tài liệu, đào tạo, hỗ trợ và on-call khi người dùng phụ thuộc.

Một trang nhiều tính năng không tự tạo giá trị hơn một liên kết đúng tới công cụ chuyên trách.

## 13. Ra quyết định với ma trận “giá trị tăng thêm / chi phí thêm”

Để tránh tranh luận theo sở thích kiến trúc, hãy liệt kê phương án và mức giá trị tăng thêm sau mỗi mức tích hợp.

Ví dụ giả định: “Giúp nhóm tạo HTTP service có repository, namespace, pipeline và dashboard”.

| Phương án | Người dùng đạt được gì? | Điểm nghẽn còn lại | Công sức tương đối | Kết luận ban đầu |
| --- | --- | --- | --- | --- |
| Trang hướng dẫn + liên kết | Biết công cụ và thứ tự các bước | Nhập lại thông tin, nhiều ticket | Thấp | Hữu ích cho discovery, chưa đủ tự phục vụ |
| Template + action tạo repo | Có source và pipeline chuẩn | Namespace vẫn thủ công | Thấp–vừa | Có thể làm lát đầu |
| Template + workflow namespace có quota | Có repo, môi trường, triển khai thử và trạng thái | Chưa hỗ trợ production | Vừa | Đủ cho golden path dev/test đầu tiên |
| Portal + control plane tổng quát cho mọi workload | Phạm vi rộng dự kiến | Rất nhiều ngoại lệ, vận hành khó | Rất cao | Chưa có bằng chứng cần ngay |
| Thay thế CI/CD/IaC và observability | Có thể kiểm soát mọi thứ nếu làm được | Rủi ro chuyển đổi và chi phí rất lớn | Rất cao | Không có lý do từ JTBD hiện tại |

Nên chọn phương án đầu tiên **đạt được điều kiện thành công cuối hành trình cùng các guardrail**, rồi theo dõi trường hợp chưa được phục vụ để mở rộng khi có bằng chứng.

### 13.1. Bảng đánh giá có trọng số đơn giản

Có thể chấm từng phương án theo thang 1–5 cho các tiêu chí:

- Giá trị thêm so với cách làm hiện tại.
- Khả năng hoàn tất end-to-end.
- Tính an toàn và khả năng quan sát.
- Độ tin cậy của dữ liệu nhu cầu.
- Chi phí xây và duy trì (điểm cao khi chi phí thấp).
- Khả năng tận dụng năng lực đã vận hành.
- Rủi ro thay đổi và gánh nặng on-call (điểm cao khi rủi ro thấp).

Bảng điểm giúp trao đổi minh bạch; **không** được dùng để hợp thức hóa bypass policy hoặc loại trừ một kiểm soát bảo mật bắt buộc. Cần ghi lại giả định và người quyết định.

## 14. Ví dụ xuyên suốt: Golden path tạo dịch vụ HTTP bằng tích hợp tối thiểu

**Bối cảnh giả định:** Công ty Lam Sơn có Git provider, CI/CD, Kubernetes, IaC modules, SSO, service catalog và hệ thống giám sát đang chạy ổn định. Mỗi tháng có khoảng 25 yêu cầu tạo dịch vụ mới; đa số là HTTP stateless trên dev/test. Hiện developer gửi hai ticket và copy một pipeline từ repo cũ.

Nhóm platform định xây portal với hệ thống workflow, trình quản lý repository, dashboard riêng và abstraction cloud tổng quát. Sau khi quan sát journey, họ định nghĩa mục tiêu hẹp hơn:

> Developer thuộc nhóm đã onboarding có thể tạo HTTP service tiêu chuẩn với repository, pipeline, namespace dev, metadata owner và đường quan sát, triển khai bản thử đầu tiên mà không cần platform team thao tác thủ công.

### 14.1. Phân tích khoảng trống

| Bước | Cái có sẵn | Thiếu gì? | Cách tích hợp nhỏ nhất |
| --- | --- | --- | --- |
| Tìm lộ trình | Docs và service catalog | Không biết template phù hợp | Một trang task + tiêu chí chọn |
| Tạo mã nguồn | Git provider + template repo | Nhập tên/owner, đăng ký metadata | Template action gọi API Git |
| Cấp namespace | IaC module + Kubernetes | Self-service authz, quota, status | Workflow IaC có API được bọc mỏng |
| CI/CD | Engine + pipeline mẫu | Biến môi trường/namespace thống nhất | Template pipeline và tham số đầu vào |
| Tạo deployment đầu tiên | CD engine | Kích hoạt, kiểm tra kết quả | Trigger và link run, status callback |
| Tìm log/metric | Observability | Link đúng service | Nhãn thống nhất và deep link |
| Quản trị dịch vụ | Catalog có API | Entry thiếu owner/links | Đăng ký metadata tự động |

### 14.2. Hợp đồng đầu vào chỉ yêu cầu điều thật sự cần

~~~yaml
# Cấu hình minh họa, không phải schema của một IDP cụ thể
apiVersion: developer.example.org/v1
kind: CreateHttpServiceRequest
metadata:
  name: order-api
spec:
  owner: team-orders
  runtime: java
  targetEnvironment: dev
  resources:
    size: small
  observability:
    preset: standard
~~~

Những giá trị như runtime, size và environment được chọn trong tập đã hỗ trợ. Namespace, pipeline, labels, quota, chính sách network và dashboard URL nên được tạo hoặc suy ra theo quy tắc; không bắt người dùng khai báo những thông số nền tảng đã có thể quyết định an toàn.

### 14.3. Các bước workflow tối thiểu

1. Xác thực người dùng theo SSO và xác nhận thuộc nhóm có quyền.
2. Kiểm tra tên dịch vụ chưa trùng, owner hợp lệ, runtime và quota phù hợp.
3. Gọi template action/API của Git để tạo repo và metadata cần thiết.
4. Kích hoạt module IaC qua workflow được hỗ trợ để tạo namespace và quyền.
5. Kết nối pipeline mẫu, chạy build và deploy thử trên dev.
6. Đăng ký/cập nhật service catalog cùng owner, repo, môi trường và các liên kết.
7. Trả trạng thái READY khi có bằng chứng đã deploy thành công; nếu lỗi, hiện bước thất bại, nguyên nhân, cách retry và artifact đã tạo.
8. Gắn thời hạn/cách dọn tài nguyên phát triển theo chính sách của tổ chức.

Nhóm có thể triển khai bằng plugin và workflow của công cụ hiện có. Không cần lập tức xây một workflow engine tự phát triển.

### 14.4. Ranh giới hỗ trợ

**Trong phạm vi thử nghiệm:** HTTP stateless, runtime được duyệt, môi trường dev, quota nhỏ, nhóm đã onboarding. **Ngoài phạm vi:** production, workload stateful, cấu hình mạng đặc biệt, dữ liệu cần kiểm soát bổ sung. Các trường hợp ngoài phạm vi có kênh xem xét với owner và thời gian phản hồi kỳ vọng, không âm thầm bỏ guardrail.

### 14.5. Lợi ích và chỉ số minh họa

Giả sử trong pilot có 20 hành trình đủ điều kiện. 16 hành trình được bắt đầu qua IDP, 14 hành trình hoàn tất mà không cần thao tác thủ công của platform team.

- **Adoption trong scope:** 16 / 20 = **80%**.
- **Tỷ lệ hoàn tất trên số hành trình bắt đầu qua IDP:** 14 / 16 = **87,5%**.
- **Tỷ lệ toàn bộ nhu cầu đủ điều kiện được giải quyết self-service:** 14 / 20 = **70%**.

Ba chỉ số đo các góc độ khác nhau; không gọi 87,5% là “toàn bộ nhu cầu đã được phục vụ”. Theo dõi thêm p75 thời gian từ lúc người dùng bắt đầu đến deploy đầu tiên, ticket còn phát sinh, lỗi policy, tài nguyên không có owner và TCO của lớp tích hợp.

Một pilot đạt tỷ lệ hoàn tất cao nhưng mất nhiều thời gian do bước cấp namespace chưa ổn định nên ưu tiên sửa workflow/telemetry trước khi mở rộng sang nhiều cloud hoặc runtime.

## 15. Khi nào một lớp tích hợp tối thiểu trở nên quá mỏng?

Quá mỏng cũng gây thất bại. Những trường hợp dưới đây cho thấy cần bổ sung chức năng:

| Triệu chứng | Vì sao chưa đủ? | Phần tích hợp cần bổ sung |
| --- | --- | --- |
| Portal chỉ mở link đến IaC, người dùng phải chờ ticket | Chưa hoàn tất job self-service | Workflow cấp tài nguyên với quyền và quota |
| API trả 200/202 nhưng người dùng không biết tài nguyên đã sẵn sàng | Thiếu hợp đồng kết quả | Trạng thái request, ready check, liên kết theo dõi |
| Workflow tạo được ba artifact nhưng không có cleanup khi lỗi | Rủi ro tài nguyên mồ côi | Idempotency, state, compensation/reconciliation |
| Nút bấm kiểm tra quyền ở UI nhưng API gốc vẫn cho mọi người gọi | Bypass policy | Authz tại boundary và provider |
| Metadata owner bị copy sang hai nguồn rồi lệch nhau | Không xác định nguồn sự thật | Đồng bộ và ownership rõ |
| CLI và portal áp quy tắc khác nhau | Tạo cách dùng không nhất quán | Contract và policy chung |
| Người dùng không biết ai hỗ trợ capability | Không có trách nhiệm vận hành | Owner, docs, runbook, kênh escalation |
| API provider thay đổi liên tục làm hỏng template | Dependency chưa được quản trị | Adapter đủ ổn định, version, contract tests |

**Mỏng có chủ đích** nghĩa là bỏ phần không cần; vẫn bảo đảm độ đầy đủ của hành trình và trách nhiệm đã hứa.

## 16. Các anti-pattern đáng nhận diện

### 16.1. “Portal là sản phẩm hoàn chỉnh”

Một portal đẹp với rất nhiều plugin nhưng mỗi thao tác lại đẩy người dùng sang ticket hoặc script khác tạo ra lớp giao diện mới chứ chưa tạo self-service thực sự. Hãy đo tỷ lệ hoàn tất công việc từ đầu đến cuối.

### 16.2. “Nền tảng mới phải thay thế công cụ cũ”

Tự xây lại CI/CD, secret manager hoặc monitoring thường làm tăng chi phí và yêu cầu kỹ thuật vượt khỏi nhu cầu ban đầu. Chỉ cân nhắc thay thế khi có khoảng trống chức năng hoặc rủi ro được xác minh và đã tính chi phí chuyển đổi.

### 16.3. “Mọi thứ đi qua một API chung”

Một API trừu tượng hóa tất cả resource của mọi cloud thường phải phơi bày rất nhiều trường hợp đặc biệt; người dùng vẫn phải biết chi tiết provider hoặc bị giới hạn theo mức năng lực thấp nhất. Hãy dùng offering có phạm vi rõ, abstraction theo job.

### 16.4. “Đăng ký trạng thái của mọi hệ thống vào một database lớn”

Sao chép Git, IaC state, Kubernetes state, pipeline run, log và metric vào IDP tạo bài toán đồng bộ, quyền và lưu trữ. Lưu reference, idempotency và orchestration state cần thiết; tra cứu phần còn lại từ nguồn đã được quản lý.

### 16.5. “Gọi API là xong”

Provisioning có thể thất bại sau khi request được chấp nhận. Thiếu trạng thái, retry, cleanup hoặc thông báo lỗi sẽ đẩy gánh nặng từ ticket sang xử lý sự cố. Định nghĩa thành công ở đầu ra dùng được.

### 16.6. “Quản lý quyền ở form”

Ẩn lựa chọn trong portal không phải an ninh. Cần kiểm tra quyền ở server và hệ thống thực thi đáng tin; không dùng chung token quản trị không kiểm soát cho mọi người dùng.

### 16.7. “Thiết kế tương lai cho mọi trường hợp”

Xây adapter cho ba cloud chưa dùng, plugin cho 12 runtime chưa có người dùng hoặc control plane tổng quát ngay từ MVP là gánh nặng. Hãy giữ khả năng thay đổi thiết kế nhưng chỉ hiện thực các trường hợp đã có bằng chứng.

### 16.8. “Tích hợp chỉ là viết connector, không cần owner”

Mỗi adapter và workflow thêm dependency. Nếu không có owner, runbook, SLO, quy trình nâng cấp và kiểm thử, một lỗi API bên dưới có thể làm dừng nhiều golden path mà không ai nhận trách nhiệm.

## 17. Triển khai từng bước và đo giá trị

Một quá trình phù hợp với sản phẩm nền tảng:

| Giai đoạn | Việc cần làm | Điều kiện chuyển tiếp |
| --- | --- | --- |
| **1. Khám phá** | Chọn JTBD, đo baseline, xem công cụ/capability đang có | Xác định được chỗ thiếu giá trị, phạm vi và người dùng |
| **2. Thiết kế ranh giới** | Viết capability contract, liệt kê phương án nhẹ đến nặng | Có quyết định kiến trúc và rủi ro được chấp nhận |
| **3. Tạo lát dọc MVP** | Kết hợp template, API và workflow vừa đủ cho một golden path | Người dùng thật hoàn tất end-to-end |
| **4. Gắn vận hành** | IAM, policy, audit, idempotency, status, runbook, SLI | Lỗi được nhìn thấy, kiểm soát và xử lý được |
| **5. Pilot** | Thử với nhóm đủ điều kiện, đo journey, chi phí và hỗ trợ | Outcome cải thiện, guardrail ổn định |
| **6. Mở rộng chọn lọc** | Sửa ma sát trước, thêm runtime/provider khi có nhu cầu | TCO và gánh nặng vận hành vẫn chấp nhận được |
| **7. Quản lý vòng đời** | Version, deprecation, migration, dọn state và adapter cũ | Không có phụ thuộc bị bỏ rơi |

### 17.1. Bộ đo đúng cho lớp tích hợp

| Chỉ số | Câu hỏi | Lưu ý |
| --- | --- | --- |
| Tỷ lệ hoàn tất self-service | Người dùng đủ điều kiện có hoàn tất job mà không nhờ người khác không? | Mẫu số là hành trình phù hợp scope |
| p75 thời gian đến kết quả | Từ lúc bắt đầu đến trạng thái sử dụng được mất bao lâu? | Không chỉ đo thời gian engine chạy |
| Tỷ lệ lỗi theo bước | Adapter/điều phối nào là nút thắt? | Phân biệt validation, provider, policy, user |
| Ticket hỗ trợ trên mỗi 100 yêu cầu | Lớp tích hợp có giảm yêu cầu thủ công không? | Điều tra nguyên nhân và nhóm người dùng |
| Tài nguyên không có owner/TTL | Có tăng rủi ro sau self-service không? | Guardrail vận hành |
| Chi phí duy trì theo workflow | Có tốn nhiều thời gian fix/release/on-call không? | Tính cả lỗi công cụ bên dưới và adapter |
| Tỷ lệ khám phá đúng capability | Người dùng có biết bắt đầu ở đâu không? | Tìm sai hoặc bỏ dở là tín hiệu UX |
| Độ chính xác metadata và liên kết | Catalog có giúp tìm owner/runbook đúng không? | Nguồn sự thật và freshness |

### 17.2. Thiết kế sự kiện telemetry

Ví dụ một sự kiện có cấu trúc:

~~~json
{
  "event": "developer_journey_completed",
  "journey": "create_http_service_dev",
  "offeringVersion": "1",
  "requestId": "req-17",
  "team": "team-orders",
  "eligible": true,
  "usedSelfService": true,
  "completedWithoutManualHelp": true,
  "durationSeconds": 1320,
  "failedSteps": 0
}
~~~

Trong hệ thống thực tế cần áp chính sách dữ liệu và retention; không đưa secret, PII không cần thiết hoặc payload nhạy cảm vào telemetry. Có thể tách event bắt đầu, kết thúc, thất bại và bước xử lý để phân tích funnel.

## 18. Bài tập thực hành: chọn lớp tích hợp cho bốn nhu cầu

Một công ty có các hệ thống:

- Git hosting với API tạo repository từ template.
- CI/CD engine với pipeline template và trigger API.
- Kubernetes/IaC modules cho dev/test.
- SSO/IAM, secret manager và policy engine đang dùng chung.
- Service catalog có owner, repository link và dashboard URL; metadata đôi khi thiếu.
- Observability platform có dashboard theo service ID.

Nhóm IDP chỉ có bốn kỹ sư. Họ nhận các nhu cầu:

**A.** Developer muốn xem log của một dịch vụ trong vòng hai thao tác từ catalog.

**B.** Developer muốn tạo repo và pipeline Java theo mẫu thống nhất mà không copy thủ công.

**C.** Developer muốn tự tạo môi trường dev với namespace, quyền và quota, hiện phải gửi ticket.

**D.** Một lãnh đạo đề nghị xây bộ CI/CD engine mới để “IDP có đầy đủ chức năng”.

### Yêu cầu

1. Viết một JTBD và điều kiện hoàn tất cho A, B, C.
2. Chọn mức tích hợp từ 1 đến 5 ở mục 3 cho mỗi nhu cầu; giải thích bằng khoảng trống trải nghiệm hiện tại.
3. Xác định hệ thống chuyên trách nào vẫn nên là nguồn sự thật.
4. Với C, đề xuất các trường request, hai policy bắt buộc, mô hình trạng thái và cách xử lý lỗi một phần.
5. Giả sử trong một tháng có 50 yêu cầu cấp môi trường, 70% thuộc dev/test chuẩn. Nếu 60% yêu cầu đủ điều kiện chọn self-service và 90% trong số đó hoàn tất, hãy ước lượng lượt hoàn tất/tháng.
6. Chỉ ra bằng chứng cần thu thập trước khi quyết định có xây CI/CD engine mới.
7. Đề xuất bốn chỉ số để nghiệm thu pilot và hai điều kiện buộc phải điều chỉnh/thu hẹp phạm vi.

### Gợi ý đáp án

- **A — mức 1:** Nếu catalog có dashboard URL đúng và observability platform đã hỗ trợ log search theo service ID, deep link hoặc action mở log là đủ. Ưu tiên sửa metadata nếu liên kết sai.
- **B — mức 2–3:** Template và action gọi API Git/CI tạo repo và pipeline, đăng ký owner. Không xây Git hay CI/CD engine mới.
- **C — mức 4:** Workflow dùng IAM/quota, gọi IaC module, trả request ID, status và kết quả READY; theo dõi lỗi, idempotency, audit và thu hồi. Bản MVP có thể chỉ hỗ trợ một offering dev/test.
- **D:** Đề xuất thay thế cần bằng chứng về giới hạn không khắc phục được của CI/CD hiện có, tác động người dùng, phương án tích hợp khác, TCO, migration, rủi ro và vận hành; mong muốn “đầy đủ chức năng” chưa phải vấn đề sản phẩm.

Với C:

\[
50\times0.70\times0.60\times0.90=18.9
\]

Khoảng **19 yêu cầu hoàn tất tự phục vụ mỗi tháng** là dự báo minh họa. Mẫu số đủ điều kiện bằng 35 yêu cầu. Chỉ số pilot có thể gồm tỷ lệ hoàn tất trong scope, p75 từ request đến READY, lỗi provisioning theo bước, số tài nguyên không có owner hoặc vượt quota. Nếu policy bypass xuất hiện hoặc workflow thường xuyên kẹt mà không thể khôi phục, dừng mở rộng, khắc phục nguyên nhân và đánh giá lại cam kết.

## 19. Checklist quyết định trước khi tạo lớp tích hợp mới

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Có JTBD rõ? | Người dùng, công việc, trở ngại và kết quả |
| Công cụ hiện có hỗ trợ gì? | Ma trận capability của Git, CI/CD, IaC, IAM, catalog, observability |
| Có thể bắt đầu bằng link, template hoặc plugin không? | Phương án nhẹ nhất đã được thử hoặc loại vì lý do rõ |
| Công việc có nhiều bước và thất bại một phần không? | Dependency map, retry/cleanup và trạng thái |
| Contract đầu vào/đầu ra rõ? | Scope, ready condition, error code và lifecycle |
| Quyền và chính sách được thực thi đáng tin? | Authz server-side, IAM/provider guardrail, audit |
| Có nguồn sự thật cho dữ liệu? | Resource refs, metadata owner và chính sách đồng bộ |
| Có gánh nặng vận hành mới không? | TCO, owner, SLO, support, version và on-call |
| Có khả năng bỏ hoặc thay adapter không? | Phụ thuộc và cách migration được mô tả |
| Đã thử journey end-to-end với người dùng thật chưa? | Pilot, outcome, lỗi theo bước và phản hồi |
| Có đo chi phí và rủi ro sau self-service không? | Quota, TTL, cleanup, tài nguyên mồ côi |
| Có điều kiện dừng đầu tư? | Ngưỡng thất bại, rủi ro, TCO và tiêu chí review |

## 20. Ghi nhớ

- **IDP là sản phẩm cung cấp khả năng và trải nghiệm**, không bắt buộc tự xây lại các hệ thống Git, CI/CD, IaC, IAM, secret, catalog và observability.
- Xuất phát từ **JTBD và điều kiện thành công**. Chọn mức tích hợp nhẹ nhất giải quyết được hành trình cụ thể, bao gồm chính sách và vận hành cần thiết.
- Phân tách giao diện, orchestration/contract và hệ thống chuyên trách. Giữ nguồn sự thật ở nơi phù hợp; chỉ lưu state mà lớp tích hợp phải chịu trách nhiệm.
- Một self-service API có giá trị khi người dùng hiểu kết quả, trạng thái, lỗi, retry và vòng đời; HTTP 202 không đồng nghĩa đã hoàn tất.
- Guardrail, authz, quota, audit và secret management phải được thực thi tại ranh giới đáng tin. Tối giản code không có nghĩa được bỏ các kiểm soát này.
- Tính **TCO trong toàn vòng đời** và trách nhiệm hỗ trợ khi quyết định xây adapter, workflow engine hay UI mới.
- Mở rộng khả năng theo dữ liệu hành trình, độ bao phủ nhu cầu và sức khỏe vận hành, không theo số lượng plugin hoặc thành phần hệ thống.

**Câu hỏi tự kiểm tra:** Nếu các nhóm đã có CI/CD và observability ổn định nhưng phải mở ba công cụ và gửi một ticket để triển khai dev, bạn sẽ bổ sung những phần nào vào IDP trước? Điều gì khiến bạn quyết định cần workflow orchestration thay vì chỉ một template và deep link?
