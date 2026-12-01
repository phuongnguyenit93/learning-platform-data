# Phân định kiến thức chiến lược với cấu hình chuyên sâu của từng công cụ

## 1. Vì sao phải phân định?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và rủi ro; thực hành chuyển traffic, kiểm tra sức khỏe, quan sát release, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Chiến lược trả lời câu hỏi hệ thống cần hành xử như thế nào và vì sao. Cấu hình công cụ trả lời cần khai báo field, schema, quyền và tham số nào để công cụ thực hiện hành vi đó.

Ví dụ, quyết định bắt đầu Canary ở 5%, quan sát guardrails rồi tăng dần là chiến lược. Khai báo route weight, analysis template, pause duration và abort action theo schema của một controller cụ thể là cấu hình công cụ.

## 2. Kết quả học tập

Sau bài học, bạn có thể:

- Phân biệt chiến lược, kiến trúc delivery và cấu hình công cụ.
- Giải thích trách nhiệm CI, Continuous Delivery, Continuous Deployment và GitOps.
- Chọn source of truth cho artifact và desired state.
- Chuyển yêu cầu triển khai thành capability cần có.
- Nhận diện cú pháp phụ thuộc công cụ và phiên bản.
- Tổ chức tài liệu chiến lược, cấu hình và runbook riêng biệt.

## 3. Ba lớp kiến thức cần tách biệt

Một cách tổ chức hữu ích là chia nội dung thành ba lớp. Mỗi lớp có câu hỏi, đầu ra và mức phụ thuộc công cụ khác nhau.

| Lớp | Câu hỏi chính | Đầu ra điển hình | Phụ thuộc công cụ |
| --- | --- | --- | --- |
| Chiến lược triển khai | Muốn giảm rủi ro, downtime và phạm vi ảnh hưởng như thế nào? | Quyết định Recreate/Rolling/Blue-Green/Canary, rollout stages, guardrails, rollback criteria | Thấp |
| Kiến trúc và quy trình delivery | Các thành phần phối hợp và chuyển desired state ra sao? | Pipeline boundaries, artifact flow, GitOps ownership, promotion model, trust boundary | Trung bình |
| Cấu hình công cụ | Cần khai báo gì để một công cụ thực hiện quy trình? | Workflow file, controller resource, values, policy, credentials, schema-specific parameters | Cao |

### 3.1. Lớp chiến lược

Lớp này mô tả mục tiêu và quyết định không gắn với cú pháp cụ thể. Ví dụ:

- Canary bắt đầu với một cohort nhỏ và chỉ tăng exposure khi guardrails đạt.
- Blue-Green cần giữ môi trường cũ đủ khả năng nhận lại traffic trong rollback window.
- Rolling Update cần bảo đảm mixed-version compatibility.
- Migration phải tương thích với cả phiên bản ứng dụng cũ và mới trong giai đoạn overlap.
- Release cần có tiêu chí dừng dựa trên lỗi, latency, business outcome và data integrity.

Các quyết định này vẫn có ý nghĩa dù tổ chức đổi Jenkins sang GitHub Actions hoặc đổi Argo CD sang một delivery controller khác.

### 3.2. Lớp kiến trúc và quy trình

Lớp này mô tả pipeline, registry, repository, controller, cluster và các ranh giới tin cậy. Ví dụ:

- CI build artifact bất biến và xuất digest.
- Artifact được ký và có provenance.
- Một repository lưu desired state cho môi trường production.
- GitOps controller đọc repository và reconcile cluster.
- Promotion tạo commit hoặc pull request thay đổi image digest.
- Policy kiểm tra manifest trước khi controller áp dụng.

Các ý tưởng này có thể thực hiện bằng nhiều công cụ, nhưng topology và cách phối hợp thành phần là lựa chọn kiến trúc của tổ chức.

### 3.3. Lớp cấu hình công cụ

Lớp này chứa chi tiết chỉ có ý nghĩa trong một công cụ hoặc phiên bản:

- Tên field, enum, annotation, label và API version.
- Cấu trúc workflow/job/step.
- Cú pháp expression, template và variable interpolation.
- Tên action/plugin/provider và cách tham chiếu version.
- Cách cấu hình authentication, RBAC và secret.
- Default value, timeout, retry và behavior đặc thù.
- Cách khai báo analysis template hoặc traffic routing resource.

Cấu hình phải được kiểm tra theo tài liệu và schema của đúng phiên bản. Không lấy ví dụ từ một công cụ rồi giả định công cụ khác có cùng field hoặc semantics.

## 4. Phân biệt quyết định chiến lược với cấu hình công cụ

Cùng một mục tiêu có thể được hiện thực hóa bằng nhiều cách. Bảng sau cho thấy ranh giới:

| Yêu cầu | Kiến thức chiến lược | Cấu hình chuyên sâu |
| --- | --- | --- |
| Canary | Bắt đầu với exposure nhỏ, quan sát guardrail, tăng theo stage | Weight, route object, step list, pause duration, analysis resource |
| Blue-Green | Duy trì hai môi trường và có khả năng chuyển traffic trở lại | Service selector, ingress route, target group, deployment slot |
| Rolling Update | Giới hạn số replica unavailable và kiểm soát overlap | maxSurge, maxUnavailable, readiness probe, termination grace period |
| Rollback | Định nghĩa trigger, mục tiêu phục hồi, compatibility và verification | Revision selector, rollback command, Git revert, controller-specific action |
| Health gate | Chỉ promote khi service và journey quan trọng đạt | Probe path, metric query, analysis template, threshold expression |
| Promotion | Chuyển release qua môi trường theo approval và evidence | Environment rule, protected branch, manual job, promotion resource |
| Artifact integrity | Dùng đúng artifact đã build/test và xác minh nguồn gốc | Digest field, signature policy, attestation verifier |
| GitOps | Desired state được quản lý và review qua version control | Repository path, Kustomize/Helm source, sync policy, reconciliation settings |

Một quyết định chiến lược không nên chỉ ghi “đặt maxUnavailable bằng 0” mà không giải thích lý do và tác động. Ngược lại, tài liệu cấu hình không nên chỉ nói “dùng Rolling Update” mà thiếu tham số thực tế, version schema và cách kiểm thử.

## 5. Chiến lược triển khai là gì?

Chiến lược triển khai mô tả cách phiên bản mới được đưa vào phục vụ, cách traffic hoặc workload chuyển đổi, cách quan sát kết quả và cách phục hồi khi release không đạt.

Nó cần trả lời:

1. Phiên bản mới sẽ chạy song song hay thay thế phiên bản cũ?
2. Traffic được chuyển toàn bộ, theo tỷ lệ hay theo cohort?
3. Có thời gian overlap giữa các phiên bản không?
4. Cần bao nhiêu tài nguyên trong giai đoạn chuyển tiếp?
5. Điều kiện sức khỏe và business outcome nào phải đạt?
6. Khi nào dừng, rollback hoặc roll-forward?
7. Database, event, cache, session và client cũ có tương thích không?
8. Ai có quyền promote và ai chịu trách nhiệm phục hồi?

### 5.1. Recreate

Dừng workload cũ rồi khởi chạy phiên bản mới. Cách này đơn giản và có thể phù hợp với workload chấp nhận downtime hoặc môi trường không thể chạy song song. Chiến lược cần tính thời gian không có instance phục vụ, startup, readiness, queue backlog và phương án khôi phục.

Cấu hình công cụ sẽ xác định controller strategy, shutdown behavior, startup probe và timeout cụ thể.

### 5.2. Rolling Update

Thay thế từng phần replica để duy trì capacity trong quá trình rollout. Chiến lược cần tính số replica tối thiểu phục vụ, mixed-version compatibility, drain, surge capacity và hành vi khi Pod mới không Ready.

Cấu hình công cụ sẽ thể hiện số replica, max surge/unavailable, readiness và termination grace period.

### 5.3. Blue-Green

Duy trì hai môi trường, kiểm tra môi trường mới rồi chuyển traffic. Chiến lược cần đảm bảo môi trường cũ còn khả năng phục vụ và dữ liệu được ghi bởi môi trường mới vẫn tương thích nếu quay lại.

Cấu hình công cụ sẽ xác định service/route/target group, selector, cutover và cách drain connection.

### 5.4. Canary

Đưa phiên bản mới tới một phần traffic hoặc cohort nhỏ, quan sát rồi tăng dần exposure. Chiến lược cần chọn cách chia traffic, sample đủ lớn, metric đáng tin, guardrails và điều kiện rollback.

Cấu hình công cụ sẽ thể hiện traffic weight, analysis query, pause, promotion và abort action.

Các khái niệm chiến lược trên cần được học độc lập với cú pháp của một controller. Tuy vậy, người vận hành vẫn phải xác minh controller có khả năng thực hiện chính xác hành vi đã chọn.

## 6. CI, Continuous Delivery, Continuous Deployment và GitOps

Các thuật ngữ này thường bị dùng lẫn nhau. Hãy phân biệt theo trách nhiệm.

| Khái niệm | Mục tiêu | Hoạt động chính | Điểm kết thúc |
| --- | --- | --- | --- |
| Continuous Integration (CI) | Tích hợp thay đổi thường xuyên với chất lượng có thể kiểm tra | Build, test, lint, scan, package | Artifact và bằng chứng build/test |
| Continuous Delivery | Giữ phần mềm luôn ở trạng thái có thể phát hành | CI, đóng gói, kiểm tra, chuẩn bị promotion và release | Có thể deploy qua một quyết định/approval |
| Continuous Deployment | Tự động đưa thay đổi đạt policy vào production | CI và delivery automation với policy tự động | Production được cập nhật khi mọi gate đạt |
| GitOps | Quản lý desired state qua version control và reconciliation | Review change, commit desired state, controller pull và reconcile | Runtime hội tụ về trạng thái đã khai báo hoặc báo lỗi |

GitOps không phải một chiến lược rollout duy nhất. Một tổ chức có thể dùng GitOps để quản lý Rolling Update, Blue-Green hoặc Canary. Tương tự, CI/CD không đồng nghĩa với việc mọi release phải tự động vào production mà không có approval.

### 6.1. CI tạo artifact, không quyết định mọi thứ về production

CI thường chịu trách nhiệm build, test, kiểm tra bảo mật và tạo artifact bất biến. Nó cần xuất image digest, build metadata và provenance để bước sau biết chính xác artifact nào đã được kiểm tra.

Việc artifact có được promote, vào môi trường nào, dùng chiến lược nào và có cần approval hay không thuộc delivery/release policy.

### 6.2. Continuous Delivery có thể có approval

Continuous Delivery bảo đảm release sẵn sàng khi tổ chức quyết định phát hành. Approval thủ công hoặc release window không làm mất bản chất Continuous Delivery nếu artifact và quy trình đã sẵn sàng.

### 6.3. Continuous Deployment yêu cầu policy rõ

Nếu production deploy tự động, policy cần xác định test, security gate, canary analysis, business guardrail, rollback và quyền override. “Tự động” không có nghĩa bỏ qua kiểm soát.

### 6.4. GitOps là mô hình quản lý desired state

Trong GitOps, thay đổi desired state thường được review và lưu trong Git. Controller quan sát repository hoặc artifact source rồi reconcile runtime. Pipeline có thể cập nhật repository thay vì dùng credential để sửa trực tiếp cluster.

## 7. Source of truth và luồng artifact

Một hệ thống delivery cần phân định nguồn sự thật cho source code, artifact và desired state.

| Dữ liệu | Source of truth thường dùng | Ví dụ |
| --- | --- | --- |
| Source code | Source repository | Git repository của ứng dụng |
| Build/test result | CI run và attestation | Commit, workflow run, test report |
| Artifact | Container/package registry | Image digest hoặc package checksum |
| Deployment desired state | Environment/config repository | Manifest, Helm values, Kustomize overlay |
| Runtime observation | Monitoring/logging/tracing | Actual version, health, traffic, error |
| Release decision | Change/release record | Approval, gate result, rollout evidence |

Không nên có nhiều nguồn cùng ghi desired state mà không có quy tắc ownership. Nếu pipeline vừa sửa Git, vừa chạy lệnh thay đổi cluster trực tiếp trong khi GitOps controller cũng reconcile, hai cơ chế có thể ghi đè nhau.

### 7.1. Artifact bất biến

Build một artifact và promote chính artifact đó qua các môi trường. Dùng digest thay vì tag có thể bị ghi đè. Ví dụ, tag v42 có thể trỏ tới image khác vào ngày sau nếu registry cho phép mutable tag; digest xác định nội dung cụ thể.

### 7.2. Desired state được review

Environment repository nên chứa version hoặc digest được chọn, cấu hình môi trường và thông tin rollout có liên quan. Thay đổi production nên có review, policy và audit phù hợp.

### 7.3. Runtime state là bằng chứng, không phải source of truth

Dashboard cho biết cluster đang chạy gì; Git cho biết tổ chức mong muốn cluster chạy gì. So sánh hai trạng thái giúp phát hiện drift. Không nên sửa dashboard hoặc ghi đè Git để che drift.

## 8. Ranh giới trách nhiệm giữa CI và GitOps controller

Một kiến trúc tham khảo:

~~~mermaid
flowchart LR
    A[Source commit] --> B[CI: build and test]
    B --> C[Immutable artifact]
    C --> D[Security and provenance checks]
    D --> E[Promotion change]
    E --> F[Environment Git repository]
    F --> G[GitOps controller]
    G --> H[Kubernetes or cloud runtime]
    H --> I[Metrics and synthetic checks]
    I --> J[Promote, hold or rollback decision]
    J --> E
~~~

### 8.1. CI pipeline

CI pipeline có thể:

- Build image/package.
- Chạy unit, integration và contract tests.
- Scan dependency, image và IaC.
- Ký artifact và tạo provenance.
- Publish artifact theo digest.
- Tạo release metadata.

CI không nhất thiết phải có quyền production cluster. Giảm quyền deploy trực tiếp giúp tách build trust boundary khỏi runtime control.

### 8.2. Promotion workflow

Promotion workflow có thể:

- Chọn digest đã được kiểm tra.
- Tạo pull request cập nhật environment repository.
- Chạy policy check và manifest validation.
- Yêu cầu approval theo môi trường.
- Ghi release ID, change ID và lý do promotion.

### 8.3. GitOps controller

Controller có thể:

- Theo dõi desired state.
- Fetch repository/OCI artifact.
- Render manifest qua toolchain đã cấu hình.
- Reconcile runtime.
- Báo trạng thái sync/health/drift.
- Phối hợp với rollout controller nếu có.

Controller không tự biết business outcome nếu không được kết nối với metric hoặc analysis mechanism phù hợp. Cần thiết kế rõ ai đánh giá Canary và ai thực hiện hành động promote/abort.

### 8.4. Observability và release decision

Monitoring cung cấp metric, log, trace và synthetic result. Release policy/controller dùng bằng chứng này để quyết định tiếp tục, giữ stage hoặc rollback. Nếu telemetry thiếu, trạng thái phải là chưa đủ bằng chứng.

## 9. Tổ chức kiến thức chiến lược và tài liệu công cụ

Tài liệu học nên giúp người học nắm nguyên tắc trước, sau đó tra cấu hình theo công cụ và phiên bản đang dùng.

| Tài liệu | Nội dung nên chứa | Nội dung nên tránh |
| --- | --- | --- |
| Deployment strategy | Mục tiêu, trade-off, lựa chọn, rollout stages, rollback criteria | Field schema riêng của controller |
| CI/CD architecture | Artifact flow, trust boundary, ownership, promotion model | Hướng dẫn click từng màn hình của một sản phẩm |
| GitOps principles | Desired state, reconciliation, drift, pull model, repo ownership | Giả định mọi controller dùng cùng annotation |
| Tool configuration guide | Cú pháp, API version, fields, defaults, version pinning | Khẳng định cấu hình là chiến lược phổ quát |
| Operational runbook | Triệu chứng, kiểm tra, thao tác và verification | Chỉ liệt kê command không có điều kiện/ý nghĩa |
| Troubleshooting guide | Lỗi thường gặp theo version và cách chẩn đoán | Coi một lỗi của plugin là lỗi của mọi công cụ |

Mỗi ví dụ cấu hình cần ghi công cụ, phiên bản, phạm vi, giả định và cách kiểm chứng. Ví dụ của Argo CD không nên được trình bày như cấu hình chung của GitOps; ví dụ GitHub Actions không phải cú pháp chung của CI.

## 10. Dấu hiệu tài liệu đã trộn lẫn hai lớp

Một số dấu hiệu cho thấy nội dung chiến lược và cấu hình công cụ đang bị trộn:

- Bài học định nghĩa Canary bằng tên field của một controller.
- Một ví dụ Jenkinsfile được dùng để giải thích toàn bộ CI/CD.
- Tài liệu GitOps chỉ nói cách bật auto-sync mà không giải thích desired state và drift.
- Người học phải ghi nhớ annotation nhưng không biết nó tác động tới traffic hay Pod lifecycle.
- Một tham số được gọi là bắt buộc dù chỉ bắt buộc trong một phiên bản công cụ.
- Khi đổi công cụ, toàn bộ bài chiến lược phải viết lại vì nguyên tắc chưa được tách ra.
- Runbook chỉ có lệnh, thiếu điều kiện thực thi, expected result và cách rollback nếu lệnh thất bại.

Cách sửa là giữ phần chiến lược ở mức capability và behavior; chuyển cú pháp, schema, command và UI steps sang tài liệu công cụ riêng. Liên kết hai tài liệu bằng ví dụ có nhãn rõ ràng và một bảng mapping giữa yêu cầu với capability.

## 11. Chọn công cụ theo capability, không theo tên sản phẩm

Trước khi chọn CI/CD hoặc GitOps tool, chuyển yêu cầu chiến lược thành danh sách capability cần có. Sau đó mới so sánh sản phẩm, phiên bản, chi phí và mức vận hành.

| Capability cần có | Câu hỏi đánh giá | Bằng chứng nên yêu cầu |
| --- | --- | --- |
| Artifact promotion | Có thể promote đúng digest đã build qua nhiều môi trường không? | Release record và digest không đổi |
| Approval/policy | Có thể yêu cầu approval theo môi trường hoặc mức rủi ro không? | Audit log và policy evaluation |
| Desired-state reconciliation | Controller có phát hiện và sửa drift không? | Sync status và drift report |
| Progressive delivery | Có thể chia traffic theo weight/cohort hoặc ring không? | Traffic thực tế theo stage |
| Health analysis | Có thể đánh giá metric, synthetic check và business guardrail không? | Analysis result có sample và timestamp |
| Pause/abort | Có thể giữ rollout hoặc dừng tự động khi gate fail không? | Test case gate fail |
| Rollback | Có thể chuyển về version ổn định và xác minh sau chuyển không? | Rehearsal record |
| Secret/RBAC | Có thể giới hạn quyền pipeline và controller theo nguyên tắc least privilege không? | Permission review |
| Audit/provenance | Có thể truy ngược artifact về commit và build không? | Signature, attestation, release metadata |
| Multi-cluster/environment | Có thể phân quyền và quản lý nhiều cluster rõ ràng không? | Environment ownership và access test |

Một công cụ có nhiều tính năng chưa chắc phù hợp nếu tổ chức không thể vận hành nó an toàn. Đánh giá cả độ phức tạp, kỹ năng đội ngũ, upgrade cadence, support model, khả năng debug và chi phí.

### 11.1. Phân biệt capability với implementation

Capability là hành vi cần có, ví dụ “giữ rollout nếu p95 vượt ngưỡng”. Implementation là cách một sản phẩm biểu diễn hành vi đó, ví dụ metric query, analysis resource và pause step. Khi so sánh công cụ, hãy kiểm tra hành vi thực tế thay vì chỉ so tên field tương tự.

### 11.2. Không suy ra capability từ tên tính năng

Một công cụ có tính năng progressive delivery không tự động hỗ trợ mọi loại routing, metric provider, multi-region hoặc rollback behavior. Xác minh giới hạn và integration cần thiết trong đúng phiên bản.

## 12. Ánh xạ chiến lược sang capability

Bảng này giúp bắt đầu thiết kế, không phải cấu hình bắt buộc cho một sản phẩm cụ thể.

| Chiến lược | Capability tối thiểu | Capability tăng cường | Điều cần kiểm chứng |
| --- | --- | --- | --- |
| Recreate | Apply workload mới, readiness, rollback artifact | Maintenance window, drain và queue pause | Downtime thực tế, startup và data compatibility |
| Rolling Update | Replica orchestration, readiness, surge/unavailable control | Automated rollout analysis, progressive pause | Mixed-version traffic, capacity và termination |
| Blue-Green | Hai environment/pool, traffic switch | Automated smoke, weighted cutover, connection drain | Blue còn capacity và dữ liệu Green tương thích |
| Canary | Traffic segmentation, version identity | Metric analysis, automatic pause/abort, staged promotion | Traffic share thật, sample đủ và blast radius |
| Ring | Cohort assignment, version pinning | Ring-level gate, tenant-aware telemetry | Membership, traffic mix và rollback theo ring |

Một deployment platform có thể cung cấp một phần capability; phần còn lại cần Gateway, service mesh, rollout controller, monitoring hoặc automation khác. Ghi rõ component owner và ranh giới vận hành để tránh nghĩ rằng một công cụ đơn lẻ tự xử lý toàn bộ release lifecycle.

## 13. Tách policy khái niệm khỏi cấu hình thực thi

Policy mô tả điều kiện và quyết định ở dạng dễ review. Cấu hình thực thi ánh xạ policy đó vào schema của công cụ.

Ví dụ policy khái niệm:

~~~yaml
release_policy:
  strategy: canary
  stages:
    - traffic_percent: 5
      minimum_observation: 10m
      minimum_requests: 3000
    - traffic_percent: 20
      minimum_observation: 15m
      minimum_requests: 10000
    - traffic_percent: 50
      minimum_observation: 20m
      minimum_requests: 20000
  guardrails:
    server_error_rate_max: 1%
    p95_latency_max: 350ms
    critical_business_errors_allowed: 0
  on_insufficient_telemetry: hold
  on_critical_guardrail_failure: abort
~~~

Đây là ví dụ biểu diễn policy để thảo luận, không phải manifest hợp lệ của Argo Rollouts, Flagger, GitHub Actions, GitLab CI hay một controller cụ thể. Cần định nghĩa đơn vị, cửa sổ đo, denominator, nguồn metric, sample validity và ý nghĩa của abort trước khi chuyển policy thành cấu hình.

### 13.1. Policy phải có ngữ nghĩa rõ

Một ngưỡng “error rate dưới 1%” chưa đủ nếu không nói:
- Lỗi nào được tính: 5xx, timeout, business error hay tất cả?
- Mẫu số là request nào?
- Đo theo route, version, tenant hay toàn service?
- Cửa sổ thời gian bao lâu?
- Cần bao nhiêu request tối thiểu?
- Thiếu metric hoặc scrape lỗi thì quyết định gì?
- Có tín hiệu nào buộc dừng ngay dù sample chưa đủ?

### 13.2. Cấu hình phải thể hiện đúng policy

Khi chuyển policy thành config, review:
- Field mapping có đúng schema và API version không?
- Unit có khớp không: percent, fraction, seconds hay milliseconds?
- Default có làm thay đổi behavior không?
- Retry/pause có thể khiến rollout chờ vô hạn không?
- Abort có thực sự đưa traffic về trạng thái an toàn không?
- Có log/audit để biết vì sao controller quyết định không?

### 13.3. Giữ một policy, nhiều adapter

Nếu tổ chức hỗ trợ nhiều môi trường, có thể giữ policy trung lập trong tài liệu hoặc repository rồi ánh xạ sang config của từng controller. Tuy nhiên, không nên tạo một abstraction quá tổng quát khiến mất capability đặc thù. Adapter cần có test chứng minh behavior tương đương, không chỉ chuyển đổi tên field.

## 14. Ví dụ cách ghi nhãn cấu hình công cụ

Mỗi ví dụ cấu hình cần có phần metadata đi kèm:

| Trường mô tả | Nội dung cần ghi |
| --- | --- |
| Tool | Tên sản phẩm/controller/runner |
| Version | Phiên bản tool và API/schema |
| Scope | CI pipeline, cluster, namespace hay environment |
| Purpose | Hành vi cần đạt |
| Preconditions | Quyền, secret, CRD, provider và dependency |
| Configuration | File/fragment có thể tái tạo |
| Validation | Lệnh/schema/test xác minh |
| Expected behavior | Điều sẽ xảy ra khi success/failure |
| Rollback | Cách quay về trạng thái an toàn |
| Limitations | Những capability chưa được hỗ trợ |

Ví dụ minh họa cho tài liệu công cụ:

~~~text
Tool: <tên công cụ>
Tool version: <phiên bản đã kiểm tra>
API/schema version: <phiên bản manifest>
Scope: <environment hoặc namespace>
Purpose: triển khai Canary 5% và giữ stage khi metric chưa đủ mẫu
Files: <đường dẫn cấu hình>
Validation: <schema validation và integration test>
Expected result: <traffic và trạng thái quan sát>
Rollback: <runbook và điều kiện xác minh>
~~~

Không ghi “dùng phiên bản mới nhất” làm version. Pin version cụ thể và ghi ngày kiểm tra vì schema, default và behavior có thể thay đổi.

## 15. Quản lý môi trường, promotion và quyền truy cập

Chiến lược promotion mô tả artifact đi qua các môi trường như thế nào và ai được phép thay đổi desired state. Cấu hình công cụ thể hiện cơ chế branch protection, environment rule, approval, RBAC và credential.

### 15.1. Phân tách quyền

- CI cần quyền đọc source, build và publish artifact.
- Promotion automation cần quyền tạo change hoặc pull request trong environment repository.
- GitOps controller cần quyền đọc desired state và reconcile tài nguyên được phép.
- Operator cần quyền can thiệp theo vai trò và audit.
- Monitoring cần quyền đọc telemetry; không mặc định cần quyền sửa cluster.

Không cấp một credential toàn quyền cho tất cả bước pipeline nếu có thể tách theo trách nhiệm.

### 15.2. Secret và trust boundary

Secret không nên được commit vào repository dạng plaintext. Dùng secret manager hoặc cơ chế mã hóa phù hợp, giới hạn scope và rotation. Không để mã từ pull request không tin cậy truy cập secret production.

### 15.3. Promotion không thay đổi artifact

Promotion nên thay đổi tham chiếu tới artifact đã kiểm tra, ví dụ image digest, cùng cấu hình môi trường cần thiết. Không build lại image riêng cho production rồi coi đó là cùng artifact đã qua test.

### 15.4. Approval và audit

Approval cần gắn với release ID, artifact digest, environment, policy result và change record. Một nút “Approve” không đủ nếu người duyệt không biết đang promote artifact nào và các guardrail có đạt không.

## 16. Kiểm tra cấu hình ở nhiều lớp

Cấu hình hợp lệ về cú pháp chưa chắc an toàn về hành vi. Cần kiểm tra từ tĩnh đến tích hợp và diễn tập.

| Lớp kiểm tra | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Syntax/schema | File hợp lệ theo parser/schema | YAML parser, JSON schema, CRD validation |
| Static policy | Không vi phạm quy tắc tổ chức | Image digest bắt buộc, resource limit, no privileged container |
| Unit/template test | Render template đúng đầu ra | Helm/Kustomize render và snapshot |
| Integration | Các component phối hợp đúng | Pipeline publish digest, controller sync repository |
| Staging rehearsal | Behavior gần production | Canary traffic, synthetic check, pause/abort |
| Failure-path test | Xử lý đúng khi gate fail | Metric vượt ngưỡng, provider down, sync lỗi |
| Rollback rehearsal | Quay về trạng thái an toàn | Traffic shift, app revision, data verification |
| Upgrade test | Cấu hình cũ tương thích sau nâng cấp | CRD conversion, schema diff và canary upgrade |

Không dùng syntax validation làm bằng chứng duy nhất rằng một release an toàn. Một manifest có thể hợp lệ nhưng selector sai, route không match, service account thiếu quyền hoặc controller không có metric provider cần thiết.

## 17. Quản lý phiên bản và nâng cấp công cụ

Cấu hình công cụ có vòng đời riêng. Tool upgrade có thể thay đổi API version, default, permission, plugin compatibility hoặc reconciliation behavior.

Trước khi nâng cấp:

1. Xác định tool version, controller version, CRD/API schema và plugin/provider version.
2. Đọc release notes và deprecation/removal.
3. Kiểm tra config đang dùng field nào sắp bị bỏ.
4. Render/validate manifest bằng schema mục tiêu.
5. Test trong môi trường không production.
6. Diễn tập sync, pause, promote và rollback.
7. Kiểm tra backup/restore cho controller state nếu cần.
8. Nâng cấp theo phạm vi nhỏ và quan sát.
9. Xác nhận GitOps reconciliation và drift sau nâng cấp.
10. Ghi lại version mới và cập nhật tài liệu cấu hình.

Không nâng cấp tool cùng lúc với thay đổi chiến lược lớn nếu chưa có lý do và kiểm soát phù hợp. Khi có lỗi, cần biết nguyên nhân đến từ release ứng dụng, thay đổi config hay thay đổi controller.

## 18. Troubleshooting theo đúng lớp

Khi rollout thất bại, phân loại trước khi sửa.

| Triệu chứng | Lớp cần kiểm tra trước | Ví dụ câu hỏi |
| --- | --- | --- |
| Artifact không được publish | CI/build | Build/test/registry credential có lỗi không? |
| Digest sai môi trường | Promotion/artifact flow | Có promote đúng artifact đã kiểm tra không? |
| Git thay đổi nhưng cluster không sync | GitOps/controller | Repository path, permission, reconciliation status ra sao? |
| Manifest bị reject | Tool configuration/schema | API version hoặc field có hợp lệ không? |
| Pod chạy nhưng không nhận traffic | Runtime/service configuration | Selector, readiness, route và endpoint có khớp không? |
| Canary không tăng stage | Release policy/analysis | Metric, sample, pause và gate có hợp lệ không? |
| Rollback code thành công nhưng lỗi vẫn còn | Strategy/data/dependency | Schema, cache, queue, session hay side effect nào chưa phục hồi? |
| Cluster liên tục bị sửa ngược | Ownership/source of truth | Có nhiều controller hoặc pipeline cùng quản lý resource không? |

Không chỉnh ngẫu nhiên nhiều field cùng lúc. Thu thập controller event, rendered manifest, actual runtime state, logs và release timeline để xác định lớp gây lỗi.

## 19. Bài thực hành: phân loại yêu cầu và tài liệu

Một nhóm triển khai service orders bằng GitOps. CI build image, chạy test và publish digest. Một repository khác lưu desired state production. GitOps controller sync manifest. Nhóm muốn dùng Canary 5% rồi tăng lên 20%, 50%, 100%, giữ stage nếu p95 vượt SLO hoặc metric không đủ mẫu và rollback khi xuất hiện duplicate order.

Hãy phân loại các mục sau vào ba lớp: chiến lược, kiến trúc/quy trình hoặc cấu hình công cụ.

1. Canary bắt đầu ở 5% traffic.
2. p95 vượt SLO thì giữ stage.
3. Pipeline tạo image digest sau khi test.
4. Promotion tạo pull request cập nhật repository production.
5. Tên field dùng để cấu hình traffic weight.
6. API version của custom resource.
7. GitOps controller reconcile desired state.
8. Consumer phải idempotent khi nhận lại event.
9. Annotation đặc thù của ingress controller.
10. Runbook xác minh duplicate order sau rollback.

### Hướng giải quyết tham khảo

- Mục 1 và 2 thuộc chiến lược rollout và release policy.
- Mục 3, 4 và 7 thuộc kiến trúc/quy trình CI/CD-GitOps.
- Mục 5, 6 và 9 thuộc cấu hình công cụ.
- Mục 8 là yêu cầu thiết kế dữ liệu/ứng dụng và là guardrail chiến lược; cách hiện thực inbox/dedup cụ thể thuộc lớp kỹ thuật của consumer.
- Mục 10 thuộc runbook vận hành, liên kết với chiến lược rollback và cách kiểm chứng của hệ thống.

Có những mục nằm ở ranh giới nhiều lớp. Ví dụ “p95 vượt SLO thì giữ stage” là policy; query PromQL, metric provider và cách controller đọc kết quả là cấu hình. Khi phân loại, hãy xác định đang mô tả hành vi hay cách công cụ thực hiện hành vi.

### 19.1. Bài tập mở rộng

Chọn một công cụ CI và một công cụ GitOps mà nhóm đang sử dụng. Tạo hai tài liệu riêng:

- Tài liệu chiến lược: mô tả mục tiêu, lựa chọn rollout, guardrail, source of truth, promotion và rollback.
- Tài liệu cấu hình: ghi phiên bản tool, schema, file, field, quyền, validation và expected behavior.

Sau đó thay một công cụ bằng lựa chọn khác và đánh giá phần nào của tài liệu chiến lược giữ nguyên, phần nào của cấu hình phải viết lại. Đây là cách kiểm tra liệu ranh giới tài liệu đã đủ rõ hay chưa.

## 20. Checklist và nguyên tắc vận hành

### Checklist phân định nội dung

- [ ] Mục tiêu và trade-off của Recreate, Rolling Update, Blue-Green và Canary được giải thích độc lập với tool syntax.
- [ ] Quyết định rollout có guardrail, sample, pause, promotion và rollback criteria.
- [ ] CI, Continuous Delivery, Continuous Deployment và GitOps được phân biệt rõ.
- [ ] Source of truth cho source, artifact, desired state và runtime observation được chỉ định.
- [ ] Trách nhiệm CI, promotion workflow, GitOps controller và monitoring không chồng chéo.
- [ ] Capability được mô tả trước khi so sánh tên sản phẩm.
- [ ] Ví dụ cấu hình có tên công cụ, version, API/schema version và scope.
- [ ] Policy khái niệm được phân biệt với file cấu hình thực thi.
- [ ] Có syntax/schema, static, integration, failure-path và rollback tests.
- [ ] Quyền pipeline/controller/operator theo least privilege.
- [ ] Có kế hoạch nâng cấp tool và kiểm tra deprecation.
- [ ] Runbook mô tả điều kiện, hành động, expected result và verification.

### Nguyên tắc vận hành

Học chiến lược trước để hiểu hành vi cần đạt, sau đó học kiến trúc để hiểu các thành phần phối hợp, cuối cùng mới đi vào cấu hình công cụ. Một chiến lược tốt phải giải thích trade-off, guardrail và điều kiện phục hồi. Một cấu hình tốt phải có version, schema, quyền, validation và bằng chứng behavior.

CI tạo và kiểm tra artifact; delivery policy quyết định cách promote; GitOps quản lý desired state và reconcile runtime; monitoring cung cấp bằng chứng cho quyết định release. Các trách nhiệm có thể được tích hợp trong cùng nền tảng nhưng vẫn cần được phân định rõ.

Khi thay công cụ, giữ nguyên mục tiêu và policy đã được chứng minh, rồi ánh xạ chúng sang capability và schema mới bằng kiểm thử. Khi một cấu hình hợp lệ về cú pháp nhưng không tạo ra behavior mong muốn, hãy điều tra mapping giữa policy, controller và runtime. Đừng để cú pháp của một sản phẩm trở thành định nghĩa của chiến lược triển khai.
