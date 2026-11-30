# Giám sát Fargate, Autopilot và các giới hạn môi trường quản lý

Môi trường quản lý giúp giảm công việc vận hành node, nhưng cũng thay đổi vị trí đặt bộ thu và dữ liệu có thể quan sát. Một Agent DaemonSet phù hợp với worker VM thông thường có thể không chạy trên Fargate; một host metric xuất hiện từ sidecar cũng có thể chỉ mô tả container Agent, không phải máy vật lý của nhà cung cấp.

Bài này phân biệt EKS Fargate, ECS Fargate và GKE Autopilot, rồi thiết kế cách quan sát dựa trên phạm vi thực tế. Trọng tâm là Kubernetes với EKS Fargate và Autopilot; ECS Fargate được đối chiếu để tránh áp nhầm hướng dẫn chỉ vì cùng dùng tên Fargate.

## 1. Xác định đúng sản phẩm trước khi chọn bộ thu

| Môi trường | Đơn vị triển khai chính | Điểm cần nhận diện |
| --- | --- | --- |
| EKS trên EC2 | Kubernetes pod trên worker node | Có node do nhóm quản lý theo mô hình EKS tương ứng |
| EKS Fargate | Kubernetes pod trên Fargate | Fargate profile và giới hạn của pod compute |
| ECS Fargate | ECS task gồm các containers | Task definition, ECS metadata và ECS networking |
| GKE Standard | Kubernetes pod trên node pools | Node access/cấu hình phụ thuộc cách quản lý cluster |
| GKE Autopilot | Kubernetes workload với hạ tầng do GKE quản lý | Admission, resource rules và cơ chế workload được hỗ trợ |

Một EKS cluster có thể có cả EC2 nodes và Fargate pods. Trong trường hợp đó, không được xem toàn cluster như chỉ có một kiểu thu thập.

Các câu hỏi đầu tiên:

```text
Đây là EKS hay ECS?
Workload cụ thể chạy trên compute loại nào?
Ai quản lý node và những quyền nào được phép?
Đơn vị cần theo dõi là host, pod/task, workload hay request?
Agent/Collector nào đang thu và thu từ nguồn nào?
```

Một nhãn môi trường do ứng dụng tự đặt không thay bằng chứng scheduling. Với Kubernetes, đối chiếu node/pod và thông tin provider; với ECS, đọc launch type/capacity và task definition thực tế.

## 2. Quyền quan sát phải theo ranh giới compute

Mô hình để suy luận:

```mermaid
flowchart TD
    W[Workload cần quan sát] --> P{Compute đang dùng}
    P -->|Worker VM phù hợp| N[Node Agent theo mô hình được hỗ trợ]
    P -->|EKS Fargate| S[Agent sidecar trong pod cần theo dõi]
    P -->|ECS Fargate| T[Agent trong cùng task cần theo dõi]
    P -->|GKE Autopilot| A[Agent triển khai theo cấu hình Autopilot]
    N --> D[Datadog]
    S --> D
    T --> D
    A --> D
```

Trong môi trường không cho truy cập host kernel/runtime theo kiểu thông thường, một manifest có thêm host mounts hoặc `privileged` không tự mở ra khả năng thu. Nó có thể bị từ chối hoặc hoạt động với phạm vi khác bạn kỳ vọng.

Vì vậy, hợp đồng quan sát nên ghi cả dữ liệu có và giới hạn:

| Tín hiệu | Nguồn dự kiến | Độ phủ cần chứng minh |
| --- | --- | --- |
| Resource usage | Metadata/kubelet/runtime được hỗ trợ | Đúng container/pod/task, unit và timestamp |
| Workload state | Kubernetes/ECS control plane | Desired/running/ready theo đối tượng |
| Logs | Đường thu đã chọn | Source/service, độ mới và duplicate |
| Traces | SDK và receiver phù hợp | Request thử tới đúng service |
| Host/kernel | Chỉ khi môi trường hỗ trợ | Không suy từ tên metric hoặc tên sản phẩm |

Không dùng từ “full visibility” nếu chưa xác định những ô nào trong bảng thực sự đã được kiểm tra.

## 3. EKS Fargate không chạy DaemonSet Agent như EC2 nodes

AWS nêu rõ EKS Fargate không hỗ trợ DaemonSets, privileged containers, `HostPort` và `HostNetwork` trong pod manifest. Mỗi Fargate pod có compute boundary riêng. [Tài liệu AWS EKS Fargate considerations](https://docs.aws.amazon.com/eks/latest/userguide/fargate.html).

Hệ quả thiết kế:

- Một DaemonSet khỏe trên EC2 workers chưa phủ các Fargate pods.
- Không thêm toleration để “ép” DaemonSet chạy trên Fargate; đó không phải vấn đề scheduling thông thường.
- Không dùng địa chỉ host và hostPort như mặc định cho đường application → Agent.
- Các tính năng cần quyền kernel/host phải được kiểm tra hỗ trợ riêng.

Trong Datadog, EKS Fargate dùng Agent sidecar cho mỗi application pod cần giám sát. Sidecar thu dữ liệu trong phạm vi pod và có thể kết nối Cluster Agent để bổ sung metadata/chức năng cấp cluster. Các system metrics do sidecar báo có thể chỉ thuộc container Agent, không phải host bên dưới. [Tài liệu Datadog EKS Fargate](https://docs.datadoghq.com/integrations/eks_fargate/).

Một graph `system.cpu.*` có giá trị không phải bằng chứng bạn đang quan sát toàn bộ CPU của hạ tầng Fargate. Mở metadata, đọc phạm vi nguồn và đối chiếu với metric pod/container cần dùng.

## 4. EKS Fargate cần sidecar, quyền và kết nối nhất quán

Trước triển khai, cần chuẩn bị:

```text
Fargate profile khớp namespace/labels của workload
Agent sidecar qua cơ chế được hỗ trợ
ServiceAccount và RBAC cho dữ liệu cần đọc
API key đúng site/organization
Cluster Agent và auth token thống nhất khi dùng đường đó
Secret ở đúng namespace ứng dụng
Network từ sidecar tới Cluster Agent và Datadog
Tài nguyên cho application lẫn sidecar
```

Secret có cùng tên ở hai namespace là hai objects riêng. Nếu Agent sidecar cần secret trong namespace workload, Secret chỉ tồn tại ở namespace Datadog không tự đáp ứng được tham chiếu đó.

Token kết nối Cluster Agent có vai trò khác API key gửi backend. Đổi một giá trị không thay được giá trị còn lại. Nếu cơ chế cài tự tạo token ngẫu nhiên nhưng sidecar dùng token khác, pod có thể chạy mà metadata/Cluster Agent communication vẫn lỗi.

Với cách tiêm sidecar tự động, kiểm tra version của Admission Controller cùng provider profile. Sidecar Agent injection không đồng nghĩa SDK APM đã được inject hoặc mọi log source đã bật.

Nếu dùng manifest sidecar thủ công, giữ cấu hình trong nguồn quản lý của ứng dụng và đối chiếu hướng dẫn version đang dùng. Không sao chép nguyên host mounts của Docker/EC2 Agent vào pod Fargate.

## 5. Phạm vi injection trong cluster hỗn hợp

Một cluster hỗn hợp cần phân chia rõ:

| Nhóm workload | Mô hình thu dự kiến |
| --- | --- |
| Pod trên EC2 worker được hỗ trợ | Node Agent theo cấu hình Kubernetes thông thường |
| Pod trên Fargate cần quan sát | Agent sidecar trong pod đó |
| Metadata/state/events cấp cluster | Cluster Agent cùng các check/collector đã cấu hình |

Không tiêm sidecar vào mọi pod EC2 chỉ vì muốn dùng một rule cho toàn cluster. Điều đó có thể tạo dữ liệu/resource overhead không cần thiết hoặc chồng với Node Agent.

Một fragment Helm minh họa selection cho EKS Fargate, cần merge vào cấu hình hiện hữu và xác minh schema phiên bản:

```yaml
clusterAgent:
  admissionController:
    enabled: true
    agentSidecarInjection:
      enabled: true
      provider: fargate
      selectors:
        - objectSelector:
            matchLabels:
              observability.example.com/agent: fargate-sidecar
```

Nhãn selector là quy ước lab do nhóm chọn. Chỉ gắn vào pod template của workload có compute profile và thiết kế sidecar tương ứng. Nó không tự làm pod chuyển sang Fargate; việc đó thuộc Fargate profile/scheduling.

Nếu cluster chỉ có Fargate, xem cấu hình tắt standard Node Agent và vị trí chạy Cluster Agent theo hướng dẫn. Nếu có EC2, giữ Node Agent đúng tập node cần thu. Không dùng một toggle toàn cluster mà chưa hiểu nó sẽ làm mất coverage phần nào.

## 6. ECS Fargate là mô hình task, không phải pod

ECS Fargate dùng Agent container trong cùng task definition để đọc dữ liệu task/container từ ECS metadata. Biến `ECS_FARGATE=true` thuộc cấu hình Agent cho môi trường này. Đó là đường khác với `DD_EKS_FARGATE=true` trên EKS Fargate. [Tài liệu Datadog ECS Fargate](https://docs.datadoghq.com/integrations/ecs_fargate/).

Không áp Kubernetes ServiceAccount, pod annotations hoặc Helm DaemonSet vào ECS task definition. Ngược lại, một task JSON không phải manifest có thể `kubectl apply` lên EKS.

Cần đọc riêng:

| Thành phần ECS | Điều cần xác minh |
| --- | --- |
| Task definition revision | Application, Agent và log router nào được khai báo? |
| Task resources | Tổng CPU/memory đủ cho các containers? |
| IAM roles | Runtime, image/secret/log driver có đúng quyền? |
| Network | Task có route cần cho image pull và telemetry? |
| Container health/lifecycle | Agent kết thúc có tác động task như thiết kế không? |

Cloud integration có thể mang dữ liệu dịch vụ cloud vào Datadog, nhưng không tự chứng minh task nào cũng có Agent hoặc detailed application telemetry. Đánh giá từng nguồn theo độ trễ và phạm vi riêng.

Trong một đội dùng cả ECS và EKS, nên ghi rõ tiền tố môi trường trong runbook để người trực không dùng nhầm lệnh rollout và cách kiểm tra Agent.

## 7. Localhost có ý nghĩa theo network namespace

Trong EKS Fargate, application và sidecar cùng pod chia sẻ network namespace; trong ECS Fargate, containers cùng task có thể liên lạc qua localhost theo task networking. Đây là khác biệt quan trọng so với hai Docker containers độc lập trên một bridge.

AWS mô tả ECS Fargate mỗi task có ENI và các containers trong task có thể giao tiếp qua `localhost`. Đường ra registry/AWS services và backend vẫn cần routing phù hợp. [Tài liệu ECS Fargate task networking](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/fargate-task-networking.html).

Đọc endpoint theo từng đoạn:

```text
Application → Agent cùng pod/task
Agent sidecar → Cluster Agent nếu có
Agent → Datadog site
Log router/Forwarder → Datadog theo đường logs
Runtime → Registry/Secret service
```

Một app gửi trace tới `localhost` thành công không chứng minh Agent gửi backend được. Agent lấy được metrics cũng không chứng minh log router có egress đúng.

Không mở receiver APM hoặc DogStatsD ra public interface chỉ để tránh hiểu network scope. Chọn địa chỉ/protocol theo tài liệu của mô hình đang dùng, rồi xác minh bằng một request/metric thử.

## 8. GKE Autopilot không phải Fargate mang tên khác

Autopilot vẫn là Kubernetes nhưng GKE quản lý node infrastructure và thực thi các constraints lên workloads. Cách triển khai Datadog dùng cấu hình Autopilot được hỗ trợ, không tự chuyển thành một Agent sidecar trên mỗi pod chỉ vì node được quản lý.

Các workloads cần quyền cao có cơ chế partner/allowlist. Google liệt kê Datadog là Autopilot partner cho observability; điều này không có nghĩa mọi image, mount hoặc cấu hình tự sửa đều được phép. [Tài liệu GKE Autopilot partners](https://docs.cloud.google.com/kubernetes-engine/docs/resources/autopilot-partners).

Những câu hỏi vận hành:

| Câu hỏi | Vì sao cần hỏi |
| --- | --- |
| GKE version và compute class nào? | Constraints/resources có thể khác |
| Datadog chart/Operator có Autopilot provider support không? | Cần cấu hình/mounts/admission phù hợp |
| Workload Agent có khớp allowlist cần thiết không? | Quyền đặc biệt dựa trên workload được chấp nhận |
| Pod sau admission có resources nào? | Khác với file nguồn có thể ảnh hưởng scheduling |
| Agent có phủ node của Spot/special compute không? | Taints và eligibility có thể gây khoảng trống |

Không suy “Autopilot luôn cấm mọi host access” rồi bỏ mọi khả năng monitoring; cũng không suy “Datadog là partner” rồi cấp quyền tùy ý. Đọc capability của đúng feature và version.

## 9. Cấu hình Autopilot theo chart hoặc Operator

Fragment Helm thường cần provider cùng đường pod discovery phù hợp:

```yaml
providers:
  gke:
    autopilot: true

datadog:
  kubelet:
    useApiServer: true
```

Fragment này không chứa credentials, site, cluster name và toàn bộ resource settings. Merge vào release đã được quản lý, dùng chart/Agent versions hỗ trợ. `useApiServer` cho phần discovery được hướng dẫn không có nghĩa mọi kubelet metric đều biến thành dữ liệu lấy từ API server.

Với Operator mới hỗ trợ provider annotation, cấu hình có dạng:

```yaml
metadata:
  annotations:
    agent.datadoghq.com/cluster-provider: gke-autopilot
```

Tài liệu hiện hành mô tả annotation này cho Operator 1.29 trở lên; các bản cũ có cách khác. Không đặt đồng thời annotation mới và experimental cũ chỉ để thử. [Tài liệu Datadog Kubernetes distributions: Autopilot](https://docs.datadoghq.com/containers/kubernetes/distributions/#autopilot).

Không quay lại kubelet read-only port đã deprecated để né một lỗi discovery. Xác minh provider mode, RBAC và đường được hỗ trợ của phiên bản đang chạy.

Sau reconcile/install, đọc pod thật, events và Agent status. Một values file có `autopilot: true` chưa đủ chứng minh mỗi node/workload cần thu đã có dữ liệu mới.

## 10. Allowlists và admission là một lớp lỗi riêng

Autopilot có thể chặn workload vì một cấu hình không khớp chính sách/allowlist, trước khi Agent có cơ hội chạy. Lỗi đó khác API key sai hoặc không kết nối Datadog.

Google mô tả `AllowlistSynchronizer` và các allowlists để cho phép workloads có quyền đặc biệt theo phạm vi được hỗ trợ. Cơ chế này ràng buộc workload cụ thể, không phải quyền privileged chung cho mọi pod. [Tài liệu privileged workloads trên Autopilot](https://docs.cloud.google.com/kubernetes-engine/docs/how-to/run-autopilot-partner-workloads).

Khi pod bị từ chối:

```text
Đọc admission message và object cụ thể
Kiểm tra chart/Operator/provider version
Kiểm tra allowlist/synchronizer status nếu kiến trúc sử dụng
Đối chiếu image, volumes, capabilities và resource constraints
Xem webhook khác có thay pod sau bước tạo cấu hình hay không
Giữ cấu hình trong nguồn quản lý, không sửa ngẫu nhiên resource sinh ra
```

Một webhook khác thêm container/volume có thể làm workload partner không còn khớp allowlist. Cần xử lý tương tác theo hướng dẫn workload, không xóa admission policies toàn cluster. [Tài liệu troubleshooting Autopilot privileged workloads](https://docs.cloud.google.com/kubernetes-engine/docs/troubleshooting/autopilot-privileged-workloads).

Ghi lại nguyên nhân từ chối đã loại thông tin nhạy cảm. Nếu chỉ ghi “Agent Pending”, bạn có thể bỏ sót rằng workload chưa từng được admission chấp nhận.

## 11. Resource requests của bộ thu là một phần thiết kế

Ở mô hình sidecar, overhead đi cùng mỗi pod/task. Ở mô hình node Agent, overhead thường đi theo tập node được phủ. Hai cách mở rộng này không có cùng số lượng bộ thu.

Ví dụ toán học giả định, không phải recommendation sizing:

```text
100 pod × sidecar request 50m CPU = 5 CPU được request
100 pod × sidecar request 128Mi = 12.800 MiB = 12,5 GiB
```

Giữ cùng đơn vị khi cộng tài nguyên và tách requests khỏi measured usage.

Đây chỉ là tổng requests minh họa. Nó chưa bao gồm app, init containers, router, platform overhead, capacity rounding hoặc quy tắc thanh toán. Không dùng nó như bảng dự toán tiền.

Với EKS Fargate, cách provision CPU/memory cho pod có quy tắc riêng; thêm sidecar có thể ảnh hưởng cấu hình compute được cấp. Đối chiếu pod resources thực tế và hướng dẫn AWS. [Tài liệu Fargate pod configuration](https://docs.aws.amazon.com/eks/latest/userguide/fargate-pod-configuration.html).

Sizing cần dựa trên tính năng đã bật, số container/checks, traffic, log volume và thời gian startup. Một Agent thiếu memory có thể bị OOM và làm mất visibility đúng lúc workload cần điều tra.

## 12. Autopilot có thể điều chỉnh pod resources

Autopilot áp defaults và kiểm tra min/max/ratios theo compute configuration; pod được admission chấp nhận có thể khác phần requests/limits ban đầu. Vì vậy cần đọc object sau admission, không chỉ file Git. [Tài liệu Autopilot resource requests](https://docs.cloud.google.com/kubernetes-engine/docs/concepts/autopilot-resource-requests).

Kiểm tra Kubernetes:

```bash
kubectl -n datadog get pods -o wide
kubectl -n datadog describe pod <AGENT_POD>
kubectl -n datadog get pod <AGENT_POD> -o yaml
```

Output YAML có thể chứa cấu hình nội bộ; chỉ chia sẻ phần cần thiết sau khi xem xét.

Ghi resources cho từng container thực sự tồn tại: Core Agent, Trace Agent, Process Agent, System Probe hoặc thành phần khác theo tính năng. Không gán một con số “Agent cần bao nhiêu RAM” cho mọi topology.

Đừng giả định mọi cluster Autopilot có cùng hành vi bursting hoặc luôn ép limits bằng requests. Các quy tắc thay theo khả năng/version/compute class. Dùng resource spec đã được chấp nhận và observed usage để giải thích.

Nếu giảm requests để tiết kiệm nhưng admission nâng lại theo minimum, cần nhìn sự thay đổi thực tế trước khi kết luận tối ưu đã có hiệu lực.

## 13. Logs cần một đường thu được chọn rõ

| Môi trường | Các đường cần cân nhắc theo hỗ trợ |
| --- | --- |
| ECS Fargate | FireLens/Fluent Bit tới Datadog, hoặc CloudWatch Logs và Forwarder theo thiết kế |
| EKS Fargate | Agent native kubelet logging ở version hỗ trợ, hoặc Fluent Bit/CloudWatch/Forwarder |
| GKE Autopilot | Agent log collection được provider hỗ trợ, hoặc đường logging khác đã quản lý |

Không lấy mẫu mount Docker logs trên EC2 áp vào mọi managed pod. Đường filesystem và quyền đọc có thể không tồn tại như trên host tự quản.

EKS Fargate hiện có native logging qua Agent/kubelet ở các Agent versions hỗ trợ, nên không nên lặp lại kết luận cũ rằng bắt buộc chỉ dùng CloudWatch Forwarder. Chọn đường dựa trên version, quyền, selection và yêu cầu vận hành; xác minh source thực tế.

Các tiêu chí kiểm tra logs:

```text
Một marker thử có timestamp và workload identity đã biết
Đúng service/source/environment
Không bị hai pipelines gửi trùng cùng record
Parsing và multiline phù hợp
Độ trễ trong giới hạn kỳ vọng
Log router/Agent có đủ tài nguyên và retry/offset behavior được hiểu
```

Bật Logs Agent không tự chọn mọi nguồn; bật collect-all có phạm vi rộng hơn chọn workload cụ thể. Đánh giá lưu lượng trước khi mở rộng.

## 14. APM và instrumentation phải được kiểm tra riêng

Traces cần application SDK/instrumentation, endpoint tới receiver và Agent gửi backend. Có detailed container metrics chưa chứng minh request đã được instrument.

Trong cùng pod/task, đường local có thể phù hợp với sidecar. Với Autopilot dùng node Agent, transport phải theo cấu hình được hỗ trợ; không copy địa chỉ localhost của Fargate sang một app pod khác network namespace.

Instrumentation tự động có compatibility riêng. Tài liệu SSI hiện hành phân biệt ECS Fargate chưa được hỗ trợ và EKS Fargate ở Preview; không suy từ việc sidecar injection hoạt động rằng mọi kiểu SSI đều có cùng mức hỗ trợ. [Tài liệu SSI Compatibility](https://docs.datadoghq.com/tracing/trace_collection/single-step-apm/compatibility/).

Một cách xác minh phù hợp:

1. Chọn application lab và runtime được hỗ trợ.
2. Ghi rõ SDK nằm trong image, được local injection hay SSI.
3. Kiểm tra pod/task mới có cấu hình như mong muốn.
4. Tạo request thử không mang dữ liệu thật.
5. Tìm trace mới đúng service/env/version.
6. Đối chiếu workload/task/pod identity và receiver path.

Nếu lựa chọn Preview không phù hợp yêu cầu rollout, dùng cách instrument được hỗ trợ khác cho ứng dụng. Không bật thêm nhiều tracers cùng lúc để “tăng cơ hội có traces”.

## 15. Host/kernel features cần ma trận hỗ trợ riêng

Không gom mọi chức năng Datadog vào một nhãn “Agent supported”. Một môi trường có thể cho metrics/logs/APM nhưng không có một tính năng cần host kernel hoặc network visibility đặc thù.

Ví dụ, tài liệu Datadog nêu Cloud Network Monitoring không được hỗ trợ trên EKS Fargate. Giới hạn đó không tự áp cho mọi tính năng network hoặc mọi môi trường Autopilot khác; cần kiểm tra đúng sản phẩm/cơ chế.

Lập bảng theo yêu cầu thật:

| Tính năng cần dùng | Môi trường/version | Trạng thái hợp đồng |
| --- | --- | --- |
| Pod/container CPU và memory | Ghi nguồn cụ thể | Đã xác minh / chưa xác minh |
| Workload desired/available state | Ghi cluster metadata path | Đã cấu hình / còn thiếu |
| App logs | Ghi route | Đã nhận marker / chưa đạt |
| APM | Ghi SDK và transport | Đã có trace thử / chưa đạt |
| Kernel/eBPF/network feature | Ghi compatibility | Được hỗ trợ / không áp dụng / cần điều kiện |
| Host OS diagnostics | Ghi quyền thực có | Có giới hạn nào cần nhà cung cấp hỗ trợ? |

Một ô “không áp dụng theo nền tảng” khác một ô “đáng lẽ có nhưng collector hỏng”. Giữ phân biệt này trong dashboard và monitor để không cảnh báo vĩnh viễn cho dữ liệu nền tảng không cung cấp.

## 16. IAM, Kubernetes RBAC và Datadog credentials không thay thế nhau

Ba lớp quyền:

| Lớp | Ví dụ trách nhiệm |
| --- | --- |
| Cloud IAM | Image pull, secret retrieval, log destination hoặc cloud API |
| Kubernetes RBAC | Đọc metadata/kubelet/API resources và event collection theo kiến trúc |
| Datadog credentials | Gửi telemetry đúng site/org hoặc xác thực giữa các Agent components |

Trong ECS còn cần phân biệt execution role với task role theo tác vụ. Trong EKS, ServiceAccount và cơ chế IAM cho workload có vai trò khác nhau. Thêm `cluster-admin` không sửa một Secrets Manager permission lỗi; API key Datadog đúng không cấp quyền đọc Kubernetes API.

Kiểm tra triệu chứng theo lớp: image pull, Secret resolution, pod admission, source access, local transport và submission. Không tăng quyền rộng cho cả workload chỉ vì chưa thấy một metric.

Với managed environment, một quyền không được nền tảng hỗ trợ không thể được tạo bằng cách sửa RBAC. Tập trung vào cơ chế supported hoặc nguồn telemetry thay thế đúng phạm vi.

## 17. Độ phủ trong môi trường co giãn phải theo workload

Task/pod identity thường ngắn hạn. Một host hoặc node ảo rời inventory có thể là kết quả scaling bình thường, không tự là outage.

Theo dõi ba mức:

```text
Workload/service: desired, running/ready, request errors và latency
Collector coverage: pod/task cần quan sát có bộ thu/data path như hợp đồng?
Instance timeline: pod/task cụ thể đã xảy ra điều gì trong khoảng đó?
```

Ví dụ một service có 20 replica, policy yêu cầu mỗi replica Fargate có Agent sidecar. Khi scale lên 30, không chỉ kiểm tra running replicas đạt 30; cần đối chiếu số pod mới thực sự có sidecar và telemetry đúng.

Một sidecar injection rule không khớp labels ở revision mới có thể làm app scale thành công nhưng coverage giảm. Ngược lại, một pod bị terminate đúng rollout không cần để lại host-down page mãi mãi.

Giữ monitor cho mất dữ liệu của tập đang kỳ vọng và monitor cho service capacity/availability. Đối chiếu lifecycle để phân biệt decommission hợp lệ với collector ngừng hoạt động ngoài ý định.

## 18. Lab xác minh trên một môi trường bạn đang có

Không cần tạo cả ba nền tảng để hoàn thành bài. Chọn một lab đã được quản lý, ghi đúng sản phẩm/version và chỉ thay đổi một workload thử.

### Nếu là EKS Fargate

Read-only checks ban đầu:

```bash
kubectl config current-context
kubectl get nodes -L eks.amazonaws.com/compute-type
kubectl -n <APP_NAMESPACE> get pods -o wide
kubectl -n <APP_NAMESPACE> describe pod <APP_POD>
```

Đối chiếu Fargate scheduling thật, sidecar containers, ServiceAccount/Secret references và resources sau admission. Chạy Agent status trong đúng sidecar nếu quyền truy cập cho phép:

```bash
kubectl -n <APP_NAMESPACE> exec <APP_POD> -c datadog-agent -- agent status
```

Container name có thể khác theo cơ chế injection; chọn tên thật từ pod spec. Tìm metric pod/container mới, một log marker theo route đã chọn và trace thử nếu APM nằm trong mục tiêu.

### Nếu là GKE Autopilot

Đọc Agent workloads, admission events và coverage:

```bash
kubectl -n datadog get daemonset,pod -o wide
kubectl -n datadog get events --sort-by=.metadata.creationTimestamp
kubectl -n datadog describe pod <AGENT_POD>
```

Đối chiếu provider configuration, resources thực tế và các node có workload thử. Nếu dùng Spot/compute class đặc biệt, xác định node nào cần tolerations phù hợp thay vì thêm wildcard cho mọi taint.

### Nếu là ECS Fargate

Đọc task definition revision, containers đang chạy, Agent environment flags không chứa secret, task resources và log route. Xác minh data theo task/container identity; không tìm một Kubernetes pod không tồn tại trong mô hình này.

## 19. Ghi kết quả bằng ma trận độ phủ

Một mẫu ghi nhận:

```text
Môi trường: EKS Fargate / ECS Fargate / GKE Autopilot
Versions: nền tảng, chart/Operator, Agent, Cluster Agent, SDK
Workload thử và identity tại thời điểm test
Cách đặt bộ thu: sidecar/task/node Agent theo provider
Metric resource: tên, unit, scope, timestamp mới
State/capacity: nguồn và giá trị đối chiếu
Logs: route, marker, source/service, duplicate check
APM: SDK, transport, trace thử nếu có
Resources: requests/limits/provisioned sau admission
Giới hạn đã biết: feature unsupported hoặc dữ liệu không có
Phần chưa xác minh và bước tiếp theo
```

Ví dụ kết luận có giới hạn: “Có CPU/memory của application container trong Fargate pod và trace thử đi qua sidecar. Chưa thu logs theo route đã chọn; không dùng system metrics của Agent để kết luận mức sử dụng host bên dưới.”

Không ghi “đã giám sát Fargate” khi mới thấy một cloud metric tổng hợp. Cũng không ghi “thiếu host metrics là lỗi” nếu hợp đồng observability không có quyền/nguồn để cung cấp loại metric đó.

Các lựa chọn tối ưu tài nguyên phải dựa trên số sau admission và usage quan sát được. Dữ liệu thiếu do OOM bộ thu không nên bị xem là cơ hội giảm cấu hình thu tiếp.

## 20. Những sai lầm cần tránh

| Sai lầm | Cách xử lý đúng hơn |
| --- | --- |
| Fargate là một hướng dẫn chung cho ECS/EKS | Xác định orchestrator và đơn vị task/pod |
| DaemonSet trên EC2 phủ cả Fargate | Kiểm tra sidecar coverage cho Fargate pods |
| Autopilot phải có một Agent trong mỗi app pod | Dùng mô hình provider được hỗ trợ |
| System CPU của sidecar là CPU host | Đọc source scope và chọn container/pod metrics |
| Một API key giải quyết mọi quyền | Tách cloud IAM, Kubernetes RBAC và Datadog auth |
| Localhost luôn sai trong container | Đọc network namespace của pod/task |
| Agent sidecar injection đồng nghĩa APM SDK injection | Kiểm tra hai cơ chế riêng |
| EKS Fargate logs luôn bắt buộc qua một đường cũ | Đối chiếu native/forwarded options theo version |
| Partner allowlist cho phép mọi biến thể manifest | Kiểm tra workload/config thực sự khớp |
| Requests trong Git là tài nguyên cuối | Đọc pod admitted và provisioned resources |
| Missing metric nào cũng phải alert | Phân biệt unsupported, chưa bật và collector hỏng |
| Số host hiện tại là số capacity kỳ vọng | Theo workload lifecycle và desired/ready state |
| Bật nhiều pipelines để chắc có logs | Chọn route, kiểm tra duplicate và chi phí thu |
| Một tính năng supported nghĩa mọi kernel feature đều supported | Lập ma trận theo sản phẩm/version |

Bài thực hành hoàn thành khi bạn xác định đúng môi trường, chứng minh một đường telemetry mới từ workload thử và mô tả rõ dữ liệu đó bao phủ đến đâu. Kèm một giới hạn của nền tảng và cách bạn sẽ quan sát mục tiêu vận hành bằng nguồn phù hợp, thay vì cố tái tạo quyền host mà môi trường không cung cấp.