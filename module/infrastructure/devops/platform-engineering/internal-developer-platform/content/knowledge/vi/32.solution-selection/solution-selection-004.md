# Vai trò của Backstage ở lớp portal, catalog và trải nghiệm phát triển

## 1. Backstage nằm ở đâu trong một Internal Developer Platform?

Internal Developer Platform (IDP) là tập hợp các capability giúp developer tạo service, tìm tài nguyên, cấp hạ tầng, triển khai và vận hành workload qua những lộ trình được hỗ trợ. Để sử dụng các capability đó, developer cần một nơi dễ tìm, dễ hiểu và có thể bắt đầu công việc. Đây là vị trí của developer portal.

Backstage là một framework mã nguồn mở để xây dựng developer portal. Nó cung cấp nền tảng cho service catalog, software templates, tài liệu kỹ thuật, tìm kiếm và hệ sinh thái plugin. Tổ chức có thể dùng Backstage để tạo giao diện thống nhất cho developer, kết nối metadata và workflow từ nhiều hệ thống.

Trong kiến trúc IDP, Backstage thường đảm nhiệm lớp tương tác và khám phá:

- Giúp developer tìm service, API, owner, dependency và tài liệu.
- Hiển thị các template/golden path được tổ chức hỗ trợ.
- Khởi tạo repository hoặc gửi yêu cầu qua scaffolder workflow.
- Tổng hợp liên kết và trạng thái từ CI/CD, observability, cloud và các công cụ khác.
- Cung cấp một điểm truy cập nhất quán cho trải nghiệm phát triển.

Backstage không tự trở thành toàn bộ IDP chỉ vì portal đã có catalog và nút tạo service. Provisioning engine, policy enforcement, CI/CD, secrets, runtime platform, resource controller và các hệ thống vận hành vẫn cần được cung cấp bởi những thành phần phù hợp. Portal điều phối trải nghiệm và kết nối tới capability đó.

## 2. Phân biệt developer portal, IDP và platform engineering

Các khái niệm liên quan nhưng có phạm vi khác nhau:

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| Developer portal | Giao diện để khám phá và sử dụng capability | Backstage hiển thị service catalog, template và tài liệu |
| Internal Developer Platform | Các capability kỹ thuật và quy trình tự phục vụ phía sau portal | API, workflow, provisioner, policy, secrets, runtime và observability |
| Platform engineering | Hoạt động thiết kế, xây dựng, vận hành và cải tiến platform như sản phẩm nội bộ | Roadmap, golden paths, SLO, support và developer research |
| Developer experience (DevEx) | Chất lượng trải nghiệm developer khi thực hiện công việc | Thời gian tạo service, mức rõ ràng của workflow và khả năng tự xử lý lỗi |

Backstage có thể là portal chính của IDP, nhưng IDP vẫn có thể được truy cập qua CLI, API, Git workflow hoặc các giao diện khác. Ngược lại, một Backstage portal có thể được dùng để hiển thị thông tin mà chưa có provisioning tự động hoặc runtime platform hoàn chỉnh.

### 2.1. Portal là cửa vào, không phải toàn bộ năng lực

Một trang catalog có thể hiển thị database và owner, nhưng việc tạo database cần API/provisioner có quyền phù hợp. Một nút deploy có thể dẫn tới pipeline hoặc gọi deployment service, nhưng Backstage không tự thực hiện toàn bộ build, rollout, health check và rollback. Khi thiết kế, cần xác định rõ capability nào Backstage cung cấp trực tiếp, capability nào được tích hợp và hệ thống nào chịu trách nhiệm cuối cùng.

## 3. Các capability cốt lõi của Backstage

Backstage được tổ chức theo mô hình extensible portal với các plugin và dịch vụ backend. Những capability thường được dùng trong IDP gồm:

| Capability | Vai trò trong trải nghiệm developer |
|---|---|
| Software Catalog | Tập hợp metadata về software, API, resource, team và quan hệ |
| Software Templates/Scaffolder | Tạo project/service từ template và thực hiện các bước khởi tạo |
| TechDocs | Xuất bản tài liệu kỹ thuật theo hướng docs-like-code |
| Search | Tìm service, API, tài liệu và nội dung được tích hợp |
| Plugins | Kết nối capability và hệ thống bên ngoài vào portal |
| Authentication | Đăng nhập và liên kết identity của người dùng |
| Permission Framework | Kiểm soát quyền truy cập theo action và resource |
| Catalog integrations | Đồng bộ metadata từ source control, organization provider và hệ thống khác |

Các capability này tạo ra một trải nghiệm thống nhất, nhưng mức độ tích hợp và cách triển khai cụ thể phụ thuộc vào phiên bản Backstage, plugin được chọn và kiến trúc của tổ chức.

## 4. Software Catalog: bản đồ của hệ sinh thái phần mềm

Software Catalog là một trong những phần quan trọng nhất của Backstage. Nó lưu và trình bày metadata về các thực thể phần mềm cùng quan hệ giữa chúng. Mục tiêu là giúp developer trả lời nhanh các câu hỏi: service này là gì, ai sở hữu, cung cấp API nào, phụ thuộc vào resource nào và tìm tài liệu ở đâu?

Catalog thường mô hình hóa các entity như:

- **Component:** một đơn vị phần mềm như service, website, library hoặc job.
- **API:** một interface được cung cấp hoặc tiêu thụ bởi component.
- **Resource:** tài nguyên mà phần mềm phụ thuộc, chẳng hạn database, bucket hoặc queue.
- **System:** tập hợp các component/API/resource cùng phục vụ một năng lực.
- **Domain:** nhóm năng lực hoặc phạm vi nghiệp vụ lớn hơn.
- **Group/User:** nhóm và người dùng trong tổ chức.
- **Template:** template có thể dùng để tạo component mới.
- **Location:** nguồn khai báo entity mà catalog cần đọc.

Catalog không chỉ là danh bạ link. Quan hệ giữa entity giúp developer hiểu topology ở mức tổ chức và phần mềm. Ví dụ một component có thể `ownedBy` một team, `partOf` một system, `providesApi` một API và `dependsOn` một database resource.

### 4.1. Entity descriptor

Thông tin catalog thường được khai báo bằng descriptor YAML, thường đặt trong repository cùng source code, ví dụ `catalog-info.yaml`.

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: order-status-api
  description: API tra cứu trạng thái đơn hàng
  annotations:
    backstage.io/techdocs-ref: dir:.
  tags:
    - java
    - rest
spec:
  type: service
  lifecycle: production
  owner: team-commerce
  system: order-management
  dependsOn:
    - resource:default/orders-db
```

Đây là ví dụ minh họa. Giá trị owner, system, lifecycle và entity reference phải khớp với catalog và quy ước của tổ chức. Một descriptor hợp lệ về cú pháp vẫn có thể sai về mặt nghiệp vụ nếu owner không tồn tại hoặc dependency không phản ánh hệ thống thật.

### 4.2. Catalog cần nguồn dữ liệu có trách nhiệm

Entity có thể được đăng ký từ repository, source control integration, organization provider hoặc một nguồn được quản lý. Catalog ingestion cần xác định ai được phép khai báo, cập nhật và xóa entity. Nếu mọi người có thể tự khai owner tùy ý, metadata có thể bị sai hoặc bị lợi dụng để giả mạo quyền sở hữu.

Nên xác định:

- Source of truth cho team, user, service và resource.
- Ai được tạo hoặc sửa từng loại entity.
- Cách xử lý entity không còn source hoặc owner.
- Quy tắc validation và naming.
- Chu kỳ đồng bộ và độ trễ chấp nhận được.
- Quy trình deprecation, retirement và orphan cleanup.

### 4.3. Catalog không tự động là inventory thời gian thực

Catalog thường phản ánh metadata được ingest và cập nhật theo cơ chế đồng bộ. Một resource có thể đã thay đổi ở cloud nhưng catalog chưa cập nhật; owner có thể chuyển team nhưng entity vẫn giữ thông tin cũ. Vì vậy, không nên dùng catalog metadata làm nguồn duy nhất cho quyết định runtime hoặc authorization nhạy cảm nếu chưa có cơ chế đồng bộ và xác minh phù hợp.

Với trạng thái vận hành, nên lấy dữ liệu từ hệ thống có thẩm quyền như deployment platform, cloud inventory hoặc monitoring backend rồi hiển thị qua plugin/integration. Catalog cung cấp ngữ cảnh và liên kết để hiểu dữ liệu đó thuộc service nào.

## 5. Ownership và quan hệ giữa service, API và resource

Ownership là thông tin thiết yếu để định tuyến câu hỏi, incident và thay đổi. Mỗi service nên có owner rõ ràng, thường tham chiếu tới một Group hoặc team trong catalog.

Một trang service hữu ích có thể hiển thị:

- Tên, mô tả, domain và system.
- Team owner và kênh liên hệ.
- Repository và pipeline.
- API được cung cấp/tiêu thụ.
- Resource dependency.
- Tài liệu, runbook và dashboard.
- Lifecycle, tier hoặc mức độ quan trọng.
- Liên kết tới deployment, incident và cost view.

Quan hệ entity giúp tránh phải duy trì các danh sách thủ công rời rạc. Ví dụ, từ API có thể tìm component cung cấp; từ component có thể xem database dependency; từ resource có thể lần về các service sử dụng nó.

Tuy nhiên, catalog relationship cần được quản trị. Nếu descriptor khai báo dependency sai hoặc owner không được cập nhật, đồ thị có thể dẫn tới kết luận sai trong incident. Có thể kết hợp metadata do team sở hữu với dữ liệu được đồng bộ từ cloud hoặc service registry, đồng thời hiển thị nguồn và thời điểm cập nhật.

## 6. Software Templates và Scaffolder: khởi tạo theo golden path

Software Templates giúp developer bắt đầu một project theo cấu trúc và tiêu chuẩn đã được tổ chức hỗ trợ. Trong Backstage, Scaffolder cung cấp cơ chế thu thập input và chạy các bước tạo project hoặc khởi tạo workflow.

Một template có thể:

- Thu thập tên service, owner, runtime, project và environment.
- Sinh source code, cấu hình build và test.
- Tạo repository hoặc pull request thông qua integration.
- Thêm descriptor catalog và tài liệu ban đầu.
- Gọi API nội bộ để yêu cầu provisioning.
- Đăng ký service vào catalog sau khi tạo thành công.
- Trả về link tới repository, operation và hướng dẫn tiếp theo.

Template tốt giúp người dùng đi theo một lộ trình được hỗ trợ mà không cần tự nhớ từng tiêu chuẩn. Nó cũng giúp platform team cập nhật baseline ở một nơi và đưa thay đổi tới các service mới.

### 6.1. Template không nên chứa mọi logic nền tảng

Template nên mô tả scaffold và các bước khởi tạo phù hợp. Logic cấp phát phức tạp, policy enforcement, retry, state management và resource lifecycle thường nên nằm trong platform API hoặc workflow service chuyên trách. Nếu template chứa quá nhiều script và credential, việc kiểm soát quyền và phục hồi sẽ khó hơn.

Một mẫu luồng hợp lý là Scaffolder gửi request có định danh tới API provisioning. API xác thực caller, đánh giá policy, tạo operation và điều phối backend. Backstage hiển thị operation reference và kết quả để developer theo dõi.

### 6.2. Thiết kế input và default

Input của template cần dùng thuật ngữ developer hiểu được, có mô tả tác động và validation. Các trường như owner, runtime, data classification và environment có thể được chọn từ danh mục đã quản trị thay vì nhập tự do.

Default nên an toàn và phù hợp với mục đích template. Nếu public ingress, production deployment hoặc quyền nhạy cảm cần approval, template phải thể hiện điều kiện đó thay vì âm thầm tạo cấu hình quá rộng.

### 6.3. Quản lý version template

Template cần owner, version/changelog, trạng thái hỗ trợ và deprecation policy. Khi thay đổi template, cần xác định ảnh hưởng tới service mới và service hiện hữu. Template mới không tự động cập nhật source của những service đã được tạo từ phiên bản cũ; migration cần quy trình riêng.

## 7. TechDocs: tài liệu gần với source code

TechDocs hỗ trợ cách tiếp cận docs-like-code: tài liệu kỹ thuật được lưu cùng repository, review qua quy trình thay đổi source và được xuất bản để hiển thị trong portal.

Giá trị đối với IDP:

- Developer tìm hướng dẫn ngay trên trang service.
- Runbook và kiến trúc có thể được version hóa cùng code.
- Pull request giúp review nội dung như một phần của thay đổi phần mềm.
- Template có thể tạo sẵn cấu trúc tài liệu và hướng dẫn vận hành.
- Owner có thể được gắn với tài liệu để biết ai chịu trách nhiệm cập nhật.

TechDocs không tự bảo đảm tài liệu chính xác hoặc luôn mới. Cần có owner, kiểm tra link, build/publish pipeline, cách xử lý tài liệu lỗi và quy tắc archive khi service retired.

Tài liệu quan trọng nên gồm README, architecture overview, local development, deployment, configuration, dependency, SLO, dashboard, alert, runbook và incident procedure. Trang service nên giúp developer tìm đúng nội dung thay vì tạo một wiki không có cấu trúc.

## 8. Search và khả năng khám phá

Khi số lượng service, API và tài liệu tăng, khả năng tìm kiếm trở thành một phần quan trọng của DevEx. Search có thể kết hợp catalog entities, TechDocs và nội dung từ plugin được tích hợp.

Search experience cần hỗ trợ:

- Tìm theo tên service, API, team, domain và tag.
- Tìm tài liệu theo lỗi hoặc tác vụ.
- Lọc theo loại entity, owner hoặc lifecycle.
- Hiển thị kết quả có ngữ cảnh và nguồn.
- Phân biệt kết quả đang hoạt động, deprecated và retired.
- Áp dụng quyền truy cập khi tìm nội dung nhạy cảm.

Chất lượng search phụ thuộc metadata. Nếu service thiếu description, tag hoặc owner, người dùng khó tìm dù search engine hoạt động tốt. Nên theo dõi query không có kết quả, query dẫn tới nhiều lần mở/đóng và feedback về kết quả không phù hợp.

## 9. Plugin ecosystem: kết nối công cụ vào một trải nghiệm

Backstage có kiến trúc plugin để bổ sung capability vào portal. Plugin có thể tích hợp với source control, CI/CD, cloud, Kubernetes, observability, incident management, security scanning và các hệ thống nội bộ.

Ví dụ trải nghiệm trên trang service:

- Repository plugin hiển thị liên kết và hoạt động source control.
- CI/CD plugin cho biết pipeline và build status.
- Kubernetes/deployment integration hiển thị workload hoặc deployment liên quan.
- Observability plugin liên kết dashboard, metrics, logs và traces.
- API documentation plugin hiển thị contract.
- Cost plugin cung cấp thông tin chi phí theo service/resource.
- Security plugin liên kết scan result và remediation.

Plugin giúp người dùng không phải ghi nhớ quá nhiều URL và cách đăng nhập. Nhưng tích hợp cần được chọn theo tác vụ, không nên cài plugin chỉ vì có sẵn.

### 9.1. Plugin frontend và backend

Frontend plugin trình bày UI, route, card hoặc action. Backend plugin cung cấp API, tích hợp và xử lý dữ liệu. Một capability có thể cần cả hai. Backend cần kiểm tra authentication, authorization, input validation, rate limit và secret handling; không được dựa vào việc frontend ẩn nút để bảo vệ API.

### 9.2. Plugin là thành phần cần quản trị

Plugin có thể chạy code trong portal backend hoặc truy cập dữ liệu qua API. Cần review publisher/source, dependency, quyền, network egress, cách cập nhật và khả năng hỗ trợ. Một plugin bên thứ ba không tự động được tin cậy chỉ vì được liệt kê trong ecosystem.

Tổ chức nên có danh sách plugin được hỗ trợ, owner, version, compatibility, security review và deprecation status. Tránh để mỗi team tự cài plugin có quyền truy cập rộng mà không có quản trị chung.

## 10. Authentication, identity và organization data

Backstage cần biết người dùng là ai để hiển thị trải nghiệm phù hợp và thực thi quyền. Thông thường portal tích hợp với hệ thống identity/SSO của tổ chức.

Các yếu tố cần thiết kế:

- Identity provider và luồng đăng nhập.
- Mapping user identity tới catalog User entity.
- Đồng bộ Group/team membership.
- Xử lý user chuyển team, nghỉ việc hoặc bị khóa.
- Session/token lifecycle và logout.
- Mapping identity khi gọi backend plugin hoặc API tích hợp.
- Phân biệt người dùng thật với service identity và automation.

Group ownership trong catalog hữu ích cho việc tìm owner, nhưng authorization phải dựa trên nguồn identity và policy có thẩm quyền. Không nên tin một trường metadata do người dùng tự sửa để cấp quyền production.

## 11. Permission Framework và bảo vệ thao tác

Portal có thể hiển thị nhiều action: xem service, tạo template, yêu cầu database, sửa metadata, deploy hoặc phê duyệt. Các action này cần được kiểm soát ở backend theo principal, resource và permission.

Một mô hình permission cần trả lời:

- Ai là actor và identity đã được xác minh chưa?
- Actor có action nào trên loại resource nào?
- Phạm vi là user, group, project, service, environment hay tenant?
- Có cần approval hoặc policy evaluation bổ sung không?
- Quyền có thời hạn hoặc phụ thuộc trạng thái resource không?
- Quyết định có audit và reason code không?

Backstage có Permission Framework để tích hợp authorization vào plugin/action. Tổ chức cần thiết kế policy phù hợp và bảo đảm các backend route thực sự enforce quyền. Quyền xem catalog không đồng nghĩa quyền tạo, sửa hoặc xóa resource.

### 11.1. UI permission và API permission

Ẩn action trên UI giúp giảm nhầm lẫn nhưng không phải security boundary. Người dùng có thể gọi backend API trực tiếp. Mọi endpoint thay đổi trạng thái phải xác minh quyền ở server, kiểm tra resource scope và ghi audit phù hợp.

### 11.2. Quyền của scaffolder action

Scaffolder action có thể gọi Git provider, catalog hoặc platform API. Cần kiểm soát token và quyền của action theo chức năng. Tránh dùng một token admin chung cho mọi template. Template input cũng là dữ liệu không tin cậy: validate tên repository, URL, path, branch và các tham số có thể ảnh hưởng command hoặc API.

## 12. Kiến trúc tổng thể và luồng dữ liệu

Một triển khai Backstage thường có frontend portal, backend plugin, catalog service, scaffolder service và các integration tới hệ thống bên ngoài. Các plugin có thể gọi backend API; backend kết nối nguồn dữ liệu và platform services.

```mermaid
flowchart TD
    U[Developer] --> P[Backstage portal]
    P --> C[Software Catalog]
    P --> S[Scaffolder / Templates]
    P --> D[TechDocs and Search]
    P --> X[Frontend plugins]
    X --> B[Backstage backend APIs]
    C --> G[Git / SCM / Org providers]
    S --> G
    S --> I[IDP self-service API]
    I --> W[Workflow and policy services]
    W --> R[Provisioners / Cloud / Kubernetes]
    B --> CI[CI/CD systems]
    B --> O[Observability / Incident systems]
    B --> K[Runtime and resource inventory]
    B --> ID[Identity and authorization]
```

Sơ đồ là một mô hình khái niệm. Một tổ chức có thể dùng catalog provider, backend plugin và platform API khác nhau; điều quan trọng là ownership, trust boundary và nguồn dữ liệu có thẩm quyền được xác định rõ.

### 12.1. Trách nhiệm dữ liệu

Mỗi dữ liệu hiển thị cần có source of truth. Ví dụ, owner có thể đến từ catalog/organization directory; build status từ CI; deployment health từ runtime; cost từ billing backend; policy decision từ policy engine. Backstage tổng hợp và liên kết thông tin, không nên trở thành bản sao thủ công của mọi hệ thống.

### 12.2. Đồng bộ và độ trễ

Catalog ingestion, plugin polling và event-driven updates có độ trễ khác nhau. UI nên thể hiện thời điểm cập nhật hoặc trạng thái stale khi thông tin có thể đã cũ. Với thao tác nhạy cảm, backend cần kiểm tra trạng thái mới nhất tại nguồn có thẩm quyền trước khi thực hiện.

## 13. Luồng use case: developer tạo service mới

Một golden path có thể sử dụng Backstage như điểm bắt đầu và theo dõi hành trình:

1. Developer đăng nhập qua SSO.
2. Portal hiển thị team/project mà người dùng được phép sử dụng.
3. Developer mở Software Templates và chọn template REST API.
4. Template thu thập service name, owner, runtime và environment.
5. Scaffolder tạo repository và các file khởi tạo.
6. Template gọi IDP API để yêu cầu resource hoặc environment.
7. Platform workflow đánh giá policy, quota và approval.
8. Provisioner tạo resource và ghi operation state.
9. Catalog entity được đăng ký hoặc cập nhật.
10. CI/CD build và deploy service theo pipeline chuẩn.
11. Portal hiển thị repository, deployment, endpoint, dashboard và TechDocs.

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant BS as Backstage
    participant SC as Scaffolder
    participant IDP as IDP API/Workflow
    participant Cloud as Resource Provider
    participant CI as CI/CD
    Dev->>BS: Chọn template và nhập thông tin
    BS->>SC: Tạo scaffolder task
    SC->>SC: Validate input và tạo repository
    SC->>IDP: Gửi self-service request
    IDP->>IDP: Policy, quota và approval
    IDP->>Cloud: Provision resource
    Cloud-->>IDP: Resource ID và trạng thái
    IDP-->>SC: Operation result/reference
    SC->>CI: Khởi chạy hoặc liên kết pipeline
    CI-->>BS: Build/deployment status
    BS-->>Dev: Catalog, docs và trạng thái service
```

Backstage có thể điều phối một phần luồng qua scaffolder actions, nhưng operation dài, retry, compensation và resource lifecycle nên được quản lý bởi workflow/platform backend có state bền vững. Portal cần giữ operation reference để người dùng quay lại theo dõi sau khi rời phiên làm việc.

## 14. Tổ chức golden paths trong Backstage

Golden path là lộ trình được khuyến nghị và hỗ trợ cho một loại công việc. Backstage giúp khám phá, mô tả và khởi chạy golden path thông qua template, tài liệu và plugin.

Một golden path nên công bố:

- Workload type và use case phù hợp.
- Runtime, framework và version được hỗ trợ.
- Owner của template và support path.
- Resource profile và policy default.
- Các bước được tự động hóa.
- Các bước cần developer hoặc approver thực hiện.
- Kết quả mong đợi và cách xác minh.
- Giới hạn, extension point và quy trình ngoại lệ.
- Version, changelog và deprecation date.

Không nên biến portal thành danh sách template không có owner. Template không được bảo trì hoặc có dependency lỗi thời làm suy giảm niềm tin vào golden path.

## 15. Trải nghiệm service overview

Trang service là điểm tập trung hữu ích khi developer cần hiểu một service và bắt đầu tác vụ tiếp theo.

Một trang overview nên ưu tiên thông tin theo công việc:

- Service name, description, lifecycle và owner.
- System/domain và quan hệ dependency.
- Repository, build và deployment status.
- API contract và resource liên quan.
- Environment, endpoint và dashboard.
- Runbook, TechDocs và support channel.
- Incident/alert link và thông tin cost nếu phù hợp.

Không nên hiển thị mọi plugin card cùng lúc. Thứ tự và mức ưu tiên cần dựa trên tác vụ phổ biến của persona. Thông tin nhạy cảm cần áp dụng authorization và không được lộ chỉ vì trang service có quyền xem metadata cơ bản.

## 16. Tùy biến Backstage: cân bằng giữa chuẩn hóa và nhu cầu riêng

Backstage có khả năng mở rộng qua plugin, theme, entity model và custom workflow. Tùy biến giúp phù hợp với tổ chức, nhưng quá nhiều custom code làm tăng chi phí nâng cấp và vận hành.

Trước khi custom, nên hỏi:

- Capability đã có trong core hoặc plugin được hỗ trợ chưa?
- Có thể giải quyết bằng catalog metadata, template hoặc link tới hệ thống hiện có không?
- Custom logic có cần ở portal hay nên nằm trong platform API?
- Ai sở hữu và bảo trì plugin?
- Có test, documentation và compatibility plan không?
- Khi nâng phiên bản Backstage, custom plugin có thể tiếp tục hoạt động không?

Ưu tiên dùng extension point và API được hỗ trợ. Tránh fork sâu core hoặc viết lại một chức năng đã có nếu không có lý do rõ. Mỗi custom plugin nên có owner, version, test và deprecation plan.

## 17. Tích hợp với hệ sinh thái công cụ hiện có

Backstage thường không thay thế toàn bộ công cụ developer đang dùng. Nó tạo điểm truy cập và ngữ cảnh chung cho những hệ thống đó.

Các tích hợp thường gặp:

| Hệ thống | Dữ liệu/capability được đưa vào portal |
|---|---|
| Git provider | Repository, branch, pull request, ownership và source links |
| CI/CD | Build, test, artifact, deployment và release status |
| Kubernetes/cloud | Workload, cluster/resource reference và runtime context |
| API gateway/schema registry | API definition, version và consumer |
| Observability | Dashboard, logs, metrics, traces và alert |
| Incident management | Incident, on-call, escalation và postmortem |
| Security tooling | Scan result, policy status và remediation link |
| Cost/billing | Cost allocation, usage và budget context |
| Identity/organization | User, group, team và membership |

Tích hợp cần có API contract, authentication, rate limit, timeout, retry, cache và cách xử lý khi hệ thống đích không khả dụng. Portal không nên làm trang service hoàn toàn lỗi chỉ vì một plugin không lấy được cost hoặc dashboard.

## 18. Bảo mật và trust boundary của portal

Backstage thường có quyền truy cập nhiều hệ thống để tổng hợp dữ liệu và khởi chạy workflow. Điều này khiến backend, plugin, scaffolder và integration credentials trở thành bề mặt cần bảo vệ.

Các nguyên tắc:

- Bảo vệ SSO/session và mapping identity.
- Enforce authorization ở backend, không chỉ ở UI.
- Tách credential theo integration và capability.
- Dùng token ngắn hạn hoặc workload identity khi hệ thống hỗ trợ.
- Giới hạn network egress của backend plugin.
- Validate input từ template và API.
- Không đưa secret vào catalog metadata, TechDocs hoặc log.
- Review plugin source, dependency và permission.
- Rate limit các endpoint có thể tạo resource hoặc gọi provider.
- Audit thao tác thay đổi metadata, request, approval và action nhạy cảm.
- Bảo vệ scaffolder task output và secret parameter.

### 18.1. Catalog metadata không phải policy authority

Metadata giúp tìm hiểu và định tuyến, nhưng không nên là nguồn duy nhất để cấp quyền. Ví dụ trường `owner: team-commerce` trong descriptor không đủ để chứng minh người đang submit request thuộc team đó. Backend phải xác minh identity, membership và quyền trên resource.

### 18.2. Plugin và server-side credentials

Backend plugin có thể gọi API với credential của service. Cần giới hạn scope và tránh dùng một token admin chung cho mọi integration. Nếu plugin bị compromise, blast radius phải bị giới hạn theo quyền được cấp.

## 19. Vận hành Backstage như một sản phẩm nội bộ

Portal là dịch vụ mà developer phụ thuộc vào, vì vậy cần owner, SLO, monitoring, release và support model.

Những khía cạnh vận hành:

- Availability và latency của frontend/backend.
- Health của catalog ingestion và entity processing.
- Queue/task status của scaffolder.
- Tình trạng plugin và external integrations.
- Authentication/authorization failure.
- Search indexing và freshness.
- Database/storage capacity và backup.
- Plugin compatibility và dependency updates.
- Release/rollback và configuration management.
- Support, incident response và communication.

Một plugin lỗi không nên làm sập toàn bộ portal nếu có thể cô lập. Có thể dùng timeout, circuit breaker, cache hoặc degrade gracefully. UI nên hiển thị phần nào không khả dụng và cách truy cập hệ thống gốc khi cần.

### 19.1. Catalog health

Theo dõi entity ingestion error, orphan entity, owner missing, stale metadata, invalid descriptor và số entity không có source hợp lệ. Có thể đưa catalog quality vào dashboard của platform team và giao owner xử lý theo domain.

### 19.2. Scaffolder reliability

Theo dõi task success/failure, duration, retry, stuck task, action error và provider dependency. Với workflow có side effect, cần idempotency và operation state ở backend phù hợp; không dựa vào việc người dùng bấm submit lần nữa.

## 20. Adoption và đo hiệu quả portal

Một portal có nhiều page view chưa chắc tạo ra giá trị. Nên đo liệu developer có tìm đúng thông tin, hoàn thành task và quay lại dùng capability khi có nhu cầu.

Metric có thể gồm:

- Tỷ lệ service có owner, description và metadata tối thiểu.
- Tỷ lệ developer đủ điều kiện tìm được service/template cần thiết.
- Template selection tới successful scaffolding conversion.
- Tỷ lệ scaffolder task hoàn tất đúng.
- Time to first service và time to first deployment.
- Tỷ lệ request được hoàn thành qua self-service.
- Tỷ lệ người dùng cần manual intervention.
- Search query không có kết quả hoặc mở nhầm kết quả.
- TechDocs freshness và link health.
- Plugin availability và integration error rate.
- Developer satisfaction và task completion qua usability test.

Phân biệt human activity với bot/polling. Không tối ưu page view hoặc số lần truy cập nếu điều đó không cải thiện kết quả công việc. Với mỗi metric, định nghĩa numerator, denominator, cửa sổ thời gian và nguồn dữ liệu có thẩm quyền.

## 21. Khi nào Backstage phù hợp?

Backstage thường phù hợp khi tổ chức cần một developer portal có khả năng mở rộng và muốn hợp nhất catalog, template, docs, search cùng các integration.

Các điều kiện thuận lợi:

- Có nhiều service/team và cần metadata/ownership thống nhất.
- Developer đang phải tìm thông tin ở nhiều hệ thống.
- Tổ chức có golden paths và muốn công bố chúng qua template.
- Có năng lực vận hành portal/backend và quản lý plugin.
- Muốn dùng docs-like-code và catalog metadata cùng repository.
- Có thể xây dựng API/integration cho platform capabilities.

Backstage có thể không phải ưu tiên đầu tiên nếu tổ chức chỉ có vài service, chưa có owner/catalog source rõ ràng hoặc chưa có capability self-service phía sau. Khi đó, xây portal trước có thể tạo giao diện đẹp nhưng không giải quyết được quy trình cấp phát và vận hành.

## 22. Những gì cần cân nhắc khi lựa chọn và triển khai

Backstage là framework, vì vậy tổ chức cần đầu tư để thiết kế và vận hành sản phẩm portal của riêng mình.

Các trade-off:

| Khía cạnh | Lợi ích | Chi phí/rủi ro cần quản lý |
|---|---|---|
| Extensibility | Có thể tùy chỉnh theo hệ sinh thái nội bộ | Plugin và custom code cần bảo trì |
| Catalog | Metadata và ownership tập trung | Cần governance, ingestion và data quality |
| Scaffolder | Chuẩn hóa khởi tạo project | Template drift, action permission và versioning |
| TechDocs | Tài liệu gần source và review workflow | Cần build/publish pipeline và owner tài liệu |
| Plugin ecosystem | Kết nối nhiều công cụ | Compatibility, security và plugin lifecycle |
| Portal experience | Một điểm truy cập nhất quán | Có nguy cơ trở thành dashboard chứa quá nhiều link |
| Open-source framework | Chủ động thiết kế và triển khai | Tổ chức chịu trách nhiệm hosting, upgrade và support |

Đánh giá tổng chi phí cần tính cả development, plugin maintenance, hosting, security review, upgrade, support và thay đổi API của hệ thống tích hợp.

## 23. Lộ trình triển khai Backstage trong IDP

Không nên bắt đầu bằng việc cài càng nhiều plugin càng tốt. Một lộ trình có thể tiến hành theo các bước:

1. **Xác định persona và tác vụ:** developer cần tìm gì và hoàn thành việc gì?
2. **Chọn domain pilot:** chọn một nhóm có owner và use case rõ.
3. **Thiết lập identity:** SSO, user/group mapping và permission baseline.
4. **Xây catalog tối thiểu:** Component, API, Resource, Group và quan hệ thiết yếu.
5. **Đưa template đầu tiên vào dùng:** tạo service theo golden path có owner.
6. **Tích hợp TechDocs và search:** giúp developer tìm hướng dẫn và thông tin.
7. **Kết nối platform API:** gửi provisioning request và theo dõi operation.
8. **Thêm plugin theo tác vụ:** CI/CD, deployment, observability và cost khi có nhu cầu.
9. **Đo và cải thiện:** catalog quality, task completion, lead time và feedback.
10. **Mở rộng có kiểm soát:** thêm team/domain, quản lý deprecation và plugin lifecycle.

Mỗi giai đoạn cần outcome rõ. Ví dụ, catalog pilot đạt yêu cầu khi service có owner đáng tin và developer tìm được runbook; template pilot đạt yêu cầu khi service được tạo và build thành công; provisioning integration đạt yêu cầu khi operation có trạng thái và resource mapping được xác minh.

## 24. Ví dụ xuyên suốt: Backstage làm portal cho IDP của team Commerce

Team Commerce có nhiều service, database và API. Developer thường phải hỏi qua chat để tìm owner, repository, runbook và cách tạo service mới. Đội platform chọn Backstage làm portal.

**Catalog:** mỗi service khai báo Component descriptor với owner, system, lifecycle, repository và dependency. Group provider đồng bộ team từ identity directory. Resource entity mô tả database hoặc queue có liên quan.

**Template:** đội platform cung cấp template REST API với input service name, owner, runtime và environment. Scaffolder tạo repository, pipeline config, TechDocs skeleton và catalog descriptor.

**Provisioning:** template gọi IDP self-service API để yêu cầu resource. API kiểm tra identity, project, quota và policy, sau đó tạo operation. Provisioner tạo database trong cloud và trả resource reference.

**Deployment:** CI/CD build artifact và triển khai development. Plugin hiển thị build/deployment status. Catalog page liên kết endpoint, dashboard và runbook.

**Vận hành:** owner cập nhật metadata qua source repository. Catalog ingestion đồng bộ thay đổi. Platform team theo dõi entity quality, scaffolder failure và plugin availability.

**Cải tiến:** analytics cho thấy nhiều developer tìm service thành công nhưng dừng ở bước chọn template. Usability test phát hiện mô tả runtime chưa rõ. Team bổ sung ví dụ, maturity label và hướng dẫn lựa chọn; sau đó đo lại task completion.

| Lớp | Thành phần đảm nhiệm | Kết quả |
|---|---|---|
| Portal | Backstage UI | Điểm truy cập thống nhất |
| Catalog | Software Catalog và entity providers | Service, owner, API, resource và quan hệ |
| Scaffolding | Software Templates/Scaffolder | Repository và cấu hình khởi tạo |
| Provisioning | IDP API, workflow và cloud provisioner | Resource được tạo theo policy |
| Delivery | CI/CD platform | Build và deployment |
| Runtime | Kubernetes/cloud platform | Workload thực tế |
| Experience | TechDocs, search và plugins | Tài liệu, trạng thái và liên kết theo service |

Trong mô hình này, Backstage là lớp portal/catalog/experience. Các backend chuyên trách vẫn chịu trách nhiệm cấp tài nguyên, thực thi policy và vận hành workload.

## 25. Những sai lầm thường gặp

- **Coi Backstage là toàn bộ IDP:** portal không tự cung cấp mọi capability phía sau. Hãy xác định API, workflow, policy và runtime owner.
- **Xây portal trước khi có use case:** kết quả dễ trở thành dashboard nhiều link. Hãy bắt đầu từ tác vụ developer cần hoàn thành.
- **Catalog không có owner:** metadata nhanh chóng stale. Hãy xác định source of truth và trách nhiệm cập nhật.
- **Tin catalog metadata như authorization:** owner field có thể cũ hoặc bị sửa. Hãy xác minh identity và quyền ở backend.
- **Đưa mọi logic vào template:** retry, state và resource lifecycle khó quản lý. Hãy để platform service xử lý workflow dài.
- **Dùng token admin chung cho scaffolder:** một template có thể có blast radius lớn. Hãy tách identity và scope theo action.
- **Cài plugin không kiểm soát:** tăng bề mặt tấn công và chi phí upgrade. Hãy review source, permission và owner.
- **Hiển thị mọi plugin trên service page:** developer khó tìm hành động chính. Hãy ưu tiên theo persona và tác vụ.
- **Không quản lý version template:** service mới và cũ drift. Hãy version hóa, deprecate và có migration plan.
- **Coi TechDocs tự động luôn mới:** tài liệu có thể lỗi hoặc thiếu owner. Hãy theo dõi build, freshness và link health.
- **Đồng bộ catalog quá chậm mà không báo:** người dùng tin metadata đã cũ. Hãy thể hiện thời điểm cập nhật và nguồn dữ liệu.
- **Đo portal bằng page view:** lượt truy cập không chứng minh task thành công. Hãy đo task completion và outcome.
- **Custom sâu core mà không có owner:** upgrade trở nên khó. Hãy dùng extension point và kiểm soát custom plugin.

## 26. Kết luận

Backstage đóng vai trò lớp portal, catalog và trải nghiệm phát triển trong một IDP. Software Catalog giúp tổ chức mô hình hóa service, API, resource, system, domain và ownership; Scaffolder cùng Software Templates giúp developer khởi tạo project theo golden path; TechDocs và Search giúp tìm tài liệu; plugin kết nối CI/CD, runtime, observability và các hệ thống nội bộ vào trang service.

Để triển khai hiệu quả, cần quản trị catalog source và chất lượng metadata, thiết kế identity/permission ở backend, kiểm soát quyền của plugin và scaffolder, version hóa template, vận hành portal như một sản phẩm có SLO và đo outcome theo tác vụ. Backstage tạo điểm truy cập thống nhất và giảm công sức khám phá; provisioning, policy enforcement, resource lifecycle và runtime vẫn cần các capability chuyên trách phía sau. Khi ranh giới trách nhiệm rõ ràng, portal có thể giúp developer tìm đúng thông tin, bắt đầu đúng lộ trình và theo dõi công việc xuyên suốt vòng đời service.
