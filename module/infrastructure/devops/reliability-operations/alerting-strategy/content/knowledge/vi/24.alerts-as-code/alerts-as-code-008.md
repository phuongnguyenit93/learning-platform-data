# Phát hiện sai lệch giữa cấu hình triển khai và mã nguồn

Một dịch vụ có thể đang chạy ổn định nhưng cấu hình thực tế đã khác với cấu hình được quản lý trong repository. Một người có thể sửa replica trực tiếp trên cluster, một biến môi trường production bị thay ngoài pipeline, một security group được mở thủ công hoặc một Helm value được ghi đè ở môi trường triển khai mà không có thay đổi tương ứng trong Git. Những khác biệt này được gọi là configuration drift. Chúng làm giảm khả năng tái tạo môi trường, khiến lần deploy tiếp theo ghi đè một hotfix quan trọng hoặc làm sự cố khó điều tra vì mã nguồn không còn mô tả đúng hệ thống đang chạy.

Trong DEVOPS_ALERTING_STRATEGY, phát hiện drift là một phần của cảnh báo vận hành có thể hành động. Cần xác định nguồn sự thật, so sánh desired state với live state, loại bỏ khác biệt do hệ thống tự quản lý, phân loại thay đổi hợp lệ và trái phép, rồi thông báo đúng owner. Mục tiêu là phát hiện sớm sai lệch có ý nghĩa vận hành mà không tạo cảnh báo cho mọi trường metadata do controller hoặc cloud provider tự cập nhật.

## 1. Configuration drift là gì

Configuration drift xảy ra khi cấu hình hoặc trạng thái tài nguyên đang triển khai khác với trạng thái đã được khai báo và phê duyệt trong nguồn quản lý.

Ví dụ:

- Repository khai báo replicas là 4, nhưng live Deployment bị sửa thành 1.
- Mã nguồn yêu cầu container image theo digest đã duyệt, nhưng cluster đang chạy digest khác.
- Terraform khai báo security group chỉ cho phép một dải mạng, nhưng rule mở rộng được thêm thủ công trong cloud console.
- Helm values trong Git đặt memory limit 1 GiB, nhưng release thực tế được cài với 2 GiB do một override ngoài pipeline.
- Biến môi trường production được chỉnh trực tiếp trong deployment platform, không có commit hoặc change record.
- Một policy, IAM binding, network route hoặc feature flag bị thay đổi ngoài quy trình quản lý.

Drift không nhất thiết đồng nghĩa với lỗi. Một thay đổi khẩn cấp có thể được phê duyệt và áp dụng trực tiếp để khôi phục dịch vụ. Vấn đề xuất hiện khi thay đổi đó không được ghi ngược về nguồn quản lý, không có owner hoặc tồn tại lâu hơn thời hạn cho phép.

## 2. Phân biệt source state, desired state và live state

Để phát hiện drift chính xác, cần phân biệt các lớp cấu hình:

| Lớp | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Source state | Mã nguồn, template, IaC và giá trị cấu hình được lưu trong version control | Terraform, Helm chart, Kustomize overlay, Kubernetes YAML |
| Desired state | Cấu hình cuối cùng dự kiến áp dụng sau khi render template, merge overlay và inject tham số môi trường được quản lý | Manifest đã render cho production |
| Applied state | Cấu hình mà deployment tool hoặc API đã chấp nhận | Helm release revision, Terraform state sau apply, API response |
| Live/observed state | Trạng thái hiện tại đọc từ cluster hoặc provider | Deployment đang chạy, cloud resource hiện hữu |

So sánh trực tiếp source file với live object có thể tạo false positive vì source file thường chưa bao gồm giá trị từ Helm values, Kustomize overlay, admission policy, defaulting hoặc tham số môi trường. Phép so sánh cần dùng đúng desired state đã render cho cùng môi trường và cùng phiên bản nguồn.

Applied state và live state cũng có thể khác nhau. Ví dụ controller tự điều chỉnh replica hoặc một người sửa tài nguyên sau lần apply. Do đó, cần xác định drift detector đang so sánh lớp nào với lớp nào và mục tiêu của phép so sánh là gì.

## 3. Chọn nguồn sự thật cho từng loại tài nguyên

Không phải mọi cấu hình đều có cùng nguồn quản lý. Trước khi tạo alert, hãy lập danh mục resource và source of truth.

| Loại tài nguyên | Nguồn sự thật thường dùng | Trạng thái cần đối chiếu |
| --- | --- | --- |
| Kubernetes workload | Git repository, Helm chart hoặc Kustomize overlay qua GitOps | Rendered manifest so với live spec |
| Cloud infrastructure | Terraform/OpenTofu hoặc IaC tương đương | Planned state sau refresh so với remote resource |
| CI/CD pipeline | Pipeline definition trong repository | Pipeline đang chạy so với revision đã phê duyệt |
| Container image | Release manifest và artifact registry | Image digest đang chạy so với digest được duyệt |
| Runtime configuration | Config repository, config service hoặc release bundle | Version/hash cấu hình đang nạp so với version được phát hành |
| IAM/security policy | Policy-as-code và change workflow | Policy/binding live so với policy đã duyệt |
| Feature flags | Hệ thống quản lý flag có audit và approval | Giá trị flag theo môi trường so với trạng thái mong đợi |

Một tài nguyên chỉ nên có một nguồn sự thật chính cho mỗi trường được quản lý. Nếu GitOps quản lý Deployment nhưng một autoscaler quản lý số replica, cần khai báo rõ trường spec.replicas thuộc quyền điều khiển của autoscaler. Nếu Terraform quản lý network nhưng một controller khác quản lý rule động, phải tách phạm vi ownership thay vì để hai hệ thống cùng ghi một trường.

## 4. Các nguyên nhân tạo drift

Drift có thể xuất hiện từ quy trình, công cụ hoặc hành vi runtime:

- **Manual change:** người vận hành sửa trực tiếp qua cloud console, kubectl edit hoặc UI.
- **Hotfix khẩn cấp:** thay đổi để khôi phục dịch vụ nhưng chưa được commit lại.
- **Pipeline không đồng nhất:** môi trường nhận giá trị khác nhau do biến CI/CD, secret hoặc template override.
- **Version mismatch:** pipeline deploy image/tag khác với artifact đã được kiểm thử.
- **Controller mutation:** autoscaler, admission webhook, operator hoặc cloud controller thay đổi trường do nó quản lý.
- **Defaulting/normalization:** API server hoặc provider thêm giá trị mặc định, chuẩn hóa định dạng hoặc sắp xếp danh sách.
- **State divergence:** Terraform state, GitOps cache hoặc inventory không được refresh đúng.
- **Quy trình thiếu ownership:** nhiều công cụ cùng quản lý một tài nguyên hoặc không ai chịu trách nhiệm cho cấu hình.

Alert drift cần giúp phân biệt các nguyên nhân này. Nếu controller tự thay đổi trường hợp lệ, không nên page như một thay đổi trái phép. Nếu image digest chạy khác release đã phê duyệt, đó có thể là rủi ro nghiêm trọng hơn một annotation khác thứ tự.

## 5. Phát hiện drift trong GitOps và Kubernetes

GitOps controller thường liên tục so sánh trạng thái mong muốn trong Git với trạng thái trên cluster. Khi phát hiện khác biệt, controller có thể báo OutOfSync, tạo diff hoặc tự reconcile tùy chính sách.

Các khái niệm cần phân biệt:

- **Diff:** phát hiện hai trạng thái có khác biệt.
- **OutOfSync:** trạng thái live không khớp desired state theo phép so sánh của GitOps controller.
- **Reconciliation:** controller cố đưa live state trở lại desired state.
- **Prune:** xóa resource live không còn trong desired state nếu chính sách cho phép.
- **Health:** trạng thái vận hành của workload; một resource có thể Synced nhưng vẫn Unhealthy, hoặc OutOfSync nhưng workload vẫn đang phục vụ.

Không đồng nhất OutOfSync với service outage. Drift là tín hiệu về tính nhất quán cấu hình; health/SLI cho biết tác động runtime. Một drift ở security policy có thể cần xử lý ngay dù SLI hiện tại chưa suy giảm. Một annotation không quan trọng có thể chỉ cần ticket.

Với Kubernetes, phép so sánh nên tập trung vào các trường được khai báo và quản lý. Một số trường như status, metadata.resourceVersion, metadata.managedFields, thời điểm tạo hoặc giá trị do admission controller thêm có thể thay đổi liên tục và không phải drift cần hành động.

## 6. Phát hiện drift trong Terraform và IaC

Với IaC, trạng thái remote có thể thay đổi ngoài workflow plan/apply. Cần làm mới thông tin provider và xem kế hoạch thay đổi trước khi quyết định.

Một số lệnh kiểm tra thường gặp trong quy trình Terraform:

~~~bash
# Tạo plan chỉ đọc để xem thay đổi dự kiến sau khi refresh state
terraform plan -refresh-only

# Tạo plan thông thường để xem khác biệt giữa configuration và remote state
terraform plan
~~~

Các lệnh trên là bước kiểm tra; không tự áp dụng thay đổi. Cần xem kỹ plan, workspace, backend, account và region trước khi chạy. Không đưa nội dung plan có secret hoặc dữ liệu nhạy cảm vào log/alert công khai.

Một số provider có eventual consistency hoặc không biểu diễn mọi trường theo cùng cách. Plan có thể hiển thị thay đổi do defaulting, trường computed hoặc API normalization. Cần hiểu schema resource và provider version để phân biệt drift thật với khác biệt do cách biểu diễn.

Không dùng terraform apply như một hành động tự động để “sửa drift” trước khi biết ai đã thay đổi và tại sao. Apply có thể xóa hoặc thay thế tài nguyên, gây downtime hoặc ghi đè một thay đổi khẩn cấp còn cần thiết.

## 7. Chuẩn hóa dữ liệu trước khi so sánh

Một drift detector tốt cần so sánh cấu hình đã chuẩn hóa, không chỉ so sánh văn bản thô. Ví dụ hai YAML có thể khác thứ tự key nhưng biểu diễn cùng một object; một danh sách có thể được API server sắp xếp lại; trường mặc định có thể không xuất hiện trong source nhưng được thêm trong live state.

Quy trình canonicalization có thể gồm:

1. Render template với đúng version chart, overlay và values của môi trường.
2. Chuẩn hóa định dạng JSON/YAML và kiểu dữ liệu.
3. Loại bỏ trường runtime do API server/controller tự quản lý và đã được xác định trước.
4. Chuẩn hóa thứ tự các collection nếu semantics cho phép.
5. Giữ nguyên khác biệt có ý nghĩa như image digest, port, policy, resource request/limit và network rule.
6. So sánh theo field ownership và resource identity.
7. Ghi lại desired version, observed version, timestamp và nguồn dữ liệu.

Không xóa mọi trường “động” theo một danh sách chung. Một annotation có thể được controller quản lý ở cluster này nhưng lại là cấu hình có ý nghĩa ở cluster khác. Ignore rule phải có owner, lý do, phạm vi và thời hạn rà soát.

## 8. Xác định drift có ý nghĩa và mức độ ưu tiên

Không phải mọi khác biệt đều cần page. Hãy đánh giá theo loại trường, môi trường, khả năng tác động và mức độ nhạy cảm.

| Ví dụ drift | Rủi ro | Phản ứng gợi ý |
| --- | --- | --- |
| Image digest production khác release đã duyệt | Có thể chạy code chưa được kiểm thử hoặc không rõ nguồn gốc | High/critical tùy tác động; xác minh release ngay |
| Replica count khác desired nhưng HPA là owner | Có thể là hành vi autoscaling bình thường | Không cảnh báo drift nếu field ownership đã loại trừ đúng |
| Memory limit bị thay ngoài quy trình | Có thể gây OOM hoặc lãng phí tài nguyên | Warning/high tùy mức và headroom |
| Security group mở thêm nguồn truy cập rộng | Tăng bề mặt tấn công | High/critical theo policy security |
| IAM binding cấp quyền admin ngoài policy | Có nguy cơ privilege escalation | Page security/platform theo chính sách |
| Annotation do controller thêm | Không ảnh hưởng cấu hình mong muốn | Ignore có kiểm soát |
| Feature flag production bật ngoài change record | Có thể thay đổi hành vi nghiệp vụ | High tùy chức năng và blast radius |
| Terraform tag owner bị thay đổi | Ảnh hưởng quản trị/inventory, ít tác động runtime trực tiếp | Ticket hoặc warning |

Severity nên phản ánh rủi ro và tác động. Priority còn phụ thuộc thời hạn xử lý, cửa sổ thay đổi và khả năng khắc phục. Một drift security có thể cần xử lý khẩn cấp dù service vẫn healthy; một tag thiếu có thể được xử lý trong giờ làm việc.

## 9. Gắn provenance để biết cấu hình nào được triển khai

Để xác định live state có thuộc đúng release, mỗi deployment nên mang thông tin nguồn gốc có thể kiểm tra:

- Git commit SHA hoặc release ID.
- Container image digest bất biến.
- Chart version và rendered configuration revision.
- Environment, cluster, namespace và deployment timestamp.
- Pipeline run ID và người/identity thực hiện deploy.
- Change ticket hoặc approval reference nếu chính sách yêu cầu.
- Config bundle/version hoặc checksum đã được phát hành.

Ví dụ metadata trên workload:

~~~yaml
metadata:
  labels:
    app.kubernetes.io/name: checkout
    app.kubernetes.io/version: "2026.12.01"
  annotations:
    delivery.example.com/git-commit: "7f3a2c1"
    delivery.example.com/image-digest: "sha256:abc123..."
    delivery.example.com/config-revision: "cfg-1842"
    delivery.example.com/pipeline-run: "deploy-5821"
~~~

Các giá trị là ví dụ minh họa. Label/annotation chỉ nên chứa metadata không nhạy cảm. Không ghi token, secret, URL có credential hoặc thông tin người dùng vào provenance. Nếu digest là nguồn xác minh chính, cần đối chiếu digest thực tế đang chạy trong Pod/Task với digest của release đã phê duyệt, không chỉ tin vào image tag có thể bị ghi đè.

## 10. Phát hiện sai lệch giữa code, artifact và runtime config

Drift không chỉ nằm ở hạ tầng. Cần kiểm tra chuỗi từ source tới runtime:

1. **Source revision:** commit được phê duyệt có đúng branch/tag không?
2. **Build artifact:** artifact được tạo từ commit nào, có digest và provenance không?
3. **Deployment manifest:** manifest đã render có chứa image/config version mong muốn không?
4. **Deployment record:** pipeline đã triển khai đúng artifact tới đúng environment không?
5. **Live workload:** container/task thực tế có chạy đúng image digest và cấu hình không?
6. **Runtime config:** service đã nạp đúng config version hay vẫn giữ cache/secret/config cũ?

Một pipeline xanh không đủ chứng minh live state đúng nếu sau deploy có manual edit hoặc node chưa rollout hết. Một GitOps controller báo Synced cũng không chứng minh ứng dụng đã reload config nếu service chỉ đọc file lúc khởi động. Cần theo dõi cả rollout status và config version mà ứng dụng báo đang sử dụng nếu có.

## 11. Metric cho drift detection

Một hệ thống drift detector có thể xuất metric chuẩn hóa để Prometheus theo dõi:

| Metric | Ý nghĩa |
| --- | --- |
| config_drift_resources_total | Số resource đang có drift theo scope và loại |
| config_drift_fields_total | Số field khác desired state theo mức độ |
| config_drift_last_detected_timestamp_seconds | Thời điểm phát hiện drift gần nhất |
| config_drift_oldest_unresolved_timestamp_seconds | Thời điểm bắt đầu của drift chưa xử lý lâu nhất |
| config_drift_scan_success_timestamp_seconds | Lần scan thành công gần nhất |
| config_drift_scan_errors_total | Số lỗi khi đọc desired/live state hoặc thực hiện diff |
| deployment_source_revision_info | Metadata revision/deployment đang chạy để đối chiếu |

Label hữu hạn có thể gồm service, environment, cluster, namespace, resource_kind, owner, drift_class và severity. Tránh đưa resource UID, full resource name có thể thay đổi liên tục, field value, secret hoặc diff payload vào label. Chi tiết diff nên nằm trong hệ thống lưu trữ có kiểm soát và alert chỉ chứa link/ID tham chiếu.

Metric config_drift_resources_total cần được định nghĩa rõ là gauge hiện tại hay counter sự kiện. Nếu biểu diễn số resource đang drift, dùng gauge và cập nhật sau mỗi scan; nếu đếm số lần phát hiện mới, dùng counter. Không dùng một metric cùng tên với semantics thay đổi theo thời gian.

## 12. Ví dụ Prometheus alert cho drift tồn tại lâu

Giả sử exporter xuất gauge số resource drift và timestamp lần scan thành công:

~~~yaml
groups:
  - name: configuration-drift
    rules:
      - alert: ProductionConfigurationDriftDetected
        expr: |
          config_drift_resources_total{
            environment="production",
            drift_class!="ignored"
          } > 0
        for: 10m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Có cấu hình production khác desired state"
          description: "Kiểm tra resource, owner, field diff và change record trong drift dashboard."

      - alert: CriticalConfigurationDriftDetected
        expr: |
          config_drift_resources_total{
            environment="production",
            severity="critical"
          } > 0
        for: 1m
        labels:
          severity: critical
          team: platform-security
        annotations:
          summary: "Phát hiện drift có rủi ro cao trong production"
          description: "Xác minh IAM, network policy hoặc artifact provenance theo runbook."

      - alert: ConfigurationDriftScannerStale
        expr: |
          time() - config_drift_scan_success_timestamp_seconds > 15 * 60
        for: 5m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Drift scanner chưa có lần chạy thành công gần đây"
~~~

Đây là ví dụ schema nội bộ, không phải metric mặc định của Kubernetes, Terraform hay GitOps controller. Cần bảo đảm metric severity là label được exporter chuẩn hóa; nếu không, tách metric theo drift class hoặc dùng mapping có kiểm soát. Alert scanner stale cần xử lý cả trường hợp series biến mất hoàn toàn bằng target/collector monitoring hoặc absent_over_time phù hợp.

Không page ngay chỉ vì một diff thoáng qua trong lúc rollout. for giúp loại bỏ thay đổi ngắn, nhưng không thay thế việc phân loại field ownership và loại drift. Với IAM/security hoặc image provenance sai, thời gian chờ phải theo policy rủi ro thay vì dùng một giá trị chung.

## 13. Phân biệt drift với thay đổi do controller quản lý

Một số trường live state được controller thay đổi theo thiết kế:

- HPA thay đổi spec.replicas.
- Deployment controller tạo ReplicaSet và cập nhật trạng thái rollout.
- Admission webhook inject sidecar, label hoặc security context.
- Service controller cấp cluster IP hoặc load balancer address.
- Cloud provider thêm metadata hoặc trường computed.
- Certificate controller gia hạn certificate và cập nhật secret reference.

Trước khi bỏ qua trường, hãy xác định controller nào là owner và liệu thay đổi đó có nằm trong contract được phê duyệt. Với Kubernetes, managedFields có thể hỗ trợ điều tra field manager, nhưng không nên dùng nguyên văn metadata này làm nguồn duy nhất để quyết định ownership nếu hệ thống apply hoặc controller không ghi field manager ổn định.

Tốt nhất là xác định ownership ở cấp field/resource trong GitOps/IaC policy. Ví dụ HPA sở hữu replica count, còn Git sở hữu image, resource requests/limits và environment variables. Khi đó, detector có thể bỏ qua thay đổi replica hợp lệ nhưng vẫn cảnh báo nếu image digest bị sửa.

## 14. Quy trình phân loại và xử lý drift

Khi có alert, người trực nên làm theo thứ tự:

1. Xác định resource, field, environment, cluster/account và thời điểm drift bắt đầu.
2. Mở desired state đã render cho đúng commit, chart, overlay và biến môi trường.
3. Xem live state và diff đã canonicalize; xác nhận không phải trường do controller quản lý.
4. Kiểm tra deployment history, audit log, pipeline run và change ticket.
5. Xác định thay đổi do release, automation, hotfix khẩn cấp hay thao tác ngoài luồng.
6. Đánh giá tác động tới availability, security, capacity, data integrity và SLO.
7. Chỉ định owner và phân loại expected/approved, unauthorized hoặc unknown.
8. Chọn hành động: cập nhật source, giữ hotfix có thời hạn, rollback hoặc reconcile theo change process.
9. Xác minh live state đã khớp mục tiêu và alert được resolved.
10. Ghi nguyên nhân, người thực hiện, approval và biện pháp ngăn drift tái diễn.

Không reconcile trước khi biết thay đổi nào là nguồn sự thật. Nếu một hotfix đang ngăn outage nhưng chưa được commit, auto-sync có thể xóa hotfix và làm dịch vụ hỏng lại. Nếu một IAM binding nguy hiểm được thêm trái phép, chờ tới lần deploy tiếp theo có thể kéo dài rủi ro bảo mật.

## 15. Remediation: sửa source hay sửa live state

Hướng khắc phục phụ thuộc vào tính hợp lệ của thay đổi:

| Trường hợp | Hướng xử lý |
| --- | --- |
| Thay đổi đã được phê duyệt nhưng chưa có trong Git/IaC | Cập nhật source, review, test và merge; sau đó reconcile từ source |
| Hotfix khẩn cấp còn cần thiết | Ghi lại change record, đưa thay đổi vào source sớm, kiểm thử và lên lịch kết thúc ngoại lệ |
| Thay đổi ngoài luồng không được phép | Điều tra audit, đánh giá tác động, khôi phục desired state theo quy trình và xử lý quyền truy cập |
| Drift do controller hợp lệ | Sửa ownership/ignore policy hoặc desired-state model để phản ánh đúng controller |
| Drift do pipeline deploy sai artifact | Dừng rollout, xác định artifact/revision đúng, triển khai lại theo release process |
| Không rõ source of truth | Tạm dừng auto-remediation, xác định owner và quy tắc quản lý trước khi sửa |

Không tự động xóa resource hoặc áp dụng plan chỉ dựa trên số lượng drift. Cần đọc diff, hiểu dependency, backup/rollback nếu cần và xác nhận phạm vi thay đổi. Các hành động thay đổi production phải theo quyền và quy trình phê duyệt của tổ chức.

## 16. Ngăn drift tái diễn

Phát hiện chỉ là một phần. Cần giảm cơ hội tạo drift ngoài luồng:

- Dùng GitOps/IaC làm workflow chuẩn và giới hạn quyền sửa trực tiếp.
- Áp dụng RBAC, least privilege và JIT cho thao tác production.
- Bắt buộc change record cho thay đổi khẩn cấp; có thời hạn để đưa hotfix về source.
- Dùng admission policy/policy-as-code để ngăn cấu hình không hợp lệ.
- Pin image bằng digest hoặc artifact bất biến thay vì chỉ dùng tag có thể thay đổi.
- Gắn provenance cho release và xác minh source revision trong runtime.
- Tách field ownership giữa GitOps, HPA, operator và cloud controller.
- Chạy drift scan định kỳ và sau sự kiện thay đổi quan trọng.
- Review ignore rules, exception và quyền production theo chu kỳ.
- Theo dõi audit log và cảnh báo thay đổi tài nguyên nhạy cảm.

Không cấm mọi thao tác khẩn cấp. Cần có đường break-glass được kiểm soát, có audit, có thời hạn và có bước đồng bộ lại source sau khi sự cố ổn định.

## 17. Thiết kế dashboard và nội dung notification

Một drift dashboard nên giúp người nhận quyết định hành động mà không phải tìm kiếm từ đầu. Hiển thị:

- Số resource drift theo environment, service, cluster và owner.
- Drift mới, drift tồn tại lâu và drift đã được chấp thuận tạm thời.
- Loại field: image, replica, resource limit, IAM, network, config hoặc policy.
- Desired revision và live revision/digest.
- Thời điểm phát hiện đầu tiên và lần scan gần nhất.
- Change ticket, audit event, pipeline run và link tới diff đã kiểm soát quyền.
- Trạng thái scanner/collector để biết dữ liệu có mới không.

Notification nên có service, environment, resource kind, owner, drift class, thời gian tồn tại và link tới diff/runbook. Không đưa toàn bộ diff chứa secret hoặc dữ liệu nhạy cảm vào chat/email. Alert cần trả lời: cái gì lệch, lệch ở đâu, ai sở hữu và cần xem bằng chứng nào.

## 18. Kiểm thử drift detector và alert path

Trước khi bật cảnh báo production, hãy kiểm thử các tình huống:

| Tình huống | Kết quả mong đợi | Điều cần xác nhận |
| --- | --- | --- |
| Thay đổi field được Git quản lý trực tiếp trên cluster | Drift được phát hiện | Diff chỉ ra đúng resource và field |
| HPA thay đổi replica count | Không tạo alert drift nếu HPA là owner | Field ownership được áp dụng đúng |
| Admission webhook inject sidecar | Không cảnh báo sai nếu mutation được chấp thuận | Canonicalization/ignore policy có phạm vi rõ |
| Image digest khác release đã duyệt | Alert theo mức rủi ro artifact | Runtime digest được đối chiếu đúng |
| IAM policy mở quyền ngoài baseline | Alert security phù hợp | Audit event và owner được liên kết |
| Helm values/overlay thay đổi theo environment | So sánh với manifest đã render đúng môi trường | Không so source template thô với live state |
| Drift tồn tại dưới ngưỡng for rồi tự hết | Alert không page nếu policy yêu cầu drift bền vững | Thời gian tồn tại và resolve chính xác |
| Drift kéo dài | Alert phát và có owner | Age, severity và route đúng |
| Scanner/API không truy cập được | Alert telemetry/scanner stale phát | Không diễn giải mất dữ liệu thành zero drift |
| Hotfix được phê duyệt | Drift có exception/expiry hoặc source được cập nhật | Audit, owner và deadline rõ |
| Reconcile khôi phục desired state | Live state khớp lại và alert resolved | Không xóa nhầm resource hoặc ghi đè thay đổi hợp lệ |

Nên dùng staging hoặc tài nguyên thử riêng. Không cố ý thay đổi IAM, network hoặc production workload nhạy cảm để thử detector nếu chưa có kế hoạch và phê duyệt phù hợp.

## 19. Ví dụ tổng hợp: image production khác với release đã duyệt

Repository và release manifest khai báo checkout dùng image digest sha256:aaa.... Sau một thao tác trực tiếp, một workload production chạy digest sha256:bbb.... Health check vẫn xanh và error ratio chưa tăng, nhưng provenance không còn khớp release được phê duyệt.

Drift detector phát hiện khác biệt ở trường image digest và tạo alert cho team platform/service owner. Người trực:

1. Xác minh desired digest từ release manifest và commit đã duyệt.
2. Đọc live Pod spec và image ID thực tế, không chỉ xem tag.
3. Kiểm tra pipeline history, audit log và change record để tìm người/thành phần đã thay đổi.
4. Xác định digest mới có thuộc một hotfix được phê duyệt hay là thay đổi ngoài luồng.
5. Nếu là hotfix hợp lệ, cập nhật source/release record và kiểm thử trước khi reconcile.
6. Nếu không được phép, đánh giá bảo mật và tác động, sau đó khôi phục digest đã duyệt theo quy trình.
7. Xác nhận rollout hoàn tất, runtime digest đồng nhất và drift alert resolved.

Ví dụ này cho thấy drift có thể là rủi ro trước khi SLI suy giảm. Cảnh báo giúp phát hiện sai lệch nguồn gốc triển khai, còn alert health/SLO tiếp tục theo dõi tác động runtime.

## 20. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| So source YAML thô với live object | False positive do defaulting, render và controller mutation | So sánh desired state đã render và canonicalize |
| Coi mọi OutOfSync là outage | Page không cần thiết và mất ý nghĩa severity | Phân loại theo field, scope và tác động |
| Bỏ qua mọi trường động | Có thể bỏ sót thay đổi bảo mật hoặc cấu hình thật | Ignore theo ownership, lý do và thời hạn |
| Auto-reconcile ngay khi phát hiện | Có thể xóa hotfix hoặc thay đổi cần thiết | Xác minh owner/change record trước khi remediation |
| Chỉ tin image tag | Không phát hiện tag bị trỏ sang digest khác | Đối chiếu image digest/provenance |
| Không theo dõi scanner stale | Không có dữ liệu bị hiểu nhầm thành không drift | Alert collector, scan timestamp và expected inventory |
| Hai controller cùng quản lý một field | Drift liên tục hoặc controller ghi đè lẫn nhau | Xác định field ownership và nguồn sự thật duy nhất |
| Không đồng bộ hotfix về Git | Drift tái xuất hiện ở lần deploy sau | Có deadline và owner để commit thay đổi khẩn cấp |
| Alert chứa toàn bộ diff/secret | Rò rỉ dữ liệu nhạy cảm | Chỉ gửi metadata và link có kiểm soát quyền |

## 21. Nguyên tắc cần ghi nhớ

- Phân biệt source state, rendered desired state, applied state và live state.
- Xác định một nguồn sự thật và owner cho từng resource/field.
- Phát hiện drift bằng phép so sánh đã canonicalize, có xét controller ownership và trường runtime.
- Theo dõi provenance từ commit, artifact digest, deployment manifest tới runtime.
- Phân loại drift theo rủi ro; không coi mọi khác biệt là outage hoặc mọi khác biệt là vô hại.
- Giám sát scanner/collector để stale hoặc missing data không bị hiểu thành không có drift.
- Không auto-reconcile trước khi xác minh hotfix, audit trail và tác động của thay đổi.
- Đưa thay đổi được phê duyệt trở lại source; xử lý thay đổi trái phép theo quy trình bảo mật/change management.
- Giữ alert drift tách biệt nhưng liên kết với alert health/SLO để thấy cả nguyên nhân cấu hình và tác động người dùng.
- Kiểm thử controller mutation, image mismatch, IAM/network drift, hotfix, stale scanner và remediation trong môi trường an toàn.
