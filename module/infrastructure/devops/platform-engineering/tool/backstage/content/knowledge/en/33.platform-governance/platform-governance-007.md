# Thu nhận phản hồi và đo mức sử dụng từng khả năng

## 1. Vì sao cần đo mức sử dụng và thu nhận phản hồi?

Trong module **DEVOPS_BACKSTAGE**, người học xây dựng cổng thông tin lập trình viên với Backstage, kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ. Portal còn có thể tích hợp công cụ DevOps, plugin nội bộ, danh tính và quy trình vận hành an toàn.

Khi portal đi vào sử dụng, số lượng page view hoặc số người đăng nhập chưa đủ để biết nền tảng có giúp developer hoàn thành công việc hay không. Một catalog page có thể được mở nhiều lần nhưng owner metadata vẫn thiếu. Template có thể được khởi chạy thường xuyên nhưng task thất bại ở bước publish repository. TechDocs có nhiều lượt xem nhưng developer vẫn phải hỏi cùng một câu trong chat. Plugin CI/CD có thể hiển thị trạng thái pipeline nhưng không giúp giảm thời gian tìm lỗi.

Quản trị nền tảng cần trả lời các câu hỏi cụ thể:

- Developer có tìm thấy service mình cần không?
- Entity có owner và thông tin vận hành đáng tin cậy không?
- Developer có dùng template để tạo service mới và hoàn thành quy trình không?
- TechDocs có giúp tìm câu trả lời mà không cần nhờ người khác không?
- Plugin tích hợp có được dùng trong công việc hằng ngày không?
- Những bước nào gây lỗi, bỏ dở hoặc mất nhiều thời gian?
- Nhóm người dùng nào chưa tiếp cận được portal hoặc một capability?
- Phản hồi nào chỉ ra vấn đề về UX, dữ liệu, quyền, độ tin cậy hoặc quy trình?
- Sau khi cải tiến, hành vi và kết quả có thay đổi không?

Bài học này xây dựng một hệ thống đo lường kết hợp telemetry định lượng và phản hồi định tính. Mục tiêu là đo kết quả sử dụng của từng capability, phát hiện điểm nghẽn, bảo vệ quyền riêng tư và đưa bằng chứng vào quyết định cải tiến nền tảng.

Sau bài học, người học có thể:

1. Xác định outcome và câu hỏi đo lường cho từng capability.
2. Thiết kế event taxonomy nhất quán cho portal.
3. Xác định event schema và versioning.
4. Instrument frontend và backend mà không thu thập dữ liệu nhạy cảm.
5. Đo adoption, activation, engagement, task success và time-to-value.
6. Đánh giá riêng Software Catalog, Templates, TechDocs và plugin.
7. Thu nhận phản hồi qua in-product feedback, survey và interview.
8. Xây dựng dashboard theo capability, cohort và thời gian.
9. Kiểm soát chất lượng dữ liệu, bias và bot traffic.
10. Thiết lập privacy, consent, access và retention.
11. Chuyển insight thành backlog có owner và tiêu chí xác minh.
12. Đánh giá tác động của cải tiến sau khi phát hành.

## 2. Đo outcome thay vì chỉ đếm lượt truy cập

### 2.1. Activity metric và outcome metric

Activity metric cho biết người dùng đã làm gì. Outcome metric cho biết công việc có được hoàn thành tốt hơn không.

| Activity metric | Outcome metric tương ứng |
|---|---|
| Catalog page views | Tỷ lệ developer tìm được service và owner cần thiết |
| Search queries | Tỷ lệ truy vấn dẫn tới entity phù hợp |
| Template task starts | Tỷ lệ repository được tạo và onboarding hoàn tất |
| TechDocs page views | Tỷ lệ câu hỏi được giải quyết qua tài liệu |
| Plugin card views | Tỷ lệ người dùng hoàn thành hành động DevOps trong portal |
| Login count | Tỷ lệ người dùng mục tiêu sử dụng capability để hoàn thành nhiệm vụ |
| Feedback submissions | Tỷ lệ vấn đề được phân loại, xử lý và xác minh |

Một activity metric cao có thể phản ánh nhu cầu thực, nhưng cũng có thể phản ánh UX khó hiểu khiến người dùng phải thử đi thử lại. Luôn kết hợp activity với success, failure, time và feedback.

### 2.2. Bắt đầu bằng câu hỏi quản trị

Trước khi thêm event, viết rõ câu hỏi cần trả lời:

- Capability nào đang được sử dụng?
- Ai là nhóm người dùng mục tiêu?
- Hành động nào thể hiện adoption có ý nghĩa?
- Thế nào là một lần hoàn thành thành công?
- Có thể đo được thời gian hoặc mức giảm friction không?
- Hành vi nào có thể gây hiểu nhầm nếu chỉ đếm số lượng?
- Quyết định nào sẽ thay đổi nếu metric tăng hoặc giảm?

Nếu không có quyết định nào gắn với metric, cân nhắc không thu thập event đó.

### 2.3. Measurement canvas

Mỗi capability nên có một measurement canvas:

| Trường | Nội dung |
|---|---|
| Capability | Catalog, Template, TechDocs hoặc plugin |
| Target user | Developer, service owner, platform operator |
| User job | Công việc cần hoàn thành |
| Desired outcome | Kết quả mong muốn |
| Activation event | Hành động đầu tiên có giá trị |
| Success event | Bằng chứng công việc hoàn tất |
| Failure/friction | Lỗi, bỏ dở hoặc bước lặp |
| Guardrail | Privacy, reliability, permission, data quality |
| Data owner | Nhóm chịu trách nhiệm metric |
| Review cadence | Hằng tuần, tháng hoặc theo release |

## 3. Capability map của Backstage portal

### 3.1. Software Catalog

Catalog giúp developer tìm và hiểu service, system, API, resource và owner.

Câu hỏi đo lường:

- Bao nhiêu service có owner hợp lệ?
- Developer có tìm thấy entity cần thiết không?
- Search result có dẫn tới entity phù hợp không?
- Người dùng có mở TechDocs, source repository hoặc dependency từ entity page không?
- Có entity nào thường xuyên bị đánh dấu thiếu metadata hoặc stale không?
- Developer có liên hệ được đúng owner không?

Không coi page view là bằng chứng catalog data chính xác. Cần đo coverage và freshness của metadata song song với hành vi người dùng.

### 3.2. Software Templates

Templates giúp developer tạo service hoặc resource theo chuẩn.

Câu hỏi đo lường:

- Template nào được chọn?
- Bao nhiêu task bắt đầu, hoàn thành, thất bại hoặc bị bỏ dở?
- Bước nào có tỷ lệ lỗi cao?
- Repository được publish có hợp lệ không?
- Component có được đăng ký vào Catalog không?
- Người dùng mất bao lâu từ lúc bắt đầu tới lúc có repository usable?
- Người dùng có phải tạo lại hoặc sửa nhiều file thủ công không?

Một task thành công không nhất thiết là sản phẩm cuối cùng đã sẵn sàng production. Xác định success boundary theo quy trình của template.

### 3.3. TechDocs

TechDocs cung cấp tài liệu kỹ thuật gần source code.

Câu hỏi đo lường:

- Tài liệu nào được xem và tìm kiếm?
- Developer có tìm thấy nội dung cần thiết không?
- Search có trả kết quả hữu ích?
- Người dùng có mở liên kết tới runbook hoặc architecture không?
- Có trang lỗi thời hoặc thiếu owner không?
- Câu hỏi support nào vẫn lặp lại dù đã có tài liệu?

Không kết luận tài liệu hữu ích chỉ từ thời gian ở trang. Thời gian dài có thể là đọc sâu hoặc không tìm thấy câu trả lời.

### 3.4. Plugin và tích hợp DevOps

Plugin có thể hiển thị CI/CD, Kubernetes, cloud, observability, security scan hoặc incident information.

Câu hỏi đo lường:

- Plugin nào được dùng bởi nhóm nào?
- Người dùng có hoàn thành action trong portal không?
- Dữ liệu có mới và chính xác không?
- Request tới backend/plugin có thành công không?
- Có permission denial hoặc endpoint failure không?
- Plugin có giúp giảm chuyển đổi giữa nhiều công cụ không?

Phân biệt view-only plugin với plugin có action thay đổi hệ thống. Event action cần thể hiện rõ mức tác động.

### 3.5. Identity và trải nghiệm truy cập

Đo:

- Tỷ lệ người dùng mục tiêu đăng nhập thành công.
- Tỷ lệ session hết hạn hoặc callback lỗi.
- Tỷ lệ permission denial theo capability.
- Nhóm người dùng không thể truy cập chức năng cần thiết.
- Thời gian từ login tới tác vụ đầu tiên.

Không ghi password, access token, raw group membership hoặc claim nhạy cảm vào analytics event.

## 4. Framework đo lường: Reach, Activation, Engagement, Success, Retention

### 4.1. Reach — tiếp cận

Reach trả lời có bao nhiêu người trong nhóm mục tiêu đã tiếp cận portal hoặc capability.

Ví dụ:

~~~text
capability_reach =
  distinct_eligible_users_with_qualifying_event
  / distinct_eligible_users
~~~

Định nghĩa eligible users rõ ràng: developer đang hoạt động, thuộc team đã onboard hoặc có quyền dùng capability. Không lấy toàn bộ employee directory làm mẫu số nếu nhiều người không cần portal.

### 4.2. Activation — bắt đầu có giá trị

Activation là hành động đầu tiên chứng minh người dùng đã hiểu cách dùng capability.

Ví dụ:

- Catalog: mở entity thuộc service mình cần và xem owner hoặc dependency.
- Template: khởi chạy template và cung cấp input hợp lệ.
- TechDocs: mở trang tài liệu liên quan tới task.
- Kubernetes plugin: xem workload của một component mà mình được phép truy cập.

Không chọn page view chung làm activation nếu nó không chứng minh user đã đạt một bước có ý nghĩa.

### 4.3. Engagement — sử dụng có ý nghĩa

Engagement đo tần suất hoặc độ sâu sử dụng trong một khoảng thời gian. Có thể đo weekly active capability users, số task thành công, số lần quay lại hoặc số entity được khám phá.

Không tối ưu số lần click. Mục tiêu là giảm số bước cần thiết để hoàn thành công việc.

### 4.4. Task success — hoàn thành nhiệm vụ

Một task success cần có success event rõ ràng.

Ví dụ với Template:

- Task được tạo.
- Tất cả step bắt buộc thành công.
- Repository được publish.
- Catalog entity được đăng ký hoặc có thể đăng ký theo quy trình.
- Không có side effect chưa hoàn tất.

Ví dụ với TechDocs:

- User mở tài liệu.
- Tìm được nội dung hoặc mở đúng runbook.
- Feedback cho biết câu hỏi đã được giải quyết.

Nếu không thể quan sát outcome cuối cùng, dùng proxy metric và ghi rõ giới hạn.

### 4.5. Retention — quay lại

Retention cho biết người dùng tiếp tục dùng capability khi có nhu cầu thực tế. Không phải capability nào cũng cần dùng hằng ngày. Template có thể được dùng một lần khi tạo service; TechDocs có thể được dùng theo incident; Catalog có thể được dùng thường xuyên.

Chọn retention window theo job-to-be-done, không áp cùng một weekly retention target cho mọi capability.

### 4.6. Time-to-value — thời gian tới giá trị

Ví dụ:

~~~text
time_to_value =
  timestamp(success_event) - timestamp(start_event)
~~~

Với Template, có thể đo từ lúc task bắt đầu đến khi repository sẵn sàng. Với Catalog, đo từ search tới khi user mở entity phù hợp hoặc liên hệ owner. Cần loại trừ thời gian chờ external approval nếu không thuộc phạm vi portal.

## 5. Thiết kế event taxonomy

### 5.1. Nguyên tắc đặt tên

Event name nên:

- Mô tả hành động đã xảy ra.
- Dùng một quy ước thống nhất.
- Không chứa user ID, email hoặc resource secret.
- Có thể phân tích theo capability.
- Không phụ thuộc cách UI được render.
- Giữ ổn định qua thay đổi nhỏ của giao diện.

Có thể dùng dạng capability.action hoặc domain.object.action. Chọn một convention cho toàn portal.

Ví dụ:

| Capability | Event name | Ý nghĩa |
|---|---|---|
| Portal | portal.session_started | Session portal bắt đầu |
| Catalog | catalog.search_submitted | Search được gửi |
| Catalog | catalog.entity_opened | Entity page được mở |
| Catalog | catalog.owner_link_opened | Người dùng mở liên kết owner |
| Template | template.task_started | Scaffolder task bắt đầu |
| Template | template.task_completed | Task hoàn tất |
| Template | template.task_failed | Task thất bại |
| Template | template.task_abandoned | Task bị bỏ dở theo định nghĩa |
| TechDocs | techdocs.document_opened | Tài liệu được mở |
| TechDocs | techdocs.search_submitted | Search tài liệu được gửi |
| Plugin | plugin.view_opened | View plugin được mở |
| Plugin | plugin.action_completed | Action plugin hoàn tất |
| Identity | identity.login_failed | Login thất bại |
| Feedback | feedback.submitted | Feedback được gửi |

Tên event là ví dụ. Giữ tên ngắn, có định nghĩa và versioned schema.

### 5.2. Không phát event cho mọi render

React component có thể render lại nhiều lần do state update. Nếu event được phát trong render body, analytics sẽ đếm trùng.

Chỉ phát event khi có hành động hoặc lifecycle có định nghĩa rõ, ví dụ:

- User submit search.
- User click mở entity.
- Scaffolder task chuyển trạng thái.
- Backend xác nhận action thành công.
- Feedback form được submit.

Page view cần cơ chế deduplication hoặc route transition tracking phù hợp.

### 5.3. Event taxonomy cần owner

Mỗi event có:

- Event name.
- Capability.
- Trigger definition.
- Required properties.
- Optional properties.
- Data classification.
- Owner.
- Schema version.
- Retention.
- Dashboard/metric sử dụng event.

Không thêm event mới chỉ vì muốn đo một click tạm thời mà không có owner và mục đích.

## 6. Event schema dùng chung

### 6.1. Trường chuẩn

Một event có thể dùng cấu trúc:

~~~json
{
  "event_name": "catalog.entity_opened",
  "schema_version": 1,
  "occurred_at": "2026-12-01T00:00:00Z",
  "capability": "software-catalog",
  "environment": "production",
  "actor": {
    "subject_ref": "pseudonymous-user-ref",
    "team_ref": "platform-team-ref"
  },
  "context": {
    "entity_kind": "Component",
    "entity_namespace": "default",
    "entity_ref": "component:default/payments-api",
    "source": "search-results"
  },
  "correlation_id": "non-secret-correlation-id"
}
~~~

Đây là schema minh họa. Không đưa email, tên thật, token, session cookie, raw query có thể chứa dữ liệu nhạy cảm hoặc payload nghiệp vụ vào event.

### 6.2. Trường cần thiết

| Field | Mục đích | Lưu ý |
|---|---|---|
| event_name | Phân loại hành động | Tên ổn định |
| schema_version | Tiến hóa schema | Tăng khi thay đổi không tương thích |
| occurred_at | Thời điểm event | UTC, đồng bộ clock |
| capability | Phân nhóm dashboard | Giá trị từ allowlist |
| environment | Tách dev/staging/prod | Không lấy tùy ý từ client |
| actor_ref | Phân tích user/cohort | Pseudonymous và có access control |
| team_ref | Phân tích adoption theo team | Chỉ khi có mục đích và policy |
| entity_ref | Đối tượng catalog liên quan | Tránh resource nhạy cảm |
| outcome | success/failure/denied/abandoned | Giá trị enum |
| duration_ms | Thời gian tác vụ | Không gửi nếu không đo chính xác |
| correlation_id | Nối event với trace | Không chứa secret |

### 6.3. Schema evolution

- Thêm optional field có thể tương thích nếu consumer bỏ qua field lạ.
- Không đổi ý nghĩa của field đang dùng mà không version.
- Không đổi enum tùy tiện.
- Document default và null behavior.
- Consumer phải chấp nhận event cũ trong migration window.
- Dashboard phải biết schema version nếu metric phụ thuộc field mới.

### 6.4. Event validation

CI hoặc ingestion pipeline có thể kiểm tra:

- Event name nằm trong registry.
- Required properties có mặt.
- Timestamp parse được.
- Enum hợp lệ.
- Kích thước payload trong giới hạn.
- Không có field cấm.
- Schema version được hỗ trợ.
- Không có high-cardinality label ngoài policy.

## 7. Instrument frontend Backstage

### 7.1. Chọn đúng điểm phát event

Frontend event phù hợp để đo:

- Search submit.
- Entity page open.
- Tab selection.
- Template form start.
- Documentation navigation.
- Plugin view open.
- Feedback interaction.

Không dùng frontend event làm bằng chứng cuối cùng cho task backend đã thành công. User có thể click nút nhưng backend task vẫn fail.

### 7.2. Dùng Analytics API theo phiên bản app

Backstage có Analytics API để plugin/app phát sự kiện theo cơ chế analytics đã cấu hình. API và extension có thể thay đổi theo release line; đọc package/type của phiên bản app đang pin.

Ví dụ TypeScript mang tính minh họa:

~~~tsx
import { useAnalytics } from '@backstage/core-plugin-api';

export function CatalogEntityLink() {
  const analytics = useAnalytics();

  const handleOpen = () => {
    analytics.captureEvent('click', 'Open catalog entity', {
      attributes: {
        capability: 'software-catalog',
        action: 'entity-open',
        source: 'search-results',
      },
    });
  };

  return <button onClick={handleOpen}>Open service</button>;
}
~~~

Kiểm tra chữ ký captureEvent và cách truyền attributes trong Backstage release đang dùng. Ví dụ minh họa cách gắn hành động và ngữ cảnh, không thay thế adapter/analytics backend thực tế.

### 7.3. Analytics context

Có thể gắn context ở cấp page hoặc plugin để phân biệt nguồn event:

- Capability.
- Plugin ID.
- Entity kind.
- Page/route category.
- Environment.
- Release version.

Không gắn raw URL nếu query string có thể chứa token, email, search term hoặc dữ liệu nội bộ. Chỉ gửi route template đã chuẩn hóa.

### 7.4. Search event

Đối với Catalog search:

- Phát event khi user submit query.
- Ghi số lượng kết quả hoặc bucket kết quả nếu được phép.
- Ghi filter category theo allowlist.
- Không lưu raw query nếu có thể chứa tên khách hàng hoặc thông tin nhạy cảm.
- Đo click-through và search refinement.
- Đo zero-result rate.

Ví dụ event context:

~~~json
{
  "event_name": "catalog.search_submitted",
  "capability": "software-catalog",
  "context": {
    "filter_type": "kind",
    "filter_value": "Component",
    "result_count_bucket": "1-5"
  }
}
~~~

Nếu cần phân tích search term, áp dụng data classification, redaction, retention ngắn và quyền truy cập riêng. Ưu tiên từ khóa chuẩn hóa hoặc category thay vì raw text.

### 7.5. Page view và duplicate event

Page view có thể phát sinh khi user điều hướng route, browser refresh, component remount, tab thay đổi hoặc SPA route thay đổi nhưng document không reload.

Định nghĩa rõ page view là navigation mới hay mỗi mount. Dùng route transition và event ID/deduplication để tránh đếm trùng. Không phát page view trong component render.

## 8. Instrument backend và task outcome

### 8.1. Backend là nguồn sự thật cho kết quả

Backend nên phát event khi có outcome đáng tin cậy:

- Scaffolder task completed/failed.
- Repository publish success/failure.
- Catalog registration success/failure.
- Plugin action completed/denied.
- Integration request timeout/error.
- TechDocs build/publish result.

Frontend có thể phát task_started; backend phát task_completed hoặc task_failed.

### 8.2. Correlation ID

Dùng correlation ID để nối:

- Frontend action.
- Backstage backend request.
- Scaffolder task.
- External API request.
- Audit log hoặc trace.

Correlation ID phải không chứa credential và không thay thế authorization. Chỉ cho phép người có quyền phù hợp truy cập trace/log chi tiết.

### 8.3. Idempotency và duplicate

Backend retry có thể phát cùng một outcome nhiều lần. Dùng event ID, task ID hoặc idempotency key để deduplicate.

Không tính task completion bằng số callback nhận được nếu backend có retry. Một task chỉ có một terminal outcome theo state machine, trừ khi event mô tả attempt riêng.

### 8.4. Event outcome

Dùng enum thống nhất:

- success
- failure
- denied
- cancelled
- abandoned
- timeout
- partial

Phân biệt failure do người dùng hủy với failure kỹ thuật. Không gộp permission denied vào lỗi hệ thống nếu muốn đo chất lượng plugin.

## 9. Metric cho Software Catalog

### 9.1. Catalog adoption

Ví dụ:

~~~text
catalog_active_users_30d =
  distinct users with catalog qualifying event in 30d

catalog_adoption_rate =
  catalog_active_users_30d / eligible_developers_30d
~~~

Định nghĩa qualifying event, eligible population và user identity theo policy. Có thể dùng team-level aggregation khi không cần phân tích cá nhân.

### 9.2. Metadata completeness

Đo tỷ lệ Component có các field bắt buộc:

- Owner hợp lệ.
- Lifecycle.
- System.
- Type.
- Description.
- Repository link.
- TechDocs reference nếu service cần docs.
- Dependency relation nếu policy yêu cầu.

~~~text
metadata_completeness =
  required_fields_valid / required_fields_expected
~~~

Có thể tính theo entity và theo field. Đừng gộp field không áp dụng vào mẫu số; định nghĩa applicability.

### 9.3. Metadata freshness

Đo thời gian từ lần cập nhật cuối hoặc lần ingest thành công. Catalog entity có thể còn tồn tại nhưng owner đã rời team hoặc repository đã đổi.

Cần xác định source of truth và SLA refresh. last updated do source system cung cấp có ý nghĩa khác với thời điểm Backstage ingest.

### 9.4. Search effectiveness

- Search zero-result rate.
- Search result click-through.
- Search refinement rate.
- Entity open after search.
- Time from search to relevant entity.
- Search abandonment.

Zero-result có thể do dữ liệu thiếu, quyền lọc kết quả, query parser hoặc taxonomy. Phân tích theo kind/filter và không lưu raw query không cần thiết.

### 9.5. Ownership effectiveness

Đo:

- Tỷ lệ entity có owner hợp lệ.
- Tỷ lệ owner link được mở.
- Tỷ lệ request liên hệ owner được xử lý nếu workflow có tracking.
- Số entity có owner unresolved.
- Thời gian từ ownership issue tới khi được sửa.

Page view của owner tab không chứng minh người dùng liên hệ được đúng nhóm. Cần outcome signal riêng nếu portal hỗ trợ contact workflow.

## 10. Metric cho Software Templates

### 10.1. Funnel template

Một funnel cơ bản:

1. Template list viewed.
2. Template selected.
3. Form submitted.
4. Task started.
5. Skeleton fetched.
6. Repository published.
7. Catalog entity registered.
8. CI bootstrap passed.
9. Developer confirmed first successful run.

Đo conversion giữa từng bước:

~~~text
step_conversion =
  unique_tasks_reaching_next_step
  / unique_tasks_entering_current_step
~~~

Dùng task ID hoặc correlation reference đã pseudonymize, không dùng repository URL private làm dimension công khai.

### 10.2. Task success rate

~~~text
template_success_rate =
  completed_tasks / started_tasks
~~~

Cần phân biệt task terminal states và task còn chạy. Chọn cohort theo thời điểm bắt đầu để tránh tính task chưa hoàn thành vào denominator quá sớm.

### 10.3. Failure by step

Phân loại failure theo step/action:

- fetch:template.
- publish repository.
- create pull request.
- register catalog entity.
- configure CI.
- provision resource.
- post-create action.

Đo tỷ lệ lỗi và thời gian xử lý theo action. Không chỉ nhìn tổng failure rate vì một step duy nhất có thể gây phần lớn friction.

### 10.4. Abandonment

Task bị bỏ dở có thể là:

- User đóng form trước submit.
- Task đang chạy quá lâu rồi bị hủy.
- User rời portal trong khi task vẫn chạy.
- Task không có terminal state do backend crash.

Định nghĩa abandonment theo timeout và state machine. Không kết luận user bỏ dở chỉ vì browser tab đóng.

### 10.5. Time-to-first-success

Đo từ lần đầu chọn template đến lần đầu repository/CI đạt trạng thái usable. Có thể cần correlation giữa scaffolder task, repository webhook và CI pipeline.

Nếu không có integration để xác minh CI, ghi rõ metric chỉ đo repository publish, không đo onboarding hoàn chỉnh.

## 11. Metric cho TechDocs

### 11.1. Discovery và usage

- Unique document readers.
- Document opens theo category.
- Search queries theo chủ đề chuẩn hóa.
- Navigation path.
- Link click tới runbook/architecture.
- Zero-result hoặc no-click search.
- Tỷ lệ docs được truy cập theo service.

Không chỉ xếp hạng tài liệu theo view count. Tài liệu incident có thể ít view nhưng rất quan trọng.

### 11.2. Helpfulness signal

Có thể hỏi sau khi người dùng đọc:

- Tài liệu có giải quyết câu hỏi không?
- Nội dung có mới và đúng không?
- Bước nào còn thiếu?
- Có thể hoàn thành task mà không cần hỏi hỗ trợ không?

Cho phép phản hồi ngắn và không bắt buộc. Tránh pop-up xuất hiện ở mọi page view gây survey fatigue.

### 11.3. Freshness và ownership

Đo:

- Document owner coverage.
- Last source update.
- Last successful build.
- Broken link count.
- Build failure rate.
- Pages chưa được review theo policy.
- Feedback issue chưa được xử lý.

Tách freshness của source khỏi freshness của published artifact. Source mới nhưng build/publish thất bại có thể khiến portal vẫn hiển thị tài liệu cũ.

### 11.4. Search-to-resolution

Có thể dùng proxy:

~~~text
docs_resolution_proxy =
  document_opened
  + helpful_feedback
  + no_repeat_search_in_short_window
~~~

Đây chỉ là proxy. Không kết luận chắc chắn user đã giải quyết vấn đề nếu không có outcome confirmation. Có thể kết hợp survey hoặc interview.

## 12. Metric cho plugin và tích hợp DevOps

### 12.1. Adoption theo plugin

Đo unique users hoặc teams đã dùng plugin trong khoảng thời gian phù hợp:

- GitHub/source control.
- CI/CD.
- Kubernetes.
- Cloud resource view.
- Observability.
- Security findings.
- Incident management.

Mẫu số là nhóm người có nhu cầu và quyền truy cập plugin đó, không phải tất cả developer.

### 12.2. Action success

Nếu plugin chỉ xem dữ liệu, đo data freshness, successful fetch và useful navigation. Nếu plugin thực hiện action, đo:

- Action started.
- Authorization passed/denied.
- Backend request success/failure.
- Downstream operation completed.
- User-visible confirmation.

Không coi HTTP 200 từ Backstage backend là bằng chứng downstream operation hoàn tất nếu backend chỉ nhận task hoặc queue message.

### 12.3. Plugin reliability

- Backend request success rate.
- p95/p99 response time.
- Downstream timeout.
- Authentication/permission failure.
- Rate limit.
- Stale data age.
- Plugin error boundary count.
- Frontend load failure.

Tách lỗi user không có quyền khỏi lỗi integration. Không tối ưu metric bằng cách che permission denial hoặc hiển thị dữ liệu mà user không được phép xem.

### 12.4. Cross-tool navigation

Một giá trị của portal là giảm chuyển đổi giữa các công cụ. Có thể đo số lần người dùng mở external tool link sau khi xem entity hoặc plugin, nhưng cần diễn giải cẩn thận: click external link có thể là hoàn thành tốt hoặc là portal thiếu capability.

Kết hợp feedback để hiểu vì sao người dùng rời portal.

## 13. Thu nhận phản hồi định tính

### 13.1. In-product feedback

Có thể đặt feedback ở:

- Catalog entity page.
- Template task completion/failure page.
- TechDocs page.
- Plugin error/empty state.
- Portal help menu.

Một form ngắn có thể hỏi:

- Bạn đang cố hoàn thành việc gì?
- Điều gì đã diễn ra?
- Bạn có hoàn thành được không?
- Bước nào khó nhất?
- Bạn muốn cải thiện điều gì?

Cho phép chọn category và thêm comment tự do. Comment tự do có thể chứa PII hoặc secret; cần cảnh báo người dùng không nhập credential và có quy trình redaction/access.

### 13.2. Contextual feedback

Feedback gắn với capability, version và event context giúp đội ngũ biết vấn đề xuất hiện ở đâu. Chỉ gắn metadata cần thiết:

- Capability.
- Page category.
- Plugin version.
- Environment.
- Outcome.
- Correlation reference.

Không tự động đính kèm toàn bộ URL, search query, entity payload hoặc browser storage.

### 13.3. Survey

Survey có thể đo:

- Ease of use.
- Confidence in metadata.
- Findability.
- Time saved (self-reported).
- Satisfaction.
- Missing capability.
- Trust in portal data.

Đặt câu hỏi trung lập, có lựa chọn không áp dụng và cho phép bỏ qua. Không hỏi leading question như "Portal giúp bạn tiết kiệm rất nhiều thời gian phải không?".

### 13.4. Interview

Phỏng vấn developer/service owner để hiểu:

- Workflow trước khi có portal.
- Điểm phải chuyển công cụ.
- Workaround hiện tại.
- Lý do không dùng template.
- Lý do không tin catalog metadata.
- Tài liệu nào khó tìm.
- Permission nào gây friction.
- Điều gì khiến họ quay lại công cụ cũ.

Dùng task-based interview: yêu cầu người tham gia thực hiện một công việc thật trong môi trường thử nghiệm và quan sát điểm vướng. Không yêu cầu họ chia sẻ secret hoặc production customer data.

### 13.5. Support channel và feedback intake

Có thể gom phản hồi từ issue tracker, chat channel, support ticket và portal form vào một backlog. Khi nhập, cần:

- Gắn capability.
- Gắn severity/impact.
- Loại bỏ secret/PII không cần.
- Ghi source và thời điểm.
- Deduplicate.
- Gán owner.
- Trạng thái triage.
- Liên kết với metric hoặc release nếu có.

Không coi số lượng complaint thấp là bằng chứng hài lòng; người dùng có thể đã bỏ dùng portal.

## 14. Dashboard theo capability

### 14.1. Executive overview

Dashboard tổng quan có thể hiển thị:

- Eligible users/teams.
- Portal reach.
- Active users theo capability.
- Task success rate.
- Metadata completeness.
- Template completion.
- TechDocs helpfulness.
- Plugin reliability.
- Top friction points.
- Feedback volume và resolution time.

Giữ metric ít nhưng có hành động. Không biến dashboard thành một bảng hàng trăm event count.

### 14.2. Capability dashboard

Mỗi capability cần:

- Adoption.
- Activation.
- Task success.
- Failure/abandonment.
- Time-to-value.
- User feedback.
- Reliability/data quality.
- Breakdown theo cohort/team/environment khi được phép.

### 14.3. Cohort analysis

So sánh:

- Team mới onboard và team đã dùng lâu.
- Service owner và developer.
- Team dùng template và team tự tạo repository.
- User có quyền đầy đủ và user gặp permission denial.
- Trước/sau khi cải tiến UX.
- Portal release version trước/sau.

Không so sánh cohort khác nhau về size, workload hoặc quyền mà không điều chỉnh denominator và context.

### 14.4. Dashboard không thay investigation

Metric bất thường cần drill-down tới:

- Event sample đã redacted.
- Request/trace reference.
- Backend log.
- Catalog processing status.
- Scaffolder task ID.
- TechDocs build ID.
- Plugin endpoint status.
- Release/config revision.

Chỉ cấp drill-down cho role được phép. Executive dashboard không cần expose user-level activity.

## 15. Data quality và measurement pitfalls

### 15.1. Duplicate events

Nguồn gây trùng:

- Component remount.
- Browser retry.
- Backend retry.
- Webhook delivery nhiều lần.
- User double-click.
- Task state update lặp.
- Event collector replay.

Dùng event ID, task ID, idempotency và deduplication window. Không dedupe mọi event cùng tên vì hai lần hành động riêng có thể hợp lệ.

### 15.2. Missing events

Event có thể mất do:

- Browser đóng trước khi gửi.
- Ad blocker hoặc network.
- Analytics backend unavailable.
- Consent chưa được cấp.
- Event schema bị reject.
- Queue backlog.
- Backend exception trước khi emit.

Đối chiếu frontend action với backend task records và pipeline logs. Không dùng analytics làm hệ thống audit duy nhất cho hành động nhạy cảm.

### 15.3. Bots và automated traffic

Portal có thể nhận traffic từ:

- Health checks.
- Synthetic monitoring.
- Browser automation.
- Crawlers.
- CI test.
- Service account.
- Scheduled jobs.

Gắn source type và loại automated traffic khỏi user adoption metrics khi phù hợp. Không loại mọi automation khỏi operational metrics; synthetic monitoring vẫn quan trọng cho reliability.

### 15.4. Denominator sai

Ví dụ adoption rate có thể bị thổi phồng nếu denominator chỉ là người đã login, trong khi target là toàn bộ developer cần capability. Ngược lại, denominator toàn công ty có thể làm tỷ lệ thấp giả tạo nếu nhiều nhân viên không phải đối tượng.

Ghi rõ eligible population và cách cập nhật membership.

### 15.5. Simpson's paradox và phân khúc

Metric tổng có thể tăng trong khi một team quan trọng giảm vì mix cohort thay đổi. Luôn xem breakdown theo team, role, region hoặc service class khi policy cho phép.

Không dùng quá nhiều segment nhỏ khiến dữ liệu có thể nhận diện cá nhân.

### 15.6. Metric gaming

Nếu mục tiêu chỉ là tăng page view, team có thể tạo thêm click mà không cải thiện công việc. Nếu target là giảm task time, có thể bỏ qua validation cần thiết.

Kết hợp outcome, quality và guardrail; không gắn incentive chỉ với một metric đơn.

## 16. Privacy, consent và data governance

### 16.1. Data minimization

Chỉ thu thập dữ liệu cần cho câu hỏi quản trị. Tránh:

- Email hoặc tên thật trong analytics stream.
- Raw access token/cookie.
- Password hoặc secret.
- Full search query nếu có thể chứa dữ liệu nhạy cảm.
- Source code hoặc repository contents.
- Customer data hoặc request payload.
- Raw IP nếu không có mục đích được phê duyệt.
- Detailed user activity vượt phạm vi cần thiết.

Ưu tiên pseudonymous actor reference, team-level aggregation và event context đã chuẩn hóa.

### 16.2. Pseudonymous identifier

Có thể dùng identifier giả danh để nối event trong một khoảng thời gian. Cần:

- Tách mapping identity thật khỏi analytics store.
- Hạn chế ai có quyền re-identify.
- Rotation hoặc scope theo policy.
- Không dùng hash email đơn giản làm ẩn danh tuyệt đối.
- Không đưa identifier vào URL public.

Pseudonymization giảm exposure nhưng không tự động biến dữ liệu thành anonymous. Kết hợp với retention, access control và aggregation.

### 16.3. Consent và transparency

Thông báo rõ:

- Loại telemetry thu thập.
- Mục đích.
- Ai có thể truy cập.
- Retention.
- Cách phản hồi hoặc yêu cầu theo policy.
- Khác biệt giữa telemetry bắt buộc cho security/reliability và product analytics tùy chọn.

Cách lấy consent và căn cứ xử lý dữ liệu phải theo chính sách tổ chức và luật áp dụng. Không tự suy diễn consent từ việc user đăng nhập.

### 16.4. Access control

- Analytics raw event: chỉ nhóm được phê duyệt.
- Aggregated dashboard: rộng hơn theo nhu cầu.
- User-level drill-down: cần mục đích và quyền riêng.
- Feedback free-text: giới hạn access, redaction và retention.
- Export: audit và approval theo policy.
- Identity mapping: tách khỏi analytics system.

Không cho mọi portal admin mặc nhiên xem mọi event cá nhân.

### 16.5. Retention và deletion

Định nghĩa retention riêng cho:

- Raw events.
- Aggregated metrics.
- Feedback text.
- Survey responses.
- Interview notes.
- Audit/security events.

Raw event thường cần thời gian ngắn hơn aggregate trend. Khi hết retention, xóa hoặc aggregate theo policy. Giữ dữ liệu audit/security theo yêu cầu riêng, không trộn với product analytics.

## 17. Feedback triage và governance operating loop

### 17.1. Phân loại phản hồi

Có thể dùng nhóm:

- Discoverability: khó tìm capability/entity/docs.
- Correctness: metadata hoặc dữ liệu sai.
- Usability: workflow nhiều bước hoặc khó hiểu.
- Reliability: plugin/API lỗi.
- Performance: chậm hoặc timeout.
- Access: thiếu quyền hoặc identity mapping sai.
- Coverage: thiếu template, docs hoặc integration.
- Trust: người dùng không tin dữ liệu.
- Request: nhu cầu capability mới.

### 17.2. Ưu tiên

Đánh giá theo:

- Impact tới công việc.
- Số team/user bị ảnh hưởng.
- Severity và urgency.
- Frequency.
- Workaround cost.
- Risk/security.
- Effort và dependency.
- Strategic alignment.

Không ưu tiên chỉ theo số vote; một issue ít người gặp có thể gây outage hoặc data exposure nghiêm trọng.

### 17.3. Feedback lifecycle

~~~mermaid
flowchart TD
    A["Feedback / telemetry signal"] --> B["Validate and redact"]
    B --> C["Classify by capability and impact"]
    C --> D["Assign owner"]
    D --> E["Reproduce / investigate"]
    E --> F{"Action justified?"}
    F -->|No| G["Document decision and close"]
    F -->|Yes| H["Create improvement item"]
    H --> I["Implement and review"]
    I --> J["Release to cohort"]
    J --> K["Measure before/after"]
    K --> L{"Outcome improved?"}
    L -->|Yes| M["Adopt and document"]
    L -->|No| E
~~~

### 17.4. Close the loop

Khi xử lý feedback:

- Thông báo người gửi nếu có thể.
- Nêu rõ thay đổi đã thực hiện.
- Liên kết release/issue.
- Đo lại metric liên quan.
- Nếu không làm, giải thích lý do và phương án khác.
- Không để feedback biến mất trong backlog không owner.

### 17.5. Governance review cadence

Ví dụ cadence:

| Nhịp | Hoạt động |
|---|---|
| Hằng tuần | Xem reliability, error và feedback critical |
| Hai tuần/lần | Triage friction và review task funnel |
| Hằng tháng | Review adoption, metadata quality và capability outcomes |
| Hằng quý | Review privacy, retention, event taxonomy và platform roadmap |
| Sau release lớn | So sánh baseline/cohort và xác minh outcome |

Điều chỉnh theo quy mô tổ chức. Không tổ chức họp chỉ để đọc dashboard; mỗi review cần quyết định hoặc action owner.

## 18. Đánh giá tác động sau cải tiến

### 18.1. Baseline trước thay đổi

Trước khi sửa:

- Ghi metric definition.
- Chọn time window.
- Ghi cohort.
- Kiểm tra event quality.
- Ghi sample count.
- Ghi release/version.
- Ghi các thay đổi đồng thời.

### 18.2. So sánh trước và sau

Ví dụ cải tiến Template:

- Trước: 62% task hoàn tất.
- Sau: 81% task hoàn tất.
- Failure ở bước publish giảm.
- Median time-to-repository giảm.
- Permission denial không tăng.

Các số trên chỉ minh họa cách báo cáo; lab cần dùng số đo thật.

### 18.3. Cohort rollout

Với cải tiến lớn, có thể rollout cho một nhóm team trước, giữ nhóm so sánh nếu phù hợp và không làm giảm quyền truy cập cần thiết. Đo theo release ID và thời gian.

Không ép nhóm control vào trải nghiệm lỗi hoặc giảm bảo mật. Thử nghiệm phải có guardrail và cách dừng.

### 18.4. Cẩn trọng khi kết luận causal

Nếu adoption tăng sau một campaign onboarding, không thể tự động kết luận UX mới là nguyên nhân. Có thể đồng thời thay đổi team membership, training, release hoặc organizational policy.

Ghi confounders và dùng cohort/time series phù hợp. Khi không đủ bằng chứng, gọi đó là correlation hoặc proxy, không tuyên bố causal impact.

## 19. Event registry và dashboard ownership

### 19.1. Event registry mẫu

| Event | Capability | Trigger | Owner | Data class |
|---|---|---|---|---|
| catalog.search_submitted | Catalog | User submit search | Catalog team | Internal |
| catalog.entity_opened | Catalog | Entity page opened | Catalog team | Internal |
| template.task_started | Template | Task created | Scaffolder team | Internal |
| template.task_completed | Template | Terminal success | Scaffolder team | Internal |
| template.task_failed | Template | Terminal failure | Scaffolder team | Internal |
| techdocs.document_opened | TechDocs | Document route opened | Docs platform | Internal |
| plugin.action_completed | Plugin | Backend confirms success | Plugin owner | Internal |
| feedback.submitted | Feedback | Form accepted | Platform team | Confidential |

Data class là ví dụ và cần mapping với classification của tổ chức.

### 19.2. Metric dictionary

Mỗi metric cần:

- Name.
- Definition/formula.
- Numerator/denominator.
- Time window.
- Eligible population.
- Source event.
- Exclusion rule.
- Owner.
- Dashboard.
- Known limitations.

Không để hai dashboard tính active user theo hai định nghĩa khác nhau.

### 19.3. Dashboard ownership

Mỗi dashboard có owner và review cadence. Owner phải kiểm tra query, labels, data freshness và alert threshold. Khi event schema đổi, dashboard owner cần xác minh lại trước khi release.

## 20. Bài thực hành: đo adoption và feedback cho portal

### Mục tiêu

Thiết kế và triển khai measurement plan cho bốn capability: Software Catalog, Software Templates, TechDocs và một plugin DevOps. Người học phải định nghĩa event, instrument, xây dashboard, thu feedback và đề xuất một cải tiến có thể đo lại.

### Chuẩn bị

- Backstage lab có Catalog, Scaffolder và TechDocs.
- Một plugin DevOps sandbox.
- Analytics adapter hoặc event collector thử nghiệm.
- Event registry.
- Dashboard tool.
- Survey/feedback form.
- User/team test cohort.
- Privacy/data classification policy.
- Không dùng dữ liệu cá nhân hoặc credential production.

### Bước 1 — Viết measurement canvas

Cho từng capability, ghi:

- Target user.
- Job-to-be-done.
- Desired outcome.
- Activation event.
- Success event.
- Failure/friction event.
- Guardrail.
- Owner.

### Bước 2 — Định nghĩa event schema

Tạo event registry cho tối thiểu:

- catalog.search_submitted
- catalog.entity_opened
- template.task_started
- template.task_completed
- template.task_failed
- techdocs.document_opened
- plugin.view_opened
- plugin.action_completed
- feedback.submitted

Với mỗi event, ghi schema version, timestamp, capability, environment, pseudonymous actor reference, outcome và correlation ID nếu cần.

### Bước 3 — Instrument

1. Thêm frontend event cho search/entity/page actions.
2. Thêm backend event cho task/plugin terminal outcome.
3. Gắn correlation ID.
4. Deduplicate event retry.
5. Redact query và payload.
6. Kiểm tra event không phát trùng do React rerender.
7. Xác minh event schema trong collector.

### Bước 4 — Xây metric

Tạo ít nhất các metric:

- Portal reach.
- Catalog adoption và metadata completeness.
- Template start-to-complete rate.
- Template failure by step.
- TechDocs unique readers và helpfulness.
- Plugin action success và error rate.
- Time-to-value.
- Feedback resolution time.

Ghi rõ numerator, denominator, window và eligible population.

### Bước 5 — Tạo dashboard

Dashboard cần:

- Overview theo capability.
- Funnel cho Template.
- Search effectiveness cho Catalog.
- Freshness/helpfulness cho TechDocs.
- Reliability/action outcome cho plugin.
- Feedback categories và owner.
- Data freshness và event ingestion health.

### Bước 6 — Thu feedback

1. Thêm feedback form ngắn vào một capability.
2. Tạo survey trung lập.
3. Phỏng vấn một nhóm developer giả lập hoặc dùng task-based usability test.
4. Redact thông tin nhạy cảm.
5. Phân loại feedback.
6. Gán owner và priority.
7. Chọn một cải tiến.

### Bước 7 — Đo lại sau cải tiến

1. Ghi baseline.
2. Triển khai cải tiến trên lab/cohort.
3. Theo dõi metric trong cùng loại cửa sổ.
4. So sánh outcome và guardrail.
5. Ghi confounders.
6. Kết luận cải tiến có đạt mục tiêu không.
7. Đóng feedback loop với người gửi.

### Bảng kết quả

| Capability | Activation event | Success event | Metric chính | Guardrail | Owner |
|---|---|---|---|---|---|
| Catalog |  |  |  |  |  |
| Templates |  |  |  |  |  |
| TechDocs |  |  |  |  |  |
| DevOps plugin |  |  |  |  |  |

### Câu hỏi phân tích

- Vì sao page view không phải outcome?
- Làm thế nào chọn eligible population?
- Event nào nên phát ở frontend và event nào phải phát ở backend?
- Vì sao không nên gửi raw search query?
- Làm sao phân biệt task abandoned và task vẫn đang chạy?
- Vì sao template task success chưa chắc onboarding hoàn tất?
- Metric nào thể hiện metadata completeness và freshness?
- Làm sao đo TechDocs helpfulness mà không dùng thời gian trên trang đơn lẻ?
- Plugin view và plugin action completion khác nhau thế nào?
- Làm sao tránh event duplicate do retry hoặc component remount?
- Khi nào cần pseudonymous actor ID và ai được re-identify?
- Làm thế nào chứng minh một cải tiến gây ra outcome tốt hơn?

### Tiêu chí hoàn thành

- Có measurement canvas cho bốn capability.
- Event taxonomy có tên và trigger definition rõ.
- Event schema có version, owner và data classification.
- Frontend/backend instrumentation phân biệt đúng.
- Event không chứa secret hoặc PII không cần thiết.
- Metric có numerator, denominator và eligible population.
- Dashboard có breakdown phù hợp và data freshness.
- Feedback có category, owner và lifecycle.
- Có một cải tiến với baseline và post-change measurement.
- Có ghi limitation, bias và confounders.

## 21. Troubleshooting telemetry và feedback

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Page view cao bất thường | Duplicate route event hoặc bot | Event ID, source type, route lifecycle |
| Template start nhiều nhưng success thấp | Backend step failure hoặc denominator sai | Scaffolder task state và step logs |
| Event frontend có nhưng backend outcome thiếu | Request chưa tới backend hoặc collector drop | Correlation ID và ingestion lag |
| Task success đếm gấp đôi | Retry/webhook duplicate | Task ID, event ID và deduplication |
| Adoption giảm đột ngột | Login/identity mapping hoặc telemetry mất | Eligible population, auth event, collector health |
| Search zero-result tăng | Catalog ingestion, permissions hoặc taxonomy | Catalog processing và filter |
| TechDocs view cao nhưng helpfulness thấp | Nội dung không giải quyết task | Survey, interview và search refinement |
| Plugin action success cao nhưng downstream không đổi | Backend event ghi quá sớm | Đối chiếu downstream terminal state |
| Dashboard khác nhau giữa team | Metric definition/denominator không thống nhất | Metric dictionary và query |
| Raw event chứa PII | Instrumentation/schema thiếu guardrail | Data scan, redaction và access review |
| Feedback nhiều nhưng không có cải tiến | Không owner hoặc triage backlog | Feedback lifecycle và SLA |
| Event trễ | Queue/collector backlog | Ingestion lag, retry và dead-letter queue |

## 22. Checklist quản trị feedback và usage

### Measurement design

- [ ] Mỗi capability có outcome và target user.
- [ ] Activation và success event được định nghĩa.
- [ ] Metric có numerator/denominator.
- [ ] Eligible population được xác định.
- [ ] Time window phù hợp với job-to-be-done.
- [ ] Activity metric không bị dùng thay outcome.

### Instrumentation

- [ ] Event taxonomy có owner.
- [ ] Schema có version.
- [ ] Frontend event chỉ phát theo action/lifecycle rõ.
- [ ] Backend event ghi terminal outcome.
- [ ] Correlation ID không chứa secret.
- [ ] Event có deduplication.
- [ ] Bot/synthetic traffic được phân loại.
- [ ] Data freshness được theo dõi.

### Capability metrics

- [ ] Catalog adoption/search effectiveness/metadata quality.
- [ ] Template funnel/task success/failure by step.
- [ ] TechDocs readership/helpfulness/freshness.
- [ ] Plugin usage/action success/reliability.
- [ ] Identity/access friction được đo riêng.

### Feedback operations

- [ ] In-product feedback có context tối thiểu.
- [ ] Survey trung lập và không gây fatigue.
- [ ] Interview có consent và task scope.
- [ ] Feedback được redacted và phân loại.
- [ ] Mỗi issue có owner và trạng thái.
- [ ] Có close-the-loop với người gửi.

### Privacy and governance

- [ ] Data minimization được áp dụng.
- [ ] Pseudonymous IDs được quản lý.
- [ ] Consent/transparency theo policy.
- [ ] Raw event access giới hạn.
- [ ] Feedback text có retention.
- [ ] Export/re-identification có audit.
- [ ] Metric dictionary và dashboard owner tồn tại.
- [ ] Có cadence review và action log.

## 23. Tự đánh giá

Người học hoàn thành bài khi có thể giải thích cách đo một capability từ user job tới outcome, xác định event frontend/backend, tính metric có denominator phù hợp, thu nhận feedback an toàn và dùng bằng chứng để chọn một cải tiến.

**Sai lầm cần tránh:** tối ưu page view; dùng toàn bộ nhân viên làm denominator; phát event trong React render; coi frontend click là task success; lưu raw query hoặc token; đếm retry thành nhiều completion; dùng thời gian trên trang làm thước đo duy nhất; trộn user activity với synthetic traffic; và thu feedback mà không có owner hoặc quy trình phản hồi.

Kết quả cuối cùng là một vòng lặp quản trị nền tảng dựa trên bằng chứng: đo được ai sử dụng capability và họ hoàn thành công việc ra sao, hiểu được friction qua phản hồi, bảo vệ dữ liệu người dùng, ưu tiên cải tiến theo impact và xác minh thay đổi bằng metric sau release.

