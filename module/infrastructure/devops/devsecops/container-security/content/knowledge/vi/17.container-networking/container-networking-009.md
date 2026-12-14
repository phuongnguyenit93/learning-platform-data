# Giới hạn truy cập dịch vụ nội bộ và điểm quản trị host

## 1. Bối cảnh: vì sao mạng nội bộ không mặc nhiên đáng tin?

Một container chỉ được phục vụ HTTP cho một ứng dụng trong cùng hệ thống vẫn có thể gây tác động lớn nếu cấu hình mạng cho phép nó gọi mọi dịch vụ nội bộ hoặc giao diện quản trị của host. Khi một endpoint ứng dụng bị khai thác, kẻ tấn công có thể chuyển từ container đó sang database, cache, hệ thống giám sát, API máy chủ, dịch vụ metadata hoặc container runtime. Đây là rủi ro **di chuyển ngang (lateral movement)** và **leo thang phạm vi ảnh hưởng (blast radius)**.

Ví dụ: một Pod frontend chỉ cần gọi API trên cổng 8080, nhưng cluster không áp dụng NetworkPolicy. Pod bị chiếm quyền có thể quét các Service khác trong cluster, thử kết nối database và tiếp cận những địa chỉ node/điểm quản trị mà mạng cho phép. Tương tự, một container Docker dùng chung mạng với dashboard quản trị có thể gọi dashboard bằng tên container, ngay cả khi dashboard chỉ công bố cổng lên **127.0.0.1** của host.

Bài học **Giới hạn truy cập dịch vụ nội bộ và điểm quản trị host**, thuộc chương **Mạng container** của module **DEVSECOPS_CONTAINER_SECURITY**, hướng dẫn cách dựng các ranh giới kết nối có kiểm chứng. Nội dung bổ sung cho bảo mật image, SBOM, registry, quản lý secret, giới hạn đặc quyền Linux, Pod Security, giám sát runtime và ứng phó sự cố. Không có một loại NetworkPolicy hay firewall đơn lẻ nào thay thế tất cả các lớp này.

**Sau bài học, bạn có thể:**

1. Phân biệt bề mặt **north–south** (vào/ra hệ thống), **east–west** (giữa các workload) và **host management plane**.
2. Nhận diện truy cập nguy hiểm tới Docker socket, container runtime socket, Kubernetes API, kubelet, node admin/debug/metrics và cloud metadata.
3. Thiết kế mạng Docker tách frontend/backend, không publish cổng backend và công bố cổng quản trị chỉ trong phạm vi thực sự cần.
4. Viết Kubernetes NetworkPolicy theo **default-deny + allowlist**, chọn đúng Pod/namespace, cổng và hướng lưu lượng.
5. Giải thích giới hạn NetworkPolicy chuẩn đối với hostNetwork, node-local traffic, Service NAT, DNS và kết nối tới metadata endpoint.
6. Thực hành hai lab Docker/Kubernetes với phép thử âm/dương và đọc bằng chứng runtime.
7. Lập checklist vận hành, kế hoạch giám sát và quy trình xử lý khi một điểm quản trị bị truy cập trái phép.

**Phạm vi:** Ví dụ tập trung Docker Engine trên Linux và Kubernetes dùng CNI thực thi NetworkPolicy. Docker Desktop, rootless Docker, IPv6/dual-stack, mạng overlay, service mesh và cluster managed có thể có hành vi khác; kiểm tra thực tế và tài liệu nền tảng trước khi áp dụng production.

## 2. Xác định ranh giới tin cậy trước khi viết rule

### 2.1. Ba loại lưu lượng

| Loại luồng | Ví dụ | Chính sách mong muốn |
| --- | --- | --- |
| **North–south** | Internet → Ingress/API Gateway → frontend | Chỉ mở endpoint công khai cần thiết; TLS, auth, rate limit, WAF khi phù hợp |
| **East–west** | frontend → API, API → database, worker → queue | Chỉ đúng nguồn, đích, cổng, giao thức; kiểm tra danh tính ứng dụng |
| **Host management plane** | Pod/container → Docker daemon, kubelet, Kubernetes API, SSH, metrics admin, metadata endpoint | Mặc định không cho workload thông thường truy cập; ngoại lệ có owner/giới hạn quyền |

**Điểm dễ nhầm:** Tên “internal”, IP riêng **10.0.0.0/8**, một Service kiểu **ClusterIP** hay một port chỉ mở trong VPC **không tự tạo ranh giới ủy quyền**. Chúng mô tả vị trí và đường định tuyến; kẻ tấn công đã có chỗ đứng trong cùng mạng có thể vẫn kết nối nếu không có rule chặn.

~~~mermaid
flowchart LR
    U["Internet / người dùng"] --> GW["Gateway được quản lý"]
    GW --> FE["Frontend"]
    FE -->|TCP 8080 được phép| API["API"]
    API -->|TCP 5432 được phép| DB["Database"]
    FE -. "Không được phép" .-> DB
    API -. "Không được phép" .-> HOST["Host admin: kubelet/socket/SSH"]
    DB -. "Không được phép" .-> HOST
    POLICY["Docker/CNI/firewall + identity policy"] --> FE
    POLICY --> API
    POLICY --> DB
~~~

### 2.2. Viết ma trận kết nối

Trước khi tạo NetworkPolicy, hãy phỏng vấn owner dịch vụ và ghi lại nhu cầu thật:

| Nguồn | Đích | Giao thức/cổng | Lý do | Quyết định |
| --- | --- | --- | --- | --- |
| Ingress gateway | frontend | TCP 8080 | Nhận HTTP sau gateway | Allow, có TLS/auth theo kiến trúc |
| frontend | api | TCP 8080 | API nghiệp vụ | Allow |
| api | postgres | TCP 5432 | Truy cập dữ liệu qua tài khoản ít quyền | Allow |
| frontend | postgres | TCP 5432 | Không cần | Deny |
| api | DNS resolver nội bộ | UDP/TCP 53 | Phân giải tên | Allow tới đúng resolver |
| Mọi Pod ứng dụng | Kubelet management / Docker socket | Tùy endpoint | Không cần | Deny, kiểm soát cả host |
| CI signer | Registry nội bộ | TCP 443 | Push image và chứng cứ ký | Allow theo identity/quyền |
| Monitoring agent được duyệt | Metrics endpoint cụ thể | TCP được chỉ định | Quan sát | Allow có giới hạn và xác thực |

**Ma trận này là yêu cầu nghiệp vụ**, không phải danh sách port mở chung cho mọi môi trường. Cấu hình thật phải có namespace, label, Service, Pod endpoint, CIDR, giao thức và ownership.

### 2.3. Phân lớp phòng vệ

- **Network segmentation:** Bridge/VLAN/VPC, Kubernetes NetworkPolicy, firewall host/node, egress gateway.
- **Identity và authorization:** mTLS, JWT, service account và RBAC, database role, cơ chế xác thực admin.
- **Runtime least privilege:** không privileged, không hostNetwork không cần thiết, không mount host socket, drop capabilities, seccomp/LSM.
- **Supply chain:** image đúng digest đã scan/ký, dependency pin, registry được kiểm soát.
- **Detection:** network flow logs, admission audit, runtime event, dashboard và cảnh báo bất thường.

Giới hạn một lớp không được biến thành lý do bỏ các lớp khác. Nếu frontend bị chiếm quyền nhưng được phép gọi API, API vẫn phải xác thực và ủy quyền từng thao tác.

## 3. Điểm quản trị host: cần bảo vệ những gì?

### 3.1. Danh mục bề mặt thường gặp

| Điểm quản trị | Vị trí/cổng thường thấy | Rủi ro nếu workload truy cập được |
| --- | --- | --- |
| Docker daemon socket | **/var/run/docker.sock** (Unix socket) | Có thể điều khiển daemon, tạo container, mở mount host, leo thang quyền |
| Docker Engine remote API | TCP **2375** không TLS hoặc **2376** với TLS khi được bật | Remote control container/host nếu không xác thực/ủy quyền chặt |
| Containerd/CRI socket | Socket trong **/run/containerd/** hoặc đường do runtime cấu hình | Điều khiển runtime/containers nếu quyền socket đủ lớn |
| Kubelet HTTPS API | Thường TCP **10250** trên node | Thao tác/quan sát liên quan Pod/node, tùy authn/authz và API |
| Kubernetes API server | Thường TCP **6443** hoặc qua LB | Thực hiện thao tác trên cluster theo credentials/RBAC |
| SSH/admin service node | Thường TCP **22**, hoặc port khác | Quản trị host, lateral movement |
| Admin/debug dashboard | Port riêng của dịch vụ, có thể là 8080/9090/... | Rò config, secret hoặc thao tác quản trị |
| Node/service metrics | Node exporter, kubelet/Prometheus endpoint, port tùy cài đặt | Rò cấu trúc hạ tầng hoặc tính năng quản trị khi cấu hình sai |
| Cloud instance metadata | Thường **169.254.169.254** ở một số cloud | Lộ metadata hoặc credential workload/instance tùy nền tảng và cấu hình |

**Đây là các ví dụ, không phải danh sách endpoint cố định.** Nhiều cluster đổi port/hostname, ẩn kubelet phía node firewall hoặc không bật Docker TCP API. Cần kiểm kê qua inventory và cấu hình hạ tầng thực tế.

### 3.2. Đường vòng qua Unix socket

Cổng TCP không phải đường duy nhất tới host. Nếu một container mount **docker.sock**, NetworkPolicy L3/L4 không chặn được thao tác tới daemon qua Unix domain socket.

~~~bash
# CẤU HÌNH NGUY HIỂM - CHỈ DÙNG ĐỂ NHẬN DIỆN, KHÔNG CHẠY:
docker run \
  -v /var/run/docker.sock:/var/run/docker.sock \
  image-with-admin-tool:tag
~~~

Điều tương tự áp dụng với socket containerd/CRI và các socket quyền cao khác. **Giải pháp:** Không mount socket vào ứng dụng. Với hệ thống build, dùng runner/builder chuyên trách có API xác thực và hạn quyền; với monitoring, dùng endpoint metrics chỉ đọc hoặc proxy có allowlist API được quản lý. Một proxy “read-only” cần thật sự chặn method/endpoint nhạy cảm, không chỉ đổi tên.

### 3.3. Đường tới host từ container

Các cách phổ biến container có thể chạm tới host:

- **hostNetwork** hoặc **--network host**: dùng network namespace host, làm giảm tính cách ly mạng.
- Bridge gateway IP của Docker hoặc node IP: container có thể định tuyến tới dịch vụ host nếu firewall/bind address cho phép.
- **host.docker.internal**: tên tiện ích có thể có trên Docker Desktop; Linux có thể được cấu hình bằng **host-gateway** khi cần.
- **hostPort**, **NodePort**, địa chỉ node và LoadBalancer: mở đường tới service trên node/cluster theo cách khác ClusterIP.
- Host-mounted socket: điều khiển daemon qua filesystem thay vì qua địa chỉ IP.
- Cloud metadata link-local hoặc các metadata API dành riêng cho nhà cung cấp cloud.

**Không có một hostname nào đại diện toàn bộ host management plane.** Chặn chuỗi **host.docker.internal** không chặn được IP trực tiếp, bridge gateway, IPv6 hoặc socket mount.

## 4. Docker networking: mạng riêng và quyền truy cập giữa container

### 4.1. User-defined bridge

Trong Docker Engine, user-defined bridge network cho phép các container cùng mạng phân giải tên nhau và trao đổi dữ liệu theo connectivity của bridge. Những container **không** cùng mạng thường không có đường kết nối trực tiếp bằng tên/địa chỉ container qua các bridge tách biệt trong cấu hình mặc định.

~~~bash
# Ví dụ mạng frontend và backend riêng, trên host test:
docker network create web-segment
docker network create --internal data-segment

docker network ls
docker network inspect web-segment
docker network inspect data-segment
~~~

**--internal** thiết lập mạng có kết nối bên ngoài bị giới hạn theo Docker networking; nó không phải firewall per-container và không cấm hai container **trong cùng mạng** trao đổi. Một container được nối vào cả hai mạng có thể nói chuyện với cả hai phía. Các chi tiết host reachability, IPv6, NAT và rootless có thể khác theo driver/môi trường.

### 4.2. Kết nối đa mạng là một ngoại lệ có tác động

Mô hình thường gặp:

- frontend chỉ tham gia **web-segment**;
- database chỉ tham gia **data-segment**;
- API tham gia **web-segment** và **data-segment** để nhận request và truy cập database.

Điều này tạo một tuyến giao tiếp hợp lệ từ API tới hai mạng. Tuy nhiên, khi API bị khai thác, kẻ tấn công có thể dùng chính quyền kết nối đó để truy cập database. Mạng tách biệt **không tự áp dụng authorization** cho câu truy vấn SQL hoặc API request. Cần credential database ít quyền, mTLS/service identity, rate limiting, hardening và giám sát.

### 4.3. Không publish port nội bộ khi không cần

Docker có hai khái niệm khác nhau:

- **EXPOSE 8080** trong Dockerfile là metadata/documentation về cổng ứng dụng; **không tự publish cổng lên host**.
- **-p 8080:8080** hoặc **--publish** tạo mapping từ host tới container; nếu không chỉ rõ host IP, trên nhiều cấu hình nó bind tới mọi interface phù hợp, có thể khiến dịch vụ được truy cập từ mạng ngoài.

~~~bash
# Minh họa cách công bố cổng; IP và image thay theo lab:
docker run --rm -p 127.0.0.1:18090:8080 app-image:reviewed

# Nguy cơ rộng hơn nếu host có network ngoài và firewall cho phép:
docker run --rm -p 18090:8080 app-image:reviewed
~~~

**127.0.0.1** hạn chế bind đến loopback của host trong nhiều triển khai Docker hiện đại, nhưng không phải thay cho xác thực, firewall và thử nghiệm network thực tế. Trên một số bản Docker Engine cũ, port publish tới localhost có các trường hợp có thể được truy cập từ host cùng mạng L2; nên cập nhật Engine và kiểm chứng từ máy khác khi coi đây là ranh giới bảo mật.

Docker có thể quản lý luật NAT/filtering riêng. Chỉ dựa vào quy tắc firewall host theo thói quen không luôn bảo đảm chặn port đã publish; kiểm tra backend firewall và cơ chế tương tác với luật Docker, đặc biệt khi Docker dùng iptables/nftables hoặc hệ điều hành có firewalld.

### 4.4. Đọc cấu hình thật, không chỉ Dockerfile

~~~bash
docker ps --format "table {{.Names}}\t{{.Ports}}"
docker port CONTAINER_NAME
docker inspect CONTAINER_NAME \
  --format 'NetworkMode={{.HostConfig.NetworkMode}} Privileged={{.HostConfig.Privileged}}'
docker inspect CONTAINER_NAME \
  --format '{{json .NetworkSettings.Networks}}'
docker inspect CONTAINER_NAME \
  --format '{{json .HostConfig.PortBindings}}'
docker inspect CONTAINER_NAME \
  --format '{{json .HostConfig.Binds}}'
~~~

Thay **CONTAINER_NAME** bằng tên container thuộc môi trường kiểm tra. **Ports**, **PortBindings** và các network endpoint cho thấy đường được khai báo; điều kiện mạng thực tế còn phụ thuộc firewall, policy và routing. Các giá trị như **0.0.0.0:80->80/tcp** cần được review theo threat model.

### 4.5. Docker Compose: tách mạng

Một cấu hình tham chiếu:

~~~yaml
services:
  frontend:
    image: registry.example.com/team/frontend:reviewed
    networks:
      - edge
    ports:
      - "127.0.0.1:18090:8080"

  api:
    image: registry.example.com/team/api:reviewed
    networks:
      - edge
      - data
    # Không publish cổng lên host nếu chỉ frontend cần gọi.

  db:
    image: registry.example.com/team/db:reviewed
    networks:
      - data
    # Không khai báo ports: cho database.

networks:
  edge: {}
  data:
    internal: true
~~~

Ví dụ mang tính kiến trúc: image/tag là placeholder; production nên dùng digest đã scan/ký, secret manager, volume kiểm soát, resource limits và quyền runtime tối thiểu. **Mạng edge ở đây vẫn cho phép frontend/API trao đổi theo networking của Docker**, chứ chưa lọc per-port; cần bảo vệ tại ứng dụng hoặc bằng firewall/overlay network policy khi yêu cầu chặt hơn.

## 5. Host management plane: phòng vệ tại chính host

### 5.1. Ưu tiên giảm phơi bày thay vì chỉ giấu tên

Các bước thường cần:

1. Không bật Docker Engine TCP API không xác thực; nếu phải quản trị từ xa, dùng SSH context hoặc TLS/mTLS với phạm vi quyền và bảo vệ khóa phù hợp.
2. Không bind admin/debug endpoint vào **0.0.0.0** chỉ để tiện thao tác; dùng loopback, interface quản trị riêng, reverse proxy được xác thực hoặc private endpoint.
3. Đặt node firewall/VPC security group/host firewall cho địa chỉ và port quản trị; giới hạn theo admin gateway hoặc management subnet.
4. Không mount container runtime socket hay thư mục credential của host vào container.
5. Hạn quyền **ssh**, **kubectl exec**, **port-forward**, **pods/ephemeralcontainers**, quyền tạo privileged/hostNetwork Pod và quyền thao tác node.
6. Bật audit log, cập nhật bản vá kernel/runtime và tách node pool/workload có nhu cầu đặc biệt.

### 5.2. Điểm quản trị qua Kubernetes API

Một người dùng có quyền **kubectl port-forward** có thể đi qua Kubernetes API tới Pod/Service cho phép ngay cả khi Service không có public LoadBalancer. Đây là luồng điều khiển dựa trên Kubernetes API/RBAC, khác với kết nối trực tiếp qua mạng Pod.

Vì vậy phải kiểm soát **RBAC đối với pods/portforward, pods/exec, pods/attach, create/update Pod và Service**; kiểm soát admin workstation, identity, MFA và audit. NetworkPolicy không thể thay thế quyền API server.

**ClusterIP** là dạng Service mặc định chỉ định IP nội bộ, nhưng không phải danh sách ACL. Pod từ namespace khác có thể kết nối nếu routing/CNI/policy cho phép.

### 5.3. Kubelet, metadata và node-local

Node management endpoints thường có thể tiếp cận qua node IP hoặc host network, tùy cấu hình. Kubernetes NetworkPolicy chuẩn **không bảo đảm** hạn chế mọi kết nối tới node/hostNetwork ở mọi CNI; traffic giữa Pod và node có ngoại lệ/khác biệt cách thực thi. Muốn bảo vệ kubelet, container runtime, admin metrics và SSH, hãy dùng:

- Authn/authz của endpoint, không bật API ẩn danh hoặc interface không cần thiết.
- Network ACL/firewall ở cấp node/VPC/host, giới hạn từ Pod CIDR khi thích hợp.
- Kiểm soát **hostNetwork**, **hostPID**, **hostPath** và quyền privileged qua admission.
- Kubelet API chỉ được dùng bởi control plane/monitoring đã được cấp quyền.
- Giám sát đường mạng tới node-local, socket mounts và admin audit.

Cloud metadata như **169.254.169.254** trên một số nhà cung cấp cần kiểm soát riêng, kể cả nếu Pod egress bị giới hạn. Tùy cloud, sử dụng workload identity, hạn hop/IMDS configuration, CNI policy cho metadata, node firewall và tránh cấp credential instance profile quá rộng. **Không coi một NetworkPolicy ipBlock duy nhất là giải pháp chắc chắn cho mọi cách truy cập metadata qua node.**

## 6. Kubernetes NetworkPolicy: hiểu cơ chế trước khi viết YAML

### 6.1. Cơ chế chọn Pod và tính cộng quyền

NetworkPolicy chuẩn của Kubernetes chọn nhóm Pod trong namespace qua **spec.podSelector**. Nếu một Pod được chọn bởi ít nhất một policy có **Ingress**, kết nối ingress tới Pod đó chỉ được cho phép theo **tổng** các rule ingress tương ứng. Egress cũng tương tự. Policy **không có thứ tự ưu tiên** kiểu firewall tuyến tính; các rule cho phép có tính cộng quyền.

Một vài quy tắc:

- Không có policy chọn Pod theo một hướng → lưu lượng hướng đó được phép theo mô hình NetworkPolicy mặc định, trừ các cơ chế ngoài NetworkPolicy.
- **podSelector: {}** chọn mọi Pod trong namespace của policy.
- **ingress: []** với **policyTypes: [Ingress]** có nghĩa không có rule ingress cho phép trong policy đó.
- Một rule **from** với **namespaceSelector** và **podSelector** trong **cùng một phần tử** biểu thị **Pod thỏa cả hai điều kiện**.
- Nếu tách chúng thành hai phần tử **from** khác nhau thì đó là **OR**, có thể mở rộng quyền ngoài ý muốn.
- NetworkPolicy là L3/L4; nó không tự xác minh HTTP URL, JWT, gRPC method, TLS SAN hay SQL role.

**Điều kiện bắt buộc:** Network plugin/CNI phải hỗ trợ và thực thi NetworkPolicy. Kubernetes API có thể chấp nhận YAML hợp lệ ngay cả khi dataplane không enforce. Chỉ kiểm tra **kubectl get networkpolicy** là chưa đủ.

### 6.2. Default deny ingress và egress cho một namespace

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: shop
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: shop
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
~~~

**shop** là namespace ví dụ. Không áp dụng thẳng lên namespace production: sẽ chặn nhiều kết nối cần thiết, bao gồm DNS, health/observability hoặc webhook tùy luồng, trừ khi đã viết allow rules và thử nghiệm. Default deny nên triển khai theo inventory dependency, canary/staging, monitoring và rollback.

### 6.3. Allow theo đúng nguồn/đích trong cùng namespace

Giả sử:

- Pod **frontend** có label **app=frontend**.
- Pod **api** có label **app=api**.
- API nghe TCP **8080**.

Policy chọn **API** làm đích và chỉ cho **frontend** vào cổng 8080:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress-from-frontend
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

Điều này **không tự hạn chế egress của frontend**. Để cả hai phía có default deny egress/ingress, phải thêm egress cho frontend tới API/8080 và mở DNS tới resolver. Một luồng Pod→Pod được phép khi cả ingress policy của đích và egress policy của nguồn đều cho phép, trong các trường hợp network policy áp dụng.

### 6.4. Allow xuyên namespace: AND và OR

Ví dụ chỉ cho Pod **app=ingress-gateway** thuộc namespace được gắn label **purpose=edge** truy cập API:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-from-edge-gateway
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              purpose: edge
          podSelector:
            matchLabels:
              app: ingress-gateway
      ports:
        - protocol: TCP
          port: 8080
~~~

Một phần tử **from** chứa cả hai selector tạo điều kiện **AND**. Nếu viết hai phần tử riêng, một phần tử chỉ có namespaceSelector và phần tử còn lại chỉ có podSelector, policy có thể cho phép **mọi Pod trong namespace edge** HOẶC **Pod app=ingress-gateway ở namespace hiện tại**. Đó là lỗi thường gặp khi copy YAML.

**Bảo vệ label:** Nếu người dùng không đáng tin có thể sửa namespace label **purpose=edge** hoặc tự tạo Pod label **app=ingress-gateway** trong namespace tin cậy, policy có thể bị lạm dụng. Kiểm soát quyền tạo Pod, sửa namespace label và admission policy; với môi trường nhạy cảm, dùng mTLS identity bổ sung.

## 7. Hạn egress: DNS, database và điểm quản trị

### 7.1. Chỉ mở những hướng nghiệp vụ cần

Ví dụ một policy cho **frontend** được phép gọi API/8080 trong cùng namespace và DNS tới CoreDNS trong kube-system (giả sử cluster thật dùng Pod label **k8s-app=kube-dns**):

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-egress
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes: [Egress]
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: api
      ports:
        - protocol: TCP
          port: 8080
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
~~~

**Phạm vi:** Đây là mẫu cho DNS trả lời qua Pod CoreDNS và CNI áp dụng policy phù hợp sau DNAT Service. Cluster dùng NodeLocal DNSCache, địa chỉ DNS node-local, DNS do cloud quản lý hoặc cơ chế CNI đặc biệt cần rule phù hợp khác. Kiểm tra địa chỉ nameserver trong **/etc/resolv.conf**, Service DNS, label Pod thật và packet path trước khi áp dụng. Không mở **0.0.0.0/0:53** như phương án sửa lỗi mặc định.

### 7.2. Metadata endpoint và egress IP

Khi xây allowlist, lưu ý:

- IP của Service/Pod có thể thay đổi, nên ưu tiên label selectors cho Pod workload thay vì hardcode Pod IP.
- **ipBlock.cidr** hữu ích với dải IP ngoài cluster hoặc endpoint có địa chỉ ổn định, nhưng cách policy áp dụng trước/sau Service DNAT và với Pod CIDR có thể khác theo CNI; không dùng ipBlock như cách thay thế mặc định cho Pod selectors.
- Địa chỉ **169.254.169.254**, node-local dịch vụ và hostNetwork có thể có đường xử lý khác với Pod-to-Pod, phải kiểm thử cụ thể trên cloud/CNI.
- Chặn UDP/TCP 53 tới resolver ngoài không chặn DoH qua HTTPS; hạn quyền egress 443 tới endpoint được duyệt qua proxy/firewall khi threat model yêu cầu.
- Default deny egress có thể không lọc được mọi traffic tới host/node; kết hợp node firewall, metadata service hardening và admission.

**Không công bố việc “đã chặn metadata” chỉ vì một YAML được áp dụng.** Để đạt kết luận, cần negative test an toàn và flow evidence trên node đúng loại, cùng cấu hình cloud metadata/host firewall.

### 7.3. Giới hạn database theo cả mạng lẫn tài khoản

NetworkPolicy cho API→database/5432 chỉ thu hẹp đường mạng. Trong database vẫn cần:

- Tài khoản riêng cho từng workload, quyền tối thiểu.
- TLS/mTLS nếu kiến trúc hỗ trợ, xác minh identity server.
- Không hardcode credential trong image; quản lý secret và rotation.
- Logging/audit query nhạy cảm, giới hạn connection và rate.
- Quản lý sao lưu, role và schema để giảm tác động nếu API bị khai thác.

Nếu chỉ đóng kết nối frontend→database nhưng dùng một tài khoản DB admin chung cho mọi API, rủi ro lateral movement vẫn lớn.

## 8. Kết nối tới host/node: những lỗ hổng của việc chỉ dùng NetworkPolicy

### 8.1. Các luồng không được NetworkPolicy bảo vệ đồng nhất

NetworkPolicy chuẩn định nghĩa mô hình bảo vệ Pod-to-Pod, Pod-to-IP theo khả năng CNI. Đường truy cập **hostNetwork**, node/host services, node-local DNS, loopback và Service NAT có ngoại lệ hoặc triển khai phụ thuộc dataplane. Một số kết nối từ Pod tới node đang chứa Pod có thể được cho phép theo mô hình nền tảng mặc dù có default-deny Pod egress.

**Hành động đúng:** Vẽ đường gói tin thật, xác định endpoint đích nằm trong network namespace nào, kiểm tra policy của CNI (bao gồm host endpoint policy nếu có), đồng thời khóa endpoint ở lớp host. Tránh tuyên bố một NetworkPolicy phổ thông bảo vệ được cả kubelet và Docker socket.

### 8.2. Pod Security và runtime hardening

Để workload thông thường không mở thêm đường tới host:

~~~yaml
# Fragment minh họa trong Pod spec, không phải manifest độc lập.
spec:
  hostNetwork: false
  hostPID: false
  hostIPC: false
  automountServiceAccountToken: false
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.com/team/app@sha256:REPLACE_WITH_VERIFIED_DIGEST
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        runAsNonRoot: true
        runAsUser: 10001
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

Fragment trên cần gắn vào manifest hợp lệ, thay digest và đảm bảo image có thể chạy với UID đã chọn. **hostNetwork=false** không đủ chặn mọi đường mạng tới host; nó chỉ giữ network namespace Pod tách khỏi host. **automountServiceAccountToken=false** thích hợp khi app không cần Kubernetes API, nhưng cluster policy và projected service account volume có thể thay đổi quyền truy cập; kiểm chứng trên Pod thật.

### 8.3. Quyền của service account và quyền quản trị API

Khi Pod cần Kubernetes API, cấp ServiceAccount riêng với RBAC nhỏ nhất. Không cho workload nghiệp vụ quyền tạo Pod privileged, hostPath, đọc mọi Secret, exec/port-forward sang workload khác hoặc sửa NetworkPolicy. Kiểm tra **RoleBinding/ClusterRoleBinding** có thực sự giới hạn namespace và resource.

Kết nối API server qua TCP 443/6443 có thể vẫn được egress policy cho phép trong một số cấu hình, nhưng **API token/RBAC mới quyết định thao tác được phép**. Hãy kiểm soát cả đường mạng và danh tính thay vì dựa vào một bên.

## 9. Lab A — Docker: cô lập backend và không publish cổng quản trị

### 9.1. Mục tiêu và điều kiện

Lab này làm rõ ba nhận định:

1. Một container trên mạng frontend gọi được API cùng mạng.
2. Nó **không tự** gọi được backend chỉ tham gia mạng riêng.
3. Port chỉ publish trên loopback host có phạm vi host khác với kết nối container-to-container; bind loopback không phải ACL cho container cùng mạng.

**Yêu cầu:** Docker Engine, quyền tạo network/container test, image **nginx:1.27-alpine** và **busybox:1.36**. Chạy trên máy/lab riêng, không dùng tài nguyên production. Các tên trong lab có hậu tố **009**; nếu trùng tên, dừng và chọn tên mới, không xóa tài nguyên không phải của mình.

### 9.2. Dựng hai mạng

~~~bash
docker network create lab009-front
docker network create --internal lab009-back

# Giả lập API ở mạng front, chỉ có cổng container 80.
docker run -d \
  --name lab009-api \
  --network lab009-front \
  nginx:1.27-alpine

# API tham gia mạng backend để có thể nói chuyện với dịch vụ riêng.
docker network connect lab009-back lab009-api

# Giả lập database/internal service ở mạng back, không publish host port.
docker run -d \
  --name lab009-private \
  --network lab009-back \
  nginx:1.27-alpine

docker network inspect lab009-front
docker network inspect lab009-back
~~~

Chỉ dùng Nginx làm HTTP endpoint dễ quan sát; **lab009-private** không phải cơ sở dữ liệu thật. Ở production, không đặt DB chung mạng với các workload không liên quan và không dùng tên container làm cơ chế xác thực.

### 9.3. Positive test ở frontend và backend

~~~bash
# Client trên front gọi được API.
docker run --rm --network lab009-front busybox:1.36 \
  sh -ec 'nslookup lab009-api; wget -q -T 3 -O /dev/null http://lab009-api:80; echo "PASS: frontend -> API"'

# Client trên back gọi được private service.
docker run --rm --network lab009-back busybox:1.36 \
  sh -ec 'nslookup lab009-private; wget -q -T 3 -O /dev/null http://lab009-private:80; echo "PASS: backend -> private"'
~~~

Nếu pull image hoặc start container chưa hoàn tất, kiểm tra **docker ps** và log của Nginx trước khi đánh giá policy. Một lỗi do readiness không thể coi là network đã chặn.

### 9.4. Negative test ở frontend

~~~bash
docker run --rm --network lab009-front busybox:1.36 \
  sh -ec '
    if wget -q -T 3 -O /dev/null http://lab009-private:80; then
      echo "FAIL: frontend truy cập được private service"
      exit 1
    else
      echo "PASS: frontend không truy cập được private service theo tên"
    fi
  '
~~~

**Kỳ vọng:** Client frontend không resolve hoặc không kết nối được **lab009-private** qua tên DNS container. Đây là bằng chứng về phân đoạn Docker bridge trong lab, **không** chứng minh mọi IP/port của host và service ngoài đều bị chặn.

Cần kiểm tra tài nguyên mà Docker thật sự tạo:

~~~bash
docker inspect lab009-api \
  --format '{{json .NetworkSettings.Networks}}'
docker inspect lab009-private \
  --format '{{json .NetworkSettings.Networks}}'
docker port lab009-private
~~~

**Kỳ vọng:** API có hai network endpoint; private chỉ có backend endpoint; **lab009-private** không có published port.

### 9.5. Lab port quản trị chỉ bind loopback host

~~~bash
# Ví dụ một giao diện HTTP giả định là "admin", chỉ publish loopback.
docker run -d \
  --name lab009-admin \
  --network lab009-front \
  -p 127.0.0.1:18090:80 \
  nginx:1.27-alpine

# Kiểm tra ngay trên host:
curl -fsSI http://127.0.0.1:18090/

docker port lab009-admin
docker inspect lab009-admin \
  --format '{{json .HostConfig.PortBindings}}'
~~~

**Kỳ vọng:** Docker báo mapping **127.0.0.1:18090** và host tự truy cập được cổng loopback. Nhưng container khác **cùng lab009-front** vẫn có thể gọi **http://lab009-admin:80**, vì port publish chỉ điều khiển **host-side port**, không cấm giao tiếp nội bộ cùng Docker network:

~~~bash
docker run --rm --network lab009-front busybox:1.36 \
  sh -ec 'wget -q -T 3 -O /dev/null http://lab009-admin:80; echo "OBSERVE: peer container can reach admin"'
~~~

**Bài học then chốt:** Nếu dashboard thật sự chỉ dành cho quản trị viên, không đặt nó cùng mạng với workload không tin cậy. Cần tách network, yêu cầu đăng nhập mạnh và kiểm soát firewall/admin gateway; loopback publish không thay thế các biện pháp đó.

**Không dùng** các bước lab làm lý do bật Docker TCP API hoặc mở một cổng admin thật trên host.

### 9.6. Cleanup có phạm vi

~~~bash
docker rm -f lab009-admin lab009-private lab009-api
docker network rm lab009-front lab009-back
~~~

Chỉ chạy nếu các container và network trên thuộc lab vừa tạo. Không dùng **docker system prune** hay xóa network/container khác để dọn lab.

## 10. Lab B — Kubernetes: chỉ một client được truy cập internal Service

### 10.1. Điều kiện tiên quyết

Lab này chứng minh **Service ClusterIP không phải security boundary** và **NetworkPolicy ingress** có thể giới hạn ai được kết nối.

- Cluster lab/staging có **CNI thực thi Kubernetes NetworkPolicy ingress**, không chỉ nhận manifest.
- Quyền tạo namespace, Pod, Deployment, Service, NetworkPolicy trong namespace lab.
- Không dùng namespace production, kube-system hoặc thay host firewall.
- Image thử nghiệm Nginx/BusyBox có sẵn hoặc có thể pull.
- Không bật hostNetwork/privileged; nếu Pod Security yêu cầu image nonroot, điều chỉnh lab tương thích thay vì nới policy toàn cluster.

Dùng namespace **net-lab-009** chỉ khi đó là namespace của chính bạn. Nếu đã tồn tại từ người khác, chọn tên khác và sửa nhất quán trong manifest.

### 10.2. Tạo namespace và workload

~~~bash
kubectl create namespace net-lab-009
~~~

Lưu YAML dưới đây thành **net009-lab.yaml** trong thư mục lab bên ngoài repository học liệu:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: internal-api
  namespace: net-lab-009
spec:
  replicas: 1
  selector:
    matchLabels:
      app: internal-api
  template:
    metadata:
      labels:
        app: internal-api
    spec:
      automountServiceAccountToken: false
      containers:
        - name: api
          image: nginx:1.27-alpine
          ports:
            - name: http
              containerPort: 80
---
apiVersion: v1
kind: Service
metadata:
  name: internal-api
  namespace: net-lab-009
spec:
  type: ClusterIP
  selector:
    app: internal-api
  ports:
    - name: http
      port: 80
      targetPort: 80
      protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: allowed-client
  namespace: net-lab-009
  labels:
    access: approved
spec:
  automountServiceAccountToken: false
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: other-client
  namespace: net-lab-009
  labels:
    access: unapproved
spec:
  automountServiceAccountToken: false
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
~~~

Nginx container chỉ là dịch vụ HTTP giả lập cho lab; với production phải dùng image đã xác minh theo digest và securityContext đáp ứng chuẩn của cluster. Nếu namespace áp dụng Pod Security Restricted, Nginx mẫu có thể bị từ chối; **không thay policy cluster**, hãy sử dụng image HTTP server nonroot đã được chấp nhận để thử nghiệm.

~~~bash
kubectl apply -f net009-lab.yaml
kubectl -n net-lab-009 rollout status deployment/internal-api --timeout=90s
kubectl -n net-lab-009 wait --for=condition=Ready pod/allowed-client --timeout=90s
kubectl -n net-lab-009 wait --for=condition=Ready pod/other-client --timeout=90s

kubectl -n net-lab-009 get pod,svc -o wide
~~~

### 10.3. Baseline trước policy

~~~bash
kubectl -n net-lab-009 exec allowed-client -- \
  wget -q -T 3 -O /dev/null http://internal-api:80

kubectl -n net-lab-009 exec other-client -- \
  wget -q -T 3 -O /dev/null http://internal-api:80
~~~

**Kỳ vọng:** Khi namespace chưa có chính sách ingress hạn chế và CNI/Service hoạt động bình thường, cả hai client đều truy cập được Service. Nếu baseline không PASS, cần kiểm tra Pod/Service endpoints, DNS, image readiness và network trước, tránh nhầm lỗi ứng dụng với hiệu quả policy.

### 10.4. Thêm chính sách cho phép duy nhất client đã duyệt

Lưu vào **api-ingress-policy.yaml**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-from-approved
  namespace: net-lab-009
spec:
  podSelector:
    matchLabels:
      app: internal-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              access: approved
      ports:
        - protocol: TCP
          port: 80
~~~

~~~bash
kubectl apply -f api-ingress-policy.yaml
kubectl -n net-lab-009 describe networkpolicy api-from-approved

# Positive test: approved client vẫn kết nối được.
kubectl -n net-lab-009 exec allowed-client -- \
  wget -q -T 3 -O /dev/null http://internal-api:80

# Negative test: other-client phải thất bại hoặc timeout.
kubectl -n net-lab-009 exec other-client -- \
  wget -q -T 3 -O /dev/null http://internal-api:80
~~~

**Kỳ vọng:** Client **access=approved** thành công, **access=unapproved** thất bại. Thất bại trong negative test là kết quả mong đợi, nhưng cần kiểm tra lỗi thật: nếu cả hai client đều thất bại do DNS/Service, policy chưa được xác minh đúng.

**Lưu ý:** Policy chỉ chọn **Pod internal-api**, không chọn mọi Pod trong namespace. Những Service khác có thể vẫn mở nếu chưa có policy tương ứng. Một **podSelector access=approved** có thể bị lạm dụng nếu ai cũng được tạo Pod có label đó; trong production cần RBAC/admission/mTLS và quy tắc danh tính mạnh hơn.

### 10.5. Thêm egress hạn chế: bài tập mở rộng

Để kiểm soát cả nguồn, có thể thêm policy egress riêng cho **allowed-client** chỉ cho phép API TCP/80 và DNS phù hợp cluster. Ví dụ bên dưới **giả định DNS tới Pod CoreDNS có label k8s-app=kube-dns trong kube-system**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: approved-client-egress
  namespace: net-lab-009
spec:
  podSelector:
    matchLabels:
      access: approved
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: internal-api
      ports:
        - protocol: TCP
          port: 80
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
~~~

Nếu cluster dùng NodeLocal DNSCache, Service IP/CNI NAT đặc biệt hoặc không dùng CoreDNS Pod label nêu trên, rule DNS có thể không khớp. **Không áp dụng nguyên xi nếu chưa kiểm tra nameserver và packet path.** Mục tiêu bài tập là thiết kế allowlist thật, không mở toàn bộ egress vì DNS bị lỗi.

### 10.6. Đọc bằng chứng và cleanup

~~~bash
kubectl -n net-lab-009 get networkpolicy -o yaml
kubectl -n net-lab-009 get pod,svc,endpointslice
kubectl -n net-lab-009 describe pod allowed-client
kubectl -n net-lab-009 describe pod other-client
~~~

Nếu CNI có flow logs, đối chiếu **allowed ingress** và **denied ingress** theo Pod IP, cổng, thời điểm. Không gọi policy **PASS** chỉ dựa trên việc API server nhận manifest.

Khi đã xác minh **net-lab-009** chỉ chứa tài nguyên lab của bạn:

~~~bash
kubectl delete namespace net-lab-009
~~~

Xóa namespace là thao tác phá hủy toàn bộ tài nguyên trong namespace đó. Không dùng lệnh với namespace chung hoặc production. Các manifest YAML là ví dụ học tập và chỉ được tạo khi người học tự chạy lab trong môi trường được phép.

## 11. Điểm quản trị host: xác minh an toàn mà không động vào production

Không nên thử kết nối mù hoặc quét hàng loạt cổng quản trị trên host/cluster không thuộc quyền quản lý. Một checklist quan sát chỉ đọc thường đủ để bắt đầu:

### Trên Docker host được quản lý

~~~bash
# Xem các cổng được publish bởi container.
docker ps --format "table {{.Names}}\t{{.Ports}}"

# Xem container có host network, privileged, socket mount hay không.
docker inspect CONTAINER_NAME \
  --format '{{.HostConfig.NetworkMode}} / {{.HostConfig.Privileged}}'
docker inspect CONTAINER_NAME \
  --format '{{json .Mounts}}'

# Xác minh context Docker đang kết nối, tránh thao tác nhầm host.
docker context ls
~~~

Nếu daemon có endpoint TCP, kiểm kê cách nó bind và xác thực bằng cấu hình quản trị host, không thử gọi API quản trị từ Pod không đáng tin. Với Docker socket, trường **Mounts** cho thấy container nào đang được cấp đường dẫn socket.

### Trên Kubernetes

~~~bash
# Chỉ quan sát danh sách Service và kiểu expose.
kubectl get svc -A -o wide

# Đọc Pod spec/hostNetwork/hostPath trong namespace thuộc quyền.
kubectl -n YOUR_NAMESPACE get pods -o yaml

# Xem NetworkPolicy được định nghĩa.
kubectl get networkpolicy -A

# Kiểm tra quyền của principal được cấp để quản trị.
kubectl auth can-i create pods/portforward \
  --namespace=YOUR_NAMESPACE

kubectl auth can-i create pods/exec \
  --namespace=YOUR_NAMESPACE
~~~

Thay **YOUR_NAMESPACE** bằng namespace thật được phép audit. Các lệnh trên chưa chứng minh host endpoint bị chặn: cần đối chiếu node firewall, security groups, CNI host endpoint policy, RBAC và kết quả negative test trong staging.

### Bảo vệ cloud metadata bằng thiết kế

- Xác định nền tảng cloud có metadata service, địa chỉ và cách cấp credential cho Pod hay không.
- Dùng workload identity hoặc service account được ràng buộc, tránh cấp instance role quyền quá rộng cho cả node.
- Áp dụng cài đặt hardening do cloud hỗ trợ (ví dụ chế độ token và hop-limit ở nơi thích hợp).
- Chặn đường Pod→metadata ở CNI/node firewall/egress layer nếu kiến trúc cho phép, kiểm tra trên node test.
- Không tin rằng DNS deny hay **metadata hostname** blacklist có tác dụng nếu endpoint được gọi trực tiếp bằng IP.

## 12. Kiểm soát đường vòng: hostNetwork, port-forward và SSRF

### 12.1. hostNetwork/hostPort/NodePort/LoadBalancer

Các cơ chế sau mở hoặc thay đổi đường giao tiếp:

| Cơ chế | Điều khác biệt | Kiểm soát |
| --- | --- | --- |
| **hostNetwork** | Pod sử dụng network namespace node | Pod Security/admission, node pool riêng, host firewall |
| **hostPort** | Mở port container qua port node | Admission, inventory, node firewall và collision check |
| **NodePort** | Service có cổng trên các node theo cấu hình | Security groups/firewall/allowlist, tránh lộ không cần |
| **LoadBalancer** | Có thể công bố dịch vụ qua LB nội bộ hoặc bên ngoài | Chọn scheme/internal, ACL, TLS, gateway policy |
| **Ingress/Gateway** | Định tuyến HTTP/TCP tùy controller | Auth, TLS, host/path rules, backend NetworkPolicy |
| **kubectl port-forward** | Tạo đường truy cập qua Kubernetes API theo quyền client | RBAC, audit, MFA và hạn quyền users |

Một Service **NodePort** không mặc nhiên là “chỉ internal” chỉ vì tên Service nội bộ; phạm vi truy cập phụ thuộc địa chỉ node, routing, firewall và cấu hình Service/LB. Một **Ingress** có DNS nội bộ cũng có thể bị truy cập qua IP nếu các tầng mạng và gateway cho phép.

### 12.2. SSRF như đường đi từ ứng dụng tới host

Một API nhận URL do người dùng cung cấp và tải nội dung từ URL đó có thể bị lợi dụng để yêu cầu URL trỏ tới dịch vụ nội bộ, node hoặc metadata. Đây là **Server-Side Request Forgery (SSRF)**. Các nguy cơ thường bao gồm:

- Chuyển hướng HTTP từ domain ngoài sang IP private/link-local.
- DNS record thay đổi sau bước kiểm tra hostname (DNS rebinding).
- Dùng URL có IPv4/IPv6, biểu diễn IP khác nhau hoặc tên alias tới host.
- Ứng dụng có network egress rộng và tự gửi credential trong request đến endpoint sai.

Phòng vệ:

1. Tránh để người dùng quyết định URL đích nếu không cần; dùng danh sách endpoint cố định theo chức năng.
2. Parse URL chuẩn, kiểm tra scheme, hostname, port và IP **sau mỗi lần resolve/redirect** theo chính sách; đặc biệt chặn destination loopback, private/link-local khi không được phép.
3. Hạn chế egress ở tầng mạng, đẩy HTTP outbound qua egress proxy có ACL/L7 policy.
4. Không tự gắn cloud credential, internal token hoặc header Authorization vào request đích tùy ý.
5. Theo dõi request ra metadata/host endpoint và phản hồi bất thường.

NetworkPolicy là lớp bảo vệ quan trọng, nhưng không thay thế logic SSRF defense của ứng dụng và kiểm soát metadata thực tế.

## 13. Troubleshooting: cách phân biệt lỗi policy với lỗi ứng dụng

| Triệu chứng | Nguyên nhân có thể | Kiểm chứng |
| --- | --- | --- |
| Frontend timeout gọi API sau default deny | Thiếu egress từ frontend, thiếu ingress tại API hoặc DNS bị chặn | Kiểm tra policy cả hai phía, Service endpoints và DNS |
| Service ClusterIP truy cập được từ namespace khác | Không có ingress policy chọn Pod hoặc label selector quá rộng | Xem policy chọn đích và CNI enforcement |
| Policy tồn tại nhưng traffic không bị chặn | CNI không thực thi, hostNetwork/node exception, flow không đi qua dataplane dự kiến | Negative test, CNI flow logs, node/network path |
| Gọi **db** bằng tên thất bại | Không cùng Docker network hoặc DNS search/resolver sai | docker network inspect, resolv.conf, endpoint |
| Docker port publish ra toàn bộ interface | **-p HOSTPORT:PORT** không chỉ bind host IP | docker port, inspect PortBindings, node firewall |
| Admin service bind localhost nhưng peer container vẫn gọi được | Peer cùng Docker network gọi container IP trực tiếp | Kiểm tra network membership; tách admin network |
| API trả 401/403 | Network đến được nhưng auth/authorization từ chối | Application auth logs, token/certificate |
| DNS PASS nhưng HTTP FAIL | Backend không ready, NetworkPolicy/TCP egress, TLS hoặc port sai | Service EndpointSlice, TCP connectivity, HTTP logs |
| Pod không thể gọi kube-apiserver | Egress/API routing hoặc thiếu RBAC/token | Phân biệt TCP/TLS 403 vs timeout, policy và ServiceAccount |
| Truy cập node-local còn hoạt động dù default deny | Node/hostNetwork/metadata exception hoặc CNI behavior | Node firewall/host endpoint policy/flow test |
| Dashboard quản trị vẫn lộ sau khi đổi NodePort | LB, Ingress, DNS, firewall rule cũ hoặc port-forward | Kiểm kê toàn bộ entry points và quyền API |

**Phân biệt ba trường hợp:**

- **Connection timeout / no route:** Có thể do routing/firewall/NetworkPolicy, cũng có thể do Pod không ready.
- **Connection refused:** Đường tới đích có thể mở nhưng không có process lắng nghe (hoặc reject rule).
- **HTTP 401/403:** Network và HTTP đã tới ứng dụng; authentication/authorization mới là lớp từ chối. Đây thường là hành vi đúng nếu người gọi không có quyền.

Không mở toàn bộ egress hoặc tắt admission để “chữa nhanh” một lỗi chưa phân tầng.

## 14. Monitoring, audit và phát hiện di chuyển ngang

### 14.1. Các nguồn tín hiệu

- **Network flow logs của CNI/VPC:** nguồn, đích, cổng, action allow/deny, namespace/workload identity khi có.
- **Kubernetes audit:** create/update Pod, Service, NetworkPolicy, RoleBinding, exec/port-forward, thay label namespace.
- **Docker daemon logs:** thao tác tạo container, gắn network, publish port, quản lý socket/context.
- **Runtime security:** tiến trình bất thường trong container, gọi admin endpoint, mở socket lạ, thay capabilities.
- **Application auth logs:** thất bại xác thực, gọi API/database khác baseline.
- **Cloud logs:** request tới metadata, thay security group, route, load balancer và IAM role.

Các thông tin này có tính nhạy cảm (IP, user identity, tên service, token nếu log sai). Phải giới hạn quyền xem, lọc/ẩn bí mật và áp dụng retention có chủ đích.

### 14.2. Một vài tình huống cần cảnh báo

| Tín hiệu | Ý nghĩa tiềm năng | Hành động |
| --- | --- | --- |
| Pod frontend thử kết nối nhiều IP/port nội bộ liên tiếp | Recon/lateral movement | Khoanh vùng Pod, xem process và flow |
| Pod nghiệp vụ gọi kubelet/metadata endpoint | Vượt phạm vi công việc | Kiểm tra host/CNI policy, SSRF, identity |
| Container bất ngờ mount Docker socket | Leo thang quyền qua runtime | Chặn rollout, xem ai tạo/sửa cấu hình |
| NetworkPolicy hoặc namespace label đổi ngoài change window | Chính sách bị nới | Audit người thay đổi, rollback có kiểm soát |
| Service mới kiểu NodePort/LoadBalancer | Mở entry point mới | Review owner, ACL, TLS, exposure |
| Nhiều 403 ở API nội bộ | Có thể có truy cập không hợp lệ | Rà soát auth và source workload |
| DNS tunneling/DoH lạ trước khi truy cập host | Dấu hiệu bypass/SSRF | Kết hợp DNS+HTTP+flow telemetry |

Đừng đánh đồng mọi truy cập mới với tấn công: rollout, probes, backup, monitoring và device plugin có thể tạo traffic hợp lệ. Dựa trên baseline, provenance của thay đổi và mức độ nhạy cảm để ưu tiên.

## 15. Quy trình ứng phó nếu phát hiện container truy cập host management

**Tình huống:** Audit cho thấy một Pod ứng dụng đã thử kết nối kubelet/node management API; cùng lúc có dấu hiệu Pod bị khai thác qua endpoint tải URL.

1. **Ghi nhận bằng chứng:** Pod UID, namespace, ServiceAccount, node, image digest, process, network flow, request URL, thời gian và các phiên quản trị liên quan.
2. **Khoanh vùng:** Chặn egress từ workload nghi ngờ, giới hạn inbound, tạm dừng rollout và cô lập Pod/node nếu chính sách IR yêu cầu. Tránh xóa bằng chứng trước khi phối hợp forensics.
3. **Xác định quyền đã dùng:** Pod có **hostNetwork**, **hostPath**, runtime socket, token Kubernetes, metadata credential hoặc network ngoại lệ không?
4. **Đánh giá truy cập thực tế:** Chỉ là SYN/timeout, HTTP 401/403, hay có response và thao tác thành công? Kiểm tra node/kubelet/container runtime logs.
5. **Thu hồi quyền:** Rotate/revoke credential có khả năng bị lộ, siết RBAC/API access, bỏ mount/socket không cần, đóng endpoint admin và cập nhật host firewall.
6. **Sửa nguồn:** Vá SSRF, harden URL validation, egress proxy, image và policy; rebuild từ artifact đã kiểm tra nếu nguồn ứng dụng bị ảnh hưởng.
7. **Khôi phục có kiểm soát:** Rollout image/manifest mới, thử allowlist và negative test. Nếu có khả năng host bị chiếm, đánh giá thay node/reimage và audit mọi workload liên quan.
8. **Ngăn tái diễn:** Thêm admission để chặn hostNetwork/socket/NodePort không duyệt, cải thiện flow alerts và thay đổi quy trình quản lý admin endpoints.

Nếu một container có quyền điều khiển Docker daemon, giả định blast radius có thể vượt khỏi container. Chỉ xóa Pod/container đó không tự bảo đảm host vẫn tin cậy.

## 16. Checklist triển khai bảo vệ dịch vụ nội bộ và host

### Thiết kế mạng

- [ ] Có ma trận nguồn → đích → cổng → lý do → owner và thời hạn ngoại lệ.
- [ ] Tách mạng/namespace theo mức độ tin cậy, không chỉ theo tên dự án.
- [ ] Backend database/cache/queue không publish port ra host hoặc Internet khi không cần.
- [ ] Ingress, NodePort, LoadBalancer, hostPort và hostNetwork được kiểm kê đầy đủ.
- [ ] Có cơ chế bảo vệ identity/authorization ở API/database, không chỉ dựa vào mạng private.

### Docker và host

- [ ] User-defined network chỉ nối container cần giao tiếp; backend internal khi phù hợp.
- [ ] Port publish chỉ bind interface được phê duyệt, không mặc định **0.0.0.0**.
- [ ] Không mount Docker/containerd socket vào ứng dụng bình thường.
- [ ] Không bật Docker TCP API không xác thực; admin endpoint dùng TLS/IAM/firewall.
- [ ] Có host firewall phù hợp với Docker iptables/nftables và đã kiểm thử từ nguồn khác.
- [ ] Container không privileged, không host network nếu không cần, capabilities tối thiểu.

### Kubernetes và egress

- [ ] CNI thực sự thực thi NetworkPolicy; đã làm negative test.
- [ ] Có default deny phù hợp và allow rules đúng Pod/namespace, cổng/giao thức.
- [ ] Selector kết hợp namespace/pod theo đúng nghĩa AND, không vô ý mở rộng bằng OR.
- [ ] DNS UDP/TCP 53 được mở đúng resolver; đã kiểm tra NodeLocal và Service NAT.
- [ ] Có chính sách riêng cho hostNetwork/host endpoints/metadata, không chỉ NetworkPolicy Pod.
- [ ] Kubernetes RBAC hạn **pods/exec**, **pods/portforward**, create privileged/hostPath Pod.
- [ ] ServiceAccount không tự mount token khi app không cần Kubernetes API.
- [ ] Workload và namespace labels được bảo vệ bằng quyền sửa/admission.

### Kiểm chứng và vận hành

- [ ] Positive test chứng minh kết nối nghiệp vụ hoạt động sau policy.
- [ ] Negative test chứng minh nguồn trái phép không đến được đích.
- [ ] Đã kiểm tra traffic tới host/node/metadata trên staging theo policy của CNI/cloud.
- [ ] Có flow logs, admin audit, runtime detection, log retention và alert.
- [ ] Có quy trình review các ngoại lệ, thay đổi firewall và rollback.
- [ ] Có runbook SSRF, lateral movement, socket leak và host compromise.

## 17. Bài tập tình huống và rubric

**Bối cảnh:** Một công ty có frontend, API, PostgreSQL và dashboard nội bộ chạy trên Kubernetes. CI build image bằng Docker trên runner riêng. Hiện tất cả Pod có thể kết nối mọi Service; dashboard đang publish NodePort; một công cụ monitoring từng mount **docker.sock** vào container. Nhóm bảo mật yêu cầu ngăn một lỗi SSRF ở frontend tiếp cận host và database.

**Yêu cầu:**

1. Lập ma trận connectivity và chỉ rõ cổng inbound/outbound bắt buộc.
2. Thiết kế ingress/egress NetworkPolicy để frontend chỉ gọi API, API chỉ gọi database và DNS đúng resolver; từ chối frontend→database.
3. Giải thích vì sao ClusterIP và default deny không tự chặn hết đường tới kubelet, metadata, hostNetwork và Docker socket.
4. Đề xuất thay NodePort dashboard bằng endpoint quản trị có VPN/SSO/TLS và ACL hoặc internal gateway phù hợp.
5. Đề xuất thay Docker socket mount bằng collector/proxy chỉ đọc hoặc công cụ monitoring có quyền hạn rõ.
6. Viết positive/negative tests cho API và database ở staging, không phá production.
7. Đưa vào pipeline admission policy để chặn hostNetwork, privileged và hostPath/socket ngoài ngoại lệ.
8. Thiết kế cảnh báo khi workload nghiệp vụ truy cập IP node, metadata hoặc admin port.

### Rubric nghiệm thu

| Tiêu chí | Bằng chứng |
| --- | --- |
| Phân đoạn đúng nghiệp vụ | Ma trận mạng và sơ đồ flow được owner phê duyệt |
| Không lộ backend | Không publish DB; NetworkPolicy/API/database ACL phù hợp |
| Chặn nguồn trái phép | Negative test frontend→DB và unapproved client→API FAIL |
| Giữ hoạt động hợp lệ | Positive test frontend→API và API→DB PASS |
| Bảo vệ host | Firewall/admin auth, socket isolation, hostNetwork policy |
| Nhận diện giới hạn CNI | Có test node-local/metadata phù hợp môi trường |
| Có identity và audit | TLS/mTLS/app auth, RBAC, flow/admin logs |
| Có khả năng rollback | Change record, rollout theo giai đoạn và phương án khôi phục |

### Câu hỏi tự kiểm tra

1. Vì sao một Service kiểu **ClusterIP** không tự ngăn Pod ở namespace khác gọi tới?
2. **--internal** trên Docker network có chặn hai container cùng mạng trao đổi không?
3. Khi **-p 127.0.0.1:18090:80**, một peer container cùng Docker network có thể gọi container qua tên/port 80 không? Vì sao?
4. Tại sao mount **docker.sock** không thể được bảo vệ chỉ bằng NetworkPolicy?
5. Hai selector **namespaceSelector** và **podSelector** trong cùng một phần tử **from** khác gì khi đặt thành hai phần tử riêng?
6. Vì sao phải kiểm tra cả ingress của API và egress của frontend nếu cả hai đều có default-deny?
7. Tại sao Kubernetes NetworkPolicy có thể tồn tại nhưng không chặn được lưu lượng?
8. Một Pod bị SSRF có thể dùng DNS rebinding hoặc địa chỉ metadata ra sao, và cần những lớp chặn nào?
9. Vì sao một HTTP **403** khác **connection timeout** khi đánh giá hiệu quả segmentation?
10. Nếu workload được phép gọi API nhưng dùng credential admin chung, network segmentation đã đủ chưa?

## 18. Ghi nhớ

- **Dịch vụ nội bộ không tự là dịch vụ được bảo vệ**: cần hạn đúng nguồn/đích/cổng và xác thực danh tính.
- **Docker bridge network, bind host port và Kubernetes ClusterIP** giúp tổ chức kết nối, không thay thế policy/authorization.
- **NetworkPolicy phải được CNI thực thi và chứng minh bằng negative test**; các luồng tới node, hostNetwork, metadata và Unix socket có ngoại lệ cần lớp host/network riêng.
- **Không mount container runtime socket**, không bật đặc quyền hay mở cổng quản trị rộng chỉ để tiện vận hành.
- Một thiết kế tốt có **default-deny hợp lý, allowlist theo ma trận nghiệp vụ, egress DNS được phép, RBAC/identity tối thiểu, audit/flow logs và kế hoạch ứng phó sự cố**.
