# Phân biệt Internal Developer Platform với Internal Developer Portal

Trong nhiều tổ chức, hai thuật ngữ **Internal Developer Platform** và **Internal Developer Portal** thường xuất hiện cùng nhau, thậm chí đều được gọi tắt là **IDP**. Chúng có quan hệ chặt chẽ nhưng mô tả **hai phạm vi khác nhau**. Nếu không phân biệt, tổ chức dễ đầu tư vào một giao diện tra cứu đẹp mắt rồi kỳ vọng mọi thao tác cấp tài nguyên, triển khai, phân quyền và vận hành sẽ tự động được giải quyết.

**Internal Developer Platform (nền tảng phát triển nội bộ)** là **sản phẩm nội bộ cung cấp các năng lực thực tế** để nhóm phát triển có thể tự tạo dịch vụ, cấp tài nguyên, triển khai, quan sát và quản lý vòng đời theo các **golden path** được hỗ trợ. Nền tảng bao gồm hợp đồng tự phục vụ, quy trình thực thi, tích hợp hạ tầng, chính sách bảo vệ và trách nhiệm vận hành.

**Internal Developer Portal (cổng dành cho lập trình viên nội bộ)** là **một điểm truy cập và tương tác** giúp lập trình viên khám phá thông tin, tìm dịch vụ và chủ sở hữu, đọc tài liệu, sử dụng template, xem trạng thái hoặc kích hoạt tác vụ tự phục vụ. Portal có thể là phần rất quan trọng của trải nghiệm IDP nhưng **không đại diện cho toàn bộ năng lực của nền tảng**.

Có thể ghi nhớ mối quan hệ:

> **Platform cung cấp khả năng và cam kết thực hiện; portal giúp con người khám phá và sử dụng những khả năng đó.**

Phân biệt này không dựa vào việc portal có hay không có nút “Create service”. Một portal có thể khởi động workflow phức tạp; một platform có thể phục vụ qua API, CLI hoặc Git mà không cần portal. Ranh giới nằm ở **kết quả đầu-cuối được cung cấp và ai chịu trách nhiệm cho kết quả ấy**.

## 1. Hai khái niệm dưới góc nhìn người sử dụng

Giả sử một developer muốn tạo dịch vụ **orders-api**, cấp PostgreSQL cho staging và triển khai bản đầu tiên.

Nếu tổ chức chỉ có trang web chứa danh mục service, wiki, đường dẫn repository và các biểu mẫu ticket, developer có thể tìm thông tin nhanh hơn. Nhưng họ vẫn phải đợi con người cấp database, tìm mẫu pipeline và xác nhận từng bước. Đây có thể là **một portal hữu ích** nhưng hành trình tự phục vụ vẫn chưa hoàn chỉnh.

Nếu tổ chức cung cấp một API hoặc CLI nhận yêu cầu hợp lệ, áp policy, tạo repository, cấp database, cấu hình pipeline, triển khai và trả về trạng thái, developer có thể hoàn tất hành trình mà không phải thao tác qua trang web. Đây là **năng lực IDP thực sự**, dù portal chưa được xây dựng.

Nếu portal kết nối với những API và workflow đó, developer có thể chọn template, gửi yêu cầu, theo dõi tiến trình, mở dashboard và tìm owner trong một trải nghiệm thống nhất. Đây là trường hợp **portal và platform bổ trợ nhau**.

| Câu hỏi | Internal Developer Platform | Internal Developer Portal |
| --- | --- | --- |
| **Mục đích chính** | Cung cấp năng lực phát triển, cấp tài nguyên, triển khai và vận hành theo chuẩn. | Giúp người dùng khám phá thông tin và tương tác với năng lực sẵn có. |
| **Đầu ra mong đợi** | Dịch vụ hoặc tài nguyên được tạo, thay đổi, triển khai và quản lý an toàn. | Thông tin tìm được, tác vụ được khởi tạo, trạng thái và liên kết được hiển thị. |
| **Phạm vi** | Hợp đồng API, workflow, IaC, CI/CD, runtime, guardrails, vận hành, trải nghiệm người dùng. | Giao diện, điều hướng, catalog, tìm kiếm, tài liệu, biểu mẫu, dashboard và tích hợp. |
| **Điểm truy cập** | Portal, CLI, API, Git khai báo hoặc nhiều cách kết hợp. | Thường là giao diện web, đôi khi có tiện ích hoặc công cụ phụ trợ. |
| **Đơn vị hành động** | Capability: tạo service, cấp database, deploy release, thu hồi resource. | Hành trình UI: tìm service, chọn template, gửi yêu cầu, xem tiến độ. |
| **Nguồn trạng thái** | Các workflow, API, cloud, Git, CI/CD và runtime; có thể tổng hợp trạng thái. | Đọc hoặc tổng hợp dữ liệu từ platform và hệ thống liên quan. |
| **Chính sách bảo vệ** | Phải được thực thi tại các điểm có thẩm quyền: API, IAM, CI, IaC, admission... | Có thể hướng dẫn, lọc tùy chọn và báo lỗi; không nên là lớp cưỡng chế duy nhất. |
| **Trách nhiệm vận hành** | Đảm bảo năng lực nền tảng, quy trình thực thi và những cam kết dịch vụ. | Đảm bảo trải nghiệm truy cập, tính hữu dụng, tìm kiếm, điều hướng và độ mới của thông tin. |
| **Tiêu chí thành công** | Người dùng hoàn thành tác vụ nhanh, đáng tin cậy, ít bàn giao, đúng chính sách. | Người dùng tìm đúng thứ cần thiết và tương tác dễ dàng, hiệu quả. |

**Không có phép phân chia cứng theo công nghệ.** Một sản phẩm portal có thể cung cấp plugin workflow, API hoặc tính năng tạo repository. Khi những thành phần đó tạo kết quả có thể vận hành và có trách nhiệm rõ ràng, chúng đang góp phần hiện thực hóa **năng lực platform**. Tên công cụ không tự quyết định phạm vi sản phẩm.

## 2. Ba mô hình thực tế: portal, platform và sự kết hợp

Để tránh nhầm giữa giao diện và khả năng, hãy phân loại theo **điều gì đang thực sự xảy ra khi người dùng gửi yêu cầu**.

### 2.1. Portal chủ yếu để khám phá

Portal có service catalog, trang tài liệu, danh sách template, owner và liên kết tới dashboard. Khi người dùng cần database, portal hướng dẫn tạo ticket. Khi cần deploy, portal dẫn tới trang CI/CD mà người dùng phải tự cấu hình.

**Giá trị:** tìm thông tin, hiểu cấu trúc hệ thống, truy cập đường dẫn tập trung và giảm thời gian hỏi người khác. **Giới hạn:** việc thao tác và xử lý hậu trường vẫn có thể phân mảnh, lặp lại, phụ thuộc hỗ trợ thủ công.

### 2.2. Platform dùng qua API, CLI hoặc Git

Platform công bố một contract như “provision PostgreSQL staging gói small”. Developer gửi yêu cầu qua CLI hoặc pull request mô tả tài nguyên. Hệ thống xác thực, áp quota, thực thi IaC, theo dõi trạng thái và trả về kết quả.

**Giá trị:** tự phục vụ thực sự, có thể tự động hóa trong pipeline, phù hợp cả workflow của máy. **Giới hạn:** nếu thiếu khả năng khám phá, tài liệu và tìm owner, developer phải biết lệnh, schema hoặc nơi truy cập trước khi dùng.

### 2.3. Portal là giao diện thống nhất của platform

Portal hiển thị catalog, template và hành trình tự phục vụ. Khi chọn “Create service”, portal gọi các API/workflow nền tảng; policy, provisioning và deployment thực thi phía sau. Portal nhận request ID để hiển thị tiến độ, lỗi và kết quả.

**Giá trị:** kết hợp tự động hóa với trải nghiệm dễ tiếp cận, nhất quán. **Thách thức:** cần quản lý tích hợp, nguồn dữ liệu và các hợp đồng giữa UI với backend; không để portal che khuất lỗi hoặc trạng thái thực tế.

~~~mermaid
flowchart LR
    subgraph P1["Portal chủ yếu để khám phá"]
        U1["Developer"] --> UI1["Catalog / Docs / Links"]
        UI1 --> TICKET["Ticket hoặc thao tác ngoài"]
    end
    subgraph P2["Platform không cần portal"]
        U2["Developer / Pipeline"] --> API2["CLI / API / Git"]
        API2 --> WORK2["Policy + Workflow + Infrastructure"]
    end
    subgraph P3["Portal + Platform"]
        U3["Developer"] --> UI3["Portal: Discover / Request / Track"]
        UI3 --> API3["Platform API"]
        API3 --> WORK3["Policy + Workflow + Infrastructure"]
        WORK3 -. "Status / Results" .-> UI3
    end
~~~

Ba mô hình là **các cấu hình có thể tồn tại**, không phải ba giai đoạn phát triển bắt buộc. Đối với một đội nhỏ, API và template tốt có thể đã đủ. Với tổ chức nhiều nhóm, catalog và portal thường giúp giảm đáng kể chi phí khám phá và hỗ trợ.

## 3. Vị trí của portal trong kiến trúc IDP

Một kiến trúc tham khảo có thể chia thành bốn vùng trách nhiệm:

1. **Experience layer:** portal, CLI và các điểm truy cập phù hợp với người dùng.
2. **Capability / control layer:** các API tự phục vụ, quản lý yêu cầu, danh tính, phân quyền, policy, quota, workflow và metadata.
3. **Execution layer:** Git provider, CI/CD, IaC, cloud API, secrets manager, runtime và observability.
4. **Product operations:** đo lường trải nghiệm, độ tin cậy, hỗ trợ, phiên bản, tài liệu và cải tiến sản phẩm nền tảng.

~~~mermaid
flowchart TB
    DEV["Developer / Team / Automation"]
    subgraph EXPERIENCE["Experience layer"]
      PORTAL["Developer Portal"]
      CLI["CLI / Git declarative"]
    end
    subgraph CONTROL["Platform capabilities / control"]
      CAT["Catalog + metadata API"]
      API["Self-service API + contracts"]
      IAM["Identity, authorization, policy, quota"]
      WF["Workflow orchestration + status"]
    end
    subgraph EXEC["Execution layer"]
      GIT["Git + CI/CD + GitOps"]
      IAC["IaC + Cloud + Databases"]
      RUN["Runtime + Observability"]
    end
    OPS["Product operations: SLO, support, telemetry, feedback"]

    DEV --> PORTAL
    DEV --> CLI
    PORTAL --> CAT
    PORTAL --> API
    CLI --> API
    API <--> IAM
    API --> WF
    WF --> GIT
    WF --> IAC
    WF --> RUN
    GIT -. "metadata / trạng thái" .-> CAT
    IAC -. "resources / owner" .-> CAT
    RUN -. "deployment / health" .-> CAT
    OPS -. "đo / cải tiến" .-> PORTAL
    OPS -. "vận hành" .-> API
~~~

Các thành phần có thể được triển khai chung hoặc tách thành nhiều hệ thống. Điều quan trọng là **hợp đồng trách nhiệm**:

- Portal cung cấp trải nghiệm, dữ liệu trình bày, điều hướng và giao tiếp với người dùng.
- Platform API xác thực đầu vào, kiểm tra quyền, quản lý yêu cầu và phát hành một hợp đồng ổn định.
- Workflow điều phối các bước và phản ánh trạng thái, kể cả khi thất bại một phần.
- Hệ thống thực thi thay đổi tài nguyên hoặc triển khai phần mềm.
- Catalog và observability giúp người dùng tìm đối tượng, owner, trạng thái và đường xử lý lỗi.

**Không nên chỉ dựa vào giao diện portal để bảo vệ tài nguyên.** Nếu API vẫn chấp nhận thao tác không hợp lệ, việc ẩn nút trong UI không phải là guardrail hiệu lực.

## 4. Những tính năng nào thường thuộc portal?

Một developer portal thường cung cấp các trải nghiệm sau:

| Trải nghiệm portal | Người dùng giải quyết việc gì? | Điều kiện để hữu ích |
| --- | --- | --- |
| **Service catalog** | Tìm service, owner, domain, repository, dependency và trạng thái vòng đời. | Metadata đáng tin, có nguồn dữ liệu và cơ chế cập nhật. |
| **Search & navigation** | Tìm tài liệu, runbook, dashboard, API hoặc người liên hệ. | Phân quyền tìm kiếm, chỉ mục có chất lượng, liên kết còn hợp lệ. |
| **Documentation / TechDocs** | Học cách sử dụng golden path, API, quy chuẩn và xử lý lỗi. | Tài liệu được kiểm thử và cập nhật cùng thay đổi nền tảng. |
| **Template gallery** | Chọn mẫu dịch vụ phù hợp với workload. | Hiển thị version, owner, mức hỗ trợ và điều kiện sử dụng. |
| **Action forms** | Khai báo thông tin tạo service, cấp resource hay triển khai. | Input được kiểm tra và ánh xạ tới hợp đồng backend. |
| **Workflow status** | Theo dõi yêu cầu, hiểu lỗi, biết việc tiếp theo. | Có request ID, trạng thái theo bước và dữ liệu backend thực. |
| **Deployment / runtime views** | Xem phiên bản đang chạy, link CI, logs, metrics và alerts. | Tích hợp nguồn trạng thái có timestamp, phân biệt desired/observed. |
| **Standards / scorecards** | Biết service có owner, docs, SLO, alert, chính sách bắt buộc chưa. | Quy tắc minh bạch và liên kết tới cách khắc phục. |
| **Feedback & support** | Báo lỗi trải nghiệm, đề xuất cải tiến hoặc cần trợ giúp. | Có đội tiếp nhận, ưu tiên, phản hồi và theo dõi. |

Một portal không cần có mọi tính năng để hữu ích. Chẳng hạn tổ chức đang đau vì “không biết ai sở hữu dịch vụ” có thể bắt đầu bằng catalog và tìm kiếm. Tổ chức cần self-service provisioning có thể bắt đầu bằng API và bổ sung portal khi phù hợp.

### Service catalog không phải toàn bộ platform

Catalog là thành phần rất dễ nhìn thấy trong portal. Nó thường chứa tên service, owner, repo, API, dependency, môi trường, runbook và dashboard. Nhưng một bản ghi catalog được tạo thành công **không chứng minh** dịch vụ đã được build, deploy, bảo vệ, giám sát hoặc cấp tài nguyên đúng tiêu chuẩn.

Ví dụ:

| Trạng thái catalog | Trạng thái thực tế | Diễn giải |
| --- | --- | --- |
| Có bản ghi orders-api, owner đầy đủ. | Chưa có deployment. | Service được đăng ký, nhưng chưa chạy. |
| Có deployment link. | Rollout đang thất bại. | Portal phải hiển thị lỗi từ runtime, không tự báo “healthy”. |
| Có database reference. | Database đang provisioning. | Resource chưa sẵn sàng để ứng dụng kết nối. |
| Có dashboard link. | Dashboard chưa có dữ liệu hoặc thiếu quyền. | Trải nghiệm quan sát chưa hoàn chỉnh. |

Catalog nên công bố **nguồn và thời điểm quan sát** của thông tin quan trọng. Git, CI/CD, IAM và runtime có thể là những nguồn sự thật khác nhau cho từng loại dữ liệu; portal đóng vai trò tổng hợp và dẫn đường.

## 5. Những năng lực nào tạo thành platform?

Một IDP được đánh giá qua các **hành trình có kết quả rõ ràng**. Thay vì hỏi “có cài Terraform, Backstage hoặc Kubernetes chưa?”, hãy hỏi “developer có thể hoàn tất công việc nào với ít phụ thuộc thủ công?”.

### Tạo dịch vụ theo golden path

Hành trình tạo một HTTP service thường bao gồm: chọn template, xác thực thông tin, tạo repository, khai báo owner, cấu hình pipeline và runtime, đăng ký catalog, thiết lập health check, logging và đường deploy. Portal có thể trình bày form; **platform phải đảm bảo những thay đổi thực sự diễn ra và có thể kiểm chứng**.

### Cấp tài nguyên theo hợp đồng

Capability như “Provision PostgreSQL staging” cần xác định gói được phép, quota, IAM, backup, network, secret, vòng đời, chi phí và điều kiện hoàn tất. Việc bấm “Request database” chỉ là điểm bắt đầu. Kết quả mong đợi là tài nguyên **usable** trong giới hạn chính sách.

### Triển khai và quản lý bản phát hành

Platform chuẩn hóa build, test, kiểm tra chính sách, đưa artifact vào runtime, theo dõi rollout và hướng xử lý rollback. Portal có thể hiển thị version và trạng thái phát hành; workflow backend cần bảo đảm quá trình thực thi thực tế.

### Bảo mật và quản trị

Năng lực platform phải cưỡng chế quyền, quota, policy as code, audit và các giới hạn môi trường. Portal giúp người dùng hiểu lựa chọn và nguyên nhân từ chối, nhưng quyền truy cập vào API/cloud phải được bảo vệ độc lập.

### Vận hành nền tảng

Platform có trách nhiệm về độ tin cậy của API, workflow, tích hợp hạ tầng, compatibility của template, hỗ trợ và xử lý sự cố. Một UI hoạt động tốt không có nghĩa khả năng cấp tài nguyên đang hoạt động tốt.

**Chú ý:** có thể xây một phần khả năng platform trực tiếp bên trong cùng hệ thống portal. Đó là lựa chọn triển khai, không thay đổi cách phân biệt **giao diện sử dụng** với **cam kết năng lực đầu-cuối**.

## 6. Một tác vụ cụ thể: “Tạo service mới”

Ta xét yêu cầu của developer thuộc team-checkout: tạo **orders-api** dùng PostgreSQL ở staging, triển khai bản đầu tiên và có thông tin vận hành.

### Trường hợp A: portal chỉ liên kết công cụ

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant Portal as Developer Portal
    participant Ticket as Ticket system
    participant Infra as Platform/Infra team
    participant CI as CI/CD

    Dev->>Portal: Tìm template và hướng dẫn
    Portal-->>Dev: Link repository, ticket, tài liệu
    Dev->>Ticket: Xin database/namespace
    Ticket->>Infra: Chờ người tiếp nhận
    Infra-->>Dev: Tài nguyên đã cấp
    Dev->>CI: Tự cấu hình và chạy pipeline
    CI-->>Dev: Kết quả deploy
~~~

**Portal đã giúp tìm đường**, nhưng người dùng vẫn phải mở ticket, chờ, phối hợp và tự kết nối các kết quả. Tác vụ có thể thành công, song nhiều điểm bàn giao còn nguyên.

### Trường hợp B: portal kết nối năng lực tự phục vụ của platform

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant Portal as Developer Portal
    participant API as Platform API
    participant Policy as Identity / Policy
    participant Work as Workflow
    participant Git as Git / CI-CD
    participant Infra as IaC / Cloud / Runtime
    participant Cat as Catalog

    Dev->>Portal: Chọn HTTP template, orders-api, staging
    Portal->>API: Gửi CreateServiceRequest
    API->>Policy: Xác thực, kiểm quyền, quota, guardrails
    alt Không đạt điều kiện
        Policy-->>API: Từ chối có lý do
        API-->>Portal: Lỗi + hướng sửa / đường ngoại lệ
        Portal-->>Dev: Hiển thị hành động tiếp theo
    else Hợp lệ
        Policy-->>API: Cho phép
        API->>Work: Bắt đầu workflow run
        API-->>Portal: Request ID + trạng thái accepted
        Portal-->>Dev: Link theo dõi tiến độ
        Work->>Git: Tạo repository và pipeline
        Work->>Infra: Cấp database, identity, runtime
        Infra-->>Work: Resource ready
        Work->>Git: Build, test, deploy staging
        Git->>Infra: Đưa release lên môi trường
        Infra-->>Work: Deployment healthy
        Work->>Cat: Ghi owner, service, deployment, dashboard
        Work-->>API: Hoàn thành cùng liên kết kết quả
        Dev->>Portal: Xem yêu cầu
        Portal->>API: Lấy trạng thái
        API-->>Portal: Succeeded và kết quả
        Portal-->>Dev: Repository, endpoint, dashboard, owner
    end
~~~

**Lưu ý thiết kế:** workflow trên minh họa tuyến tính; nhiều bước thực tế chạy bất đồng bộ hoặc song song. Đầu ra nên dựa trên trạng thái đã được kiểm chứng, không báo thành công chỉ vì một lệnh thực thi được chấp nhận.

### So sánh kết quả có thể quan sát

| Tiêu chí | Portal chỉ dẫn đường | Portal gắn với platform |
| --- | --- | --- |
| Người dùng bắt đầu | Tìm link và hướng dẫn. | Chọn golden path từ danh mục. |
| Khai báo thông tin | Có thể nhập lại qua nhiều form/ticket. | Khai báo theo một hợp đồng có thể tái sử dụng. |
| Kiểm tra quyền/policy | Phân tán, có thể phát hiện muộn. | Kiểm tra từ đầu và tại các điểm thực thi quan trọng. |
| Cấp tài nguyên | Chờ hoặc thao tác thủ công. | Workflow tự cấp trong giới hạn; ngoại lệ đi đường riêng. |
| Theo dõi tiến trình | Nhiều công cụ, phải hỏi người hỗ trợ. | Request ID, trạng thái từng bước, lỗi có hướng xử lý. |
| Điều kiện hoàn tất | Có thể tùy cách hiểu của từng nhóm. | Contract định nghĩa rõ repository, resource, deploy và thông tin vận hành. |
| Vận hành sau tạo | Người dùng tự tìm owner và dashboard. | Liên kết service, owner, resource, deployment trong catalog. |

Giá trị đến từ **khả năng kết nối hành trình và thực thi có trách nhiệm**. Portal giúp sử dụng hành trình thuận tiện hơn, nhưng không thể thay thế backend tự động hóa cần thiết.

## 7. Hợp đồng self-service: điểm nối quan trọng giữa hai lớp

Portal và platform nên giao tiếp bằng một **hợp đồng có phiên bản**. Nó định nghĩa input hợp lệ, identity, quyền, kết quả, trạng thái, lỗi và vòng đời tác vụ. Nhờ đó người dùng có thể thực hiện cùng một hành động qua portal hoặc CLI/API theo cơ chế bảo vệ nhất quán.

Ví dụ một khai báo **minh họa**, không phải schema chung bắt buộc:

~~~yaml
apiVersion: platform.example.org/v1alpha1
kind: ServiceRequest
metadata:
  name: orders-api
spec:
  owner: team-checkout
  template:
    name: http-service
    version: "3"
  environment: staging
  dependencies:
    - capability: postgresql
      plan: small
  options:
    exposure: internal
    observability: standard
~~~

Platform API có thể trả về một **mã yêu cầu** ngay khi tiếp nhận:

~~~json
{
  "requestId": "req-1042",
  "operation": "create-service",
  "status": "accepted",
  "statusUrl": "https://platform.example.org/requests/req-1042"
}
~~~

Khi hoàn tất, trạng thái có thể chuyển sang **succeeded** và trả về các liên kết service, repository, deployment, dashboard. Khi lỗi, kết quả phải nêu bước lỗi, nguyên nhân, mức có thể retry và cần hành động gì. Các địa chỉ example.org chỉ là ví dụ.

### Những nghĩa vụ hợp đồng quan trọng

1. **Authorization nhất quán:** cùng yêu cầu không được vượt policy chỉ vì đi qua CLI thay cho portal.
2. **Idempotency:** khi người dùng hoặc UI gửi lại vì timeout, backend phải hạn chế tạo trùng repository, database hoặc namespace.
3. **Trạng thái bất đồng bộ:** accepted hoặc running chưa phải succeeded; portal nên hiển thị tiến độ đúng.
4. **Thất bại một phần:** repository có thể đã tạo nhưng database thất bại; backend phải theo dõi và hỗ trợ retry hoặc khắc phục.
5. **Bí mật an toàn:** không trả password/token dạng rõ vào lịch sử workflow hoặc log; dùng tham chiếu secret và quyền truy cập phù hợp.
6. **Hủy và thu hồi:** định nghĩa hủy tác vụ đang chạy, cập nhật hoặc xóa resource, kiểm tra phụ thuộc và chính sách lưu giữ dữ liệu.
7. **Versioning:** khi thay API hoặc template phải quản lý tính tương thích với portal, CLI và các consumer khác.

Một portal có thể viết UI rất tốt cho hợp đồng này; chất lượng và tính đúng của **hành động thực thi** vẫn cần được kiểm chứng tại backend.

## 8. Service catalog: ví dụ điển hình về giao điểm portal và platform

Catalog thường được xem là “tính năng cốt lõi của portal” vì người dùng nhìn thấy nó qua trang tìm kiếm. Nhưng để catalog đáng tin, cần có công việc **nền tảng phía sau**:

- Tạo và cập nhật metadata khi service được khởi tạo, chuyển owner hoặc ngừng hoạt động.
- Đồng bộ repository, artifact, deployment, resource, dashboard và runbook từ nguồn tương ứng.
- Xác định nguồn sự thật cho từng thuộc tính và thời điểm quan sát.
- Kiểm soát quyền xem thông tin nhạy cảm theo người dùng/tenant.
- Giám sát bản ghi thiếu owner, liên kết hỏng, service ngừng hoạt động hoặc metadata không còn đúng.

Ví dụ metadata ở mức khái niệm:

~~~yaml
# Chỉ minh họa dữ liệu, không thuộc schema bắt buộc của một catalog cụ thể.
serviceId: orders-api
displayName: Orders API
ownerTeam: team-checkout
lifecycle: active
repository: https://git.example.org/team-checkout/orders-api
deployments:
  - environment: staging
    desiredVersion: "1.9.0"
    observedVersion: "1.9.0"
    health: healthy
    observedAt: "2026-11-20T09:30:00Z"
  - environment: production
    desiredVersion: "1.8.2"
    observedVersion: "1.8.2"
    health: healthy
    observedAt: "2026-11-20T09:28:00Z"
~~~

**Service** là thành phần logic; **deployment** là phiên bản và cấu hình trong một environment; **resource** là database/queue/runtime mà service dùng. Không nên gộp chúng thành một đối tượng khiến portal hiển thị sai version hoặc trạng thái.

### Catalog có cần là nguồn thật của mọi dữ liệu?

Không nhất thiết. Một thiết kế hợp lý có thể lấy:

| Thuộc tính | Nguồn thích hợp | Vai trò portal |
| --- | --- | --- |
| Owner, loại service, tài liệu | Metadata do team khai báo hoặc hệ thống quản trị được xác định. | Hiển thị, tìm kiếm, báo bản ghi thiếu owner. |
| Lịch sử build/kiểm thử | CI/CD và artifact registry. | Liên kết pipeline và trạng thái. |
| Deployment và health hiện tại | Runtime, GitOps controller, cloud hoặc monitoring. | Hiển thị trạng thái kèm thời điểm quan sát. |
| Quyền thao tác | Identity provider, IAM hoặc hệ thống policy. | Trình bày lựa chọn hợp lệ; backend quyết định quyền. |
| Resource đang tồn tại | Cloud API và IaC state, có đối soát phù hợp. | Tìm tài nguyên và liên hệ với service/owner. |

Một danh mục dịch vụ đẹp nhưng metadata cũ sẽ làm tăng thời gian điều tra và giảm niềm tin của lập trình viên. **Chất lượng nguồn dữ liệu và quy trình đồng bộ là trách nhiệm nền tảng**, dù người dùng chỉ nhìn thấy trang portal.

## 9. Guardrails: portal hỗ trợ hiểu quy tắc, platform cưỡng chế

Ví dụ user có quyền tạo PostgreSQL gói small ở staging nhưng không có quyền tạo production database chứa dữ liệu nhạy cảm.

Portal có thể ẩn lựa chọn không phù hợp, hiển thị quota, giải thích lý do hoặc dẫn đến quy trình yêu cầu ngoại lệ. Nhưng nếu backend cho phép gọi trực tiếp API tạo database production không cần kiểm tra, hệ thống vẫn không an toàn.

| Lớp | Có thể làm gì? | Điểm cần chú ý |
| --- | --- | --- |
| **Portal UI** | Validation, hướng dẫn lựa chọn, thông báo quota và điều kiện policy. | UI là hỗ trợ trải nghiệm; không phải ranh giới bảo mật duy nhất. |
| **Platform API** | Xác thực, authorization theo actor/action/object/environment, kiểm tra yêu cầu. | Mọi entry point cần đi qua chính sách phù hợp. |
| **Workflow** | Kiểm tra điều kiện trước khi cấp/triển khai, ghi quyết định và audit. | Cần retry an toàn, không bỏ qua bước kiểm tra khi resume. |
| **IaC / CI/CD / policy as code** | Kiểm tra cấu hình hạ tầng, image, quyền, policy phát hành. | Cùng quy tắc áp dụng cho đường thao tác liên quan. |
| **Cloud IAM / runtime admission** | Cưỡng chế quyền và cấu hình tại điểm thực thi. | Chống bypass từ đường truy cập khác. |
| **Observability / audit** | Phát hiện thay đổi ngoài quy trình và vi phạm. | Phân biệt phát hiện sau với ngăn chặn trước. |

Guardrails hiệu quả giúp **yêu cầu chuẩn được tự phục vụ nhanh** và **yêu cầu ngoại lệ được đánh giá rõ**. Không nên biến mọi thao tác staging ít rủi ro thành hàng đợi phê duyệt thủ công, nhưng cũng không nên bỏ kiểm soát cần thiết chỉ để tăng tỷ lệ thành công của portal.

## 10. Sản phẩm có portal chưa chắc là platform hoàn chỉnh

Đôi khi một tổ chức cài đặt một framework portal, chẳng hạn **Backstage**, rồi gọi toàn bộ hệ thống là IDP. Backstage có các khả năng xây cổng developer như catalog, templates và hệ sinh thái plugin; tùy cấu hình và tích hợp, một portal xây trên đó có thể kích hoạt tác vụ tự phục vụ. Tuy nhiên, việc cài một sản phẩm **chưa tự động cung cấp** database provisioning đúng chính sách, deployment có trạng thái, quota/IAM, quy trình khôi phục hoặc ownership của tài nguyên.

Để đánh giá một giải pháp đã tiến đến năng lực platform hay chưa, hãy thử một tình huống cụ thể:

> Một developer mới có thể tạo dịch vụ HTTP, cấp database staging và có deployment hoạt động từ đầu đến cuối bằng con đường được hỗ trợ không? Khi thất bại, họ có xem được trạng thái, người chịu trách nhiệm và cách tiếp tục không?

Nếu câu trả lời là “phải hỏi chuyên gia và thao tác ngoài hệ thống”, tổ chức vẫn còn những khoảng trống cần giải quyết. Portal có thể đang mang lại giá trị riêng, nhưng cần mô tả trung thực khả năng tự phục vụ đã hiện thực.

### Công cụ là thành phần, không phải kiến trúc sản phẩm

| Công cụ / kỹ thuật | Có thể đóng vai trò gì? | Điều nó không tự bảo đảm |
| --- | --- | --- |
| Framework developer portal | Catalog, UI, template, tài liệu, plugin. | Workflow hoàn chỉnh và kiểm soát toàn bộ resource. |
| CI/CD | Build, test, release và các bước tự động. | Tính khám phá, quyền owner, lifecycle của mọi loại tài nguyên. |
| Kubernetes / PaaS | Runtime triển khai ứng dụng. | Trải nghiệm tạo service, policy tổ chức và hỗ trợ đầu-cuối. |
| Terraform / IaC | Khai báo và cấp tài nguyên. | Hợp đồng self-service, approval, trạng thái và UX nếu chưa tích hợp. |
| Secrets manager / IAM | Quản lý bí mật và danh tính/quyền. | Tự xác định đúng quy trình cấp, dùng và thu hồi cho từng hành trình. |
| Observability stack | Thu thập metrics, logs, traces, alerts. | Liên kết owner, tài liệu và quy trình hỗ trợ trong catalog nếu chưa tích hợp. |

Giá trị của IDP là **biến các thành phần thành một khả năng có hợp đồng, trải nghiệm và người chịu trách nhiệm**, không phải chỉ tăng số lượng plugin hoặc dashboard.

## 11. Ai sở hữu portal, ai sở hữu platform?

Về tổ chức, portal có thể do cùng team Platform Engineering phát triển, hoặc do một nhóm Developer Experience phụ trách. Không bắt buộc phải tách team; điều cần tách là **trách nhiệm sản phẩm và vận hành**.

| Trách nhiệm | Nhiệm vụ thường gặp |
| --- | --- |
| **Portal / developer experience** | Khả năng tìm kiếm, điều hướng, catalog UI, form, tài liệu, trải nghiệm lỗi và accessibility. |
| **Platform capability owners** | Thiết kế API, contract, policy, workflow, tích hợp IaC/CI/CD, runtime và vòng đời. |
| **Service catalog / metadata owners** | Định nghĩa schema, source of truth, đồng bộ, ownership và chất lượng dữ liệu. |
| **Security / compliance** | Định nghĩa policy và yêu cầu bằng chứng, cùng đánh giá ngoại lệ. |
| **SRE / infrastructure** | Vận hành thành phần hạ tầng, tiêu chuẩn độ tin cậy, on-call và incident response tùy mô hình. |
| **Platform product owner** | Xác định người dùng mục tiêu, ưu tiên hành trình, thu thập feedback và đo tác động. |
| **Application teams** | Phát triển logic nghiệp vụ, vận hành service của họ, tuân thủ các contract đã chọn. |

### Ví dụ xử lý sự cố

Developer nhấn “Provision database” và portal hiển thị lỗi. Có ít nhất ba tình huống:

1. **Portal không gọi được API:** có thể lỗi xác thực client, mạng, UI hoặc tích hợp.
2. **API từ chối yêu cầu hợp lệ về cú pháp nhưng sai policy:** đây là quyết định được thiết kế; portal phải giải thích rõ điều kiện chưa đạt và đường sửa.
3. **Workflow đã nhận nhưng cloud provisioning thất bại:** cần kiểm tra backend/IaC/cloud, giữ request ID, cung cấp trạng thái và đường retry.

Không nên gom cả ba thành thông báo “Something went wrong, contact platform team” mà không có thông tin. Người dùng cần biết **lỗi xuất phát ở đâu, tác vụ đã tạo gì và bước tiếp theo an toàn là gì**.

## 12. Vận hành hai lớp và quản lý độ tin cậy

Một portal có thể hiển thị bình thường trong khi provisioning API hỏng. Ngược lại, API và workflows vẫn chạy tốt nhưng portal không thể truy cập. Vì vậy nên phân biệt **độ sẵn sàng của giao diện** và **khả năng hoàn thành hành trình**.

| Cấp độ | Tín hiệu vận hành | Ý nghĩa cho người dùng |
| --- | --- | --- |
| **Portal** | Uptime, lỗi UI, độ trễ tìm kiếm, catalog rendering. | Có truy cập và tương tác được không? |
| **Platform API** | Availability, authorization/error rates, latency, quota. | Có thể gửi yêu cầu hợp lệ không? |
| **Workflow** | Queue time, success/failure rate, retry, stuck executions. | Yêu cầu có tiến triển và hoàn thành không? |
| **Execution systems** | IaC/cloud errors, CI/CD failure, runtime readiness. | Resource và deployment đã sẵn sàng sử dụng chưa? |
| **End-to-end** | Time to first deployment, self-service completion, user satisfaction. | Người dùng có thực sự đạt mục tiêu không? |

Nên có cách hiển thị trạng thái degrade theo capability. Ví dụ search/catalog còn hoạt động nhưng “Provision PostgreSQL” đang lỗi; portal có thể hiển thị thông báo chính xác, trạng thái yêu cầu cũ và thời điểm dự kiến cập nhật nếu có thông tin đáng tin, thay vì báo cả nền tảng “ổn định”.

### Quản lý phiên bản

Khi backend thay đổi schema hoặc trạng thái workflow, portal/CLI là các consumer cần giữ tương thích. Khi thay software template, các service đã tạo từ template cũ **không tự động được nâng cấp**. Phải có vòng đời phiên bản, tài liệu thay đổi, chiến lược deprecation và hướng dẫn migration.

Điều này nhắc rằng IDP là **sản phẩm nội bộ được vận hành liên tục**: nó có người dùng, owner, backlog, chính sách hỗ trợ và nhu cầu cải tiến như sản phẩm phần mềm khác.

## 13. Đo chất lượng portal và giá trị platform khác nhau thế nào?

Một lỗi đo lường phổ biến là dùng **lượt truy cập portal** làm bằng chứng cho **năng suất của developer**. Chỉ số truy cập có thể cho biết mức sử dụng UI nhưng chưa phản ánh thời gian chờ, khả năng tự phục vụ hoặc độ tin cậy của thao tác.

### Chỉ số ở lớp portal

| Chỉ số | Câu hỏi cần trả lời | Giới hạn diễn giải |
| --- | --- | --- |
| Search success rate | Người dùng tìm đúng service, tài liệu, owner không? | Cần định nghĩa cách đo “tìm đúng”, không chỉ đếm truy vấn. |
| Task navigation time | Mất bao lâu từ lúc vào portal đến khi tìm được action cần làm? | Tốc độ vào form không bảo đảm backend hoàn tất nhanh. |
| Form completion / abandonment | Người dùng điền và gửi yêu cầu thành công không? | Chỉ tính gửi form có thể bỏ sót lỗi sau đó. |
| Documentation usefulness | Hướng dẫn có giúp người dùng tự giải quyết công việc không? | Nên kết hợp phản hồi định tính và thử nghiệm thực tế. |
| Catalog freshness / ownership coverage | Thông tin có cập nhật và tìm được owner không? | Trang có dữ liệu không có nghĩa dữ liệu đúng. |
| Accessibility / usability feedback | Người dùng mới, người có nhu cầu hỗ trợ khác nhau có sử dụng dễ không? | Kết hợp quan sát tác vụ và kiểm tra trải nghiệm. |

### Chỉ số ở lớp platform và hành trình đầu-cuối

| Chỉ số | Câu hỏi cần trả lời | Lưu ý |
| --- | --- | --- |
| Time to first successful deployment | Từ yêu cầu hợp lệ đến khi service hoạt động và đạt tiêu chí là bao lâu? | Thống nhất điểm đầu, điều kiện hoàn tất và môi trường. |
| Provisioning lead time | Yêu cầu tài nguyên mất bao lâu để usable? | Tách thời gian chờ approval với hệ thống xử lý. |
| Self-service completion rate | Bao nhiêu yêu cầu hoàn tất không cần bàn giao thủ công ngoài quy trình chuẩn? | Bao gồm thất bại, hủy, bỏ dở trong định nghĩa mẫu số phù hợp. |
| Workflow success / retry / stuck rate | Tác vụ có đáng tin, lỗi ở bước nào? | Phân loại lỗi input, policy, tích hợp và hạ tầng. |
| Guardrail compliance | Tài nguyên có đúng owner, quota, IAM, backup và audit? | Tăng tốc không được đánh đổi kiểm soát bắt buộc. |
| Developer satisfaction | Người dùng có cảm thấy dễ làm việc, tự chủ và rõ trạng thái không? | Kết hợp dữ liệu hệ thống với phỏng vấn. |
| Platform reliability | Năng lực được cung cấp có hoạt động đúng cam kết không? | Phân biệt uptime của portal với khả năng hoàn tất yêu cầu. |

### Ví dụ cách đo đúng một hành trình

Chọn hành trình **“Tạo HTTP service mới và triển khai lên staging với logging, owner và dashboard”**.

- **Điểm bắt đầu:** một yêu cầu hợp lệ được gửi qua portal hoặc CLI.
- **Điểm hoàn tất:** repo, pipeline, database nếu yêu cầu, deployment healthy, catalog entry và đường quan sát đã sẵn sàng.
- **Ngữ cảnh:** owner team, loại workload, môi trường, template version và policy version.
- **Thước đo:** thời gian đầu-cuối p50/p90, tỷ lệ thành công, thời gian chờ, retry, lỗi theo bước, mức hài lòng.
- **So sánh:** đo trước/sau trên những yêu cầu tương đương; không quy mọi thay đổi tốc độ phát hành ứng dụng trực tiếp cho nền tảng.

Chỉ số ở hai lớp bổ trợ nhau. Nếu người dùng bỏ form nhiều, portal có thể cần sửa UX. Nếu form hoàn tất tốt nhưng resource chờ hàng giờ, cần xem workflow, chính sách phê duyệt và backend. Nếu cả hai đều nhanh mà service thiếu backup hoặc owner, guardrails đang có vấn đề.

## 14. Nên bắt đầu từ portal hay platform?

Câu trả lời phụ thuộc **điểm đau lớn nhất** của tổ chức và khả năng cung cấp giá trị sớm, chứ không nên phụ thuộc vào độ phổ biến của một công cụ.

| Tình huống | Ưu tiên hợp lý | Điều cần chứng minh |
| --- | --- | --- |
| Nhiều service, khó biết owner và liên kết tài liệu. | Catalog, search, metadata và trải nghiệm portal. | Người dùng tìm đúng owner, repo, dashboard nhanh hơn; dữ liệu luôn được cập nhật. |
| Tạo database staging phải gửi nhiều ticket. | Capability self-service, policy, workflow và API trước. | Resource được cấp an toàn, có trạng thái và giảm thời gian chờ. |
| Nhiều nhóm sao chép pipeline và cấu hình khác nhau. | Template, golden path, CI/CD chuẩn và cơ chế nâng cấp. | Dịch vụ mới tạo đạt tiêu chuẩn và triển khai được. |
| Có platform API tốt nhưng ít người biết cách sử dụng. | Portal, tài liệu, onboarding và khám phá API. | Tăng tỷ lệ hoàn thành tác vụ mà không cần chuyên gia trợ giúp. |
| Tổ chức còn ít dịch vụ, một nhóm dùng hạ tầng đơn giản. | API/CLI, template và tài liệu gọn nhẹ có thể đủ. | Lợi ích của portal riêng lớn hơn chi phí phát triển và vận hành. |
| Có portal nhưng mọi action mở ticket. | Chọn một tác vụ có tần suất cao để xây workflow tự phục vụ thật. | Có thể hoàn thành từ request đến output mà không bàn giao thủ công thường xuyên. |

### Lộ trình cải tiến theo sản phẩm

**Bước 1 — Chọn một hành trình cụ thể.** Ví dụ “create HTTP service and deploy to staging”. Quan sát cách người dùng làm hiện tại, thời gian chờ, quyền, lỗi và điểm bàn giao.

**Bước 2 — Chuẩn hóa hợp đồng năng lực.** Định nghĩa input, output, policy, quota, trạng thái, retry, version và cách thu hồi. Không cần bắt đầu bằng UI phức tạp.

**Bước 3 — Tự động hóa phần có thể chuẩn hóa.** Tích hợp Git, CI/CD, IaC, identity và runtime; kiểm thử cả trường hợp thất bại, retry, phê duyệt và rollback phù hợp.

**Bước 4 — Thiết kế điểm truy cập phù hợp.** CLI/API cho người dùng và automation; portal để khám phá, chọn template, theo dõi tiến trình, xem kết quả và nhận hỗ trợ nếu có nhu cầu.

**Bước 5 — Vận hành và cải tiến theo dữ liệu.** Đo task completion, lead time, policy compliance, thông tin catalog, độ tin cậy và phản hồi của developer. Mở rộng sang những hành trình khác khi có bằng chứng giá trị.

Trình tự linh hoạt: nếu vấn đề lớn nhất là tìm thông tin, có thể làm catalog sớm. Nhưng mỗi khoản đầu tư cần gắn với **một nhu cầu và kết quả kiểm chứng được**.

## 15. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Đổi tên một website nội bộ thành IDP rồi xem như hoàn tất. | Cấp tài nguyên và deploy vẫn cần ticket. | Đánh giá theo capability và hành trình đầu-cuối. |
| Cho rằng portal là thứ bắt buộc để có platform. | Đầu tư UI trước khi backend có giá trị. | Có thể bắt đầu với API/CLI/Git và bổ sung portal sau. |
| Xem số lượng plugin là mức trưởng thành của nền tảng. | Tích hợp nhiều nhưng quy trình rời rạc, khó bảo trì. | Chọn plugin theo hành trình và hợp đồng. |
| Portal giữ logic phân quyền duy nhất. | API/cloud trực tiếp có thể vượt kiểm soát. | Thực thi policy tại backend, IAM và điểm thực thi. |
| UI báo thành công ngay sau khi backend nhận request. | Resource chưa usable, workflow có thể thất bại. | Phân biệt accepted, running, waiting, failed và succeeded. |
| Catalog không có cơ chế cập nhật. | Owner, dependency, deployment sai hoặc lỗi thời. | Xác định source of truth, sync, đối soát và cảnh báo. |
| Một template dùng mãi không nâng cấp. | Lỗi bảo mật và cấu hình cũ bị sao chép. | Versioning, kiểm thử, deprecation và hướng dẫn cập nhật. |
| Dùng số lượt truy cập portal làm KPI duy nhất. | Không thấy thời gian chờ, tỷ lệ tự phục vụ và lỗi hạ tầng. | Đo cả UX portal và outcome platform. |
| Không có owner của workflow/capability. | Sự cố bị chuyển qua lại, developer không được hỗ trợ. | Rõ trách nhiệm, runbook, on-call và quy trình escalation. |
| Ép mọi workload vào một golden path. | Người dùng phải phá quy tắc hoặc tạo đường đi ngầm. | Phân nhóm nhu cầu và xây cơ chế ngoại lệ có kiểm soát. |

## 16. Bài tập tình huống: đánh giá một “developer portal” đang có

Công ty A đã có portal hiển thị 200 service cùng repository và owner. Portal cũng cung cấp nút “Create backend service”. Khi nhấn nút, hệ thống tạo repository từ một template, nhưng developer vẫn phải mở hai ticket để xin database và namespace, sau đó tự cấu hình pipeline và dashboard.

**Yêu cầu phân tích:**

1. Những khả năng hiện có thuộc lớp **portal**, lớp **platform** hay cả hai? Giải thích theo kết quả đầu ra chứ không theo tên nút.
2. Hành trình “Create backend service” nên được coi là hoàn tất ở bước nào để phù hợp mục tiêu tổ chức? Chỉ có repository đã đủ chưa?
3. Chọn hai tác vụ thủ công có tác động lớn nhất. Định nghĩa contract self-service tối thiểu cho từng tác vụ: input, output, policy, trạng thái và vòng đời.
4. Nêu cách portal gửi yêu cầu và nhận request ID, trạng thái các bước, lỗi có thể xử lý. Nếu backend bị lỗi sau khi repository đã tạo, user nên nhìn thấy gì?
5. Phân biệt guardrails do UI giải thích và guardrails phải được thực thi ở API/IAM/CI/IaC.
6. Đề xuất ba chỉ số **portal** và ba chỉ số **platform** để đo thay đổi; có ít nhất một chỉ số end-to-end và một chỉ số tuân thủ chính sách.
7. Xác định đội sở hữu portal, capability provisioning, catalog metadata và trách nhiệm xử lý sự cố.

Một đáp án tốt mô tả **hành vi và trạng thái người dùng nhìn thấy**, các hệ thống **thực thi và kiểm soát** thực sự, và **cách xác minh** service đã sẵn sàng.

## 17. Ghi nhớ

- **Internal Developer Platform** là sản phẩm nội bộ cung cấp các năng lực từ tạo dịch vụ, cấp tài nguyên, triển khai đến vận hành, cùng hợp đồng, guardrails và trách nhiệm hỗ trợ.
- **Internal Developer Portal** là điểm trải nghiệm để khám phá catalog, tài liệu, template, khả năng tự phục vụ, tiến trình và kết quả. Portal có thể là một phần của platform nhưng không bao trùm tất cả.
- **Portal có thể chạy workflow; platform có thể không có portal.** Phân biệt dựa trên kết quả và trách nhiệm đầu-cuối, không dựa trên số nút hay tên công cụ.
- **Self-service API và workflow** nối yêu cầu của người dùng với Git, CI/CD, IaC, cloud, runtime; chúng phải thể hiện trạng thái, lỗi, retry, idempotency và điều kiện hoàn tất.
- **Catalog** hỗ trợ khám phá; **policy/guardrails** phải được thực thi tại những điểm có thẩm quyền; **observability** nối trạng thái hệ thống với hành trình người dùng.
- **Đo cả hai lớp:** portal được đánh giá qua tìm kiếm, điều hướng, form và thông tin; platform qua khả năng hoàn thành công việc, tốc độ, độ tin cậy, kiểm soát và trải nghiệm thực tế.

**Câu hỏi tự ôn tập:** Nếu tổ chức của bạn đã có developer portal với catalog và template, điều gì còn cần xảy ra để một developer có thể **tự tạo một dịch vụ có database và triển khai staging thành công**? Hãy phân biệt các bước diễn ra trên portal với các cam kết thực thi của platform, rồi đề xuất cách đo kết quả.
