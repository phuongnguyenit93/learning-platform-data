# Quyền RBAC, security context và giới hạn tài nguyên Agent

## 1. Mục tiêu học tập

Datadog Agent cần đủ quyền để đọc nguồn dữ liệu được giao và đủ tài nguyên để xử lý workload quan sát. Thiếu quyền có thể làm mất metadata, checks hoặc logs. Thiếu tài nguyên có thể làm check trễ, telemetry bị từ chối hoặc container restart. Nhưng mở rộng mọi quyền và tăng mọi limit không phải một cách chẩn đoán tốt.

Ba lớp cần được tách rõ: quyền gọi Kubernetes API, quyền thực thi/đọc tài nguyên host và ngân sách CPU/memory/storage. Mỗi lớp có cấu hình, bằng chứng lỗi và cách kiểm chứng riêng.

Sau bài này, bạn có thể:

- Đọc RBAC theo principal, resource, verb và scope.
- Phân biệt quyền của node Agent, Cluster Agent và Cluster Check Runner.
- Giải thích security context cấp Pod/container, host access và writable paths.
- Chọn requests/limits dựa trên workload cùng vai trò từng container Agent.
- Nhận ra CPU throttling, OOM, eviction, rate limiting và dữ liệu đến trễ.
- Thay đổi cấu hình có phạm vi rồi kiểm chứng cả dữ liệu cần có lẫn quyền không cần cấp.

Các ví dụ là mô hình lab hoặc fragments để đọc cấu hình. Quyền, paths và sizing phải theo features, Agent/chart/Operator version, OS cùng nền tảng thực tế. Không dùng một manifest rút gọn như bản RBAC hoàn chỉnh cho mọi Datadog deployment.

## 2. Ba lớp độc lập nhưng cùng ảnh hưởng dữ liệu

```mermaid
flowchart LR
    A[Tính năng cần dùng] --> B[Thao tác API cần thiết]
    A --> C[Nguồn host runtime file socket]
    A --> D[Khối lượng dữ liệu xử lý]
    B --> R[RBAC và identity API]
    C --> S[Mount namespace security context và policy]
    D --> L[Requests limits và điều khiển nội bộ]
    R --> V[Kiểm chứng dữ liệu và phạm vi]
    S --> V
    L --> V
```

Ví dụ:

| Lỗi | Lớp cần kiểm tra trước |
|---|---|
| API trả Forbidden khi list Pods | Identity/RBAC của component gọi |
| Permission denied khi mở log file | Mount, UID/GID và filesystem policy |
| Không kết nối được runtime socket | Path, listener, quyền socket và endpoint |
| Check trễ khi CPU bị throttling | Limit, workload và scheduling thực thi |
| Container OOMKilled | Memory usage/limit và lý do kết thúc |
| Dữ liệu bị limiter từ chối | Cơ chế bảo vệ nội bộ cùng đường pipeline |

Không cấp cluster-admin để sửa lỗi đọc file. Không đặt privileged để sửa một token Cluster Agent sai. Không tăng memory chỉ vì network tới intake bị chặn.

## 3. Định nghĩa phạm vi theo component

| Component | Nhu cầu cần đánh giá | Không nên mặc định |
|---|---|---|
| Node Agent | Kubelet/runtime/node data, logs và integrations theo features | Cần mọi quyền API cấp cluster |
| Cluster Agent | Metadata, điều phối và chức năng cấp cluster được bật | Cần mọi quyền host của node Agent |
| Cluster Check Runner | Config nhận được, integration code, network/credentials target | Cần mount toàn host cho check remote |
| Trace/process/system-probe hoặc component phụ | Nguồn và khả năng riêng của chức năng | Dùng chung một security context và resource budget là đủ |

Một Pod Agent có thể chứa nhiều containers với nhiệm vụ khác nhau. Cấu hình đúng container quan trọng hơn việc thấy từ “Agent” trong tên Pod.

Cluster Agent có thể giảm nhu cầu các node Agents trực tiếp tương tác với một số API cấp cluster theo kiến trúc được cấu hình. Điều này không tự loại bỏ mọi yêu cầu truy cập cục bộ của node.

Bắt đầu từ manifest của bản cài được hỗ trợ, ghi các features đang bật rồi review thay đổi. Không cắt quyền theo cảm tính trước khi biết dữ liệu nào sẽ bị ảnh hưởng.

## 4. RBAC gồm identity, rules và bindings

Các thành phần cơ bản:

- ServiceAccount xác định identity của workload khi dùng cơ chế Kubernetes tương ứng.
- Role mô tả quyền trong một namespace.
- ClusterRole mô tả bộ quyền có thể dùng cho resources/phạm vi phù hợp ở cấp cluster hoặc được bind trong namespace.
- RoleBinding/ClusterRoleBinding gắn rules tới subjects theo phạm vi của binding.

RBAC kiểm tra API group, resource/subresource, verb và scope. Quyền có tính cộng dồn; một binding hẹp không tự thu hồi quyền rộng mà principal đã nhận từ binding khác. [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

Vì vậy, review chỉ một Role chưa đủ kết luận ServiceAccount có quyền tối thiểu. Cần xem các bindings áp dụng, kể cả qua groups hoặc nguồn quản lý khác.

Quyền thao tác Kubernetes API cũng không tự cấp quyền đọc file host hoặc kết nối database. Đó là các lớp riêng.

## 5. Chọn verbs theo thao tác thật

Metadata discovery thường liên quan đọc, list hoặc watch các resources được feature sử dụng. Nhưng không nên gọi mọi component quan sát là “chỉ đọc” rồi bỏ qua chức năng cần ghi trạng thái hoặc điều phối.

Ví dụ một chức năng có thể cần quản lý leader-election object hoặc cập nhật status của custom resource theo cơ chế hỗ trợ. Những quyền đó phải gắn với resource/verb cụ thể, không chuyển thành wildcard ghi mọi thứ.

Một hợp đồng RBAC nên có:

```text
Component và ServiceAccount:
Feature:
API group:
Resource/subresource:
Verb:
Namespace hay cluster scope:
Lý do cần:
Bằng chứng chức năng:
```

Tránh cấp `*` hoặc cluster-admin để làm mọi lỗi biến mất. Quyền đọc Secrets cũng cần xem xét riêng vì nội dung nhạy cảm; không coi nó tương đương đọc tên Pod. Tham khảo nguyên tắc giới hạn quyền tại [Kubernetes RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).

## 6. Ví dụ Role metadata trong một namespace

Ví dụ này chỉ minh họa quyền đọc metadata lab, không phải bộ quyền đủ cho Agent:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: metadata-lab-reader
  namespace: lab-observability
rules:
  - apiGroups: [""]
    resources: ["pods", "services"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
```

Role chưa có binding thì chưa cấp quyền cho workload. Subject phải trỏ đúng ServiceAccount cùng namespace của account đó. Namespace chứa Role và namespace chứa ServiceAccount cần được đọc đúng, không suy từ tên giống nhau.

Nếu component cần quan sát resources ở nhiều namespaces hoặc nodes, một Role lab hẹp không đủ. Chọn scope theo feature và kiến trúc, thay vì nhân bản hoặc mở rộng thiếu kế hoạch.

Không thay RBAC do chart/Operator quản lý bằng Role này để thử trên production. Dùng ví dụ để hiểu cách review rules và kiểm tra quyền của bản triển khai thực tế.

## 7. Xác nhận quyền của đúng ServiceAccount

Một lệnh đọc identity của Pod:

```sh
kubectl -n <AGENT_NS> get pod <POD> \
  -o jsonpath='{.spec.serviceAccountName}'
```

Ví dụ phép kiểm tra quyền, dùng account thật thay tên minh họa:

```sh
kubectl auth can-i list pods \
  --all-namespaces \
  --as=system:serviceaccount:observability:dd-cluster-agent-lab
```

Người thực hiện cần quyền impersonation phù hợp cho phép thử `--as`. Nếu chính việc impersonate bị từ chối, kết quả đó không tự chứng minh ServiceAccount mục tiêu thiếu quyền list Pods. Nếu môi trường dùng bindings theo groups, cần kiểm tra identity/groups trong cách thử.

Kiểm tra đúng verb/resource/scope trong lỗi thực tế. Một kết quả yes cho list Pods không chứng minh watch namespaces, đọc kubelet endpoint hay cập nhật status CR cũng được phép.

Đồng thời thử các quyền không cần có trong phạm vi lab để phát hiện cấp quá rộng. Không tạo/sửa/xóa resources chỉ để chứng minh quyền nếu một phép kiểm tra authorization đã trả lời được câu hỏi.

## 8. ServiceAccount token không phải mọi credential

Phân biệt:

| Credential | Dùng cho |
|---|---|
| ServiceAccount token | Authentication tới Kubernetes API theo cấu hình |
| Token Agent ↔ Cluster Agent | Giao tiếp nội bộ thành phần |
| API key Datadog | Gửi telemetry tới tổ chức/site theo đường triển khai |
| Integration password/certificate | Kết nối target như database hoặc HTTPS endpoint |

Tắt tự động mount ServiceAccount token có thể phù hợp với workload không cần API, nhưng không áp dụng mù quáng cho component cần client Kubernetes nếu chưa có cơ chế token thay thế đúng.

Một Secret được tham chiếu để cấp cấu hình cho Pod không có nghĩa ServiceAccount của Pod cần quyền đọc mọi Secret qua API. Xác định cơ chế cấp và component thực sự thực hiện thao tác.

Không dump token, Secret hoặc environment để điều tra một lỗi quyền. Ghi nguồn tham chiếu, thời hạn/rotation khi cần và thông báo lỗi đã xử lý phù hợp.

## 9. Security context ở cấp Pod và container

Security context mô tả điều kiện thực thi như UID/GID, một số nhóm, khả năng tăng quyền, capabilities, seccomp hoặc quyền filesystem theo fields được nền tảng hỗ trợ.

Pod-level và container-level có phạm vi khác. Khi một setting hợp lệ xuất hiện ở cả hai và có quan hệ override, giá trị container áp dụng cho container đó; không phải mọi field đều có ở cả hai cấp. [Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/).

| Field hoặc nhóm | Câu hỏi review |
|---|---|
| `runAsUser`, `runAsGroup` | Process thật chạy với identity nào? |
| `supplementalGroups`, `fsGroup` | Group/volume behavior có đáp ứng nguồn cần đọc không? |
| `runAsNonRoot` | Image và chức năng có thực sự chạy được theo yêu cầu không? |
| `allowPrivilegeEscalation` | Điều kiện tăng quyền có phù hợp tính năng không? |
| `capabilities` | Container nào cần khả năng nào, có lý do rõ không? |
| `readOnlyRootFilesystem` | Những paths nào vẫn cần ghi? |
| `seccompProfile` và policy khác | Các syscalls/thao tác cần dùng có được hỗ trợ không? |

Đừng lấy một security context cho application web thông thường áp nguyên vào mọi container Agent. Component đọc host hoặc dùng kernel feature cần thiết kế tương ứng, không phải mọi container cùng nhận một ngoại lệ rộng.

## 10. Host access là lớp khác RBAC

Node Agent có thể cần hostPath, runtime socket hoặc proc/cgroup view theo feature. Những nguồn đó chịu filesystem permissions, namespaces và chính sách host/runtime.

Các điểm cần phân biệt:

```text
Có mount không?
Source/target có đúng không?
Mount read-only hay read-write?
Process có UID/GID phù hợp không?
Có listener ở socket không?
Có policy nền tảng chặn thao tác không?
```

`fsGroup` không phải công cụ tự sửa mọi quyền hostPath/socket trên mọi runtime. Kiểm tra loại volume và cơ chế thực thi; không giả định thêm một GID sẽ làm mọi file host đọc được.

Read-only runtime socket mount cũng không biến giao thức runtime API thành API chỉ đọc. Bên có quyền kết nối vẫn chịu khả năng API được cho phép theo kiến trúc đó.

Nếu chỉ thiếu một file log, đừng mount cả host root hoặc thêm privileged trước khi xác định nguồn và quyền cần thiết.

## 11. Read-only root filesystem cần writable paths

Agent có runtime state, sockets và một số nhu cầu cấu hình/chẩn đoán. Bật read-only root filesystem mà không cấp đúng paths ghi có thể làm thành phần không khởi động hoặc không tạo được receiver.

Datadog có hướng dẫn ROFS với các vùng như `/etc/datadog-agent`, `/opt/datadog-agent/run`, `/var/run/datadog` cùng paths bổ sung theo nhu cầu. Dùng phương án tương thích thay vì mở ghi toàn host. [Agent with Read-Only Root Filesystem](https://docs.datadoghq.com/containers/guide/readonly-root-filesystem/).

Tránh bind một thư mục cấu hình rỗng che nội dung image. Kiểm tra checks mặc định, files được khởi tạo và state cần giữ.

Nếu dùng memory-backed temporary volume, phần dữ liệu có thể liên quan memory accounting theo nền tảng. Writable storage cũng cần giới hạn và vòng đời; một đường tmp cho phép ghi không có nghĩa được phép tích lũy vô hạn.

## 12. Admission policy, privileged và nền tảng managed

Pod Security Admission hoặc policy khác có thể từ chối manifest trước khi container chạy. Một cấu hình hợp lệ theo API schema vẫn có thể không được nền tảng cho phép.

Điều tra sự từ chối theo field và lý do cụ thể. Không tắt policy trên toàn cluster chỉ để một bản cài Agent được chấp nhận. Chọn cấu hình được hỗ trợ cho distribution và features cần dùng.

Datadog có hướng dẫn theo các Kubernetes distributions, gồm những môi trường managed có yêu cầu hoặc hạn chế riêng. [Kubernetes Distributions](https://docs.datadoghq.com/containers/kubernetes/distributions/).

`privileged: true` không phải cách sửa mọi lỗi thu thập. Nó không tự sửa sai endpoint, API token, package integration hoặc network route. Nếu một feature thật sự cần quyền đặc biệt, ghi component, lý do, phạm vi và bằng chứng thay vì cấp cho toàn Pod hoặc mọi workloads.

Có thể phải chấp nhận coverage khác ở nền tảng hạn chế host access. Ghi giới hạn đó rõ, không giả lập dữ liệu bằng metadata không đúng.

## 13. Requests và limits là hai quyết định

Requests giúp scheduler đánh giá nhu cầu bố trí tài nguyên; container có thể dùng nhiều hơn request khi điều kiện cho phép. Limits đặt giới hạn theo cơ chế tài nguyên/runtime. CPU có thể bị throttling khi bị giới hạn, còn vượt memory limit có thể dẫn tới OOM kill. [Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/).

Vì vậy:

```text
Request không phải trần sử dụng.
Limit không phải lượng đã được sử dụng thật.
Usage thấp hơn request không tự chứng minh request vô ích.
Usage gần limit cần đọc cùng burst và chất lượng dữ liệu.
```

Không có một cặp CPU/memory phù hợp mọi Agent. Workload thay đổi theo số containers, checks, logs, traces, tag contexts và các tính năng đang bật.

CPU limit cần theo khuyến nghị của từng component và chính sách nền tảng. Một trần quá sát mức trung bình có thể làm burst telemetry bị chậm hoặc mất; không dùng nguyên tắc “mọi component cùng một limit nhỏ” để thay việc đo.

## 14. Đặt tài nguyên đúng container

Ví dụ fragment Helm cho core Agent trên một lab, chỉ để minh họa vị trí cấu hình:

```yaml
agents:
  containers:
    agent:
      resources:
        requests:
          cpu: 200m
          memory: 256Mi
        limits:
          cpu: "1"
          memory: 768Mi
```

Các con số không phải sizing khuyến nghị cho production. Cần thử với workload của bạn, schema chart tương thích và baseline có bằng chứng.

Operator có vị trí cấu hình khác theo version, chẳng hạn override của `nodeAgent` và container `agent`. Không dán key Helm vào CRD rồi coi đã được nạp.

Trace Agent, process agent, system-probe hoặc thành phần data plane nếu được triển khai có resource settings riêng. Tăng core Agent memory không tự tăng memory của container đang OOM ở vai trò khác.

Kiểm tra manifest render và Pod spec hiệu lực. LimitRange hoặc cơ chế mutation của nền tảng có thể thêm defaults khác với fragment bạn viết.

## 15. Tính ngân sách ở cấp node và cluster

Giả sử chỉ core Agent có request 200m CPU và 256Mi memory trên 80 node đủ điều kiện:

```text
CPU requests: 80 × 0,2 = 16 core
Memory requests: 80 × 256Mi = 20Gi
```

Đây là tổng requests của phần được giả định, không phải CPU/RAM đang dùng thật và chưa gồm containers khác, Cluster Agent, runners, init/Pod overhead hoặc cơ chế Pod-level resources nếu có.

Một node nhỏ có thể chịu tỷ lệ overhead khác node lớn. Nếu fleet có nhiều loại node, cần policy hoặc cấu hình theo nhóm được hệ thống triển khai hỗ trợ.

Requests quá lớn có thể làm Agent Pending trên node cần quan sát. Requests quá thấp có thể làm việc bố trí và cạnh tranh tài nguyên không phản ánh nhu cầu thực. Cả hai đều cần dữ liệu cùng mục tiêu coverage.

Không chỉ tối ưu tổng cluster rồi bỏ qua node bị thiếu Agent. Quan sát node-local cần đúng phạm vi node đủ điều kiện, kể cả khi workload quan trọng chuyển tới đó.

## 16. CPU throttling và độ trễ telemetry

Agent có thể tiếp tục Running khi bị CPU throttling, nhưng xử lý chậm hơn. Các dấu hiệu cần đối chiếu:

- CPU usage cùng quota/limit và throttling theo metric phù hợp.
- Check duration, check chạy trễ hoặc lỗi timeout.
- Queue/backlog, độ trễ logs/traces và export errors.
- Tốc độ dữ liệu vào cùng số tag contexts.
- Node có contention với workload khác không.

Không đổi throttled time trực tiếp thành phần trăm request người dùng bị ảnh hưởng. Nó là số đo ở phạm vi CPU/cgroup, cần đọc đơn vị và dạng dữ liệu.

Nếu tăng CPU limit có tác động tốt, vẫn cần xác nhận không chỉ vì traffic giảm hoặc check bị loại. Đánh giá throughput telemetry, độ đầy đủ dữ liệu và tài nguyên node.

Có thể giảm công việc dư bằng sửa nguồn thu trùng, interval không cần thiết hoặc dimensions quá rộng. Giảm dữ liệu phải đi cùng việc nêu khả năng quan sát bị thay đổi, không chỉ làm biểu đồ CPU thấp hơn.

## 17. Memory, OOM và eviction

OOMKilled, eviction và lỗi nội bộ do thiếu bộ nhớ không phải cùng một sự kiện. Cần xem lý do termination, node pressure và metric phạm vi container/process.

Một container restart làm memory giảm không chứng minh đã hết vấn đề. Dữ liệu có thể thiếu trong khoảng restart và một số counters reset.

Khi memory tăng, hỏi:

```text
Traffic/log volume hoặc cardinality có tăng không?
Queue đang giữ dữ liệu do backend/network chậm không?
Có checks/contexts tăng theo rollout hoặc endpoints không?
Component nào thực sự dùng memory?
Usage/working set/RSS/heap có cùng định nghĩa không?
Có version hoặc feature mới không?
```

Không mặc định mọi tăng memory là leak. Buffer và contexts có vòng đời, runtime cũng có thể giữ vùng nhớ. Nhưng xu hướng không ổn định dưới cùng workload cần được điều tra, không chỉ nâng limit mãi.

CPU/memory còn cần headroom cho burst và startup. Đọc peak cùng thời gian, tránh sizing chỉ theo average trong một khoảng vắng tải.

## 18. Giới hạn Kubernetes và limiter nội bộ

Agent có thể có cơ chế bảo vệ hoặc rate limiting ở component, ngoài cgroup limits của Kubernetes. Traces hoặc dữ liệu có thể bị từ chối trước khi container chạm limit, tùy cấu hình.

Datadog có hướng dẫn riêng cho giới hạn tài nguyên của Trace Agent và hành vi nhận payload. Cần biết cơ chế nào đang có hiệu lực thay vì chỉ tăng Kubernetes limit. [Agent Rate Limits](https://docs.datadoghq.com/tracing/troubleshooting/agent_rate_limits/).

Không vô hiệu hóa limiter nội bộ hàng loạt chỉ vì có một ví dụ cho phép orchestrator quản lý giới hạn. Chọn theo kiến trúc, component/version và cách xử lý khi tải vượt năng lực.

Nếu bật Agent Data Plane hoặc chuyển một chức năng sang component riêng, CPU/memory có thể chuyển nơi sử dụng. Sizing core Agent cũ không tự đại diện tổng mới. [Agent Data Plane](https://docs.datadoghq.com/agent/configuration/agent-data-plane/).

Đọc chất lượng dữ liệu: container chưa OOM không có nghĩa không drop; payload được chấp nhận cũng chưa bảo đảm toàn bộ đã tới nơi truy vấn.

## 19. Coverage và sức khỏe bộ thu

Theo dõi Agent như một workload cần vận hành:

| Góc nhìn | Bằng chứng cần có |
|---|---|
| Coverage | Các node/workloads dự kiến có bộ thu đúng vai trò |
| Kubernetes lifecycle | Ready, restarts, Pending, termination và scheduling events |
| Component health | API connectivity, checks, receiver và exporter |
| Resource | CPU, memory, ephemeral storage nếu liên quan, limits và pressure |
| Data freshness | Khoảng trễ và tín hiệu missing ở backend |
| Data completeness | Samples/requests/logs biết trước có được nhận theo phạm vi không |

Agent bị sự cố gửi có thể không tự báo đầy đủ tình trạng qua chính đường bị hỏng. Kết hợp dữ liệu Kubernetes và kiểm tra no-data/freshness từ phía nhận.

Không xem missing data như zero theo mặc định. Một node mất metrics khác node có usage bằng zero. Pod Agent biến mất do rollout cũng cần phân biệt với coverage gap ngoài dự kiến.

## 20. Quy trình thay đổi có phạm vi

Một thay đổi quyền hoặc resources nên có một câu hỏi rõ:

1. Ghi component, error hoặc dấu hiệu tài nguyên cụ thể.
2. Đối chiếu feature/version và nguồn quản lý chart/Operator.
3. Xem manifest render cùng sự khác biệt dự kiến.
4. Kiểm tra trên lab hoặc nhóm phù hợp theo quy trình vận hành.
5. Xác nhận chức năng cần có hoạt động và quyền không cần chưa được mở.
6. Theo dõi dữ liệu, tài nguyên và lifecycle qua cửa sổ đại diện.
7. Mở rộng theo bằng chứng hoặc quay lại nếu không đạt.

Đừng thay RBAC, UID, mounts, image và limits cùng lúc rồi chỉ ghi “Agent đã chạy”. Cách đó khó xác định điều gì thật sự sửa vấn đề và phần quyền nào còn dư.

Một lần nâng chart/Agent có thể thay component mặc định, permissions hoặc resources. Review bản render mới, không chỉ diff vài values do bạn trực tiếp viết.

## 21. Các tình huống chẩn đoán

| Hiện tượng | Lớp cần kiểm tra |
|---|---|
| Forbidden khi đọc resource | ServiceAccount thực tế, verb/resource/subresource và binding |
| Unauthorized hoặc token lỗi | Authentication, token source/rotation và endpoint |
| Permission denied ở log/socket | Mount, UID/GID, thư mục cha, policy host/runtime |
| Pod bị admission từ chối | Pod security policy/field và điều kiện nền tảng |
| Agent Pending | Requests, capacity, selectors, taints/tolerations và policy |
| Một container OOM, containers khác khỏe | Resources cùng workload của đúng container |
| CPU không cao nhưng telemetry bị drop | Limiter nội bộ, network/export hoặc backlog |
| Metadata thiếu nhưng usage có | API/Cluster Agent path có thể khác nguồn usage |
| Không OOM nhưng dữ liệu trễ | CPU throttling, check load, queues và xuất dữ liệu |
| Sau hardening thiếu vài checks | Writable paths, capability/volume requirements và config bị che |
| Nâng resources không cải thiện | Bottleneck có thể là target, credentials hoặc đường mạng |
| Quyền đã thu hẹp nhưng vẫn quá rộng | Các bindings khác còn cộng dồn quyền |

Một lỗi thuộc lớp này không tự cho phép sửa lớp khác bằng quyền lớn hơn. Chọn bằng chứng phân biệt trước khi thay đổi.

## 22. Bài thực hành và mẫu ghi nhận

Dùng cluster lab, dữ liệu giả và bản cài Agent đã có nguồn quản lý rõ:

1. Ghi node Agent, Cluster Agent, runner/component phụ cùng ServiceAccounts.
2. Chọn một feature nhỏ và liệt kê API/host access nó cần theo bản cài.
3. Dùng phép kiểm tra authorization đọc để xác nhận quyền cụ thể; không thực hiện thao tác phá hủy để thử quyền.
4. Xác nhận mounts/security context hiệu lực cùng nguồn dữ liệu.
5. Ghi requests/limits của từng container, so với usage và data freshness dưới tải nhỏ.
6. Nếu điều chỉnh một setting lab, giữ các điều kiện khác rõ ràng và đánh giá kết quả.
7. Kiểm tra cả case cần hoạt động và quyền không cần cấp.
8. Ghi giới hạn phép thử, hoàn nguyên phần lab không còn dùng theo quy trình quản lý.

Không cần cố gây OOM, cạn node hoặc bật privileged để bài học có ý nghĩa. Mục tiêu là hiểu bằng chứng và phạm vi cấu hình.

Mẫu ghi nhận:

```text
Cluster/distribution và versions:
Feature và tiêu chí dữ liệu:
Component/container:
ServiceAccount:
Nguồn chart/Operator/config:

RBAC:
API group/resource/subresource/verb/scope:
Binding sources:
Phép can-i và identity thử:
Quyền không cần cấp đã kiểm tra:

Runtime access:
Pod/container security context:
UID/GID/groups:
Mount/namespace/capability cần:
Writable paths và policy nền tảng:

Resources:
Requests/limits từng container:
Workload và burst đại diện:
CPU/throttling/memory/restarts:
Queues/drops/freshness:
Ngân sách node/cluster:

Kết quả:
Thay đổi và bằng chứng:
Coverage sau rollout:
Đánh đổi/giới hạn:
Cách quay lại và người sở hữu:
```

## 23. Câu hỏi tự kiểm tra

1. RBAC khác filesystem/socket permissions ở đâu?
2. Role hẹp có tự thu hồi quyền từ một ClusterRoleBinding rộng không?
3. Vì sao cần biết ServiceAccount thực tế thay vì chỉ nhìn tên Deployment Agent?
4. Lệnh `can-i --as` bị từ chối impersonation có chứng minh account mục tiêu thiếu quyền không?
5. API key Datadog, ServiceAccount token và token Cluster Agent có cùng vai trò không?
6. Vì sao không thể áp một security context application thông thường cho mọi container Agent?
7. `readOnlyRootFilesystem` cần phối hợp writable paths như thế nào?
8. CPU/memory request có phải trần sử dụng không?
9. Tăng core Agent memory có tự sửa OOM của Trace Agent container không?
10. Vì sao container không OOM chưa chứng minh telemetry không bị drop?
11. Nếu CPU giảm sau rollout nhưng logs bị lọc bớt, có thể kết luận Agent đã hiệu quả hơn không?
12. Những bằng chứng nào giúp xác nhận thay đổi vừa đủ quyền, đủ tài nguyên và vẫn đủ dữ liệu?

Hãy gắn từng quyền với thao tác, từng security setting với nguồn cần truy cập và từng resource budget với workload đo được. Khi ba lớp được kiểm chứng riêng rồi nối lại, Datadog Agent có thể quan sát Kubernetes ổn định mà cấu hình vẫn có phạm vi rõ và dễ điều tra.
