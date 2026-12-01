# Đánh giá sức khỏe Deployment, StatefulSet, Job và tài nguyên phổ biến

## Mục tiêu bài học

Sau bài này, bạn có thể đọc health theo từng loại resource, kết nối kết quả Argo CD với spec/status/conditions và chọn bước điều tra phù hợp. Bạn cũng sẽ phân biệt rollout workload, hoàn tất tác vụ, cấp phát lưu trữ và cung cấp đường truy cập ứng dụng.

Bài thuộc chương **Sức khỏe ứng dụng** của module `DEVOPS_ARGO_CD`. Các quy tắc cụ thể bên dưới có đối chiếu implementation Argo CD v3.6.3 làm mốc minh họa; hệ thống có phiên bản hoặc custom health check khác cần kiểm tra logic thực tế trước khi áp dụng kết luận.

## 1. Cùng một chữ Healthy nhưng tiêu chí khác theo kind

Một Deployment, Job và PVC không thể được đánh giá bằng cùng một câu hỏi “đã chạy chưa?”.

| Resource | Câu hỏi quan sát chính |
| --- | --- |
| Deployment | Rollout theo yêu cầu hiện tại đã đạt tiêu chí chưa? |
| StatefulSet | Pod và revision có đáp ứng chiến lược cập nhật đang chọn không? |
| Job | Tác vụ đã hoàn thành, thất bại hay tạm dừng? |
| DaemonSet | Các node cần chạy đã có bản phù hợp và trạng thái theo chiến lược chưa? |
| Pod | Trạng thái container, readiness và mục đích vòng đời là gì? |
| PVC | Claim đã bind tới storage chưa? |
| Service/Ingress | Điều kiện cấu hình và status mà check sử dụng đã đạt chưa? |

Health check diễn giải dữ liệu của chính resource. Nó không mặc định chạy request người dùng, kiểm tra database transaction hoặc xác nhận mọi đường mạng từ bên ngoài.

Tài liệu Argo CD cung cấp built-in/custom health assessment cho những loại tài nguyên phù hợp. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/).

## 2. Dùng quy trình spec → status → message → nguyên nhân

```mermaid
flowchart TD
    S[Spec đang yêu cầu điều gì?] --> G[Controller đã quan sát generation hiện tại chưa?]
    G --> T[Status và conditions đang nói gì?]
    T --> H[Health check diễn giải thành trạng thái/message]
    H --> C[Tài nguyên con, events và log để tìm nguyên nhân]
    C --> V[Kiểm chứng hành vi cần thiết sau xử lý]
```

metadata.generation thường phản ánh thế hệ của yêu cầu; status.observedGeneration ở những API hỗ trợ cho biết controller đã quan sát tới đâu. Đọc chúng giúp tránh kết luận từ một status chưa phản ánh spec vừa đổi.

Không phải mọi API có cùng schema hoặc luôn có observedGeneration. Với CR, xem hợp đồng controller; với built-in resource, đọc field được loại đó hỗ trợ.

Khi ghi nhận một sự cố, lưu cùng thời điểm/revision và định danh resource. Không ghép spec mới với status của ảnh chụp trước rồi suy ra controller làm sai.

## 3. Deployment: phân biệt chờ quan sát, chờ cập nhật và thiếu available

Ở mốc implementation minh họa, check Deployment xét các tình huống như:

- Deployment paused được phân loại Suspended.
- Controller chưa quan sát generation mới thì tiếp tục Progressing.
- Condition có reason ProgressDeadlineExceeded được nhận diện Degraded.
- Còn thiếu updated replica, replica cũ chưa kết thúc hoặc replica mới chưa available thì tiếp tục Progressing.

Khi các điều kiện được kiểm tra đã thỏa, check trả Healthy. [Deployment health implementation v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/gitops-engine/pkg/health/health_deployment.go).

Đọc message để biết loại chờ trước khi hành động. “Chưa cập nhật đủ replica” không đồng nghĩa “image pull lỗi”; cần đọc ReplicaSet/Pod để xác định nguyên nhân thật.

Một Deployment paused có thể là thao tác có chủ đích, không phải lỗi template. Một deadline đã vượt là tín hiệu rollout cần xử lý, không tự ra lệnh rollback hoặc xóa Pod.

## 4. Deployment: lấy bằng chứng ở cả controller và Pod mới

Với resource lab có thật, thay context/namespace/name phù hợp:

```bash
kubectl --context lab-cluster -n catalog-lab get deployment catalog -o yaml
kubectl --context lab-cluster -n catalog-lab describe deployment catalog
kubectl --context lab-cluster -n catalog-lab rollout status deployment/catalog --timeout=60s
kubectl --context lab-cluster -n catalog-lab get replicasets,pods -l app=catalog
```

Selector app=catalog là ví dụ; dùng nhãn thật và đối chiếu owner/revision để không lấy nhầm Pod cũ hoặc workload khác.

Một thứ tự điều tra hữu ích:

| Dữ kiện | Hướng kiểm tra |
| --- | --- |
| Controller chưa quan sát spec | Điều kiện/controller và độ mới quan sát |
| Pod chưa được schedule | Requests, quota, affinity, taint và events liên quan |
| Container chưa start | Image reference/pull credential, volume và init container |
| Container chạy nhưng chưa Ready | Readiness, cấu hình ứng dụng và phụ thuộc |
| Pod mới available nhưng bản cũ còn chờ | Chiến lược rollout, termination và điều kiện thực tế |

Timeout của lệnh quan sát chỉ tạo điểm dừng để đọc bằng chứng. Nó không tự đặt một SLA cho ứng dụng hoặc chứng minh workload hỏng ngay khi hết 60 giây.

## 5. StatefulSet: health phải được đọc cùng chiến lược cập nhật

StatefulSet thường có định danh Pod ổn định và cách cập nhật liên quan tới ordinal/revision. Khi điều tra, đọc:

```text
metadata.generation / status.observedGeneration
spec.replicas / status.readyReplicas
spec.updateStrategy
rollingUpdate.partition nếu có
status.currentRevision / status.updateRevision / status.updatedReplicas
```

Implementation minh họa chờ controller quan sát spec, chờ đủ Pod Ready, rồi xét kiểu chiến lược. Với RollingUpdate có partition, tiêu chí cập nhật liên quan số Pod cần đổi theo partition. Với OnDelete, những điều kiện đã quan sát/Ready có thể đủ cho check Healthy dù không có một lần tự động thay mọi Pod bằng template mới. [StatefulSet health v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/gitops-engine/pkg/health/health_statefulset.go).

Vì vậy, không kết luận “mọi Pod đã nhận image mới” chỉ từ Healthy của StatefulSet. So image/revision từng Pod với kế hoạch cập nhật, đặc biệt khi dùng OnDelete hoặc rollout phân vùng.

Các trường hợp này là ý nghĩa của chiến lược đang chọn, không phải lý do tự động ép xóa tất cả Pod để làm chúng giống nhau.

## 6. StatefulSet: đọc Pod theo ordinal và kiểm tra storage trước tác động

Các lệnh đọc minh họa:

```bash
kubectl --context lab-cluster -n catalog-lab get statefulset catalog-db -o yaml
kubectl --context lab-cluster -n catalog-lab describe statefulset catalog-db
kubectl --context lab-cluster -n catalog-lab get pods,pvc
```

Đối chiếu Pod thuộc đúng StatefulSet bằng owner/nhãn thực tế. Một Pod ordinal chưa Ready có thể làm lượt cập nhật chờ theo thiết kế, trong khi những Pod khác vẫn phục vụ.

Khi Pod cần volume, đọc PVC, sự kiện attach/mount và readiness của ứng dụng. Không xóa PVC để chữa một trạng thái Progressing chưa rõ nguyên nhân.

Kubernetes mô tả riêng RollingUpdate, partition và OnDelete của StatefulSet; đây là dữ kiện cần dùng khi so điều đã xảy ra với điều người vận hành dự kiến. [StatefulSet update strategies](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/#update-strategies).

Với database/cluster có quorum, kế hoạch thay Pod và tương thích dữ liệu cần theo hướng dẫn ứng dụng/operator. Một health check resource không thay cho yêu cầu an toàn dữ liệu và kiểm tra dịch vụ.

## 7. Job: đang chạy thường là chưa hoàn tất

Job được thiết kế cho tác vụ hữu hạn. Một Pod Job đang Running không tự mang ý nghĩa “Job đã Healthy vì process đang sống”.

Ở implementation minh họa, Job health dựa vào conditions hoàn tất/thất bại/tạm dừng. Chưa có kết quả hoàn tất phù hợp thì Progressing, thất bại thì Degraded, suspend có hiệu lực thì Suspended và hoàn tất thành công thì Healthy. [Job health v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/gitops-engine/pkg/health/health_job.go).

Đọc các thông tin:

```text
spec.suspend, completions, parallelism và các giới hạn áp dụng
status.conditions, active, succeeded, failed
Pod của lần chạy và termination/exit code
reason/message của condition
```

Job có nhiều lần thử chưa chắc đã thất bại cuối cùng ngay từ Pod đầu tiên lỗi. Ngược lại, một Pod còn thấy trong namespace không chứng minh tác vụ đã đạt mục tiêu.

Không đổi health thành Healthy cho một migration chưa hoàn tất chỉ để sync tiếp tục. Cần hiểu tác dụng phụ, tính lặp lại và điều kiện thực hiện của tác vụ đó.

## 8. Job và CronJob cần thêm ngữ cảnh vòng đời

Ví dụ quan sát một Job đang có trong lab:

```bash
kubectl --context lab-cluster -n catalog-lab get job catalog-check -o yaml
kubectl --context lab-cluster -n catalog-lab describe job catalog-check
kubectl --context lab-cluster -n catalog-lab get pods -l batch.kubernetes.io/job-name=catalog-check
kubectl --context lab-cluster -n catalog-lab logs job/catalog-check
```

Kiểm tra nhãn Pod thực tế nếu phiên bản/công cụ dùng key khác. Khi đọc log, giữ giới hạn truy cập và dữ liệu nhạy cảm phù hợp.

Job retries, deadline, completion policy và cleanup có thể tác động điều bạn đang quan sát. Một Job bị TTL controller dọn cũng khác với một Job vẫn còn nhưng chưa hoàn thành; đọc vòng đời và cách nó được khai báo trong Application. [Kubernetes Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/).

CronJob còn có lịch, suspend, những Job đã tạo và chính sách liên quan. Không áp nguyên quy tắc “một Job hoàn tất” cho cả CronJob; kiểm tra health check được phiên bản/customization đang dùng hỗ trợ và những lần chạy liên quan.

Hook Job cũng cần đọc operation/phase và cleanup policy. Không chỉ lấy tình trạng resource cuối cùng sau cleanup để suy toàn bộ kết quả operation.

## 9. DaemonSet: so với số node cần chạy theo spec

DaemonSet không được đánh giá bằng số replica cố định giống Deployment. Cần xem desiredNumberScheduled, updatedNumberScheduled, numberAvailable và generation, cùng chiến lược update.

Implementation minh họa chờ quan sát generation và, trong chiến lược cập nhật tương ứng, chờ đủ Pod updated/available theo số cần schedule. OnDelete có cách kết luận riêng, nên Healthy không tự chứng minh mọi Pod trên node đã được thay theo template mới. [DaemonSet health v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/gitops-engine/pkg/health/health_daemonset.go).

Khi thiếu một node, đọc Pod/node thực tế để xác định node có nằm trong tập cần chạy không. Node selector, taint/toleration hoặc điều kiện scheduling có thể làm kỳ vọng “mỗi node đều có một Pod” không đúng với spec đang khai báo.

Không ép xóa Pod agent trên mọi node chỉ vì một con số chưa khớp. Thu hẹp tới node và nguyên nhân bị chờ trước khi chọn bước xử lý.

## 10. Pod: Running, Ready và thành công tác vụ là những điều khác

Đọc ít nhất phase, conditions, containerStatuses và initContainerStatuses. Với process dài hạn, readiness có ý nghĩa khác việc container đã được tạo. Với tác vụ hữu hạn, Succeeded mới là một kết quả hoàn tất theo vòng đời phù hợp.

Check Pod trong mốc minh họa xét restartPolicy cùng trạng thái container/phase; Pod restartPolicy Always có lỗi như backoff có thể Degraded, còn Pod hữu hạn đang chạy có thể Progressing. [Pod health v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/gitops-engine/pkg/health/health_pod.go).

Ví dụ những câu hỏi nguyên nhân:

| Quan sát | Câu hỏi tiếp theo |
| --- | --- |
| Pending | Đã schedule chưa, đang chờ tài nguyên/volume gì? |
| ImagePullBackOff | Image, credential và kết nối registry nào đang lỗi? |
| CrashLoopBackOff | Process/command/config/resource gây thoát thế nào? |
| Running nhưng chưa Ready | Probe/condition hoặc ứng dụng đang chờ gì? |
| Succeeded | Đây có đúng tác vụ hữu hạn và kết quả nghiệp vụ mong đợi không? |

Pod của Deployment không tự trở thành đầu vào trực tiếp của Application health chỉ vì có node trong cây. Hãy xem cả trạng thái workload cha và vai trò Pod trong revision hiện tại.

## 11. PVC: Bound là điều kiện bind, không phải kiểm tra dữ liệu

Implementation minh họa ánh xạ PVC Pending thành Progressing, Bound thành Healthy và Lost thành Degraded; phase không được nhận diện có thể Unknown. [PVC health v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/gitops-engine/pkg/health/health_pvc.go).

Khi PVC còn chờ:

```bash
kubectl --context lab-cluster -n catalog-lab get pvc catalog-data -o yaml
kubectl --context lab-cluster -n catalog-lab describe pvc catalog-data
```

Đọc storageClass, access mode, yêu cầu dung lượng và events từ provisioner/scheduler. Một số cách cấp phát đợi consumer/scheduling phù hợp; không gọi mọi Pending là lỗi cần thay StorageClass ngay.

Bound xác nhận quan hệ bind theo API, chưa chứng minh mount thành công ở Pod, ứng dụng đọc/ghi đúng, dữ liệu chưa hỏng hoặc backup đủ để khôi phục. Cơ chế reclaim/retention của lưu trữ cũng cần được hiểu riêng trước xóa. [Persistent Volumes và Claims](https://kubernetes.io/docs/concepts/storage/persistent-volumes/).

Đừng dùng trạng thái Healthy của PVC để bỏ qua lỗi volume hoặc database được workload báo.

## 12. Service và Ingress: cung cấp địa chỉ chưa chứng minh request thành công

Với Service LoadBalancer, implementation minh họa chờ status.loadBalancer.ingress có thông tin theo điều kiện check. Các Service khác có thể được đánh giá Healthy mà check không thử gọi backend hoặc thực hiện request người dùng. [Service health v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/gitops-engine/pkg/health/health_service.go).

Do đó, khi Service Healthy mà không truy cập được, kiểm tra selector, Pod readiness, EndpointSlice, port/targetPort và đường mạng thực tế. Cơ chế Service kết nối tới backend cần được đánh giá độc lập với nhãn health. [Kubernetes Service](https://kubernetes.io/docs/concepts/services-networking/service/).

Ingress còn phụ thuộc controller và cách nó phản ánh status. Healthy theo check có địa chỉ không tự chứng minh DNS, TLS, host/path, auth và upstream đều đúng. Nếu controller không cập nhật status theo kỳ vọng, cần xem hợp đồng và customization, không sửa workload theo phỏng đoán.

Một request chức năng đạt từ vị trí phù hợp là bằng chứng thêm về đường đi ứng dụng; nó cũng cần chọn endpoint không có tác dụng phụ ngoài ý định thử nghiệm.

## 13. ConfigMap, Secret và custom resource có giới hạn đánh giá riêng

Không có health check riêng cho một resource hiện hữu không tự đồng nghĩa nó Unknown hoặc hoàn toàn hợp lệ về nghiệp vụ. ConfigMap có đủ YAML hợp lệ vẫn có thể chứa endpoint sai; Secret tồn tại vẫn có thể hết hạn hoặc thiếu key ứng dụng cần.

Với custom resource, xác định built-in/bundled/custom check áp dụng cho kind đó. Đọc conditions, reason/message và observedGeneration nếu API dùng đúng; không bịa một quy tắc Ready chung cho mọi operator.

Custom health check có thể thay cách diễn giải built-in resource. Nếu health khác kết quả bạn tính từ implementation minh họa, kiểm tra cấu hình đang vận hành trước khi kết luận lỗi controller.

Cũng phân biệt thay status check với thay trạng thái thật. Viết check luôn trả Healthy sẽ làm tín hiệu xanh hơn nhưng không sửa resource hoặc dịch vụ.

## 14. Thực hành đọc các snapshot, rồi đối chiếu trên lab thật

Các dữ kiện dưới đây là snapshot rút gọn để học suy luận, không phải manifest đem apply:

| Tình huống | Dữ kiện | Nhận định cần kiểm chứng |
| --- | --- | --- |
| Deployment A | generation 12, observedGeneration 11 | Status chưa phản ánh spec mới; đọc message/controller |
| Deployment B | Còn thiếu available của bản updated | Rollout chưa đạt điều kiện; điều tra Pod mới |
| StatefulSet C | OnDelete, Pod Ready nhưng image cũ | Healthy có thể phù hợp check; kế hoạch đổi Pod chưa tự hoàn tất |
| Job D | Có Complete thành công phù hợp | Tác vụ đạt kết quả theo check; xem xác nhận nghiệp vụ cần thiết |
| Job E | Failed với reason/message | Degraded; đọc Pod/log và policy retry |
| PVC F | Bound | Bind đạt; vẫn cần kiểm tra workload sử dụng |
| Service G | ClusterIP hiện Healthy | Chưa có bằng chứng backend hoặc request hoạt động |

Chọn những resource tương ứng có thật ở môi trường thử nghiệm được phép quan sát; không cần tạo đủ mọi kind hoặc chủ động gây lỗi storage/database.

Lập bảng gồm resource, spec đang yêu cầu, status/condition, message health, nguyên nhân đã có bằng chứng và kiểm tra còn thiếu. Nếu không có một resource trong lab, giữ tình huống đó ở mức bài tập snapshot thay vì tự triển khai hệ thống mới ngoài phạm vi.

## 15. Nối kết quả với Application và kiểm chứng hoàn tất

Bắt đầu từ Application thật:

```bash
argocd app get catalog-health-lab --refresh
argocd app get catalog-health-lab -o tree=detailed
argocd app get catalog-health-lab --show-operation
```

Xác định resource trực tiếp đủ điều kiện đang đóng góp trạng thái tổng thể. Một node con lỗi trong cây là đầu mối điều tra, nhưng không thay quy tắc tổng hợp hoặc check của resource cha.

Sau một lượt triển khai lab đã được review/cho phép, có thể quan sát điều kiện với timeout rõ:

```bash
argocd app wait catalog-health-lab --sync --health --timeout 60
```

Nếu hết hạn, quay về kind/message cụ thể thay vì chỉ tăng thời gian hoặc bỏ check. Lệnh quan sát không tự khôi phục ứng dụng.

Một kết luận hoàn tất nên nói rõ revision, operation, resource/check đạt điều kiện và kiểm tra chức năng/dữ liệu liên quan. Ví dụ “Deployment rollout đạt điều kiện, Service có backend phù hợp và request đọc đã thành công” cụ thể hơn “mọi thứ xanh”.

Không dùng Sync/Healthy để thay cho xác nhận migration hoặc backup trong một nâng cấp có tác động dữ liệu.

## 16. Tự kiểm tra

Một Application có Deployment, StatefulSet OnDelete, Job migration, PVC và Service ClusterIP. Deployment Synced nhưng Progressing, StatefulSet Healthy với một số Pod còn image cũ, Job vẫn Running, PVC Bound và Service Healthy nhưng request lỗi.

Hãy giải thích:

1. Vì sao không có một tiêu chí chung “Pod đang chạy là khỏe” cho cả tập này?
2. Deployment đang chờ generation, updated hay available cần được phân biệt thế nào?
3. StatefulSet Healthy có chứng minh rollout image mới theo OnDelete đã hoàn tất không?
4. Job Running và PVC Bound còn thiếu bằng chứng gì cho mục tiêu ứng dụng?
5. Service Healthy cần kiểm tra backend và đường request nào để xác nhận chức năng?

Hoàn thành bài khi bạn đọc được **tiêu chí health của từng kind, status/message hỗ trợ nó và giới hạn của kết luận Healthy**. Từ đó, việc xử lý sự cố bắt đầu ở đúng controller/resource và có bằng chứng để xác nhận kết quả.