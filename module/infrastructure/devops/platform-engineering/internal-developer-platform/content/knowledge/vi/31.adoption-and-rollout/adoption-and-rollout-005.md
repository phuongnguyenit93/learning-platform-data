# Chuẩn bị tài liệu, ví dụ và hỗ trợ tiếp nhận người dùng mới

## 1. Vì sao onboarding cần tài liệu, ví dụ và hỗ trợ đi cùng nhau?

**Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những **lộ trình chuẩn (golden paths)**. Platform có thể có portal, service catalog, templates, self-service APIs, workflow automation, policy guardrails, CI/CD và observability. Tuy nhiên, developer mới không tự hiểu được platform chỉ vì các capability đã được triển khai.

Người dùng cần biết platform giải quyết công việc nào, ai đủ điều kiện sử dụng, bắt đầu từ đâu, cần chuẩn bị gì, kết quả sẽ xuất hiện ở đâu, cách xử lý lỗi và nơi nhận hỗ trợ. Nếu thiếu hướng dẫn, ví dụ hoặc support, developer dễ quay lại hỏi đồng nghiệp, mở ticket cho platform team hoặc copy cấu hình từ service cũ. Khi đó, platform có thể tự động hóa backend nhưng vẫn chưa tạo ra self-service thực sự.

Tài liệu cũng không thể đứng riêng như một kho wiki. Một quickstart cần dẫn tới một hành động có thể hoàn thành; example repository phải chạy được với supported versions; troubleshooting phải gắn với error codes và trạng thái operation; support channel phải có owner và cách escalation. Các thành phần này tạo thành một hệ thống enablement.

Ví dụ, developer mới muốn tạo HTTP service trên IDP. Họ cần tìm đúng golden path, hiểu yêu cầu về team ownership và naming, chọn template, tạo repository, triển khai staging, tìm endpoint/logs/metrics và biết cách yêu cầu hỗ trợ khi provisioning thất bại. Một trang “Platform overview” không đủ để dẫn họ qua hành trình đó. Cần có quickstart theo từng bước, example repo đã kiểm thử, reference cho các input, troubleshooting cho lỗi thường gặp và support path rõ ràng.

Bài **“Chuẩn bị tài liệu, ví dụ và hỗ trợ tiếp nhận người dùng mới”** thuộc chương **Triển khai áp dụng** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Bài học hướng dẫn xây dựng trải nghiệm onboarding có thể lặp lại: tổ chức thông tin, viết đúng loại tài liệu, tạo examples chạy được, quản lý docs-as-code, chuẩn bị support operations và đo hiệu quả tiếp nhận.

Sau bài học, người đọc có thể:

1. Xác định persona, mục tiêu và definition of done của onboarding.
2. Thiết kế information architecture để developer tìm được đúng hướng dẫn.
3. Phân biệt tutorial, how-to, reference và explanation.
4. Viết quickstart giúp người dùng hoàn thành một outcome thực tế.
5. Tạo example repositories, templates và sample configurations có thể chạy lại.
6. Quản lý tài liệu theo version, owner và release lifecycle.
7. Thiết kế support channels, triage, escalation và office hours.
8. Tích hợp tài liệu vào portal, catalog, CLI và workflow.
9. Đo time-to-first-success, self-service completion, support load và documentation quality.
10. Duy trì tài liệu và ví dụ khi API, templates và platform capabilities thay đổi.

> **Nguyên tắc:** Onboarding tốt giúp developer tự hoàn thành công việc đầu tiên, hiểu kết quả và biết cách xử lý bước tiếp theo. Tài liệu, examples và support phải cùng phản ánh một hành vi platform đã được kiểm chứng.

## 2. Onboarding là một journey có outcome

Onboarding không chỉ là gửi link tài liệu hoặc cấp tài khoản. Đó là chuỗi bước giúp một người dùng mới chuyển từ chưa biết platform sang tự hoàn thành một công việc có giá trị.

### 2.1. Các trạng thái onboarding

| Stage | Câu hỏi của developer | Kết quả mong đợi |
| --- | --- | --- |
| Discover | Platform giúp tôi việc gì? | Biết capability và trường hợp sử dụng |
| Understand | Tôi có đủ điều kiện không? | Hiểu eligibility, quyền và constraints |
| Prepare | Tôi cần account/tool gì? | Access và prerequisites sẵn sàng |
| First success | Tôi bắt đầu từ đâu? | Hoàn thành quickstart đầu tiên |
| Operate | Tôi theo dõi service thế nào? | Tìm endpoint, logs, metrics, owner |
| Recover | Khi lỗi thì làm gì? | Biết retry, rollback, troubleshooting và support |
| Continue | Tôi học capability tiếp theo ở đâu? | Tìm docs theo nhu cầu và maturity |

### 2.2. Define first meaningful outcome

Outcome đầu tiên nên là công việc developer thực sự cần, chẳng hạn:
- Tạo service từ supported template.
- Đăng ký service vào catalog với owner đúng.
- Deploy một phiên bản lên staging.
- Tạo preview environment cho pull request.
- Onboard service hiện có vào observability.

“Đăng nhập portal thành công” là activation event, chưa phải first meaningful outcome.

### 2.3. Onboarding có thể khác theo persona

Developer mới vào tổ chức cần account, team membership, repository access và quickstart. Developer đã quen toolchain nhưng mới dùng IDP cần hiểu portal/API, golden paths và policy. Team lead cần ownership, lifecycle và support boundaries. Platform operator cần runbook, diagnostics và escalation.

### 2.4. Đừng ép mọi người học toàn bộ platform

Một developer tạo service không cần đọc hết kiến trúc control plane. Tài liệu nên progressive disclosure: hướng dẫn tối thiểu cho task hiện tại, giải thích thêm khi cần và reference đầy đủ cho người cần chi tiết.

## 3. Xác định persona và nhu cầu thông tin

Tài liệu hiệu quả trả lời câu hỏi đúng ở đúng thời điểm. Bắt đầu bằng việc hiểu người dùng, không bắt đầu bằng danh sách trang cần viết.

### 3.1. Persona chính

| Persona | Nhu cầu onboarding |
| --- | --- |
| New developer | Access, terminology, first service, basic troubleshooting |
| Experienced developer new to IDP | Golden paths, API/CLI, migration from existing workflow |
| Tech lead | Team ownership, service standards, policy and lifecycle |
| Service owner | Runtime, SLO, cost, incidents, dependency responsibilities |
| Platform operator | Architecture, runbooks, diagnostics, recovery |
| Security reviewer | Identity, policy, evidence, exceptions and audit |
| Developer champion | Enablement material, demo, known issues and feedback path |

### 3.2. Phân biệt nhu cầu theo thời điểm

- Trước khi bắt đầu: platform overview, eligibility, access prerequisites.
- Trong lúc làm: quickstart, inline help, examples, validation messages.
- Khi hoàn tất: next steps, operational checklist, links.
- Khi gặp lỗi: troubleshooting, status page, support.
- Khi cần tùy biến: reference, architecture explanation, extension guide.

### 3.3. Interview và task observation

Hỏi developer mới:
- Bạn đang cố hoàn thành công việc nào?
- Bạn tìm tài liệu từ đâu?
- Từ nào hoặc khái niệm nào chưa rõ?
- Bạn cần biết gì trước khi bắt đầu?
- Bước nào bạn phải hỏi người khác?
- Bạn biết đã thành công bằng cách nào?
- Khi lỗi, bạn tìm được hướng xử lý không?

Cho họ thực hiện một task với tài liệu hiện tại và quan sát. Không hướng dẫn ngay khi họ gặp khó; ghi lại nơi họ dừng hoặc diễn giải sai.

### 3.4. Glossary và mental model

IDP thường có thuật ngữ như service, component, system, resource, environment, template, golden path, operation, owner và tenant. Định nghĩa một lần theo cách platform sử dụng. Nếu một từ khác nghĩa với tool gốc, giải thích mapping để tránh hiểu nhầm.

### 3.5. Không xây persona bằng giả định

Dùng evidence từ phỏng vấn, analytics và support tickets. Persona là công cụ để hiểu nhu cầu, không phải nhãn cố định cho từng cá nhân.

## 4. Thiết kế information architecture cho tài liệu IDP

Developer cần tìm tài liệu theo công việc hoặc câu hỏi, không phải biết cấu trúc team nội bộ.

### 4.1. Nhóm nội dung theo nhiệm vụ

Một cấu trúc tham khảo:

- **Start here:** IDP là gì, eligibility, access, first steps.
- **Create:** service templates, repository, environments, resources.
- **Deploy:** CI/CD, approvals, rollout, rollback.
- **Operate:** logs, metrics, traces, SLO, incidents.
- **Govern:** ownership, policy, security, cost, lifecycle.
- **Integrate:** APIs, CLI, GitOps, existing toolchain.
- **Troubleshoot:** errors, known issues, support.
- **Reference:** schemas, API, CLI flags, policy fields.
- **Concepts:** architecture, control plane, golden paths, tenancy.

### 4.2. Navigation theo task

Một developer muốn tạo service nên thấy “Create a service” trước; không phải đi qua trang tổ chức nội bộ “Platform Engineering / Kubernetes / Provisioning / Templates”. Có thể cung cấp nhiều entry points nhưng cùng trỏ tới canonical documentation.

### 4.3. Landing page

Landing page nên trả lời:
- Platform dành cho ai?
- Công việc nào được hỗ trợ?
- Tôi bắt đầu ở đâu?
- Có những golden paths nào?
- Điều kiện và giới hạn là gì?
- Tài liệu/training/support nằm ở đâu?
- Platform status/known issues ở đâu?

### 4.4. Taxonomy và metadata

Mỗi trang nên có:
- Title theo task hoặc concept.
- Persona/audience.
- Capability/product area.
- Supported platform versions.
- Prerequisites.
- Owner.
- Last reviewed.
- Related pages.
- Status: draft, supported, deprecated, archived.

### 4.5. Search và cross-linking

Dùng từ mà developer thường tìm: “tạo service”, “namespace”, “deploy staging”, “permission denied”. Từ đồng nghĩa và tên tool cũ có thể được thêm vào metadata. Trang nên link tới prerequisites, next steps, reference và troubleshooting liên quan.

### 4.6. Tránh nhiều trang canonical

Nếu portal, wiki và repository đều có bản hướng dẫn riêng, chúng sẽ lệch nhau. Chọn một source of truth, các nơi khác hiển thị hoặc link tới bản canonical. Nếu cần nội dung nhúng, tự động build/publish từ cùng nguồn.

## 5. Chọn đúng loại tài liệu: tutorial, how-to, reference, explanation

Mỗi loại tài liệu có mục tiêu khác nhau. Trộn chúng vào một trang dài khiến người mới khó bắt đầu và người có kinh nghiệm khó tra cứu.

| Type | Mục tiêu | Cấu trúc | Ví dụ |
| --- | --- | --- | --- |
| Tutorial | Dạy bằng cách làm một task có hướng dẫn | Steps, expected result, verification | Tạo service đầu tiên |
| How-to | Giải quyết một nhiệm vụ cụ thể | Preconditions, procedure, outcome | Thêm database vào service |
| Reference | Mô tả chính xác API/schema/options | Fields, types, defaults, errors | Self-service API reference |
| Explanation | Giúp hiểu concept và lý do | Context, model, trade-offs | Golden path và policy model |

### 5.1. Tutorial

Tutorial dẫn người dùng qua một hành trình có kiểm soát. Nó nên có kết quả nhìn thấy được và không giả định người học đã biết quá nhiều.

### 5.2. How-to guide

How-to giả định người đọc biết mình muốn làm gì. Ví dụ “Rotate workload credential” hoặc “Rollback deployment”. Tập trung vào thao tác và điều kiện an toàn.

### 5.3. Reference

Reference cần chính xác, đầy đủ và có thể tra cứu. Không chèn quá nhiều narrative. Mô tả default, required/optional, allowed values, permission, side effects và error codes.

### 5.4. Explanation

Explanation trả lời “vì sao”. Ví dụ vì sao service cần owner, vì sao operation bất đồng bộ, vì sao IDP không thay source of truth của Git provider. Nó giúp người dùng ra quyết định đúng trong tình huống mới.

### 5.5. Link giữa các loại

Tutorial nên link tới reference cho fields và how-to cho bước tiếp theo. How-to link tới explanation khi có trade-off. Reference link tới examples. Đừng bắt một trang làm tất cả.

## 6. Viết quickstart để người dùng đạt first success

Quickstart thường là tài liệu quan trọng nhất trong onboarding. Nó cần giúp developer từ trạng thái chưa chuẩn bị tới outcome đầu tiên với ít bước không cần thiết.

### 6.1. Cấu trúc quickstart

1. Mục tiêu và kết quả sẽ có.
2. Ai có thể làm theo.
3. Prerequisites và access.
4. Thời gian ước lượng đã được kiểm chứng.
5. Các bước tuần tự.
6. Expected output cho từng bước quan trọng.
7. Verification cuối cùng.
8. Cleanup hoặc lifecycle.
9. Next steps.
10. Troubleshooting và support link.

### 6.2. Bước phải có expected result

Không chỉ nói “chạy lệnh này”. Nêu output hoặc trạng thái cần thấy, nơi kiểm tra và ý nghĩa khi kết quả khác.

### 6.3. Thời gian phải đo thực tế

Nếu quickstart nói 10 phút nhưng người mới mất 90 phút vì access approval, niềm tin giảm. Đo thời gian trên nhiều người mới và nêu rõ phần nào phụ thuộc approval hoặc môi trường.

### 6.4. Dùng safe defaults

Quickstart nên dùng staging/test resources, quota giới hạn, sample data và cleanup. Không yêu cầu người học chạy destructive command hoặc cấp quyền admin để hoàn thành.

### 6.5. Verification là bắt buộc

Ví dụ, sau deploy:
- Operation status là SUCCEEDED.
- Deployment revision khớp commit.
- Runtime health đạt.
- Endpoint trả response mong đợi.
- Logs/metrics hiển thị.
- Service catalog có owner.

### 6.6. Cleanup và cost

Nêu resource nào tồn tại sau tutorial, cách xóa hoặc TTL, ai chịu cost và dữ liệu nào cần giữ. Không để quickstart tạo resource tồn tại vô hạn.

## 7. Hướng dẫn theo role và learning paths

Một learning path giúp người dùng học vừa đủ theo trách nhiệm.

### 7.1. Path cho developer mới

1. Hiểu IDP và supported capabilities.
2. Xác nhận team membership và access.
3. Tạo service từ template.
4. Deploy staging.
5. Tìm endpoint, logs và metrics.
6. Hiểu owner, cost và lifecycle.
7. Biết cách troubleshoot và xin hỗ trợ.

### 7.2. Path cho team lead/service owner

1. Đăng ký team/service ownership.
2. Chọn golden path phù hợp.
3. Xác nhận criticality và data classification.
4. Xem policy/approval requirements.
5. Thiết lập on-call, runbook và SLO.
6. Theo dõi cost/resource lifecycle.
7. Quản lý owner transfer và deprecation.

### 7.3. Path cho platform operator

1. Hiểu architecture và dependencies.
2. Tra operation IDs và correlation.
3. Dùng dashboard và alerts.
4. Xử lý queue/provider failures.
5. Reconcile partial operations.
6. Thực hiện rollback/recovery.
7. Quản lý integration credentials và release.

### 7.4. Path cho security reviewer

1. Identity và trust model.
2. Policy controls và evidence.
3. Exception lifecycle.
4. Artifact provenance và secrets.
5. Audit trail.
6. Findings/remediation ownership.
7. Incident escalation.

### 7.5. Modular learning

Không cần yêu cầu mọi developer hoàn thành mọi path. Mỗi path có prerequisites, outcomes và thời lượng đã kiểm chứng. Có thể chia thành micro-lessons ngắn gắn với lúc developer cần làm task.

## 8. Prerequisites, access và first-day readiness

Nhiều onboarding thất bại trước khi người dùng mở được quickstart.

### 8.1. Prerequisites checklist

Tùy platform:
- Account/SSO hoạt động.
- Thành viên đúng team/group.
- Repository access.
- CLI/tool version hỗ trợ.
- Network/VPN nếu cần.
- Workload identity hoặc role được cấp theo policy.
- Environment/quota sẵn sàng.
- Approval đã hoàn tất.
- Support channel đã biết.

### 8.2. Preflight checker

Có thể cung cấp lệnh hoặc portal check:
- Authentication.
- Authorization scopes.
- CLI version.
- Required project/team membership.
- API reachability.
- Quota/eligibility.
- Template availability.

Checker chỉ đọc hoặc thực hiện safe validation. Không tự cấp quyền hoặc tạo resource khi developer chỉ chạy preflight.

### 8.3. Access denial guidance

Thông báo cần chỉ rõ permission nào thiếu, resource scope, ai approve và nơi gửi request. Không yêu cầu developer đoán group hoặc tự xin admin quyền rộng.

### 8.4. Environment consistency

Ghi rõ OS/shell, CLI versions, network requirements và supported browser. Nếu commands khác giữa PowerShell, Bash và zsh, cung cấp biến thể hoặc dùng cross-platform tooling.

### 8.5. First-day path

Người mới cần biết:
- Nơi tìm platform.
- Cách xác thực.
- Cách tìm team/service.
- Quickstart nào phù hợp.
- Nơi xem trạng thái.
- Kênh support và giờ hỗ trợ.

## 9. Example repositories và sample projects

Examples biến documentation thành thứ có thể chạy, kiểm thử và sao chép có chủ đích.

### 9.1. Example cần đại diện cho supported path

Một sample service có thể gồm:
- Minimal application.
- Build/test pipeline.
- Health/readiness endpoints.
- Container configuration.
- Deployment manifest/Helm chart.
- Resource requests/limits.
- Workload identity example.
- Logging/metrics instrumentation.
- Ownership metadata.
- Runbook và README.

### 9.2. Minimal nhưng không phi thực tế

Example quá nhỏ có thể không thể hiện cách platform thực sự hoạt động; example quá phức tạp khiến người mới không biết phần nào quan trọng. Chọn một happy path nhỏ với đủ security, observability và lifecycle.

### 9.3. Cấu trúc repository mẫu

~~~text
sample-http-service/
  README.md
  service.yaml
  catalog-info.yaml
  src/
  tests/
  Dockerfile
  deploy/
    base/
    overlays/
      staging/
  .github/
    workflows/
      ci.yml
  docs/
    runbook.md
    architecture.md
~~~

Tên file và cấu trúc phụ thuộc toolchain thực tế. Example phải khớp template/golden path được hỗ trợ.

### 9.4. Annotate những phần cần thay

Đánh dấu:
- Service name.
- Owner/team.
- Environment.
- Resource profile.
- Secret references.
- Endpoint/health path.
- Observability labels.

Tránh dùng placeholder dễ bị copy nguyên vào production.

### 9.5. Example và template phải có cùng contract

Nếu example dùng field khác template, developer sẽ học sai mental model. Tốt nhất generate example từ template hoặc chạy cùng validation suite.

### 9.6. Không chứa secrets hoặc production identifiers

Dùng dummy values, test domains và synthetic data. Secret scanner phải chạy trên example repositories.

## 10. Runnable examples và reproducibility

Một code block nhìn đúng chưa chắc chạy được. Runnable examples cần môi trường, version và verification rõ.

### 10.1. Pin versions

Ghi:
- CLI/platform API version.
- Runtime/language version.
- Base image digest hoặc supported tag policy.
- Provider plugin version.
- Template version.
- Required permissions.

Không dùng “latest” nếu version change có thể làm tutorial hỏng.

### 10.2. Reproducible setup

Có thể dùng devcontainer, containerized toolchain, Makefile hoặc script preflight để giảm khác biệt môi trường. Scripts phải review, có source và không tải/chạy nội dung không xác minh.

### 10.3. Test examples automatically

CI có thể:
- Lint Markdown.
- Validate YAML/JSON.
- Run unit/integration tests.
- Build container.
- Validate policy.
- Deploy vào ephemeral environment.
- Verify endpoint/health.
- Cleanup resources.

### 10.4. Idempotent setup và cleanup

Chạy lại setup không tạo duplicate resources. Cleanup chỉ xóa resource do example sở hữu, kiểm tra environment và yêu cầu confirmation cho destructive actions.

### 10.5. Expected output

Mỗi command quan trọng nên có output rút gọn hoặc trạng thái expected. Không cần chép log dài; tập trung vào dấu hiệu xác nhận thành công và lỗi thường gặp.

### 10.6. Verify examples on clean environment

Test từ môi trường sạch theo lịch hoặc khi dependency thay đổi. “Works on maintainer laptop” không đủ để tuyên bố reproducible.

## 11. CLI/API examples và command safety

IDP thường cung cấp portal, CLI và APIs. Tài liệu cần thể hiện cách dùng đúng, quyền và side effects.

### 11.1. Command example

~~~bash
# Kiểm tra identity và quyền trước
idp auth status

# Liệt kê template được hỗ trợ
idp template list

# Tạo service trong môi trường staging
idp service create \
  --name checkout-api \
  --template http-service \
  --environment staging

# Theo dõi operation tới khi hoàn tất
idp operation get <operation-id>
~~~

Đây là ví dụ minh họa; thay command và flags theo CLI thực tế của platform. Không giả định lệnh tồn tại nếu chưa được kiểm chứng.

### 11.2. Giải thích side effects

Nêu command nào chỉ đọc, command nào tạo resource, command nào thay đổi production và command nào xóa dữ liệu. Dùng dry-run khi có hỗ trợ.

### 11.3. Không hardcode credentials

Không đưa access tokens, kubeconfig, passwords hoặc cloud keys vào examples. Dùng SSO/workload identity và secret manager references.

### 11.4. API examples

Mô tả authentication, scopes, request schema, idempotency key, async operation response, status polling, error codes và rate limits. Không đưa token thật vào curl command.

### 11.5. PowerShell và shell portability

Nếu người dùng trên Windows, cung cấp PowerShell syntax khi Bash line continuation hoặc environment variables không tương thích. Nêu rõ shell đã kiểm thử.

### 11.6. Version compatibility

Đánh dấu ví dụ tương ứng API/CLI version nào. Khi behavior thay đổi, update examples và compatibility notes cùng release.

## 12. Troubleshooting docs theo symptom và error code

Troubleshooting cần giúp developer tự phân loại lỗi và thu thập thông tin hữu ích trước khi mở support ticket.

### 12.1. Cấu trúc troubleshooting entry

- Symptom: người dùng nhìn thấy gì?
- Likely cause: nguyên nhân phổ biến.
- How to verify: lệnh hoặc trạng thái cần kiểm tra.
- Resolution: cách xử lý an toàn.
- Escalation: khi nào cần support.
- Evidence to attach: operation ID, correlation ID, timestamp, sanitized error.

### 12.2. Ví dụ

| Symptom | Kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Template không xuất hiện | Eligibility, team membership, template status | Xác nhận access và supported profile |
| Permission denied | Principal, scope, target resource | Gửi access request tới owner đúng |
| Provisioning pending lâu | Operation status, queue age, provider health | Không submit duplicate; tra operation ID |
| Quota exceeded | Current usage và quota scope | Cleanup resource không dùng hoặc xin quota review |
| Deployment unhealthy | Revision, events, health checks, logs | Dùng runbook của service/runtime |
| Catalog owner missing | Team directory và ownership record | Yêu cầu owner verification |
| Metrics không xuất hiện | Instrumentation, labels, scrape target | Kiểm tra telemetry guide |

### 12.3. Error code phải ổn định

Docs nên dùng stable error code từ API/CLI. Message có thể thay đổi, nhưng code giúp search và triage nhất quán.

### 12.4. Tránh khuyên retry mù quáng

Nếu operation có side effects, retry có thể tạo duplicate. Hướng dẫn kiểm tra operation state và idempotency trước.

### 12.5. Known issues

Trang known issues nên có affected versions, symptom, workaround, owner, status và next update. Đừng để workaround cũ tồn tại mà không có expiry/review.

## 13. Quickstart mẫu: tạo service đầu tiên

Một quickstart tốt nên có thể được kiểm thử bởi developer mới từ đầu đến cuối. Ví dụ sau mô tả cấu trúc nội dung, không khẳng định tên lệnh/API là triển khai thực tế.

### 13.1. Mục tiêu

Tạo một HTTP service mẫu từ golden path, đăng ký owner, deploy lên staging và tìm endpoint/logs.

### 13.2. Prerequisites

- SSO account và membership trong team.
- Quyền tạo service theo policy.
- IDP CLI version được hỗ trợ hoặc portal access.
- Staging environment có quota.
- Repository provider access.

### 13.3. Các bước

1. Xác nhận account/team access.
2. Chọn profile http-service.
3. Nhập service name và owner team.
4. Review metadata, resource profile và policy summary.
5. Submit request và lưu operation ID.
6. Theo dõi repository/catalog/provisioning steps.
7. Chờ deployment healthy.
8. Mở endpoint và kiểm tra response.
9. Mở logs, metrics và runbook.
10. Xác nhận service owner và lifecycle.

### 13.4. Expected result

- Repository tồn tại trong project/group được chỉ định.
- Catalog record có stable service ID và owner.
- Staging resource có labels/identity đúng.
- Deployment revision khớp source revision.
- Health check đạt.
- Endpoint trả response dự kiến.
- Logs/metrics có service identity.
- Runbook và support contact truy cập được.

### 13.5. Nếu thất bại

Không submit request mới ngay. Tra operation ID, xem bước lỗi, đọc error code và xác định retryability. Nếu có partial resources, làm theo recovery guide hoặc mở support ticket với sanitized evidence.

### 13.6. Sau quickstart

Đọc how-to thêm database, update template configuration, rollback deployment và onboard existing service. Nếu sample service chỉ để học, cleanup theo lifecycle guide.

## 14. Tutorials và workshop có hướng dẫn

Không phải mọi kỹ năng đều học tốt qua tài liệu đọc. Một số nội dung cần workshop hoặc pairing.

### 14.1. Workshop goals

- Hiểu developer journey.
- Hoàn thành một task có outcome.
- Biết cách xử lý lỗi phổ biến.
- Thấy được policy/ownership defaults.
- Biết nơi tìm tài liệu sau buổi học.

### 14.2. Workshop structure

1. Context và use case.
2. Demo ngắn.
3. Developer tự làm theo quickstart.
4. Thử một lỗi có kiểm soát.
5. Tìm logs/status/support.
6. Q&A và feedback.
7. Next steps.

### 14.3. Hands-on environment

Dùng sandbox có quota/TTL, data giả lập và permissions giới hạn. Mỗi người có namespace hoặc tenant test riêng khi cần isolation.

### 14.4. Workshop facilitator guide

Hướng dẫn người dẫn:
- Prerequisites.
- Timing.
- Expected outputs.
- Common blockers.
- Demo reset.
- Support escalation.
- Cleanup.
- Feedback collection.

### 14.5. Recording không thay thế tài liệu

Video giúp minh họa nhưng nhanh lỗi thời khi UI thay đổi. Kèm transcript, timestamps, canonical docs và release/version context.

### 14.6. Train the trainer

Champion hoặc team lead có thể hướng dẫn đồng nghiệp. Cung cấp facilitator kit và cập nhật nội dung để họ không phải tự tạo bản sao.

## 15. Tích hợp tài liệu vào nơi developer làm việc

Tài liệu hiệu quả xuất hiện đúng thời điểm trong portal, catalog, CLI và workflow.

### 15.1. Portal context links

Trang template nên link tới:
- Tutorial tạo service.
- Required inputs/reference.
- Supported runtime versions.
- Policy/approval explanation.
- Troubleshooting.
- Example repository.
- Owner/support.

### 15.2. Inline help

Giải thích field khó ngay cạnh input. Ví dụ “Owner team” link tới cách tìm team ID và lý do owner cần cho incident/cost. Tránh tooltip dài thay cho docs chính.

### 15.3. CLI help

Lệnh help cần mô tả flags, defaults, examples và links tới docs. Error output nên link theo error code hoặc support reference.

### 15.4. Catalog integration

Service catalog có thể hiển thị quickstart, runbook, ownership guide, lifecycle guide và docs health. Link phải được kiểm tra để tránh dead links.

### 15.5. Workflow contextual guidance

Khi provisioning thất bại, portal có thể link đúng troubleshooting entry dựa trên error code. Khi approval pending, hiển thị approver/expected next action và link giải thích policy.

### 15.6. Một nguồn, nhiều surfaces

Generate portal pages, CLI docs và static site từ canonical docs khi có thể. Tránh copy-paste nội dung vào nhiều nơi.

## 16. Docs-as-code và workflow đóng góp

Quản lý tài liệu như code giúp nội dung có version history, review, tests và release process. Điều này đặc biệt quan trọng với IDP vì docs gắn chặt với API, templates, policies và tool versions.

### 16.1. Lưu tài liệu cùng code khi có liên hệ chặt

Quickstart, API reference, template instructions và examples có thể nằm cùng repository hoặc trong docs repository riêng. Chọn cấu trúc dựa trên ownership và release cadence. Nếu API thay đổi thường xuyên, docs gần source code giúp reviewer thấy impact cùng pull request.

### 16.2. Pull request workflow

Một thay đổi tài liệu nên có:
- Problem hoặc user question.
- Trang và persona bị ảnh hưởng.
- Screenshots/examples đã cập nhật nếu có.
- Owner review.
- Link tới implementation/release khi phù hợp.
- Validation results.
- Migration/deprecation note nếu breaking.

### 16.3. Review theo mức rủi ro

- Typo/link fix: review nhẹ.
- Quickstart/CLI command: review từ technical owner.
- Security/access instructions: security owner review.
- Production runbook: service/platform operations review.
- API/schema reference: API owner review.
- Policy guidance: policy owner review.

### 16.4. Automated checks

CI có thể chạy:
- Markdown lint.
- Link checker.
- Spell/style checks.
- YAML/JSON schema validation.
- Code block language checks.
- Example repository tests.
- OpenAPI/reference generation.
- Screenshot/link checks nếu có tooling.
- Required metadata validation.

### 16.5. Preview trước publish

Pull request preview giúp reviewer và design partners xem navigation, formatting, code examples và cross-links trước khi merge.

### 16.6. Docs release cùng platform

Nếu một release đổi API, template, CLI hoặc error codes, release checklist cần có docs update. Breaking change chưa có migration guide hoặc deprecation notice thì chưa sẵn sàng phát hành.

## 17. Versioning và compatibility của tài liệu

Developer có thể đang dùng nhiều phiên bản CLI, template hoặc API. Tài liệu phải giúp họ biết hướng dẫn nào áp dụng.

### 17.1. Version context

Mỗi trang có thể khai báo:
- Platform release/channel.
- API version.
- CLI version.
- Template version.
- Runtime/provider version.
- Last validated date.

Không cần nhân bản mọi trang cho từng version nếu behavior không khác. Chỉ version khi instructions hoặc semantics thực sự khác.

### 17.2. Current và previous versions

Giữ current docs làm mặc định; hỗ trợ version cũ trong compatibility window đã công bố. Link phải cho biết trang thuộc version nào để tránh developer áp dụng lệnh mới vào CLI cũ.

### 17.3. Deprecation notice

Một notice cần nêu:
- Feature/command/template bị deprecate.
- Version bắt đầu deprecate.
- Ngày ngừng hỗ trợ dự kiến.
- Replacement path.
- Migration steps.
- Exception/support contact.

### 17.4. Breaking change

Khi API field, CLI flag hoặc template schema thay đổi:
- Update reference.
- Update examples.
- Update quickstart nếu affected.
- Add migration guide.
- Update troubleshooting.
- Test old/new behavior trong compatibility window.
- Notify affected users.

### 17.5. Avoid version drift

Không để docs ghi version “latest” trong khi CI test chỉ chạy một version. Nêu rõ supported range và cách kiểm tra local version.

## 18. Ownership và lifecycle của documentation

Tài liệu không tự cập nhật. Mỗi trang cần một owner có quyền xác nhận behavior.

### 18.1. Documentation owner

Owner chịu trách nhiệm:
- Correctness và completeness.
- Version compatibility.
- Review cadence.
- Broken links.
- Examples validity.
- User feedback.
- Deprecation/archive.

### 18.2. Technical owner và editorial owner

Technical owner xác minh behavior/API/commands. Editorial owner giữ cấu trúc, clarity, terminology và consistency. Một người có thể giữ cả hai vai trò ở trang nhỏ, nhưng responsibility phải rõ.

### 18.3. Review triggers

Không chỉ review theo lịch. Cần trigger khi:
- API/CLI/template thay đổi.
- Policy hoặc approval flow đổi.
- Provider integration thay đổi.
- Error code mới.
- Incident phát hiện docs sai.
- Team/owner/support channel đổi.
- Tool bị deprecate.
- User feedback lặp lại.

### 18.4. Freshness metadata

Hiển thị owner, last reviewed và applicable version. Một trang lâu chưa review không nhất thiết sai, nhưng cần được đánh dấu để tránh tạo niềm tin giả.

### 18.5. Archive thay vì xóa lịch sử

Trang cũ có thể cần cho audit hoặc users trên legacy version. Đánh dấu archived/deprecated, link tới replacement và chặn nó xuất hiện như current guidance.

### 18.6. Vòng đời tài liệu

~~~mermaid
flowchart TD
    Change["Platform/API/template change"] --> Impact["Identify affected docs and examples"]
    Impact --> Owner["Assign documentation and technical owners"]
    Owner --> Edit["Update canonical source"]
    Edit --> Review["Review behavior, clarity and security"]
    Review --> Test["Run link, schema and example tests"]
    Test --> Pass{"Validation passes?"}
    Pass -->|No| Edit
    Pass -->|Yes| Publish["Publish with version and review metadata"]
    Publish --> Monitor["Collect search, support and task feedback"]
    Monitor --> ReviewDue{"New change or review trigger?"}
    ReviewDue -->|Yes| Impact
    ReviewDue -->|No| Archive["Deprecate/archive when lifecycle ends"]
~~~

## 19. Writing style, accessibility và localization

Tài liệu cần dễ đọc cho người có nền tảng và môi trường làm việc khác nhau.

### 19.1. Viết theo task, câu ngắn và chủ động

- Dùng động từ cụ thể.
- Một bước có một hành động chính.
- Giải thích acronym khi xuất hiện lần đầu.
- Tránh jargon nội bộ nếu developer không cần biết.
- Nêu expected result và next action.
- Dùng cùng thuật ngữ giữa portal, CLI và docs.

### 19.2. Heading và scanability

Heading nên mô tả câu hỏi hoặc task. Dùng list cho steps và checklist, table cho so sánh, code block cho commands/configuration. Không tạo trang dài chỉ có paragraph liên tục.

### 19.3. Accessibility

- Không chỉ dùng màu để biểu diễn trạng thái.
- Ảnh/sơ đồ có alt text hoặc mô tả.
- Heading theo hierarchy hợp lý.
- Link text có nghĩa, tránh “click here”.
- Code block có language.
- Bảng có header rõ và không quá rộng khi có thể.
- Video có captions/transcript.
- Tài liệu hoạt động được với keyboard/screen reader ở mức giao diện hỗ trợ.

### 19.4. Localization

Nếu platform phục vụ teams đa ngôn ngữ, xác định canonical language và quy trình dịch. Technical identifiers, commands và API fields giữ nguyên; prose có thể được dịch. Không để bản dịch làm thay đổi semantics của policy hoặc command.

### 19.5. Translation freshness

Bản dịch cần version/source reference và trạng thái đồng bộ. Khi bản gốc thay đổi, đánh dấu bản dịch cần review. Không để bản dịch cũ xuất hiện như hướng dẫn current.

### 19.6. Inclusive examples

Dùng tên service/team trung tính, dữ liệu giả lập và ví dụ không chứa thông tin nhạy cảm. Tránh giả định tất cả developers dùng cùng OS, shell hoặc cloud account.

## 20. Support model cho người dùng IDP mới

Support là một phần của sản phẩm. Developer cần biết nơi hỏi và platform team cần biết cách phân loại để giải quyết đúng nơi.

### 20.1. Support tiers

| Tier | Kênh/owner | Phạm vi |
| --- | --- | --- |
| Self-service | Docs, portal help, CLI help | Câu hỏi phổ biến và thao tác chuẩn |
| Community/team support | Team channel, champions | Kinh nghiệm và câu hỏi workflow |
| Platform support | Helpdesk/issue queue | API, template, provisioning, access |
| Capability owner | CI, catalog, identity, runtime teams | Lỗi thuộc hệ thống chuyên trách |
| Incident/on-call | Incident process | Production impact hoặc security incident |

### 20.2. Một cửa vào, định tuyến đúng owner

Có thể dùng một support portal/channel để developer không phải đoán team. Ticket cần được route theo service, capability, error code và severity. Không để request nằm trong queue không owner.

### 20.3. Support boundaries

Nêu rõ:
- Platform team hỗ trợ IDP control plane, templates và integrations.
- Service team chịu trách nhiệm application code và runtime behavior.
- Shared capability owners chịu trách nhiệm hệ thống chuyên trách.
- Security team xử lý policy exception và security incidents theo authority.
- Developer/team lead chịu trách nhiệm metadata và ownership của service.

### 20.4. Support hours và response expectations

Công bố giờ hỗ trợ, response target theo severity và cách gọi on-call. Không hứa 24/7 nếu chưa có rota, monitoring và incident process.

### 20.5. Ticket template

Một support request nên có:
- Service ID/team.
- Journey/operation ID.
- Timestamp và timezone.
- Error code và sanitized message.
- Environment/region.
- Expected vs actual behavior.
- Recent change.
- Steps đã thử.
- Impact/severity.
- Links tới logs/runbook nếu được phép.

Không yêu cầu đính kèm token, secret, customer payload hoặc full production logs không được sanitize.

## 21. Triage, escalation và incident handling

Support hiệu quả cần phân biệt câu hỏi, lỗi sản phẩm, policy denial và sự cố dependency.

### 21.1. Triage categories

- How-to: hướng dẫn hoặc docs gap.
- Access: identity/group/permission.
- Product bug: behavior khác contract.
- Provisioning: workflow/provider failure.
- Policy: denied/exception/evidence.
- Dependency: Git, CI, registry, cloud, observability.
- Incident: service/platform impact.
- Feature request: capability chưa hỗ trợ.

### 21.2. Severity

Một model đơn giản:
- Sev 1: production-wide hoặc security incident nghiêm trọng.
- Sev 2: nhiều teams hoặc critical journey bị block, chưa có workaround.
- Sev 3: một team/user bị ảnh hưởng, có workaround.
- Sev 4: câu hỏi, docs issue hoặc enhancement.

Severity policy phải khớp incident management của tổ chức; không để ticket thường bypass incident process.

### 21.3. Escalation path

~~~mermaid
flowchart TD
    User["Developer needs help"] --> Intake["Single support entry point"]
    Intake --> Classify["Classify type and severity"]
    Classify --> Docs["How-to / documentation"]
    Classify --> Access["Identity and access owner"]
    Classify --> Platform["IDP platform support"]
    Classify --> Capability["Capability/tool owner"]
    Classify --> Incident["Incident commander / on-call"]
    Docs --> Close["Resolution and knowledge update"]
    Access --> Close
    Platform --> Close
    Capability --> Close
    Incident --> Review["Post-incident review"]
    Review --> Close
    Close --> Feedback["Update docs, examples and product backlog"]
~~~

### 21.4. Escalation data

Chuyển tiếp cần giữ operation ID, service ID, correlation ID, impact và actions đã thử. Không bắt developer kể lại từ đầu mỗi khi ticket đổi owner.

### 21.5. Incident communication

Nêu affected capability, user impact, workaround, next update và owner. Sau incident, cập nhật known issues, troubleshooting và runbook. Nếu docs sai góp phần gây incident, tạo corrective action.

### 21.6. Knowledge base từ support

Các câu hỏi lặp lại cần trở thành docs hoặc inline help. Nhưng không tự động copy mọi ticket vào knowledge base; cần sanitize, verify và gán owner.

## 22. Office hours, champions và community support

Không phải mọi câu hỏi đều cần ticket. Một số vấn đề được giải quyết nhanh qua office hours hoặc community channel.

### 22.1. Office hours

Có thể tổ chức định kỳ:
- Hỏi đáp về golden paths.
- Pairing với first service.
- Troubleshooting.
- Review template/policy.
- Hướng dẫn migrate workflow hiện tại.
- Feedback về docs và portal.

### 22.2. Chuẩn bị office hours

Công bố lịch, phạm vi, cách gửi câu hỏi trước và cách xử lý issue cần follow-up. Người điều phối ghi lại câu hỏi phổ biến và action owner.

### 22.3. Developer champions

Champions là người dùng có kinh nghiệm hỗ trợ team và chia sẻ patterns. Cần cung cấp:
- Champion guide.
- Demo scripts.
- FAQ.
- Known issues.
- Escalation path.
- Update notes.

Champions không thay thế platform support hoặc on-call.

### 22.4. Community channel

Quy định channel dùng cho câu hỏi nào, response expectation, cách tránh chia sẻ secrets và cách chuyển vấn đề thành ticket/incident. Pin canonical docs, không để câu trả lời đúng chỉ tồn tại trong chat.

### 22.5. Measure community load

Theo dõi câu hỏi lặp lại, response time, resolution và tỷ lệ chuyển sang support ticket. Nếu champions phải xử lý cùng một lỗi nhiều lần, cần sửa sản phẩm hoặc tài liệu.

## 23. Support runbooks và internal readiness

Support team cần biết platform hoạt động thế nào trước khi developer bắt đầu pilot.

### 23.1. Runbook nội bộ

- Architecture và dependency map.
- Operation lifecycle/state transitions.
- Common errors.
- API/adapter health.
- Queue/provider diagnostics.
- Identity and access troubleshooting.
- Partial resource cleanup.
- Reconciliation.
- Rollback/recovery.
- Incident escalation.
- Customer/developer communication templates.

### 23.2. Support rehearsal

Trước rollout:
- Mô phỏng permission denied.
- Mô phỏng quota exhaustion.
- Mô phỏng provider timeout.
- Tìm operation bằng correlation ID.
- Thử retry/cancel an toàn.
- Thực hiện escalation.
- Cập nhật known issue.
- Xác nhận người trực hiểu support boundary.

### 23.3. Knowledge transfer

Nếu capability owner thay đổi, bàn giao runbooks, dashboards, credential ownership, open incidents, known issues và docs ownership. Không chỉ gửi link rồi coi như đã chuyển giao.

### 23.4. Support capacity

Ước lượng ticket volume, expected pilot cohort, office-hour load và incident coverage. Nếu platform team không đủ capacity, giảm rollout wave hoặc tăng self-service readiness trước khi mở rộng.

## 24. Metrics đánh giá onboarding và documentation

Đo liệu developer có tìm được, hiểu và dùng tài liệu để hoàn thành task; không chỉ đếm page views.

### 24.1. Onboarding outcome metrics

| Metric | Định nghĩa gợi ý | Điều cần hiểu |
| --- | --- | --- |
| Time-to-first-success | Từ eligible/start tới outcome đầu tiên đạt definition of done | Người mới đạt giá trị nhanh không? |
| Quickstart completion | Số người hoàn tất / số người bắt đầu | Hướng dẫn có thực hiện được? |
| First-time success | Tỷ lệ task hoàn thành không cần retry/support | Defaults và docs có rõ? |
| Drop-off by step | Người dùng dừng ở stage nào | Ma sát nằm ở đâu? |
| Repeat usage | Người dùng quay lại dùng journey | Có giá trị thực? |
| Self-service completion | Hoàn tất không cần manual intervention | Platform có giảm phụ thuộc? |

### 24.2. Documentation quality metrics

- Search success rate.
- Zero-result search rate.
- Time to find answer.
- Broken link rate.
- Docs freshness/owner coverage.
- Example test pass rate.
- Tutorial task success.
- Feedback/issue rate per page.
- Version mismatch incidents.
- Pages with stale/deprecated status.

### 24.3. Support metrics

- Tickets per successful journey.
- First response/resolution time.
- Reopen rate.
- Escalation rate.
- Self-service deflection (được đo có kiểm soát).
- Repeat issue rate.
- Office-hours questions by category.
- Support load by capability owner.

### 24.4. Guardrail metrics

- Security incidents caused by instructions/examples.
- Destructive command mistakes.
- Secrets exposed in docs/tickets.
- Resource cost from sample environments.
- Incorrect policy guidance.
- Production incidents linked to stale runbooks.
- On-call load beyond capacity.

### 24.5. Avoid vanity metrics

Page views, downloads và workshop attendance cho biết activity, không chứng minh user success. Kết hợp analytics với task observation và user feedback.

### 24.6. Cohort analysis

Segment theo persona, team maturity, OS/shell, runtime và first-time/repeat user. Một quickstart có thể hoạt động tốt cho platform engineers nhưng khó với application developers mới.

## 25. Feedback loop và continuous improvement

Onboarding assets phải được cải thiện dựa trên hành vi thật và câu hỏi lặp lại.

### 25.1. Thu feedback đúng thời điểm

- Sau khi hoàn tất quickstart.
- Khi một step thất bại.
- Khi search không có kết quả.
- Sau support ticket.
- Sau office hours.
- Sau lần đầu deploy/operate service.

### 25.2. Feedback record

Ghi:
- Persona/cohort.
- Page/example/version.
- Task và step.
- Expected vs actual.
- Confusion/error.
- Impact/frequency.
- Evidence đã sanitize.
- Owner và disposition.

### 25.3. Prioritize

Ưu tiên:
1. Nội dung sai gây security/production risk.
2. Hướng dẫn chặn first success.
3. Broken example/command.
4. Error/troubleshooting gap lặp lại.
5. Discoverability/accessibility.
6. Editorial polish.

### 25.4. Close the loop

Thông báo khi issue được sửa, giải thích limitation hoặc đưa vào roadmap. Người gửi feedback cần biết outcome, không cần mọi đề xuất đều được chấp nhận.

### 25.5. Documentation debt

Ghi docs debt như technical debt: owner, severity, affected versions, due date và risk. Không để trang deprecated hoặc broken example tồn tại vô thời hạn.

## 26. Tình huống: onboarding developer mới cho golden path tạo service

### 26.1. Bối cảnh

Northstar Retail triển khai IDP với portal, catalog, service template, provisioning API và Kubernetes staging. Các developer mới trước đây phải hỏi đồng nghiệp để tìm repository mẫu, xin namespace, cấu hình CI và tìm dashboard.

Platform team muốn onboarding một cohort mới gồm 12 developers thuộc bốn teams trong hai tuần.

### 26.2. Chuẩn bị assets

- Landing page giải thích capability và eligibility.
- Quickstart tạo HTTP service.
- Example repository có CI, health check, ownership và telemetry.
- CLI/API reference.
- Troubleshooting theo error codes.
- Team ownership/access guide.
- Runbook và support channel.
- Workshop facilitator guide.
- Known issues/status page.

### 26.3. Onboarding flow

~~~mermaid
flowchart TD
    Invite["Invite eligible developer"] --> Access["Verify SSO, team and permissions"]
    Access --> Learn["Read start-here and prerequisites"]
    Learn --> Quickstart["Follow service creation quickstart"]
    Quickstart --> Example["Build and deploy sample service"]
    Example --> Verify["Verify endpoint, logs, metrics and owner"]
    Verify --> Operate["Read operate and lifecycle guide"]
    Operate --> Support["Know troubleshooting and support path"]
    Support --> Feedback["Submit feedback and complete onboarding"]
~~~

### 26.4. Hỗ trợ

- Buổi kickoff 45 phút.
- Pairing tùy chọn cho first run.
- Office hours hai lần mỗi tuần.
- Một support queue chung.
- Triage hằng ngày trong pilot.
- Champion từ mỗi team.
- Stop condition nếu access hoặc provisioning tạo security risk.

### 26.5. Kết quả giả định

Sau hai tuần:
- 10/12 developers hoàn tất first service deployment.
- 8 người tự hoàn thành không cần pairing.
- Phần lớn câu hỏi tập trung ở team access và quota.
- Một command trong quickstart khác với CLI release hiện tại.
- Example repository thiếu cleanup hướng dẫn.
- Support team nhận ra error code quota không có troubleshooting page.

Các số liệu chỉ minh họa cách phân tích; kết quả thật phải lấy từ cohort telemetry và support records.

### 26.6. Hành động cải tiến

- Bổ sung preflight access checker.
- Pin CLI version trong quickstart.
- Thêm cleanup và cost note cho example.
- Viết troubleshooting quota.
- Cập nhật inline help cho team selection.
- Retest quickstart trên môi trường sạch trước wave tiếp theo.

### 26.7. Bài học

Onboarding thành công cần sự phối hợp của access, docs, examples và support. Một quickstart tốt không thể bù cho quyền chưa được cấp; support tốt không nên trở thành cách che giấu tài liệu thiếu hoặc workflow khó hiểu.

## 27. Bài tập: thiết kế onboarding kit cho IDP

**Bối cảnh:** IDP có ba golden paths: tạo HTTP service, tạo preview environment và onboard service hiện có. Portal có tài liệu rải rác, example repo chưa được test tự động, support questions nằm trong nhiều chat channels.

### 27.1. Nhiệm vụ

1. Xác định persona và first meaningful outcome.
2. Thiết kế information architecture và landing page.
3. Chọn tutorial/how-to/reference/explanation cho từng nhu cầu.
4. Viết outline quickstart tạo service.
5. Thiết kế example repository và version pinning.
6. Xác định prerequisites và preflight checks.
7. Viết troubleshooting entry cho permission, quota và provider timeout.
8. Xây docs-as-code workflow và review rules.
9. Định nghĩa documentation owner và review triggers.
10. Thiết kế support tiers, intake, triage và escalation.
11. Lập office-hours/champion plan.
12. Đặt onboarding, docs, support và guardrail metrics.
13. Thiết kế workshop và feedback loop.
14. Lập readiness gate trước wave rollout.

### 27.2. Gợi ý hướng giải

- Bắt đầu từ task của developer, không bắt họ đọc kiến trúc toàn platform.
- Quickstart có expected outputs và verification.
- Examples phải được test tự động trên clean environment.
- Mỗi page có owner, version context và last-reviewed metadata.
- Support channel có routing và escalation rõ.
- Đo task success, repeat usage và support load; không chỉ page views.
- Retest docs sau mỗi thay đổi API/CLI/template.

## 28. Game day: developer không thể hoàn thành quickstart

### 28.1. Giả thuyết

“Một developer mới có thể tự hoàn thành quickstart, xác định đúng nơi bị block và cung cấp evidence đủ để support xử lý mà không phải chia sẻ secrets hoặc nhờ người khác thao tác thay.”

### 28.2. Chuẩn bị

- Một developer chưa dùng IDP hoặc người đóng vai persona mới.
- Tài khoản test và team membership hợp lệ.
- Quickstart/version đang publish.
- Example repository và staging environment.
- Support queue, correlation IDs và runbook.
- Một lỗi có kiểm soát như quota exceeded hoặc permission denied.

### 28.3. Các bước

1. Yêu cầu developer tìm landing page mà không gửi direct link.
2. Để họ tự xác định prerequisites.
3. Chạy preflight và bắt đầu quickstart.
4. Inject lỗi test đã chọn.
5. Quan sát developer tìm status/error guidance.
6. Kiểm tra docs có nói rõ retryability và next action.
7. Gửi support request bằng ticket template.
8. Xác minh ticket có service/operation ID nhưng không có secret.
9. Support triage và route đúng owner.
10. Sửa blocker hoặc dùng workaround đã được phê duyệt.
11. Hoàn thành first deployment và verification.
12. Tìm endpoint, logs, metrics, runbook.
13. Cleanup sample resources.
14. Thu feedback và đo time-to-first-success.
15. Cập nhật docs/examples nếu có gap.

### 28.4. Tiêu chí đạt

| Điều cần chứng minh | Bằng chứng |
| --- | --- |
| Discoverability | Developer tìm đúng landing page |
| Clarity | Hiểu prerequisites và steps |
| Reproducibility | Example chạy được trên môi trường sạch |
| Verification | Biết cách xác nhận outcome |
| Troubleshooting | Tìm được nguyên nhân/next action |
| Supportability | Ticket đủ evidence và route đúng |
| Security | Không lộ secrets hoặc cấp quyền rộng |
| Operability | Tìm được endpoint/logs/runbook |
| Cleanup | Resource test được xử lý đúng |
| Learning loop | Feedback có owner và docs update |

## 29. Anti-pattern khi chuẩn bị onboarding assets

### 29.1. Một trang dài cho mọi persona

Người mới bị quá tải, expert khó tra cứu. **Tách learning paths theo role và task**.

### 29.2. Quickstart chỉ có command

Developer không biết prerequisites, expected output hoặc cleanup. **Mỗi bước có verification và next action**.

### 29.3. Example không được chạy thử

Code block cũ gây mất thời gian và support tickets. **Test examples trong CI và clean environment**.

### 29.4. Tài liệu không có owner

Không ai chịu trách nhiệm khi API đổi. **Gán technical owner và review triggers**.

### 29.5. Nhiều nguồn canonical

Portal, wiki và repo hiển thị nội dung khác nhau. **Chọn một source of truth**.

### 29.6. Dùng page views làm adoption

Traffic không chứng minh first success. **Đo task completion, repeat usage và support need**.

### 29.7. Support chỉ tồn tại trong chat riêng

Câu trả lời không searchable và không có escalation. **Dùng intake có owner và biến câu hỏi lặp lại thành docs**.

### 29.8. Không phân biệt question và incident

Production impact bị xử lý như ticket thông thường. **Triage severity và route theo incident process**.

### 29.9. Office hours không có follow-up

Câu hỏi được trả lời miệng rồi biến mất. **Ghi action, owner và cập nhật knowledge base**.

### 29.10. Docs không theo release

Command/API thay đổi nhưng hướng dẫn cũ vẫn được publish. **Docs là một phần release checklist**.

### 29.11. Video thay cho reference

Video khó search và nhanh lỗi thời. **Kèm transcript và canonical written docs**.

### 29.12. Training che usability problem

Developer chỉ làm được khi có người chỉ từng bước. **Quan sát self-service task sau training**.

### 29.13. Không có cleanup trong examples

Sample resources tạo cost và orphan resources. **Có TTL, cleanup owner và verification**.

### 29.14. Support hứa quá khả năng

Không có rota nhưng công bố support 24/7. **Cam kết theo capacity và incident model thực tế**.

## 30. Checklist trước khi mở onboarding cho cohort mới

1. Persona và first meaningful outcome rõ?
2. Eligibility và access prerequisites chính xác?
3. Landing page có entry point theo task?
4. Tutorial/how-to/reference/explanation được phân biệt?
5. Quickstart có expected outputs và verification?
6. Thời gian hoàn thành được đo thực tế?
7. Examples khớp template/API version?
8. Examples chạy trên clean environment?
9. Commands có side effects và permission notes?
10. Không có secrets hoặc production identifiers?
11. Cleanup/TTL/cost được mô tả?
12. Troubleshooting có symptom/error code/next action?
13. Docs có owner và last-reviewed/version metadata?
14. Search, navigation và links được kiểm tra?
15. Accessibility và localization cần thiết đã review?
16. Portal/CLI/catalog link tới canonical docs?
17. Support intake và ticket template hoạt động?
18. Triage/severity/escalation rõ?
19. Office hours/champions có owner?
20. Support runbooks đã rehearsal?
21. Telemetry và feedback collection có?
22. Guardrails và stop conditions rõ?
23. Cohort và support capacity phù hợp?
24. Known issues và status page cập nhật?
25. Docs/examples được đưa vào release checklist?

## 31. Checklist duy trì onboarding sau rollout

1. API/CLI/template changes có trigger docs review?
2. Broken links và stale pages được phát hiện?
3. Example CI vẫn pass?
4. Quickstart được retest theo cadence?
5. Support questions lặp lại được chuyển thành docs?
6. Error codes và troubleshooting còn khớp?
7. Owner/support channel còn active?
8. Deprecated guidance được đánh dấu?
9. Version compatibility được công bố?
10. Bản dịch theo kịp canonical source?
11. Office-hours feedback có disposition?
12. Docs debt có owner và due date?
13. Onboarding outcomes được segment theo cohort?
14. Time-to-first-success có cải thiện?
15. Support load có giảm mà guardrails vẫn đạt?
16. First-time success và repeat usage được đo?
17. Incident có liên quan đến docs/examples được review?
18. Next learning path và capability mới có hướng dẫn?

## 32. Tổng kết

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, onboarding là một phần của developer experience và cần được thiết kế như một journey có outcome. Developer mới cần tìm đúng entry point, hiểu eligibility, chuẩn bị access, hoàn thành quickstart, kiểm tra kết quả, biết cách operate và tìm support khi gặp lỗi. Tài liệu cần được tổ chức theo task và persona; tutorial, how-to, reference và explanation có mục đích riêng; examples phải chạy được, có version, verification và cleanup.

Một hệ thống enablement bền vững gồm **information architecture → learning paths → quickstarts và how-to → runnable examples → contextual help → troubleshooting → support intake/triage/escalation → feedback và metrics → docs maintenance**. Docs-as-code, owner, review triggers và release checklist giữ cho hướng dẫn khớp với API, CLI, templates và policy. Support model phải có boundaries, response expectations, runbooks và capacity; office hours/champions bổ sung cho self-service chứ không thay thế nó.

Thành công không phải số trang đã viết hoặc số người dự workshop. Thành công là developer tìm được câu trả lời, tự hoàn thành công việc đầu tiên, hiểu trạng thái và cách xử lý lỗi, còn platform team giảm được support toil mà vẫn giữ security, reliability và cost guardrails. Khi tài liệu, examples và hỗ trợ được kiểm thử và cập nhật như một phần của sản phẩm, IDP có thể tiếp nhận người dùng mới một cách nhất quán và mở rộng adoption mà không phụ thuộc vào tri thức truyền miệng.


