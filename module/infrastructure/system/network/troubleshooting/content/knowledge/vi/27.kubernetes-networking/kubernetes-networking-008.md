# Đối chiếu kết nối cùng node với khác node để khoanh vùng CNI

Một ứng dụng trong Kubernetes gọi backend trên cùng worker node thì thành công, nhưng gọi backend được lập lịch sang worker node khác lại timeout. Liệu CNI đang lỗi, DNS trả sai, Service chọn endpoint unhealthy, NetworkPolicy chặn hay đường liên node bị MTU mismatch? Restart CoreDNS, CNI DaemonSet hoặc nới firewall ngay sẽ làm mất chứng cứ và có thể gây sự cố lớn hơn. Ta cần **đối chứng kiểm soát same-node và cross-node**, giữ nguyên protocol, port, workload và endpoint khi có thể, rồi đọc packet path.

Bài thuộc chương **Kubernetes** của mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu mô-đun là rèn chẩn đoán từ triệu chứng và phạm vi ảnh hưởng qua DNS, IP, routing, TCP, TLS và HTTP; dùng đo đạc, packet capture và log để khoanh vùng thay vì sửa cấu hình theo phỏng đoán.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả đường Pod-to-Pod **cùng node** và **khác node** qua dataplane Kubernetes/CNI.
2. Xác minh đúng Pod nguồn/đích, PodIP, node, namespace, labels, NetworkPolicy, port và địa chỉ thực được gọi.
3. Thiết kế đối chứng 2×2 nguồn/đích trên hai nodes, thử cả hai chiều và phân biệt lỗi node-specific.
4. Tách **PodIP trực tiếp** khỏi **Service ClusterIP/EndpointSlice/DNS** và hiểu ảnh hưởng kube-proxy hoặc eBPF.
5. Dùng lệnh `kubectl` read-only và các phép thử TCP/HTTP nhẹ có quyền từ đúng Pod.
6. Diễn giải timeout, refused/RST, no route, TLS/HTTP/gRPC error và ứng dụng chưa Ready.
7. Khoanh vùng underlay/overlay, MTU/PMTUD, route/BGP, host firewall, NetworkPolicy, rp_filter, conntrack.
8. Thực hiện lab scheduling Pod trên hai node an toàn, có baseline, cleanup và negative controls.
9. Ghi packet flow tại nhiều vantage và lập kết luận theo bằng chứng, không suy từ một lệnh ping.
10. Viết biên bản, chọn thay đổi có phạm vi và hậu kiểm cả ứng dụng lẫn cách ly mạng.

Tên `worker-a`/`worker-b`, namespace `cni-lab008` và IP minh họa không phải tài nguyên thật. Các lệnh tạo Pod, capture hoặc thay policy chỉ chạy trong cluster/lab được cấp phép; không restart CNI toàn cluster hoặc mở firewall diện rộng để thử nghiệm.

## 2. Đường đi cùng node và khác node

### 2.1. Mô hình mạng Pod và CNI

Mỗi Pod thường có IP của riêng mình; containers thông thường trong **cùng một Pod** chia sẻ network namespace/loopback, nhưng **hai Pod khác nhau**, dù trên cùng node, không chia sẻ `127.0.0.1`. CNI là giao diện cùng các thành phần network để container runtime cấu hình kết nối cho Pod. Triển khai có thể dùng veth/bridge, routing, VXLAN, Geneve, IP-in-IP, BGP, VPC-native IP hoặc eBPF; **không mặc định CNI nào cũng có VXLAN, bridge tên cni0 hay kube-proxy iptables**.

~~~mermaid
flowchart LR
  subgraph NA["worker-a"]
    A1["src-a"]
    A2["echo-a"]
    DA["local dataplane A"]
    A1 --> DA --> A2
  end
  subgraph NB["worker-b"]
    B1["src-b"]
    B2["echo-b"]
    DB["local dataplane B"]
    B1 --> DB --> B2
  end
  DA <-->|"Underlay / overlay / VPC routing"| DB
~~~

**Same-node** có thể chỉ qua veth/bridge/routing/eBPF trong cùng host, nhưng vẫn chịu policy hooks, conntrack và local routes. **Cross-node** cần forwarding giữa node A/B qua underlay hoặc encapsulation cùng route ngược. Cross-node thất bại làm tăng nghi vấn ở đường liên node, **chưa chứng minh plugin CNI lỗi**; cloud ACL, node firewall, NetworkPolicy, asymmetric route và server listener cũng có thể gây lỗi.

### 2.2. Direct PodIP khác Service

~~~mermaid
flowchart TD
  SRC["Pod client"] --> C{"Gọi đích"}
  C -->|"PodIP:containerPort"| DP["Pod-to-Pod dataplane"]
  C -->|"Service DNS"| DNS["Resolver/CoreDNS"]
  DNS --> SVC["ClusterIP hoặc headless endpoints"]
  SVC --> LB["Service forwarding kube-proxy/eBPF"]
  LB --> DP
  DP --> DEST["Pod server"]
~~~

Nếu chỉ gọi `http://catalog:8080`, ta chưa tách được lỗi DNS, selector/EndpointSlice, Service LB và CNI. Đầu tiên hãy thử trực tiếp **một PodIP đích xác định** và đúng container port; khi direct pass mới thêm test ClusterIP, sau đó thêm DNS. Với headless Service, DNS có thể trả endpoint PodIPs thay vì ClusterIP.

### 2.3. Một request phải có đường đi và đường về

TCP SYN đi từ source Pod tới destination; destination gửi SYN-ACK về, client ACK để hoàn tất handshake. Source timeout có thể do **SYN không tới, SYN-ACK không về hoặc capture sai vị trí**. Vì vậy A→B fail/B→A pass không đủ kết luận hướng A→B hỏng nếu chưa thấy packet trên hai node.

## 3. Ma trận đối chứng nguồn–đích 2×2

Giả sử node A có `src-a` và `echo-a`, node B có `src-b` và `echo-b`; cả echo Pods chạy HTTP/8080 giống nhau.

| Source | Target | Node relation | Test direct | Kỳ vọng khi không bị policy chặn |
| --- | --- | --- | --- | --- |
| src-a@A | echo-a@A | Same-node A | `http://IP_ECHO_A:8080/` | HTTP 200 |
| src-a@A | echo-b@B | Cross-node A→B | `http://IP_ECHO_B:8080/` | HTTP 200 |
| src-b@B | echo-b@B | Same-node B | `http://IP_ECHO_B:8080/` | HTTP 200 |
| src-b@B | echo-a@A | Cross-node B→A | `http://IP_ECHO_A:8080/` | HTTP 200 |

Giữ nhất quán source image/labels/serviceAccount, namespace, destination listener/readiness, port, protocol, IP family, timeout, số lần thử, thời gian gần nhau và route/security. **Đích direct IP** tránh việc Service tình cờ chọn backend cùng node hay khác node.

| Kết quả nổi bật | Điều nên kiểm đầu tiên |
| --- | --- |
| Same-node A/B pass; A→B và B→A fail | Underlay/overlay/node-to-node firewall/MTU/routes/policy theo node |
| Chỉ A→B fail | Reverse path, firewall state, source identity, dest policy, Node B inbound |
| Tất cả nguồn tới echo-b fail | Listener/health echo-b, Node B dataplane, ingress NetworkPolicy |
| Chỉ src-a fail tới cả hai | Source Pod CNI attachment, egress policy, node A source side |
| Same-node fail nhưng cross-node pass | Local forwarding/hairpin/policy/host dataplane đặc thù |
| PodIP pass, ClusterIP fail | Service dataplane/selector/EndpointSlice/affinity |
| ClusterIP pass, Service DNS fail | CoreDNS/resolv.conf/search/policy đến DNS |
| TCP pass nhưng HTTP 503 | Ứng dụng/upstream/backend L7; chưa là CNI failure |

Ma trận chỉ là **bản đồ giả thuyết**, không phải bảng tự động chỉ ra root cause.

## 4. Ghi triệu chứng và phạm vi trước khi thử

~~~text
Incident / timestamp UTC / cluster context / namespace:
Source Pod UID, nodeName, PodIP, image, labels, serviceAccount:
Destination Pod UID, nodeName, PodIP, readiness, port:
Đích ứng dụng gọi: PodIP, ClusterIP, headless Service hay DNS?
Protocol: TCP/UDP/HTTP/gRPC, IPv4/IPv6, TLS/mTLS:
CNI implementation, NetworkPolicy/sidecar và node-subnet:
Lỗi nguyên văn: DNS, refused, timeout, TLS, HTTP status:
Xảy ra sau reschedule, rolling update, node upgrade hay có tải?
Selected endpoint thực nếu gọi qua Service:
~~~

Không dùng Pod name/replica label thay thế `spec.nodeName` làm bằng chứng Pod ở cùng node. Nếu lỗi chỉ tái hiện sau rescheduling thì ghi Pod UID/IP trước và sau; recreate có thể đổi IP/labels/readiness và làm phép so không tương đương.

## 5. Đọc Pod placement và Service endpoints từ API

~~~bash
# Chỉ đọc, kiểm đúng context và namespace.
kubectl config current-context
kubectl get nodes -o wide
kubectl -n inventory-prod get pods -o wide

# Lấy tên, nodeName và IP từ Pod có tên đã xác minh.
kubectl -n inventory-prod get pod api-abc -o jsonpath='{.metadata.name}{"\t"}{.spec.nodeName}{"\t"}{.status.podIP}{"\n"}'
kubectl -n inventory-prod get pod catalog-def -o jsonpath='{.metadata.name}{"\t"}{.spec.nodeName}{"\t"}{.status.podIP}{"\n"}'

# Dual stack: xem danh sách PodIPs nếu có.
kubectl -n inventory-prod get pod catalog-def -o jsonpath='{.status.podIPs[*].ip}{"\n"}'

# Xem Pods ở từng node (thay node names thực).
kubectl -n inventory-prod get pods --field-selector spec.nodeName=worker-a -o wide
kubectl -n inventory-prod get pods --field-selector spec.nodeName=worker-b -o wide

# Đọc service và các endpoint của service (nếu dùng).
kubectl -n inventory-prod get svc catalog -o wide
kubectl -n inventory-prod get endpointslices -l kubernetes.io/service-name=catalog -o wide
~~~

Tên `api-abc`/`catalog-def`/`worker-a` chỉ minh họa. `spec.nodeName` là node được scheduler chỉ định, `status.podIP` là địa chỉ Pod hiện tại. Nếu Pod Pending, chưa có CNI attachment hoặc vừa recreate, IP/Ready có thể chưa ổn định. Ghi Pod UID/timestamp và chọn các endpoints **Ready**. EndpointSlice có thể cho biết endpoints/ports/readiness/topology; một Service chọn backend nào còn phụ thuộc policy, session affinity và dataplane thực.

Khi cần xem events, policy và chi tiết:

~~~bash
kubectl -n inventory-prod describe pod catalog-def
kubectl -n inventory-prod get networkpolicies
kubectl -n inventory-prod get svc catalog -o yaml
kubectl -n inventory-prod get endpointslices -l kubernetes.io/service-name=catalog -o yaml
~~~

Output YAML/describe có thể lộ nội dung cấu hình hoặc địa chỉ nội bộ; chỉ trích dữ liệu liên quan trong ticket. Nếu RBAC không cho xem nodes/policies, ghi thiếu chứng cứ; không tự nâng quyền production.



## 6. Thứ tự thử: direct PodIP, ClusterIP, rồi DNS

### 6.1. Ba phép thử tách ba nhóm nguyên nhân

Trong cùng container nguồn và cửa sổ đo:

~~~text
1. GET http://<POD_IP_BACKEND>:8080/
   Cơ sở: pod-to-pod dataplane + policy + listener + HTTP
2. GET http://<CLUSTER_IP>:<SERVICE_PORT>/
   Bổ sung: Service translation/forwarding và endpoint selection
3. GET http://catalog.inventory-prod.svc.cluster.local:<SERVICE_PORT>/
   Bổ sung: name resolution và search domain/resolver policy
~~~

Ở bước 1, **tránh dùng `localhost`** vì nó trỏ network namespace của Pod đang thử. Đường direct PodIP có thể vẫn bị sidecar hoặc mesh intercept; nếu có, ghi rõ, không gọi đó là phép thử bypass hoàn toàn mọi lớp L7.

### 6.2. Đọc cổng thật và endpoint được chọn

Service `port` có thể khác `targetPort` của container. Ví dụ Service TCP/80 forward về backend TCP/8080. Khi thử direct PodIP, dùng **8080**, còn khi thử ClusterIP/DNS, dùng **80**. Nhầm hai cổng tạo `Connection refused` giả và khiến người học quy oan CNI.

Service có thể dùng `sessionAffinity: ClientIP`, `internalTrafficPolicy: Local`, hints/topology awareness hoặc policy của service proxy. Khi cấu hình **Local**, một request tới ClusterIP từ node không có local endpoints có thể **cố ý không được forward** theo contract, trong khi direct PodIP cross-node vẫn được. Điều này không tự chứng minh Pod-to-Pod liên node hỏng.

### 6.3. EndpointSlice không thay cho kiểm chứng route

EndpointSlice chứa endpoint addresses, conditions và port. Nếu một Pod đã bị rút khỏi EndpointSlice vì chưa Ready, Service có thể chọn backend khác; còn direct PodIP vào Pod chưa Ready có thể fail. Để công bằng, trước khi so, đảm bảo cả echo Pods serve **cùng nội dung** và đều Ready, và không test một Pod sắp terminating với một Pod ổn định.

### 6.4. Headless Service

Với `clusterIP: None`, DNS có thể trả Pod IP của endpoints thay vì ClusterIP trung gian. Khi DNS lookup thấy nhiều A/AAAA, phải ghi IP nào ứng dụng chọn. Nếu FQDN trả nhiều PodIPs, một kết quả HTTP success không chứng minh mọi endpoint đều kết nối được.

## 7. Debug từ đúng Pod nguồn, không từ máy quản trị

### 7.1. Ưu tiên phép thử từ network namespace đang lỗi

~~~bash
# Trên client Pod có sẵn wget/curl.
kubectl -n inventory-prod exec api-abc -- \
  wget -qO- -T 5 http://10.244.2.18:8080/

# Nếu image có curl, không suy ra kết quả của kubelet từ curl ở host.
kubectl -n inventory-prod exec api-abc -- \
  curl -sS --connect-timeout 2 --max-time 5 -v http://10.244.2.18:8080/

# Nếu có công cụ đọc route trong image:
kubectl -n inventory-prod exec api-abc -- ip route
~~~

Tên Pod và IP ở trên chỉ là ví dụ. `wget` options khác nhau giữa GNU Wget và BusyBox; trong lab dùng đúng binary và help của image. Không dùng `-k` khi thử HTTPS chỉ để certificate không bị kiểm tra. Một request app có thể đi qua sidecar, còn lệnh `kubectl exec` có thể vẫn chịu interception theo Pod nhưng khác identity/process; ghi rõ điều này.

### 7.2. Image distroless không có shell chưa phải network failure

Image tối giản có thể thiếu `sh`, `curl`, `wget`, `ping` hoặc `ip`. Lỗi `exec: "sh": executable file not found` chỉ cho biết không có executable. Lựa chọn an toàn theo thứ tự:

1. Application telemetry/log với IP/port/timeout/tracing thực.
2. Dùng executable sẵn có của đúng container/Pod nếu không ảnh hưởng tiến trình.
3. Debug Pod riêng trong namespace với labels/SA/policy **tương đương**, nhưng nhận rõ nó không hoàn toàn giống app Pod.
4. Ephemeral debug container được phép gắn vào Pod đang lỗi nếu cluster và RBAC cho phép; nó có thể chia sẻ network namespace của Pod, nhưng tool image, Linux capabilities và process identity khác app. Không mặc định bypass mesh/NetworkPolicy.

**Không** dùng privileged debug Pod hoặc `hostNetwork: true` làm chứng cứ ứng dụng Pod thường, vì như vậy đường đi và quyền truy cập đã khác.

### 7.3. Namespace, label và serviceAccount tác động policy

NetworkPolicy selector thường dựa namespace labels và pod labels. Nếu debug Pod có label `app=debugger` còn app Pod có `app=api`, hai Pod có thể bị áp policy khác nhau dù cùng node. Không kết luận “CNI cho cross-node pass” dựa vào debug Pod bị policy mở trong khi workload thực bị deny.

Để cô lập **node placement**, cần kiểm label/SA, các mesh annotations và policy applicability ở cả hai nguồn. Có thể không tái tạo mọi đặc điểm workload được; lúc đó ghi giới hạn và phối hợp telemetry của Pod thật.

## 8. Lab kiểm soát: bốn Pods trên hai worker nodes

### 8.1. Chuẩn bị và điều kiện

Lab này cần cluster Kubernetes **được cấp quyền tạo namespace/Pods** và tối thiểu hai worker nodes đáp ứng scheduling. Chọn tên node thực từ `kubectl get nodes -o wide`; kiểm `Ready`, taints, resources và NetworkPolicy đang tác động. Chỉ thao tác namespace thử nghiệm; không thay CNI config, cloud firewall hoặc kube-system resources.

Điều kiện cơ sở để so cùng/khác node: namespace lab **không có NetworkPolicy chặn** kết nối test hoặc đã được phê duyệt chính sách cho TCP/8080 giữa bốn Pods. Nếu namespace có policy từ bên ngoài hoặc CNI global policy, cần ghi rõ thay vì cố bypass.

~~~bash
# Trong cluster test được cho phép, không dùng ở production chưa được duyệt.
kubectl create namespace cni-lab008

# Chỉ đọc node names để thay hai giá trị NODE_A, NODE_B trong YAML.
kubectl get nodes -o wide
~~~

Không đổi node labels toàn cluster chỉ để test. Lab dùng `nodeSelector: kubernetes.io/hostname` dựa trên **giá trị label thực** ở node; nếu cluster không có label này, phải chọn một cách pin node được scheduler/policy cho phép, không áp bừa.

### 8.2. Manifest bốn Pods

Tạo tệp manifest **chỉ trong workspace lab của bạn** với nội dung sau. Các chuỗi `NODE_A` và `NODE_B` **phải được thay** bằng giá trị `kubernetes.io/hostname` thực của hai nodes khác nhau trước khi apply. Đây là ví dụ tài liệu, không phải một thao tác đã thực hiện trên cluster.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: src-a
  namespace: cni-lab008
  labels:
    app: tcp-probe
    role: source
spec:
  nodeSelector:
    kubernetes.io/hostname: NODE_A
  containers:
    - name: tools
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
---
apiVersion: v1
kind: Pod
metadata:
  name: src-b
  namespace: cni-lab008
  labels:
    app: tcp-probe
    role: source
spec:
  nodeSelector:
    kubernetes.io/hostname: NODE_B
  containers:
    - name: tools
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
---
apiVersion: v1
kind: Pod
metadata:
  name: echo-a
  namespace: cni-lab008
  labels:
    app: tcp-echo
    role: destination
spec:
  nodeSelector:
    kubernetes.io/hostname: NODE_A
  containers:
    - name: http
      image: busybox:1.36
      command:
        - sh
        - -c
        - |
          mkdir -p /www
          printf 'ok-from-echo\n' > /www/index.html
          exec httpd -f -p 8080 -h /www
      ports:
        - name: http
          containerPort: 8080
          protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: echo-b
  namespace: cni-lab008
  labels:
    app: tcp-echo
    role: destination
spec:
  nodeSelector:
    kubernetes.io/hostname: NODE_B
  containers:
    - name: http
      image: busybox:1.36
      command:
        - sh
        - -c
        - |
          mkdir -p /www
          printf 'ok-from-echo\n' > /www/index.html
          exec httpd -f -p 8080 -h /www
      ports:
        - name: http
          containerPort: 8080
          protocol: TCP
~~~

Vì bốn Pods phục vụ probe đơn giản, test không cần Service/NodePort/LoadBalancer. Dùng BusyBox `httpd`/`wget` trên version image được phép, cân nhắc image registry policy và architecture; nếu pod không start vì image không được pull, đó là **ImagePullBackOff/scheduling**, chưa có dữ liệu CNI.

Không expose host ports, không thay global daemon/CNI và không chạy đo băng thông bão hòa link.

### 8.3. Tạo Pods và kiểm sự thật về placement

~~~bash
kubectl apply -f cni-lab008.yaml
kubectl -n cni-lab008 wait --for=condition=Ready pod/src-a --timeout=120s
kubectl -n cni-lab008 wait --for=condition=Ready pod/src-b --timeout=120s
kubectl -n cni-lab008 wait --for=condition=Ready pod/echo-a --timeout=120s
kubectl -n cni-lab008 wait --for=condition=Ready pod/echo-b --timeout=120s

kubectl -n cni-lab008 get pods -o wide
~~~

Nếu Pod Pending, xem `kubectl describe pod` và events để xác định node selector, taints, quota, image pull hoặc admission policy. **Không xóa taint/relax cluster policy** chỉ để ép lab chạy. Nếu không đạt hai nodes khác nhau, không gọi các phép thử tiếp theo là cross-node.

### 8.4. Lấy Pod IP không hardcode

~~~bash
kubectl -n cni-lab008 get pod echo-a -o jsonpath='{.status.podIP}{"\n"}'
kubectl -n cni-lab008 get pod echo-b -o jsonpath='{.status.podIP}{"\n"}'

kubectl -n cni-lab008 get pod src-a -o jsonpath='{.spec.nodeName}{"\n"}'
kubectl -n cni-lab008 get pod src-b -o jsonpath='{.spec.nodeName}{"\n"}'
~~~

Ghi `IP_ECHO_A` và `IP_ECHO_B` theo output **trong lần lab này**. Sau recreate các IP có thể đổi; đừng copy địa chỉ của lần thực hành trước.

## 9. Thực hiện ma trận lab và đọc kết quả

### 9.1. Các phép thử direct IP, timeout ngắn

Dùng `wget` bên trong hai client Pods với IP thực thu ở bước 8.4:

~~~bash
# src-a -> echo-a (same-node A)
kubectl -n cni-lab008 exec src-a -- \
  wget -qO- -T 5 http://IP_ECHO_A:8080/

# src-a -> echo-b (cross-node A -> B)
kubectl -n cni-lab008 exec src-a -- \
  wget -qO- -T 5 http://IP_ECHO_B:8080/

# src-b -> echo-b (same-node B)
kubectl -n cni-lab008 exec src-b -- \
  wget -qO- -T 5 http://IP_ECHO_B:8080/

# src-b -> echo-a (cross-node B -> A)
kubectl -n cni-lab008 exec src-b -- \
  wget -qO- -T 5 http://IP_ECHO_A:8080/
~~~

`IP_ECHO_A`/`IP_ECHO_B` là placeholders cần đổi thành IPv4 literal thực. Với IPv6 URL, dùng cú pháp địa chỉ trong ngoặc vuông và bảo đảm BusyBox version hỗ trợ. Không tự gán một IP cho hai Pods.

### 9.2. Lưu ma trận có bằng chứng

~~~text
Test time UTC | Source Pod/Node | Target Pod/Node | Target IP | TCP/HTTP result
09:00:00      | src-a/A         | echo-a/A         | IP_A      | 200 body ok
09:00:05      | src-a/A         | echo-b/B         | IP_B      | timeout
09:00:10      | src-b/B         | echo-b/B         | IP_B      | 200 body ok
09:00:15      | src-b/B         | echo-a/A         | IP_A      | timeout
~~~

Bảng trên **giả lập một sự cố**, không phải kết quả thực tế của lab. Để loại trừ lỗi một lần do startup hay network transient, thử số lần đủ nhỏ theo permission (ví dụ 3 lần mỗi ô), log exit code, stderr và latency; không tạo một vòng lặp kết nối vô hạn. Nếu một request fail vì HTTP 404 nhưng TCP/HTTP response đến, phải ghi khác với TCP timeout.

### 9.3. Dọn đúng resource thử nghiệm

~~~bash
# Chỉ xóa đúng objects trong namespace lab.
kubectl delete -f cni-lab008.yaml

# Chỉ xóa namespace lab sau khi chắc không chứa resources khác.
kubectl delete namespace cni-lab008
~~~

Không dùng lệnh xóa toàn Pods theo label ở `kube-system` hoặc production. Nếu namespace lab có resources người khác tạo, không xóa namespace chưa được phê duyệt. Không thêm `--force --grace-period=0` khi không có lý do và quyền.

## 10. Đọc lỗi TCP/HTTP theo tầng

| Triệu chứng | Bằng chứng đã có | Việc cần xác minh |
| --- | --- | --- |
| DNS NXDOMAIN/timeout | Chưa có địa chỉ hợp lệ từ lookup | CoreDNS/search/policy DNS, không gắn ngay CNI |
| No route to host / network unreachable | Network stack không có route hữu dụng hoặc nhận unreachable | Pod routes, node routes, IPv4/IPv6, ICMP/host policy |
| TCP `Connection refused` | Peer/middlebox đã từ chối TCP (thường RST) | Pod listener bind, container port, firewall REJECT |
| TCP `i/o timeout` | Kết nối không hoàn tất trước deadline | SYN/SYN-ACK, drop đi/về, MTU, conntrack |
| TCP connected, TLS alert/cert error | Transport đã đến một TLS endpoint | SNI/cert/trust/ALPN/mTLS, service mesh |
| HTTP 404/403 | Có HTTP responder, có thể sai route/ACL | Host/path, policy L7, app logs |
| HTTP 502/503/504 | Proxy/upstream/health có lỗi hoặc không khả dụng | Chọn endpoint, backend logs, Service/L7 routing |
| gRPC deadline/status != 0 | RPC thất bại theo semantics gRPC | HTTP/2 ALPN, trailers, backend, deadline |

Khi HTTP GET trả 200, ta có bằng chứng **end-to-end app path cho request đó**; vẫn không chứng minh traffic khác, TCP ports khác, IP family khác hoặc hoạt động ở tải cao đều bình thường.



## 11. NetworkPolicy: kiểm đúng ingress và egress ở từng Pod

### 11.1. Policy chọn identity, không trực tiếp chọn node

NetworkPolicy chuẩn của Kubernetes áp cho Pods theo `podSelector`, `namespaceSelector`, port và hướng ingress/egress. Khi source hoặc destination được policy chọn, một flow cần được phép bởi các chính sách có hiệu lực ở phía **source egress** và **destination ingress**. Một rule ingress allow ở backend không tự mở egress bị deny ở client.

Các CNI khác nhau có thể thêm global/clusterwide policies, host endpoints và L7/FQDN rules. Không nhìn `kubectl get networkpolicies` rỗng rồi tuyên bố cluster không có chính sách mạng: còn default policies ở namespace khác, plugin-specific policies, mesh và cloud firewall.

### 11.2. Mẫu ingress policy để đọc

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-http-probe
  namespace: cni-lab008
spec:
  podSelector:
    matchLabels:
      app: tcp-echo
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: tcp-probe
      ports:
        - protocol: TCP
          port: 8080
~~~

Đây là **mẫu học tập**, không phải cấu hình đã được áp. `from.podSelector` ở đây chọn Pod thuộc **cùng namespace**; để chỉ định namespace khác phải cấu hình selector phù hợp. NetworkPolicy enforcement phụ thuộc networking provider; nếu CNI không hỗ trợ, object tồn tại chưa đủ chứng minh dataplane thật đang thực thi.

### 11.3. Vì sao same-node PASS/cross-node FAIL vẫn có thể do policy?

Kubernetes NetworkPolicy chuẩn không dùng node name làm tiêu chí allow/deny. Tuy nhiên các Pods ở hai nodes có thể khác labels/namespace/sidecar, CNI agent trên một node bị mất policy sync, hoặc host/cloud policies dựa node subnet gây khác biệt. Với plugin mở rộng, node/host policies có semantics khác chuẩn.

Đối chứng cần:

- Labels/namespace/serviceAccount của hai source Pods và hai dest Pods có tương đương không?
- Namespace có default deny ingress/egress hay policy đặc thù không?
- Có policy global, host endpoint, service mesh identity hoặc mTLS ngoài NetworkPolicy không?
- Flow verdict/drop reason trong CNI agent logs đúng source/destination/port/time là gì?
- Nếu qua Service, source IP/identity sau SNAT có khác direct PodIP không?

**Không xóa NetworkPolicy hoặc chạy debug Pod privileged** để bắt cross-node pass nếu chưa được phê duyệt, vì như vậy có thể mở quyền truy cập vào database hoặc secrets.

## 12. Underlay và overlay: hiểu gói inner/outer

### 12.1. CNI có nhiều kiểu triển khai

| Kiểu | Cross-node path điển hình | Đọc bằng chứng ở đâu |
| --- | --- | --- |
| Native/direct routing | Underlay route/VPC tới Pod IP hoặc PodCIDR | Route/BGP/VPC, node uplinks, ACL |
| VXLAN/Geneve overlay | Inner PodIP packet bọc trong UDP tunnel giữa node IPs | CNI tunnel state, underlay UDP, MTU |
| IP-in-IP | Gói IP trong outer IP | Route, IP protocol firewall, MTU |
| Cloud-native VPC IP | Pod IP được cấp/route theo VPC/ENI/subnet | VPC route/security groups, IPAM, node interface |
| eBPF dataplane | Forward/policy/service maps ở kernel hooks | Agent maps/counters, route và policy telemetry |
| Hybrid | Có thể dùng direct cùng vùng và tunnel xuyên subnet | Placement node/subnet/AZ và mode thực |

Không mặc định mọi network dùng VXLAN/UDP 4789 hoặc Geneve/UDP 6081 dù đây là cổng thường gặp trong một số cấu hình. Port và encapsulation mode phải được kiểm tra trên **CNI deployment thực**, không suy từ tên plugin hay một biểu đồ.

### 12.2. Packet đi qua hai nodes

~~~mermaid
sequenceDiagram
  participant P as Pod src-a
  participant A as Node A dataplane
  participant U as Underlay/VPC
  participant B as Node B dataplane
  participant Q as Pod echo-b
  P->>A: TCP SYN inner PodIP->PodIP
  A->>U: Routable packet hoặc outer tunnel
  U->>B: Node-to-node transit
  B->>Q: Deliver TCP SYN
  Q-->>B: TCP SYN-ACK
  B-->>U: Reverse transit
  U-->>A: Return packet
  A-->>P: SYN-ACK
~~~

Local same-node traffic có thể **không dùng node-to-node underlay**, do đó SG/NACL/route/tunnel giữa nodes hỏng sẽ chỉ hiện ở cross-node. Tuy nhiên local path vẫn có network policies/conntrack.

### 12.3. PodCIDR và node routes

Ví dụ giả định:

~~~text
worker-a NodeIP: 192.0.2.11
worker-b NodeIP: 192.0.2.12
PodCIDR A: 10.244.1.0/24
PodCIDR B: 10.244.2.0/24
src-a PodIP: 10.244.1.12
echo-b PodIP: 10.244.2.18
~~~

Với native routing, cần route hữu dụng từ node A tới PodCIDR B và chiều ngược. Route có thể nằm ở kernel, policy routing, BGP, cloud VPC hoặc eBPF, **không nhất thiết có một static host route trong output `ip route`**.

Chỉ đọc trên node khi có quyền:

~~~bash
ip -4 route
ip -6 route
ip route get 10.244.2.18
ip rule show
ip -d link show
ip -s link show
~~~

`ip route get` ở host namespace có thể không phản ánh toàn bộ route của traffic Pod khi dùng policy routing/eBPF/VRF. Đừng thêm route thủ công vào production chỉ để test trước khi biết plugin quản lý routing.

### 12.4. Cross-AZ và subnet boundary

Nếu same-node và cross-node cùng AZ pass, nhưng cross-AZ fail, cần kiểm underlay route, cloud ACL/security groups, MTU/VPN, node subnet policy, overlay tunnel/firewall và BGP peers tương ứng. Không gắn nhãn lỗi AZ chỉ từ một cặp Pods: thử nhiều cặp có cùng endpoint/labels và đo source/dest traffic theo từng subnet.

## 13. MTU/PMTUD: gói nhỏ thành công, tải lớn timeout

### 13.1. Encapsulation tiêu tốn MTU

Outer tunnel headers cần thêm bytes, nên MTU có thể phải giảm từ underlay. Không áp một giá trị như `1450` cho mọi plugin: overhead tùy VXLAN/Geneve/IPIP, IPv4/IPv6, encryption/VLAN và features.

Một dấu hiệu:

~~~text
Pod-to-Pod TCP SYN: PASS
GET /health nhỏ: PASS
Transfer payload lớn: retransmission/timeout
Same-node payload lớn: PASS
Cross-node qua tunnel: FAIL
~~~

Tình huống này gợi ý PMTU black hole, overlay MTU mismatch, fragment drop hoặc receiver/app behavior dưới payload lớn. Cần thử có kiểm soát và nhìn packet/ICMP, không gọi là lỗi DNS.

### 13.2. PMTUD dùng ICMP/ICMPv6 quan trọng

Ở IPv4, ICMP Fragmentation Needed có thể được dùng để báo packet DF quá lớn; với IPv6, ICMPv6 Packet Too Big là thiết yếu cho PMTUD. Một firewall chặn những thông điệp cần thiết có thể làm **TCP handshake nhỏ hoạt động nhưng data lớn bị treo**.

Trong lab đã được phép, khi image/tool hỗ trợ:

~~~bash
# Linux ICMP Echo, -s là payload chứ không phải cả IP packet.
ping -c 3 -M do -s 1300 192.0.2.12

ip link show
ip route get 10.244.2.18
~~~

Đừng dùng ping thành công để bảo đảm TCP MSS/data path thành công; ICMP policy có thể khác. `ping -M` là cú pháp Linux iputils, không áp nguyên xi cho BusyBox/Windows. Với IPv6 phải tính headers và route family tương ứng.

### 13.3. Cẩn trọng NIC offload và capture

TSO/GSO/GRO/LRO và checksum offload có thể khiến PCAP ở host hiển thị skb lớn hơn wire MTU hoặc checksum chưa hoàn tất. Trước khi quy MTU sai, so capture ở source/destination/underlay, CNI MTU config, SYN MSS và PMTU error packets. Không tắt offload hoặc hạ MTU toàn node khi chưa có evidence/rollback.

## 14. Node firewall, cloud ACL và return route

### 14.1. Policy nhìn inner IP hay outer node IP?

Khi cross-node dùng overlay, firewall underlay có thể chỉ thấy **outer node IP/UDP tunnel**. Khi direct routing, firewall có thể thấy **Pod IP**. Một security group rule cho TCP/8080 tới PodIP không nhất thiết cho phép tunnel UDP giữa node IPs, và ngược lại. Cần xác minh packet shape thực ở điểm enforcement.

NACL stateless, security groups stateful, host iptables/nftables hoặc plugin eBPF policies có semantics khác. Đừng mở all/any để “test” mà chưa xác định port/protocol/addresses thực và blast radius.

### 14.2. SYN đi được nhưng SYN-ACK không về

~~~text
Pod src-a: gửi SYN tới Pod echo-b
Node A uplink: outer packet rời node
Node B: nhận SYN trong Pod echo-b
Pod echo-b: phát SYN-ACK
Node A/source: không thấy SYN-ACK trả về
~~~

Khả năng ưu tiên là **return route/firewall state/asymmetric routing** hoặc capture thiếu packet, không phải listener bị tắt nếu echo-b đã trả SYN-ACK. Chỉ quy lỗi firewall F khi có matched drop verdict/flow logs và tuple mapping.

### 14.3. Reverse-path filtering

Linux `rp_filter` có thể drop source packets khi route ngược không khớp interface incoming, đặc biệt với asymmetric routing, tunnels và multi-homed nodes. Đọc read-only nếu được phép:

~~~bash
sysctl net.ipv4.conf.all.rp_filter
sysctl net.ipv4.conf.default.rp_filter
~~~

Giá trị ở từng interface và cách tính effective setting cũng quan trọng; đối chiếu interface thực, ingress/egress route, kernel logs và CNI mode. **Không** đặt `rp_filter=0` toàn node theo phỏng đoán: thay đổi security posture có thể che vấn đề route thật.

### 14.4. TCP hai hướng khác packet one-way

Một phép thử A→B thành công đòi SYN đi A→B và SYN-ACK B→A, trong khi B→A tạo kết nối với **source/destination roles và 5-tuple khác**. A→B fail, B→A pass có thể do policy source/dest port, conntrack state, identity hoặc path asymmetry, không tự chứng minh link vật lý chỉ hỏng một hướng.



## 15. Conntrack, NAT và state ở node

### 15.1. PodIP và ClusterIP có thể đi qua state khác nhau

Gọi **direct PodIP** không đi bước Service backend selection thông thường, nhưng vẫn có thể qua conntrack, NAT, policy hooks, proxy hoặc eBPF tùy CNI và kiến trúc. Khi gọi ClusterIP, dataplane có thể chọn endpoint, dịch địa chỉ và lưu trạng thái flow theo cách phù hợp với kube-proxy/eBPF implementation.

Nếu một node có conntrack table quá tải, stale translation hoặc eBPF CT map pressure, một số kết nối mới có thể timeout nhưng kết nối cũ vẫn chạy. **Không khẳng định mọi plugin CNI dùng Linux nf_conntrack theo cùng cách**, vì có những dataplanes lưu state trong eBPF maps hoặc hệ riêng.

### 15.2. Tín hiệu gợi ý state exhaustion

- New TCP connections thất bại tăng theo tải trong khi existing connections ít bị ảnh hưởng.
- Node A bị nhiều hơn node B, có pressure/drop counters tại Node A.
- Các triệu chứng xuất hiện khi rolling deploy, connection churn hoặc SNAT port exhaustion.
- Agent/kernel logs có thông báo về conntrack table full, map allocation errors hoặc flow invalid.
- Direct PodIP pass nhưng ServiceIP fail ở một node, trong khi endpoint thật healthy.

Các dấu hiệu phải được ghép **cùng cửa sổ UTC, node, 5-tuple và loại dataplane**. Không thực hiện `conntrack -F`, xóa eBPF maps hoặc restart toàn CNI/kube-proxy trên production để “reset trạng thái”; những hành động đó có thể cắt hàng nghìn connections.

### 15.3. Service SNAT và reverse routing

Một flow qua Service có thể thay source/destination theo internal/externalTrafficPolicy, masquerading, node locality và implementation. Destination Pod thấy source IP khác có thể áp policy, auth hoặc app allowlist khác so với direct PodIP. Khi so direct và Service, ghi cả original và translated tuples ở từng điểm đo. Không gán sai lỗi "CNI cross-node" nếu thực tế request bị policy dựa source IP sau SNAT.

## 16. Kube-proxy, eBPF và trường hợp chỉ Service thất bại

### 16.1. Ba câu hỏi riêng

1. **Direct PodIP tới endpoint cụ thể** từ source Pod đó có thành công không?
2. **ClusterIP:servicePort** có thành công và chọn đúng backend/targetPort không?
3. **Service DNS name** có phân giải thành địa chỉ dự kiến và gọi đúng Service không?

Kết quả giúp tách nguyên nhân:

| PodIP | ClusterIP | DNS name | Ưu tiên |
| --- | --- | --- | --- |
| Pass | Pass | Fail | Resolver/CoreDNS/search/NetworkPolicy DNS |
| Pass | Fail | Fail | Service translation, endpoints, clusterIP route, kube-proxy/eBPF |
| Fail | Pass | Pass | Service có thể chọn backend khác khỏe; kiểm endpoint thật |
| Pass | Pass | Pass | Test hiện tại khỏe; kiểm workload/latency/timing đặc thù |
| Fail cross-node | Fail khi chọn remote | Có thể Service path đến Pod remote hỏng; cần xác định backend |

### 16.2. Kube-proxy không phải lúc nào cũng chạy

Kube-proxy có thể dùng các dataplane modes khác nhau tùy phiên bản/cấu hình; một số Kubernetes deployments thay thế nó bằng eBPF Service load balancing. **Không tìm chain KUBE-SVC trong iptables rồi kết luận kube-proxy/CNI chết** nếu cluster không dùng iptables mode.

Kiểm implementation thực, endpoint selection, NAT/CT counters và errors theo vendor support. Cần có đủ quyền mới đọc node-level tables/maps. Không chỉnh mode kube-proxy/eBPF ở production như phép thử ban đầu.

### 16.3. Locality và topology policies

`internalTrafficPolicy: Local` có thể giới hạn Service traffic đến node-local endpoints. Nếu node A không có local backend, Service requests từ A có thể fail theo thiết kế dù direct PodIP tới node B vẫn pass. Topology-aware routing, traffic distribution, session affinity hoặc mesh có thể ưu tiên/bám một endpoint làm phép thử Service **không ngẫu nhiên**.

Kiểm `Service.spec`, EndpointSlice hints/conditions và actual selected endpoint; không dùng thành công của `curl ClusterIP` để nói PodIP ở tất cả nodes đều tốt.

### 16.4. Hairpin, NodePort và LoadBalancer không phải direct PodIP

Một Pod gọi Service trỏ tới chính nó có thể đi đường hairpin/NAT; gọi NodePort/LoadBalancer đi qua host/ingress path khác với direct PodIP. Tình huống cùng node fail nhưng cross-node pass có thể là lỗi hairpin/Service policy, không phải đường CNI inter-node khỏe toàn diện.

## 17. CNI agent health, routes và control-plane convergence

### 17.1. Agent Ready không đồng nghĩa dataplane đủ đường

Nhiều CNI cài per-node agents dạng DaemonSet. Các Pod agents `Running/Ready` nhưng control-plane routes, tunnel peer, BGP state, policy programs hoặc IPAM mappings vẫn có thể thiếu hay lỗi đồng bộ; dataplane có thể tiếp tục forward một số flows khi agent tạm down.

Nếu RBAC cho phép, các lệnh chỉ đọc:

~~~bash
kubectl get pods -n kube-system -o wide
kubectl get daemonsets -n kube-system
kubectl get events -n kube-system --sort-by=.lastTimestamp
~~~

**Không mặc định mọi CNI nằm ở kube-system**, hoặc Pod agent tên cố định. Đọc thông tin deployment thật đã được phê duyệt; so log/counters trên **node lỗi và node đối chứng** trong cùng thời gian. Không tự restart DaemonSet.

### 17.2. Những nhóm lỗi CNI đáng tìm

| Thành phần | Dấu hiệu khả dĩ | Cách kiểm chứng có giới hạn |
| --- | --- | --- |
| Pod attachment/IPAM | Pod chưa có IP, sandbox creation errors | Pod events, CNI/runtime agent logs |
| Host route/BGP | Node A thiếu route tới remote PodCIDR | Routing table/BGP status và underlay path |
| Overlay tunnel | Outer packets drop/misroute, tunnel endpoint stale | Vantage uplink hai nodes, tunnel counters |
| Policy enforcement | Matching deny verdict hoặc policy map thiếu | CNI policy monitor với flow tuple/time |
| eBPF map/program | Map pressure, lookup failure, program load error | Vendor monitor/status, kernel logs |
| Host interface/NIC | RX/TX drops, MTU mismatch, link errors | NIC and qdisc counters, controlled PCAP |
| Encryption | Tunnel/WireGuard/IPsec peer mismatch/handshake errors | Plugin-specific peer state/logs, có quyền |

Tên công cụ/số liệu phụ thuộc plugin (Calico/Cilium/Flannel/Antrea/OVN-Kubernetes/cloud-native CNI v.v.). Đừng áp lệnh `calicoctl` lên Cilium hoặc ngược lại mà chưa xác minh plugin. Lệnh chẩn đoán vendor-specific có thể yêu cầu quyền đặc biệt; giữ bảo mật cluster và chỉ đọc khi chưa có change approval.

### 17.3. Node readiness và sandbox

Node Ready cho biết nhóm kiểm tra node-level, **không phải synthetic test PodIP giữa mọi node**. Nếu kubelet báo sandbox creation fail hoặc CNI ADD timeout, Pod chưa có địa chỉ usable; không tính nó là mẫu cross-node TCP fail. Ghi scheduling/Pod phases và network initialization trước.

## 18. Packet capture theo điểm đo, không chỉ trên một interface

### 18.1. Các vantage cần thiết

~~~mermaid
flowchart LR
  S["Source Pod namespace"] --> A["Node A local dataplane"]
  A --> U["Node A uplink / underlay"]
  U --> V["Node B uplink / underlay"]
  V --> B["Node B local dataplane"]
  B --> D["Destination Pod namespace"]
~~~

Chọn điểm đo theo giả thuyết:

- **Source Pod:** đã có TCP SYN từ đúng process và IP/port chưa?
- **Node A egress:** packet có được route/encapsulate rời node chưa?
- **Node B ingress:** đúng inner/outer packet tới node B chưa?
- **Destination Pod:** SYN có vào namespace và listener có trả SYN-ACK/RST không?
- **Reverse:** SYN-ACK đã quay lại qua các điểm theo thứ tự nào?

Một packet không xuất hiện ở `eth0` không đủ chứng minh không tới node: plugin có thể dùng interface khác, overlay decapsulation, SR-IOV, XDP/eBPF redirect hoặc capture hardware-offload stage mà tool không thấy. Phải xác định dataplane thật.

### 18.2. Capture filters có giới hạn

Ví dụ **chỉ đọc packets ở lab được cấp quyền**, yêu cầu host/netns capture privileges:

~~~bash
# Quan sát inner TCP/8080 nếu vantage có thấy Pod packets.
tcpdump -ni any 'host 10.244.1.12 and host 10.244.2.18 and tcp port 8080'

# Quan sát giữa hai node IPs ở uplink, không giả định inner TCP hiện trực tiếp.
tcpdump -ni eth0 'host 192.0.2.11 and host 192.0.2.12'
~~~

Địa chỉ/interface là ví dụ. Với VXLAN/Geneve, eth0 có thể thấy **outer UDP tunnel** chứ không thấy inner TCP; với native routing có thể thấy Pod IP trực tiếp. Không filter chỉ `tcp port 8080` ở uplink rồi kết luận không có flow nếu thực tế nó đã được encapsulate.

### 18.3. Hai trace giúp phân biệt chặng lỗi

**Trace giả định 1:**

~~~text
Source Pod: gửi SYN tới remote PodIP
Node A uplink: outer tunnel packet rời Node A
Node B uplink: không thấy outer packet phù hợp
Destination Pod: không thấy SYN
~~~

Gợi ý underlay path/ACL/tunnel drop **hoặc capture thiếu**. Cần flow logs/matched firewall verdict và xác minh interface/time, không quy ngay Node B application.

**Trace giả định 2:**

~~~text
Destination Pod: thấy SYN, trả SYN-ACK
Node B: thấy return packet rời node
Source Pod: không nhận SYN-ACK, retransmit SYN
~~~

Ưu tiên reverse path/conntrack/asymmetric routing hoặc capture completeness. Nếu destination đã gửi SYN-ACK, việc mở thêm listener không giải quyết lỗi. Với Service/NAT, phải ghép 5-tuples trước/sau translation, không so raw IP thiếu context.

### 18.4. Timestamp, checksum và quyền dữ liệu

Hai PCAP có clock offset không thể dùng timestamp trừ thô để tính one-way delay chính xác; cần NTP/PTP evidence hoặc dùng RTT tại cùng điểm đo. TSO/GSO/GRO/checksum offload làm host PCAP có thể khác wire packets. PCAP chứa Pod addresses, metadata, tokens hoặc cleartext; chỉ capture flow cần thiết, lưu/chia sẻ theo chính sách nội bộ.

## 19. DNS, IP family và application-level path

### 19.1. DNS success không chứng minh remote Pod reachable

Một Pod gọi `catalog.namespace.svc.cluster.local` có thể nhận ClusterIP/EndpointIPs dù route/NetworkPolicy cross-node sai. Thử DNS riêng (nếu có tool) rồi thử direct PodIP:

~~~bash
# Trong client Pod đã có nslookup, nếu cluster namespace DNS policy cho phép.
kubectl -n inventory-prod exec api-abc -- \
  nslookup catalog.inventory-prod.svc.cluster.local

# Sau đó thử PodIP đích với đúng port, không phụ thuộc DNS.
kubectl -n inventory-prod exec api-abc -- \
  wget -qO- -T 5 http://10.244.2.18:8080/
~~~

Nếu DNS fail nhưng direct PodIP pass, nghi DNS/Service discovery path; nếu DNS pass nhưng direct PodIP cross-node fail, nghi dataplane/route/policy/target listener hơn. **`nslookup` image không tồn tại không phải chứng cứ DNS lỗi**.

### 19.2. Dual-stack và IPv4/IPv6 phân biệt

Pod có thể có IPv4/IPv6 địa chỉ trong cluster dual-stack; routes và NetworkPolicies/host firewall cho từng family có thể khác. Nếu gọi FQDN chọn AAAA và fail nhưng direct IPv4 pass, không gộp thành một lỗi IPv4 CNI. Test A và AAAA/PodIPs riêng, kiểm source family và dest listener/route phù hợp. Với IPv6 PMTUD, đừng chặn mọi ICMPv6 vì Packet Too Big và Neighbor Discovery có vai trò thiết yếu.

### 19.3. Service mesh và TLS/mTLS

Có sidecar/ambient mesh thì HTTP/gRPC có thể bị policy identity, mTLS, L7 routes, SNI/ALPN và retry/timeout tại proxy. TCP direct PodIP từ debug Pod khác identity có thể pass nhưng app với mTLS fail. Phải ghép proxy logs/traces/identity policies theo đường thật, không tắt mesh để đánh giá mặc định CNI.

### 19.4. HTTP 503/502 không tương đương DNS timeout

Nếu nhận HTTP 503 từ proxy với request ID, một responder L7 đã hoạt động. CNI cross-node có thể là nguyên nhân upstream connect fail ở leg proxy→backend, nhưng cần **thử PodIP từ proxy/source thực**, xem selected backend/Node, TCP outcome và HTTP logs. Không khẳng định mọi 503 là networking.

## 20. Latency và hiệu năng: PASS có thể không đủ

### 20.1. Same-node nhanh hơn cross-node là bình thường ở một mức độ

Path qua node-to-node underlay/tunnel có thể thêm hops, encapsulation, firewall và queue, nên RTT khác nhau là tự nhiên. **Một chênh lệch vài ms không tự là CNI lỗi**; cần baseline SLO, network topology, tải, packet loss và mức độ ảnh hưởng ứng dụng.

### 20.2. Phép đo cùng thời điểm

~~~text
Source   Target  Relation   TCP connect  HTTP total   HTTP result
src-a    echo-a  local A    2 ms         5 ms         200
src-a    echo-b  cross A-B  14 ms        25 ms        200
src-b    echo-b  local B    3 ms         6 ms         200
src-b    echo-a  cross B-A  15 ms        26 ms        200
~~~

Đây là số liệu giả định. So 1 request local lúc node nhàn và 1 request remote khi node quá tải không có ý nghĩa. Cần nhiều samples trong giới hạn phép thử, p50/p95, retrans/queue/CPU và app server time. Một HTTP 200 sau 10 s có thể vi phạm SLO dù transport cuối cùng thành công.

### 20.3. Tránh iperf tải lớn khi chưa có quyền

Bài này nhằm khoanh vùng connectivity, không cần saturate cross-node bandwidth bằng `iperf3` trên production. Nếu kiểm throughput/MTU cần lab/rate cap/canary và network owner approval; ghi CPU/host resource, pod resource limits, CNI encapsulation overhead và packet drop counters.



## 21. Những sai lầm dễ tạo kết luận giả về CNI

### 21.1. Dùng Service để xác định same-node

Nếu source gọi `http://catalog:8080`, Service có thể đưa tới một trong nhiều endpoints. Nếu không biết endpoint nào được chọn, không thể gắn một sample là same-node hay cross-node chỉ dựa trên việc service có một Pod cùng node. **Kết luận cần direct PodIP test hoặc selected endpoint trong trace.**

### 21.2. Dùng debug Pod có chính sách khác

Debug Pod ở namespace `default`, có labels/mTLS khác hoặc sử dụng `hostNetwork: true` có thể có path/policy khác app Pod đang lỗi. Một phép `curl` từ debug Pod pass chỉ chứng minh kết nối từ **debug Pod đó**, không chứng minh app không bị NetworkPolicy hay mesh.

### 21.3. Chỉ thử TCP/80 trong khi app dùng UDP/53 hoặc gRPC/8443

Các protocol/port có chính sách và xử lý khác nhau. Nếu giao thức thật là gRPC trên TLS/HTTP2, GET plain HTTP/8080 không phải kiểm tra tương đương. Nếu lỗi là DNS UDP/53, TCP/443 pass không chứng minh DNS route. Chọn **cùng protocol/port** cho baseline; thêm ICMP/UDP/health tests chỉ như phép đối chứng riêng.

### 21.4. Không chờ Pod Ready hoặc chọn đúng node

Pod Pending do taints/quota/ImagePullBackOff/volume issues không phải TCP CNI failure. Một Pod vừa reschedule có node/IP mới, nên trước mỗi lượt thử cần đọc `spec.nodeName` và `status.podIP`; nếu không, sample không còn đại diện same-node/cross-node mong muốn.

### 21.5. Đo một chiều rồi quy node B không nhận traffic

Source TCP timeout có thể là SYN-ACK bị mất trên đường về. Packet capture ở source không cho biết server có nhận SYN không; cần destination evidence và node uplink flows. Tránh các tuyên bố “firewall node B drop” khi chưa có matched log.

### 21.6. Nhìn riêng CNI DaemonSet Ready

Agent Ready không chứng minh route/BGP/tunnel map hoàn chỉnh. Node Ready cũng không test mọi PodIP cross-node. So agent logs/metrics/routes và actual traffic ở node đang lỗi với node đối chứng theo cùng UTC.

### 21.7. Xóa toàn policy/conntrack để thử

Các lệnh flush state, restart network agents, tắt kube-proxy, đổi MTU hoặc mở all ports có thể làm gián đoạn cluster và che nguyên nhân. Chỉ thay đổi **nhỏ nhất, có thể rollback**, sau khi đã lưu packet/log evidence và được owner duyệt.

## 22. Quy trình điều tra từ triệu chứng đến kết luận

### Bước 1 — Chốt error class và phạm vi

Ghi request/client error nguyên văn, source Pod/node, target Pod/IP/Service, namespace, port, TCP/UDP/TLS/HTTP, UTC và số replicas/worker nodes bị ảnh hưởng. Phân biệt DNS fail, TCP refused, TCP timeout, TLS error và L7 HTTP 503; chúng không chỉ về cùng một lớp.

### Bước 2 — Chốt topology CNI

Xác minh networking implementation, network mode, node subnet/AZ, PodCIDRs, network policies, service proxy (kube-proxy hay eBPF), overlay/direct-routing, encryption và mesh interception. Không suy từ tên plugin một config default chưa được kiểm chứng.

### Bước 3 — Chọn một target PodIP đúng, Ready

Lấy `spec.nodeName`/`status.podIP`/readiness của backend từ API và đối chiếu EndpointSlice. Nếu app gọi qua Service, xác định backend được chọn hoặc dùng direct PodIP để bỏ biến này.

### Bước 4 — Thiết kế ma trận 2×2

Từ nguồn A/B thử đích A/B, cùng namespace/labels/port/protocol/IP family và gần thời gian. Nếu có policy chặn hợp lệ, test expected-deny phải được ghi là **PASS policy**, không đổ lỗi CNI.

### Bước 5 — Phân tích TCP và L7

Với mỗi ô: DNS nếu dùng, source PodIP, target PodIP, attempt duration, SYN/SYN-ACK/RST, HTTP status/payload hoặc grpc-status. TCP connected không chứng minh business result; no reply không tự là route missing.

### Bước 6 — Phân biệt PodIP, ClusterIP và DNS

Nếu direct PodIP fail cross-node, điều tra dataplane/policy/route. Nếu direct pass nhưng ClusterIP fail, kiểm Service endpoint selection/translation. Nếu ClusterIP pass nhưng DNS fail, kiểm CoreDNS/resolver/NetworkPolicy tới DNS. Với mesh/sidecar, xác minh path thực.

### Bước 7 — Khoanh vùng node và chiều

So A→B và B→A, thêm một Pod khác trên node B nếu có đủ quyền. Ghi node-level NIC/qdisc, underlay flow, tunnel or route, host firewall, conntrack map pressure. Bằng chứng phải cùng flow và UTC.

### Bước 8 — Chọn packet capture vantage

Đặt điểm đo tối thiểu Pod source → Node A egress → Node B ingress → Pod destination và đường ngược nếu cần. Overlay capture phải phân biệt outer NodeIP/tunnel traffic với inner PodIP/TCP. Đừng coi không thấy TCP/8080 ở physical uplink là drop nếu packets bị encapsulate.

### Bước 9 — Xác minh policy và CNI state

Đọc ingress/egress NetworkPolicies, plugin-specific global rules, cloud SG/NACL, CNI agent/BGP/tunnel logs, MTU/PMTUD, rp_filter và conntrack telemetry. Chỉ gọi một thành phần là root cause khi có matched packet path/deny/error hoặc phép đối chứng đáng tin.

### Bước 10 — Sửa hẹp và hậu kiểm

Thay đúng route/ACL, node peer, MTU, policy, Service configuration hoặc application readiness theo bằng chứng; có canary, stop criteria, rollback và negative controls. Nghiệm thu **cả bốn ô 2×2**, Service/DNS, TLS/HTTP/gRPC thật và traffic ngoài phạm vi không bị mở quyền.

## 23. Ma trận khoanh vùng nhanh

| Same-node | Cross-node | Direct PodIP | Service/DNS | Hướng ưu tiên |
| --- | --- | --- | --- | --- |
| Pass | Fail 2 chiều | Remote fail | Có thể fail | Inter-node route/tunnel/underlay/host firewall/policy |
| Pass | Fail A→B | Pod B fail từ A | Không quyết định | Node B ingress, reverse route, source identity, ACL |
| Pass | Pass | All pass | ClusterIP fail | Service proxy, EndpointSlices, port/targetPort, affinity |
| Pass | Pass | All pass | DNS fail | CoreDNS/resolver/NetworkPolicy DNS/search domain |
| Pass | Fail khi gửi payload lớn | SYN/GET nhỏ pass | Tùy | MTU/PMTUD, encapsulation, ICMP/ICMPv6 filtering |
| Fail một destination | Fail tới cùng destination | PodIP dest fail | Service có thể pass qua Pod khác | App health/listener/policy của destination |
| Fail một source | Fail từ cùng source | Source failure | Tùy | Source Pod route/egress label/mesh/node dataplane |
| Từng lúc fail | Chỉ khi tải cao | New flows fail | Nhiều kiểu | Conntrack/map pressure, drops, queues, resource |
| Same fail | Cross pass | Local path fail | Tùy | Local forwarding/hairpin/host policy/Service selection |
| Pass | Pass | TCP/HTTP pass | gRPC fails | TLS/ALPN, mesh auth, stream/backends, L7 |
| Pass within AZ | Fail cross-AZ | Remote zones fail | Tùy | Cloud underlay, SG/NACL, subnet route, tunnel peer |
| Không đủ dữ liệu | Không rõ | Pod chưa có IP/Ready | — | Scheduling/CNI ADD/init, chưa phải phép thử transport |

**Cảnh báo:** bảng này gợi ý **thứ tự kiểm chứng**, không là hệ thống quy kết lỗi. Từng mẫu có thể xuất hiện vì nhiều nguyên nhân đồng thời; kết luận cần packet/log/policy data khớp.

## 24. Tình huống A — Hai local paths khỏe, cross-node tunnel bị chặn

**Bối cảnh giả định:** hai worker nodes A/B trong một VPC, CNI dùng overlay tunneling. Lab direct TCP/8080:

~~~text
src-a -> echo-a (A-local) : 200
src-b -> echo-b (B-local) : 200
src-a -> echo-b (A->B)    : timeout
src-b -> echo-a (B->A)    : timeout
~~~

**Dữ liệu thu thêm:**

~~~text
Node A: source SYN rời Pod, outer tunnel packet rời uplink A
Node B: không thấy outer tunnel packet đến từ A
Node B: tương tự B->A cũng không đến Node A
Matched cloud flow log: node subnet ACL DENY cho tunnel traffic
CNI config: overlay protocol/port đã được xác minh từ deployment
~~~

**Phân tích:** same-node không cần đoạn node-to-node underlay đó, nên local success và remote fail phù hợp với tunnel/underlay bị chặn. Matched cloud deny trên đúng outer node IP/protocol/port là chứng cứ giúp quy vị trí, mạnh hơn chỉ thấy TCP timeout.

**Không nên làm:** mở `0.0.0.0/0` mọi cổng giữa toàn VPC hoặc đổi overlay mode trong giờ production. Cũng không kết luận port UDP/4789 khi plugin thực dùng mode/cổng khác.

**Cách sửa có kiểm soát:** owner mạng/CNI điều chỉnh đúng node-to-node policy cho overlay traffic được thiết kế, theo node subnet/security group và change process. **Hậu kiểm:** bốn ô direct PodIP pass, Service/DNS hoạt động, negative controls ngoài node group vẫn deny và tunnel/packet-drop counters ổn định.

## 25. Tình huống B — Route tới PodCIDR node B bị thiếu

**Bối cảnh giả định:** cluster dùng native routing, node B vừa gia nhập node pool mới. App direct PodIP trên cùng node thành công; A→B remote fails. Cloud route table/BGP chưa có tuyến đúng tới PodCIDR B.

~~~text
Node A: PodCIDR A = 10.244.1.0/24
Node B: PodCIDR B = 10.244.2.0/24
Source Pod A: 10.244.1.12
Destination Pod B: 10.244.2.18
Routing evidence: không có đường usable tới 10.244.2.0/24
CNI agent: peer/route programming error vào cùng thời gian
~~~

**Phân tích:** direct-routing implementation đòi underlay/host routing chuyển traffic PodCIDR B tới Node B và return route về PodCIDR A. Không đủ chỉ thấy `kubectl get nodes` Ready; Pod workloads có thể local hoạt động trong khi route advertisement chưa converge.

**Đối chứng:** so route table/control-plane peers ở node khỏe và node lỗi, packet egress với đúng dst PodIP, network flow logs. Nếu node A không biết route mà Node B có, lỗi có thể bất đối xứng.

**Sửa:** khôi phục route/BGP/VPC mapping theo mô hình CNI được triển khai. Không tự `ip route add` thủ công lâu dài nếu CNI quản lý routing. **Hậu kiểm:** A→B/B→A TCP/HTTP đúng, route persistence qua node reboot và negative routes không bị mở.

## 26. Tình huống C — Pod A và B khác policy identity, không phải lỗi tunnel

**Bối cảnh giả định:** source Pod `src-a` có label `role=api`, `src-b` có `role=debug`; destination NetworkPolicy chỉ allow `role=debug` ở namespace đó. Debug Pod ở node B gọi tới echo-b pass, app Pod node A gọi đến echo-b fail. Người vận hành cho rằng cross-node CNI hỏng.

**Bằng chứng:**

~~~text
src-a label role=api; node A; TCP->echo-b timeout
src-b label role=debug; node B; TCP->echo-b pass
Policy ingress matchLabels role=debug, port 8080
CNI policy verdict đúng 5-tuple src-a -> echo-b: DENY
~~~

**Phân tích:** hai nguồn **không tương đương** về labels nên không phải phép đối chứng node hợp lệ. NetworkPolicy áp theo identity, không trực tiếp theo vị trí node. Matched deny chỉ ra policy là nguyên nhân gần nhất.

**Cách kiểm:** dùng nguồn cùng identity/namespace ở cả hai nodes trong lab được phép hoặc đối chiếu policy selector/app logs, không bỏ policy. Nếu app `role=api` thật sự phải truy cập backend, cần owner/security duyệt ingress/egress allow cho đúng identity/port.

**Hậu kiểm:** app có quyền kết nối trên các nodes, debug/unapproved Pods vẫn bị deny như thiết kế; CNI tunneling không bị thay đổi.

## 27. Tình huống D — SYN nhỏ pass, tải lớn qua overlay bị PMTU black hole

**Bối cảnh giả định:** cross-node TCP connect và GET health 100 bytes đều thành công, nhưng upload vài MiB bị treo; same-node upload lớn bình thường. Underlay MTU, tunnel overhead và ICMP policy vừa thay sau nâng cấp.

~~~text
Direct TCP connect A->B: success
Small HTTP GET A->B: HTTP 200
Large payload A->B: retransmissions / stall
Local A->A large payload: success
Node/tunnel MTU: không tương thích trong cấu hình thực
ICMP PMTU errors: có thể bị chặn trên path
~~~

**Phân tích:** đây không là lỗi DNS, và chỉ nói TCP/8080 open không đủ. Outer encapsulation cần MTU phù hợp; chặn ICMP Fragmentation Needed/Packet Too Big có thể làm PMTUD không hoạt động. Cũng phải loại trừ application payload limits hoặc TLS/HTTP timeouts bằng logs.

**Phép kiểm:** đo Pod/netdev MTU, SYN MSS, tunnel overhead, size-dependent failures, capture packets và PMTU messages ở cả ends; xét NIC offload trước khi đọc kích thước frame.

**Sửa:** điều chỉnh MTU/PMTUD/ICMP policy hoặc tunnel config **theo triển khai cụ thể** với canary và rollback, không hạ toàn node MTU xuống một con số đoán. **Hậu kiểm:** small/large transfers, cùng-node/khác-node, TCP retries, p95 và IPv4/IPv6 đều phù hợp.



## 28. Tình huống E — SYN-ACK bị chặn trên đường về

**Bối cảnh giả định:** Pod trên node A gọi Pod trên node B qua TCP/8080, kết nối timeout. Trên node B, app log cho thấy SYN đã tới listener; node B phát SYN-ACK. Node A không nhận SYN-ACK do return path/firewall state bất đối xứng.

~~~text
Node A Pod src-a: SYN src=10.244.1.12:53000 -> 10.244.2.18:8080
Node A egress: SYN đã rời node qua underlay/tunnel
Node B ingress: SYN tới
Pod echo-b: SYN tới; TCP stack trả SYN-ACK
Node B egress: SYN-ACK rời node
Node A ingress: không thấy SYN-ACK tương ứng
Matched flow log: return packet DROP/out-of-state tại một ACL
~~~

**Phân tích:** chỉ từ source timeout dễ nhầm là Node B không nhận request. Nhưng capture ở destination chứng minh SYN đã tới và stack phản hồi. Matched drop ở return path là bằng chứng hẹp để xác định điểm lỗi; không suy mọi flow B→A đều fail vì B→A TCP mới có source port/identity/state khác.

**Kiểm tra:** source/dest 5-tuples trước/sau NAT, node IPs nếu tunnel, route đi-về, cloud stateful/stateless filters, rp_filter và clock synchronization. Nếu flow log không khớp 5-tuple, giữ giả thuyết mở.

**Khắc phục:** sửa đúng return route/stateful inspection/ACL theo policy được phê duyệt, **không** mở any/any và không chỉnh listener vốn đang hoạt động. **Hậu kiểm:** SYN/SYN-ACK/ACK đủ trên cả hai hướng ma trận, HTTP 200 từ đúng Pod source và ngoài phạm vi vẫn deny.

## 29. Tình huống F — Service có internalTrafficPolicy Local

**Bối cảnh giả định:** Node A không có Pod backend cho Service `catalog`; Node B có một backend. Namespace có Service:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: inventory-prod
spec:
  selector:
    app: catalog
  ports:
    - name: http
      port: 80
      targetPort: 8080
  internalTrafficPolicy: Local
~~~

**Quan sát:**

~~~text
Từ Pod ở node A:
  GET http://10.244.2.18:8080/     -> 200 (direct PodIP cross-node)
  GET http://CATALOG_CLUSTER_IP:80/ -> fail/no local endpoints

Từ Pod ở node B:
  GET http://CATALOG_CLUSTER_IP:80/ -> 200 (local backend)
~~~

**Phân tích:** Pod-to-Pod cross-node **đang hoạt động**. Đường ClusterIP trên node A không chọn endpoint node B vì Service có local traffic policy. Đây là hành vi theo cấu hình locality, **không phải chứng cứ CNI inter-node lỗi**. Kết quả thực phụ thuộc implementation và EndpointSlice conditions, nên cần đọc spec và endpoints thay vì đoán.

**Kiểm chứng:** đối chiếu Service YAML, ready endpoints/nodes, source node, direct PodIP, ClusterIP và logs của service proxy/eBPF. Không vội đổi CNI MTU/underlay khi PodIP đã pass.

**Thay đổi:** nếu yêu cầu nghiệp vụ cần truy cập backend cross-node, owner xem xét `internalTrafficPolicy: Cluster` hoặc bố trí backend local theo architecture. Mọi thay đổi có thể ảnh hưởng latency/traffic locality; cần canary/rollback. **Hậu kiểm:** Service đúng SLO và chính sách, direct PodIP vẫn khỏe.

## 30. Tình huống G — Conntrack/eBPF state pressure chỉ trên một node

**Bối cảnh giả định:** trên worker A nhiều jobs tạo TCP connections liên tục. Pod clients trên A thỉnh thoảng timeout khi kết nối mới tới remote Pods; clients trên B ổn định. Established gRPC streams phần lớn vẫn sống.

~~~text
A-local tests: phần lớn PASS nhưng có spike
A->B new TCP: intermittent timeout khi connection churn cao
B->A new TCP: ổn định hơn
Node A telemetry: conntrack/map allocation pressure, drops
App errors: tập trung ở new connections, không tập trung streams cũ
~~~

**Phân tích:** pressure ở per-node state có thể gây lỗi mới kết nối khi network path về cơ bản còn hoạt động. Nhưng phải xem **implementation**: Linux nf_conntrack metrics không đại diện mọi eBPF CT maps, và drop counters cần khớp load/UTC. Không tự kết luận node A có lỗi chỉ từ `kubectl get nodes` Ready.

**Đối chứng:** test cùng IP/port/protocol từ clients ở A và B, lấy node counters, flow logs và retransmission timeline; so khi load nhẹ và tải cao trong giới hạn an toàn. Đo Service và direct PodIP riêng vì Service translation có thể dùng trạng thái khác.

**Khắc phục:** xác định nguồn connection churn/limits, leak, policy/NAT và capacity của đúng dataplane. Thay đổi per-node/rollout có phê duyệt, không flush conntrack hoặc eBPF maps toàn cluster. **Hậu kiểm:** new connection failure rate giảm, established sessions không bị cắt, CPU/memory/latency và negative controls không regression.

## 31. Tình huống H — CNI agent hoặc route peer trên một node chưa hội tụ

**Bối cảnh giả định:** Node B vừa được thay mới sau auto-scaling; Pod `echo-b` đã Ready, same-node clients trên B gọi echo-b tốt. Pod trên A gọi echo-b lại timeout, trong khi cross-node tới các nodes khác vẫn pass.

~~~text
Node B recently joined cluster
echo-b PodIP assigned, application listens TCP/8080
src-b@B -> echo-b@B: 200
src-a@A -> echo-b@B: timeout
src-a@A -> echo-c@C: 200
CNI agent/route telemetry: B peer/tunnel/prefix chưa cập nhật hoặc lỗi
Node-level route/flow evidence: packet từ A chưa được deliver tới B Pod
~~~

**Phân tích:** lỗi gắn với Node B và thời điểm gia nhập, không phải toàn bộ cross-node fabric. Có thể là route/BGP chưa hội tụ, tunnel endpoint cũ, cloud IPAM/network attachment, policy map hoặc host firewall trên node mới. Tuy nhiên phải loại trừ readiness và security group/node pool mismatch.

**Kiểm tra:** `kubectl get pod -o wide`/Pod UID, CNI agent logs trên B, peer/route/tunnel state của A/B, node subnet/AZ và packet path. So với node C là **negative control hữu ích** nhưng không thay source/dest consistency.

**Sửa:** dùng quy trình vận hành CNI/cloud node lifecycle được phê duyệt để phục hồi peer/routing/config trên node cụ thể, không restart toàn bộ DaemonSet và không xóa PodCIDR assignments thủ công. **Hậu kiểm:** A→B/B→A, other-node cross traffic, Service DNS và Pod lifecycle sau một lần tạo mới đều đạt mục tiêu.



## 32. Bài tập tự kiểm tra và đáp án

### Bài 1 — Same-node có nghĩa cùng namespace mạng không?

Hai Pods ở cùng node, Pod A gọi `localhost:8080` để truy cập Pod B. Phép thử có đại diện Pod-to-Pod networking không?

**Đáp án:** Không. Hai Pods thường có network namespaces riêng dù cùng node; `localhost` trỏ về Pod A. Muốn thử phải gọi **PodIP của B** và đúng port. Ngoại lệ chia sẻ namespace trong cùng Pod hoặc một số hostNetwork modes phải được ghi rõ.

### Bài 2 — Vì sao không dùng chỉ một cặp Pods?

Một source Pod trên A gọi một backend trên B timeout, còn source A gọi một backend khác trên A thành công. Có đủ kết luận CNI cross-node lỗi không?

**Đáp án:** Chưa. Hai backend có thể khác readiness, labels, port, namespace hoặc policy. Cần ma trận 2×2 với nguồn/đích tương đương và đúng PodIP; so cả A→B, B→A.

### Bài 3 — Four-cell matrix

`src-a→echo-a` và `src-b→echo-b` đều HTTP 200; `src-a→echo-b` và `src-b→echo-a` đều timeout. Nêu ba nhóm cần điều tra trước.

**Đáp án:** Underlay/tunnel hoặc direct PodCIDR routing giữa nodes; host/cloud firewall/ACL hoặc network policy enforcement theo node; MTU/PMTU/conntrack/CNI agent state. Đây mới là hướng nghi vấn, chưa phải kết luận.

### Bài 4 — A→B fail, B→A pass

Có thể khẳng định link vật lý chỉ hỏng chiều A→B không?

**Đáp án:** Không. Mỗi TCP connect cần packet hai chiều và có **client/server roles, source port và policy identity khác nhau**. Phải trace SYN/SYN-ACK, NAT, ingress/egress policies, return route và conntrack.

### Bài 5 — Mọi nguồn đều fail tới echo-b

Khi cả `src-a` và `src-b` gọi echo-b fail nhưng echo-a pass, nguyên nhân ưu tiên có thể là gì?

**Đáp án:** Health/listener/port của echo-b, ingress policy theo destination label hoặc dataplane Node B. Kiểm Pod status/readiness, listener và capture vào Pod B trước khi gọi là lỗi toàn cluster.

### Bài 6 — Chỉ một source fail

`src-a` gọi tất cả targets fail, `src-b` gọi mọi targets pass. Có nên xem route/policy của source trước không?

**Đáp án:** Có. Source Pod CNI attachment, source namespace/labels/egress policy, sidecar/mTLS và Node A dataplane cần được kiểm. Không kết luận cả B nodes lỗi.

### Bài 7 — Direct PodIP pass, ClusterIP fail

Với cùng source và một Pod backend healthy, direct PodIP HTTP 200 nhưng Service ClusterIP fail. Ưu tiên kiểm gì?

**Đáp án:** Service port/targetPort, selector/EndpointSlice, endpoint readiness, locality/affinity, kube-proxy hoặc eBPF Service LB/conntrack; DNS chưa phải nghi vấn chính khi test dùng ClusterIP literal.

### Bài 8 — ClusterIP pass, FQDN fail

Đặt giả thuyết ở đâu?

**Đáp án:** Resolver/CoreDNS, search suffix, namespace, DNS policy UDP/TCP 53, DNS cache hoặc IP được chọn. So `nslookup` từ source Pod và ClusterIP literal; không mặc định underlay cross-node hỏng.

### Bài 9 — PodIP chỉ khác node khi gọi qua Service?

Một Service có backend ở cả A và B. Client A gọi Service ba lần đều thành công. Đã chứng minh cross-node path tới B khỏe chưa?

**Đáp án:** Chưa. Service có thể chọn endpoint A do session affinity, topology hints hoặc internalTrafficPolicy. Cần direct PodIP B hoặc evidence selected endpoint B.

### Bài 10 — InternalTrafficPolicy Local

Node A không có backend local. `internalTrafficPolicy: Local`; direct PodIP tới Pod B pass nhưng ClusterIP từ A fail. Đây có phải CNI lỗi?

**Đáp án:** Có thể là hành vi Service locality đúng cấu hình, không phải dataplane PodIP cross-node. Đọc Service spec và EndpointSlices; chỉ đổi policy nếu nghiệp vụ yêu cầu routing cross-node và có approval.

### Bài 11 — NetworkPolicy ingress/egress

Ingress allow TCP/8080 từ source được chọn, nhưng source có egress default deny. Có đảm bảo connect pass không?

**Đáp án:** Không. Phải có quyền ở cả source egress và destination ingress nếu hai chiều bị policy chọn. NetworkPolicy chuẩn phụ thuộc CNI hỗ trợ enforcement; còn global/host policies ngoài API chuẩn.

### Bài 12 — Node placement là gì?

Trong `kubectl get pod -o yaml`, trường nào biểu diễn node được chỉ định và trường nào biểu diễn IP Pod?

**Đáp án:** `spec.nodeName` và `status.podIP` (cùng `status.podIPs` khi có nhiều IP). Kết hợp Pod UID/readiness để không dùng thông tin Pod cũ sau recreate.

### Bài 13 — Node Ready có bảo đảm networking không?

`kubectl get nodes` hiển thị cả hai Ready. Có đủ để bỏ kiểm CNI tunnel route không?

**Đáp án:** Không. Readiness của node không phải synthetic probe tới mọi PodIP; CNI peer, BGP routes, policy maps và underlay có thể lỗi riêng.

### Bài 14 — Pod chưa Ready và chưa có IP

Một Pod Pending do ImagePullBackOff hoặc sandbox creation fail, chưa có usable PodIP. Có phải cross-node TCP timeout không?

**Đáp án:** Chưa phải phép thử transport hợp lệ. Điều tra scheduling/image/network setup events trước, không ghi nó là một ô 2×2 fail.

### Bài 15 — Debug Pod có cùng node là đủ không?

Debug Pod gắn node A có `hostNetwork: true`, còn ứng dụng dùng Pod network thường. Debug Pod connect B được, có chứng minh app CNI path A→B khỏe không?

**Đáp án:** Chưa. HostNetwork có route/policy/namespace khác. Dùng đúng app Pod hoặc debug Pod/policy identity tương đương, ghi rõ giới hạn.

### Bài 16 — VXLAN và TCP/8080 trên uplink

Pod A→B qua VXLAN tunnel. `tcpdump -ni eth0 'tcp port 8080'` không thấy packet. Có thể kết luận flow không rời A không?

**Đáp án:** Không. Uplink có thể thấy **outer UDP tunnel packets**, inner TCP/8080 được encapsulate. Phải xác định mode/port/vantage và đối chiếu Pod namespace/decapsulated captures.

### Bài 17 — Direct routing thiếu route

Node A không có usable route tới PodCIDR B trong native routing. Same-node pass, cross-node fail. Phép kiểm cần gì?

**Đáp án:** Node routing/BGP/VPC route, return route ở B, node uplink packets và CNI agent logs; chỉ thêm host route thủ công nếu quy trình đã xác nhận CNI chủ quản/rollback.

### Bài 18 — TCP handshake pass nhưng payload lớn fail

Nêu hai giả thuyết đáng thử trước khi chỉnh DNS.

**Đáp án:** MTU/PMTUD black hole do encapsulation/tunnel và ICMP/ICMPv6 errors bị chặn; thêm khả năng app/TLS payload limits hoặc server processing. Đo SYN MSS, interface MTU, large packet/retransmission và PMTU packets từ đúng path.

### Bài 19 — MTU 1450 có luôn đúng không?

Trong mọi CNI overlay, có thể đặt Pod MTU=1450 mà không kiểm underlay không?

**Đáp án:** Không. Overhead phụ thuộc plugin/encapsulation/options/encryption/IPv4/v6, underlay MTU và NIC features. Cần tính và đo theo implementation thật; thay đổi hẹp với hậu kiểm.

### Bài 20 — rp_filter

Source SYN tới Node B nhưng không tới Pod B; node multi-homed/asymmetric routing. Vì sao cần xét `rp_filter`?

**Đáp án:** Reverse-path filtering có thể drop packet nếu reverse route tới source không hợp lệ theo interface/mode. Cần ingress capture, route, policy routing, kernel drops và effective sysctl; không tắt `rp_filter` toàn host theo đoán.

### Bài 21 — Conntrack pressure

New TCP connects fail dưới tải cao, existing gRPC streams phần lớn chạy; một node có map drops. Có thể là gì?

**Đáp án:** State/conntrack/eBPF map pressure, SNAT port exhaustion hoặc churn; nhưng phải ghép counters với timeline/flow. Không flush toàn CT tables/maps và không kết luận chắc khi thiếu dữ liệu.

### Bài 22 — TLS alert sau TCP

Cross-node TCP handshake có đủ nhưng gRPC fail do mTLS identity. Có nên sửa route CNI?

**Đáp án:** Chưa. Transport đã tới TLS peer; cần SNI/cert/trust/mesh identity, ALPN HTTP/2, grpc-status/logs. Chỉ điều tra CNI nếu packet evidence riêng hỗ trợ.

### Bài 23 — HTTP 503 từ Service

Service ClusterIP trả HTTP 503, direct PodIP của một backend trả 200. Có thể nguyên nhân là gì?

**Đáp án:** Service chọn backend khác unhealthy, proxy/mesh có no healthy upstream, selector/endpoint mismatch hoặc ứng dụng trả 503. Kiểm selected endpoint, EndpointSlice/targetPort và request ID; không gán cho CoreDNS/route khi chưa có trace.

### Bài 24 — CNI DaemonSet Ready

CNI agent Pods Running/Ready, cross-node tunnel mất peer. Có mâu thuẫn không?

**Đáp án:** Không. Agent container có thể healthy theo probe nhưng route/tunnel/policy map chưa hội tụ. Kiểm dataplane metrics và peer/route state thực, không chỉ Pod phase.

### Bài 25 — Cross-AZ fail nhưng cross-node cùng AZ pass

Ưu tiên quan sát gì?

**Đáp án:** Underlay route, VPC SG/NACL, node subnet policies, tunnel/encryption peer, MTU khác giữa zones và CNI route advertisement. Đảm bảo samples đủ nodes/Pods cùng labels trước khi quy AZ failure.

### Bài 26 — Source Pod HTTP 200 nhưng p99 tăng

Same-node p95=5 ms, cross-node p95=250 ms khi backup load tăng. Có nên kết luận CNI drop packet không?

**Đáp án:** Chưa. Có thể queueing/bufferbloat, policy inspection, CPU, proxy/server wait, bandwidth hoặc retransmission. Đo RTT/tail latency, qdisc/NIC drops, TCP state và app timing cùng tải/endpoint.

### Bài 27 — ICMP ping fail, TCP/HTTP pass

Nếu ping cross-node fail nhưng HTTP/8080 cross-node trả 200 thì cần thay CNI không?

**Đáp án:** Không theo bằng chứng đó. ICMP có thể bị filter/rate limit. Kiểm connectivity bằng **giao thức ứng dụng**; không dùng ICMP như điều kiện bắt buộc cho HTTP.

### Bài 28 — DNS phân giải khác IPv4/IPv6

FQDN backend có A/AAAA, IPv4 direct pass, IPv6 fail. Có thể gộp thành lỗi DNS không?

**Đáp án:** Không. DNS trả địa chỉ vẫn có thể đúng trong khi IPv6 route/NetworkPolicy/listener/PMTUD fail. Test family/selected PodIP riêng, xem source IPv6 và backend binding.

### Bài 29 — Packet capture chỉ một chiều

Source PCAP thấy ba SYN retransmissions; không có server capture. Có chắc packet bị drop ở firewall Node B không?

**Đáp án:** Chưa. Packet có thể mất ở Node A, underlay, Node B hoặc return SYN-ACK mất; cũng có thể capture thiếu. Cần source/Node A/Node B/destination vantages và matched flow logs.

### Bài 30 — Quyết định sửa hẹp

Bốn ô 2×2 pass sau một thay đổi node firewall, nhưng Service DNS vẫn fail. Có nên tuyên bố vụ việc kết thúc?

**Đáp án:** Chưa nếu business flow dùng DNS. Hậu kiểm Service ClusterIP, DNS, selected endpoint, TLS/HTTP/gRPC SLO, negative controls và traffic khác. Ghi riêng thành công PodIP cross-node và lỗi còn lại ở DNS/Service.



## 33. Mẫu biên bản điều tra same-node và cross-node

Mẫu dưới đây giúp tránh báo cáo kiểu “Pod ở cùng node ping được, khác node ping không được, vậy CNI hỏng” khi chưa xác định actual endpoint, NetworkPolicy và packet path.

~~~text
INCIDENT:
Ticket / owner / UTC window / mức ảnh hưởng / SLO:
Lỗi nguyên văn, tần suất, thời gian tái hiện:
Cluster context / namespace / Kubernetes version:
Application request, method/path, TCP/UDP/TLS/HTTP/gRPC:
Tại sao nghi same-node vs cross-node? Baseline nào?
Recent changes: Node rotation, CNI upgrade, MTU, route, policy, AZ:

SOURCE:
Source Pod name + UID + image/version + readiness:
Source namespace/labels/serviceAccount/mesh:
Source spec.nodeName, status.podIP/podIPs:
Source network namespace, route/interface (nếu có):
Source app actual URL, selected IP, port, timeout:
Source identity/egress policy, NAT/SNAT nếu có:

DESTINATION:
Destination Pod name + UID + image/version + readiness:
Destination namespace/labels/serviceAccount/mesh:
Destination spec.nodeName, PodIP, listener bind:
Actual container port/protocol, app/health status:
NetworkPolicy ingress/host/global policy applicable:
Nếu dùng Service: ClusterIP, port, targetPort, internalTrafficPolicy:
EndpointSlice addresses/conditions, actual selected endpoint:

CNI / NODE CONTEXT:
CNI provider/version/dataplane mode, native routing hay tunnel:
Service forwarding kube-proxy/eBPF, policy engine:
Node A/B addresses, subnet/AZ, PodCIDRs:
Route/overlay/tunnel peer, encryption và underlay path:
Firewall/SG/NACL/host policy ở cả chiều đi-về:
Pod/underlay MTU, PMTU/ICMPv6, NIC/offload:
Conntrack/eBPF state/queue counters, CNI agent logs:
Pod sandbox events, node readiness, recent node lifecycle:

CONTROLLED MATRIX (direct PodIP, cùng protocol/port):
A src-a -> echo-a A : UTC / srcPodIP / dstPodIP / result:
A src-a -> echo-b B : UTC / srcPodIP / dstPodIP / result:
B src-b -> echo-b B : UTC / srcPodIP / dstPodIP / result:
B src-b -> echo-a A : UTC / srcPodIP / dstPodIP / result:
Số lần thử, timeout, protocol family, payload size:
Source labels/identity and target readiness có thực sự tương đương?
Có PodIP direct comparison tách khỏi Service không?
Có xác định correct endpoint khi thử qua ClusterIP không?

LAYER RESULTS:
Direct PodIP TCP/SYN/SYN-ACK/RST:
Direct PodIP HTTP/gRPC status và request ID:
Service ClusterIP result, selected endpoint, affinity:
DNS query/response/name/selected A/AAAA:
TLS SNI/certificate/ALPN nếu dùng:
Cross-node vs same-node latency p50/p95/error rate:
Có NetworkPolicy deny verdicts theo 5-tuple/UTC không?

PACKET PATH EVIDENCE:
Source Pod capture: frame/UTC/5-tuple:
Node A local/uplink: inner/outer packet, interface:
Underlay/cloud flow logs: route/allow/deny:
Node B uplink/local: ingress/decapsulation:
Destination Pod capture: SYN seen, ACK/RST sent:
Return SYN-ACK path, reverse route/rp_filter:
NAT/Service translation mapping, clock offset, capture drops:
Underlay tunnel port/protocol đã xác minh, không đoán mặc định:
Missing vantage hoặc uncertainty:

HYPOTHESES / CHANGE:
Điểm thất bại đầu tiên theo evidence:
Giả thuyết ưu tiên và giả thuyết đã loại trừ:
Matched CNI/underlay/policy/firewall error evidence:
Đã phân biệt DNS, Service, Pod path và app chưa?
Owner/security approval, scope tối thiểu, blast radius:
Canary workload/node, stop criteria, rollback:
Negative controls (ngoài nguồn/port/network vẫn deny):

POST-CHANGE:
Ma trận 2×2 cùng source/target/protocol/time/load:
Direct PodIP + ClusterIP + DNS tests:
TLS/HTTP/gRPC business result và SLO:
Node-to-node tunnel/routes, policy verdict/drop counters:
MTU large payload, IPv4/IPv6 nếu liên quan:
No regression on other namespaces/services/flow types:
Follow-up time window, ownership, outstanding unknowns:
~~~

### 33.1. Ví dụ nhận định chưa đủ

“`src-a` gọi `echo-b` timeout, còn gọi `echo-a` thành công. Vì cùng node được nhưng khác node lỗi nên phải restart CNI DaemonSet.”

**Thiếu:** chưa có B→A test, chưa xác minh PodIP/Node/Ready, labels/policy, Service selected endpoint, TCP SYN path hay log CNI. Restart CNI là thay đổi không được biện minh bởi chứng cứ.

### 33.2. Ví dụ nhận định có căn cứ

“Trong cửa sổ 09:00–09:10 UTC, four-cell matrix direct PodIP TCP/8080 có kết quả: A→A và B→B HTTP 200; A→B và B→A TCP timeout. Cả bốn Pods cùng image/labels/serviceAccount, Ready và đúng nodes; source Pod captures phát SYN, node uplinks quan sát outer tunnel packets rời node; cloud flow logs ghi matched DENY đúng outer node IP/UDP tunnel protocol/port trong cả hai chiều. Kết quả ủng hộ lỗi policy underlay giữa node subnets, không phải CoreDNS hoặc backend listener. Thay đổi đề xuất: bổ sung đúng allow rule node-to-node tunnel theo owner/security, kiểm negative controls và kiểm lại 2×2, ClusterIP, DNS, HTTP health.”

Phát biểu này **chỉ hợp lệ nếu có log/capture thực** với cùng 5-tuple/UTC/vantage. Nếu chưa có matched verdict, phải dùng “nghi ngờ” thay vì “đã chứng minh”.

## 34. Checklist nghiệm thu

- [ ] Đã xác nhận đúng **cluster context**, namespace, Node/POD placement và ứng dụng/đích thực.
- [ ] Ghi Pod UID, PodIP/IP family, `spec.nodeName`, labels/serviceAccount, readiness và timestamp.
- [ ] Tách **same-node** khỏi **same Pod/network namespace**; không thử Pod khác bằng `localhost`.
- [ ] Đã giữ tương đương source/destination image, port, protocol, policy identity, test window và payload.
- [ ] Có ma trận direct PodIP **A→A, A→B, B→B, B→A**, không chỉ một pair.
- [ ] Có đủ bằng chứng Pod không reschedule/recreate trong lúc test; IP không stale.
- [ ] Chỉ đánh giá cross-node trên hai nodes khác nhau đã xác minh bằng API.
- [ ] Phân biệt lỗi DNS, Service translation, PodIP dataplane, TCP, TLS và HTTP/gRPC.
- [ ] Nếu dùng Service, đã kiểm `port`/`targetPort`, EndpointSlice, readiness, session affinity, traffic policy.
- [ ] Không gán vị trí node của một Service request nếu actual selected endpoint chưa được xác định.
- [ ] Kiểm đúng mode kube-proxy/eBPF, không giả định iptables chains luôn có.
- [ ] Hiểu direct PodIP không tự bypass mọi NetworkPolicy/sidecar/conntrack.
- [ ] Đã đọc ingress ở destination **và** egress ở source, plugin-specific/global/host policies nếu có.
- [ ] Debug Pod có network identity/policy đủ tương đương hoặc đã ghi khác biệt.
- [ ] Đã xác minh CNI implementation: native routing/overlay/VPC/eBPF, không đoán VXLAN mặc định.
- [ ] Đã kiểm underlay node IP, tunnel port/protocol, PodCIDR routes/peers và return path khi cross-node fail.
- [ ] Có xét firewall SG/NACL/host firewall theo inner/outer packet và source/dest được translated.
- [ ] Với A→B timeout, đã xem SYN tới destination và SYN-ACK về trước khi quy lỗi chiều đi.
- [ ] Đã kiểm MTU/PMTUD, SYN MSS và ICMP/ICMPv6 khi small payload pass nhưng large payload fail.
- [ ] Đã xét CNI agent/control-plane convergence, Node readiness không thay cho dataplane test.
- [ ] Đã xét conntrack/eBPF map pressure và connection churn khi lỗi tăng dưới tải.
- [ ] Có PCAP/log ở đúng vantages và hiểu encapsulation; không nhìn mỗi `eth0 tcp port 8080` là đủ.
- [ ] Đã đánh giá capture gaps/offload, NAT mapping, clocks trước khi khẳng định packet drop.
- [ ] Không dùng ping/traceroute ICMP làm bằng chứng duy nhất cho TCP/8080 hoặc gRPC.
- [ ] Không nhầm TCP connected với TLS/HTTP/Business success; có app status và request ID.
- [ ] Nếu Pod không Ready/Pending, đã tách scheduling/image/CNI ADD issue khỏi transport test.
- [ ] Không dùng lệnh destructive như flush conntrack, prune CNI, restart DaemonSet hoặc mở any/any chỉ để dò.
- [ ] Mọi thay đổi có approval, blast radius, canary, stop criteria và rollback.
- [ ] Positive tests đạt trên **đúng nguồn–đích–node–protocol**; negative controls vẫn giữ network segmentation.
- [ ] Hậu kiểm cả direct PodIP, ClusterIP, DNS, TLS/HTTP/gRPC, latency/error rate và các workloads liên quan.
- [ ] Biên bản phân biệt rõ **điều quan sát được, điều suy ra có điều kiện và điều chưa chứng minh**.

**Nguyên tắc cốt lõi:** **Muốn khoanh vùng CNI, hãy thay vị trí node một cách có kiểm soát, không thay đồng thời cả DNS, Service endpoint và ứng dụng.** Xác minh node/PodIP thật, thử bốn hướng direct Pod-to-Pod với cùng protocol/port, sau đó đối chiếu Service/DNS và phân tích SYN/SYN-ACK cùng logs theo đường Pod nguồn → node A → underlay/tunnel → node B → Pod đích → đường về. Same-node PASS/cross-node FAIL là một **giả thuyết định hướng điều tra**, chỉ có packet/counter/policy evidence và hậu kiểm nghiệp vụ mới đủ nâng thành kết luận nguyên nhân, thay vì chỉnh CNI/firewall theo phỏng đoán.

