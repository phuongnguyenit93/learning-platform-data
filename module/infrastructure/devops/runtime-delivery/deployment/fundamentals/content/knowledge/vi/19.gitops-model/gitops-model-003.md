# Vòng đối chiếu giữa cấu hình và hệ thống đang chạy

Trong mô hình GitOps, repository lưu trạng thái mong muốn của môi trường: phiên bản ứng dụng, số bản sao, cấu hình, tài nguyên mạng và các thành phần phụ thuộc. Hệ thống thực tế lại có trạng thái đang chạy riêng, có thể thay đổi do rollout, autoscaling, lỗi node, thao tác vận hành hoặc controller khác. GitOps dùng một vòng đối chiếu liên tục để phát hiện khác biệt và đưa hệ thống trở về trạng thái đã khai báo.

Vòng đối chiếu (reconciliation loop) là cơ chế trung tâm của GitOps. Controller đọc nguồn cấu hình, so sánh trạng thái mong muốn với trạng thái quan sát được, áp dụng phần thay đổi cần thiết rồi kiểm tra kết quả. Quá trình lặp lại cho đến khi hệ thống hội tụ hoặc xuất hiện điều kiện cần xử lý. Trong **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, hiểu vòng đối chiếu giúp nhóm kiểm soát cách thay đổi đi từ Git đến môi trường đích, phát hiện drift và phục hồi trạng thái sau sự cố.

## 1. Trạng thái mong muốn và trạng thái thực tế

GitOps phân biệt hai góc nhìn:

- **Desired state:** trạng thái mà nhóm khai báo trong nguồn chuẩn, thường là repository Git hoặc một nguồn cấu hình được quản lý có phiên bản.
- **Observed state:** trạng thái controller đọc được từ cluster hoặc hệ thống đích tại thời điểm kiểm tra.

Ví dụ, repository khai báo một Deployment cần có bốn replica và chạy image theo digest đã xác minh. Trong cluster, hiện chỉ có ba replica sẵn sàng vì một Pod bị lỗi. Desired state vẫn là bốn; observed state phản ánh tình hình đang xảy ra.

| Thuộc tính | Desired state | Observed state |
|---|---|---|
| Số replica | 4 | 3 Pod đang tồn tại hoặc chỉ 3 Pod Ready |
| Image | Digest của release mới | Digest đang có trong Pod template |
| Cấu hình | Giá trị khai báo trong manifest | Giá trị resource thực tế sau khi API server xử lý |
| Network route | Service hoặc Ingress theo cấu hình | Route và endpoint đang được hệ thống áp dụng |
| Nguồn thông tin | Git, Helm values, Kustomize hoặc nguồn cấu hình được chọn | Kubernetes API hoặc API của nền tảng đích |

Observed state không nhất thiết chỉ là số liệu của tiến trình. Controller có thể đọc resource spec, status, endpoint, điều kiện health hoặc trạng thái của tài nguyên phụ thuộc. Cần chọn đúng tín hiệu để biết hệ thống đã đạt mục tiêu hay chưa.

## 2. Reconciliation loop hoạt động như thế nào?

Một vòng đối chiếu tổng quát gồm các bước:

1. **Đọc nguồn:** lấy revision hoặc phiên bản cấu hình được chọn từ repository hay nguồn mong muốn.
2. **Xác thực và dựng cấu hình:** kiểm tra cú pháp, tham chiếu, template, chart hoặc overlay; tạo ra manifest cuối cùng cho môi trường đích.
3. **Đọc trạng thái thực tế:** truy vấn API của cluster hoặc hệ thống đích.
4. **So sánh:** xác định resource còn thiếu, sai khác, thừa hoặc không còn thuộc trạng thái mong muốn.
5. **Lập kế hoạch thay đổi:** quyết định tạo, cập nhật, giữ nguyên hoặc xóa resource theo policy.
6. **Áp dụng:** gửi các thao tác cần thiết đến hệ thống đích.
7. **Xác minh:** đọc lại trạng thái, theo dõi điều kiện đồng bộ và health.
8. **Lặp lại:** tiếp tục theo lịch, theo sự kiện hoặc sau khi có lỗi.

Luồng khái quát:

~~~text
Git / Configuration Source
          |
          v
  Fetch and validate revision
          |
          v
     Render manifests
          |
          v
 Read observed state from target
          |
          v
     Compare desired state
          |
          v
    Plan required changes
          |
          v
      Apply changes
          |
          v
  Check sync and health status
          |
          +------> Repeat reconciliation
~~~

Đây là vòng lặp liên tục, không phải một script chạy một lần rồi kết thúc. Một lần apply có thể thành công nhưng workload vẫn cần thời gian khởi động; controller tiếp tục quan sát cho đến khi trạng thái đạt điều kiện hoặc báo lỗi.

## 3. Controller lấy cấu hình từ đâu?

Nguồn mong muốn thường là Git repository, nhưng hệ thống có thể dùng nhiều cách đóng gói cấu hình:

- Manifest Kubernetes viết trực tiếp.
- Kustomize base và overlay cho từng môi trường.
- Helm chart cùng values theo môi trường.
- OCI artifact hoặc package cấu hình đã được version hóa.
- Một nguồn cấu hình khác được controller hỗ trợ và có quy trình kiểm soát thay đổi.

Điều quan trọng là controller phải xác định được revision cụ thể. Với Git, revision thường là commit SHA hoặc ref được cấu hình. Dùng nhánh như main giúp theo dõi thay đổi liên tục; dùng tag hoặc commit cố định giúp ghim trạng thái cho một release đã chọn.

Không nên chỉ ghi tên nhánh hoặc tag mutable vào báo cáo release. Cần lưu commit, artifact digest và kết quả render để có thể tái dựng chính xác cấu hình đã được áp dụng.

## 4. Render cấu hình trước khi so sánh

Repository có thể chứa template thay vì manifest cuối cùng. Helm values, Kustomize patches, biến môi trường và tham số theo cluster cần được kết hợp để tạo ra cấu hình thực tế.

Ví dụ, cùng một base có thể được dùng cho staging và production:

~~~text
deploy/
  base/
    deployment.yaml
    service.yaml
  overlays/
    staging/
      kustomization.yaml
    production/
      kustomization.yaml
~~~

Staging có thể dùng hai replica và image của bản kiểm thử; production có thể dùng nhiều replica hơn và digest đã phê duyệt. Controller cần render đúng overlay cho đúng target trước khi so sánh.

Sai overlay, sai values hoặc sai target có thể tạo ra một cấu hình hợp lệ về cú pháp nhưng sai về ý định. Vì vậy, pipeline nên kiểm tra manifest đã render, policy, namespace, cluster target và image digest trước khi cho phép reconcile.

## 5. Phát hiện drift giữa Git và môi trường

**Configuration drift** là trạng thái thực tế khác với cấu hình chuẩn đã khai báo. Drift có thể xuất hiện do:

- Người vận hành sửa trực tiếp resource trong cluster.
- Một pipeline khác cập nhật cùng resource.
- Autoscaler thay đổi số replica.
- Admission controller hoặc mutating webhook thêm hoặc sửa field.
- Controller của một sản phẩm khác quản lý cùng đối tượng.
- Thay đổi được áp dụng thủ công nhưng không cập nhật vào repository.
- Resource được tạo ngoài nguồn quản lý.

Controller so sánh desired state với observed state để phát hiện khác biệt. Một số khác biệt là có chủ đích và được một controller khác quản lý; số khác là drift cần được sửa. Cần phân biệt field thuộc quyền sở hữu của ai trước khi quyết định ghi đè.

Ví dụ, repository khai báo bốn replica nhưng ai đó sửa trực tiếp thành hai. Nếu Git là nguồn chuẩn và policy bật self-heal, controller có thể đưa giá trị về bốn. Nếu số replica do HPA quản lý, cấu hình GitOps cần được thiết kế để không liên tục ghi đè giá trị scale động.

## 6. Tự phục hồi (self-healing) và đồng bộ tự động

Self-healing là khả năng controller phát hiện sai khác và đưa resource trở lại trạng thái mong muốn mà không cần người vận hành sửa từng đối tượng. Tuy nhiên, hành vi này phụ thuộc controller và cấu hình đồng bộ.

Một số chế độ thường gặp:

- **Manual sync:** controller phát hiện thay đổi nhưng chờ người có quyền xác nhận áp dụng.
- **Auto sync:** controller tự áp dụng revision mới từ nguồn cấu hình.
- **Self-heal:** controller sửa drift do trạng thái thực tế bị thay đổi ngoài nguồn chuẩn.
- **Prune:** controller xóa resource thuộc phạm vi quản lý khi resource đó không còn trong cấu hình mong muốn.

Các tính năng này có thể được bật độc lập hoặc kết hợp tùy sản phẩm. Không nên giả định mọi hệ GitOps đều tự động ghi đè mọi thay đổi thủ công hoặc tự xóa resource không còn trong Git.

Self-heal hữu ích khi cấu hình bị sửa nhầm hoặc resource bị lệch ngoài ý muốn. Nhưng nếu thao tác thủ công là một hotfix production có chủ đích, controller có thể hoàn nguyên nó. Khi đó, nhóm cần đưa hotfix vào nguồn chuẩn hoặc tạm dừng cơ chế áp dụng theo quy trình được kiểm soát.

## 7. Hội tụ là một quá trình eventual consistency

Trong hệ thống phân tán, controller không thể cập nhật mọi resource và mọi node cùng một thời điểm. API server chấp nhận thay đổi, scheduler đặt Pod, kubelet tải image, container khởi động, probe chạy và endpoint được cập nhật theo các bước khác nhau.

Vì vậy, sau khi commit được chọn, môi trường có thể ở trạng thái trung gian trong một khoảng thời gian. Đây là đặc điểm của eventual consistency: nếu nguồn mong muốn ổn định, controller hoạt động bình thường và các phụ thuộc phục hồi, hệ thống có thể dần hội tụ về trạng thái mong muốn.

Không nên coi việc commit đã merge hoặc controller đã gửi lệnh apply là bằng chứng release hoàn tất. Cần đợi trạng thái đồng bộ, workload Ready và các kiểm tra sau triển khai đạt điều kiện.

Một vòng đối chiếu có thể gặp trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| Synced / InSync | Resource được quản lý phù hợp với cấu hình mong muốn theo cách so sánh của controller |
| OutOfSync / Drifted | Có khác biệt cần đánh giá hoặc áp dụng |
| Progressing | Thay đổi đã được gửi nhưng workload chưa hoàn tất |
| Healthy | Các điều kiện health được đánh giá là đạt |
| Degraded / Failed | Một hoặc nhiều resource không đạt điều kiện hoạt động |
| Unknown | Controller không đủ dữ liệu để xác định trạng thái |

Tên trạng thái khác nhau theo công cụ. Cần đọc định nghĩa của controller đang dùng, đặc biệt phân biệt sync status với health status.

## 8. Đồng bộ cấu hình không đồng nghĩa ứng dụng khỏe

Một resource có thể khớp hoàn toàn với manifest nhưng ứng dụng vẫn không phục vụ được. Ví dụ:

- Pod template đúng image digest nhưng image không khởi động.
- Deployment đã có đủ replica nhưng readiness probe thất bại.
- Service tồn tại nhưng không có endpoint Ready.
- Ingress được áp dụng nhưng DNS hoặc TLS chưa đúng.
- Secret reference hợp lệ về tên nhưng giá trị secret không đúng.
- Pod chạy nhưng không kết nối được database hoặc message broker.

Do đó, cần đánh giá ít nhất hai chiều:

1. **Sync:** cấu hình trong môi trường có khớp desired state không?
2. **Health:** resource và ứng dụng có hoạt động theo tiêu chí vận hành không?

Có thể bổ sung smoke test và synthetic check để xác minh luồng nghiệp vụ từ góc nhìn người dùng. Release chỉ nên được xem là hoàn tất khi cả trạng thái cấu hình lẫn hành vi thực tế đạt yêu cầu.

## 9. Điều phối thứ tự và phụ thuộc giữa resource

Một ứng dụng có thể phụ thuộc vào Namespace, ServiceAccount, Secret, ConfigMap, CRD, database schema hoặc operator khác. Nếu controller áp dụng workload trước khi phụ thuộc sẵn sàng, Pod có thể lỗi hoặc rollout bị kéo dài.

Nhóm cần xác định:

- Namespace và policy nền tảng phải tồn tại trước workload.
- CRD phải được cài trước custom resource sử dụng loại tài nguyên đó.
- Secret và cấu hình cần có trước khi Pod khởi động.
- Controller/operator phải sẵn sàng trước custom resource được giao cho nó.
- Migration schema cần tương thích với cả phiên bản cũ và mới.
- Service và endpoint cần có readiness trước khi mở traffic.

Một số công cụ hỗ trợ sync wave, hook hoặc dependency graph. Đây là tính năng cụ thể của controller, không phải hành vi mặc định của mọi GitOps engine. Nếu dùng, cần hiểu hook có được chạy lại không, cách timeout và cách xử lý khi hook thất bại.

Không nên dựa vào thứ tự file trong repository như một bảo đảm về thứ tự áp dụng. Hãy khai báo phụ thuộc bằng cơ chế mà controller hỗ trợ hoặc chia nguồn triển khai thành các lớp có thứ tự rõ ràng.

## 10. Retry và backoff khi reconcile thất bại

Một vòng đối chiếu có thể thất bại vì lỗi tạm thời hoặc lỗi cần con người sửa:

- API server hoặc Git provider tạm thời không truy cập được.
- Rate limit hoặc throttling.
- Resource bị từ chối bởi admission policy.
- Controller thiếu quyền đọc hoặc ghi.
- Manifest sai cú pháp hoặc tham chiếu không tồn tại.
- Quota hoặc capacity không đủ để tạo workload.
- Hai controller cùng quản lý một field.
- Dependency chưa sẵn sàng hoặc health check thất bại.

Lỗi tạm thời có thể được retry với backoff và jitter. Lỗi cấu hình, quyền hoặc policy cần được báo rõ và chờ sửa. Retry vô hạn với chu kỳ ngắn có thể làm tăng tải API server, Git provider và controller mà không giải quyết nguyên nhân.

Mỗi lần reconcile nên có timeout, trạng thái và log đủ để biết resource nào thất bại. Khi retry, controller cần đọc lại trạng thái thực tế thay vì giả định lần trước không tạo ra tác động.

## 11. Tính lũy đẳng của thao tác reconcile

Controller thường áp dụng cấu hình theo trạng thái mong muốn. Nếu resource đã đúng, lần reconcile tiếp theo nên không tạo thay đổi nghiệp vụ mới. Đây là tính lũy đẳng, giúp controller có thể lặp lại sau lỗi hoặc sau khi nhận nhiều sự kiện.

Ví dụ:

- Đặt replica mong muốn thành bốn là lũy đẳng.
- Tạo thêm một replica mỗi lần reconcile là không lũy đẳng.
- Đảm bảo Service có port 8080 là lũy đẳng nếu controller quản lý đúng field.
- Tạo một migration mới mỗi vòng reconcile mà không kiểm tra version là không an toàn.

Các hook hoặc job có side effect cần có cơ chế riêng như idempotency key, migration version, checkpoint hoặc deduplication. Không nên giả định một lệnh được gắn vào GitOps hook sẽ chỉ chạy một lần trong mọi tình huống.

## 12. Quyền sở hữu resource và xung đột field

Một resource có thể được nhiều hệ thống cùng sửa. Ví dụ GitOps khai báo Deployment, HPA điều chỉnh replica, admission webhook thêm sidecar và một operator cập nhật status. Nếu controller không phân biệt quyền sở hữu, các thành phần có thể liên tục ghi đè lẫn nhau.

Với Kubernetes Server-Side Apply, field manager ghi nhận manager nào sở hữu field. Khi hai manager cùng cố thay đổi một field có ownership xung đột, API server có thể trả lỗi conflict hoặc yêu cầu force ownership tùy thao tác.

Các nguyên tắc:

- Mỗi field có một nguồn quản lý chính khi có thể.
- Để HPA quản lý scale động, cấu hình GitOps không nên liên tục ép replica về một giá trị cố định ngoài ý định.
- Không để nhiều GitOps application hoặc controller cùng sở hữu một resource.
- Chỉ dùng ignore-difference hoặc cơ chế tương đương cho field được xác định rõ là do controller khác quản lý.
- Xử lý conflict bằng cách thống nhất ownership, không force ghi đè hàng loạt.

Việc bỏ qua một field khỏi so sánh có thể che giấu drift thật nếu cấu hình ignore quá rộng. Mỗi ngoại lệ cần có lý do, owner và cách kiểm tra riêng.

## 13. Xóa resource và chính sách prune

Khi resource bị xóa khỏi repository, controller cần biết có nên xóa resource đang tồn tại trong môi trường hay không. Prune là hành vi xóa resource không còn thuộc tập desired state được quản lý.

Prune có thể giúp dọn tài nguyên cũ, nhưng cũng có rủi ro lớn:

- Một file bị xóa nhầm có thể làm service hoặc database resource bị xóa.
- Resource được nhiều workload dùng chung có thể bị xóa khi chỉ một nguồn không còn tham chiếu.
- Xóa Namespace có thể kéo theo nhiều resource con.
- PVC hoặc dữ liệu lưu trữ có thể bị mất tùy reclaim policy và hành vi của hệ thống.
- Finalizer có thể khiến thao tác xóa chờ hoặc bị kẹt.

Trước khi bật prune, cần xác định phạm vi resource controller sở hữu, kiểm tra diff, dùng policy bảo vệ resource quan trọng và thử nghiệm quy trình xóa trên môi trường không production. Với dữ liệu bền vững, cần backup và quy trình lifecycle riêng.

Không nên xem việc xóa manifest khỏi Git là thao tác cleanup vô hại. Cần biết chính xác resource nào sẽ bị xóa và tác động dây chuyền của nó.

## 14. Drift do thay đổi thủ công và quy trình hotfix

Trong production, có thể cần sửa nhanh một cấu hình để ứng phó sự cố. Nếu GitOps đang bật self-heal, thay đổi trực tiếp có thể bị hoàn nguyên ở vòng reconcile tiếp theo.

Một quy trình hotfix có kiểm soát:

1. Xác định sự cố và resource cần thay đổi.
2. Kiểm tra policy xem có cho phép thao tác khẩn cấp trực tiếp không.
3. Ghi nhận người thực hiện, thời điểm, giá trị trước và sau.
4. Cập nhật cùng thay đổi vào repository ngay khi có thể.
5. Review và merge theo quy trình khẩn cấp.
6. Xác minh controller đã reconcile revision chứa hotfix.
7. Gỡ mọi ngoại lệ hoặc chế độ tạm dừng đã được bật.

Nếu phải tạm dừng auto-sync hoặc self-heal, cần giới hạn thời gian, phạm vi và người chịu trách nhiệm. Không để môi trường ở trạng thái drift không được theo dõi sau khi sự cố kết thúc.

Git nên tiếp tục là nguồn chuẩn cho trạng thái dài hạn. Thay đổi trực tiếp có thể là biện pháp ứng phó ngắn hạn, nhưng phải được phản ánh lại trong nguồn cấu hình để tránh controller đưa hệ thống về trạng thái cũ.

## 15. Xử lý khi nguồn Git hoặc controller không sẵn sàng

Nếu repository hoặc Git provider tạm thời không truy cập được, workload đang chạy thường vẫn tiếp tục hoạt động theo trạng thái hiện tại. Tuy nhiên, controller không thể lấy revision mới hoặc xác minh nguồn mong muốn, nên môi trường có thể không nhận cập nhật.

Nếu controller dừng hoặc mất quyền truy cập cluster, trạng thái hiện tại cũng có thể tiếp tục chạy nhưng drift mới không được phát hiện hoặc sửa. Đây là lý do cần theo dõi chính controller và đường kết nối của nó.

Nhóm nên xác định:

- Thời gian tối đa chấp nhận được khi không thể lấy cấu hình mới.
- Cách phát hiện revision đã stale.
- Cách controller phục hồi sau khi Git hoặc API server trở lại.
- Quyền và credential có thể hết hạn hay bị thu hồi không.
- Có cần cảnh báo khi lần reconcile cuối đã quá cũ không.
- Có quy trình vận hành khẩn cấp nếu controller không thể phục hồi không.

Không nên phản ứng bằng cách triển khai thủ công song song mà không xác định ownership. Khi controller hoạt động trở lại, nó có thể áp dụng lại desired state và ghi đè thay đổi khẩn cấp.

## 16. Quản lý secret và bảo vệ nguồn cấu hình

Repository Git có thể lưu lịch sử lâu dài, nên không đưa secret dạng rõ vào manifest hoặc commit thông thường. Một secret bị xóa ở commit sau vẫn có thể tồn tại trong lịch sử repository và bản clone.

Các cách quản lý thường dùng:

- Lưu secret đã mã hóa bằng công cụ phù hợp và quản lý khóa riêng.
- Dùng external secret controller để lấy giá trị từ secret manager.
- Cấp quyền đọc secret theo namespace, service account và phạm vi tối thiểu.
- Không đưa token hoặc mật khẩu vào log reconcile.
- Bảo vệ branch, yêu cầu review và kiểm tra chữ ký/provenance khi phù hợp.
- Theo dõi thay đổi quyền truy cập repository và credential của controller.

Controller có quyền ghi vào cluster nên là một danh tính có ảnh hưởng lớn. Cần giới hạn RBAC theo namespace và loại resource cần quản lý, bảo vệ credential, audit hành động và tách quyền giữa môi trường staging với production.

## 17. Nhiều môi trường và cách promote cấu hình

GitOps thường quản lý nhiều môi trường như development, staging và production. Có thể dùng chung base manifest nhưng tách overlay, values hoặc branch theo policy.

Một quy trình promote thường gồm:

1. CI tạo artifact từ commit đã xác định và xuất digest bất biến.
2. Cấu hình development tham chiếu digest đó.
3. Sau khi kiểm thử, thay đổi cấu hình staging để dùng cùng digest.
4. Sau xác minh và phê duyệt, promote digest sang production.
5. Controller của từng môi trường reconcile nguồn cấu hình tương ứng.

Promote cùng một digest giúp giảm nguy cơ build lại ra nội dung khác giữa các môi trường. Khác biệt cấu hình môi trường vẫn cần được review, đặc biệt secret reference, replica, resource limits, ingress và policy.

Nếu mỗi môi trường theo một nhánh riêng, cần có quy tắc đồng bộ thay đổi và tránh merge ngược một cấu hình production cũ vào nhánh mới hơn. Nếu dùng một nhánh với thư mục overlay, quyền review và policy cần phân biệt theo đường dẫn hoặc target.

## 18. Rollback trong mô hình GitOps

Rollback thường được thực hiện bằng cách tạo một thay đổi mới trong nguồn chuẩn để đưa desired state về cấu hình đã biết là ổn định. Ví dụ, revert commit thay image digest mới bằng digest trước đó. Controller sau đó reconcile cluster về revision mới chứa cấu hình rollback.

Quy trình:

1. Xác định release ID, commit và digest hiện đang được áp dụng.
2. Chọn revision hoặc cấu hình ổn định đã được xác minh.
3. Tạo revert hoặc commit phục hồi mới.
4. Review/phê duyệt theo policy của môi trường.
5. Controller reconcile thay đổi rollback.
6. Xác minh sync, health, traffic và nghiệp vụ.

Rollback Git không tự đảo ngược database migration, message đã phát, email đã gửi hoặc tác động bên ngoài. Nếu phiên bản cũ không tương thích với schema mới, cần forward fix hoặc phục hồi dữ liệu theo runbook.

Không nên sửa lịch sử Git đã được dùng làm nguồn phát hành production bằng cách force-push mà không có quy trình đặc biệt. Một commit rollback mới giữ được lịch sử và bằng chứng quyết định tốt hơn trong quy trình thông thường.

## 19. Quan sát vòng đối chiếu

Để biết GitOps đang hoạt động đúng, nhóm cần theo dõi cả controller, nguồn cấu hình và resource đích.

Các tín hiệu hữu ích:

- Revision Git hiện được controller theo dõi và revision đã áp dụng.
- Thời điểm fetch và reconcile thành công gần nhất.
- Số resource OutOfSync hoặc Drifted.
- Số lần reconcile thất bại và loại lỗi.
- Thời gian từ commit đến khi môi trường hội tụ.
- Số resource Progressing, Degraded hoặc Unknown.
- Pod Pending, readiness failure, restart và image pull error.
- Số lần prune, resource bị xóa và các thao tác bị từ chối.
- Conflict field ownership và thay đổi thủ công.
- Tình trạng credential, kết nối API server và Git provider.

Log cần có application hoặc resource identity, namespace, target cluster, revision và reconcile ID. Tránh ghi secret hoặc nội dung nhạy cảm. Khi một resource liên tục chuyển giữa hai giá trị, cần điều tra controller nào đang ghi field đó và ai là owner hợp lệ.

Dashboard nên phân biệt “đã đồng bộ cấu hình” với “ứng dụng đã khỏe”. Một ứng dụng có thể Synced nhưng Degraded; một workload có thể Healthy nhưng OutOfSync vì drift chưa được sửa.

## 20. Ví dụ: cập nhật order API bằng GitOps

Một nhóm cần nâng order API từ image digest cũ lên digest mới. Repository production chứa Deployment manifest với sáu replica và image digest hiện tại.

**Bước 1 – Tạo thay đổi:** CI build và kiểm thử mã, publish image bất biến, sau đó mở pull request cập nhật digest trong overlay production. Pull request kèm release ID và bằng chứng kiểm thử.

**Bước 2 – Review:** người có thẩm quyền kiểm tra digest, resource requests, probe, cấu hình và tương thích schema. Sau khi merge, commit trở thành desired state mới của production.

**Bước 3 – Reconcile:** GitOps controller fetch revision, render overlay production, đọc Deployment hiện tại và phát hiện image digest khác. Controller áp dụng Pod template mới.

**Bước 4 – Hội tụ:** Kubernetes tạo Pod mới, chờ readiness, thay dần Pod cũ theo rolling update. Controller tiếp tục theo dõi sync và health. Nếu Pod mới Pending hoặc readiness thất bại, trạng thái workload phản ánh vấn đề và rollout không được coi là hoàn tất.

**Bước 5 – Xác minh:** nhóm kiểm tra digest thực tế, replica Available, smoke test, error rate và tỷ lệ tạo đơn. Khi các điều kiện đạt, release được ghi nhận hoàn tất.

**Bước 6 – Xử lý drift:** nếu ai đó sửa image trực tiếp trong cluster, controller phát hiện khác biệt. Theo policy self-heal, controller có thể đưa image về digest trong Git. Nếu thay đổi trực tiếp là hotfix đã được phê duyệt, nhóm cần commit hotfix vào repository để desired state phản ánh quyết định mới.

Ví dụ cho thấy GitOps controller không chỉ “đẩy YAML” một lần. Nó liên tục đối chiếu nguồn chuẩn với môi trường, quan sát trạng thái trung gian và xử lý drift theo policy.

## 21. Checklist vận hành reconciliation loop

Trước khi dùng GitOps để quản lý môi trường, nhóm có thể rà soát:

- [ ] Đã xác định nguồn chuẩn và revision cụ thể cho từng môi trường.
- [ ] Manifest được render đúng overlay, values và target trước khi áp dụng.
- [ ] Có kiểm tra cú pháp, policy, image digest và cấu hình trước khi merge.
- [ ] Desired state và observed state được so sánh theo field ownership rõ ràng.
- [ ] Đã chọn chính sách manual sync, auto-sync, self-heal và prune có chủ đích.
- [ ] Readiness, health và sync status được theo dõi riêng.
- [ ] Thứ tự dependency giữa Namespace, CRD, Secret, workload và migration đã được xác định.
- [ ] Retry có backoff, giới hạn và thông báo nguyên nhân lỗi.
- [ ] Các resource quan trọng có ownership rõ; không có nhiều controller cùng ghi một field.
- [ ] Prune có phạm vi và bảo vệ dữ liệu bền vững.
- [ ] Hotfix trực tiếp có quy trình ghi lại vào nguồn chuẩn.
- [ ] Secret được mã hóa hoặc lấy từ secret manager, không lưu dạng rõ trong Git.
- [ ] Controller có RBAC tối thiểu và credential được bảo vệ.
- [ ] Dashboard hiển thị revision, lần reconcile cuối, drift, sync và health.
- [ ] Rollback được thực hiện bằng thay đổi có lịch sử và đã xét đến migration/dữ liệu.
- [ ] Đã thử nghiệm source outage, controller outage, apply conflict và resource không hội tụ.

Vòng đối chiếu là cơ chế giữ cho môi trường thực tế tiến về trạng thái đã khai báo. Controller liên tục đọc nguồn, so sánh, áp dụng và xác minh; self-heal và prune chỉ thực hiện theo policy được cấu hình. Khi desired state có revision rõ ràng, ownership không xung đột, health được kiểm tra riêng với sync và mọi drift đều có quy trình xử lý, GitOps giúp việc triển khai có thể lặp lại, truy vết và phục hồi có kiểm soát.
