# Mối liên hệ giữa IDP, Platform Engineering, DevOps và SRE

Một doanh nghiệp muốn triển khai phần mềm nhanh hơn, ổn định hơn và an toàn hơn thường đồng thời nhắc tới **DevOps**, **Platform Engineering**, **Internal Developer Platform (IDP)** và **Site Reliability Engineering (SRE)**. Các thuật ngữ này liên quan trực tiếp, nhưng không cùng loại: có thuật ngữ mô tả **nguyên tắc làm việc**, có thuật ngữ mô tả **cách xây dựng sản phẩm nội bộ**, có thuật ngữ là **sản phẩm được cung cấp**, và có thuật ngữ là **phương pháp kỹ thuật để đạt độ tin cậy**.

Nếu dùng chúng như những tên gọi thay thế nhau, tổ chức dễ giao sai trách nhiệm: lập một “đội DevOps” chỉ để nhận ticket, xây portal rồi coi như đã có platform, hoặc chuyển mọi sự cố ứng dụng cho SRE. Để thiết kế IDP hữu ích, cần làm rõ quan hệ giữa các thực hành này và hành trình thực tế của lập trình viên.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được xem là **sản phẩm nội bộ giúp developer tự tạo dịch vụ, cấp tài nguyên và triển khai qua golden paths**. Service catalog, software templates, self-service API, policy/guardrails, vận hành nền tảng và đo trải nghiệm phát triển là những năng lực phục vụ mục tiêu đó. DevOps định hướng cách các nhóm cộng tác; Platform Engineering tổ chức việc xây sản phẩm; SRE đóng góp những nguyên tắc kiểm soát độ tin cậy.

## 1. Bốn khái niệm nhìn từ một bảng so sánh

| Khái niệm | Bản chất | Câu hỏi trọng tâm | Ví dụ kết quả |
| --- | --- | --- | --- |
| **DevOps** | Văn hóa, nguyên tắc và thực hành phối hợp phát triển - vận hành, tự động hóa và phản hồi liên tục. | Làm thế nào để thay đổi phần mềm đến người dùng an toàn, nhanh và với trách nhiệm chung? | Các nhóm cùng sở hữu vòng đời thay đổi, CI/CD và phản hồi vận hành. |
| **Platform Engineering** | Kỷ luật xây dựng và vận hành nền tảng như **sản phẩm cho khách hàng nội bộ**. | Cung cấp khả năng gì để các nhóm ứng dụng tự chủ mà giảm gánh nặng công cụ và quy trình? | Đội platform nghiên cứu nhu cầu, thiết kế golden paths, API, hỗ trợ và cải tiến IDP. |
| **Internal Developer Platform (IDP)** | Tập hợp năng lực, hợp đồng và trải nghiệm tự phục vụ; là **sản phẩm** được xây và dùng. | Developer có thể tạo, cấp tài nguyên, triển khai và vận hành dịch vụ thế nào theo chuẩn tổ chức? | Catalog, template, self-service API, workflow, guardrails, tài liệu và liên kết quan sát. |
| **Site Reliability Engineering (SRE)** | Cách tiếp cận kỹ thuật áp dụng thực hành phần mềm vào vận hành và độ tin cậy dịch vụ. | Định nghĩa, đo, duy trì và cải thiện mức độ tin cậy cần thiết thế nào với chi phí phù hợp? | SLI/SLO, error budget, tự động hóa toil, xử lý sự cố, capacity planning và phục hồi. |

**Không có quan hệ sở hữu bắt buộc theo tên gọi.** Một đội có thể làm cả Platform Engineering lẫn SRE; doanh nghiệp khác có đội platform, SRE và ứng dụng riêng. DevOps không nhất thiết là tên của một đội. IDP cũng không bắt buộc phải dùng một công cụ, một cloud hoặc một kiến trúc duy nhất.

### Ví dụ nhanh

Một developer muốn đưa API mới vào staging. **DevOps** định hướng rằng quá trình này cần tự động, có phản hồi và trách nhiệm xuyên từ mã đến vận hành. **Platform Engineering** tìm hiểu các bước bị tắc và xây **IDP** cung cấp template, deployment workflow và tài nguyên theo chuẩn. **SRE** giúp xác định health check, quan sát, điều kiện rollout, mục tiêu độ tin cậy và cách xử lý khi hệ thống lỗi. Developer dùng các khả năng ấy để đưa tính năng nghiệp vụ đến người dùng.

## 2. Bản đồ quan hệ giữa triết lý, sản phẩm và thực hành

~~~mermaid
flowchart TB
    GOAL["Mục tiêu: cung cấp phần mềm nhanh, an toàn, đáng tin"]
    DEVOPS["DevOps: cộng tác, tự động hóa, trách nhiệm chung, phản hồi"]
    PE["Platform Engineering: platform as a product"]
    SRE["SRE: reliability engineering, SLO, toil, incident response"]
    IDP["Internal Developer Platform"]
    CAP["Golden paths, catalog, templates, self-service API"]
    GUARD["Guardrails, CI-CD, IaC, observability"]
    TEAM["Application teams"]
    USERS["Người dùng cuối"]

    GOAL --> DEVOPS
    DEVOPS -->|"định hướng dòng chảy"| PE
    DEVOPS -->|"định hướng vận hành"| SRE
    PE -->|"xây và vận hành"| IDP
    SRE -->|"chuẩn tin cậy và thực hành"| IDP
    IDP --> CAP
    IDP --> GUARD
    CAP -->|"tự phục vụ"| TEAM
    GUARD -->|"an toàn và phản hồi"| TEAM
    SRE <-->|"phối hợp tin cậy"| TEAM
    TEAM -->|"phát triển, triển khai và vận hành"| USERS
    USERS -. "phản hồi hành vi sản phẩm" .-> TEAM
    TEAM -. "phản hồi trải nghiệm developer" .-> PE
~~~

Sơ đồ là **mô hình liên hệ**, không phải sơ đồ tổ chức: DevOps không phải cấp quản lý của Platform Engineering hoặc SRE; SRE không nhất thiết là bộ phận kiểm duyệt mọi lần phát hành. Cả ba hướng thực hành có thể bổ sung cho nhau trong những cấu trúc đội nhóm khác nhau.

Có thể hiểu:

- **DevOps** đưa ra định hướng: rút ngắn vòng phản hồi, giảm rào cản giữa phát triển và vận hành, tự động hóa và cải tiến liên tục.
- **Platform Engineering** hiện thực một phần định hướng bằng cách cung cấp công cụ, khả năng và lộ trình như một sản phẩm nội bộ có người sử dụng.
- **IDP** là bề mặt khả năng và hợp đồng mà developer trực tiếp sử dụng, gồm cả hệ thống phía sau.
- **SRE** đóng góp cách đặt mục tiêu tin cậy, cơ chế tự động hóa và phản ứng với sự cố; những thực hành này có thể được tích hợp vào IDP và quá trình vận hành các dịch vụ.

## 3. DevOps: nền tảng văn hóa và nguyên tắc phối hợp

DevOps xuất hiện từ nhu cầu giảm xung đột giữa tốc độ phát triển và việc duy trì hệ thống ổn định. Những vấn đề quen thuộc là nhóm phát triển bàn giao một bản build rồi coi như xong, trong khi nhóm vận hành phải hiểu, triển khai và xử lý sự cố mà không tham gia vào các quyết định thiết kế từ đầu.

Những đặc điểm cốt lõi:

1. **Trách nhiệm chung đối với vòng đời phần mềm:** phát triển, bảo mật, phát hành và vận hành không hoạt động như những hàng rào bàn giao tuyệt đối.
2. **Thay đổi nhỏ, thường xuyên, có thể kiểm chứng:** xây dựng pipeline, kiểm thử và phản hồi để giảm nguy cơ dồn nhiều thay đổi trong một lần phát hành.
3. **Tự động hóa những thao tác lặp lại:** kiểm thử, build, cấp tài nguyên, triển khai, kiểm tra cấu hình và thu thập dữ liệu vận hành khi phù hợp.
4. **Phản hồi liên tục:** từ kiểm thử, telemetry, sự cố và phản hồi người dùng để cải thiện sản phẩm cũng như cách làm việc.
5. **Học từ sự cố và cải tiến hệ thống:** điều tra nguyên nhân kỹ thuật và tổ chức, cải thiện quy trình để tránh lặp lại.

DevOps **không mặc định nghĩa là** phải chọn Kubernetes, Terraform, một cloud provider hoặc có đội mang tên “DevOps”. Những công cụ có thể giúp triển khai nguyên tắc nhưng không thay thế văn hóa và trách nhiệm.

### Vì sao tổ chức theo DevOps vẫn cần platform?

Khi số lượng team và dịch vụ tăng, mỗi nhóm tự xây pipeline, manifest, monitoring, cơ chế cấp quyền và thao tác cloud có thể khiến **gánh nặng nhận thức** tăng mạnh. Cả tổ chức theo DevOps vẫn có thể gặp nhiều công việc lặp lại, cấu hình không nhất quán và khó tuân thủ chính sách.

Platform Engineering tập trung **đóng gói những công việc chung thành sản phẩm dùng lại**. Đây là cách giúp nhiều nhóm thực hành DevOps hiệu quả hơn, không phủ nhận trách nhiệm vận hành của nhóm ứng dụng.

## 4. Platform Engineering: xây nền tảng như một sản phẩm nội bộ

Điểm nổi bật của Platform Engineering là **tư duy sản phẩm**, với developer và nhóm ứng dụng là **khách hàng nội bộ**. Đội platform cần hiểu hành trình người dùng thay vì đơn thuần tập hợp công cụ.

Một chu trình sản phẩm:

~~~mermaid
flowchart LR
    N["Khảo sát nhu cầu và ma sát"]
    D["Thiết kế capability / contract"]
    B["Xây template, API và workflow"]
    O["Vận hành và hỗ trợ"]
    M["Đo adoption, thời gian, độ tin cậy, hài lòng"]
    N --> D --> B --> O --> M --> N
~~~

Ví dụ, nhiều nhóm phải chờ hai ngày để được cấp PostgreSQL staging. Đội platform không chỉ tạo thêm nút “Request database”, mà cần:

- Hiểu loại database và gói tài nguyên nào phổ biến, ai có quyền dùng, những điều kiện bảo mật nào phải đáp ứng.
- Định nghĩa **capability** cấp database với đầu vào, đầu ra, quota, trạng thái, lỗi và quy trình thu hồi.
- Tự động hóa cấp tài nguyên qua IaC hoặc cloud API, kết hợp IAM, secrets manager và policy.
- Cung cấp giao diện API/CLI/portal có hướng dẫn, trạng thái tiến trình và cách xử lý lỗi.
- Đo thời gian chờ, tỷ lệ hoàn tất tự phục vụ, độ tin cậy và lượng can thiệp thủ công.

### Golden path là một quyết định sản phẩm

**Golden path** là cách được khuyến nghị và hỗ trợ tốt cho một loại hành trình, chẳng hạn “tạo HTTP service”, “triển khai batch worker” hoặc “cấp database staging”.

Một golden path tốt thường bao gồm:

| Yếu tố | Câu hỏi sản phẩm cần trả lời |
| --- | --- |
| **Đối tượng** | Nhóm người dùng và workload nào phù hợp với đường chuẩn? |
| **Mặc định** | Template, pipeline, logging, quyền và tài nguyên mặc định nào giảm quyết định không cần thiết? |
| **Hợp đồng** | Người dùng khai báo gì, hệ thống cam kết kết quả gì? |
| **Guardrails** | Kiểm tra quyền, quota, policy và điều kiện phát hành ở đâu? |
| **Vận hành** | Khi workflow lỗi, ai xử lý; người dùng theo dõi tiến trình thế nào? |
| **Phiên bản** | Khi tiêu chuẩn thay đổi, template và API cũ được hỗ trợ hoặc nâng cấp ra sao? |
| **Ngoại lệ** | Workload khác chuẩn có con đường hợp lệ, được kiểm soát hay không? |

Golden path không nhất thiết là mệnh lệnh bắt mọi service phải dùng cùng một runtime. Đường chuẩn cần làm cho trường hợp phổ biến dễ sử dụng hơn và cho phép ngoại lệ hợp lý khi có nhu cầu rõ ràng.

### Vì sao platform team không nên là “đội ticket trung tâm”?

Nếu mọi yêu cầu cấp namespace hoặc deploy phải chờ một kỹ sư platform nhấn nút, tổ chức đã **chuyển nút thắt sang một đội khác**. Đội platform nên ưu tiên xây khả năng tự phục vụ an toàn, giải quyết ngoại lệ và cải tiến sản phẩm. Các thao tác thực sự cần con người phê duyệt phải có tiêu chí rõ, không trở thành mặc định cho toàn bộ công việc.

## 5. IDP: sản phẩm mà Platform Engineering cung cấp

**Internal Developer Platform** có thể là tập hợp nhiều hệ thống kết nối bằng các hợp đồng và trải nghiệm nhất quán. Một IDP không nhất thiết có portal; developer có thể dùng **CLI, API, Git khai báo** hoặc giao diện web để thực hiện hành trình.

Các năng lực thường gặp:

| Capability trong IDP | Giá trị cho developer | Thành phần có thể liên quan |
| --- | --- | --- |
| **Service catalog** | Tìm service, owner, repository, dependency, dashboard và runbook. | Metadata API, tích hợp Git/runtime và portal. |
| **Software templates** | Khởi tạo ứng dụng với cấu trúc, test và pipeline được hỗ trợ. | Scaffolder, repository template, CI/CD. |
| **Golden paths** | Thực hiện hành trình từ yêu cầu đến dịch vụ sử dụng được. | Template, APIs, workflow, tài liệu, policies. |
| **Self-service API** | Tự cấp database, namespace, queue hoặc môi trường theo hợp đồng. | API gateway, IAM, workflow, IaC/cloud. |
| **Deployment capabilities** | Build, test, phát hành, theo dõi rollout và khôi phục. | CI/CD, artifact registry, GitOps, runtime. |
| **Guardrails** | Được hướng dẫn và bảo vệ trong các giới hạn đã công bố. | Policy as code, IAM, quota, security gates. |
| **Observability integration** | Tìm logs, metrics, traces, alerts và trạng thái service nhanh. | Monitoring/tracing stack, catalog, runbook. |
| **Lifecycle management** | Nâng cấp, mở rộng và thu hồi tài nguyên có trách nhiệm. | Workflow, IaC, inventory, dependency tracking. |

**Portal khác platform:** portal là điểm khám phá và sử dụng; platform là khả năng đầu-cuối phía dưới. Một catalog đẹp không tự cấp database. Một nút “Create service” chỉ trả ticket chưa chứng minh khả năng tự phục vụ. Ngược lại, một CLI tự cấp tài nguyên đúng chính sách vẫn có thể là giao diện của IDP.

### Hợp đồng tự phục vụ là trọng tâm

Ví dụ capability **provision-database** nên công bố:

1. **Input:** team owner, environment, engine, plan, purpose và yêu cầu dữ liệu.
2. **Authorization và policy:** actor được phép không, quota còn không, network/backup/secret áp dụng thế nào?
3. **Output:** database usable, thông tin kết nối qua secret reference, resource ID và owner.
4. **Trạng thái:** requested, validating, provisioning, ready, failed, deleting hoặc các trạng thái tương đương có tài liệu.
5. **Điều kiện lỗi:** lỗi input, policy, capacity, provider, timeout; cách sửa hoặc retry.
6. **Vòng đời:** xem, nâng cấp, khôi phục, thu hồi và xử lý dữ liệu khi xóa.

Nếu hợp đồng chỉ nói “đã nhận yêu cầu”, developer sẽ khó biết lúc nào thật sự có thể triển khai ứng dụng. Định nghĩa **done** phải dựa trên đầu ra có thể sử dụng và được kiểm chứng.

## 6. SRE: kỹ thuật độ tin cậy, không chỉ là trực xử lý sự cố

**Site Reliability Engineering (SRE)** áp dụng cách tư duy và công cụ kỹ thuật phần mềm vào những vấn đề vận hành để duy trì dịch vụ ở mức tin cậy phù hợp. Một nhiệm vụ quan trọng của SRE là làm cho độ tin cậy trở thành **đối tượng có thể định nghĩa, đo và thảo luận**, thay vì chỉ đánh giá cảm tính “hệ thống đang ổn”.

Các thực hành nổi bật:

- **SLI (Service Level Indicator):** thước đo hành vi dịch vụ mà người dùng quan tâm, ví dụ tỷ lệ request thành công hoặc latency của API.
- **SLO (Service Level Objective):** mục tiêu đặt trên SLI trong một khoảng đánh giá, ví dụ 99,9% request hợp lệ đáp ứng điều kiện thành công trong cửa sổ 30 ngày.
- **Error budget:** phần sai lệch được phép theo SLO, giúp thảo luận cân bằng tốc độ thay đổi và độ tin cậy.
- **Toil reduction:** giảm công việc vận hành thủ công, lặp lại và có thể tự động hóa.
- **Incident response:** phát hiện, phân loại mức độ, khắc phục, giao tiếp, khôi phục và học từ sự cố.
- **Capacity & performance engineering:** đánh giá tải, giới hạn, dự phòng và khả năng mở rộng.
- **Risk-aware change management:** thiết kế rollout, canary, rollback hoặc giảm tác động thay đổi khi rủi ro tăng.

### SLI, SLO và SLA khác nhau

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **SLI** | Một phép đo định lượng về chất lượng dịch vụ. | Tỷ lệ request hợp lệ trả kết quả thành công. |
| **SLO** | Mục tiêu cần đạt cho SLI trong cửa sổ cụ thể. | Tỷ lệ request thành công ít nhất 99,9% trong 30 ngày. |
| **SLA** | Cam kết dịch vụ với hệ quả được thỏa thuận khi không đạt, thường mang tính hợp đồng. | Cam kết với khách hàng hoặc đơn vị dùng dịch vụ, có điều khoản cụ thể. |

Không phải mọi nhóm nội bộ cần SLA mang tính hợp đồng. SLO là công cụ phối hợp thiết kế và vận hành; phải chọn dựa trên **nhu cầu người dùng** và mức độ quan trọng thực, thay vì đặt một con số thật cao theo thói quen.

### Ví dụ tính error budget

Với một SLI dựa trên **tỷ lệ thời gian đáp ứng điều kiện** và SLO giả định 99,9% trong **30 ngày**:

\[
T_{\text{cửa sổ}}=30\times24\times60=43\,200\text{ phút}
\]

\[
T_{\text{budget}}=(1-0{,}999)\times43\,200=43{,}2\text{ phút}
\]

Trong mô hình đo theo phút, budget tương đương **43,2 phút không đáp ứng điều kiện** trong cửa sổ. Nếu SLI là **tỷ lệ request thành công**, budget được tính theo **số request đủ điều kiện**, không thể tự chuyển chính xác thành phút downtime khi lưu lượng thay đổi. Cũng không nên diễn giải error budget là sự cho phép cố ý làm hỏng dịch vụ; nó là tín hiệu để ra quyết định theo chính sách đã thỏa thuận.

### SRE gắn với trách nhiệm vận hành ra sao?

SRE có thể làm việc theo nhiều mô hình: trực tiếp vận hành một tập dịch vụ quan trọng, tư vấn tiêu chuẩn cho nhóm ứng dụng, xây hạ tầng quan sát chung, hoặc thiết kế cơ chế phòng ngừa và phục hồi. Không có quy tắc rằng mọi lỗi production đều phải được “chuyển cho đội SRE”.

Một nhóm ứng dụng thường vẫn chịu trách nhiệm về hành vi nghiệp vụ, lỗi mã nguồn và tác động của thay đổi do mình phát hành. Trách nhiệm đối với runtime, networking, database được quản lý và platform API được phân theo mô hình sở hữu cụ thể của tổ chức.

## 7. SRE hỗ trợ thiết kế IDP như thế nào?

Những yêu cầu độ tin cậy nên được đưa vào **golden path** và **hợp đồng capability**, thay vì đợi tới khi một service đã gặp sự cố mới bổ sung.

| Thực hành SRE | Cách tích hợp vào IDP | Lợi ích |
| --- | --- | --- |
| **Health và readiness** | Template có endpoint kiểm tra, chiến lược rollout và cấu hình health. | Tránh báo deploy thành công khi workload chưa sẵn sàng. |
| **SLI/SLO** | Mẫu khai báo SLI/SLO theo loại workload; dashboard, alert gắn owner. | Có mục tiêu và tín hiệu để đánh giá độ tin cậy. |
| **Observability** | Golden path bật telemetry cơ bản và cung cấp đường tới logs, metrics, traces. | Giảm thời gian tìm nguyên nhân sự cố. |
| **Progressive delivery** | Capability deploy có canary/rolling strategy và điều kiện dừng. | Hạn chế tác động từ bản phát hành lỗi. |
| **Rollback/recovery** | Workflow có thông tin phiên bản trước, thao tác phục hồi được kiểm soát. | Khôi phục nhanh hơn khi triển khai gây lỗi. |
| **Capacity và quota** | Resource plans, default requests/limits, cảnh báo sức chứa. | Giữ hiệu năng và tránh sử dụng hạ tầng ngoài dự kiến. |
| **Incident readiness** | Catalog gắn owner, on-call, runbook và dashboard theo môi trường. | Xác định người hỗ trợ và hành động ban đầu nhanh. |
| **Toil reduction** | Self-service thay thao tác lặp; workflow có trạng thái, retry và idempotency. | Đội ứng dụng và vận hành bớt việc thủ công. |

Không phải tất cả workload cần cấu hình giống nhau. Batch job có chỉ số hoàn thành và độ trễ xử lý khác API đồng bộ; dịch vụ ít quan trọng không nhất thiết có cùng mức dự phòng như hệ thống giao dịch. **SRE đóng góp phương pháp chọn đúng mục tiêu**, còn platform đóng gói phương pháp đó thành trải nghiệm nhất quán.

### Độ tin cậy của IDP cũng cần SLO

IDP là hệ thống mà nhiều đội phụ thuộc. Nếu API cấp database liên tục lỗi hoặc workflow deploy thường bị kẹt, toàn tổ chức có thể chậm đưa thay đổi ra production.

Có thể định nghĩa SLI cho các capability:

- **API availability:** tỷ lệ yêu cầu hợp lệ được xử lý đúng hợp đồng.
- **Provisioning success rate:** tỷ lệ yêu cầu được cấp resource thành công, tách lỗi input/policy hợp lệ với lỗi hệ thống.
- **Provisioning latency:** thời gian từ khi yêu cầu hợp lệ tới khi resource ready; theo dõi p50/p90/p95.
- **Workflow stuck rate:** tỷ lệ lần chạy vượt ngưỡng thời gian theo từng loại tác vụ.
- **Catalog freshness:** độ mới của metadata quan trọng từ nguồn đã thống nhất.

SLO của **nền tảng** khác SLO của **dịch vụ nghiệp vụ chạy trên nền tảng**. Platform API đạt mục tiêu không bảo đảm orders-api cũng đạt mục tiêu; điều ngược lại cũng đúng.

## 8. Mô hình chia sẻ trách nhiệm giữa các nhóm

Trong các tổ chức, cách chia team khác nhau, nhưng **ranh giới quyền quyết định và hỗ trợ** phải được làm rõ. Bảng dưới là một mô hình tham khảo:

| Công việc | Application team | Platform Engineering | SRE / Reliability | Security / Compliance |
| --- | --- | --- | --- | --- |
| Thiết kế nghiệp vụ, API, dữ liệu của service | **Chủ trách nhiệm** | Cung cấp template/hướng dẫn | Tư vấn độ tin cậy khi cần | Tư vấn phân loại dữ liệu |
| Tạo dịch vụ qua golden path | Sử dụng và khai báo yêu cầu | **Chủ sản phẩm và capability** | Đưa ra tiêu chuẩn vận hành | Định nghĩa policy liên quan |
| CI/CD và workflow nền tảng | Quản lý build/test ứng dụng | **Vận hành khả năng dùng chung** | Cùng thiết kế rollout/rollback | Kiểm soát supply chain |
| Database self-service | Khai báo loại dữ liệu, mức cần thiết, owner | **Cung cấp API/cấp tài nguyên** | Tư vấn backup/recovery/capacity | Ràng buộc bảo mật/dữ liệu |
| Chọn SLI/SLO ứng dụng | **Cùng chịu trách nhiệm và xác nhận nhu cầu** | Cung cấp template/tooling | **Hướng dẫn phương pháp**, có thể đồng vận hành | Bổ sung yêu cầu tuân thủ |
| Xử lý lỗi nghiệp vụ production | **Chủ chính** | Hỗ trợ nếu liên quan nền tảng | Hỗ trợ/co-own theo mô hình đã thỏa thuận | Tham gia nếu có sự cố bảo mật |
| Sự cố platform API hoặc workflow | Xác nhận tác động người dùng | **Chủ chính** | Hỗ trợ điều tra/phục hồi theo phân công | Hỗ trợ nếu liên quan policy |
| Catalog và metadata service | Cập nhật thông tin do team sở hữu | **Thiết kế, tích hợp và vận hành catalog** | Dùng metadata cho incident | Kiểm tra thông tin/nhãn cần thiết |
| Quy định bảo mật và quyền | Tuân thủ, cung cấp ngữ cảnh | Tích hợp và cưỡng chế guardrails | Tư vấn tác động vận hành | **Chủ định nghĩa kiểm soát** |

Chữ **chủ chính** trong bảng là ví dụ về accountability theo công việc, không phải sơ đồ tổ chức mặc định. Nếu doanh nghiệp có đội vận hành database riêng hoặc SRE làm nhiệm vụ trực tiếp cho dịch vụ quan trọng, phải cập nhật thỏa thuận, ca trực, mức hỗ trợ và quy trình escalation.

### Phân biệt trách nhiệm xây nền tảng và trách nhiệm ứng dụng

Một nhóm platform có thể cam kết: “Các yêu cầu tạo PostgreSQL staging hợp lệ sẽ được xử lý bằng một workflow có trạng thái, quota, backup và liên kết hỗ trợ”. Nhóm ứng dụng cam kết: “Chúng tôi lựa chọn dung lượng và chính sách dữ liệu phù hợp, quản lý truy vấn, schema, tính đúng nghiệp vụ và khả năng sử dụng resource sau khi cấp”.

Đây là **hợp đồng trách nhiệm** cần được công bố trong tài liệu và kênh hỗ trợ; nếu không, khi có sự cố database chậm, cả hai đội có thể chờ nhau xử lý.

## 9. Hành trình đầu-cuối: tạo và triển khai service mới

Giả sử **team-orders** muốn tạo **orders-api**, dùng PostgreSQL staging và triển khai lần đầu. Cùng một yêu cầu thể hiện vai trò của bốn khái niệm:

| Giai đoạn | DevOps | Platform Engineering / IDP | SRE |
| --- | --- | --- | --- |
| **Xác định nhu cầu** | Đội ứng dụng và vận hành cùng hiểu yêu cầu. | Golden path và catalog mô tả dịch vụ phù hợp. | Đặt câu hỏi về mức độ tin cậy, dependency và dữ liệu. |
| **Khởi tạo** | Dùng repository, review, test và pipeline có phản hồi nhanh. | Template tạo repo, metadata owner, pipeline và cấu hình chuẩn. | Mẫu health, telemetry, runbook và readiness. |
| **Cấp tài nguyên** | Hạn chế bàn giao thủ công, kiểm tra sớm. | Self-service API kiểm quyền, quota và cấp PostgreSQL. | Gợi ý backup, capacity và phương án phục hồi. |
| **Triển khai** | Thay đổi nhỏ, kiểm thử và tự động hóa. | Workflow CI/CD/GitOps tới staging, trạng thái rõ. | Kiểm tra rollout, health và dấu hiệu lỗi. |
| **Vận hành** | Developer nhận và xử lý phản hồi hệ thống. | Catalog, dashboard và API vận hành dùng chung. | SLI/SLO, alert, incident response và cải tiến độ tin cậy. |

~~~mermaid
sequenceDiagram
    actor Dev as Application Developer
    participant IDP as IDP / Platform API
    participant Pol as Identity and Policy
    participant Work as Platform Workflow
    participant CI as Git / CI-CD
    participant Cloud as IaC / Runtime
    participant Obs as Observability

    Dev->>IDP: Tạo orders-api, owner=team-orders, env=staging
    IDP->>Pol: Xác thực quyền và quota
    alt Không đạt guardrails
       Pol-->>IDP: Từ chối với nguyên nhân
       IDP-->>Dev: Chỉ dẫn điều kiện cần sửa
    else Hợp lệ
       Pol-->>IDP: Cho phép
       IDP->>Work: Tạo run ID
       IDP-->>Dev: Trả request ID và trạng thái accepted
       Work->>CI: Tạo repo, pipeline, template
       Work->>Cloud: Cấp PostgreSQL và identity
       Cloud-->>Work: Resource ready
       Work->>CI: Test, build và deploy staging
       CI->>Cloud: Phát hành workload
       Cloud->>Obs: Gửi tín hiệu health, logs, metrics
       Obs-->>Work: Readiness đạt tiêu chí
       Work-->>IDP: Succeeded + kết quả
       IDP-->>Dev: Repo, endpoint, catalog, dashboard
    end
~~~

### Yêu cầu tự phục vụ dạng khai báo

Ví dụ minh họa, không phải một API chuẩn của mọi IDP:

~~~yaml
apiVersion: platform.example.org/v1alpha1
kind: ServiceRequest
metadata:
  name: orders-api
spec:
  owner: team-orders
  workload: http-api
  template:
    name: standard-http-service
    version: "3"
  environment: staging
  resources:
    database:
      engine: postgresql
      plan: small
  operations:
    observability: standard
    deploymentStrategy: rolling
~~~

Các hoạt động phía sau có thể được thực thi bất đồng bộ và song song. Một workflow **accepted** chưa phải **succeeded**; database **provisioning** chưa phải **ready**. Không nên báo hoàn thành cho đến khi đạt tiêu chí kết quả đã thỏa thuận.

### Đóng góp của từng hướng thực hành

**DevOps** làm rõ vì sao cần quy trình có phản hồi, tự động hóa và trách nhiệm xuyên vòng đời. **Platform Engineering** biến quy trình thành sản phẩm có API, template, tài liệu, trạng thái và hỗ trợ. **IDP** là thứ developer dùng để thực hiện yêu cầu. **SRE** giúp lựa chọn điều kiện health, telemetry, chiến lược rollout và mục tiêu reliability phù hợp.

## 10. Hành trình production: thay đổi, SLO và error budget

Tạo và triển khai staging là điểm bắt đầu. Khi triển khai production, các nhóm phải cân bằng **tần suất phát hành**, **rủi ro thay đổi** và **độ tin cậy người dùng thực nhận**.

Một golden path production có thể:

1. Xác nhận actor, service owner, môi trường, phiên bản artifact và kết quả kiểm thử.
2. Kiểm tra yêu cầu bảo mật, policy, dữ liệu, quyền và mức rủi ro của thay đổi.
3. Chọn chiến lược rollout phù hợp: rolling, canary, blue-green hoặc cách khác đã được hỗ trợ.
4. Đo SLI trong và sau rollout: error rate, latency, saturation hoặc tín hiệu đặc thù workload.
5. Dừng, rollback hay chuyển sang phê duyệt bổ sung khi vượt ngưỡng được quy định.
6. Ghi quyết định phát hành, kết quả, artifact version, actor và liên kết quan sát.

**SRE** có thể giúp xây chính sách dựa trên error budget: khi dịch vụ tiêu thụ budget nhanh, tổ chức xem xét giảm rủi ro thay đổi, ưu tiên sửa độ tin cậy và điều chỉnh tốc độ phát hành theo quyết định chung. **Platform Engineering** đóng gói các điều kiện, tín hiệu và workflow vào IDP. **DevOps** định hướng việc phát hành có phản hồi sớm và học từ kết quả.

Không nên mã hóa một chính sách kiểu “hết budget thì cấm mọi deploy” cho tất cả service. Một bản sửa lỗi khẩn cấp nhằm khôi phục độ tin cậy có thể là thay đổi cần thiết ngay cả khi budget đã cạn; quy tắc nên phân biệt loại thay đổi, mức rủi ro và quyền quyết định.

### Ba loại tiêu chí không được nhầm

| Tiêu chí | Ví dụ | Điều nó trả lời |
| --- | --- | --- |
| **Pipeline success** | Build, unit test, scan và deploy step kết thúc thành công. | Quy trình tự động hóa đã chạy đúng các bước? |
| **Deployment readiness** | Workload đã roll out và đáp ứng health checks ở môi trường mục tiêu. | Bản phát hành đã sẵn sàng về kỹ thuật? |
| **Service SLO** | Tỷ lệ request thành công và độ trễ trong cửa sổ đánh giá đạt mục tiêu. | Người dùng đang nhận chất lượng dịch vụ mong muốn? |

Một pipeline xanh không chứng minh SLO được đạt trong cả tháng; một SLO đang đạt cũng không đảm bảo lần rollout sắp tới không gây lỗi. IDP nên liên kết ba lớp trạng thái và giúp các đội đưa ra quyết định có đủ ngữ cảnh.

## 11. Hành trình sự cố: ai làm gì khi orders-api bị lỗi?

Giả sử sau khi deploy production, orders-api tăng tỷ lệ lỗi 5xx. Một cách phối hợp rõ ràng có thể diễn ra:

~~~mermaid
flowchart TD
    ALERT["Alert theo SLI hoặc triệu chứng người dùng"]
    TRIAGE["On-call/owner xác minh tác động và phạm vi"]
    CHECK{"Lỗi ứng dụng, nền tảng hay phụ thuộc?"}
    APP["Application team: kiểm tra code, config, dependency"]
    PLATFORM["Platform team: API, workflow, runtime chia sẻ"]
    SRE["SRE: hỗ trợ điều tra, phục hồi, kiểm soát rủi ro"]
    RECOVER["Mitigate / rollback / failover nếu phù hợp"]
    LEARN["Post-incident review và cập nhật guardrails"]

    ALERT --> TRIAGE --> CHECK
    CHECK --> APP
    CHECK --> PLATFORM
    APP <--> SRE
    PLATFORM <--> SRE
    APP --> RECOVER
    PLATFORM --> RECOVER
    SRE --> RECOVER
    RECOVER --> LEARN
    LEARN -. "cải tiến golden path và runtime" .-> PLATFORM
~~~

Quy trình cụ thể tùy hợp đồng on-call của tổ chức. Nhưng tất cả các đội nên dùng chung những thông tin cơ bản: **service owner, deployment version, lịch sử thay đổi, dashboard, logs, traces, phụ thuộc và runbook**.

IDP giúp làm những thông tin này **dễ tìm** trong catalog, chuẩn hóa **đường khôi phục** qua workflow được hỗ trợ và ghi lại hành động. SRE hỗ trợ kỹ thuật incident, giảm tác động, chọn tín hiệu quan trọng và phân tích nguyên nhân hệ thống. Nhóm ứng dụng cung cấp hiểu biết nghiệp vụ và chịu trách nhiệm xử lý lỗi thuộc mã/cấu hình của mình.

### Sau sự cố phải thay đổi điều gì?

Một post-incident review hiệu quả có thể dẫn đến:

- Bổ sung kiểm thử vào template hoặc pipeline để ngăn lỗi tương tự.
- Thêm health check hoặc điều kiện canary vào golden path.
- Cải thiện cảnh báo, dashboard, runbook hoặc mối quan hệ owner trong catalog.
- Thay đổi quota, timeout, retry policy hoặc cách cô lập tài nguyên.
- Làm rõ trách nhiệm hỗ trợ và quy trình escalation.

Những thay đổi đó trở thành **cải tiến sản phẩm platform** khi chúng giúp nhiều nhóm hưởng lợi. Không nên kết luận mọi sự cố đều do một cá nhân thiếu cẩn thận; cần nhìn vào điều kiện kỹ thuật và tổ chức khiến lỗi có thể xảy ra.

## 12. Ba vòng phản hồi cần khép kín

DevOps, Platform Engineering và SRE kết nối mạnh nhất qua **cơ chế phản hồi**:

| Vòng phản hồi | Dữ liệu đầu vào | Người nhận và hành động |
| --- | --- | --- |
| **Product feedback** | Người dùng gặp lỗi chức năng, latency, trải nghiệm dịch vụ. | Application team điều chỉnh sản phẩm, mã nguồn và ưu tiên nghiệp vụ. |
| **Developer experience feedback** | Tác vụ tạo service khó dùng, tài liệu thiếu, cấp tài nguyên chậm, workflow lỗi. | Platform team cải thiện template, API, portal, golden path và hỗ trợ. |
| **Reliability feedback** | SLI/SLO, sự cố, toil, capacity, rollback và thời gian phục hồi. | SRE cùng các team liên quan thay đổi thiết kế, cảnh báo, quy trình vận hành và tiêu chuẩn. |

~~~mermaid
flowchart LR
    DEV["Application developers"]
    PROD["Production service / người dùng cuối"]
    PLAT["IDP / Platform Engineering"]
    SRE["SRE / Reliability practices"]

    DEV -->|"thay đổi sản phẩm"| PROD
    PROD -. "sự cố, hành vi, phản hồi" .-> DEV
    DEV -->|"sử dụng golden path"| PLAT
    PLAT -. "API, template, hướng dẫn" .-> DEV
    DEV -. "friction, feature request" .-> PLAT
    PROD -. "SLIs, incidents" .-> SRE
    SRE -. "guardrails, reliability improvements" .-> PLAT
    SRE -. "đánh giá rủi ro, thực hành" .-> DEV
~~~

Nếu tổ chức chỉ theo dõi số lượng deployment mà không nghe phản hồi developer và độ tin cậy người dùng, sẽ khó biết việc “tăng tốc” có mang lại giá trị thực hay không.

## 13. Security và compliance cùng tham gia bằng guardrails

DevOps thường khuyến khích kiểm tra sớm và tự động hóa; Platform Engineering có thể đưa điều đó thành **policy và tiêu chuẩn dùng chung**; SRE hỗ trợ cân bằng rủi ro với khả năng vận hành.

Ví dụ tạo production database:

| Điều kiện | Nơi có thể thực thi | Trách nhiệm liên quan |
| --- | --- | --- |
| Actor được phép tạo loại tài nguyên? | Platform API kết hợp IAM/authorization. | Platform triển khai; security định nghĩa quyền; team tuân thủ. |
| Environment/region hợp lệ? | IaC policy, cloud restrictions, quota. | Platform/cloud/security. |
| Backup, mã hóa và secret đáp ứng tiêu chuẩn? | Chính sách provisioning, provider settings, kiểm tra trạng thái. | Security và SRE cùng định nghĩa tiêu chuẩn; platform hiện thực. |
| Sizing và capacity phù hợp? | Plans, quota, monitoring và quy trình ngoại lệ. | Platform, SRE, owner ứng dụng. |
| Có owner và dấu vết quyết định? | Workflow audit, catalog/resource labels. | Platform cung cấp cơ chế; nhóm ứng dụng khai báo chính xác. |

**Guardrail không phải chỉ là nút bị ẩn trên portal.** Nếu đường truy cập trực tiếp tới cloud hoặc API có thể vượt kiểm soát, cần ràng buộc tại IAM, CI/CD, policy as code hoặc admission nơi có khả năng cưỡng chế.

Đồng thời, kiểm soát nên **phân tầng theo rủi ro**. Việc tạo một database staging gói nhỏ có thể tự động khi đạt policy; việc truy cập dữ liệu production nhạy cảm có thể cần phê duyệt bổ sung. Mục tiêu là đường chuẩn an toàn, rõ ràng và nhanh; ngoại lệ có đường xử lý minh bạch.

## 14. Sự khác nhau giữa toil, cognitive load và handoff

Những thuật ngữ này thường xuất hiện khi nói về lý do cần IDP:

| Vấn đề | Biểu hiện | Cách tiếp cận |
| --- | --- | --- |
| **Toil** | Công việc vận hành lặp lại, mang tính tác nghiệp, dễ tăng theo quy mô. | SRE đề cao giảm toil; platform đóng gói tự động hóa vào capability. |
| **Cognitive load** | Developer phải hiểu quá nhiều công cụ, cấu hình và quy tắc ngoài nhu cầu nghiệp vụ. | Platform cung cấp abstraction, golden path và tài liệu theo ngữ cảnh. |
| **Handoff / waiting** | Yêu cầu phải đi qua nhiều team và hàng đợi. | DevOps tăng trách nhiệm xuyên luồng; IDP cung cấp self-service và trạng thái rõ. |
| **Inconsistent practices** | Mỗi nhóm có pipeline, quyền, logging và rollback khác nhau. | Platform thống nhất mẫu; SRE/security đưa tiêu chuẩn độ tin cậy và chính sách. |
| **Unknown ownership** | Khi có lỗi không tìm được người chịu trách nhiệm. | Catalog, owner, on-call, runbook và quy trình sự cố. |

Không phải mọi thao tác con người đều là toil. Đánh giá kiến trúc, quyết định có rủi ro cao hoặc thảo luận nghiệp vụ thường cần chuyên môn thực sự. Tự động hóa nên tập trung vào phần **lặp lại và đủ quy tắc**, giữ lại quyết định con người khi cần thiết.

## 15. Vận hành IDP như một sản phẩm có độ tin cậy riêng

Platform Engineering không kết thúc công việc khi một tính năng provisioning được đưa vào portal. IDP bản thân nó là **phần mềm production nội bộ**: nhiều đội phụ thuộc vào API, workflow, catalog, CI/CD tích hợp và tài liệu.

Cần có:

1. **Ownership:** rõ ai sở hữu capability, nhóm hỗ trợ, đường báo sự cố và ca trực phù hợp.
2. **Observability:** API latency, error rate, workflow queue, stuck runs, backend dependencies và tình trạng catalog sync.
3. **SLO / mục tiêu dịch vụ:** phân biệt portal availability, API availability, thành công của provisioning và khả năng hoàn tất tác vụ.
4. **Incident response:** runbook, rollback, khả năng khôi phục workflow và thông báo người dùng khi capability degrade.
5. **Versioning:** API, template, workflow và policy có version và chiến lược tương thích.
6. **Lifecycle:** tạo, cập nhật, xóa tài nguyên có khả năng kiểm toán và chính sách lưu giữ.
7. **Feedback:** biết nơi developer vướng, số lần phải nhờ con người và nguyên nhân thất bại.

### Những lỗi trạng thái cần phân biệt

| Trạng thái | Ý nghĩa | Không nên suy diễn |
| --- | --- | --- |
| Workflow **accepted** | Yêu cầu hợp lệ được tiếp nhận. | Resource đã cấp thành công. |
| Resource **ready** | Đã đạt tiêu chí tài nguyên có thể sử dụng. | Ứng dụng đã triển khai và khỏe. |
| Deployment **healthy** | Workload đang đáp ứng health kiểm tra. | SLO người dùng cuối đã được đảm bảo trong cả cửa sổ. |
| Platform capability **operational** | Capability đáp ứng tiêu chí hoạt động hiện tại. | Mọi ứng dụng sử dụng capability đều khỏe. |
| Service **SLO met** | Mục tiêu SLI đạt trong cửa sổ xác định. | Lần release tiếp theo chắc chắn an toàn. |

Một workflow chạy qua nhiều hệ thống có thể thành công một phần. Nên có **request ID**, trạng thái theo bước, retry **idempotent**, cơ chế phát hiện tài nguyên đã tạo và đường khôi phục. Không thể giả định mọi thao tác trên Git, cloud và runtime được hoàn tác như một giao dịch nguyên tử.

## 16. Đo lường: DevOps, IDP và SRE nhìn vào những tín hiệu nào?

Các nhóm có thể cùng hướng tới kết quả kinh doanh nhưng cần chỉ số khác nhau cho từng trách nhiệm.

| Góc nhìn | Chỉ số gợi ý | Cách dùng phù hợp |
| --- | --- | --- |
| **DevOps / flow** | Thời gian đưa thay đổi đến người dùng, tần suất triển khai, tỷ lệ thay đổi gây lỗi, thời gian khôi phục. | Hiểu tốc độ và độ ổn định của hoạt động phân phối phần mềm. |
| **Platform Engineering / DX** | Time to first deployment, self-service completion, tỷ lệ sử dụng golden path, số lần phải bàn giao, mức hài lòng. | Đo nền tảng có giảm ma sát cho developer không. |
| **IDP capability** | API success, provisioning latency, workflow failures, stuck runs, resource owner coverage. | Theo dõi chất lượng năng lực cụ thể. |
| **SRE / reliability** | SLI, SLO compliance, error-budget consumption, MTTR theo ngữ cảnh, toil, capacity, độ sẵn sàng phục hồi. | Kiểm soát độ tin cậy và ưu tiên thay đổi. |
| **Security / governance** | Tỷ lệ đạt policy, số ngoại lệ, quyền vượt phạm vi, audit completeness. | Đảm bảo tăng tốc vẫn trong giới hạn an toàn. |

Các chỉ số phân phối thường được gắn với DORA; định nghĩa và cách dùng cụ thể cần nhất quán theo phiên bản khung đo và nội bộ tổ chức. Chúng chịu ảnh hưởng của kiến trúc, cách làm việc, kỹ năng và nhu cầu nghiệp vụ, nên **không thể quy toàn bộ biến động cho IDP**.

### Ví dụ hệ chỉ số đầu-cuối

Chọn hành trình **“Tạo HTTP service và triển khai staging có observability”**:

- **Bắt đầu:** developer gửi một yêu cầu hợp lệ.
- **Kết thúc:** repository và pipeline hoạt động, deployment staging healthy, owner, logs và dashboard được liên kết.
- **DX:** thời gian từ yêu cầu đến kết quả; phần thời gian chờ; tỷ lệ tự phục vụ thành công; khảo sát độ dễ sử dụng.
- **Reliability:** tỷ lệ workflow thành công; lỗi theo bước; thời gian stuck; độ tin cậy API nền tảng.
- **Governance:** quyền truy cập, quota, nhãn owner, liên kết audit và cấu hình bảo mật có đạt yêu cầu không?

Trước khi cải tiến, cần đo một **baseline** cùng loại tác vụ. Khi so sánh trước/sau, xem p50/p90/p95, các trường hợp thất bại và phản hồi thực tế, tránh chỉ dùng trung bình hoặc chỉ đo tác vụ thành công. Không nên biến chỉ số cá nhân thành bảng xếp hạng năng suất developer.

### Ví dụ giả định về thời gian

| Thành phần hành trình | Trước có self-service | Sau thử nghiệm IDP | Ghi chú |
| --- | ---: | ---: | --- |
| Khởi tạo repo + pipeline | 75 phút | 15 phút | Template được kiểm thử. |
| Chờ cấp resource | 6 giờ | 10 phút | Chỉ các yêu cầu staging đạt policy. |
| Cấu hình deploy và quan sát | 90 phút | 25 phút | Golden path tích hợp runtime/dashboard. |
| **Tổng thời gian các bước tuần tự** | **8 giờ 45 phút** | **50 phút** | Số liệu minh họa, không phải đo đạc thực tế. |

Ví dụ chỉ giải thích cách đánh giá. Trong hoạt động thật có thể có bước chạy song song, thời gian ngoài giờ, độ trễ cloud, và thay đổi phân loại yêu cầu. Không được dùng các con số giả định làm bằng chứng hiệu quả của một nền tảng đang vận hành.

## 17. Những cách hiểu sai thường gặp

| Cách hiểu sai | Vì sao gây vấn đề | Cách nhìn phù hợp |
| --- | --- | --- |
| “DevOps là một đội chịu trách nhiệm deploy cho mọi nhóm.” | Tạo hàng đợi và bàn giao, dễ đánh mất trách nhiệm sản phẩm. | DevOps là nguyên tắc cộng tác và vận hành xuyên vòng đời, có thể được hiện thực trong nhiều mô hình team. |
| “Cài Backstage hoặc một portal tức là đã có IDP.” | Có UI nhưng không nhất thiết có API provisioning, policy, deployment hay lifecycle. | Đánh giá theo hành trình và đầu ra tự phục vụ. |
| “Platform Engineering chỉ là nhóm Kubernetes/Terraform.” | Tập trung công cụ, bỏ qua người dùng, contract, tài liệu và hỗ trợ. | Xây platform như một sản phẩm được đo theo nhu cầu developer. |
| “SRE phải sở hữu mọi sự cố production.” | Làm mờ trách nhiệm lỗi nghiệp vụ và thiết kế service. | Phân quyền on-call và trách nhiệm theo domain, shared infrastructure và thỏa thuận thực tế. |
| “SRE chỉ làm trực on-call.” | Không đầu tư kỹ thuật phòng ngừa, SLO, tự động hóa và capacity. | Giải quyết độ tin cậy có hệ thống và giảm toil. |
| “SLO càng cao càng tốt.” | Chi phí và độ phức tạp tăng mà chưa chắc phù hợp nhu cầu. | Chọn mục tiêu từ nhu cầu người dùng, khả năng vận hành và rủi ro. |
| “Golden path phải bắt buộc cho mọi workload.” | Nhu cầu đặc thù phải phá quy tắc hoặc đi đường ngầm. | Đường chuẩn được hỗ trợ tốt, có ngoại lệ rõ ràng. |
| “Portal khỏe thì IDP khỏe.” | API hoặc provisioning có thể lỗi trong khi website vẫn hoạt động. | Đo SLO theo capability và end-to-end journey. |
| “Tự động hóa cho phép bỏ kiểm soát.” | Có thể sai quyền, vượt quota hoặc gây sự cố dữ liệu. | Guardrails phải được thực thi đúng nơi và được audit. |
| “Platform chịu trách nhiệm hoàn toàn về SLO ứng dụng.” | Không phân biệt hệ thống dùng chung và mã nghiệp vụ. | SLO theo service, owner và hợp đồng trách nhiệm cụ thể. |

## 18. Lộ trình phối hợp khi bắt đầu xây IDP

Tổ chức không cần xây toàn bộ portal, runtime và bộ công cụ quan sát trong một lần. Nên bắt đầu từ một **hành trình người dùng có nút thắt rõ ràng**.

**Giai đoạn 1 — Hiểu nhu cầu và trách nhiệm.** Platform Engineering phỏng vấn developer, quan sát tác vụ, ghi thời gian chờ, phụ thuộc, lỗi và công cụ sử dụng. Application team cung cấp hành trình thật. SRE xác định các rủi ro quan trọng về vận hành và khả năng phục hồi; security nêu các điều kiện bắt buộc.

**Giai đoạn 2 — Thiết kế hợp đồng và golden path tối thiểu.** Chọn một workload phổ biến, ví dụ HTTP service. Định nghĩa owner, môi trường, input, output, quota, chính sách bảo mật, test, deployment, logging và điều kiện healthy. Không cần ngay lập tức hỗ trợ tất cả loại dịch vụ.

**Giai đoạn 3 — Thực hiện tự phục vụ.** Xây template, platform API và workflow tích hợp Git, CI/CD, IaC, runtime. Kiểm tra lỗi input, lỗi policy, trạng thái bất đồng bộ, retry và thất bại một phần.

**Giai đoạn 4 — Thiết kế trải nghiệm và hỗ trợ.** Cung cấp CLI, API, portal hay Git declarative phù hợp. Gắn catalog, docs, dashboard, runbook, request status và đường escalation.

**Giai đoạn 5 — Vận hành theo sản phẩm.** Theo dõi SLO của capability, mức adoption, lead time, completion rate, guardrail compliance và phản hồi developer. Chỉnh sửa lộ trình trước khi mở rộng thêm workload.

### Tiêu chí quyết định nên mở rộng

Một golden path nên được mở rộng khi **người dùng mục tiêu hoàn thành được tác vụ thực tế**, các trạng thái và lỗi dễ hiểu, chi phí hỗ trợ có thể quản lý, các kiểm soát đạt yêu cầu và có bằng chứng rằng nó giảm ma sát. Thêm nhiều template khi những mẫu đang có thường xuyên lỗi hoặc thiếu owner sẽ làm khối lượng vận hành tăng nhanh.

## 19. Bài tập tình huống: ai giải quyết nút thắt nào?

Một công ty có tám nhóm backend, một nhóm nền tảng và một số kỹ sư SRE. Mỗi nhóm tự duy trì pipeline và Kubernetes manifests. Tạo service mới thường cần gửi hai ticket xin namespace và database. Khi production lỗi, các đội không biết nên liên hệ SRE, nhóm ứng dụng hay platform. Portal hiện có chỉ chứa danh sách link đến repository và tài liệu.

Hãy lập đề xuất:

1. **DevOps:** xác định điểm bàn giao gây chờ, cách thiết kế feedback loop từ build, deploy và production tới nhóm ứng dụng.
2. **Platform Engineering:** chọn một golden path đầu tiên, chỉ rõ khách hàng nội bộ, capability, contract, trạng thái, tài liệu, owner và chiến lược adoption.
3. **IDP:** mô tả một yêu cầu tạo HTTP service có database staging, điều kiện bắt đầu/kết thúc, workflow tự phục vụ, guardrails, audit và quy trình retry.
4. **SRE:** xác định tối thiểu hai tín hiệu độ tin cậy, cách xây alert và runbook, cùng chiến lược rollout/khôi phục cho workload.
5. **Shared responsibility:** phân loại ai xử lý khi (a) service trả HTTP 500 do code; (b) provisioning API không cấp database; (c) runtime dùng chung bị sự cố; (d) policy từ chối request production.
6. **Đo lường:** chọn hai chỉ số developer experience, hai chỉ số chất lượng capability, hai chỉ số reliability và một chỉ số compliance.
7. **Giới hạn:** tình huống nào cần phê duyệt thực sự? Khi nào phải có ngoại lệ golden path? Ai quyết định và audit?

Một giải pháp có cơ sở cần trả lời **ai sở hữu**, **năng lực nào được cung cấp**, **người dùng làm được gì**, **trạng thái nào xác nhận thành công**, **ai tiếp nhận lỗi** và **dữ liệu nào chứng minh sự cải thiện**.

## 20. Ghi nhớ

- **DevOps** là nguyên tắc cộng tác, tự động hóa và phản hồi xuyên suốt vòng đời phần mềm; không đồng nghĩa một chức danh hay một công cụ.
- **Platform Engineering** xây và vận hành nền tảng như sản phẩm cho developer, ưu tiên giảm ma sát và gánh nặng nhận thức bằng hợp đồng, tài liệu và golden paths.
- **IDP** là sản phẩm tự phục vụ kết nối catalog, templates, API/workflow, CI/CD, IaC, runtime, guardrails và observability; có thể được truy cập qua portal, CLI, API hoặc Git.
- **SRE** cung cấp phương pháp kỹ thuật về reliability: SLI/SLO, error budget, giảm toil, capacity, progressive delivery, incident response và phục hồi.
- **Trách nhiệm phải rõ:** platform sở hữu khả năng dùng chung; nhóm ứng dụng sở hữu hành vi nghiệp vụ; SRE/security tham gia theo hợp đồng trách nhiệm và mức rủi ro thực tế.
- **Đo nhiều góc nhìn:** tốc độ thay đổi, trải nghiệm developer, chất lượng capability, độ tin cậy của ứng dụng/nền tảng và mức tuân thủ chính sách.

**Câu hỏi tự ôn tập:** Một nhóm nói “Chúng tôi đã có DevOps và SRE, tại sao còn cần Platform Engineering và IDP?”. Hãy giải thích bằng một hành trình tự tạo dịch vụ, cấp database, triển khai production và xử lý sự cố; chỉ ra vai trò cụ thể của cả bốn khái niệm, trách nhiệm của từng nhóm và cách đo kết quả.
