# Tránh chuyển toàn bộ công việc vận hành ứng dụng sang nhóm nền tảng

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao Internal Developer Platform (IDP) cần mô hình trách nhiệm chia sẻ giữa platform team và các đội phát triển ứng dụng.
2. Phân biệt trách nhiệm vận hành sản phẩm nền tảng với trách nhiệm vận hành từng application/service.
3. Thiết kế ranh giới ownership dựa trên service catalog, service owner, SLO, runbook, on-call và quyền thay đổi.
4. Xây dựng golden path và self-service workflow để đội ứng dụng tự thực hiện công việc thường ngày trong guardrails đã định.
5. Chọn mô hình tổ chức tập trung, liên kết hoặc liên bang theo quy mô, mức trưởng thành và đặc điểm domain.
6. Thiết kế support model, escalation path và incident command để sự cố được xử lý bởi đúng đội có ngữ cảnh và quyền kiểm soát.
7. Xác định RACI cho provisioning, deployment, security, reliability, cost, incident response và lifecycle management.
8. Đo platform adoption, developer experience, operational toil, service ownership và chất lượng SLO.
9. Nhận diện anti-pattern như platform team trở thành ticket queue, shared on-call cho mọi ứng dụng hoặc app team bàn giao toàn bộ trách nhiệm production.
10. Xây dựng lộ trình chuyển từ vận hành thủ công sang shared responsibility mà không tạo khoảng trống ownership.

## 1. Bối cảnh: platform team trở thành đội trực vận hành cho mọi service

Một tổ chức xây dựng IDP để developer tự tạo service, cấp database, provision workspace và deploy qua golden path. Ban đầu platform team hỗ trợ rất tốt: tạo repository, cấu hình pipeline, cấp secret, theo dõi deployment và xử lý cảnh báo cho các đội.

Sau một thời gian, mọi yêu cầu đều đổ về platform team:
- Developer muốn đổi biến môi trường thì mở ticket.
- App lỗi health check thì platform team phải debug code.
- Database query chậm thì platform team bị gọi dù không sở hữu schema hoặc query.
- Một service deploy lỗi do business configuration nhưng app team chờ platform team xử lý.
- Alert của từng application được gửi vào một lịch trực chung của platform.
- App team không biết SLO, runbook hoặc cách rollback vì cho rằng platform team chịu trách nhiệm production.
- Platform team phải xin quyền truy cập dữ liệu nghiệp vụ để điều tra incident.
- Mọi thay đổi nhỏ đều cần approval thủ công, khiến self-service portal chỉ là một lớp giao diện cho ticket.
- Platform roadmap bị trì hoãn vì phần lớn thời gian dành cho support và thao tác thay app team.

Kết quả là platform team không còn thời gian cải thiện nền tảng. App team mất dần năng lực vận hành service của mình. Developer phải chờ lâu hơn, incident kéo dài vì người xử lý thiếu ngữ cảnh, và tổ chức tạo ra một điểm nghẽn mới thay cho các thao tác thủ công cũ.

Vấn đề nằm ở mô hình trách nhiệm. IDP có thể chuẩn hóa cách tạo và vận hành service, nhưng không thể tự động tiếp nhận ownership của mọi ứng dụng. Platform team sở hữu sản phẩm nền tảng và các capability dùng chung. Đội ứng dụng sở hữu service, hành vi nghiệp vụ và kết quả vận hành của service đó. Hai bên phối hợp thông qua contract, guardrails, observability và quy trình escalation.

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, mục tiêu là giúp developer tự tạo service, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Mô hình vận hành cần giữ được self-service ở quy mô lớn, đồng thời làm rõ ai chịu trách nhiệm khi service hoặc platform gặp sự cố.

> **Nguyên tắc:** platform team chịu trách nhiệm làm cho con đường vận hành an toàn, dễ dùng và đáng tin cậy; app team chịu trách nhiệm vận hành service mà họ xây dựng trên con đường đó.

## 2. Phân biệt platform operations và application operations

### 2.1. Platform operations

Platform operations là công việc duy trì khả năng cung cấp capability dùng chung cho developer:
- Developer portal và service catalog.
- Template, scaffolder và golden path.
- Self-service API và workflow orchestrator.
- Provider adapters và control plane.
- Build/deployment platform dùng chung.
- Identity integration, policy engine và guardrails.
- Shared observability pipeline và telemetry platform.
- Secrets integration, resource provisioning và quota services.
- Platform runtime, database, queue và control-plane dependencies.
- Tài liệu, support model, platform SLO và release lifecycle.

Platform team chịu trách nhiệm reliability, capacity, security posture, upgrade, incident response và roadmap của những thành phần này.

### 2.2. Application operations

Application operations là công việc vận hành một service hoặc product cụ thể:
- Application code, business logic và API contract.
- Application configuration và feature flags.
- Database schema, query, migration và data lifecycle.
- Business-level SLI/SLO và alert thresholds.
- Service runbook, dashboard và troubleshooting guide.
- Deployment decision, rollback và release validation.
- Capacity planning dựa trên traffic và workload của service.
- Application dependency health và degradation strategy.
- Incident triage liên quan đến code, data hoặc business behavior.
- Customer communication và business impact assessment.
- Vulnerability remediation trong code và dependency do app team quản lý.

App team có ngữ cảnh về domain, code path, data model và tác động đến khách hàng; vì vậy cần giữ quyền quyết định và năng lực xử lý application operations.

### 2.3. Shared operations

Một số hoạt động cần phối hợp:
- Production readiness và threat modeling.
- SLO design và dependency mapping.
- Incident response có nhiều service hoặc platform dependency.
- Security control, vulnerability response và compliance evidence.
- Disaster recovery, backup/restore và resilience exercise.
- Capacity planning cho shared infrastructure và application demand.
- Cost allocation, budget và optimization.
- Breaking changes, migration và deprecation.
- Policy exceptions và risk acceptance.

Shared responsibility không có nghĩa hai đội cùng chịu trách nhiệm chung chung. Mỗi hoạt động phải có một accountable owner, người thực hiện, người tư vấn và đường escalation cụ thể.

### 2.4. Bảng ranh giới ownership

| Capability / công việc | Platform team | Application team |
|---|---|---|
| Developer portal và service catalog | Own product, availability và lifecycle | Cung cấp metadata chính xác |
| Service template | Own template, defaults và maintenance | Chọn, cấu hình và cập nhật service |
| Self-service provisioning | Own workflow, provider integration và contract | Khai báo nhu cầu, owner và scope |
| Application code | Cung cấp build/deploy path | Own code, review và release |
| Shared deployment system | Own runners, controllers và platform SLO | Own deploy intent, validation và rollback quyết định |
| Application runtime behavior | Cung cấp runtime capability và telemetry | Own health, performance và business behavior |
| Database service | Own provisioning/integration nếu platform cung cấp | Own schema, query, migration và data correctness |
| Secrets platform | Own broker/integration/policy mechanism | Own secret usage, rotation need và application config |
| Application alert | Cung cấp telemetry/alerting capability | Own alert meaning, threshold và response |
| Platform alert | Own triage và remediation | Hỗ trợ khi incident ảnh hưởng service |
| Application incident | Hỗ trợ platform dependency | Lead incident và customer/business impact |
| Platform incident | Lead platform incident | Thực hiện app-side mitigation khi cần |
| Cost | Cung cấp allocation/visibility | Own usage pattern và optimization của service |
| Security | Cung cấp guardrails và shared controls | Own application risk và remediation |

Bảng là baseline. Tổ chức có thể thay đổi RACI theo operating model, nhưng phải chỉ rõ owner cho từng service và từng capability.

## 3. Shared responsibility phải có contract rõ

### 3.1. Ownership không tự sinh ra từ việc dùng platform

Một service được tạo từ template không tự động trở thành trách nhiệm vận hành của platform team. Tại thời điểm tạo service, catalog cần ghi nhận team owner và các thông tin vận hành tối thiểu.

Ownership phải được duy trì qua lifecycle:
- Khi tạo service: xác định owner team và technical contact.
- Khi deploy: gắn deployment với service owner và environment.
- Khi thay đổi team: chuyển giao ownership và access.
- Khi service ngừng hoạt động: archive, decommission và cleanup.
- Khi owner team giải thể: có quy trình chuyển giao, không để orphan service.

### 3.2. Service ownership contract

Một contract tối thiểu cho production service nên gồm:
- Service name và business purpose.
- Owning team và escalation contact.
- Criticality/tier và data classification.
- Repository và deployment pipeline.
- Runtime/environment/provider references.
- Service SLO và dashboard.
- Alert routing và on-call schedule.
- Runbook, rollback và dependency map.
- Backup/restore và disaster recovery expectations.
- Security contact và vulnerability process.
- Cost center/budget owner.
- Lifecycle state và deprecation plan.

Không cần tất cả metadata nằm trong một file. Catalog có thể tham chiếu tới source of truth của từng hệ thống, nhưng phải có cách kiểm tra freshness và completeness.

### 3.3. Ownership phải đi cùng quyền và khả năng

Không thể yêu cầu app team chịu trách nhiệm incident nếu họ:
- Không được xem logs, metrics hoặc traces của service.
- Không có quyền rollback hoặc scale trong scope được duyệt.
- Không biết cách truy cập runbook.
- Không có quyền deploy hoặc khôi phục service.
- Không được tham gia incident review.
- Không có người trực hoặc escalation path.

Tương tự, không nên trao cho platform team quyền truy cập dữ liệu nghiệp vụ rộng chỉ vì họ vận hành control plane. Quyền truy cập cần theo least privilege và mục đích xử lý cụ thể.

### 3.4. Ownership là một vòng đời

~~~mermaid
flowchart TD
    Create["Create service from template"] --> Assign["Assign owner and criticality"]
    Assign --> Ready["Operational readiness"]
    Ready --> Run["Operate service and review SLO"]
    Run --> Change["Deploy, scale, migrate and improve"]
    Change --> Run
    Run --> Transfer["Transfer ownership when team changes"]
    Transfer --> Run
    Run --> Retire["Decommission and archive"]
    Retire --> End["Remove access, resources and catalog entry"]
~~~

Mỗi transition phải có người chịu trách nhiệm, điều kiện hoàn tất và evidence. Platform team cung cấp workflow hỗ trợ; application owner xác nhận những phần thuộc service của họ.

## 4. Platform team vận hành một sản phẩm nội bộ

### 4.1. Product mindset

Platform team cần xem developer là người dùng và IDP là sản phẩm:
- Hiểu persona: backend developer, data engineer, SRE, security engineer, team lead.
- Thu thập pain points và workflow thường xuyên.
- Ưu tiên theo developer impact, risk và adoption.
- Có roadmap và product owner.
- Đặt service level cho platform capabilities.
- Dùng feedback và usage data để cải tiến.
- Quản lý version, compatibility và deprecation.
- Công bố change log và migration guidance.

Nếu platform team chỉ nhận ticket rồi thực hiện thao tác, IDP trở thành một nhóm vận hành tập trung. Product mindset giúp biến yêu cầu lặp lại thành capability self-service có guardrails.

### 4.2. Platform team sở hữu outcomes của platform

Ví dụ outcome:
- Developer tạo service mới trong thời gian dự kiến.
- Provision workflow có tỷ lệ thành công và recovery tốt.
- Portal/catalog có availability phù hợp.
- Golden path giảm cognitive load và cấu hình sai.
- Security controls được áp dụng nhất quán.
- Platform upgrade không làm gián đoạn service ngoài contract.
- Support request giảm nhờ docs và self-service.
- Developer có thể tự xử lý phần lớn routine operations.

Platform team chịu trách nhiệm end-to-end cho sản phẩm platform, bao gồm vận hành các thành phần thuộc phạm vi sở hữu và phối hợp với nhà cung cấp/shared infrastructure.

### 4.3. Platform team không trở thành application helpdesk mặc định

Yêu cầu nên được định tuyến theo nguyên nhân và ownership:
- Lỗi portal, API, template hoặc provisioning engine: platform team.
- Lỗi code, query, business configuration hoặc application dependency: app team.
- Lỗi shared cluster/network/provider: platform hoặc infrastructure owner, phối hợp app team.
- Lỗi policy/security control: policy owner/security team, app team cung cấp context.
- Sự cố ảnh hưởng nhiều service: incident commander điều phối các owner liên quan.

Một request có thể bắt đầu ở platform support nhưng phải được chuyển đúng owner sau khi phân loại. Handoff cần kèm evidence, không chỉ chuyển ticket.

## 5. Chọn operating model phù hợp

### 5.1. Centralized platform team

Một nhóm trung tâm xây dựng và vận hành platform capability cho toàn tổ chức.

Phù hợp khi:
- Tổ chức còn nhỏ hoặc đang chuẩn hóa nền tảng.
- Toolchain và cloud footprint tương đối thống nhất.
- Cần giảm trùng lặp và thiết lập guardrails ban đầu.
- Có ít domain cần policy đặc thù.

Rủi ro:
- Nhu cầu từ các team xếp hàng.
- Platform team trở thành bottleneck.
- Domain context bị mất.
- Mọi quyết định bị tập trung vào một nhóm.

Giảm rủi ro bằng self-service, product roadmap, delegated ownership và contribution model.

### 5.2. Federated platform model

Platform core cung cấp common capabilities; domain/platform champions hoặc enabling teams mở rộng theo nhu cầu domain.

Phù hợp khi:
- Nhiều business domain có yêu cầu khác nhau.
- Có nhiều provider/region hoặc compliance boundary.
- Một nhóm trung tâm không thể hiểu sâu mọi workload.
- Các team có năng lực kỹ thuật và ownership rõ.

Cần chuẩn hóa contract, compatibility và governance để tránh mỗi domain tạo một platform riêng không tương thích.

### 5.3. Embedded model

Platform engineers làm việc gần stream-aligned teams trong một giai đoạn để giải quyết vấn đề cụ thể, sau đó chuyển capability về platform product hoặc trao quyền vận hành cho app team.

Phù hợp cho:
- Adoption ban đầu.
- Migration phức tạp.
- Onboarding domain mới.
- Nâng năng lực SRE/operability cho team.

Embedded support nên có mục tiêu và thời hạn. Nếu kéo dài vô hạn, platform engineer trở thành operator thường trực của application.

### 5.4. Hybrid model

Nhiều tổ chức kết hợp:
- Central platform team: portal, control plane, common workflows và shared services.
- Stream-aligned/application teams: build và operate sản phẩm của mình.
- Enabling team: coaching, reliability, security và migration.
- Infrastructure specialists: network, compute, identity hoặc data platform.
- Security/governance: policy và risk oversight.

### 5.5. So sánh mô hình

| Mô hình | Điểm mạnh | Rủi ro | Khi phù hợp |
|---|---|---|---|
| Centralized | Chuẩn hóa và đầu tư tập trung | Bottleneck và khoảng cách domain | Giai đoạn đầu, footprint đồng nhất |
| Federated | Gần domain, mở rộng linh hoạt | Phân mảnh và policy drift | Nhiều domain, autonomy cao |
| Embedded | Giải quyết adoption nhanh, truyền kỹ năng | Phụ thuộc lâu dài | Migration và capability uplift |
| Hybrid | Cân bằng shared capability và ownership | Cần contract/governance rõ | Tổ chức vừa và lớn |

Không có mô hình đúng cho mọi tổ chức. Chọn theo mức độ đa dạng workload, năng lực đội ứng dụng, mức kiểm soát cần thiết và chi phí phối hợp.

## 6. Team topology và luồng tương tác

### 6.1. Stream-aligned team

Stream-aligned team sở hữu một luồng giá trị hoặc domain sản phẩm. Họ chịu trách nhiệm build, release và operate các service phục vụ domain đó.

App team cần có:
- Product/domain context.
- Code và data ownership.
- Service-level SLO.
- Dashboard/runbook.
- On-call hoặc support rotation phù hợp criticality.
- Quyền deploy/rollback trong guardrails.
- Khả năng xử lý incident và học từ incident.

### 6.2. Platform team

Platform team cung cấp internal services giảm cognitive load cho stream-aligned teams:
- Service catalog và scaffolding.
- Provisioning/deployment workflows.
- Standard runtime patterns.
- Shared observability/security integration.
- Documentation và developer support.
- Platform reliability và lifecycle.

### 6.3. Enabling team

Enabling team giúp app team học kỹ năng cần thiết:
- SLO design.
- Incident response.
- Threat modeling.
- Database operations.
- Performance testing.
- Migration to golden paths.

Enabling team hỗ trợ phát triển năng lực và rút lui khi team đã tự chủ. Họ không nhận ownership application dài hạn.

### 6.4. Interaction modes

Có thể dùng ba kiểu tương tác:
1. **X-as-a-Service:** app team dùng capability qua API/portal/docs với contract rõ.
2. **Facilitating:** platform/enabling team hỗ trợ workshop, pairing hoặc migration có thời hạn.
3. **Collaboration:** hai bên cùng giải quyết một vấn đề phức tạp trong khoảng thời gian xác định.

Ưu tiên X-as-a-Service cho công việc lặp lại. Collaboration nên dành cho thay đổi kiến trúc, incident lớn hoặc capability mới chưa được chuẩn hóa.

## 7. Golden path: chuẩn hóa cách làm và giữ ownership tại app team

### 7.1. Golden path cung cấp gì?

Một golden path có thể bao gồm:
- Repository và service skeleton.
- Build/test pipeline.
- Container/build artifact convention.
- Deployment workflow.
- Runtime baseline và resource profile.
- Health check và telemetry instrumentation.
- Secret/config integration.
- Security scan và policy checks.
- SLO/dashboard/runbook starter.
- Service catalog registration.
- Cost tags và ownership metadata.

Platform team chịu trách nhiệm chất lượng template và compatibility. App team điền domain logic, chọn cấu hình, xác nhận readiness và vận hành service.

### 7.2. Golden path là default có thể nâng cấp

Golden path cần:
- Có version và changelog.
- Có owner và support lifecycle.
- Có backward compatibility policy.
- Có migration tooling hoặc hướng dẫn.
- Có deprecation date.
- Có test template và generated service.
- Có cách override có kiểm soát.

Template cũ không nên bị bỏ mặc. Platform team theo dõi version adoption và hỗ trợ migration theo risk.

### 7.3. Guardrails và autonomy

Guardrails xác định ranh giới an toàn:
- Allowed runtime/base image.
- Network exposure.
- Secret handling.
- Resource limits/quota.
- Required security checks.
- Production deployment gates.
- Data classification.
- Backup/retention baseline.

Trong guardrails, app team có quyền chọn business config, release timing, scaling profile được phép, alert thresholds, rollback strategy và domain-specific architecture.

### 7.4. Escape hatch có kiểm soát

Không phải workload nào cũng phù hợp golden path ngay lập tức. Escape hatch cần:
- Nêu lý do và owner.
- Chỉ rõ control bị override.
- Đánh giá risk/impact.
- Có approver phù hợp.
- Có compensating controls.
- Có expiry/review date.
- Có migration hoặc re-entry plan.

Escape hatch là cơ chế xử lý ngoại lệ minh bạch; không biến thành đường tắt vĩnh viễn bỏ qua governance.

## 8. Self-service thay cho ticket handoff

### 8.1. Phân loại yêu cầu

Routine tasks nên được tự động hóa:
- Tạo service từ template.
- Cấp development workspace.
- Tạo database sandbox.
- Gắn resource binding.
- Tạo pipeline.
- Deploy development/staging.
- Rotate secret qua workflow.
- Request quota trong limit.
- Xem cost/usage.
- Decommission resource do team sở hữu.

Platform team thiết kế workflow, policy và provider integration. App team khởi tạo, theo dõi và xử lý kết quả.

### 8.2. Khi nào cần ticket hoặc human approval?

Các trường hợp có risk hoặc cần quyết định ngoài policy:
- Production access exception.
- Vượt quota/budget.
- Public network exposure.
- Data classification exception.
- Provider account/region mới.
- Destructive operation có ảnh hưởng dữ liệu.
- Breaking change hoặc migration rủi ro cao.
- Security incident và break-glass.

Ticket nên chứa decision context, evidence và approver; không nên dùng ticket làm API thay thế cho mọi thao tác.

### 8.3. Request phải có owner

Mỗi operation có:
- Requester.
- Owning team.
- Target service/resource.
- Environment.
- Requested action.
- Policy/approval state.
- Operation status.
- Escalation contact.

Platform support không trở thành owner của resource chỉ vì họ khởi chạy hoặc debug workflow.

### 8.4. Handoff có đủ context

Khi platform support chuyển vấn đề cho app team, cung cấp:
- Operation/request ID.
- Service/resource reference.
- Timestamp và environment.
- Error category và trace link.
- Những kiểm tra đã thực hiện.
- Side effects đã xảy ra.
- Hành động cần app owner xác nhận.

App team chuyển ngược về platform team khi evidence cho thấy lỗi nằm trong shared platform capability.
## 9. Support model: hỗ trợ đúng mức, đúng owner

### 9.1. Support tiers

Support model nên phân biệt self-service help, platform support và application ownership.

| Tier | Kênh / cơ chế | Phạm vi | Owner |
|---|---|---|---|
| Tier 0 | Docs, catalog, troubleshooting, status page | Hướng dẫn và câu trả lời phổ biến | Platform product |
| Tier 1 | Developer support channel, office hours | Phân loại vấn đề, hướng dẫn dùng platform | Platform support rotation |
| Tier 2 | Domain/app team support | Code, data, config và service behavior | Application team |
| Tier 3 | Platform engineering / provider specialists | Portal, control plane, shared runtime và provider integration | Platform/infrastructure owner |
| Incident response | Incident channel, on-call và incident commander | Sự cố có impact, nhiều service hoặc production | Service owner và incident commander |

Tier là đường định tuyến, không phải hàng rào khiến incident phải chờ nhiều vòng. Với production impact, người nhận đầu tiên cần triage và kéo đúng owner vào ngay.

### 9.2. Support contract

Công bố:
- Kênh hỗ trợ và giờ hoạt động.
- Severity definitions.
- Response target theo severity.
- Thông tin cần gửi khi mở yêu cầu.
- Cách escalation khi không có phản hồi.
- Cách báo incident ngoài giờ.
- Scope của platform support.
- Những việc app team phải tự sở hữu.

Response target là cam kết bắt đầu phản hồi/triage; không phải cam kết giải quyết mọi lỗi trong một thời hạn cố định. Incident priority dựa trên impact và urgency.

### 9.3. Office hours và enabling support

Office hours phù hợp với câu hỏi thiết kế, migration và onboarding. Pairing có thời hạn giúp app team học cách:
- Đọc dashboard và trace.
- Thiết kế SLO.
- Tạo alert có actionable response.
- Rollback deployment.
- Xử lý resource lifecycle.
- Viết runbook và diễn tập incident.

Sau buổi hỗ trợ, action items và ownership phải quay về app team hoặc platform backlog tương ứng.

### 9.4. Ticket quality

Một ticket tốt cần có:
- Service/resource và owner.
- Environment và thời điểm.
- Request/operation ID.
- Expected và actual behavior.
- Error message/trace.
- Business impact.
- Các bước đã thử.
- Severity và workaround nếu có.

Ticket không nên chỉ ghi “platform lỗi” khi chưa có evidence. Platform support có thể giúp thu thập evidence và phân loại.

## 10. Incident management: service owner dẫn dắt sự cố ứng dụng

### 10.1. Incident ownership

Incident lead được xác định theo phạm vi impact và thành phần đang hỏng:
- Application incident: service owner/app on-call lead triage và điều phối.
- Platform incident: platform on-call lead điều phối.
- Shared infrastructure incident: infrastructure/provider owner lead phần hạ tầng.
- Cross-service/major incident: incident commander được chỉ định điều phối toàn cục; mỗi team vẫn giữ trách nhiệm kỹ thuật với component của mình.

Incident commander điều phối timeline, communication và quyết định ưu tiên. Incident commander không tự động trở thành người debug mọi component.

### 10.2. Incident flow

~~~mermaid
flowchart TD
    Detect["Alert or user report"] --> Triage["Assess impact and scope"]
    Triage --> Scope{"Affected boundary?"}
    Scope -->|Application| App["Application owner leads"]
    Scope -->|Platform| Plat["Platform on-call leads"]
    Scope -->|Multiple/shared| IC["Incident commander coordinates"]
    App --> Mitigate["Mitigate and restore service"]
    Plat --> Mitigate
    IC --> Owners["Assign component owners"]
    Owners --> Mitigate
    Mitigate --> Verify["Verify recovery and SLO"]
    Verify --> Review["Blameless review and actions"]
    Review --> Improve["Improve app or platform capability"]
~~~

### 10.3. Platform hỗ trợ application incident như thế nào?

Platform team:
- Xác minh trạng thái portal, deployment controller, cluster, network, identity và shared dependencies.
- Cung cấp telemetry và trace từ shared layers.
- Thực hiện platform-side mitigation nếu platform component có lỗi.
- Phối hợp provider escalation khi resource platform-owned bị ảnh hưởng.
- Thông báo blast radius và workaround của shared capability.

Application team:
- Xác định business impact và affected endpoints.
- Kiểm tra code, config, data và dependency behavior.
- Chọn rollback, disable feature hoặc application mitigation.
- Xác nhận service recovery qua SLI.
- Giao tiếp với product/customer stakeholders theo quy trình tổ chức.

### 10.4. Không để incident bị mắc ở ranh giới

Nếu nguyên nhân chưa rõ, đội nhận incident đầu tiên thực hiện triage an toàn và giữ coordination tới khi owner tiếp nhận. Dùng shared incident channel để hai bên cùng xem evidence. Handoff phải xác nhận người nhận và next action; không đóng incident chỉ vì đã chuyển ticket.

### 10.5. Blameless post-incident review

Review tập trung vào:
- Impact, timeline và detection.
- Contributing factors.
- Gaps trong observability/runbook/ownership.
- Vì sao guardrail hoặc automation không ngăn được lỗi.
- Recovery và communication.
- Action items, owner và due date.
- Cơ hội cải thiện platform capability hoặc app practice.

Không dùng review để đổ lỗi cho cá nhân. Nếu app team không thể khôi phục service vì thiếu quyền hoặc thiếu runbook, đó là gap cần xử lý trong operating model.

## 11. On-call, escalation và quyền hành động

### 11.1. App team cần on-call theo criticality

Production service cần một response path tương xứng với impact:
- Tier-1/critical service có primary/secondary on-call và escalation.
- Service ít critical hơn có thể dùng business-hours support hoặc shared rotation.
- Service thử nghiệm cần owner và cleanup path, không cần cùng mức trực như production.
- Không tạo on-call rotation cho service nếu chưa có alert actionable và runbook.

Mỗi service catalog entry phải chỉ ra cách gọi owner hiện tại.

### 11.2. Platform on-call

Platform on-call xử lý:
- Developer portal/API outage.
- Provisioning/deployment controller failure.
- Shared runtime/control plane degradation.
- Template hoặc policy release gây ảnh hưởng nhiều team.
- Shared telemetry/identity integration outage.
- Platform capacity và provider adapter incident.

Platform on-call không nhận mọi alert application chỉ vì service chạy trên platform.

### 11.3. Escalation path

Một escalation path tốt xác định:
1. Primary owner và thời gian phản hồi.
2. Secondary owner hoặc team lead.
3. Platform/infrastructure specialist khi shared dependency liên quan.
4. Incident commander cho major incident.
5. Security, privacy, compliance hoặc vendor escalation khi cần.

Escalation phải theo service metadata và dependency graph; không dựa vào việc nhớ tên người.

### 11.4. Quyền hành động

App on-call cần quyền phù hợp để rollback, scale trong quota, disable feature, xem telemetry và thực hiện runbook. Platform on-call cần quyền khôi phục platform components, pause workflow, rollback platform release và quản lý provider integration. Sensitive actions vẫn tuân authorization, audit và approval policy.

Không trao quyền admin rộng cho tất cả on-call. Dùng scoped roles, JIT access và break-glass theo incident process.

## 12. SLO: platform SLO và application SLO là hai lớp khác nhau

### 12.1. Platform SLO

Platform SLO đo khả năng cung cấp capability:
- Portal availability.
- API latency/error rate.
- Provisioning success rate và completion time.
- Deployment controller availability.
- Workflow recovery success.
- Catalog freshness.
- Policy evaluation latency.
- Shared telemetry delivery.

Platform team đặt SLI/SLO cho những capability họ own, công bố dependencies và error budget.

### 12.2. Application SLO

App team định nghĩa SLI/SLO theo user journey:
- Request availability.
- Latency theo endpoint.
- Error rate.
- Business transaction success.
- Queue processing delay.
- Data freshness/correctness.
- Dependency degradation behavior.

Platform có thể cung cấp dashboard/telemetry mechanism và mẫu SLO. App team xác định mục tiêu phù hợp với product/customer promise và chịu trách nhiệm response.

### 12.3. Dependency SLO

Một application phụ thuộc platform runtime, database, network, identity và deployment. Dependency map giúp phân biệt:
- Platform SLO breach.
- Application SLO breach do code/config.
- Provider/shared infrastructure breach.
- Business dependency breach.

Một dependency có SLO tốt không đảm bảo end-to-end service SLO tốt. App team cần thiết kế timeout, retry, fallback, bulkhead và graceful degradation.

### 12.4. Error budget và action

Khi application error budget giảm:
- App team xem change failure, traffic pattern và dependency.
- Có thể giảm release risk, tăng testing hoặc ưu tiên reliability work.
- Platform team cung cấp evidence nếu shared capability góp phần.
- Nếu platform SLO breach, platform team xử lý roadmap/reliability của platform.

Không dùng platform error budget để thay application error budget. Hai lớp có thể liên quan nhưng ownership khác nhau.

### 12.5. Ví dụ phân lớp SLO

| SLI | Owner | Ví dụ mục tiêu minh họa |
|---|---|---|
| Portal monthly availability | Platform | 99.9% |
| Provision request success | Platform | 99.5% |
| Checkout API availability | Commerce app team | 99.95% |
| Checkout p95 latency | Commerce app team | Theo user journey |
| Payment authorization success | Payments app team | Theo business objective |

Các con số chỉ minh họa. Tổ chức phải đặt mục tiêu theo criticality, user expectation, cost và dependency risk.

## 13. Production readiness và handover

### 13.1. Readiness là trách nhiệm chung với owner rõ

Platform team cung cấp readiness checklist và automated checks. App team chịu trách nhiệm chứng minh service đáp ứng các điều kiện trước khi nhận traffic production.

Checklist:
- Service owner và escalation contact.
- Service catalog metadata đầy đủ.
- SLO/SLI và dashboard.
- Alert routing và actionable runbook.
- Health/readiness/liveness probes phù hợp.
- Resource requests/limits và capacity profile.
- Dependency map và timeout/retry policy.
- Backup/restore và data retention.
- Security scan, threat model và secret handling.
- Deployment/rollback/feature flag strategy.
- Load/performance test theo criticality.
- Incident communication và support coverage.
- Cost owner/budget tag.

### 13.2. Platform readiness checks

Platform có thể tự động kiểm tra:
- Template version còn được hỗ trợ.
- Pipeline có required stages.
- Workload có resource requests/limits.
- Identity và secret binding theo policy.
- Telemetry instrumentation có mặt.
- Network exposure tuân guardrail.
- Catalog có owner và environment.
- Deployment policy đã gắn với service criticality.

Automated pass không chứng minh business readiness. App owner phải xác nhận behavior, data safety và operational response.

### 13.3. Ownership acceptance

Trước production, app owner xác nhận:
- Đội biết service làm gì và ảnh hưởng ai.
- Có người nhận alert.
- Có quyền và runbook để mitigate.
- Có kế hoạch rollback/restore.
- Có dependency và escalation map.
- Biết khi nào cần gọi platform team.

Nếu chưa có owner, không đưa service vào production support model như một service đã sẵn sàng.

## 14. Change management và platform lifecycle

### 14.1. Platform change

Platform team quản lý:
- Template version.
- API contract và schema.
- Provider adapter.
- Shared runtime upgrade.
- Policy bundle.
- CI/CD controller.
- Portal/catalog integration.

Thay đổi cần release notes, compatibility impact, migration guidance, staged rollout và rollback strategy.

### 14.2. Application change

App team quản lý:
- Code/config release.
- Database schema migration.
- Feature flags.
- Dependency upgrade.
- Capacity tuning.
- Business behavior changes.

App team chọn thời điểm release trong deployment guardrails và chịu trách nhiệm xác minh behavior sau deploy.

### 14.3. Breaking changes

Khi platform thay đổi contract:
1. Công bố deprecation và deadline.
2. Xác định affected services qua catalog.
3. Cung cấp migration path/tooling.
4. Thử nghiệm với early adopters.
5. Theo dõi adoption và blockers.
6. Có exception process cho service chưa thể migrate.
7. Ngừng support theo lifecycle đã công bố.

Platform team không tự ý sửa application code hoặc data migration của từng service nếu chưa có ownership và approval phù hợp.

### 14.4. Shared release calendar

Duy trì lịch cho platform upgrade, cluster maintenance, provider migration và critical application release. Calendar giúp tránh nhiều thay đổi rủi ro cùng thời điểm và tạo thời gian phối hợp với app owners.

## 15. Security và compliance trong shared responsibility

### 15.1. Platform controls

Platform/security owners xây dựng:
- Identity federation và workload identity.
- Policy-as-code và admission controls.
- Approved base images và artifact provenance.
- Secret broker và encryption integration.
- Network policy baseline.
- Audit pipeline và retention.
- Vulnerability scanning integration.
- Resource isolation và tenant boundary.

### 15.2. Application controls

App team chịu trách nhiệm:
- Secure coding và dependency updates.
- Authorization trong application.
- Data classification và data minimization.
- Input validation và business abuse cases.
- Secret usage đúng scope.
- Application threat model.
- Vulnerability remediation trong service.
- Data backup/retention theo product requirement.
- Security incident triage liên quan app behavior.

### 15.3. Shared control evidence

Một control có thể được platform triển khai nhưng app team cần chứng minh service đã áp dụng. Ví dụ:
- Platform cung cấp secret broker; app team dùng đúng binding.
- Platform cung cấp base image; app team nâng version theo policy.
- Platform cung cấp audit sink; app team log security-relevant business events.
- Platform áp network default; app team khai báo ingress/egress need.
- Security team định nghĩa policy; platform enforce và app team remediation findings.

### 15.4. Risk acceptance

Exception cần business owner, technical owner, security approver, phạm vi, expiry, compensating controls và review date. Platform team thực thi guardrail và quản lý exception workflow; risk acceptance thuộc người có thẩm quyền theo governance.

## 16. FinOps và cost ownership

### 16.1. Platform cung cấp visibility

Platform team hỗ trợ:
- Cost allocation tags.
- Resource inventory.
- Usage dashboards.
- Quota/budget controls.
- Cost estimate trong provisioning flow.
- Idle resource detection.
- Shared cost allocation model.

### 16.2. App team quản lý demand

App team:
- Chọn resource profile phù hợp workload.
- Xác định capacity theo traffic.
- Scale down non-production khi không dùng.
- Tối ưu query, cache và storage.
- Theo dõi cost per transaction hoặc cost per service.
- Xóa resource không còn cần.
- Giải trình usage bất thường.

Platform team có thể cung cấp recommendation/automation, nhưng product owner và app team quyết định trade-off cost/performance của application.

### 16.3. Shared infrastructure cost

Chi phí cluster control plane, telemetry pipeline và portal có thể được phân bổ theo usage, team count hoặc shared overhead. Quy tắc phân bổ phải minh bạch. Không đẩy mọi shared cost sang platform team nếu workload app tạo ra phần lớn usage.

### 16.4. Cost guardrails

Quota, budget alerts và policy giới hạn chi phí nên có:
- Owner.
- Threshold và escalation.
- Forecast.
- Override approval.
- Cleanup policy.
- Exception expiry.

Cost alert của một application nên gửi tới app owner; cost anomaly của shared platform gửi platform owner.

## 17. Observability, catalog và service ownership data

### 17.1. Service catalog là ownership registry

Catalog nên trả lời:
- Service này phục vụ domain nào?
- Team nào sở hữu?
- Ai nhận alert?
- Service đang chạy ở đâu?
- Dependencies là gì?
- SLO và dashboard ở đâu?
- Runbook nào cần dùng?
- Criticality/data classification là gì?
- Lifecycle state ra sao?

Catalog không chỉ là danh sách component; nó là điểm tra cứu ownership và operational context.

### 17.2. Metadata mẫu

Ví dụ minh họa:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  annotations:
    idp.example.com/criticality: tier-1
    idp.example.com/runbook: https://docs.example.invalid/runbooks/checkout
    idp.example.com/slo-dashboard: https://observability.example.invalid/checkout
spec:
  type: service
  lifecycle: production
  owner: team-commerce
  system: checkout
~~~

Metadata cần được validate theo schema và source of truth. URL, team name và criticality trong ví dụ chỉ mang tính minh họa.

### 17.3. Freshness và ownership drift

Kiểm tra:
- Owner team còn tồn tại.
- On-call contact có route hoạt động.
- Runbook link không hỏng.
- SLO/dashboard có dữ liệu.
- Repository và deployment mapping đúng.
- Service lifecycle phản ánh trạng thái thực.
- Dependency map được cập nhật khi architecture đổi.

Catalog entry thiếu owner phải tạo remediation task. Không tự gán platform team làm owner mặc định cho service không có chủ.

### 17.4. Telemetry context

Log/metric/trace nên mang service name, environment, version, team/owner và operation/correlation ID phù hợp. Platform cung cấp instrumentation convention; app team bảo đảm business events và semantic attributes cần thiết có mặt, đồng thời tránh đưa sensitive data vào telemetry.

## 18. RACI cho hoạt động vận hành IDP

RACI:
- **R (Responsible):** người trực tiếp thực hiện.
- **A (Accountable):** người chịu trách nhiệm cuối cùng và ra quyết định.
- **C (Consulted):** người cần được tham vấn.
- **I (Informed):** người cần được thông báo.

Mỗi hàng chỉ nên có một A rõ ràng. Ví dụ dưới đây dùng vai trò tổng quát; tổ chức cần ánh xạ sang team/role thực tế.

| Hoạt động | Platform team | App team | Security | Infrastructure/provider |
|---|---|---|---|---|
| Portal và service catalog | A/R | C/R metadata | C | I |
| Template/golden path | A/R | C, adopt | C | C |
| Application code và config | C | A/R | C | I |
| Provisioning control plane | A/R | R request/validation | C | C/R provider |
| Application SLO | C | A/R | I | C |
| Platform SLO | A/R | I | I | C/R dependency |
| Application incident | C/R platform diagnosis | A/R | C khi security impact | C |
| Platform incident | A/R | C/R mitigation | C | C/R |
| Application vulnerability | C tooling | A/R remediation | C/oversight | I |
| Platform vulnerability | A/R remediation | I/C impact | C/oversight | C/R |
| Production readiness | R framework/checks | A/R service readiness | C | C |
| Cost allocation tooling | A/R | C | I | C |
| Application cost optimization | C | A/R | I | C |
| Platform upgrade | A/R | C/testing | C | C/R |
| Application decommission | C workflow | A/R | C | R cleanup by scope |
| Policy exception | R workflow/enforcement | R request/mitigation | A/C approval | C |

RACI không thay thế policy, service contract hoặc incident command. Với từng hoạt động cụ thể, ghi rõ A theo tổ chức và phân biệt application owner với platform capability owner.

## 19. Decision rights: ai được quyết định điều gì?

### 19.1. Platform decision rights

Platform team quyết định trong phạm vi sản phẩm platform:
- API/template contract.
- Supported runtime và platform lifecycle.
- Default resource profile.
- Platform SLO và support model.
- Upgrade schedule và deprecation.
- Guardrail implementation.
- Platform incident mitigation.
- Platform roadmap và product prioritization.

Quyết định ảnh hưởng rộng cần tham vấn app teams, security và infrastructure owners.

### 19.2. Application decision rights

App team quyết định trong phạm vi service:
- Code architecture và business behavior.
- Service SLO và alert semantics.
- Release timing trong policy.
- Application rollback/feature flag.
- Schema/query và data lifecycle.
- Resource sizing trong approved profiles.
- Dependency timeout/retry/fallback.
- Application incident mitigation.
- Application deprecation và customer communication.

### 19.3. Joint decision rights

Cần quyết định chung:
- Production readiness.
- Breaking platform changes.
- Shared runtime migration.
- Cross-service dependency change.
- Disaster recovery exercise.
- Critical security exception.
- Capacity plan cho shared resource.
- Incident có blast radius nhiều domain.

Joint decision phải có decision owner, deadline và record. Không để mọi quyết định rơi vào cuộc họp không có người chịu trách nhiệm.

## 20. Governance mà không tạo bureaucracy

### 20.1. Guardrails trước approvals thủ công

Ưu tiên policy có thể kiểm tra tự động:
- Allowed regions/resource types.
- Network exposure.
- Image provenance.
- Required labels/owners.
- Quota/budget.
- Production promotion gates.
- Secret binding rules.

Human approval dành cho quyết định có risk, trade-off hoặc ngoại lệ cần judgment.

### 20.2. Governance forum

Một forum định kỳ có thể gồm platform product owner, app representatives, security, SRE/operations và infrastructure. Forum quyết định:
- Platform standards.
- Roadmap và migration priorities.
- Policy exceptions có tác động rộng.
- SLO trends và recurring incidents.
- Deprecation và adoption blockers.

Không dùng forum để phê duyệt từng request routine đã nằm trong policy.

### 20.3. Exception register

Theo dõi exception ID, service/team owner, control bị override, risk, approver, compensating control, expiry, review date và migration plan. Exception hết hạn phải được review/revoke; không để bypass vô thời hạn.

### 20.4. Contribution model

App teams có thể đóng góp template, plugin, documentation và provider integration theo:
- Contribution guide.
- Code ownership.
- Security review.
- Compatibility tests.
- Maintainer approval.
- Versioning/support expectations.

Platform team giữ trách nhiệm chất lượng và lifecycle của shared product. Contribution không đồng nghĩa platform team phải nhận ownership application do contributor xây dựng.

## 21. Anti-pattern khi thiết kế operating model

| Anti-pattern | Hậu quả | Cách khắc phục |
|---|---|---|
| Platform team vận hành mọi application | Bottleneck, mất domain context | App team giữ service ownership |
| Mọi thao tác đều cần ticket | Self-service chỉ là facade | Tự động hóa routine workflows |
| Một lịch trực cho tất cả services | Alert fatigue, thiếu chuyên môn | Service-based ownership và routing |
| Platform team bị gán owner khi app không khai báo | Orphan ownership được che giấu | Block readiness, yêu cầu owner rõ |
| App team không có quyền rollback | Phụ thuộc platform trong incident | Scoped operational permissions |
| Platform team debug business logic | Tốn capacity, sai context | Route theo component ownership |
| Golden path bắt buộc mọi workload | Escape hatch ngầm và shadow platform | Paved road + exception contract |
| Platform SLO đại diện cho app SLO | Không ai chịu trách nhiệm end-to-end | Tách SLI/SLO theo service |
| Support không có severity/escalation | Request ưu tiên theo tiếng nói lớn | Severity và response contract |
| Shared responsibility không có A | Công việc bị bỏ trống | RACI/decision owner |
| Embedded platform support vô thời hạn | App team không phát triển autonomy | Engagement có mục tiêu và exit criteria |
| Catalog chỉ để hiển thị | Ownership và metadata stale | Dùng catalog cho routing/governance |

### 21.1. Dấu hiệu platform team đang bị quá tải bởi app operations

- Phần lớn sprint capacity dùng xử lý application ticket.
- Platform backlog không giảm dù team tăng người.
- App team không có on-call hoặc không biết runbook.
- Platform engineer phải truy cập dữ liệu nghiệp vụ thường xuyên.
- Routine operation cần chat/approval.
- Incident kéo dài vì không rõ owner.
- Service catalog thiếu owner hoặc escalation contact.
- Platform roadmap chỉ còn maintenance và support.

Các dấu hiệu này cần được đo qua support demand, handoff time và ownership coverage; không kết luận chỉ từ số lượng ticket.

## 22. KPI đánh giá operating model

| KPI | Định nghĩa gợi ý | Ý nghĩa |
|---|---|---|
| **Service ownership coverage** | Production services có owner, on-call và runbook / tổng production services | Mức rõ ownership |
| **Self-service completion rate** | Routine operations hoàn tất không cần human handoff / routine operations | Autonomy |
| **Platform support deflection** | Câu hỏi được docs/automation giải quyết / tổng routine support requests | Chất lượng self-service |
| **Time to first service** | Thời gian từ yêu cầu hợp lệ tới service đầu tiên sẵn sàng | Onboarding friction |
| **Application incident MTTR** | Thời gian phục hồi application incident | App operations effectiveness |
| **Platform incident MTTR** | Thời gian phục hồi platform incident | Platform reliability |
| **Handoff time** | Thời gian từ triage tới đúng owner tiếp nhận | Routing quality |
| **Platform toil ratio** | Thời gian platform team dành cho toil/support / tổng capacity | Khả năng đầu tư sản phẩm |
| **App operational readiness** | Service đạt readiness checks / production services | Operational discipline |
| **Golden path adoption** | Services dùng supported path / eligible services | Standardization |
| **Exception age** | Tuổi exception chưa được đóng/migrate | Governance debt |
| **Catalog freshness** | Entries có metadata hợp lệ/cập nhật / entries thuộc scope | Ownership data quality |
| **SLO coverage** | Production services có SLO được review / production services | Reliability ownership |
| **Cost ownership coverage** | Services có cost owner/budget / production services | FinOps accountability |
| **Developer satisfaction** | Feedback score theo workflow/persona | Product experience |

### 22.1. Đo support demand đúng cách

Phân loại ticket thành platform defect, app defect, how-to, access/policy, provider dependency, feature request và incident. Đo số ticket, thời gian triage, thời gian handoff, số lần chuyển owner và root cause. Mục tiêu là giảm work lặp lại bằng product capability, không phải chuyển ticket sang một queue khác.

### 22.2. Platform toil ratio

Ví dụ trong một sprint 100 engineer-days:
- 35 ngày xử lý incident/support.
- 20 ngày làm manual provisioning/maintenance.
- 45 ngày phát triển capability và reliability.

Platform toil/support ratio có thể định nghĩa là 55%. Tổ chức có thể tách toil theo recurring/manual và incident work để tìm nguyên nhân. Đây là số liệu giả định; cần thống nhất cách phân loại và tránh khuyến khích giảm support bằng cách từ chối yêu cầu.

### 22.3. Đo autonomy mà không bỏ mặc app teams

Self-service completion cao chỉ tốt khi quality cũng đạt. Theo dõi cùng lúc:
- Provision/deploy success.
- Application incident rate.
- Rollback/change failure rate.
- Security policy violations.
- Developer satisfaction.
- Time to recover.
- Exception volume.

Tự chủ phải đi cùng guardrails, observability và năng lực vận hành.

## 23. Lộ trình chuyển sang shared responsibility

### Giai đoạn 1: lập bản đồ ownership

- Inventory services, platform capabilities và shared dependencies.
- Gán owner team, criticality và lifecycle.
- Xác định ai đang trực và ai có quyền rollback.
- Phân loại support demand hiện tại.
- Tìm service không có owner hoặc có ownership mơ hồ.

### Giai đoạn 2: thiết lập service contract

- Chuẩn hóa metadata catalog.
- Yêu cầu owner, runbook, SLO và escalation.
- Xác định platform/app/shared boundaries.
- Tạo RACI và incident routing.
- Công bố support tier và severity.

### Giai đoạn 3: xây paved road

- Chuẩn hóa template, pipeline và runtime profiles.
- Thêm observability, policy, secret và cost defaults.
- Tự động hóa routine operations.
- Cung cấp docs, troubleshooting và status.
- Tạo migration path cho service hiện hữu.

### Giai đoạn 4: trao quyền vận hành

- Cấp scoped permissions cho app on-call.
- Đào tạo rollback, incident response và SLO.
- Chuyển alert routing về service owner.
- Chạy game day và readiness review.
- Embedded/enabling support có mục tiêu và exit criteria.

### Giai đoạn 5: tối ưu product và governance

- Đo self-service completion, toil và adoption.
- Tự động hóa top recurring support requests.
- Review exceptions và catalog freshness.
- Cải thiện platform SLO và roadmap.
- Điều chỉnh operating model theo workload/domain growth.

Không chuyển tất cả service cùng lúc. Chọn một nhóm pilot có owner và criticality phù hợp, đo trước/sau, rồi mở rộng theo readiness.

## 24. Bài tập tình huống: platform team đang vận hành thay các đội ứng dụng

**Bối cảnh:** Công ty có 35 application services, 4 domain teams và một platform team gồm 6 engineers. IDP đã có portal, service catalog, template, provisioning API và deployment workflow. Platform team nhận gần như mọi request sau khi service được tạo.

Hiện trạng:
- Chỉ 8 service có owner và on-call rõ ràng.
- Application alerts gửi vào platform on-call.
- Platform engineer thường xuyên rollback application deployment.
- App teams không có quyền xem production traces.
- Template có health check nhưng không có runbook starter.
- Mọi database resize cần ticket.
- Service catalog không có criticality hoặc cost owner.
- Platform backlog dành hơn một nửa cho support.
- Incident review thường không có đại diện app owner.
- Một số team đã tự tạo script ngoài IDP để xử lý việc cần làm gấp.

### Yêu cầu thực hành

1. **Ownership inventory:** phân loại 35 services theo owner, criticality, environment và lifecycle.
2. **Responsibility map:** xác định platform, application và shared operations.
3. **Service contract:** chọn metadata bắt buộc cho production service.
4. **RACI:** phân công provisioning, deployment, incident, security, cost và decommission.
5. **Support model:** thiết kế Tier 0–3, severity và escalation.
6. **On-call:** xác định service nào cần app on-call, service nào có business-hours support.
7. **Golden path:** bổ sung dashboard, SLO, alert, runbook, rollback và ownership metadata.
8. **Self-service:** chọn các ticket routine có thể chuyển thành API/workflow.
9. **Permissions:** trao quyền rollback/scale trong scope cho app on-call.
10. **Incident routing:** thiết kế cách xử lý application, platform và cross-service incident.
11. **FinOps:** thêm cost owner, budget tag và usage dashboard.
12. **Adoption:** lập kế hoạch pilot với một domain và đo trước/sau.
13. **KPI:** đặt baseline cho service ownership coverage, self-service completion và platform toil ratio.
14. **Governance:** tạo exception register và lifecycle cho golden path.
15. **90-day roadmap:** phân kỳ thay đổi, owner và evidence cần đạt.

### Gợi ý hướng giải

Trước hết, platform team và domain leads lập service inventory và xác nhận owner. Với mỗi production service, app team nhận trách nhiệm code, business behavior, SLO, runbook, alert response và rollback. Platform team tiếp tục sở hữu portal, catalog product, templates, provisioning/deployment control plane, shared runtime integration và platform SLO.

Pilot một domain có owner rõ. Cập nhật template để tạo service kèm catalog metadata, dashboard, SLO starter, runbook và alert route. Cho app on-call xem telemetry và rollback trong guardrails. Chuyển database resize trong quota sang self-service; các trường hợp vượt quota hoặc ảnh hưởng production cần approval theo policy.

Tách application alert khỏi platform on-call. Platform support tiếp nhận portal/provisioning/shared dependency issues; app on-call lead application incident. Với cross-service incident, incident commander điều phối và từng component owner xử lý phần của mình. Đo support demand và toil để chứng minh platform capacity được giải phóng cho roadmap.

### Tiêu chí đánh giá

| Tiêu chí | Bài làm đạt khi |
|---|---|
| Ownership | Mọi production service có owner và escalation |
| Responsibility | Platform/app/shared boundaries rõ |
| Support | Ticket được định tuyến theo scope và severity |
| On-call | Alert tới đội có ngữ cảnh và quyền hành động |
| Golden path | Tạo sẵn operational metadata và telemetry |
| Self-service | Routine operations không cần ticket thủ công |
| Governance | Exception có owner, expiry và review |
| FinOps | Service có cost owner và usage visibility |
| Adoption | Có pilot, baseline và outcome metrics |
| Sustainability | Platform roadmap có capacity phát triển product |

## 25. Câu hỏi tự kiểm tra

1. Platform operations khác application operations ở điểm nào?
2. Vì sao việc sử dụng IDP không tự động chuyển ownership service sang platform team?
3. Những thông tin nào cần có trong service ownership contract?
4. Vì sao ownership phải đi cùng quyền và khả năng hành động?
5. Platform team cần xem IDP như một sản phẩm nội bộ như thế nào?
6. Centralized, federated, embedded và hybrid model khác nhau ra sao?
7. Stream-aligned team và enabling team có vai trò gì?
8. Golden path nên bao gồm những operational defaults nào?
9. Guardrail khác human approval như thế nào?
10. Escape hatch cần có owner, risk và expiry vì sao?
11. Những routine tasks nào nên được self-service?
12. Support tiers giúp định tuyến yêu cầu ra sao?
13. Ai lead application incident và platform incident?
14. Incident commander chịu trách nhiệm điều gì?
15. Vì sao app team cần on-call và quyền rollback phù hợp?
16. Platform SLO và application SLO khác nhau như thế nào?
17. Production readiness cần evidence gì?
18. Ai quản lý application code, database schema và business data?
19. Platform/security/app teams chia sẻ security controls ra sao?
20. FinOps cần phân biệt platform shared cost và application demand như thế nào?
21. Service catalog hỗ trợ ownership và incident routing ra sao?
22. RACI cần có bao nhiêu accountable owner cho một hoạt động?
23. Làm thế nào xử lý exception mà không tạo bypass vĩnh viễn?
24. Những KPI nào cho thấy platform team đang bị kéo vào application toil?
25. Làm thế nào đo self-service autonomy mà vẫn giữ reliability và security?

## Thuật ngữ tham khảo

| Thuật ngữ | Nghĩa |
|---|---|
| **Operating model** | Cách tổ chức con người, quy trình, trách nhiệm và công nghệ để vận hành |
| **Platform operations** | Vận hành các capability và thành phần của platform |
| **Application operations** | Vận hành service, code, data và business behavior |
| **Shared responsibility** | Phân chia trách nhiệm giữa các owner có phối hợp |
| **Service ownership** | Trách nhiệm end-to-end đối với một service |
| **Stream-aligned team** | Đội sở hữu một luồng giá trị hoặc domain sản phẩm |
| **Enabling team** | Đội hỗ trợ nâng năng lực và kỹ năng của team khác |
| **Golden path / paved road** | Lộ trình chuẩn có sẵn automation và guardrails |
| **Guardrail** | Ràng buộc tự động giữ hoạt động trong giới hạn an toàn |
| **Escape hatch** | Quy trình ngoại lệ có kiểm soát khỏi golden path |
| **RACI** | Ma trận Responsible, Accountable, Consulted, Informed |
| **Service catalog** | Registry service, owner, dependency và operational metadata |
| **On-call** | Lịch trực tiếp nhận và phản hồi alert/incident |
| **Incident commander** | Người điều phối incident và communication |
| **SLO** | Mục tiêu mức độ dịch vụ |
| **SLI** | Chỉ số đo mức độ dịch vụ |
| **Error budget** | Mức lỗi cho phép trong kỳ theo SLO |
| **Production readiness** | Mức sẵn sàng vận hành trước khi nhận traffic production |
| **Platform toil** | Công việc thủ công/lặp lại tiêu tốn năng lực platform team |
| **FinOps** | Thực hành quản lý và tối ưu chi phí cloud/technology |
| **JIT access** | Quyền truy cập tạm thời theo nhu cầu |
| **Exception register** | Danh sách ngoại lệ có owner, risk và expiry |
| **Developer experience** | Trải nghiệm của developer khi dùng platform và workflow |

## Kết luận

**Tránh chuyển toàn bộ công việc vận hành ứng dụng sang nhóm nền tảng** là yêu cầu cốt lõi của operating model cho Internal Developer Platform. Platform team cần sở hữu sản phẩm nền tảng: portal, catalog, templates, self-service workflows, shared runtime integration, guardrails, platform SLO và developer support. Application team cần giữ ownership với code, data, business behavior, application SLO, runbook, on-call và incident response của service mình xây dựng.

Shared responsibility hoạt động khi ownership đi cùng quyền hành động, service catalog có dữ liệu đáng tin, golden path cung cấp operational defaults, self-service thay thế routine ticket và escalation đưa incident tới đúng owner. RACI, support tiers, decision rights, exception lifecycle và KPI giúp tổ chức tránh cả hai cực: platform team làm thay mọi việc hoặc app team bị bỏ mặc với shared infrastructure phức tạp. Trong **Internal Developer Platform**, platform team thành công khi developer có thể tự chủ vận hành service trong guardrails, còn platform team có thời gian cải thiện capability dùng chung và reliability của chính nền tảng.



