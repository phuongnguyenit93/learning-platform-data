# Phân đoạn mạng giữa các nhóm container

> **Chương:** Mạng container  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Bối cảnh:** Bảo mật container không dừng ở thiết kế image, scan CVE, SBOM, chữ ký, secrets hoặc registry. Khi các workload chạy, **đường kết nối giữa chúng** quyết định một container bị xâm nhập có thể dò quét, di chuyển ngang, kết nối dịch vụ dữ liệu hoặc đưa thông tin ra ngoài đến đâu. Bài này tập trung thiết kế và **kiểm chứng thực tế** phân đoạn mạng trên Docker và Kubernetes.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt network namespace, Docker bridge, Docker Compose network, Kubernetes namespace, Service và NetworkPolicy; biết mỗi cơ chế có và **không có** ranh giới bảo vệ gì.
2. Lập ma trận **nguồn → đích → protocol/port → lý do**, phân nhóm container theo phơi lộ, dữ liệu, đặc quyền, team và môi trường.
3. Dùng chiến lược **default deny, allow tối thiểu** cho cả chiều ingress và egress; giải thích đường đi East–West và North–South.
4. Hiểu chính xác Kubernetes NetworkPolicy: yêu cầu CNI thực thi, `podSelector`/`namespaceSelector`, AND/OR, chính sách cộng dồn, cách xử lý DNS và giới hạn hostNetwork/Service NAT.
5. Thực hành hai lab Docker/Kubernetes và một lab kiểm tra chính sách với kết quả **cho phép** và **từ chối** có thể giải thích được, không nhầm “dịch vụ chết” với “policy chặn”.
6. Đưa phân đoạn vào CI/GitOps, bảo vệ nhãn/role và quy trình quan sát, điều tra, ứng phó khi phát hiện lateral movement.

**Phạm vi:** Các ví dụ giả định Linux containers, Docker Engine/Compose và Kubernetes chạy CNI hỗ trợ chuẩn NetworkPolicy. Không áp dụng lab trên production hay sửa namespace người khác. NetworkPolicy Kubernetes chuẩn chủ yếu điều khiển lưu lượng mạng L3/L4: nó **không tự** thay thế mTLS, authN/authZ, WAF, quản trị secrets, seccomp hoặc kiểm tra nguồn gốc image.

## 1. Vì sao phân đoạn mạng quan trọng?

Một hệ thống có ba nhóm:

- **Front:** nhận yêu cầu bên ngoài, mức phơi lộ cao.
- **API/worker:** xử lý logic nghiệp vụ và gọi dữ liệu.
- **Data:** database, cache hoặc storage nhạy cảm, không có nhu cầu nhận request trực tiếp từ front.

Nếu mọi container cùng ở một mạng phẳng, lỗ hổng RCE trong frontend có thể cho kẻ tấn công cơ hội dò các địa chỉ nội bộ, thử cổng database, tiếp cận control plane hoặc lạm dụng endpoint quản trị. Kể cả khi mỗi image đã được ký và quét CVE, một thành phần vẫn có thể bị xâm nhập qua lỗ hổng mới, credential lộ hoặc ứng dụng sai quyền.

~~~mermaid
flowchart LR
    U["Client / Internet"] --> G["Gateway / Ingress"]
    subgraph F["Nhóm FRONT"]
      W["Frontend"]
    end
    subgraph A["Nhóm API"]
      P["API service"]
    end
    subgraph D["Nhóm DATA"]
      DB[("Database")]
    end
    G --> W
    W -->|"TCP 8080 ALLOW"| P
    P -->|"TCP 5432 ALLOW"| DB
    W -.->|"DENY kết nối trực tiếp"| DB
    DB -.->|"DENY ngoài nhu cầu"| U
~~~

**Mục đích đúng:** Mỗi workload chỉ được kết nối tới đích phục vụ nghiệp vụ, không phải chặn hết. Phân đoạn giúp giảm *blast radius* sau xâm nhập và hỗ trợ điều tra qua lưu lượng bất thường.

**Giới hạn:** Nếu frontend được phép gọi API và API không kiểm auth/authorization, kẻ tấn công ở frontend vẫn có thể lạm dụng chính đường đã được allow. Cần defense in depth.

## 2. Bắt đầu từ ma trận luồng, không bắt đầu từ YAML

| Nguồn | Đích | Giao thức/port (ví dụ) | Lý do | Quyết định |
| --- | --- | --- | --- | --- |
| Internet qua Gateway | Front | HTTPS 443 tại Gateway | Người dùng truy cập | ALLOW tại entry point được bảo vệ |
| Front | API | TCP 8080 | Gọi nghiệp vụ | ALLOW, kèm auth ứng dụng |
| Front | Data | TCP 5432 | Không cần trực tiếp | DENY |
| API | Data | TCP 5432 | Truy vấn database | ALLOW, TLS và DB credential tối thiểu |
| Pod | DNS nội bộ | UDP/TCP 53 | Phân giải tên Service | ALLOW đúng resolver thực tế |
| Data | Internet | Bất kỳ | Không có nhu cầu thông thường | DENY mặc định |
| App | Cloud metadata/host admin | Theo môi trường | Không thuộc flow nghiệp vụ | DENY hoặc bảo vệ riêng |
| Monitoring | Metrics endpoint | Port exporter được duyệt | Thu thập telemetry | ALLOW riêng theo scope |
| Batch job | API nội bộ | Port dịch vụ tương ứng | Xử lý tác vụ | ALLOW chỉ nếu thực sự cần |

**Các port chỉ có ý nghĩa minh họa.** Trong lab Kubernetes, “database” được **mô phỏng bằng HTTP trên TCP 8080**, không triển khai database thật hoặc secret thật.

### 2.1. Chọn nhóm theo rủi ro

Nên cân nhắc:

1. Phơi lộ: public, internal, batch, management plane.
2. Mức nhạy cảm: PII, thanh toán, signing keys, secrets hoặc chỉ dữ liệu công khai.
3. Quyền sau khai thác: Kubernetes service account, IAM, network egress, host mounts, quyền ghi dữ liệu.
4. Môi trường: dev/staging/prod và các chủ sở hữu độc lập.
5. Đường dữ liệu: API, webhook, queue, DNS, monitoring, backup, control plane và egress Internet.

Không mặc định tên namespace `payments` hay label `team=backend` là một ranh giới bảo mật. Cần rule enforcement và quyền sửa nhãn được quản trị.

### 2.2. East–West và North–South

- **North–South:** request từ bên ngoài qua Gateway/Ingress/LB tới Pod, hoặc egress Pod ra mạng bên ngoài.
- **East–West:** Pod/frontend gọi Pod/API, API gọi database, service mesh gọi control plane và traffic giữa các node/namespace.

Firewall biên tốt không đồng nghĩa East–West an toàn. Một tài khoản đã bị lộ có thể được sử dụng hoàn toàn trong cluster mà không đi qua Internet-facing firewall.

## 3. Docker: network namespace và ranh giới bridge

### 3.1. User-defined bridge dùng để làm gì?

Linux container thông thường có network namespace riêng, interface và routing table riêng. Docker bridge tạo mạng ảo để kết nối các container vào cùng một miền giao tiếp. Với user-defined bridge, các container cùng network có thể sử dụng Docker DNS theo tên để gọi nhau.

**Nhưng bridge membership không giới hạn chỉ một port:** Những container cùng user-defined bridge thường có thể kết nối các port service đang lắng nghe trên container khác, nếu không có firewall/chính sách bổ sung. Vì vậy tách các nhóm không cần giao tiếp vào network riêng.

| Chế độ Docker | Tác dụng | Cảnh báo |
| --- | --- | --- |
| Default `bridge` | Mạng mặc định khi không chọn network khác | Dễ gom workload không liên quan |
| User-defined bridge | DNS theo tên, quản lý thành viên từng mạng | Container cùng bridge có thể thấy nhiều port |
| `--network none` | Không có kết nối mạng bên ngoài network namespace | Dành cho job offline |
| `--network host` | Chia sẻ network namespace host trên Linux | Bỏ nhiều ranh giới mạng container |
| Compose `internal: true` | Hạn chế kết nối trực tiếp ra/vào bên ngoài network theo Docker | Không bảo vệ tuyệt đối khỏi host hoặc container có nhiều NIC |
| `-p HOST:CONTAINER` / `ports` | Publish port ra host | Bind rộng có thể phơi lộ dịch vụ |

Một API gắn cả front network và data network có thể trao đổi với cả frontend và database. Nó **không tự bật router IP** cho mọi packet giữa hai bridge, nhưng ứng dụng bên trong có thể chuyển tiếp dữ liệu. Nếu API bị xâm nhập, nó trở thành điểm di chuyển ngang thuận lợi.

### 3.2. Những nhầm lẫn nguy hiểm

- `EXPOSE 8080` trong Dockerfile là metadata, **không** mở port ra host và không phải firewall chặn các port khác.
- Compose `expose` không tương đương NetworkPolicy: container cùng mạng vẫn có thể gọi port khác khi service lắng nghe.
- `ports: ["8080:8080"]` có thể publish rộng nếu không bind host IP cụ thể; cần host firewall, TLS/reverse proxy và đánh giá engine.
- `internal: true` không thay thế tách quyền Docker daemon, host firewall, giới hạn egress ở tầng khác hoặc bảo vệ container đa-homed.
- Không mount Docker socket vào ứng dụng bình thường; quyền điều khiển Docker daemon có thể vượt qua hầu hết ranh giới container.

## 4. Kubernetes: namespace không phải firewall

Kubernetes Namespace giúp tổ chức tài nguyên, scope của nhiều API object và RBAC. **Pod ở hai namespace khác nhau thường vẫn kết nối mạng được với nhau** khi không có NetworkPolicy hoặc firewall khác hạn chế.

Kubernetes Service `type: ClusterIP` là địa chỉ truy cập/discovery nội bộ cluster, **không** tự chứng minh service chỉ được gọi bởi Pod cùng namespace hay request đã được xác thực.

### 4.1. NetworkPolicy là allow-list theo các Pod được chọn

NetworkPolicy chuẩn:

- Được tạo **trong một namespace**, chọn các Pod của namespace đó bằng `spec.podSelector`.
- Mô tả `Ingress` và/hoặc `Egress` được phép tới/từ Pod đã chọn.
- Không có thứ tự ưu tiên rule “explicit deny overrides allow” trong API NetworkPolicy cơ bản.
- Mỗi Pod có thể được chọn bởi nhiều policy; các allow rule được **hợp nhất (additive)**.
- Phải có **CNI hỗ trợ thực thi**; API server nhận policy không đồng nghĩa dataplane chặn packet.

### 4.2. Từ mặc định cho phép tới bị cô lập

Nếu không có policy chọn Pod cho một chiều traffic, chiều đó thường **mặc định được phép** (trong giới hạn hạ tầng/CNI). Khi có policy `Ingress` chọn Pod, ingress của Pod được cô lập và chỉ các kết nối match một trong các allow rule được chấp nhận. Tương tự với `Egress`.

**Khi cả nguồn và đích đều bị cô lập**, một kết nối chỉ thành công nếu **egress của nguồn** và **ingress của đích** đều cho phép. Đây là lý do chỉ viết policy cho database mà quên API egress có thể làm ứng dụng mất kết nối.

## 5. NetworkPolicy: nắm vững selector và default deny

### 5.1. Chặn cả ingress và egress theo mặc định

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-both
  namespace: example-zone
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
~~~

`podSelector: {}` chọn mọi Pod trong namespace `example-zone`. `ingress: []` và `egress: []` **không thêm rule allow nào**. Khi chưa có policy khác, kết quả là default deny. Nhưng một policy khác cho phép thì traffic match policy khác **vẫn đi được**.

Đặc biệt, `ingress: - {}` và `egress: - {}` là **mở rộng cho mọi nguồn/đích** theo loại đó, **không** giống mảng rỗng `[]`.

### 5.2. AND và OR của peer selectors

**AND: cả namespace lẫn Pod phải match trong cùng một peer.**

~~~yaml
from:
  - namespaceSelector:
      matchLabels:
        segment: front
    podSelector:
      matchLabels:
        role: web
~~~

**OR: hai peer riêng biệt** — mọi Pod trong namespace `segment=front` **hoặc** Pod có `role=web` ở namespace chứa NetworkPolicy:

~~~yaml
from:
  - namespaceSelector:
      matchLabels:
        segment: front
  - podSelector:
      matchLabels:
        role: web
~~~

Chỉ cần sai thụt lề có thể mở rộng quyền tới toàn bộ namespace, vì vậy cần review YAML đã được render và có negative test.

### 5.3. Bảng tham chiếu khi đọc rule

| Thành phần | Ý nghĩa | Rủi ro |
| --- | --- | --- |
| `spec.podSelector` | Chọn Pod mà policy áp dụng | Selector quá rộng hoặc sai label |
| `ingress[].from` | Chọn nguồn được phép | Dùng `namespaceSelector: {}` cho mọi namespace |
| `egress[].to` | Chọn đích được phép | Mở `0.0.0.0/0` trái nhu cầu |
| `ports[].port` | Port **đích** của kết nối | Nhầm với ephemeral source port |
| `ipBlock` | CIDR nguồn/đích, có thể có `except` | Phụ thuộc đường NAT và cách CNI enforce |
| `policyTypes` | Bật isolation ingress/egress | Chỉ bật Ingress nhưng nghĩ egress đã bị chặn |
| `podSelector: {}` | Chọn mọi Pod trong namespace policy | Một allow rule có thể áp vào nhiều Pod hơn dự kiến |

**Quan trọng về danh tính:** Role/segment label có giá trị kiểm soát chỉ khi người dùng và service account không được phép có thể tự đổi nhãn hoặc tạo Pod tự gán danh tính được tin. Phải bảo vệ label governance bằng RBAC và admission.

## 6. Giới hạn và kiểm soát bổ sung khi vận hành

### 6.1. DNS là một đường egress

Ứng dụng thường truy cập `api.namespace.svc.cluster.local`. Nếu bật default-deny egress mà quên DNS, ứng dụng có thể không resolve được tên dù đường IP tới API đã được cho phép.

DNS thường dùng UDP 53 và có thể dùng TCP 53. **Nhưng** resolver thực tế có thể là CoreDNS, NodeLocal DNSCache, sidecar DNS proxy hoặc một service khác. Trước khi viết allow, kiểm `/etc/resolv.conf`, Service/Pod DNS, nhãn và hành vi CNI. Đừng mở UDP/TCP 53 cho toàn Internet chỉ để “sửa” lỗi.

### 6.2. NetworkPolicy không xác thực ứng dụng

L3/L4 policy cho web→API port 8080 không quyết định ai được gọi endpoint `/admin`. Cần authN/authZ, mTLS với service identity, API gateway/service mesh authorization hoặc ứng dụng kiểm tra yêu cầu. mTLS giúp xác thực và mã hóa nếu cấu hình đúng, nhưng cũng không tự thay thế policy deny-by-default.

### 6.3. CNI, Service NAT và host traffic

- Pod traffic từ **node/kubelet**, một số đường hostNetwork, local host services và cách CNI xử lý traffic có thể có ngoại lệ so với hình dung policy thuần.
- Kubernetes `hostNetwork: true` làm Pod dùng network namespace host; hạn chế bằng Pod Security/admission và host firewall.
- Service ClusterIP, NodePort, LoadBalancer, ingress proxy và egress gateway có thể DNAT/SNAT; NetworkPolicy với `ipBlock` có thể khác nhau giữa các CNI/do thời điểm áp policy trước hoặc sau NAT.
- Cloud metadata endpoint, control-plane routes, node-local DNS, dual-stack IPv4/IPv6, multi-cluster và host firewall cần được đánh giá riêng.
- Cilium/Calico/Antrea có thể cung cấp CRD nâng cao cho L7, FQDN, global policy, logging; **không** coi các CRD đó là khả năng chung của NetworkPolicy chuẩn.

### 6.4. Policy phải được bảo vệ khỏi thay đổi trái phép

Một actor có quyền sửa NetworkPolicy, namespace labels, Pod labels hoặc CNI-level policy có thể mở đường mạng. Phân tách quyền quản trị, bật API audit, review GitOps, giới hạn `create/update pods` và không cho tenant tự gán label `segment=data`.

## 7. Lab A — Docker Compose: tách mạng front và data

**Mục tiêu:** Quan sát web cùng mạng với API, API cùng mạng với data, nhưng web không ở data network. Đây là lab **topology**, không phải cơ chế deny chi tiết theo port.

**Yêu cầu:** Docker Engine chạy Linux containers, Docker Compose v2, shell Bash/WSL, được phép pull image `busybox:1.36`. Chỉ thực hiện trên Docker daemon sandbox của bạn.

### Bước 1. Tạo thư mục và Compose file

~~~bash
mkdir -p "$HOME/seg-compose-lab"
cd "$HOME/seg-compose-lab"

# Không ghi đè compose.yaml có sẵn của đồng nghiệp.
cat > compose.yaml <<'YAML'
services:
  web:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    networks: [front]
  api:
    image: busybox:1.36
    command:
      - sh
      - -ec
      - |
        mkdir -p /tmp/site
        printf 'API_OK\n' > /tmp/site/index.html
        exec httpd -f -p 8080 -h /tmp/site
    networks: [front, data]
  db-demo:
    image: busybox:1.36
    command:
      - sh
      - -ec
      - |
        mkdir -p /tmp/site
        printf 'DATA_OK\n' > /tmp/site/index.html
        exec httpd -f -p 8080 -h /tmp/site
    networks: [data]

networks:
  front:
    internal: true
  data:
    internal: true
YAML

docker compose config
docker compose up -d
docker compose ps
~~~

`db-demo` là HTTP server **mô phỏng** database để không cần credential thật. File không có `ports` nên không publish các endpoint ra host. `internal: true` hạn kết nối ngoài mạng theo thiết kế Docker nhưng không bảo đảm mọi cách truy cập từ host hoặc qua API có hai giao diện đều bị chặn.

### Bước 2. Kiểm đường được phép

~~~bash
docker compose exec -T web \
  wget -q -T 3 -O - http://api:8080/

docker compose exec -T api \
  wget -q -T 3 -O - http://db-demo:8080/
~~~

**Kỳ vọng:** `API_OK` rồi `DATA_OK`. Nếu image hoặc environment thiếu BusyBox applet `httpd`/`wget`, kiểm `docker compose logs`; không publish database ra host để chữa lỗi bài test.

### Bước 3. Kiểm đường không được phép

~~~bash
if docker compose exec -T web \
  wget -q -T 3 -O - http://db-demo:8080/ \
  >/dev/null 2>&1; then
  echo "FAIL: web reached db directly" >&2
  exit 1
else
  echo "PASS: web cannot reach db-demo by service name"
fi

docker compose ps
docker network ls --filter label=com.docker.compose.network
~~~

**Giải thích:** web chỉ có membership của front bridge nên thường không có Docker DNS record của `db-demo`. Kiểm tra **bằng tên** thất bại còn có thể do DNS chứ chưa chứng minh IP routing bất khả; nếu yêu cầu ranh giới mạnh, đo thêm kết nối theo IP và host firewall trong môi trường được phép. Đây không phải thay thế đầy đủ cho microsegmentation.

### Bước 4. Dọn lab

~~~bash
# Chỉ từ thư mục của bài lab, trên Docker daemon được phép.
docker compose down
~~~

Không dùng `docker system prune` hoặc `docker network prune` làm ảnh hưởng container khác. Trong production còn phải cân nhắc non-root, read-only rootfs, hạn capabilities, image digest, TLS và quyền Docker daemon.

## 8. Lab B — Kubernetes: ba nhóm front, API và data

**Mục tiêu:** Chứng minh thay đổi từ mạng phẳng sang default deny, sau đó mở đúng hai luồng `front/web → api/api` và `api/api → data/db-demo`, đồng thời từ chối `front/web → data/db-demo` và `front/observer → api/api`.

**Yêu cầu:** Cluster **sandbox** có CNI thực thi NetworkPolicy, `kubectl`, quyền tạo ba namespace, Pod và NetworkPolicy. Nếu không có quyền tạo namespace, chỉ nhờ quản trị viên cấp namespace test đã xác nhận thuộc sở hữu nhóm bạn; không sửa namespace đang phục vụ production. Không sử dụng database hoặc secret thật.

### Bước 1. Kiểm tra cluster và tạo namespace lab

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces

# Chỉ chạy bước tiếp nếu context là cluster sandbox được cho phép.
mkdir -p "$HOME/seg-k8s-lab"
cd "$HOME/seg-k8s-lab"

cat > namespaces.yaml <<'YAML'
apiVersion: v1
kind: Namespace
metadata:
  name: seg-lab-front
  labels:
    owner: seg-network-lab
    segment: front
---
apiVersion: v1
kind: Namespace
metadata:
  name: seg-lab-api
  labels:
    owner: seg-network-lab
    segment: api
---
apiVersion: v1
kind: Namespace
metadata:
  name: seg-lab-data
  labels:
    owner: seg-network-lab
    segment: data
YAML

kubectl apply --dry-run=client -f namespaces.yaml
kubectl apply -f namespaces.yaml
kubectl get namespaces -l owner=seg-network-lab --show-labels
~~~

**Ngữ nghĩa:** `segment` sẽ được chọn bởi NetworkPolicy. Nhãn này là ví dụ; production cần tách quyền cập nhật namespace labels khỏi quyền deploy thông thường. Dừng nếu bất kỳ namespace trên đã tồn tại và chứa tài nguyên không thuộc bài lab.

### Bước 2. Tạo bốn Pod không có bí mật

Hai Pod `api` và `db-demo` sử dụng HTTP server BusyBox trả chuỗi cố định trên TCP 8080, không chạy database thật. `web` và `observer` chỉ tạo lưu lượng kiểm thử.

~~~bash
cat > pods.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: web
  namespace: seg-lab-front
  labels:
    role: web
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: observer
  namespace: seg-lab-front
  labels:
    role: observer
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: api
  namespace: seg-lab-api
  labels:
    role: api
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-ec"]
      args:
        - |
          printf 'API_OK\n' > /tmp/index.html
          exec httpd -f -p 8080 -h /tmp
      ports:
        - containerPort: 8080
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: temp
          mountPath: /tmp
  volumes:
    - name: temp
      emptyDir:
        medium: Memory
        sizeLimit: 8Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: db-demo
  namespace: seg-lab-data
  labels:
    role: db
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-ec"]
      args:
        - |
          printf 'DATA_OK\n' > /tmp/index.html
          exec httpd -f -p 8080 -h /tmp
      ports:
        - containerPort: 8080
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: temp
          mountPath: /tmp
  volumes:
    - name: temp
      emptyDir:
        medium: Memory
        sizeLimit: 8Mi
YAML

kubectl apply -f pods.yaml
kubectl wait -n seg-lab-front --for=condition=Ready pod/web --timeout=120s
kubectl wait -n seg-lab-front --for=condition=Ready pod/observer --timeout=120s
kubectl wait -n seg-lab-api --for=condition=Ready pod/api --timeout=120s
kubectl wait -n seg-lab-data --for=condition=Ready pod/db-demo --timeout=120s
~~~

**Lưu ý:** `busybox:1.36` là tag dùng cho lab; release thật cần image đã scan/ký theo digest. Nếu cluster cấm tag chưa pin, dùng digest đã được quản trị viên duyệt, **không** tắt admission. `emptyDir` trong server cho phép tạo `index.html` mà vẫn giữ root filesystem read-only; cấu hình `fsGroup` cần được hỗ trợ phù hợp bởi runtime.

### Bước 3. Baseline trước khi áp policy

~~~bash
API_IP="$(kubectl get pod -n seg-lab-api api \
  -o jsonpath='{.status.podIP}')"
DATA_IP="$(kubectl get pod -n seg-lab-data db-demo \
  -o jsonpath='{.status.podIP}')"

test -n "$API_IP" && test -n "$DATA_IP"
printf 'API_IP=%s DATA_IP=%s\n' "$API_IP" "$DATA_IP"

# CNI thông thường chưa có policy sẽ cho phép cả bốn luồng.
kubectl exec -n seg-lab-front web -- \
  wget -q -T 3 -O - "http://$API_IP:8080/"
kubectl exec -n seg-lab-front web -- \
  wget -q -T 3 -O - "http://$DATA_IP:8080/"
kubectl exec -n seg-lab-front observer -- \
  wget -q -T 3 -O - "http://$API_IP:8080/"
kubectl exec -n seg-lab-api api -- \
  wget -q -T 3 -O - "http://$DATA_IP:8080/"
~~~

**Kết quả mong đợi:** Các request tới API trả `API_OK`, tới data trả `DATA_OK`. Nếu đã fail **trước khi đặt policy**, không được báo “NetworkPolicy chặn thành công”; hãy điều tra network plugin, firewall từ trước, Pod readiness, ứng dụng listen và quyền `exec`. Dùng Pod IP để tách vấn đề DNS khỏi vấn đề network policy trong lab.

### Bước 4. Default deny ba namespace và mở đúng hai đường

~~~bash
cat > policies.yaml <<'YAML'
# FRONT: deny inbound/outbound của toàn bộ Pod.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-both
  namespace: seg-lab-front
spec:
  podSelector: {}
  policyTypes: [Ingress, Egress]
  ingress: []
  egress: []
---
# API: deny inbound/outbound.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-both
  namespace: seg-lab-api
spec:
  podSelector: {}
  policyTypes: [Ingress, Egress]
  ingress: []
  egress: []
---
# DATA: deny inbound/outbound.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-both
  namespace: seg-lab-data
spec:
  podSelector: {}
  policyTypes: [Ingress, Egress]
  ingress: []
  egress: []
---
# web được gọi api/role=api trên TCP 8080.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: web-to-api-egress
  namespace: seg-lab-front
spec:
  podSelector:
    matchLabels:
      role: web
  policyTypes: [Egress]
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              segment: api
          podSelector:
            matchLabels:
              role: api
      ports:
        - protocol: TCP
          port: 8080
---
# api chỉ nhận từ front/role=web.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-from-web-ingress
  namespace: seg-lab-api
spec:
  podSelector:
    matchLabels:
      role: api
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              segment: front
          podSelector:
            matchLabels:
              role: web
      ports:
        - protocol: TCP
          port: 8080
---
# api được gọi data/role=db trên TCP 8080.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-to-data-egress
  namespace: seg-lab-api
spec:
  podSelector:
    matchLabels:
      role: api
  policyTypes: [Egress]
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              segment: data
          podSelector:
            matchLabels:
              role: db
      ports:
        - protocol: TCP
          port: 8080
---
# data chỉ nhận từ api/role=api.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: data-from-api-ingress
  namespace: seg-lab-data
spec:
  podSelector:
    matchLabels:
      role: db
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              segment: api
          podSelector:
            matchLabels:
              role: api
      ports:
        - protocol: TCP
          port: 8080
YAML

kubectl apply --dry-run=client -f policies.yaml
kubectl apply -f policies.yaml
~~~

Bảy chính sách gồm **ba default-deny và bốn allow**. Không có rule cho `observer`, `web → data` hoặc data egress. Trong một số CNI, việc cập nhật dataplane không tức thì; kiểm cả policy, logs và kết nối sau khi trạng thái đã hội tụ.

### Bước 5. Kiểm thử dương tính: hai đường nghiệp vụ vẫn chạy

~~~bash
kubectl exec -n seg-lab-front web -- \
  wget -q -T 3 -O - "http://$API_IP:8080/"

kubectl exec -n seg-lab-api api -- \
  wget -q -T 3 -O - "http://$DATA_IP:8080/"
~~~

**Kỳ vọng:** `API_OK` và `DATA_OK`. Nếu các đường hợp lệ không chạy, chưa đủ điều kiện đánh giá security PASS; kiểm `from/to`, cả hai policy ingress/egress, port, labels, Pod health và CNI logs.

### Bước 6. Kiểm thử âm tính: hai đường ngoài chính sách bị từ chối

~~~bash
if kubectl exec -n seg-lab-front web -- \
  wget -q -T 3 -O - "http://$DATA_IP:8080/" \
  >/dev/null 2>&1; then
  echo "FAIL: frontend reached data directly" >&2
  exit 1
else
  echo "PASS: frontend cannot reach data directly"
fi

if kubectl exec -n seg-lab-front observer -- \
  wget -q -T 3 -O - "http://$API_IP:8080/" \
  >/dev/null 2>&1; then
  echo "FAIL: unapproved Pod reached API" >&2
  exit 1
else
  echo "PASS: unapproved Pod cannot reach API"
fi
~~~

**Kết quả mong đợi:**

| Source | Destination | Trước policy | Sau policy |
| --- | --- | --- | --- |
| `front/web` | `api/api:8080` | ALLOW | **ALLOW** |
| `api/api` | `data/db-demo:8080` | ALLOW | **ALLOW** |
| `front/web` | `data/db-demo:8080` | ALLOW | **DENY** |
| `front/observer` | `api/api:8080` | ALLOW | **DENY** |

Một lỗi timeout cũng có thể đến từ Pod chết hoặc routing lỗi. Kết luận **deny do policy** phải kết hợp baseline đã chạy, positive controls đang chạy, đúng selector/labels và dấu vết CNI drops nếu plugin hỗ trợ.

### Bước 7. Kiểm policy và dọn sandbox

~~~bash
kubectl get networkpolicy -n seg-lab-front
kubectl get networkpolicy -n seg-lab-api
kubectl get networkpolicy -n seg-lab-data

# Chỉ xóa tài nguyên do chính bài lab tạo.
kubectl delete -f policies.yaml
kubectl delete -f pods.yaml

# Chỉ xóa namespace nếu chắc chắn dành riêng cho lab
# và không có tài nguyên đồng nghiệp/khác.
kubectl delete -f namespaces.yaml
~~~

Không dùng `kubectl delete networkpolicy --all -A`. Việc dọn policy trước Pod sẽ tạm mở lại network trong sandbox; ở hệ thống thực, không làm vậy khi chưa xác nhận tác động.

## 9. Lab C — DNS, phân tích selector và kiểm tra policy quá rộng

**Mục tiêu:** Khắc phục kết nối hợp lệ do DNS bị chặn mà không mở egress toàn bộ Internet; phát hiện lỗi `AND → OR` và policy mở rộng ngoài ý muốn.

### 9.1. Xác định DNS resolver thực

Trong Lab B dùng Pod IP để không bị lệ thuộc DNS. Đối với ứng dụng dùng tên `api.seg-lab-api.svc.cluster.local`, cần kiểm:

~~~bash
kubectl get service -n kube-system
kubectl get pods -n kube-system --show-labels

# Chỉ khi Pod demo còn tồn tại:
kubectl exec -n seg-lab-front web -- cat /etc/resolv.conf
~~~

Nếu DNS chạy qua CoreDNS Pod trong `kube-system` có label `k8s-app=kube-dns`, ví dụ chính sách **phải được hiệu chỉnh sau khi kiểm thực tế**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-coredns
  namespace: seg-lab-front
spec:
  podSelector: {}
  policyTypes: [Egress]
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
~~~

**Không áp nguyên xi nếu cluster có NodeLocal DNSCache**, DNS proxy hostNetwork hoặc nhãn khác. Route tới DNS server Service IP có thể chịu tác động NAT/CNI; xác minh resolver, policy enforcement và request DNS thật, rồi tạo policy cho từng namespace cần DNS. Không mở `0.0.0.0/0:53` chỉ để hết lỗi.

### 9.2. Audit các NetworkPolicy hiện có

~~~bash
# Read-only, cần quyền list NetworkPolicy trong phạm vi được phép.
kubectl get networkpolicies -A -o json |
  jq -r '
    .items[] |
    [
      .metadata.namespace,
      .metadata.name,
      ((.spec.policyTypes // []) | join(",")),
      ((.spec.podSelector.matchLabels // {}) | tostring)
    ] | @tsv
  '

kubectl get networkpolicy -n seg-lab-api -o yaml
~~~

Tìm các dấu hiệu `ingress: - {}`, `egress: - {}`, peer `namespaceSelector: {}`, `ipBlock 0.0.0.0/0`, policies allow chọn tất cả Pod hoặc selectors đã thay đổi.

### 9.3. Bốn phép suy luận cần nắm

1. Nếu một policy mới cho mọi Pod `role=web` **egress mọi nơi**, default deny egress cũ còn chặn không? **Không** — NetworkPolicy là allow-list cộng dồn, policy mới mở đường nó cho phép.
2. Nếu thay peer AND thành hai peers riêng, điều gì xảy ra? **OR** có thể cho mọi Pod trong namespace front thay vì riêng `role=web`.
3. Nếu observer sửa được nhãn thành `role=web`, có nguy cơ truy cập API không? **Có**, vì policy dựa trên labels; phải quản lý nhãn bằng RBAC/admission.
4. Nếu xóa default deny của namespace data nhưng vẫn giữ ingress policy chọn `role=db`, DB có bị mở inbound không? **Không tự động**, vì ingress policy còn chọn DB. Tuy nhiên Pod khác không được policy chọn sẽ có thể mở trở lại; egress của DB cũng có thể mở nếu không có egress policy chọn nó.

**Tiêu chí PASS:** Nhận ra policy quá rộng, dùng đúng selector AND/OR, biết chọn DNS resolver theo hạ tầng thay vì chép mẫu, và hiểu vì sao policy vẫn phải được thực thi trên dataplane.

## 10. Quan sát và chẩn đoán lưu lượng thật

### 10.1. Những bằng chứng cần thu thập

| Câu hỏi | Nguồn bằng chứng | Giới hạn |
| --- | --- | --- |
| Pod nào chạy ở IP đó? | `kubectl get pods -o wide`, metadata, node | Pod IP thay đổi theo rollout |
| Namespace/Pod thuộc nhóm nào? | Labels, RBAC và admission logs | Labels có thể bị actor có quyền cao sửa |
| Rule nào chọn Pod? | `kubectl describe networkpolicy`, GitOps manifests | API object không tự chứng minh dataplane |
| Packet được allow hay drop? | CNI flow logs, Hubble/Calico/Antrea observability | Không phải CNI nào cũng có cùng log chi tiết |
| Request ứng dụng hợp lệ không? | Access log, auth/authorization audit, mTLS identity | L3/L4 policy không thấy nội dung nghiệp vụ |
| DNS/Service có biến đổi luồng? | DNS logs, Endpoints/EndpointSlice, LB/gateway, CNI docs | NAT và resolver có đặc tính triển khai riêng |
| Có lateral movement không? | Runtime/eBPF/EDR, DNS, process/network và SIEM | Không có cảnh báo không chứng minh an toàn |

### 10.2. Các lệnh quan sát an toàn

~~~bash
kubectl get pods -A -o wide
kubectl get namespaces --show-labels
kubectl get networkpolicy -A
kubectl describe networkpolicy -n seg-lab-api api-from-web-ingress
kubectl get pod -n seg-lab-api api \
  -o jsonpath='{.status.podIP}{"\n"}'
~~~

Các lệnh này chỉ đọc. Tổ chức nên giới hạn scope/RBAC và tránh xuất thông tin IP, namespace nhạy cảm vào log/chat công khai.

### 10.3. Quy trình xử lý timeout mà không phá policy

1. Xác định **source Pod/namespace, đích Pod/namespace/IP, protocol, port**, thời điểm và đường đi thật.
2. Kiểm Pod Ready, service đang lắng nghe, container logs và thử localhost/positive control.
3. Kiểm nhãn/selector Pod và namespace; phân tích đúng AND/OR.
4. Kiểm **cả source egress và destination ingress** nếu đều có isolation.
5. Kiểm DNS, Service endpoints, NAT, ingress controller, hostNetwork/node-local traffic.
6. Đối chiếu CNI flow logs hoặc công cụ trace được phép; xác minh policy hiện hành đã reconcile.
7. Chỉ thêm rule **tối thiểu** cho luồng cần thiết và chạy lại positive/negative tests.

Không chữa timeout bằng `egress: - {}`, xóa toàn bộ default deny, chuyển Pod sang hostNetwork hay privileged để “xử lý nhanh”.

## 11. Tích hợp network segmentation vào CI/CD và GitOps

~~~mermaid
flowchart LR
    M["Threat model<br/>flow matrix"] --> Y["YAML NetworkPolicy<br/>trong Git"]
    Y --> L["Schema + security review<br/>AND/OR, labels, ports"]
    L --> T["CNI sandbox tests<br/>ALLOW + DENY"]
    T --> A["AppSec / SRE approval"]
    A --> D["GitOps rollout<br/>theo nhóm"]
    D --> O["Flow logs & alerts<br/>SLO monitoring"]
    O --> R["Review khi đổi<br/>workload/CNI/traffic"]
~~~

### 11.1. Các quy tắc CI nên thực hiện

- Namespace workload có chính sách phân đoạn và default deny được thiết kế; liệt kê ngoại lệ có chủ sở hữu.
- Không có `namespaceSelector: {}`, `ipBlock: 0.0.0.0/0` hay allow-all không được phê duyệt.
- `podSelector` và `namespaceSelector` chọn đúng nhãn do tổ chức quản trị, không phải nhãn người dùng tùy ý tự khai.
- Rule allow ghi rõ nguồn, đích, protocol/port, mục đích và chu kỳ đánh giá.
- CI test cả **đường phải thành công** và **đường phải thất bại**, không chỉ `kubectl apply --dry-run`.
- Kiểm đường DNS, metrics, ingress gateway, control plane và health checks trên CNI/version thực sự dùng.
- Khi image thay đổi digest, platform, sidecar hoặc luồng nghiệp vụ, kiểm lại ma trận kết nối.
- Không cho release bot có quyền sửa toàn bộ policy/namespace labels nếu chỉ cần deploy workload.

### 11.2. Rollout có kiểm soát

1. Lập inventory và lưu các traffic hợp lệ; không tự động cho phép toàn bộ traffic đã từng quan sát vì có thể gồm truy cập sai/độc hại.
2. Viết policies sandbox, thử allow/deny và đo latency, retry, DNS, SLO.
3. Triển khai từng namespace/nhóm, có owner và rollback plan.
4. Theo dõi drops, exceptions, service availability và audit policy changes.
5. Xóa rule không còn dùng; đánh giá lại sau khi thay CNI, hạ tầng cloud, service mesh và authentication.

**Lưu ý:** Chuẩn NetworkPolicy **không có audit-only mode phổ quát**. Một số CNI hỗ trợ observe/audit bằng CRD riêng, nhưng không được viết `audit: true` trong API NetworkPolicy chuẩn rồi tuyên bố đã có enforcement.

## 12. Các ngoại lệ kỹ thuật cần kiểm riêng

### 12.1. ClusterIP/NodePort/LoadBalancer và Service NAT

Khi client truy cập `api.svc.cluster.local`, traffic có thể qua Service ClusterIP và được DNAT về Pod. NetworkPolicy với `ipBlock` có thể tương tác khác nhau với NAT tùy CNI/dataplane. Với lưu lượng **Pod-to-Pod nội bộ**, ưu tiên selectors theo Pod/namespace thay vì hard-code ClusterIP CIDR nếu phù hợp, và thử trên cluster thật.

### 12.2. External FQDN egress

Kubernetes NetworkPolicy chuẩn không biểu đạt allow `api.vendor.example` theo FQDN một cách tự động. `ipBlock` là CIDR; domain có thể đổi IP hoặc dùng CDN. Khi cần domain-level controls, dùng egress proxy/gateway hoặc tính năng riêng của CNI/service mesh, kiểm DNS và TLS.

### 12.3. Gateway, service mesh và sidecar

Ingress/Gateway controller có Pod/namespace/port riêng. Policy backend phải allow đúng gateway identity và đường đến Pod; nếu LB/Node làm thay IP, cần hiểu CNI trước khi cho phép CIDR. Service mesh có sidecar và control-plane connections cần được kê khai, không chỉ cổng ứng dụng.

### 12.4. Dual-stack, host và multi-cluster

Nếu cluster chạy IPv4+IPv6, phải kiểm hai họ địa chỉ. HostNetwork, host ports, node-local services, cloud metadata, egress NAT, CNI overlay và multi-cluster routing có thể yêu cầu policy bổ sung ngoài NetworkPolicy chuẩn. Một policy đúng theo YAML nhưng thiếu host firewall vẫn có thể để lại đường vòng.

## 13. Ứng phó sự cố khi phát hiện di chuyển ngang

**Tình huống:** Runtime sensor ghi nhận frontend thử kết nối hàng loạt Pod data không nằm trong ma trận.

1. **Triage:** xác minh đây là health check/load test được phép hay hành vi dò quét. Lưu image digest, Pod, namespace, process, đích và thời điểm.
2. **Bảo toàn chứng cứ:** API audit, NetworkPolicy events, CNI flows, DNS logs, runtime/EDR telemetry, registry/release records. Đừng xóa dữ liệu hoặc Pod trước khi thực hiện quy trình forensic phù hợp.
3. **Khoanh vùng đường đi:** có policy mở tất cả, nhãn bị giả mạo, hostNetwork/hostPath, quyền CNI bị lạm dụng hay đường ngoài cluster không?
4. **Giảm phơi lộ:** cô lập workload, revoke/rotate secrets hoặc giảm IAM theo incident policy và đánh giá ảnh hưởng tới dịch vụ.
5. **Kiểm chứng:** chạy lại các negative tests, giữ positive controls, xem CNI drops và đường API→data vẫn hoạt động nếu được phép.
6. **Đánh giá tác động:** điều tra credential/data access, quyền service account, persistence, egress bên ngoài và khả năng ảnh hưởng node/host.
7. **Khôi phục:** deploy artifact đáng tin theo digest, vá ứng dụng/CVE, cập nhật RBAC, admission và policies được review; lưu nguyên nhân gốc và thực hiện diễn tập.

NetworkPolicy không tự xóa persistence trên host, không thu hồi credential đã lộ và không ngăn mọi lạm dụng API trên port được allow. Phải phối hợp với ứng phó sự cố container, secrets và application security.

## 14. Checklist kiểm tra phân đoạn mạng trước release

| Mục | Câu hỏi | Minh chứng PASS |
| --- | --- | --- |
| Threat model | Nhóm trust và đường đi đã có owner? | Flow matrix được phê duyệt |
| Default deny | Ingress/egress đã bị isolate cho các Pod cần bảo vệ? | Policy selectors và CNI tests |
| CNI | Plugin thực thi NetworkPolicy không? | Tài liệu CNI + negative connection test |
| Selectors | Có dùng AND/OR đúng? | Review YAML render + case test |
| Label ownership | Ai tạo/sửa `role` và `segment`? | RBAC/admission được kiểm |
| Ingress | Chỉ entry point/người gọi hợp lệ được vào? | Positive/negative tests |
| Egress | Front không đi thẳng data/external trái nhu cầu? | Traffic test + flow logs |
| DNS | Resolver, UDP/TCP 53 được allow đúng scope? | DNS query test, policy logs |
| Service/NAT | Route qua Gateway/Service không bypass policy? | Test trên đường thực tế |
| Host/node | HostNetwork, privileged và node metadata bị hạn chế? | Pod Security/host controls |
| App identity | mTLS/authZ bảo vệ cả traffic đã allow? | Auth/security test |
| Image | Artifact đã scan/SBOM/ký, triển khai theo digest? | Release gate report |
| Availability | Policy không làm hỏng luồng hợp lệ hoặc SLO? | Integration/canary metrics |
| Incident | Có runbook điều tra lateral movement? | Playbook và diễn tập |
| Continuous review | Có cảnh báo policy/labels change, CNI upgrade? | GitOps/audit và owner |

**Đạt bài khi:** Giải thích và chứng minh được front chỉ gọi API, API gọi data, front không gọi data; phân biệt Docker topology với Kubernetes policy; kiểm ingress/egress, selector AND/OR và xác nhận thực thi trên CNI thật.

## 15. Câu hỏi tự đánh giá

**Câu 1.** Chia frontend và database thành hai Kubernetes namespace có tự ngăn truy cập không?

**Câu 2.** `kubectl apply -f policy.yaml` thành công đã chứng minh packet bị chặn chưa?

**Câu 3.** Vì sao nguồn cần allow egress và đích cần allow ingress khi cả hai đều isolated?

**Câu 4.** Hai selector cùng một phần tử `from` khác gì hai phần tử riêng?

**Câu 5.** Có policy default deny và thêm policy allow-all egress cho cùng Pod, traffic nào được chấp nhận?

**Câu 6.** Vì sao Docker `EXPOSE 5432` không tạo microsegmentation?

**Câu 7.** API gắn cả front network và data network trong Compose có rủi ro gì?

**Câu 8.** Khi default deny làm mất DNS, nên mở UDP 53 tới Internet ngay không?

**Câu 9.** Một Pod tự gắn `role=api`, liệu có thể lọt vào NetworkPolicy không?

**Câu 10.** Tại sao `ipBlock` với ClusterIP có thể hoạt động khác nhau theo CNI?

**Câu 11.** Một policy chỉ có `Egress`, không có policy `Ingress` chọn Pod. Inbound có mặc định bị chặn không?

**Câu 12.** Có thể dùng NetworkPolicy chuẩn để chỉ cho phép HTTP GET `/health` nhưng chặn `/admin` không?

### Đáp án gợi ý

1. **Không.** Namespace là phạm vi tổ chức/RBAC, không phải firewall mặc định.
2. **Chưa.** Cần CNI thực thi và negative/positive connectivity tests.
3. Vì NetworkPolicy cô lập từng chiều; cả hai phía phải cho phép luồng kết nối tương ứng.
4. Cùng peer là **AND**; hai peer là **OR**, có thể mở rộng đối tượng được phép.
5. Allow-all egress mới làm Pod có thể gửi tới các đích mà policy đó cho phép; default deny không override allow.
6. `EXPOSE` chỉ là metadata; phân đoạn phải ở network membership/policy/firewall.
7. API có thể truy cập cả hai mạng, trở thành cầu nối ứng dụng và tăng blast radius nếu bị chiếm.
8. **Không.** Tìm resolver thật, policy đúng DNS Pods/NodeLocal theo CNI, và giới hạn UDP/TCP 53 đúng scope.
9. **Có thể.** Vì selector dùng labels, cần RBAC/admission kiểm soát quyền thay nhãn.
10. DNAT/SNAT và thời điểm enforce khác nhau; cần test đường app thật.
11. **Không.** Nếu không có policy Ingress chọn Pod, ingress không bị cô lập theo loại đó.
12. **Không trực tiếp.** Cần L7 gateway/service mesh authorization hoặc logic auth của ứng dụng.

## 16. Tài liệu tham khảo

- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): isolation, ingress/egress, additive policies, selectors và hạn chế.
- [Kubernetes — Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/): tổ chức tài nguyên và nhãn.
- [Kubernetes — Services](https://kubernetes.io/docs/concepts/services-networking/service/): ClusterIP, Service routing và kết nối tới Pod.
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/): DNS resolution trong cluster.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): hostNetwork, privileged và kiểm soát Pod.
- [Docker — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): user-defined bridge và cách các container giao tiếp.
- [Docker — Networking overview](https://docs.docker.com/engine/network/): network modes và publishing.
- [Docker Compose — Networking](https://docs.docker.com/compose/how-tos/networking/): Compose service DNS, mạng và membership.
- [Docker Compose — Networks reference](https://docs.docker.com/reference/compose-file/networks/): khai báo `internal` và mạng riêng.
- [Cilium — Security Policy](https://docs.cilium.io/en/stable/security/policy/): các khả năng CNI nâng cao và cơ chế quan sát.
- [Calico — Kubernetes NetworkPolicy](https://docs.tigera.io/calico/latest/network-policy/get-started/kubernetes-policy/kubernetes-network-policy): triển khai NetworkPolicy với Calico.

**Điểm cốt lõi:** Phân đoạn mạng giữa các nhóm container phải dựa trên **ma trận luồng tin cậy**, không chỉ tên namespace hoặc số lượng Docker bridge. Đặt **default deny**, mở đúng đường nghiệp vụ, bảo vệ cả **ingress và egress**, quản lý labels/permissions, rồi kiểm tra **ALLOW và DENY trên dataplane thật**. Kết hợp với image đã kiểm tra, least privilege, secrets, auth ứng dụng và giám sát runtime để hạn chế lateral movement sau khi một container bị xâm nhập.

