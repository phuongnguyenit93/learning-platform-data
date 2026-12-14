# Kiểm soát lưu lượng đi vào và đi ra

Một container có thể chạy từ image đã quét lỗ hổng, có SBOM và chữ ký hợp lệ nhưng vẫn là điểm xâm nhập nếu **dịch vụ của nó được mở ra quá rộng** hoặc **tiến trình bên trong có thể tự do kết nối ra ngoài**. Ví dụ: API nội bộ lộ qua port được publish ra mọi interface của node; một Pod bị khai thác gửi dữ liệu sang endpoint bên ngoài; hoặc ứng dụng ở namespace thử nghiệm có thể truy cập database của hệ thống khác vì không có chính sách cô lập mạng.

Trong mô-đun **DEVSECOPS_CONTAINER_SECURITY**, bảo mật container đi xuyên suốt quá trình **build → phân phối → chạy workload**: thiết kế image, quét lỗ hổng, SBOM, bảo vệ registry, Linux privileges, secrets, chính sách Pod/Kubernetes, quan sát runtime và ứng phó sự cố. Bài thuộc chương **Mạng container** này tập trung vào việc thiết kế, triển khai và **kiểm chứng thực tế** hai hướng lưu lượng:

- **Ingress (đi vào):** ai được phép khởi tạo kết nối tới container/Pod, qua cổng và giao thức nào?
- **Egress (đi ra):** container/Pod được phép chủ động kết nối tới dịch vụ nào, trên mạng nội bộ hoặc Internet?

Mục tiêu là xây dựng chính sách **mặc định từ chối, cấp phép theo nhu cầu**, kết hợp kiểm soát L3/L4 với xác thực ứng dụng, TLS, DNS, chính sách runtime và khả năng giám sát. Chính sách chỉ được coi là hoạt động khi có **bài kiểm thử cả đường được phép lẫn đường bị chặn**.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Vẽ luồng ingress/egress từ client qua Load Balancer/Ingress/Service tới Pod và từ Pod tới database, DNS, API bên ngoài.
2. Phân biệt Docker port publishing, host firewall, bridge network, Kubernetes Service và NetworkPolicy.
3. Giải thích cơ chế **cộng gộp** của Kubernetes NetworkPolicy; thiết kế default-deny ingress/egress và allowlist tối thiểu.
4. Viết NetworkPolicy theo Pod/namespace label, protocol, port, CIDR; hiểu giới hạn đối với FQDN, DNS, NAT và host networking.
5. Thực hiện lab chứng minh kết nối bị từ chối sau default-deny, được phép sau khi thêm policy chính xác và vẫn bị chặn với nguồn không được cấp quyền.
6. Xây dựng checklist giám sát, xử lý sự cố và kiểm chứng bảo mật mạng khi triển khai container.

## 1. Mô hình đe dọa: bảo vệ hai chiều lưu lượng

Một hệ thống ví dụ gồm web frontend, API backend, database và dịch vụ cập nhật bên ngoài:

```mermaid
flowchart LR
    U["Người dùng Internet"] --> G["Gateway / Ingress / LB"]
    G --> F["frontend Pod"]
    F --> A["api Pod"]
    A --> D["database"]
    A --> DNS["DNS resolver"]
    A --> X["API đối tác / Internet"]
    T["Pod bị xâm nhập"] -. "Lateral movement" .-> D
    T -. "Data exfiltration" .-> Y["Endpoint không được phép"]
```

Không phải mọi mũi tên trong sơ đồ đều nên được cho phép. Mỗi đường giao tiếp cần có **nguồn, đích, chiều khởi tạo, giao thức/cổng, định danh và lý do nghiệp vụ**.

| Luồng | Ví dụ cần thiết | Nguy cơ nếu mở rộng quá mức | Ràng buộc điển hình |
| --- | --- | --- | --- |
| Ingress Internet → frontend | HTTPS đến gateway công khai | Lộ cổng quản trị hoặc backend | Chỉ expose gateway, TLS, auth/WAF/rate-limit theo yêu cầu |
| Ingress frontend → API | TCP 8080 từ Pod `app=frontend` | Pod bất kỳ trong cluster gọi API | Chỉ cho phép Pod/namespace nguồn được tin cậy |
| Ingress API → database | TCP 5432 từ Pod `app=api` | Di chuyển ngang và truy vấn trái phép | Database chỉ cho phép workload ứng dụng cụ thể |
| Egress API → DNS | UDP/TCP 53 đến DNS đã chỉ định | Phân giải tùy ý, DNS tunneling | Chỉ resolver được quản trị; kết hợp DNS logging |
| Egress API → đối tác | HTTPS 443 tới dịch vụ đối tác | Rò dữ liệu ra endpoint lạ | Egress gateway/proxy, firewall/ACL, xác thực TLS |
| Egress workload → metadata/node | Địa chỉ link-local hoặc API node | Lộ credential hoặc thông tin node | Mặc định chặn, bảo vệ metadata endpoint và node services |

**Ingress** kiểm soát việc ai có thể vào ứng dụng; **egress** hạn chế những gì ứng dụng có thể làm sau khi bị khai thác. Chặn ingress không ngăn một dependency độc hại bên trong Pod mở kết nối outbound. Ngược lại, chỉ kiểm soát egress không ngăn dịch vụ nội bộ bị gọi trái phép.

### Các nguyên tắc thiết kế

1. **Least privilege:** không dùng quy tắc `allow all` chỉ để giải quyết sự cố kết nối.
2. **Defense in depth:** NetworkPolicy/host firewall là một lớp; ứng dụng vẫn cần xác thực, phân quyền, TLS/mTLS và kiểm soát secret.
3. **Default deny + allowlist:** định nghĩa chính xác những luồng cần thiết trước khi mở kết nối.
4. **Xác thực và kiểm chứng:** phân biệt “được routing tới” với “được xác thực để sử dụng dịch vụ”; thử từ nguồn đúng và nguồn sai.
5. **Quan sát liên tục:** log/flow records được phân quyền và lọc dữ liệu nhạy cảm; cảnh báo drift giữa chính sách và lưu lượng thực.

## 2. Hiểu các lớp kiểm soát mạng container

| Lớp | Ví dụ | Nó kiểm soát gì? | Không thay thế được |
| --- | --- | --- | --- |
| Docker network/port | User-defined bridge, `-p`, `--network host` | Vị trí mạng container và port host được công bố | Host firewall, ứng dụng authentication, egress policy |
| Host/cloud network | Firewall node, security group, subnet ACL | Lưu lượng qua interface/node/subnet | Pod identity chi tiết; kiểm tra quyền trong app |
| Kubernetes Service/Gateway | ClusterIP, NodePort, LoadBalancer, Ingress/Gateway | Khả năng định tuyến/đưa dịch vụ ra ngoài | NetworkPolicy chỉ nguồn được phép gọi Pod |
| Kubernetes NetworkPolicy | `Ingress`, `Egress`, Pod/namespace selector | Luồng L3/L4 tới/từ Pod khi CNI thực thi | URL/FQDN, HTTP method, TLS identity, thông tin người dùng |
| CNI mở rộng / egress gateway | Policy theo DNS/FQDN, IP và identity tùy plugin | Kiểm soát bổ sung tùy triển khai | Một chuẩn phổ quát không cần kiểm tra vendor/cấu hình |
| Service mesh / L7 gateway | HTTP route, mTLS, API auth/rate-limit | Danh tính dịch vụ và nội dung yêu cầu nếu traffic đi qua proxy | Cô lập network namespace, port publish, firewall node |

**Điểm then chốt:** Có thể tạo đối tượng `NetworkPolicy` trong Kubernetes nhưng cluster vẫn **không thực thi nó** nếu CNI/network plugin không hỗ trợ hoặc enforcement bị tắt. Lệnh `kubectl apply` thành công chỉ chứng minh API đã nhận cấu hình; cần kiểm tra khả năng kết nối thật.

## 3. Docker: kiểm soát ingress từ port publishing

### 3.1 Published port khác với port được ứng dụng lắng nghe

Container trong user-defined bridge network có thể lắng nghe cổng nội bộ. Chỉ lệnh `EXPOSE 8080` trong Dockerfile **không tự động công bố** cổng đó ra host. Với Docker Engine Linux, khi publish:

```bash
# Minh họa trên môi trường lab có quyền quản trị.
docker run --rm -d --name demo-web \
  -p 127.0.0.1:8080:80 \
  nginx:stable-alpine
```

Lựa chọn `127.0.0.1:8080:80` yêu cầu bind trên loopback của **Docker host**, giảm phạm vi tiếp cận qua các interface so với `-p 8080:80` (thường bind mọi interface theo cấu hình daemon). Thử:

```bash
curl -I --max-time 3 http://127.0.0.1:8080/

docker port demo-web
docker inspect --format '{{json .NetworkSettings.Ports}}' demo-web
```

**Kết quả mong đợi:** HTTP response từ localhost và binding hiển thị `127.0.0.1:8080`. Đối với Docker Desktop, loopback có thể được forward qua máy host/VM; hãy kiểm tra thực tế từ máy ngoài mạng trước khi khẳng định cổng không thể truy cập từ bên ngoài. Phiên bản Docker Engine cũ có những trường hợp máy cùng L2 có thể tới cổng được publish trên loopback; không dựa duy nhất vào một cơ chế bind để bảo vệ dịch vụ nhạy cảm.

```bash
# Dọn đúng container lab đã tạo.
docker rm -f demo-web
```

Ví dụ cấu hình nguy hiểm:

```bash
# Không chạy trên host có interface công khai khi chưa đánh giá!
docker run --rm -p 8080:80 nginx:stable-alpine
```

Nếu ứng dụng ở cổng 8080 là trang quản trị nội bộ, publish mọi interface có thể làm lộ nó. Sử dụng firewall, reverse proxy/TLS và xác thực phù hợp; không suy luận rằng vì image có `USER nonroot` thì mạng tự an toàn.

### 3.2 User-defined bridge, internal network và egress

User-defined Docker bridge cho phép các container trong **cùng network** trao đổi với nhau theo thiết kế mặc định. Không nên coi việc tạo bridge là thay thế firewall giữa các workload cùng bridge.

```yaml
# compose.yaml — ví dụ minh họa kiến trúc, không cần chạy trên production.
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
    networks:
      - frontend

  worker:
    image: busybox:1.36.1
    command: ["sh", "-c", "sleep 3600"]
    networks:
      - private

networks:
  frontend: {}
  private:
    internal: true
```

`internal: true` cấu hình network Docker không có kết nối ra mạng ngoài theo cơ chế routing thông thường của network đó, phù hợp làm lớp bổ sung cho nhóm container backend. Nó **không phải một egress policy toàn diện**: một container gắn thêm network khác, host networking, Docker socket hoặc một proxy được cấp phép vẫn có thể tạo đường ra ngoài. Kiểm tra network attachments, quyền sửa Compose và host firewall trước khi xác nhận phạm vi cách ly.

Với môi trường host quan trọng, cần kiểm soát firewall theo cơ chế Docker tương ứng và hiểu tác động của NAT/port publishing (ví dụ chuỗi `DOCKER-USER` với triển khai iptables được hỗ trợ). Một số thiết lập firewall host như UFW có thể không lọc Docker-published traffic theo cách người vận hành kỳ vọng. **Kiểm tra từ máy ngoài thực tế** và làm theo tài liệu của phiên bản Docker/firewall đang dùng trước khi thay đổi quy tắc hệ thống.

### 3.3 Lưu ý khi dùng host networking

`docker run --network host` hoặc `spec.hostNetwork: true` của Kubernetes dùng chung network namespace với node, khiến loopback/port/routing của container gắn với host. NetworkPolicy tiêu chuẩn cho host-network Pod có hành vi phụ thuộc CNI; một số triển khai không thực thi như với Pod network thông thường. Vì vậy không dùng host networking chỉ để “sửa lỗi mạng” mà không có review, đặc biệt với ứng dụng đa tenant.

## 4. Kubernetes: Service định tuyến, NetworkPolicy quyết định luồng Pod

Một yêu cầu từ Internet thường đi qua LoadBalancer/Ingress Controller/Gateway, rồi qua Service tới endpoint Pod. Cần phân biệt chức năng:

```mermaid
flowchart LR
    C["Client / API caller"] --> LB["External LB / Gateway"]
    LB --> IC["Ingress controller / proxy"]
    IC --> S["Service ClusterIP"]
    S --> P["Backend Pod :8080"]
    NP["NetworkPolicy ingress"] -. "Chọn peer và port được phép tới Pod" .-> P
    P --> DB["DB Pod / external DB"]
    EP["NetworkPolicy egress"] -. "Chọn peer/CIDR và port được phép rời Pod" .-> DB
```

- `ClusterIP` là một địa chỉ ảo/đích Service, thường dùng trong cluster; bản thân nó không xác thực caller.
- `NodePort` và `LoadBalancer` có thể mở đường mạng từ ngoài cluster qua node hoặc LB, tùy môi trường. `Ingress`/`Gateway` quy định HTTP/TLS routing theo controller, không tự bảo đảm mọi Pod backend được hạn chế nguồn.
- `NetworkPolicy` chuẩn áp dụng tới **Pod được chọn**, theo lưu lượng L3/L4. Kết nối tới Service có thể được NAT sang Pod; việc policy và `ipBlock` xử lý trước/sau NAT phụ thuộc network plugin và cấu hình.
- Port trong NetworkPolicy là **port đích của kết nối tới Pod hoặc điểm đến**, không phải mặc nhiên là port ngoài của LoadBalancer.

**Ví dụ:** Service công khai cổng 443/TLS tại gateway nhưng forward HTTP tới Pod backend cổng 8080. Policy ingress của backend thường cho phép **source Pod của gateway/controller** tới port 8080, chứ không mở 443 cho mọi client ở backend.

## 5. NetworkPolicy hoạt động như thế nào?

### 5.1 Pod được chọn và cơ chế default

Kubernetes `NetworkPolicy` gồm:

- `metadata.namespace`: namespace chứa policy, cũng là phạm vi của `spec.podSelector` chọn Pod **đích hoặc nguồn áp dụng policy**.
- `spec.podSelector`: Pod được policy điều chỉnh; `{}` chọn tất cả Pod trong namespace.
- `spec.policyTypes`: `Ingress`, `Egress`, hoặc cả hai.
- `spec.ingress[].from`: nguồn được phép khởi tạo kết nối vào Pod đã chọn.
- `spec.egress[].to`: đích mà Pod đã chọn được phép khởi tạo kết nối tới.
- `ports`: protocol và port đích được phép, ví dụ TCP 8080 hoặc UDP/TCP 53.

Khi không có NetworkPolicy nào chọn Pod theo một hướng, hướng đó **thường không bị hạn chế bởi NetworkPolicy**. Một khi Pod bị cô lập theo hướng ingress/egress, chỉ lưu lượng phù hợp với **ít nhất một** rule cho phép ở hướng đó được đi qua (ngoài các ngoại lệ được đặc tả/triển khai như lưu lượng tới và từ node).

### 5.2 Policy là phép HỢP, không có thứ tự ưu tiên DENY trong API chuẩn

Các NetworkPolicy chuẩn cùng chọn một Pod **cộng gộp các allow rule**:

```text
Ingress được phép = hợp(ingress rules của các policy chọn Pod đó)
Egress được phép = hợp(egress rules của các policy chọn Pod đó)
```

Không có `DENY` rule ưu tiên theo thứ tự trong NetworkPolicy API chuẩn. Nếu bạn thêm một policy `allow-all`, nó có thể làm vô hiệu mục tiêu mặc định từ chối của các policy khác cho những Pod được chọn. Muốn thu hẹp quyền, phải **sửa/xóa allow rule quá rộng** hoặc dùng cơ chế policy mở rộng có ngữ nghĩa deny được thiết kế riêng.

Một kết nối **giữa hai Pod** cần được cho phép ở cả hai phía nếu cả hai bị cô lập theo hướng liên quan: **egress của Pod nguồn** và **ingress của Pod đích**. Khi một phía không bị cô lập, không có rule NetworkPolicy theo hướng đó để chặn; các lớp firewall/CNI khác vẫn có thể áp dụng.

### 5.3 Default-deny cả hai chiều

Đối với một namespace ứng dụng, bản policy tối thiểu:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Vì không có `ingress:` hoặc `egress:` rules, policy chọn mọi Pod trong namespace và không bổ sung kết nối được phép nào theo hai hướng. Các policy allowlist khác có thể bổ sung ngoại lệ theo yêu cầu. **Sau khi bật default-deny egress, DNS và kết nối tới database/telemetry cũng có thể bị chặn**, vì vậy phải chuẩn bị danh sách phụ thuộc trước rollout.

### 5.4 Selector logic: AND và OR là bẫy thường gặp

Một mục `from` chứa **cả** `namespaceSelector` và `podSelector` có nghĩa là **AND**: Pod đúng nhãn **trong namespace** đúng nhãn. Hai mục riêng trong cùng danh sách có nghĩa là **OR**.

```yaml
# Ví dụ chặt: chỉ Pod app=gateway ở namespace có team=edge.
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: edge
        podSelector:
          matchLabels:
            app: gateway
    ports:
      - protocol: TCP
        port: 8080
```

```yaml
# CẨN THẬN: hai item riêng = cho phép MỌI Pod trong namespace team=edge
# HOẶC mọi Pod app=gateway của namespace hiện tại.
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: edge
      - podSelector:
          matchLabels:
            app: gateway
    ports:
      - protocol: TCP
        port: 8080
```

Hai đoạn chỉ là phần trích `ingress`, chưa phải manifest NetworkPolicy hoàn chỉnh. Trước khi dùng, xác minh **label thật** của namespace và Pod. Nhãn có thể bị người dùng có quyền sửa Pod/namespace tự thay đổi, nên RBAC, admission/GitOps và quyền quản trị nhãn cũng là một phần của mô hình tin cậy.

## 6. Thiết kế allowlist ingress: chỉ đúng caller và đúng port

Giả sử backend API có nhãn `app: api`, chỉ frontend cùng namespace có `app: frontend` được gọi tới TCP 8080:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress-from-frontend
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
```

Với default-deny ingress của API đã áp dụng, policy này chỉ mở một lối vào đã được chỉ định. Nhưng **source Pod frontend vẫn cần egress được phép** nếu cũng chịu default-deny egress. Cả hai hướng phải được rà soát theo đồ thị phụ thuộc.

### Ingress Controller ở namespace khác

Nếu gateway là Pod có nhãn `app: controller` ở namespace `ingress-system`, cần dùng namespaceSelector **cùng** podSelector trong một item:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: backend-from-ingress-controller
spec:
  podSelector:
    matchLabels:
      app: backend
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ingress-system
          podSelector:
            matchLabels:
              app: controller
      ports:
        - protocol: TCP
          port: 8080
```

Nhãn `app=controller` là giả định của ví dụ; kiểm tra nhãn thật từ Helm chart/Ingress Controller bạn đang dùng. `kubernetes.io/metadata.name` là nhãn namespace được Kubernetes cung cấp ở các phiên bản hỗ trợ. Nếu gateway chạy **hostNetwork** hoặc là thiết bị LoadBalancer ngoài cluster, nguồn IP quan sát ở Pod đích có thể khác; xem cụ thể CNI, SNAT và đường đi gói tin trước khi áp dụng selector.

### Những gì ingress policy không bảo vệ

Một nguồn được phép **kết nối TCP** vẫn phải xác thực ở ứng dụng. NetworkPolicy không đọc JWT, không kiểm tra HTTP method `POST /admin`, không xử lý credential và không thay thế TLS/mTLS. Một Pod có nhãn được cấp quyền nếu bị chiếm vẫn có thể gửi request độc hại trong phạm vi đó.

## 7. Thiết kế allowlist egress: phụ thuộc, DNS và Internet

### 7.1 Cho phép API gọi database nội bộ

Giả sử API và database cùng namespace, với nhãn `app=api` và `app=db`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-to-database
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Egress]
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: db
      ports:
        - protocol: TCP
          port: 5432
```

Nếu database có ingress default-deny, **nó cũng cần policy cho phép nguồn API**. Truy cập từ API tới Service `db:5432` thường được CNI xử lý như kết nối tới backend Pod; nếu tổ chức có kiến trúc proxy/service mesh đặc biệt phải kiểm chứng đường đi thực.

### 7.2 Cho phép DNS có kiểm soát

Một default-deny egress thông thường cũng chặn phân giải tên đến CoreDNS. Ví dụ khi DNS Pod nằm ở namespace `kube-system` và mang nhãn `k8s-app=kube-dns`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-allow-cluster-dns
spec:
  podSelector:
    matchLabels:
      app: api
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
```

Hai selector trong cùng một `to` item là AND, chỉ chọn DNS Pod mong muốn trong `kube-system`. **Trước khi áp dụng** hãy kiểm tra `kubectl -n kube-system get pods --show-labels` và CoreDNS Service endpoint. Không phải mọi cluster dùng nhãn `k8s-app=kube-dns`; có thể dùng NodeLocal DNSCache, host-network DNS proxy hoặc dịch vụ DNS ngoài cluster. Khi đó policy theo DNS Pod ở trên có thể **không khớp đường đi thực tế**; cần điều chỉnh theo CNI/DNS của cluster và kiểm thử `nslookup` sau khi chặn.

Không coi việc mở UDP/TCP 53 ra toàn Internet là giải pháp DNS mặc định. DNS traffic có thể chứa tên miền nhạy cảm và cũng có thể bị lợi dụng làm kênh truyền dữ liệu; áp dụng DNS logging, chính sách phân giải và kiểm soát egress ở lớp bổ sung.

### 7.3 Cho phép CIDR ngoài cluster: nhận thức về IP và NAT

NetworkPolicy chuẩn có `ipBlock`, ví dụ minh họa một CIDR dành cho tài liệu với cổng HTTPS:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: worker-to-approved-cidr
spec:
  podSelector:
    matchLabels:
      app: worker
  policyTypes: [Egress]
  egress:
    - to:
        - ipBlock:
            cidr: 203.0.113.0/24
      ports:
        - protocol: TCP
          port: 443
```

`203.0.113.0/24` là dải TEST-NET chỉ dùng làm ví dụ, **không có ý nghĩa làm đích thực tế**. Thay bằng CIDR thật do tổ chức sở hữu/cho phép, đồng thời đánh giá IPv4/IPv6 nếu cluster dual-stack. `ipBlock` phù hợp hơn với dải IP bên ngoài cluster được quản lý; khi chọn **Pod**, ưu tiên Pod/namespace selector để tránh phụ thuộc IP Pod biến đổi.

Không có cam kết chung về việc policy thấy IP **trước hay sau NAT/SNAT/DNAT** trong mọi đường Service/LoadBalancer; điều này phụ thuộc CNI, routing và thực thi policy. Kiểm tra trên cluster thực tế trước khi quyết định CIDR nào đã được cho phép.

### 7.4 FQDN, HTTPS và egress gateway

Kubernetes NetworkPolicy chuẩn **không có rule `allow *.partner.example.com`**, không hiểu URL path, header hoặc certificate identity. Cho phép TCP 443 tới `0.0.0.0/0` vẫn có thể cho phép kết nối tới nhiều hệ thống không cần thiết.

Nếu cần egress tới endpoint đổi IP hoặc cloud SaaS:

- Dùng egress proxy/gateway có allowlist domain/API, DNS policy, log/audit và TLS validation.
- Hoặc dùng khả năng FQDN-aware policy của **CNI cụ thể** nếu có, rồi kiểm tra cách nó xử lý DNS cache, TTL, IPv6 và các truy vấn không đi qua DNS do CNI quan sát.
- Hạn chế tài khoản/credential mà workload được dùng, chặn truy cập tới metadata service và endpoint node ở lớp hạ tầng; đánh giá riêng các ngoại lệ traffic tới node.
- Tiếp tục kiểm tra TLS hostname, authorization và payload ở ứng dụng/proxy.

**Không đánh đồng DNS resolution với authorization:** việc một Pod phân giải được tên miền không có nghĩa nó được phép gọi API đó; và việc chặn DNS không chứng minh nó không thể gửi kết nối tới IP đã biết.

## 8. Giới hạn của NetworkPolicy cần ghi nhớ

| Giới hạn | Tác động khi triển khai | Cách giảm rủi ro |
| --- | --- | --- |
| CNI không hỗ trợ hoặc không bật enforcement | YAML được lưu nhưng traffic không bị chặn | Xác nhận CNI, thử kết nối thực |
| NetworkPolicy chuẩn chỉ L3/L4 | Không nhận biết URL, user, JWT, mTLS identity | Dùng gateway/mesh, app auth, TLS |
| Policy dạng cộng gộp allow | Một policy quá rộng có thể mở lại đường đã chặn | Rà soát toàn bộ policies chọn Pod, policy as code |
| Host ↔ Pod traffic | Lưu lượng từ/tới node và hostNetwork có ngoại lệ/hành vi phụ thuộc CNI | Host firewall, policy của CNI, tránh hostNetwork tùy tiện |
| NAT và Service translation | Địa chỉ thấy lúc policy được đánh giá có thể khác IP đích/nguồn bên ngoài | Thử nghiệm theo đường đi thật, quan sát CNI flows |
| DNS / NodeLocal DNSCache | Policy cho CoreDNS Pod có thể không khớp DNS path thực | Kiểm tra DNS architecture và cả UDP/TCP |
| Endpoint ngoài đổi IP | CIDR tĩnh bị lỗi hoặc buộc mở quá rộng | Egress gateway hoặc FQDN policy chuyên biệt |
| Lưu lượng cùng Pod | Các container trong cùng Pod dùng chung network namespace; không tách bằng NetworkPolicy Pod-level | Tách workload khác trust domain sang Pod khác, dùng app auth |
| NetworkPolicy không quản lý mọi loại transport | Một số giao thức, traffic đặc biệt và hành vi ICMP tùy plugin | Kiểm tra năng lực CNI; policy host hoặc kernel bổ sung |

Lưu lượng được cho phép có thể gồm traffic trả lời của **kết nối đã được chấp thuận** nhờ cơ chế stateful connection tracking của plugin; không cần mở “mọi port trả về” như một kết nối mới tùy ý. Tuy nhiên các đường đặc biệt (node, service mesh, hostNetwork, NAT) phải được xác nhận tại môi trường cụ thể.

## 9. Lab Kubernetes: default-deny và allowlist hai chiều

Lab này triển khai ba Pod **trong một namespace thử nghiệm riêng**:

- `api`: chạy HTTP server cổng 8080.
- `client`: nguồn hợp lệ sẽ được phép gọi API.
- `other`: nguồn bị từ chối dù có thử kết nối đúng port.

**Yêu cầu:** Kubernetes cluster thí nghiệm với CNI **hỗ trợ và thực thi NetworkPolicy**, quyền tạo namespace/Pod/NetworkPolicy, `kubectl`, shell Bash (Linux/macOS/WSL). Các Pod không dùng secret thật và không publish Service ra Internet. Không áp dụng default-deny vào namespace production mà chưa kiểm kê dependency.

### 9.1 Tạo namespace và ba Pod

```bash
kubectl create namespace traffic-control-lab
kubectl label namespace traffic-control-lab \
  purpose=traffic-control-lab --overwrite
```

Trong thư mục lab cục bộ, lưu manifest sau thành `pods.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: api
  labels:
    app: api
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: http
      image: python:3.13-alpine
      command: ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0", "--directory", "/tmp"]
      ports:
        - containerPort: 8080
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: client
  labels:
    app: client
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: shell
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: other
  labels:
    app: other
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: shell
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Lệnh tạo và kiểm tra:

```bash
kubectl apply -n traffic-control-lab -f pods.yaml
kubectl wait -n traffic-control-lab \
  --for=condition=Ready pod/api pod/client pod/other --timeout=120s

kubectl get pods -n traffic-control-lab -o wide --show-labels
API_IP="$(kubectl get pod api -n traffic-control-lab -o jsonpath='{.status.podIP}')"
test -n "$API_IP"
printf 'API Pod IP: %s\n' "$API_IP"
```

Lệnh `API_IP=...` chạy trong **Bash ở máy thao tác**, không phải shell bên trong Pod. Đảm bảo ảnh đã được pull, Pod Ready và có địa chỉ IP trước khi thử lưu lượng. Nếu cluster bật policy bổ sung về image registry hoặc Pod security context, hãy điều chỉnh môi trường lab đã được duyệt; không nới lỏng cluster production để chạy ví dụ.

### 9.2 Baseline: trước khi có policy, client gọi API được

```bash
kubectl exec -n traffic-control-lab client -- \
  wget -q -T 3 -O - "http://$API_IP:8080/"
```

**Kết quả mong đợi:** nhận HTML directory listing từ Python HTTP server, exit code 0. Dùng **Pod IP trực tiếp**, nên bài lab không phụ thuộc DNS. Nếu baseline thất bại, kiểm tra container `api`, Pod readiness, IP, CNI, firewall và log trước khi kết luận tác động của NetworkPolicy.

### 9.3 Apply default-deny ingress và egress

Lưu file `default-deny.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

```bash
kubectl apply -n traffic-control-lab -f default-deny.yaml
kubectl get networkpolicies -n traffic-control-lab

# Xác minh kubectl exec vẫn hoạt động, tránh nhầm lỗi RBAC/API với deny.
kubectl exec -n traffic-control-lab client -- true

if kubectl exec -n traffic-control-lab client -- \
     wget -q -T 3 -O - "http://$API_IP:8080/" >/dev/null 2>&1; then
  printf '%s\n' 'FAIL: client still reaches API under default-deny' >&2
  exit 1
else
  printf '%s\n' 'PASS: default-deny blocked connectivity'
fi
```

**Kết quả mong đợi:** sau khi policy đã được CNI áp dụng, client không gọi được API. Nếu vẫn gọi được, có thể CNI không thực thi NetworkPolicy, rule khác đang cho phép, hoặc policy chưa hội tụ; xem lại `kubectl describe networkpolicy`, các policy chọn Pod và tài liệu CNI. **Một timeout đơn lẻ không chứng minh đúng nguyên nhân**; baseline bước 9.2 và bước 9.4 giúp đối chiếu.

### 9.4 Mở đúng đường client → api: ingress **và** egress

Lưu file `allow-client-api.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-allow-from-client
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: client
      ports:
        - protocol: TCP
          port: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: client-allow-to-api
spec:
  podSelector:
    matchLabels:
      app: client
  policyTypes: [Egress]
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: api
      ports:
        - protocol: TCP
          port: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: other-allow-to-api-for-negative-test
spec:
  podSelector:
    matchLabels:
      app: other
  policyTypes: [Egress]
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: api
      ports:
        - protocol: TCP
          port: 8080
```

Policy cuối cho `other` **được phép egress tới API** nhưng API vẫn chỉ cho `client` ingress. Vì thế, thử từ `other` chứng minh rằng **chính sách ingress phía đích** hoạt động, thay vì chỉ thất bại vì egress phía nguồn bị chặn.

```bash
kubectl apply -n traffic-control-lab -f allow-client-api.yaml

if kubectl exec -n traffic-control-lab client -- \
     wget -q -T 3 -O - "http://$API_IP:8080/" >/dev/null; then
  printf '%s\n' 'PASS: authorized client reaches API'
else
  printf '%s\n' 'FAIL: expected authorized traffic was blocked' >&2
  exit 1
fi

# Xác minh có thể thực thi lệnh trong Pod nguồn bị từ chối.
kubectl exec -n traffic-control-lab other -- true

if kubectl exec -n traffic-control-lab other -- \
     wget -q -T 3 -O - "http://$API_IP:8080/" >/dev/null 2>&1; then
  printf '%s\n' 'FAIL: unauthorized other Pod reaches API' >&2
  exit 1
else
  printf '%s\n' 'PASS: ingress policy rejects other Pod'
fi
```

Nếu kiểm thử ngay sau khi apply đôi lúc chưa phản ánh policy mới, xác nhận CNI đã hội tụ rồi thử lại; không thêm `allow all` để “chữa” timeout. Khi kỳ vọng pass bị fail, xem labels, TCP port 8080, policy của nguồn/đích, CNI flow logs, và tình trạng HTTP server. Không coi các lỗi `kubectl exec` (RBAC/API server) là bằng chứng lưu lượng bị chặn.

### 9.5 Chứng minh độc lập việc chặn egress của client

Tới đây client gọi được API vì có **hai** allow rule: ingress của API và egress của client. Trong namespace lab, thử **chỉ xóa egress allow của client** nhưng giữ nguyên ingress allow của API:

```bash
kubectl delete networkpolicy client-allow-to-api -n traffic-control-lab

# API vẫn cho ingress từ client, nhưng egress của client phải bị chặn.
if kubectl exec -n traffic-control-lab client -- \
     wget -q -T 3 -O - "http://$API_IP:8080/" >/dev/null 2>&1; then
  printf '%s\n' 'FAIL: client egress was not blocked' >&2
  exit 1
else
  printf '%s\n' 'PASS: client egress default-deny is enforced'
fi

# Phục hồi đúng file đã review và xác nhận đường cho phép hoạt động lại.
kubectl apply -n traffic-control-lab -f allow-client-api.yaml
kubectl exec -n traffic-control-lab client -- \
  wget -q -T 3 -O - "http://$API_IP:8080/" >/dev/null
printf '%s\n' 'PASS: client connectivity restored'
```

Kiểm thử này chứng minh **ngăn egress ở nguồn** độc lập với **ngăn ingress ở đích**; cả hai cùng có ý nghĩa bảo vệ. Chỉ thao tác trong namespace lab, và phải phục hồi policy trước khi kết thúc. Khi lệnh bị từ chối hoặc timeout bất ngờ, kiểm tra lại CNI policy propagation, khả năng `kubectl exec` và trạng thái server; một lỗi mạng ngẫu nhiên không phải bằng chứng chắc chắn.

### 9.6 Thử DNS riêng sau default-deny

Khi egress đang mặc định bị chặn, một `nslookup` ở client có thể không tới được DNS cluster. Chỉ làm bước này sau khi kiểm tra nhãn thực tế của CoreDNS và kiến trúc DNS; ví dụ tham khảo ở mục 7.2:

```bash
kubectl get pods -n kube-system --show-labels
kubectl get service -n kube-system kube-dns

# Sau khi tạo/chỉnh file DNS NetworkPolicy phù hợp CNI:
# kubectl apply -n traffic-control-lab -f allow-dns.yaml
# kubectl exec -n traffic-control-lab client -- nslookup kubernetes.default.svc.cluster.local
```

Không kết luận egress HTTP đã được phép chỉ vì DNS phân giải được. Nên kiểm thử riêng các đích backend, proxy, external API và metadata endpoint với dữ liệu/endpoint do tổ chức kiểm soát.

### 9.7 Thu dọn lab và ghi lại kết quả

Trước khi dọn, lưu bằng chứng ở nơi được cấp quyền: tên namespace, CNI/plugin, phiên bản cluster, thời điểm, các policy, kết quả **allow/deny**, Pod labels và lỗi có liên quan. Sau đó xóa **chính namespace lab đã tạo**, bảo đảm không có tài nguyên của người khác:

```bash
kubectl delete namespace traffic-control-lab
```

Không chạy lệnh xóa namespace trên môi trường dùng chung nếu namespace này không thuộc quyền sở hữu của lab. Các file `pods.yaml`, `default-deny.yaml`, `allow-client-api.yaml` ở đây là file thử nghiệm của người học; bài Markdown này chỉ minh họa nội dung của chúng.

## 10. Kiểm thử và kiểm toán trong môi trường thực

Một mạng được bảo vệ tốt cần cả **kiểm tra cấu hình** lẫn **kiểm tra dataplane**:

| Kiểm tra | Cách thực hiện | Điều kiện đạt |
| --- | --- | --- |
| Inventory endpoint | Liệt kê Service type, Ingress/Gateway, port publish, Pod labels | Chỉ có bề mặt public đã duyệt |
| Review NetworkPolicy | `kubectl get netpol -A` và xem selectors/policyTypes | Không có policy `allow-all` ngoài ngoại lệ đã phê duyệt |
| Test allow path | Từ Pod/namespace được phép, kết nối đúng port | Thành công; ứng dụng còn yêu cầu auth/TLS |
| Test deny path | Từ Pod/namespace không được phép, thử cùng port | Bị chặn ở network; không nhầm với lỗi ứng dụng |
| Test default egress | Kiểm tra DNS, database, metadata và đích không cho phép | Chỉ luồng được duyệt hoạt động; thử nghiệm an toàn, không chạm hệ thống không được phép |
| DNS observability | Kiểm tra DNS resolver, UDP/TCP, NodeLocal DNSCache | Phân giải chỉ qua đường được cấu hình |
| Network flow logs | Dùng observability của CNI/host/gateway | Có record của luồng allow/deny phù hợp, không lộ secret |
| Policy as code | Validate schema, rule và manifests trong CI/GitOps | PR mở rộng quyền phải được review trước deploy |
| Host-network inventory | Kiểm tra `hostNetwork`, NodePort, metadata path | Không có đường bypass chưa đánh giá |

Ví dụ lệnh **chỉ đọc** trong Kubernetes:

```bash
kubectl get networkpolicies --all-namespaces
kubectl get services --all-namespaces -o wide
kubectl get ingress --all-namespaces

# Liệt kê Pod dùng host network (cần jq và quyền list):
kubectl get pods -A -o json | jq -r '
  .items[]
  | select(.spec.hostNetwork == true)
  | [.metadata.namespace, .metadata.name, .spec.nodeName]
  | @tsv
'
```

Đối với policy mới, `kubectl apply --dry-run=server -f policy.yaml` kiểm tra tính hợp lệ API/admission, **không chứng minh CNI thực thi đúng traffic**. Dùng bài kiểm thử kết nối dương/âm và flow visibility của plugin để xác nhận. Khi thay đổi policy, triển khai theo từng namespace/nhóm ứng dụng, có giám sát và kế hoạch rollback.

### Kế hoạch kiểm thử egress có kiểm soát

Nên xây dựng **ma trận lưu lượng** cho từng workload:

| Nguồn | Đích | Protocol/port | Kỳ vọng | Bằng chứng |
| --- | --- | --- | --- | --- |
| `frontend` | `api` | TCP 8080 | ALLOW | HTTP thành công và log chính sách |
| `other` | `api` | TCP 8080 | DENY | Lỗi kết nối + CNI deny flow |
| `api` | `db` | TCP 5432 | ALLOW | Kết nối DB thành công với account ít quyền |
| `api` | DNS được duyệt | UDP/TCP 53 | ALLOW | `nslookup` / DNS logs |
| `api` | IP không thuộc allowlist | TCP 443 | DENY | Kiểm thử tới endpoint lab thuộc quyền kiểm soát |
| `api` | Node metadata | HTTP hoặc port chuyên dụng | DENY nếu không cần | Policy/firewall + kiểm tra theo môi trường cloud |

Đừng chạy “test deny” bằng cách truy cập website hoặc dịch vụ của bên thứ ba không được phép. Dùng endpoint do tổ chức/lab quản lý để tránh tạo traffic trái quy định. Với egress gateway, quan sát cả **địa chỉ nguồn sau NAT** và identity workload ở proxy, vì server ngoài thường chỉ thấy IP egress chung.

## 11. Cách xử lý khi kết nối bị chặn hoặc mở quá rộng

### 11.1 Khi service hợp lệ bị chặn

Làm theo thứ tự để tránh mở policy tràn lan:

1. Xác nhận ứng dụng hoạt động: container Ready, có listener đúng port, không lỗi TLS/auth.
2. Xác định nguồn/đích thực tế: Pod labels, namespace, Service endpoints, `targetPort` và IP sau DNAT nếu cần.
3. Kiểm tra cả ingress policy của đích **và** egress policy của nguồn; tìm policy allow-all đang cộng gộp.
4. Xác nhận DNS nếu kết nối theo hostname; xem UDP/TCP 53 và đường NodeLocal DNSCache.
5. Xem NetworkPolicy enforcement của CNI và flow logs; so sánh test dương/âm.
6. Bổ sung rule **hẹp nhất** còn thiếu, review trước khi apply; chạy lại test dương và âm.

Không dùng `namespaceSelector: {}` hoặc `ipBlock: 0.0.0.0/0` tùy tiện để chữa lỗi vì có thể mở quyền cho nhiều nguồn/đích hơn nhu cầu. Nếu policy cần ngoại lệ khẩn cấp, ghi owner, lý do, thời hạn, phạm vi và điều kiện thu hồi.

### 11.2 Khi phát hiện truy cập trái phép hoặc exfiltration

Giả sử một Pod bị chiếm và tạo nhiều kết nối egress bất thường tới bên ngoài:

1. **Khoanh vùng:** ghi digest image, namespace, Pod UID, node, ServiceAccount, policy đang áp dụng, thời điểm và đích IP/domain; không in token vào ticket/log.
2. **Hạn chế lưu lượng:** áp dụng biện pháp cô lập tại CNI/egress gateway hoặc node/firewall theo runbook, có cân nhắc tác động tới ứng dụng đang chạy.
3. **Kiểm tra credentials:** nếu có khả năng lộ Secret/API token, thu hồi/xoay vòng theo quy trình và thu hẹp ServiceAccount/RBAC.
4. **Phân tích dấu vết:** đối chiếu CNI flow logs, DNS logs, proxy logs, ingress/WAF logs và audit events; xác minh đường thoát qua hostNetwork, NodePort, egress proxy hay workload khác.
5. **Khắc phục nguồn:** sửa lỗ hổng ứng dụng/dependency, deploy lại image được xác minh, kiểm tra cấu hình policy và test âm/dương.
6. **Ngăn tái diễn:** bổ sung egress allowlist, phát hiện drift và gate trong CI/GitOps, rà soát việc cấp nhãn/namespace và ngoại lệ.

Một NetworkPolicy mới không xóa dữ liệu đã rò ra ngoài và không tự khắc phục image bị xâm nhập. Đây là lớp phòng vệ giúp thu hẹp tầm ảnh hưởng, phải phối hợp với runtime monitoring và phản ứng sự cố.

## 12. Những hiểu lầm thường gặp

| Nhận định | Cách hiểu đúng |
| --- | --- |
| “Ứng dụng không publish port thì mọi Pod khác không gọi được.” | Port publishing chủ yếu liên quan host/external; trong mạng nội bộ Pod vẫn có thể kết nối nếu routing và policy cho phép. |
| “Service ClusterIP có nghĩa là an toàn khỏi mọi Pod khác.” | ClusterIP định tuyến nội bộ, không tự xác thực hoặc tạo allowlist nguồn. |
| “Đã có default-deny ingress nên không cần egress.” | Egress riêng giúp hạn chế kết nối outbound từ Pod bị xâm nhập. |
| “NetworkPolicy sau ghi đè policy trước.” | Standard NetworkPolicy là hợp các allow rule, không có thứ tự rule deny ưu tiên. |
| “Một chiều egress allow là đủ để gọi Pod bị deny ingress.” | Khi cả hai phía bị cô lập, cả egress nguồn và ingress đích phải được phép. |
| “`namespaceSelector` và `podSelector` ở hai item cùng nghĩa AND.” | Hai item riêng là OR; muốn AND đặt cả hai selector trong **cùng một** item. |
| “NetworkPolicy có thể giới hạn chính xác URL HTTPS.” | API chuẩn là L3/L4; cần proxy/mesh/L7 policy hoặc CNI chuyên biệt. |
| “Chỉ cho TCP 443 là egress đã an toàn.” | Chỉ giới hạn port, không xác minh đích, domain, chứng thư hoặc nội dung. |
| “NetworkPolicy apply thành công tức lưu lượng đã bị chặn.” | Phải có CNI thực thi và test dataplane thực tế. |
| “DNS resolve bị chặn thì IP bên ngoài cũng không thể gọi.” | Client có thể biết IP trực tiếp; phải hạn chế egress tại network/egress gateway. |
| “NetworkPolicy luôn bảo vệ Pod `hostNetwork`.” | Host network và traffic tới node có ngoại lệ/hành vi tùy CNI, cần kiểm chứng riêng. |

## 13. Checklist áp dụng trong dự án DevSecOps

- [ ] Có sơ đồ nguồn/đích ingress, egress và danh sách port/protocol theo workload.
- [ ] Không publish cổng quản trị/DB ra mọi interface; đã xác nhận binding, Service type, Ingress và cloud firewall.
- [ ] Workload dùng Pod network mặc định; ngoại lệ hostNetwork có chủ sở hữu và kiểm soát bù.
- [ ] Cluster có CNI thực thi NetworkPolicy và đã kiểm chứng bằng traffic, không chỉ bằng manifest.
- [ ] Namespace ứng dụng có default-deny ingress/egress theo kế hoạch rollout; chỉ bổ sung allow rule cần thiết.
- [ ] Đã kiểm tra **toàn bộ** policy chọn Pod vì rule có tính cộng gộp; không có allow-all không được duyệt.
- [ ] Nguồn/đích được chọn bằng Pod và namespace labels đáng tin; RBAC/admission giới hạn sửa nhãn.
- [ ] DNS được phép tới đúng resolver thật, xem cả UDP/TCP 53 và NodeLocal DNSCache nếu dùng.
- [ ] Egress ra ngoài dùng CIDR/egress gateway/proxy theo nhu cầu; không dùng mặc định TCP 443 tới toàn Internet.
- [ ] Đã kiểm tra đường traffic qua NAT, LoadBalancer, ingress controller, Service và hostNetwork tương ứng CNI.
- [ ] Có xác thực ứng dụng, TLS/mTLS, kiểm soát secrets và giới hạn đặc quyền container bên cạnh NetworkPolicy.
- [ ] CI/GitOps kiểm tra policy, có kiểm thử allow/deny, thay đổi theo review và kế hoạch rollback.
- [ ] CNI/DNS/proxy flow logs được thu thập, bảo vệ, giữ theo chính sách và có cảnh báo kết nối bất thường.
- [ ] Có runbook cô lập exfiltration, thu hồi credential, xác minh policy sau sự cố và xử lý trường hợp thiếu CNI enforcement.

## 14. Câu hỏi tự kiểm tra

1. Ingress và egress khác nhau ở góc độ khởi tạo kết nối ra sao? Vì sao ứng dụng cần bảo vệ cả hai?
2. `EXPOSE` trong Dockerfile và `docker run -p` khác nhau thế nào? Vì sao `-p 127.0.0.1:8080:80` có tác dụng thu hẹp bề mặt?
3. Kubernetes Service và NetworkPolicy thực hiện vai trò nào? Tạo ClusterIP có mặc nhiên chặn Pod khác không?
4. Nếu default-deny ingress/egress được bật cho cả namespace, tại sao allow egress của frontend tới API vẫn chưa đủ?
5. Khi nào dùng `podSelector`, `namespaceSelector` và `ipBlock`? Vì sao selector trong một item mang nghĩa AND?
6. Một policy cho phép mọi nguồn TCP 8080 mới xuất hiện: liệu default-deny ingress cũ còn chặn những nguồn này không?
7. Tại sao chính sách DNS có thể khác ở cluster dùng NodeLocal DNSCache?
8. Vì sao Kubernetes NetworkPolicy chuẩn không biểu diễn chính xác allowlist theo URL hoặc TLS certificate identity?
9. Trong lab, tại sao lại cấp egress cho `other` nhưng kết nối vẫn phải thất bại?
10. Nếu test deny thất bại vì `kubectl exec` bị từ chối bởi RBAC, bạn có thể kết luận NetworkPolicy hiệu quả không?
11. Nêu các dấu hiệu chứng minh CNI đang thực thi ingress và egress theo đúng chính sách.
12. Khi phát hiện Pod gọi endpoint ngoại vi bất thường, bạn sẽ thu thập dữ liệu và thu hẹp đường egress như thế nào?

## Tài liệu tham khảo

- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): NetworkPolicy ingress/egress, podSelector, namespaceSelector, ipBlock, logic AND/OR và giới hạn.
- [Kubernetes — Services](https://kubernetes.io/docs/concepts/services-networking/service/): ClusterIP, NodePort, LoadBalancer và cách định tuyến tới Pod.
- [Kubernetes — Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/): cơ chế định tuyến HTTP/TLS và phụ thuộc ingress controller.
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/): phân giải DNS trong cluster.
- [Docker — Publishing container ports](https://docs.docker.com/engine/network/port-publishing/): ý nghĩa publish, host binding và lưu ý bảo mật.
- [Docker — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): user-defined bridge và kết nối giữa container.
- [Docker Compose — Networks](https://docs.docker.com/reference/compose-file/networks/): định nghĩa network, `internal` và scope của dịch vụ.

**Ghi nhớ:** Kiểm soát ingress bảo vệ điểm vào, kiểm soát egress giới hạn hành động của workload sau khi bị xâm nhập. Với Docker, hãy thu hẹp port publish và host network; với Kubernetes, triển khai NetworkPolicy **default-deny + allowlist** đúng nguồn/đích/port, nhớ cơ chế cộng gộp và kiểm tra CNI. Chính sách chỉ đáng tin khi **đường được phép chạy được, đường trái phép bị chặn, và bằng chứng kiểm chứng được duy trì** trong vận hành.
