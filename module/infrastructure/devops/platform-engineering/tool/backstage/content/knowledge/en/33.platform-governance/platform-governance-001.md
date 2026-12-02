# Vận hành developer portal như một sản phẩm nội bộ

**Chương: Quản trị nền tảng**

Backstage không chỉ là một website tập hợp liên kết tới công cụ DevOps. Khi kết hợp Software Catalog, metadata sở hữu, Software Templates, TechDocs, plugin và hệ thống danh tính, portal trở thành điểm tương tác giữa developer với các nền tảng dùng chung của tổ chức. Vì vậy, cần vận hành portal như một sản phẩm nội bộ: có người dùng, nhu cầu, cam kết dịch vụ, chủ sở hữu, ngân sách, lộ trình, quy trình hỗ trợ và cách đo lường giá trị.

Bài học thuộc dịch vụ DEVOPS_BACKSTAGE. Mục tiêu là xây dựng operating model để đội platform quản lý portal xuyên suốt vòng đời: xác định sản phẩm và người dùng, phân công trách nhiệm, duy trì chất lượng Catalog, quản trị plugin và golden path, bảo đảm bảo mật, hỗ trợ developer, đo adoption và cải tiến liên tục.

Một portal được xem là thành công khi developer hoàn thành công việc nhanh và an toàn hơn, thông tin ownership đáng tin cậy hơn, quy trình tự phục vụ có thể quan sát và đội platform có thể duy trì dịch vụ với chi phí hợp lý. Số lượng plugin hoặc lượt truy cập chỉ là tín hiệu phụ, không phải kết quả cuối cùng.

## 1. Chuyển từ dự án triển khai sang sản phẩm nội bộ

Một dự án triển khai thường có thời điểm bàn giao và kết thúc. Một developer portal tiếp tục thay đổi khi tổ chức thêm team, service, cloud account, công cụ, quy trình bảo mật và yêu cầu vận hành.

| Góc nhìn dự án | Góc nhìn sản phẩm nội bộ |
|---|---|
| Hoàn thành theo phạm vi ban đầu | Liên tục giải quyết nhu cầu developer |
| Đo tiến độ và ngày go-live | Đo kết quả, adoption và độ tin cậy |
| Bàn giao cho nhóm vận hành | Có product owner và service owner lâu dài |
| Tính năng theo yêu cầu từng đợt | Roadmap dựa trên research và feedback |
| Kiểm thử trước bàn giao | Có SLO, support, incident và release process |
| Chi phí xây dựng | Tổng chi phí phát triển, vận hành và hỗ trợ |

Backstage cần product lifecycle: discovery, design, delivery, operation, measurement và retirement. Mỗi tính năng mới phải có người dùng mục tiêu, vấn đề cần giải quyết, owner, support model và tiêu chí thành công.

## 2. Viết product charter cho developer portal

Product charter mô tả lý do tồn tại và giới hạn của portal. Đây là tài liệu định hướng cho roadmap, ưu tiên và quyết định governance.

Một charter nên có:

- **Vision:** developer có thể tìm service, hiểu owner, tạo project theo chuẩn và tự phục vụ công việc thường ngày.
- **Users:** application developer, platform engineer, SRE, security, engineering manager và service owner.
- **Problems:** thiếu catalog đáng tin, tài liệu phân tán, quy trình tạo service không đồng nhất, onboarding chậm và khó tìm đúng người hỗ trợ.
- **Capabilities:** Software Catalog, templates, TechDocs, plugin integrations, identity và permission.
- **Non-goals:** portal không thay thế mọi hệ thống nguồn như Git provider, CI/CD, cloud control plane hay incident management.
- **Outcomes:** giảm thời gian tìm thông tin, tăng tỷ lệ service có owner/docs, giảm thao tác thủ công và tăng tỷ lệ quy trình tự phục vụ thành công.
- **Constraints:** bảo mật, privacy, data residency, ngân sách, nhân lực và hệ thống hiện hữu.
- **Decision owner:** người chịu trách nhiệm ưu tiên và chấp nhận trade-off.

Ví dụ charter ngắn:

~~~yaml
product:
  name: Developer Portal
  mission: "Giúp kỹ sư khám phá và vận hành phần mềm qua các quy trình tự phục vụ có kiểm soát"
  primary_users:
    - application-developers
    - platform-engineers
    - sre
    - service-owners
  capabilities:
    - software-catalog
    - software-templates
    - techdocs
    - devops-integrations
  outcomes:
    - faster-service-discovery
    - higher-catalog-ownership-coverage
    - safer-self-service
    - lower-onboarding-friction
  product_owner: platform-product-owner
~~~

Đây là ví dụ charter để thảo luận, không phải schema cấu hình của Backstage.

## 3. Xác định personas và developer journeys

Không thiết kế portal chỉ theo góc nhìn của đội xây dựng portal. Hãy mô tả công việc mà từng persona cần hoàn thành.

| Persona | Nhu cầu | Journey tiêu biểu |
|---|---|---|
| Developer mới | Biết bắt đầu từ đâu và ai hỗ trợ | Đăng nhập → tìm template → tạo service → đọc TechDocs |
| Service owner | Quản lý metadata và vận hành service | Catalog → cập nhật owner/docs → xem CI/CD và runtime |
| Platform engineer | Chuẩn hóa golden path | Xây template/plugin → rollout → đo adoption |
| SRE | Nhanh chóng hiểu service khi có sự cố | Catalog → dependency → dashboard → runbook |
| Security engineer | Đánh giá posture và kiểm soát quyền | Tìm entity → xem owner → xem policy/evidence |
| Engineering manager | Hiểu tình trạng danh mục và ownership | Dashboard → coverage → orphan/stale entity → action |

Với mỗi journey, ghi:

1. Trigger: người dùng bắt đầu khi nào?
2. Task: họ muốn hoàn thành việc gì?
3. Steps: cần thao tác qua những hệ thống nào?
4. Friction: điểm nào gây chậm, khó hiểu hoặc phải nhờ người khác?
5. Success: kết quả nào chứng minh công việc đã hoàn tất?
6. Failure path: nếu tích hợp lỗi thì người dùng cần thông tin và hỗ trợ gì?

Ví dụ journey “tạo service mới” không kết thúc khi template sinh repository. Nó chỉ hoàn tất khi repository được tạo, owner đúng, catalog entity xuất hiện, pipeline chạy, tài liệu khởi tạo có thể đọc và service owner biết bước tiếp theo.

## 4. Thiết lập mô hình ownership và RACI

Portal cần ownership rõ ở cả cấp sản phẩm, nền tảng và từng integration.

| Vai trò | Trách nhiệm chính |
|---|---|
| Platform Product Owner | Vision, roadmap, ưu tiên, outcome và stakeholder alignment |
| Portal Service Owner | SLO, vận hành, incident, capacity và lifecycle của portal |
| Tech Lead | Architecture, engineering standards và technical decisions |
| Catalog Steward | Schema, metadata policy, ownership coverage và data quality |
| Plugin Owner | Bảo trì plugin, integration, dependency và support |
| Template/GitOps Owner | Golden paths, scaffolder actions và template lifecycle |
| Security/Identity Owner | Authentication, authorization, secrets và security review |
| Domain/Service Owner | Metadata, docs, dependencies và dữ liệu entity thuộc domain |
| Support/Enablement | Hướng dẫn người dùng, triage và onboarding |

RACI minh họa:

| Hoạt động | Product Owner | Service Owner | Catalog Steward | Plugin Owner | Security |
|---|---|---|---|---|---|
| Roadmap | A/R | C | C | C | C |
| SLO/incident | C | A/R | I | R theo plugin | C |
| Catalog policy | C | C | A/R | I | C |
| Plugin release | I | A | C | R | C |
| Permission model | C | R | C | C | A/R |
| Deprecation | A | R | C | R theo plugin | C |

A = Accountable, R = Responsible, C = Consulted, I = Informed. Một hoạt động nên có đúng một accountable owner để tránh quyết định bị bỏ ngỏ. Điều chỉnh RACI theo quy mô tổ chức nhưng không để plugin quan trọng không có người bảo trì.

## 5. Phân chia platform ownership và domain ownership

Developer portal là sản phẩm dùng chung, nhưng dữ liệu và service trong Catalog thuộc nhiều domain.

**Platform team** chịu trách nhiệm:

- Backstage core, frontend/backend deployment và shared infrastructure.
- Auth integration, permission framework và platform-wide policies.
- Catalog schema conventions, validation và ingestion mechanisms.
- Plugin framework, shared plugins và golden-path tooling.
- SLO, observability, backup, upgrade và security baseline.

**Domain/service team** chịu trách nhiệm:

- Entity metadata chính xác.
- Owner, lifecycle, system/domain relationship và dependency.
- TechDocs, runbook và link tới hệ thống vận hành.
- Trạng thái support và contact.
- Xác nhận thay đổi metadata hoặc deprecation của service.

Không nên yêu cầu platform team tự đoán owner của hàng nghìn service. Cũng không nên để từng domain tự triển khai plugin có quyền rộng hoặc làm thay đổi platform-wide policy mà không review.

## 6. Quản trị Software Catalog như dữ liệu sản phẩm

Software Catalog chỉ hữu ích khi dữ liệu đủ chính xác, có owner và được cập nhật. Catalog không tự động trở thành source of truth cho mọi thuộc tính; mỗi field cần xác định hệ thống nguồn.

Ví dụ entity Component:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: API xử lý yêu cầu thanh toán
  tags:
    - java
    - payments
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
  system: payments-platform
~~~

Quy tắc governance:

- Mọi Component production phải có owner hợp lệ.
- Entity phải có namespace rõ ràng theo quy ước.
- Lifecycle và type dùng controlled vocabulary.
- Domain/System relationship phải phản ánh kiến trúc thực tế.
- Annotation phải trỏ đến nguồn tích hợp hợp lệ.
- Không đưa secret, token hoặc dữ liệu cá nhân vào metadata.
- Entity không còn tồn tại phải được đánh dấu/decommission theo quy trình.
- Không để Catalog trở thành nơi nhập tay lặp lại dữ liệu đã có source of truth.

Catalog descriptor có thể được lưu trong repository hoặc location khác được Catalog ingest. Chọn mô hình ingestion phù hợp, có audit và khả năng sửa sai.

## 7. Định nghĩa Catalog quality score và remediation

Đừng chỉ đếm tổng entity. Đo chất lượng theo các thuộc tính có ý nghĩa với người dùng và vận hành.

Ví dụ chỉ số:

| Dimension | Câu hỏi | Ví dụ kiểm tra |
|---|---|---|
| Ownership | Ai chịu trách nhiệm? | Owner entity tồn tại và có nhóm hoạt động |
| Documentation | Có hướng dẫn dùng/vận hành không? | TechDocs ref hợp lệ, trang chủ tồn tại |
| Lifecycle | Service đang ở giai đoạn nào? | Controlled lifecycle value |
| Relationships | Service phụ thuộc vào đâu? | System/domain/dependency được khai báo |
| Operational links | Có thể mở công cụ liên quan không? | Dashboard, CI/CD, repository link hợp lệ |
| Freshness | Metadata có còn đúng? | Last reviewed hoặc source update |
| Completeness | Field bắt buộc có đủ? | Schema/policy validation |

Ví dụ policy:

~~~yaml
catalog_quality:
  production_component:
    required:
      - owner
      - lifecycle
      - system
      - techdocs
    freshness_days: 180
    remediation:
      owner_missing: notify-domain-owner
      docs_missing: create-docs-task
      stale_entity: request-review
~~~

Đây là policy minh họa; cách lưu và thực thi cần được triển khai bằng validator, catalog processor hoặc governance automation phù hợp.

Mỗi finding nên có owner, mức độ, thời hạn và cách khắc phục. Dashboard chỉ hiển thị “42% thiếu docs” mà không chỉ rõ team và action sẽ không cải thiện chất lượng.

## 8. Quản trị nguồn dữ liệu và vòng đời entity

Với mỗi loại entity, xác định:

- Ai tạo entity: template, repository annotation, import hay integration?
- Hệ thống nào là source of truth cho owner, lifecycle và repository?
- Ai được phép sửa field?
- Khi dữ liệu xung đột thì nguồn nào thắng?
- Khi repository bị archive hoặc team giải thể thì entity được xử lý ra sao?
- Bao lâu cần refresh hoặc xác nhận metadata?
- Cách audit thay đổi và khôi phục metadata sai?

Quy trình vòng đời gợi ý:

~~~mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Registered: metadata validated
    Registered --> Active: owner accepts
    Active --> ReviewDue: review interval elapsed
    ReviewDue --> Active: owner confirms
    ReviewDue --> Remediation: data stale or invalid
    Remediation --> Active: issues fixed
    Active --> Deprecated: retirement approved
    Deprecated --> Archived: dependencies migrated
    Archived --> [*]
~~~

Backstage Catalog có các trạng thái processing/refresh riêng; sơ đồ trên là lifecycle governance của tổ chức, không phải trạng thái nội bộ mặc định của Catalog.

## 9. Quản trị Software Templates và golden paths

Software Templates biến tiêu chuẩn platform thành quy trình tự phục vụ. Một template tốt cần giảm công việc lặp lại và tạo ra kết quả có thể vận hành được.

Mỗi template nên có:

- Owner và nhóm hỗ trợ.
- Persona/use case mục tiêu.
- Input schema có validation và mô tả dễ hiểu.
- Output repository/project rõ ràng.
- Default security, observability, CI/CD và ownership.
- Documentation và ví dụ.
- Test cho action và generated output.
- Versioning, changelog và deprecation policy.
- Metrics về start, completion, failure và adoption.

Golden path là đường đi được hỗ trợ tốt và có mặc định an toàn; không nên biến nó thành rào cản cho mọi use case. Cho phép ngoại lệ có lý do, owner và thời hạn review. Theo dõi ngoại lệ để cải thiện template thay vì chỉ cấm người dùng.

## 10. Quản trị plugin và integration lifecycle

Mỗi plugin có chi phí nâng cấp, dependency, quyền truy cập và support riêng. Trước khi cài hoặc phát triển plugin, đánh giá:

- Vấn đề người dùng cần giải quyết.
- Plugin có phù hợp với Backstage version đang chạy không.
- Tình trạng bảo trì, release cadence và dependency.
- Quyền đọc/ghi và external credential cần thiết.
- Data flow, telemetry và dữ liệu được lưu.
- Hiệu năng, rate limit và failure behavior.
- Owner, support, upgrade và exit plan.

Lifecycle:

1. Proposal: có problem statement và user evidence.
2. Review: architecture, security, privacy và support review.
3. Pilot: triển khai cho nhóm nhỏ.
4. Production: có owner, SLO/alert và runbook.
5. Maintenance: theo dõi compatibility, vulnerability và adoption.
6. Deprecation: thông báo, migration path và deadline.
7. Retirement: thu hồi credential, route, dependency và dữ liệu theo policy.

Plugin không còn maintainer hoặc phụ thuộc không được cập nhật là rủi ro vận hành, kể cả khi giao diện vẫn đang chạy.

## 11. Chính sách phát triển plugin nội bộ

Plugin nội bộ cần tuân thủ các chuẩn chung:

- Tách frontend và backend theo kiến trúc Backstage phù hợp phiên bản.
- Không đặt secret hoặc credential trong frontend bundle.
- Backend route phải xác thực và enforce authorization.
- Dùng service-to-service credentials đúng target plugin.
- Timeout, retry và circuit breaker cho external API.
- Rate limit và cache theo semantics của dữ liệu.
- Log có correlation ID nhưng không chứa token/PII không cần thiết.
- Health/readiness và metrics để quan sát dependency.
- Unit/integration tests và contract tests.
- Dependency scanning và release notes.
- Có fallback hoặc thông báo rõ khi provider unavailable.

Plugin không được coi là “nội bộ nên tin cậy”. Một plugin có quyền gọi cloud hoặc repository có thể trở thành đường truy cập nhạy cảm. Quyền phải được giới hạn theo service identity và resource.

## 12. Quản trị TechDocs và tài liệu vận hành

TechDocs là một phần của developer experience nhưng chất lượng tài liệu thuộc trách nhiệm domain/service owner.

Đặt tiêu chuẩn tối thiểu:

- Trang overview giải thích mục đích và phạm vi service.
- Architecture mô tả thành phần và dependency quan trọng.
- Local development hoặc build instructions.
- Deployment/release procedure.
- Runbook cho các lỗi phổ biến.
- Ownership và contact escalation.
- Link tới dashboard, repository và CI/CD.
- Review date hoặc cơ chế xác nhận freshness.

Platform team quản trị build/publish pipeline, shared storage và plugin. Domain team chịu trách nhiệm nội dung và tính đúng. Tài liệu chứa thông tin nội bộ cần được phân loại, kiểm soát quyền và không được public chỉ để tiện truy cập.

## 13. Identity, access và permission governance

Portal tập trung nhiều capability nên permission model phải nhất quán.

Cần định nghĩa:

- Sign-in provider và resolver.
- Mapping user/group identity với entity reference trong Catalog.
- Vai trò platform admin, plugin maintainer, service owner và developer.
- Quyền xem entity, sửa metadata, chạy template và gọi action.
- Service identity giữa plugin/backend.
- Quyền external provider như GitHub App, cloud role hoặc Kubernetes ServiceAccount.
- Quy trình cấp quyền tạm, review và thu hồi.

Nguyên tắc:

- Least privilege theo action và resource.
- Không dùng shared admin token cho nhiều plugin.
- Backend enforce quyền; ẩn nút ở frontend không đủ.
- Ownership metadata chỉ được dùng cho authorization khi policy được cấu hình rõ.
- Audit quyền và thay đổi permission.
- Có break-glass access với thời hạn và audit.
- Kiểm thử positive và negative cases.

Khi một integration trả 401/403, xác định đúng identity và trust boundary trước khi cấp quyền mới.

## 14. Security và privacy review cho capability mới

Mỗi template/plugin/integration mới cần threat review tương xứng với mức quyền và dữ liệu.

Checklist:

- Dữ liệu nào được đọc, ghi, truyền và lưu?
- Có dữ liệu cá nhân, secret hoặc thông tin production không?
- External provider nhận dữ liệu nào?
- Token được cấp cho ai và có scope gì?
- Credential được lưu và rotate ở đâu?
- Network egress có giới hạn không?
- Log/trace có thể lộ thông tin gì?
- Có audit và incident contact không?
- Có cách disable/revoke capability nhanh không?
- Retention/deletion có rõ không?

Tách môi trường development/staging/production. Không để template test có quyền deploy production mặc định. Không cho plugin truy cập toàn bộ repository hoặc cloud account nếu chỉ cần một phần nhỏ.

## 15. SLO và service health cho portal

Developer portal là dịch vụ nội bộ nhưng vẫn cần reliability objective. SLO nên phản ánh trải nghiệm thực tế chứ không chỉ process health.

Ví dụ SLI:

| SLI | Cách đo | Ví dụ mục tiêu minh họa |
|---|---|---|
| Portal availability | Request thành công cho trang/API quan trọng | 99.9% theo tháng |
| Catalog freshness | Thay đổi source được phản ánh trong giới hạn thời gian | 95% trong 10 phút |
| TechDocs availability | Entity docs mở và asset tải thành công | 99.5% |
| Template completion | Task hợp lệ hoàn tất không lỗi platform | 98% |
| Search latency | p95 thời gian tìm kiếm | Dưới 1 giây |
| Integration health | Tỷ lệ request provider thành công | Theo SLO riêng của provider |

Các mục tiêu chỉ là ví dụ; cần lấy baseline và thống nhất với người dùng nội bộ. Định nghĩa numerator/denominator, window, exclusion và cách xử lý maintenance. Không cộng tất cả plugin vào một SLO nếu chúng có mức độ quan trọng khác nhau.

## 16. Observability và service ownership

Dashboard vận hành nên cho biết:

- Frontend/backend request rate, latency và error.
- Catalog ingestion/refresh failures và entity processing errors.
- TechDocs build/publish/read errors.
- Scaffolder task success/failure/duration.
- Plugin dependency latency, timeout và rate limit.
- Database/cache/queue health.
- Authentication/permission denial và token refresh failures.
- Pod availability, restart, CPU/memory và capacity.
- Build version, configuration revision và deployment event.

Mỗi dashboard và alert cần owner, runbook và severity. Alert không có người nhận hoặc không có hành động cụ thể chỉ tạo noise.

Tách lỗi platform khỏi lỗi external provider. Ví dụ GitHub API 429 không nhất thiết là portal outage toàn phần; portal nên degrade rõ ràng và cho người dùng biết chức năng nào bị ảnh hưởng.

## 17. Support model và developer enablement

Xác định kênh hỗ trợ và phân tuyến:

| Loại yêu cầu | Owner đầu tiên | Hướng xử lý |
|---|---|---|
| Không tìm thấy service | Catalog steward/domain owner | Kiểm tra entity ingestion và metadata |
| Sai owner hoặc dependency | Domain/service owner | Sửa source metadata |
| Template tạo repository lỗi | Template/plugin owner | Kiểm tra action, credential và provider |
| TechDocs không cập nhật | Docs pipeline owner | Kiểm tra source, generate, publish và cache |
| Portal không truy cập được | Portal service owner | Incident triage |
| Permission denied | Identity/security owner và plugin owner | Truy vết identity/policy |
| Plugin external unavailable | Plugin owner | Kiểm tra provider, retry và degraded mode |

Enablement không chỉ là tài liệu hướng dẫn. Có thể tổ chức office hours, onboarding session, short video, template walkthrough và developer champion network. Thu thập câu hỏi lặp lại để cải thiện portal hoặc golden path.

## 18. Incident management và degraded mode

Portal có thể gặp sự cố do Backstage backend, database, identity provider, Catalog processor, object storage hoặc external API.

Runbook incident cần:

- Service owner và escalation path.
- Severity và user impact.
- Dashboard, logs, traces và dependency map.
- Cách tắt hoặc degrade plugin không thiết yếu.
- Cách bảo vệ dữ liệu Catalog khi backend gặp lỗi.
- Backup/restore và recovery procedure.
- Communication channel và status update.
- Post-incident review và action owner.

Không phải mọi plugin đều có cùng criticality. Nếu integration CI/CD lỗi, Catalog và TechDocs có thể vẫn hoạt động. Thiết kế graceful degradation để một provider outage không làm portal mất toàn bộ chức năng.

## 19. Change, release và upgrade governance

Backstage core, frontend/backend plugins và dependency cần được nâng cấp có kiểm soát.

Quy trình release:

1. Theo dõi release notes và breaking changes.
2. Kiểm tra compatibility của package và plugin.
3. Cập nhật dependency qua pull request.
4. Chạy unit, integration, permission và smoke tests.
5. Build image/artifact bất biến.
6. Deploy staging và kiểm thử journey quan trọng.
7. Canary hoặc rollout theo environment nếu phù hợp.
8. Theo dõi SLO và integration health.
9. Rollback hoặc roll-forward theo data/config compatibility.
10. Ghi release notes và cập nhật runbook.

Đặc biệt kiểm tra migration của database và backend plugin khi nâng cấp. Rollback application không tự hoàn tác migration. Lưu ý version của Backstage packages cần được quản lý đồng bộ theo release line và compatibility đã xác minh.

## 20. Roadmap và ưu tiên theo outcome

Dùng roadmap theo kết quả thay vì danh sách plugin muốn cài.

Ví dụ:

| Giai đoạn | Outcome | Hạng mục |
|---|---|---|
| Foundation | Developer tìm được service và owner | Catalog ingestion, identity, ownership policy |
| Self-service | Tạo service theo chuẩn | Software Templates, Git provider, CI baseline |
| Documentation | Tài liệu dễ tìm và đáng tin | TechDocs, docs-as-code, freshness |
| Operations | Hiểu service và tình trạng vận hành | Kubernetes/CI/CD/observability integrations |
| Governance | Chất lượng và quyền được kiểm soát | Catalog score, permission audit, lifecycle |
| Optimization | Giảm friction và chi phí | Search improvements, automation, usage analysis |

Ưu tiên dựa trên user pain, mức ảnh hưởng, số người hưởng lợi, effort, risk và dependency. Một tính năng có nhiều lượt xem nhưng không cải thiện journey có thể không nên đứng đầu roadmap.

## 21. Đo adoption và giá trị thực tế

Phân biệt vanity metrics với outcome metrics.

| Vanity metric | Outcome metric tốt hơn |
|---|---|
| Tổng số người đăng nhập | Tỷ lệ persona mục tiêu hoàn thành journey |
| Số plugin được cài | Tỷ lệ tác vụ quan trọng dùng integration thành công |
| Tổng số template | Tỷ lệ service mới được tạo theo golden path |
| Số trang TechDocs | Tỷ lệ service có tài liệu hữu ích và còn fresh |
| Tổng số entity | Tỷ lệ entity có owner và metadata chính xác |
| Page views | Thời gian hoàn thành task và số lần cần hỗ trợ |
| Số lần mở portal | Tỷ lệ self-service completion và giảm thao tác thủ công |

Một bộ metrics nên gồm:

- Activation: người dùng mới hoàn thành journey đầu tiên.
- Adoption: team/service sử dụng capability mục tiêu.
- Completion: task bắt đầu và hoàn tất.
- Time-to-value: thời gian từ yêu cầu đến kết quả.
- Quality: owner/docs/freshness coverage.
- Reliability: SLO và error budget.
- Support: ticket volume, repeat issue và time-to-resolution.
- Safety: policy violation, permission denial bất thường và secret finding.
- Cost: chi phí hạ tầng, provider API và vận hành.

Phân đoạn theo persona/domain/team nhưng tránh thu thập dữ liệu cá nhân không cần thiết hoặc dùng analytics để giám sát cá nhân. Dữ liệu đo lường nên phục vụ cải thiện sản phẩm và được quản trị theo privacy policy.

## 22. Feedback loop và product operating cadence

Một operating cadence gợi ý:

| Nhịp | Hoạt động | Kết quả |
|---|---|---|
| Hàng tuần | Triage support, incidents, integration health | Top issues và owner |
| Hai tuần | Review roadmap và delivery | Ưu tiên sprint/iteration |
| Hàng tháng | Catalog quality và adoption review | Remediation plan |
| Hàng tháng | SLO/error budget và cost review | Reliability/capacity actions |
| Hàng quý | Developer research và stakeholder review | Outcome và roadmap update |
| Hàng quý | Plugin/security/deprecation review | Risk register và lifecycle decisions |

Feedback cần được chuyển thành decision log: vấn đề, bằng chứng, lựa chọn, người quyết định, ngày xem lại và kết quả. Không để backlog feedback chỉ là danh sách ý kiến không có owner.

## 23. Deprecation và retirement policy

Portal sẽ có plugin, template, integration và field không còn phù hợp. Cần có quy trình kết thúc rõ ràng.

Trước khi deprecate:

- Xác định người dùng và dependency đang sử dụng.
- Nêu lý do và tác động.
- Chọn replacement hoặc migration path.
- Thông báo trước theo thời hạn đã thống nhất.
- Có hướng dẫn chuyển đổi và owner hỗ trợ.
- Đo migration progress.
- Chặn tạo mới trên capability cũ khi phù hợp.
- Thu hồi credential, permission và external resource sau khi ngừng.
- Lưu audit và xử lý dữ liệu theo retention policy.

Không xóa plugin hoặc template đang được dùng chỉ vì ít người truy cập trong một tháng. Kiểm tra criticality, seasonality và dependency trước quyết định.

## 24. Quản lý chi phí và năng lực vận hành

Portal có chi phí trực tiếp và gián tiếp:

- Compute cho frontend/backend và database.
- Storage cho TechDocs và artifact.
- Network, load balancer và observability ingestion.
- External provider API quota.
- Chi phí bảo trì plugin và nâng cấp dependency.
- Support, onboarding và incident response.
- Chi phí cơ hội của platform engineering.

Theo dõi cost per active team, cost per successful self-service task hoặc chi phí vận hành theo capability nếu dữ liệu đủ tin cậy. Không tối ưu chi phí bằng cách giảm reliability dưới mức developer cần hoặc cắt support của integration quan trọng.

Capacity planning phải tính tăng trưởng entity, số request, số plugin, TechDocs volume, Scaffolder task concurrency và số team onboard.

## 25. Governance review: mẫu scorecard hàng tháng

Scorecard tổng hợp giúp product owner và service owner ra quyết định.

| Dimension | Câu hỏi review | Bằng chứng |
|---|---|---|
| User outcomes | Journey nào cải thiện hoặc xấu đi? | Task completion, time-to-value, feedback |
| Catalog | Owner/docs/freshness có đạt target? | Quality report và remediation |
| Self-service | Template có tạo kết quả dùng được? | Completion/failure và generated repo checks |
| TechDocs | Tài liệu có fresh và truy cập được? | Publish freshness và read error |
| Reliability | SLO/error budget có đạt? | SLI dashboard và incident |
| Security | Permission và credential có đúng scope? | Access audit, security review |
| Plugins | Plugin nào thiếu owner hoặc sắp hết hỗ trợ? | Plugin inventory/lifecycle |
| Cost | Chi phí tăng ở đâu? | Infrastructure/provider/support cost |
| Roadmap | Outcome tiếp theo cần ưu tiên? | Research, decision log, dependency |

Mỗi finding phải có action, owner, due date và cách xác minh. Scorecard không phải báo cáo để trình bày số liệu; nó phải tạo ra quyết định và cải tiến.

## 26. Runbook vận hành developer portal như sản phẩm

**Bước 1 – Xác định sản phẩm**

- Xác nhận charter, personas và journeys.
- Ghi outcome và non-goals.
- Chỉ định product owner và service owner.

**Bước 2 – Thiết lập governance**

- Phân chia platform/domain ownership.
- Ban hành metadata và Catalog quality policy.
- Định nghĩa plugin/template lifecycle.
- Thiết lập permission và security review.

**Bước 3 – Vận hành dịch vụ**

- Thiết lập SLO, dashboards và alerts.
- Tạo support channel và escalation.
- Chuẩn bị incident/degraded-mode runbook.
- Quản lý release/upgrade và backup.

**Bước 4 – Đo kết quả**

- Thu thập journey completion và time-to-value.
- Đo Catalog quality và TechDocs freshness.
- Theo dõi plugin health và support burden.
- Đánh giá cost và capacity.

**Bước 5 – Cải tiến**

- Review feedback và incident.
- Chọn vấn đề có tác động lớn.
- Cập nhật roadmap và decision log.
- Deprecate capability không còn giá trị.
- Kiểm tra lại outcome sau thay đổi.

## 27. Bài thực hành: lập operating model cho một Backstage portal

Thực hiện với một portal lab hoặc một phạm vi platform giả lập.

### Phần A – Product charter

1. Chọn ba persona chính.
2. Mô tả ba developer journey quan trọng.
3. Viết vision, problem statement, outcome và non-goals.
4. Chỉ định product owner và service owner.
5. Chọn ba outcome metric có baseline và target.

### Phần B – Ownership và Catalog governance

1. Chọn một domain và năm Component mẫu.
2. Xác định source of truth cho owner, lifecycle, system và TechDocs.
3. Tạo metadata policy cho production component.
4. Phân loại entity thiếu owner, docs hoặc dependency.
5. Giao remediation owner và due date.
6. Định nghĩa vòng đời Active → Review → Deprecated → Archived.

### Phần C – Plugin và template lifecycle

1. Chọn một Software Template và hai plugin.
2. Ghi user problem và owner.
3. Đánh giá dependency, permission, data flow và support cost.
4. Xây lifecycle proposal → pilot → production → deprecation.
5. Định nghĩa success metric và rollback/disable plan.

### Phần D – SLO và support

1. Chọn ba SLI cho portal.
2. Đặt target SLO phù hợp với baseline giả lập.
3. Tạo dashboard cho Catalog, TechDocs và Scaffolder.
4. Viết support routing cho bốn loại sự cố.
5. Tạo một incident scenario và cách degrade plugin.

### Phần E – Adoption và roadmap

1. Xây scorecard gồm adoption, quality, reliability, security và cost.
2. Chọn một vanity metric và thay bằng outcome metric.
3. Lập roadmap ba giai đoạn.
4. Tổ chức monthly operating review giả lập.
5. Ghi decision log và action owner.

### Phiếu ghi nhận

| Nội dung | Kết quả cần ghi |
|---|---|
| Product charter | Vision, personas, problems, outcomes, non-goals |
| Ownership | Product/service/platform/domain owners và RACI |
| Catalog | Source of truth, quality policy, remediation |
| Templates/plugins | Owner, lifecycle, permission, support |
| TechDocs | Content owner, pipeline owner, freshness |
| Security | Identity, permission, secret, data flow |
| SLO | SLI, target, window, error budget |
| Support | Channel, triage, escalation, incident |
| Adoption | Activation, completion, time-to-value |
| Roadmap | Outcome, priority, dependency, owner |
| Review | Scorecard, decisions và due dates |

## 28. Tiêu chí hoàn thành

Người học hoàn thành bài khi chứng minh được:

- Giải thích được vì sao developer portal cần được vận hành như sản phẩm nội bộ.
- Có product charter với user, problem, outcome và non-goals.
- Mô tả developer personas và journeys có tiêu chí hoàn thành.
- Phân công product, service, platform, domain và plugin ownership.
- Có RACI với accountable owner rõ ràng.
- Có Catalog metadata policy, source of truth và remediation workflow.
- Quản lý lifecycle cho Software Templates, plugin và TechDocs.
- Có permission/security review cho capability mới.
- Có SLO, observability, support và incident process.
- Đo adoption bằng task completion, time-to-value và outcome metrics.
- Có roadmap và operating cadence dựa trên evidence.
- Có quy trình deprecation, migration và credential retirement.
- Có scorecard với action owner và cách xác minh kết quả.
- Hoàn thành lab operating model và trình bày được trade-off.

Developer portal tạo giá trị khi trở thành cách làm việc đáng tin cậy của các nhóm kỹ thuật. Điều đó đòi hỏi product ownership rõ ràng, Catalog có dữ liệu tốt, golden path được duy trì, plugin có người chịu trách nhiệm và dịch vụ có SLO/support. Khi adoption, chất lượng, reliability, security và cost được review theo một cadence có hành động cụ thể, Backstage có thể phát triển cùng tổ chức thay vì dừng lại ở một portal được triển khai xong rồi để tự vận hành.
