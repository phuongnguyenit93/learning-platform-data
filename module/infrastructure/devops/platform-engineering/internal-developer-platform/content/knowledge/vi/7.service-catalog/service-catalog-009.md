# Liên kết sức khỏe, cảnh báo và mức tuân thủ mà không tạo nguồn sự thật cạnh tranh

Một **service catalog** hữu ích không chỉ trả lời “dịch vụ này do đội nào sở hữu?” mà còn giúp developer và người trực vận hành nhanh chóng tìm được **sức khỏe hiện tại của deployment, cảnh báo đang ảnh hưởng đến dịch vụ và mức đáp ứng các tiêu chuẩn kỹ thuật/bảo mật**. Tuy nhiên, việc đưa những thông tin đó vào danh mục có một rủi ro lớn: catalog vô tình trở thành một **hệ thống trạng thái thứ hai**, có kết quả khác hệ thống monitoring, incident management hoặc policy engine.

Ví dụ, trang catalog hiển thị orders-api “Healthy” trong khi hệ thống quan sát đã báo lỗi 5xx nghiêm trọng; hoặc catalog ghi “Compliant” dù chính sách IAM vừa phát hiện quyền vượt mức. Người sử dụng lúc đó không biết tin vào đâu. Danh mục vốn được thiết kế để giảm thời gian tìm kiếm lại tạo thêm việc đối chiếu và giảm niềm tin.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) được xây như **sản phẩm nội bộ** để lập trình viên tự tạo service, cấp tài nguyên, triển khai theo golden paths và vận hành với guardrails. Ở góc nhìn này, **service catalog là điểm khám phá và liên kết ngữ cảnh**: nó giúp người dùng đi từ một service và owner đến dữ liệu sức khỏe, cảnh báo, kiểm soát và nguồn bằng chứng, nhưng **không nhất thiết sở hữu phép đo hay quyết định gốc**.

Nguyên tắc cốt lõi:

> **Catalog cung cấp một điểm nhìn thống nhất; mỗi thuộc tính quan trọng phải có nguồn có thẩm quyền rõ ràng, thời điểm quan sát, phạm vi áp dụng và đường truy cập tới bằng chứng gốc.**

Bài học giải thích cách thiết kế liên kết sức khỏe (health), cảnh báo (alerts) và mức tuân thủ (compliance posture) mà không tạo hai “sự thật” cạnh tranh; đồng thời đưa ra mô hình dữ liệu, kiến trúc đồng bộ, quy tắc hiển thị, bảo mật và kế hoạch triển khai thực tế.

## 1. Phân biệt điểm nhìn thống nhất với nguồn sự thật

**Nguồn sự thật có thẩm quyền (authoritative source)** là nơi được tổ chức thừa nhận để quyết định một thuộc tính hoặc trạng thái cụ thể. Một catalog có thể **lưu bản tham chiếu hoặc ảnh chụp để tìm kiếm nhanh**, nhưng không vì thế tự trở thành nơi quyết định mọi giá trị.

Trong thực tế, **không có một nguồn duy nhất cho toàn bộ service**. Mỗi câu hỏi có thể cần một nguồn khác:

| Câu hỏi | Nguồn có thẩm quyền thường gặp | Catalog nên làm gì? |
| --- | --- | --- |
| Ai sở hữu service? | Registry team/identity hoặc metadata service được tổ chức quy định. | Hiển thị owner, kiểm tra owner tồn tại, dẫn đến hồ sơ team. |
| Bản nào đang chạy ở production? | GitOps controller, deployment API hoặc runtime được công nhận. | Hiển thị phiên bản kèm environment và thời điểm quan sát; deep link. |
| Workload có sẵn sàng nhận traffic? | Runtime health/readiness và hệ thống quan sát. | Liên kết deployment, hiển thị trạng thái tóm tắt có provenance. |
| Người dùng có gặp lỗi không? | Monitoring/SLI provider hoặc dịch vụ đo trải nghiệm người dùng. | Đưa tín hiệu SLI/SLO phù hợp, không suy diễn từ pod health. |
| Có alert đang firing? | Alert manager/monitoring provider theo chính sách routing. | Hiển thị alert active có filter đúng service/environment và link gốc. |
| Có incident đang mở? | Incident management system. | Hiển thị incident và người xử lý, không tự tạo “incident thứ hai”. |
| Service đạt tiêu chuẩn backup/IAM/scan chưa? | Policy/assessment engine hoặc hệ thống kiểm soát tương ứng. | Hiển thị kết quả đánh giá, rule version, thời điểm và bằng chứng. |
| Resource nào đang tồn tại? | Cloud provider, IaC state/reconciler hoặc resource inventory được quy định. | Liên kết resource ID, owner, environment và trạng thái được quan sát. |

**Lưu ý:** danh sách là mẫu tham khảo. Tổ chức phải **chỉ định nguồn có thẩm quyền cho từng thuộc tính và phạm vi** thay vì mặc định rằng một công cụ phổ biến sẽ đúng trong mọi trường hợp.

### “Một nguồn sự thật” không đồng nghĩa “một cơ sở dữ liệu”

Ví dụ, code mong muốn chạy image phiên bản 2.4.0 trong Git, nhưng runtime hiện quan sát 2.3.9. **Git là nguồn cho desired state**, còn **runtime là nguồn cho observed state**. Cả hai đều đúng về đối tượng chúng mô tả. Catalog phải hiển thị sự khác biệt thay vì âm thầm chọn một giá trị để gọi là “version hiện tại”.

Tương tự, một policy configuration định nghĩa “bắt buộc có mã hóa”; kết quả đánh giá của policy engine cho biết resource cụ thể có thỏa mãn điều kiện tại thời điểm đánh giá hay không. **Quy định** và **kết quả tuân thủ** là hai loại dữ liệu khác nhau.

## 2. Ba loại tín hiệu cần tách riêng

Các nhãn “Healthy”, “Alerting” và “Compliant” trông giống nhau trên giao diện nhưng mô tả các hiện tượng khác nhau.

| Loại tín hiệu | Nó trả lời | Nó không tự chứng minh |
| --- | --- | --- |
| **Health/readiness/availability** | Một workload hoặc service có đáp ứng điều kiện sức khỏe được định nghĩa tại thời điểm/cửa sổ quan sát không? | Không bảo đảm tất cả chức năng nghiệp vụ hoặc mọi SLO đều đạt. |
| **Alert state** | Quy tắc cảnh báo đang ở trạng thái firing, pending, resolved, suppressed… theo một provider nào đó? | Không nhất thiết là một incident có tác động thực hoặc dịch vụ chắc chắn down. |
| **Compliance posture** | Một tập chính sách/tiêu chuẩn có được đáp ứng tại lần đánh giá cụ thể, với bằng chứng gì? | Không bảo đảm workload healthy, dữ liệu thời gian thực đúng hoặc mọi rủi ro đã biến mất. |

Một service có thể **healthy nhưng có cảnh báo về dung lượng disk**, hoặc **healthy nhưng không tuân thủ policy rotation secret**, hoặc **không healthy dù tất cả checks compliance vẫn đạt**. Hãy thể hiện chúng như **những chiều độc lập**, không ép vào một huy hiệu “Everything OK”.

### Trạng thái theo phạm vi

Một service logic có thể có deployment ở staging và production. Staging lỗi không nhất thiết đồng nghĩa production lỗi; alert database dùng chung có thể ảnh hưởng nhiều service. Vì thế mỗi tín hiệu cần đi kèm ít nhất:

- **Đối tượng:** service, deployment, workload, resource hay capability.
- **Môi trường:** staging/production hoặc phạm vi khác; không tự suy từ tên cluster.
- **Nguồn và phép đo:** provider, rule, query hoặc cách xác định trạng thái.
- **Thời gian:** thời điểm đo và/hoặc cửa sổ đánh giá.
- **Tính hiệu lực:** dữ liệu mới, cũ, không xác định hay không có quyền truy cập.

Nếu bỏ những trường này, dữ liệu nhìn có vẻ nhất quán nhưng có thể đang so sánh sai môi trường, sai thực thể hoặc sai thời điểm.

## 3. Vai trò đúng của service catalog trong IDP

Catalog lý tưởng trở thành **trạm điều hướng có ngữ cảnh**, kết nối developer với nơi thực hiện tác vụ và nguồn kết quả đáng tin.

~~~mermaid
flowchart TB
    DEV["Developer / On-call / Service owner"]
    CAT["Service Catalog: entity + owner + references + summaries"]
    subgraph SOURCES["Các nguồn có thẩm quyền theo loại dữ liệu"]
      DEP["Deployment / Runtime"]
      MON["Monitoring / SLI / SLO"]
      ALERT["Alert manager"]
      INC["Incident management"]
      POL["Policy / Compliance evaluator"]
      META["Team identity / Service metadata"]
    end
    DEV --> CAT
    CAT -->|"đọc theo hợp đồng"| DEP
    CAT -->|"truy vấn tín hiệu"| MON
    CAT -->|"lấy trạng thái alert"| ALERT
    CAT -->|"liên kết incident"| INC
    CAT -->|"lấy đánh giá và bằng chứng"| POL
    CAT -->|"xác định owner"| META
    CAT -. "deep link đến nguồn gốc" .-> DEV
~~~

Mũi tên hai chiều không bắt buộc: một số nguồn dùng API truy vấn trực tiếp, nguồn khác phát sự kiện hoặc đồng bộ snapshot. Dù cách tích hợp nào, catalog cũng phải nói rõ **thuộc tính do nguồn nào quyết định** và thời điểm thông tin được cập nhật.

### Catalog nên sở hữu gì?

Catalog có thể được trao thẩm quyền đối với **định danh và quan hệ khám phá** như service ID, phần mô tả, owner, dependency và các URL tham chiếu **nếu tổ chức chọn nó làm nguồn chính cho những trường đó**. Đây là một quyết định kiến trúc hợp lệ.

Nhưng catalog **không nên tự phát minh trạng thái sức khỏe**, **không nên cho phép người dùng thay đổi kết quả policy bằng thao tác sửa nhãn** và **không nên tạo ticket incident mới chỉ vì đã hiển thị một cảnh báo**.

Không cần một hệ thống duy nhất kiểm soát mọi thuộc tính; cần **quy tắc quyền sở hữu dữ liệu rõ ràng**.

## 4. Thiết kế định danh trước khi thiết kế màn hình

Muốn liên kết tín hiệu chính xác, phải có khóa ánh xạ giữa entity trong catalog và object ở provider. Không nên dựa duy nhất vào tên hiển thị, vì tên có thể trùng, đổi hoặc khác nhau giữa các hệ thống.

| Khóa / thuộc tính | Ý nghĩa | Ví dụ minh họa |
| --- | --- | --- |
| **serviceId** | Định danh logic ổn định cho service. | svc-orders-api |
| **ownerTeamId** | Đội chịu trách nhiệm theo registry đã chọn. | team-checkout |
| **environmentId** | Bối cảnh logic của deployment. | production |
| **deploymentId** | Định danh bản triển khai theo nguồn deployment. | dep-2048 |
| **providerResourceRef** | Định danh runtime/cloud/monitoring cụ thể. | cloud-project/runtime/workload-42 |
| **alertRuleRef** | Tham chiếu rule hoặc policy alert ở nguồn. | alerts/latency-high |
| **sloRef** | Tham chiếu SLO được định nghĩa trong monitoring. | slos/orders-availability |
| **controlId / policyRef** | Định danh tiêu chuẩn hoặc rule kiểm soát. | controls/required-owner |
| **evidenceRef** | Đường dẫn hoặc ID đánh giá/bằng chứng gốc. | assessments/run-673 |

Trong catalog, mỗi reference nên có **kiểu, nguồn, phạm vi, quyền truy cập và cách kiểm tra hợp lệ**. Ví dụ liên kết tới dashboard chung mà thiếu filter service/environment có thể khiến người dùng xem nhầm tín hiệu của cả cluster.

### Tránh ánh xạ theo tên ngẫu nhiên

Một rule như “tìm alerts có tên chứa orders” dễ bắt nhầm orders-worker, orders-api-test hoặc tên cũ. Phương án tốt hơn là dùng:

1. ID catalog ổn định hoặc nhãn có governance, được gắn vào resource/deployment và telemetry.
2. Mapping có kiểm tra từ serviceId + environmentId đến provider object ID.
3. Quan hệ phụ thuộc được khai báo hoặc đồng bộ rõ ràng cho shared resources.
4. Đối soát khi rename, di chuyển cluster hoặc đổi monitoring provider.

Một alert chung của database có thể liên quan đến nhiều service; không nên gắn nó tùy tiện vào chỉ một service chỉ vì service ấy tạo database trước.

## 5. Liên kết sức khỏe: phân biệt runtime health và trải nghiệm người dùng

Khái niệm “service healthy” cần được định nghĩa rõ trước khi đưa vào catalog.

| Tín hiệu | Nguồn thường gặp | Được phép kết luận |
| --- | --- | --- |
| **Process liveness** | Runtime/process supervisor. | Tiến trình còn chạy theo phép kiểm tra. |
| **Readiness** | Kubernetes/PaaS/health endpoint. | Workload đạt điều kiện sẵn sàng nhận workload theo định nghĩa. |
| **Deployment rollout** | Deployment controller/CI-CD. | Bản triển khai đạt điều kiện rollout của hệ thống. |
| **Availability SLI** | Monitoring tính tỷ lệ request thành công trong cửa sổ. | Chất lượng phục vụ theo SLI và cửa sổ đã chọn. |
| **Latency SLI** | Metrics/tracing hoặc real-user monitoring. | Thời gian phản hồi theo định nghĩa SLI. |
| **Synthetic check** | Hệ thống kiểm tra đầu-cuối định kỳ. | Hành trình mô phỏng đáp ứng hoặc không đáp ứng điều kiện. |
| **Dependency health** | Monitoring các tài nguyên phụ thuộc. | Tài nguyên phụ thuộc có triệu chứng liên quan, cần đánh giá tác động. |

### Không suy luận quá mức

Ba pod orders-api sẵn sàng nhận traffic **không chứng minh** logic đặt hàng đang chạy đúng. Một probe trả HTTP 200 có thể bỏ qua kết nối database hoặc quy trình nghiệp vụ. Ngược lại, một dependency tạm thời degraded chưa chắc mọi request của orders-api đều lỗi nếu ứng dụng có cache hay cơ chế degrade tốt.

**Service health tổng hợp** có thể hữu ích nhưng phải công bố **quy tắc tổng hợp**. Ví dụ:

> Trạng thái “Production service degraded” được suy ra từ availability SLI theo cửa sổ 5 phút, không phải từ tổng số pod; trạng thái runtime readiness hiển thị ở một hàng riêng.

Nếu không có tín hiệu được cấu hình, hãy hiển thị **Unknown / Not configured**, không mặc định “Healthy”.

### SLO không phải màu sắc của một khoảnh khắc

SLO thường đánh giá SLI trong **một cửa sổ** như 7 hoặc 30 ngày. Mặc dù một API hiện đáp ứng mọi request, nó vẫn có thể chưa đạt SLO trong cửa sổ do sự cố trước đó. Vì vậy catalog nên tách:

- **Current operational signal** — tín hiệu gần thời gian thực.
- **SLO attainment** — mức đạt mục tiêu theo cửa sổ đã định nghĩa.
- **Error budget consumption** — phần ngân sách lỗi đã sử dụng.
- **Data freshness** — mức độ mới của các phép đo.

Không dùng một huy hiệu xanh để kết luận đồng thời tất cả các điều trên.

## 6. Liên kết cảnh báo mà không biến catalog thành Alertmanager thứ hai

Một cảnh báo có thể có nhiều trạng thái: pending, firing, acknowledged, silenced, resolved. Một số trạng thái do **alert provider** quản lý, một số thuộc **incident/ticket system** hoặc công cụ on-call.

| Khái niệm | Nơi nên có thẩm quyền | Catalog có thể trình bày |
| --- | --- | --- |
| **Định nghĩa alert rule** | Monitoring/alerting configuration. | Tên rule, mức độ ưu tiên, link tới cấu hình. |
| **Alert đang firing** | Alertmanager/monitoring provider. | Số cảnh báo active đúng phạm vi, mức severity và thời điểm cập nhật. |
| **Silence/mute** | Hệ thống cảnh báo có audit. | Trạng thái đã bị tạm tắt và liên kết tới lý do/hết hạn. |
| **Acknowledgement** | Pager/on-call hoặc incident system theo tổ chức. | Ai đã nhận, liên kết xử lý nếu có quyền. |
| **Incident được tạo** | Incident management system. | Incident ID, severity, commander/owner và trạng thái. |
| **Runbook/escalation** | Kho tài liệu hoặc hệ thống on-call được quy định. | Link hướng dẫn và người liên hệ. |

**Cảnh báo không đồng nghĩa incident.** Một cảnh báo có thể được triage và không cần tuyên bố sự cố. Một incident cũng có thể được tạo từ báo cáo khách hàng dù không có alert nào firing.

### Cách đưa thông tin cảnh báo vào catalog

Một card nhỏ có thể gồm: “Production · 2 alerts firing · updated 09:31 UTC”, danh sách alert theo mức nghiêm trọng và nút mở nguồn cảnh báo. Khi người dùng muốn acknowledge hoặc silence, nên chuyển họ tới **hệ thống có thẩm quyền** hoặc gọi API của nó với đầy đủ xác thực, authorization và audit.

Không nên cho catalog sở hữu một trường boolean “alertResolved” riêng mà không cập nhật hệ thống cảnh báo. Nếu catalog hỗ trợ hành động trực tiếp, nó là **giao diện điều khiển từ xa** của hệ thống gốc, không phải kho trạng thái độc lập.

### Tránh đếm trùng

Cùng một sự cố có thể tạo nhiều alerts từ các rule khác nhau, nhiều replicas hoặc nhiều providers. Catalog cần nêu rõ đang hiển thị **số alert instances**, **số rule firing**, hay **số incidents**, không gọi tất cả là “số sự cố”.

Khi tổng hợp, nên sử dụng grouping keys/labels được thống nhất để tránh ghép nhầm cùng tên alert của staging và production. Alert từ shared infrastructure có thể cần hiển thị như **dependency signal** thay vì alert trực tiếp của service.

## 7. Tuân thủ: quy định, phép đánh giá và bằng chứng là ba đối tượng

Trong service catalog, từ “compliance” có thể chỉ nhiều thứ: bảo mật, kiến trúc, vận hành, khả năng phục hồi hoặc tiêu chuẩn phát triển. Cần tách rõ:

1. **Policy/standard definition:** tiêu chuẩn là gì, phiên bản nào, áp dụng cho loại service/môi trường nào và ai sở hữu?
2. **Assessment/evaluation:** hệ thống nào kiểm tra, chạy ở thời điểm nào, nhận kết quả pass/fail/unknown nào?
3. **Evidence:** bằng chứng từ resource, IaC, CI/CD, IAM, scan, backup hoặc quy trình đã được duyệt.
4. **Exception/waiver:** có ngoại lệ được phê duyệt không, phạm vi và thời hạn là gì?
5. **Remediation:** ai chịu trách nhiệm khắc phục và nguồn hướng dẫn cụ thể?

| Điều cần kiểm tra | Nguồn hợp lý | Dữ liệu nên hiển thị ở catalog |
| --- | --- | --- |
| Service có owner hợp lệ? | Team registry + catalog metadata rule. | Rule ID, pass/fail, owner/metadata thiếu, last checked. |
| Deployment production có image scan đạt chuẩn? | CI/CD + vulnerability/policy engine. | Evaluation ID, artifact digest, rule version, link bằng chứng. |
| Database bật encryption/backup? | Cloud config assessment hoặc policy-as-code evaluation. | Resource ID, pass/fail, thời điểm kiểm tra, trạng thái ngoại lệ. |
| Workload dùng quyền tối thiểu? | IAM/access analysis hoặc policy engine. | Kết quả kiểm tra, sai lệch, hướng khắc phục. |
| Service có runbook/on-call? | Metadata rule và nguồn on-call/docs. | Mức độ đầy đủ, liên kết còn hiệu lực, owner cập nhật. |
| Resource vượt quota/budget? | Cloud billing/quota provider. | Alert/compliance rule tương ứng, phạm vi, số liệu nguồn. |

### Không nhầm scorecard với policy enforcement

**Scorecard** giúp developer thấy mức đáp ứng tiêu chuẩn và biết thiếu mục nào. Nó có thể được hiển thị hoặc thậm chí tính bởi catalog nếu tổ chức **chủ động giao quyền đánh giá** cho một engine có version, evidence và owner rõ ràng. Nhưng điểm số **không tự động là cơ chế chặn deploy**.

**Policy enforcement** là quyết định ở điểm thực thi có thẩm quyền: API authorization, CI check, IaC policy, cloud IAM hoặc admission control. Việc sửa điểm trong catalog không được biến một workload không hợp lệ thành hợp lệ khi deploy.

Ví dụ:

> Catalog hiển thị “3/4 tiêu chuẩn đạt; thiếu runbook” để hỗ trợ cải tiến. Đối với quy tắc production bắt buộc có owner và identity đúng chuẩn, pipeline hoặc platform API vẫn phải kiểm tra trực tiếp tại điểm triển khai.

### Ngoại lệ có hiệu lực khác trạng thái đạt chuẩn

Một resource **fail control** nhưng có **waiver còn hiệu lực** không nên tự động biến thành “pass”. Cách hiển thị trung thực:

- **Control result:** Fail.
- **Exception:** Approved, phạm vi resource production, hiệu lực đến ngày xác định.
- **Effective governance decision:** Cho phép tiếp tục theo ngoại lệ đã được phê duyệt.

Nếu waiver hết hạn, trạng thái phải được đánh giá lại ở nguồn có thẩm quyền. Catalog không tự gia hạn chỉ vì cache chưa cập nhật.

## 8. Kiến trúc tích hợp: tham chiếu trước, tổng hợp sau

Không phải catalog nào cũng cần đồng bộ số liệu thời gian thực về cơ sở dữ liệu riêng. Thông thường nên bắt đầu từ **deep link có ngữ cảnh** và bổ sung **tóm tắt có provenance** khi có nhu cầu thực.

~~~mermaid
flowchart LR
    SERVICE["Service entity"]
    REF["Stable references + context"]
    ADAPTER["Provider adapters / integration API"]
    CACHE["Bounded cache / indexed summary"]
    UI["Catalog views"]
    MON["Monitoring / Alert APIs"]
    POL["Compliance / Policy APIs"]
    DEP["Deployment APIs"]

    SERVICE --> REF
    REF --> ADAPTER
    ADAPTER --> MON
    ADAPTER --> POL
    ADAPTER --> DEP
    ADAPTER -->|"snapshot + observedAt"| CACHE
    CACHE --> UI
    REF -->|"deep links"| UI
    UI -. "mở kết quả nguồn" .-> MON
    UI -. "mở evidence gốc" .-> POL
~~~

### Các cách tích hợp thường dùng

| Kiểu tích hợp | Phù hợp khi | Đánh đổi và lưu ý |
| --- | --- | --- |
| **Deep links** | Nguồn gốc đã có UI tốt, số lượng hệ thống vừa phải. | Ít trạng thái trực quan; phải có filter/context và phân quyền đúng. |
| **Query-on-view / read-through** | Cần dữ liệu tương đối mới, API nguồn đáp ứng nhanh và ổn định. | Độ trễ và lỗi nguồn ảnh hưởng portal; giới hạn request và timeout. |
| **Periodic sync / materialized view** | Cần tìm kiếm, danh sách và thống kê trên nhiều service. | Dữ liệu có độ trễ; cần freshness, TTL và đối soát. |
| **Event/webhook-driven updates** | Nguồn phát sự kiện đáng tin với ID và version hợp lệ. | Phải xử lý trùng sự kiện, mất sự kiện, đổi thứ tự và reconcile định kỳ. |
| **Hybrid** | Cần hiển thị tóm tắt nhanh và xem chi tiết thời gian thực. | Thiết kế rõ snapshot dùng cho UX; nguồn gốc vẫn quyết định trạng thái. |

**Không có một lựa chọn tốt nhất cho mọi tín hiệu.** Health gần thời gian thực thường cần độ mới cao hơn thông tin tài liệu. Compliance assessment có thể chạy theo lịch hoặc sự kiện thay đổi. Catalog có thể áp dụng các chính sách freshness khác nhau.

### Cache có tạo nguồn sự thật cạnh tranh không?

**Cache không tự biến thành nguồn thứ hai** nếu thỏa các điều kiện:

- Chỉ được cập nhật từ provider có thẩm quyền theo hợp đồng.
- Có sourceRef, observedAt, ingestedAt và hạn hiệu lực rõ.
- Không cho phép sửa tay giá trị có nguồn gốc từ provider.
- Khi dữ liệu quá hạn, chuyển sang **Stale/Unknown** thay vì khẳng định trạng thái vẫn đúng.
- Có thể mở dữ liệu gốc và kiểm chứng provenance.
- Có quy trình reconcile, dọn record mồ côi và xử lý mapping sai.

Vấn đề không nằm ở việc “có sao chép dữ liệu hay không” mà ở **tính minh bạch về quyền quyết định và độ mới**.

## 9. Hợp đồng dữ liệu: hiển thị tín hiệu với provenance

Một bản ghi hiển thị cần chứa đủ thông tin để trả lời: **đây là tín hiệu gì, áp cho đối tượng nào, từ đâu, lúc nào và có còn đáng tin không?**

Ví dụ metadata liên kết trong service catalog:

~~~yaml
# Schema minh họa để học; không phải đặc tả chuẩn của Backstage hay công cụ khác.
serviceId: svc-orders-api
displayName: Orders API
ownerTeamId: team-checkout
links:
  - kind: dashboard
    environment: production
    provider: monitoring-primary
    providerObjectId: dashboards/orders-prod
    url: https://monitoring.example.org/d/orders-prod
  - kind: alert-group
    environment: production
    provider: alerting-primary
    providerObjectId: alert-groups/orders-prod
    url: https://alerts.example.org/groups/orders-prod
  - kind: slo
    environment: production
    provider: monitoring-primary
    providerObjectId: slos/orders-availability
    url: https://monitoring.example.org/slos/orders-availability
  - kind: compliance-assessment
    environment: production
    provider: policy-evaluator
    providerObjectId: scopes/orders-prod
    url: https://policy.example.org/scopes/orders-prod
~~~

Đây là **metadata định tuyến** đến các đối tượng gốc. Nó không có trường “health = green” được người dùng sửa thủ công.

Một API tổng hợp có thể trả lại snapshot:

~~~json
{
  "serviceId": "svc-orders-api",
  "environment": "production",
  "health": {
    "signal": "availability-sli",
    "state": "degraded",
    "window": "5m",
    "source": "monitoring-primary",
    "sourceObjectId": "slos/orders-availability",
    "observedAt": "2026-11-25T09:30:00Z",
    "ingestedAt": "2026-11-25T09:30:09Z",
    "freshness": "current",
    "sourceUrl": "https://monitoring.example.org/slos/orders-availability"
  },
  "alerts": {
    "firingCount": 2,
    "source": "alerting-primary",
    "observedAt": "2026-11-25T09:30:02Z",
    "freshness": "current",
    "sourceUrl": "https://alerts.example.org/groups/orders-prod"
  },
  "compliance": {
    "passed": 7,
    "failed": 1,
    "unknown": 1,
    "assessmentId": "assess-673",
    "policyVersion": "2026-11",
    "source": "policy-evaluator",
    "evaluatedAt": "2026-11-25T07:00:00Z",
    "sourceUrl": "https://policy.example.org/assessments/assess-673"
  }
}
~~~

Tất cả ID, URL, ngày giờ và trạng thái chỉ để **minh họa**, không phải số liệu vận hành thật. Hợp đồng thực tế nên được version, bảo vệ quyền đọc, kiểm tra schema và tài liệu hóa từng trạng thái.

### Những trường cần phân biệt

- **observedAt:** lúc nguồn đo/quan sát trạng thái, có thể khác lúc API nhận dữ liệu.
- **ingestedAt:** lúc catalog/integration nhận snapshot.
- **evaluatedAt:** lúc policy evaluator ra kết quả đánh giá.
- **sourceRef/sourceObjectId:** đối tượng gốc có thể tra cứu và đối chiếu.
- **scope:** service/deployment/resource + environment + tenant hoặc vùng.
- **window:** khoảng tính toán của SLI hoặc số liệu alert nếu có.
- **freshness:** trạng thái độ mới do contract quyết định; không thay thế giá trị gốc.

**Không suy ra rằng ingestedAt gần hiện tại đồng nghĩa observedAt cũng mới.** Một webhook có thể chuyển lại dữ liệu cũ hoặc một adapter liên tục đọc cùng snapshot đã hết hạn.

## 10. Chính sách độ mới: không biến stale thành healthy

Độ mới (freshness) không có một ngưỡng chung cho mọi nguồn. Ví dụ trạng thái deployment có thể thay đổi sau vài giây, trong khi một đánh giá tuân thủ được lịch chạy hằng ngày. Hãy xác định freshness budget **theo loại tín hiệu và nhu cầu sử dụng**.

| Loại dữ liệu | Yêu cầu về độ mới | Hành vi khi quá hạn |
| --- | --- | --- |
| Runtime health gần thời gian thực | Có thể yêu cầu cập nhật trong phạm vi giây/phút tùy SLO hiển thị. | Hiện “Stale/Unknown”; deep link hệ thống monitoring. |
| Alert đang firing | Thường cần độ mới cao khi dùng để triage. | Không khẳng định “0 active alerts”; cho biết nguồn chưa được cập nhật. |
| SLO 30 ngày | Giá trị phụ thuộc cửa sổ và lịch tính của monitoring. | Ghi “last evaluated” và liên kết nguồn, không thay đổi phép tính. |
| Compliance assessment | Theo lịch hoặc sự kiện thay đổi resource. | Ghi “last checked”, số checks chưa được đánh giá. |
| Owner và runbook | Có thể đồng bộ theo thay đổi metadata. | Cảnh báo thiếu nguồn, link hỏng hoặc cần xác nhận. |

### Mô hình hiển thị hợp lý

~~~text
CURRENT     Nguồn trả dữ liệu trong giới hạn freshness đã công bố.
STALE       Có snapshot nhưng đã quá ngưỡng cho loại tín hiệu.
UNKNOWN     Chưa có dữ liệu đáng tin hoặc kết quả không xác định.
UNAVAILABLE Không thể liên hệ nguồn lúc này.
FORBIDDEN   Người dùng không có quyền xem dữ liệu.
NOT_CONFIGURED Không có mapping/assessment được cấu hình.
~~~

Các trạng thái dữ liệu này cần tách khỏi trạng thái nghiệp vụ như Healthy, Degraded, Firing hoặc Fail. Ví dụ **Health = Degraded, Freshness = Stale** mang ý nghĩa khác **Health = Healthy, Freshness = Current**.

Không nên coi **mất kết nối monitoring** là “service healthy”, cũng không tự động coi đó là “service down”. Phải hiển thị **trạng thái chưa xác định** cùng thời điểm cuối cùng có bằng chứng và đường tới hệ thống nguồn.

### TTL chỉ là cơ chế, không phải sự thật

Time-to-live giúp tránh hiển thị bản sao quá cũ, nhưng TTL phù hợp cần dựa trên **độ mới nguồn**, **độ trễ truyền**, **cửa sổ phép đo** và **chi phí truy vấn**. Một adapter phải dự phòng clock skew và sự kiện đến sai thứ tự; không được ghi đè bản ghi mới bằng dữ liệu cũ chỉ vì webhook cũ đến muộn.

## 11. Xử lý mâu thuẫn giữa các hệ thống

Giả sử monitoring A báo orders-api “degraded”, runtime báo 100% pods ready, và incident system đang có một incident mở. Có thật là ba hệ thống mâu thuẫn?

**Chưa chắc.** Chúng có thể đo những thứ khác nhau: readiness của pod, tỷ lệ request lỗi và quy trình xử lý sự cố.

Quy trình phân tích mâu thuẫn:

1. **Xác minh cùng một đối tượng và môi trường:** serviceId, deployment, tenant, region, production hay staging.
2. **Xác minh cùng một thời điểm/cửa sổ:** current readiness khác SLO 30 ngày; alert có thể vừa resolved.
3. **Xác minh ý nghĩa phép đo:** runtime healthy không đồng nghĩa end-user healthy.
4. **Xác minh nguồn có thẩm quyền cho từng field:** provider được tổ chức định nghĩa, rule version và ownership.
5. **Kiểm tra độ mới và kết nối:** dữ liệu có bị cache cũ, sự kiện tới sai thứ tự hoặc thiếu đồng bộ không?
6. **Hiển thị bất đồng khi thực sự tồn tại:** không âm thầm “chọn màu xanh” để tránh gây lo lắng.

### Không dùng chiến lược “last write wins” cho mọi field

Nếu một hệ thống ít tin cậy đồng bộ muộn hơn, nó không tự trở thành thẩm quyền. **Quyền ưu tiên phải gắn với loại thuộc tính và scope**, không chỉ timestamp.

Ví dụ:

| Tình huống | Quyết định hiển thị |
| --- | --- |
| Git desired replicas = 3, runtime observed replicas = 2. | Hiển thị desired 3, observed 2 và tình trạng chưa hội tụ/drift. |
| Monitoring health degraded, runtime readiness green. | Hiển thị hai tín hiệu có nhãn, không ghi đè lẫn nhau. |
| Alertmanager báo firing, incident đã resolved. | Hiển thị cả hai đúng loại; dẫn tới nguồn để triage. |
| Policy evaluator báo fail, waiver còn hiệu lực. | Hiển thị fail + approved exception, không đổi thành pass. |
| Một provider hết hạn dữ liệu, provider khác có dữ liệu. | Nếu có fallback hợp lệ theo contract, nêu nguồn đã dùng; nếu không thì Unknown/Stale. |

**Fallback** chỉ nên dùng khi hai nguồn thực sự có cùng ngữ nghĩa, cùng phạm vi và đã có chính sách ưu tiên rõ. Không tự lấy kết quả monitoring staging để lấp khoảng trống production.

## 12. Bảo mật và phân quyền khi đưa tín hiệu vào catalog

Catalog có thể được truy cập rộng hơn dashboard monitoring, incident record hoặc kết quả scan bảo mật. Vì vậy **tổng hợp dữ liệu không được làm mất ranh giới quyền truy cập**.

Các nhóm dữ liệu nhạy cảm:

- Logs chứa thông tin cá nhân, payload request hoặc dữ liệu kinh doanh.
- Incident mô tả lỗ hổng, mức ảnh hưởng hoặc kế hoạch khắc phục chưa được công bố.
- Policy violations tiết lộ cấu hình mạng, danh tính hoặc chi tiết bảo mật.
- Monitoring labels có tenant ID, account hoặc endpoint nội bộ.
- Links có token hoặc tham số truy cập nhúng.

### Các nguyên tắc bảo vệ

1. **Xác thực ở catalog và nguồn gốc:** người dùng xem link không mặc nhiên có quyền xem dữ liệu phía sau.
2. **Ủy quyền theo đối tượng/phạm vi:** team, service, environment, tenant; không chỉ theo quyền mở trang catalog.
3. **Giảm dữ liệu cần sao chép:** hiển thị status summary và reference, tránh kéo toàn bộ log, bằng chứng scan hay secret về database catalog.
4. **Service identity cho tích hợp:** adapter có quyền đọc tối thiểu; kiểm toán các lần truy vấn và scope được phép.
5. **Cẩn trọng với cache nhiều tenant:** khóa cache và phân quyền phải xét tenant/scope hoặc chỉ cache dữ liệu được phép dùng chung.
6. **Không để lộ bí mật trong URL:** deep link nên dùng phiên đăng nhập/SSO; token ngắn hạn nếu bắt buộc phải được xử lý và bảo vệ thích hợp.
7. **Redaction và retention:** không lưu dư dữ liệu nhạy cảm trong telemetry catalog và audit; có chính sách xóa phù hợp.

Khi người dùng không có quyền, trả **Forbidden/Restricted** phù hợp thay vì hiển thị một số liệu được lấy bằng quyền quản trị của service account.

### Catalog có thể hỗ trợ thao tác mà không sở hữu quyết định

Nếu cho phép acknowledge alert, tạo incident hoặc request waiver trực tiếp từ giao diện, catalog nên chuyển tác vụ đến **API có thẩm quyền** với actor identity, kiểm quyền, idempotency và audit. Kết quả cuối phải được đọc lại từ hệ thống nguồn; không ghi trạng thái “đã xử lý” chỉ vì UI đã gửi request.

## 13. Compliance scorecard phải giúp sửa lỗi, không chỉ tạo điểm số

Một số điểm tổng hợp có thể tiện cho lãnh đạo hoặc developer thấy tiến bộ. Nhưng nếu điểm số bỏ qua scope, phiên bản rule, dữ liệu chưa đánh giá và ngoại lệ, nó dễ tạo **cảm giác an toàn giả**.

Ví dụ một scorecard có bốn control:

| Control | Kết quả | Nguồn bằng chứng | Hành động tiếp theo |
| --- | --- | --- | --- |
| Owner hợp lệ | Pass | Team registry + catalog metadata check. | Không cần hành động. |
| Production deployment dùng image scan đạt policy | Pass | CI/CD assessment theo artifact digest. | Theo dõi khi release phiên bản mới. |
| Backup database kiểm chứng gần đây | Fail | Cloud backup assessment. | Mở resource và chạy quy trình khắc phục. |
| Runbook tồn tại và truy cập được | Unknown | Documentation checker chưa chạy. | Chạy assessment hoặc xác minh link. |

Gọi kết quả là “2/4 controls pass” phải nói rõ **1 fail, 1 unknown**, không tự tính Unknown thành Fail hoặc Pass mà không có quy tắc công bố. Một ngưỡng như “ít nhất 90 điểm được deploy” chỉ có ý nghĩa nếu rule set, trọng số, ngoại lệ và enforcement point đã được thỏa thuận.

### Versioning cho scorecard

Đánh giá tháng trước có thể dựa trên rule set cũ. Khi bổ sung control về secret rotation, không nên âm thầm so sánh điểm mới với điểm cũ như thể cùng thước đo.

Lưu ít nhất:

- **Policy set / version** và phạm vi áp dụng.
- **Assessment ID/time** và nguồn bằng chứng.
- **Kết quả từng control**, kể cả Not Applicable và Unknown.
- **Cách tính điểm và ngưỡng** nếu có.
- **Ngoại lệ** với quyết định có thẩm quyền, phạm vi và ngày hết hạn.
- **Link remediation**, owner và cách đánh giá lại.

Với các tiêu chuẩn bắt buộc, điểm tổng hợp có thể hỗ trợ quan sát nhưng **enforcement vẫn cần tại điểm thực thi thích hợp**.

## 14. Ví dụ xuyên suốt: orders-api ở production

Giả sử service **orders-api** thuộc **team-checkout**, có một deployment ở staging và một ở production. Catalog hiển thị:

~~~text
Service: orders-api
Owner: team-checkout

PRODUCTION
  Runtime readiness: Healthy (runtime provider, observed 09:30)
  Availability SLI: Degraded (5m window, observed 09:30)
  Active alerts: 2 firing (alert provider, observed 09:30)
  Incident: INC-104, Investigating (incident provider)
  Compliance: 7 pass / 1 fail / 1 unknown (evaluated 07:00)

STAGING
  Runtime readiness: Healthy (runtime provider, observed 09:28)
  Active alerts: 0 firing (alert provider, observed 09:29)

View source: deployment | SLI | alerts | incident | assessment
~~~

**Đây là tình huống giả định.** Các tín hiệu không hề bắt buộc mâu thuẫn: pod vẫn ready nhưng tỷ lệ request đặt hàng thất bại; alert đang firing; đội on-call đang xử lý incident; compliance fail do backup control không đạt. Người dùng không cần mở từng công cụ để **khám phá tình trạng**, nhưng vẫn có thể mở nguồn gốc để **chẩn đoán và hành động**.

### Hành trình của developer/on-call

~~~mermaid
sequenceDiagram
    actor User as Developer / On-call
    participant Cat as Service Catalog
    participant Mon as Monitoring + Alerting
    participant Inc as Incident system
    participant Pol as Compliance evaluator

    User->>Cat: Mở orders-api / production
    Cat->>Mon: Truy vấn health và alert summary theo mapping
    Mon-->>Cat: Trạng thái + observedAt + deep links
    Cat->>Inc: Tìm incident liên quan theo service/context
    Inc-->>Cat: INC-104 / Investigating
    Cat->>Pol: Truy vấn assessment mới nhất trong scope
    Pol-->>Cat: 7 pass, 1 fail, 1 unknown + evidence ref
    Cat-->>User: Hiển thị các chiều riêng với nguồn và thời gian
    User->>Mon: Mở SLI/alerts để điều tra
    User->>Inc: Cập nhật incident tại nguồn có quyền
    User->>Pol: Xem nguyên nhân fail và hướng khắc phục
~~~

Nếu hệ thống monitoring tạm thời không truy cập được, catalog **không được hiển thị số “0 alerts” từ cache cũ như một kết luận hiện tại**. Thay vào đó, nó có thể hiển thị “Alert state unavailable; last observed 09:30” cùng link nguồn và trạng thái các loại dữ liệu khác.

### Nếu policy fail nhưng ứng dụng vẫn healthy?

Điều đó không biến việc fail thành không quan trọng. Catalog nên giúp user phân biệt:

- **Operational impact:** người dùng hiện có lỗi hoặc không?
- **Governance risk:** tiêu chuẩn backup/IAM hay quy định nào chưa đáp ứng?
- **Action required:** ai sửa, mức ưu tiên, có exception hợp lệ không?

Ứng dụng healthy hôm nay vẫn có thể mang rủi ro phục hồi nếu backup không đạt chuẩn. Trộn hai chiều vào một nhãn duy nhất sẽ che khuất vấn đề.

## 15. Quy trình dữ liệu từ tạo service đến ngừng hoạt động

Service catalog trong IDP gắn với **vòng đời service và resource**, không chỉ là màn hình giám sát.

### Khi khởi tạo service qua golden path

Workflow tạo service nên cung cấp hoặc đồng bộ:

1. Service ID, owner team và repository reference.
2. Môi trường mục tiêu và deployment ID sau khi triển khai.
3. Reference tới observability profile/dashboard đã cấu hình.
4. Quy ước labels cho traces, metrics, alerts: serviceId, environmentId, tenant/scope khi phù hợp.
5. Policy profile áp dụng cho loại workload và môi trường.
6. Link runbook và kênh hỗ trợ.

Điều này giúp giảm manual mapping ngay từ đầu, nhưng **không được tự tạo giá trị health/compliance “pass” khi source chưa đánh giá**.

### Khi deployment thay đổi

Runtime và CI/CD cập nhật thông tin phiên bản, rollout status và artifact digest từ nguồn. Catalog có thể cập nhật reference và snapshot theo sự kiện hoặc polling. SLI, alert và assessment tiếp tục do các provider tương ứng đánh giá.

### Khi service được chuyển owner hoặc đổi tên

Phải cập nhật mapping, links và quyền xem theo ID ổn định; tránh làm mất lịch sử incidents, đánh giá policy hoặc dashboard. Cần kiểm tra alias/redirect nếu URL hoặc slug cũ đã được sử dụng ở nơi khác.

### Khi decommission

Tài nguyên và dữ liệu có thể vẫn tồn tại sau khi application ngừng chạy. Catalog nên phản ánh lifecycle “retiring/retired” theo thẩm quyền và cập nhật/thu hồi links, alerts, runbooks theo quy trình; không xóa lịch sử kiểm toán hoặc bằng chứng tuân thủ cần lưu giữ chỉ vì service entry không còn active.

## 16. Vận hành tích hợp: khi nguồn hỏng phải có phương án

Liên kết nhiều provider tạo thêm dependency. IDP cần có **hợp đồng vận hành với mỗi integration** thay vì giả định API nguồn luôn hoạt động.

| Sự cố tích hợp | Dấu hiệu | Phản ứng nên có |
| --- | --- | --- |
| Monitoring API timeout | Health/alert không tải hoặc quá cũ. | Timeout, retry giới hạn, circuit breaker, hiển thị Unavailable/Stale. |
| Webhook mất sự kiện | Catalog giữ trạng thái cũ. | Reconcile định kỳ, theo dõi lag và đối soát ID. |
| Duplicate/out-of-order events | Alert bị đếm trùng hoặc snapshot cũ ghi đè mới. | Dedupe theo event ID/version, kiểm tra event time và source revision. |
| Token của adapter hết hạn | Không lấy được thông tin. | Theo dõi authentication error, rotation, thông báo owner integration. |
| Service rename/di chuyển runtime | Mapping cũ trả Not Found. | Giữ stable IDs, đồng bộ mapping và alias có kiểm soát. |
| Monitoring provider đổi schema | Parser trả sai trạng thái. | Adapter versioning, contract tests, cảnh báo schema drift. |
| Policy evaluator ngừng chạy | Scorecard vẫn hiện pass cũ. | Hiển thị last evaluated, freshness và trạng thái Unknown theo quy tắc. |
| Thiếu quyền xem evidence | Một số người thấy trống hoặc lỗi. | Hiển thị Restricted, không sao chép dữ liệu gốc vượt quyền. |

### Ai vận hành các phần?

- **Platform/catalog team:** định danh service, mapping, adapters, cache, UI, độ mới và trải nghiệm lỗi.
- **Monitoring/alerting owner:** định nghĩa và vận hành provider metrics, alert rules và truy vấn health.
- **Policy/compliance owner:** quy tắc, assessment engine, evidence và exception decisions.
- **Application owner:** nhãn/metadata đúng, SLI có ý nghĩa, runbook, triage và khắc phục service.
- **Security/identity owner:** kiểm quyền, bảo vệ dữ liệu và audit khi truy cập hoặc thao tác.

Những vai trò có thể cùng nằm trong một team, nhưng trách nhiệm **nguồn gốc dữ liệu** phải được ghi rõ để điều tra nhanh khi kết quả hiển thị sai.

## 17. Kiểm thử tích hợp để tránh “hai sự thật”

Test không chỉ kiểm tra API trả HTTP 200, mà phải xác minh **ngữ nghĩa và độ mới** trong các trường hợp thực tế.

| Test case | Kỳ vọng |
| --- | --- |
| Deployment staging failing, production healthy. | Hai môi trường hiển thị riêng, không làm production đỏ vì staging. |
| Runtime healthy, SLI degraded. | Hiển thị cả hai chiều với nhãn nguồn và cửa sổ. |
| Alert firing rồi resolved. | Cập nhật trạng thái theo provider; không để alert “ma” sau reconciliation. |
| Webhook cũ đến sau bản ghi mới. | Không ghi đè snapshot mới bằng dữ liệu quá hạn. |
| Monitoring mất kết nối. | Dữ liệu Stale/Unavailable, không khẳng định “0 alerts”. |
| Policy fail có waiver còn hiệu lực. | Fail + waiver, không giả mạo pass. |
| Waiver hết hạn. | Quyết định hiệu lực được đánh giá lại tại nguồn. |
| User không có quyền xem security evidence. | Restricted/Forbidden và không rò rỉ chi tiết. |
| Service đổi tên nhưng giữ ID. | Mapping vẫn đúng; links cũ được xử lý. |
| Shared database alert. | Không gán nhầm duy nhất một consumer hoặc đếm trùng vô tội vạ. |

**Contract tests** giữa adapter và provider giúp phát hiện đổi schema. **Data reconciliation tests** giúp phát hiện dịch vụ mồ côi, link lỗi hoặc nhãn thiếu. **UX tests** giúp biết developer có hiểu sự khác nhau giữa Health, Alerts và Compliance hay không.

## 18. Đo thành công của tính năng catalog liên kết

Mục tiêu không phải tăng số lượng widgets trong portal; mục tiêu là **giúp người dùng ra quyết định nhanh hơn và tin cậy hơn**.

| Mục tiêu | Chỉ số gợi ý | Cách diễn giải |
| --- | --- | --- |
| **Khám phá nhanh** | Thời gian tìm owner, health dashboard, alert hoặc assessment của service. | Đo trên nhiệm vụ người dùng thật, không chỉ page views. |
| **Liên kết đúng** | Tỷ lệ service có monitoring/alert/compliance mapping hợp lệ. | Phân nhóm theo workload và environment. |
| **Dữ liệu mới** | Tỷ lệ snapshots nằm trong freshness budget, lag p50/p90. | Theo loại nguồn; không gộp mọi tín hiệu vào một TTL. |
| **Trạng thái đáng tin** | Tỷ lệ đối soát khớp nguồn; số conflict và stale incidents. | Kiểm chứng cả mapping lẫn semantics. |
| **Chất lượng compliance** | Tỷ lệ assessments có policy version và evidence ref đầy đủ. | Không đồng nhất với tỷ lệ service pass. |
| **Bảo mật** | Số trường hợp truy cập vượt quyền, tỷ lệ adapter dùng quyền tối thiểu. | Hiệu quả tổng hợp không được đánh đổi quyền. |
| **DX** | Task success, số lần chuyển công cụ/hỏi người khác, mức hài lòng. | Catalog nên giảm phối hợp nhưng vẫn dẫn đến nguồn khi cần. |
| **Độ tin cậy tích hợp** | Provider API error, adapter failures, sync lag và MTTR. | Platform team có thể quản lý quality của tính năng. |

### Ví dụ định nghĩa đo freshness

Với tập snapshot đúng loại và scope, có thể định nghĩa:

\[
\text{Freshness coverage}
=
\frac{\text{số snapshot thỏa ngân sách độ mới}}{\text{tổng số snapshot cần có}}
\times 100\%
\]

Cần thống nhất **“snapshot cần có”**: một service chưa cấu hình monitoring có được tính vào mẫu số hay được ghi riêng là Not Configured? Hai cách cho câu trả lời khác nhau; nên báo cả **coverage cấu hình** và **freshness trong tập đã cấu hình**.

### Đo trải nghiệm qua tình huống

Ví dụ nhiệm vụ: “Khi orders-api production có tỉ lệ lỗi tăng, hãy tìm owner, SLI 5 phút, alerts đang firing và incident liên quan”. Đo người dùng có hoàn tất đúng không, mất bao lâu, có mở nguồn gốc khi cần và có bị nhầm dữ liệu staging/production không.

Nếu một trang catalog tải rất nhanh nhưng dữ liệu thường stale, thành công về UX kỹ thuật chưa phải thành công của sản phẩm.

## 19. Lộ trình triển khai theo từng vòng

Nên phát triển tính năng liên kết trên **một nhóm service và một tập tín hiệu hữu ích**, không cần kết nối mọi provider ngay.

### Vòng 1 — Xác định câu hỏi của người dùng

Quan sát developer/on-call khi tìm health, alerts và compliance. Chọn những câu hỏi thường gặp: “Service này healthy ở production không?”, “Ai đang nhận alert?”, “Control nào fail và bằng chứng ở đâu?”.

### Vòng 2 — Lập data ownership matrix

Thống nhất nguồn có thẩm quyền cho **owner, deployment, SLI/SLO, alert state, incident state, policy definition và assessment**. Định nghĩa scope, identifier và deep link mẫu. Không chấp nhận một bảng “overall status” không rõ cách tính.

### Vòng 3 — Chỉ liên kết, chưa tổng hợp

Gắn monitoring, alert và assessment references vào metadata của một số service. Kiểm tra link đến đúng service, environment, tenant và đúng quyền. Đây có thể là mức sản phẩm đủ hữu ích khi nguồn UI đã tốt.

### Vòng 4 — Tóm tắt có provenance

Thêm adapter đọc status có sourceRef, observedAt, evaluatedAt, freshness và link. Bắt đầu với read-only summary; không xây chức năng điều khiển/acknowledge trước khi hiểu authorization và audit.

### Vòng 5 — Kiểm thử failure và drift

Thử API timeout, cache stale, alerts đã resolved, compliance waiver, thiếu quyền, rename service, shared resource và out-of-order events. Có reconciliation job và kênh báo lỗi mapping.

### Vòng 6 — Đo lường rồi mở rộng

Đo coverage, freshness, mapping accuracy, task success và thời gian triage. Khi giá trị đã rõ và ownership vận hành đủ vững, mở rộng sang thêm team, provider, environment hoặc tiêu chuẩn.

~~~mermaid
flowchart LR
    A["Xác định nhu cầu và source owners"]
    B["Stable IDs + source references"]
    C["Deep links đúng scope"]
    D["Read-only summaries có provenance"]
    E["Freshness + reconciliation + auth"]
    F["DX / reliability measurement"]
    A --> B --> C --> D --> E --> F
    F -. "feedback và mở rộng" .-> A
~~~

Không bắt buộc mọi tổ chức đi theo đúng các giai đoạn. Điều cốt lõi là **không tăng độ phức tạp tích hợp nhanh hơn khả năng vận hành và đối soát**.

## 20. Những anti-pattern cần tránh

| Anti-pattern | Vì sao nguy hiểm | Cách thiết kế phù hợp |
| --- | --- | --- |
| **Ghi tay health = green trong metadata.** | Trạng thái không phản ánh runtime, nhanh lỗi thời. | Đọc từ provider, hiển thị source/time và freshness. |
| **Catalog tự có bảng alert state riêng.** | Acknowledge/silence ở hai nơi mâu thuẫn. | Dùng provider API làm thẩm quyền; catalog chỉ làm UI nếu có contract. |
| **Một màu tổng hợp cho mọi tín hiệu.** | Che giấu service healthy nhưng compliance fail, hoặc ngược lại. | Tách Health, Alerts, SLO, Compliance thành các chiều. |
| **Suy “không có dữ liệu” thành pass/healthy.** | Cảm giác an toàn giả khi integration hỏng. | Hiển thị Unknown/Not Configured/Unavailable. |
| **Chỉ dùng tên service để match alert.** | Dễ lẫn staging, production và service có tên giống nhau. | Stable IDs, mapping theo scope và đối soát. |
| **Lấy snapshot cuối cùng không có thời gian.** | Người dùng tin vào dữ liệu cũ. | observedAt, ingestedAt, evaluatedAt và TTL theo tín hiệu. |
| **Last write wins bất kể nguồn.** | Provider ít tin cậy ghi đè nguồn có thẩm quyền. | Ownership theo thuộc tính, scope và quy tắc conflict rõ. |
| **Điểm scorecard thay thế enforcement.** | Sửa điểm UI có thể che vi phạm policy thực. | Đánh giá có evidence, enforcement tại API/CI/IAM/IaC. |
| **Waiver biến fail thành pass.** | Mất khả năng phân biệt rủi ro và ngoại lệ. | Hiển thị trạng thái rule và quyết định ngoại lệ riêng. |
| **Copy toàn bộ logs/scan vào catalog.** | Tăng rủi ro dữ liệu, chi phí và sai quyền. | Tóm tắt tối thiểu, deep link và authorization đúng. |
| **Không có owner cho adapter.** | Lỗi mapping kéo dài, không ai biết sửa ở đâu. | Gắn owner, runbook, telemetry và version cho integration. |
| **Đồng nhất desired với observed.** | Catalog báo đã deploy dù runtime chưa hội tụ. | Hiển thị khác biệt và link nguồn. |

## 21. Bài tập tình huống: catalog báo xanh trong lúc production đang lỗi

Công ty A sử dụng một catalog cho 80 service. Mỗi entry có owner, repository và ba trường tự cập nhật hằng giờ: health, alertCount, complianceScore. Dữ liệu health được lấy từ một script kiểm tra pod readiness; alertCount đồng bộ từ Alertmanager; complianceScore được một pipeline tính từ các bản ghi scan. Mới đây:

- Production của orders-api có lỗi nghiệp vụ 5xx nhưng pod vẫn ready.
- Alertmanager có hai alerts firing; catalog vẫn hiển thị alertCount = 0 vì token của adapter hết hạn.
- Policy evaluator đã đổi rule yêu cầu backup; catalog vẫn hiển thị “100% compliant” từ đánh giá cũ.
- Một developer có thể sửa trực tiếp complianceScore ở trang quản trị catalog.
- Khi bấm “View source”, URL monitoring mở dashboard chung không có filter environment.

**Yêu cầu phân tích:**

1. **Phân loại nguồn:** xác định nguồn có thẩm quyền cho readiness, availability SLI, alert state, incident state, policy rule, evaluation và owner.
2. **Tìm sai ngữ nghĩa:** vì sao pod readiness xanh không phủ định lỗi nghiệp vụ 5xx? ComplianceScore cũ gây hiểu sai ở đâu?
3. **Thiết kế mapping:** đặt serviceId, environmentId, provider refs và các nhãn telemetry để tránh ghép nhầm staging/production.
4. **Thiết kế snapshot:** đề xuất schema tối thiểu có sourceRef, observedAt/evaluatedAt, ingestedAt, freshness, state và deep link.
5. **Khôi phục độ tin cậy:** khi token monitoring hết hạn, UI hiển thị gì? Adapter retry, rotation và cảnh báo vận hành ra sao?
6. **Chặn nguồn sự thật cạnh tranh:** trường nào nên read-only? Nếu muốn acknowledge alert từ catalog, cần gọi API có thẩm quyền và audit thế nào?
7. **Compliance:** xử lý rule version mới, assessment chưa chạy, fail có waiver và evidence ra sao?
8. **Phân quyền:** làm cách nào để không tiết lộ incident security hoặc chi tiết IAM cho user không có quyền?
9. **Đo kết quả:** chọn tối thiểu một metric cho mapping accuracy, một cho freshness, một cho security và hai chỉ số developer experience.

### Một phương án trả lời tham khảo

Giữ health theo **hai hàng độc lập**: readiness từ runtime và availability SLI từ monitoring. Khi adapter alerting hỏng, chuyển alert summary sang **Unavailable/Stale**, không hiển thị số 0. Compliance giữ **rule version, assessment timestamp và kết quả từng control**, chặn việc sửa điểm trực tiếp nếu điểm thuộc engine đánh giá. Mỗi card có deep link tới provider với filter service/environment. Toàn bộ trạng thái tổng hợp chỉ là **read-only projection** từ các nguồn được xác định.

Không cần xây một hệ thống incident hay policy evaluator mới để sửa những vấn đề này; cần **mô hình dữ liệu có provenance, hợp đồng tích hợp và trách nhiệm vận hành rõ**.

## 22. Ghi nhớ

- **Service catalog là điểm khám phá và liên kết**, không nên trở thành bản sao có thẩm quyền cạnh tranh với monitoring, alerting, incident management hay policy enforcement.
- **Nguồn sự thật được xác định theo thuộc tính và phạm vi:** runtime observed, Git desired, monitoring SLI, Alertmanager alerts và policy evaluator assessments có những vai trò khác nhau.
- **Health, alerts và compliance là ba chiều độc lập**; mỗi chiều phải có ý nghĩa, nguồn, environment, thời gian và bằng chứng phù hợp.
- **Stable IDs, provider references và deep links đúng ngữ cảnh** quan trọng hơn những phép match mơ hồ dựa trên tên service.
- **Snapshot/caching có thể chấp nhận** khi read-only, gắn provenance, freshness budget, điều kiện hết hạn và reconciliation; stale không được mặc định là healthy.
- **Scorecard thể hiện posture; policy enforcement bảo vệ hệ thống** tại những điểm có thẩm quyền. Fail có waiver không đồng nghĩa pass.
- **Tích hợp phải bảo toàn quyền truy cập**: hiển thị tóm tắt cần thiết, tránh sao chép logs/evidence nhạy cảm và không vượt quyền của nguồn gốc.
- **Vận hành và đo kết quả** bằng mapping accuracy, freshness, adapter reliability, coverage, compliance evidence và tốc độ developer tìm được thông tin đáng tin.

**Câu hỏi tự ôn tập:** Khi service catalog hiển thị orders-api “Healthy, 0 alerts, 100% compliant”, bạn cần biết **ít nhất những nguồn, phạm vi, thời điểm, quy tắc đánh giá và đường bằng chứng nào** để có thể tin các kết luận đó? Nếu một provider tạm thời không truy cập được, catalog phải thay đổi cách hiển thị ra sao?
