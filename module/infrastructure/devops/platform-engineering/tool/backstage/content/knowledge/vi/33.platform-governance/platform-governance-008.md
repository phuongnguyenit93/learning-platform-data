# Đánh giá thời gian hoàn thành tác vụ thay vì chỉ đếm số entity

> **Chương:** Quản trị nền tảng  
> **Học phần:** DEVOPS_BACKSTAGE — xây dựng cổng thông tin lập trình viên với Backstage, kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ. Thực hành phát triển plugin, tích hợp công cụ DevOps, quản lý danh tính và triển khai portal an toàn.

## Mục tiêu

Software Catalog cho biết tổ chức đang có những Component, API, System và Resource nào. Số entity giúp đo độ phủ của catalog, nhưng không chứng minh developer đã hoàn thành công việc nhanh hơn hoặc dễ hơn. Một portal có thể tăng hàng nghìn entity trong khi người dùng vẫn phải chờ platform team cấp quyền, sửa template, tạo repository thủ công hoặc tìm tài liệu ở nhiều nơi.

Bài học này hướng dẫn xây dựng mô hình đo lường xoay quanh **kết quả tác vụ và thời gian từ lúc người dùng bắt đầu đến lúc họ đạt được kết quả có thể sử dụng**.

Sau khi hoàn thành, người học có thể:

1. Phân biệt số lượng entity, mức sử dụng portal, task completion và giá trị thực tế.
2. Định nghĩa một task cùng điều kiện bắt đầu, hoàn tất, thất bại, hủy và tạm dừng.
3. Đo end-to-end lead time, active time, queue time, wait time và time-to-first-value.
4. Thiết kế event model để nối thao tác trên Backstage với kết quả ở Git, CI/CD, Kubernetes và TechDocs.
5. Xây dựng funnel, cohort và dashboard theo loại tác vụ, nhóm và mức độ phức tạp.
6. Dùng median, p90, completion rate và quality guardrail để đánh giá trải nghiệm.
7. Phát hiện dữ liệu thiếu, duplicate event, sample bias, Simpson's paradox và các cách làm sai lệch KPI.
8. Bảo vệ quyền riêng tư khi đo hành vi developer.
9. Chuyển kết quả đo thành backlog cải thiện template, catalog, plugin và quy trình nền tảng.
10. Đánh giá thay đổi trước/sau bằng phương pháp có đối chứng phù hợp.

## 1. Vì sao số entity không đủ để đánh giá Developer Portal?

Số entity là một chỉ số về inventory và coverage. Nó có ích để trả lời:
- Có bao nhiêu Component được đăng ký?
- Bao nhiêu System có owner?
- Bao nhiêu API được mô tả?
- Bao nhiêu repository có catalog-info?
- Tỷ lệ entity có TechDocs annotation là bao nhiêu?

Nhưng số entity không trả lời:
- Developer mất bao lâu để tạo service mới?
- Họ có phải mở ticket để được hỗ trợ không?
- Template có hoàn thành hay thường xuyên thất bại?
- Repository được tạo ra có build được không?
- Catalog entity có owner hợp lệ không?
- Tài liệu có giúp người dùng tự xử lý công việc không?
- Một tác vụ có hoàn tất ngay lần đầu hay phải thử nhiều lần?
- Người dùng có quay lại quy trình thủ công sau khi dùng portal không?

### 1.1. Ví dụ về chỉ số vanity

Giả sử trong một quý:
- Catalog tăng từ 500 lên 1.200 Component.
- 300 repository được ingest tự động.
- Portal có 2.000 lượt truy cập.

Các con số này trông tích cực, nhưng chưa chứng minh giá trị:
- 400 Component có thể không có owner hợp lệ.
- 250 entity có thể là bản ghi trùng hoặc không còn hoạt động.
- 150 template task có thể đã thất bại.
- Developer có thể mất 2 ngày để hoàn tất một service mới vì phải chờ cấp quyền.
- 2.000 lượt truy cập có thể đến từ một nhóm nhỏ platform team.

Vì vậy, cần chuyển từ câu hỏi "Portal có bao nhiêu dữ liệu?" sang "Developer hoàn thành công việc nào, mất bao lâu và chất lượng đầu ra ra sao?".

### 1.2. North Star metric

Một North Star metric hữu ích cho Developer Portal có thể là:

**Tỷ lệ tác vụ tự phục vụ hoàn tất đúng chuẩn trong thời gian mục tiêu.**

Metric này kết hợp:
- Tác vụ thuộc phạm vi portal hỗ trợ.
- Kết quả được xác minh.
- Điều kiện chất lượng tối thiểu.
- Thời gian hoàn thành.
- Mức độ tự phục vụ mà không cần can thiệp thủ công ngoài quy trình.

Không nên gộp mọi loại tác vụ thành một con số duy nhất nếu chúng có độ phức tạp rất khác nhau. Hãy có North Star ở cấp portfolio và các metric theo từng task type.

## 2. Định nghĩa tác vụ và kết quả hoàn tất

### 2.1. Task là gì?

Task là một đơn vị công việc có:
- Người hoặc nhóm khởi tạo.
- Mục tiêu rõ ràng.
- Điều kiện bắt đầu có thể ghi nhận.
- Một hoặc nhiều bước xử lý.
- Điều kiện thành công có thể xác minh.
- Kết quả cuối cùng và trạng thái.

Ví dụ task trong Backstage:
- Tạo một service mới từ Software Template.
- Đăng ký một Component vào Software Catalog.
- Tìm owner và dependency của một service.
- Publish TechDocs cho một Component.
- Tạo API definition và liên kết với System.
- Yêu cầu một môi trường development.
- Tạo pipeline hoặc kết nối repository với công cụ CI/CD.

Không phải mọi lần xem trang đều là task. Page view hoặc click có thể giúp hiểu hành vi, nhưng chỉ tính task khi có ý định và outcome được định nghĩa.

### 2.2. Định nghĩa task completion theo outcome

Với task "Tạo service mới", không nên coi việc nhấn nút Submit trong Scaffolder là hoàn tất. Một kết quả hoàn tất có thể yêu cầu:
1. Scaffolder task chạy thành công.
2. Repository được publish.
3. catalog-info.yaml hợp lệ.
4. Component được đăng ký và xuất hiện trong catalog.
5. Owner reference được resolve.
6. Pipeline đầu tiên chạy thành công.
7. Tài liệu tối thiểu có thể truy cập.

Tùy mức trưởng thành của platform, có thể phân biệt:
- **Task execution success:** các bước Scaffolder hoàn tất.
- **Task outcome success:** repository và entity đạt điều kiện đã định nghĩa.
- **Time-to-first-value:** người dùng thực hiện được hành động hữu ích đầu tiên trên service mới, ví dụ pipeline đầu tiên xanh hoặc docs mở được.
- **Operationally ready:** service đáp ứng thêm các yêu cầu production readiness.

Không nên đặt một định nghĩa completion quá dài khiến task không bao giờ hoàn tất, hoặc quá ngắn khiến chỉ số đẹp nhưng không phản ánh giá trị. Mỗi task type cần một contract riêng.

### 2.3. Task contract

Ghi rõ các trường:

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| task_type | Loại công việc | create_service |
| task_version | Phiên bản định nghĩa task | v2 |
| start_event | Sự kiện bắt đầu | scaffolder.submitted |
| success_event | Outcome thành công | service.ready |
| failure_event | Outcome thất bại | service.creation_failed |
| cancel_event | Người dùng hủy | task.cancelled |
| success_predicate | Điều kiện xác minh | repo + catalog + owner + pipeline |
| target_duration | Thời gian mục tiêu | 30 phút |
| owner | Nhóm chịu trách nhiệm quy trình | platform-team |
| scope | Môi trường/phạm vi | staging |
| exclusions | Trường hợp loại trừ | demo/test automation |

Contract phải version hóa. Nếu thay đổi điều kiện hoàn tất, không trộn kết quả task version cũ và mới mà không ghi nhận.

## 3. Phân biệt các loại thời gian

Một metric "thời gian hoàn thành" cần định nghĩa rõ điểm đầu, điểm cuối và các khoảng chờ.

### 3.1. End-to-end elapsed time

Elapsed time là thời gian thực tế từ lúc task bắt đầu đến lúc outcome hoàn tất:

\[
T_{elapsed} = t_{completed} - t_{started}
\]

Nó bao gồm:
- Thời gian người dùng nhập dữ liệu.
- Queue/wait time.
- Thời gian chạy automation.
- Chờ phê duyệt.
- Chờ dependency.
- Thời gian retry.
- Thời gian người dùng quay lại tiếp tục.

Đây thường là metric quan trọng nhất khi đánh giá trải nghiệm developer vì nó phản ánh thời gian họ phải chờ để đạt kết quả.

### 3.2. Active processing time

Active time là tổng thời gian hệ thống hoặc người dùng thực sự xử lý task theo định nghĩa đo lường:

\[
T_{active} = \sum_{i=1}^{n} (t_{step\_end_i} - t_{step\_start_i})
\]

Cần phân biệt:
- Automation execution time.
- Human active time nếu có thể đo hợp lý.
- Platform operator handling time.
- Wait time.

Không suy ra human active time chỉ từ thời gian tab mở hoặc khoảng cách giữa hai click. Các tín hiệu này không đáng tin và có thể xâm phạm quyền riêng tư.

### 3.3. Queue time và external wait time

Ví dụ:
- Queue time: task được submit nhưng worker chưa bắt đầu.
- Approval wait: chờ owner/platform approval.
- Provider wait: chờ Git provider hoặc cloud API.
- Build wait: chờ CI runner.
- Retry/backoff: chờ sau lỗi tạm thời.

\[
T_{elapsed} = T_{active} + T_{queue} + T_{external\_wait} + T_{other}
\]

Phân rã giúp tìm đúng bottleneck. Nếu automation chỉ chạy 3 phút nhưng task mất 6 giờ do approval queue, tối ưu code template sẽ không giải quyết nguyên nhân chính.

### 3.4. Time-to-first-value

Time-to-first-value (TTFV) đo thời gian tới hành động hữu ích đầu tiên sau khi task bắt đầu.

Ví dụ service creation:
- Task start: developer submit template.
- First value: repository đã tồn tại và developer mở được repository.
- Full completion: catalog entity hợp lệ, owner đúng, pipeline đầu tiên pass và docs có thể truy cập.

TTFV và full completion trả lời hai câu hỏi khác nhau. Một task có thể tạo repository nhanh nhưng mất nhiều giờ để CI hoặc catalog registration hoàn tất.

### 3.5. Đừng loại bỏ thời gian chờ để làm KPI đẹp

Có thể báo cáo cả elapsed và active time, nhưng không chỉ báo cáo active time. Nếu loại bỏ toàn bộ thời gian chờ do approval, external dependency hoặc platform queue, dashboard sẽ che đi chính những trở ngại developer đang gặp.

Nếu có khoảng pause do người dùng chủ động, hãy:
- Định nghĩa pause event.
- Lưu pause reason.
- Báo cáo elapsed time đầy đủ.
- Báo cáo thêm elapsed excluding user pause nếu thực sự cần.
- Không tự động coi mọi khoảng im lặng là user pause.

## 4. Event model để đo task lifecycle

### 4.1. Sự kiện cần ghi

Một event model cơ bản:

| Event | Ý nghĩa |
|---|---|
| task.started | Người dùng bắt đầu task |
| task.submitted | Input được gửi |
| task.queued | Task chờ worker hoặc approval |
| task.step.started | Một bước bắt đầu |
| task.step.completed | Một bước kết thúc |
| task.wait.started | Bắt đầu một khoảng chờ |
| task.wait.ended | Kết thúc khoảng chờ |
| task.retry | Task hoặc step được retry |
| task.paused | Task được pause |
| task.resumed | Task được resume |
| task.cancelled | Task bị hủy |
| task.failed | Task thất bại |
| task.completed | Automation hoàn tất |
| outcome.verified | Điều kiện kết quả cuối đã được kiểm chứng |

Không nhất thiết phát mọi event ở frontend. Những event quan trọng về outcome nên được xác minh từ backend hoặc hệ thống nguồn tương ứng.

### 4.2. Event schema mẫu

Ví dụ payload analytics đã loại bỏ dữ liệu nhạy cảm:

```yaml
event:
  id: evt-01JEXAMPLE
  name: task.completed
  occurred_at: "2026-12-01T02:15:30Z"
  task:
    id: task-7f31
    type: create_service
    definition_version: v2
    status: completed
  actor:
    pseudonymous_id: user-hash-91
    group: platform-consumer-team
  context:
    portal_environment: staging
    template_name: node-service
    template_version: "2.3.0"
    release_id: portal-2026.12.01.1
  correlation:
    scaffolder_task_id: "7f31"
    repository_id: "repo-2841"
    catalog_entity_ref: "component:default/orders-api"
  outcome:
    repository_published: true
    catalog_registered: true
    owner_resolved: true
    first_pipeline_passed: true
    techdocs_available: true
```

ID và giá trị là dữ liệu giả lập. Không đưa access token, email cá nhân, nội dung repository, tên branch nhạy cảm hoặc input tự do của developer vào analytics event.

### 4.3. Correlation ID

Để nối các hệ thống, cần correlation identifier:
- Portal task ID.
- Scaffolder task ID.
- Repository ID hoặc repository slug đã chuẩn hóa theo policy.
- Catalog entity reference.
- CI pipeline run ID.
- TechDocs build ID.
- Release ID.

Nếu không thể truyền một ID xuyên suốt, lưu mapping trong backend hoặc event pipeline. Tránh dùng email hoặc username làm correlation ID.

### 4.4. Nguồn dữ liệu

| Nguồn | Dữ liệu có thể cung cấp | Lưu ý |
|---|---|---|
| Backstage Scaffolder | Task created, status, step execution, duration | Task success chưa chắc outcome hoàn tất |
| Software Catalog | Entity ref, owner, kind, lifecycle, processing status | Entity count là inventory; cần xác minh freshness/validity |
| Git provider | Repository created, default branch, commit | Không cần thu thập nội dung code |
| CI/CD | First build, status, queue/execution duration | Phân biệt build pass với pipeline được cấu hình đúng |
| TechDocs pipeline | Build/publish status và revision | Đo availability của docs artifact |
| Identity/Group source | Nhóm/role để phân tích cohort | Dùng group cấp phù hợp, tránh định danh cá nhân |
| Support/ticket system | Hỗ trợ thủ công, thời gian chờ | Chỉ nối ticket nếu có policy và correlation rõ |

Backstage cung cấp các thành phần như Catalog và Scaffolder, nhưng mô hình analytics end-to-end thường cần instrumentation và tích hợp phù hợp với hệ thống của tổ chức. Không giả định mọi task outcome hoặc human wait đều có sẵn dưới dạng một metric chuẩn.

## 5. Xây dựng funnel cho từng tác vụ

### 5.1. Funnel tạo service

Một funnel mẫu:

```mermaid
flowchart TD
    A[Template viewed] --> B[Template submitted]
    B --> C[Scaffolder task started]
    C --> D[Repository published]
    D --> E[Catalog entity registered]
    E --> F[Owner resolved]
    F --> G[First CI pipeline passed]
    G --> H[TechDocs available]
```

Mỗi bước có:
- Số task đi vào bước.
- Số task hoàn tất bước.
- Số task fail/cancel.
- Thời gian từ bước trước tới bước hiện tại.
- Tỷ lệ chuyển đổi.
- Lý do rơi khỏi funnel.

Không yêu cầu mọi task type có cùng funnel. Tác vụ tìm owner không cần bước publish repository. Tác vụ TechDocs không cần bước tạo service.

### 5.2. Conversion rate

\[
Conversion_i = \frac{Tasks\ reaching\ step_i}{Tasks\ eligible\ for\ step_i} \times 100\%
\]

Denominator phải là số task đủ điều kiện đi vào bước đó, không nhất thiết là tổng mọi page view. Nếu một task bị hủy trước khi tới bước publish, không nên tính như publish failure.

### 5.3. Completion rate

\[
Completion\ Rate = \frac{Completed\ tasks}{Eligible\ started\ tasks} \times 100\%
\]

Cần quy định cách xử lý:
- Cancelled bởi người dùng.
- Failed do platform.
- Failed do provider bên ngoài.
- Duplicate submission.
- Task bị bỏ dở và chưa có trạng thái cuối.
- Task chưa hết observation window.

Báo cáo riêng failure, cancellation và unresolved/in-progress. Không âm thầm loại task khó khỏi denominator.

### 5.4. Funnel không thay thế cohort analysis

Funnel cho biết task rơi ở bước nào. Cohort cho biết nhóm người dùng hoặc phiên bản nào gặp vấn đề:
- Team mới onboard.
- Template version mới.
- Portal release mới.
- Loại service khác nhau.
- Repository private/public.
- Staging/prod workflow.
- Developer lần đầu dùng portal so với người dùng thường xuyên.

Không so sánh hai cohort khác biệt lớn về độ phức tạp mà không chuẩn hóa hoặc giải thích.

## 6. Chỉ số thời gian và chất lượng cần báo cáo

### 6.1. Median và percentile

Thời gian hoàn thành thường có phân phối lệch: nhiều task nhanh nhưng một số task chờ rất lâu. Mean dễ bị outlier chi phối.

Nên báo cáo:
- p50/median: trải nghiệm của task điển hình.
- p75: phần lớn task đã hoàn tất.
- p90/p95: đuôi phân phối và các trường hợp chậm.
- Mean: có thể dùng bổ sung khi cần tính tổng thời gian hoặc chi phí.

Ví dụ:
- p50 = 12 phút.
- p90 = 3 giờ.
- Mean = 54 phút.

Nếu chỉ báo cáo mean, người xem khó biết phần lớn task nhanh hay một số task chờ rất lâu. Nếu chỉ báo cáo median, có thể bỏ qua một nhóm developer bị mắc kẹt. Cần xem cả percentile và phân phối.

### 6.2. Completion within target

Đặt mục tiêu theo task type, ví dụ:
- Tạo repository và catalog registration trong 15 phút.
- Service có first CI pass trong 60 phút.
- Publish TechDocs trong 10 phút sau khi merge tài liệu.

Đây là mục tiêu minh họa, không phải SLO mặc định. Hãy dùng baseline và yêu cầu của tổ chức để thiết lập.

\[
OnTime\ Completion = \frac{Completed\ tasks\ within\ target}{Eligible\ completed\ tasks} \times 100\%
\]

Báo cáo thêm task chưa hoàn tất khi hết target. Nếu chỉ tính completed tasks, task đang bị mắc kẹt có thể biến mất khỏi KPI.

### 6.3. First-pass success

\[
FirstPass\ Success = \frac{Tasks\ completed\ without\ retry}{Tasks\ started} \times 100\%
\]

Retry có thể đến từ:
- Template lỗi.
- Repository name conflict.
- Credential hết hạn.
- Catalog entity không hợp lệ.
- CI runner unavailable.
- Developer nhập sai input.

First-pass success cho biết trải nghiệm có dễ dự đoán hay người dùng phải thử lại nhiều lần.

### 6.4. Rework và support dependency

Đo:
- Tỷ lệ task cần platform engineer can thiệp.
- Số ticket hỗ trợ trên 100 task.
- Số lần task được chạy lại.
- Tỷ lệ repository phải sửa metadata sau khi tạo.
- Tỷ lệ owner reference phải sửa.
- Số lần cần manual approval.
- Thời gian platform operator xử lý mỗi task.

Tự phục vụ không có nghĩa là không bao giờ cần con người. Mục tiêu là giảm thao tác lặp lại và làm rõ khi nào cần approval hoặc hỗ trợ.

### 6.5. Quality guardrails

Thời gian nhanh hơn không đồng nghĩa chất lượng tốt hơn. Luôn theo dõi:
- Owner resolution rate.
- Catalog entity validity.
- Pipeline first-pass success.
- Security policy compliance.
- Template output conformance.
- TechDocs build success và freshness.
- Tỷ lệ rollback hoặc corrective change sau khi tạo service.
- Sự cố do cấu hình mặc định của template.

Không tối ưu lead time bằng cách bỏ qua review, security scan, ownership validation hoặc production readiness gate.

## 7. Ví dụ tính toán: tạo service mới

Giả sử một cohort có 100 task create_service bắt đầu trong tháng:

| Outcome | Số task |
|---|---:|
| Repository được publish | 94 |
| Catalog entity được đăng ký | 90 |
| Owner được resolve | 86 |
| First CI pass | 78 |
| TechDocs available | 74 |
| Failed | 12 |
| Cancelled | 8 |
| Chưa có trạng thái cuối | 6 |

Tổng outcome cuối cần được phân loại rõ. Nếu 100 task bắt đầu, không được chỉ báo cáo 74 task hoàn tất như 100% success.

Ví dụ:
- Outcome hoàn tất theo contract yêu cầu cả 5 điều kiện: 74/100 = 74%.
- 12 failed, 8 cancelled, 6 unresolved.
- Tỷ lệ owner resolved trên các task đã publish catalog: 86/90 ≈ 95,6%.
- Tỷ lệ first CI pass trên task có catalog entity: 78/90 ≈ 86,7%.

Các tỷ lệ theo bước có denominator khác nhau. Ghi rõ denominator để người đọc không so sánh nhầm.

### 7.1. Phân rã thời gian

Giả sử median elapsed time là 52 phút:

| Khoảng thời gian | Median |
|---|---:|
| Nhập input và submit | 4 phút |
| Queue chờ worker | 6 phút |
| Tạo repository | 3 phút |
| Catalog registration | 2 phút |
| Chờ owner validation | 18 phút |
| Chờ CI runner và build | 15 phút |
| Docs publish và verify | 4 phút |
| **Tổng** | **52 phút** |

Trong ví dụ này, chờ owner validation và CI runner chiếm phần lớn thời gian. Tối ưu bước fetch template từ 3 xuống 1 phút chỉ cải thiện rất ít. Platform team nên ưu tiên:
- Đồng bộ owner/group tự động.
- Loại bỏ approval không cần thiết nhưng giữ guardrail.
- Cải thiện runner capacity.
- Hiển thị queue state và ETA cho developer.

### 7.2. So sánh trước và sau

| Metric | Trước cải tiến | Sau cải tiến |
|---|---:|---:|
| p50 elapsed | 52 phút | 24 phút |
| p90 elapsed | 5,2 giờ | 1,4 giờ |
| Completion rate | 74% | 91% |
| First-pass success | 68% | 88% |
| Owner resolution | 95,6% | 99% |
| Manual support / 100 task | 31 | 12 |

Số liệu là giả định để minh họa. Không tuyên bố cải tiến do portal nếu không kiểm soát được thay đổi khác như runner capacity, staffing, traffic mix hoặc task definition.

## 8. Thiết kế dashboard cho platform governance

Một dashboard hữu ích nên có các lớp.

### 8.1. Portfolio overview

- Số task bắt đầu và hoàn tất theo task type.
- Completion rate.
- p50/p90 elapsed time.
- On-time completion.
- First-pass success.
- Manual support rate.
- Quality guardrail status.
- Số task unresolved quá thời hạn.

Đặt số entity ở khu vực inventory/coverage riêng, không dùng nó thay cho outcome.

### 8.2. Task detail

Với một task type, hiển thị:
- Funnel.
- Thời gian từng stage.
- p50/p90 theo stage.
- Failure/cancel reasons.
- Retry count.
- Queue/approval/external wait.
- Template/version.
- Outcome validation.

### 8.3. Cohort comparison

Cho phép lọc theo:
- Team hoặc organizational unit.
- Task type.
- Template version.
- Portal release.
- Thời gian.
- Environment.
- New user/returning user nếu có cơ sở và privacy approval.

Không hiển thị tên cá nhân hoặc bảng xếp hạng cá nhân. Dùng aggregate theo nhóm và ngưỡng tối thiểu số mẫu để tránh nhận diện ngược.

### 8.4. Dashboard mockup

```text
PLATFORM SELF-SERVICE — MONTHLY

Task type: create_service
Started: 100
Outcome completed: 74
Completion rate: 74%
Median elapsed: 52m
p90 elapsed: 5h 12m
First-pass success: 68%
Manual support: 31 / 100 tasks

Funnel:
Submitted 100
Repository published 94
Catalog registered 90
Owner resolved 86
First CI passed 78
TechDocs available 74

Longest median stage:
Owner validation — 18m
CI queue + build — 15m

Quality:
Owner valid: 95.6%
Security checks passed: 100%
TechDocs build passed: 96%
```

Dashboard cần cho phép drill-down vào task ID đã pseudonymize hoặc correlation ID có quyền truy cập hạn chế. Không hiển thị secret hoặc nội dung user input.

## 9. Thiết kế instrumentation trong Backstage

### 9.1. Scaffolder task lifecycle

Scaffolder cung cấp task execution và step status. Có thể dùng task ID, task status và step metadata để tính:
- Queue-to-start duration.
- Step execution duration.
- Retry/failure.
- Completed/failed/cancelled count.

Tuy nhiên, task execution end không đồng nghĩa service đã sẵn sàng. Cần nối thêm sự kiện từ Git provider, Catalog, CI và TechDocs để xác minh outcome.

Đối với Backstage version đang dùng:
- Kiểm tra API/task store được hỗ trợ.
- Dùng backend extension hoặc instrumentation phù hợp.
- Không đọc trực tiếp database nội bộ bằng query phụ thuộc schema chưa được hỗ trợ.
- Không dựa vào log text parsing làm nguồn sự thật duy nhất nếu có event/API ổn định hơn.

### 9.2. Catalog outcome

Khi template đăng ký Component:
- Xác nhận entity reference.
- Xác minh owner reference resolve.
- Kiểm tra entity processing/validation result.
- Xác minh repository annotation và TechDocs annotation.
- Ghi timestamp khi điều kiện catalog outcome đạt.

Một entity tồn tại trong catalog nhưng có owner invalid không nên tính là task hoàn tất nếu contract yêu cầu owner hợp lệ.

### 9.3. CI/CD outcome

Nối pipeline run với task/repository:
- Commit hoặc initial branch.
- Pipeline start/completion.
- Queue duration.
- Build/test/deploy result.
- First successful run timestamp.

Nếu repository đã có CI từ trước hoặc dùng pipeline khác, ghi rõ eligibility. Không coi absence of CI event là pass.

### 9.4. TechDocs outcome

Đo:
- Docs build submitted.
- Build started/completed.
- Publish success/failure.
- Artifact revision.
- First successful read/availability check nếu cần.

Không dùng page view đơn lẻ làm bằng chứng docs hữu ích. Đó chỉ là một tín hiệu adoption; outcome nên dựa trên build/publish và khả năng truy cập đúng entity.

### 9.5. OpenTelemetry và correlation

Nếu dùng OpenTelemetry:
- Tạo trace cho một task hoặc stage quan trọng.
- Gắn task ID/correlation ID không chứa PII.
- Ghi span cho external provider calls và stage boundaries.
- Dùng metric histogram cho duration.
- Dùng counter cho task outcome.
- Không đặt user ID, repository URL đầy đủ hoặc input tự do vào metric labels gây cardinality cao.

Metrics labels nên có tập giá trị hữu hạn như task_type, task_version, outcome, environment và stage. Các ID riêng từng task phù hợp hơn với logs/traces, không phù hợp làm label của time-series metric.

## 10. Data quality và tính đúng của phép đo

### 10.1. Start/end event bị thiếu

Nếu start event mất, elapsed time không tính được. Nếu end event mất, task có thể đang chạy hoặc đã hoàn tất nhưng event chưa đến.

Quy tắc:
- Không thay missing timestamp bằng thời điểm hiện tại.
- Phân biệt in-progress với unresolved.
- Có reconciliation job đối chiếu trạng thái task từ source of truth.
- Ghi rõ event ingestion delay.
- Loại khỏi percentile khi chưa hoàn tất nhưng vẫn giữ trong unresolved count.
- Không loại bỏ task thất bại khỏi completion denominator.

### 10.2. Duplicate và out-of-order events

Event có thể được gửi lại hoặc đến sai thứ tự. Cần:
- Event ID duy nhất.
- Idempotent ingestion.
- Task ID và sequence/stage identity.
- Event timestamp và ingestion timestamp.
- Quy tắc xử lý event replay.
- Không tính cùng một task hoàn tất nhiều lần.

### 10.3. Censoring và task chưa kết thúc

Nếu task bắt đầu gần cuối kỳ báo cáo, nó chưa có thời gian hoàn thành. Không đưa nó vào percentile của completed task như một thời gian giả định.

Báo cáo:
- Completed cohort.
- In-progress count.
- Overdue/unresolved count.
- Failed/cancelled count.
- Observation window và cutoff time.

Có thể dùng survival analysis khi cần phân tích xác suất hoàn tất theo thời gian trong một cohort còn nhiều task chưa kết thúc. Không cần áp dụng thống kê phức tạp nếu dashboard cơ bản đã trả lời câu hỏi vận hành.

### 10.4. Outlier

Một task mất 4 ngày có thể là:
- Lỗi automation.
- Approval queue.
- Developer nghỉ phép.
- Provider outage.
- Task bị bỏ quên.
- Một workflow phức tạp thực sự.

Không tự động xóa outlier. Giữ dữ liệu đầy đủ, phân loại nguyên nhân và hiển thị percentile/segment. Nếu có rule loại trừ hợp lệ, công bố trước và báo cáo cả số lượng bị loại.

### 10.5. Sample adequacy

Không kết luận một template mới tốt hơn chỉ từ vài task đầu tiên. Ghi:
- Số task trong mỗi cohort.
- Thời gian quan sát.
- Phân phối loại task.
- Tỷ lệ missing events.
- Mức confidence/uncertainty.
- Các thay đổi đồng thời.

Với sample nhỏ, hiển thị cảnh báo và tránh xếp hạng team hoặc template dựa trên vài quan sát.

## 11. Công bằng khi so sánh team và task

### 11.1. So sánh cùng loại công việc

Team A có thể tạo service stateless đơn giản; Team B tạo service có database, network policy và compliance review. So sánh elapsed time tổng có thể không công bằng.

Cách cải thiện:
- Phân nhóm theo task type và complexity.
- Ghi optional complexity attributes đã được chuẩn hóa.
- So sánh cùng template version hoặc chuẩn hóa khác biệt version.
- Báo cáo cả tổng portfolio và từng cohort.
- Không dùng ranking cá nhân.

### 11.2. Simpson's paradox

Một nhóm có thể trông chậm hơn vì họ xử lý nhiều task phức tạp, dù trong từng loại task họ hoàn thành nhanh hơn.

Ví dụ:

| Cohort | Simple task p50 | Complex task p50 | Mix |
|---|---:|---:|---|
| Team A | 20 phút | 90 phút | 90% simple |
| Team B | 18 phút | 80 phút | 20% simple |

Nếu chỉ so tổng elapsed, Team B có thể trông chậm hơn vì nhận nhiều complex task. Hãy so sánh theo strata và công bố task mix.

### 11.3. Tránh KPI gây hành vi sai

Nếu chỉ thưởng theo tốc độ:
- Developer có thể chọn task dễ.
- Platform team có thể bỏ bước security.
- Owner validation có thể bị nới lỏng.
- Task bị đóng sớm dù output chưa dùng được.
- Các trường hợp cần hỗ trợ có thể bị loại khỏi thống kê.

Ghép time metric với quality, security, first-pass success, support rate và developer feedback. Không dùng KPI này làm thước đo năng suất cá nhân.

## 12. Quyền riêng tư và quản trị dữ liệu analytics

Developer Portal có thể ghi lại hành vi sử dụng công cụ. Chỉ thu thập dữ liệu cần thiết để cải thiện platform.

Nguyên tắc:
- Công bố mục đích và loại event được thu thập.
- Ưu tiên aggregate và pseudonymous identifiers.
- Không thu thập nội dung code, token, secret, prompt/input tự do hoặc dữ liệu cá nhân không cần thiết.
- Hạn chế quyền truy cập event-level data.
- Đặt retention period.
- Có audit cho truy vấn/export dữ liệu.
- Chỉ dùng team-level aggregation khi đủ sample để giảm nguy cơ nhận diện.
- Tách telemetry vận hành khỏi dữ liệu đánh giá hiệu suất cá nhân.
- Tham vấn privacy/security/legal owner theo quy định tổ chức.

Không biến Developer Portal thành công cụ theo dõi từng nhân viên. Mục đích là tìm friction trong platform workflow, không giám sát hành vi cá nhân.

## 13. Chuyển số liệu thành quyết định quản trị

Một dashboard chỉ có giá trị khi tạo ra hành động cải thiện.

### 13.1. Chẩn đoán bottleneck

| Dấu hiệu | Nguyên nhân có thể | Hành động |
|---|---|---|
| Scaffolder queue time cao | Worker capacity thấp | Scale worker, xử lý concurrency |
| Step execution cao | Template gọi nhiều API tuần tự | Parallelize bước độc lập, cache metadata |
| Repository publish fail | Credential/scope/rate limit | Sửa integration và token policy |
| Catalog registration chậm | Provider refresh hoặc processing | Kiểm tra provider, ingestion errors |
| Owner resolution thấp | User/Group metadata thiếu | Cải thiện identity sync và owner picker |
| CI first pass thấp | Skeleton hoặc pipeline mặc định lỗi | Sửa template và CI contract |
| TechDocs publish chậm | Build/publisher bottleneck | Cache dependencies, tăng worker hoặc tối ưu docs |
| Manual support cao | Luồng khó hiểu hoặc thiếu guardrail | Sửa UX, validation và hướng dẫn |
| p90 cao nhưng p50 tốt | Một nhóm task bị kẹt | Phân tích failure/approval/provider cohort |

### 13.2. Ưu tiên cải tiến

Chấm mỗi vấn đề theo:
- Số task bị ảnh hưởng.
- Thời gian mất thêm.
- Tỷ lệ fail/retry.
- Rủi ro bảo mật/chất lượng.
- Chi phí sửa.
- Khả năng tái sử dụng cải tiến cho nhiều team.

Một lỗi template ảnh hưởng 70% task thường ưu tiên hơn một vấn đề UI nhỏ chỉ xuất hiện ở một cohort rất nhỏ.

### 13.3. Governance review

Trong review hàng tháng:
1. Xem completion rate và p50/p90 theo task type.
2. Xem unresolved/overdue và failure reasons.
3. Xem quality/security guardrails.
4. Xác định bottleneck lớn nhất.
5. Chọn một hoặc hai cải tiến có owner.
6. Đặt baseline và target trước khi triển khai.
7. Đánh giá lại bằng cohort mới.
8. Ghi decision và follow-up.

Không chỉ báo cáo "entity tăng 20%". Hãy nói số task đã hoàn tất, thời gian được giảm, chất lượng có giữ nguyên và nhóm nào còn gặp khó khăn.

## 14. Đánh giá tác động trước và sau cải tiến

### 14.1. Baseline

Trước khi thay template hoặc workflow:
- Chốt task definition và success predicate.
- Chốt event schema và query.
- Thu thập đủ observation window.
- Đo task mix và sample size.
- Ghi portal/template/config revision.
- Xác định các thay đổi đồng thời.

### 14.2. Post-change measurement

Sau thay đổi:
- Giữ cùng task definition nếu có thể.
- Nếu contract thay đổi, version hóa và không trộn dữ liệu.
- Dùng cùng observation window hoặc giải thích khác biệt.
- So sánh task mix.
- Theo dõi quality guardrails.
- Kiểm tra sự cố/provider outage trong kỳ.

### 14.3. Control hoặc phased rollout

Khi có thể:
- Rollout template mới cho một cohort trước.
- Giữ cohort tương đương ở template cũ trong thời gian đánh giá.
- Phân nhóm dựa trên tiêu chí xác định trước.
- Tránh để một nhóm nhận cả hai phiên bản trong cùng task.
- Ghi contamination và exposure.
- Sau khi đủ bằng chứng mới mở rộng.

Nếu không thể có control, dùng interrupted time series hoặc before/after với giới hạn được nêu rõ. Không tuyên bố quan hệ nhân quả chỉ từ hai con số trước và sau.

### 14.4. Guardrail không được đánh đổi

Một cải tiến chỉ được coi là tốt nếu:
- Thời gian giảm.
- Completion rate không xấu đi.
- First-pass success không giảm.
- Owner/data validity giữ hoặc tăng.
- Security policy vẫn đạt.
- Support/rework không tăng bất thường.
- Developer feedback không cho thấy trải nghiệm tệ hơn ở nhóm cụ thể.

## 15. Kế hoạch triển khai đo lường theo từng bước

### Bước 1 — Chọn task quan trọng

Bắt đầu với một hoặc hai task có volume và friction lớn, ví dụ create_service và publish_techdocs. Không instrument mọi click cùng lúc.

### Bước 2 — Viết task contract

Định nghĩa start, end, success predicate, failure, cancellation, pause và target duration.

### Bước 3 — Thiết kế event schema

Chọn event ID, task ID, task type, version, timestamp, stage, outcome, correlation IDs và pseudonymous actor/group fields.

### Bước 4 — Chọn source of truth

Xác định event nào đến từ Backstage, Git provider, CI/CD, Catalog và TechDocs. Ghi rõ event nào được xác minh bởi hệ thống nguồn.

### Bước 5 — Instrument và kiểm thử

Kiểm tra:
- Event được phát đúng một lần hoặc ingestion idempotent.
- Start/end timestamps hợp lệ.
- Correlation IDs nối được.
- Missing/duplicate/out-of-order event được phát hiện.
- Secret/PII không xuất hiện.

### Bước 6 — Xây metric và dashboard

Tạo completion rate, p50/p90, on-time completion, first-pass success, support rate và quality guardrails. Hiển thị sample count, observation window và data completeness.

### Bước 7 — Thiết lập baseline và target

Dùng dữ liệu thực tế, không đặt target chỉ để làm dashboard xanh. Chốt target cùng service owner và platform consumer.

### Bước 8 — Review và cải tiến

Chọn bottleneck lớn nhất, giao owner, đặt deadline, đo lại và lưu quyết định.

## 16. Ví dụ SQL/pseudocode tính task duration

Ví dụ dữ liệu event đã được chuẩn hóa thành bảng task_events. Cú pháp có thể điều chỉnh theo warehouse:

```sql
WITH task_bounds AS (
  SELECT
    task_id,
    task_type,
    MIN(CASE WHEN event_name = 'task.started'
             THEN occurred_at END) AS started_at,
    MIN(CASE WHEN event_name = 'outcome.verified'
             THEN occurred_at END) AS completed_at
  FROM task_events
  WHERE occurred_at >= TIMESTAMP '2026-11-01 00:00:00'
  GROUP BY task_id, task_type
)
SELECT
  task_type,
  COUNT(*) AS observed_tasks,
  PERCENTILE_CONT(0.50) WITHIN GROUP (
    ORDER BY EXTRACT(EPOCH FROM (completed_at - started_at))
  ) AS p50_seconds,
  PERCENTILE_CONT(0.90) WITHIN GROUP (
    ORDER BY EXTRACT(EPOCH FROM (completed_at - started_at))
  ) AS p90_seconds
FROM task_bounds
WHERE started_at IS NOT NULL
  AND completed_at IS NOT NULL
  AND completed_at >= started_at
GROUP BY task_type;
```

Query minh họa này chỉ tính task có cả start và verified completion. Báo cáo riêng task missing start/end, failed, cancelled, in-progress và overdue. Trong production warehouse, cần xử lý task version, duplicate events, cutoff time, timezone và observation window rõ ràng.

Pseudocode phân loại trạng thái:

```text
if start_event_missing:
    status = "UNRESOLVED_START"
elif terminal_failure_event_exists:
    status = "FAILED"
elif cancellation_event_exists:
    status = "CANCELLED"
elif outcome_verified:
    status = "COMPLETED"
else:
    status = "IN_PROGRESS_OR_OVERDUE"
```

Không dùng việc task không có failure event để kết luận task đã thành công.

## 17. Checklist chất lượng KPI

Trước khi công bố một metric, trả lời:

- [ ] Task type và version được định nghĩa.
- [ ] Start event có ý nghĩa và nhất quán.
- [ ] Success predicate kiểm chứng được.
- [ ] Failure, cancel, pause và unresolved được phân biệt.
- [ ] Elapsed time bao gồm các khoảng chờ cần phản ánh trải nghiệm.
- [ ] Active time được tách riêng, không thay thế elapsed.
- [ ] Event có ID duy nhất và ingestion idempotent.
- [ ] Start/end missing và late events được theo dõi.
- [ ] Percentile có sample count và observation window.
- [ ] Task complexity và cohort được xem xét.
- [ ] Quality/security guardrails đi kèm time metric.
- [ ] Dashboard không xếp hạng cá nhân.
- [ ] Pseudonymization, retention và access policy được duyệt.
- [ ] Thay đổi task definition được version hóa.
- [ ] Kết luận before/after không phóng đại quan hệ nhân quả.

## 18. Những sai lầm thường gặp

1. **Chỉ đếm entity.** Inventory tăng nhưng chưa biết developer hoàn tất công việc hay chưa; đo task outcome.
2. **Coi Scaffolder completed là service ready.** Automation xong nhưng repository, owner hoặc CI có thể chưa dùng được; xác minh outcome ở nguồn tương ứng.
3. **Chỉ đo active execution.** Bỏ qua queue và approval khiến thời gian thực tế bị che; báo cáo elapsed cùng phân rã.
4. **Không định nghĩa start/end.** Mỗi dashboard tính một kiểu; dùng task contract và version hóa.
5. **Bỏ task thất bại khỏi denominator.** Completion rate bị thổi phồng; giữ failure/cancel/unresolved riêng.
6. **Chỉ dùng mean.** Outlier chi phối; báo cáo median và p90/p95.
7. **Chỉ dùng median.** Nhóm task bị kẹt biến mất; theo dõi tail và overdue.
8. **Gộp mọi task type.** Task phức tạp làm metric không công bằng; phân nhóm theo task type.
9. **So sánh team không cùng task mix.** Tạo kết luận sai; stratify theo complexity/cohort.
10. **Dùng page view làm outcome.** Truy cập không chứng minh công việc hoàn tất; nối tới outcome thực.
11. **Không nối correlation ID.** Không thể xác minh repository/CI/docs thuộc task nào; thiết kế mapping.
12. **Không xử lý duplicate event.** Task bị đếm nhiều lần; event ID và idempotent ingestion.
13. **Dùng timestamp ingestion thay occurred_at.** Network delay làm duration sai; lưu cả hai timestamp.
14. **Tự động loại outlier.** Các trường hợp tệ nhất biến mất; phân loại nguyên nhân và công bố rule.
15. **Tối ưu tốc độ bằng cách bỏ guardrail.** Tạo service nhanh nhưng không an toàn; ghép time với quality/security.
16. **Dùng KPI để xếp hạng cá nhân.** Gây hành vi né task khó và xâm phạm riêng tư; dùng aggregate để cải thiện platform.
17. **Không version hóa task contract.** Định nghĩa success thay đổi làm trend không so sánh được; gắn task_version.
18. **Kết luận nhân quả từ before/after đơn giản.** Thay đổi khác có thể ảnh hưởng kết quả; dùng cohort/control hoặc nêu giới hạn.
19. **Không hiển thị sample size.** Một vài task tạo biến động lớn; luôn hiển thị n và observation window.
20. **Không đo support dependency.** Tự phục vụ trên danh nghĩa nhưng vẫn cần operator; đo manual intervention và ticket rate.

## 19. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao số Component trong Software Catalog không thể đại diện cho hiệu quả tự phục vụ?

*Gợi ý trả lời:* Entity count chỉ phản ánh inventory. Nó không cho biết task có hoàn tất, mất bao lâu, có cần hỗ trợ hay output có đạt chất lượng không.

**Câu 2.** Với task tạo service, tại sao Scaffolder task completed chưa đủ?

*Gợi ý trả lời:* Repository có thể chưa được publish đúng, catalog entity chưa hợp lệ, owner chưa resolve, CI chưa chạy hoặc TechDocs chưa có. Cần định nghĩa outcome theo mục tiêu sử dụng.

**Câu 3.** Khác biệt giữa elapsed time và active time là gì?

*Gợi ý trả lời:* Elapsed là toàn bộ thời gian từ start tới outcome, gồm queue và wait. Active time là tổng thời gian xử lý theo các stage được instrument. Cả hai có ích nhưng không thay thế nhau.

**Câu 4.** Vì sao cần báo cáo p50 và p90?

*Gợi ý trả lời:* p50 mô tả task điển hình; p90 cho thấy nhóm task chậm và bottleneck ở đuôi phân phối. Mean đơn lẻ dễ bị outlier chi phối.

**Câu 5.** Làm sao tránh completion rate bị thổi phồng?

*Gợi ý trả lời:* Định nghĩa denominator từ task eligible đã bắt đầu, giữ failure/cancel/unresolved riêng, không chỉ tính các task đã hoàn tất.

**Câu 6.** Vì sao phải nối Backstage task với Git, CI và TechDocs?

*Gợi ý trả lời:* Task engine chỉ biết automation step. Các hệ thống nguồn xác nhận repository, pipeline và docs thực sự đạt outcome.

**Câu 7.** Tại sao không nên dùng KPI thời gian để xếp hạng developer?

*Gợi ý trả lời:* Task mix và độ phức tạp khác nhau, dữ liệu có thể xâm phạm riêng tư và KPI tốc độ tạo động lực bỏ qua chất lượng. Dùng aggregate để tìm friction trong platform.

**Câu 8.** Khi nào có thể nói một cải tiến portal đã làm task nhanh hơn?

*Gợi ý trả lời:* Khi task definition và cohort so sánh hợp lý, sample đủ, các thay đổi đồng thời được kiểm soát hoặc nêu rõ, và quality guardrails không xấu đi.

## Kết luận

Quản trị Developer Portal cần đo kết quả mà developer đạt được, không chỉ đếm số entity được đăng ký. Hãy định nghĩa task contract, ghi nhận lifecycle event, nối Backstage với Git, CI/CD và TechDocs, rồi đo elapsed time, queue/wait, completion rate, first-pass success và quality guardrails.

Dashboard tốt phải cho thấy task nào hoàn tất, mất bao lâu, bị kẹt ở bước nào và nhóm nào cần hỗ trợ. Hãy dùng p50/p90, sample size, cohort và data quality để tránh kết luận sai; bảo vệ quyền riêng tư và không biến KPI thành bảng xếp hạng cá nhân. Số liệu chỉ có giá trị khi dẫn tới một cải tiến cụ thể và kết quả được đo lại bằng phương pháp nhất quán.

