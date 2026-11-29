# Kiểm tra Service không có endpoint, sai cổng hoặc DNS không phân giải

## 1. Ba triệu chứng giống nhau, ba hướng điều tra khác nhau

Giả sử một Pod `checkout` gọi `http://catalog:80` nhưng ứng dụng báo lỗi kết nối. Người vận hành kiểm tra và thấy Service `catalog` vẫn tồn tại, có `CLUSTER-IP` và Deployment `catalog` có các Pod ở trạng thái `Running`. Có phải Kubernetes DNS đã hỏng? Chưa chắc. Kết quả lỗi ở phía client có thể đến từ nhiều lớp:

- **Service không có endpoint phục vụ:** selector không khớp label Pod, Pod chưa Ready, replica bằng 0 hoặc EndpointSlice chưa được đồng bộ. Tên DNS và ClusterIP vẫn có thể tồn tại, nhưng không có backend để nhận kết nối.
- **Sai cổng:** client gọi nhầm `Service port`, Service đặt sai `targetPort`, port được đặt tên không khớp với container port hoặc tiến trình chỉ listen trên `127.0.0.1` thay vì Pod IP.
- **DNS không phân giải:** tên Service/namespace sai, Pod dùng `dnsPolicy` không phù hợp, CoreDNS hoặc đường truy vấn DNS bị lỗi, hoặc NetworkPolicy chặn truy vấn DNS.

Ba trường hợp này có thể khiến client báo `connection refused`, `timeout`, `no such host` hoặc lỗi ứng dụng; **không nên kết luận nguyên nhân chỉ từ một câu báo lỗi**. Phải đi từ nơi request bắt đầu, xác định nó đang gọi **tên nào, IP nào, cổng nào, và từ namespace nào**, rồi kiểm tra từng lớp.

Bài thuộc chương **Service và DNS** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Chủ đề kết nối Pod, Deployment, Service, EndpointSlice, networking, readiness, RBAC và autoscaling để bạn triển khai, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn** và vận hành an toàn.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Vẽ và kiểm tra được đường **client → DNS → ClusterIP/Service → EndpointSlice → Pod IP:targetPort → tiến trình**.
2. Phân biệt **DNS không phân giải**, **Service không có endpoint Ready** và **port/bind address sai** bằng lệnh quan sát cụ thể.
3. Hiểu vì sao `Pod Running`, `Service tồn tại` hoặc `nslookup thành công` chưa đủ để kết luận request sẽ thành công.
4. Đọc `selector`, Pod labels, `readiness`, `Service.port`, `targetPort`, named port và điều kiện EndpointSlice.
5. Chẩn đoán DNS với `/etc/resolv.conf`, namespace, `dnsPolicy`, search domain và NetworkPolicy mà không tự sửa CoreDNS quá sớm.
6. Thực hiện lab cô lập, cố tình gây **ba loại lỗi** rồi khôi phục từng loại, không thay đổi CNI hoặc node.

## 2. Mô hình đường đi của một request nội bộ

Một Service có `type: ClusterIP` tạo điểm truy cập logic ổn định. Client thông thường gọi bằng tên Service, DNS phân giải sang ClusterIP, còn dataplane của cluster đưa traffic tới một backend Pod được chọn.

```mermaid
flowchart TD
    C["Client Pod: GET http://catalog:80"] --> DNS{"DNS phân giải catalog?"}
    DNS -->|Không| D["Kiểm tra tên/namespace/resolv.conf/CoreDNS"]
    DNS -->|Có, ClusterIP| S["Service catalog: port 80"]
    S --> E{"Có EndpointSlice chứa endpoint Ready?"}
    E -->|Không| F["Kiểm tra selector, Pod labels, readiness, replicas"]
    E -->|Có| P["Dataplane chuyển đến PodIP:targetPort"]
    P --> L{"Tiến trình listen đúng IP/port?"}
    L -->|Không| B["Kiểm tra port, named port, bind 127.0.0.1"]
    L -->|Có| N{"Policy/route/dataplane cho phép?"}
    N -->|Không| Q["Kiểm tra NetworkPolicy, CNI, node"]
    N -->|Có| OK["Ứng dụng nhận request; kiểm tra HTTP/TLS/auth"]
```

Sơ đồ là **trình tự chẩn đoán**, không có nghĩa DNS đứng trong đường đi của từng packet. Sau khi client đã phân giải và lưu cache kết quả, kết nối sử dụng IP/port; đường dữ liệu có thể do kube-proxy (iptables, nftables, IPVS tùy phiên bản/cấu hình), CNI/eBPF hoặc một cách triển khai khác xử lý.

### 2.1. Phân biệt các đối tượng

| Đối tượng | Nó lưu/đại diện điều gì? | Quan sát bằng |
| --- | --- | --- |
| **Service** | Tên, `ClusterIP`, `selector`, `port`, `targetPort`, chính sách traffic | `kubectl get/describe svc` |
| **Pod** | Địa chỉ Pod IP, label, trạng thái container và readiness | `kubectl get/describe pod` |
| **EndpointSlice** | Địa chỉ backend, port và các điều kiện như `ready`, `serving`, `terminating` | `kubectl get endpointslices -l kubernetes.io/service-name=...` |
| **CoreDNS/cluster DNS** | Phân giải tên dịch vụ theo namespace/domain | `nslookup`/`dig` từ Pod client, `resolv.conf` |
| **Dataplane** | Chuyển kết nối gửi tới Service IP/port sang backend | Kiểm tra kết nối thực và dữ liệu CNI/kube-proxy theo quyền |
| **NetworkPolicy** | Quy tắc cho phép/chặn traffic ingress/egress nếu CNI thực thi | `kubectl get networkpolicies` và test từ Pod nguồn |
| **Ứng dụng** | Tiến trình HTTP/TCP/UDP đang listen và phản hồi | Log, probe, test tới Pod IP:port |

Service có ClusterIP **không có nghĩa** nó tự chạy một container server. ClusterIP là **VIP logic**, còn ứng dụng vẫn chạy trong các Pod backend.

### 2.2. Một chuỗi kiểm tra chuẩn

Với Service tên `catalog` và namespace `storefront`, thứ tự ít rủi ro thường là:

```bash
# 1. Xác định context, namespace, tên đối tượng
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n storefront get svc catalog -o wide

# 2. Đọc selector và port
kubectl --context LAB_CONTEXT -n storefront describe svc catalog

# 3. Đọc EndpointSlice liên quan
kubectl --context LAB_CONTEXT -n storefront get endpointslices \
  -l kubernetes.io/service-name=catalog -o wide

# 4. Đọc các Pod được cho là backend, bao gồm label và readiness
kubectl --context LAB_CONTEXT -n storefront get pods --show-labels -o wide
```

Các lệnh chỉ là ví dụ; `LAB_CONTEXT` là placeholder. Chưa có những đối tượng đó trong bài lab cho đến mục 8. Trong production, bắt đầu bằng quyền **đọc** và xác minh context trước khi chạy bất kỳ lệnh thay đổi nào.

## 3. Trường hợp 1: Service không có endpoint

### 3.1. Selector khớp Pod label, không khớp tên Deployment

Ví dụ Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: storefront
spec:
  type: ClusterIP
  selector:
    app: catalog
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

Để controller tạo endpoint cho Service này, Pod trong namespace `storefront` phải mang label `app: catalog`. Label quan trọng là **`spec.template.metadata.labels` của Deployment**, không chỉ `metadata.labels` bên ngoài Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-deploy
  namespace: storefront
spec:
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: catalog
          image: example.invalid/catalog:v1
          ports:
            - containerPort: 8080
```

Đoạn Deployment trên **chỉ minh họa cấu trúc**; cần thêm các trường vận hành và image hợp lệ để chạy thực tế. Nếu Service chọn `app: catalog` nhưng Pod có `app: catalogue`, Service vẫn tồn tại mà tập backend do selector chọn **rỗng**.

**Kiểm tra:**

```bash
kubectl --context LAB_CONTEXT -n storefront get svc catalog \
  -o jsonpath='{.spec.selector}{"\n"}'
kubectl --context LAB_CONTEXT -n storefront get pods --show-labels
kubectl --context LAB_CONTEXT -n storefront get pods -l app=catalog -o wide
kubectl --context LAB_CONTEXT -n storefront get endpointslices \
  -l kubernetes.io/service-name=catalog -o yaml
```

Nếu lệnh `get pods -l app=catalog` không có kết quả, kiểm tra lại các label Pod thực tế và namespace. **Đừng vội sửa label trên Pod đang chạy**: với workload do Deployment/Helm/GitOps quản lý, thay đổi phải đi vào nguồn template/selector phù hợp để tránh bị reconciliation ghi đè.

### 3.2. Pod Running không đồng nghĩa Ready

Giả sử hai Pod có label đúng, nhưng một Pod đang chạy mà `READY 0/1`. Lý do có thể là:

- Readiness probe HTTP/TCP/exec/gRPC trả lỗi, timeout hoặc cấu hình nhầm port/path.
- Ứng dụng chưa khởi động xong, chưa load cấu hình/Secret, chưa kết nối dependency.
- Pod có **readiness gate** chưa thỏa.
- Container đang restart, bị OOMKilled hoặc gặp lỗi scheduling/image/volume.
- Pod đang chuẩn bị kết thúc, EndpointSlice đã chuyển condition phù hợp.

Kubernetes thông thường chỉ đưa **endpoint sẵn sàng** vào tập backend phục vụ lưu lượng mới. Trong EndpointSlice, ngoài địa chỉ còn có những condition như `ready`, `serving` và `terminating` để phản ánh vòng đời. Không được suy rằng một endpoint **còn xuất hiện trong YAML** thì nó đang được chọn nhận kết nối.

```bash
kubectl --context LAB_CONTEXT -n storefront get pods -l app=catalog -o wide
kubectl --context LAB_CONTEXT -n storefront describe pod TEN_POD
kubectl --context LAB_CONTEXT -n storefront get pod TEN_POD \
  -o jsonpath='{.status.conditions[?(@.type=="Ready")].status}{"\n"}'
```

`TEN_POD` là tên Pod thật từ lệnh `get pods`. Một Pod có nhiều container có thể ở trạng thái Running nhưng không Ready vì ít nhất một container bắt buộc chưa Ready; phải kiểm tra cả container statuses và readiness gates.

### 3.3. Scale về 0 hoặc rollout chưa có backend

Khi `replicas: 0`, Deployment không còn Pod backend, nhưng Service **không bị xóa** nếu nó là object riêng vẫn tồn tại. Với Service ClusterIP, tên DNS có thể vẫn phân giải được thành VIP; request không được phục vụ vì không có endpoint.

Trong RollingUpdate hoặc lúc node failure, có thể có khoảng thời gian tất cả Pod cũ rời tập Ready mà Pod mới chưa sẵn sàng. Khi đó dù `Service` và `Deployment` vẫn tồn tại, request có thể lỗi. Cần thiết kế `readinessProbe` đúng, đủ replica/capacity, chiến lược cập nhật và graceful shutdown.

### 3.4. Tránh nhầm Service không selector

Một Service **không có `spec.selector`** không nhất thiết bị cấu hình sai: nó có thể được dùng cho backend do người vận hành/controller quản lý **EndpointSlice thủ công**, ví dụ một dịch vụ nằm ngoài cụm. Không tự thêm selector khi chưa biết kiến trúc. Bài này tập trung vào Service **có selector**, với EndpointSlice được Kubernetes quản lý từ Pod labels.

### 3.5. EndpointSlice là nguồn quan sát chính

`kubectl get endpoints` vẫn gặp trong nhiều hướng dẫn cũ, nhưng API `Endpoints` là dạng legacy và có giới hạn biểu diễn, đặc biệt ở Service lớn. **Ưu tiên kiểm tra EndpointSlice**:

```bash
kubectl --context LAB_CONTEXT -n storefront get endpointslices \
  -l kubernetes.io/service-name=catalog
kubectl --context LAB_CONTEXT -n storefront get endpointslices \
  -l kubernetes.io/service-name=catalog -o yaml
```

Nếu không có EndpointSlice hoặc các Slice không chứa endpoint Ready, hãy phân biệt: **không có Pod được chọn**, **Pod được chọn nhưng chưa Ready**, **Service selectorless**, hay **controller đang đồng bộ**. Với Service có `publishNotReadyAddresses: true`, cách đánh dấu endpoint có thể khác mong đợi; tùy chọn đó thường dùng cho việc khám phá thành viên có trạng thái và **không phải biện pháp chữa readiness của web API**.

## 4. Trường hợp 2: sai Service port, targetPort hoặc địa chỉ bind

Một request TCP/HTTP cần đồng thời đúng ít nhất bốn yếu tố: **đích DNS/IP, port của Service, backend port và địa chỉ listener của tiến trình**.

### 4.1. `port` là cổng client gọi; `targetPort` là cổng backend

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: storefront
spec:
  type: ClusterIP
  selector:
    app: catalog
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
```

Với Service này, client gọi:

```text
http://catalog:80/
    |
    | Service IP : 80
    v
Pod IP : 8080
```

Nếu client gọi `http://catalog:8080` mà Service **không có port 8080**, kết nối có thể thất bại dù Pod vẫn listen 8080. Đây là lỗi **sai cổng client**, không phải lỗi DNS hay selector.

Ngược lại, nếu Service port vẫn là `80` nhưng `targetPort: 9090` trong khi ứng dụng chỉ listen `8080`, EndpointSlice vẫn có thể chứa các Pod Ready, nhưng dữ liệu được gửi tới **port backend sai**. Vì thế **có endpoint Ready chưa đủ đảm bảo ứng dụng nhận đúng port**.

### 4.2. Named targetPort và port của container

Service có thể khai báo:

```yaml
ports:
  - name: http
    port: 80
    targetPort: http
```

Pod backend cần tên port tương ứng:

```yaml
containers:
  - name: api
    image: example.invalid/catalog:v1
    ports:
      - name: http
        containerPort: 8080
        protocol: TCP
```

Named `targetPort: http` cho phép Kubernetes giải quyết tên port ở Pod được chọn. Nếu tên khác nhau (`http` ở Service nhưng `web` ở Pod), backend port có thể không được xác định đúng. Đọc **EndpointSlice `ports`** để xem port đã được giải quyết, đồng thời đọc `spec.containers[].ports` của Pod.

Khai báo `containerPort: 8080` **không tự mở socket TCP**. Ứng dụng vẫn phải chạy server ở port thực tế. Với số port cụ thể `targetPort: 8080`, metadata `containerPort` không phải điều kiện để kernel mở listener, nhưng khai báo đúng giúp probe, named port và quản trị rõ ràng hơn.

### 4.3. `127.0.0.1` không phải Pod IP

Trong Pod có network namespace riêng, tiến trình bind `127.0.0.1:8080` chỉ nghe trên **loopback của Pod**. Container khác **cùng Pod** có thể gọi localhost; Service thì thông thường chuyển traffic tới **Pod IP:8080**, không phải loopback.

| Ứng dụng bind | Container cùng Pod gọi `127.0.0.1:8080` | Pod khác gọi `PodIP:8080` | Qua Service trỏ `targetPort: 8080` |
| --- | --- | --- | --- |
| `127.0.0.1:8080` | Có thể thành công | Thường **không** | Thường **không** |
| `0.0.0.0:8080` | Có thể thành công | Có thể, nếu route/policy cho phép | Có thể, nếu endpoint/port/policy đúng |
| `PodIP:8080` | Không nhất thiết qua loopback | Có thể | Có thể |

`0.0.0.0` nghĩa là **mọi interface IPv4 trong network namespace hiện tại**, không phải mọi node của cluster. Với IPv6/dual-stack, phải xem listener và cấu hình socket riêng.

Một readiness probe kiểu HTTP/TCP thường do kubelet kiểm tra trên Pod IP và port đã cấu hình. Server chỉ nghe loopback có thể khiến probe fail. Nếu readiness probe kiểm tra một endpoint khác đang tốt, Pod có thể Ready nhưng Service port chính vẫn sai; **probe phải thực sự xác minh chức năng phục vụ cần thiết**.

### 4.4. TCP, UDP và TLS/HTTP là các lớp khác nhau

- TCP Service đến backend chỉ nghe UDP trên cùng số port **không hoạt động** như mong đợi.
- TCP kết nối thành công không chứng minh đường dẫn HTTP hợp lệ; `404` có thể là route/path ứng dụng.
- `503` có thể do proxy/gateway hoặc chính backend; **không coi 503 là bằng chứng chắc chắn Service hết endpoint**.
- HTTPS tới HTTP backend (hoặc ngược lại) có thể báo TLS handshake/protocol error dù DNS, endpoint và port đều đúng.
- `connection refused` thường chỉ ra không có listener hoặc dataplane từ chối kết nối; `timeout` có thể liên quan policy, route, packet drop, backend nghẽn hoặc endpoint không phản hồi.

## 5. Trường hợp 3: DNS Service không phân giải

### 5.1. Tên ngắn, namespace và cluster domain

Kubernetes thường cấu hình DNS cho Pod với search domains cho namespace hiện tại. Service `catalog` trong namespace `storefront` có tên đầy đủ dạng:

```text
catalog.storefront.svc.<cluster-domain>
```

Với cluster domain thường thấy `cluster.local`, tên có thể là:

```text
catalog.storefront.svc.cluster.local
```

**Không giả định mọi cluster dùng `cluster.local`.** Tên domain thật có thể khác. Trong Pod có `dnsPolicy: ClusterFirst` thông thường:

| Pod client | Tên gọi | Kỳ vọng |
| --- | --- | --- |
| Cùng namespace `storefront` | `catalog` | Thường phân giải tới Service `catalog` |
| Namespace `checkout` | `catalog` | Tìm trong `checkout` trước; **không tự trỏ sang `storefront`** |
| Namespace `checkout` | `catalog.storefront` | Thường tìm đúng Service ở namespace `storefront` |
| Bất kỳ namespace phù hợp DNS cluster | `catalog.storefront.svc` | Dùng dạng có cả namespace và `svc` |
| Khi biết domain thực | `catalog.storefront.svc.cluster.local.` | Ví dụ FQDN tuyệt đối nếu domain thật là `cluster.local` |

Dấu chấm cuối FQDN `...local.` biểu thị tên tuyệt đối, tránh search suffix không cần thiết. Tuy nhiên, trong vận hành thông thường dùng `service.namespace` hoặc tên FQDN dựa theo cấu hình thực tế là đủ.

### 5.2. DNS hoạt động không đồng nghĩa Service có endpoint

Với Service **ClusterIP** bình thường, DNS thường trả Service VIP **ngay cả khi không có Pod Ready**. Điều này khác headless Service (`clusterIP: None`), nơi DNS phục vụ khám phá các endpoint trực tiếp và kết quả có thể phụ thuộc tập endpoint/ready condition.

Do đó:

- `nslookup catalog` trả ClusterIP: **chỉ chứng minh bước phân giải tên**, chưa chứng minh kết nối ứng dụng.
- `wget http://catalog` lỗi: cần kiểm tra cả EndpointSlice, port và ứng dụng.
- `nslookup catalog` không ra địa chỉ: tập trung vào **tên, namespace và đường DNS** trước khi sửa port.

### 5.3. Đọc `/etc/resolv.conf` của đúng Pod client

```bash
kubectl --context LAB_CONTEXT -n storefront exec pod/TEN_CLIENT_POD -- cat /etc/resolv.conf
```

Ví dụ cấu trúc:

```text
nameserver 10.96.0.10
search storefront.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
```

Địa chỉ nameserver và domain là **ví dụ**, không phải giá trị áp dụng cho mọi cluster; một số môi trường dùng NodeLocal DNSCache hoặc DNS khác. `search` giúp resolver thử tên trong các domain tương ứng; `ndots` ảnh hưởng thứ tự thử tên. Không nên suy rằng một tên không chấm được resolver xử lý y hệt ở Pod `dnsPolicy: Default` hoặc `None`.

### 5.4. `dnsPolicy`, `dnsConfig` và Pod hostNetwork

| Cấu hình DNS Pod | Điều cần chú ý |
| --- | --- |
| `ClusterFirst` | Thường phù hợp cho Pod thông thường cần phân giải Service Kubernetes |
| `Default` | Kế thừa cơ chế DNS của node theo chính sách kubelet; có thể không có search domain cho Service |
| `None` + `dnsConfig` | Chỉ dùng cấu hình resolver tự khai báo; sai nameserver/search sẽ làm Service không phân giải |
| `ClusterFirstWithHostNet` | Dành cho Pod dùng `hostNetwork: true` khi cần cluster DNS theo cấu hình |

Không đổi mọi Pod thành `hostNetwork: true` để giải quyết DNS: việc này thay đổi namespace mạng, phạm vi port và bề mặt bảo mật của node. Ưu tiên kiểm tra cấu hình DNS đúng theo thiết kế workload.

### 5.5. Phân biệt NXDOMAIN, SERVFAIL và timeout

| Biểu hiện DNS | Ý nghĩa thường gặp | Bước tiếp theo |
| --- | --- | --- |
| `NXDOMAIN` / `no such host` | Tên được hỏi không tồn tại theo đường phân giải đó | So tên Service/namespace, domain, search, loại Service |
| `SERVFAIL` | Resolver không xử lý được yêu cầu | Kiểm tra CoreDNS/log/plugin/upstream tùy kiến trúc |
| `connection timed out; no servers could be reached` | Client không nhận phản hồi DNS | Kiểm tra nameserver, kube-dns Service, NetworkPolicy, CNI và node |
| Tên ngoài Internet không phân giải nhưng Service nội bộ được | Upstream/forwarder/egress DNS có vấn đề | Kiểm tra cấu hình DNS forwarding và egress, không sửa Service selector |
| Chỉ một Pod lỗi DNS | `dnsPolicy`, `dnsConfig`, network namespace hoặc NetworkPolicy theo Pod | So spec và `resolv.conf` với Pod khỏe |
| Tên Service cũ tiếp tục được trả về | DNS caching hoặc cấu hình ngoài Kubernetes | Xem TTL, resolver/client cache và lifecycle Service |

**Một điểm quan trọng:** BusyBox `nslookup` không phản ánh hoàn toàn hành vi của mọi runtime DNS resolver. Với Java, Go, glibc hoặc musl, caching/search/timeout có thể khác; khi sự cố chỉ xảy ra trong ứng dụng, cần kiểm tra cả cơ chế DNS cache và timeout của client.

### 5.6. Bằng chứng tối thiểu để khoanh vùng DNS

Từ **chính Pod phát sinh lỗi**, thử một tên Service đã biết và tên cần kiểm tra:

```bash
kubectl --context LAB_CONTEXT -n storefront exec pod/TEN_CLIENT_POD -- nslookup kubernetes.default
kubectl --context LAB_CONTEXT -n storefront exec pod/TEN_CLIENT_POD -- nslookup catalog.storefront.svc
kubectl --context LAB_CONTEXT -n storefront exec pod/TEN_CLIENT_POD -- cat /etc/resolv.conf
```

`kubernetes.default` thường là Service API server có trong cluster, có thể giúp biết resolver có phân giải dịch vụ nội bộ nói chung hay không; không giả định nó sẽ xác thực được truy cập API. Nếu `kubernetes.default` phân giải tốt nhưng `catalog.storefront.svc` không, ưu tiên kiểm tra tên/Service/namespace. Nếu cả hai đều fail từ Pod đó, chuyển sang DNS policy, server và đường mạng.

Với quyền đọc được cấp, kiểm tra DNS cluster:

```bash
kubectl --context LAB_CONTEXT -n kube-system get service kube-dns
kubectl --context LAB_CONTEXT -n kube-system get pods
```

Tên Service `kube-dns` và vị trí thành phần DNS ở `kube-system` là **thông dụng**, không bắt buộc với mọi Kubernetes distribution. Nếu không có hoặc `Forbidden`, xác minh kiến trúc/đề nghị người quản trị xem thay vì tự cài/xóa CoreDNS.

## 6. Chẩn đoán từ client đến backend: ma trận quyết định

Hãy dùng **hai phép thử độc lập** khi có thể:

1. **Tên Service → ClusterIP:** xác định DNS có trả VIP không.
2. **Pod IP:targetPort → ứng dụng:** xác định backend có thật sự nhận traffic trực tiếp không.

Sau đó gọi **ClusterIP:Service port** để kiểm tra lớp Service dataplane.

| DNS | EndpointSlice Ready | Gọi trực tiếp `PodIP:targetPort` | Gọi `Service:port` | Hướng nghi ngờ |
| --- | --- | --- | --- | --- |
| Không | Có | Thành công | Không qua tên | Tên/namespace/resolver/DNS path |
| Có | Không | Không có Pod phù hợp hoặc Pod chưa Ready | Thất bại | Selector, label, replicas, readiness |
| Có | Có | Thất bại | Thất bại | Sai backend port/bind, network policy, Pod process |
| Có | Có | Thành công | Thất bại | Sai Service port, dataplane, policy, Service spec |
| Có | Có | Thành công | Thành công | Lớp mạng chính hoạt động; điều tra HTTP/TLS/auth hoặc lỗi không liên tục |

Ma trận là **gợi ý điều tra**, không thay thế việc kiểm tra NetworkPolicy và timing: lưu lượng gửi **trực tiếp Pod IP** cũng có thể bị policy chặn; Pod IP/endpoint có thể thay ngay giữa hai lần đo.

### 6.1. Đọc lỗi client đúng lớp

| Phản hồi client | Điều có thể suy ra | Điều chưa thể suy ra |
| --- | --- | --- |
| `Could not resolve host` / `no such host` | Client chưa lấy được địa chỉ cho tên này | Không chứng minh CoreDNS hỏng toàn cluster |
| `Connection refused` | Có phản hồi từ đường kết nối rằng không thể thiết lập phiên với listener | Chưa xác định chính xác do thiếu endpoint, port sai hay policy reject |
| `Connection timed out` | Client không thiết lập kết nối trước timeout | Chưa phân biệt packet drop, route, backend nghẽn hay policy |
| `HTTP 404` | Có ít nhất một HTTP server trả lời | Có thể route/path sai, không nhất thiết là lỗi Service |
| `HTTP 503` | Thành phần HTTP trả lời không thể phục vụ | Có thể từ gateway/sidecar/backend, không xác định trực tiếp lỗi EndpointSlice |
| `TLS handshake failure` | Có vấn đề tương thích/niềm tin/chứng chỉ/protocol TLS | Không tự kết luận selector hoặc DNS sai |

Khi debug, ghi lại **URL đầy đủ, protocol, port, nguồn request, kết quả DNS, trạng thái Service/EndpointSlice và timestamp**. Những dữ kiện này hữu ích hơn một ảnh chụp cột `STATUS=Running`.

### 6.2. Quy tắc thử nghiệm an toàn

- Ưu tiên lệnh `get`, `describe`, `logs` và truy vấn DNS/HTTP không có tác dụng phụ.
- Không dùng request ghi dữ liệu vào API production để kiểm tra kết nối. Nên có health/read-only endpoint hoặc môi trường thử nghiệm.
- Không `kubectl delete` Service/Pod, sửa kube-proxy/CNI hay tắt NetworkPolicy khi chưa có bằng chứng.
- Không thêm `privileged`, `hostNetwork` hoặc quyền `cluster-admin` chỉ để “truy cập được”.
- Với cluster quản lý qua GitOps/Helm, sửa **nguồn trạng thái mong muốn** sau khi tìm đúng nguyên nhân; patch trực tiếp chỉ nên dùng trong lab hoặc quy trình khẩn cấp được phê duyệt.

## 7. Những cấu hình đặc biệt dễ làm kết quả khó hiểu

### 7.1. EndpointSlice có endpoint nhưng điều kiện `ready=false`

EndpointSlice không chỉ là danh sách địa chỉ. Trong rollout/termination, endpoint có thể được đánh dấu `ready=false`, `terminating=true` hoặc `serving` theo hành vi API và phiên bản. Một Service có thể có các endpoint trong YAML nhưng không có backend **được chọn cho traffic mới**. Kiểm tra cả điều kiện thay vì chỉ đếm địa chỉ.

### 7.2. `publishNotReadyAddresses`

Service có `publishNotReadyAddresses: true` yêu cầu công bố những địa chỉ endpoint chưa Ready theo mục tiêu discovery nhất định, thường cho hệ thống có trạng thái cần bootstrap peer. Không bật tùy chọn này để che readiness probe đang lỗi: nó có thể đưa request tới Pod chưa phục vụ được.

### 7.3. NetworkPolicy và CNI

Khi cả Pod IP và ClusterIP đều timeout, có thể do NetworkPolicy, CNI hoặc node firewall, không chỉ do Service spec. NetworkPolicy cần **CNI hỗ trợ thực thi**; một object NetworkPolicy tồn tại không bảo đảm policy đang được thực thi giống nhau ở mọi cluster.

Khi DNS timeout, nhớ rằng DNS cũng là traffic mạng: có thể cần egress cho UDP/TCP port 53 đến DNS resolver của cluster, tùy kiến trúc. Một policy chỉ cho HTTP egress đôi khi làm client không phân giải được Service.

### 7.4. `internalTrafficPolicy: Local` và topology

Một Service cấu hình `internalTrafficPolicy: Local` có thể chỉ dùng backend **trên cùng node** với traffic nguồn theo phạm vi áp dụng. Nếu node nguồn không có endpoint local đủ điều kiện, request có thể lỗi **dù EndpointSlice có endpoint Ready ở node khác**. Đừng mặc định mọi Service có thể chuyển đến tất cả endpoint của cluster; xem thêm `internalTrafficPolicy`, topology hints và các policy liên quan.

### 7.5. Giao thức và nhiều cổng

Nếu Service có nhiều port, mỗi `ports[]` phải khai báo tên theo quy định. Khi `targetPort` là tên, việc resolve phụ thuộc port name/protocol trên Pod. Một Service TCP không tự phục vụ UDP. Khi có nhiều ứng dụng/sidecar trong Pod, phải biết container nào listen port mục tiêu, không suy từ tên container.

### 7.6. Headless Service và selectorless Service

Với **ClusterIP**, DNS thường trả VIP dù không có backend. Với **Headless** (`clusterIP: None`), DNS thường dựa trên endpoint addresses; khi không có endpoint phù hợp, kết quả DNS có thể trống/NXDOMAIN. Với **selectorless Service**, EndpointSlice cần được quản lý thủ công hoặc bởi controller riêng, vì không có selector để Kubernetes tự chọn Pod. Cách debug phụ thuộc loại Service, không dùng duy nhất quy trình selector cho mọi trường hợp.

### 7.7. Port-forward thành công không bảo đảm Service hoạt động

`kubectl port-forward` tạo tunnel debug qua Kubernetes API đến Pod theo cơ chế riêng; nó không nhất thiết đi qua cùng đường Service VIP/EndpointSlice, có thể truy cập một process chỉ bind localhost. Dùng port-forward là tiện ích kiểm tra tiến trình, nhưng phải **thử từ một Pod client khác bằng DNS/Service IP** mới kiểm tra đúng đường nội bộ cluster.

## 8. Lab: tái hiện và sửa ba lỗi trên một Service ClusterIP

### 8.1. Mục tiêu, an toàn và lộ trình

Lab dùng **một namespace riêng `svc-dns-diag-lab`**, Deployment HTTP hai replica, Service ClusterIP và Pod client. Ban đầu hệ thống hoạt động đúng. Sau đó:

1. **Lỗi không endpoint:** cố tình đổi selector Service thành label không tồn tại, quan sát EndpointSlice và request rồi khôi phục.
2. **Lỗi sai port:** trước hết gọi nhầm Service port, sau đó cố tình đặt `targetPort: 9090` trong khi server nghe `8080`, quan sát và khôi phục.
3. **Lỗi DNS:** cố tình gọi một **tên Service không tồn tại**, phân biệt với tên đúng; dùng `/etc/resolv.conf` để hiểu namespace/search domain.

Chỉ áp dụng trên **kind/minikube hoặc cluster lab được cấp phép**, không áp dụng trên production. Lệnh `kubectl patch` ở các bước thực nghiệm **chỉ sửa Service trong namespace lab**; không sửa CoreDNS, CNI, Node, NetworkPolicy hoặc host networking.

Các khối lệnh được viết theo cú pháp **shell POSIX/Bash**. Nếu dùng Windows PowerShell, cách escape JSON trong `kubectl patch -p` khác; phải chuyển dấu nháy cho phù hợp, không dán nguyên chuỗi vào PowerShell rồi đoán kết quả.

### 8.2. Kiểm tra context và namespace trước khi tạo

`LAB_CONTEXT` là placeholder, phải thay bằng context thật:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get nodes -o wide
kubectl --context LAB_CONTEXT get namespace svc-dns-diag-lab
```

Nếu namespace chưa tồn tại, `NotFound` là bình thường. Nếu tên đã được người khác dùng, **không áp dụng đè và không xóa namespace**; chọn tên khác và thay nhất quán trong manifest/lệnh. Cần quyền tạo Namespace, Deployment, Service, Pod, ConfigMap và quyền đọc/`exec` trên Pod. Không yêu cầu quyền admin toàn cluster cho nội dung lab.

### 8.3. Manifest đầy đủ: backend, Service và Pod client

Lưu nội dung sau thành `service-dns-diagnosis.yaml` trên máy thử nghiệm:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: svc-dns-diag-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: echo-page
  namespace: svc-dns-diag-lab
data:
  index.html: |
    hello-from-echo-api
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: echo-api
  namespace: svc-dns-diag-lab
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: echo-api
  template:
    metadata:
      labels:
        app: echo-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 65534
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: web
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              exec httpd -f -p 0.0.0.0:8080 -h /www
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          volumeMounts:
            - name: echo-page
              mountPath: /www
              readOnly: true
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: echo-page
          configMap:
            name: echo-page
---
apiVersion: v1
kind: Service
metadata:
  name: echo-api
  namespace: svc-dns-diag-lab
spec:
  type: ClusterIP
  selector:
    app: echo-api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
---
apiVersion: v1
kind: Pod
metadata:
  name: dns-client
  namespace: svc-dns-diag-lab
  labels:
    role: diagnostic-client
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 36000"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

**Giải thích manifest:**

- Deployment có hai Pod, mỗi Pod chạy BusyBox `httpd` ở `0.0.0.0:8080`; listener nhận request đến **Pod IP:8080**.
- ConfigMap cung cấp tệp `index.html` chỉ đọc, không có credential. Vì server không tạo file, container có `readOnlyRootFilesystem: true` và chạy non-root.
- Readiness probe HTTP kiểm tra đúng port 8080. Pod có label `app: echo-api` để Service chọn.
- Service cung cấp **port 80** cho client và chuyển tới **targetPort 8080** của Pod backend.
- Pod `dns-client` chạy riêng, không mở Service port, được dùng để thử DNS/HTTP từ đúng góc nhìn client.
- Namespace áp dụng Pod Security `restricted`; Pod không dùng `hostNetwork`, `hostPath`, privileged hoặc token Kubernetes API.

### 8.4. Đường chuẩn: xác nhận tất cả hoạt động

```bash
kubectl --context LAB_CONTEXT apply -f service-dns-diagnosis.yaml
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  rollout status deployment/echo-api --timeout=180s
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  wait --for=condition=Ready pod/dns-client --timeout=120s
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab get deployments,pods,services -o wide
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab get endpointslices \
  -l kubernetes.io/service-name=echo-api -o wide
```

Kỳ vọng: Deployment có **2 replica Ready**, Service `echo-api` có một ClusterIP và EndpointSlice có hai backend Ready (dữ liệu có thể cần chút thời gian để đồng bộ). Lấy DNS và gọi HTTP:

```bash
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- nslookup echo-api
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- wget -q -T 3 -O - http://echo-api:80/
```

Kết quả HTTP minh họa:

```text
hello-from-echo-api
```

Đây là **mốc hoạt động đúng** để so với các lỗi cố ý tạo sau đó. Nếu baseline chưa hoạt động, đọc Events, Service, EndpointSlice, Pod readiness và logs trước khi đi tiếp; không tạo thêm lỗi để “thử cho đủ”.

### 8.5. Lỗi A: đổi selector để Service không có endpoint

Chỉ trong namespace lab, cố tình đổi `spec.selector.app` sang nhãn không có Pod nào mang:

```bash
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab patch service echo-api \
  --type=merge -p '{"spec":{"selector":{"app":"no-such-backend"}}}'
```

Đọc lại Service và EndpointSlice:

```bash
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  get service echo-api -o jsonpath='{.spec.selector}{"\n"}'
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  get pods --show-labels -o wide
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  get endpointslices -l kubernetes.io/service-name=echo-api -o yaml
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- nslookup echo-api
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- wget -T 3 -O - http://echo-api:80/
```

Sau khi EndpointSlice controller/dataplane đồng bộ, **không còn endpoint Ready phù hợp với selector**. Lệnh `wget` được kỳ vọng **thất bại**; thông báo cụ thể có thể là refused/timeout tùy dataplane. Tuy nhiên, `nslookup echo-api` vẫn có thể trả **ClusterIP**, chứng minh **DNS tốt không đồng nghĩa Service có backend**. Một kết nối cũ có thể sống trong thời gian ngắn do conntrack; lab dùng request mới và quan sát EndpointSlice trước khi kết luận.

Khôi phục selector:

```bash
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab patch service echo-api \
  --type=merge -p '{"spec":{"selector":{"app":"echo-api"}}}'
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  get endpointslices -l kubernetes.io/service-name=echo-api -o wide
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- wget -q -T 3 -O - http://echo-api:80/
```

Chỉ chuyển bài thử tiếp theo sau khi HTTP hoạt động lại.

### 8.6. Lỗi B1: client gọi nhầm Service port

Service đang khai báo `port: 80` và `targetPort: 8080`. Thử gọi sai:

```bash
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- wget -T 3 -O - http://echo-api:8080/
```

Lệnh được kỳ vọng **thất bại** do Service **không công bố port 8080**. Đây là lỗi **cách client gọi Service**, không phải lỗi Pod backend đang listen ở 8080.

Đối chứng ngay:

```bash
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- wget -q -T 3 -O - http://echo-api:80/
```

Nó phải trả `hello-from-echo-api`. Khi debug, đừng đọc `containerPort` của Pod rồi mặc định đó là port mà client phải gọi trên Service.

### 8.7. Lỗi B2: đổi `targetPort` sang cổng không có listener

Vẫn trong lab, đổi chỉ Service `targetPort` từ 8080 sang 9090:

```bash
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab patch service echo-api \
  --type=merge \
  -p '{"spec":{"ports":[{"name":"http","port":80,"targetPort":9090,"protocol":"TCP"}]}}'
```

Quan sát:

```bash
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab get service echo-api -o yaml
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  get endpointslices -l kubernetes.io/service-name=echo-api -o yaml
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  get pods -l app=echo-api -o wide
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- nslookup echo-api
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- wget -T 3 -O - http://echo-api:80/
```

Kỳ vọng:

- DNS vẫn trả **ClusterIP**.
- Pod vẫn có thể **Ready** vì readiness probe kiểm tra đúng port 8080 của container.
- EndpointSlice có thể vẫn có các địa chỉ Pod Ready, nhưng **port đích cho Service đã chuyển thành 9090**, nơi không có process listen.
- Client gọi `Service:80` thất bại do dữ liệu được đưa tới **PodIP:9090**, không phải vì DNS hay thiếu Pod.

Đối chứng gọi trực tiếp **PodIP:8080** từ client (thay `WEB_POD_IP` bằng IP thật từ `get pods -o wide`):

```bash
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- wget -q -T 3 -O - http://WEB_POD_IP:8080/
```

Nếu Pod IP:8080 hoạt động trong khi Service:80 thất bại, đây là bằng chứng rất mạnh rằng **mạng Pod và ứng dụng bình thường, vấn đề nằm ở cấu hình Service port/targetPort hoặc dataplane**.

Khôi phục:

```bash
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab patch service echo-api \
  --type=merge \
  -p '{"spec":{"ports":[{"name":"http","port":80,"targetPort":8080,"protocol":"TCP"}]}}'
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- wget -q -T 3 -O - http://echo-api:80/
```

Nếu request chưa phục hồi ngay, đợi Service/EndpointSlice/dataplane hội tụ, đọc Pod/Service lại. Không xóa Service để “ép cập nhật” khi chỉ cần sửa spec.

### 8.8. Lỗi C: gọi tên DNS không tồn tại

Đây là phép thử DNS **không sửa CoreDNS và không thay Service**:

```bash
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- nslookup echo-api-typo
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- nslookup echo-api
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- nslookup echo-api.svc-dns-diag-lab.svc
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- cat /etc/resolv.conf
```

Kỳ vọng `echo-api-typo` không phân giải trong DNS Kubernetes chuẩn, trong khi `echo-api` và tên có namespace phân giải thành công. Nếu môi trường có wildcard DNS hoặc chính sách chuyển tiếp đặc biệt, kết quả của typo có thể khác; hãy quan sát tên và IP được trả về, không phụ thuộc tuyệt đối vào một chuỗi lỗi.

Để phân biệt **DNS đang lỗi hay chỉ tên sai**, thử tên Service đã biết:

```bash
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- nslookup kubernetes.default
```

Nếu `kubernetes.default` và `echo-api` phân giải được, lỗi `echo-api-typo` là **lỗi tên được yêu cầu**, không phải CoreDNS chết toàn cluster. Để chẩn đoán tên Service ở namespace khác, thử `service.namespace` thay vì dùng tên ngắn và dựa vào search domain.

### 8.9. Kiểm tra lại sau khi khôi phục toàn bộ

```bash
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  get service echo-api -o yaml
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  get pods -l app=echo-api -o wide
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  get endpointslices -l kubernetes.io/service-name=echo-api -o yaml
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- nslookup echo-api
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  exec pod/dns-client -c client -- wget -q -T 3 -O - http://echo-api:80/
```

Các dấu hiệu kết thúc lab thành công: **selector `app: echo-api`**, Service port **80**, targetPort **8080**, Pod backend Ready, EndpointSlice có endpoint Ready và client nhận **`hello-from-echo-api`**. Trong cluster thực, đây chỉ là kiểm chứng lớp mạng; ứng dụng còn cần kiểm tra nghiệp vụ và SLO.

### 8.10. Dọn dẹp có kiểm soát

Chỉ xóa namespace nếu `svc-dns-diag-lab` **do bạn tạo cho bài và không chứa tài nguyên của người khác**:

```bash
kubectl --context LAB_CONTEXT get namespace svc-dns-diag-lab
kubectl --context LAB_CONTEXT -n svc-dns-diag-lab \
  get deployments,pods,services,configmaps
kubectl --context LAB_CONTEXT delete namespace svc-dns-diag-lab --wait=false
kubectl --context LAB_CONTEXT \
  wait --for=delete namespace/svc-dns-diag-lab --timeout=120s
```

Nếu namespace được chia sẻ, chỉ xóa **Deployment `echo-api`, Service `echo-api`, ConfigMap `echo-page`, Pod `dns-client`** do lab tạo sau khi xác minh owner. Không xóa namespace chia sẻ. Lab không tạo PVC, Secret, LoadBalancer, hostPort hoặc thay đổi tài nguyên mạng cấp cluster; file YAML ở máy local không bị xóa bằng lệnh này.

## 9. Runbook production: sửa đúng lớp và tránh tạo sự cố thứ cấp

### 9.1. Nhóm lệnh kiểm tra tối thiểu

Chỉ chạy khi đã xác minh context/namespace và được cấp quyền. Thay `NAMESPACE`, `SERVICE` và `POD` bằng giá trị thật:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n NAMESPACE get svc SERVICE -o wide
kubectl --context LAB_CONTEXT -n NAMESPACE describe svc SERVICE
kubectl --context LAB_CONTEXT -n NAMESPACE get endpointslices \
  -l kubernetes.io/service-name=SERVICE -o yaml
kubectl --context LAB_CONTEXT -n NAMESPACE get pods --show-labels -o wide
kubectl --context LAB_CONTEXT -n NAMESPACE describe pod POD
kubectl --context LAB_CONTEXT -n NAMESPACE get events \
  --sort-by=.metadata.creationTimestamp
```

Từ một Pod client đã được phê duyệt dùng công cụ DNS/HTTP:

```bash
kubectl --context LAB_CONTEXT -n NAMESPACE exec pod/CLIENT_POD -- cat /etc/resolv.conf
kubectl --context LAB_CONTEXT -n NAMESPACE exec pod/CLIENT_POD -- nslookup SERVICE
kubectl --context LAB_CONTEXT -n NAMESPACE exec pod/CLIENT_POD -- wget -T 3 -O - http://SERVICE:80/
```

`CLIENT_POD` là placeholder. Lệnh `exec`/`logs` cần các quyền subresource phù hợp, và container phải có binary tương ứng. Không chỉnh securityContext thành privileged hoặc cấp Role `cluster-admin` để khắc phục thiếu quyền debug. Với Pod production có credential trong env, **không in toàn bộ env** hay đưa nội dung log không được lọc vào ticket công khai.

### 9.2. Trình tự ra quyết định

1. **Xác minh scope:** client nguồn, namespace, Service name, endpoint URL, port, protocol, thời điểm lỗi, Deployment/rollout liên quan.
2. **Chứng minh DNS:** cùng Pod bị lỗi có phân giải được `SERVICE.NAMESPACE` không? Các Service nội bộ khác có phân giải được không? `dnsPolicy` và `resolv.conf` là gì?
3. **Chứng minh Service spec:** đúng `type`, selector, port/targetPort, protocol, traffic policy không?
4. **Chứng minh backend:** selector chọn đúng Pod labels không, Pod Ready không, EndpointSlice có địa chỉ/port/conditions như mong đợi không?
5. **Chứng minh listener:** thử Pod IP:targetPort, kiểm tra bind `0.0.0.0`/Pod IP, HTTP path/TLS và readiness.
6. **Chứng minh dataplane:** nếu Pod IP thành công nhưng Service VIP lỗi, điều tra kube-proxy/CNI/eBPF, routing, conntrack, NetworkPolicy, node topology theo quyền.
7. **Sửa có kiểm soát:** thay manifest/Helm/GitOps tại nguồn; đánh giá ảnh hưởng nếu cần thay selector, port, DNS hoặc rollout backend.
8. **Xác nhận phục hồi:** request từ đúng client, tỷ lệ lỗi/latency, backend Ready, EndpointSlice, lịch sử thay đổi và regression sau rollout.

### 9.3. Những thao tác không nên làm vội

- Không **xóa và tạo lại Service** vì có thể làm đổi ClusterIP, phá client hardcode và tăng gián đoạn.
- Không **scale lên nhiều replica** để chữa lỗi selector/targetPort sai; Pod mới vẫn chịu cấu hình sai.
- Không **tắt readiness probe** để ép Pod nhận traffic khi ứng dụng chưa phục vụ được.
- Không **bật `publishNotReadyAddresses`** chỉ để che tập endpoint Ready rỗng.
- Không xóa/hủy NetworkPolicy, sửa kube-proxy, flush iptables/nftables, can thiệp route/CNI hay restart CoreDNS toàn cluster khi chưa khoanh vùng và có runbook.
- Không biến Service thành NodePort/LoadBalancer chỉ vì DNS nội bộ chưa phân giải.
- Không đặt nhiều bản cấu hình trái ngược giữa GitOps và lệnh patch trực tiếp trên cluster sản xuất.

## 10. Các tình huống thường gặp ngoài lab

### 10.1. Service chọn sai label sau khi đổi chart Helm

Chart mới đổi Pod label từ `app: payments` sang `app.kubernetes.io/name: payments`, nhưng Service selector vẫn dùng `app: payments`. Deployment báo Ready, DNS Service vẫn phân giải, nhưng EndpointSlice không còn backend.

**Cách xử lý:** so `spec.selector` của Service với `spec.template.metadata.labels` của Deployment/Pod và xác minh EndpointSlice. Sửa ở chart/source configuration, kiểm tra rollout và không tự sửa selector của Deployment đang có theo cách vi phạm trường bất biến.

### 10.2. Service còn EndpointSlice nhưng request timeout

Một backend Pod đang Ready, EndpointSlice ghi đúng IP, nhưng ứng dụng chỉ listen `127.0.0.1:8080` hoặc Service đưa traffic đến port 8081. Lệnh `kubectl exec` vào cùng Pod rồi gọi localhost thành công, khiến người vận hành tưởng networking bị lỗi.

**Cách xử lý:** test từ **Pod khác** qua Pod IP:targetPort, kiểm tra listener bind và Service `targetPort`. Không dùng kết quả localhost cùng Pod thay cho kết nối từ client.

### 10.3. DNS cùng namespace hoạt động, khác namespace lỗi

Pod trong `backend` gọi `http://billing` thành công, nhưng Pod trong `frontend` gọi cùng tên không phân giải hoặc trỏ đến Service khác.

**Cách xử lý:** từ Pod `frontend` dùng `billing.backend` hoặc tên theo domain thực, xem `/etc/resolv.conf`/`dnsPolicy` và kiểm tra NetworkPolicy DNS. Không tạo lại Service chỉ vì client sử dụng tên thiếu namespace.

### 10.4. Pod mới không nhận đúng search domain

Ứng dụng chạy `hostNetwork: true` hoặc `dnsPolicy: Default` sau thay đổi manifest, nên hostname ngắn không phân giải như Pod bình thường. Pod khác vẫn gọi Service được.

**Cách xử lý:** kiểm tra Pod spec và resolver; nếu hostNetwork thật sự cần thiết, xem `ClusterFirstWithHostNet` và policy cho phép. Không bật hostNetwork như một biện pháp chữa DNS.

### 10.5. Lỗi chỉ xuất hiện trong khi rollout

Trong vài giây, các Pod cũ đang `terminating`, Pod mới chưa Ready hoặc dataplane chưa đồng bộ endpoint. Client dùng kết nối HTTP keep-alive cũ bị lỗi.

**Cách xử lý:** đối chiếu timeline Deployment/ReplicaSet/Pod, EndpointSlice `ready/serving/terminating`, `terminationGracePeriodSeconds`, `preStop`, readiness, retry/backoff của client và `maxUnavailable`. Tên DNS đúng không tự đảm bảo kết nối sống qua rollout.

### 10.6. Service `internalTrafficPolicy: Local` trên node không có backend

EndpointSlice hiển thị Pod Ready ở node A, nhưng client trên node B không thể gọi Service do chính sách chỉ dùng endpoint local.

**Cách xử lý:** đọc traffic policy, xác minh node của client và các endpoint Ready, thiết kế placement phù hợp hoặc thay policy theo mục tiêu thực tế. Không kết luận CoreDNS lỗi khi tên vẫn phân giải.

### 10.7. DNS timeout sau khi áp dụng default-deny NetworkPolicy

Pod không gửi được truy vấn đến resolver của cluster, còn Service và EndpointSlice vẫn đúng.

**Cách xử lý:** kiểm tra egress policy của Pod client, địa chỉ DNS thực từ `resolv.conf`, UDP/TCP 53 và policy CNI. Cấp rule DNS **theo phạm vi cần thiết** thay vì xóa toàn bộ default-deny.

### 10.8. Một Service có nhiều backend với port tên không nhất quán

Service dùng `targetPort: http`, nhưng một nhóm Pod đặt named port `http` trỏ 8080 và nhóm còn lại chưa khai báo đúng tên. Một số backend có thể không được cấu hình port tương ứng trong EndpointSlice.

**Cách xử lý:** đọc Pod specs của từng revision và `ports` trong EndpointSlice. Khi đổi port giữa các phiên bản, dùng named port **nhất quán**, probe tương ứng và rollout từng bước có kiểm soát.

## 11. Checklist cuối và câu hỏi tự kiểm tra

### 11.1. Checklist điều tra Service lỗi

| Kiểm tra | Câu hỏi cần trả lời |
| --- | --- |
| **Context và namespace** | Có đang thao tác đúng cluster và namespace không? |
| **Tên DNS** | Tên ngắn có đúng namespace không? Domain/search/dnsPolicy thế nào? |
| **Service** | Service có tồn tại? `type`, ClusterIP, `port/targetPort/protocol` chính xác không? |
| **Selector** | `spec.selector` có khớp đúng **Pod labels** không? |
| **Replica** | Controller có Pod đang chạy không? Có scale 0 hoặc rollout dở không? |
| **Readiness** | Pod có Ready không? Probe/gate có phản ánh khả năng phục vụ thật không? |
| **EndpointSlice** | Có địa chỉ endpoint Ready và port mong đợi không? `terminating`/`serving` ra sao? |
| **Pod listener** | Process bind `0.0.0.0`/Pod IP và port đúng không? |
| **Client test** | Pod IP:targetPort hoạt động? Service:port hoạt động? DNS phân giải được không? |
| **Policy/traffic routing** | NetworkPolicy, traffic policy, CNI/kube-proxy/eBPF có ảnh hưởng không? |
| **Change control** | Sửa tại nguồn GitOps/Helm? Có rollback và đo tác động sau thay đổi không? |

### 11.2. Câu hỏi tự kiểm tra

1. **Service ClusterIP tồn tại nhưng `get endpointslices` không có endpoint Ready. Nên kiểm tra gì trước?** So selector với Pod labels, Pod readiness và số replica; chưa cần xóa Service.
2. **`nslookup catalog` trả ClusterIP có chứng minh HTTP sẽ thành công không?** Không. Chỉ chứng minh phân giải; phải có endpoint phục vụ, port và dataplane đúng.
3. **Service `port: 80`, `targetPort: 8080`; client nên gọi cổng nào trên tên Service?** Cổng 80.
4. **PodIP:8080 hoạt động nhưng Service:80 không. Những giả thuyết nào hợp lý?** Sai Service selector/EndpointSlice/port, policy hoặc Service dataplane.
5. **Pod Ready nhưng Service `targetPort: 9090`, server chỉ listen 8080. Điều gì xảy ra?** DNS và EndpointSlice có thể bình thường nhưng kết nối tới backend port 9090 lỗi.
6. **Pod client ở namespace A gọi tên ngắn của Service thuộc namespace B có luôn đúng không?** Không. Thường phải dùng `service.namespace` hoặc tên đầy đủ.
7. **NXDOMAIN và DNS timeout có giống nhau không?** Không. NXDOMAIN thường liên quan tên không tồn tại; timeout chỉ ra không nhận phản hồi từ resolver/đường truy vấn.
8. **Làm sao kiểm tra DNS là lỗi chung hay chỉ một Service?** So `nslookup kubernetes.default`, tên Service cần kiểm tra, `resolv.conf` và Pod khác đang khỏe.
9. **Một container chỉ bind `127.0.0.1:8080` có luôn nhận traffic từ ClusterIP không?** Không. Service thường chuyển đến Pod IP, không phải loopback của Pod.
10. **Vì sao `kubectl port-forward` thành công vẫn chưa chứng minh Service tốt?** Tunnel debug có đường khác Service VIP và có thể đi tới process chỉ bind localhost.
11. **Pod Running có nhất thiết xuất hiện như endpoint Ready không?** Không. Readiness probe/gate và trạng thái termination có thể khiến endpoint chưa phục vụ.
12. **Vì sao một Service không selector chưa chắc sai?** Nó có thể được gắn với EndpointSlice quản lý thủ công hoặc controller khác.
13. **`publishNotReadyAddresses` có nên bật khi readiness fail?** Không để chữa lỗi một cách máy móc; nó có thể công bố Pod chưa sẵn sàng.
14. **DNS còn hoạt động sau khi Deployment scale về 0 có phải lỗi?** Không đối với Service ClusterIP thông thường: VIP tồn tại nhưng hết backend.
15. **EndpointSlice có Pod ở node A, client node B gọi Service thất bại. Còn phải xem gì?** Traffic policy như `internalTrafficPolicy: Local`, route/CNI, policy và backend availability.
16. **Sau khi sửa targetPort, cần xác nhận bằng những gì?** Service spec, EndpointSlice ports, Pod listener, DNS và request từ đúng Pod client.

### Ghi nhớ

- **DNS đúng không có nghĩa endpoint có sẵn.** ClusterIP có thể phân giải ngay cả khi không có Pod Ready.
- **Service không có endpoint:** kiểm tra selector ↔ Pod labels, replicas, readiness và EndpointSlice conditions.
- **Sai cổng:** phân biệt client gọi `Service.port` với dữ liệu được chuyển đến `targetPort`, named port và listener thực.
- **DNS lỗi:** bắt đầu từ Pod client, tên/namespace, `/etc/resolv.conf`, `dnsPolicy` và kết quả truy vấn; chỉ kiểm tra CoreDNS/dataplane khi có bằng chứng.
- **Pod IP, Service VIP và DNS là ba lớp khác nhau.** Thử từng lớp sẽ khoanh vùng lỗi nhanh hơn việc xóa/tạo lại tài nguyên.
- **Không sửa hạ tầng toàn cluster để chữa lỗi Service khi chưa khoanh vùng.** Ưu tiên quan sát, quyền tối thiểu và cập nhật nguồn trạng thái mong muốn.

Khi một Service Kubernetes không phục vụ được request, hãy tự hỏi theo đúng thứ tự: **client có phân giải được tên không; Service có backend Ready không; và backend có lắng nghe đúng port/địa chỉ không?** Việc kiểm tra có hệ thống ba câu hỏi này giúp bạn xác định phần lớn lỗi Service nội bộ mà không làm ảnh hưởng những workload khác trong cluster.
