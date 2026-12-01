# Đánh giá khi nào cần tách không gian quản lý hoặc tách hệ thống nền tảng

Internal Developer Platform (IDP) thường phục vụ nhiều team, domain và đơn vị kinh doanh. Các nhóm dùng chung service catalog, template, CI/CD, môi trường chạy, quan sát hệ thống, secret management và quy trình cấp tài nguyên. Chia sẻ nền tảng giúp giảm chi phí, thống nhất cách vận hành và tạo trải nghiệm developer nhất quán. Tuy nhiên, khi tổ chức mở rộng, có team cần ranh giới bảo mật riêng, yêu cầu tuân thủ khác nhau, lịch nâng cấp độc lập hoặc mức độ tự chủ cao hơn. Khi đó cần đánh giá có nên tách không gian quản lý (management space) hay tách thành các hệ thống nền tảng riêng.

Quyết định này không chỉ là chọn số lượng cluster hoặc cài thêm một bản IDP. Nó xác định ranh giới tin cậy, quyền quản trị, dữ liệu, chính sách, vòng đời phát hành, khả năng phục hồi và trách nhiệm vận hành. Tách quá sớm tạo ra nhiều hệ thống trùng lặp, tăng chi phí và làm trải nghiệm developer thiếu nhất quán. Chia sẻ quá lâu có thể khiến một lỗi, một quyền quản trị hoặc một đợt nâng cấp ảnh hưởng tới toàn bộ tổ chức.

Một cách tiếp cận thực tế là bắt đầu với nền tảng dùng chung có tenant isolation rõ ràng, sau đó tách theo cấp độ khi có bằng chứng về nhu cầu. Có thể tách workspace hoặc tenant trong cùng control plane; tách control plane nhưng chia sẻ một số dịch vụ data plane; hoặc vận hành các platform stack độc lập. Mỗi cấp có chi phí và mức cô lập khác nhau.

## 1. Phân biệt không gian quản lý và hệ thống nền tảng riêng

Hai khái niệm thường bị dùng lẫn nhau:

- **Tách không gian quản lý:** tạo ranh giới logic hoặc quản trị riêng cho team, domain hay tenant trong cùng một hệ thống nền tảng. Các nhóm có thể có catalog view, policy scope, quota, ownership, approval và môi trường riêng nhưng vẫn dùng chung một số control-plane services.
- **Tách hệ thống nền tảng:** triển khai một control plane hoặc platform stack riêng với identity integration, database, policy engine, API, controller và lifecycle riêng. Hệ thống đó có thể dùng chung một số dịch vụ hạ tầng hoặc data plane nếu ranh giới được thiết kế rõ.

Ví dụ, hai domain có thể dùng chung portal và API nhưng có tenant boundary, RBAC, catalog và quota riêng. Đây là tách không gian quản lý. Một đơn vị chịu yêu cầu pháp lý riêng có thể cần control plane, audit store và key management độc lập. Đây có thể là lý do để tách platform instance.

### 1.1. Các cấp độ cô lập

| Cấp độ | Cách triển khai | Mức cô lập | Chi phí vận hành |
|---|---|---|---|
| Logical workspace | Namespace, project hoặc workspace riêng | Thấp đến trung bình, phụ thuộc enforcement | Thấp |
| Tenant isolation trong shared control plane | Tenant-aware API, policy, data partition và quota | Trung bình đến cao nếu thiết kế đúng | Trung bình |
| Dedicated management space | Control plane chung nhưng tách quản trị, catalog scope và policy domain | Cao hơn về quyền và vận hành | Trung bình |
| Dedicated control plane | API, database, controllers và policy engine riêng | Cao | Cao |
| Dedicated platform stack | Control plane, data plane và hạ tầng phụ trợ riêng | Rất cao, tùy trust boundary | Rất cao |

Không có một cấp độ phù hợp cho mọi tổ chức. Cần xác định chính xác tài sản nào phải được cô lập: dữ liệu, danh tính, khóa, control-plane API, workload, network, audit, hay toàn bộ chuỗi vận hành.

## 2. Hiểu ranh giới control plane và data plane

IDP thường có các thành phần:

- **Management plane:** nơi định nghĩa tổ chức, tenant, team, policy, quota và quyền quản trị.
- **Control plane:** portal, API, service catalog, workflow engine, policy engine, controller và trạng thái mong muốn.
- **Data plane:** workload, cluster, runtime, database, network, secret delivery và các tài nguyên được quản lý.
- **Shared services:** identity provider, artifact registry, observability backend, DNS, network backbone hoặc cloud account services.

Các lớp này không nhất thiết phải cùng một ranh giới. Một tổ chức có thể dùng chung portal nhưng tách control plane; hoặc tách management plane nhưng giữ data plane trên các cluster dùng chung.

~~~mermaid
flowchart TB
    subgraph Shared["Shared platform services"]
        Portal["Developer portal"]
        Catalog["Service catalog"]
        Identity["Enterprise identity"]
        Telemetry["Shared observability"]
    end
    subgraph CP["Shared control plane"]
        API["Platform API"]
        Policy["Policy decision"]
        Workflow["Workflow and controllers"]
        Tenant["Tenant and team boundaries"]
    end
    subgraph DP1["Domain A data plane"]
        A1["Cluster A"]
        A2["Databases and services"]
    end
    subgraph DP2["Domain B data plane"]
        B1["Cluster B"]
        B2["Databases and services"]
    end
    Portal --> API
    Catalog --> API
    Identity --> API
    API --> Policy
    Tenant --> Policy
    Policy --> Workflow
    Workflow --> A1
    Workflow --> B1
    A1 --> A2
    B1 --> B2
    A1 --> Telemetry
    B1 --> Telemetry
~~~

Sơ đồ thể hiện một mô hình minh họa: control plane chung quản lý hai data plane. Nếu policy hoặc identity boundary không đủ mạnh, việc tách cluster vẫn chưa tạo được ranh giới quản trị độc lập.

## 3. Các yếu tố cần đánh giá

Quyết định tách cần dựa trên nhiều yếu tố, không chỉ số lượng team.

### 3.1. Trust boundary và yêu cầu bảo mật

Hãy xác định team có được phép tin cậy lẫn nhau ở cấp quản trị hay không:

- Một team có thể xem metadata, logs hoặc resource inventory của team khác không?
- Platform operator có thể truy cập workload, secret hoặc audit data của mọi domain không?
- Team có thể thay đổi policy ảnh hưởng tới tenant khác không?
- Có yêu cầu separation of duties giữa các đơn vị không?
- Một credential hoặc workload identity bị xâm nhập có thể lan sang phạm vi nào?

Nếu các nhóm là những security domain độc lập, chỉ chia namespace hoặc catalog view có thể không đủ. Cần xem xét tách identity boundary, key management, control-plane credentials, network và audit.

### 3.2. Compliance và data residency

Các yêu cầu pháp lý hoặc hợp đồng có thể quy định:

- Dữ liệu phải lưu ở region hoặc quốc gia cụ thể.
- Audit log phải được lưu trong hệ thống riêng.
- Khóa mã hóa phải do một đơn vị kiểm soát.
- Administrator phải thuộc một nhóm nhân sự được phê duyệt.
- Dữ liệu không được xử lý bởi shared service ở ngoài phạm vi.
- Có yêu cầu retention, legal hold hoặc chứng minh kiểm soát riêng.

Nếu shared control plane ghi metadata, event hoặc audit ra một vùng không được phép, việc chỉ tách workload data plane có thể không giải quyết được yêu cầu.

### 3.3. Blast radius và failure domain

Đánh giá tác động nếu các thành phần sau gặp sự cố:

- Identity provider hoặc group sync.
- Policy engine hoặc policy bundle.
- Shared database của catalog.
- Workflow queue và controller.
- Portal/API gateway.
- Secret manager integration.
- Upgrade hoặc migration của control plane.

Nếu một lỗi có thể làm dừng self-service của mọi domain, hãy xem xét tách control plane hoặc ít nhất phân vùng các dịch vụ quan trọng.

### 3.4. Mức độ tự chủ và governance

Một số domain cần tự quyết định:

- Lịch deploy và nâng cấp.
- Release channel và policy rollout.
- Service catalog schema hoặc taxonomy.
- Template và golden path.
- Quota và resource profile.
- Incident response và maintenance window.
- Approval workflow và change management.

Nếu mọi thay đổi đều phải đi qua một platform team trung tâm, tốc độ của các domain có thể bị giới hạn. Tuy nhiên, tự chủ không nhất thiết yêu cầu một platform stack riêng; delegated administration và policy scope có thể đủ.

### 3.5. Quy mô và hiệu năng

Số lượng team là chỉ báo yếu. Cần đo:

- Số service, environment, workload và resource.
- Request rate và concurrency của self-service API.
- Số policy evaluations mỗi giây.
- Số event và workflow operations.
- Kích thước catalog và audit data.
- Số lần reconcile và thời gian queue.
- Tenant lớn nhất so với phần còn lại.

Nếu một tenant chiếm phần lớn capacity hoặc tạo workload pattern khác biệt, partitioning, quota hoặc dedicated control plane có thể phù hợp.

### 3.6. Lifecycle và nhịp thay đổi

Các domain có thể dùng runtime, cloud provider hoặc policy framework khác nhau. Nếu một nhóm cần nâng cấp nhanh, trong khi nhóm khác cần freeze dài, shared release cadence có thể gây xung đột.

Tách release channel, controller pool hoặc control plane khi khác biệt lifecycle tạo rủi ro thực tế. Tránh tách chỉ vì một nhóm muốn thử nghiệm; preview channel hoặc isolated sandbox có thể đáp ứng nhu cầu đó.

### 3.7. Availability và disaster recovery

Một domain có thể yêu cầu RTO/RPO khác với phần còn lại. Nếu dùng chung control-plane database, queue hoặc identity dependency, availability của domain vẫn bị ràng buộc bởi shared service.

Đánh giá:

- Có cần independent failover không?
- Có cần backup/restore riêng không?
- Có cần chạy control plane trong region khác không?
- Có thể khôi phục một tenant mà không ảnh hưởng tenant khác không?
- Khi shared identity hoặc network lỗi, domain có chế độ hoạt động giới hạn không?

### 3.8. Chi phí và năng lực vận hành

Một platform instance riêng kéo theo chi phí compute, database, queue, monitoring, backup, upgrade, on-call, security review và disaster recovery. Nó cũng cần đội ngũ có năng lực vận hành.

So sánh tổng chi phí sở hữu (TCO), không chỉ chi phí cluster. Nếu không có người chịu trách nhiệm patch, rotate credentials và xử lý incident, một control plane riêng có thể tạo ra rủi ro lớn hơn lợi ích cô lập.

## 4. Khi nào shared platform với logical isolation là đủ

Một control plane dùng chung thường phù hợp khi:

- Các team thuộc cùng một tổ chức và cùng trust domain.
- Có một identity provider và governance baseline chung.
- Quyền có thể giới hạn bằng tenant-aware authorization.
- Dữ liệu catalog, logs và metadata có thể phân vùng đáng tin cậy.
- Các domain chấp nhận chung release cadence hoặc có release channels.
- Shared services đáp ứng latency, availability và capacity.
- Không có yêu cầu pháp lý bắt buộc control plane riêng.
- Platform team có thể thực thi policy nhất quán.

### 4.1. Những kiểm soát cần có

- Tenant ID được xác định từ identity context đáng tin cậy.
- Mọi API query và mutation đều kiểm tra tenant scope ở server-side.
- RBAC/ABAC/ReBAC áp dụng theo resource ownership.
- Catalog, secrets và audit có data access boundary.
- Quota và rate limit theo tenant.
- Policy change có scope và approval.
- Logs không để lộ metadata của tenant khác.
- Test tự động bao phủ cross-tenant access và privilege escalation.

### 4.2. Dấu hiệu shared platform đang bị thiết kế sai

Nếu ứng dụng chỉ ẩn menu theo team nhưng backend không kiểm tra object-level authorization, đó không phải tenant isolation. Nếu mọi controller dùng một service account có quyền admin trên mọi namespace, namespace không tạo được ranh giới quyền thực tế.

Shared platform chỉ phù hợp khi isolation được thực thi tại các lớp dữ liệu và hành động, không chỉ ở giao diện.

## 5. Khi nào cần tách không gian quản lý

Tách management space là lựa chọn trung gian khi các nhóm cần ownership và policy riêng nhưng vẫn có thể dùng chung control-plane infrastructure.

Các dấu hiệu:

- Team cần catalog, service ownership và quota độc lập.
- Domain cần approval workflow riêng.
- Có nhiều nhóm quản trị nhưng vẫn cùng trust domain.
- Cần giới hạn ai được thay đổi template hoặc policy trong một phạm vi.
- Cần tách reporting, billing hoặc audit view.
- Có lifecycle khác nhau nhưng vẫn dùng chung API/controller platform.

### 5.1. Các thành phần nên tách logic

- Workspace/tenant và resource namespace.
- Service catalog scope.
- Team membership và delegated admin.
- Policy namespace và policy ownership.
- Quota, budget và capacity pool.
- Approval workflow và change window.
- Audit view và retention policy nếu hạ tầng hỗ trợ.
- Template catalog và release channel.

### 5.2. Các thành phần vẫn có thể dùng chung

- Portal shell và frontend.
- API gateway.
- Identity provider.
- Artifact registry.
- Telemetry transport.
- Shared controller runtime nếu mỗi reconcile request có tenant scope và workload identity riêng.

Việc dùng chung phải được chứng minh bằng enforcement và threat model. Nếu một shared component có quyền truy cập dữ liệu của mọi tenant, cần xem đó là privileged boundary và bảo vệ tương ứng.

## 6. Khi nào cần tách control plane hoặc platform system

Tách control plane là quyết định lớn hơn. Nó phù hợp khi một hoặc nhiều điều kiện sau là hard requirement:

- Quy định hoặc hợp đồng yêu cầu quản trị, audit hoặc metadata ở hệ thống riêng.
- Các nhóm thuộc trust domain khác nhau và không thể chia sẻ administrator authority.
- Một sự cố ở domain này không được phép ảnh hưởng khả năng quản lý của domain khác.
- Có yêu cầu availability, RTO/RPO hoặc maintenance window độc lập.
- Lifecycle hoặc compatibility khác biệt đến mức shared release cadence không an toàn.
- Quy mô hoặc workload pattern gây noisy neighbor không thể xử lý bằng quota/partitioning.
- Domain cần kiểm soát riêng encryption keys, signing keys hoặc identity federation.
- Có ranh giới sở hữu pháp nhân, khách hàng hoặc hợp đồng độc lập.

### 6.1. Tách control plane nhưng chia sẻ data plane

Hai control plane có thể quản lý các cluster khác nhau hoặc các namespace tách biệt trên một hạ tầng chung. Cần xác định rõ:

- Cluster admin thuộc ai?
- Control plane nào có quyền deploy vào namespace?
- Có shared admission controller không?
- Secret và certificate được phát hành từ CA nào?
- Network policy được enforce ở đâu?
- Một control plane có thể đọc metadata của control plane khác không?

Nếu cluster admin hoặc cloud account owner vẫn có quyền trên mọi domain, data plane chưa chắc độc lập về trust.

### 6.2. Tách toàn bộ platform stack

Tách toàn bộ platform stack có thể bao gồm portal, API, catalog database, workflow engine, policy service, controller, secrets integration, telemetry và deployment pipelines riêng.

Mức cô lập cao nhưng tăng:

- Số thành phần phải patch và nâng cấp.
- Số policy bundles và template cần duy trì.
- Số backup/restore và disaster recovery procedures.
- Số on-call rotation và incident playbooks.
- Khả năng drift giữa các platform instances.
- Chi phí tích hợp identity, observability và security.

Chỉ chọn khi lợi ích về trust, compliance, autonomy hoặc availability vượt tổng chi phí vận hành.

## 7. Hard gates và soft signals

Một số yếu tố là điều kiện bắt buộc; một số khác có thể xử lý bằng kiến trúc hoặc governance.

### 7.1. Hard gates

Tách control plane hoặc một số thành phần nếu:

- Pháp lý yêu cầu dữ liệu hoặc quản trị tách biệt và không thể đáp ứng bằng partitioning.
- Threat model không chấp nhận shared administrator hoặc shared credential.
- Khách hàng/hợp đồng yêu cầu dedicated environment.
- Một failure domain chung vi phạm SLO hoặc recovery objective bắt buộc.
- Key custody hoặc audit evidence phải do đơn vị riêng kiểm soát.

Hard gate cần có bằng chứng từ security, legal, compliance hoặc architecture owner. Không dùng giả định “có vẻ an toàn hơn” làm lý do duy nhất.

### 7.2. Soft signals

Các dấu hiệu nên thúc đẩy đánh giá:

- Team thường xuyên chờ platform release.
- Một tenant gây noisy neighbor.
- Policy exception ngày càng nhiều.
- Template và runtime khác biệt lớn.
- Catalog có nhiều quy tắc ownership riêng.
- Một domain có incident rate hoặc upgrade cadence khác biệt.
- Shared control plane khó đạt latency hoặc capacity mục tiêu.

Soft signal thường có thể giải quyết bằng delegated administration, partitioning, quota, queue isolation, release channels hoặc dedicated worker pools trước khi tách toàn bộ hệ thống.

## 8. Ranh giới identity và quyền quản trị

Identity là một trong những ranh giới quan trọng nhất. Một hệ thống riêng nhưng dùng chung administrator identity và quyền root có thể không đạt mức cô lập mong muốn.

Đánh giá:

- Có dùng chung identity provider không?
- Group và role được đồng bộ từ nguồn nào?
- Có delegated admin theo tenant không?
- Platform operator có quyền impersonate user ở domain khác không?
- Workload identity có scope theo cluster/namespace/service không?
- Break-glass credential có độc lập và audit riêng không?
- Có thể revoke quyền một domain mà không ảnh hưởng domain khác không?

### 8.1. Federated identity

Các control plane riêng có thể tin cùng enterprise identity provider nhưng dùng audience, client ID, group mapping và role mapping riêng. Điều này cho phép SSO chung trong khi giới hạn token và permission theo từng platform instance.

Không tái sử dụng access token có audience rộng cho mọi control plane. Mỗi API cần xác minh issuer, audience, scope và principal context.

### 8.2. Privileged access

Nếu platform operator có quyền truy cập tất cả tenant, cần kiểm soát JIT access, approval, session recording hoặc audit, tùy mức rủi ro. Với trust domain độc lập, có thể cần operator pool riêng hoặc quyền hỗ trợ chỉ đọc.

### 8.3. Break-glass

Break-glass cần scope theo platform/tenant, thời hạn ngắn, lý do và incident reference. Không nên có một credential khẩn cấp dùng chung cho mọi instance nếu yêu cầu cô lập đòi hỏi độc lập.

## 9. Data isolation và audit boundary

Tách workspace không có ý nghĩa nếu query, export hoặc log aggregation vẫn để lộ dữ liệu giữa các team.

Các loại dữ liệu cần phân loại:

- Service metadata và ownership.
- Deployment history và environment variables.
- Secret references và certificate metadata.
- Logs, traces và metrics.
- Audit events và access history.
- Cost/billing records.
- Vulnerability findings và compliance evidence.
- Backup và disaster recovery snapshots.

### 9.1. Các mô hình lưu trữ

| Mô hình | Mô tả | Đánh đổi |
|---|---|---|
| Shared database, tenant key | Dùng chung schema, mọi record có tenant ID | Chi phí thấp, yêu cầu query isolation rất chặt |
| Schema per tenant | Mỗi tenant có schema riêng trong database chung | Tách logic tốt hơn, migration phức tạp |
| Database per tenant | Database riêng cho mỗi tenant | Cô lập và backup riêng, chi phí cao hơn |
| Dedicated data store | Data store và key riêng | Mức cô lập cao, vận hành nhiều hơn |

### 9.2. Audit

Audit cần ghi actor, tenant, action, resource, policy decision, thời điểm và kết quả. Với yêu cầu độc lập, có thể cần audit store riêng, retention riêng và quyền truy cập chỉ đọc cho auditor.

### 9.3. Backup và restore

Nếu shared database được backup chung, cần chứng minh có thể restore riêng một tenant mà không làm mất dữ liệu tenant khác. Nếu không thể, có thể cần logical export, point-in-time restore vào môi trường tạm hoặc database riêng.

## 10. Policy governance giữa các team

Một platform đa team cần kết hợp baseline chung với policy riêng theo domain.

Mô hình policy có thể gồm:

1. Organization baseline: các điều kiện tối thiểu áp dụng cho mọi team.
2. Domain policy: yêu cầu bổ sung theo ngành hoặc loại dữ liệu.
3. Team policy: quota, ownership và workflow nội bộ.
4. Service policy: ràng buộc theo workload cụ thể.
5. Environment policy: điều kiện khác nhau giữa development, staging và production.

### 10.1. Precedence và conflict

Phải quy định rõ deny/allow precedence, cách kế thừa và xử lý conflict. Một mô hình thường dùng là explicit deny luôn thắng allow; policy con có thể bổ sung điều kiện chặt hơn nhưng không được nới lỏng baseline nếu không có exception được phê duyệt.

### 10.2. Delegated policy ownership

Team có thể quản lý policy trong scope của mình, nhưng không được sửa baseline của tổ chức. Policy repository nên có owner, version, review, test và audit.

### 10.3. Exception lifecycle

Exception cần có:

- Lý do và business justification.
- Resource/team scope.
- Người phê duyệt.
- Thời hạn hết hiệu lực.
- Compensating control.
- Owner chịu trách nhiệm.
- Ngày review lại.

Exception không có expiry dễ trở thành policy thứ hai không được quản trị.

## 11. Service catalog và developer experience

Tách platform có thể làm catalog phân mảnh. Developer cần biết service nằm ở domain nào, request resource qua đâu, ai là owner và support channel nào chịu trách nhiệm.

Có thể dùng một catalog federation hoặc portal tổng hợp nhiều catalog:

- Catalog trung tâm chứa service ID, owner, domain và platform endpoint.
- Catalog riêng giữ metadata nhạy cảm hoặc workflow nội bộ.
- Portal dùng identity context để chỉ hiển thị các service được phép.
- Deep link chuyển developer tới đúng management space.

Không đồng bộ mọi metadata nếu dữ liệu có yêu cầu residency hoặc confidentiality. Federation cần chọn field được phép chia sẻ.

### 11.1. Golden Paths

Golden Path có thể được chia sẻ ở cấp organization, sau đó cho phép domain override các tham số trong phạm vi được phép. Nếu mỗi platform instance tự fork template, drift tăng nhanh. Dùng versioned template, upstream source và quy trình contribution để giữ khả năng tái sử dụng.

### 11.2. Developer discovery

Developer không nên phải hiểu sơ đồ hạ tầng để chọn platform. Portal có thể route request dựa trên service ownership, data classification hoặc domain, đồng thời giải thích vì sao một request thuộc management space cụ thể.

## 12. Quota, capacity và noisy neighbor

Shared control plane cần quota và fairness để một tenant không tiêu thụ toàn bộ capacity:

- API rate limits.
- Workflow concurrency.
- Controller worker pools.
- Queue partitions.
- Database connection limits.
- Resource provisioning quotas.
- Telemetry ingestion budgets.
- Artifact storage quotas.

Nếu quota và queue partition giải quyết được noisy neighbor, chưa cần tách control plane. Nếu một tenant có tải lớn và đặc tính riêng biệt, dedicated worker pool hoặc control plane có thể hợp lý.

### 12.1. Fairness

Có thể dùng weighted fair queue, per-tenant token bucket hoặc reserved capacity. Emergency operations cần priority nhưng phải có audit và giới hạn.

### 12.2. Capacity planning

Đo request rate, p95/p99 latency, queue lag, controller reconcile time, database contention và tenant distribution. Đừng quyết định tách chỉ dựa vào tổng số service nếu chưa xác định bottleneck.

## 13. Release management và version skew

Một shared control plane thường có một lịch nâng cấp chung. Tách không gian quản lý có thể cho phép release channel riêng, nhưng nếu controller hoặc API vẫn dùng chung binary thì khả năng cô lập lifecycle còn hạn chế.

Các lựa chọn:

- Shared release cadence.
- Stable/preview channels.
- Feature flags theo tenant.
- Dedicated controller pools.
- Independent control-plane versions.

### 13.1. Version compatibility

Nếu portal, API, controller và agents có version khác nhau, cần compatibility matrix và upgrade order. Tách instance làm tăng số tổ hợp version phải kiểm thử.

### 13.2. Upgrade blast radius

Đánh giá lỗi migration database, policy bundle hoặc API contract có thể ảnh hưởng bao nhiêu tenant. Nếu shared migration không thể rollout an toàn theo tenant, cần cải tiến migration strategy hoặc tách data/control plane.

### 13.3. Rollback

Rollback một platform instance có thể độc lập nếu state và database tách riêng. Với shared control plane, rollback binary có thể ảnh hưởng tất cả tenant; feature flag hoặc staged rollout giúp giới hạn phạm vi.

## 14. Availability, DR và failure-domain isolation

Tách platform chỉ có ích nếu các dependency quan trọng cũng được xem xét:

- Control-plane database.
- Message broker.
- Identity provider.
- DNS/network.
- Secret manager/KMS.
- Artifact registry.
- Observability backend.
- Cloud account/project.

Nếu hai control plane riêng vẫn phụ thuộc cùng một database hoặc KMS, một lỗi ở dependency đó vẫn có thể ảnh hưởng cả hai.

### 14.1. Independent recovery

Đặt RTO/RPO cho từng domain. Kiểm thử restore riêng, rotate credentials, rebuild controller và replay event. Không coi backup thành công là bằng chứng DR thành công.

### 14.2. Shared identity outage

Nếu SSO không khả dụng, các control plane có thể cùng mất khả năng xác thực. Cần định nghĩa cache/session behavior, emergency access và giới hạn hoạt động trong outage. Không tạo local admin không được quản lý để né dependency.

### 14.3. Regional separation

Data residency có thể yêu cầu data plane ở một region, nhưng control plane metadata và logs cũng cần xem xét. Phân biệt location của workload, data store, backup, telemetry và control-plane processing.

## 15. Economics: tổng chi phí sở hữu

So sánh chi phí shared và dedicated theo toàn bộ vòng đời.

### 15.1. Chi phí shared platform

- Phát triển tenant isolation và policy enforcement.
- Quản lý noisy neighbor và fairness.
- Thiết kế data partitioning và audit.
- Điều phối release chung.
- Xử lý ngoại lệ giữa các domain.

### 15.2. Chi phí dedicated platform

- Compute, database, queue và storage riêng.
- Backup, DR và security monitoring.
- Patch, upgrade và vulnerability management.
- On-call, incident response và capacity planning.
- Identity, network, DNS và integration setup.
- Template/policy drift và version compatibility.
- Chi phí chuyển đổi và vận hành song song.

### 15.3. TCO theo thời gian

Không chỉ so chi phí tháng đầu. Tính chi phí 12-36 tháng, bao gồm nhân sự, nâng cấp, DR test, audit, license, cloud resources và migration. Tách một control plane nhưng không có owner vận hành sẽ tạo operational debt.

## 16. Ma trận quyết định

Có thể dùng ma trận định tính để bắt đầu:

| Tiêu chí | Shared logical spaces | Dedicated management space | Dedicated control plane |
|---|---|---|---|
| Cùng trust domain | Phù hợp | Phù hợp | Có thể dư thừa |
| Data residency khác biệt | Chỉ khi metadata cũng đáp ứng | Tùy data boundary | Thường phù hợp hơn |
| Admin authority phải độc lập | Khó hơn | Có thể đáp ứng một phần | Phù hợp |
| Release cadence khác nhau | Feature/channel | Một phần độc lập | Độc lập hơn |
| Noisy neighbor | Quota/partition | Queue/pool riêng | Cô lập mạnh hơn |
| RTO/RPO độc lập | Khó nếu shared dependency | Tùy kiến trúc | Dễ thiết kế hơn |
| Chi phí vận hành | Thấp | Trung bình | Cao |
| Drift risk | Thấp hơn | Trung bình | Cao hơn |
| Team autonomy | Thông qua delegated admin | Cao hơn | Cao nhất |

### 16.1. Scoring có trọng số

Với các tiêu chí không phải hard gate, có thể chấm điểm 1-5 và gán trọng số:

~~~text
Decision score =
  sum(weight_i * option_score_i) / sum(weight_i)
~~~

Ví dụ tiêu chí:

- Security isolation: 25%.
- Compliance/data residency: 20%.
- Availability/failure domain: 15%.
- Team autonomy: 10%.
- Scale/performance: 10%.
- Lifecycle independence: 10%.
- Operational cost and staffing: 10%.

Trọng số chỉ là ví dụ. Mỗi tổ chức cần điều chỉnh theo risk appetite và yêu cầu thực tế. Hard gate không nên bị bù trừ bằng điểm cao ở chi phí hoặc developer experience.

### 16.2. Decision record

Ghi lại:

- Bối cảnh và mục tiêu.
- Các phương án đã xét.
- Hard gates và bằng chứng.
- Điểm số cùng trọng số.
- Shared dependencies còn lại.
- Rủi ro chấp nhận.
- Owner và thời điểm review lại.

Quyết định cần có ngày xem xét lại vì quy mô, pháp lý và threat model có thể thay đổi.

## 17. Ví dụ tình huống

### 17.1. Nhiều team trong cùng một business domain

Các team cùng dùng enterprise identity, runtime, cloud account và security baseline. Họ chỉ cần catalog, quota và ownership riêng.

**Phương án:** shared control plane với tenant-aware authorization, workspace riêng và delegated administration. Tách platform instance thường chưa cần thiết.

### 17.2. Domain regulated với yêu cầu audit và key custody riêng

Một domain xử lý dữ liệu nhạy cảm phải kiểm soát khóa, audit retention và quyền administrator riêng. Shared control plane đang ghi metadata và logs vào hệ thống chung.

**Phương án:** đánh giá dedicated control plane hoặc tách các thành phần chứa dữ liệu/khóa trước. Cần chứng minh toàn bộ data flow và admin path đáp ứng yêu cầu, không chỉ tách cluster.

### 17.3. Tenant có workload lớn gây noisy neighbor

Một domain tạo nhiều workflow và reconcile requests, làm queue của các domain khác tăng latency.

**Phương án theo thứ tự:** per-tenant quota, queue partition, dedicated worker pool và capacity reservation. Nếu vẫn không đạt SLO hoặc cần failure isolation, xem xét control plane riêng.

### 17.4. Đơn vị mới sau sáp nhập

Đơn vị mới có identity provider, cloud accounts, compliance baseline và release cadence riêng. Họ cần tích hợp catalog và Golden Paths với tổ chức mẹ nhưng giữ quyền quản trị.

**Phương án:** có thể bắt đầu với dedicated management space hoặc control plane riêng, sau đó federation catalog và policy baseline. Không ép chia sẻ admin identity trước khi trust model được thống nhất.

### 17.5. Team muốn tự do nâng cấp công cụ

Một nhóm muốn thử runtime và controller mới nhưng không có yêu cầu bảo mật hay compliance khác biệt.

**Phương án:** preview channel, sandbox hoặc isolated test environment. Không cần tạo platform production instance mới chỉ để thử nghiệm.

## 18. Lộ trình chuyển từ shared sang dedicated

Tách platform là migration có rủi ro. Nên thực hiện theo các giai đoạn:

1. **Inventory:** liệt kê service, tenant, resource, identity, policy, secret reference và dependency.
2. **Define boundary:** xác định dữ liệu, quyền và failure domain cần tách.
3. **Target architecture:** chọn shared management space, dedicated control plane hoặc stack riêng.
4. **Prepare identity:** tạo trust relationship, audience, role và workload identity mới.
5. **Prepare data:** export/import catalog metadata, audit và config theo policy.
6. **Prepare integrations:** kết nối Git, CI/CD, cloud, secrets, observability và notification.
7. **Shadow mode:** đồng bộ read-only và so sánh kết quả giữa hệ thống cũ/mới.
8. **Pilot cohort:** chuyển một nhóm service có owner và rollback plan rõ.
9. **Cutover:** chuyển request routing, controller ownership và event subscriptions.
10. **Reconcile:** xác minh resource, catalog, permissions và telemetry.
11. **Decommission:** thu hồi credentials cũ, tắt controller cũ và xử lý dữ liệu theo retention.

### 18.1. Tránh split-brain

Trong thời gian migration, hai control plane không nên cùng reconcile một resource nếu không có coordination. Dùng ownership transfer, lease hoặc maintenance window để bảo đảm một controller có quyền ghi tại một thời điểm.

### 18.2. Rollback migration

Rollback cần xác định:

- Ai đang là authoritative owner.
- Event nào đã được xử lý ở mỗi bên.
- Resource nào đã được chuyển.
- Có thể chuyển quyền reconcile lại không.
- Credential và policy nào cần phục hồi hoặc revoke.

Không chỉ đổi DNS hoặc portal route rồi coi migration đã rollback.

## 19. Kiểm thử isolation trước khi tách hoặc sau khi thay đổi boundary

Test cần xác minh ranh giới thực thi:

- Cross-tenant read/write bị từ chối.
- Tenant không thể sửa selector để mở rộng scope.
- Token của control plane A không dùng được cho API B nếu audience không khớp.
- Workload identity không truy cập namespace/project khác.
- Secret reference không thể resolve chéo tenant.
- Audit và logs không làm lộ payload của domain khác.
- Quota và rate limit được enforce theo đúng scope.
- Một tenant overload không làm cạn worker pool của tenant khác.
- Policy update trong tenant không thay đổi baseline toàn tổ chức.
- Backup/restore riêng không làm mất dữ liệu tenant khác.

### 19.1. Failure injection

Mô phỏng:

- Control plane A outage.
- Shared identity provider outage.
- Shared message broker saturation.
- Tenant database partition.
- Policy service timeout.
- Certificate rotation lỗi.
- Regional network partition.

Quan sát domain khác có tiếp tục hoạt động theo SLO không. Nếu hai hệ thống riêng vẫn cùng thất bại vì shared dependency, ghi nhận đó là residual shared failure domain.

### 19.2. Privilege escalation tests

Thử thay tenant ID, service ID, environment, owner label và resource reference trong request. Backend phải lấy ownership từ nguồn tin cậy và kiểm tra authorization trên object, không tin payload của client.

## 20. Governance và vận hành đa platform

Khi có nhiều management spaces hoặc control planes, cần một governance model để tránh mỗi nơi trở thành một nền tảng hoàn toàn khác.

Các thành phần có thể chuẩn hóa ở cấp organization:

- Baseline security controls.
- Service metadata schema tối thiểu.
- Workload identity standards.
- Audit event format.
- Golden Path contract.
- API compatibility guidelines.
- SLO và incident taxonomy.
- Cost allocation dimensions.

Các phần có thể cho domain tự chủ:

- Catalog taxonomy mở rộng.
- Template và runtime profiles.
- Approval workflows.
- Release schedule.
- Capacity pools.
- Domain-specific policy.

### 20.1. Platform federation

Một portal hoặc catalog federation có thể cung cấp discovery chung trong khi mỗi control plane giữ quyền quản lý riêng. Federation cần định nghĩa:

- Service identity toàn cục.
- Ownership source.
- Metadata được phép chia sẻ.
- Deep link và routing.
- Authentication handoff.
- Catalog sync consistency.
- Cách xử lý service bị xóa hoặc chuyển domain.

### 20.2. Compatibility contract

Nhiều control plane cần API, template và event schema có version. Định nghĩa minimum supported version và quy trình deprecation để các domain không drift quá xa.

## 21. Những sai lầm thường gặp

- **Tách vì số lượng team lớn:** số team không chứng minh có trust boundary hoặc bottleneck.
- **Dùng namespace làm ranh giới duy nhất:** cluster admin và shared controllers vẫn có thể truy cập mọi tenant.
- **Tách cluster nhưng giữ chung credential quản trị:** không đạt độc lập về quyền.
- **Tách control plane nhưng quên shared dependencies:** outage của identity, KMS hoặc broker vẫn ảnh hưởng tất cả.
- **Dùng một portal chung mà không tenant-aware backend:** có thể rò rỉ metadata qua API.
- **Fork template cho từng domain:** drift và chi phí bảo trì tăng.
- **Tách instance mà không có owner vận hành:** patching, backup và incident response bị bỏ ngỏ.
- **Không đo noisy neighbor:** tách hệ thống mà không xử lý nguyên nhân capacity.
- **Không xác định authoritative catalog:** metadata phân kỳ giữa nhiều instance.
- **Migration không có ownership transfer:** hai controller cùng reconcile một resource.
- **Không kiểm thử cross-tenant access:** ranh giới chỉ tồn tại trên tài liệu.
- **Scoring để hard compliance gate bị bù trừ:** quyết định không đáp ứng yêu cầu bắt buộc.
- **Không review lại quyết định:** kiến trúc tiếp tục phức tạp dù nhu cầu ban đầu đã biến mất.

## 22. Checklist ra quyết định

Trước khi tách management space hoặc platform system, hãy xác nhận:

- [ ] Xác định rõ tài sản cần cô lập: data, identity, keys, policy, control plane hay data plane.
- [ ] Trust boundary và threat model đã được mô tả.
- [ ] Compliance/data residency requirements có bằng chứng.
- [ ] Shared admin và workload credentials được đánh giá.
- [ ] Blast radius của shared services được đo.
- [ ] SLO, RTO và RPO của từng domain được xác định.
- [ ] Consumer, catalog, policy và resource inventory đầy đủ.
- [ ] Tenant isolation được kiểm thử ở API, data store và runtime.
- [ ] Quota, fairness và dedicated worker pool đã được cân nhắc.
- [ ] Release cadence và version skew được đánh giá.
- [ ] TCO 12-36 tháng bao gồm staffing và DR.
- [ ] Có owner vận hành cho từng platform instance.
- [ ] Shared dependencies còn lại được liệt kê.
- [ ] Migration có shadow mode, pilot, cutover và rollback.
- [ ] Không có split-brain controller trong migration.
- [ ] Catalog federation và metadata sharing được định nghĩa.
- [ ] Decision record có hard gates, scoring, residual risk và review date.

## 23. Lộ trình áp dụng trong IDP

1. **Lập bản đồ tổ chức và trust domain:** xác định team, domain, legal entity, data classification và administrator boundary.
2. **Đo hiện trạng shared platform:** request rate, queue lag, policy exceptions, incidents, upgrade friction và tenant distribution.
3. **Xác định hard gates:** compliance, key custody, admin independence, residency và failure isolation.
4. **Đánh giá logical isolation:** tenant-aware API, data partition, delegated admin, quota và policy hierarchy.
5. **Thử biện pháp trung gian:** dedicated queue/worker pool, release channel, isolated data store hoặc management space.
6. **Tính TCO:** so sánh shared, dedicated management space và dedicated control plane trong 12-36 tháng.
7. **Ghi decision record:** nêu bằng chứng, phương án bị loại, residual shared dependencies và owner.
8. **Pilot boundary mới:** chuyển một cohort nhỏ và kiểm thử isolation/failure.
9. **Mở rộng theo wave:** theo dõi SLO, developer experience, drift và chi phí.
10. **Review định kỳ:** kiểm tra lại nhu cầu tách, shared services và khả năng hợp nhất khi điều kiện thay đổi.

Nên ưu tiên mức cô lập nhỏ nhất đáp ứng đầy đủ yêu cầu đã được chứng minh. Nếu shared control plane có thể đáp ứng bằng tenant isolation, policy và quota, giữ kiến trúc chung sẽ giảm vận hành trùng lặp. Khi có hard gate hoặc failure domain không thể chấp nhận, tách control plane hoặc platform stack và đầu tư ownership tương ứng.

## 24. Kết luận

Quyết định tách không gian quản lý hay tách hệ thống nền tảng phải dựa trên trust boundary, compliance, blast radius, autonomy, scale, lifecycle, availability và tổng chi phí sở hữu. Tách workspace hoặc tenant phù hợp khi các nhóm vẫn cùng trust domain và có thể chia sẻ control plane với enforcement chặt. Tách control plane phù hợp khi cần quyền quản trị, dữ liệu, lifecycle hoặc failure domain độc lập. Tách toàn bộ platform stack chỉ hợp lý khi lợi ích cô lập đủ lớn để bù chi phí vận hành và nguy cơ drift.

IDP nên bắt đầu bằng inventory và đo lường, kiểm chứng tenant isolation, thử các biện pháp trung gian rồi mới quyết định tách sâu hơn. Một decision record có hard gates, bằng chứng, residual dependencies, TCO và ngày review giúp tổ chức giữ được sự nhất quán mà vẫn đáp ứng nhu cầu tự chủ của từng domain.
