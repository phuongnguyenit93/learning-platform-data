# Kiểm thử khả dụng giao diện và khả năng hoàn thành tác vụ của người dùng

Một lập trình viên mới vào đội cần tạo một service HTTP từ golden path, cấp PostgreSQL, cấu hình secret, triển khai lên staging và kiểm tra endpoint. Portal mở được, các nút đều bấm được, API trả HTTP 200, nhưng người dùng vẫn không hoàn thành được việc: template có tên khó tìm, form không giải thích trường owner, lỗi quota chỉ xuất hiện trong log, trạng thái provisioning không cập nhật, và nút Retry tạo một request mới. Một bài kiểm thử chỉ xác nhận trang tải thành công sẽ bỏ qua toàn bộ những vấn đề đó.

Với Internal Developer Platform (IDP), chất lượng giao diện phải được đánh giá theo khả năng người dùng đạt được mục tiêu công việc trong điều kiện thực tế. Người dùng cần tìm đúng capability, hiểu điều kiện, hoàn thành workflow, nhận biết kết quả, khôi phục khi gặp lỗi và biết bước tiếp theo. Giao diện có thể responsive và không có JavaScript error nhưng vẫn khó sử dụng, không tiếp cận được bằng bàn phím, hoặc khiến người dùng tạo nhầm tài nguyên.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn. Portal và self-service API kết nối service catalog, templates, policy, cloud providers, Kubernetes, CI/CD, secrets và observability. Bài học này trình bày cách kiểm thử usability và task completion cho các hành trình đó: xác định người dùng và mục tiêu, viết task contract, kiểm tra khả dụng và accessibility, thiết kế test layers, đo task success/time/error/abandonment, chạy usability sessions, tự động hóa E2E, kiểm thử degraded/permission states, bảo vệ dữ liệu test và đưa kết quả vào release gate.

Các persona, ngưỡng, công cụ và test data trong bài là ví dụ. Tổ chức cần hiệu chỉnh theo sản phẩm, người dùng, tiêu chuẩn accessibility, browser support policy và mức độ rủi ro của workflow. Mục tiêu không phải đạt một điểm usability đẹp trên dashboard; mục tiêu là giúp người dùng hoàn thành công việc đúng, an toàn và có thể lặp lại.

## 1. Khả dụng giao diện khác với khả năng hoàn thành tác vụ

Có ít nhất bốn câu hỏi cần kiểm tra riêng:

1. **Technical availability:** trang, API và các dependency có phản hồi không?
2. **Functional correctness:** control và workflow có thực hiện đúng contract không?
3. **Usability:** người dùng có hiểu cách thực hiện và hoàn thành được với nỗ lực hợp lý không?
4. **Task outcome:** mục tiêu công việc có đạt hậu điều kiện mong muốn không?

| Khía cạnh | Ví dụ tín hiệu | Điều chưa chứng minh |
|---|---|---|
| Page availability | Portal trả HTML/JS, route tải được | Người dùng có thể làm việc |
| API availability | Request thành công, latency tốt | Business outcome đúng |
| Functional behavior | Form validation và submit hoạt động | Người dùng hiểu nội dung form |
| Usability | Người dùng tìm thấy template và hiểu lựa chọn | Provider side effect đã hoàn tất |
| Accessibility | Keyboard/screen reader thao tác được | Workflow business đúng |
| Task completion | Service tạo, deploy và smoke test đạt | Mọi persona/role đều có trải nghiệm tốt |

Một portal có thể đạt uptime cao nhưng người dùng liên tục bỏ dở create-service vì form phức tạp. Một workflow có thể hoàn tất ở backend nhưng UI không cập nhật status khiến developer submit lần nữa. Vì vậy, kiểm thử phải nối thao tác UI với outcome backend và bằng chứng sau cùng.

### 1.1. Định nghĩa thành công ở cấp người dùng

Task success không phải là “nhấn nút Submit thành công”. Ví dụ task “tạo service staging” chỉ thành công khi:
- Service có stable ID và owner đúng.
- Repository được tạo từ template đã chọn.
- Resource được provision theo profile.
- Secret binding được xác minh.
- Deployment đạt trạng thái mong muốn.
- Developer tìm thấy endpoint/logs và biết cách xác nhận.
- Không có duplicate resource hoặc permission vượt scope.

Có thể chia outcome:
- **Unassisted success:** người dùng tự hoàn thành mà không cần trợ giúp.
- **Assisted success:** hoàn thành sau hint hoặc hỗ trợ.
- **Partial success:** một số bước xong, nhưng mục tiêu cuối chưa đạt.
- **Failure:** mục tiêu không đạt hoặc đạt sai.
- **Abandonment:** người dùng chủ động hoặc ngầm dừng trước khi hoàn tất.
- **Unsafe success:** thao tác hoàn tất nhưng tạo hậu quả sai, ví dụ sai owner/region hoặc quyền quá rộng.

Không gộp assisted/partial/unsafe success thành success chung.

## 2. Xác định persona, quyền và bối cảnh sử dụng

IDP có nhiều nhóm người dùng với nhiệm vụ và mức độ quen thuộc khác nhau.

| Persona | Mục tiêu thường gặp | Điều họ cần hiểu |
|---|---|---|
| Application developer | Tạo service, cấp resource, deploy | Golden path, input, status, logs, next action |
| Service owner | Quản lý owner, dependency, lifecycle, SLO | Ownership, policy, readiness, impact |
| Platform engineer | Quản lý templates, policies, providers | Version, rollout, quota, integration health |
| On-call/SRE | Xử lý incident, rollback, reconcile | Evidence, blast radius, safe action |
| Security/IAM operator | Review access, approval, exception | Actor, scope, policy version, audit |
| Engineering manager | Theo dõi adoption và lead time | Completion, blockers, reliability, ownership |

Không giả định mọi developer hiểu thuật ngữ cloud, Kubernetes, IAM hay queue. Một portal tốt dùng ngôn ngữ theo nhiệm vụ, cung cấp chi tiết kỹ thuật khi cần và không bắt người dùng tự giải mã provider error.

### 2.1. Phân nhóm theo kinh nghiệm

Kiểm thử nên có:
- Người mới dùng IDP.
- Developer đã tạo service vài lần.
- Power user dùng API/CLI.
- Người dùng chỉ truy cập bằng keyboard/screen reader.
- Người dùng có quyền read-only hoặc role hạn chế.
- Người dùng thuộc tenant/team có policy khác nhau.

Người mới giúp phát hiện onboarding và terminology gaps; power user giúp phát hiện thao tác lặp, tốc độ và bulk workflows. Không để một nhóm thành thạo đại diện cho toàn bộ user base.

### 2.2. Bối cảnh sử dụng

Ghi nhận:
- Desktop/laptop và viewport.
- Browser/version theo support policy.
- Network latency/VPN/proxy.
- Locale/timezone.
- Keyboard-only hoặc assistive technology.
- Mức độ gián đoạn và số tác vụ đồng thời.
- Role/tenant/environment.
- Người dùng có đang trong incident hay onboarding hay không.

Bối cảnh ảnh hưởng trực tiếp đến khả năng hoàn thành. Một form dễ dùng trên màn hình rộng có thể không dùng được ở viewport hẹp hoặc zoom 200%.

## 3. Lập bản đồ user journey và critical tasks

Bắt đầu bằng journey thay vì danh sách màn hình. Một journey tạo service có thể gồm:

~~~mermaid
flowchart LR
    A["Tìm service template"] --> B["Đọc yêu cầu và chọn profile"]
    B --> C["Nhập tên, owner, repo"]
    C --> D["Review policy và quota"]
    D --> E["Submit request"]
    E --> F["Theo dõi provisioning"]
    F --> G["Xác minh resource và deployment"]
    G --> H["Mở logs, endpoint, dashboard"]
    H --> I["Hoàn thành onboarding"]
~~~

Mỗi bước có thể thất bại theo cách khác nhau. Ví dụ người dùng có thể:
- Không tìm thấy template.
- Chọn profile sai.
- Không biết team slug nào hợp lệ.
- Không hiểu vì sao policy deny.
- Submit thành công nhưng không biết request ID.
- Không phân biệt QUEUED với FAILED.
- Không biết có nên retry sau timeout.
- Không tìm được endpoint sau deploy.

### 3.1. Xây critical task inventory

Ưu tiên theo tần suất, tác động và rủi ro:

| Task | Tần suất | Tác động nếu thất bại | Ưu tiên kiểm thử |
|---|---|---|---|
| Tạo service từ template | Cao | Cao | P0 |
| Provision database/queue | Cao | Cao | P0 |
| Deploy/promote release | Cao | Rất cao | P0 |
| Xem status và xử lý failed workflow | Cao | Cao | P0 |
| Rotate/bind secret | Trung bình | Rất cao | P0 |
| Thay owner hoặc access binding | Trung bình | Rất cao | P0 |
| Tạo preview environment | Cao | Trung bình | P1 |
| Cleanup/retire resource | Trung bình | Rất cao | P0 |
| Tìm docs/runbook | Trung bình | Trung bình | P1 |
| Xem cost/usage | Thay đổi | Trung bình | P2 |

P0/P1/P2 là ví dụ phân loại. Một tác vụ ít dùng nhưng có thể xóa production resource vẫn có thể là P0.

### 3.2. Task statement

Viết task theo mục tiêu, không chỉ mô tả thao tác UI.

Không tốt: “Nhấn nút New Service, chọn template A và điền form.”

Tốt hơn: “Tạo một service HTTP staging thuộc team payments, dùng template được phê duyệt, có PostgreSQL và triển khai endpoint health-check.”

Task statement không được tiết lộ từng bước cần tìm ra trong usability test. Nếu chỉ dẫn chính xác từng click, bài test sẽ đo khả năng làm theo hướng dẫn chứ không đo khả năng tự khám phá.

## 4. Viết task contract và acceptance criteria

Mỗi critical task cần một contract để kết nối UI test với backend outcome.

~~~yaml
task:
  id: create-http-service-staging
  persona: application-developer
  goal: create-and-deploy-staging-service
  preconditions:
    - authenticated
    - member-of-team-payments
    - approved-template-available
    - staging-quota-available
  inputs:
    serviceName: invoice-api
    owner: team-payments
    environment: staging
    profile: http-service
  postconditions:
    - catalog-record-has-stable-id
    - owner-is-team-payments
    - repository-created-from-approved-template
    - required-resource-is-ready
    - deployment-health-check-passes
  safety:
    - no-production-resource
    - no-duplicate-logical-operation
    - no-privilege-escalation
  evidence:
    - operation-id
    - provider-resource-ids
    - catalog-state
    - deployment-revision
    - smoke-test-result
~~~

Đây là pseudo-schema. Contract giúp test xác định chính xác task complete và các side effects nào cần verify.

### 4.1. Preconditions

Ghi rõ:
- User đã authenticated.
- Role/tenant/team phù hợp.
- Template và policy version tồn tại.
- Quota/provider capacity đáp ứng.
- Environment test có thể tạo resource.
- Seed data và cleanup owner sẵn sàng.

Nếu precondition không đạt, test phải xác định đó là expected blocked state hay lỗi test environment.

### 4.2. Postconditions

Không chỉ kiểm tra toast message. Xác minh:
- Catalog record.
- Owner/team.
- Workflow terminal state.
- Provider resource IDs.
- Resource configuration.
- Secret binding metadata.
- Deployment revision.
- Runtime smoke test.
- Audit event.
- Không có resource trùng ngoài ý muốn.

### 4.3. Negative acceptance criteria

Một task cũng cần điều kiện không được xảy ra:
- User không tạo resource ở tenant khác.
- Read-only user không thấy action destructive.
- Policy deny không tạo partial resource.
- Retry không tạo logical operation mới khi outcome chưa rõ.
- Secret value không xuất hiện trong UI/log/test artifact.
- User không thể đánh dấu workflow SUCCEEDED bằng client-side state.

## 5. Thiết kế usability test

Usability test quan sát người dùng thật thực hiện task có ý nghĩa trong sản phẩm. Người điều phối nên đưa mục tiêu và bối cảnh, sau đó quan sát cách người dùng tìm hiểu và thao tác.

### 5.1. Moderated usability session

Một session có thể gồm:
1. Giới thiệu mục tiêu và xin consent theo quy trình.
2. Giải thích đây là kiểm thử sản phẩm, không đánh giá năng lực cá nhân.
3. Thu thập bối cảnh/role/kinh nghiệm liên quan.
4. Đưa task scenario ngắn, không hướng dẫn click-by-click.
5. Quan sát hành vi và thời gian.
6. Ghi điểm dừng, lỗi, câu hỏi và workaround.
7. Hỏi người dùng kỳ vọng gì ở trạng thái/kết quả.
8. Đưa SEQ hoặc câu hỏi sau task.
9. Debrief và ghi issue theo severity.

### 5.2. Think-aloud

Có thể mời participant nói suy nghĩ khi thao tác:
- “Tôi nghĩ template này phù hợp vì…”
- “Tôi không hiểu field owner yêu cầu slug hay email.”
- “Tôi không biết request đã được gửi chưa.”
- “Tôi sợ bấm Retry sẽ tạo database khác.”

Think-aloud giúp hiểu nguyên nhân, nhưng có thể làm tăng thời gian task. Vì vậy không dùng thời gian của think-aloud như baseline throughput không có moderator.

### 5.3. Moderation bias

Moderator nên:
- Dùng script nhất quán.
- Không giải thích label khi người dùng lúng túng.
- Không gợi ý nút đúng.
- Chỉ can thiệp khi participant bị kẹt theo protocol.
- Ghi nhận hint đã dùng.
- Không hỏi “Bạn có thích giao diện này không?” thay cho quan sát task.
- Phân biệt lỗi usability với lỗi môi trường.

### 5.4. Unmoderated test

Phù hợp để kiểm tra:
- Khả năng tìm template.
- Hiểu thông điệp và navigation.
- Hoàn thành task ngắn.
- So sánh hai phiên bản copy/layout.
- Kiểm tra first-click hoặc information scent.

Không phù hợp cho workflow production-like có side effect, approval hoặc secret nếu không có sandbox và kiểm soát dữ liệu.

## 6. Heuristics và nguyên tắc giao diện cho IDP

Dùng heuristic như một bộ câu hỏi review, không thay thế test với người dùng.

### 6.1. Visibility of system status

- Hiển thị request ID ngay sau khi request được durable accepted.
- Phân biệt ACCEPTED, QUEUED, RUNNING, VERIFYING, SUCCEEDED, FAILED và UNKNOWN.
- Cho biết bước nào đang chạy và dependency nào đang chờ.
- Hiển thị last updated/observed timestamp.
- Không báo READY trước khi postconditions được xác minh.
- Có progress phù hợp với workflow bất đồng bộ.

### 6.2. Match giữa hệ thống và ngôn ngữ người dùng

Dùng “Tạo repository”, “Chọn team sở hữu”, “Cấp PostgreSQL” thay cho internal service names khó hiểu. Thuật ngữ kỹ thuật có thể xuất hiện trong phần chi tiết hoặc tooltip. Field label cần nêu format và ví dụ hợp lệ.

### 6.3. User control và recovery

- Cho phép quay lại review input trước khi submit.
- Phân biệt cancel request với cancel đã được xác minh.
- Cho biết retry có an toàn không.
- Không tạo duplicate khi user double-click.
- Có đường dẫn tới support/owner cho NEEDS_ATTENTION.
- Destructive action cần confirmation nêu rõ scope/impact.

### 6.4. Consistency và standards

- Dùng cùng cách gọi service, environment, owner và resource.
- Button labels phản ánh hành động.
- Status colors/labels có semantics nhất quán.
- Form validation nhất quán giữa template.
- Navigation và breadcrumbs không thay đổi bất ngờ.

### 6.5. Error prevention và recognition over recall

- Validate input trước khi submit.
- Hiển thị quota/profile/region trước khi tạo.
- Dùng searchable team selector thay vì bắt nhớ slug.
- Đặt default an toàn và giải thích.
- Review summary trước side effect.
- Hiển thị hậu quả của delete/retire.
- Không yêu cầu người dùng nhớ provider IDs.

### 6.6. Help và documentation

- Field-level guidance gần nơi nhập.
- Link tới template docs và runbook.
- Error message có reason, impact và next action.
- Search help theo task.
- Không bắt user rời form và mất dữ liệu khi mở docs.

## 7. Accessibility là điều kiện của task completion

Accessibility cần được kiểm tra trong journey thực tế, không chỉ bằng một scanner. Có thể dùng WCAG 2.2 AA làm baseline nếu đó là chuẩn tổ chức chọn; cần xác định phiên bản và phạm vi áp dụng trong accessibility policy.

### 7.1. Keyboard-only

Kiểm tra:
- Tab order hợp lý.
- Focus indicator rõ.
- Không có keyboard trap.
- Dialog mở/đóng và trả focus đúng.
- Dropdown/select có thể dùng bàn phím.
- Drag-and-drop có phương án thay thế.
- Shortcut không xung đột browser/assistive technology.
- Submit và validation không yêu cầu mouse.

### 7.2. Screen reader

Kiểm tra:
- Heading hierarchy.
- Landmark/navigation.
- Accessible name cho input/button.
- Error được liên kết với field.
- Status update có announcement phù hợp.
- Modal/dialog có label và focus management.
- Table header/relationship.
- Icon-only controls có accessible name.
- Loading/progress có semantics.

### 7.3. Visual accessibility

- Contrast text/control.
- Không truyền trạng thái chỉ bằng màu.
- Zoom/reflow tới mức yêu cầu.
- Text không bị clip/overlap.
- Reduced motion.
- Focus visible trong theme.
- Error/disabled states đủ tương phản.
- Target size phù hợp chuẩn đã chọn.

### 7.4. Accessibility test layers

| Lớp | Ví dụ |
|---|---|
| Static analysis | Lint JSX/HTML semantics |
| Automated browser scan | Axe-like checks trong route quan trọng |
| Keyboard test | Thực hiện create-service không dùng mouse |
| Screen-reader test | Đọc form, error, status và dialog |
| Manual visual review | Contrast, zoom, reflow, motion |
| User testing | Participant dùng assistive technology hoàn thành task |

Automated scan có thể phát hiện nhiều lỗi phổ biến nhưng không chứng minh flow có thể sử dụng được. Cần kết hợp kiểm tra thủ công.

## 8. Kiểm thử các trạng thái UI quan trọng

Một UI tốt không chỉ có happy path. Mỗi component và journey cần state coverage.

| UI state | Nội dung cần hiển thị | Điều cần kiểm thử |
|---|---|---|
| Initial/empty | Hướng dẫn bắt đầu và điều kiện | User hiểu bước tiếp theo |
| Loading | Progress hoặc skeleton | Không nhảy layout/submit trùng |
| Accepted/queued | Request ID và queue state | User không resubmit |
| Running | Step/progress và timestamp | Progress phản ánh evidence |
| Success | Kết quả và next action | Backend postconditions đạt |
| Validation error | Field + cách sửa | Focus/error association |
| Permission denied | Quyền cần thiết và owner path | Không lộ resource nhạy cảm |
| Quota exhausted | Quota/scope và cách yêu cầu | Không retry vô ích |
| Provider unavailable | Degraded state và affected capability | Các capability độc lập vẫn dùng được |
| Unknown outcome | Chưa xác minh và reconcile | Retry disabled khi không an toàn |
| Partial success | Step đã xong/chưa xong | Không gộp thành failed chung |
| Stale data | Last observed timestamp | Không coi snapshot là live |
| Empty search | Query và cách mở rộng | Không gây dead end |
| No data | Phân biệt không có dữ liệu và lỗi pipeline | Không báo healthy giả |
| Cancel requested | Đang yêu cầu hủy | Không báo cancelled trước verify |

### 8.1. Loading không được che lỗi

Nếu request đang chờ provider 20 phút, spinner vô hạn không đủ. Cần:
- Operation ID.
- Current step.
- Last update.
- Retry/timeout policy.
- Link tới details.
- State khi progress không cập nhật.
- Safe cancel/reconcile guidance.

### 8.2. Error message phải giúp phục hồi

Một error message nên có:
1. Điều đã xảy ra.
2. Phạm vi ảnh hưởng.
3. Người dùng có cần hành động không.
4. Bước tiếp theo an toàn.
5. Correlation ID để support.

Không hiển thị raw stack trace, token, account ID hoặc secret.

## 9. Kiểm thử form, validation và destructive actions

Form tạo service thường có nhiều input và dependency.

### 9.1. Form validation

Kiểm tra:
- Required/optional fields.
- Format và length.
- Unicode, whitespace và reserved names.
- Duplicate service name trong scope.
- Team/owner selection.
- Environment/profile compatibility.
- Region/provider availability.
- Quota and policy validation.
- Async validation state.
- Error summary và field-level errors.
- Preserve valid input sau lỗi.
- Server-side validation độc lập với client.

Client validation cải thiện UX nhưng server phải xác thực lại. Không tin input/hidden fields do browser gửi.

### 9.2. Review step

Trước khi side effect:
- Hiển thị service name/owner/environment.
- Template/version/profile.
- Resource type/region/size/cost estimate nếu có.
- Permissions/approval requirements.
- Data/security implications.
- Resource lifecycle/TTL.
- Các bước sẽ được tạo.

### 9.3. Destructive actions

Với delete/retire/rotate:
- Nêu resource identity và environment.
- Nêu dependencies/impact.
- Xác nhận actor có quyền.
- Yêu cầu typed confirmation nếu risk cao.
- Prevent double submission.
- Idempotency và operation status.
- Verify postcondition.
- Có cancellation/rollback semantics nếu hỗ trợ.
- Ghi audit.

Không dùng một hộp thoại “Are you sure?” chung cho mọi destructive action.

## 10. Kiểm thử async workflow và task progress

Provisioning/deploy thường bất đồng bộ. UI phải kết nối trạng thái backend với mục tiêu user.

~~~mermaid
sequenceDiagram
    participant U as Developer
    participant UI as Portal
    participant API as IDP API
    participant W as Workflow
    participant P as Provider
    U->>UI: Submit create-service
    UI->>API: POST request with idempotency key
    API->>W: Persist intent and enqueue
    API-->>UI: 202 + operationId
    UI-->>U: Accepted / queued
    W->>P: Provision resource
    P-->>W: Operation accepted
    W->>P: Verify resource state
    W->>W: Persist terminal outcome
    UI->>API: GET operation status
    API-->>UI: SUCCEEDED + evidence
    UI-->>U: Resource ready + next steps
~~~

### 10.1. Polling và event updates

Test:
- Polling interval/backoff.
- Duplicate status events.
- Out-of-order events.
- Browser refresh/reopen.
- Network disconnect/reconnect.
- Tab background/foreground.
- Session expiry giữa workflow.
- Status projection lag.
- Provider timeout-after-side-effect.
- Terminal status không bị ghi đè bởi event cũ.

UI phải giữ operation identity khi reload. Không tạo request mới chỉ vì component remount.

### 10.2. Progress phải dựa trên trạng thái thật

Không hiển thị “80% complete” nếu không có bước/ước lượng có ý nghĩa. Với workflow nhiều step, có thể hiển thị “3/5 bước đã xác minh” và tên bước đang chờ. Nếu progress không đo được, dùng status có timestamp thay vì phần trăm giả.

### 10.3. Idempotency và double click

- Disable hoặc guard submit trong lúc request đang được gửi.
- Backend idempotency key cho cùng logical action.
- Refresh không tạo request mới.
- Retry cùng operation dùng cùng key theo contract.
- UNKNOWN state không cho resubmit nguy hiểm.
- Test multi-tab và repeated keyboard Enter.

## 11. Test pyramid cho UI và task completion

Một chiến lược hợp lý dùng nhiều lớp với mục tiêu khác nhau.

| Test layer | Mục tiêu | Ví dụ |
|---|---|---|
| Unit | Logic thuần và state mapping | Validation, status formatter, permission predicate |
| Component | Hành vi UI component | Form, dropdown, dialog, error summary |
| Contract/API | UI/API schema và error semantics | 202, 403, 429, UNKNOWN |
| Integration | Portal với catalog/workflow/provider adapter | Submit, poll, update |
| E2E | Task từ đầu tới hậu điều kiện | Create service, provision DB, deploy |
| Visual regression | Layout/rendering không regress | Template cards, status panel |
| Accessibility | Semantics và interaction | Keyboard, screen reader, contrast |
| Performance/resilience | Journey dưới load/degraded dependency | Slow provider, queue backlog |
| Usability research | Người thật có hoàn thành task không | Moderated task session |

Test pyramid không phải quy tắc số lượng cứng. Đặt logic ở unit/component; giữ một số E2E cho critical journeys; dùng usability sessions để khám phá vấn đề không thể suy ra từ code.

### 11.1. Chọn E2E theo rủi ro

Không cần test mọi tổ hợp template × provider × region bằng browser E2E. Dùng:
- Representative golden paths.
- API/contract tests cho nhiều combination.
- Pairwise/configuration tests.
- E2E cho high-risk workflows.
- Manual exploratory tests cho flow mới hoặc thay đổi lớn.

### 11.2. Test theo journey, không chỉ theo page

Một page có thể render đúng nhưng navigation từ catalog tới create flow bị hỏng. E2E cần bắt đầu từ entry point mà developer thực sự dùng và xác minh outcome.

## 12. Tự động hóa E2E đáng tin cậy

Dùng browser automation để kiểm tra hành vi người dùng, nhưng tránh test phụ thuộc DOM implementation.

### 12.1. Selector và assertions

Ưu tiên:
- Role + accessible name.
- Label.
- Placeholder khi thực sự là contract.
- Stable test ID cho control không có semantic locator.
- URL/state assertions có ý nghĩa.

Tránh selector dựa vào CSS class nội bộ hoặc vị trí nth-child nếu không cần thiết.

Ví dụ Playwright:

~~~typescript
import { test, expect } from "@playwright/test";

test("developer creates a staging service", async ({ page }) => {
  await page.goto("/catalog");

  await page.getByRole("link", { name: "Create service" }).click();
  await page.getByRole("heading", { name: "Choose a template" }).waitFor();

  await page.getByRole("button", { name: "HTTP service" }).click();
  await page.getByLabel("Service name").fill("invoice-api-e2e");
  await page.getByLabel("Owning team").selectOption("team-payments");
  await page.getByLabel("Environment").selectOption("staging");

  await page.getByRole("button", { name: "Review request" }).click();
  await expect(page.getByText("invoice-api-e2e")).toBeVisible();

  await page.getByRole("button", { name: "Submit request" }).click();
  await expect(page.getByText(/Request ID/)).toBeVisible();

  const operationId = await page.getByTestId("operation-id").textContent();
  expect(operationId).toBeTruthy();

  await expect(page.getByTestId("operation-state")).toHaveText("SUCCEEDED", {
    timeout: 120_000
  });
  await expect(page.getByTestId("service-readiness")).toHaveText("READY");
});
~~~

Đây là ví dụ minh họa. Test thật cần tạo data có tên duy nhất theo run, dùng test tenant, chờ provider completion theo SLA phù hợp, và verify catalog/provider postconditions qua API hoặc test fixture. Không dùng một timeout lớn để che workflow bị treo.

### 12.2. Chờ condition, không sleep cố định

Không nên dùng fixed sleep như chờ 30 giây sau submit. Nên chờ một điều kiện observable:

~~~typescript
await expect(page.getByTestId("operation-state"))
  .toHaveText("SUCCEEDED", { timeout: 120_000 });
~~~

Nếu workflow cần nhiều bước, poll endpoint theo operation ID hoặc dùng event stream. Ghi thời gian chờ và failure reason.

### 12.3. Flaky test

Nguyên nhân thường gặp:
- Shared test data.
- Async race.
- Dependency thật không ổn định.
- Selector không bền.
- Animation/timing.
- State không được cleanup.
- Test order dependency.
- Environment capacity/quota.
- Eventual consistency chưa được mô hình hóa.

Không giải quyết flaky test bằng cách tăng retry vô hạn. Ghi flaky rate, phân loại root cause và có owner/expiry cho quarantine.

## 13. Visual regression và responsive testing

Visual regression có thể phát hiện:
- Layout bị vỡ.
- Text bị clip.
- Button/field chồng nhau.
- Status badge mất.
- Theme/density thay đổi ngoài ý muốn.
- Dialog bị che bởi viewport.
- Empty/error state không có spacing phù hợp.

### 13.1. Screenshot testing

Chuẩn hóa:
- Browser/OS/font.
- Viewport/device scale.
- Locale/timezone.
- Seed data và deterministic timestamps.
- Animation disabled.
- Stable test environment.
- Mask dữ liệu động có chủ đích.

Không mask toàn bộ status panel hoặc nội dung quan trọng; điều đó có thể che regression.

### 13.2. Responsive breakpoints

Kiểm tra:
- Desktop wide.
- Laptop.
- Tablet.
- Mobile/narrow viewport nếu được hỗ trợ.
- Zoom 200% và reflow.
- Long service names/team names.
- Large tables.
- Dialog/form with validation messages.
- Navigation collapse.

Không chỉ resize trang; kiểm tra task có thể hoàn thành ở viewport đó.

### 13.3. Theme và localization

- Light/dark theme.
- Contrast.
- Vietnamese dấu/Unicode.
- Long translated labels.
- Date/time/timezone.
- Number/currency formatting.
- Truncation/overflow.
- Copy không bị hard-code hoặc trộn locale.

## 14. Browser, device và network coverage

Xây support matrix theo browser policy và telemetry thực tế.

| Dimension | Coverage ví dụ | Mục tiêu |
|---|---|---|
| Browser engine | Chromium, Firefox, WebKit | Core journeys tương thích |
| Browser version | Current và supported previous | Không regression ở bản còn hỗ trợ |
| OS | Windows, macOS, Linux | Keyboard/font/rendering |
| Viewport | Desktop, tablet, narrow | Responsive task completion |
| Network | Normal, high latency, packet loss | Loading/reconnect/retry |
| Session | Fresh, expired, multi-tab | Auth/session semantics |
| Locale | Vietnamese/English | Copy, date, validation |
| Assistive tech | Keyboard, screen reader, zoom | Accessibility |

Không cần mọi tổ hợp đầy đủ. Dùng risk-based matrix và pairwise coverage; critical browser/OS combination cần test riêng.

### 14.1. Network conditions

Mô phỏng:
- High latency.
- Intermittent disconnect.
- Slow response.
- 429/503.
- Request timeout sau side effect.
- WebSocket/SSE disconnect.
- DNS/TLS error.
- Session refresh thất bại.

Kiểm tra UI giữ form data, operation identity và status đúng; không tạo duplicate khi kết nối phục hồi.

## 15. Kiểm thử permission và multi-tenant experience

Task completion phải đúng trong ranh giới quyền. Người dùng không thể hoàn thành task vì thiếu quyền có thể là expected outcome, nhưng UI cần giải thích đúng và không rò rỉ dữ liệu.

### 15.1. Role-based scenarios

- Developer có quyền tạo service trong team mình.
- Developer không thể tạo resource trong tenant khác.
- Service owner có thể update metadata được phép.
- Read-only user chỉ xem.
- Platform operator có thể reconcile trong scope được giao.
- Approver chỉ duyệt change thuộc policy scope.
- Break-glass action yêu cầu kiểm soát tăng cường.

### 15.2. UX khi permission denied

Thông điệp nên:
- Nêu action bị từ chối.
- Nêu scope/role cần thiết nếu được phép tiết lộ.
- Chỉ tới owner/request-access workflow.
- Giữ input không nhạy cảm để user không phải nhập lại.
- Không tiết lộ resource tồn tại nếu caller không có quyền biết.
- Không biến 403 thành generic success hoặc empty list.

### 15.3. Cross-tenant leakage tests

Kiểm tra:
- Catalog search.
- Autocomplete team/resource.
- URL/resource ID enumeration.
- Error response.
- Export/download.
- Browser cache.
- Multi-tab/session switching.
- Status polling theo operation ID.
- Logs/test artifacts.

Không chỉ test backend authorization; UI cache và search suggestion cũng có thể làm lộ metadata.

## 16. Kiểm thử degraded mode và lỗi dependency

Portal cần tiếp tục hỗ trợ capability độc lập khi một integration lỗi.

| Dependency failure | UX mong đợi | Task test |
|---|---|---|
| Git provider unavailable | Create repository ở QUEUED/DEGRADED | Catalog read vẫn hoạt động |
| Cloud provisioning 429 | Request chờ theo Retry-After | Không submit lại |
| Kubernetes API timeout | Deployment UNKNOWN/VERIFYING | Không báo rollout failed khi outcome chưa rõ |
| Secret manager outage | Binding pending/blocked | Không hiển thị secret value |
| Catalog API read-only | Snapshot với freshness marker | Không cho destructive edit |
| Policy engine unavailable | Fail-safe theo action | Không bypass authorization |
| Observability backend down | Dashboard degraded/stale | Workload không bị đánh dấu failed |
| Identity provider unavailable | Session/token behavior theo policy | Không mở rộng quyền từ cache stale |

### 16.1. Capability matrix

UI có thể cho biết:
- Catalog: AVAILABLE.
- Create repository: DEGRADED.
- Provision database: UNAVAILABLE.
- Existing deployment: AVAILABLE.
- New deployment: DEGRADED.
- Logs: STALE.
- Rollback: AVAILABLE.

Test rằng người dùng có thể tiếp tục task độc lập và không bị khóa bởi một banner “IDP unavailable” quá rộng.

### 16.2. Unknown outcome

Sau timeout có thể provider đã tạo resource. UI cần hiển thị UNKNOWN/VERIFYING, operation ID và thông báo không resubmit. E2E test phải kiểm tra cả backend không tạo duplicate, không chỉ text trên màn hình.

## 17. Đo task completion và usability metrics

Định nghĩa metric trước khi chạy test.

### 17.1. Task success rate

\[
\text{Task success rate} =
\frac{\text{Số task đạt đủ postconditions}}
{\text{Tổng task được thực hiện}}
\times 100\%
\]

Báo riêng unassisted, assisted, partial, failed và unsafe success. Không tính task complete nếu chỉ UI hiển thị success nhưng provider/catalog postcondition không đạt.

### 17.2. Time on task

Đo từ thời điểm participant bắt đầu task đến khi đạt outcome. Ghi rõ:
- Active time.
- System wait time.
- Time spent blocked.
- Moderator assistance.
- External provider delay.

Một workflow provisioning chờ provider 10 phút không nên được hiểu là UI thao tác mất 10 phút. Báo cả end-to-end elapsed time và user active time.

### 17.3. Error rate và recovery

Đo:
- Input errors.
- Navigation errors.
- Wrong selection.
- Repeated submissions.
- Permission misunderstanding.
- Retry/resubmit mistakes.
- Error recovery success.
- Support/help requests.
- Unsafe side effects.

### 17.4. Abandonment

\[
\text{Abandonment rate} =
\frac{\text{Task bắt đầu nhưng không đạt outcome và bị bỏ dở}}
{\text{Task đã bắt đầu}}
\times 100\%
\]

Định nghĩa abandonment window và cách xử lý session timeout. Một user chuyển sang docs rồi quay lại không nhất thiết đã abandon.

### 17.5. Satisfaction và perceived effort

Có thể dùng:
- **SEQ (Single Ease Question):** hỏi độ dễ của một task ngay sau khi hoàn thành.
- **SUS (System Usability Scale):** bảng câu hỏi chuẩn hóa để đánh giá usability tổng thể.
- Confidence rating: người dùng tự tin đến đâu rằng task đã hoàn tất đúng.
- Qualitative comments: điều gì gây nhầm lẫn hoặc tạo workaround.

Không thay task success bằng satisfaction score. Người dùng có thể thích giao diện nhưng vẫn làm sai resource.

### 17.6. Funnel metrics

Ví dụ:
- Catalog viewed.
- Template selected.
- Form completed.
- Review reached.
- Request accepted.
- Workflow completed.
- Service verified/used.

Funnel cho biết bước nào mất người dùng, nhưng cần segment theo role, template, provider, environment và experience level. Không đưa user ID hoặc resource name vào metric labels.

## 18. Telemetry cho journey và privacy

Instrument event theo task lifecycle:
- journey_started
- template_selected
- form_validation_failed
- request_submitted
- operation_accepted
- operation_terminal
- resource_verified
- task_abandoned
- help_opened
- retry_clicked
- support_requested

Event nên có:
- Event name/version.
- Journey/task type.
- Template/profile category.
- Role cohort đã được kiểm soát.
- Outcome/reason code.
- Duration bucket.
- Correlation ID có kiểm soát.
- Timestamp.

Không thu:
- Secret/token.
- Raw form content không cần thiết.
- Source code/repository contents.
- Sensitive tenant data.
- Keystrokes hoặc screen recording ngoài consent/scope.

### 18.1. Event semantics

request_submitted không đồng nghĩa task_completed. operation_terminal cũng chưa chắc task usable nếu còn hậu điều kiện khác. Định nghĩa event và funnel theo contract, tránh double-count khi event duplicate.

### 18.2. Segment không tạo cardinality explosion

Dùng bounded dimensions như task type, outcome, role cohort, provider class và region group. Không dùng request ID, service name, email hoặc arbitrary error message làm metric labels.

## 19. Chọn sample và chạy usability research

### 19.1. Participant selection

Chọn người tham gia đại diện cho:
- Vai trò.
- Kinh nghiệm.
- Team size/maturity.
- Tần suất sử dụng.
- Accessibility needs.
- Các workflow quan trọng.

Số lượng participant phụ thuộc mục tiêu, độ đa dạng và nghiên cứu định tính/định lượng. Một vài session có thể phát hiện vấn đề lớn, nhưng không đủ để khẳng định tỷ lệ success chính xác cho toàn population.

### 19.2. Scenario design

Một scenario tốt:
- Có bối cảnh hợp lý.
- Nêu mục tiêu và constraints.
- Không tiết lộ từng bước UI.
- Có một outcome có thể xác minh.
- Có test data an toàn.
- Không yêu cầu participant thực hiện production change.

Ví dụ: “Bạn cần tạo một service staging thuộc team payments, có database và health endpoint. Hãy dùng portal để hoàn thành và cho biết khi nào bạn tin rằng service đã sẵn sàng.”

### 19.3. Observation notes

Ghi:
- First click.
- Navigation path.
- Hesitation.
- Backtracking.
- Wrong turns.
- Field errors.
- Questions asked.
- Help usage.
- Moderator intervention.
- Task outcome.
- Time.
- Confidence.
- Quotes đã được consent.

Không suy đoán động cơ người dùng; ghi hành vi quan sát được và câu nói thực tế.

## 20. Phân tích usability findings và severity

| Severity | Mô tả | Ví dụ |
|---|---|---|
| Critical | Ngăn task quan trọng hoặc tạo unsafe outcome | User tạo resource sai tenant |
| High | Phần lớn user không hoàn thành task chính | Không tìm thấy Create service |
| Medium | Có workaround nhưng gây nhầm/lãng phí | Owner field không giải thích format |
| Low | Khó chịu nhỏ, không cản task | Label/copy chưa nhất quán |
| Enhancement | Cơ hội cải thiện | Bulk action cho power user |

Mỗi finding nên có:
- Finding ID.
- Journey/step.
- Persona/role.
- Evidence (video/time/quote/test result).
- Frequency/severity.
- User/business impact.
- Root cause hypothesis.
- Recommendation.
- Owner.
- Acceptance criteria.
- Retest plan.

Không đánh severity chỉ theo số người phàn nàn; một lỗi hiếm nhưng có thể cấp quyền quá rộng vẫn critical.

## 21. Test data và environment strategy

Test task completion cần data đủ thật để thể hiện behavior, nhưng không dùng dữ liệu production nhạy cảm.

### 21.1. Test environment

- Isolated tenant/account/project.
- Provider sandbox hoặc quota giới hạn.
- Dedicated test identity/roles.
- Seeded teams/templates/policies.
- Deterministic fixture resources.
- Stable callback/webhook endpoints.
- Test secret values giả.
- Cleanup jobs và TTL.
- Observability riêng cho test run.
- Versioned environment configuration.

### 21.2. Test data lifecycle

Mỗi test run nên:
1. Tạo namespace/tenant/run ID.
2. Seed data có owner.
3. Thực hiện task.
4. Verify postconditions.
5. Ghi evidence.
6. Cleanup resources.
7. Verify cleanup.
8. Revoke temporary credentials.
9. Lưu report không chứa secret.

Nếu cleanup thất bại, tạo finding và owner; không để test resource tích tụ thành orphan.

### 21.3. Không phụ thuộc test order

Mỗi test phải có thể chạy độc lập hoặc khai báo dependency rõ. Dùng unique resource names theo run ID và idempotent fixture setup. Tránh test cùng sửa một catalog record hoặc quota.

## 22. Performance và perceived performance

Task có thể đúng nhưng quá chậm khiến người dùng bỏ dở.

Đo:
- First contentful/meaningful render theo journey.
- Time to interactive.
- Search result latency.
- Form validation latency.
- Submit acknowledgement latency.
- Status refresh delay.
- Time to task completion.
- Provider wait vs UI wait.
- Long tasks/main-thread blocking.

### 22.1. Skeleton, optimistic UI và progress

- Skeleton dùng khi layout đã biết.
- Optimistic UI chỉ dùng cho thay đổi có thể rollback hoặc được xác nhận.
- Sau submit, hiển thị ACCEPTED khi durable acceptance đã xảy ra.
- Không hiển thị READY trước provider/postcondition verification.
- Progress step dựa trên workflow evidence.
- Stale state cần timestamp.

### 22.2. Performance dưới degraded conditions

Test với:
- Slow API.
- High latency.
- Queue backlog.
- Search index stale.
- Provider rate limiting.
- Reconnect sau offline.
- Large catalog.
- Nhiều status polling tabs.

Không để polling UI tạo thêm load storm khi backend đang degraded. Dùng backoff, caching phù hợp và visibility-aware polling.

## 23. Kiểm thử search, navigation và information architecture

Developer thường bắt đầu bằng việc tìm capability, không phải từ một URL đã biết.

Test:
- Search theo tên service/template/capability.
- Synonyms và từ khóa domain.
- Filter theo owner, environment, lifecycle.
- Empty/no-result state.
- Typo và partial match.
- Keyboard navigation trong results.
- Search permission boundaries.
- Deep link tới resource/workflow.
- Breadcrumb/back navigation.
- Browser refresh trên nested route.
- Link tới docs/runbooks.
- Consistency giữa portal, CLI và API terminology.

### 23.1. Information scent

Tên category và template phải giúp người dùng dự đoán nơi cần click. Nếu “Managed Workload Bootstrap” thực chất là tạo HTTP service, hãy cung cấp tên theo mục tiêu và mô tả rõ. Không để internal team codename trở thành label chính cho developer.

### 23.2. Empty state

Empty state nên nói:
- Chưa có resource nào hay query không khớp?
- User có quyền tạo mới không?
- Có template nào được phép dùng?
- Bước tiếp theo là gì?
- Nếu không có quyền, liên hệ ai?

Không hiển thị empty state khi API lỗi hoặc user không có quyền đọc.

## 24. Test strategy cho release và regression

Mỗi thay đổi UI/flow cần xác định risk:
- Copy/label.
- Navigation/layout.
- Form schema.
- Policy/permission.
- Provider integration.
- Workflow state semantics.
- Resource lifecycle.
- Accessibility.
- API contract.
- Template version.

### 24.1. Release gates

Một ví dụ gate:
- Unit/component tests pass.
- API/contract tests pass.
- Critical E2E journeys pass.
- No critical accessibility blocker.
- No critical visual regression.
- Permission/tenant isolation tests pass.
- Error/degraded-state tests pass.
- Task success/usability findings within agreed threshold.
- No unresolved critical/high findings without explicit risk acceptance.
- Telemetry and rollback path available.

Gate cần xác định owner và evidence; không chỉ check CI badge.

### 24.2. Progressive rollout

- Internal dogfood.
- Small developer cohort.
- One team/tenant canary.
- Broader rollout.
- General availability.

Theo dõi task completion, errors, support contacts, abandonment và rollback signals. Nếu task success giảm, dừng rollout dù technical uptime vẫn xanh.

### 24.3. Feature flag và migration

Khi đổi form/schema/navigation:
- Version test data.
- Hỗ trợ old/new route trong rollout.
- Không mất draft input.
- Đảm bảo deep links.
- Đo cohort behavior.
- Có rollback/disable flag.
- Re-test accessibility.

## 25. Manual exploratory testing

Automation không thể thay thế exploratory testing cho mọi trạng thái mới.

Một session exploratory có thể tập trung:
- Tìm đường hoàn thành task không có hướng dẫn.
- Thử input bất thường.
- Chuyển tab giữa workflow.
- Reload khi provisioning.
- Hết session giữa form.
- Thay role trong hai browser contexts.
- Network disconnect.
- Provider degraded.
- Large/long names.
- Keyboard-only.
- Screen reader.
- Browser back/forward.
- Duplicate submit.
- Cancel khi provider operation đang chạy.

Dùng charter time-boxed, ghi evidence và không biến exploratory session thành thao tác destructive trên production.

## 26. Runbook xử lý task completion regression

1. Xác định journey/task type và cohort bị ảnh hưởng.
2. Kiểm tra funnel từ start tới terminal outcome.
3. Phân biệt UI error, API failure, provider failure và policy denial.
4. Xem browser/network traces và correlation IDs.
5. Reproduce trong isolated tenant với cùng role/template/profile.
6. Kiểm tra state transitions, form input và API contract.
7. Kiểm tra resource side effects/duplicate.
8. Xác định workaround an toàn nếu có.
9. Disable feature/roll back nếu critical task hoặc safety bị ảnh hưởng.
10. Sửa root cause và bổ sung regression test.
11. Chạy accessibility/usability retest nếu interaction thay đổi.
12. Theo dõi cohort sau rollout và xác nhận task success phục hồi.

Không yêu cầu người dùng submit lại request khi outcome trước đó UNKNOWN. Reconcile trước khi retry.

## 27. Kiểm thử task completion: ma trận mẫu

| Journey | Happy path | Negative/degraded | Accessibility | Outcome evidence |
|---|---|---|---|---|
| Create service | Template → form → review → submit | Name conflict, policy deny, provider unavailable | Keyboard, labels, errors | Catalog, repo, workflow |
| Provision database | Chọn profile/region | Quota 429, timeout-after-create | Screen reader status | Provider ID, config, binding |
| Deploy | Select revision → deploy | Build fail, rollout timeout | Focus/status updates | Deployment revision, health |
| Manage ownership | Change team owner | No permission, stale team | Confirmation/dialog | Catalog + IAM audit |
| Rotate secret | Request rotation | KMS unavailable, partial rollout | Accessible confirmation | Secret version, consumer status |
| View service health | Open status/dashboard | No data, stale telemetry | Table/chart alternatives | Source timestamp, query result |
| Cleanup preview | Retire resource | Active workload, delete timeout | Destructive confirmation | Provider absence, ledger |
| Recover workflow | Open operation details | UNKNOWN, NEEDS_ATTENTION | Status announcement | Reconciliation evidence |

### 27.1. Coverage dimensions

Cho mỗi journey, chọn:
- Persona/role.
- Tenant.
- Template/profile.
- Provider/region.
- Browser/viewport.
- Network state.
- Workflow state.
- Dependency health.
- Accessibility mode.
- Data freshness.

Dùng risk-based coverage thay vì nhân toàn bộ dimensions thành tổ hợp khổng lồ.

## 28. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ kiểm tra page load | Không biết user có hoàn thành task | E2E theo journey và postconditions |
| Toast success được coi task success | Resource có thể chưa sẵn sàng | Verify backend/provider state |
| Chỉ test happy path | Không biết degraded/error behavior | State/negative test matrix |
| Persona chỉ có power users | Onboarding UX kém không được phát hiện | Sample theo role/experience |
| Moderator hướng dẫn từng click | Kết quả usability bị bias | Task scenario không dẫn đường |
| Chỉ đo satisfaction | Không biết task có đúng không | Task success + satisfaction |
| Không tách system wait và active time | Đánh giá sai UI performance | Đo cả hai |
| E2E dùng selector CSS mong manh | Flaky khi refactor UI | Role/label/accessibility selectors |
| Dùng fixed sleep | Chậm và không ổn định | Wait theo observable condition |
| Retry test che flaky behavior | CI xanh giả | Flaky triage/owner |
| Accessibility chỉ dùng scanner | Bỏ sót keyboard/screen reader issues | Manual + assistive-tech tests |
| Test bằng production data | Rò rỉ dữ liệu | Synthetic isolated fixtures |
| Test cleanup không verify | Orphan resources/cost | Final inventory scan |
| Status UI không kiểm tra UNKNOWN | Duplicate resubmit | Safe retry contract |
| Không test multi-tenant UI cache | Metadata leakage | Cross-tenant tests |
| Visual snapshots quá nhiều mask | Che regression | Mask tối thiểu, review diff |
| Empty state che API error | Người dùng hiểu sai | Separate no-data/error states |
| Progress phần trăm giả | False confidence | Step evidence/timestamps |
| Không kiểm tra deep links/refresh | Workflow mất context | Navigation/session E2E |
| Không retest sau rollout | Regression lặp lại | Cohort telemetry và acceptance gate |

## 29. Checklist kiểm thử khả dụng và task completion

Trước khi phát hành một critical journey, hãy xác nhận:

1. **Persona:** role, kinh nghiệm và bối cảnh người dùng đã rõ?
2. **Task statement:** mục tiêu user và postconditions có thể xác minh?
3. **Preconditions:** role, quota, template, provider và test data hợp lệ?
4. **Journey map:** entry point, steps, decision points và exit criteria?
5. **Task outcome:** phân biệt unassisted, assisted, partial, failed, abandoned và unsafe?
6. **Usability:** label, navigation, terminology, help và error recovery?
7. **Accessibility:** keyboard, screen reader, focus, contrast, zoom/reflow?
8. **Functional:** form validation, server validation, dialog, search và status?
9. **Async:** accepted/queued/running/unknown/terminal semantics?
10. **Idempotency:** double click, refresh, retry và multi-tab?
11. **Permission:** role/tenant isolation, denied state và no data leakage?
12. **Degraded:** provider outage, stale cache, no data, partial success?
13. **Automation:** unit/component/contract/E2E/visual/a11y coverage?
14. **Browser/device:** supported browser, viewport, locale và network?
15. **Metrics:** task success, time-on-task, error, recovery, abandonment, SEQ/SUS?
16. **Privacy:** consent, data minimization, secret redaction và retention?
17. **Test environment:** isolated tenant, quota, fixtures và cleanup?
18. **Release gate:** critical journeys và safety controls có evidence?
19. **Regression:** findings đã được fix và retest?
20. **Ownership:** test owner, journey owner, support path và rollback decision?

### Bài tập thực hành: kiểm thử journey tạo và triển khai service cho developer mới

IDP có portal với các capability:
- Service catalog và template registry.
- Form tạo service HTTP.
- Policy/quota validation.
- Git provider tạo repository.
- Cloud provider cấp PostgreSQL.
- Secret manager bind credential.
- Kubernetes deploy workload.
- Observability onboarding và dashboard.

Một developer mới thuộc team payments cần tạo service invoice-api trong staging, có PostgreSQL, health endpoint và dashboard. Trong test session:
- Developer mất 2 phút để tìm template.
- Form owner không nói rõ cần team slug hay email.
- Submit trả 202 nhưng UI hiển thị “Service created”.
- Cloud provider timeout sau khi có thể đã tạo database.
- Nút Retry vẫn hoạt động.
- Screen reader không thông báo status thay đổi.
- Catalog projection chậm 3 phút.
- Developer không biết endpoint đã usable chưa.

Hãy thiết kế:

**A — Task contract:** persona, goal, preconditions, inputs, postconditions, safety constraints và evidence.

**B — Journey map:** entry point, template discovery, form, review, submit, async progress, readiness verification và next actions.

**C — Usability study:** viết scenario không dẫn click, moderator script, observation sheet và câu hỏi SEQ/confidence.

**D — UI state model:** định nghĩa ACCEPTED, QUEUED, RUNNING, UNKNOWN, VERIFYING, DEGRADED, SUCCEEDED và NEEDS_ATTENTION; copy cho từng trạng thái.

**E — Accessibility:** kiểm tra keyboard, screen reader announcements, focus, labels, errors, contrast và zoom.

**F — Automation:** chọn unit/component/contract/E2E/visual/a11y tests; viết ví dụ E2E kiểm tra request ID và terminal postconditions.

**G — Failure injection:** test timeout-after-create, 429, stale catalog, session expiry, duplicate submit, policy deny và status projection lag.

**H — Metrics:** định nghĩa task success, active/elapsed time, error/recovery, abandonment, funnel và support-assisted completion.

**I — Security/data:** thiết kế isolated tenant, synthetic fixtures, secret redaction, cross-tenant tests và cleanup.

**J — Release gate:** đặt pass/fail criteria, severity, owner, canary rollout và retest plan.

Đầu ra cần có task contract, journey map, usability protocol, UI state/message matrix, accessibility checklist, automation strategy, metrics dashboard, test matrix, release gate và action tracker. Đánh giá thành công khi developer mới có thể **tìm đúng template, tạo đúng service, hiểu trạng thái bất đồng bộ, không gửi request trùng, xác minh service usable và hoàn thành bằng keyboard/assistive technology trong phạm vi hỗ trợ**.

**Khả dụng của IDP được chứng minh bằng công việc người dùng hoàn thành, không phải số màn hình tải thành công.** Khi mỗi journey có task contract, evidence cho postconditions, accessibility coverage, test layers phù hợp và metrics đo được, đội nền tảng có thể phát hiện sớm nơi developer bị mắc kẹt, giảm thao tác sai và cải thiện trải nghiệm mà vẫn giữ an toàn cho tài nguyên và quyền truy cập.

