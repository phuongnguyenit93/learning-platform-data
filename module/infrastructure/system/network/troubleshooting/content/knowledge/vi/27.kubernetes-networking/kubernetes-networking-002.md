# Kiểm tra ứng dụng lắng nghe trong Pod trước khi kiểm tra Service

## 1. Tình huống: Service lỗi, nhưng Pod chỉ lắng nghe trên localhost

Một ứng dụng API đặt trong namespace `shop` có Service `orders`. Client báo `http://orders.shop.svc:80/healthz` không truy cập được; nhóm vận hành định sửa CoreDNS, khởi động lại `kube-proxy` hoặc tạo lại Service. Nhưng khi kiểm tra Pod đích:

~~~text
Pod status: Running
Pod IP: 10.40.2.21
Service port: 80
Service targetPort: 8080

Inside target Pod:
  ss -lnt
  LISTEN 0 128 127.0.0.1:8080 0.0.0.0:*

  curl http://127.0.0.1:8080/healthz
  HTTP 200

  curl http://10.40.2.21:8080/healthz
  Failed to connect
~~~

App **có socket listen**, nhưng chỉ bind `127.0.0.1` trong network namespace của Pod. Service thường chuyển traffic tới **PodIP:targetPort**; packet dành cho `10.40.2.21:8080` không tự được đưa vào socket đang chỉ bind loopback. Sửa selector hoặc DNS **không sửa được lỗi bind**.

Ngược lại, nếu `PodIP:8080` đã hoạt động từ client Pod khác mà `Service:80` không hoạt động, lúc đó kiểm Service, EndpointSlice và data plane là hướng đi có cơ sở.

Bài thuộc chương **Kubernetes** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là rèn kiểm tra DNS, IP, routing, TCP, TLS và HTTP theo thứ tự và dùng logs/capture để khoanh vùng, **không thay cấu hình theo phỏng đoán**.

### Sau bài này, bạn có thể

1. Phân biệt Pod `Running`, container `running`, process alive, socket `LISTEN`, readiness và HTTP response.
2. Tìm **đúng Pod/replica/container**, xác nhận socket TCP/UDP đang bind trên `127.0.0.1`, `0.0.0.0`, Pod IP, `::1` hoặc `::`.
3. Thử **localhost trong Pod → PodIP từ Pod → PodIP từ client Pod → Service** để xác định ranh giới thất bại.
4. Sử dụng `kubectl get`, `describe`, `logs`, `exec`, `ss`, `curl` và debug container đúng quyền.
5. Hiểu `containerPort`, `Service.spec.ports[].port`, `targetPort` số/tên, selector, EndpointSlice và endpoint readiness.
6. Phân biệt ứng dụng chưa listen với lỗi CNI/NetworkPolicy, service mesh, kube-proxy/eBPF, DNS, Ingress/Gateway, TLS và gRPC.
7. Lập giả thuyết, đối chứng, báo cáo evidence và đề xuất thay đổi có phê duyệt/rollback.

> **An toàn:** `shop`, `orders`, `10.40.2.21` và `cluster.local` chỉ minh họa; cluster domain có thể khác. Chỉ chạy trên cluster/namespace được phép. Không tự xóa hoặc restart Pod/Service, sửa NetworkPolicy, bật privileged debug container hay cài tool vào image production. Pcap, logs và YAML có thể chứa secrets hoặc địa chỉ nội bộ: chỉ thu tối thiểu và che thông tin trước khi chia sẻ.

## 2. Mô hình đường đi: đích cuối phải có socket ứng dụng

~~~mermaid
flowchart LR
    A["Client Pod"] --> D["DNS orders.shop.svc"]
    D --> S["ClusterIP 10.96.30.12:80"]
    S --> L["Service data plane<br/>kube-proxy hoặc eBPF"]
    L --> P["Pod IP 10.40.2.21:8080"]
    P --> B["App LISTEN<br/>0.0.0.0:8080"]
~~~

Sơ đồ là trường hợp **ClusterIP TCP phổ biến**, không đại diện mọi triển khai. Headless Service có thể trả Pod IP; CNI/service mesh có thể thêm hoặc thay chặng. Nhưng bất kỳ đường nào cũng cần một server có khả năng tiếp nhận traffic **trên địa chỉ, port và protocol tương ứng**.

### 2.1. Sáu mức bằng chứng

| Quan sát | Xác nhận | **Chưa** chứng minh |
| --- | --- | --- |
| Pod `phase=Running` | Pod đã có container được tạo trong vòng đời | App hiện khỏe và listen |
| Container `state.running` | Process chính container đang chạy | App đã bind đúng port |
| `ps` thấy process | Process tồn tại lúc kiểm | Socket đã mở hoặc HTTP handler có đáp ứng |
| `ss -lnt` thấy `127.0.0.1:8080` | TCP listen trên Pod loopback | Client ngoài Pod truy cập PodIP:8080 được |
| `ss -lnt` thấy `0.0.0.0:8080` | IPv4 wildcard listener trong Pod netns | CNI, TLS, HTTP, Service đều tốt |
| Client Pod nhận HTTP 200 từ `PodIP:8080` | Direct Pod path và HTTP endpoint chạy cho phép thử | DNS/selector/Service và mọi replica đều khỏe |

**`containerPort: 8080` không mở TCP listener.** Trường này chỉ mô tả cổng trong Pod spec và có thể được dùng cho named `targetPort`/probes. Kernel socket chỉ tồn tại khi **tiến trình thật** thực hiện listen/bind.

### 2.2. Bốn ranh giới để khoanh vùng

~~~text
A. Target Pod -> 127.0.0.1:8080/healthz
B. Target Pod -> 10.40.2.21:8080/healthz
C. Client Pod -> 10.40.2.21:8080/healthz
D. Client Pod -> orders.shop.svc:80/healthz
~~~

- **A** kiểm loopback, socket/app cơ bản.
- **B** kiểm app tiếp nhận trên Pod IP **từ cùng netns**.
- **C** thêm CNI/inter-Pod route/source identity/network policy.
- **D** thêm DNS Service name, selector/EndpointSlice, port translation, Service dataplane.

Thử đúng **protocol, HTTP Host, path, TLS SNI, source namespace, IPv4/IPv6**; các thử nghiệm này không hoàn toàn tương đương nếu có proxy/sidecar.

## 3. Trước khi kiểm Pod: xác định đúng workload, replica và thời điểm

### 3.1. Ghi triệu chứng và phạm vi

~~~text
Time/timezone; cluster/kubectl context, namespace:
App/Service FQDN, URL path, HTTP method, port, TCP/UDP:
Actual client Pod, source namespace/node/IP:
Target Deployment/StatefulSet, Pod name/UID/IP/node:
Số replicas, Pod nào lỗi, có rollout/restart không:
Error: NXDOMAIN, refused, timeout, TLS alert, 503, gRPC deadline:
Probes, sidecar/service mesh, NetworkPolicy, IPv4/IPv6:
Những thay đổi gần đây, evidence và quyền thực thi:
~~~

Một service load-balance đến ba Pods có thể chập chờn vì **chỉ một replica bind sai**. Không chọn ngẫu nhiên một Pod khỏe rồi suy các replicas còn lại đều đúng.

### 3.2. Đọc trạng thái Pods và logs đúng container

~~~bash
kubectl get pods -n shop -l app=orders -o wide
kubectl get deployment -n shop orders
kubectl describe pod -n shop orders-abc123

# Các container names thực tế
kubectl get pod -n shop orders-abc123 \
  -o jsonpath='{.spec.containers[*].name}{"\n"}'

# Lấy logs đúng app container, cửa sổ và giới hạn
kubectl logs -n shop orders-abc123 -c app \
  --since=20m --tail=200 --timestamps

# Chỉ khi container restart và old log còn
kubectl logs -n shop orders-abc123 -c app \
  --previous --tail=200 --timestamps
~~~

Label `app=orders` và tên Pod chỉ minh họa. Pod thực tế có thể có containers `app`, `envoy`, `metrics`, init/sidecar khác nhau. Chọn `-c app` đúng tên thay vì vô tình đọc logs proxy. Nếu Pod biến mất và được tạo mới, **Pod UID/IP khác** dù tên workload còn tương tự.

### 3.3. Đọc instance, status và restartCount

~~~bash
kubectl get pod -n shop orders-abc123 \
  -o jsonpath='{.metadata.uid}{"\n"}{.status.phase}{"\n"}{.status.podIP}{"\n"}{.spec.nodeName}{"\n"}{.status.startTime}{"\n"}'

kubectl get pod -n shop orders-abc123 \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" ready="}{.ready}{" restarts="}{.restartCount}{" state="}{.state}{"\n"}{end}'
~~~

`Running` không bảo đảm listener đã bind. `CrashLoopBackOff` là một waiting reason thường gặp khi app exit/restart lặp, chứ không phải ứng dụng đã sẵn sàng. `Ready=True` do Kubernetes đánh giá từ probes/gates, **không chứng minh tất cả HTTP paths hay targetPorts đều đúng**. Nếu status thay đổi trong khi chạy lệnh, cần ghi **timestamp + Pod UID** và kiểm lại.

### 3.4. Tìm thông tin cấu hình nhưng không cho rằng nó là sự thật vận hành

~~~bash
# Đọc đúng workload, có thể có internal metadata; không dán vào ticket công khai
kubectl get deployment -n shop orders -o yaml

# Khai báo các containerPorts trên Pod spec
kubectl get pod -n shop orders-abc123 \
  -o jsonpath='{range .spec.containers[*]}{.name}{": "}{range .ports[*]}{.name}{"="}{.containerPort}{" "}{end}{"\n"}{end}'
~~~

Một cấu hình ghi `containerPort: 8080`, `PORT=8080` hoặc `HTTP_BIND_ADDR=0.0.0.0` chỉ là **ý định cấu hình**. Process có thể dùng flag khác, ConfigMap cũ, sai environment binding hoặc startup failed. Xác minh **logs và socket thực**.

## 4. Process container có chạy và bind thành công không?

### 4.1. Đọc lỗi startup trước khi nghi Service

~~~text
Listening on 127.0.0.1:8080
Bind failed: address already in use
Cannot assign requested address
Configuration loaded: PORT=9090
Startup waiting for database migration
Application process exited with code 1
~~~

Giải thích: app có thể listen localhost, xung đột port, bind một Pod IP không tồn tại, dùng nhầm port, chưa hoàn thành migration, crash/OOM hoặc chưa nhận config. **Không có TCP listener tại thời điểm lỗi** thì Service không thể tự tạo nó.

Nếu log đã in `Listening` nhưng process restart ngay sau đó, snapshot `ss` có thể không thấy; kiểm container `restartCount`, `lastState` và logs `--previous`. Nếu container bị kill vì startup/liveness probe, xem Events để hiểu **thứ tự process start → probe fail → restart**.

### 4.2. Ports metadata không tạo socket

~~~yaml
containers:
  - name: app
    image: registry.example.test/orders:v1
    ports:
      - name: http
        containerPort: 8080
        protocol: TCP
~~~

`containerPort` thường không bắt buộc để ứng dụng listen TCP, và Kubernetes không tự mở port. Nó **có vai trò** khi named Service `targetPort: http` hoặc named probe port cần tìm tên `http` trong Pod spec. Nhưng việc khai báo cổng đúng **không bảo đảm process bind đúng**.

### 4.3. Process sharing và nhiều container trong Pod

Các containers trong một Pod thông thường chia sẻ **network namespace và Pod IP**, nên một sidecar có thể listen cổng trong cùng không gian với app, thậm chí chiếm cổng app cần bind. Các containers không mặc nhiên chia sẻ PID namespace; `ss -p` có thể không hiện process owner nếu thiếu visibility/permissions. **Không suy socket thuộc app chỉ từ thấy cổng**, kiểm app/sidecar log và đúng PID/runtime.

Với Pod `hostNetwork: true`, network namespace có thể là **node network namespace**, nơi port collisions/loopback semantics khác Pod thường. Phải xác minh Pod spec trước khi diễn giải `0.0.0.0:8080` và test từ host.

## 5. Xác minh socket với ss và bind address

### 5.1. Chạy lệnh trong đúng Pod và container

~~~bash
# Chỉ chạy khi container có ss và RBAC exec cho phép
kubectl exec -n shop orders-abc123 -c app -- ss -lntp
kubectl exec -n shop orders-abc123 -c app -- ss -lnup
kubectl exec -n shop orders-abc123 -c app -- ss -ntoi state established
~~~

`ss -lntp` liệt kê TCP listeners, `ss -lnup` giúp nhìn UDP sockets, `ss -ntoi` nhìn TCP connections nếu có. `-p` có thể không hiển thị PID khi process nằm trong PID namespace khác hoặc thiếu quyền, nhưng **socket entry vẫn có thể tồn tại**.

### 5.2. Đọc đúng Local Address

| Local Address:Port trong Pod | Ý nghĩa | Hệ quả cho phép thử |
| --- | --- | --- |
| `127.0.0.1:8080` | IPv4 loopback | Pod localhost có thể OK, PodIP có thể refused |
| `0.0.0.0:8080` | IPv4 wildcard **trong netns** | Có thể nhận trên Pod IPv4, nếu policy/route cho phép |
| `10.40.2.21:8080` | Bind chính xác Pod IPv4 | Chỉ address tương ứng; IP có thể đổi sau restart |
| `[::1]:8080` | IPv6 loopback | IPv4 loopback không tự được phục vụ |
| `[::]:8080` | IPv6 wildcard | Dual-stack IPv4 phụ thuộc `IPV6_V6ONLY`/socket behavior |
| `0.0.0.0:9090` | Đang nghe cổng 9090 | Service targetPort 8080 sẽ sai nếu không có listener 8080 |

`0.0.0.0` trong listener **không có nghĩa public Internet exposure**; đó là wildcard IPv4 trong namespace. UDP **không có TCP LISTEN/handshake**; muốn chẩn đoán QUIC, DNS hay UDP app, phải xem UDP bind và traffic/response đúng protocol.

### 5.3. Bảng diễn giải dấu hiệu

| Quan sát | Giả thuyết | Thử tiếp |
| --- | --- | --- |
| Không có port app | Chưa start, process crash, sai container/Pod | Events, logs, restartCount, container command |
| Chỉ `127.0.0.1:8080` | Bind loopback | So curl localhost với Pod IP |
| Listen port 9090 | Runtime config khác spec | Log actual port; kiểm targetPort khi sang Service |
| Listen `[::]` nhưng IPv4 fail | IPv6-only hoặc stack config | Thử IPv6/IPv4 riêng, kiểm socket options |
| Sidecar listen app port | Port collision hoặc proxy | Log sidecar và app, process ownership |
| Socket LISTEN nhưng HTTP 503 | Handler/app dependencies/backend lỗi | App trace, HTTP path/Host, readiness |
| LISTEN biến mất theo phút | Process restart hoặc dynamic binding | Logs --previous, readiness/liveness, timeline |

**Không kết luận “không có listener” từ lỗi `ss: not found`.** Image `scratch`/distroless có thể không cài shell, `ss` hoặc `curl` mà app vẫn phục vụ bình thường.

## 6. Phép thử A → B → C → D: thu hẹp phạm vi từ Pod ra Service

### 6.1. A: localhost trong target Pod

~~~bash
kubectl exec -n shop orders-abc123 -c app -- \
  curl -sv --connect-timeout 2 --max-time 5 \
  http://127.0.0.1:8080/healthz
~~~

HTTP 200 cho phép thử này chứng minh handler chạy **qua loopback của Pod**. Không chứng minh route tới Pod IP hay Service. `curl -v` có thể in headers nhạy cảm; chỉ dùng health path không tiết lộ dữ liệu và che output khi chia sẻ.

Nếu có `wget` nhưng không có curl:

~~~bash
kubectl exec -n shop orders-abc123 -c app -- \
  wget -S -O - http://127.0.0.1:8080/healthz
~~~

Options của BusyBox wget/curl khác nhau theo version; thiếu binary không phải network failure.

### 6.2. B: Pod IP từ chính target Pod

~~~bash
kubectl exec -n shop orders-abc123 -c app -- \
  curl -sv --connect-timeout 2 --max-time 5 \
  http://10.40.2.21:8080/healthz
~~~

A OK, B refused và `ss` chỉ bind `127.0.0.1` là bằng chứng mạnh của **bind address mismatch**. A OK/B fail cũng có thể do sidecar redirect hoặc IPv6 family nên phải kiểm socket/proxy. B OK mới chứng minh **PodIP local path**; không tự chứng minh inter-Pod connectivity.

### 6.3. C: Pod IP từ một client Pod khác được phép

~~~bash
# diag-client là Pod đã có sẵn và được cấp quyền, không tự tạo Pod mới
kubectl exec -n shop diag-client -- \
  curl -sv --connect-timeout 2 --max-time 5 \
  http://10.40.2.21:8080/healthz
~~~

B OK, C timeout gợi ý **CNI/inter-Pod route, NetworkPolicy, host firewall, source identity hoặc sidecar**. Ghi client namespace, Pod IP, node, target UID và cùng-node/cross-node. Một client Pod nằm cùng node có thể đi đường khác client ở node khác. Không chọn client có allow policy đặc biệt rồi tổng quát hóa mọi Pods.

### 6.4. D: Service FQDN từ client Pod

Chỉ sau khi app/Pod IP được kiểm:

~~~bash
kubectl exec -n shop diag-client -- \
  curl -sv --connect-timeout 2 --max-time 5 \
  http://orders.shop.svc:80/healthz
~~~

Nếu C OK tới **tất cả Pods liên quan**, D fail, chuyển sang Service selector/EndpointSlice/targetPort/data plane, hoặc DNS nếu hostname không resolve. Nếu C và D cùng fail, chưa có lý do sửa CoreDNS đầu tiên.

### 6.5. Kết hợp A–D thành bản đồ giả thuyết

| A localhost | B PodIP local | C PodIP peer | D Service | Nghiên cứu đầu tiên |
| --- | --- | --- | --- | --- |
| Fail | Fail | Fail | Fail | Process/socket/port/scheme/app |
| OK | Fail | Fail | Fail | Bind loopback, IPv4/IPv6, local proxy |
| OK | OK | Fail | Fail | CNI, policy, route giữa Pods |
| OK | OK | OK | Fail | DNS, selector, EndpointSlice, targetPort, VIP |
| OK | OK | OK | OK | Basic path tốt; cần test nghiệp vụ/TLS/HTTP |
| Kết quả từng replica khác | Khác | Khác | Chập chờn | Replica drift, rollout/readiness hoặc LB |

Bảng chỉ là định hướng: giữ **HTTP method/path, Host/SNI, protocol, IP family, thời điểm và source identity** khi đối chiếu. Một HTTP 404 không phải lỗi TCP connect; một 401 có thể do xác thực chứ không phải network.

## 7. Protocol và địa chỉ: TCP LISTEN không đồng nghĩa HTTP OK

### 7.1. HTTP/HTTPS: scheme và virtual host

Một app chỉ nhận HTTPS trên 8443; thử `http://PodIP:8443` có thể lỗi dù TCP socket listen. Nếu app yêu cầu HTTP Host là `orders.shop.svc`, GET bằng Pod IP có thể trả 404 khác với request thực. Dùng đúng **scheme, Host header, SNI, CA**. Không dùng `curl -k` bỏ xác thực certificate làm tiêu chuẩn pass production.

### 7.2. gRPC

gRPC qua HTTP/2 thường không có GET `/healthz` trừ khi app triển khai. HTTP/1.1 curl trả 404/415 không chứng minh gRPC listener chết. Nếu được phép và có công cụ, dùng gRPC health protocol hoặc `grpcurl` với TLS mode và service name đúng. gRPC DeadlineExceeded còn có thể do flow control, server queue, sidecar retry; cần trace/request ID.

### 7.3. UDP/QUIC

Một workload dùng UDP/443 không có TCP LISTEN. Dùng `ss -lnu` và kiểm datagram/response bằng client hỗ trợ UDP/QUIC. Đối chiếu `Service.spec.ports[].protocol`; Service port TCP/443 không tự forward UDP/443. Đừng dùng TCP `Test-NetConnection` để kết luận QUIC hoạt động.

### 7.4. IPv4/IPv6

Pod dual-stack có thể có `status.podIPs`; Service có `ipFamilies`/`clusterIPs`. `127.0.0.1` là IPv4 loopback, `::1` là IPv6 loopback. `[::]` có thể chỉ IPv6 hoặc nhận thêm IPv4-mapped tùy socket flag và OS. Tách A/AAAA, Pod IPv4/IPv6, network policies, route và listener; kết quả IPv4 không tự đại diện IPv6.

## 8. Readiness, liveness và startup probes không thay thế socket check

### 8.1. Mỗi probe phục vụ quyết định khác nhau

- **Startup probe:** nếu cấu hình, cho phép app có thêm thời gian khởi tạo trước khi liveness/readiness bắt đầu ảnh hưởng theo hành vi của kubelet. Failure kéo dài có thể dẫn tới restart tùy threshold.
- **Liveness probe:** thất bại đủ ngưỡng có thể dẫn tới container restart; dùng để phát hiện process không thể tự phục hồi, không phải để thay toàn bộ kiểm tra dependency.
- **Readiness probe:** phản ánh Pod có sẵn sàng nhận traffic theo phép kiểm đã cấu hình hay không; readiness failure khiến Pod **thường** không được dùng như endpoint ready của Service, nhưng có ngoại lệ như `publishNotReadyAddresses` hoặc cơ chế proxy/headless đặc biệt.
- **Pod Ready condition:** phụ thuộc readiness containers và có thể phụ thuộc **readiness gates** khác; không tự đồng nghĩa tất cả user-facing paths trả 200.

### 8.2. Ví dụ probe đúng cổng nhưng sai bind

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: shop
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      containers:
        - name: app
          image: registry.example.test/orders:v1
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
~~~

Đây là **ví dụ đọc để phân tích**, không phải lệnh đề nghị áp dụng. Kubelet HTTP probe thường đến **Pod IP**, không giống lệnh curl `127.0.0.1` chạy bên trong container. Nếu app chỉ bind loopback mà readiness HTTP probe dùng Pod IP, probe có thể fail dù curl localhost 200.

Không sửa readinessProbe `httpGet` thành `exec: curl localhost` chỉ để Pod thành Ready nếu Service vẫn không thể đến PodIP:8080. Điều đó **che lấp lỗi bind** và có thể khiến endpoint không thực sự khỏe được chọn.

### 8.3. Probe thành công nhưng nghiệp vụ vẫn lỗi

Một `tcpSocket` readiness chỉ xác minh có thể thiết lập TCP ở port kiểm tra, không chứng minh HTTP path, gRPC service, DB dependency hoặc TLS handshake của client thật. Một HTTP readiness `/ready` có thể trả 200 nhưng `/orders` trả 503 do downstream database; do đó kiểm **cùng protocol/Host/SNI/path** mà ticket báo lỗi.

Nếu readiness dùng HTTP trên port 9000 (admin), còn Service chuyển đến port 8080 (app), readiness true **không chứng minh listener port 8080 tồn tại**. Điều đó cần `ss` và PodIP:8080 test riêng.

### 8.4. Kiểm Events trước khi đổi thresholds

~~~bash
kubectl describe pod -n shop orders-abc123
kubectl get pod -n shop orders-abc123 -o yaml
kubectl logs -n shop orders-abc123 -c app --previous --tail=100
~~~

Tìm `Unhealthy`, `Readiness probe failed`, `Liveness probe failed`, `Back-off restarting failed container`, `OOMKilled`, startup failure, event timestamps. Event history có thể hết retention; **không thấy event không đủ chứng minh probe chưa bao giờ fail**. Nếu Pod thay UID sau rollout, xem đúng instance.

### 8.5. Trường hợp readiness khác endpoint readiness

Với Service selector thông thường, controller phản ánh Pod readiness vào EndpointSlice condition `ready`. Nhưng cần kiểm `serving` và `terminating` trong quá trình graceful shutdown, và một số Service có `publishNotReadyAddresses` khiến endpoint handling khác bình thường. Đừng đơn giản đếm số Pod `Running` thành số endpoints thực nhận traffic.

## 9. Cách debug khi image không có shell hoặc ss

### 9.1. Không cài tool vào app image đang chạy

Distroless và scratch images có thể không có `/bin/sh`, `curl`, `ss`, `ping`. Thông báo:

~~~text
exec: "ss": executable file not found
exec: "/bin/sh": stat /bin/sh: no such file or directory
~~~

là lỗi **thiếu công cụ user-space**, không phải bằng chứng Pod network lỗi. Đừng rebuild/deploy container production chỉ để thêm `tcpdump` trong một incident.

### 9.2. Ephemeral debug container: có quyền mới dùng

Một phương án trong cluster hỗ trợ ephemeral containers và RBAC phù hợp:

~~~bash
# Có tác động: tạo ephemeral container trong Pod; chỉ thực hiện sau approval
kubectl debug -n shop -it orders-abc123 \
  --image=registry.example.test/approved-netdiag:stable \
  --target=app -- /bin/sh
~~~

Image `approved-netdiag` là placeholder cho image đã được tổ chức duyệt, không mặc định tồn tại. `kubectl debug` **thay đổi Pod spec ở ephemeralContainers**, không hoàn toàn read-only. Debug container chia sẻ Pod network namespace nên có thể dùng `ss` để thấy sockets, nhưng **không bảo đảm chia sẻ process namespace**: hỗ trợ `--target`/PID visibility tùy runtime/Kubernetes phiên bản/capabilities. Nó cũng có filesystem và environment riêng, nên `curl`/DNS/TLS trust store của debug image có thể khác ứng dụng.

Không bật `--privileged`, `--copy-to` hay host PID/network flags ngoài quy trình để vượt policy. Nếu không đủ quyền, ghi blocker và dùng app logs, probe results, client Pod được phép và CNI telemetry.

### 9.3. Pod client chẩn đoán: giữ source identity

Nếu cluster đã có một Pod diagnostic được phép, dùng `kubectl exec` trong Pod đó để test PodIP:port. Nhưng Kubernetes NetworkPolicy có thể cho phép hoặc chặn theo **namespaceSelector/podSelector**; test từ Pod diag-client không cùng labels/service account hoặc node có thể đi đường khác client ứng dụng.

Một test mạnh hơn là **thử từ chính client Pod đang lỗi**, nếu có tool và quyền, hoặc từ approved debug container trong **cùng client Pod network namespace**. Tránh tạo một privileged Pod “allow all” rồi khẳng định production client path đã tốt.

### 9.4. Không dùng nsenter vào node không có quyền

Node-level `nsenter`, CNI map, eBPF trace hoặc host network packet capture có thể cần root/capabilities. Worker vận hành application không nhất thiết có node access; lựa chọn đầu tiên là `kubectl get/describe/logs` và tests trong Pods theo RBAC. Nếu bắt buộc đo node veth, nhờ cluster owner được phép; **không triển khai DaemonSet privileged chỉ để thử**.

## 10. Port-forward là phép thử hữu ích nhưng rất dễ bị hiểu sai

### 10.1. Port-forward Pod để kiểm HTTP handler

~~~bash
# Tạo đường local qua kubectl/apiserver/kubelet, có quyền mới chạy
kubectl port-forward -n shop pod/orders-abc123 18080:8080

# Từ terminal khác, gọi cổng local trên máy operator
curl -sv --max-time 5 http://127.0.0.1:18080/healthz
~~~

`kubectl port-forward` đi qua control-plane/kubelet streaming, không phải đường bình thường **client Pod → ClusterIP → PodIP**. Tùy kubelet/runtime, port-forward có thể nối đến **loopback bên trong Pod netns**, vì thế nó **có thể hoạt động khi app chỉ bind 127.0.0.1**, trong khi PodIP:8080 từ peer Pod fail.

**Do đó port-forward Pod thành công không chứng minh Service, PodIP reachability, CNI hoặc NetworkPolicy production đã hoạt động.**

### 10.2. Port-forward Service cũng không kiểm toàn bộ Service dataplane

~~~bash
kubectl port-forward -n shop service/orders 18080:80
~~~

Kubectl có thể **chọn một Pod theo Service selector** và chuyển cổng tới target Pod, thay vì gửi một request bình thường qua ClusterIP/LB dataplane. Với Service không có selector hoặc cấu hình đặc biệt, port-forward có thể không hỗ trợ. Phép thử thành công không bảo đảm kube-proxy/eBPF VIP rules, CoreDNS hoặc connectivity của production client.

Port-forward còn có thể kiểm **một Pod duy nhất**. Khi nhiều replica, một lần thành công không chứng minh các endpoints còn lại. Phải đặt test C và D từ client Pod để phân biệt.

### 10.3. Ghi rõ phạm vi và hạn chế

Một báo cáo nên viết:

~~~text
Pod port-forward -> HTTP 200:
  Confirms app can respond via kubelet-forwarded path to selected Pod.

Direct PodIP from application client Pod -> timeout:
  Indicates direct Pod network path/policy or address bind issue.
  Service dataplane was NOT validated by port-forward result.
~~~

Không mở port-forward trên địa chỉ public bằng `--address 0.0.0.0` khi chưa có quyền; mặc định dùng loopback local phù hợp test. Đường port-forward có thể bypass controls mà ứng dụng thật phải đi qua, nên không dùng làm workaround lâu dài.

## 11. Chuyển sang Service **sau** khi Pod đã được chứng minh reachable

### 11.1. Checkpoint trước khi sang bước Service

Chỉ chuyển trọng tâm khi đã ghi:

- Target Pod **đúng UID/replica**, process đang chạy, socket nghe trên đúng address/port/protocol;
- A/B đã cho thấy app phục vụ qua loopback và Pod IP;
- C từ **client Pod phù hợp** đến PodIP:targetPort thành công, hoặc nếu C fail thì điều tra path CNI/NetworkPolicy trước;
- Health check và request/Host/TLS semantics phù hợp;
- Có bằng chứng theo thời gian: log, `ss`, Pod IP, target port, source Pod.

Một ứng dụng chỉ lắng nghe loopback **không được chữa bằng cách đổi `Service.port`**. Một app chưa start vì DB migration **không được chữa bằng cách tạo lại ClusterIP**.

### 11.2. Xem cấu hình Service read-only

~~~bash
kubectl get service -n shop orders -o wide
kubectl describe service -n shop orders
kubectl get service -n shop orders -o yaml
~~~

Ghi:

~~~text
Service type: ClusterIP / NodePort / LoadBalancer / ExternalName / headless?
Namespace/name:
ClusterIP(s), ipFamilies, ipFamilyPolicy:
spec.selector (nếu có):
spec.ports: name, port, protocol, targetPort, nodePort (nếu có):
sessionAffinity, internalTrafficPolicy/externalTrafficPolicy:
publishNotReadyAddresses (nếu có):
Events và managed components:
~~~

Không phải mọi Service đều có selector: một Service **không selector** có thể có EndpointSlices được quản trị thủ công, không nhất thiết là cấu hình hỏng. `ExternalName` là DNS alias không dùng Service endpoints như ClusterIP thông thường; `clusterIP: None` (headless) xử lý discovery theo cách khác.

### 11.3. Tách ba khái niệm port

| Khái niệm | Ví dụ | Vai trò |
| --- | --- | --- |
| **Application listener** | App `0.0.0.0:8080` | Process thực bind/listen trong Pod netns |
| **Service `port`** | `port: 80` | Cổng client dùng khi gọi Service VIP/DNS |
| **Service `targetPort`** | `targetPort: 8080` | Cổng đích trên endpoint Pod sau Service translation |
| **`containerPort`** | `containerPort: 8080` | Metadata Pod, dùng định danh named targetPort/probe |
| **NodePort** | e.g. `nodePort: 32080` | Cổng cấp cho NodePort external path, không là app bind port |

Nếu app listen `9090` mà Service targetPort `8080`, lỗi **port mismatch**; không sửa `Service.port:80` thành `9090` để “trùng hết các số” nếu client contract cần 80. Chọn đúng targetPort tương ứng app, kiểm hết replicas và đổi có phê duyệt.

## 12. Service selector và EndpointSlice: Pod có được chọn không?

### 12.1. Service selector dựa trên Pod labels

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: shop
spec:
  selector:
    app: orders
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
~~~

Selector này tìm Pods thuộc namespace `shop` có label `app=orders`. Service có thể vẫn tồn tại, có ClusterIP hợp lệ dù **không chọn được Pod nào** vì labels Deployment template đổi thành `app=orders-v2`.

~~~bash
kubectl get service -n shop orders \
  -o jsonpath='{.spec.selector}{"\n"}'

kubectl get pods -n shop -l app=orders --show-labels -o wide

kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=orders -o wide
~~~

Dùng label selector thực tế từ Service; ví dụ `app=orders` không thay cho một Service selector có nhiều keys. `kubectl get pods -l` chỉ chọn theo labels, chưa tự cho biết Pod Ready và port listen.

### 12.2. EndpointSlice là nguồn xem endpoints quan trọng

~~~bash
# Read-only, xem records với port/IP/conditions
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=orders -o yaml
~~~

Trong các EndpointSlices liên quan, chú ý `ports[].name`, `ports[].protocol`, `ports[].port` và `endpoints[].addresses`, `conditions.ready/serving/terminating`, `targetRef`, `nodeName`, `zone` khi có. Một Service có thể có **nhiều EndpointSlices**; xem tất cả trước khi kết luận.

Một endpoint **được liệt kê** không bảo đảm nó `ready=true` hoặc listener thực hoạt động. Một EndpointSlice ghi `10.40.2.21:8080` có thể vẫn trỏ tới một Pod bind loopback. Controller cập nhật EndpointSlice theo Pod readiness/labels và có thể có độ trễ ngắn sau rollout; so Pod UID và timestamp.

### 12.3. Vì sao Pods Ready nhưng Service không có endpoint phù hợp?

Các khả năng:

- Service selector khác labels của Pod;
- Service và Pods ở **khác namespace** (selector thông thường chọn Pods cùng namespace);
- Pod đang `terminating`/chưa Ready, có readiness gate;
- Service `targetPort` **là tên không tồn tại trong Pod spec** hoặc port name không khớp;
- EndpointSlice controller chưa đồng bộ tại đúng thời điểm;
- Service không selector với EndpointSlices quản lý riêng, hoặc headless/ExternalName đặc biệt.

Không tạo EndpointSlice thủ công để che selector lỗi trừ khi Service được **thiết kế không selector** và có người sở hữu endpoint lifecycle. Kubernetes controller có thể ghi đè/điều hòa metadata.

### 12.4. Ready, serving và terminating: đọc đủ ngữ cảnh

EndpointSlice có thể mô tả các điều kiện:

- `ready`: phù hợp với việc endpoint sẵn sàng cho traffic thường trong nhiều cấu hình;
- `serving`: phản ánh endpoint còn phục vụ trong một số trường hợp termination;
- `terminating`: endpoint đang trong quá trình chấm dứt.

Đừng đồng nhất `ready=false` với “process đã chết”: Pod có thể vẫn xử lý các kết nối tồn tại khi đang shutdown. Ngược lại `publishNotReadyAddresses` có thể thay cách xử lý readiness của endpoints. Phải đọc **toàn Service spec và endpoint conditions**, nhất là khi lỗi chỉ xảy ra lúc rollout.

## 13. targetPort số, tên và sai lệch cổng theo replica

### 13.1. targetPort dạng số

~~~yaml
spec:
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
~~~

Client gọi Service :80; Service data plane chuyển tới endpoint Pod :8080. **App phải listen trên Pod IP:8080** và cùng transport protocol. Đổi `containerPort: 8080` trong spec không sửa một app thực listen ở 9090.

### 13.2. targetPort dạng tên

~~~yaml
# Service
spec:
  selector:
    app: orders
  ports:
    - name: web
      port: 80
      targetPort: http
      protocol: TCP
~~~

~~~yaml
# Container trong Pod
ports:
  - name: http
    containerPort: 8080
    protocol: TCP
~~~

`targetPort: http` cần tên port `http` được khai báo trong Pod. Kubernetes có thể resolve named targetPort thành số phù hợp từng Pod, ví dụ workload v1 port 8080, v2 port 9090, **nếu khai báo và app bind tương ứng**. Nhưng một typo `targetPort: htttp` không mở được listener, thậm chí endpoint port không được thiết lập phù hợp.

### 13.3. Khi targetPort không được khai báo

Nếu `targetPort` bị lược bỏ, Service thường dùng giá trị `port` làm target port mặc định cho phép ánh xạ. **Không giả định `containerPort` tự là targetPort** khi không được đặt theo name. Phải đọc field có hiệu lực và so với `ss`/PodIP test.

### 13.4. Port/protocol name trên EndpointSlice cần khớp

Với Service nhiều ports:

~~~yaml
ports:
  - name: http
    port: 80
    targetPort: http
    protocol: TCP
  - name: metrics
    port: 9090
    targetPort: metrics
    protocol: TCP
~~~

EndpointSlice có thể có các `ports[]` tương ứng; metrics port 9090 không chứng minh HTTP app port 8080 hoạt động. Không đọc nhầm endpoint port/protocol của metrics là endpoint của user-facing HTTP. Nếu có UDP và TCP cùng số port, phải tách transport.

### 13.5. Rolling update: named port có thể khác giữa Pods

Trong rollout, v1 app listen 8080, v2 listen 9090. Named `targetPort: http` có thể ánh xạ theo container port name của từng Pod; một số EndpointSlices có thể khác port grouping. Nếu chỉ kiểm `orders-abc123` v1 đang khỏe, client service load-balance sang v2 đang bind sai sẽ tạo lỗi chập chờn.

Phải đối chiếu **mọi ready endpoint Pod UID, app process port, EndpointSlice resolved port và response**. Chỉ kết luận lỗi Service khi đã loại sai lệch từng replica.

## 14. Kiểm Service data plane sau khi endpoint đã tốt

### 14.1. Service DNS, VIP và direct PodIP không cùng một phép thử

Từ client Pod đúng:

~~~bash
# DNS tới Service FQDN; binary nslookup/dig có thể không có
kubectl exec -n shop diag-client -- \
  nslookup orders.shop.svc

# Gọi DNS Service (thêm resolver)
kubectl exec -n shop diag-client -- \
  curl --connect-timeout 2 --max-time 5 \
  http://orders.shop.svc:80/healthz

# Gọi ClusterIP trực tiếp (bỏ qua DNS name resolution)
kubectl exec -n shop diag-client -- \
  curl --connect-timeout 2 --max-time 5 \
  http://10.96.30.12:80/healthz
~~~

Nếu direct PodIP thành công, ClusterIP fail còn EndpointSlice đúng, kiểm **Service dataplane**: kube-proxy (iptables/IPVS) hoặc CNI eBPF replacement, Conntrack/NAT, policies, IP family. Nhưng nếu gọi ClusterIP bằng IP literal và HTTP handler yêu cầu virtual Host, response 404 có thể là app behavior khác với FQDN. Giữ Host header/scheme phù hợp.

### 14.2. Không mặc định mọi cluster có kube-proxy

Một số CNI triển khai Service VIP bằng eBPF, có thể không chạy kube-proxy. Do đó “Pod IP được mà Service IP không được” **không tự dẫn đến restart kube-proxy**. Trước tiên xác nhận cluster networking mode do platform team quản lý, xem metrics/logs/rules/conntrack của đúng node và source flow.

### 14.3. Headless Service và ExternalName khác ClusterIP

- `clusterIP: None` (headless): DNS có thể trả endpoint addresses trực tiếp, không có một ClusterIP VIP để test như thường lệ.
- `type: ExternalName`: Kubernetes DNS ánh xạ đến hostname khác; không dùng selector/EndpointSlice thông thường cùng cách.
- `NodePort`/`LoadBalancer`: có thêm đường từ bên ngoài vào node/LB; app PodIP vẫn cần hoạt động, nhưng externalTrafficPolicy, health checks, provider LB và network ACL thêm biến.

Vì thế phải **đọc spec.type/clusterIP/selector/ports** trước khi áp playbook cho Service. Không dùng `kubectl port-forward service` như bằng chứng Service VIP path đã hoạt động.

### 14.4. Quy tắc tách DNS và dataplane

| Thử từ client Pod | Kết quả | Giả thuyết |
| --- | --- | --- |
| Service FQDN không resolve, ClusterIP HTTP OK | DNS/resolver/search domain/path | Không ưu tiên app socket |
| Service FQDN resolve tới ClusterIP, VIP timeout, PodIP OK | Service LB/conntrack/policy | Không ưu tiên DNS |
| ClusterIP OK, external LB fail | Ingress/LB/NodePort/TLS external path | Không ưu tiên Pod listener |
| Direct PodIP fail và VIP fail | App/CNI/policy trực tiếp | Chưa được kết luận Service lỗi |
| VIP HTTP 503 nhưng TCP connect OK | App/proxy HTTP/readiness/path/backend | Không phải DNS NXDOMAIN |

Dùng cùng Host, transport và source traffic khi có thể. Với headless/ExternalName hoặc service mesh, ma trận cần điều chỉnh theo thực tế.

## 15. Khi direct PodIP từ peer fail: NetworkPolicy, CNI và route

### 15.1. Chính xác NetworkPolicy bảo vệ chiều nào?

Kubernetes NetworkPolicy chuẩn có **ingress/egress policies** chọn Pod theo labels và namespace. Policy có thể chặn client→server theo source/dest identities, port/protocol; policy có thể được thực thi bởi CNI hỗ trợ và có chính sách mở rộng của vendor. **Policy không tạo listener** và không sửa sai bind address.

~~~bash
# Chỉ đọc, không sửa policy
kubectl get networkpolicy -n shop
kubectl describe networkpolicy -n shop

# Đúng source/dest Pod labels và namespace labels
kubectl get pods -n shop --show-labels -o wide
kubectl get namespace shop --show-labels
~~~

Một Pod chưa bị policy select không nhất thiết bị chặn bởi default-deny khác namespace/vendor. Một `NetworkPolicy` YAML có `ingress` không đủ chứng minh enforcement đang diễn ra nếu CNI không hỗ trợ. Cần CNI dataplane/flow logs và policy metrics theo quyền.

### 15.2. Cùng node và khác node

Nếu direct PodIP từ client cùng node OK nhưng từ client khác node timeout:

- Kiểm cross-node Pod routes/CNI encapsulation, VTEP, node firewalls, underlay MTU/PMTUD;
- Capture source Pod, source node egress, target node ingress và destination Pod với correct outer/inner filter;
- Kiểm packet loss/route asymmetry/return traffic;
- Kiểm source policy trước khi kết luận “CNI lỗi”.

Không tự flush conntrack, đổi iptables, restart CNI DaemonSet hoặc tăng MTU trong production để thử. Cần so **source/dest/node/time** đúng những path lỗi.

### 15.3. Packet capture phải chọn đúng layer

~~~text
Pod A inner:
  10.40.1.10:51024 -> 10.40.2.21:8080 TCP SYN

Overlay underlay:
  192.0.2.10:ephemeral -> 192.0.2.11:4789 UDP VXLAN
  Encapsulated inner TCP SYN

Target Pod inner:
  10.40.1.10:51024 -> 10.40.2.21:8080 TCP SYN
~~~

Nếu ở physical NIC thấy chỉ outer UDP, BPF `tcp port 8080` có thể không match. **Không kết luận SYN bị mất** nếu filter sai tầng hoặc client Pod ở source policy khác. Bắt gói có thể cần node admin; trong mọi trường hợp hạn chế thời gian/bytes và tránh app payload nhạy cảm.

### 15.4. Source identity làm thay đổi kết quả

Một client Pod có label `role=frontend` có thể được NetworkPolicy allow, còn `diag-client` không. Nếu test từ diag-client fail nhưng frontend thật OK, khác biệt là **policy/source identity**, chưa phải Pod app listener. Ngược lại test từ diag-client allow-all OK không chứng minh frontend sẽ OK. Luôn ghi actual source workload và labels, source IP/node và policy zone.

## 16. Sidecar, Ingress, Gateway và TLS: tránh đổ lỗi sai tầng

### 16.1. Pod có sidecar vẫn chia network namespace

Một Pod gồm app và Envoy sidecar thường chia sẻ network namespace nhưng có **hai TCP listeners/connections**. Sidecar có thể nhận mTLS, chuyển HTTP tới `127.0.0.1:8080`, hoặc intercept bằng iptables/eBPF. Trong trường hợp này:

- `curl localhost` có thể bypass proxy hoặc đi đường proxy khác tùy cấu hình;
- `curl PodIP` có thể được sidecar intercept;
- `ss` có thể hiện port của sidecar, không phải app;
- Inbound từ mesh client qua proxy có thể thành công dù app **chỉ bind loopback**, nhưng không được suy điều này cho mọi traffic hoặc plain Kubernetes Service.

Do đó phải xem **mesh routing/redirection/Inbound configuration** và app/sidecar logs khi có mesh. Quy tắc "loopback-only không tới PodIP" áp dụng cho **đường TCP trực tiếp** không có proxy/redirect thay đổi, không loại trừ các kiến trúc service mesh có chủ ý.

### 16.2. Service success chưa chứng minh Ingress/Gateway success

Đường từ bên ngoài có thể là:

~~~mermaid
flowchart LR
    U["External client"] --> W["WAF / external LB"]
    W --> I["Ingress/Gateway controller"]
    I --> S["Kubernetes Service"]
    S --> P["Pod app"]
~~~

Nếu direct PodIP và Service FQDN đều trả HTTP 200 từ client Pod nhưng public hostname fail, tiếp tục kiểm:

- Ingress/Gateway route matcher (Host/Path, backendRef/service port);
- TLS termination, certificate, SNI, mTLS, ALPN;
- External LB target health, NodePort/LB provider policy;
- WAF/auth/HTTP redirect/rewrite;
- Controller/gateway logs theo request ID.

**Đừng restart ứng dụng chỉ vì public TLS cert hết hạn.** Phải tách 502/503/504 của gateway khỏi TCP/port failure ở Pod, và xem upstream connect/response logs.

### 16.3. HTTP/gRPC status không tương đương TCP listener

HTTP 404 có thể là sai path/Host, 401/403 là auth/policy, 503 có thể từ app hoặc proxy, 504 là upstream timeout. TCP socket listen còn có thể xử lý rất chậm do CPU throttling, connection pool cạn, DB migration, readiness gate. Muốn tìm nguyên nhân cần **application logs, request ID, proxy upstream timings, CPU/memory/cgroup metrics**, không chỉ một `ss -lnt`.

### 16.4. DNS cluster không phải biến đầu tiên khi localhost fail

Khi A (`localhost`) fail, Service DNS không tham gia; sửa CoreDNS không tạo listener. Khi B (`PodIP` local) fail, cần bind/policy nội bộ. Khi C OK nhưng D hostname không resolve, DNS mới là giả thuyết mạnh; khi DNS resolve mà VIP fail, kiểm Service dataplane. **Chỉ mở rộng phạm vi khi ranh giới trước đã chứng minh hoạt động.**

## 17. Ma trận triệu chứng: nơi bắt đầu và điều chưa được chứng minh

| Triệu chứng hoặc số đo | Ưu tiên giả thuyết | Phép thử phân biệt | Chưa đủ để kết luận |
| --- | --- | --- | --- |
| Pod Running, không có `ss LISTEN` port 8080 | App chưa bind/chưa start/sai port | Logs, startup, container state, tool context | Service/ClusterIP hỏng |
| `ss` chỉ `127.0.0.1:8080`, localhost OK, PodIP refused | App loopback-only | Test PodIP, app bind config | CoreDNS lỗi |
| `ss` `0.0.0.0:9090`, Service targetPort 8080 | Port mismatch | PodIP:9090 OK, PodIP:8080 fail | Cần đổi Service.port 80 |
| Pod Ready=False, probe connection refused | Probe path/port/bind chưa đúng | `describe` Events, kubelet probe, `ss` | Endpoint controller hỏng |
| Pod Ready=True nhưng app /orders 503 | Readiness không kiểm nghiệp vụ | Same path/Host, backend traces | Network path chắc chắn lỗi |
| Local PodIP OK, peer PodIP timeout | NetworkPolicy/CNI/path/source identity | Test đúng client, policy, two-point capture | Service selector là nguyên nhân |
| Peer PodIP OK, Service VIP refused | EndpointSlice/targetPort/dataplane | Selector, resolved ports, VIP test | Cần restart application |
| Service name NXDOMAIN, VIP OK | DNS/namespace/cluster domain/NetworkPolicy DNS | Resolver settings, DNS query logs | App listener sai |
| VIP OK, public Ingress 502 | Gateway/upstream/TLS/route matcher | Controller logs, Host/SNI/request ID | Pod socket không listen |
| `kubectl port-forward pod` OK, peer PodIP refused | Forward path bypass, bind loopback/policy | `ss`, peer PodIP test | Service đã khỏe |
| Một số requests OK, một số refused | Pod replica config drift, endpoint/rollout | Mỗi Pod UID, `ss`, EndpointSlice | Toàn bộ Service đồng nhất |
| TCP connection OK, HTTPS cert fail | SNI/CA/mTLS/proxy | TLS error, hostname, cert chain | Kubernetes IP routing sai |
| TCP LISTEN 8443 nhưng curl HTTP fail | Gửi HTTP vào HTTPS port | Thử đúng TLS scheme/SNI | Listener chết |
| UDP/443 fail, TCP/443 pass | UDP/QUIC path hoặc Service protocol | UDP socket, endpoint/Service protocol | Cả hai giao thức giống nhau |
| Cross-node fail, same-node pass | CNI overlay/underlay/policy/MTU | Two-sided capture/route/node telemetry | DNS luôn sai |

Mỗi hàng mô tả **ưu tiên kiểm tra**, không thay cho bằng chứng: lỗi gắn với request ID, Pod UID, source identity và thời gian có thể thay đổi trong lúc rolling update.

## 18. Mười tình huống chẩn đoán: bằng chứng đi trước thay đổi

### Ca A — App listen localhost, Service 80 timeout

**Triệu chứng:** Service `orders:80` trỏ tới PodIP:8080, client timeout/refused.

**Bằng chứng:** app container `ss` có `127.0.0.1:8080`; A curl localhost 200, B curl PodIP refused; logs ghi `Listening on 127.0.0.1`. Pod/Service DNS và selector có vẻ bình thường.

**Suy luận:** app chưa phục vụ trên địa chỉ endpoint mà Kubernetes cần. Nếu đường trực tiếp không qua sidecar redirect, cần sửa **app bind address** có phê duyệt (`0.0.0.0`/PodIP tùy thiết kế) và kiểm lại B, C, D. Không restart CoreDNS, xóa Service hay thêm `containerPort` như giải pháp.

### Ca B — App đổi port 8080→9090, Service chưa cập nhật targetPort

**Triệu chứng:** sau deploy v2, health qua localhost:9090 200, Service port 80 fail.

**Bằng chứng:** v2 `ss` listen `0.0.0.0:9090`; PodIP:9090 OK; PodIP:8080 refused; Service targetPort còn 8080. Các replica cũ có thể vẫn listen 8080.

**Suy luận:** app/Service port contract bị lệch. Kiểm Deployment template, containerPort metadata, readiness probe và mọi phiên bản replica; chọn thay đổi `targetPort` (hoặc app port) **đồng bộ với rollout**, không sửa `Service.port` client contract nếu không cần.

### Ca C — Named targetPort bị viết sai

**Triệu chứng:** PodIP:8080 từ client OK; Service VIP:80 fail ngay sau khi đổi Service targetPort sang `httpp`.

**Bằng chứng:** Pod container port có `name: http` và `containerPort: 8080`, Service ghi `targetPort: httpp`. EndpointSlice resolved port không đúng/thiếu.

**Suy luận:** mismatch tên port làm controller không map đúng endpoint port. Sửa đúng tên theo hợp đồng và đo lại EndpointSlice, VIP, request path sau approval; không sửa CNI routing.

### Ca D — Readiness pass trên management port, ứng dụng port chưa listen

**Triệu chứng:** Pod báo Ready, EndpointSlice ready, Service trả refused.

**Bằng chứng:** readiness `httpGet: /ready port 9000` trả 200 từ management server, nhưng `ss` chỉ thấy 9000; app listener 8080 chưa start vì migration. EndpointSlice vẫn chọn PodIP:8080.

**Suy luận:** readiness logic không phản ánh khả năng nhận user-facing traffic. Đề xuất readiness kiểm dependency/port hợp lệ với thiết kế, nhưng không “làm xanh” bằng probe giả. Sửa ứng dụng/startup và canary, đo PodIP:8080 trước khi quảng bá.

### Ca E — `port-forward` trả 200 nhưng traffic qua Service không đến

**Triệu chứng:** operator `kubectl port-forward pod/... 18080:8080` và nhận HTTP 200, kết luận Service healthy.

**Bằng chứng:** port-forward có thể kết nối tới loopback listener, trong khi `ss` chỉ bind `127.0.0.1` và client Pod→PodIP:8080 refused.

**Suy luận:** port-forward **không chứng minh đường Kubernetes Service**. Tiếp tục B/C direct PodIP bằng source phù hợp rồi D Service; không dùng port-forward làm monitoring thay Service.

### Ca F — PodIP từ cùng Pod OK, client Pod fail vì NetworkPolicy

**Triệu chứng:** app listen `0.0.0.0:8080`, B curl PodIP trong target Pod 200, C từ client namespace `frontend` timeout.

**Bằng chứng:** ingress NetworkPolicy của namespace `shop` chỉ allow namespace/pod labels `role=trusted`; client thật không match; CNI flow telemetry ghi denied. Test từ diag-client có label trusted lại OK.

**Suy luận:** **source identity/policy**, không phải Service targetPort. Chỉ sửa NetworkPolicy theo nhu cầu least privilege và approval; tránh tạo allow-all tạm làm che nguyên nhân.

### Ca G — Một trong ba replicas lỗi sau rolling update

**Triệu chứng:** gọi Service cứ khoảng vài request thì 503/refused, nhưng Pod `orders-v1` luôn 200.

**Bằng chứng:** EndpointSlices liệt kê ba ready endpoints; v1 listen 8080, một v2 replica listen 9090 hoặc chết app process, readiness dùng port 9000 nên vẫn Ready. Per-Pod test B/C cho thấy một Pod fail.

**Suy luận:** replica drift và readiness không phù hợp. Đối chiếu Pod UID/image digest/config và resolved targetPort, đặt canary/rollout fix; **không** coi một lần VIP 200 là xác nhận mọi replica khỏe.

### Ca H — ClusterIP DNS không resolve dù PodIP và VIP hoạt động

**Triệu chứng:** từ client Pod, `http://10.96.30.12:80` trả 200, nhưng FQDN `orders.shop.svc` không resolve.

**Bằng chứng:** cluster Service có ClusterIP, endpoint ready, direct VIP/PodIP HTTP đều OK; DNS client `/etc/resolv.conf` có search suffix sai hoặc CoreDNS/NetworkPolicy DNS traffic fail; DNS query timeline xác nhận không có answer đúng.

**Suy luận:** DNS/resolver path là bước tiếp theo. Kiểm namespace-qualified name/cluster domain/CoreDNS/NodeLocal DNSCache và DNS egress; **không sửa app listener** đang được chứng minh hoạt động.

### Ca I — CNI cross-node path lỗi, same-node hoạt động

**Triệu chứng:** client Pod trên node A truy cập PodIP target trên node B timeout, nhưng client cùng node B truy cập OK; app listen wildcard và PodIP local OK.

**Bằng chứng:** A/B/C so hai sources, outer VXLAN underlay, CNI policy/route counters cho thấy packet không tới target node hoặc reply không về. Service có EndpointSlice đúng.

**Suy luận:** cần kiểm CNI cross-node route/encapsulation, underlay firewall/MTU/return path và capture hai phía. Không restart Service vì VIP chỉ là lớp routing phía trên; chỉ thay CNI/MTU khi có evidence và change owner.

### Ca J — Sidecar mTLS và app loopback-only theo thiết kế

**Triệu chứng:** app chỉ listen `127.0.0.1:8080`, nhưng một mesh client gọi Service thành công; test plain TCP vào PodIP từ client không được.

**Bằng chứng:** Envoy sidecar có inbound listener và chuyển nội bộ tới app loopback, mTLS policy yêu cầu identity. Sidecar request logs/trace ID có downstream→upstream mapping; plain client bị từ chối theo policy.

**Suy luận:** **không gọi loopback bind là lỗi một cách máy móc** nếu service mesh thiết kế đường proxy. Phân tích đầy đủ proxy interception, mTLS identity, client labels và policy; test đúng production client path. Không nới mTLS chỉ để cho direct PodIP thử nghiệm thành công.

## 19. Mười bài tập thực hành có hướng giải

### Bài 1 — Bốn phép thử A–D

~~~text
A: curl 127.0.0.1:8080/healthz  -> 200
B: curl 10.40.2.21:8080/healthz -> connection refused
C: peer Pod -> 10.40.2.21:8080   -> connection refused
D: peer Pod -> orders:80         -> connection refused
ss -lnt: 127.0.0.1:8080
~~~

**Hỏi:** ưu tiên sửa DNS, targetPort hay app bind?

**Đáp án:** **app bind** đang chỉ loopback; B fail trước khi thêm Service. Xác minh app config/Pod restart và nếu không có sidecar redirection có chủ ý, thay bind thành IPv4 wildcard/PodIP đúng quy trình, đo lại B/C/D. Không kết luận DNS sai chỉ từ D.

### Bài 2 — ContainerPort có tự mở socket không?

~~~yaml
ports:
  - name: http
    containerPort: 8080
~~~

**Hỏi:** liệu Kubernetes có tạo listener TCP `0.0.0.0:8080`?

**Đáp án:** **không**. `containerPort` là metadata; app phải chủ động bind/listen. Dùng `ss` và request test; container có thể listen 9090 dù metadata ghi 8080. Named `targetPort: http` có thể giải thành cổng khai báo, nhưng listener vẫn do app quản lý.

### Bài 3 — Ready không có nghĩa Service port tốt

~~~text
Pod Ready: True
Readiness probe: GET /ready port 9000 -> 200
ss -lnt: 0.0.0.0:9000
Service: port 80 targetPort 8080
~~~

**Đáp án:** readiness đang chứng minh management port 9000, không xác minh listener 8080. PodIP:8080 trực tiếp sẽ fail nếu không có socket; sửa startup/port/probe contract thay vì tăng replicas hay restart kube-proxy.

### Bài 4 — Named targetPort bị typo

~~~text
Service port: 80
Service targetPort: htttp
Pod container port: name http, number 8080
ss: 0.0.0.0:8080 LISTEN
Peer Pod direct: 10.40.2.21:8080 -> HTTP 200
Service VIP:80 -> fail
~~~

**Đáp án:** tên `htttp` trong Service không khớp tên `http` của Pod port, nên named `targetPort` không ánh xạ được tới listener 8080. Đối chiếu Service spec và EndpointSlice ports, sửa tên theo contract sau approval. **Không sửa app đang listen đúng.**

### Bài 5 — Port-forward thành công có kết luận Service khỏe?

~~~text
kubectl port-forward pod/orders-abc123 18080:8080 -> local HTTP 200
From client Pod: PodIP:8080 -> refused
ss: 127.0.0.1:8080 LISTEN
~~~

**Đáp án:** không. Port-forward qua control-plane/kubelet có thể nối Pod loopback và bypass Service VIP dataplane/NetworkPolicy production. Cần direct PodIP test và kiểm app bind.

### Bài 6 — Phân biệt lỗi CNI với Service

~~~text
Target Pod localhost 200
Target PodIP local 200
Client Pod -> target PodIP timeout
Client Pod -> Service timeout
Target ss: 0.0.0.0:8080 LISTEN
~~~

**Đáp án:** bắt đầu từ inter-Pod connectivity/policy/source identity. Service chưa phải tầng đầu tiên thất bại. Ghi client Pod labels, node, target UID, NetworkPolicy và capture hai biên. Nếu NetworkPolicy deny là chủ ý, test từ client được policy allow; không sửa Service selector trước.

### Bài 7 — Một replica lỗi

Service có ba ready endpoints. Bắt từng PodIP cho kết quả 200, 200, refused; Service đôi khi fail.

**Đáp án:** kiểm từng replica PID/image/config/bind port và EndpointSlice resolved port. Ready chỉ phản ánh probe đã cấu hình; nếu probe không kiểm port 8080, có thể “xanh giả”. Đề xuất rollout/canary fix và readiness contract, không đánh giá SLA bằng một request VIP.

### Bài 8 — Service DNS hay VIP?

~~~text
PodIP:8080 -> 200
ClusterIP:80 -> 200
orders.shop.svc -> NXDOMAIN
~~~

**Đáp án:** direct app path và VIP functioning cho test tương ứng, ưu tiên resolver/namespace search suffix/cluster domain/DNS egress. Kiểm actual Service namespace và `resolv.conf` trong client Pod. Không kết luận Pod chưa listen.

### Bài 9 — TCP LISTEN nhưng gRPC test bằng HTTP thất bại

~~~text
ss: 0.0.0.0:50051 LISTEN
curl http://PodIP:50051/healthz -> HTTP error / 404
gRPC client to PodIP:50051 -> succeeds
~~~

**Đáp án:** HTTP GET health không tương đương gRPC health protocol; cần gRPC-aware probe, HTTP/2 settings, TLS mode và service name. Kết luận app listener chết từ curl sai giao thức là false positive.

### Bài 10 — Thiết kế quy trình từ ticket đến kết luận

Ticket: “Service `orders` không ổn, chỉ 20% requests timeout, sau rollout v2; app có 5 replicas trên 3 nodes, có sidecar, client ở namespace khác.”

**Yêu cầu:** lập ít nhất mười bước không can thiệp cấu hình.

**Hướng giải:**

1. Ghi time, namespace, source Pod/labels, URL Host/SNI, HTTP error, request IDs.
2. Chốt Service type, client path/port và protocol, không sửa Service.
3. Lấy Pod/UID/image/node/container statuses cho cả năm replicas; phân biệt v1/v2.
4. Đọc app và sidecar logs theo Pod/container, probes/events/restartCount.
5. Kiểm `ss`/actual listener trong các Pods, xác định app port và bind address.
6. Test A localhost và B PodIP local với đúng path/protocol trên từng replica.
7. Test C direct PodIP từ chính client source identity/namespace, bao gồm cross-node.
8. Kiểm mesh inbound/mTLS/redirect vì loopback-only có thể chủ ý.
9. **Chỉ sau C success:** xem Service selector, targetPort số/tên, EndpointSlice IP/port/ready/serving/terminating.
10. Test D Service FQDN và ClusterIP trực tiếp, tách DNS với VIP path.
11. Nếu C fail, điều tra CNI/NetworkPolicy/capture, không nhảy sang kube-proxy.
12. Ghép các timeout với Pod/UID/version/node và endpoint transition khi rollout.
13. Đưa H1/H2 có thể bác bỏ, đề xuất canary/change/rollback có owner và đo lại.

## 20. Playbook: xác minh từ ứng dụng ra Service

~~~mermaid
flowchart TD
    A["Ticket: Kubernetes Service timeout / 503"] --> B["Xác định client, namespace, Pod UID, port và giao thức"]
    B --> C["App process, startup logs, probes, restarts"]
    C --> D{"Có socket LISTEN/bound đúng?"}
    D -->|Không| E["App config, process start, port/bind errors"]
    D -->|Có| F["A: localhost trong Pod"]
    F --> G{"B: Pod IP tại cùng Pod thành công?"}
    G -->|Không| H["Loopback bind, IPv4/IPv6, local sidecar"]
    G -->|Có| I["C: PodIP từ source client Pod"]
    I --> J{"C thành công?"}
    J -->|Không| K["NetworkPolicy, CNI, source identity, route"]
    J -->|Có| L["Selector, targetPort, EndpointSlices"]
    L --> M{"D: Service DNS/ClusterIP thành công?"}
    M -->|Không| N["DNS, VIP dataplane, EndpointSlice/port"]
    M -->|Có| O["TLS/HTTP/gRPC nghiệp vụ, dependency, retries"]
    E --> P["Bằng chứng, change owner, rollback và retest"]
    H --> P
    K --> P
    N --> P
    O --> P
~~~

### 20.1. Pha 1 — Chốt đúng workload và tiến trình

Ghi cluster/kube context, namespace, client Pod và target Pod/UID, image version, node, PodIP, app container name, runtime status, restartCount và probe events. Lấy danh sách **mọi replica được chọn**, nhất là khi lỗi chập chờn sau rollout. Không xóa Pod để “làm sạch” trước khi xem logs và listeners.

### 20.2. Pha 2 — Socket và phép thử A/B

Đọc `ss -lntp`, `ss -lnup` nếu có; xác minh actual port/bind address và đúng HTTP/TLS/UDP/gRPC protocol. Gọi localhost rồi PodIP từ **target Pod**. Nếu localhost OK nhưng PodIP refused, ưu tiên bind/mTLS redirect trước khi truy Service. Nếu app chưa listen, đọc startup/OOM/restart logs, container config và health probe.

### 20.3. Pha 3 — C: client Pod tới từng PodIP

Với B thành công, dùng nguồn thật hoặc cùng security identity gọi từng backend PodIP:targetPort. Ghi source Pod/namespace/labels/node, target Pod UID/IP/node, time, request ID và response. Nếu C fail, xem NetworkPolicy/CNI/mesh interception, same-node vs cross-node, source/target captures, **không vội chỉnh selector Service**.

### 20.4. Pha 4 — D: kiểm Service thật sau direct PodIP

Chỉ khi C xác minh được đường phù hợp:

1. Đọc Service type, clusterIP, selector, port, targetPort và protocol.
2. Đối chiếu labels/tên ports của **tất cả** ready candidate Pods.
3. Đọc mọi EndpointSlices, resolved endpoint ports, `ready/serving/terminating` và Pod targetRef.
4. Từ client Pod gọi **ClusterIP trực tiếp** với Host/protocol đúng, rồi Service FQDN.
5. Nếu VIP fail mà endpoints đúng, xem dataplane implementation (kube-proxy/IPVS/iptables hoặc eBPF), conntrack/policy theo quyền.
6. Nếu FQDN fail nhưng VIP OK, xem DNS/client resolver/cluster domain/NetworkPolicy DNS.
7. Nếu VIP OK nhưng public ingress fail, chuyển sang Ingress/Gateway/TLS/LB path.

`kubectl port-forward` **không thay test ClusterIP/VIP** vì nó có thể bỏ qua dataplane và chỉ chọn một Pod.

### 20.5. Pha 5 — Hậu kiểm có kiểm soát

Một thay đổi đáng làm phải có **nguyên nhân dự kiến, bằng chứng, owner, approval, canary, rollout/rollback và số liệu trước/sau**. Nếu sửa bind/port của app, phải đo lại A/B/C/D ở mỗi replica sau rollout vì Pod UID/IP có thể đổi. Không coi một lần Service HTTP 200 là dấu hiệu mọi endpoints đều khỏe.

## 21. Bảng lệnh kiểm tra nhanh theo thứ tự

| Câu hỏi | Lệnh đọc/kiểm tra | Giá trị bằng chứng |
| --- | --- | --- |
| Pods nào tồn tại? | `kubectl get pods -n shop -l app=orders -o wide` | IP/node/status/Ready |
| Workload container nào? | `kubectl describe pod -n shop orders-abc123` | Container states, Events/probes |
| Logs app? | `kubectl logs -n shop orders-abc123 -c app --tail=100` | Startup, bind, port và errors |
| TCP listener trong Pod? | `kubectl exec -n shop orders-abc123 -c app -- ss -lntp` | Address/port |
| UDP bound sockets? | `kubectl exec -n shop orders-abc123 -c app -- ss -lnup` | UDP ports |
| A localhost? | `curl 127.0.0.1:8080/healthz` trong Pod | App loopback |
| B PodIP local? | `curl 10.40.2.21:8080/healthz` trong Pod | App PodIP binding |
| C PodIP from peer? | `curl 10.40.2.21:8080/healthz` trong client Pod | CNI/path/source policy |
| Service spec? | `kubectl get svc -n shop orders -o yaml` | Selector/port/targetPort |
| EndpointSlice? | `kubectl get endpointslice -n shop -l kubernetes.io/service-name=orders -o yaml` | IP/port/conditions |
| D ClusterIP? | `curl 10.96.30.12:80/healthz` từ client Pod | VIP dataplane |
| D Service DNS? | `curl orders.shop.svc:80/healthz` từ client Pod | Resolver + VIP + app |
| NetworkPolicy? | `kubectl get networkpolicy -n shop -o yaml` | Ingress/egress source selectors |
| External gateway? | Ingress/Gateway logs theo request ID | Host/path/TLS/upstream |

**Lưu ý:** các chuỗi `POD`, `PodIP`, `ClusterIP` và `client Pod` trong bảng là placeholders theo bối cảnh; các lệnh `curl` ở hàng A–D phải chạy **ở đúng container/Pod** như mục 6. Nếu app image không có tool, dùng phương án debug có quyền. Không chạy toàn bộ lệnh một cách vô hạn hoặc in YAML/secrets vào ticket công khai.

### 21.1. Vì sao ưu tiên EndpointSlice hơn Endpoints cũ?

API `Endpoints` cũ có thể không hiển thị đầy đủ khi số endpoint lớn và thiếu metadata/conditions chi tiết của EndpointSlice. `kubectl get endpoints` hữu ích để tham khảo nhưng không thay việc xem **tất cả EndpointSlices** với resolved ports và readiness/termination conditions. Service không selector có thể dùng manually managed EndpointSlices, đừng kết luận thiếu selector luôn là lỗi.

### 21.2. Kết quả thuộc đúng thời điểm nào?

Pod IP/name có thể đổi trong rollout, một Pod có thể `Ready` trong một lần đọc rồi terminating ở lần sau. Ghi Pod UID, timestamp, image version, EndpointSlice targetRef và time window cho các phép thử. Đừng ghép `ss` từ replica v1 với VIP error của Pod v2 được chọn phút sau.

### 21.3. Khi thiếu quyền

`kubectl exec` hoặc `kubectl debug` báo Forbidden là **RBAC limit**, không tự chứng minh networking lỗi. Có thể thu `get/describe/logs` theo quyền, app telemetry, proxy logs hoặc nhờ platform owner làm capture. Không tự cấp ClusterRoleBinding, thêm securityContext privileged hoặc chạy DaemonSet có hostNetwork để bypass policy.

## 22. Những điều kiện đặc biệt khi rollout và traffic dài hạn

### 22.1. Startup và readiness chưa đồng bộ có thể tạo false Ready

~~~text
T0 New container starts; no listener
T1 Management port 9000 starts
T2 Readiness GET /ready on 9000 -> 200
T3 User-facing port 8080 finally starts
T4 Pod can actually handle user requests on 8080
~~~

Nếu Pod trở thành Ready ở T2 nhưng app chỉ listen 8080 ở T3, **khoảng T2→T3** có thể nhận Service traffic quá sớm. Cần readiness semantics phản ánh user-facing readiness, không đơn thuần làm probe trả 200. Khi shutdown, graceful termination và EndpointSlice `serving/terminating` còn ảnh hưởng việc nhận request mới.

### 22.2. HTTP/2 hoặc gRPC connection reuse qua rollout

Một client giữ HTTP/2/gRPC connection lâu dài có thể tiếp tục gửi streams trên connection tới backend được chọn trước rollout. Service load balancing thông thường chọn endpoint theo flow/connection, không chia mỗi request trên TCP connection cũ. EndpointSlice update không tự chuyển tất cả streams tới Pod mới; cần drain/termination behavior. Một loạt `curl` requests dùng connection mới có thể không tái hiện app stream cũ. Ghi client library, HTTP version, keep-alive và request IDs.

### 22.3. Ready endpoint nhưng sai port có thể cùng tồn tại

Pod có app port 8080, management 9000 và metrics 9090. Readiness trên port 9000 thành công **không chứng minh 8080**, và Service metrics :9090 khỏe không chứng minh Service app :80. Phải đối chiếu named targetPort, actual listener, probe port và EndpointSlice port **cùng một protocol/port name**.

### 22.4. HostNetwork thay network namespace

Pod `hostNetwork: true` có thể dùng network namespace của node; `127.0.0.1` có thể là node loopback và app `0.0.0.0:8080` có thể xung đột tiến trình host. Route/policy và Pod IP có thể khác mô hình veth riêng. Đọc Pod spec trước khi áp kết luận bind/PodIP của Pod thường.

### 22.5. Mesh mTLS có thể từ chối direct PodIP có chủ ý

Với sidecar inbound interception và mTLS STRICT, plain client gọi direct PodIP có thể fail, trong khi mesh-aware client gọi Service thành công. Khi đó test C phải dùng **source identity, protocol và mTLS mode phù hợp production**; nếu không, test C là phép thử bị policy từ chối, không chứng minh app listener chết. Dùng app và sidecar logs theo request ID.

### 22.6. Proxy tạo TCP stream mới

Proxy có downstream socket và upstream socket riêng, TCP sequence space khác nhau. App chỉ bind loopback là hợp lệ **nếu traffic thật vào sidecar và sidecar forward tới loopback** theo thiết kế. Không gọi hai streams là duplicate packet; cũng không giả định plain PodIP request hoạt động khi mTLS interception yêu cầu authentication.

### 22.7. Terminating endpoints và publishNotReadyAddresses

Một Pod terminating có thể còn trong EndpointSlice với condition `ready=false` nhưng `serving=true`; ứng dụng còn xử lý in-flight requests. `publishNotReadyAddresses` có thể làm cách công bố endpoints khác readiness thông thường. Phải xem toàn Service spec, endpoint conditions và deletionTimestamp trước khi quy kube-proxy/EndpointSlice controller hỏng.

## 23. Các ngộ nhận gây lỗi chẩn đoán

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Pod Running nghĩa app listen.” | Đọc logs, socket/port thật và HTTP/gRPC handler |
| “containerPort mở port.” | Metadata không tạo socket |
| “Ready=True nghĩa mọi business API khỏe.” | Probe có thể ở port/path khác |
| “Pod localhost OK thì PodIP chắc chắn OK.” | Loopback bind và policy khác |
| “0.0.0.0 nghĩa app public Internet.” | IPv4 wildcard chỉ trong Pod netns |
| “IPv6 wildcard luôn nhận IPv4.” | Phụ thuộc socket/`IPV6_V6ONLY` |
| “TCP LISTEN tức TLS certificate đúng.” | TCP và TLS/HTTP khác tầng |
| “curl HTTP GET 404 tức gRPC server chết.” | Giao thức/path khác nhau |
| “ss -lnt sẽ thấy UDP/QUIC.” | Cần UDP socket và protocol test |
| “Một Pod khỏe nghĩa Service khỏe.” | Kiểm tất cả selected replicas |
| “port-forward Pod thành công xác minh Service.” | Bypass ClusterIP dataplane |
| “port-forward Service thành công xác minh kube-proxy.” | Có thể chọn Pod trực tiếp |
| “Service có ClusterIP nghĩa có ready endpoint.” | Đọc EndpointSlice conditions |
| “Service port phải trùng targetPort.” | Hai lớp cổng khác nhau |
| “Named targetPort không cần named Pod port.” | Phải resolve tên đúng |
| “EndpointSlice có IP nghĩa app listen.” | Controller không mở socket |
| “Direct PodIP fail thì phải sửa CNI.” | Có thể app bind loopback, TLS/mesh policy |
| “ClusterIP DNS resolve nghĩa TCP reachable.” | VIP dataplane/ACL còn lỗi |
| “PodIP local OK nghĩa peer Pod OK.” | CNI/NetworkPolicy/source khác |
| “Restart kube-proxy luôn giúp.” | Cluster có thể eBPF replacement, chưa có evidence |
| “kubectl exec Forbidden là network error.” | Thiếu quyền RBAC |
| “Một VIP HTTP 200 đủ chứng minh hết lỗi.” | Replica drift và connection reuse |
| “Ingress 502 luôn do app chưa listen.” | TLS/gateway/upstream/HTTP cũng có thể lỗi |
| “Service selector sửa được app chưa bind.” | Selector không tạo application socket |

## 24. Mẫu báo cáo điều tra Service/Pod có thể bàn giao

~~~text
Incident, severity, owner, timezone và time window:
Cluster/context, namespace, client Pod/UID/labels/node:
Requested Service name/FQDN/type/port/protocol/path:
Source actual IP, target DNS A/AAAA, TLS Host/SNI:
Observed error/HTTP/gRPC status, request ID:
Workload, desired/ready replicas, image/rollout:
Target Pod list, UID, PodIP, node, Ready, restarts:
App and sidecar container states, startup/previous logs:
Probe definition/events, readiness gates, shutdown state:
Actual ss TCP/UDP listeners and bind addresses per Pod:
A localhost response/status:
B target PodIP local response/status:
C client Pod -> every target PodIP result/source identity:
Service selector, port, named targetPort/protocol:
All EndpointSlices addresses, resolved ports/conditions/targetRef:
D client -> ClusterIP response/status and Host:
D client -> Service FQDN DNS and HTTP results:
CNI/NetworkPolicy/service mesh, hostNetwork, IPv6:
Ingress/Gateway/LB/TLS/proxy evidence if applicable:
Packet capture timing/points, filter, drop, NAT/tunnel mapping:
Competing H1/H2 and evidence confirming/falsifying:
Confirmed failing boundary A/B/C/D and remaining uncertainty:
Proposed fix, approval, canary and rollback:
Before/after per-replica HTTP success/timeout/error rate:
Saved/redacted logs/pcaps, access control, retention:
~~~

Ví dụ kết luận đúng phạm vi:

> “Pod `orders-v2` hiện listen `127.0.0.1:8080`. Test A tới `localhost:8080` trả HTTP 200, nhưng test B/C tới `PodIP:8080` đều Connection refused. Service `orders:80` targetPort 8080, EndpointSlice chứa Pod đó. Không có sidecar interception chủ ý trên đường thử. Bằng chứng chỉ ra **application bind sai**, chưa có căn cứ sửa CoreDNS hay VIP dataplane. Đề xuất canary chỉnh bind, test B/C/D mọi replica, kèm rollback.”

## 25. Tổng kết: ứng dụng trước, Service sau

- **Pod Running không đồng nghĩa app đã LISTEN.** Chọn đúng Pod/UID/container, đọc logs/startup/probes và socket thực tế.
- **`containerPort` là metadata, không mở port**. App phải listen trên address/port/protocol thật; `127.0.0.1` khác PodIP, `0.0.0.0` chỉ là wildcard IPv4 trong netns.
- **Chuỗi A→D** là lõi điều tra: localhost trong Pod → PodIP local → PodIP từ client Pod đúng identity → Service ClusterIP/FQDN. Tìm ranh giới đầu tiên hỏng rồi dừng tại đó để khoanh vùng.
- **`kubectl port-forward` không chứng minh Service dataplane** và có thể nối được loopback listener; không dùng làm bằng chứng Service VIP healthy.
- **Ready và EndpointSlice không tạo socket**; readiness probe có thể lệch với business port. Kiểm toàn bộ replica khi rollout hoặc lỗi chập chờn.
- **`Service.port` khác `targetPort`**, và named targetPort cần khai báo đúng trong Pod. EndpointSlice conditions/ports phải khớp.
- **Nếu C fail** xem app exposure/CNI/NetworkPolicy/mesh source; **nếu C OK nhưng D fail** mới ưu tiên Service selector/EndpointSlices/DNS/VIP, có điều chỉnh khi headless/ExternalName/mesh.
- **TCP, TLS, HTTP/2, gRPC và UDP/QUIC** có semantics khác nhau. Đúng port nhưng sai scheme/Host/SNI/protocol không chứng minh network lỗi.
- Mọi thay đổi cần **phạm vi, bằng chứng, phê duyệt, canary/rollback và kiểm chứng sau**. Không restart CNI/CoreDNS/Service theo phỏng đoán.

**Nguyên tắc cuối:** trước khi hỏi “Service Kubernetes hỏng ở đâu?”, hãy trả lời **“ứng dụng trong đúng Pod/replica có thực sự lắng nghe và đáp ứng ở Pod IP, target port, transport protocol và đường từ client tương ứng chưa?”**. Khi điều đó đã được chứng minh, mới chuyển sang chẩn đoán các lớp Service và phía trên.
