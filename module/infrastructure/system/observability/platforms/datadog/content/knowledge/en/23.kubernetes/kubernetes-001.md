# Kiến trúc node Agent, Cluster Agent và Cluster Check Runner

## 1. Mục tiêu học tập

Trong một Kubernetes cluster, không nên để mọi node Agent cùng truy vấn tất cả metadata và cùng chạy một check giống nhau tới một dịch vụ chung. Cũng không thể bỏ node Agents rồi kỳ vọng một thành phần trung tâm nhìn thấy đầy đủ CPU, memory và logs cục bộ của mọi node.

Kiến trúc Datadog trên Kubernetes chia trách nhiệm: node Agent quan sát phạm vi node/workload, Cluster Agent tập trung một số dữ liệu và điều phối cấp cluster, còn Cluster Check Runner là nhóm Agent chuyên chạy các cluster checks khi cần tách tải.

Sau bài này, bạn có thể:

- Phân biệt ba thành phần và hình thức triển khai thường dùng.
- Tách đường metadata/cấu hình khỏi đường dữ liệu quan sát.
- Chọn node check, cluster check hoặc endpoint check theo đối tượng cần đo.
- Giải thích khi nào dùng Cluster Check Runners và chúng không thay thế chức năng nào.
- Xác định yêu cầu RBAC, token, network, secrets và năng lực thực thi.
- Kiểm chứng từ cấu hình được phát hiện, check được phân công tới dữ liệu nhận trong Datadog.

Hành vi mặc định và schema cấu hình phụ thuộc Agent, Cluster Agent, Helm chart hoặc Datadog Operator. Ví dụ là nền tảng để đọc kiến trúc, không phải manifest production hoàn chỉnh cho mọi môi trường.

## 2. Bức tranh tổng thể

```mermaid
flowchart TD
    API[Kubernetes API server] --> DCA[Cluster Agent]
    DCA -->|Metadata và cấu hình được phân công| NA[Node Agents]
    DCA -->|Cluster check configs nếu dùng runners| CCR[Cluster Check Runners]
    LOCAL[Kubelet runtime cgroup và nguồn node] --> NA
    APP[Pod ứng dụng trên node] -->|Logs traces metrics theo cấu hình| NA
    NA -->|Check khi được giao| TARGET[Dịch vụ hoặc endpoint cần quan sát]
    CCR -->|Cluster check khi được giao| TARGET
    NA --> DD[Datadog]
    CCR --> DD
    DCA -->|Dữ liệu cấp cluster hoặc của chính thành phần theo cấu hình| DD
```

Mũi tên mô tả vai trò logic, không phải toàn bộ kết nối, port hay một topology duy nhất. Một ứng dụng có thể dùng đường traces khác theo kiến trúc đã chọn.

Điểm chính là Cluster Agent không mặc định trở thành proxy vận chuyển mọi log/span từ node Agents. Nó giúp tập trung tương tác metadata và các chức năng cấp cluster; thành phần thực thi vẫn có đường xuất dữ liệu tương ứng.

Datadog mô tả Cluster Agent là lớp trung tâm giữa API server và node Agents để giảm tải truy vấn và cung cấp metadata cấp cluster. [Cluster Agent for Kubernetes](https://docs.datadoghq.com/containers/cluster_agent/).

## 3. So sánh ba thành phần

| Thành phần | Phạm vi chính | Cách triển khai thường gặp | Không nên kỳ vọng |
|---|---|---|---|
| Node Agent | Node, containers, nguồn cục bộ và checks được giao | DaemonSet trên các node đủ điều kiện | Tự nhìn đầy đủ mọi host từ một Pod đơn lẻ |
| Cluster Agent | Metadata/điều phối và chức năng cấp cluster theo cấu hình | Deployment với replicas và Service phù hợp | Chạy mọi integration hoặc chuyển tiếp mọi telemetry |
| Cluster Check Runner | Thực thi nhóm cluster checks chuyên biệt | Deployment Agent được cấu hình vai trò runner | Thay thế node Agent thu tài nguyên từng node |

Tên Cluster Agent và Cluster Check Runner dễ gây nhầm. Cluster Agent quyết định và phân phối cấu hình theo cơ chế dispatch; runner là nơi check thật sự chạy khi được phân công.

Một runner vẫn là một loại triển khai Agent với vai trò riêng, không phải Kubernetes controller của ứng dụng. Nó không lập lịch application Pods hay tự thay đổi Deployment đang được đo.

## 4. Node Agent và tính cục bộ

Node Agent cần nguồn dữ liệu gần node: kubelet, runtime, cgroup/proc hoặc paths logs theo nền tảng và tính năng. Nó cũng có thể chạy integrations của containers được Autodiscovery phát hiện.

DaemonSet giúp duy trì Pod trên các node thuộc phạm vi được chọn. Không mặc định có Agent trên mọi node vật lý chỉ vì DaemonSet tồn tại: selectors, affinity, taints/tolerations, OS hoặc môi trường managed có thể làm phạm vi khác. [Kubernetes DaemonSet](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/).

Khi một node thiếu dữ liệu, kiểm tra Agent có thực sự chạy trên node đó, có đủ nguồn đọc và có gửi được không. Cluster Agent healthy không bù được mount hoặc quyền cục bộ còn thiếu.

Các chức năng logs, APM receiver, process hoặc kernel/network có thể cần cấu hình riêng. Node Agent đã có CPU metrics không chứng minh tất cả chức năng đó đã bật.

## 5. Cluster Agent và metadata cấp cluster

Kubernetes API chứa quan hệ giữa Pods, namespaces, Services, workloads và các cấu hình điều khiển. Metadata đó giúp biến một số đo container thành thông tin có thể lọc theo workload hoặc owner.

Nếu mỗi node Agent độc lập lấy cùng tập metadata cấp cluster, chi phí truy vấn và quản lý quyền có thể tăng theo số node. Cluster Agent giúp tập trung các trách nhiệm được hỗ trợ và chuyển thông tin cần thiết tới node Agents.

Tuy nhiên, cần phân biệt:

```text
Trạng thái resource trong Kubernetes API.
Usage thực tế do node/runtime đo.
Tình trạng endpoint do integration check quan sát.
Kết quả nghiệp vụ do ứng dụng tạo.
```

Ví dụ Deployment mong muốn 5 replicas là state/configuration. CPU của container là usage. HTTP endpoint trả lỗi là một phép quan sát kết nối/ứng dụng. Không một lớp nào tự thay thế toàn bộ các lớp còn lại.

Một số chức năng như external metrics cho autoscaling hoặc admission/instrumentation có thể liên quan Cluster Agent khi được bật. Không nên suy ra mọi cluster đều dùng các chức năng đó chỉ vì thành phần đã được cài.

## 6. Từ Autodiscovery tới nơi thực thi check

Một check có thể được cấu hình bằng nguồn tĩnh hoặc cơ chế Autodiscovery phù hợp. Cần biết bốn bước riêng:

```text
Cấu hình được tìm thấy.
Mục tiêu và biến template được giải quyết.
Check được gán cho một nơi thực thi phù hợp.
Check chạy và dữ liệu được gửi.
```

Một ConfigMap có nội dung đúng chưa chứng minh Cluster Agent đã đọc nó. Một check đã dispatch chưa chứng minh runner truy cập được mục tiêu. Một check chạy thành công cũng chưa chứng minh query Datadog đang lọc đúng tags.

Vì vậy, kiểm chứng theo từng bước. Đừng dùng trạng thái Pod Running của các thành phần làm bằng chứng duy nhất cho toàn chuỗi.

## 7. Node check, cluster check và endpoint check

| Kiểu | Mục tiêu điển hình | Lý do chọn |
|---|---|---|
| Check cục bộ/node | Nguồn gắn với node hoặc container cụ thể | Cần locality và nguồn cục bộ |
| Cluster check | Dịch vụ chung trong cluster hoặc endpoint bên ngoài | Tránh mọi node cùng chạy bản check tương đương |
| Endpoint check | Từng endpoint phía sau Kubernetes Service | Cần thấy từng backend, không chỉ địa chỉ load-balanced |

Cluster check thích hợp với một managed database hoặc một Service endpoint chung. Cluster Agent giữ cấu hình và dispatch tới Agent thực thi, thay vì để mỗi node tự chạy cùng check. [Cluster Checks](https://docs.datadoghq.com/containers/cluster_agent/clusterchecks/).

Một HTTP check tới địa chỉ Service có thể chỉ quan sát backend được chọn ở lần gọi đó. Nó không tự scrape mọi Pod phía sau. Nếu câu hỏi là từng backend có trả metrics đúng không, cần kiểu thu phù hợp ở cấp endpoint hoặc container.

Quyết định theo đơn vị cần đo, không chỉ theo việc địa chỉ có chữ `.svc` hay không.

## 8. Endpoint checks và locality

Với endpoint được Pod backing, cơ chế thông thường dispatch endpoint check tới node Agent cùng node với Pod tương ứng. Điều này hỗ trợ liên kết metadata Pod/container tại nơi thích hợp. Endpoint không được Pod backing hoặc các trường hợp đặc biệt có thể theo cơ chế khác được hướng dẫn. [Endpoint Checks with Autodiscovery](https://docs.datadoghq.com/containers/cluster_agent/endpointschecks/).

Ví dụ Service có ba Pods:

```text
Service URL: một địa chỉ logic để truy cập.
Pod A endpoint: có thể cần quan sát riêng.
Pod B endpoint: có thể cần quan sát riêng.
Pod C endpoint: có thể cần quan sát riêng.
```

Ba endpoint checks không phải bản sao lỗi của một cluster check nếu mục tiêu thật là ba backends. Ngược lại, một cluster check bị lặp trên mọi node là vấn đề khác.

Không tự chuyển mọi endpoint check sang runner chỉ vì đã bật runners. Hiểu loại check, Pod association và khả năng được runtime/version hỗ trợ.

## 9. Cluster Check Runner bổ sung gì?

Nếu node Agents vừa thu dữ liệu cục bộ vừa chạy nhiều cluster checks, tải integration có thể cạnh tranh với nhiệm vụ node. Một nhóm Cluster Check Runners giúp tách phần thực thi cluster checks sang pool chuyên biệt.

Runners là tùy chọn. Chúng hữu ích khi cần quản lý năng lực và phạm vi cluster checks rõ hơn; endpoint checks thông thường vẫn gắn với node Agents theo cơ chế tương ứng. [Cluster Check Runners](https://docs.datadoghq.com/containers/guide/clustercheckrunners/).

Điều được tách là nơi chạy check, không phải tự di chuyển mục tiêu hay database. Runner cần tự truy cập được target và có code integration, cấu hình, certificates cùng credentials cần thiết.

Tăng số runners không tự sửa một check lỗi SQL, thiếu secret hoặc timeout do network policy. Trước khi scale, xác định bottleneck nằm ở thời gian check, số công việc, tài nguyên runner hay chính endpoint.

## 10. Một ví dụ ba node

Giả sử cluster có:

```text
node-a: checkout Pods
node-b: payment Pods
node-c: consumer Pods

Một managed database bên ngoài.
Một Service metrics chung.
Một nhóm endpoints cần quan sát từng Pod.
```

Thiết kế có thể là:

- Node Agents thu usage/logs theo node và các integrations cục bộ cần dùng.
- Cluster Agent cung cấp metadata, phát hiện và dispatch check configurations.
- Cluster checks cho managed database và Service chung chạy trên node Agent được phân công hoặc runner pool nếu có.
- Endpoint checks cần locality chạy ở node phù hợp với Pods theo cơ chế đã xác nhận.

Không suy “có 3 node” nghĩa phải có 3 Cluster Agents hoặc 3 runner Pods. Số node Agents phụ thuộc phạm vi node; replicas Cluster Agent và runner dựa trên yêu cầu sẵn sàng, khả năng điều phối và khối lượng công việc.

Cũng không coi node chứa runner là host của managed database. Nơi thực thi check và tài nguyên được quan sát là hai thực thể khác nhau.

## 11. Hai đường cần kiểm tra độc lập

### Đường điều phối và metadata

```text
Kubernetes API → Cluster Agent
Cluster Agent ↔ node Agents/runners theo giao thức được hỗ trợ
```

### Đường thực thi và dữ liệu

```text
Executor Agent/runner → target integration
Executor → Datadog theo đường gửi được cấu hình
Node Agent → nguồn cục bộ và Datadog
```

Một runner nhận được cấu hình nhưng không route tới database vẫn không thu được kết quả. Một node gửi metrics được nhưng không giao tiếp với Cluster Agent có thể thiếu metadata hoặc cấu hình cấp cluster liên quan.

Cluster Agent cũng có đường xuất dữ liệu của chức năng đang chạy trên nó. Không thiết kế firewall dựa trên giả định mọi dữ liệu chỉ đi qua một Pod trung tâm nếu kiến trúc thực tế không như vậy.

## 12. RBAC, token và credentials

Ba lớp thường cần phân biệt:

| Lớp | Mục đích |
|---|---|
| Kubernetes ServiceAccount/RBAC | Cho phép đọc hoặc thực hiện các thao tác Kubernetes cần thiết theo tính năng |
| Token giữa Agents và Cluster Agent | Bảo vệ giao tiếp nội bộ thành phần theo cấu hình |
| API key và integration credentials | Gửi dữ liệu tới Datadog hoặc kết nối mục tiêu check |

Cluster Agent setup sử dụng token dùng chung qua Secret để các thành phần liên quan giao tiếp, cùng RBAC thích hợp. [Set Up the Datadog Cluster Agent](https://docs.datadoghq.com/containers/cluster_agent/setup/).

Token nội bộ không thay API key Datadog. API key cũng không thay password database hoặc certificate mà check cần. Nếu check được chuyển sang runner, secret chỉ có trên Cluster Agent chưa chắc tới đúng nơi thực thi.

Không dump toàn bộ cấu hình đã resolve hoặc Secret để điều tra. Chỉ xác nhận nguồn tham chiếu và phần không nhạy cảm cần thiết. Base64 của Secret không phải cơ chế khiến giá trị có thể chia sẻ công khai.

## 13. Network theo từng cạnh

Lập bảng kết nối theo môi trường:

| Bên gọi | Đích cần truy cập | Mục đích |
|---|---|---|
| Cluster Agent | Kubernetes API | Metadata và chức năng cấp cluster |
| Node Agent | Kubelet/runtime hoặc nguồn node | Metrics và dữ liệu cục bộ |
| Node Agent/runner | Cluster Agent Service | Nhận metadata/cấu hình theo vai trò |
| Executor check | Database/HTTP endpoint/thiết bị | Thực thi integration |
| Thành phần gửi dữ liệu | Datadog site/intake hoặc proxy | Export telemetry |

Port, TLS, DNS và NetworkPolicy cần theo version/tính năng thực tế. Không mở mọi cổng giữa mọi Pods chỉ để một check có thể chạy.

Cần phân biệt DNS resolve thành công, TCP connect thành công, TLS/authentication thành công và query/check thành công. Chúng là các mức bằng chứng khác nhau.

Trong managed Kubernetes, control-plane endpoint hoặc dịch vụ ngoài cluster có thể có giới hạn riêng. Check được đặt đúng loại không tự tạo đường mạng hoặc quyền truy cập dữ liệu mục tiêu.

## 14. Ví dụ cấu hình Helm theo vai trò

Fragment sau minh họa bật Cluster Agent, cluster checks và runners trong chart có schema tương ứng:

```yaml
datadog:
  clusterName: lab-cluster
  clusterChecks:
    enabled: true

clusterAgent:
  enabled: true

clusterChecksRunner:
  enabled: true
  replicas: 2
```

Đây chưa phải values hoàn chỉnh. Còn credentials qua Secret, site, tài nguyên, scheduling và các tính năng thu theo yêu cầu. Kiểm tra version chart cùng manifest render trước khi triển khai.

Nếu dùng Operator, sử dụng schema CRD của version Operator; không dán key Helm vào `DatadogAgent` spec rồi mặc định có hiệu lực. Chọn một nguồn quản lý cho cùng bộ Agent resources để tránh hai bản cài cùng thu.

Replicas runners cần có node đủ điều kiện theo scheduling/anti-affinity của bản cài. Giữ các ràng buộc được hướng dẫn; không xóa chúng chỉ để mọi Pod Running mà chưa hiểu identity và phân phối check.

## 15. Cấu hình check cần đi đúng nơi

Một check cấu hình cho Cluster Agent được dispatch khác với một file integration được phát trực tiếp tới mọi node Agent.

Ví dụ nội dung check HTTP lab:

```yaml
cluster_check: true
init_config: {}
instances:
  - name: lab-service-health
    url: http://health-lab.default.svc.cluster.local/health
    timeout: 2
    tags:
      - env:lab
      - service:health-lab
```

Tên DNS là ví dụ cho cluster dùng domain tương ứng và Service lab đã tồn tại. Đây là một check configuration, không phải Kubernetes manifest để apply trực tiếp.

Đặt nội dung theo cơ chế cluster-check config của bản cài, chẳng hạn phần cấu hình Cluster Agent trong chart hoặc nguồn Autodiscovery được hỗ trợ. Không chỉ đặt cùng nội dung ở node Agent config rồi kỳ vọng Cluster Agent tự quản lý ownership.

Nếu custom check cần mã hoặc package riêng, nó phải có trên các executor có thể được giao. File cấu hình không tự mang mọi dependency thực thi tới runner.

## 16. Metadata và tags của check

Một cluster check đo tài nguyên dùng chung thường không gắn metrics với hostname của executor. Việc check chạy ở node-b không có nghĩa database bên ngoài thuộc node-b.

Do đó, đừng mặc định metrics cluster check sẽ thừa kế mọi host tags của nơi chạy. Dùng cluster identity và tags được cấu hình theo cơ chế hỗ trợ; kiểm tra resolved tags trước khi viết query hoặc alert.

Endpoint check có locality và metadata của endpoint theo ngữ nghĩa riêng. Cùng một integration có thể tạo phạm vi tags khác nhau khi chạy như cluster check, endpoint check hoặc local check.

Các giá trị quan trọng gồm:

```text
Cluster name ổn định.
Namespace/workload hoặc target identity phù hợp.
Service/env/version nếu có nghĩa với dữ liệu.
Integration instance name.
```

Không gắn version của runner làm version database chỉ để trường không rỗng. Metadata phải mô tả đúng đối tượng được đo.

## 17. Năng lực thực thi và sizing

Số check không phải thước đo duy nhất. Một check chậm, chờ network hoặc tạo nhiều metric samples có thể nặng hơn nhiều check nhỏ.

Một ước lượng minh họa:

```text
120 check instances
mỗi lần chạy mất trung bình 0,5 giây elapsed
mỗi instance cần chạy khoảng mỗi 15 giây

Tổng thời gian thực thi quy đổi: 120 × 0,5 / 15 = 4 slot tương đương
```

Đây là mô hình tải theo thời gian chiếm chỗ lý tưởng, không phải kết luận cần 4 CPU core. Elapsed time có thể gồm I/O; concurrency, scheduler, burst, serialization và giới hạn thực tế còn ảnh hưởng.

Theo dõi thời gian check, check chạy trễ, errors/timeouts, sample volume và CPU/memory của executor. Tách `check runner` nội bộ của một Agent với số Pod Cluster Check Runner; chúng là hai lớp concurrency khác nhau.

Scale khi có bằng chứng về nhu cầu và phân phối. Tăng replicas không làm một check đơn lẻ tự chia nhỏ nếu integration/cơ chế đó không hỗ trợ.

## 18. Sẵn sàng cao và chuyển giao

Có nhiều lớp sẵn sàng:

- Cluster Agent replicas, Service, leadership cho chức năng cần leader.
- Runner pool và scheduling trên node phù hợp.
- Node Agent coverage.
- Target integration và đường mạng.
- Đường gửi telemetry.

Thêm hai replicas không tự chứng minh HA. Cần resources, readiness, anti-affinity hoặc topology phù hợp, RBAC, token và hành vi chuyển giao được kiểm chứng.

Cơ chế dispatch hướng tới ownership của check thay vì chạy cùng cấu hình trên mọi node. Tuy vậy, không nên coi nó là giao dịch exactly-once của toàn hệ thống trong mọi restart, network partition hoặc thời điểm chuyển giao. Cần đánh giá gap/overlap theo telemetry và loại check.

Khi Cluster Agent gián đoạn, các luồng node-local có thể tiếp tục trong phạm vi không phụ thuộc chức năng đang mất; metadata hoặc check dispatch có thể bị ảnh hưởng khác nhau. Không kết luận mọi metrics đã dừng hoặc mọi thứ hoàn toàn bình thường chỉ từ một thành phần.

## 19. Kiểm chứng ba tầng trạng thái

Có thể bắt đầu bằng các lệnh đọc có placeholder theo namespace/Pod/container thật:

```sh
kubectl -n <NS> get daemonsets,deployments,pods -o wide

kubectl -n <NS> exec <CLUSTER_AGENT_POD> -- agent status

kubectl -n <NS> exec <CLUSTER_AGENT_POD> -- agent configcheck

kubectl -n <NS> exec <CLUSTER_AGENT_POD> -- agent clusterchecks

kubectl -n <NS> exec <EXECUTOR_POD> -c <AGENT_CONTAINER> -- agent status
```

`configcheck` giúp xem cấu hình được nhận; `clusterchecks` giúp xem trạng thái dispatch; status tại executor giúp xem check có chạy và có kết quả không. Cách chẩn đoán được mô tả tại [Troubleshooting Cluster and Endpoint Checks](https://docs.datadoghq.com/containers/troubleshooting/cluster-and-endpoint-checks/).

Đừng chia sẻ nguyên output nếu có cấu hình mục tiêu hoặc credentials nhạy cảm. Ghi instance identity, nguồn config, executor và trạng thái cần thiết.

Sau đó kiểm tra dữ liệu trong Datadog theo time range cùng tags đúng. Running check nhưng query sai scope vẫn có thể trông như mất dữ liệu.

## 20. Tình huống: check đã dispatch nhưng không có metrics

Cluster Agent nhận cấu hình database và giao cho một runner. Pod runner Running, nhưng không có dữ liệu mong muốn.

Kiểm tra có thứ tự:

1. Đúng check instance có trong trạng thái runner không?
2. Integration code/version cần thiết có sẵn không?
3. Runner có secret/certificate và cấu hình resolve đúng không?
4. Runner có DNS/network/TLS tới target không?
5. Check báo lỗi xác thực, timeout hay query permissions không?
6. Metrics/service checks có được tạo và gửi không?
7. Query backend có đúng cluster/target/tags và khoảng thời gian không?

Không scale runners ngay khi nguyên nhân là credential chưa có trên executor. Không sửa node Agent mounts nếu check đang thực thi trên runner và không cần nguồn node đó.

Vẽ đúng cạnh lỗi thường giúp giảm đáng kể các thay đổi không liên quan.

## 21. Tình huống: cùng dịch vụ bị check nhiều lần

Một external database có cấu hình tĩnh được phát cho mọi node Agent, đồng thời còn có cluster-check config ở Cluster Agent. Khi tăng số node, lượng kết nối monitoring tăng bất thường.

Nguyên nhân có thể là ownership không rõ. Mỗi node đang chạy một instance cục bộ, trong khi một instance khác còn được dispatch theo cơ chế cluster check.

Hướng sửa:

- Xác định tất cả nguồn cấu hình cùng mục tiêu.
- Chọn đơn vị đo và nơi sở hữu check.
- Loại cấu hình trùng theo nguồn quản lý, giữ đường hợp lệ.
- Kiểm tra số executor/instances thực tế sau thay đổi.
- Đối chiếu kết nối, metric series và kết quả.

Đừng mặc định mọi metric sẽ tăng đúng bằng số node. Tags, kiểu metric và cách backend tổng hợp có thể làm biểu hiện khác: series trùng, count sai hoặc ghi chồng. Vấn đề cần giải quyết là việc thực thi dư và phạm vi dữ liệu không rõ.

## 22. Bài thực hành và mẫu kiến trúc

Trong cluster lab, dùng một HTTP endpoint giả và workload nhỏ:

1. Xác nhận node Agent coverage cùng dữ liệu node/container.
2. Xác nhận Cluster Agent giao tiếp API và node Agents theo cấu hình.
3. Thêm một cluster check tới endpoint lab, tìm cấu hình, dispatch và executor.
4. Xác nhận dữ liệu đúng target/cluster tags.
5. Nếu cần học runners, bật pool theo cấu hình tương thích và kiểm tra nơi thực thi thực tế.
6. Thử thêm một node hoặc chuyển workload có kế hoạch, quan sát check ownership mà không gây gián đoạn production.
7. Nếu thử restart/failover, ghi khoảng dữ liệu và trạng thái trước/sau, không giả định chuyển giao không có gap.
8. Dọn check và thành phần lab không còn dùng theo nguồn quản lý.

Mẫu ghi nhận:

```text
Cluster và phiên bản Kubernetes:
Agent / Cluster Agent / chart hoặc Operator versions:
Node Agent coverage và nguồn local:
Cluster Agent replicas/Service/leadership:
Runner pool và scheduling:

Mỗi check:
Loại local / cluster / endpoint:
Nguồn config:
Target identity:
Executor hợp lệ:
Code/dependencies/secrets ở đâu:
Đường mạng:
Tags nhận được:

Bằng chứng:
Config discovered/resolved:
Dispatch ownership:
Check execution và errors:
Dữ liệu backend:
Resources và độ trễ check:
Failover/rollout và giới hạn:
```

Mẫu giữ rõ ai điều phối, ai chạy và ai là đối tượng được quan sát.

## 23. Câu hỏi tự kiểm tra

1. Node Agent, Cluster Agent và runner có ba trách nhiệm chính nào?
2. Vì sao Cluster Agent không thay thế node-local usage collection?
3. DaemonSet tồn tại có bảo đảm Agent chạy trên mọi node không?
4. Metadata/state Kubernetes khác usage runtime ở đâu?
5. Khi nào nên dùng cluster check thay cấu hình lặp trên mọi node?
6. Kiểm tra Service URL có tự quan sát từng backend không?
7. Endpoint checks thông thường liên quan locality thế nào?
8. Runner nhận config có đủ để truy cập target không?
9. Token nội bộ, API key Datadog và database password có cùng vai trò không?
10. Vì sao metrics database bên ngoài không nên mang hostname của runner như thể đó là database host?
11. Tăng replicas runners có làm một check đơn lẻ tự chia nhỏ không?
12. Cần ba lớp bằng chứng nào để xác nhận một cluster check hoạt động từ nguồn tới Datadog?

Hãy mô tả kiến trúc bằng ba câu: dữ liệu nào được thu tại node, thông tin nào được điều phối ở cấp cluster và check nào chạy trên executor nào. Khi các ranh giới đó rõ, bạn có thể scale, phân quyền và điều tra Datadog trên Kubernetes mà không nhầm metadata, cấu hình với dữ liệu thực thi.
