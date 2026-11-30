# Thu thập kubelet metrics, trạng thái workload và events

Một pod đang chạy chưa chắc sẵn sàng phục vụ, một Deployment thiếu replica chưa chắc do CPU cao và một Kubernetes event không phải lịch sử đầy đủ của ứng dụng. Để điều tra Kubernetes bằng Datadog, cần ghép dữ liệu tài nguyên, trạng thái mong muốn/thực tế và các diễn biến của cluster trong cùng phạm vi thời gian.

Bài này hướng dẫn hiểu ba đường thu đó, bật các khả năng liên quan trên một triển khai Datadog đã có, xác minh dữ liệu và thực hành với một workload thử. Ta dùng thay đổi readiness có kiểm soát để thấy vì sao container có thể tiếp tục chạy và có metrics trong khi workload không còn đủ replica sẵn sàng.

## 1. Ba nguồn dữ liệu trả lời ba câu hỏi

| Nguồn | Câu hỏi chính | Ví dụ bằng chứng |
| --- | --- | --- |
| Kubelet/runtime metrics | Container/node đang dùng tài nguyên ra sao? | CPU, memory, filesystem hoặc network theo khả năng nguồn |
| Workload state metrics | Kubernetes mong muốn gì và đang có trạng thái gì? | Desired/ready/available replicas, pod/container conditions |
| Kubernetes events | Thành phần Kubernetes đã báo diễn biến gì? | Scheduling, image pull, probe failure, volume attach/mount |

Một mô hình phổ biến:

```mermaid
flowchart LR
    K[Kubelet trên từng node] --> N[Node Agent]
    A[Kubernetes API: object state] --> S[Kubernetes State Metrics Core]
    A --> E[Event collector]
    S --> C[Cluster Agent hoặc vị trí check được cấu hình]
    E --> C
    N --> D[Datadog]
    C --> D
```

Sơ đồ là mô hình để phân biệt trách nhiệm. Vị trí chạy từng check có thể được điều chỉnh theo phiên bản và kiến trúc triển khai; phải xác nhận trên cấu hình thực tế.

Nếu chỉ có CPU/memory, bạn có thể bỏ sót workload Pending vì không có node để chạy. Nếu chỉ có state, bạn có thể biết thiếu replica nhưng không biết resource pressure trước đó. Nếu chỉ có events, bạn có thể bỏ sót một lỗi không tạo event hoặc đã qua thời gian lưu của nguồn.

## 2. Kubelet metrics không phải toàn bộ trạng thái cluster

Kubelet quản lý pods trên một node và cung cấp các nguồn metrics liên quan. Agent cần tiếp cận đúng kubelet với quyền và cấu hình phù hợp distribution.

Trong Datadog, integration kubelet cung cấp các metric như `kubernetes.cpu.usage.total` theo nanocore và `kubernetes.memory.working_set` theo byte. Tên, đơn vị và availability phải được đọc theo phiên bản. [Tài liệu Datadog Kubelet integration](https://docs.datadoghq.com/integrations/kubelet/).

Các điểm cần tách:

| Khái niệm | Ý nghĩa |
| --- | --- |
| Host CPU | Tài nguyên của máy, gồm nhiều workload và tác vụ hệ thống |
| Container CPU | Tài nguyên của container theo metric được chọn |
| CPU request | Khai báo tài nguyên phục vụ scheduling/semantics Kubernetes |
| CPU limit | Giới hạn cấu hình, không phải mức sử dụng hiện tại |
| Pod readiness | Điều kiện sẵn sàng, không suy ra trực tiếp từ CPU |

Kubernetes có nhiều kubelet metrics endpoints với lifecycle khác nhau. Không mặc định metric tồn tại ở mọi Kubernetes version hoặc scrape mọi endpoint bằng một check generic bổ sung mà chưa biết Agent đã thu gì. [Tài liệu metrics của Kubernetes system components](https://kubernetes.io/docs/concepts/cluster-administration/system-metrics/).

Việc một endpoint trả HTTP thành công cũng chưa chứng minh toàn bộ loại metrics bạn cần có trong response. Xác minh check, tên series và tags thật trước khi viết dashboard phụ thuộc chúng.

## 3. Workload state là dữ liệu của Kubernetes objects

Desired replicas mô tả ý định; ready/available replicas mô tả trạng thái được Kubernetes báo. Đây là lớp khác với đo resource usage của một container đang chạy.

Kubernetes State Metrics Core của Datadog cung cấp các metric về trạng thái và không yêu cầu triển khai riêng legacy kube-state-metrics chỉ để dùng check này. Nó cũng không tự thu Kubernetes events. [Tài liệu Kubernetes State Metrics Core](https://docs.datadoghq.com/integrations/kubernetes_state_core/).

Ví dụ metric cần đối chiếu trong catalog của môi trường:

```text
kubernetes_state.deployment.replicas_desired
kubernetes_state.deployment.replicas_ready
kubernetes_state.deployment.replicas_available
kubernetes_state.container.ready
kubernetes_state.container.restarts
```

Không cộng các metric trên với nhau. Một replica vừa ready vừa available không phải hai replica. Restart metric cũng cần đọc theo identity/container lifecycle, không cộng snapshot qua thời gian rồi gọi là số lần restart mới.

Khi theo dõi một Deployment, giữ dimensions tương ứng cluster, namespace và deployment. State cấp workload không tự có host tag vì nó không thuộc riêng một node. Lọc mọi state metric bằng hostname có thể làm dữ liệu hợp lệ biến mất khỏi query.

Một số phiên bản hỗ trợ phân phối phần thu pod state về node/kubelet để mở rộng quy mô. Điều đó không đổi yêu cầu phải hiểu metric nào đại diện cho object/population nào và tránh thu trùng các aggregate cấp cluster.

## 4. Kubernetes events là dữ liệu bổ sung cho điều tra

Một event thường có object liên quan, reason, message, loại, thời gian và thông tin lặp lại tùy API/schema. Nó hữu ích để nối một trạng thái với hành động hoặc lỗi Kubernetes đã ghi nhận.

Ví dụ các hướng điều tra:

| Diễn biến | Câu hỏi tiếp theo |
| --- | --- |
| FailedScheduling | Tài nguyên, node selectors, taints hay constraints nào không thỏa? |
| FailedMount | Volume/config/credential nào không được mount? |
| BackOff | Container đang retry vì startup/crash/image hay điều kiện nào? |
| Unhealthy | Probe nào thất bại và vì sao? |
| NodeNotReady | Node condition và đường quản lý node thay đổi thế nào? |

Tên reason chỉ là đầu mối, không thay nội dung object/message và thời điểm. Kubernetes mô tả events có thời gian giữ giới hạn, tính chất best effort và không bảo đảm reason luôn có trigger/timing bất biến. [Tham chiếu Kubernetes Event](https://kubernetes.io/docs/reference/kubernetes-api/core/event-v1/).

Không có event không chứng minh không có lỗi. Cũng không dùng tổng số hàng event làm số lần restart chính xác: một diễn biến lặp lại có thể được gộp, cập nhật count/series hoặc được Datadog xử lý theo chế độ collection.

Events không phải application logs, audit logs của mọi API call hoặc trace request. Chọn đúng nguồn nếu câu hỏi cần một trong các loại dữ liệu đó.

## 5. Chuẩn bị phạm vi và xác định nguồn quản lý

Bài thực hành giả định đã có Datadog Agent và Cluster Agent trên cluster lab. Không cài thêm bộ thứ hai chỉ để bật một tính năng chưa có.

Kiểm tra:

```bash
kubectl config current-context
kubectl get nodes
kubectl -n datadog get daemonset,deployment,pod -o wide
helm list -A
```

Ghi rõ:

```text
Cluster/context và Datadog organization/site
Namespace chạy Datadog
Operator/DatadogAgent hay Helm release đang quản lý
Agent và Cluster Agent versions
Tập node cần theo dõi
Namespace/workload lab
Thời gian/timezone của bài thử
```

Nếu dùng Operator, thay cấu hình nguồn trong `DatadogAgent`. Nếu dùng Helm, sửa values của đúng release. Đừng vá DaemonSet do controller tạo rồi bỏ quên nguồn khai báo; thay đổi có thể bị reconcile hoặc upgrade ghi đè.

Pod Datadog Running chỉ là điều kiện đầu. Tiếp tục kiểm tra kubelet check, state check và event collection như ba phần riêng. Bạn có thể thu được một phần trong khi hai phần khác đang thiếu quyền hoặc bị tắt.

## 6. Bật state metrics và event collection bằng Operator

Trong `DatadogAgent` đang được nhóm quản lý, giữ nguyên credentials, cluster name, site và các cấu hình hiện hữu. Bổ sung/đối chiếu đoạn features sau:

```yaml
spec:
  features:
    kubeStateMetricsCore:
      enabled: true
    eventCollection:
      collectKubernetesEvents: true
```

Đây là fragment để merge vào resource, không phải manifest đầy đủ để ghi đè một triển khai khác. Các feature và schema cần tương ứng Operator/CRD version đang cài.

Áp dụng file nguồn sau khi đã hợp nhất cấu hình:

```bash
kubectl apply --dry-run=server -f datadog-agent.yaml
kubectl apply -f datadog-agent.yaml
```

Đọc `DatadogAgent` status và workloads sau reconcile. Event collection có thể đã bật theo defaults; việc khai báo rõ giúp mô tả ý định nhưng không thay kiểm tra runtime.

Datadog hướng dẫn dùng Cluster Agent cho Kubernetes events, cùng field Operator và các giá trị Helm tương ứng. [Tài liệu Kubernetes configuration về event collection](https://docs.datadoghq.com/containers/kubernetes/configuration/#enable-kubernetes-event-collection).

Không bật logs chỉ để có Kubernetes events. Hai đường collection này có cấu hình và phạm vi khác nhau.

## 7. Bật state metrics và event collection bằng Helm

Trong values của đúng release, đối chiếu phần sau:

```yaml
datadog:
  kubeStateMetricsCore:
    enabled: true
  collectEvents: true

clusterAgent:
  enabled: true
  rbac:
    create: true
```

Giữ các overrides khác của triển khai và pin chart version đã chọn. Nếu RBAC do một hệ thống khác quản lý, bảo đảm quyền tương đương qua quy trình đó thay vì tạo role/binding cạnh tranh.

Sau khi hợp nhất values, dùng lệnh upgrade theo release/namespace/version của môi trường. Ví dụ hình thức:

```bash
helm upgrade <RELEASE_NAME> datadog/datadog \
  --namespace datadog \
  --version <CHART_VERSION> \
  -f datadog-values.yaml
```

Thay placeholders trước khi chạy. Không dùng một file chỉ có fragment trên để vô tình làm rơi những cấu hình cần thiết của release hiện hữu.

Khi chuyển từ legacy state collection, kiểm tra xem có custom `kubernetes_state` check hoặc deployment kube-state-metrics còn được dùng bởi công cụ khác không. Không xóa một thành phần dùng chung chỉ vì đường Datadog mới không cần nó; cũng không bật cả hai đường thu giống nhau rồi cộng kết quả.

Các options và defaults thay theo chart version. Đọc `helm show values` của version đã pin và kiểm tra rendered/live configuration trước khi kết luận một toggle có hiệu lực.

## 8. Kubelet cần reachability, authentication và authorization

Node Agent cần kết nối được nguồn kubelet của node tương ứng, với certificate/trust và credential được triển khai hỗ trợ. API server reachable không có nghĩa kubelet cũng reachable.

| Lớp | Dấu hiệu | Hướng xác minh |
| --- | --- | --- |
| Địa chỉ/route | Timeout, unreachable | Node address được chọn, network policy/firewall |
| TLS | Certificate/trust/name mismatch | Endpoint, CA và cấu hình theo distribution |
| Authentication | 401 hoặc thông báo token/credential | Token/mount/cấu hình xác thực |
| Authorization | 403 hoặc Forbidden | ServiceAccount, quyền với resource/subresource cần dùng |
| Endpoint/schema | Thiếu nhóm metric hoặc parse issue | Kubernetes/Agent version và mode thu |

Chỉ dùng quyền kubelet/API cần cho tính năng theo cấu hình hỗ trợ. Đừng mở anonymous access hoặc cổng read-only không xác thực như cách mặc định để sửa một lỗi quyền.

Nếu TLS verification không khớp trong một môi trường đặc thù, xử lý theo hướng dẫn distribution và trust model của tổ chức. Không sao chép một tùy chọn tắt verify từ ví dụ cluster khác mà chưa hiểu nguyên nhân.

Để xác minh, chọn Node Agent pod trên node có workload lab và chạy status:

```bash
kubectl -n datadog exec <NODE_AGENT_POD> -c agent -- agent status
```

Tìm kubelet check và lỗi liên quan, không chỉ phần heartbeat Agent. Nếu cần diagnostics sâu hơn, dùng lệnh mà Agent version hỗ trợ và loại token/secret khỏi output chia sẻ.

## 9. State check và event collector có thể hỏng độc lập

Kiểm tra Cluster Agent:

```bash
kubectl -n datadog exec <CLUSTER_AGENT_POD> -- datadog-cluster-agent status
kubectl -n datadog logs <CLUSTER_AGENT_POD> --tail=100
```

Nếu pod có nhiều container, chọn container đúng. Đọc check `kubernetes_state_core` ở vị trí được cấu hình và trạng thái event collection/leader election nếu có.

Event collection cần quyền đọc/watch events và cơ chế điều phối phù hợp để các replica không cùng thu lặp ngoài ý định. Cluster Agent có các options riêng cho event collection cùng leader election. [Tài liệu Cluster Agent Commands and Options](https://docs.datadoghq.com/containers/cluster_agent/commands/).

Một lỗi cần tách rõ:

```text
Có deployment replica metrics nhưng events không tới
→ kiểm tra event collection/filter/leader/RBAC riêng

Có events nhưng CPU của một node thiếu
→ kiểm tra Node Agent/kubelet/coverage của node đó

Có CPU nhưng desired/ready replicas thiếu
→ kiểm tra state collection/API scope/tags/query
```

Đừng chỉ restart toàn bộ Agents khi một đường thu thiếu. Xác định component chịu trách nhiệm và bằng chứng từ đường đó trước.

## 10. Chọn identity và dimensions trước khi viết query

Ba nguồn chỉ ghép được khi nhận diện đúng cluster, namespace, workload, pod/container và thời gian.

| Dimension | Vai trò |
| --- | --- |
| Cluster | Tránh trộn workload cùng tên ở các cluster |
| Namespace | Tránh trộn tên pod/deployment giữa môi trường |
| Workload owner | Nhìn Deployment/StatefulSet/Job bền hơn một pod ngắn hạn |
| Pod name/UID | Đối chiếu một instance và vòng đời cụ thể |
| Container name/ID | Tách application container, sidecar và init container |
| Node/host | Nối tài nguyên node với pod nằm trên node tại thời điểm đó |

Pod được tạo lại hoặc reschedule có thể đổi identity/node. Đừng dùng node hiện tại để giải thích mọi metric lịch sử của workload.

Các tags không có mặt trên mọi metric. Query theo `pod_name` chỉ dùng được khi source và cardinality đang giữ dimension đó. Nếu không có tag, kiểm tra policy trước khi thay đổi mức cardinality toàn cluster; không coi một query trống là toàn bộ collection đã hỏng.

Với state cấp Deployment, ưu tiên group theo cluster/namespace/deployment. Với kubelet container usage, cần biết đang xem mỗi container, tổng pod hay một nhóm khác. Không cộng cả series pod-level và container-level nếu chúng cùng bao phủ một lượng tài nguyên.

## 11. Đọc đơn vị và phép tổng hợp cho đúng

Một phép đổi đơn vị minh họa:

```text
250.000.000 nanocore
= 0,25 core
= 250 millicore
```

Nếu một request CPU là 500m, nó tương đương 0,5 core. So sánh phải đưa hai đại lượng về cùng unit và cùng scope. Không chia nanocore thẳng cho core rồi gọi kết quả là utilization.

Tên có hậu tố `total` không đủ chứng minh metric backend là cumulative counter. Đọc metric type/metadata trước khi thêm rate/derivative. Với một metric đã biểu diễn mức sử dụng CPU theo thời gian, lấy rate lần nữa tạo một đại lượng khác câu hỏi ban đầu.

Memory cũng cần phân biệt working set, usage, RSS và limit. Working set là số đo/ước lượng theo nguồn, không phải bằng chứng chính xác rằng mọi byte đó không bao giờ reclaim được hoặc một giá trị đơn lẻ đủ dự đoán OOM. [Tài liệu Kubernetes resource metrics pipeline](https://kubernetes.io/docs/tasks/debug/debug-cluster/resource-metrics-pipeline/).

Một workload ít CPU vẫn có thể không Ready vì probe/config/dependency. Một pod dùng memory chưa chạm limit cũng chưa chứng minh không có node-level memory pressure. Xác định câu hỏi trước khi chọn tử/mẫu và aggregation.

## 12. Lab: workload có readiness điều khiển được

Dùng namespace lab riêng, không chứa dữ liệu thật. Tạo manifest `telemetry-demo.yaml` sau, điều chỉnh image theo registry/version được môi trường cho phép:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: observability-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: telemetry-demo
  namespace: observability-lab
  labels:
    app: telemetry-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: telemetry-demo
  template:
    metadata:
      labels:
        app: telemetry-demo
    spec:
      containers:
        - name: demo
          image: busybox:1.36
          command:
            - sh
            - -c
            - touch /tmp/ready; sleep 3600
          readinessProbe:
            exec:
              command:
                - test
                - -f
                - /tmp/ready
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 25m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 32Mi
```

Đây là workload giả có thời gian chạy hữu hạn, không phải application server hay cấu hình production. Hai replica tạo một trạng thái dễ kiểm tra; file `/tmp/ready` cho phép đổi kết quả readiness mà không chủ động kết thúc process.

Áp vào đúng context lab:

```bash
kubectl apply --dry-run=server -f telemetry-demo.yaml
kubectl apply -f telemetry-demo.yaml
kubectl -n observability-lab rollout status deployment/telemetry-demo
kubectl -n observability-lab get deployment,pods -o wide
```

Nếu admission policy hoặc image pull làm pod không chạy, xử lý điều kiện lab trước. Đó là một failure mode khác, chưa phải bài thử readiness dự định.

## 13. Ghi baseline của ba nguồn

Ở Kubernetes, ghi:

```bash
kubectl -n observability-lab get deployment telemetry-demo
kubectl -n observability-lab get pods -l app=telemetry-demo -o wide
kubectl -n observability-lab get events --sort-by=.metadata.creationTimestamp
```

Ghi pod name/UID, node và thời gian. Trong Datadog, tìm dữ liệu mới của namespace/workload đó. Cho phép các chu kỳ thu/gửi cần thiết và kiểm tra timestamps.

Ví dụ query state, khi tags tương ứng có trong dữ liệu:

```text
max:kubernetes_state.deployment.replicas_desired{kube_namespace:observability-lab,kube_deployment:telemetry-demo} by {kube_cluster_name,kube_namespace,kube_deployment}

max:kubernetes_state.deployment.replicas_available{kube_namespace:observability-lab,kube_deployment:telemetry-demo} by {kube_cluster_name,kube_namespace,kube_deployment}
```

Dùng cluster tag thật để tránh trộn lab cùng tên. Hai query phải có cùng dimensions khi bạn so sánh desired và available. Chọn aggregation phù hợp một gauge theo workload; không dùng phép max để che một lỗi có nhiều collectors phát trùng mà chưa xử lý.

Ví dụ quan sát memory theo pod, nếu source giữ `pod_name`:

```text
sum:kubernetes.memory.working_set{kube_namespace:observability-lab} by {pod_name}
```

Kiểm tra series đang chọn có đúng container/population cần cộng. Lab ít hoạt động có thể có CPU rất thấp; mục tiêu baseline là chứng minh có dữ liệu mới và identity đúng, không ép biểu đồ đạt một mức tải cố định.

Trong Event Explorer của Datadog, chọn nguồn/facets Kubernetes thực tế và thu hẹp cluster, namespace, pod cùng thời gian. Đừng chỉ tìm chuỗi tên deployment trên toàn tổ chức rồi ghép một event của cluster khác vào bài thử. [Tài liệu Datadog Event Management](https://docs.datadoghq.com/events/).

## 14. Làm một pod không Ready mà không chủ động crash

Chọn đúng một pod của `telemetry-demo` và thay placeholder trước khi chạy:

```bash
kubectl -n observability-lab exec <DEMO_POD> -c demo -- rm /tmp/ready
```

Lệnh chỉ xóa file marker thử trong container đã chọn. Sau số lần probe thất bại theo policy, kiểm tra:

```bash
kubectl -n observability-lab get pods -l app=telemetry-demo
kubectl -n observability-lab describe pod <DEMO_POD>
kubectl -n observability-lab get deployment telemetry-demo
kubectl -n observability-lab get events --sort-by=.metadata.creationTimestamp
```

Điều cần chứng minh:

| Lớp | Kỳ vọng về ý nghĩa |
| --- | --- |
| Process/container | Process vẫn có thể tiếp tục chạy |
| Pod phase | Có thể vẫn là Running |
| Readiness | Pod/container bị chuyển sang không Ready |
| Deployment | Desired còn 2, ready/available bị ảnh hưởng theo thời gian/policy |
| Kubelet metrics | Vẫn có thể tiếp tục thu tài nguyên của container đang chạy |
| Events | Có thể có probe failure/Unhealthy liên quan nếu Kubernetes ghi nhận và collector chọn thu |

Readiness failure không tự có cùng hành vi với liveness failure: nó ảnh hưởng khả năng sẵn sàng phục vụ, không tự yêu cầu restart container theo cách liveness failure làm. [Tài liệu Kubernetes probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

Đọc phase, readiness, restart count và events riêng. `Running` là phase tổng quát, không thay thế điều kiện Ready hay trạng thái mọi container. [Tài liệu Kubernetes Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/).

Không kết luận CPU thấp gây readiness failure; trong lab, nguyên nhân đã biết là file marker bị xóa. Dữ liệu CPU chỉ chứng minh một nguồn quan sát khác vẫn hoạt động.

## 15. Khôi phục và nối timeline trong Datadog

Tạo lại file marker trên chính pod còn tồn tại:

```bash
kubectl -n observability-lab exec <DEMO_POD> -c demo -- touch /tmp/ready
```

Nếu pod đã được thay thế, xác minh ID mới và trạng thái của nó trước; không áp một timeline của pod cũ cho instance mới.

Đợi readiness/available cập nhật rồi đối chiếu:

```text
t0: baseline hai replica sẵn sàng
 t1: xóa marker trên pod đã ghi ID
 t2: Kubernetes báo readiness thay đổi
 t3: state metrics phản ánh thay đổi ở Datadog
 t4: tạo lại marker
 t5: Kubernetes sẵn sàng trở lại
 t6: có state metrics mới phản ánh phục hồi
```

Event timestamps và thời gian ingest có thể khác. Không dùng thứ tự các hàng đang hiển thị để chứng minh một quan hệ nhân quả đến từng giây nếu các nguồn chưa cùng mốc/độ phân giải.

Một bảng kết quả tốt:

| Bằng chứng | Trước lỗi | Trong lỗi | Sau phục hồi |
| --- | --- | --- | --- |
| Pod identity | Ghi pod/UID | Kiểm tra vẫn cùng pod | Đối chiếu lại |
| Phase/Ready | Ghi riêng | Running nhưng không Ready nếu đúng lab | Ready lại |
| Desired/available | Đối chiếu Kubernetes và Datadog | Ghi giá trị cùng thời gian | Có điểm mới phục hồi |
| Usage metrics | Có dữ liệu mới | Kiểm tra còn hay mất | Kiểm tra freshness |
| Events | Baseline | Ghi reason/object/time nếu có | Không yêu cầu luôn có một event recovery đối xứng |

Mục tiêu là chứng minh ba nguồn bổ sung cho nhau. Không yêu cầu event recovery có tên cố định; state mới là bằng chứng trực tiếp về mức sẵn sàng hiện tại.

## 16. Events: gộp, lọc, phiên bản và khoảng trống

Đường thu events có thể dùng cách gộp hoặc individual/unbundled events, cùng filters theo kind/reason. Một event có trong `kubectl` chưa chắc được cấu hình để gửi thành một event riêng trong Datadog.

Operator có các fields như `unbundleEvents`, `collectedEventTypes` và lựa chọn collection mode theo phiên bản hỗ trợ. Cân nhắc chúng khi cần độ chi tiết cao hoặc cluster có nhiều biến động; không bật một field mới cho bản Cluster Agent chưa hỗ trợ. [Tham chiếu Operator event collection](https://docs.datadoghq.com/containers/datadog_operator/configuration/).

Khi không thấy event lab:

```text
Kubernetes có thực sự tạo event cho object đó?
Đang xem đúng namespace, pod UID và timeframe?
Event đã hết thời gian giữ ở nguồn chưa?
Collector có bật, có leader và quyền cần thiết?
Filters có chọn kind/reason này không?
Collection có gộp nhiều diễn biến thành một record?
Submission/site và query facets có đúng không?
```

Không nâng mọi mức verbosity hoặc thu mọi event chỉ để bỏ qua việc xác định filter. Tăng độ chi tiết cần đánh giá lưu lượng, số lượng object và khả năng người trực đọc được kết quả.

Một monitor quan trọng về capacity/readiness nên dựa vào state đủ liên tục cùng missing-data policy thích hợp. Event giúp giải thích tại sao, nhưng không phải nguồn bảo đảm duy nhất cho availability/SLO.

## 17. Độ mới, cardinality và tác động lên API server

Kubernetes thay đổi nhanh, trong khi mỗi đường thu có nhịp khác nhau. Một pod sống rất ngắn có thể kết thúc giữa hai lần metric collection; event collection cũng có giới hạn riêng. Không tự suy lịch sử đầy đủ từ snapshot hiện tại.

Những lựa chọn cần ghi:

| Lựa chọn | Tác động cần đánh giá |
| --- | --- |
| Collection interval | Độ phân giải, số mẫu và tải nguồn |
| Pod/container tags | Khả năng drill-down và số series |
| Labels/annotations được map | Giá trị phân tích so với cardinality/metadata nhạy cảm |
| Collectors/resources | Độ phủ objects và tải API/cache |
| Event filters/mode | Độ chi tiết, lưu lượng và khả năng bỏ sót qua cách thu |
| Nhiều nguồn cùng thu | Duplicate, aggregation và chi phí xử lý |

Không đưa request ID, user ID hoặc một annotation thay đổi liên tục vào mọi infrastructure metric. Dùng cluster/namespace/workload ổn định cho góc nhìn vận hành, thêm độ chi tiết chỉ ở nguồn thực sự cần.

Nếu state check timeout trên cluster lớn, xác định số objects, API latency, quyền và cấu hình collectors trước khi giảm interval để “thu nhanh hơn”. Thu thường xuyên hơn có thể tăng tải mà vẫn không giải quyết thời gian xử lý.

Luôn giữ monitoring cho chính bộ thu. Một state graph phẳng vì collector ngừng gửi khác với một workload không đổi. Missing data cần được mô tả riêng, không tự lấp thành trạng thái khỏe.

## 18. Phân biệt lỗi collection, query và workload

| Triệu chứng | Kiểm tra đầu tiên |
| --- | --- |
| Agent Running nhưng không có kubelet metrics | Node coverage, kubelet check, endpoint/TLS/auth/network |
| Có CPU nhưng không có deployment state | KSM Core, Cluster Agent/API, collectors và tags |
| Có deployment state nhưng không có events | Event collector, leader/RBAC, filters và cách gộp |
| Query theo host làm state biến mất | Metric có host dimension thật không? |
| Ready metrics khác số bạn vừa thấy ở kubectl | Cùng cluster/object/time, collection delay và aggregation |
| `kubectl top` lỗi nhưng Datadog vẫn có usage | Xem đường Metrics API/Metrics Server riêng |
| Memory khác nhau giữa hai công cụ | Unit, working set/usage/RSS, timestamp và population |
| Pod Running nhưng workload thiếu replica sẵn sàng | Ready/conditions/probes và available semantics |
| Event count lớn hơn số hàng | Có sự lặp lại/gộp record, không suy số incident từ số hàng |
| Metrics trùng sau migration | Legacy/custom state check và collectors hiện hành |
| Mất điểm của pod đã kết thúc | Lifecycle, retention, scrape interval và dữ liệu lịch sử |

`kubectl top` dùng Metrics Server/Metrics API để xem tài nguyên; nó không phải phép kiểm tra trực tiếp mọi đường thu kubelet của Datadog. Hai hệ thống có thể khác về trạng thái và cửa sổ đo. [Tham chiếu kubectl top](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_top/).

Đi theo chuỗi nguồn → quyền/kết nối → check/collector → submission → tags/query → diễn giải. Một query sai tag không nên dẫn tới việc cấp thêm quyền cho Agent; một lỗi workload thật không nên bị che bằng cách đổi cách tô màu dashboard.

## 19. Hoàn thành và dọn bài thực hành

Kết quả cần lưu gồm cluster/namespace/workload, Agent versions, pod identity, một usage metric, một state metric và event liên quan nếu nguồn có tạo/collector có thu. Kèm timeline cùng giới hạn đã biết.

Sau khi hoàn tất, xóa đúng Deployment lab:

```bash
kubectl -n observability-lab delete deployment telemetry-demo
```

Chỉ xóa namespace nếu nó được tạo riêng cho bài và không có tài nguyên khác cần giữ. Không gỡ bộ Datadog dùng chung chỉ vì kết thúc workload thử.

Bài thực hành đạt mục tiêu khi bạn giải thích được vì sao usage metrics vẫn có trong lúc readiness thất bại, tìm được workload state thay đổi và dùng events như bằng chứng bổ sung đúng phạm vi. Bạn cũng cần nêu được một trường hợp event vắng mặt hoặc query trống không đồng nghĩa hệ thống khỏe.

Một ghi nhận điều tra tốt có thể là: “Pod này vẫn Running và có memory samples mới, nhưng không Ready sau khi probe thất bại; Deployment còn thiếu available replica trong cùng cửa sổ. Event và describe pod hỗ trợ xác định probe liên quan.” Mỗi mệnh đề gắn với một nguồn, giúp kết luận có thể được người khác kiểm chứng.