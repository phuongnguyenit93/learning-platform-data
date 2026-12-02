# Bản đồ khái niệm: người dùng, khả năng nền tảng, dịch vụ, môi trường và quy trình

Một **Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp lập trình viên tự thực hiện những công việc như tạo dịch vụ, cấp tài nguyên, triển khai và vận hành theo các lộ trình chuẩn. Để xây dựng nền tảng này nhất quán, tổ chức cần thống nhất **ngôn ngữ mô tả các đối tượng**, thay vì bắt đầu bằng việc chọn portal, công cụ CI/CD hay Kubernetes.

Năm câu hỏi định hình bản đồ khái niệm:

1. **Ai** đang sử dụng nền tảng và ai chịu trách nhiệm cho kết quả?
2. **Khả năng nào** được nền tảng cung cấp theo hình thức tự phục vụ?
3. **Dịch vụ hoặc tài nguyên nào** được tạo, thay đổi hay vận hành?
4. **Môi trường nào** chịu tác động, với giới hạn bảo mật và độ tin cậy nào?
5. **Quy trình nào** biến yêu cầu thành kết quả có thể kiểm tra được?

Năm nhóm khái niệm này liên kết với **service catalog, software templates, golden paths, self-service API, guardrails, observability và quản lý vòng đời**. Bài học tập trung vào quan hệ giữa các nhóm, cách biểu diễn chúng trong mô hình nền tảng, và những nhầm lẫn dễ khiến một IDP trở thành tập hợp công cụ rời rạc.

## 1. Bản đồ tổng quan: từ ý định đến kết quả

| Câu hỏi | Khái niệm | Ví dụ minh họa |
| --- | --- | --- |
| Ai muốn làm việc? | Người dùng, team, vai trò, owner, machine identity | Một developer thuộc team-checkout tạo dịch vụ mới. |
| Nền tảng làm được gì? | Capability, offering, API, template, golden path | Tạo HTTP service, cấp PostgreSQL, triển khai staging. |
| Thay đổi cái gì? | Service, deployment, resource, dependency | Dịch vụ orders-api dùng PostgreSQL. |
| Làm ở đâu? | Environment, tenant, project, runtime, region | Staging trong project và vùng cloud được cho phép. |
| Thực hiện ra sao? | Workflow definition, workflow run, policy, approval | Kiểm tra quyền, tạo repo, cấp tài nguyên, triển khai và ghi catalog. |

~~~mermaid
flowchart TB
    subgraph A["Người dùng và trách nhiệm"]
      U["Developer / Platform / SRE / Security"]
      T["Team và service owner"]
    end
    subgraph B["Trải nghiệm nền tảng"]
      E["Portal / CLI / Self-service API"]
      C["Service catalog"]
      P["Capabilities"]
      G["Templates / golden paths"]
    end
    subgraph D["Đối tượng được quản lý"]
      S["Service"]
      V["Environment"]
      R["Resources / dependencies"]
    end
    subgraph X["Thực thi và kiểm soát"]
      W["Workflow / execution"]
      POL["Identity / policy / quota"]
      BACK["Git / CI-CD / IaC / runtime / observability"]
    end
    U -->|"gửi yêu cầu"| E
    T -->|"sở hữu"| S
    E -->|"khám phá"| C
    E -->|"sử dụng"| P
    G -->|"đề xuất cách dùng"| P
    P --> W
    W <--> POL
    W -->|"tạo / cập nhật"| S
    W -->|"cấp / thay đổi"| R
    W -->|"nhắm đến"| V
    W --> BACK
    S -->|"deploy vào"| V
    S -->|"phụ thuộc"| R
    C -. "hiển thị metadata" .-> S
    BACK -. "đồng bộ trạng thái" .-> C
~~~

Đây là **mô hình tham khảo**, không phải kiến trúc bắt buộc. Một nền tảng có thể dùng Git làm giao diện khai báo thay cho portal; có thể dùng pipeline thay cho workflow engine riêng; và có thể triển khai lên PaaS, Kubernetes hoặc máy ảo. Ý nghĩa của các quan hệ vẫn hữu ích dù công nghệ thay đổi.

## 2. Người dùng, actor, vai trò và owner

Nhóm **người dùng** không chỉ gồm lập trình viên thao tác trên portal. Nó còn có người phê duyệt, người vận hành, chủ sản phẩm nền tảng và các danh tính máy thực thi thay con người.

| Đối tượng | Hành động hoặc nhu cầu | Phạm vi trách nhiệm |
| --- | --- | --- |
| **Application developer** | Khởi tạo repository, cấp tài nguyên, build, deploy, xem logs. | Chất lượng mã và hành vi ứng dụng, yêu cầu tài nguyên phù hợp. |
| **Tech lead / service owner** | Quản lý vòng đời và độ tin cậy của dịch vụ. | Quyết định kỹ thuật, owner, tài liệu, chi phí và các tiêu chuẩn được giao. |
| **Platform engineer** | Thiết kế API, template, golden path, workflow và tích hợp. | Chất lượng và vận hành khả năng nền tảng. |
| **SRE / operations** | Theo dõi độ tin cậy, sự cố, năng lực runtime. | SLO, quan sát và hỗ trợ vận hành tùy mô hình tổ chức. |
| **Security / compliance** | Định nghĩa quyền, quy tắc bảo vệ và bằng chứng kiểm soát. | Chính sách và đánh giá ngoại lệ theo rủi ro. |
| **Platform product owner** | Hiểu nhu cầu người dùng nội bộ và ưu tiên cải tiến. | Lộ trình sản phẩm, mức sử dụng, trải nghiệm và phản hồi. |
| **Machine identity / workload identity** | Gọi cloud API, deploy hay đọc secret theo ủy quyền. | Quyền kỹ thuật tối thiểu và khả năng kiểm toán; không thay owner nghiệp vụ. |

### Actor và owner là hai quan hệ khác nhau

**Actor** là chủ thể khởi tạo hoặc thực hiện một hành động. **Owner** là đội hoặc cá nhân chịu trách nhiệm lâu dài với một dịch vụ, tài nguyên hoặc capability.

Ví dụ, lập trình viên An gửi yêu cầu tạo orders-api. Yêu cầu được ghi nhận với actor là An; owner dịch vụ là team-checkout; workflow được thực thi bằng danh tính kỹ thuật platform-provisioner. Người có quyền phê duyệt production, nếu cần, có thể là một người khác.

~~~yaml
# Ví dụ minh họa, không phải schema chính thức.
request:
  id: req-1042
  requestedBy: user-an
  actingTeam: team-checkout
  action: create-service
  targetService: orders-api
  environment: staging
execution:
  identity: platform-provisioner
ownership:
  serviceTeam: team-checkout
~~~

Nếu mọi đối tượng đều dùng một trường tên owner mà không có quy ước, tổ chức sẽ khó trả lời: “Ai yêu cầu?”, “Ai đã phê duyệt?”, “Tài khoản nào thực thi?” và “Ai chịu trách nhiệm khi tài nguyên bị bỏ quên?”.

### Mô hình quyền phải gắn với ngữ cảnh

Quyền thường phụ thuộc **actor + hành động + đối tượng + môi trường + bối cảnh**. Một developer có thể triển khai staging cho dịch vụ của đội nhưng không được xóa database production. Một thành viên có thể thuộc nhiều đội; một đội sở hữu nhiều dịch vụ. Do đó không nên suy ra quyền chỉ từ tên tài khoản hoặc tên service.

**Authorization** kiểm tra việc được phép thực hiện hành động; **ownership** xác định trách nhiệm với đối tượng. Hai khái niệm có thể dùng các nguồn dữ liệu khác nhau, nhưng cần liên kết bằng định danh ổn định.

## 3. Khả năng nền tảng: định nghĩa theo kết quả người dùng

Một **platform capability** là năng lực nền tảng cung cấp để người dùng đạt kết quả cụ thể. Capability nên có tên và hợp đồng theo **ý định công việc**, không phụ thuộc trực tiếp vào tên công cụ.

| Khả năng | Kết quả người dùng nhận | Thành phần thực thi có thể sử dụng |
| --- | --- | --- |
| **Bootstrap service** | Repository, mã khởi tạo, cấu trúc kiểm thử và liên kết pipeline. | Git provider, scaffolder, catalog. |
| **Provision database** | Database có owner, quota, quyền và thông tin kết nối an toàn. | IaC, cloud database API, secrets manager. |
| **Deploy service** | Một phiên bản chạy trong môi trường đích, có trạng thái rollout. | CI/CD, GitOps, Kubernetes hoặc PaaS. |
| **Expose endpoint** | Route, DNS, TLS và kiểm soát truy cập phù hợp. | Ingress, API gateway, service mesh hoặc networking. |
| **Enable observability** | Logs, metrics, traces, alert và liên kết dashboard. | Telemetry, log/metric/tracing platform. |
| **Manage resource lifecycle** | Xem, cập nhật, nâng cấp và thu hồi tài nguyên. | Platform API, IaC, hệ thống hạ tầng. |

Khả năng nền tảng tốt có **hợp đồng sử dụng**:

1. **Mục đích:** tác vụ nào được giải quyết, đối tượng người dùng nào được hỗ trợ?
2. **Đầu vào:** tên, team owner, environment, workload, plan và tham số bắt buộc.
3. **Đầu ra:** tài nguyên, dịch vụ hoặc thay đổi được xem là hoàn tất khi đáp ứng điều kiện gì?
4. **Giới hạn:** quota, loại môi trường, quyền, chính sách dữ liệu và lựa chọn được hỗ trợ.
5. **Trạng thái và lỗi:** mã yêu cầu, trạng thái từng bước, lỗi có thể sửa và đường hỗ trợ.
6. **Vòng đời:** cách tạo, đọc, thay đổi, thu hồi; khả năng retry và tránh tạo trùng.
7. **Vận hành:** owner của capability, tương thích phiên bản, hỗ trợ và mục tiêu độ tin cậy.

Ví dụ, “Provision PostgreSQL” không đơn thuần là gọi một module IaC. Nó phải công bố gói dung lượng, phạm vi environment, backup, network, IAM, secret, trạng thái sẵn sàng, chi phí và quy trình thay đổi hoặc hủy tài nguyên.

### Capability, offering, template và golden path

- **Capability** mô tả năng lực theo kết quả: cấp database, triển khai service, tạo môi trường.
- **Offering / plan** là biến thể có giới hạn rõ: PostgreSQL staging gói small hoặc medium.
- **Software template** là khung mã/cấu hình khởi tạo: ví dụ HTTP service có health check, pipeline và Dockerfile.
- **Golden path** là lộ trình khuyến nghị từ đầu đến cuối: ví dụ tạo HTTP service, cấp danh tính, kiểm tra, triển khai staging và mở dashboard.
- **Portal, CLI, API** là các giao diện sử dụng những khả năng trên.

Một golden path có thể ghép nhiều capability; một capability có thể dùng lại trong nhiều golden path. Việc tách khái niệm giúp nền tảng tránh viết lại logic cấp tài nguyên cho mỗi template.

## 4. Service, deployment và resource là các đối tượng khác nhau

Từ **service** trong đời sống kỹ thuật đôi khi được dùng cho cả thành phần mã nguồn, quy trình triển khai và các instance đang chạy. Đối với IDP, cần phân biệt để tránh dữ liệu mơ hồ.

| Đối tượng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **System / domain** | Nhóm thành phần phục vụ một lĩnh vực nghiệp vụ. | Checkout system. |
| **Service / component** | Đơn vị phần mềm có chức năng, owner và vòng đời riêng. | orders-api. |
| **Build artifact** | Kết quả build có thể phát hành, có phiên bản hoặc digest. | Container image phiên bản 1.8.2. |
| **Deployment** | Việc chạy một phiên bản/cấu hình cụ thể trong môi trường. | orders-api bản 1.8.2 ở staging. |
| **Runtime instance** | Tiến trình, pod, máy ảo hoặc job thực tế chạy phần mềm. | Ba pod orders-api. |
| **Resource** | Tài nguyên được quản lý hỗ trợ ứng dụng. | Database, bucket, queue, secret reference. |
| **Dependency** | Quan hệ tiêu thụ giữa service và tài nguyên/service khác. | orders-api gọi inventory-api và đọc PostgreSQL. |

Một service có thể có nhiều deployment. Một deployment có thể gồm nhiều instance. Một service có thể dùng nhiều resource; một resource có thể được chia sẻ giữa nhiều service theo chính sách. Vì thế, không có phép đồng nhất bắt buộc “một service = một pod = một database”.

### Ví dụ: nhiều deployment của một service

~~~mermaid
flowchart LR
    S["Service: orders-api"]
    D1["Deployment: orders-api / staging"]
    D2["Deployment: orders-api / production"]
    E1["Environment: staging"]
    E2["Environment: production"]
    R1["PostgreSQL: orders-staging"]
    R2["PostgreSQL: orders-prod"]
    S --> D1
    S --> D2
    D1 --> E1
    D2 --> E2
    D1 --> R1
    D2 --> R2
~~~

Nếu staging chạy phiên bản 1.9.0 và production vẫn ở 1.8.2, không thể chỉ ghi một trường version duy nhất trên service logic rồi coi đó là trạng thái của cả hai môi trường.

### Vòng đời của đối tượng

Một service có thể qua các giai đoạn **đề xuất → khởi tạo → hoạt động → ngừng hỗ trợ → ngừng hoạt động**. Resource có vòng đời riêng **requested → provisioning → ready → updating → deleting → deleted**, kèm các trạng thái lỗi. Deployment cũng có rollout status, health và lịch sử phát hành riêng.

Không nên giả định xóa repository sẽ tự xóa database hoặc dữ liệu. Khi decommission service, cần rà soát owner, phụ thuộc, tài nguyên dùng chung, backup, dữ liệu lưu giữ, DNS, secrets, alert và quyền truy cập.

## 5. Environment là ngữ cảnh logic, không đồng nghĩa cluster

**Môi trường** xác định nơi một workload được triển khai và vận hành, cũng như các ràng buộc áp dụng: quyền, mức độ cô lập, dữ liệu, quota, chi phí, độ tin cậy và loại thay đổi cho phép.

| Thuộc tính | Development / test | Staging | Production |
| --- | --- | --- | --- |
| **Mục đích** | Phát triển và thử nghiệm. | Xác minh tích hợp trước phát hành. | Phục vụ hoạt động thật. |
| **Dữ liệu** | Thường dùng dữ liệu giả hoặc đã xử lý. | Theo nhu cầu kiểm thử và chính sách. | Có thể có dữ liệu thật và yêu cầu nghiêm ngặt. |
| **Quyền** | Tự phục vụ rộng hơn trong quota. | Tự phục vụ với kiểm tra chuẩn. | Giới hạn và kiểm soát theo rủi ro. |
| **Độ tin cậy** | Phụ thuộc nhu cầu; có thể dừng khi không dùng. | Phản ánh điều kiện kiểm thử quan trọng. | Theo SLO nghiệp vụ. |
| **Quản lý chi phí** | Gói nhỏ, có thể có TTL. | Gói phù hợp để kiểm thử. | Dựa trên tải, dự phòng và ngân sách. |

Đây là những ví dụ phổ biến, không phải quy định chung. Staging có thể xử lý dữ liệu nhạy cảm và cần kiểm soát như production.

### Tách tên môi trường và đích triển khai vật lý

Người dùng có thể yêu cầu “deploy vào staging” nhưng hệ thống cần ánh xạ đến:

~~~text
Environment: staging
  -> cloud account / project
  -> region được cho phép
  -> cluster hoặc PaaS runtime
  -> namespace hoặc application space của team
  -> network, identity, secret, quota và policy tương ứng
~~~

Cách ánh xạ này có thể thay đổi khi tổ chức chuyển cluster mà không buộc developer học lại toàn bộ quy trình. Tuy nhiên, những yêu cầu quan trọng như data residency, latency, isolation hoặc mức sẵn sàng phải được đưa vào hợp đồng capability khi chúng ảnh hưởng hành vi hệ thống.

### Environment và tenant

Environment mô tả bối cảnh triển khai; **tenant** mô tả ranh giới người dùng, tổ chức hoặc nhóm cần cô lập. Một tenant có thể có nhiều environment; một environment có thể chứa nhiều tenant nếu nền tảng có cơ chế cách ly phù hợp. Không nên mặc định mỗi team có một cluster hoặc mỗi cluster là một environment.

## 6. Workflow: từ yêu cầu đến trạng thái có thể kiểm chứng

**Workflow definition** là mô tả những bước, điều kiện và chính sách của một công việc. **Workflow run** là một lần thực thi cụ thể với input, actor, target, timestamp, bước xử lý và kết quả riêng.

Ví dụ:

- Workflow definition: create-http-service, phiên bản 3.
- Workflow run: req-1042, actor user-an, mục tiêu orders-api/staging.
- Workflow step: validate-request, create-repository, provision-identity, provision-database, deploy, publish-catalog.

Một mô hình trạng thái tham khảo:

~~~text
requested -> validating -> accepted -> running -> succeeded
                |             |          |
              rejected      waiting     failed
                              |          |
                              +------> retrying -> running

cancel_requested -> canceled (nếu hủy an toàn và thành công)
~~~

Các trạng thái này không phải chuẩn chung; quan trọng là phân biệt **đã nhận yêu cầu**, **đang chờ**, **đang thực thi** và **đầu ra thực sự sẵn sàng**. Workflow có thể chạy bất đồng bộ, gồm các bước song song, chờ phê duyệt hoặc lỗi một phần.

### Automation khác orchestration

**Automation** thực hiện một việc tự động, ví dụ tạo repository hoặc deploy một manifest. **Orchestration** phối hợp nhiều công việc qua các hệ thống, quản lý phụ thuộc, retry và trạng thái. Workflow là giao diện khái niệm của hành trình; nó có thể được hiện thực bằng CI/CD pipeline, workflow engine, GitOps hay bộ điều phối tự xây.

### Những câu hỏi hợp đồng workflow phải trả lời

1. Ai được gửi yêu cầu, và bộ dữ liệu đầu vào hợp lệ là gì?
2. Những bước nào có thể tự động, bước nào phải kiểm tra policy hoặc phê duyệt?
3. Khi nào yêu cầu hoàn tất: đã gửi lệnh tạo, đã tạo tài nguyên, hay có endpoint hoạt động?
4. Người dùng tra trạng thái từng bước, nguyên nhân lỗi và kết quả ở đâu?
5. Retry có tạo trùng tài nguyên hay làm sai trạng thái không?
6. Hủy hoặc hoàn tác một yêu cầu đã chạy một phần thế nào?
7. Quyết định và thay đổi được ghi audit ra sao?

Một IDP tốt không cần che giấu mọi chi tiết kỹ thuật, nhưng phải thể hiện đủ **trạng thái và hành động tiếp theo** để người dùng không phải liên tục hỏi nhóm nền tảng.

## 7. Quan hệ và bội số trong mô hình khái niệm

Những mối quan hệ dưới đây cần được thỏa thuận giữa nhóm Platform Engineering, đội ứng dụng, SRE và bảo mật:

| Quan hệ | Cách hiểu | Điều cần làm rõ |
| --- | --- | --- |
| Team **owns** Service | Đội chịu trách nhiệm duy trì service. | Owner chính, liên hệ hỗ trợ, xử lý khi đội thay đổi. |
| Team **owns** Resource | Đội có trách nhiệm với chi phí và vòng đời tài nguyên. | Khác với actor tạo hoặc machine identity. |
| User **requests** WorkflowRun | Người gửi một yêu cầu thay đổi. | Kiểm toán, quyền, team và bối cảnh lúc gửi. |
| Capability **exposes** Operation | Năng lực cung cấp các thao tác có hợp đồng. | Phiên bản API, input/output và điều kiện hoàn tất. |
| WorkflowRun **targets** Service/Environment | Lần thực hiện tác động đối tượng và bối cảnh. | Không vượt quyền hoặc sai môi trường. |
| Service **has** Deployment | Một service có bản triển khai ở các môi trường. | Version, trạng thái và cấu hình theo môi trường. |
| Deployment **runs in** Environment | Bản triển khai thuộc một bối cảnh logic. | Đích vật lý, quota, chính sách. |
| Service **depends on** Resource/Service | Phụ thuộc chức năng và tài nguyên. | Chiều phụ thuộc, owner, chia sẻ và tác động khi xóa. |
| Catalog **indexes** Service | Nơi khám phá metadata và liên kết. | Nguồn dữ liệu, độ mới, trạng thái thực tế. |
| Policy **governs** Action | Ràng buộc ai được thực hiện gì trong điều kiện nào. | Nơi thực thi, ngoại lệ và bằng chứng. |

~~~mermaid
flowchart TB
    TEAM["Team"] -->|"owns 1..n"| SVC["Service"]
    USER["User"] -->|"requests 0..n"| RUN["Workflow run"]
    CAP["Capability"] -->|"invoked by"| RUN
    RUN -->|"targets"| SVC
    RUN -->|"targets"| ENV["Environment"]
    SVC -->|"has 0..n"| DEP["Deployment"]
    DEP -->|"runs in"| ENV
    SVC -->|"uses 0..n"| RES["Resource"]
    CAT["Catalog"] -. "indexes" .-> SVC
    POLICY["Policy"] -. "governs" .-> RUN
    POLICY -. "constrains" .-> ENV
~~~

Trong thực tế, quan hệ nhiều-nhiều khá phổ biến: một user thuộc nhiều team; database dùng chung phục vụ nhiều service; một golden path kết hợp nhiều capability. Sơ đồ trên đơn giản hóa để giúp thảo luận, **không phải schema cơ sở dữ liệu triển khai nguyên trạng**.

### Ranh giới cần kiểm tra khi thiết kế

- **Service và deployment:** không lưu mọi thông tin phát hành vào một trường của service, vì nhiều environment có thể chạy khác phiên bản.
- **Capability và workflow run:** capability là thứ nền tảng cung cấp lâu dài; run là một yêu cầu thực hiện tạm thời có lịch sử riêng.
- **Owner và actor:** người bấm nút, người phê duyệt, tài khoản thực thi và đội quản lý đối tượng có thể khác nhau.
- **Environment và cluster:** môi trường logic có thể ánh xạ nhiều đích, hoặc nhiều môi trường cùng chia sẻ hạ tầng được cô lập.
- **Resource và consumer:** resource có thể dùng chung; không xóa nếu vẫn còn consumer hợp lệ.

## 8. Ví dụ xuyên suốt: tạo và triển khai orders-api

Giả sử **team-checkout** muốn tạo một dịch vụ **orders-api** có PostgreSQL ở **staging**.

| Nhóm khái niệm | Giá trị trong yêu cầu |
| --- | --- |
| **Actor** | user-an, thành viên team-checkout. |
| **Owner** | team-checkout sở hữu orders-api; platform team sở hữu các capability liên quan. |
| **Capabilities** | bootstrap-http-service, provision-postgresql, deploy-service, enable-observability. |
| **Golden path** | Tạo dịch vụ HTTP có template, pipeline, tài nguyên và theo dõi cơ bản. |
| **Service** | orders-api là thành phần phần mềm logic. |
| **Environment** | staging, có network, quyền, quota và chính sách phù hợp. |
| **Resources** | PostgreSQL, workload identity, namespace/application space. |
| **Workflow run** | req-1042 với các bước và trạng thái. |
| **Điều kiện hoàn tất** | Repo có thể phát triển, tài nguyên sẵn sàng, deployment khỏe, owner và dashboard truy cập được. |

### Trình tự từ yêu cầu đến kết quả

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as Platform API
    participant IAM as Identity / Policy
    participant WF as Workflow
    participant Git as Git / CI-CD
    participant Infra as IaC / Cloud / Runtime
    participant Cat as Service Catalog

    Dev->>API: Tạo orders-api cho staging
    API->>IAM: Kiểm tra quyền, quota, chính sách
    alt Không hợp lệ
      IAM-->>API: Từ chối và giải thích
      API-->>Dev: Lỗi / điều kiện cần sửa
    else Hợp lệ
      IAM-->>API: Cho phép
      API->>WF: Khởi tạo run req-1042
      API-->>Dev: requestId + link theo dõi
      WF->>Git: Tạo repo từ template
      Git-->>WF: Repo sẵn sàng
      WF->>Infra: Cấp database và workload identity
      Infra-->>WF: Resource ready
      WF->>Git: Build, test, deploy
      Git->>Infra: Phát hành workload
      Infra-->>WF: Deployment healthy
      WF->>Cat: Đăng ký owner, service, môi trường, dashboard
      Cat-->>WF: Catalog entry ready
      WF-->>API: Workflow succeeded
      Dev->>API: Xem kết quả req-1042
      API-->>Dev: Endpoint, repo, dashboard, owner
    end
~~~

Thực tế có thể chạy song song nhiều bước, xử lý bất đồng bộ và chờ phê duyệt. Sơ đồ minh họa trách nhiệm giữa các hệ thống, không quy định thứ tự bắt buộc cho mọi IDP.

### Khai báo ý định

Một yêu cầu có thể biểu diễn dưới dạng YAML. Đây là **cấu trúc giả định để học**, không phải API chính thức của một công cụ cụ thể:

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
  settings:
    exposure: internal
    observability: standard
~~~

Khai báo thể hiện **mục đích**, còn nền tảng quyết định hoặc đề xuất chi tiết tài nguyên vật lý theo quy định. Người dùng vẫn cần chỉ định yêu cầu ảnh hưởng nghiệp vụ như vùng lưu trữ dữ liệu, mức bảo mật hoặc giới hạn hiệu suất nếu không thể suy ra an toàn.

### Kết quả minh họa

~~~json
{
  "requestId": "req-1042",
  "status": "succeeded",
  "serviceId": "orders-api",
  "owner": "team-checkout",
  "environment": "staging",
  "links": {
    "repository": "https://git.example.org/team-checkout/orders-api",
    "catalog": "https://platform.example.org/catalog/orders-api",
    "deployment": "https://platform.example.org/deployments/dep-2048",
    "dashboard": "https://observability.example.org/services/orders-api"
  }
}
~~~

Các URL chỉ là ví dụ. Kết quả đáng tin phải dựa trên **điều kiện hoàn tất**: deployment thực sự healthy, quyền và tài nguyên đã sẵn sàng, metadata owner và đường dẫn có thể sử dụng trong phạm vi quyền của người nhận.

## 9. Service catalog và metadata: nơi các quan hệ gặp nhau

**Service catalog** cho phép lập trình viên khám phá dịch vụ, chủ sở hữu, vòng đời, repository, deployment, tài nguyên phụ thuộc và liên kết vận hành. Nó là **điểm tra cứu thống nhất**, nhưng không nhất thiết là nguồn thật của mọi dữ liệu.

| Metadata | Đối tượng | Ý nghĩa |
| --- | --- | --- |
| serviceId, name, description | Service | Định danh và tìm kiếm. |
| ownerTeamId, supportContact | Service, resource | Trách nhiệm vận hành và chi phí. |
| repositoryUrl, sourceRevision | Service, build | Liên kết tới mã nguồn cụ thể. |
| environmentId, region, tenant | Deployment, resource | Phạm vi thực thi và ràng buộc chính sách. |
| artifactDigest, deploymentVersion | Build, deployment | Phiên bản chính xác được triển khai. |
| resourceId, providerRef, plan | Resource | Tài nguyên vật lý, cấu hình và giới hạn. |
| workflowRunId, requestedBy, approvedBy | Workflow / audit | Truy vết hành động, quyết định. |
| createdAt, updatedAt, observedAt | Metadata / status | Phân biệt thời điểm tạo, cập nhật, quan sát. |
| dashboardUrl, runbookUrl, onCall | Service / deployment | Thông tin xử lý sự cố. |

### Desired state và observed state

**Desired state** là trạng thái được khai báo mong muốn, ví dụ orders-api staging chạy ba replica. **Observed state** là trạng thái được hệ thống ghi nhận, ví dụ mới có hai replica healthy. Chênh lệch cần được xem là trạng thái chưa hội tụ hoặc drift, không nên tự động coi là thành công.

Mỗi thuộc tính cần có nguồn dữ liệu đáng tin:

- Git/IaC thường giữ cấu hình khai báo và lịch sử thay đổi.
- CI/CD nắm build, kiểm thử và thời điểm phát hành.
- Runtime/cloud API phản ánh các resource và workload hiện có.
- IAM phản ánh quyền thực tế.
- Catalog tổng hợp các mối liên kết, owner và thông tin khám phá.

Đối với thông tin đồng bộ, nên ghi **nguồn và thời điểm quan sát**; dữ liệu lỗi thời có thể gây quyết định sai trong triển khai và xử lý sự cố.

## 10. Guardrails kết nối người dùng, thao tác và môi trường

Chính sách không phải một nút phê duyệt chung cho tất cả tác vụ. Một **policy/guardrail** là quy tắc xác định liệu chủ thể có thể thực hiện hành động lên đối tượng trong một bối cảnh cụ thể hay không, cùng các điều kiện kèm theo.

Ví dụ:

> Developer thuộc team-checkout có thể tự cấp PostgreSQL gói small trong staging khi còn quota; đối với database production chứa dữ liệu nhạy cảm, yêu cầu bổ sung kiểm soát về backup, mã hóa, quyền và phê duyệt theo rủi ro.

| Thành phần chính sách | Câu hỏi |
| --- | --- |
| **Actor** | Ai đã xác thực? Thuộc team/vai trò nào? |
| **Action** | Tạo, deploy, đọc, sửa, cấp quyền hay xóa? |
| **Object** | Service, database, secret, môi trường hay capability nào? |
| **Context** | Staging/production, vùng dữ liệu, ngân sách và mức độ rủi ro? |
| **Decision** | Cho phép, từ chối, yêu cầu phê duyệt hay bổ sung điều kiện? |
| **Evidence** | Lý do, phiên bản policy, người phê duyệt và log thay đổi? |

Kiểm soát có thể được thực hiện ở UI, self-service API, CI/CD, IaC, cloud IAM hoặc admission policy. Những quy định quan trọng phải được **cưỡng chế ở nơi có thẩm quyền thực thi**, vì người dùng có thể thao tác qua đường API hoặc công cụ khác. UI hỗ trợ giải thích chính sách nhưng không thay thế phân quyền tại backend.

Guardrails tốt giúp đường chuẩn nhanh và an toàn: yêu cầu hợp lệ trong giới hạn có thể được xử lý tự động; yêu cầu ngoài chuẩn có lý do từ chối hoặc quy trình ngoại lệ rõ ràng.

## 11. Ownership, tenancy và phụ thuộc chia sẻ

IDP phục vụ nhiều đội cần phân biệt **người sở hữu**, **người sử dụng** và **ranh giới chia sẻ**. Một tài nguyên do một team yêu cầu có thể phục vụ nhiều service hoặc nhiều team. Ví dụ một PostgreSQL instance dùng chung có thể có:

- Owner tài nguyên chịu trách nhiệm chi phí, backup và vòng đời.
- Một hoặc nhiều service tiêu thụ, mỗi service có owner riêng.
- Quyền truy cập riêng cho từng workload identity.
- Chính sách môi trường và dữ liệu quyết định khả năng chia sẻ.

Không nên mặc định xóa service tạo ra tài nguyên đầu tiên cũng có quyền xóa tài nguyên dùng chung. Workflow decommission cần kiểm tra consumer, retention và những yếu tố phụ thuộc trước khi thu hồi.

**Tenancy** có thể được xác định theo doanh nghiệp, team, project hoặc tài khoản; **isolation** cần xét riêng đối với danh tính, dữ liệu, mạng, runtime và chi phí. Dùng chung một cluster không nhất thiết có nghĩa chia sẻ dữ liệu và quyền, và có namespace riêng chưa đủ chứng minh đã cách ly hoàn toàn.

## 12. Quản lý trạng thái: request, resource, deployment và service

Một lỗi mô hình thường gặp là dùng một trường status để mô tả toàn bộ mọi thứ. Cần phân biệt:

| Trạng thái | Áp dụng cho | Diễn giải |
| --- | --- | --- |
| requested / running / failed / succeeded | Workflow run | Yêu cầu đã đi tới bước nào và có hoàn tất đúng hợp đồng không? |
| provisioning / ready / deleting | Resource | Tài nguyên được cấp và hiện có sử dụng được không? |
| deploying / healthy / degraded | Deployment/runtime | Bản phát hành trong môi trường có đáp ứng điều kiện sức khỏe không? |
| active / deprecated / retired | Service | Dịch vụ logic đang ở giai đoạn vòng đời nào? |
| operational / degraded / unavailable | Capability | Năng lực nền tảng hiện có phục vụ người dùng tốt không? |

Một workflow tạo service có thể succeeded rồi vài giờ sau deployment trở nên degraded. Catalog cần cho thấy **trạng thái hiện tại** khác với **lịch sử kết quả của yêu cầu trước**.

### Retry, idempotency và thất bại một phần

Ba câu hỏi khi thiết kế quy trình cấp tài nguyên:

1. **Yêu cầu được gửi lại:** nếu mạng timeout rồi developer bấm gửi lần hai, hệ thống có tạo trùng database không? Dùng request ID hoặc idempotency key và kiểm tra resource đã tồn tại.
2. **Thành công một phần:** repository đã tạo nhưng database thất bại. Trạng thái phải phản ánh đúng từng bước, hỗ trợ retry hoặc dọn dẹp tài nguyên dang dở.
3. **Thay đổi ngoài nền tảng:** nếu một tài nguyên bị sửa trực tiếp trên cloud, hệ thống phát hiện drift và reconcile theo chính sách ra sao?

Tác vụ nhiều hệ thống không nên bị coi như một transaction nguyên tử. Một số thao tác không thể tự hoàn tác mà không có hậu quả dữ liệu; do đó cần thiết kế hướng xử lý lỗi cụ thể.

## 13. Đo trải nghiệm phát triển theo từng đối tượng

Mô hình khái niệm giúp gắn chỉ số với đúng ngữ cảnh:

| Đối tượng | Chỉ số gợi ý | Điều muốn hiểu |
| --- | --- | --- |
| Người dùng/team | Task completion, phản hồi mức độ dễ dùng, số lần cần hỗ trợ. | Có tự chủ hơn không? |
| Capability | Tỷ lệ thành công, độ trễ, số lần can thiệp thủ công. | Năng lực có đáng tin và hữu ích không? |
| Service | Tỷ lệ có owner, runbook, alert và metadata hợp lệ. | Dịch vụ có được quản lý nhất quán không? |
| Environment | Quota, chi phí, policy compliance, resource mồ côi. | Môi trường có an toàn và dễ kiểm soát không? |
| Workflow | Thời gian đầu-cuối p50/p90, queue time, retry/failure/drop-off. | Nút thắt đang ở bước nào? |
| Deployment | Tỷ lệ rollout thành công, lead time, tình trạng rollback. | Đường phát hành ổn định không? |

Chọn một hành trình cụ thể để đo, ví dụ **“tạo HTTP service mới và triển khai staging có quan sát tối thiểu”**:

- **Bắt đầu:** nhận được yêu cầu hợp lệ từ người dùng.
- **Hoàn tất:** repository, pipeline, tài nguyên, deployment healthy, owner và dashboard sẵn sàng.
- **Ngữ cảnh:** team, loại workload, môi trường, phiên bản template.
- **Chỉ số:** thời gian đầu-cuối, thời gian chờ theo bước, tỷ lệ hoàn tất, nguyên nhân lỗi, mức hài lòng.
- **Kiểm soát chất lượng:** quyền, quota, owner, audit và các tiêu chuẩn bảo mật vẫn đạt yêu cầu.

Các chỉ số hiệu quả phân phối phần mềm như lead time for changes, deployment frequency, change failure rate và failed deployment recovery time có thể bổ sung bối cảnh nhưng còn chịu ảnh hưởng của nhiều yếu tố ngoài IDP. Không nên quy mọi thay đổi chỉ số đó trực tiếp cho nền tảng.

## 14. Nguyên tắc biến bản đồ thành thiết kế IDP

### 14.1. Đặt tên capability theo kết quả, giữ backend có thể thay thế

Tên tác vụ như Create Service, Provision Database, Deploy Release phản ánh mục tiêu người dùng. Nền tảng có thể thay cloud provider, CI server hoặc module IaC phía sau nếu hợp đồng công khai vẫn được tôn trọng.

### 14.2. Phân biệt mô hình khai báo và lịch sử hành động

Service definition lưu owner, loại workload, dependency và tiêu chuẩn mong muốn; workflow run lưu actor, input, thời gian, trạng thái, quyết định policy và kết quả của **một lần thực hiện**. Không nên gộp thành một bản ghi rồi làm mất khả năng truy vết.

### 14.3. Xác định nguồn thật và định danh ổn định

Sử dụng serviceId, teamId, environmentId, resourceId đủ ổn định để giữ quan hệ khi tên hiển thị thay đổi. Catalog có thể tổng hợp các nguồn, nhưng cần chính sách đồng bộ và giải quyết dữ liệu mâu thuẫn.

### 14.4. Viết điều kiện hoàn tất cụ thể

Tạo database thành công nên có nghĩa resource usable, quyền và kết nối phù hợp, chứ không chỉ đã gửi yêu cầu IaC. Triển khai thành công phải có trạng thái rollout hoặc tiêu chí health đã định nghĩa.

### 14.5. Thiết kế vòng đời và ngoại lệ

Golden path có phiên bản, cách nâng cấp và đường hỗ trợ cho workload đặc thù. Resource có quy trình thu hồi. Quyền có kiểm tra và audit. Nếu chỉ thiết kế bước tạo mới, IDP sẽ sớm tích lũy dịch vụ và tài nguyên mồ côi.

### 14.6. Vận hành nền tảng như sản phẩm nội bộ

Capability cần có owner, tài liệu, giám sát, alert, runbook, quản lý phiên bản và kênh hỗ trợ. Người dùng cần biết nơi báo lỗi, xem tiến độ và gửi phản hồi. Nền tảng cũng có độ tin cậy cần quản lý như các dịch vụ mà nó hỗ trợ.

## 15. Các nhầm lẫn thường gặp

| Nhầm lẫn | Vấn đề phát sinh | Cách sửa |
| --- | --- | --- |
| Portal chính là IDP | Có giao diện nhưng tác vụ vẫn phải gửi ticket. | Xác định capability và workflow đầu-cuối. |
| Service bằng pod hoặc deployment | Khó phân biệt môi trường, phiên bản và owner. | Tách service logic khỏi deployment và runtime. |
| Environment bằng cluster | Khó thay đổi đích thực thi hoặc policy. | Định nghĩa môi trường logic và ánh xạ hạ tầng. |
| Actor bằng owner | Kiểm toán và trách nhiệm dài hạn bị nhầm lẫn. | Tách requestedBy, approvedBy, execution identity và owner. |
| Capability bằng workflow run | Không rõ một chức năng lâu dài và một lần thực hiện khác nhau thế nào. | Phân biệt hợp đồng capability, definition và run. |
| Catalog là nguồn thật cho mọi trạng thái | Dữ liệu lỗi thời, mâu thuẫn runtime và CI/CD. | Xác định nguồn theo từng trường và thời điểm quan sát. |
| Resource luôn thuộc một service duy nhất | Xóa nhầm tài nguyên dùng chung. | Theo dõi owner và consumer riêng. |
| Kiểm tra policy chỉ bằng nút trong portal | API hoặc cloud có thể bị gọi vượt qua kiểm soát. | Cưỡng chế ở những điểm có thẩm quyền. |
| Workflow báo succeeded ngay khi nhận yêu cầu | Người dùng tưởng đã có resource usable. | Định nghĩa completion criteria và kiểm chứng thực tế. |
| Chỉ xây bước tạo mới | Không có cơ chế nâng cấp hoặc thu hồi tài nguyên. | Bao phủ vòng đời và đường xử lý lỗi. |

## 16. Bài tập ứng dụng

Một công ty có ba nhóm backend và một nhóm nền tảng. Nhóm thanh toán muốn tạo **billing-worker**, nhận sự kiện từ queue và ghi database, với deployment riêng ở staging và production.

Hãy lập bản đồ:

1. **Người dùng:** ai gửi yêu cầu, ai sở hữu worker, ai quản lý queue dùng chung, ai được phê duyệt production?
2. **Capabilities:** cần bootstrap worker, cấp quyền queue, database, deploy, observability và chức năng vòng đời nào?
3. **Service và resource:** phân biệt billing-worker với deployment, queue, database và những consumer khác của queue.
4. **Environment:** staging và production khác nhau về quyền, vùng dữ liệu, quota, SLA và isolation ra sao?
5. **Workflow:** những bước, điều kiện, quyết định chính sách, trạng thái, retry và cách xử lý thất bại một phần là gì?
6. **Kết quả:** khi nào có thể báo workflow đã hoàn tất? Chỉ khi tạo repository hay khi worker chạy, kết nối tài nguyên và có tín hiệu quan sát?
7. **Đo lường:** chọn ít nhất một chỉ số tốc độ, một chỉ số hoàn tất, một chỉ số chính sách và một chỉ số trải nghiệm người dùng.

Nếu sơ đồ cuối cùng chưa trả lời được **ai được làm**, **ai chịu trách nhiệm**, **thay đổi đối tượng nào**, **ở đâu**, **thông qua khả năng nào** và **xác minh hoàn tất ra sao**, mô hình còn thiếu quan hệ cần làm rõ.

## 17. Ghi nhớ

- **Người dùng, actor và owner:** người gửi yêu cầu, người phê duyệt, danh tính thực thi và đội chịu trách nhiệm có thể khác nhau.
- **Capability** là năng lực với hợp đồng đầu vào, đầu ra, policy và vòng đời; **template** là mẫu khởi tạo; **golden path** liên kết nhiều năng lực thành hành trình khuyến nghị.
- **Service** là thành phần phần mềm logic; **deployment** là phiên bản/cấu hình chạy trong environment; **resource** là đối tượng hạ tầng hỗ trợ. Chúng có quan hệ nhiều-nhiều trong một số tình huống.
- **Environment** là ngữ cảnh logic của triển khai, quyền, dữ liệu và quota, không bắt buộc tương đương một cluster.
- **Workflow definition** mô tả cách làm; **workflow run** là lần thực thi cụ thể với trạng thái, kiểm toán, retry và xử lý lỗi.
- **Catalog** kết nối service, owner, nguồn dữ liệu và trạng thái; **guardrails** bảo vệ mọi đường thực thi có hiệu lực.
- **Đo trải nghiệm** theo hành trình từ yêu cầu đến kết quả usable, kết hợp thời gian, tỷ lệ thành công, chất lượng và phản hồi developer.

**Câu hỏi tự ôn tập:** Khi một developer nói “Tôi muốn tạo dịch vụ và triển khai lên staging”, bạn có thể chỉ ra một ví dụ cụ thể cho từng nhóm **người dùng, khả năng nền tảng, dịch vụ, môi trường và quy trình**, mô tả quan hệ giữa chúng và xác định điều kiện nền tảng được báo “hoàn thành” hay không?
