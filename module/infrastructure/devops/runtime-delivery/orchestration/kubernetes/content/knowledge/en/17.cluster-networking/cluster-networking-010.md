# Trách nhiệm của CNI, DNS, chính sách mạng và công cụ quan sát đường truyền

> **Chương: Mạng trong cụm.** Bài học thuộc mô-đun `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`: nắm cơ chế điều phối Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload trên cluster theo **trạng thái mong muốn** và nguyên tắc vận hành an toàn. Trọng tâm là **phân định trách nhiệm** giữa kết nối mạng Pod, phân giải tên, cho phép/chặn luồng traffic, và quan sát nguyên nhân lỗi. Đúng một tầng không đồng nghĩa toàn bộ đường truyền đã hoạt động.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **CNI/IPAM và dataplane mạng** cấp và kết nối Pod IP, chuyển traffic cùng node/khác node, đồng thời phân biệt chức năng này với Service load balancing.
2. Mô tả **DNS của cluster**, CoreDNS và dịch vụ `kube-dns` thường gặp; phân biệt lỗi phân giải tên với lỗi TCP/UDP/HTTP.
3. Giải thích **NetworkPolicy** được Kubernetes API mô tả nhưng cần CNI/dataplane hỗ trợ mới thực thi được; đọc chính xác `podSelector`, `namespaceSelector`, `ingress`, `egress`, protocol và port.
4. Hiểu các điểm dễ nhầm: **DNS không phải quyền truy cập**, **RBAC không thay NetworkPolicy**, `kubectl port-forward` không kiểm tra trọn đường Service, và không phải CNI nào cũng cung cấp cùng bộ công cụ giám sát.
5. Sử dụng một quy trình chẩn đoán từ **Pod/Node → DNS → Service/EndpointSlice → policy → TCP/HTTP → CNI/dataplane** với bằng chứng cụ thể.
6. Thực hành Deployment, Service, Pod kiểm thử và một NetworkPolicy giới hạn nguồn truy cập trên cluster lab; phân biệt quan sát an toàn với thao tác ghi ảnh hưởng môi trường.

## 1. Toàn cảnh: mỗi thành phần giải quyết câu hỏi nào?

Khi Pod `client` muốn gọi `http://web.network-observe-lab.svc:8080/`, một truy vấn có thể đi qua nhiều tầng:

- Pod cần **IP, interface và đường mạng** để gửi gói tin.
- Pod cần **DNS resolver** để đổi tên `web.network-observe-lab.svc` thành địa chỉ Service.
- Service cần **backend endpoint** được xác định từ selector/readiness.
- **Dataplane Service** chọn endpoint và thực hiện chuyển tiếp theo cơ chế triển khai.
- **CNI/network dataplane** chuyển gói tới Pod đích ở cùng node hoặc node khác.
- **NetworkPolicy** (nếu được áp và được thực thi) có thể hạn chế nguồn/đích/protocol/port.
- Ứng dụng đích phải **thực sự nghe cổng và trả lời**; thành công ở các tầng trước không bảo đảm HTTP 200.

```mermaid
flowchart LR
    CLIENT["Pod client"] -->|"Tên web.namespace.svc"| DNS["DNS server/CoreDNS"]
    DNS -->|"Địa chỉ Service"| CLIENT
    CLIENT -->|"TCP đến ClusterIP:8080"| DP["Service dataplane<br/>kube-proxy hoặc triển khai khác"]
    API["Service + EndpointSlice<br/>(trạng thái qua Kubernetes API)"] -.->|"Cấu hình endpoint"| DP
    DP -->|"Chuyển tới PodIP:80"| NET["CNI / Pod network"]
    NET --> POLICY["Enforcement của network policy<br/>nếu plugin hỗ trợ"]
    POLICY --> BACKEND["Pod backend<br/>ứng dụng nghe TCP/80"]
```

Sơ đồ là **luồng logic**: DNS, API và EndpointSlice không phải lúc nào là “hop mạng” của mỗi request HTTP. Dataplane trên node thường giữ thông tin Service/backend đã được đồng bộ; EndpointSlice là **dữ liệu mô tả endpoint** chứ không phải proxy trung gian.

### 1.1 Bảng trách nhiệm và ranh giới

| Thành phần | Chịu trách nhiệm chính | Không tự bảo đảm |
|---|---|---|
| **CNI plugin và thành phần mạng liên quan** | Thiết lập mạng Pod, IPAM/route/interface hoặc tích hợp cơ chế tương đương theo hệ thống; cung cấp đường Pod-to-Pod. | Phân giải DNS, ứng dụng có listener, TLS, hay cho phép traffic nếu có policy chặn. |
| **DNS trong cluster** | Trả lời truy vấn tên Service/Pod theo cấu hình; thường dùng CoreDNS. | Kết nối TCP đến backend, đảm bảo Service có Pod Ready, tự mở firewall. |
| **Service + EndpointSlice controller** | Khai báo địa chỉ logic/port, tập backend và điều kiện endpoint. | Tự chạy ứng dụng, tự cấu hình CNI toàn cluster, xử lý mọi lỗi DNS. |
| **Service dataplane** | Chuyển request đến một backend phù hợp khi client gọi Service IP/port. | Tự xử lý HTTP routing theo path/host, application retries hoặc authorization. |
| **NetworkPolicy API** | Mô tả Pod nào bị cô lập và những traffic nào được phép. | Tự chặn gói tin nếu plugin không có enforcement; thay thế authentication/TLS. |
| **Công cụ quan sát** | Cung cấp log, metrics, events, DNS answer, kết quả TCP/HTTP và tùy chọn flow traces. | Sửa cấu hình hỏng, tự chứng minh nguyên nhân nếu chỉ có một tín hiệu. |

**Nguyên tắc vận hành:** khi thấy lỗi, hãy hỏi **“Yêu cầu dừng ở tầng nào?”** trước khi thay đổi YAML. Xóa NetworkPolicy không phải giải pháp cho ứng dụng bind localhost; restart CoreDNS không phải giải pháp cho `targetPort` sai.

## 2. CNI: cấp mạng Pod và truyền gói tin giữa các node

### 2.1 CNI là chuẩn tích hợp và các plugin hiện thực

**Container Network Interface (CNI)** mô tả cách runtime/kubelet phối hợp với plugin mạng để thiết lập và dọn mạng cho network namespace của Pod. Một triển khai Kubernetes có thể có plugin CNI/IPAM cùng các node agent và control-plane component của nhà cung cấp mạng.

Những nhiệm vụ thường gặp:

1. **IPAM:** phân bổ địa chỉ Pod từ dải mạng phù hợp hoặc từ hạ tầng mạng cloud.
2. **Gắn interface:** tạo cấu hình interface/route cho Pod network namespace, kết nối vào dataplane của node.
3. **Kết nối cùng node:** chuyển gói từ Pod A tới Pod B cùng node qua bridge, virtual Ethernet, eBPF hoặc thiết kế khác.
4. **Kết nối khác node:** cung cấp route, encapsulation/overlay hoặc đường native/cloud VPC để tới Pod IP ở node khác.
5. **Dọn tài nguyên:** thu hồi cấu hình mạng khi Pod kết thúc, tránh rò địa chỉ/route.

**Không đồng nhất CNI với một daemon duy nhất.** Có triển khai dùng nhiều thành phần: plugin thực hiện add/del, agent tạo route, controller cấp dải IP, dataplane áp policy. Các tên như Cilium, Calico, Flannel hoặc cloud CNI là những lựa chọn kiến trúc; **không** suy rằng mọi plugin cung cấp NetworkPolicy, flow visibility hoặc eBPF giống nhau.

### 2.2 Đường Pod-to-Pod cần thiết lập gì?

Trong mô hình mạng Kubernetes thông thường:

- Hai Pod có địa chỉ IP riêng, kể cả khi nằm trên hai node khác nhau.
- Các Pod có thể giao tiếp qua Pod IP mà không phải tự NAT địa chỉ nguồn thành Node IP cho đường **Pod-to-Pod cơ bản**, khi chính sách cho phép.
- Gói tin giữa node có thể được **đóng gói overlay** ở đường underlay; điều đó không mâu thuẫn với địa chỉ Pod hiển thị ở lớp ứng dụng.
- `hostNetwork: true` có ngữ nghĩa khác Pod thông thường và có thể làm quy tắc policy/dataplane khác đi.

```mermaid
flowchart LR
    subgraph A["Node A — 192.168.50.11 (ví dụ)"]
        PA["Pod client<br/>10.244.1.10"] --> NA["CNI / route A"]
    end
    subgraph B["Node B — 192.168.50.12 (ví dụ)"]
        NB["CNI / route B"] --> PB["Pod web<br/>10.244.2.20"]
    end
    NA -->|"Underlay native route<br/>hoặc overlay tunnel"| NB
```

Tất cả địa chỉ trong sơ đồ chỉ là **minh họa**, không dùng làm subnet thật. Node IP là địa chỉ hạ tầng; Pod IP do mô hình mạng cluster quyết định. Không phải mọi cloud CNI dùng dải Pod khác subnet node; một số cấp Pod IP từ VPC.

### 2.3 CNI, Service dataplane và kube-proxy có phải một?

Không nhất thiết.

- **CNI/Pod networking** xử lý kết nối tới **Pod IP**.
- **Service dataplane** xử lý địa chỉ ảo **ClusterIP:port** và chọn backend từ thông tin Service/EndpointSlice.
- Trong một cluster, Service dataplane có thể do **kube-proxy** đảm nhiệm (iptables, nftables hay cơ chế phù hợp phiên bản) hoặc **CNI/eBPF implementation** thay thế/đảm nhiệm.
- **NetworkPolicy enforcement** có thể do CNI, eBPF dataplane, cloud controller hoặc plugin chính sách tích hợp thực hiện nếu được hỗ trợ.

Một gói gọi **trực tiếp Pod IP** thường không cần qua Service VIP mapping. Gói gọi **ClusterIP** cần lớp Service dataplane dù Pod A và Pod B ở cùng node. Do đó triệu chứng **PodIP truy cập được, ServiceIP truy cập không được** thường gợi ý vấn đề khác với **PodIP khác node timeout**.

### 2.4 Dải IP và MTU

Cần phân biệt:

| Địa chỉ/thiết lập | Ý nghĩa | Nơi quan sát |
|---|---|---|
| `Node.status.addresses` | Node InternalIP/ExternalIP theo hạ tầng. | `kubectl get nodes -o wide`, `describe node`. |
| `Pod.status.podIP/podIPs` | Địa chỉ Pod, có thể IPv4/IPv6. | `kubectl get pods -o wide`, `get pod -o yaml`. |
| `Service.spec.clusterIP/clusterIPs` | IP ảo của Service; không phải Pod backend. | `kubectl get service -o yaml`. |
| Pod CIDR/IP pool | Dải IP phân cho Pod theo CNI/IPAM. | Thiết kế CNI, thông tin node nếu được cấp, cấu hình hạ tầng. |
| MTU | Kích thước gói tối đa của từng đường mạng. | Network metrics, route/interface theo công cụ hạ tầng được phép. |

Overlay có overhead encapsulation; **MTU không tương thích** có thể gây hiện tượng gói nhỏ thành công nhưng request lớn bị timeout/chậm do fragmentation hoặc PMTU discovery lỗi. Không sửa MTU trên node production chỉ vì một lệnh `ping` lớn thất bại; cần đối chiếu CNI mode, underlay và đường traffic thực.

## 3. DNS trong Kubernetes: phân giải tên chứ không chuyển tiếp HTTP

### 3.1 CoreDNS và Service `kube-dns`

Trong nhiều cluster, **CoreDNS** là DNS server thực hiện truy vấn của Pod. Service dùng để truy cập DNS thường vẫn có tên `kube-dns` trong namespace `kube-system` để tương thích lịch sử, dù Pod backend chạy CoreDNS.

Luồng thông thường:

```text
Pod client
  → resolver đọc /etc/resolv.conf
  → DNS query tới DNS Service IP hoặc NodeLocal DNSCache
  → CoreDNS / DNS implementation trả lời
  → client sử dụng IP nhận được để mở TCP/UDP riêng tới đích
```

**Không phải mọi cluster đều dùng đúng tên/nhãn CoreDNS mặc định.** Provider có thể dùng DNS cache trên node, DNS server khác, cluster domain tùy chỉnh hoặc mạng riêng của control plane. Xác minh bằng cấu hình thực tế thay vì hard-code DNS IP trong ứng dụng.

### 3.2 Service DNS được tạo thế nào?

Với Service thông thường:

```text
<service>.<namespace>.svc.<cluster-domain>
```

Ví dụ `web.network-observe-lab.svc.cluster.local`, nếu domain cluster là `cluster.local`.

| Tên được truy vấn trong Pod | Điều kiện | Điểm cần nhớ |
|---|---|---|
| `web` | Client ở cùng namespace và DNS search path thích hợp. | Tên rút gọn có tính **phụ thuộc namespace**. |
| `web.network-observe-lab` | Client namespace khác và search path cho phép. | Ghi namespace giúp rõ đích. |
| `web.network-observe-lab.svc.cluster.local` | Cluster domain đúng. | FQDN thường đáng tin cậy khi cấu hình thật khớp. |
| Tên bên ngoài `api.partner.example` | DNS server có đường forward/upstream tới domain ngoài. | Có thể bị policy egress, upstream DNS, firewall hoặc DNS split-horizon ảnh hưởng. |

Với **ClusterIP Service**, bản ghi A/AAAA thường trỏ tới ClusterIP/clusterIPs. Với **headless Service** (`clusterIP: None`), DNS có thể trả địa chỉ endpoint/Pod phù hợp thay vì một IP ảo. **ExternalName** thường trả CNAME tới DNS ngoài và không tạo một proxy Kubernetes.

Tạo/đổi Service hoặc backend có thể khiến DNS record thay đổi sau cache TTL hoặc do đồng bộ API; **query trả lời không đồng nghĩa kết nối tới backend đã hoạt động**.

### 3.3 `dnsPolicy`, `dnsConfig` và `/etc/resolv.conf`

Pod thông thường thường dùng `dnsPolicy: ClusterFirst`, kubelet cấu hình resolver theo cụm. Các cấu hình khác gồm:

- `Default`: kế thừa thiết lập resolver từ node theo ngữ nghĩa Kubernetes.
- `None`: người dùng chủ động khai báo DNS settings qua `dnsConfig`.
- `ClusterFirstWithHostNet`: thường dùng khi Pod `hostNetwork: true` vẫn cần tra DNS cluster.

Trong container, `/etc/resolv.conf` cho biết `nameserver`, `search` và `options`. Một option như `ndots:5` khiến resolver có thể thử nhiều tên mở rộng với search suffix trước/hoặc cùng với tên gốc theo logic resolver; điều này có thể tăng số query, độ trễ và traffic DNS, nhất là với tên ngoài chưa có dấu chấm kết thúc FQDN.

Không “khắc phục” lỗi DNS bằng cách ghi đè `/etc/resolv.conf` của Pod production nếu chưa hiểu cấu hình kubelet/dnsPolicy. Khi debug, phân biệt **DNS name wrong**, **DNS server unreachable**, **DNS response unexpected** và **TCP tới IP được trả không thông**.

### 3.4 Tách lỗi DNS theo kết quả

| Quan sát | Diễn giải có thể | Kiểm tra tiếp |
|---|---|---|
| `NXDOMAIN` cho `web.namespace.svc` | Tên/namespace/domain sai, Service không tồn tại hoặc record không được cung cấp. | Tên thực, `kubectl get svc -n namespace`, suffix và CoreDNS. |
| Query timeout | Chưa tới được DNS server, chặn UDP/TCP 53, DNS Pod/cache hỏng, overload/route. | Resolver config, DNS Service/endpoints, egress policy và network path. |
| `SERVFAIL` | DNS server có lỗi xử lý/forward hoặc upstream; không chỉ do Service thiếu. | CoreDNS metrics/logs và upstream theo quyền. |
| Trả ClusterIP đúng, `curl` vẫn timeout | DNS đã làm xong việc; sự cố có thể ở Service/backend/policy/TCP. | EndpointSlice, Service targetPort, listener, CNI, NetworkPolicy. |
| Tên nội bộ được, tên Internet không được | Upstream DNS, forward config, egress policy hoặc external DNS. | So các domain, DNS metrics, upstream path. |
| FQDN đúng được, tên ngắn sai | Search domains, namespace hoặc resolver options. | `/etc/resolv.conf`, `dnsPolicy` và tên truy vấn. |

**Chú ý cache:** TTL và NodeLocal DNSCache (nếu có) có thể khiến các Pod nhìn kết quả khác nhau trong thời gian ngắn. Trước khi restart CoreDNS, xác minh kết quả từ nhiều Pod/node, thời điểm thay đổi Service và cache đang dùng.

## 4. Service và EndpointSlice: cầu nối giữa tên/địa chỉ và backend

Một Service thông thường có selector, cổng và ClusterIP. Ví dụ:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: network-observe-lab
spec:
  type: ClusterIP
  selector:
    app: lab-web
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http
```

Pod backend có:

```yaml
ports:
  - name: http
    containerPort: 80
```

Đường kết nối là **client → DNS → ClusterIP:8080 → dataplane chọn endpoint → PodIP:80**. `containerPort` chỉ là khai báo metadata/named port; ứng dụng phải mở socket TCP/80 và bind tới giao diện mà client từ Pod khác có thể truy cập.

### 4.1 Ba trạng thái backend thường bị nhầm

1. **Pod có IP:** network đã được thiết lập ở mức nào đó, chưa chứng minh app sẵn sàng.
2. **Pod Ready:** điều kiện readiness theo kubelet/probe đã đạt; phản ánh sẵn sàng ở mức được probe định nghĩa.
3. **EndpointSlice Ready:** controller công bố backend và trạng thái để dataplane chọn. Có các ngoại lệ như `publishNotReadyAddresses: true`; endpoint terminating còn có `serving/terminating`.

**EndpointSlice không phải proxy HTTP.** Nó mô tả địa chỉ, port, targetRef và conditions. Service dataplane có thể cập nhật asynchronous; kiểm tra EndpointSlice và quá trình đồng bộ khi “Service có IP nhưng không có backend”.

### 4.2 Những kết luận nên và không nên rút từ test

| Test | Điều được kiểm tra | Điều chưa được chứng minh |
|---|---|---|
| `nslookup web` | Resolver trả bản ghi DNS. | Service có endpoint Ready hoặc HTTP listener hoạt động. |
| `curl http://<PodIP>:80/` từ Pod khác | Đường Pod-to-Pod, policy, TCP và HTTP tới một instance. | Service selector/ClusterIP/dataplane hoạt động. |
| `curl http://web:8080/` từ Pod | DNS, Service mapping, Pod route, policy và app HTTP tổng thể. | Mọi backend đều khỏe hoặc external LB/Ingress hoạt động. |
| `kubectl port-forward svc/web 8080:8080` | Đường API/kubelet đến một Pod được chọn qua Service. | Client trong cluster đi qua DNS/ClusterIP/kube-proxy/eBPF bình thường. |
| `kubectl get pod -o wide` | API báo Pod IP/node/status tại thời điểm đọc. | Bất cứ kết nối thật nào giữa hai Pod. |
| `kubectl rollout status deployment/web` | Controller báo tiến độ rollout theo điều kiện. | DNS, policy, egress hoặc mọi request nghiệp vụ thành công. |

Một số CNI Service dataplane dùng eBPF, không hiện quy tắc trong `iptables`. Vì thế **không thấy iptables rule** chưa đủ để khẳng định Service lỗi; kiểm tra loại dataplane trước khi chọn công cụ.

## 5. NetworkPolicy: ai được phép nói chuyện với ai?

### 5.1 Mục tiêu và phạm vi thực thi

NetworkPolicy là tài nguyên Kubernetes `networking.k8s.io/v1` dùng selector và rule để xác định traffic được phép tới/từ Pod. Kubernetes API server **lưu chính sách**, nhưng CNI/dataplane hỗ trợ NetworkPolicy mới **thực thi**.

Cần nắm:

- **Không có NetworkPolicy chọn Pod** ở chiều đang xét thường có nghĩa traffic chiều đó **được phép theo chính sách chuẩn**, nhưng cloud firewall, host firewall hoặc policy mở rộng vẫn có thể chặn.
- Khi **ít nhất một NetworkPolicy có `Ingress` chọn Pod**, Pod bị **cô lập ingress**, các nguồn/cổng được cho phép là **hợp của các rule ingress** trong những policy chọn nó.
- Tương tự khi có policy chọn Pod với `Egress`: chiều egress bị cô lập, chỉ những đích/cổng được khai báo cho phép.
- Một kết nối Pod A → Pod B phải vượt được **egress của A** và **ingress của B** nếu từng chiều đã bị cô lập.
- Các rule chuẩn chủ yếu ở mức **L3/L4** (IP/nhãn, protocol, port), **không** xác thực người dùng, JWT, URL path hay TLS certificate.
- Policy áp dụng cho Pod theo nhãn và namespace; **không** được đảm bảo đầy đủ trên `hostNetwork` hoặc với node traffic theo mọi triển khai.

### 5.2 Default allow và default deny

“Default deny” chỉ xảy ra khi **có chính sách cô lập tương ứng**, không phải chỉ vì Pod nằm trong namespace mới. Ví dụ policy này cô lập **ingress của mọi Pod trong namespace** vì `podSelector: {}`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: network-observe-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
```

Không có `ingress` allow nào nên các kết nối tới Pod được chọn theo chính sách tiêu chuẩn sẽ bị chặn. **Không áp dụng policy này vào namespace đang chứa workload chưa được kiểm kê**; DNS, probe, monitoring, traffic cross-service hoặc các Pod không chuẩn bị có thể bị ảnh hưởng.

Nếu cần cô lập egress, phải thêm policy `Egress` tương ứng. **Default deny ingress không có nghĩa default deny egress**, và ngược lại.

### 5.3 Selector trong `from/to`: AND và OR

Đây là lỗi cú pháp gây ảnh hưởng mạng lớn:

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: payments
        podSelector:
          matchLabels:
            role: caller
```

Trong **một phần tử** của danh sách `from` có cả `namespaceSelector` và `podSelector`, hai điều kiện ghép bằng **AND**: chỉ Pod `role=caller` trong những namespace `team=payments` được phép.

Khác với:

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: payments
      - podSelector:
          matchLabels:
            role: caller
```

Ở đây có **hai phần tử**, ghép kiểu **OR**: Pod từ mọi namespace `team=payments` **hoặc** Pod `role=caller` trong namespace của policy. Đây là phạm vi rộng hơn đáng kể.

**Lưu ý:** `podSelector` không kèm `namespaceSelector` bên trong peer chọn Pod của **cùng namespace** với policy. Namespace chỉ là ranh giới tên/selector, **không tự chặn traffic**.

### 5.4 IPBlock, protocol/port và các ngoại lệ cần biết

- `ipBlock.cidr` dùng địa chỉ CIDR; phù hợp cho một số endpoint IP, nhưng tương tác với NAT trước/sau NetworkPolicy **tùy dataplane**, nên không mặc định nó thay thế Pod/namespace selectors cho giao tiếp nội bộ.
- `ports[].port` có thể là số hoặc named port theo ngữ nghĩa policy và loại backend; đừng sao chép Service port 8080 vào policy đích nếu policy được enforce trên **Pod port 80** mà chưa hiểu đường DNAT.
- Các giá trị protocol thường dùng `TCP`, `UDP`, `SCTP` khi cluster/CNI hỗ trợ; không suy rằng rule TCP/53 đủ cho mọi DNS query, vì DNS thường dùng UDP/53 và có thể dùng TCP/53.
- Policy tiêu chuẩn **không phân giải DNS name** làm đối tượng allowlist. Một số CNI có extension FQDN policy, nhưng **không phải NetworkPolicy API chuẩn**; phải ghi rõ plugin/version khi áp dụng.
- Không suy rằng default-deny NetworkPolicy luôn chặn traffic Pod ↔ node/kubelet/hostNetwork theo cùng cách; các đường host/loopback và CNI đặc thù cần đánh giá riêng.

### 5.5 DNS khi bật default-deny egress

Một lỗi điển hình là **Pod không còn phân giải Service DNS** sau khi bật default-deny egress. Pod cần truy cập resolver thực tế, thường qua UDP/TCP port 53. Tuy nhiên địa chỉ/Pod của resolver tùy triển khai:

1. Đọc `/etc/resolv.conf` **trong Pod bị lỗi** để biết nameserver.
2. Xem Service/Pod của DNS trong namespace hệ thống nếu được phép, ví dụ `kube-dns`/CoreDNS.
3. Kiểm tra cluster có **NodeLocal DNSCache** hoặc DNS proxy khác không; khi đó Pod có thể truy vấn một IP trên node thay vì trực tiếp tới DNS Pod.
4. Chọn rule egress đúng nguồn/đích/port **theo cách CNI enforce NAT/Service**, và kiểm tra cả UDP lẫn TCP.
5. Đối chiếu NetworkPolicy ingress tới DNS Pod khi chính DNS Pod cũng bị policy cô lập.

Ví dụ rule **minh họa**, chỉ dùng nếu đã xác minh DNS Pod trong `kube-system` có nhãn `k8s-app=kube-dns` và namespace có nhãn `kubernetes.io/metadata.name=kube-system`:

```yaml
# Trích đoạn policy egress cho Pod được chọn:
egress:
  - to:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: kube-system
        podSelector:
          matchLabels:
            k8s-app: kube-dns
    ports:
      - protocol: UDP
        port: 53
      - protocol: TCP
        port: 53
```

**Không copy nguyên mẫu vào production** nếu cluster dùng nhãn khác, resolver NodeLocal hoặc policy plugin xử lý DNS Service IP khác. Rule này cũng chưa mở những egress cần thiết cho ứng dụng ngoài DNS; phải thiết kế tập allow đầy đủ rồi mới cô lập.

## 6. Quan sát đường truyền: công cụ nào trả lời câu hỏi nào?

Một lỗi mạng thường cần ghép **nhiều bằng chứng**. Công cụ sai hoặc test sai vị trí có thể khiến kết luận ngược.

### 6.1 Tầng khai báo và controller: `kubectl`

Những lệnh chỉ đọc:

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get pods -A -o wide
kubectl get svc -A
kubectl get endpointslices -A
kubectl get networkpolicies -A
```

Các lệnh `-A` cần quyền list across namespace; nếu không được phép, dùng đúng namespace mục tiêu. Những lệnh này cho biết **kubernetes API đang ghi nhận gì**, không chứng minh gói tin đi qua mạng thành công.

Khi đã biết namespace:

```bash
kubectl get pod -n network-observe-lab -o wide
kubectl get svc -n network-observe-lab -o yaml
kubectl get endpointslices -n network-observe-lab -l kubernetes.io/service-name=web -o yaml
kubectl get networkpolicy -n network-observe-lab -o yaml
kubectl get events -n network-observe-lab --sort-by=.metadata.creationTimestamp
```

- **Service selector khác nhãn Pod:** Service không tìm được đúng backend.
- **EndpointSlice có `ready: false`:** cần xem Pod readiness, không chỉ sửa DNS.
- **Pod Pending:** mạng có thể chưa được cấu hình vì scheduling/admission/image/PVC đang lỗi; đọc events và `describe pod`.
- **Pod có PodIP:** chưa bảo đảm listener, policy hoặc cross-node route đúng.

### 6.2 Tầng DNS: `nslookup`, `dig`, `getent`, resolver

Thử từ **chính namespace và node/client context gặp lỗi**, nếu công cụ tồn tại:

```bash
# Chạy trong Pod lab có sẵn BusyBox/nslookup:
kubectl exec -n network-observe-lab net-probe -- cat /etc/resolv.conf
kubectl exec -n network-observe-lab net-probe -- nslookup web
kubectl exec -n network-observe-lab net-probe -- nslookup web.network-observe-lab.svc.cluster.local
```

Phân biệt response code, answer IP, thời gian phản hồi và server được hỏi. Tránh in environment hay credential. Nếu DNS query được nhưng HTTP không được, đừng restart CoreDNS ngay: test TCP/HTTP và kiểm tra EndpointSlice.

`dig` có thể kiểm tra loại record A/AAAA/SRV, TTL và status chi tiết, nhưng **không phải image container nào cũng có dig**. Đừng cài phần mềm trực tiếp vào container production nếu cluster có quy định immutability/bảo mật; dùng Pod test hoặc debug image được phê duyệt.

### 6.3 Tầng TCP/UDP/HTTP: `curl`, `wget`, `nc` và listener

Bảng đọc lỗi:

| Kết quả test | Gợi ý ban đầu | Chưa được loại trừ |
|---|---|---|
| DNS thành công, TCP connect thành công, HTTP 200 | Đường tới **backend được chọn** đang hoạt động. | Những Pod khác có thể hỏng, một số route nghiệp vụ khác có thể lỗi. |
| `Connection refused` | Không có listener tại IP:port hoặc gói bị chủ động từ chối/reset. | Sai targetPort, app bind localhost, policy/proxy reset. |
| TCP timeout | Gói bị drop, route sai, firewall/policy, node/cni/dataplane hoặc backend không phản hồi. | Không thể biết chính xác hop nào chỉ từ một timeout. |
| TLS handshake/certificate error | Có đường TCP nhưng tầng TLS/certificate/name/SNI sai. | DNS vẫn có thể trả IP đúng; không sửa CNI trước. |
| HTTP 404/503 | Đã tới một HTTP server/proxy; có thể sai route hoặc không có backend. | Xem `Server`/response headers và log ứng dụng/Ingress. |
| Chỉ request lớn timeout | MTU/fragmentation, proxy buffering, app hoặc đường truyền. | Cần số liệu kích thước gói, trace và thử đúng path. |

Kiểm tra trực tiếp:

```bash
# HTTP qua Service từ Pod kiểm thử:
kubectl exec -n network-observe-lab net-probe -- wget -qO- http://web:8080/

# Trực tiếp Pod IP: thay bằng địa chỉ đọc từ kubectl get pods.
kubectl exec -n network-observe-lab net-probe -- wget -qO- http://<pod-ip>:80/
```

Gọi Pod IP bỏ qua mapping Service, nhưng vẫn chịu chính sách và đường CNI. Nếu Pod IP được còn Service không được, nên ưu tiên Service selector/targetPort/EndpointSlice/dataplane. Nếu cả hai không được, tập trung Pod listener, policy hoặc CNI route trước.

### 6.4 Tầng cluster DNS và dataplane metrics

Với quyền xem nền tảng phù hợp:

- **CoreDNS metrics:** request count, response code (NOERROR/NXDOMAIN/SERVFAIL), latency, cache hit/miss, upstream error; quan sát theo thời điểm lỗi.
- **DNS service/endpoints:** còn Pod DNS Ready không, Service IP và EndpointSlice phù hợp chưa?
- **CNI metrics:** packet drop, policy denies, inter-node tunnel health, interface/route errors, endpoint identity và dataplane agent health theo triển khai.
- **Service dataplane:** lỗi đồng bộ Service/EndpointSlice, số connection/conntrack và route load balancing theo hệ thống đang dùng.
- **Node/network:** interface drops, MTU, DNS cache, route/conntrack saturation, firewall hoặc cloud security groups theo quyền.

Một số nền tảng cung cấp công cụ quan sát flow (ví dụ Hubble trong môi trường Cilium hoặc flow log của plugin/cloud). Các công cụ này có **schema, quyền và mức độ chi tiết khác nhau**; không mặc định một cluster bất kỳ đã có chúng.

**Metric drop không luôn cho biết root cause đầy đủ.** Một network policy deny có thể là hành vi đúng, còn packet drop do MTU/route là lỗi kỹ thuật; cần đọc rule, nguồn/đích và thời điểm cụ thể.

### 6.5 Packet capture/tracing là bước cuối cùng, không phải bước đầu

Các công cụ như `tcpdump`, `ss`, `ip route`, `traceroute`, `conntrack`, `iptables/nft` và eBPF tracing có thể hữu ích khi cần kiểm tra packet path. Tuy nhiên:

- Container app tối giản có thể **không chứa** các công cụ đó.
- Capture trong Pod có thể cần quyền `NET_RAW` hoặc `NET_ADMIN`, trong node có thể cần quyền mạnh hơn; không mặc định cấp `privileged` hay mount host filesystem để debug.
- `traceroute`/ICMP không phải lúc nào phản ánh đường TCP thực hoặc chính sách của hạ tầng.
- Packet capture có thể chứa **payload, token, cookie, dữ liệu nhạy cảm**; phải có phạm vi, thời hạn giữ, người phê duyệt và nơi lưu an toàn.
- Dataplane eBPF không nhất thiết hiển thị đầy đủ bằng danh sách `iptables` như một cluster kube-proxy truyền thống.

Khi cần bước này, dùng quy trình của đội platform/SRE: debug Pod/ephemeral container được phép, namespace/node đích, thời gian thu thập ngắn và lọc dữ liệu phù hợp. **Không chỉnh trực tiếp iptables, CNI DaemonSet hay eBPF map trên production chỉ để thử.**

## 7. Lab tích hợp: DNS, Service và NetworkPolicy

**Mục tiêu:** kiểm chứng sự khác nhau giữa **dịch vụ được phân giải**, **dịch vụ gọi được**, và **dịch vụ bị chính sách hạn chế**. Lab dùng namespace `network-observe-lab` và các đối tượng có nhãn riêng, không sửa CNI/kube-proxy/CoreDNS.

**Điều kiện:** Cluster lab được phép tạo namespace, Deployment, Pod, Service và NetworkPolicy. Để kết quả policy có ý nghĩa, plugin mạng phải **thực thi NetworkPolicy**. Nếu không, phần NetworkPolicy chỉ có thể được API lưu mà không chặn gói tin. Không dùng namespace đang chứa workload khác.

### 7.1 Bước 1 — Kiểm tra context và thành phần

```bash
kubectl config current-context
kubectl get namespace network-observe-lab
kubectl get nodes -o wide
kubectl get pods -n kube-system -o wide
kubectl get svc -n kube-system
```

Một số managed cluster không cho quyền đọc namespace hệ thống; nếu vậy bỏ các lệnh đó, sử dụng thông tin do platform công bố. Không đổi feature flag hoặc cài CNI mới chỉ để chạy bài học.

Nếu namespace lab chưa có và bạn có quyền tạo:

```bash
# LỆNH GHI: chỉ chạy ở cluster lab được phép.
kubectl create namespace network-observe-lab
```

### 7.2 Bước 2 — Triển khai web và Service

Lưu manifest `network-observe-web.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: network-observe-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: lab-web
  template:
    metadata:
      labels:
        app: lab-web
    spec:
      containers:
        - name: nginx
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              memory: 256Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: network-observe-lab
spec:
  type: ClusterIP
  selector:
    app: lab-web
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http
```

Nginx trong ví dụ thường nghe TCP/80 và trả một trang mặc định; image/tag chỉ để thực hành. Production cần image được phê duyệt, pin digest, Pod Security, non-root strategy và policy phù hợp. Nếu cluster restricted không cho image Nginx này, thay bằng image web test hợp lệ và cập nhật cổng/probe tương ứng; **không nới policy bảo mật production**.

Kiểm tra rồi tạo:

```bash
kubectl apply --dry-run=server -f network-observe-web.yaml
kubectl diff -f network-observe-web.yaml

# LỆNH GHI, sau khi xác nhận cluster lab:
kubectl apply -f network-observe-web.yaml
kubectl rollout status deployment/web -n network-observe-lab --timeout=180s

# Quan sát:
kubectl get deployment,pods,svc -n network-observe-lab -o wide
kubectl get endpointslices -n network-observe-lab -l kubernetes.io/service-name=web
```

Server-side dry-run phụ thuộc RBAC/admission/schema và không chứng minh Pod sẽ được schedule; `kubectl diff` có thể trả exit code 1 khi có khác biệt như mong đợi.

### 7.3 Bước 3 — Hai Pod client có vai trò khác nhau

Lưu `network-observe-clients.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: net-probe
  namespace: network-observe-lab
  labels:
    role: probe
spec:
  restartPolicy: Never
  containers:
    - name: tools
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: net-guest
  namespace: network-observe-lab
  labels:
    role: guest
spec:
  restartPolicy: Never
  containers:
    - name: tools
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
```

Áp vào **lab** sau khi dry-run:

```bash
kubectl apply --dry-run=server -f network-observe-clients.yaml

# LỆNH GHI:
kubectl apply -f network-observe-clients.yaml
kubectl get pods -n network-observe-lab -o wide
```

Đợi cả hai Pod client Running. Nếu BusyBox không có lệnh `nslookup` hoặc `wget` trong image cụ thể, dùng debug image đã được tổ chức duyệt; không cần thêm quyền privileged.

### 7.4 Bước 4 — Kiểm tra baseline trước NetworkPolicy

```bash
# DNS từ Pod probe:
kubectl exec -n network-observe-lab net-probe -- cat /etc/resolv.conf
kubectl exec -n network-observe-lab net-probe -- nslookup web

# HTTP qua Service từ hai client (khi chưa có policy khác chặn):
kubectl exec -n network-observe-lab net-probe -- wget -qO- http://web:8080/
kubectl exec -n network-observe-lab net-guest -- wget -qO- http://web:8080/
```

Kết quả mong muốn trong một namespace lab sạch và CNI bình thường: cả hai client tra DNS và gọi web được. Nếu đã có NetworkPolicy/CNI policy rộng hơn từ platform hoặc image/web chưa sẵn sàng, baseline có thể khác. **Không áp tiếp policy** để “thử may” khi baseline đang lỗi; chẩn đoán trước.

### 7.5 Bước 5 — Áp ingress policy giới hạn client

Lưu `network-observe-policy.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: web-only-probes
  namespace: network-observe-lab
spec:
  podSelector:
    matchLabels:
      app: lab-web
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: probe
      ports:
        - protocol: TCP
          port: 80
```

**Đọc policy chính xác:** nó chọn **Pod web** làm đích, và cho phép **Pod `role=probe` cùng namespace** đi vào TCP/80. Nó không thay Service port 8080; dataplane Service chuyển đến port 80 ở backend. Policy chỉ cô lập **ingress của web**; nó không chặn DNS hoặc egress của hai client theo mặc định.

Chạy:

```bash
kubectl apply --dry-run=server -f network-observe-policy.yaml
kubectl diff -f network-observe-policy.yaml

# LỆNH GHI, chỉ trên namespace lab do bạn quản lý:
kubectl apply -f network-observe-policy.yaml

kubectl get networkpolicy web-only-probes -n network-observe-lab -o yaml
```

Lặp lại test:

```bash
# Được phép qua ingress policy:
kubectl exec -n network-observe-lab net-probe -- wget -qO- http://web:8080/

# Kỳ vọng bị chặn nếu CNI enforce policy và không có allow policy khác:
kubectl exec -n network-observe-lab net-guest -- wget -qO- http://web:8080/

# DNS vẫn có thể phân giải nếu không có policy khác cấm DNS:
kubectl exec -n network-observe-lab net-guest -- nslookup web
```

**Cần chấp nhận tính bất đồng bộ:** policy enforcement có thể cần thời gian ngắn để lập trình dataplane. Nếu `net-guest` vẫn gọi web được, kiểm tra CNI có hỗ trợ NetworkPolicy không, còn allow policy khác cùng chọn web không, selector/namespace đúng không. **NetworkPolicy có ngữ nghĩa cộng dồn các allow rule**: áp một policy mới không tự loại bỏ quyền được policy khác cho phép.

Không suy luận rằng cứ không thấy HTTP trả lời trong lần test đầu tiên là policy đã enforce đúng; kiểm tra logs/status/flow của CNI nếu có.

### 7.6 Bước 6 — Đối chiếu với đường Pod IP trực tiếp

Lấy Pod IP của `web` từ:

```bash
kubectl get pods -n network-observe-lab -l app=lab-web -o wide
kubectl get endpointslices -n network-observe-lab -l kubernetes.io/service-name=web -o yaml
```

Thay `<web-pod-ip>` bằng Pod IP thật:

```bash
# Client được phép:
kubectl exec -n network-observe-lab net-probe -- wget -qO- http://<web-pod-ip>:80/

# Client khác: kỳ vọng bị chặn bởi cùng ingress policy trong môi trường hỗ trợ.
kubectl exec -n network-observe-lab net-guest -- wget -qO- http://<web-pod-ip>:80/
```

NetworkPolicy chọn **Pod đích**, nên nếu được thực thi, nó ảnh hưởng cả kết nối trực tiếp PodIP và kết nối qua Service đến Pod đó. Với traffic qua Service, thứ tự NAT/policy và mode CNI có thể có khác biệt; kiểm tra thực tế và tài liệu dataplane nếu kết quả không như dự đoán.

### 7.7 Bước 7 — Dọn đúng tài nguyên đã tạo

Đảm bảo không có nhóm khác đang dùng các đối tượng lab, sau đó:

```bash
# LỆNH GHI: chỉ xóa tài nguyên thuộc bài lab.
kubectl delete networkpolicy web-only-probes -n network-observe-lab --ignore-not-found
kubectl delete pod net-probe net-guest -n network-observe-lab --ignore-not-found
kubectl delete deployment web -n network-observe-lab --ignore-not-found
kubectl delete service web -n network-observe-lab --ignore-not-found
```

Không xóa namespace nếu namespace dùng chung. Không xóa CNI plugin, CoreDNS hoặc NetworkPolicy khác của cluster. Xóa policy mở lại traffic theo tập allow còn lại; bản thân thao tác xóa cũng cần được xem là thay đổi mạng có tác động.

## 8. Chẩn đoán theo triệu chứng, tránh sửa sai tầng

| Triệu chứng | Tầng cần ưu tiên | Bằng chứng nên thu |
|---|---|---|
| Pod không nhận Pod IP, event `FailedCreatePodSandBox` | CNI/IPAM/node network, đôi khi runtime. | `describe pod`, events, CNI agent health theo quyền. |
| Pod-to-Pod cùng node được, khác node timeout | CNI routing/tunnel/underlay firewall/MTU. | PodIP–node mapping, node conditions, network flow và route tương ứng. |
| `nslookup web` báo NXDOMAIN | DNS naming/namespace/Service existence. | `resolv.conf`, tên Service, CoreDNS response. |
| `nslookup web` timeout | DNS path, egress/ingress policy, DNS server/cache, CNI. | Nameserver, port UDP/TCP 53, DNS service/endpoints/metrics. |
| DNS trả ClusterIP nhưng HTTP tới Service lỗi | Service selector/EndpointSlice/dataplane, NetworkPolicy hoặc app listener. | So direct PodIP vs Service, targetPort và readiness. |
| PodIP:80 được nhưng ClusterIP:8080 không | Service dataplane/port/selector/endpoints. | Service YAML, EndpointSlice, node dataplane policy. |
| ClusterIP:8080 được nhưng Service name không | DNS resolver/config/record. | `nslookup` FQDN vs name ngắn, `resolv.conf`. |
| Áp policy nhưng traffic vẫn được | CNI không enforce, allow policy khác, selector sai. | Tất cả NetworkPolicy chọn Pod, CNI capability, flow logs. |
| Áp default-deny egress rồi DNS lỗi | Thiếu egress tới DNS resolver thực tế. | `resolv.conf`, NodeLocal DNSCache/CoreDNS, UDP/TCP 53. |
| Chỉ một namespace bị chặn | Policy selector hoặc namespace label khác. | Pod/namespace labels và policy theo namespace. |
| `kubectl exec` được, HTTP service không được | Đường API/kubelet khác đường Pod-to-Service. | Test từ Pod client qua DNS/ClusterIP, không suy từ exec. |
| HTTP 200 có nhưng nghiệp vụ lỗi | App dependency, auth, database, retry, TLS hoặc logic. | Application logs, tracing, business metrics. |
| Pod egress Internet timeout | DNS, policy, NAT/route, proxy, firewall, external service. | So DNS response, TCP, cloud egress path và provider errors. |
| Chỉ request payload lớn lỗi | MTU/fragmentation, proxy/timeout hoặc app. | Độ lớn gói, request trace, route và dataplane metrics. |

### 8.1 Quy trình “bắt đầu bằng câu hỏi có/không”

1. **Đúng context/namespace?** Nhiều sự cố giả đến từ việc đọc nhầm cluster.
2. **Pod client và backend có IP/Ready?** Nếu không, kiểm tra scheduling, CNI sandbox, image và readiness.
3. **Địa chỉ đích là DNS, ClusterIP hay PodIP?** Ghi rõ địa chỉ và port thực.
4. **DNS phân giải được không?** Nếu không, đọc resolver/server/policy DNS.
5. **Service có endpoint Ready không?** Nếu không, selector/probe/Pod labels.
6. **Gọi trực tiếp PodIP:targetPort được không?** Nếu không, listener/CNI/ingress-egress policy.
7. **Gọi ClusterIP:port được không?** Nếu không dù PodIP được, kiểm tra Service dataplane và NAT/policy.
8. **Chỉ hỏng cross-node hay chỉ một client namespace?** Khoanh CNI inter-node hoặc NetworkPolicy selectors.
9. **TCP được nhưng HTTP lỗi?** Kiểm tra Host header, TLS/SNI, ingress/gateway và app.
10. **Có bằng chứng trước/sau thay đổi?** Tránh kết luận chỉ dựa vào một lần `curl` và một log.

### 8.2 Sơ đồ chẩn đoán

```mermaid
flowchart TD
    A["Client báo không gọi được web"] --> B{"DNS có trả đúng IP?"}
    B -->|"Không"| C["Kiểm tra resolv.conf, DNS cache, CoreDNS, egress 53"]
    B -->|"Có"| D{"EndpointSlice có endpoint Ready?"}
    D -->|"Không"| E["Selector, Pod labels, readiness và targetPort"]
    D -->|"Có"| F{"Gọi trực tiếp PodIP:port được?"}
    F -->|"Không"| G["Listener, Pod CNI route, ingress/egress policy, node"]
    F -->|"Có"| H{"Gọi Service ClusterIP:port được?"}
    H -->|"Không"| I["Service dataplane, NAT/endpoint sync và policy"]
    H -->|"Có"| J["Kiểm tra HTTP/TLS/ứng dụng và dependencies"]
```

Sơ đồ rút gọn không bao quát mọi trường hợp như headless Service, ExternalName, sidecar proxy, service mesh, DNS split-horizon hoặc endpoint loại bỏ theo topology. Với chúng, cần mở rộng đường đi tương ứng.

## 9. Các bẫy vận hành quan trọng

### 9.1 Không suy ra nguồn lỗi từ một tín hiệu

- **“DNS trả lời nên mạng ổn”:** Sai. DNS chỉ chứng minh truy vấn/resolver ở mức đó, không phải backend TCP.
- **“PodIP gọi được nên Service ổn”:** Sai. PodIP bỏ qua Service VIP translation.
- **“port-forward được nên ingress được”:** Sai. Port-forward dùng đường API/kubelet khác LoadBalancer/Ingress/Gateway.
- **“Không có NetworkPolicy nên chắc chắn không bị chặn”:** Sai. Có thể có CNI-specific policies, cloud firewall, mesh, host firewall hoặc policy khác.
- **“Apply NetworkPolicy thành công nên traffic đã bị chặn”:** Sai. API chỉ lưu; enforcement cần plugin hỗ trợ.
- **“CNI khỏe nên CoreDNS cũng khỏe”:** Sai. DNS có service, deployment, cache/upstream và load riêng.
- **“NetworkPolicy chặn HTTP theo URL”:** Không đúng với NetworkPolicy chuẩn; cần policy L7/proxy phù hợp.
- **“Tăng replicas sẽ chữa packet drop”:** Không nếu vấn đề là route, MTU, firewall hoặc DNS.

### 9.2 Phải có cách quan sát sau thay đổi

Trong production, mọi thay đổi mạng nên ghi rõ:

- **Source/destination:** namespace, workload labels, Pod/Service identity; không chỉ IP đổi liên tục.
- **Protocol/port:** TCP/UDP và cả DNS nếu liên quan.
- **Bằng chứng trước/sau:** DNS answer/latency, TCP connect, HTTP status, EndpointSlice, CNI flow/drop hoặc CoreDNS metrics.
- **Blast radius:** môi trường/namespace/node nào có thể bị ảnh hưởng.
- **Rollback:** chính xác manifest/policy/route nào được revert và cách kiểm tra traffic phục hồi.
- **Chủ sở hữu:** application, platform, security và network provider nếu đường underlay/cloud liên quan.

Việc “rollback Deployment image” không hoàn tác một NetworkPolicy/Service/Ingress sai nếu đó là tài nguyên độc lập. Cũng đừng sửa iptables/eBPF map trên node thủ công nếu dataplane/controller sẽ ghi đè lại.

### 9.3 Quan sát cũng cần phân quyền và bảo mật

Đọc `kubectl get` thường khác `pods/exec`, `pods/ephemeralcontainers` và quyền packet capture. Debug shell trong Pod có thể tiếp cận Secret, file cấu hình, credentials và lưu lượng nhạy cảm. Cấp quyền tối thiểu, dùng image được duyệt, giới hạn phạm vi, lưu log đúng nơi và không đưa packet capture/Authorization header lên ticket công khai.

## 10. Bài tập tình huống

### Tình huống A — DNS được, Service không vào

Một Pod chạy `nslookup web.network-observe-lab.svc` nhận ClusterIP đúng. Nhưng `wget http://web:8080/` timeout. Hãy nêu tối thiểu sáu bước kiểm tra liên tiếp.

**Gợi ý:** đọc Service port/selector, EndpointSlice Ready, thử PodIP:80, kiểm tra listener bind, NetworkPolicy ingress/egress và Service dataplane/CNI. Không restart DNS khi tên đã phân giải đúng.

### Tình huống B — Chỉ cùng node kết nối được

Hai Pod cùng node trao đổi TCP tốt, nhưng khi một Pod được đặt qua node khác, kết nối timeout. Bạn sẽ đo những lớp nào và tránh làm gì?

**Gợi ý:** đối chiếu PodIP/nodeIP, CNI route/overlay, underlay firewall, MTU, node health và policy. Tránh tắt firewall production hoặc bật hostNetwork để “thử” mà không kiểm soát.

### Tình huống C — Bật default-deny egress thì hết tra tên được

Ứng dụng không còn giải được cả Service nội bộ và domain ngoài. `/etc/resolv.conf` trỏ tới một IP DNS của cluster. Điều chỉnh policy ra sao?

**Gợi ý:** xác định DNS server thực (CoreDNS Service hay NodeLocal DNSCache), mở luồng đến đúng resolver với UDP/TCP 53 và những egress cần thiết khác; kiểm tra CNI NAT/Service policy ordering. Không mở mọi egress ra Internet vô hạn khi chưa cần.

### Tình huống D — Hai policy khác nhau cho phép nguồn khác nhau

Pod web bị NetworkPolicy A chỉ cho `role=probe` và policy B cho `role=monitor`. Một client `role=monitor` vẫn truy cập được dù A không liệt kê. Có phải lỗi?

**Gợi ý:** không; các allow rule của những policy cùng chọn Pod được **hợp** lại. Để giới hạn chính xác, phải kiểm kê toàn bộ policy có hiệu lực.

### Tình huống E — Test policy không chặn gì

Bạn áp NetworkPolicy `default-deny-ingress` ở lab, API báo thành công nhưng traffic vẫn thông. Liệt kê điều kiện cần kiểm tra trước khi kết luận.

**Gợi ý:** namespace và `podSelector` đã chọn đúng Pod? CNI có hỗ trợ enforcement không? Có đường host/mesh đặc biệt? Traffic có đang test đúng chiều/Pod? Có service/connection cũ được giữ trong dataplane và cần kiểm tra lại bằng kết nối mới? Không suy rằng API acceptance = packet enforcement.

### Tình huống F — Port-forward thành công, client trong cluster timeout

`kubectl port-forward svc/web 8080:8080` chạy được, nhưng Pod client gọi `web:8080` không được. Chẩn đoán lớp nào?

**Gợi ý:** port-forward không xác minh DNS/ClusterIP path. Kiểm tra Pod client resolver, Service/EndpointSlice, network policy, CNI route, dataplane và app backend.

### Tình huống G — Cần theo dõi lý do một gói bị drop

Cluster dùng một CNI có flow visibility tích hợp, SRE muốn tìm nguồn bị deny. Hãy đề xuất tập thông tin cần ghi và ranh giới an toàn.

**Gợi ý:** thời điểm, namespace, source/destination Pod label/IP, protocol/port, policy name/verdict, node và trace ID; không thu payload/credential khi không có phê duyệt. Xác nhận tool/version thực tế, không dựa trên tên lệnh từ plugin khác.

## 11. Câu hỏi tự kiểm tra

1. CNI thường chịu trách nhiệm những gì khi một Pod được tạo?
2. Vì sao IP Pod và IP Node không nên dùng thay nhau?
3. Kết nối trực tiếp Pod IP và kết nối tới ClusterIP khác nhau ở đâu?
4. Khi nào kube-proxy có thể không phải thành phần xử lý Service chính?
5. CoreDNS và Service thường tên `kube-dns` liên hệ thế nào?
6. Tại sao DNS trả ClusterIP đúng vẫn có thể HTTP timeout?
7. `dnsPolicy: ClusterFirst` và `/etc/resolv.conf` ảnh hưởng resolver trong Pod ra sao?
8. `NXDOMAIN`, `SERVFAIL` và query timeout khác nhau như thế nào?
9. NetworkPolicy API server có tự chặn gói tin nếu CNI không hỗ trợ không?
10. “Không policy” có nghĩa namespace tự động cô lập không?
11. Policy có `podSelector: {}` và `policyTypes: [Ingress]` nhưng không có rule ingress có ý nghĩa gì?
12. Một kết nối A → B có phải thỏa cả egress A và ingress B khi từng chiều bị cô lập không?
13. Hai `from` entry riêng biệt là AND hay OR? Hai selector bên trong cùng một peer là gì?
14. Vì sao policy cấp Pod thông thường không thể tự kiểm tra URL path/authorization HTTP?
15. Tại sao bật default-deny egress dễ làm DNS hỏng?
16. Khi dùng NodeLocal DNSCache, quy tắc egress tới DNS có thể khác CoreDNS Pod trực tiếp ra sao?
17. `kubectl get endpointslices` cho biết những thông tin gì?
18. Cách nào phân biệt lỗi selector/EndpointSlice với lỗi CNI cross-node?
19. Vì sao `kubectl port-forward` không thay thế test Service từ Pod client?
20. Có thể dùng `kubectl top pod` để chứng minh packet drops hoặc network-policy denies không?
21. Khi nào nên dùng flow logs/metrics của CNI thay vì packet capture?
22. Vì sao không nên cấp `privileged` hoặc quyền node rộng cho container chỉ để chạy `tcpdump`?
23. Tại sao một quy trình quan sát cần ghi timestamp, namespace, protocol/port và trạng thái trước/sau?
24. Khi một policy bị xóa, việc này có phải là thay đổi mạng cần kiểm soát không?
25. Làm sao phân biệt symptom ở DNS, Service dataplane, CNI và ứng dụng?

**Đáp án tóm tắt:** (1) IP/interface/route và đường Pod network theo plugin. (2) Node thuộc máy, Pod thuộc workload instance. (3) ClusterIP cần service mapping/backend selection; PodIP đi thẳng tới instance qua CNI. (4) Khi dataplane eBPF/CNI/provider thay thế. (5) Service DNS tên kube-dns có thể trỏ tới CoreDNS Pod. (6) DNS chỉ resolve; backend/route/policy/listener có thể lỗi. (7) Kubelet cấu hình DNS server/search path theo Pod policy. (8) Tên không có record, server xử lý lỗi, hoặc chưa nhận phản hồi. (9) Không. (10) Không tự cô lập mạng. (11) Default deny ingress cho Pod được chọn. (12) Có. (13) OR giữa entries, AND trong một peer có cả namespaceSelector+podSelector. (14) Chuẩn L3/L4, không phân tích nội dung HTTP. (15) Thiếu quyền truy vấn resolver UDP/TCP 53. (16) Pod có thể hỏi IP cache trên node khác với DNS Pod IP. (17) Địa chỉ/port/conditions/backend target. (18) So direct PodIP, ClusterIP, endpoint và node mapping. (19) Đường API/kubelet khác đường dataplane client. (20) Không, nó chủ yếu cho metrics CPU/RAM. (21) Khi cần biết nguồn/đích/verdict mà không thu payload, nếu công cụ có hỗ trợ. (22) Tăng blast radius và nguy cơ lộ dữ liệu. (23) Phục vụ phân định đường đi và đánh giá thay đổi. (24) Có, vì mở rộng quyền lưu lượng có thể ảnh hưởng bảo mật. (25) Chia test DNS → endpoint → direct PodIP → ServiceIP → listener/policy và metric từng tầng.

## Tài liệu tham khảo chính thức

- [Kubernetes: Cluster Networking](https://kubernetes.io/docs/concepts/cluster-administration/networking/) — tổng quan mô hình mạng cluster và các thành phần.
- [Kubernetes: Services, Load Balancing, and Networking](https://kubernetes.io/docs/concepts/services-networking/) — Service, DNS, NetworkPolicy và định tuyến.
- [Kubernetes: Service](https://kubernetes.io/docs/concepts/services-networking/service/) — ClusterIP, selector, port/targetPort, service dataplane.
- [Kubernetes: EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — backend addresses, ports và conditions.
- [Kubernetes: DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — tên DNS và thiết lập resolver.
- [Kubernetes: Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — chọn Pod/namespace và chính sách ingress/egress.
- [Kubernetes: Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/) — quy trình cô lập lỗi Service và DNS.
- [Kubernetes: Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) — exec/debug container, yêu cầu quyền và công cụ.
- [CoreDNS Documentation](https://coredns.io/manual/toc/) — cấu hình DNS và plugin theo triển khai.
- [CNI Specification](https://www.cni.dev/docs/spec/) — giao diện tích hợp mạng container.
- [Cilium Documentation](https://docs.cilium.io/) và [Calico Documentation](https://docs.tigera.io/calico/latest/about/) — ví dụ tài liệu CNI/dataplane riêng; **chỉ dùng nếu đúng plugin của cluster**.

## Kết luận

**CNI kết nối Pod với mạng, DNS phân giải tên, NetworkPolicy xác định traffic được phép và các công cụ quan sát cung cấp bằng chứng về từng chặng của đường truyền.** Chúng không thay thế nhau: một Pod có IP nhưng DNS có thể lỗi; DNS trả ClusterIP đúng nhưng Service không có endpoint Ready; policy được API chấp nhận nhưng CNI chưa chắc enforce; `kubectl port-forward` thành công không chứng minh đường Pod-to-Service hoạt động. Khi sự cố xảy ra, kiểm tra **đúng context → Pod/Node IP → DNS → Service/EndpointSlice → TCP/HTTP tới PodIP và ClusterIP → NetworkPolicy → CNI/dataplane/flow metrics → ứng dụng**, ưu tiên quan sát không xâm lấn và chỉ thay đổi network production khi có phạm vi, bằng chứng và kế hoạch rollback rõ ràng.
