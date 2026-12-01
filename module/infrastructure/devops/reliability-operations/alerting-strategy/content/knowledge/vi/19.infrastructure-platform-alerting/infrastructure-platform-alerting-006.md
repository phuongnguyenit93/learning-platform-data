# Chọn cấp cảnh báo nút, cụm và dịch vụ trên Kubernetes

Trong **DEVOPS_ALERTING_STRATEGY**, Kubernetes cung cấp nhiều lớp tín hiệu: node, control plane/cluster, workload và dịch vụ mà người dùng thực sự gọi. Chọn sai cấp cảnh báo dễ tạo hai vấn đề: một node có lỗi nhỏ tạo page dù dịch vụ vẫn khỏe, hoặc một sự cố ảnh hưởng nhiều dịch vụ bị chia thành hàng chục cảnh báo hạ tầng khó nhận ra mức độ lan rộng.

Hãy chọn cấp cảnh báo theo câu hỏi cần trả lời:

- **Node:** một máy/node có vấn đề gì và nó làm giảm bao nhiêu capacity hoặc redundancy?
- **Cluster:** control plane, mạng, storage hoặc capacity chung của cụm có đang đe dọa nhiều workload không?
- **Service:** chức năng và trải nghiệm người dùng có đang suy giảm, vi phạm SLO hoặc không thể hoàn tất nghiệp vụ không?

Ba cấp bổ trợ cho nhau. Node và cluster alerts giúp chẩn đoán nguyên nhân, còn service-level alerts xác nhận tác động tới người dùng. Không nên page mọi tín hiệu ở cả ba cấp như ba sự cố độc lập nếu chúng cùng phản ánh một nguyên nhân.

## 1. Phân biệt phạm vi cảnh báo trong Kubernetes

| Cấp | Đối tượng được quan sát | Câu hỏi chính | Ví dụ tín hiệu |
|---|---|---|---|
| Node | Một Kubernetes node và các tài nguyên cục bộ | Node có Ready không? Có DiskPressure, MemoryPressure, PIDPressure hoặc kubelet lỗi không? | Node NotReady, filesystem gần đầy, kubelet scrape mất |
| Cluster | Control plane và tài nguyên dùng chung của một cụm | Cụm có còn điều phối, cấp phát và kết nối workload an toàn không? | API server lỗi, etcd mất quorum, nhiều node NotReady, capacity cạn |
| Workload | Deployment, StatefulSet, DaemonSet, pod hoặc controller | Số replica sẵn sàng có đáp ứng desired state không? | Deployment thiếu replica, pod crash loop, rollout kẹt |
| Service | API, luồng nghiệp vụ hoặc endpoint người dùng sử dụng | Người dùng có request thành công, độ trễ phù hợp và hoàn tất nghiệp vụ không? | Error ratio tăng, latency p99 vượt SLO, transaction success giảm |

Workload là lớp trung gian hữu ích khi chẩn đoán. Một Deployment thiếu replica có thể là hệ quả của node thiếu capacity, image pull lỗi hoặc application crash. Cảnh báo workload nên gắn service/namespace/cluster để định tuyến và liên hệ với tín hiệu node hoặc cluster.

Lưu ý: Kubernetes `Service` là một đối tượng mạng trong API; trong bài này, “service-level alert” nói tới dịch vụ hoặc luồng người dùng được vận hành, không chỉ object `kind: Service`.

## 2. Chọn cấp theo tác động, không chỉ theo metric

Một node có thể NotReady mà người dùng không nhận thấy gì vì workload đã được phân bố trên các node khác. Ngược lại, một lỗi ở một pod duy nhất có thể gây ảnh hưởng nghiêm trọng nếu đó là replica duy nhất của một chức năng quan trọng.

Hãy xem đồng thời bốn yếu tố:

1. **Blast radius:** một node, một namespace, một cluster hay nhiều dịch vụ/vùng?
2. **Redundancy/capacity còn lại:** sau khi mất thành phần, hệ thống còn đủ replica, quorum, connection và headroom không?
3. **User impact:** error rate, latency, transaction success, availability hoặc SLO có xấu đi không?
4. **Thời gian và xu hướng:** sự cố kéo dài, lan rộng hoặc tiêu thụ error budget nhanh tới mức nào?

Ví dụ, một node có DiskPressure trong cluster còn nhiều capacity có thể là cảnh báo kỹ thuật mức warning. Nếu node đó chứa nhiều replica của một service quan trọng và việc mất node làm service chỉ còn một replica, mức độ có thể cao hơn. Nếu người dùng đã gặp lỗi hoặc SLO burn rate vượt ngưỡng, cần page theo service impact bất kể node alert đang ở mức nào.

## 3. Khi nào nên cảnh báo ở cấp node?

Node-level alerts phù hợp với tình trạng cục bộ có thể được đội platform hoặc infrastructure xử lý trực tiếp:

- Node chuyển sang `NotReady` trong một khoảng đủ dài.
- `MemoryPressure`, `DiskPressure` hoặc `PIDPressure` được báo bởi kubelet.
- Filesystem, inode hoặc dung lượng ephemeral storage gần cạn.
- Kubelet, container runtime hoặc node exporter không hoạt động.
- CPU, memory, network hoặc disk saturation kéo dài.
- Node reboot, kernel issue hoặc lỗi phần cứng có thể làm mất capacity.

Không phải mọi node alert đều cần page. Phân loại theo hậu quả:

| Tình huống node | Phản ứng gợi ý |
|---|---|
| Một node NotReady ngắn, workload vẫn đủ replica và cluster còn capacity | Warning/ticket, theo dõi và điều tra |
| Node NotReady kéo dài, làm giảm redundancy của service quan trọng | Page đội platform hoặc owner service theo chính sách |
| Nhiều node cùng NotReady trong một cluster | Nâng thành cluster-level incident nếu có dấu hiệu nguyên nhân chung |
| Filesystem node gần đầy nhưng chưa ảnh hưởng workload | Warning có runbook dọn dẹp/điều tra |
| DiskPressure gây eviction hoặc service error tăng | Cảnh báo node kèm page service nếu user SLI bị ảnh hưởng |
| Node exporter mất dữ liệu nhưng kubelet và service vẫn khỏe | Telemetry alert, không kết luận node đã hỏng |

### Ví dụ Prometheus: node không Ready

Với metric do `kube-state-metrics` cung cấp, có thể phát hiện node không ở trạng thái Ready:

```yaml
groups:
- name: kubernetes-node-alerts
  rules:
  - alert: KubernetesNodeNotReady
    expr: kube_node_status_condition{condition="Ready",status="true"} == 0
    for: 5m
    labels:
      alert_scope: node
      severity: warning
      team: platform
    annotations:
      summary: "Node {{ $labels.node }} không Ready"
      description: "Node không ở trạng thái Ready trong ít nhất 5 phút tại cluster {{ $labels.cluster }}. Kiểm tra kubelet, runtime, network và condition của node."
      runbook_url: "https://runbooks.example.invalid/kubernetes/node-not-ready"
```

Đây là ví dụ; xác nhận phiên bản `kube-state-metrics` và labels thực tế trong hệ thống. Một số cấu hình dùng label `node`, một số pipeline có thể đổi tên thành `instance` hoặc `exported_node`. Cần kiểm tra metric có chuỗi `status="true"` với giá trị 0 khi condition không đúng. Tạo thêm alert riêng cho target/scrape mất dữ liệu; series biến mất không giống với giá trị Ready bằng 0.

`for: 5m` lọc một lần mất Ready ngắn, nhưng giá trị phải dựa trên thời gian phát hiện và mức chịu đựng của workload. Với node quan trọng hoặc dấu hiệu mất capacity nhanh, có thể cần rule nghiêm trọng hơn.

## 4. Khi nào nên cảnh báo ở cấp cluster?

Cluster-level alerts phù hợp với sự cố có phạm vi chung hoặc có khả năng làm suy giảm nhiều workload:

- Kubernetes API server không khả dụng hoặc tỷ lệ request lỗi tăng kéo dài.
- etcd mất quorum, latency cao hoặc dung lượng database tiến gần giới hạn.
- Scheduler hoặc controller manager không hoạt động, làm workload không được điều phối.
- Nhiều node NotReady hoặc node capacity giảm vượt ngưỡng an toàn.
- Cluster network, DNS hoặc CNI gặp lỗi diện rộng.
- Storage class, CSI hoặc control plane dependency dùng chung không đáp ứng.
- Tổng allocatable capacity không đủ cho workload quan trọng hoặc không còn headroom khi node mất.

Cluster alert nên trả lời rõ cluster nào, thành phần dùng chung nào bị ảnh hưởng, số workload/namespace có nguy cơ và capacity còn lại. Tránh tạo page chỉ từ một metric control plane đơn lẻ nếu chưa có ngưỡng, số mẫu hoặc bằng chứng về tác động.

### Ví dụ: tỷ lệ node Ready trong cluster giảm

```yaml
groups:
- name: kubernetes-cluster-alerts
  rules:
  - alert: KubernetesClusterLowReadyNodeRatio
    expr: |
      (
        sum by (cluster) (
          kube_node_status_condition{condition="Ready",status="true"} == 1
        )
        /
        count by (cluster) (
          kube_node_status_condition{condition="Ready",status="true"}
        )
      ) < 0.8
    for: 5m
    labels:
      alert_scope: cluster
      severity: page
      team: platform
    annotations:
      summary: "Tỷ lệ node Ready của cluster {{ $labels.cluster }} dưới 80%"
      description: "Cluster đang mất phần lớn node Ready. Xác minh số node, capacity còn lại, workload bị ảnh hưởng và nguyên nhân chung."
      runbook_url: "https://runbooks.example.invalid/kubernetes/cluster-capacity"
```

Ngưỡng 80% chỉ là ví dụ. Cần tính theo quy mô cluster, node pool, vùng lỗi, mức dự phòng và capacity thực tế. Một cluster có 5 node mất 1 node có tỷ lệ 80%, nhưng tác động khác cluster 100 node mất 20 node; cả hai còn cần kiểm tra phân bố workload và khả năng chịu lỗi.

Biểu thức trên giả định mỗi node có một series tương ứng cho condition Ready=true và có labels `cluster` nhất quán. Nếu metric thiếu series khi node biến mất hoặc labels khác nhau, mẫu số có thể sai; hãy xác minh bằng dữ liệu thật và bổ sung cảnh báo inventory/scrape missing.

### Ví dụ: lỗi API server

Có thể theo dõi tỷ lệ lỗi 5xx của Kubernetes API server theo cluster:

```promql
sum by (cluster) (rate(apiserver_request_total{code=~"5.."}[5m]))
/
sum by (cluster) (rate(apiserver_request_total[5m]))
```

Đây là tín hiệu cần đặt ngưỡng theo baseline và traffic. Với cluster có lưu lượng thấp, tỷ lệ có thể dao động mạnh; cần số request tối thiểu, cửa sổ dài hơn hoặc tín hiệu bổ trợ như API server availability, request latency và lỗi từ các controller. Không page khi mẫu số bằng 0 hoặc telemetry mất mà không có nhánh no-data riêng.

## 5. Khi nào nên cảnh báo ở cấp workload?

Workload-level alerts hữu ích để phát hiện vấn đề triển khai và khả năng duy trì desired state:

- Deployment thiếu available replicas kéo dài.
- StatefulSet không đạt số replica ready.
- Pod liên tục restart hoặc ở trạng thái CrashLoopBackOff.
- Rollout bị kẹt, không đạt tiến độ trong thời gian cho phép.
- Pod pending do thiếu tài nguyên, affinity, taint/toleration hoặc PVC chưa bind.
- DaemonSet không chạy trên các node cần thiết.

Không nên page cho từng pod restart nếu Deployment vẫn có đủ replica và không ảnh hưởng người dùng. Hãy group theo workload và cluster, đồng thời có alert service-level xác nhận khi chức năng thực sự suy giảm.

Ví dụ metric `kube_deployment_status_replicas_available` và `kube_deployment_spec_replicas` có thể dùng để phát hiện thiếu replica:

```promql
kube_deployment_status_replicas_available
<
kube_deployment_spec_replicas
```

Trong rule thực tế, lọc theo namespace/cluster/service, thêm `for` phù hợp và xử lý trường hợp deployment scale về 0 theo chủ đích. Thiếu replica có thể là warning nếu service vẫn khỏe, hoặc page nếu workload quan trọng không còn capacity phục vụ.

## 6. Khi nào nên cảnh báo ở cấp service?

Service-level alerts phản ánh kết quả người dùng trải nghiệm. Đây thường là cấp phù hợp nhất để quyết định page vì nó gắn trực tiếp với SLI, SLO và mức độ ảnh hưởng nghiệp vụ.

Các tín hiệu phổ biến:

- Request success/error ratio theo endpoint hoặc operation.
- Latency p95/p99 và tỷ lệ request vượt ngưỡng thời gian.
- Availability hoặc synthetic transaction success.
- Tỷ lệ giao dịch nghiệp vụ hoàn tất, thanh toán thành công hoặc đăng nhập thành công.
- Queue age hoặc thời gian hoàn thành công việc nếu đó là cam kết dịch vụ.
- SLO burn rate và phần error budget đang tiêu thụ.

Service-level alert cần định danh `service`, `environment`, `region` hoặc operation có ý nghĩa. Đừng chỉ dùng số pod Ready làm đại diện cho trải nghiệm người dùng: tất cả pod có thể Ready nhưng API vẫn trả lỗi do dependency; hoặc một số pod không Ready nhưng load balancer vẫn phục vụ tốt.

### Ví dụ: tỷ lệ lỗi API người dùng

```yaml
groups:
- name: checkout-service-alerts
  rules:
  - alert: CheckoutHighErrorRate
    expr: |
      (
        sum by (service, region) (rate(http_requests_total{
          service="checkout",
          environment="production",
          code=~"5.."
        }[5m]))
        /
        sum by (service, region) (rate(http_requests_total{
          service="checkout",
          environment="production"
        }[5m]))
      ) > 0.05
    for: 3m
    labels:
      alert_scope: service
      severity: page
      team: commerce
    annotations:
      summary: "Checkout error rate vượt 5% tại {{ $labels.region }}"
      description: "Tỷ lệ HTTP 5xx vượt 5% trong cửa sổ 5 phút. Kiểm tra SLI, dependency, rollout và luồng giao dịch theo runbook."
      runbook_url: "https://runbooks.example.invalid/checkout/high-error-rate"
```

Ví dụ giả định metric có labels `service`, `environment`, `code` và `region`; cần điều chỉnh theo instrumentation thực tế. Thêm điều kiện request tối thiểu và alert no-data để tránh tỷ lệ sai khi traffic thấp hoặc metric biến mất. Nếu API có lỗi 4xx do người dùng nhập sai, không nên tính tất cả 4xx là lỗi dịch vụ nếu SLO không định nghĩa như vậy.

## 7. Ma trận chọn cấp cảnh báo

| Quan sát | Cấp cảnh báo chính | Severity gợi ý | Lý do |
|---|---|---|---|
| Một node DiskPressure, workload vẫn đủ replica và service SLI bình thường | Node | Warning/ticket | Có vấn đề cục bộ nhưng chưa có tác động người dùng |
| Nhiều node trong cùng zone NotReady, capacity còn lại giảm nhanh | Cluster | Page hoặc high | Có nguy cơ ảnh hưởng nhiều workload và mất dự phòng |
| Deployment thiếu một replica nhưng service vẫn đáp ứng SLO | Workload | Warning | Cần khôi phục redundancy, chưa nhất thiết page |
| Deployment không còn replica phục vụ và request lỗi tăng | Service + workload | Page | Service impact là tín hiệu page; workload giúp chẩn đoán |
| API server latency cao nhưng data plane vẫn phục vụ request | Cluster | Warning/high tùy khả năng điều phối và thời gian kéo dài | Control plane suy giảm, cần theo dõi nguy cơ lan rộng |
| etcd mất quorum hoặc control plane không thể điều phối cluster | Cluster | Page | Cluster management và phục hồi workload bị đe dọa nghiêm trọng |
| Checkout SLO burn rate cao dù mọi node Ready | Service | Page | Hạ tầng node khỏe không bảo đảm trải nghiệm người dùng tốt |
| Node exporter mất scrape nhưng synthetic và service SLI bình thường | Node/telemetry | Warning | Mất khả năng quan sát một node, chưa chứng minh node hỏng |

Severity cuối cùng phụ thuộc phạm vi, redundancy, SLO và mức độ quan trọng nghiệp vụ. Ma trận giúp chọn cấp và route; không thay thế đánh giá tác động thực tế.

## 8. Tránh tạo ba page cho cùng một sự cố

Một sự cố có thể tạo chuỗi tín hiệu:

1. Node NotReady.
2. Deployment thiếu replica.
3. Service error rate tăng.

Nếu cả ba đều page độc lập, người trực có thể nhận ba cảnh báo mà không biết đâu là tác động và đâu là nguyên nhân. Hãy thiết kế vai trò cho từng cấp:

- **Service alert:** thường là page chính khi người dùng bị ảnh hưởng hoặc SLO burn rate vượt ngưỡng.
- **Cluster alert:** page khi có sự cố dùng chung hoặc nguy cơ lan rộng; nếu cùng incident với service alert, group hoặc liên kết theo incident/service.
- **Node/workload alert:** cung cấp chẩn đoán, warning hoặc page riêng khi cần hành động độc lập và chưa có tín hiệu cấp cao hơn giải thích.

Có thể dùng grouping và inhibition để giảm notification trùng. Ví dụ, khi cluster network partition được xác nhận, các alert `NodeUnreachable` cùng cluster có thể bị inhibition nếu chúng thực sự là triệu chứng của cùng nguyên nhân. Không dùng inhibition rộng để chặn mọi node alert khi chỉ một cluster component lỗi; một node khác có thể gặp sự cố độc lập.

Ví dụ inhibition theo cùng cluster:

```yaml
inhibit_rules:
- source_matchers:
  - alertname="KubernetesClusterNetworkPartition"
  target_matchers:
  - alertname="KubernetesNodeUnreachable"
  equal: [cluster, environment]
```

Rule chỉ phù hợp khi alert nguồn là nguyên nhân đã được xác định và target thực sự là triệu chứng của cùng partition. Alert đích vẫn được đánh giá và hiển thị; inhibition chỉ ngăn notification. Cần kiểm thử khi source resolved để xác nhận alert node còn firing được thông báo lại theo chính sách.

## 9. Thiết kế labels và grouping theo cấp

Nên có một bộ labels nhất quán để hỗ trợ routing, grouping và dashboard:

| Label | Mục đích | Ví dụ |
|---|---|---|
| `alert_scope` | Phân biệt cấp node/cluster/workload/service | `node`, `cluster`, `workload`, `service` |
| `cluster` | Định danh cluster | `prod-a` |
| `node` | Định danh node nếu alert ở cấp node | `worker-17` |
| `namespace` | Phạm vi workload | `commerce` |
| `service` | Dịch vụ nghiệp vụ sở hữu | `checkout` |
| `team` | Đội chịu trách nhiệm | `platform`, `commerce` |
| `severity` | Mức phản ứng | `warning`, `page`, `ticket` |
| `environment` | Môi trường | `production` |

Grouping nên phản ánh phạm vi xử lý:

- Node: `alertname`, `cluster`, `node`.
- Cluster: `alertname`, `cluster`.
- Workload: `alertname`, `cluster`, `namespace`, `workload`.
- Service: `alertname`, `service`, `region`, `environment`.

Không group theo pod UID, container ID hoặc request ID nếu không cần notification riêng cho từng instance. Những giá trị biến động làm phân mảnh nhóm và tăng số notification. Dùng annotations hoặc dashboard để xem chi tiết instance.

## 10. Định tuyến theo owner và cấp cảnh báo

Node và cluster alerts thường thuộc đội Platform/SRE; service alerts thuộc đội sở hữu sản phẩm. Workload alerts có thể thuộc platform hoặc service owner tùy loại lỗi và trách nhiệm vận hành.

Ví dụ route khái niệm:

```yaml
route:
  receiver: central-fallback
  group_by: [alert_scope, alertname, cluster, service]
  routes:
  - matchers:
    - alert_scope="node"
    receiver: platform-oncall
  - matchers:
    - alert_scope="cluster"
    receiver: platform-oncall
  - matchers:
    - alert_scope="workload"
    - team="commerce"
    receiver: commerce-oncall
  - matchers:
    - alert_scope="service"
    receiver: service-owner-oncall
```

Đây là cấu hình minh họa; route thực tế còn cần severity, environment, grouping interval, fallback và quy tắc `continue`. Không route tất cả service alerts tới một nhóm chung nếu service owner khác nhau. Nếu thiếu `team` hoặc owner, fallback phải có người theo dõi và quy trình phân công.

## 11. Bảo trì node mà vẫn giữ cảnh báo cluster và service

Khi bảo trì một node, có thể silence các alert dự kiến chỉ cho node đó, nhưng vẫn giữ:

- Cảnh báo cluster capacity, số node Ready và control plane.
- Cảnh báo workload thiếu replica vượt ngưỡng cho phép.
- Cảnh báo service SLI/SLO và synthetic transaction.
- Cảnh báo node hoặc dependency ngoài phạm vi bảo trì.
- Cảnh báo telemetry mất ở các thành phần không được bảo trì.

Silence cần matcher hẹp theo `cluster`, `node`, `alertname` và `environment`, có owner, comment và thời hạn tự hết. Không silence toàn bộ `alert_scope=cluster` hoặc `alert_scope=service` chỉ vì một node đang được nâng cấp. Silence không thay đổi cách Prometheus đánh giá rule hoặc cách tính SLO.

## 12. Nội dung và hành động trong runbook

Mỗi cấp cảnh báo cần có runbook riêng hoặc phần hướng dẫn rõ ràng:

| Cấp | Thông tin cần có | Hành động ban đầu |
|---|---|---|
| Node | Node, cluster, condition, resource pressure, pod đang chạy | Kiểm tra kubelet/runtime, disk/memory/PID, node events và workload được schedule |
| Cluster | Cluster, control plane component, số node Ready, capacity, vùng ảnh hưởng | Kiểm tra API server/etcd/scheduler, network/CNI, storage và node pool |
| Workload | Namespace, controller, desired/available replicas, pod events, rollout | Kiểm tra deployment history, scheduling, image, probes, quota và dependency |
| Service | User SLI, SLO burn rate, endpoint/region, request volume và dependency | Xác minh user impact, rollout, traces, dependency và biện pháp giảm thiểu |

Notification cần nêu rõ cấp cảnh báo, service/cluster/node, severity, metric và cửa sổ đo, owner, dashboard và runbook. Không yêu cầu người trực suy luận cấp độ chỉ từ tên alert.

## 13. Kiểm thử các cấp cảnh báo

Trước khi bật production paging, kiểm thử:

- [ ] Node NotReady được phát hiện sau đúng `for`; node khác không bị gộp nhầm.
- [ ] Mất node đơn lẻ chỉ warning khi capacity và service vẫn an toàn theo chính sách.
- [ ] Nhiều node cùng cluster gặp lỗi tạo cluster-level alert hoặc incident phù hợp.
- [ ] API server/etcd/control plane alert có điều kiện no-data và scrape failure riêng.
- [ ] Workload thiếu replica được phân biệt với rollout scale-down có chủ đích.
- [ ] Service alert dùng đúng SLI và mẫu số, không phụ thuộc duy nhất vào pod readiness.
- [ ] Service SLO vẫn page khi node metrics bình thường nhưng user impact xấu.
- [ ] Grouping/inhibition giảm notification trùng nhưng không che lỗi độc lập.
- [ ] Route đưa node/cluster tới platform và service tới owner phù hợp.
- [ ] Maintenance silence chỉ khớp node được phê duyệt và tự hết hạn.
- [ ] Alert có dashboard, runbook, owner và severity rõ ràng.
- [ ] Đã thử tình huống mất telemetry để không diễn giải no-data thành healthy.

Có thể dùng dữ liệu test trong staging hoặc rule unit tests để xác minh điều kiện và labels. Sau đó thực hiện diễn tập notification tới receiver thử nghiệm, xác nhận ACK và escalation. Không tạo lỗi hoặc quá tải cluster production ngoài change/chaos plan được phê duyệt.

## 14. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Page mọi node NotReady ngay lập tức | Nhiều page dù workload vẫn khỏe và có redundancy | Dùng `for`, severity theo capacity và service impact |
| Chỉ cảnh báo node, không có service SLI | Bỏ lỡ lỗi ứng dụng hoặc dependency khi node vẫn Ready | Bổ sung service-level SLO/SLI alerts |
| Chỉ cảnh báo service, thiếu node/cluster diagnostics | Khó tìm nguyên nhân và capacity risk | Duy trì cảnh báo hạ tầng ở mức phù hợp |
| Coi pod Ready là service khỏe | Bỏ lỡ lỗi logic, dependency và latency | Đo request/transaction từ góc nhìn người dùng |
| Group tất cả alert trong cluster thành một nhóm | Trộn nhiều nguyên nhân và owner | Group theo scope, service, severity và incident phù hợp |
| Inhibit mọi node alert khi cluster alert firing | Che lỗi node độc lập | Inhibit chỉ khi có quan hệ nguyên nhân đã xác minh |
| Silence toàn cluster trong bảo trì node | Bỏ lỡ sự cố lan rộng | Silence đúng node/alertname, giữ cluster và service checks |
| No-data được coi là healthy | Mất khả năng phát hiện lỗi telemetry | Tạo alert riêng cho target/metric missing |

## 15. Theo dõi chất lượng cảnh báo đa cấp

Sau khi triển khai, đánh giá:

- **Page rate theo scope:** số page node, cluster, workload và service; cấp nào đang gây nhiễu?
- **Duplicate/correlated notification rate:** bao nhiêu notification cùng incident có thể được group hoặc inhibit an toàn?
- **Time to detect user impact:** thời gian từ lúc người dùng bị ảnh hưởng tới service alert.
- **Time to identify infrastructure cause:** thời gian từ service alert tới khi xác định node/cluster/workload liên quan.
- **Unowned/misrouted alerts:** alert thiếu owner hoặc gửi sai đội.
- **Capacity headroom:** số node/replica/capacity còn lại khi node hoặc zone lỗi.
- **No-data incidents:** số lần không thể đánh giá do mất telemetry.
- **False-positive và missed-impact review:** cảnh báo không cần hành động hoặc sự cố người dùng không được cảnh báo đúng cấp.

Nếu page node nhiều nhưng service vẫn khỏe, xem lại severity và ngưỡng node. Nếu service impact thường xuất hiện trước node/cluster diagnostics, cải thiện tín hiệu hạ tầng hoặc dependency. Nếu cluster alert quá rộng, chia theo failure domain như zone, node pool hoặc control plane component.

## 16. Quy trình quyết định nhanh

Khi thiết kế một alert mới, đi theo trình tự:

1. Bắt đầu từ câu hỏi: người dùng hoặc hệ thống nào cần được bảo vệ?
2. Nếu tín hiệu chỉ mô tả một máy, tạo node alert và đánh giá capacity/redundancy còn lại.
3. Nếu tín hiệu mô tả failure domain dùng chung hoặc nhiều node/workload, tạo cluster alert.
4. Nếu tín hiệu mô tả controller/pod/rollout, tạo workload alert để chẩn đoán.
5. Nếu request hoặc nghiệp vụ người dùng suy giảm, tạo service alert gắn với SLI/SLO.
6. Chọn severity và route theo tác động, owner và khả năng hành động.
7. Group hoặc inhibit các triệu chứng trùng khi có quan hệ nguyên nhân rõ ràng.
8. Kiểm thử no-data, maintenance, recovery và notification delivery.

Một thiết kế Kubernetes alerting tốt dùng node và cluster để phát hiện rủi ro hạ tầng, workload để giải thích trạng thái triển khai, và service để xác nhận tác động tới người dùng. Khi mỗi cấp có mục đích, severity, owner và runbook rõ ràng, đội trực nhận được tín hiệu đủ sớm để xử lý mà không bị ngập trong nhiều page mô tả cùng một sự cố.
