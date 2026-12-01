# Vai trò của Backstage ở lớp portal, catalog và trải nghiệm phát triển

## 1. Backstage nằm ở đâu trong Internal Developer Platform?

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, **Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn (*golden paths*). Một IDP thường kết hợp developer portal, service catalog, software templates, self-service API, workflow orchestration, provisioning, identity, secrets, policy, CI/CD và observability.

**Backstage** là một nền tảng developer portal mã nguồn mở, khởi nguồn tại Spotify, được xây dựng để cung cấp một giao diện mở rộng cho trải nghiệm developer. Backstage nổi bật với ba capability:

- **Portal:** một điểm truy cập để developer khám phá công cụ, tài liệu, service và workflow.
- **Software Catalog:** mô hình hóa service, component, API, resource, system, domain, group và ownership thành một đồ thị có thể khám phá.
- **Software Templates/Scaffolder:** tạo repository và bootstrap phần mềm theo các mẫu có tham số và actions.

Backstage có hệ sinh thái plugin và extension points để tích hợp capability khác. Nó có thể là một thành phần quan trọng của IDP, nhưng bản thân việc triển khai Backstage chưa tạo ra toàn bộ platform. Provisioning, CI/CD, IAM, secret management, policy enforcement, runtime operations và reliability vẫn cần các hệ thống và đội sở hữu phù hợp.

Để lựa chọn Backstage đúng vai trò, cần hiểu **nó cung cấp experience và catalog layer như thế nào, điều phối tới hệ thống nào, dữ liệu nào nó sở hữu, và những trách nhiệm nào vẫn nằm ngoài portal**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của Backstage trong kiến trúc IDP.
2. Phân biệt portal, catalog, scaffolder, plugin và control plane.
3. Mô tả Software Catalog, entity model, descriptor và ownership.
4. Giải thích Software Templates/Scaffolder và golden path.
5. Phân tích plugin ecosystem, integration patterns và security boundaries.
6. Xác định Backstage làm gì và cần tích hợp hệ thống nào để hoàn thành developer journey.
7. Đánh giá lợi ích, giới hạn, chi phí vận hành và điều kiện adoption.
8. Thiết kế PoC để kiểm chứng Backstage có phù hợp với tổ chức hay không.

## 2. Backstage là developer portal framework

Backstage cung cấp một framework để xây dựng portal cho developer. Portal gom các thông tin và công cụ liên quan tới software development vào một trải nghiệm có điều hướng và ngữ cảnh thống nhất.

### 2.1. Developer portal giải quyết vấn đề gì?

Trong tổ chức có nhiều team, developer thường phải tìm thông tin ở nhiều nơi:

- Repository và source code ở source control.
- Pipeline và deployment ở CI/CD.
- Runtime và resource ở cloud/Kubernetes console.
- API specification ở nhiều hệ thống.
- Documentation ở wiki hoặc docs site.
- Ownership và on-call ở catalog/CMDB/ITSM.
- Dashboard, alert và traces ở observability platform.
- Hướng dẫn tạo service ở các template repository khác nhau.

Portal có thể tập hợp các đường dẫn, metadata và hành động thường dùng vào một nơi. Khi được tích hợp tốt, developer có thể đi từ service tới repository, API, dependency, deployment, dashboard, docs và owner mà không cần biết mọi hệ thống được tổ chức ra sao.

### 2.2. Backstage cung cấp framework và extension model

Backstage có frontend app, backend services, plugin architecture và Software Catalog. Tổ chức có thể:

- Dùng các plugin có sẵn.
- Cấu hình navigation, theme, pages và catalog.
- Thêm plugin nội bộ.
- Viết backend integration tới API doanh nghiệp.
- Kết nối catalog với source systems.
- Tích hợp template workflow với source control và các hệ thống khác.

Backstage là nền tảng để xây portal; mức độ hoàn chỉnh của trải nghiệm phụ thuộc vào cấu hình, plugin, integration, metadata quality và operating model.

### 2.3. Backstage không phải một sản phẩm turnkey cho mọi capability

Không nên suy ra rằng cài Backstage đồng nghĩa đã có:

- Cloud resource provisioning hoàn chỉnh.
- Kubernetes control plane.
- CI/CD engine.
- Enterprise IAM hoặc secret manager.
- Policy enforcement tại provider boundary.
- Production runtime monitoring.
- Incident management và on-call platform.
- Golden paths được tổ chức sở hữu và hỗ trợ.

Backstage có thể hiển thị thông tin hoặc khởi chạy workflow liên quan tới các capability này. Hệ thống thực thi và kiểm soát thường nằm ở provider hoặc platform service chuyên biệt.

## 3. Vị trí của Backstage trong kiến trúc IDP

Một kiến trúc điển hình đặt Backstage ở lớp developer experience, catalog và scaffolding; các hệ thống nền tảng khác chịu trách nhiệm thực thi.

### 3.1. Kiến trúc khái niệm

~~~mermaid
flowchart TD
    DEV[Developer] --> BS[Backstage Portal]
    BS --> CAT[Software Catalog]
    BS --> SCAF[Scaffolder / Templates]
    BS --> PLUG[Plugins and Actions]
    SCAF --> SCM[Source Control]
    PLUG --> API[IDP Self-service API]
    API --> WF[Workflow Orchestrator]
    WF --> IAC[Provisioning / IaC]
    IAC --> CLOUD[Cloud / Kubernetes]
    WF --> IAM[Identity / IAM]
    WF --> SEC[Secrets / PKI]
    WF --> CI[CI/CD]
    CAT --> SCM
    CAT --> CI
    CAT --> OBS[Observability]
    CAT --> CMDB[CMDB / ITSM]
    API --> AUD[Audit / Policy]
~~~

Sơ đồ minh họa cách phân lớp, không phải deployment mặc định của Backstage. Tùy kiến trúc, Scaffolder actions có thể gọi service trực tiếp hoặc qua API/workflow layer. Những hành động có quyền cao cần được authorize và audit ở backend/provider.

### 3.2. Experience layer

Backstage cung cấp một nơi developer có thể:

- Tìm software component và owner.
- Khám phá API, system và dependency.
- Đọc docs và technical standards.
- Chọn template để tạo service.
- Mở các plugin hiển thị build, deploy, health hoặc cost.
- Thực hiện các action đã được cấp quyền.

### 3.3. Catalog layer

Software Catalog lưu và hiển thị entity metadata cùng relationships. Nó giúp trả lời:

- Service nào tồn tại?
- Ai sở hữu?
- Service thuộc system/domain nào?
- Có API hoặc dependency nào?
- Source repository ở đâu?
- Tài liệu và dashboard nào liên quan?
- Service đang ở lifecycle/maturity nào?

Catalog không tự bảo đảm mọi field là chính xác. Chất lượng phụ thuộc descriptor, processors, entity providers, source systems và governance.

### 3.4. Automation entry point

Scaffolder và plugin actions có thể là entry point cho automation. Ví dụ tạo repository, đăng ký catalog entity hoặc khởi chạy workflow provision. Hành động thực tế thường cần kết nối tới API chuyên biệt.

### 3.5. Execution/control plane

Provisioning, deployment, policy enforcement và runtime lifecycle cần một execution layer có state, authorization, retries, reconciliation và audit. Backstage có thể khởi tạo hoặc hiển thị operation; không nên biến portal frontend thành nơi giữ credential hay thực thi mọi tác vụ production.

## 4. Software Catalog: nền tảng của service discovery

Software Catalog là một trong những capability trung tâm của Backstage. Nó cung cấp mô hình entity để tổ chức mô tả phần mềm và quan hệ giữa các thành phần.

### 4.1. Catalog entities

Các kind phổ biến trong catalog model gồm:

- **Component:** đơn vị phần mềm như service, website, library hoặc job.
- **API:** interface được cung cấp hoặc tiêu thụ bởi software.
- **System:** nhóm các component/API phối hợp để cung cấp capability.
- **Domain:** phạm vi nghiệp vụ hoặc ownership cấp cao.
- **Resource:** hạ tầng/tài nguyên liên quan tới software.
- **Group:** nhóm người hoặc team.
- **User:** danh tính người dùng trong catalog.
- **Location:** vị trí chứa descriptor/catalog data.

Tùy version và plugin, có thể có custom kinds hoặc entity types bổ sung. Cần thống nhất catalog model nội bộ trước khi mở rộng.

### 4.2. Entity relationships

Ví dụ:

- Group owns Component.
- Component belongsTo System.
- System belongsTo Domain.
- Component providesApi API.
- Component consumesApi API.
- Component dependsOn Resource hoặc Component.
- User memberOf Group.

Relationships tạo thành một graph giúp developer đi từ service tới owner, dependency, API và hệ thống liên quan.

### 4.3. Entity identity

Entity thường có identity được hình thành từ kind, namespace và name. Name hiển thị không nên bị xem là một ID bất biến ở các hệ thống khác. Khi đồng bộ từ nhiều source, cần xác định namespace, source reference, collision handling và rename behavior.

### 4.4. Ownership

Ownership giúp developer tìm đúng team khi cần hỗ trợ hoặc review thay đổi. Một entity nên trỏ tới owner group hoặc user có thật và có quy trình transfer khi team đổi tên/tổ chức.

Ownership trong catalog là metadata và discovery aid. Nó không tự cấp quyền truy cập hoặc thay thế IAM authorization.

### 4.5. Lifecycle và metadata quality

Catalog có thể lưu lifecycle, tags, system, domain, description và annotations. Tổ chức cần định nghĩa:

- Trường nào bắt buộc.
- Ai được phép cập nhật.
- Nguồn nào là source of truth.
- Cách phát hiện metadata stale.
- Cách retire entity.
- Cách xử lý entity orphaned hoặc owner không còn tồn tại.

### 4.6. Catalog không phải CMDB thay thế mặc định

Backstage Catalog tập trung vào software entities và developer context. CMDB/asset inventory có thể quản lý tài sản, ownership, configuration và compliance theo mô hình khác. Có thể tích hợp hai bên, nhưng cần xác định hệ thống nào sở hữu từng loại dữ liệu.

## 5. Catalog descriptor và metadata-as-code

Backstage có thể đọc entity descriptor từ repository hoặc location được cấu hình. Metadata-as-code giúp ownership và service metadata đi cùng source code.

### 5.1. Ví dụ catalog descriptor

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  description: API xử lý đơn hàng
  annotations:
    github.com/project-slug: acme/orders-api
  tags:
    - backend
    - go
spec:
  type: service
  lifecycle: production
  owner: team-orders
  system: commerce
  dependsOn:
    - resource:default/orders-database
~~~

Ví dụ minh họa descriptor. Annotation, owner, lifecycle, system và dependency phải tuân theo conventions của tổ chức; giá trị tham chiếu cần tồn tại và được xác minh.

### 5.2. Metadata-as-code có lợi ích gì?

- Metadata được review cùng pull request.
- Ownership có thể được cập nhật qua quy trình code review.
- Thay đổi có lịch sử và audit trong source control.
- Template có thể tạo descriptor đúng chuẩn ngay từ đầu.
- Catalog có thể đồng bộ tự động từ repository.

### 5.3. Rủi ro của metadata-as-code

- Developer có thể không cập nhật descriptor khi service đổi owner hoặc dependency.
- Repository có thể bị archive/xóa nhưng entity vẫn còn.
- Một team có thể khai báo metadata sai hoặc thiếu.
- Nhiều source có thể ghi cùng một field.
- Entity reference có thể bị rename hoặc trùng.

### 5.4. Catalog processors và entity providers

Processors có thể validate, enrich hoặc transform entity data trong catalog processing flow. Entity providers có thể đưa entity từ hệ thống ngoài vào catalog. Khi lựa chọn và thiết kế:

- Xác định source và provenance.
- Tránh overwrite field thuộc owner khác.
- Định nghĩa refresh/reconciliation.
- Xử lý deletion và orphan cleanup.
- Giới hạn quyền và network access.
- Theo dõi processing errors và stale entities.

### 5.5. Catalog ingestion strategy

Có thể kết hợp:

- Descriptor trong repository.
- SCM discovery.
- Cloud/resource inventory.
- CI/CD deployment metadata.
- CMDB/ITSM.
- Observability service registry.

Không nên ingest mọi dữ liệu chỉ vì có connector. Chọn metadata giúp developer hoàn thành task và hỗ trợ ownership/lifecycle.

## 6. Software Templates và Scaffolder

Backstage Scaffolder giúp developer khởi tạo phần mềm từ template có tham số. Template có thể tạo repository, file cấu hình, tài liệu, catalog descriptor và khởi chạy actions tích hợp với hệ thống khác.

### 6.1. Template giải quyết vấn đề gì?

Nếu mỗi team tự tạo service theo cách riêng, cấu hình pipeline, logging, health checks, ownership và security sẽ không nhất quán. Template cung cấp một điểm bắt đầu đã được tổ chức kiểm tra, giúp developer có thể tập trung vào logic sản phẩm.

### 6.2. Một golden path thường gồm

- Chọn archetype phù hợp: API, worker, frontend, batch hoặc library.
- Thu thập thông tin tối thiểu: tên, owner, runtime, system và environment.
- Tạo repository và cấu trúc ban đầu.
- Thêm catalog descriptor và ownership.
- Tạo CI/CD pipeline hoặc reusable workflow.
- Cấu hình kiểm tra chất lượng, security và policy.
- Đăng ký docs, dashboard, alert và runbook.
- Khởi chạy provisioning workflow nếu cần.

Không phải mọi bước đều phải nằm trong một template. Template có thể gọi workflow service chuyên biệt cho những action cần approval, state tracking hoặc quyền cao.

### 6.3. Template definition

Một template thường khai báo metadata, parameters, steps và output. Các steps có thể gọi actions để tạo nội dung, xuất bản repository hoặc tương tác với API.

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: go-service
  title: Go service
  description: Tạo service Go theo chuẩn nội bộ
spec:
  owner: group:default/platform-team
  type: service
  parameters:
    - title: Service details
      required:
        - name
        - owner
      properties:
        name:
          title: Service name
          type: string
        owner:
          title: Owning team
          type: string
  steps:
    - id: fetch
      name: Generate service
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: TEMPLATE_PARAMETER_NAME
          owner: TEMPLATE_PARAMETER_OWNER
  output:
    links:
      - title: Repository
        url: GENERATED_REPOSITORY_URL
~~~

Đây là ví dụ rút gọn để minh họa cấu trúc. Các giá trị placeholder cần được thay bằng template expressions hợp lệ; action xuất bản repository và output cần được khai báo, cài đặt và cấp quyền phù hợp trong môi trường thật.

### 6.4. Scaffolder actions

Actions là đơn vị thực thi trong task. Có thể dùng actions được cung cấp bởi ecosystem hoặc viết custom actions cho hệ thống nội bộ. Đánh giá:

- Input schema và validation.
- Backend execution identity.
- Permission và allowed destinations.
- Timeout, retry và idempotency.
- Error handling và task status.
- Output redaction.
- Test harness và versioning.

### 6.5. Template không thay thế provisioning platform

Template có thể gọi action tạo request hoặc khởi chạy workflow. Resource lifecycle phức tạp như database, cluster, cloud account hoặc production access nên được xử lý bởi IaC/provider controller hoặc workflow service có state, authorization, audit và reconciliation.

### 6.6. Template lifecycle

Tổ chức cần quản lý:

- Owner và supported service types.
- Version và compatibility.
- Golden path documentation.
- Deprecation và migration.
- Generated code update strategy.
- Security patch propagation.
- Adoption và support metrics.

Template cũ có thể tiếp tục tạo ra service không còn đáp ứng standards. Cần hiển thị trạng thái supported/deprecated và hướng dẫn migration.

## 7. Plugin ecosystem và khả năng mở rộng

Backstage được thiết kế theo mô hình plugin. Plugin mở rộng frontend, backend, catalog processing hoặc workflow actions. Đây là điểm mạnh khi tổ chức muốn tích hợp nhiều công cụ nhưng cần quản trị chất lượng và ranh giới bảo mật.

### 7.1. Các nhóm plugin

- Catalog: entity providers, processors, catalog pages và relation views.
- Scaffolder: template actions và custom workflows.
- Documentation: TechDocs và docs integration.
- Search: indexing và search providers.
- CI/CD: build, test và deployment status.
- Kubernetes/cloud: hiển thị workload hoặc resource context.
- Source control: repository, pull request và ownership links.
- Observability: dashboard, logs, traces và alerts.
- Security: vulnerability, policy hoặc compliance context.
- Internal plugins: hệ thống doanh nghiệp không có connector công khai.

Tên plugin và mức độ hỗ trợ thay đổi theo ecosystem. Cần kiểm tra plugin cụ thể, compatibility, maintenance và support trước khi phụ thuộc vào nó.

### 7.2. Frontend và backend plugin

Frontend plugin cung cấp pages, cards, tabs, entity views và interaction. Backend plugin cung cấp API, processors, providers hoặc actions. Một plugin có thể gồm cả hai, nhưng cần phân biệt nơi chạy và quyền mà nó sử dụng.

### 7.3. Plugin không tự động an toàn

Backend plugin có thể truy cập network, database hoặc credential được cấu hình cho backend. Frontend plugin có thể hiển thị dữ liệu nhạy cảm hoặc gọi API theo user context. Cần review:

- Publisher, source và release provenance.
- Permission và token scopes.
- Network egress.
- Dependency vulnerabilities.
- Data access và logging.
- Compatibility với Backstage version.
- Owner, update cadence và incident contact.

### 7.4. Plugin registry và allowlist

Production portal nên có danh sách plugin được chấp thuận, version được pin, owner và compatibility matrix. Không nên cho mọi developer cài tùy ý plugin backend có quyền rộng.

### 7.5. Custom plugin khi nào hợp lý?

Viết plugin nội bộ khi:

- Use case quan trọng và được nhiều team dùng.
- Hệ thống nội bộ có API ổn định.
- Không có plugin được duy trì phù hợp.
- Có owner và ngân sách support.
- Extension point được hỗ trợ.

Nếu chỉ cần hiển thị link hoặc metadata đơn giản, có thể dùng annotation, card hoặc cấu hình sẵn thay vì viết plugin lớn.

## 8. Documentation và TechDocs

Documentation là một phần của developer experience. Backstage có thể tích hợp docs vào portal để developer xem hướng dẫn trong ngữ cảnh của service hoặc component.

### 8.1. TechDocs trong trải nghiệm portal

TechDocs là capability documentation-as-code trong hệ sinh thái Backstage. Tổ chức có thể lưu tài liệu cùng source repository và hiển thị qua portal. Cần cấu hình build/publish flow, storage và permissions theo kiến trúc đã chọn.

### 8.2. Nội dung hữu ích

- Service overview và architecture.
- Local development và testing.
- Deployment/release procedure.
- API usage và examples.
- Dependency và integration.
- Operational runbook.
- SLO, dashboard và alert.
- Security/data handling notes.
- Ownership và escalation.

### 8.3. Docs cần lifecycle

- Có owner và review date.
- Build/link validation.
- Version theo service release hoặc branch strategy.
- Access control theo classification.
- Xử lý tài liệu stale khi service retired.
- Không đưa secrets, private endpoints hoặc thông tin nhạy cảm vào docs public nội bộ rộng.

### 8.4. Documentation không thay thế support

Portal có thể giúp developer tự tìm câu trả lời, nhưng cần owner cho docs, known issues, support channel và incident escalation. Search result không bảo đảm tài liệu còn đúng.

## 9. Search và service discovery

Search giúp developer tìm service, API, template, docs và owner. Giá trị của search phụ thuộc metadata quality, indexing, relevance và access control.

### 9.1. Search use cases

- Tìm service theo tên, domain, owner hoặc runtime.
- Tìm API theo capability.
- Tìm template được hỗ trợ.
- Tìm docs và runbook.
- Tìm dependency hoặc component liên quan.
- Tìm plugin/tooling và hướng dẫn.

### 9.2. Search quality

Đánh giá:

- Nguồn dữ liệu được index.
- Freshness và indexing latency.
- Ranking/relevance.
- Filters/facets.
- Synonyms và naming conventions.
- Permission-aware search.
- Handling stale/deleted entities.
- Search analytics và zero-result queries.

### 9.3. Permission-aware discovery

Search và catalog cần tôn trọng quyền truy cập. Một user không nên nhìn thấy thông tin restricted chỉ vì dữ liệu được index tập trung. Cần kiểm tra cả query result, entity page, linked docs và API endpoints.

### 9.4. Đo service discovery

- Search-to-open rate.
- Zero-result rate.
- Time to find owner.
- Time to find runbook/API.
- Stale entity rate.
- Search queries dẫn tới support request.

Không tối ưu click-through đơn thuần; mục tiêu là developer tìm được thông tin đúng để hoàn thành task.

## 10. Portal integrations: hiển thị trạng thái và action trong ngữ cảnh

Backstage có thể tích hợp nhiều hệ thống để developer xem thông tin và khởi chạy action ngay từ service page.

### 10.1. Source control

Có thể hiển thị repository links, pull requests, branches, ownership files và code metadata. Cần kiểm:

- SCM provider support và API permissions.
- Repository discovery.
- Webhook/refresh behavior.
- Multi-organization/project support.
- User identity mapping.
- Token scope và rotation.

### 10.2. CI/CD

Plugin có thể hiển thị build status, pipeline run, deployment hoặc release metadata. Cần xác định:

- CI/CD là system of record cho build/deploy status.
- Backstage chỉ đọc hay có quyền trigger/rerun.
- User authorization có được truyền đúng không.
- Status freshness và polling/event behavior.
- Logs có được redact không.

### 10.3. Kubernetes và cloud

Portal có thể hiển thị workload/resource context. Không nên cấp cluster-admin cho backend chỉ để hiển thị trạng thái. Dùng read-only, namespace-scoped identity hoặc service trung gian theo threat model.

### 10.4. Observability

Liên kết service entity tới dashboard, alert, logs, traces và SLO. Metadata như service name, environment, owner và cluster cần mapping nhất quán với telemetry labels.

### 10.5. Security và quality signals

Có thể hiển thị vulnerability findings, policy status, dependency health, test coverage hoặc compliance score. Cần hiển thị nguồn, timestamp, severity semantics và owner; không biến một score tổng thành bằng chứng tuân thủ tuyệt đối.

### 10.6. Plugin action và execution boundary

Một nút trong portal có thể khởi chạy action, nhưng backend cần kiểm quyền và gọi hệ thống thực thi. Không đặt cloud admin credential trong browser hoặc frontend configuration. Với production actions, cần approval, audit, operation state và failure handling.

## 11. Authentication, authorization và permission framework

Portal là nơi người dùng tương tác, nhưng quyền cần được kiểm tra ở backend và hệ thống thực thi. Backstage hỗ trợ authentication và có permission framework để tổ chức tích hợp authorization; cách cấu hình cụ thể phụ thuộc phiên bản, backend modules và policy implementation.

### 11.1. Authentication

Backstage cần tích hợp identity provider phù hợp với tổ chức. Đánh giá:

- OIDC/OAuth hoặc SAML qua identity provider.
- User identity và group resolution.
- Session/token lifetime và refresh.
- Logout/revocation behavior.
- Service-to-service authentication.
- Development/test identity tách khỏi production.

Authentication xác định ai đang gọi; nó không tự quyết định người đó được phép tạo database, xem service restricted hay trigger production deployment.

### 11.2. Authorization

Permission cần được xác định theo:

- Actor/user/group.
- Resource/entity.
- Action.
- Team/service ownership.
- Environment và criticality.
- Approval state.
- Tenant/account/project.

Một số portal action có thể chỉ cần permission đọc; provisioning, production deployment và secret rotation cần quyền mạnh hơn.

### 11.3. Backstage permission framework

Permission framework giúp plugin và backend kiểm tra quyền thông qua policy integration. Tổ chức cần:

- Xác định permission names và resource types.
- Cấu hình policy decision implementation.
- Gắn quyền vào plugin/action thực tế.
- Kiểm tra cả API lẫn UI.
- Test allow/deny và ownership boundaries.
- Audit privileged decisions.

Không giả định cài permission framework đồng nghĩa mọi plugin đã tự động enforce permission. Plugin phải tích hợp kiểm tra permission đúng cách; các provider API vẫn cần enforce quyền của chính chúng.

### 11.4. Group ownership và identity mapping

Catalog group và user entities có thể giúp hiển thị ownership. Cần đồng bộ group từ identity/source system có thẩm quyền, xử lý rename, nested groups và deprovisioning. Catalog owner metadata không nên được dùng như bằng chứng authorization duy nhất nếu chưa có kiểm tra quyền đáng tin.

### 11.5. Test authorization

- User team A không đọc được entity restricted của team B.
- Developer không thể gọi admin action chỉ bằng cách sửa request frontend.
- Scaffolder action không vượt qua permission của requester.
- Backend plugin chỉ dùng credential đã cấp.
- Service account không có quyền ngoài scope.
- Quyền bị thu hồi có hiệu lực theo policy.

## 12. Security boundaries khi triển khai Backstage

Backstage thường có frontend, backend, plugin và các connector tới hệ thống nội bộ. Mỗi boundary cần được xem xét theo threat model.

### 12.1. Frontend và backend

Frontend không phải nơi giữ secret hoặc thực thi quyền cao. Token và credential cần được bảo vệ theo kiến trúc authentication; backend cần validate input, authorize action và gọi provider. Không tin dữ liệu owner/team do client gửi mà không xác minh.

### 12.2. Backend plugin

Backend plugin có thể có quyền network hoặc truy cập credential theo cấu hình runtime. Cần:

- Chỉ cài plugin được review.
- Giới hạn egress.
- Tách service identity theo integration khi phù hợp.
- Không cấp cluster/cloud admin mặc định.
- Quản lý secrets ngoài source/config public.
- Scan dependencies và cập nhật security fixes.
- Có owner và incident contact.

### 12.3. Scaffolder actions

Actions có thể thực hiện side effects như tạo repository, gọi API hoặc provision request. Cần:

- Validate parameters.
- Allowlist destination và action.
- Giới hạn quyền theo requester/use case.
- Tránh shell execution tùy ý từ input.
- Redact task logs và outputs.
- Timeout, quota và cancellation.
- Audit operation reference.

### 12.4. Secrets và credentials

Không lưu secret values trong catalog descriptor, template parameters công khai, frontend configuration, logs, docs hoặc entity annotations. Dùng secret manager, workload identity và secure backend handoff. Backstage nên lưu references/metadata tối thiểu cần thiết.

### 12.5. Network và data protection

- Private connectivity tới backend systems.
- Egress allowlist cho plugins.
- TLS verification.
- Database access giới hạn.
- Backup encryption và retention.
- Log redaction.
- Data classification cho docs/catalog.
- Security review trước khi mở portal cho nhiều team.

### 12.6. Threat scenarios

| Threat | Hậu quả có thể xảy ra | Control cần kiểm |
| --- | --- | --- |
| Plugin backend bị compromise | Truy cập API/resource ngoài scope | Least privilege, isolation, egress control |
| Template input injection | Tạo repository/action ngoài dự kiến | Validation, allowlist, safe execution |
| Catalog metadata giả | Ownership hoặc dependency sai | Source validation, review, provenance |
| Token lộ trong task logs | Unauthorized access | Redaction, scoped identity, rotation |
| Permission chỉ kiểm ở UI | API bị gọi trực tiếp | Backend authorization |
| Stale owner mapping | Request tới sai team hoặc quyền sai | Identity sync và ownership review |

## 13. Data ownership, catalog freshness và governance

Backstage Catalog có thể tổng hợp metadata từ nhiều nguồn. Nếu không có data governance, portal sẽ tạo cảm giác tập trung nhưng thực tế chứa thông tin stale hoặc mâu thuẫn.

### 13.1. Xác định source of truth

Ví dụ:

| Dữ liệu | Source of truth có thể là | Backstage role |
| --- | --- | --- |
| Repository URL | SCM | Discover/link |
| Build/deploy status | CI/CD | Display/projection |
| Cloud resource state | Cloud/provider controller | Display/reference |
| Secret value | Secret manager | Không lưu value |
| User/group membership | Enterprise IdP/directory | Consume identity metadata |
| Service owner | Catalog hoặc ownership registry được chỉ định | Discover/display |
| Runtime telemetry | Observability platform | Link/display |

Mỗi field cần một owner ghi chính thức hoặc quy tắc merge rõ. Không để plugin khác nhau ghi đè lẫn nhau.

### 13.2. Freshness và reconciliation

Định nghĩa:

- Refresh interval và event lag.
- Stale threshold.
- Reconciliation frequency.
- Provider/API failure behavior.
- Duplicate entity handling.
- Deleted/archived source behavior.
- Retry và backfill.

Entity có thể hiển thị last-updated/source timestamp để developer hiểu mức độ tin cậy.

### 13.3. Catalog quality controls

- Required metadata validation.
- Owner group existence.
- Entity reference validation.
- Duplicate/collision detection.
- Description/tags conventions.
- Lifecycle status.
- Orphan detection.
- Data quality dashboard.

### 13.4. Catalog ownership

Phân biệt:

- Entity owner: team chịu trách nhiệm phần mềm.
- Catalog owner: nhóm quản trị schema/ingestion.
- Source owner: team vận hành hệ thống nguồn.
- Platform owner: nhóm vận hành Backstage.

Các vai trò có thể khác nhau và cần escalation path.

### 13.5. Governance không nên chỉ là biểu mẫu bắt buộc

Metadata bắt buộc cần có giá trị cho developer và operator. Nếu form yêu cầu nhiều field nhưng không dùng để tìm owner, provision, support hoặc policy, developer sẽ điền tùy tiện. Chỉ yêu cầu dữ liệu có owner, source và mục đích rõ.

## 14. Backstage và các capability khác của IDP

Backstage là một thành phần trong hệ sinh thái IDP. Cần phân định rõ trách nhiệm với hệ thống chuyên biệt.

| Capability | Vai trò của Backstage | Hệ thống thực thi/source thường gặp |
| --- | --- | --- |
| Portal | Cung cấp UX và navigation | Backstage app |
| Service catalog | Entity discovery và relationships | Catalog providers/processors và nguồn metadata |
| Scaffolding | Thu thập input, tạo project và gọi actions | SCM, template engine, internal APIs |
| CI/CD | Hiển thị hoặc khởi chạy action tích hợp | CI/CD platform |
| Provisioning | Khởi chạy request hoặc workflow | IaC/provider controllers/cloud APIs |
| IAM | Tích hợp identity và permission checks | Enterprise IdP/IAM |
| Secrets/PKI | Khởi chạy action hoặc hiển thị references/status phù hợp | Secret manager/PKI |
| Policy | Hiển thị/khởi chạy policy-aware workflow | Policy engine và provider enforcement |
| Observability | Liên kết dashboard/telemetry | Monitoring/logging/tracing platform |
| Incident/on-call | Hiển thị owner/runbook/link | Incident management/on-call system |

### 14.1. Backstage không phải control plane duy nhất

Control plane có thể gồm workflow engine, API services, IaC controllers, policy engine và provider integrations. Backstage cung cấp entry point và context. Nếu dùng Backstage như nơi thực thi mọi tác vụ, cần chứng minh state durability, permission, retry, reconciliation và operational guarantees.

### 14.2. Backstage không thay thế system of record

Catalog có thể index metadata từ SCM, cloud, CI/CD và CMDB. Nó không nên ghi đè state của các hệ thống đó nếu không được giao ownership chính thức.

### 14.3. Backstage không bảo đảm golden path tốt

Golden path là sản phẩm nội bộ gồm template, workflow, standards, docs, support và lifecycle. Backstage cung cấp UI/catalog/scaffolder để phân phối và khởi chạy; platform team vẫn phải thiết kế, duy trì và đo chất lượng golden path.

## 15. Deployment architecture và vận hành Backstage

Backstage là một ứng dụng cần được triển khai và vận hành như một dịch vụ production. Cài local để demo không chứng minh readiness.

### 15.1. Các thành phần cần quản lý

- Frontend application.
- Backend application/services.
- Plugin packages.
- Database/storage theo deployment architecture.
- Catalog ingestion/processing.
- Scaffolder task execution.
- Search indexing.
- TechDocs build/publish.
- Identity provider integration.
- External API credentials.
- Logs, metrics, traces và audit.

Không phải mọi deployment đều cần cùng số service/database; thiết kế theo scale, availability và plugin requirements.

### 15.2. Production readiness

- TLS và ingress.
- Authentication/authorization.
- Database backup/restore.
- Secret management.
- Plugin dependency scanning.
- Build/release pipeline.
- Health/readiness checks.
- Resource limits và scaling.
- Rate limiting.
- Audit/log redaction.
- Disaster recovery.
- Upgrade/rollback.

### 15.3. Catalog processing và background tasks

Catalog ingestion, refresh, search indexing và Scaffolder tasks có thể tiêu thụ tài nguyên. Cần theo dõi queue/processing latency, errors, concurrency và retry. Một plugin lỗi hoặc provider rate limit không nên làm portal mất khả năng phục vụ toàn bộ user.

### 15.4. Upgrade management

Backstage core và plugin ecosystem có version compatibility. Trước khi nâng cấp:

- Kiểm release notes và breaking changes.
- Kiểm compatibility matrix của plugin.
- Chạy tests trên staging.
- Kiểm database/schema migrations.
- Kiểm catalog processors và Scaffolder actions.
- Có rollback plan và backup.
- Theo dõi errors sau release.

### 15.5. Operational ownership

Phân công:

- Backstage product/platform owner.
- Plugin maintainers.
- Catalog data stewards.
- Template/golden path owners.
- Security owner.
- SRE/on-call.
- Integration/provider owners.

Nếu không có owner, plugin và template có thể ngừng hoạt động mà không ai biết cách sửa.

## 16. Khi nào Backstage phù hợp?

Backstage có giá trị khi tổ chức cần một developer portal có thể tùy chỉnh, catalog software và một nơi phân phối golden paths. Mức độ phù hợp phụ thuộc vào nhu cầu UX, catalog model, plugin ecosystem và năng lực vận hành.

### 16.1. Dấu hiệu phù hợp

- Developer phải tìm thông tin qua nhiều hệ thống và team.
- Tổ chức cần service catalog có ownership và dependency graph.
- Có nhiều service archetypes cần template chuẩn.
- Toolchain hiện có có API hoặc integration path.
- Platform team có thể sở hữu portal, plugins và catalog quality.
- Cần mở rộng portal theo domain hoặc team.
- Muốn có một experience layer mà không thay toàn bộ CI/CD/IAM/cloud.

### 16.2. Dấu hiệu cần thận trọng

- Không có owner cho catalog metadata.
- Toolchain không có API và các integration đều phải scrape UI.
- Tổ chức kỳ vọng cài portal là có ngay provisioning platform.
- Không có đội vận hành plugin, upgrades và on-call.
- Chưa xác định developer journeys hoặc golden paths.
- Security model yêu cầu kiểm soát mà plugins hiện có chưa đáp ứng.
- Portal trở thành nơi nhập dữ liệu thủ công mà không có source of truth.

### 16.3. Backstage không phải lúc nào cũng là lựa chọn đầu tiên

Nếu nhu cầu chỉ là một danh sách links/docs đơn giản, một portal nhẹ hoặc documentation site có thể đủ. Nếu tổ chức cần một control plane cung cấp provisioning, policy và lifecycle orchestration như capability chính, cần đánh giá thêm các platform/workflow products chuyên biệt. Backstage có thể là frontend cho các capability đó, nhưng không nên được xem là sự thay thế tự động.

### 16.4. Fit phụ thuộc vào team ownership

Backstage là framework mở rộng được. Điều đó tạo tự do nhưng cũng chuyển trách nhiệm lựa chọn plugin, thiết kế UX, quản trị metadata, tích hợp và upgrade sang tổ chức. Nếu không có product owner và engineering ownership, portal có thể trở thành một dự án custom không có roadmap.

## 17. Hạn chế và trade-offs

### 17.1. Catalog cần dữ liệu tốt

Catalog không tự khám phá được mọi sự thật. Metadata sai, stale hoặc thiếu owner làm giảm niềm tin. Phải đầu tư ingestion, validation, ownership và data stewardship.

### 17.2. Plugin ecosystem không đồng đều

Plugin khác nhau về maintenance, API compatibility, docs, security review và feature completeness. Một plugin có thể chỉ đọc status mà không hỗ trợ trigger action; một plugin khác có thể phụ thuộc API của vendor. Cần đánh giá từng plugin thay vì suy ra chất lượng từ số lượng plugin.

### 17.3. Customization có thể tăng nhanh

Nhiều custom pages, actions, backend plugins và catalog processors có thể tạo một ứng dụng khó nâng cấp. Nên ưu tiên extension points được hỗ trợ, giữ plugin nhỏ, có owner và test.

### 17.4. UX không tự thống nhất

Một portal có nhiều plugin chưa chắc có trải nghiệm nhất quán. Cần thống nhất navigation, terminology, service context, permissions, status model và error handling.

### 17.5. Portal dependency

Nếu mọi hành động developer đều phải đi qua Backstage, portal outage có thể ảnh hưởng workflow. Nên giữ API/CLI hoặc đường vận hành được hỗ trợ cho automation và incident recovery. Runtime production không nên phụ thuộc vào portal cho mỗi request.

### 17.6. Chi phí ẩn

Chi phí không chỉ là hạ tầng chạy Backstage:

- Product management và user research.
- Catalog ingestion/data cleanup.
- Plugin development/maintenance.
- Template and golden path lifecycle.
- Identity/security review.
- Upgrade and compatibility testing.
- Documentation and support.
- On-call and incident response.

### 17.7. Không tối ưu số plugin

Plugin nhiều không phải outcome. Chỉ thêm plugin khi cải thiện journey hoặc giúp developer tìm/hoàn thành task; plugin không owner sẽ trở thành technical debt.

## 18. Operating model cho Backstage

Backstage nên được quản lý như một sản phẩm nội bộ. Platform team cung cấp nền tảng và guardrails; các domain teams có thể sở hữu nội dung, template hoặc plugin theo quy tắc chung.

### 18.1. Vai trò

| Vai trò | Trách nhiệm |
| --- | --- |
| Platform product owner | Journey, roadmap, prioritization và adoption |
| Backstage platform team | Core deployment, upgrades, auth, backend và reliability |
| Catalog steward | Entity schema, ingestion, data quality và ownership |
| Golden path owner | Template, actions, docs, support và migration |
| Plugin owner | Code, dependency, compatibility, security và lifecycle |
| Security/IAM | Permission model, threat review, credential scopes |
| SRE/on-call | SLO, monitoring, incident và DR |
| Domain teams | Metadata/service ownership và feedback |

### 18.2. Federated ownership

Platform team có thể sở hữu core và shared plugins, trong khi domain teams sở hữu catalog metadata, template hoặc plugin theo domain. Cần có:

- Naming/schema conventions.
- Plugin approval and compatibility rules.
- Shared UI patterns.
- Security baseline.
- Owner and support metadata.
- Deprecation process.

### 18.3. Support model

- L1: docs, quickstarts và self-service help.
- L2: Backstage/catalog/template support.
- L3: plugin/provider owners.
- Security escalation cho permission/credential incidents.
- Vendor/community escalation khi dùng managed support.

Một lỗi catalog ingestion cần route tới source/plugin owner; lỗi login tới IAM; lỗi deployment tới CI/CD/platform owner. Không route mọi lỗi vào một queue chung.

### 18.4. Product roadmap

Roadmap nên ưu tiên:

1. Service discovery và ownership.
2. Một hoặc hai golden paths có impact cao.
3. Integration với source control và CI/CD.
4. Docs, runbook và observability links.
5. Self-service actions an toàn.
6. Lifecycle, scorecards và analytics khi dữ liệu đã đáng tin.

## 19. Đo developer experience và hiệu quả Backstage

Đo số user login hoặc số plugin được cài không cho biết developer có hoàn thành công việc tốt hơn không. Metrics nên gắn với journey.

### 19.1. Discovery metrics

- Time to find service owner.
- Time to find API/docs/runbook.
- Search zero-result rate.
- Entity freshness and completeness.
- Orphaned service count.
- Dependency coverage.

### 19.2. Scaffolder metrics

- Template selection to task completion time.
- Scaffolder task success/failure rate.
- Retry and failure reasons.
- Time to first successful deploy.
- Generated service policy compliance.
- Template version adoption.

### 19.3. Portal usage metrics

- Weekly active developers by cohort.
- Task completion, not only page views.
- Search-to-success rate.
- Plugin usage tied to workflow.
- Support tickets after portal interaction.
- User effort/satisfaction per journey.

### 19.4. Platform operations metrics

- Portal/API availability and latency.
- Catalog processing lag and error rate.
- Scaffolder queue age and task failures.
- Plugin error/latency.
- Upgrade lead time and rollback rate.
- Security findings and time to remediate.
- On-call incidents attributable to portal/integrations.

### 19.5. Guardrail metrics

Theo dõi đồng thời:

- Authorization denials và privilege exceptions.
- Secret leakage findings.
- Stale/invalid ownership.
- Golden path policy violations.
- Resource orphaning/decommission gaps.
- Cost per successfully onboarded service.

Không đưa secret values, tokens hoặc dữ liệu cá nhân nhạy cảm vào metric labels. Dùng service/operation references và aggregation phù hợp.

### 19.6. Metric definitions

Với mỗi metric, ghi:

- Start/end events.
- Population và exclusions.
- Data source.
- Owner.
- Baseline/target.
- Review cadence.
- Known bias.

Ví dụ time-to-first-deploy cần định nghĩa từ lúc nào: bắt đầu request, tạo service hay bắt đầu Scaffolder task. Phải phân biệt deploy thử đầu tiên với deploy thành công.

## 20. Xây PoC Backstage theo developer journey

PoC nên chứng minh Backstage giúp developer hoàn thành một journey end-to-end, không chỉ chứng minh trang catalog hiển thị đẹp.

### 20.1. Chọn journey đại diện

Ví dụ: developer tạo một service API mới và triển khai staging.

1. Đăng nhập bằng organization identity.
2. Tìm template service phù hợp.
3. Điền tên, owner, runtime và system.
4. Scaffolder tạo repository từ template.
5. Repository chứa catalog descriptor và docs.
6. CI/CD pipeline được tạo hoặc liên kết.
7. Provisioning workflow được khởi chạy qua API được duyệt.
8. Catalog entity hiển thị owner, repository và dependency.
9. Developer mở build/deployment status, dashboard và runbook.

### 20.2. Phạm vi PoC

- Backstage frontend/backend.
- Software Catalog và metadata ingestion.
- Scaffolder template và action.
- Source control integration.
- CI/CD status integration.
- Một provisioning API hoặc workflow.
- Identity/permission.
- Logs/metrics và support owner.

Không cần tích hợp mọi provider ngay trong PoC. Chọn một service archetype và một environment có thể đại diện.

### 20.3. Test cases

| Test | Điều cần chứng minh | Evidence |
| --- | --- | --- |
| Happy path | Tạo repo và catalog entity thành công | Task output, entity page |
| Invalid input | Template validation hoạt động | Validation result |
| Unauthorized action | Permission được enforce ở backend | Deny response và audit |
| SCM API failure | Task có trạng thái lỗi rõ | Task log đã redact |
| Provision timeout | Workflow/provider reconcile | Operation history |
| Catalog drift | Metadata refresh và provenance | Before/after entity |
| Stale owner | Ownership validation | Warning/quality report |
| Plugin failure | Failure isolation | Health/metrics |
| Secret marker | Không lộ secret trong output | Scan logs/task history |
| Upgrade | Plugin/template compatibility | Test report |

### 20.4. Kiểm tra với developer thật

Cho developer đại diện tự thực hiện task. Quan sát:

- Có tìm đúng template không?
- Có hiểu field và owner không?
- Có biết workflow đang ở đâu không?
- Có tìm được lỗi và next action không?
- Có tìm được docs, dashboard và support contact không?
- Có phải rời portal để hoàn thành bước nào?
- So với baseline, effort và elapsed time thay đổi ra sao?

### 20.5. Exit criteria

- Developer hoàn tất journey theo acceptance criteria.
- Catalog metadata có owner/source và freshness.
- Template tạo ra service tuân standards.
- Permissions và secret handling qua negative tests.
- Integration failures có status và recovery path.
- Portal/plugin có metrics, logs, runbook và owner.
- TCO và staffing có estimate.
- Security/architecture review không còn blocker chưa được chấp thuận.

## 21. So sánh Backstage với các lựa chọn khác

Backstage nên được đánh giá theo nhu cầu portal/catalog/scaffolding và khả năng tổ chức duy trì framework. Không nên chọn chỉ vì mã nguồn mở hoặc vì có nhiều plugin.

### 21.1. Các nhóm lựa chọn

- Backstage tự host và tự mở rộng.
- Backstage được hỗ trợ/managed bởi một nhà cung cấp.
- Developer portal thương mại có catalog và workflow tích hợp.
- Portal nội bộ hiện có được mở rộng.
- Documentation/catalog đơn giản kết hợp với self-service APIs riêng.
- Một platform product bao gồm portal và control plane.

### 21.2. Tiêu chí so sánh

| Tiêu chí | Backstage self-managed | Managed/commercial portal | Portal hiện có |
| --- | --- | --- | --- |
| UX customization | Linh hoạt qua plugin/code | Theo extension model | Phụ thuộc nền tảng |
| Catalog model | Có thể mở rộng | Theo sản phẩm | Có thể cần xây |
| Plugin ecosystem | Hệ sinh thái mở, chất lượng khác nhau | Theo vendor | Theo khả năng nội bộ |
| Operations | Tổ chức chịu trách nhiệm | Có thể chia sẻ với vendor | Team hiện tại |
| Upgrade burden | Nội bộ | Theo contract và configuration | Nội bộ/vendor |
| Lock-in | Code/data model nội bộ và plugins | Vendor/API/schema | Nền tảng hiện tại |
| Time to value | Cần setup/integration | Có thể nhanh | Có thể nhanh nếu đã phù hợp |
| TCO | Staffing và maintenance | License và integration | Chi phí mở rộng |

### 21.3. Câu hỏi quyết định

- Catalog và entity model có phù hợp không?
- Template/scaffolder đáp ứng journey đến đâu?
- Plugin cần thiết có owner và support không?
- Có thể tích hợp IAM, SCM, CI/CD và observability không?
- Permission enforcement có đáp ứng threat model?
- Ai sẽ vận hành và nâng cấp?
- Có thể export metadata và thay thế component không?
- TCO 3 năm có hợp lý không?

## 22. Rollout và adoption

Triển khai portal nên bắt đầu từ một số journey có giá trị và dữ liệu đáng tin, sau đó mở rộng theo feedback.

### 22.1. Foundation

- Chốt service model và naming conventions.
- Thiết lập authentication và permission.
- Triển khai catalog với source/owner rõ.
- Xây docs, navigation và search.
- Xác định plugin allowlist và update process.

### 22.2. Pilot

- Chọn một cohort developer.
- Chọn một service archetype.
- Tích hợp SCM và CI/CD.
- Thêm một provisioning workflow có scope nhỏ.
- Đo task success và feedback.
- Sửa metadata, template và UX theo kết quả.

### 22.3. Scale

- Mở rộng templates theo archetype.
- Thêm plugin theo nhu cầu.
- Onboard catalog data từ các nguồn khác.
- Thêm operational signals và scorecards.
- Chuẩn hóa support và ownership.

### 22.4. Retire legacy paths

Chỉ retire manual process khi:

- Golden path được hỗ trợ và có owner.
- Service types liên quan đã migrate.
- Security/reliability acceptance đạt.
- Có exception path cho trường hợp đặc biệt.
- Có communication và support.

### 22.5. Feedback loop

Kết hợp user interviews, task observation, search analytics, Scaffolder failure reasons, catalog quality và support tickets. Ưu tiên backlog theo tần suất, impact và effort; không chỉ theo số plugin hoặc yêu cầu của một team.

## 23. Tình huống A: xây portal cho tổ chức nhiều microservices

### 23.1. Bối cảnh

Một tổ chức có 30 team và vài trăm service. Repository nằm trong source control, deployment qua CI/CD, workload chạy trên Kubernetes. Developer không biết service nào thuộc team nào, API nằm ở đâu hoặc dashboard nào cần xem khi incident.

### 23.2. Vai trò của Backstage

- Catalog ingest entity metadata từ repository và service registry.
- Ownership liên kết service với group.
- Relationship nối component, API, system và resource.
- Search giúp tìm service, owner, docs và API.
- Plugin hiển thị build/deploy status và dashboard.
- TechDocs đưa runbook và onboarding docs vào service context.

### 23.3. Những việc platform team vẫn phải làm

- Chuẩn hóa catalog descriptor và ownership conventions.
- Xác định source of truth.
- Duy trì processors/providers và integration credentials.
- Xây data quality checks.
- Gán owner cho plugin và docs.
- Đo stale entities và time-to-find-owner.

### 23.4. Kết quả mong đợi

Developer tìm được service, owner, API và runbook nhanh hơn. SRE có thể tìm dependency và team phụ trách trong incident. Kết quả cần đo bằng task completion và data quality, không chỉ số entity được ingest.

## 24. Tình huống B: triển khai golden path bằng Scaffolder

### 24.1. Bối cảnh

Các team tạo service mới theo nhiều cách. Một số repository thiếu CODEOWNERS, health endpoint, security scanning hoặc observability defaults. Platform team muốn cung cấp một golden path cho service API.

### 24.2. Luồng đề xuất

1. Developer chọn template API.
2. Scaffolder thu thập service name, owner, runtime và system.
3. Template tạo skeleton và catalog descriptor.
4. Action tạo repository và branch protections.
5. Pipeline chuẩn được gắn vào repository.
6. Workflow service nhận request provision staging.
7. Catalog entity được đăng ký và liên kết docs/dashboard.

### 24.3. Phân định trách nhiệm

Scaffolder tạo nội dung và gọi action. Source control sở hữu repository; CI/CD sở hữu pipeline execution; IaC/provider controller sở hữu resource state; IAM và secret manager sở hữu identity/credential. Backstage hiển thị trạng thái và liên kết các phần trong journey.

### 24.4. Đánh giá thành công

- Tỷ lệ template task hoàn tất.
- Time to first successful deploy.
- Tỷ lệ generated service có owner và docs.
- Tỷ lệ policy checks pass ngay lần đầu.
- Support requests theo template.
- Effort cập nhật template và migrate service cũ.

## 25. Tình huống C: catalog federation và dữ liệu stale

### 25.1. Bối cảnh

Tổ chức có service metadata trong SCM, deployment data trong CI/CD, cloud resource inventory và ownership trong directory. Backstage catalog tổng hợp các nguồn nhưng xuất hiện duplicate entity và owner cũ.

### 25.2. Nguyên nhân

- Các nguồn dùng identifier khác nhau.
- Repository rename không được đồng bộ.
- Group membership thay đổi nhưng catalog không refresh.
- Processor và entity provider cùng ghi một field.
- Deleted resource không được xử lý.
- Refresh job lỗi nhưng entity cũ vẫn hiển thị như dữ liệu hiện tại.

### 25.3. Cách khắc phục

- Định nghĩa immutable entity identity và source references.
- Chọn owner của từng field.
- Tách provider ingestion khỏi enrichment logic.
- Xác định refresh/reconciliation schedule.
- Hiển thị stale/unknown state khi sync lỗi.
- Phát hiện duplicate và orphaned entities.
- Audit ownership transfer và deletion.

### 25.4. Tiêu chí nghiệm thu

Catalog có provenance, freshness và owner rõ; rename không tạo entity duplicate; source deletion có lifecycle behavior; quyền đọc được enforce; data quality được theo dõi.

## 26. Decision record cho Backstage adoption

Mẫu sau giúp ghi lại lý do chọn Backstage và các capability nằm ngoài phạm vi của portal.

~~~yaml
decision:
  id: idp-backstage-001
  title: Adopt Backstage as developer experience and catalog layer
  status: proposed
context:
  primary_journey:
    - discover_service_and_owner
    - create_service_from_golden_path
    - find_docs_and_operational_signals
  outcomes:
    - reduce_time_to_find_service_owner
    - improve_catalog_quality
    - reduce_manual_service_bootstrap
scope:
  backstage_capabilities:
    - developer_portal
    - software_catalog
    - scaffolder_templates
    - selected_plugins
  external_capabilities:
    - identity_and_access
    - secret_management
    - ci_cd_execution
    - infrastructure_provisioning
    - policy_enforcement
alternatives:
  - custom_portal
  - commercial_developer_portal
  - existing_internal_portal
decision:
  selected_approach: backstage_with_existing_platform_services
  rationale:
    - catalog_and_portal_requirements_fit
    - existing_toolchain_will_be_retained
    - platform_team_can_own_plugins_and_operations
risks:
  - catalog_data_quality
  - plugin_maintenance
  - upgrade_compatibility
  - permission_integration
mitigations:
  - assign_catalog_stewards
  - approve_plugin_registry
  - automate_compatibility_tests
  - enforce_backend_permissions
review:
  owner: platform_product_owner
  date: to_be_set
  next_checkpoint: pilot_exit_review
~~~

Mẫu chỉ minh họa. Decision record thực tế cần có mandatory gate evidence, TCO, staffing, deployment model, security review, approvers và ngày đánh giá lại.

## 27. Câu hỏi tự kiểm tra

1. Backstage đóng vai trò gì trong kiến trúc IDP?
2. Developer portal khác control plane như thế nào?
3. Software Catalog giúp developer và SRE giải quyết vấn đề gì?
4. Component, API, System, Domain, Resource và Group được dùng ra sao?
5. Vì sao catalog ownership không tự cấp quyền IAM?
6. Metadata-as-code có lợi ích và rủi ro nào?
7. Catalog processor và entity provider có vai trò gì?
8. Scaffolder template thường gồm những phần nào?
9. Vì sao Scaffolder không thay thế IaC/provisioning engine?
10. Frontend plugin và backend plugin có trust boundary khác nhau ra sao?
11. Khi nào nên viết custom plugin?
12. TechDocs hỗ trợ developer experience thế nào?
13. Vì sao search cần permission-aware filtering?
14. Backstage tích hợp CI/CD và observability theo cách nào?
15. Permission framework cần được plugin/backend tích hợp ra sao?
16. Những dữ liệu nào không nên lưu trong catalog hoặc task logs?
17. Ai sở hữu catalog metadata và plugin lifecycle?
18. Những operational concerns nào cần kiểm trước production?
19. Khi nào Backstage phù hợp và khi nào cần cân nhắc portal/control plane khác?
20. PoC cần chứng minh những outcome và failure cases nào?

## 28. Checklist nghiệm thu vai trò Backstage

### 28.1. Portal và developer experience

- [ ] Primary developer journeys được xác định.
- [ ] Navigation và terminology nhất quán.
- [ ] Search giúp tìm service, owner, API và docs.
- [ ] Entity pages có links và context hữu ích.
- [ ] Developer có next action và support path.
- [ ] Accessibility và usability được kiểm tra với developer thật.

### 28.2. Software Catalog

- [ ] Entity model phù hợp service architecture.
- [ ] Owner, system, domain và relationships có semantics rõ.
- [ ] Source of truth cho từng field được xác định.
- [ ] Descriptor/schema validation hoạt động.
- [ ] Entity providers/processors có owner.
- [ ] Freshness, duplicate, orphan và deletion được xử lý.
- [ ] Permission-aware discovery được test.
- [ ] Catalog quality metrics có dashboard.

### 28.3. Scaffolder và golden paths

- [ ] Templates có owner, version và documentation.
- [ ] Parameters được validate.
- [ ] Actions có permission và allowed destinations.
- [ ] Repository, catalog descriptor và CI/CD được tạo/liên kết đúng.
- [ ] Provisioning dùng workflow/provider system có thẩm quyền.
- [ ] Task logs/outputs không lộ secrets.
- [ ] Failure, retry và timeout có trạng thái rõ.
- [ ] Template deprecation/migration có quy trình.

### 28.4. Plugins và integrations

- [ ] Plugin có publisher/owner và compatibility matrix.
- [ ] Dependencies và security posture được review.
- [ ] Backend permissions và network egress có scope.
- [ ] Plugin versions được pin và test trước upgrade.
- [ ] Source control, CI/CD, cloud và observability là integration có owner.
- [ ] Plugin failure được cô lập và theo dõi.
- [ ] Có disable/rollback và support path.

### 28.5. Security và operations

- [ ] Authentication tích hợp enterprise identity.
- [ ] Authorization được enforce ở backend và provider.
- [ ] Secrets nằm trong secret manager/secure handoff.
- [ ] Audit và log redaction được cấu hình.
- [ ] Backup/restore, monitoring và on-call sẵn sàng.
- [ ] Upgrade/rollback được kiểm tra.
- [ ] Portal outage không làm runtime production phụ thuộc không cần thiết.
- [ ] TCO và staffing được phê duyệt.

### 28.6. PoC và adoption

- [ ] Developer hoàn tất journey đại diện.
- [ ] Baseline và target metrics được định nghĩa.
- [ ] Negative permission và failure scenarios đã test.
- [ ] Catalog metadata và template output được xác minh.
- [ ] Developer feedback được thu thập.
- [ ] Pilot exit criteria và rollout plan rõ.
- [ ] Manual paths chỉ retire sau khi replacement được chứng minh.

## 29. Kết luận ứng dụng

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Backstage phù hợp nhất khi được xem là lớp developer experience, Software Catalog và Scaffolder có thể mở rộng. Portal giúp developer tìm service, owner, API, docs và trạng thái công việc; catalog tạo ngữ cảnh và relationships; templates giúp khởi tạo service theo golden path; plugins kết nối các hệ thống hiện có.

Giá trị của Backstage phụ thuộc vào chất lượng metadata, templates, plugins, permissions và integrations mà tổ chức sở hữu. IAM, secrets, CI/CD, provisioning, policy enforcement và runtime observability vẫn cần system of record và execution boundary riêng. Một portal production cần product owner, catalog stewards, plugin maintainers, security review, SRE, upgrade strategy và support model.

**Hãy lựa chọn Backstage khi tổ chức cần một portal có thể mở rộng và sẵn sàng đầu tư vào catalog, golden paths cùng integration lifecycle. Đo thành công bằng việc developer tìm thông tin và hoàn thành công việc tốt hơn, không phải bằng số plugin hoặc số trang đã triển khai.**
