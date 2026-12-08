# Kiểm tra ClusterIP, Headless Service, NodePort và LoadBalancer theo đường truy cập

Một API đang chạy trên Kubernetes. Pod của ứng dụng báo `Ready`, lệnh `kubectl get service` cho thấy `ClusterIP 10.96.42.10` và `PORT(S) 80/TCP`. Một Pod khác gọi `http://api.demo.svc.cluster.local` thành công, nhưng máy người dùng bên ngoài không truy cập được `10.96.42.10:80`. Nhóm vận hành thử đổi Service thành `NodePort`, kết nối tới một node thì được còn node thứ hai timeout. Sau đó chuyển sang `LoadBalancer` nhưng `EXTERNAL-IP` vẫn ở trạng thái `<pending>`. Đó có thực sự là ba lỗi mạng khác nhau, hay các phép thử đang **đặt kỳ vọng sai vào phạm vi truy cập của từng kiểu Service**?

Bài thuộc chương **Kubernetes** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là chẩn đoán theo đúng đường đi: xác định triệu chứng, nguồn truy cập, DNS, địa chỉ IP và port, Service/EndpointSlice, Pod listener, node dataplane, NetworkPolicy, load balancer, TLS và HTTP. Việc phân tích dựa trên lệnh quan sát, packet capture và log; **không đổi loại Service, sửa firewall, xóa Pod hay tạo tài nguyên chỉ vì một phép thử thất bại**.

> **Môi trường ví dụ:** Namespace `demo`, Service `api`, IP Service `10.96.42.10`, Pod IP `10.244.2.17`, node `198.51.100.20` và VIP ngoài `203.0.113.50` đều giả định. Các IP `198.51.100.0/24`, `203.0.113.0/24` dành cho tài liệu, không phải đích kiểm thử thật. Không chạy lệnh tạo Pod, gửi tải, capture hay truy cập cluster chưa được cấp quyền. Output Kubernetes có thể chứa endpoint nội bộ, hostname, topology và metadata nhạy cảm; chỉ thu những trường cần thiết, không dán nguyên các Secret hay token vào báo cáo. Các ví dụ YAML chỉ để học, **không tự `kubectl apply` vào môi trường đang hoạt động**.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **ClusterIP**, **Headless Service (`clusterIP: None`)**, **NodePort** và **LoadBalancer** theo **địa chỉ mà client gọi**, thành phần giải mã/chuyển tiếp và phạm vi được kỳ vọng.
2. Theo dõi đường packet từ **client → DNS/Service VIP hoặc node/LB → dataplane → EndpointSlice → Pod IP:targetPort → ứng dụng → response**.
3. Đọc đúng `spec.type`, `spec.clusterIP`, `spec.clusterIPs`, `spec.ports[].port`, `targetPort`, `nodePort`, `selector`, `externalTrafficPolicy` và `status.loadBalancer.ingress`.
4. Giải thích vì sao **Service tồn tại không bảo đảm có backend sẵn sàng**; dùng EndpointSlice, Pod readiness, selector và port name để kiểm.
5. Phân biệt **DNS trỏ ClusterIP** với **headless DNS trả endpoint IP**, hiểu vai trò DNS cache, namespace, search path và bản ghi A/AAAA/SRV.
6. Chẩn đoán NodePort theo **node IP, node port, node firewall, routing**, tránh nhầm Pod port với published port.
7. Phân tích LoadBalancer từ **controller/cloud/MetalLB hoặc cơ chế cấp VIP** qua health check và node/backend cho đến Pod.
8. Hiểu ảnh hưởng của `externalTrafficPolicy: Cluster/Local`, `internalTrafficPolicy`, source IP, session affinity, NetworkPolicy và dual-stack.
9. Dùng lệnh `kubectl get/describe` đọc trạng thái, DNS/HTTP probe trong Pod debug **được phép**, kết hợp packet capture/log tại đúng chặng.
10. Viết nhận định có giới hạn và kế hoạch hậu kiểm thay đổi an toàn theo bốn đường truy cập.

## 2. Khái niệm nền: Service không phải chính Pod

Pod là đơn vị chạy container và sở hữu IP trong mạng cluster. Pod có thể bị thay thế, đổi IP khi rollout; một Service cung cấp **điểm tiếp cận logic** đến tập backend phù hợp. Tuy nhiên, cách Service được thể hiện và truy cập thay đổi theo `type` và `clusterIP`.

### 2.1. Các đối tượng cần tách biệt

| Đối tượng | Trả lời câu hỏi | Không thể tự chứng minh |
|---|---|---|
| **Pod IP:container port** | Backend thực ở địa chỉ nào, app nghe port nào? | Service DNS, VIP hay LB đã hoạt động |
| **Service `port`** | Client kết nối đến cổng nào của Service? | Container dùng đúng cổng này |
| **`targetPort`** | Dataplane/endpoint sẽ chuyển đến port nào của backend? | Process có socket listen trên IP:port đó |
| **ClusterIP** | VIP nội bộ cho ClusterIP/NodePort/LB khi được cấp | VIP phải routable từ Internet |
| **EndpointSlice** | Các endpoint IP/port/điều kiện readiness được gắn cho Service | Host/network policy cho phép traffic đến Pod |
| **NodePort** | Cổng trên node được cấu hình để tiếp nhận traffic | Mọi node IP phải được mọi client truy cập |
| **LoadBalancer ingress** | Địa chỉ/hostname được hạ tầng LB công bố | Cloud firewall, LB health và backend đều tốt |
| **DNS Service** | Tên được phân giải thành VIP hay endpoint | TCP/TLS/HTTP sẽ hoàn tất |
| **CNI/dataplane** | Định tuyến hoặc thực hiện Service traffic và Pod-to-Pod network | Ứng dụng trả HTTP đúng nghiệp vụ |

### 2.2. Ví dụ đường đi điển hình

```text
             Client bên trong Pod                       Client bên ngoài
                      |                                        |
        DNS api.demo.svc.cluster.local                 DNS api.example.test
                      |                                        |
             ClusterIP hoặc endpoint IP              LB VIP hoặc node IP
                      |                                        |
             Service dataplane                  External LB / NodePort
                      |                                        |
                      +------- Service selection/forwarding --+
                                         |
                               EndpointSlice ready Pod
                                         |
                              Pod 10.244.2.17:8080
                                         |
                                App TCP/TLS/HTTP
```

Sơ đồ là mô hình **điển hình**, không phải dây chuyền bắt buộc của mọi CNI hay LB: Headless DNS có thể đưa client **trực tiếp tới Pod IP**, dataplane dùng iptables/IPVS/eBPF tùy cụm, và LoadBalancer có thể forward trực tiếp đến Pod hoặc qua node tùy controller. Khi điều tra phải xác định **triển khai thực tế**, không dùng một sơ đồ chung làm bằng chứng duy nhất.

### 2.3. Tại sao một lỗi “Service không vào được” cần nêu nguồn?

- **Trong cùng Pod:** `localhost:8080` kiểm socket của chính Pod, không phải VIP hay DNS Service.
- **Pod cùng namespace:** `http://api:80` có thể dùng search domain nội bộ.
- **Pod khác namespace:** `http://api.demo.svc.cluster.local:80` kiểm đúng tên Service.
- **Node:** gọi ClusterIP có thể được dataplane hỗ trợ, nhưng điều kiện node, CNI và routing khác Pod source.
- **Máy ngoài cluster:** thường không có route tới dải ClusterIP/Pod IP; cần NodePort/LB/Gateway/Ingress hay đường truy cập do tổ chức định nghĩa.
- **Client IPv6-only:** cần kiểm DNS A/AAAA, address family, route, VIP và Service/endpoint dual-stack.

Viết “từ nguồn C1, TCP đến `10.96.42.10:80` timeout” thay vì “Kubernetes Service lỗi” nếu chưa biết C1 nằm **ở đâu** và có được kỳ vọng route tới ClusterIP hay không.

## 3. Bốn kiểu truy cập: so sánh nhanh trước khi thử

| Kiểu | Client thường kết nối tới | Backend selection/forwarding | Phạm vi mặc định cần hiểu |
|---|---|---|---|
| **ClusterIP** | Service DNS → ClusterIP:`port` | Service dataplane → EndpointSlice Pod IP:`targetPort` | Nội bộ cluster/network được thiết kế route đến VIP |
| **Headless** (`clusterIP: None`) | Service DNS → một/nhiều endpoint IP:`targetPort`/cổng thích hợp | Client chọn endpoint; **không có VIP Service mặc định** | Phụ thuộc direct route tới endpoint IP và chính sách client |
| **NodePort** | `NodeIP:nodePort`, có thể vẫn có ClusterIP | Node dataplane → backend (tùy external policy) | Qua node IP mà nguồn có route và firewall cho phép |
| **LoadBalancer** | `LB-IP/hostname:port`; thông thường có NodePort/ClusterIP hỗ trợ | LB/controller/cloud → node hoặc Pod → backend | Nguồn được phép theo LB visibility/security rules |

**Quan trọng:** `NodePort` và `LoadBalancer` là **Service types**, còn Headless là thuộc tính `clusterIP: None`. Một Service headless không có VIP để kube-proxy cân bằng theo cách thông thường; không suy rằng mọi biến thể Headless có đường truy cập tương đương ClusterIP. `ExternalName` là kiểu khác, chủ yếu DNS alias, không nằm trong bốn trường hợp của bài.

### 3.1. Một URL có thể đúng về cú pháp nhưng sai về tầng

```text
Trong Pod:
  http://api.demo.svc.cluster.local:80      # Service port
  http://10.244.2.17:8080                   # Pod IP + app targetPort

Bên ngoài cluster:
  http://198.51.100.20:30080                # Node IP + NodePort
  http://203.0.113.50:80                    # LB IP + Service port

Sai kỳ vọng phổ biến:
  http://203.0.113.50:30080                 # LB IP + nodePort (trừ thiết kế đặc biệt)
  http://198.51.100.20:8080                 # NodeIP + Pod targetPort (không tự có publish)
  http://10.96.42.10:80 từ Internet        # ClusterIP không tự được route công khai
```

Đây là ví dụ port phổ biến, không phải IP/cổng của bất cứ cluster cụ thể. Hãy lấy mapping thực từ `kubectl get svc` và trạng thái backend trước khi chạy test.

## 4. ClusterIP: VIP nội bộ và backend được chọn bởi dataplane

### 4.1. Cấu hình minh họa

```yaml
apiVersion: v1
kind: Service
metadata:
  name: api
  namespace: demo
spec:
  type: ClusterIP
  selector:
    app: api
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
```

Khi Service được tạo hợp lệ, cluster control plane thường cấp một **ClusterIP** trong Service CIDR (ví dụ `10.96.42.10`). Client trong cluster gọi `api.demo.svc.cluster.local:80`, DNS trả VIP; dataplane điều phối tới endpoint backend, chẳng hạn `10.244.2.17:8080`. `port: 80` không buộc ứng dụng trong container lắng nghe 80; **`targetPort: 8080` mới là cổng backend**.

### 4.2. Kiểm tra theo từng chặng

1. Service `api` có type ClusterIP, VIP và `port:80` không?
2. DNS tên Service trả đúng VIP theo namespace/cluster domain không?
3. EndpointSlice có địa chỉ và port ứng dụng phù hợp, endpoint nào Ready?
4. Gói từ Pod client tới VIP có được Service dataplane xử lý/đi tới backend không?
5. Pod backend có socket listen trên IP:8080 và chấp nhận traffic từ client/proxy không?
6. Nếu TCP hoàn tất mà HTTP 503/404, kiểm proxy/app backend, không tiếp tục gọi lỗi VIP.

**ClusterIP thường không được thiết kế để client Internet gọi trực tiếp**. Nếu một client ở bên ngoài không route đến `10.96.42.10`, đó có thể là **đúng thiết kế**. Đừng đổi firewall “cho phép mọi nguồn vào Service CIDR” chỉ để chứng minh ClusterIP hoạt động từ WAN.

### 4.3. Service name ngắn phụ thuộc namespace/search path

Từ Pod trong namespace `demo`, tên ngắn `api` có thể được resolver thử dưới `demo.svc.cluster.local`. Từ Pod namespace `tools`, `api` lại được tìm trong `tools` trước; nếu cluster domain khác `cluster.local`, FQDN cũng thay đổi. Khi debug, so **FQDN cụ thể** và DNS response, không giả định tên ngắn là toàn cục.

## 5. Headless Service: DNS trả endpoint, không trả Service VIP

### 5.1. Cấu hình minh họa

```yaml
apiVersion: v1
kind: Service
metadata:
  name: api-headless
  namespace: demo
spec:
  clusterIP: None
  selector:
    app: api
  ports:
    - name: http
      port: 8080
      targetPort: 8080
      protocol: TCP
```

`clusterIP: None` yêu cầu **không cấp VIP Service**. Với Headless Service có selector và endpoint phù hợp, DNS thường trả **một hoặc nhiều Pod endpoint IP (A/AAAA)**, thay vì một ClusterIP. Client kết nối **trực tiếp tới Pod IP:port**; điều kiện thành công phụ thuộc route, NetworkPolicy, readiness, endpoint lifecycle và lựa chọn địa chỉ của client.

### 5.2. Điều gì thay đổi khi bỏ Service VIP?

```text
ClusterIP:
  DNS api -> 10.96.42.10
  client -> VIP:80 -> dataplane -> Pod IP:8080

Headless:
  DNS api-headless -> [10.244.2.17, 10.244.3.21, ...]
  client -> Pod IP:8080 (client chọn địa chỉ)
  KHÔNG có một VIP headless mặc định để kube-proxy chuyển tiếp
```

Với headless, kube-proxy không có một ClusterIP cho Service ấy để dịch vụ traffic theo mô hình VIP; do đó không thể chẩn đoán bằng cách tìm DNAT rule cho `clusterIP: None`. Hãy kiểm **DNS records**, EndpointSlice, client address selection và direct Pod reachability. Nếu client không hỗ trợ fallback khi endpoint hỏng hoặc cache DNS lâu, nó có thể lỗi dù còn endpoint khác tốt.

### 5.3. StatefulSet và headless DNS

Headless thường được dùng làm service governing StatefulSet để cung cấp tên Pod ổn định theo ordinal, ví dụ `db-0.db-headless.demo.svc.cluster.local`. Tên có thể ổn định, **IP Pod vẫn có thể thay** khi recreate. DNS records cho endpoint sẵn sàng tuân theo readiness và cài đặt như `publishNotReadyAddresses`; một số ứng dụng StatefulSet cần khám phá peer trước readiness để hình thành cụm, nên có thể cấu hình publishNotReadyAddresses theo thiết kế. **Không tự bật** thuộc tính này để “sửa DNS rỗng” vì nó có thể hướng client tới Pod chưa phục vụ được.

### 5.4. Headless Service không có selector

Một Headless Service **không có selector** có thể cần EndpointSlice do operator/controller quản lý; control plane không tự suy Pod selector/EndpointSlice nếu không khai selector. Khi tra thấy DNS rỗng, kiểm **có nguồn endpoint hợp lệ không**, label liên kết Service, addressType, port và endpoint conditions. Không tự tạo Endpoints/EndpointSlice production khi chưa có owner.

## 6. NodePort: kết nối đến IP của node và port được cấp

### 6.1. Cấu hình và hai cổng khác nhau

```yaml
apiVersion: v1
kind: Service
metadata:
  name: api-node
  namespace: demo
spec:
  type: NodePort
  selector:
    app: api
  ports:
    - name: http
      port: 80
      targetPort: 8080
      nodePort: 30080
      protocol: TCP
```

Đường đi điển hình:

```text
Client outside -> Node 198.51.100.20:30080
                   |
                node Service dataplane
                   |
                Pod 10.244.2.17:8080
```

`nodePort` phải thuộc phạm vi mà cluster cấu hình (mặc định thường là `30000–32767`, có thể thay đổi). `port:80` là Service port cho ClusterIP; `targetPort:8080` là backend; `nodePort:30080` mới là port mà client dùng cùng **NodeIP**. Đừng đọc `80:30080/TCP` trong `kubectl get svc` rồi thử `NodeIP:80` hoặc `NodeIP:8080`.

### 6.2. “NodePort trên mọi node” cần hiểu có điều kiện

NodePort thường được cấu hình để tiếp nhận traffic tới các địa chỉ node phù hợp, ngay cả khi backend ở node khác, **nếu** dataplane, route và `externalTrafficPolicy` cho phép. Nhưng thực tế có thể hạn chế bởi:

- **NodePort address selection** hoặc cài đặt nodePortAddresses trong `kube-proxy` hay dataplane thay thế.
- **Node firewall/security group/ACL** khác nhau giữa các node hoặc subnet.
- **externalTrafficPolicy: Local**: node không có endpoint local phù hợp có thể **không** chuyển tiếp tới Pod ở node khác.
- CNI eBPF/implementation và cách kube-proxy được thay thế, node routing và source IP handling.
- Một node không có external routable IP; client không thể tới dù NodePort tồn tại.

Vì vậy không kết luận “Service hỏng” chỉ vì thử một node không được phép/không có local endpoint. Ghi **NodeIP, source client, nodePort, protocol và endpoint placement** cho từng phép thử.

### 6.3. `ss LISTEN` trên node có thể không hiện NodePort

Nhiều implementation NodePort xử lý qua **kernel dataplane** như iptables/IPVS/eBPF chứ không yêu cầu tiến trình user-space lắng nghe trên `NodeIP:nodePort`. Do đó `ss -lntp` trên node **không thấy :30080 không chứng minh NodePort chưa cấu hình**. Kiểm Service spec, dataplane và packet trajectory thực; các công cụ tùy CNI có thể cung cấp counters/log riêng.

## 7. LoadBalancer: địa chỉ do tầng hạ tầng cung cấp

### 7.1. Cấu hình và trạng thái

```yaml
apiVersion: v1
kind: Service
metadata:
  name: api-public
  namespace: demo
spec:
  type: LoadBalancer
  selector:
    app: api
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
```

Loại `LoadBalancer` yêu cầu Kubernetes/cloud/controller phù hợp cấp hoặc gắn địa chỉ frontend. Khi controller hoàn tất, `status.loadBalancer.ingress` có thể chứa **IP** hoặc **hostname**; ví dụ `203.0.113.50`. Client ngoài gọi **LB IP/hostname:Service port 80**, không mặc định gọi LB IP:nodePort.

Một Service loại LoadBalancer thường cũng có ClusterIP, và có thể có nodePorts. Tuy nhiên một số cấu hình/implementation cho phép `allocateLoadBalancerNodePorts: false` khi LB **định tuyến trực tiếp tới Pod** hoặc có cơ chế riêng; không mặc định mọi LoadBalancer bắt buộc qua NodePort.

### 7.2. Đường đi phụ thuộc hạ tầng

```text
          External client
                |
       LB public/private VIP:80
                |
      Cloud LB / on-prem LB controller
             /            \
   NodeIP:nodePort      PodIP:targetPort
     (một cách)          (một cách)
          \              /
            Ready endpoint
                |
          TCP/TLS/HTTP app
```

Phải xác định **LB controller, public/private exposure, health checks, target registration và security policy**, không dự đoán từ `type: LoadBalancer`. Một số LB chỉ hoạt động nội bộ VPC, dù có địa chỉ ingress; một số yêu cầu cấu hình cloud riêng, VIP L2/BGP (ví dụ LB controller on-prem) hoặc node route hợp lệ.

### 7.3. Vì sao `EXTERNAL-IP: <pending>` không nhất thiết là lỗi Pod?

`<pending>` thường nghĩa là **chưa có địa chỉ LB được ghi vào Service status**. Có thể cluster không có controller LB, controller chưa cấp IP, thiếu quota/permission, thiếu pool địa chỉ, hoặc cấu hình annotation/class không khớp. Chẩn đoán bằng events và status/controller logs theo quyền, **không đổi Pod targetPort** chỉ vì chưa cấp VIP.

Nếu một LB có IP nhưng client TCP timeout, phân tích **client→VIP**, LB listener/firewall, target health và route tới node/Pod. Nếu LB TCP OK nhưng trả HTTP 502/503, xem proxy/LB/backend logs; không nói “VIP chưa tồn tại” khi đã có responder.

## 8. DNS nội bộ: ClusterIP và Headless trả lời khác nhau

### 8.1. Những tên thường cần kiểm

Trong cluster có domain ví dụ `cluster.local`, Kubernetes DNS có thể phân giải:

```text
api.demo.svc.cluster.local       -> A 10.96.42.10 (ClusterIP IPv4)
api-headless.demo.svc.cluster.local
                                -> A 10.244.2.17, 10.244.3.21 (Pod IP)
api                           -> search suffix của namespace Pod đang dùng
api.demo                       -> có thể mở rộng sang svc.cluster.local
```

Không mặc định mọi cluster dùng `cluster.local` hay cùng DNS policy: đọc `/etc/resolv.conf` trong Pod và cấu hình DNS của cluster theo quyền. `ndots`/search domains có thể tạo nhiều query khi thử hostname rút gọn; một tên sai namespace có thể vô tình resolve tới Service khác hoặc không resolve.

### 8.2. A, AAAA và SRV không có cùng ý nghĩa

| Query | ClusterIP Service | Headless Service |
|---|---|---|
| **A/AAAA** | Thường IP Service thuộc family tương ứng | Thường IP endpoint thích hợp, không có VIP |
| **SRV** cho named port | Mô tả port và tên mục tiêu Service theo DNS convention | Có thể trả các mục tiêu endpoint/Pod name cho port đã đặt tên |
| **Không có backend ready** | VIP record có thể vẫn có, tùy DNS config | Có thể không có endpoint address được công bố |
| **Client cache** | Thường giữ VIP ổn định qua thay Pod | Có thể giữ Pod IP cũ khi EndpointSlice/Pods đổi |

Với Headless, DNS record có thể thay rất nhanh trong rollout hoặc khi readiness đổi; app phải có cơ chế retry/re-resolve/fallback phù hợp. Một kết quả DNS từng thành công không chứng minh endpoint IP đó vẫn còn hợp lệ lúc TCP connect. Với StatefulSet peer discovery, `publishNotReadyAddresses` có thể được dùng theo thiết kế, làm DNS công bố địa chỉ ngay cả trước khi app sẵn sàng: **DNS được trả không đồng nghĩa TCP ready**.

### 8.3. Lỗi DNS khác lỗi Service dataplane

- `NXDOMAIN`, `SERVFAIL` hoặc timeout từ DNS resolver: kiểm CoreDNS, DNS policy, search path, network tới DNS, không tự gọi lỗi NodePort.
- FQDN trả **ClusterIP đúng** nhưng kết nối timeout: DNS có thể tốt; chuyển sang EndpointSlice, dataplane, NetworkPolicy, Pod listener.
- Headless FQDN trả Pod IP nhưng TCP refused: client đã bỏ qua VIP; xem Pod IP:port, readiness/app bind, hostNetwork/policy.
- DNS resolver trả địa chỉ IPv6 nhưng client không có IPv6 route: phân biệt **DNS được cấp IP** với **đường IP thực tế**.

Để so, thử **FQDN** và **IP đích đã xác minh** từ cùng một Pod/client có quyền. Không bỏ DNS khỏi điều tra nếu endpoint có thể đổi trong lúc test.

## 9. Ba loại port: `port`, `targetPort` và `nodePort`

### 9.1. Bảng giải mã đúng YAML

```yaml
spec:
  type: NodePort
  selector:
    app: api
  ports:
    - name: web
      protocol: TCP
      port: 80
      targetPort: http
      nodePort: 30080
```

| Field | Ý nghĩa | Phép kiểm |
|---|---|---|
| `port: 80` | Client dùng Service VIP/LB ở TCP/80 | `curl service:80` hoặc LB:80 |
| `targetPort: http` | Backend port được tìm theo **tên container port** `http` của các Pod được chọn | `kubectl get pod -o yaml` và EndpointSlice resolved ports |
| `nodePort: 30080` | Client tới NodeIP:30080 cho Service NodePort | Kiểm per-node reachability/firewall/policy |
| `protocol: TCP` | Mapping thuộc TCP, không mặc định UDP | UDP service/route kiểm riêng |
| `name: web` | Tên Service port dùng khi nhiều port/SRV | Không nhất thiết bằng targetPort name |

Nếu `targetPort` là số như 8080, đối chiếu app socket. Nếu `targetPort` là chuỗi như `http`, Kubernetes cần tìm named container port thích hợp trong Pod template để xây endpoint port. Sai tên, thiếu container port, rollout có nhiều tên khác nhau hoặc selector không khớp có thể khiến EndpointSlice port không đúng/không hữu dụng; **đọc EndpointSlice ports** thay vì chỉ nhìn Service YAML.

### 9.2. `containerPort` không tự mở socket

`containerPort: 8080` trong Pod spec là metadata và hỗ trợ named port/khai báo, **không khởi động process hay buộc app listen**. App có thể chỉ bind `127.0.0.1:8080` trong Pod network namespace, trong khi Service forwarding thường đến Pod IP:8080. Giống container Docker, loopback-only listener có thể cho phép Pod tự gọi `localhost` nhưng Service đến Pod IP bị refused.

### 9.3. Protocol và app layer phải khớp

TCP/80 Service có thể forward đến container TCP/8080 HTTP. Nếu app thực chỉ nghe TLS/8443 nhưng Service chuyển vào 8080 HTTP, TCP có thể kết nối một process khác hoặc TLS báo `wrong version number`. `protocol: UDP` trên Service không đồng nghĩa TCP/port tương ứng cũng mở. Với gRPC/HTTP2 hoặc QUIC/HTTP3, xác định chính xác **TCP hay UDP**, TLS terminator, SNI, ALPN và port từng chặng.

Khi Service có nhiều ports, **tên port** giúp định danh giao thức, nhưng không phải bằng chứng ứng dụng phục vụ đúng protocol. Một port được gọi `https` trong YAML không tự bật TLS trong container.

## 10. Selector, EndpointSlice và readiness: backend có thật không?

### 10.1. Đường kết nối từ selector tới endpoint

```text
Service selector:
  app=api
      |
      v
Pods in namespace demo with matching labels
      |
      v
EndpointSlice controller / operator
  addresses: [10.244.2.17, ...]
  ports: [8080/TCP]
  conditions: ready, serving, terminating
      |
      v
Service dataplane hoặc headless DNS
```

Service có selector thông dụng sẽ được controller quản lý EndpointSlices phù hợp. Không có Pod matching labels, readiness chưa đạt hoặc endpoint không được công bố có thể khiến Service **không có backend khả dụng**. EndpointSlice là nguồn cần ưu tiên khi debug hiện đại, vì API `Endpoints` cũ có giới hạn/đang dần nhường chỗ; một endpoint list trống ở client side có thể do quyền RBAC hoặc sai namespace, cần xác minh.

### 10.2. Conditions không chỉ có một cờ

| Condition | Ý nghĩa thực dụng | Cảnh báo |
|---|---|---|
| `ready` | Endpoint được xem như sẵn sàng dùng trong chọn backend thông thường | Có thể ảnh hưởng bởi publishNotReadyAddresses |
| `serving` | Endpoint hiện có thể phục vụ dù có thể đang terminating | Hữu ích khi phân tích graceful draining |
| `terminating` | Endpoint/Pod đang kết thúc vòng đời | Không coi traffic mới nên luôn được gửi tới |
| `nodeName`/`zone` | Vị trí endpoint trong cluster | Dùng để xét Local policy và topology |
| AddressType IPv4/IPv6 | Họ địa chỉ của endpoint trong Slice | Không trộn sai family khi debug dual-stack |

Theo mô hình phổ biến, `ready` phản ánh endpoint có thể được chọn cho traffic bình thường; endpoints đang terminating thường không được chọn làm traffic mới, nhưng dataplane/controller có thể xử lý draining và trường hợp tất cả endpoints local đang kết thúc theo chính sách. `publishNotReadyAddresses` cũng có thể làm biểu hiện readiness khác trực giác; do đó **kiểm cả conditions và lifecycle Pod**, không kết luận từ một cờ rời rạc.

### 10.3. EndpointSlice có thể nhiều bản, không chỉ một

EndpointSlices được phân mảnh theo số lượng endpoint, port, address family và controller; một Service có thể gắn nhiều EndpointSlices. Đừng chỉ đọc Slice đầu tiên rồi khẳng định chỉ có một Pod. Label liên kết Service thường là `kubernetes.io/service-name=api` trong đúng namespace. Ngoài selector-based Service còn có EndpointSlice **do người vận hành/controller tự quản**, cần kiểm quản lý/owner và tính hợp lệ.

### 10.4. Pod Ready ≠ app TCP trên targetPort OK 100%

Readiness probe có thể dùng một cổng/path khác cổng người dùng, sidecar có thể trả health thay app, hoặc probe chỉ thành công lúc trước nhưng app quá tải ngay sau đó. Một Pod báo Ready không chứng minh TLS/HTTP nghiệp vụ đã tốt từ mọi nguồn; điều kiện readiness là **một tín hiệu**. Ngược lại Pod chưa Ready có thể vẫn listen TCP nhưng không được Service chọn. Chẩn đoán cần đối chiếu **Pod listener + readiness + EndpointSlice ports + thực tế TCP**.

## 11. `externalTrafficPolicy` và `internalTrafficPolicy`: đường nào chọn Pod nào?

### 11.1. ExternalTrafficPolicy Cluster

Với Service NodePort/LoadBalancer, `externalTrafficPolicy: Cluster` cho phép dataplane chọn backend ở node khác trong cluster (theo implementation), thường tối ưu khả năng phục vụ trên nhiều node nhưng có thể **thay đổi/che client source IP** do SNAT/forwarding. Không khẳng định mọi implementation luôn SNAT; LB hoặc CNI có thể có cơ chế khác.

```text
External client -> Node A:30080 -> Service dataplane
                              -> Pod on Node B:8080
                              -> response through configured path
```

Nếu Node A không có local endpoint, nó vẫn **có thể** phục vụ khi có endpoint ở Node B và dataplane/routing/firewall đúng. Nếu tất cả endpoint không ready, mọi node có thể fail.

### 11.2. ExternalTrafficPolicy Local

`externalTrafficPolicy: Local` yêu cầu traffic đến từ bên ngoài tại node được xử lý bởi **local endpoints**, không proxy qua node khác. Khi một node **không có eligible local endpoint**, NodePort tới node ấy có thể fail/drop, dù Service có endpoint Ready trên node khác.

```text
Node A: Pod api-1 Ready, Local endpoint available
  Client -> Node A:30080 -> api-1 -> OK

Node B: no local api endpoint
  Client -> Node B:30080 -> cannot forward to Node A under Local -> FAIL
```

Local policy thường giúp **giữ source IP gốc** tới backend khi đường LB và dataplane không SNAT, nhưng không bảo đảm tuyệt đối nếu upstream LB/proxy tự thay source IP. Để kiểm, so node endpoint placement, Service policy, nodePort packet trace và log backend peer IP.

### 11.3. LoadBalancer healthCheckNodePort khi Local

Với LoadBalancer phù hợp cấu hình `externalTrafficPolicy: Local`, Kubernetes có thể cấp `healthCheckNodePort` để LB/controller kiểm node nào có backend local đáp ứng. Nếu LB tiếp tục gửi traffic tới node **không có local endpoint**, có thể xảy ra lỗi theo tỉ lệ node, nhất là lúc rollout/scale-down. Xem controller/LB target health, nodePod placement và Service events; không sửa readiness hoặc ép mọi Pod lên mọi node chỉ để làm health-check xanh nếu thiết kế không cần.

### 11.4. InternalTrafficPolicy Local

`internalTrafficPolicy: Local` có thể giới hạn **traffic nội bộ ClusterIP** ở backend local trên cùng node. Nếu Pod client ở Node B không có local endpoint, Service truy cập từ B có thể **không có backend** dù Pod Ready trên Node A. Đây không đồng nghĩa lỗi CoreDNS hay network partition. Kiểm source Pod đang ở node nào, Service internal policy, EndpointSlice `nodeName` và phạm vi yêu cầu ứng dụng.

### 11.5. Session affinity và topology hints

`sessionAffinity: ClientIP` hoặc các tính năng gợi ý topology có thể tác động cách chọn endpoint và phân bố traffic, tùy cluster/dataplane. Một Pod lỗi có thể khiến **chỉ một nhóm client** gặp lỗi liên tục nếu affinity giữ họ về cùng backend. Khi điều tra, ghi client IP/endpoint chọn được và đừng tự cho traffic luôn được chia đều. Topology hints là **gợi ý phục vụ**, không thay thế những điều kiện cứng kiểu external/internal policy Local.

## 12. IPv4, IPv6 và dual-stack Service

### 12.1. Service family và endpoints phải khớp

Kubernetes hỗ trợ các trường như `ipFamilyPolicy`, `ipFamilies` và `clusterIPs` trên cụm có cấu hình phù hợp:

```yaml
spec:
  ipFamilyPolicy: PreferDualStack
  ipFamilies:
    - IPv4
    - IPv6
  # clusterIPs sẽ được cấp theo cấu hình cụm nếu yêu cầu hợp lệ
```

`SingleStack`, `PreferDualStack` và `RequireDualStack` có ý nghĩa khác nhau; **đừng áp cấu hình ví dụ nếu cluster chưa hỗ trợ dual-stack**. Một Service có ClusterIP IPv4 không tự có IPv6 VIP. Headless DNS có thể trả A/AAAA cho endpoint thuộc family phù hợp, trong khi NodePort/LB IPv4 và IPv6 có thể cần node addresses, forwarding, LB VIP, firewall và Pod IP family riêng.

### 12.2. Ví dụ lỗi phân họ

- Client IPv6-only resolve A của ClusterIP IPv4 nhưng không có NAT64/dual-stack route → thất bại trước Pod.
- LoadBalancer có IPv4 ingress hoạt động nhưng IPv6 frontend không được cấp/không được công bố → `curl -6` lỗi dù `curl -4` tốt.
- Service dual-stack trả cả A/AAAA, nhưng EndpointSlice family IPv6 rỗng/Pods không có IPv6 IP → backend selection theo family có thể khác.
- ClusterIP dual-stack hoạt động từ Pod nhưng NodePort chỉ reachable trên một tập node IPv6 addresses → kiểm nodePort address selection và firewall theo family.

**Không dùng một lệnh `curl -4` thành công để kết luận IPv6 hoạt động**. Với HTTPS, giữ nguyên FQDN/SNI và certificate validation khi ép family/IP, không vô hiệu xác thực chỉ để thử.

## 13. Service dataplane: kube-proxy, IPVS, iptables, nftables hoặc eBPF

Service VIP và NodePort được xử lý theo **đường thực thi dataplane của cluster**, có thể khác giữa phiên bản Kubernetes và CNI:

- **kube-proxy iptables**: tạo rule NAT/filter phù hợp, không yêu cầu listener user-space trên VIP/NodePort.
- **kube-proxy IPVS**: sử dụng virtual services và backend destinations theo kernel IPVS.
- **kube-proxy nftables** hoặc implementation khác: dùng cơ chế rule khác, phụ thuộc môi trường.
- **CNI/eBPF service replacement**: service load balancing có thể do dataplane eBPF thực hiện, kube-proxy bị tắt hoặc chỉ quản một phần.
- **Proxy/LB ngoài Kubernetes**: source→NodePort hoặc direct-to-Pod có thêm thiết bị health/security riêng.

**Không mặc định `iptables -t nat -L` là nguồn chân lý của mọi cluster.** Rule nhìn thấy trên một node có thể không phản ánh mọi node, và container chạy hostNetwork, NAT64, hairpin, overlay, DSR hoặc policy routing có thể thay đường phản hồi. Cần biết component thật, ghi node/CNI mode và dùng lệnh chỉ đọc phù hợp khi được cấp quyền.

### 13.1. Kubernetes NetworkPolicy và CNI

`NetworkPolicy` chọn Pod, ingress/egress peers, ports và có thể làm thay đổi khả năng truy cập Pod IP:targetPort; mức thực thi phụ thuộc CNI có hỗ trợ policy. Một Pod client gọi được DNS nhưng TCP tới backend timeout có thể do egress/ingress policy hoặc dataplane. **NetworkPolicy thường áp dụng cho traffic Pod**, còn xử lý traffic từ host/network namespace/LB có ngoại lệ triển khai. Không giả định policy của namespace A tự động cho phép namespace B chỉ vì Service DNS resolve.

### 13.2. Vì sao traceroute tới VIP chưa chắc hữu ích?

ClusterIP là **VIP ảo** được xử lý bởi dataplane, không nhất thiết là interface sở hữu IP và có thể không phản hồi ICMP Echo. `ping 10.96.42.10` thất bại không chứng minh TCP tới Service port bị lỗi. Dùng **TCP/HTTP probe trên đúng Service port** để đánh giá dịch vụ và đọc dataplane counters/capture khi cần.

## 14. Chọn đường truy cập cần kiểm: ma trận nguồn × đích

| Nguồn / địa chỉ đích | ClusterIP:80 | Headless PodIP:8080 | NodeIP:30080 | LB VIP:80 |
|---|---|---|---|---|
| Pod namespace `demo` | Thường có thể, nếu policy/route tốt | Có thể, nếu DNS/endpoint/route tốt | Có thể nhưng không phải phép thử chính; tùy node route/ACL | Tùy thiết kế hairpin/external LB |
| Pod namespace khác | Tùy DNS/policy, thường có thể với FQDN | Tùy endpoint route/NetworkPolicy | Tùy node routing, không mặc định cần thử | Tùy NAT/hairpin/cloud |
| Node trong cluster | Có thể phụ thuộc dataplane triển khai | Pod IP có thể routable từ node | NodeIP:nodePort theo policy | Tùy load balancer/hairpin |
| Máy LAN/VPN ngoài cluster | Không mặc định | Không mặc định route Pod CIDR | Khi NodeIP/port được mở và có route | Khi LB được công bố tới mạng ấy |
| Client Internet | Không mặc định | Không mặc định | Chỉ khi node IP/port public và được bảo vệ | Khi LB public và firewall/LB policy cho phép |

**Không có dấu “luôn thành công” cho mọi hàng.** Ma trận mô tả **đường có thể hợp lệ khi thiết kế cho phép**, không khuyến nghị mở NodePort ra Internet. Trước khi gọi kết quả FAIL, phải xác định **phép thử có được kỳ vọng hoạt động không**.

## 15. Thu bằng chứng bằng `kubectl`: không sửa tài nguyên trước

### 15.1. Chốt đúng cluster, namespace và Service

```bash
# READ-ONLY: xác minh context và danh sách namespace/service liên quan
kubectl config current-context
kubectl -n demo get service
kubectl -n demo get service api -o wide
kubectl -n demo describe service api
```

`kubectl config current-context` có thể trỏ tới cluster production từ laptop; luôn xác nhận quyền, namespace và cửa sổ trước khi probe hay debug. `describe service` hữu ích để thấy type, ClusterIP, port, targetPort, nodePort, selector, external traffic policy, LoadBalancer ingress và events, nhưng **trường hiển thị phụ thuộc version**. Không suy từ một dòng `Endpoints: <none>` trong output nếu EndpointSlice/selector hoặc read permission chưa được xác nhận.

### 15.2. EndpointSlices, Pods, labels và node placement

```bash
# Với Service selector app=api; đổi selector theo Service thật
kubectl -n demo get pods -l app=api -o wide
kubectl -n demo get endpointslices \
  -l kubernetes.io/service-name=api -o wide

# Nếu cần xem conditions, port/targetRef/nodeName theo quyền
kubectl -n demo get endpointslices \
  -l kubernetes.io/service-name=api -o yaml

# Read-only: xem tình trạng Pod cụ thể và warning/events
kubectl -n demo describe pod api-7c9b89d4c7-abc12
kubectl -n demo get events --sort-by=.lastTimestamp
```

Tên Pod ở đây là ví dụ. `get endpointslices -o wide` chỉ tóm tắt; để phân tích readiness/serving/terminating và named port, cần xem **đúng Slice và trường endpoints/ports**. Một Service có thể có nhiều EndpointSlices, nên không dừng sau khi thấy một Slice rỗng. `kubectl get endpoints` là API lịch sử; với số endpoint lớn và môi trường mới, ưu tiên EndpointSlice.

Nếu `kubectl` trả `Forbidden`, đó là **RBAC của người điều tra**, không tự chứng minh Service không có endpoint. Không đổi RBAC hoặc cấp cluster-admin chỉ để debug một ticket; đề nghị người có quyền xác minh trường thiếu.

### 15.3. Tập trung vào Service field thay vì in mọi YAML

```bash
kubectl -n demo get svc api \
  -o jsonpath='{.spec.type}{"\n"}{.spec.clusterIP}{"\n"}{.spec.ports}{"\n"}{.spec.externalTrafficPolicy}{"\n"}'

kubectl -n demo get svc api \
  -o jsonpath='{.spec.selector}{"\n"}{.spec.internalTrafficPolicy}{"\n"}{.status.loadBalancer.ingress}{"\n"}'

kubectl -n demo get pods -l app=api \
  -o custom-columns='NAME:.metadata.name,NODE:.spec.nodeName,IP:.status.podIP,READY:.status.containerStatuses[*].ready'
```

Các ví dụ shell dùng dấu nháy kiểu POSIX; trên PowerShell/cmd có thể cần sửa quoting/escaping. Những field policy không xuất hiện có thể vì type/default/version khác nhau; **không mặc định giá trị trống nghĩa là traffic policy tự chọn tùy ý**. Hãy kiểm Kubernetes API defaults có hiệu lực và dataplane thực, không suy từ cách lệnh in.

### 15.4. Đối chiếu lịch rollout

```bash
kubectl -n demo get deployment -l app=api
kubectl -n demo get pods -l app=api -o wide
kubectl -n demo describe deployment api
```

Trong rollout, các Pod có thể `Terminating`, `NotReady`, EndpointSlice cập nhật không cùng khoảnh khắc với kết nối TCP, và cache DNS tồn tại ngắn. Ghi **timestamp và resource generation/revision** cho phép thử; không kết luận theo một snapshot sau khi lỗi đã qua. Không chạy `kubectl rollout restart` để xóa một symptom chưa phân tích.

## 16. Thử từ Pod: phân biệt DNS, ClusterIP và Pod IP

### 16.1. Chọn nguồn Pod được phép

Nếu có sẵn Pod công cụ `toolbox` trong namespace `demo` và image chứa `getent`/`nslookup`/`curl`, có thể kiểm:

```bash
# Không tạo resource; chạy lệnh đọc/probe nhẹ trong Pod đã được phép
kubectl -n demo exec toolbox -- cat /etc/resolv.conf
kubectl -n demo exec toolbox -- nslookup api.demo.svc.cluster.local

# Probe Service VIP theo đúng Service port
kubectl -n demo exec toolbox -- \
  curl --noproxy '*' -v --connect-timeout 3 --max-time 10 \
  http://api.demo.svc.cluster.local:80/health

# Probe trực tiếp một Pod IP đã xác nhận ở EndpointSlice
kubectl -n demo exec toolbox -- \
  curl --noproxy '*' -v --connect-timeout 3 --max-time 10 \
  http://10.244.2.17:8080/health
```

Đây là phép thử **trên Pod công cụ đã tồn tại**, không giả định mọi image có `bash`/`curl`/`nslookup`. Với distroless container, `kubectl exec -- sh` có thể thất bại đơn giản vì không có shell; đó **không phải lỗi Service**. Một ephemeral debug container hay Pod test mới sẽ **thay đổi cluster** và cần quyền/phê duyệt riêng, không tạo tự động trong production.

### 16.2. Cách đọc ba kết quả

| DNS | Service VIP TCP | Pod IP TCP | Điều nên kiểm |
|---|---|---|---|
| FAIL | Không kiểm được qua tên | Pod IP OK | CoreDNS, resolv.conf, search path, DNS egress |
| OK | FAIL | Pod IP OK | Service dataplane, policy, Service port/targetPort, endpoint selected |
| OK | FAIL | Pod IP FAIL | App listener, readiness, CNI Pod routing, NetworkPolicy, port |
| OK | OK | Pod IP tới backend cụ thể FAIL | Service có thể chọn **backend khác**; kiểm đúng endpoint đang lỗi |
| Headless DNS trả Pod IP | Không có ClusterIP để thử | Một Pod fail, Pod khác OK | Client DNS selection, endpoint health, stale cache |
| OK | TCP OK, HTTP 503 | Pod IP HTTP 200 | Proxy/Service backend selection, request path, khác biệt target Pod |

Một Service có nhiều Pod có thể chọn backend tốt làm `curl Service VIP` OK, trong khi **một Pod IP khác hỏng**. Để kiểm hết backend, cần ma trận theo từng endpoint được cấp phép và xem ứng dụng log/requests; không gửi hàng nghìn request để “chạm đủ Pod” trên production.

### 16.3. Kiểm listener bên trong Pod thật

```bash
# Chỉ khi Pod app có ss và bạn được phép exec
kubectl -n demo exec api-7c9b89d4c7-abc12 -- ss -lntp

# Nếu container có nhiều container, chỉ rõ -c <container-name>
kubectl -n demo logs api-7c9b89d4c7-abc12 \
  --container api --tail=80 --timestamps
```

Các container trong **cùng Pod** chia sẻ network namespace và IP: `localhost` giữa sidecar/app có thể chung. Nhưng một app chỉ bind `127.0.0.1:8080` trong Pod vẫn có thể **không nhận** Service-forwarded traffic tới **PodIP:8080** từ Pod khác. Nếu sidecar proxy chuyển tiếp, sơ đồ có thêm hop; xác minh port và process cụ thể.

## 17. Thử từ node và từ client ngoài cluster

### 17.1. NodePort phải thử đúng `NodeIP:nodePort`

```bash
# READ-ONLY: node addresses/status/placement theo quyền
kubectl get nodes -o wide
kubectl -n demo get svc api-node -o wide
kubectl -n demo get pods -l app=api -o wide

# Chỉ trên client/máy lab được cấp quyền truy cập NodePort này
curl --noproxy '*' -v --connect-timeout 3 --max-time 10 \
  http://198.51.100.20:30080/health
```

Nếu NodePort của Node A OK, Node B FAIL, so `externalTrafficPolicy`, endpoint node placement, NodeIP bound addresses, firewall/security group per-node và route từ client. Chỉ phân tích **NodeIP thực** thuộc interface được phép; node internal/private IP có thể không routable từ Internet.

### 17.2. LoadBalancer phải thử frontend và đích thực

```bash
kubectl -n demo get svc api-public -o wide
kubectl -n demo describe svc api-public

# Trên client mạng được phép; chỉ khi LB IP đã có và được route
curl --noproxy '*' -v --connect-timeout 3 --max-time 10 \
  http://203.0.113.50:80/health
```

Nếu LB cung cấp hostname thay IP, dùng đúng hostname và DNS view. Nếu HTTPS sau LB termination, kiểm FQDN/SNI/cert và ingress/listener 443 theo cấu hình thực; **không đổi `http://` thành `https://` rồi gọi cùng một phép thử**. Từ Pod trong cluster gọi lại public LB VIP có thể gặp hairpin/SNAT restrictions; một phép thử **qua LB từ nội bộ** không thay thế client bên ngoài thật.

### 17.3. Phân biệt quy tắc về đích và nguồn

Một LB là **internal** có thể cho kết nối từ VPC/VPN nhưng timeout từ Internet: đây có thể là mục đích cấu hình. NodePort có thể chỉ mở từ subnet LB, không cho người dùng gọi trực tiếp NodeIP; thử từ máy quản trị ngoài subnet rồi thất bại không chứng minh kube-proxy hỏng. Luôn ghi source IP, routing zone, security group, allowlist và mục đích exposure trước khi phân loại PASS/FAIL.

## 18. Phân tích lỗi theo tầng: DNS → IP → TCP → TLS → HTTP

| Dấu hiệu trên client | Tầng đầu tiên hỏng có thể là | Phép kiểm kế tiếp |
|---|---|---|
| `Could not resolve host`, `NXDOMAIN` | DNS/search suffix/CoreDNS | Query FQDN, /etc/resolv.conf, CoreDNS reachability |
| `No route to host` hoặc ICMP unreachable | IP route/CNI/policy | Source route, address family, network policy, node route |
| TCP SYN lặp không có reply | Routing/firewall/NetworkPolicy/dataplane/return path | Capture tại client, node và backend |
| TCP RST/`Connection refused` | Không listener đúng IP:port hoặc active REJECT | Pod socket, targetPort, RST origin |
| Service VIP TCP timeout nhưng PodIP OK | Service dataplane, ports/policy, backend selection | EndpointSlice, kube-proxy/eBPF status, counters |
| NodePort Node A OK, Node B fail | Local external policy, NodeIP firewall/route | Endpoint placement, NodePort selection |
| LB ingress pending | LB provisioning/controller/cloud | Service events, address pool/quota/class |
| LB VIP kết nối nhưng HTTP 502/503 | LB/proxy/backend health hoặc app | Target health, proxy logs, Pod request logs |
| TCP OK, TLS handshake báo lỗi | TLS SNI/ALPN/cert/termination | SNI, cert SAN, TLS version, endpoint |
| HTTP 401/403/404 | App/auth/Host/route | HTTP path, headers, policy, request ID |
| HTTP 200 health nhưng nghiệp vụ 5xx | Application/backend dependency | Tracing, logs, per-Pod health, database |

**Một HTTP status từ LB/proxy** chứng tỏ đã có một HTTP responder trên đường thử, không đồng nghĩa request đã đi tới Pod app. Mã `403` có thể từ WAF/NetworkPolicy proxy hoặc auth; cần request ID và access logs để biết tầng. **Không gán mọi timeout vào TCP** khi DNS/TLS/HTTP đã có bằng chứng phân tầng.

### 18.1. Đọc thời gian `curl` có ích nhưng phải giới hạn kết luận

```bash
# Chỉ đến endpoint thực đã được cấp phép
curl --noproxy '*' -sS -o /dev/null \
  --connect-timeout 3 --max-time 10 \
  -w 'remote=%{remote_ip} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total} code=%{http_code}\n' \
  https://api.example.test/health
```

`connect`/`tls`/`ttfb`/`total` là thời gian tích lũy theo mô hình curl, **không phải bốn khoảng cộng độc lập**. `remote_ip` có thể là IP **LB/frontend**, không phải backend Pod; nếu request qua proxy còn có thể là proxy IP. Giữ FQDN, TLS verification và path khi so các Node/LB.

## 19. Packet capture và telemetry: đúng điểm, đúng tuple

### 19.1. Nhìn chặng nào cần có packet?

```text
External client -> LB VIP -> NodePort hoặc Pod IP -> Pod app
        [A]        [B]         [C]             [D]

Pod client -> ClusterIP VIP -> CNI/kube-proxy -> Pod IP
      [A]          [B]              [C]          [D]

Headless client -> DNS Pod IP -> direct Pod IP/port
        [A]           [B]             [C]
```

Khi TCP timeout, nếu [A] gửi SYN nhưng [B] không thấy, điều tra client→LB/host route. Nếu [B] nhận nhưng [C] không thấy, xem LB/backend health, NodePort/dataplane policy. Nếu [D] nhận SYN và trả RST, xem app socket, targetPort hoặc active REJECT. Nếu [D] gửi SYN-ACK mà client không nhận, xem reverse NAT/return path/stateful firewall.

### 19.2. Linux node capture khi có quyền

```bash
# Chỉ trên node/scope được phép; interface tên thật phải xác minh
sudo tcpdump -ni eth0 -tttt -c 120 \
  'tcp and port 30080'

# Trên interface/overlay đã xác định nơi backend traffic đi qua
sudo tcpdump -ni eth0 -tttt -c 120 \
  'tcp and host 10.244.2.17 and port 8080'
```

Tại điểm đo sau NAT/LB, source/dest IP hoặc port có thể đã đổi; một filter chỉ dùng `client IP` có thể **không khớp** packet ở Pod side. Đường dữ liệu CNI overlay, DSR, eBPF, VXLAN/Geneve, hostNetwork có thể không đi qua `eth0` theo cách dự đoán; không dùng `tcpdump -i any` thấy hai frame giống nhau rồi coi là TCP retransmission. Packet capture có thể chứa thông tin nhạy cảm và tạo tải I/O; chỉ thu phạm vi, thời gian, interface được phép.

### 19.3. Đừng đoán component bằng tên tool

`iptables`, `ipvsadm`, `nft`, BPF maps/counters và CNI tools có thể khác giữa các triển khai. Nếu kube-proxy không chạy vì cluster dùng eBPF replacement, không thể kết luận “Service không có dataplane”. Tương tự, `ss LISTEN :30080` không có thể hoàn toàn bình thường ở NodePort kernel forwarding. Cần **trạng thái/counters đúng component** được operator xác nhận.

### 19.4. Ghép request ID nếu có proxy/TLS termination

LoadBalancer hoặc Gateway có thể terminate TLS và mở TCP connection khác tới backend. **TCP seq/ack ở hai connection không nhất thiết giống nhau**, nên ghép bằng original/translated 5-tuple, trace ID, timestamp, upstream target và request ID. Một frontend HTTP 502 không nói Kubernetes Service VIP đã được thử nếu proxy thất bại ở upstream network khác.

## 20. Sơ đồ quyết định: bốn kiểu Service, một quy trình theo chặng

```mermaid
flowchart TD
    A["Client báo không truy cập được dịch vụ"] --> B["Chốt nguồn, FQDN/IP, port, cluster/namespace và thời gian"]
    B --> C{"Service type/clusterIP?"}
    C -->|"ClusterIP"| D["Pod client -> DNS VIP:port -> EndpointSlice -> PodIP:targetPort"]
    C -->|"Headless None"| E["DNS trả endpoint IP -> direct PodIP:port"]
    C -->|"NodePort"| F["Client -> NodeIP:nodePort -> dataplane -> eligible Pod"]
    C -->|"LoadBalancer"| G["Client -> LB VIP:port -> LB health/backend -> node hoặc Pod"]
    D --> H{"DNS và endpoints ready đúng?"}
    E --> H
    F --> I{"Node IP/port route và externalTrafficPolicy đúng?"}
    G --> J{"LB IP provisioned, listener/target healthy?"}
    H -->|"Không"| K["Sửa giả thuyết DNS, selector, readiness, port, policy"]
    H -->|"Có"| L["Đối chiếu TCP tới VIP và PodIP trên cùng client"]
    I -->|"Không"| M["Kiểm Local endpoint placement, Node firewall, NodePort backend"]
    I -->|"Có"| L
    J -->|"Không"| N["Kiểm LB controller, address pool, health check, firewall"]
    J -->|"Có"| L
    L --> O{"TCP SYN/ACK tới app?"}
    O -->|"Không"| P["Capture client, LB/node, Pod; routing/NAT/NetworkPolicy"]
    O -->|"Có"| Q["Kiểm TLS SNI/cert, HTTP Host/path, proxy upstream"]
    K --> R["Ghi bằng chứng, mức chắc chắn, chủ sở hữu"]
    M --> R
    N --> R
    P --> R
    Q --> R
    R --> S["Thay đổi có phê duyệt; hậu kiểm bốn đường và source security"]
```

Sơ đồ là **hướng chọn phép đo**, không thay thế kiến trúc của cụm. Nếu chỉ có Headless Service, không có ClusterIP VIP cần tìm; nếu NodePort chạy eBPF, không nhất thiết có iptables DNAT; nếu LB direct-to-Pod, không nhất thiết dùng NodePort. Khi thiếu quyền quan sát controller/node, ghi **giới hạn** thay vì tuyên bố root cause.


## 21. Case study A — ClusterIP có VIP và DNS đúng nhưng không có endpoint

**Bối cảnh giả lập:** Pod client namespace `demo` phân giải `api.demo.svc.cluster.local` thành `10.96.42.10`, nhưng TCP/80 timeout. `kubectl get svc api` vẫn hiển thị `ClusterIP 10.96.42.10 80/TCP`.

### 21.1. Bằng chứng đối chứng

```text
Service:
  type: ClusterIP
  clusterIP: 10.96.42.10
  port: 80 -> targetPort: 8080
  selector: app=api

kubectl get pods -n demo -l app=api:
  No resources found

kubectl get pods -n demo -l app=api-v2:
  api-v2-... Ready 1/1, PodIP 10.244.2.17

EndpointSlices with service-name=api:
  No ready endpoints for TCP/8080
```

Service tồn tại, DNS VIP đúng nhưng **selector `app=api` không match Pod mới `app=api-v2`**, nên dataplane không có backend phù hợp. Đó là lỗi **điều kiện chọn endpoint**, không phải DNS không hoạt động. Triệu chứng phía client khi Service không có endpoints phụ thuộc dataplane/CNI, có thể timeout, ICMP reject hoặc RST; không đòi một mã lỗi duy nhất.

### 21.2. Phân biệt nguyên nhân và hành động

- Kiểm selector trong Service **và** labels Pods trong cùng namespace, deployment rollout revision, readiness.
- Kiểm EndpointSlice linked label, ports và điều kiện Ready, không chỉ một output `kubectl get pods`.
- Nếu selector thay đổi do rollout/version, owner sửa **nguồn khai báo phù hợp** theo change; không tự `kubectl label pod` production vì Pod controller có thể tạo lại, làm drift.
- Sau sửa, EndpointSlice có endpoint đúng, từ client Pod kết nối VIP:80 và PodIP:8080, TLS/HTTP nghiệp vụ tốt. Quan sát các Pod cũ/mới và nguồn khác trong cửa sổ rollout.

## 22. Case study B — ClusterIP có endpoint nhưng `targetPort` sai

**Bối cảnh giả lập:** Pod API Ready, EndpointSlice gắn Pod IP `10.244.2.17`, Service TCP/80 chuyển tới backend TCP/8081. Ứng dụng thực nghe TCP/8080.

```text
kubectl get svc api:
  10.96.42.10:80 -> targetPort: 8081

EndpointSlice:
  address: 10.244.2.17
  port: 8081/TCP
  ready: true

App in Pod:
  LISTEN 0.0.0.0:8080 (PID=api)
  No LISTEN :8081

Pod direct test:
  curl PodIP:8080 -> HTTP 200
  curl PodIP:8081 -> connection refused

Service test:
  curl ClusterIP:80 -> refused/reset, depending dataplane
```

**Kết luận:** backend được chọn nhưng port đích **không khớp socket đang mở**. Đây là khác biệt giữa `port` (địa chỉ client Service) và `targetPort` (địa chỉ backend). Nếu `targetPort` là tên như `http`, phải đối chiếu tên container port và EndpointSlice resolved port; không sửa bừa numeric port khi có nhiều app containers.

**Bẫy:** Pod readiness có thể kiểm port riêng nên vẫn Ready dù user port bị sai; ngược lại một sidecar listen ở port đích có thể trả HTTP 200 health nhưng không phải ứng dụng chính. Kiểm PID/process, route/path và đúng target.

**Hậu kiểm:** Service VIP:80 từ Pod khác thành công, PodIP:8080 đúng; nếu bên ngoài có NodePort/LB dùng cùng Service, kiểm luôn hai đường đó. Đừng thay app listener để “phù hợp YAML” nếu chuẩn sản phẩm yêu cầu 8080 và sai là cấu hình Service.

## 23. Case study C — Headless DNS không trả Pod IP khi workload chưa Ready

**Bối cảnh giả lập:** StatefulSet `db` có headless Service `db-headless` với `clusterIP: None`. Trong rollout, client chạy `nslookup db-headless.demo.svc.cluster.local` không nhận A record; người quản trị nghĩ ClusterIP đã bị xóa nhầm.

### 23.1. Các dữ kiện có liên quan

```text
Service db-headless:
  clusterIP: None
  selector: app=db
  port: 5432/TCP

Pods:
  db-0 Running, Ready=False, PodIP 10.244.3.21
  db-1 Running, Ready=False, PodIP 10.244.2.19

EndpointSlices:
  endpoints exist, conditions ready=False
  no currently ready endpoints published to ordinary headless DNS lookup
```

**Headless không có VIP là đúng thiết kế**. DNS của Headless được xây quanh endpoint addresses; mặc định nó có thể không công bố Pod chưa Ready. Nhưng `publishNotReadyAddresses` có thể được chủ workload chủ động bật cho peer discovery của StatefulSet; không coi bật cờ đó là biện pháp an toàn phổ quát.

### 23.2. Quy trình phân biệt

1. Xác định `clusterIP: None` là chủ đích hay cấu hình sai theo yêu cầu.
2. Kiểm Pod labels match Service selector, EndpointSlice address/conditions/nodeName, DNS record A/AAAA/SRV.
3. Kiểm readiness probe, app startup log, volume/database dependency trước khi sửa DNS.
4. Nếu cần stable peer DNS khi Pod chưa Ready, chủ StatefulSet đánh giá `publishNotReadyAddresses`, trạng thái quorum/cluster bootstrap, security và retry behavior của client.
5. Nếu DNS trả IP nhưng TCP kết nối vẫn fail, kiểm Pod IP:targetPort và policy thay vì quay lại tìm một VIP không tồn tại.

**Hậu kiểm:** một client hợp lệ chọn IP Pod đang sẵn sàng và kết nối đúng database endpoint; client không giữ địa chỉ cũ sau Pod recreate quá lâu. Không xoá StatefulSet hoặc Service để làm “DNS mới lại” khi chưa kiểm TTL/cache.

## 24. Case study D — NodePort được cấp nhưng firewall chặn từ nguồn bên ngoài

**Bối cảnh giả lập:** `api-node` có `type: NodePort` và `nodePort: 30080`; cluster Pod gọi ClusterIP:80 HTTP 200; Node A trong mạng nội bộ có NodeIP `198.51.100.20`. Client VPN bên ngoài timeout khi gọi `198.51.100.20:30080`.

### 24.1. Ghép phép đo

```text
Service:
  ClusterIP 10.96.42.10:80 -> 10.244.2.17:8080
  NodePort 30080/TCP
  externalTrafficPolicy: Cluster

Pod source:
  curl 10.96.42.10:80 -> HTTP 200

VPN client:
  SYN -> Node A:30080
  no SYN-ACK after retries

Node A external interface capture:
  SYN from client reaches Node A

Node A host/security policy:
  inbound policy denies TCP/30080 from VPN subnet (matched log)
```

Có bằng chứng đường **client→NodeIP:NodePort** bị host/network ACL từ chối, trong khi nội bộ ClusterIP hoạt động. **Không** thay Pod `targetPort`, restart kube-proxy hay chuyển Service sang LoadBalancer khi ACL đang thực thi một chính sách có thể là đúng.

### 24.2. Bảo mật và hậu kiểm

Đầu tiên xác nhận **VPN subnet có được phép vào NodePort trực tiếp không**. Trong nhiều hệ thống, NodePort chỉ dành cho LB/ingress controller, không được mở cho mọi user. Nếu được phép, owner điều chỉnh đúng zone/source/port và ghi change. Kiểm NodeIP/NodePort từ nguồn được phép và **nguồn không được phép**, ClusterIP/Pod path vốn tốt và TLS/HTTP. Không thêm rule `allow 0.0.0.0/0` để làm phép thử hết timeout.

## 25. Case study E — `externalTrafficPolicy: Local` khiến chỉ một số node phục vụ NodePort

**Bối cảnh giả lập:** Service `api-node` có `NodePort:30080` và `externalTrafficPolicy: Local`. Hai node đều Ready, Pod API chỉ được schedule ở Node A. Client gọi Node A OK, gọi Node B timeout.

| Thành phần | Node A | Node B |
|---|---|---|
| Node Ready | True | True |
| Local eligible API endpoint | Có Pod `10.244.2.17` | Không |
| `NodeIP:30080` từ client hợp lệ | HTTP 200 | FAIL |
| ClusterIP từ Pod ở node tương ứng | Có thể OK | Có thể OK nếu internal policy cho phép remote |
| External traffic policy | Local chung Service | Local chung Service |

Lỗi ở Node B **có thể là đúng theo `externalTrafficPolicy: Local`**: node không được phép chuyển traffic external tới Pod ở node khác. Nếu thay thành Cluster, traffic có thể được forward nhưng **client IP preservation và topology** có thể thay. Không đổi chỉ để mọi NodePort đều trả 200 mà chưa xét yêu cầu source-IP/tracing và LB health.

### 25.1. Khi có LoadBalancer ở phía trước

Nếu LB gửi request đến cả Node A và B nhưng không loại Node B khỏi target pool, client có thể thấy lỗi theo tỉ lệ. Đọc `healthCheckNodePort`/controller-specific checks, target registration và grace/draining khi Pod rollout. Một LB health-check đúng có thể chỉ chọn node có local eligible endpoints. Khi scale Pod từ 2 xuống 1, backend placement thay đổi có thể làm một node rời tập healthy; không quy đó là “port randomly closes” nếu policy Local.

### 25.2. Bằng chứng đủ mạnh

Quan sát Service spec Local, EndpointSlice `nodeName`/conditions, Node A/B packet trace và LB target health cùng timestamp. Khi mọi điều kiện khớp, kết luận **NodePort tại Node B không phục vụ vì thiếu endpoint local theo chính sách**, không tự gọi lỗi CNI. Hậu kiểm từ các node eligible, node không eligible và LB public/private endpoint theo thiết kế.

## 26. Case study F — LoadBalancer `EXTERNAL-IP: <pending>`

**Bối cảnh giả lập:** Service `api-public` vừa tạo `type: LoadBalancer`, ClusterIP hoạt động, Pods Ready, nhưng sau một khoảng thời gian trạng thái ingress vẫn rỗng hoặc `<pending>`.

```text
kubectl -n demo get svc api-public:
  TYPE LoadBalancer
  CLUSTER-IP 10.96.42.30
  EXTERNAL-IP <pending>
  PORT(S) 80:30xxx/TCP (có thể xuất hiện NodePort tùy config)

kubectl -n demo describe svc api-public:
  Events may show LB provisioning failure / address pool exhaustion / quota

App Pods:
  Ready; EndpointSlice has TCP/8080 backends
  ClusterIP:80 from Pod -> HTTP 200
```

**Kết luận:** Service backend nội bộ có thể hoạt động, nhưng **địa chỉ frontend LB chưa được cấp/ghi**. Phép thử tới một VIP đoán trước là không hợp lệ. Hướng điều tra đúng là LB controller/cloud provider/MetalLB/address pool/quota/permission và Service annotations/class, không phải Pod label/targetPort khi chúng đã được kiểm tốt.

### 26.1. Cách kiểm không thay đổi tài nguyên

```bash
kubectl -n demo get svc api-public -o wide
kubectl -n demo describe svc api-public
kubectl -n demo get events --sort-by=.lastTimestamp
```

Không tự cài LB controller vào cluster, sửa cloud annotations, đổi Service type hay khai báo externalIPs để thay việc cấp LoadBalancer thật. Những thao tác ấy cần owner hạ tầng, chính sách address pool, bảo mật và rollback. Nếu cụm on-prem không có LB controller, pending là kết quả dễ hiểu về mặt kiến trúc.

### 26.2. Hậu kiểm đúng chức năng

Sau khi owner khắc phục provisioning, `status.loadBalancer.ingress` có IP/hostname phù hợp, LB listener/health đạt, client từ đúng mạng được phép kết nối TCP/LB port và HTTP/TLS nghiệp vụ; các nguồn không được phép không được mở rộng. Kiểm không chỉ trạng thái `EXTERNAL-IP` mà cả **LB backend registration và traffic thực**.

## 27. Case study G — LB đã có VIP nhưng target unhealthy, proxy trả 502

**Bối cảnh giả lập:** Service `api-public` có `EXTERNAL-IP 203.0.113.50`; Pod toolbox gọi ClusterIP:80 HTTP 200, nhưng client ngoài nhận `HTTP 502` khi gọi LB.

### 27.1. Định danh chính xác loại LB

- **Load balancer L4** chủ yếu forward TCP/UDP: nếu không có healthy targets, client có thể timeout/reset hoặc connection fail; không giả định L4 LB sinh HTTP 502.
- **Load balancer L7/reverse proxy** hiểu HTTP và có thể trả 502/503/504 khi upstream không kết nối được hoặc lỗi protocol/timeout.

```text
External client -> LB VIP:80 -> HTTP 502 (gateway component)
Service EndpointSlice:
  10.244.2.17:8080 ready=true
Pod toolbox -> ClusterIP:80 -> HTTP 200
LB target pool:
  Node B unhealthy, incorrect health-check port/path
  hoặc Node A/B selection sai khi externalTrafficPolicy=Local
```

**Kết luận:** TCP/HTTP frontend LB đã trả lời nhưng chưa chứng minh request vào Pod API. Kiểm request ID, LB listener/target registration/health logs, Service externalTrafficPolicy, node endpoint placement, network ACL và upstream port. Health check LB có thể dùng port/protocol/path khác Kubernetes readiness probe, nên “Pod Ready” không bắt buộc “LB target healthy”.

### 27.2. Hậu kiểm

Chỉ sửa health/target policy theo quyền, không bỏ check hoặc trả 200 giả để lên xanh. Sau thay đổi, client ở nguồn được phép truy cập VIP, backend request ID xuất hiện, ClusterIP vẫn hoạt động và source không được phép vẫn bị chặn.

## 28. Case study H — `internalTrafficPolicy: Local` làm ClusterIP lỗi trên một node

**Bối cảnh:** Service ClusterIP có `internalTrafficPolicy: Local`, toàn bộ Ready endpoint nằm trên Node A. Pod client trên Node A gọi VIP thành công; Pod client Node B bị timeout dù `kubectl get pods` cho thấy backend Ready ở Node A.

| Dữ liệu | Node A | Node B |
|---|---|---|
| Pod client | Có | Có |
| Local Ready endpoint `api` | Có | Không |
| ClusterIP:80 | HTTP 200 | Không tìm được eligible local endpoint |
| Direct PodIP trên Node A | Có thể OK theo CNI/policy | Có thể OK theo CNI/policy |

Local internal policy có thể ngăn dataplane chọn backend **ở node khác**. Đây là behavior được yêu cầu bởi locality policy, không tự chứng minh CNI route hỏng.

**Cách kiểm:** đọc `spec.internalTrafficPolicy`, source Pod node, EndpointSlice `nodeName`/conditions, direct PodIP test, NetworkPolicy; so đường tương đương khi policy phù hợp. **Không** đổi Local thành Cluster chỉ để test khi locality/cost/SLO của workload chưa được chủ sở hữu chấp thuận. Hậu kiểm khi rollout hoặc reschedule làm backend node thay đổi.

## 29. Case study I — DNS, VIP và EndpointSlice đúng nhưng NetworkPolicy chặn một namespace

**Bối cảnh giả lập:** Pod namespace `demo` gọi `api.demo.svc.cluster.local` được HTTP 200; Pod `frontend` trong namespace `web` nhận TCP timeout. DNS trả ClusterIP, Pod API Ready và EndpointSlice đúng `10.244.2.17:8080`.

```text
Source namespace demo -> VIP:80 = HTTP 200
Source namespace web  -> VIP:80 = timeout
NetworkPolicy selects api Pods:
  Ingress allowed only from matching namespace/pod labels
  web namespace/source not matched
```

Vì NetworkPolicy được CNI triển khai theo khả năng cụm, điều kiện FAIL có thể là **security design**. Kiểm cả **egress policy từ client web** và **ingress policy vào Pod api**, labels namespace/Pod, policy port/targetPort và packet trace/policy logs. Một TCP timeout **không tự chỉ rõ** ingress hay egress bị chặn.

**Không làm:** mở rule `0.0.0.0/0` hoặc bỏ NetworkPolicy chỉ để test thành công. Nếu namespace `web` có quyền gọi API, chủ sở hữu cập nhật allow policy theo đúng source/port theo change; xác minh cả nguồn được phép và nguồn không được phép.

## 30. Case study J — ClusterIP dual-stack, LB chỉ có IPv4 ingress

**Bối cảnh giả lập:** Service `api` có cả IPv4 và IPv6 ClusterIPs, EndpointSlices của các family phù hợp. Client Pod `curl -4` tốt, `curl -6` lỗi; bên ngoài cluster LB `api-public` chỉ công bố IPv4 VIP.

### 30.1. Đọc từng family ở từng lớp

| Lớp | IPv4 | IPv6 |
|---|---|---|
| Service DNS | A record/IPv4 VIP | AAAA record/IPv6 VIP nếu được hỗ trợ |
| EndpointSlice | IPv4 endpoints | IPv6 endpoints riêng theo addressType |
| App socket | AF_INET hoặc dual-mode | AF_INET6, bind đúng Pod IPv6 address |
| CNI/node | IPv4 route/policy | IPv6 route, Neighbor Discovery/policy |
| LoadBalancer | IPv4 frontend | **Không tự được cấp chỉ vì Service dual-stack** |

Nếu client IPv6 không có route hoặc Pod chỉ nghe `0.0.0.0:8080`, đừng gọi lỗi DNS. Nếu `api-public` chỉ có LB IPv4, client Internet IPv6-only cần một giải pháp IPv6 public do controller/architecture hỗ trợ; sửa EndpointSlice không tự sinh VIP ngoài.

Thử `curl -4` và `curl -6` **trên cùng FQDN/SNI và source phù hợp**, ghi remote IP và TCP/TLS/HTTP outcome. Có NAT64 hoặc proxy IPv6→IPv4 thì endpoint public có thể phục vụ IPv6 dù app backend chỉ nghe IPv4; không suy từ một kết quả thành công về socket AF_INET6.

## 31. Case study K — Client source IP và session affinity khiến một nhóm request lỗi

**Bối cảnh:** API audit/rate-limit theo IP. Khi client qua LB/NodePort, log backend ghi IP của node/proxy; một số client nhận HTTP 403/429 hoặc bị giữ tới một Pod lỗi, trong khi ClusterIP từ toolbox bình thường.

### 31.1. Các yếu tố phải tách

- `externalTrafficPolicy: Cluster` có thể khiến source IP thay do forwarding/SNAT tùy dataplane.
- `externalTrafficPolicy: Local` thường hỗ trợ bảo toàn source IP gốc khi LB/network không SNAT, nhưng L7 proxy vẫn có thể thay source IP.
- `X-Forwarded-For`/`Forwarded` có thể chứa thông tin client nếu proxy đáng tin; **không tin header do client tùy ý gửi** khi không có trusted-proxy chain.
- `sessionAffinity: ClientIP` có thể duy trì cùng backend cho client; nhiều người dùng phía sau một NAT public IP có thể chia sẻ hành vi affinity, khiến lỗi theo nhóm.
- Rollout endpoint/POD và LB health change có thể đổi lựa chọn backend; cần timestamp, request ID và backend identity.

**Phép đo:** thu cùng request ID tại LB và Pod, remote peer IP, forwarded headers trusted, Service external policy/affinity, NodePort/LB forwarding mode, per-endpoint health. Khi HTTP 403/429 đã được sinh, đó là phản hồi application/policy, không phải chứng cứ port Kubernetes bị đóng.

Đổi `externalTrafficPolicy` hay affinity có thể ảnh hưởng endpoint reachability, source IP logging, session state và phân phối tải. Chỉ thực hiện theo change được duyệt; hậu kiểm từ nhiều client/source IP và thời điểm rollout.


## 32. Hai mươi lăm ngộ nhận cần tránh khi chẩn đoán Kubernetes Service

1. **“ClusterIP luôn phải truy cập được từ Internet.”** Đây là VIP nội bộ; cần route/exposure được thiết kế riêng.
2. **“Service hiện `Running` nghĩa API đã Ready.”** Service không phải Pod; backend readiness, app health và HTTP path cần kiểm.
3. **“`kubectl get svc` có ClusterIP nghĩa có endpoint.”** Selector có thể sai, Pods chưa Ready, EndpointSlice có thể rỗng.
4. **“Headless là một Service lỗi vì `CLUSTER-IP=None`.”** `None` có thể là cấu hình cố ý để DNS trả Pod IP.
5. **“Headless được kube-proxy DNAT qua VIP bí mật.”** Không có VIP mặc định; client thường kết nối trực tiếp endpoint IP.
6. **“Một bản ghi DNS của headless chứng minh tất cả Pods đều healthy.”** Readiness, cache, endpoint selection và app state có thể khác.
7. **“Headless không cần EndpointSlice.”** Headless có selector thường dựa endpoint; selectorless cần endpoint được quản lý theo design.
8. **“Service `port:80` buộc app trong Pod listen TCP/80.”** `targetPort` mới chỉ cổng backend.
9. **“`containerPort:8080` mở socket.”** Metadata không tạo process listener.
10. **“NodePort 30080 phải được gọi qua `ClusterIP:30080`.”** NodePort thường gọi bằng `NodeIP:30080`; ClusterIP dùng `port` của Service.
11. **“NodePort không có trong `ss LISTEN` nghĩa hỏng.”** Kernel NAT/IPVS/eBPF có thể chuyển tiếp không có user-space listener.
12. **“Mọi NodePort trên mọi node đều OK mọi lúc.”** Local policy, nodePortAddresses, firewall, route và endpoint placement có thể hạn chế.
13. **“externalTrafficPolicy Local vẫn chuyển tới Pod remote node.”** Local yêu cầu local eligible endpoints, node khác có thể fail.
14. **“externalTrafficPolicy Cluster luôn bảo toàn client IP.”** Forwarding/LB SNAT có thể làm đổi IP.
15. **“InternalTrafficPolicy Local là một NetworkPolicy.”** Đó là backend selection policy theo node, không phải ACL pod peers.
16. **“LoadBalancer type bắt buộc đã có public IP.”** Cần LB controller/health/status; VIP có thể là private hoặc pending.
17. **“LoadBalancer luôn dùng NodePort.”** Một số LB định tuyến trực tiếp đến Pod và không cần nodePort được cấp.
18. **“EXTERNAL-IP pending chứng minh Pod lỗi.”** Có thể lỗi LB provisioning/quota/controller dù ClusterIP backend tốt.
19. **“LB có EXTERNAL-IP là traffic tới app chắc chắn tốt.”** Còn listener/health/ACL/route/backend/TLS.
20. **“Một HTTP 502 từ proxy nghĩa chưa có NodePort.”** Có HTTP responder; điều tra proxy→upstream trước.
21. **“Pod Ready nghĩa endpoint chắc chắn được client chọn.”** EndpointSlice condition, Service selector/port, policy, terminating và LB health có thể khác.
22. **“Một EndpointSlice rỗng nghĩa Service không có backend.”** Service có thể có nhiều Slices; phải liệt kê toàn bộ label link.
23. **“Một thử `kubectl port-forward` thành công chứng minh Service dataplane hoạt động.”** Port-forward qua API server/kubelet tới backend được chọn, **không kiểm hết đường ClusterIP/NodePort/LB**.
24. **“`ping ClusterIP` thất bại chứng minh TCP Service chết.”** VIP thường không phục vụ ICMP Echo; thử TCP/app port thực.
25. **“Kube-proxy không chạy là tất cả Service hỏng.”** CNI/eBPF có thể thay kube-proxy; phải xác minh dataplane cụm đang dùng.

### 32.1. Vì sao port-forward chỉ là một đối chứng giới hạn?

Trong môi trường được cho phép, `kubectl port-forward svc/api 18080:80` có thể tạo một đường forwarding tạm từ máy vận hành qua Kubernetes API/kubelet tới backend Pod được chọn. Nếu sau đó `curl localhost:18080` OK, bạn đã chứng minh một **đường truy cập debug** tới một backend có thể hoạt động; **không chứng minh** client Pod tới ClusterIP VIP có routing tốt, NodePort firewall mở hay external LB health đúng.

Ngược lại, port-forward fail có thể do RBAC, API server/kubelet, Pod selection hoặc local port conflict; không tự kết luận tất cả Service network lỗi. Vì port-forward mở một local listener và tạo tunnel, chỉ chạy khi được phép; không coi đây là lệnh read-only dù nó không chỉnh manifest Service.

### 32.2. Một lỗi ở Service không nên giải bằng cách mở cổng rộng hơn

Thay `type: ClusterIP` thành `LoadBalancer` hay mở NodePort public để sửa kết nối giữa hai Pods thường **thay đổi bề mặt tấn công** mà không giải quyết selector/targetPort/NetworkPolicy sai. Các lựa chọn như chỉnh NetworkPolicy, `externalTrafficPolicy`, `ipFamilyPolicy`, `publishNotReadyAddresses`, Service type, LB annotations hoặc kube-proxy configuration cần **đúng chủ sở hữu, yêu cầu truy cập và kế hoạch rollback**.

## 33. Hai mươi bài tập kiểm tra kèm đáp án

**Bài 1.** Pod `frontend` trong namespace `web` muốn gọi Service `api` của namespace `demo`. Tên nào rõ nghĩa và ít phụ thuộc namespace search?

*Đáp án:* `api.demo.svc.cluster.local` nếu cluster domain là `cluster.local`. Kiểm DNS domain thực; `api` tên ngắn có thể tìm Service namespace hiện tại.

**Bài 2.** Service ClusterIP có `port:80`, `targetPort:8080`, Pod listen `0.0.0.0:8080`. Pod client nên gọi cổng nào qua Service FQDN?

*Đáp án:* `:80` là Service port; dataplane sẽ chuyển đến Pod `:8080`. Gọi `Service:8080` không tự hợp lệ nếu Service không expose port đó.

**Bài 3.** `kubectl get svc api` hiển thị ClusterIP đúng nhưng `kubectl get endpointslices -l kubernetes.io/service-name=api` không có Ready endpoint. Hai giả thuyết đầu?

*Đáp án:* Service selector không match Pods hoặc Pods chưa Ready/đang terminating; cũng kiểm quyền RBAC, đúng namespace và controller quản lý endpoint.

**Bài 4.** Headless Service có `clusterIP: None`. Có nên thử ping một “Headless VIP” để đánh giá?

*Đáp án:* Không, Headless không có VIP mặc định. Thử DNS A/AAAA/SRV, endpoint IP:port, readiness và client address selection.

**Bài 5.** NodePort Service có `port:80`, `targetPort:8080`, `nodePort:30080`. Client bên ngoài nên thử điểm nào?

*Đáp án:* `NodeIP:30080` trên node IP/nguồn được phép, không tự thử `NodeIP:80` hoặc `NodeIP:8080`. Cần route/firewall và externalTrafficPolicy đúng.

**Bài 6.** `ss -lntp` trên node không hiện LISTEN :30080, nhưng NodePort từ client OK. Có mâu thuẫn không?

*Đáp án:* Không. Service dataplane có thể chuyển tiếp qua iptables/IPVS/eBPF thay vì socket user-space trên node.

**Bài 7.** Node A NodePort OK, Node B FAIL khi `externalTrafficPolicy: Local`, API Pod chỉ nằm Node A. Có thể là đúng thiết kế không?

*Đáp án:* Có. Node B không có local eligible endpoint nên không được forward tới Node A; cần xem LB health target và policy trước khi sửa.

**Bài 8.** Một LB Service vẫn `EXTERNAL-IP: <pending>` nhưng ClusterIP HTTP 200. Vấn đề ưu tiên kiểm ở đâu?

*Đáp án:* LB provisioning/controller/cloud permissions/quota/address pool/annotations hoặc class, dùng Service events; chưa có bằng chứng backend Pod lỗi.

**Bài 9.** LoadBalancer đã có VIP public nhưng client từ Internet timeout, client trong VPC OK. Điều gì cần xác định trước?

*Đáp án:* LB là public hay private, IP/route exposure, security group/firewall allowlist, DNS view, source và LB listener; không mặc định mọi ingress IP reachable từ Internet.

**Bài 10.** LoadBalancer L7 trả HTTP 502, Pod internal `curl ClusterIP` 200. Tại sao không kết luận Service không có endpoint?

*Đáp án:* HTTP 502 có thể do LB/proxy upstream health/route/TLS/timeout; endpoint nội bộ có thể tốt. Cần LB target logs/request ID và đường LB→node/Pod.

**Bài 11.** `internalTrafficPolicy: Local` và client Pod ở node không có API endpoint; direct PodIP remote hoạt động, ClusterIP lỗi. Vì sao?

*Đáp án:* Local internal policy chỉ chọn eligible endpoints trên cùng node. Direct PodIP không dùng Service backend selection nên có thể vẫn route; không tự gọi lỗi CNI.

**Bài 12.** Client Pod namespace `web` bị timeout qua Service, namespace `demo` OK, cả hai DNS trả cùng VIP. Giả thuyết nào cần kiểm?

*Đáp án:* NetworkPolicy ingress/egress chọn theo namespace/Pod labels, CNI enforcement, source route và Pod backend; không quy lỗi DNS khi DNS response đều đúng.

**Bài 13.** `targetPort: http` nhưng container khai báo named port `web` tại 8080; EndpointSlice ports không như mong đợi. Hướng xử lý?

*Đáp án:* Đối chiếu targetPort name với named container ports và EndpointSlice port resolution; không chỉ nhìn số 8080 trong app log. Chỉnh spec theo owner và kiểm rollout.

**Bài 14.** DNS headless trả PodIP cũ sau recreate, app không retry IP mới. Root cause ưu tiên thuộc đâu?

*Đáp án:* DNS caching/client endpoint selection và lifecycle Pod; xem DNS TTL, EndpointSlice mới, app re-resolution/retry thay vì tìm ClusterIP VIP.

**Bài 15.** Pod `Ready=False` nhưng startup cluster cần các Pod nhận diện peer trước readiness. Có nên luôn bật `publishNotReadyAddresses`?

*Đáp án:* Không. Cờ này có use case peer discovery, nhưng có thể đưa client tới Pod chưa phục vụ được; chỉ áp khi thiết kế StatefulSet/quorum cho phép và có kiểm soát client retry.

**Bài 16.** Service có cả IPv4 và IPv6 ClusterIPs, nhưng LB ngoài chỉ công bố IPv4. Có được gọi LB public dual-stack không?

*Đáp án:* Không. Service dual-stack nội bộ không tự cấp IPv6 LB frontend. Phải kiểm LB ingress, IPv6 listener, node/Pod family routes và DNS AAAA.

**Bài 17.** Backend app ghi Node IP thay client IP khi qua NodePort. Có chắc `externalTrafficPolicy: Cluster` là nguyên nhân duy nhất?

*Đáp án:* Chưa. Có thể SNAT ở LB/proxy/CNI, eBPF service forwarding hoặc trusted header handling. Ghép packet trace/backend remote peer/header với Service policy và LB mode.

**Bài 18.** Một Pod client gọi ClusterIP thành công nhưng ngoài cluster không route đến ClusterIP. Có phải Kubernetes cluster networking chưa sẵn sàng?

*Đáp án:* Không. ClusterIP thường nội bộ, external client cần NodePort/LB/Gateway/Ingress hoặc một đường mạng được thiết kế, không tự đưa Service CIDR ra Internet.

**Bài 19.** `kubectl port-forward svc/api 18080:80` OK; có chứng minh NodePort và LoadBalancer đều OK không?

*Đáp án:* Không. Port-forward dùng một đường debug qua API/kubelet tới backend, không đi qua tất cả Service dataplane/NodePort/LB/firewall. Cần test riêng đúng chặng.

**Bài 20.** Sau khi sửa selector, Pods đều Ready nhưng traffic qua Service có lúc 503 khi rollout. Cần nhìn những yếu tố nào?

*Đáp án:* EndpointSlice ready/serving/terminating trong timeline, readiness transition, stale LB targets, connection draining, session affinity, proxy upstream logs và đúng HTTP request ID. Không coi một snapshot “Ready” sau lỗi là đã loại trừ rollout race.

### 33.1. Câu hỏi tổng hợp: xác định đường không hoạt động

Giả sử theo thiết kế: `api.demo.svc.cluster.local:80` là ClusterIP, `api-headless.demo.svc.cluster.local` là Headless, `api-node` có `nodePort:30080` và `api-public` có LB private. Một máy Internet nhận timeout khi gọi ClusterIP, một client VPC gọi LB private OK, Pod client nhận DNS headless hai Pod IP nhưng chỉ một Pod TCP OK.

*Đáp án gợi ý:* Internet→ClusterIP timeout có thể là **phạm vi truy cập đúng thiết kế**, không phải failure. VPC→LB private OK chứng minh LB trong mạng được phép đã đi được tới responder, chưa bảo đảm Internet được mở. Headless DNS đã trả hai endpoint nhưng client direct PodIP tới một backend lỗi: kiểm EndpointSlice readiness/conditions, Pod listener, NetworkPolicy và cache/rollout riêng cho Pod ấy; headless không dùng VIP load balancing để che backend hỏng.


## 34. Mẫu biên bản: điều tra ClusterIP/Headless/NodePort/LoadBalancer

Mẫu dưới đây thể hiện cách ghi **cùng một sự cố theo từng chặng**, không phải kết quả đã đo từ cluster thực. Mọi địa chỉ, thời điểm và output trong bảng là minh họa.

| Trường | Ví dụ giả lập |
|---|---|
| Ticket/nhóm phụ trách | INC-K8S-NET-005, ứng dụng và nền tảng Kubernetes |
| Thời gian/múi giờ | 2026-12-08T09:00:00+07:00 đến 09:15 |
| Triệu chứng | Client ngoài truy cập Node B NodePort thất bại; Node A OK |
| Ứng dụng | `api`, namespace `demo`, HTTP `/health` |
| Kubernetes context/cluster | Context được xác nhận bằng `kubectl config current-context` |
| Service | `api-node`, type NodePort, selector `app=api` |
| Service ports | `port 80/TCP, targetPort 8080, nodePort 30080` |
| ClusterIP | `10.96.42.10`, dùng cho đường internal |
| External traffic policy | `Local` |
| DNS internal | `api-node.demo.svc.cluster.local` trả VIP đúng, Pod client HTTP 200 |
| EndpointSlice | `10.244.2.17:8080` ready, nodeName=Node A |
| Pod readiness/socket | Pod API Ready, `0.0.0.0:8080 LISTEN` |
| Client/source | Máy trong mạng lab được phép, IP nguồn và VPN/ACL ghi riêng |
| Node A path | `NodeA-IP:30080` → HTTP 200 |
| Node B path | `NodeB-IP:30080` → timeout |
| Node placement | Node A có local endpoint; Node B không có |
| LB controller/target | Không áp dụng trong flow NodePort trực tiếp này |
| Network policy/firewall | Đã đối chiếu theo quyền và thời điểm, không thấy deny giải thích riêng |
| TCP capture | Node B nhận SYN nhưng không có eligible local target dưới Local policy |
| Ứng dụng HTTP/TLS | Chỉ Node A path đến app; Node B fail ở TCP, chưa tới HTTP |
| Giả thuyết A | Local external policy đúng thiết kế gây khác biệt node |
| Giả thuyết B | Firewall Node B hoặc dataplane khác Node A, cần loại trừ bằng log/capture |
| Kết luận theo phạm vi | Node B không phục vụ NodePort do thiếu local eligible endpoint trong flow đã kiểm, phù hợp `externalTrafficPolicy: Local` |
| Giới hạn | Chưa thử mọi source/CNI path/IPv6; node placement có thể đổi khi rollout |
| Thay đổi đề xuất | Không thay policy ngay; đánh giá LB health target/ứng dụng cần source IP hay phân bố Pod |
| Change/owner/rollback | Chỉ ghi khi có phê duyệt và phương án rollback |
| Hậu kiểm | Node có local endpoint OK, node không local được LB loại đúng; LB/ClusterIP business test; nguồn cấm vẫn bị chặn |

### 34.1. Câu kết luận có bằng chứng rõ

> Trong cửa sổ 09:00–09:15, Service `api-node` có `externalTrafficPolicy: Local` và backend TCP/8080 Ready chỉ ở Node A. Client hợp lệ gọi `NodeA-IP:30080` hoàn tất HTTP 200, nhưng gọi `NodeB-IP:30080` không thiết lập TCP. EndpointSlice xác nhận không có eligible local endpoint ở Node B; điều tra đường ingress/counters không tìm thấy bằng chứng độc lập bắt buộc quy kết Node B firewall. Mẫu quan sát **phù hợp việc Node B không phục vụ NodePort theo Local policy**; cần xác nhận LB target-selection/health không gửi traffic tới node không có local backend. Không đề xuất đổi `externalTrafficPolicy` trước khi kiểm source IP preservation và topology.

### 34.2. Khi chỉ có một client timeout: chưa được kết luận quá mức

> Client C không kết nối được `203.0.113.50:80`, trong khi `kubectl get svc` cho thấy LoadBalancer ingress có VIP. Hiện chưa có LB target health, packet capture từ C hoặc Node/Pod và chưa xác nhận VIP có public route cho nguồn C. **Chưa đủ dữ liệu** để phân biệt LB firewall, routing, unhealthy targets, Service dataplane và Pod listener. Bước tiếp theo: kiểm LB public/private exposure và policy, xác minh source route, lấy events/health/log có quyền, rồi đo TCP ở LB→backend.

Báo cáo cần dùng từ **quan sát**, **suy luận phù hợp**, **bằng chứng còn thiếu**, **nguyên nhân đã xác nhận** khác nhau. Không điền “Kubernetes network bug” vì Pod `Ready` và client timeout.

### 34.3. Lưu gì để tái kiểm được?

- `kubectl` context, namespace, Service name/type, resource generation hoặc revision khi cần; không lưu token/Secret.
- Mapping `ClusterIP:port`, `Headless DNS endpoint IP`, `NodeIP:nodePort`, `LB VIP:port` đúng thời điểm.
- Selector và Pod labels, EndpointSlice addressType/ports/conditions/nodeName, số Ready endpoints.
- Source client/Pod/node, IP family, route/proxy/VPN, L4 protocol, TLS SNI và HTTP Host/path.
- Packet capture ở điểm đo được phép, NAT before/after tuple, SYN/SYN-ACK/RST, timestamps và giới hạn capture.
- LB provisioning status, public/private mode, target health, health-check nodePort/path, security groups và controller events.
- NetworkPolicy CNI enforcement, `externalTrafficPolicy`/`internalTrafficPolicy` và source-IP handling.
- Request ID/log backend khi TCP/TLS đã tới HTTP, không chỉ mã 502/503.
- Thay đổi đã phê duyệt, rollback, kiểm cả nguồn được phép và nguồn bị cấm.

### 34.4. Mẫu ma trận kiểm hồi quy

| Đường truy cập | Trước thay đổi | Sau thay đổi cần đạt |
|---|---|---|
| Pod cùng namespace → ClusterIP FQDN:Service port | Ghi trạng thái và backend | Phù hợp SLO, TCP/TLS/HTTP OK |
| Pod khác namespace → FQDN đầy đủ | Ghi source, policy | Chỉ namespace được cấp quyền OK |
| Pod → Headless DNS/direct endpoint | Ghi A/AAAA, endpoint selection | Ready endpoints reachable, retry khi Pod đổi |
| Client được phép → NodeIP:nodePort | Ghi từng node và policy Local | Đúng node eligible; không kỳ vọng tất cả node nếu Local |
| Client được phép → LB VIP/hostname | Ghi public/private path và health | LB health/target và ứng dụng OK |
| Client không được phép → NodePort/LB | Ghi policy | Vẫn bị chặn theo thiết kế |
| IPv4 và IPv6 (nếu hỗ trợ) | Ghi từng family | Không phá family đang hoạt động |
| Rollout/scale endpoint | Ghi trạng thái Pod/EndpointSlice | Drain và readiness đúng, không phát tán lỗi |
| HTTPS/gRPC/HTTP2/HTTP3 thật | Ghi L4/L7 protocol | Đúng SNI/cert/Host/upstream, không chỉ ping |

**Một phép `curl PodIP:8080` thành công không thay thế 4 đường trong bảng.** Ngược lại, một LoadBalancer public đã được duyệt không có nghĩa mọi namespace được quyền gọi trực tiếp Pod IP nếu NetworkPolicy hạn chế.

## 35. Checklist thực hành và tổng kết

- [ ] Đã chốt **context, namespace, Service name, thời gian lỗi, client source** và IP family.
- [ ] Đã xác định **đường truy cập được thiết kế**: ClusterIP, Headless direct endpoint, NodePort hay LoadBalancer.
- [ ] Không thử ClusterIP/PodIP từ Internet rồi mặc định đó là lỗi cluster.
- [ ] Với ClusterIP, đã xác minh DNS Service → VIP:`port` và dataplane → PodIP:`targetPort`.
- [ ] Với Headless, đã xác minh `clusterIP: None` là chủ đích; DNS A/AAAA/SRV trả **endpoint IP** phù hợp.
- [ ] Với Headless/StatefulSet, đã kiểm readiness, `publishNotReadyAddresses`, Pod lifecycle và client DNS caching/retry.
- [ ] Với NodePort, đã đọc **NodeIP:nodePort**, range/nodePortAddresses và per-node reachability/firewall.
- [ ] Không coi `ss LISTEN` vắng NodePort là bằng chứng dataplane thất bại.
- [ ] Với LoadBalancer, đã xác định ingress IP/hostname, LB controller, public/private mode, target pool và health.
- [ ] Nếu `EXTERNAL-IP pending`, đã kiểm provisioning/events/controller/quota/address pool; không tự sửa Pod port để cấp IP.
- [ ] Đã phân biệt `port`, `targetPort` (số hoặc tên), `nodePort` và TCP/UDP protocol.
- [ ] Đã so Service selector và Pod labels **cùng namespace**, không chỉ xem Pod `Running`.
- [ ] Đã liệt kê **tất cả EndpointSlices** liên kết Service, addressType, ports, ready/serving/terminating, node placement.
- [ ] Đã phân biệt Pod readiness với app TCP listen, TLS/HTTP health và LB target health.
- [ ] Đã kiểm `externalTrafficPolicy: Local/Cluster` và source IP, không kỳ vọng node không có local endpoint luôn phục vụ.
- [ ] Đã kiểm `internalTrafficPolicy` khi ClusterIP chỉ fail từ một số node.
- [ ] Đã kiểm DNS namespace/search domain, CoreDNS và A/AAAA theo family; không kết luận từ tên ngắn sai namespace.
- [ ] Đã kiểm CNI/NetworkPolicy ingress và egress, đúng source/target labels, không mở policy rộng vô cớ.
- [ ] Đã xác định kube-proxy iptables/IPVS/nftables hay eBPF service replacement; không mặc định một loại dataplane.
- [ ] Nếu packet timeout, đã xác định SYN đến được **client egress → LB/node → Pod ingress** ở đâu; kiểm return path.
- [ ] Nếu RST/refused, đã kiểm listener PodIP:targetPort và active REJECT, không chỉ xem Service mapping.
- [ ] Nếu TCP OK nhưng TLS lỗi, đã kiểm cert/SNI/ALPN/termination; không dùng `--insecure` để coi đã sửa.
- [ ] Nếu HTTP 502/503/504, đã xác định component trả lỗi và đo **LB/proxy→backend** thay vì gán lỗi Pod vô căn cứ.
- [ ] Đã kiểm IPv4/IPv6 riêng cho ClusterIP, Headless, NodePort và LB nếu cluster hỗ trợ dual-stack.
- [ ] Đã ghi rõ `kubectl port-forward` chỉ kiểm đường debug, không chứng minh Service dataplane/NodePort/LB.
- [ ] Không sửa Service type, `targetPort`, `externalTrafficPolicy`, `publishNotReadyAddresses`, NetworkPolicy hay LB config nếu chưa có bằng chứng và phê duyệt.
- [ ] Biên bản nêu **quan sát → giả thuyết → bằng chứng → kết luận có giới hạn → owner/change/rollback**.
- [ ] Sau thay đổi, đã thử đúng 4 đường được sử dụng, các nguồn được phép/không được phép, TLS/HTTP nghiệp vụ, rollout và SLO.

### Ghi nhớ

**ClusterIP** đưa client nội bộ tới một VIP được dataplane chuyển tiếp; **Headless** để DNS trả endpoint IP và client tự đi trực tiếp; **NodePort** đưa traffic qua `NodeIP:nodePort`; **LoadBalancer** bổ sung frontend do hạ tầng điều phối, có thể đi qua node hoặc Pod tùy controller. Không kiểu nào tự bảo đảm **DNS, EndpointSlice, Pod socket, route, network policy, health check và HTTP/TLS** đều hoạt động.

Chẩn đoán đúng phải bắt đầu từ **nguồn client và đường truy cập mong đợi**, sau đó kiểm **Service type và các cổng → DNS/VIP hoặc endpoint IP → selector/EndpointSlice/ready → dataplane/LB/NodePort → Pod listener → TLS/HTTP và ứng dụng**. **Không mở rộng phạm vi mạng hoặc thay cấu hình theo phỏng đoán**; giữ bằng chứng theo từng chặng, nêu điều chưa biết và xác minh cả dịch vụ lẫn bảo mật sau thay đổi có phê duyệt.













