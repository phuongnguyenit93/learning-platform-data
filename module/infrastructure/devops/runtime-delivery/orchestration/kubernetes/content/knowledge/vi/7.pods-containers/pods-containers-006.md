# Chia sẻ network namespace, địa chỉ Pod và giao tiếp localhost

## 1. Mục tiêu bài học và tình huống thực tế

Trong Kubernetes, **Pod** là đơn vị nhỏ nhất được scheduler đặt lên một node. Một Pod có thể chứa một container ứng dụng hoặc nhiều container phối hợp chặt chẽ, ví dụ ứng dụng web và sidecar thu thập log, proxy hoặc bộ kiểm tra sức khỏe. Các container trong cùng Pod **chia sẻ network namespace**; chúng sử dụng chung địa chỉ IP và không gian cổng mạng của Pod.

Hãy hình dung một ứng dụng HTTP chạy trong container `web` ở cổng `8080`, còn container `proxy` cần gửi request đến ứng dụng. Nếu hai container thuộc **cùng Pod**, `proxy` có thể kết nối tới `http://127.0.0.1:8080`. Nếu `proxy` thuộc **Pod khác**, địa chỉ này lại trỏ về chính Pod của `proxy`, không phải Pod của `web`. Sự khác biệt nhỏ này thường là nguyên nhân của lỗi `Connection refused` khi thiết kế và xử lý sự cố workload.

Bài thuộc chương **Pod và container** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Hiểu đúng mạng của Pod giúp bạn triển khai và cập nhật Deployment, thiết kế Service, quan sát networking, đọc log và khắc phục sự cố theo nguyên tắc **trạng thái mong muốn**, đồng thời giữ an toàn khi dùng sidecar, RBAC hoặc NetworkPolicy.

Sau bài học, bạn có thể:

1. Giải thích network namespace là gì và những gì các container trong cùng Pod chia sẻ.
2. Phân biệt `127.0.0.1`/`localhost`, `Pod IP`, `Service ClusterIP` và DNS của Service.
3. Giải thích vì sao hai container cùng Pod có thể dùng `localhost` nhưng hai Pod khác nhau không thể.
4. Nhận biết xung đột cổng, lỗi ứng dụng chỉ bind vào loopback và giới hạn bảo mật của mô hình mạng Pod.
5. Thực hành một Pod hai container, một Pod client và một Service; quan sát trực tiếp sự khác nhau giữa kết nối nội Pod và liên Pod.

## 2. Network namespace là gì?

Trên Linux, **network namespace** là không gian cô lập các tài nguyên mạng như network interface, địa chỉ IP, bảng định tuyến, cổng socket và một phần trạng thái mạng. Tiến trình ở các network namespace khác nhau có thể cùng dùng cổng `8080` trên địa chỉ loopback riêng mà không xung đột với nhau.

Trong Kubernetes, runtime và hệ thống mạng cluster tạo môi trường mạng cho **Pod**. Các container ứng dụng của Pod tham gia **cùng một network namespace** (trong trường hợp Pod dùng mạng thông thường, không bật `hostNetwork`). Vì thế chúng nhìn thấy chung:

- Một tập network interface, địa chỉ `Pod IP`, route và cấu hình mạng của Pod.
- Cùng địa chỉ loopback `127.0.0.1` (IPv4) hoặc `::1` (IPv6 nếu môi trường hỗ trợ).
- Cùng không gian cổng TCP/UDP: một listener của container A có thể được container B gọi qua loopback.
- Cùng đường đi ra mạng qua hệ thống CNI và cơ chế mạng của cluster.

Nhưng **chia sẻ network namespace không đồng nghĩa hai container trở thành một tiến trình hoặc một filesystem**:

| Thành phần | Hai container cùng Pod có chia sẻ theo mặc định? | Ghi chú |
| --- | --- | --- |
| Địa chỉ IP và cổng mạng | **Có** | Cùng network namespace; cần tránh xung đột listener |
| Giao diện `localhost` | **Có** | Mỗi container có thể kết nối tới listener của container kia trong Pod |
| Không gian tiến trình (PID namespace) | **Không mặc định** | Có thể bật `shareProcessNamespace: true` nếu môi trường hỗ trợ |
| Filesystem gốc của image | **Không** | Mỗi container có filesystem riêng; muốn chia sẻ dữ liệu dùng volume mount thích hợp |
| Biến môi trường của tiến trình | **Không** | Mỗi container có cấu hình `env`/`envFrom` riêng |
| CPU/memory limits và trạng thái restart | **Cấu hình theo container** | Mỗi container có thể restart riêng; tất cả vẫn thuộc vòng đời cùng Pod |
| Node được scheduler chọn | **Có** | Toàn bộ container của Pod nằm cùng node |

> Cơ chế network namespace được mô tả bằng thuật ngữ Linux vì đây là môi trường minh họa phổ biến. Kubernetes cũng hỗ trợ các nền tảng node khác; cách runtime hiện thực mạng có thể khác, nhưng mô hình **các container trong cùng Pod dùng chung mạng ở cấp Pod** vẫn là điều cần nắm.

### Minh họa hai Pod

```mermaid
flowchart LR
    subgraph P1["Pod A — IP: 10.244.1.12"]
        direction TB
        A["Container web<br/>lắng nghe :8080"]
        B["Container sidecar<br/>gọi localhost:8080"]
        B -->|"127.0.0.1:8080"| A
    end
    subgraph P2["Pod B — IP: 10.244.2.21"]
        C["Container client"]
    end
    C -->|"10.244.1.12:8080"| A
```

Các IP trong sơ đồ chỉ là ví dụ minh họa, **không phải dải IP mặc định của mọi cluster**. `localhost` trong Pod B không thể được dùng để truy cập web của Pod A; muốn đi từ Pod B đến Pod A phải dùng địa chỉ Pod A hoặc một Service phù hợp.

## 3. Phân biệt `localhost`, Pod IP và Service

### 3.1. `localhost` có phạm vi theo network namespace

`localhost` thường được phân giải thành địa chỉ loopback `127.0.0.1` và/hoặc `::1`. Nó luôn trỏ tới network namespace mà **tiến trình thực hiện kết nối đang sử dụng**:

- Trong container `web` của Pod A: `127.0.0.1:8080` là port của Pod A.
- Trong container `sidecar` cùng Pod A: `127.0.0.1:8080` **vẫn là port của Pod A**.
- Trong container `client` của Pod B: `127.0.0.1:8080` là port của Pod B, **không phải Pod A**.
- Trên laptop chạy `kubectl`: `127.0.0.1:8080` là port của laptop, **không phải Pod**, trừ khi có `port-forward` hoặc cơ chế ánh xạ riêng.

Giả sử mỗi Pod có một web server riêng, chúng đều có thể dùng cổng `80` mà không tranh chấp, vì các Pod dùng các network namespace khác nhau. Ngược lại, hai container **trong một Pod** không thể mặc nhiên cùng bind `0.0.0.0:80` với cùng protocol nếu một listener đã chiếm địa chỉ/cổng đó.

### 3.2. Pod IP: địa chỉ để giao tiếp giữa các Pod

Một Pod thông thường có một địa chỉ IP trong mạng cluster; mọi container của Pod chia sẻ địa chỉ này. Địa chỉ được xem qua:

```bash
kubectl --context LAB_CONTEXT -n pod-net-lab get pods -o wide
kubectl --context LAB_CONTEXT -n pod-net-lab get pod shared-net -o jsonpath='{.status.podIP}'
```

Với cluster dual-stack, trường `status.podIPs` có thể chứa cả IPv4 và IPv6. Dải IP và khả năng định tuyến phụ thuộc cấu hình mạng của cluster/CNI, không thể suy ra từ tên namespace hoặc node.

**Pod IP là danh tính mạng theo vòng đời Pod, không phải endpoint ổn định của ứng dụng.** Khi Deployment thay thế Pod do rollout, rescheduling hoặc thay đổi replica, Pod mới có thể mang IP mới. Restart **một container** trong Pod không đồng nghĩa bắt buộc đổi IP; nhưng khi sandbox/môi trường mạng của Pod được tạo lại, không nên phụ thuộc vào việc IP giữ nguyên.

### 3.3. Service: điểm truy cập ổn định tới tập Pod

Service `type: ClusterIP` cung cấp một điểm truy cập logic ổn định trong lúc Service tồn tại; controller tìm các Pod phù hợp qua label selector và xây dựng EndpointSlice. Các client thường dùng **DNS của Service** thay vì ghi cứng Pod IP.

Ví dụ Service có tên `web-internal` trong namespace `pod-net-lab`:

```text
http://web-internal:80
http://web-internal.pod-net-lab:80
http://web-internal.pod-net-lab.svc.cluster.local:80
```

Dạng ngắn `web-internal` thường hoạt động trong cùng namespace nhờ cấu hình tìm kiếm DNS của Pod. `cluster.local` là cluster domain thường gặp, **có thể được thay đổi** bởi người quản trị; đừng giả định bắt buộc phải dùng suffix này ở mọi cluster.

Service lựa chọn **Pod qua nhãn**, chứ không chọn trực tiếp container theo tên. Kết nối đến `targetPort` sẽ đến địa chỉ mạng của Pod. Container nào đang lắng nghe ở cổng đó sẽ xử lý request. Readiness và trạng thái EndpointSlice ảnh hưởng việc Pod có được dùng làm endpoint sẵn sàng hay không.

### 3.4. Bảng chọn địa chỉ đích

| Nơi xuất phát | Muốn kết nối tới | Dùng địa chỉ nào? | `localhost` có đúng không? |
| --- | --- | --- | --- |
| Container A | Container B trong **cùng Pod** | `127.0.0.1:PORT` hoặc Pod IP phù hợp với listener | **Có**, nếu cổng đang lắng nghe |
| Container ở Pod A | Container ở **Pod B**, dù cùng node | Pod IP của B hoặc Service DNS | **Không** |
| Container ở Pod A | Ứng dụng ở Pod B trên node khác | Pod IP hoặc Service DNS, nếu CNI/network policy cho phép | **Không** |
| Máy vận hành | Container trong Pod | `kubectl port-forward`, Service/Ingress hoặc đường truy cập được cấp phép | **Không trực tiếp**, trừ khi đã thiết lập ánh xạ |
| Container ở Pod A | Chính container đó | `127.0.0.1:PORT` nếu có listener | **Có** |

## 4. Một cổng dùng chung: khác nhau giữa khai báo và thực tế lắng nghe

Giả sử Pod có hai container:

```yaml
containers:
  - name: api
    image: your-registry/api:version
    ports:
      - name: http
        containerPort: 8080
  - name: metrics
    image: your-registry/metrics:version
    ports:
      - name: metrics
        containerPort: 9090
```

Đây chỉ là **trích đoạn Pod spec**, không phải một manifest hoàn chỉnh và tên image chỉ là minh họa. Ý nghĩa:

1. Ứng dụng `api` phải **thực sự** mở listener ở cổng `8080`; khai báo `containerPort: 8080` chỉ mô tả cổng, **không tự mở cổng**.
2. Container `metrics` có thể kết nối tới `http://127.0.0.1:8080` vì chung network namespace.
3. Container `api` có thể lấy metrics từ `http://127.0.0.1:9090` nếu `metrics` lắng nghe.
4. Nếu cả `api` và `metrics` cùng cố lắng nghe `0.0.0.0:8080` với cùng protocol, một tiến trình thông thường sẽ gặp lỗi bind, ví dụ `address already in use`.

### 4.1. Bind vào `127.0.0.1` hay `0.0.0.0`?

Địa chỉ bind của ứng dụng quyết định traffic nào có thể đến:

| Listener trong Pod | Container cùng Pod truy cập `127.0.0.1:PORT` | Pod khác truy cập `POD_IP:PORT` | Service chuyển tiếp đến `POD_IP:PORT` |
| --- | --- | --- | --- |
| `127.0.0.1:PORT` | Thường **được** | **Không** | **Không** |
| `0.0.0.0:PORT` (IPv4) | **Được** | **Được**, nếu mạng/chính sách cho phép | **Được**, nếu Pod là endpoint phù hợp |
| `POD_IP:PORT` | **Không** qua `127.0.0.1` trừ khi có listener/forward khác | **Được**, nếu mạng/chính sách cho phép | **Được**, khi Service nhắm đúng port |

Giải thích: `0.0.0.0` là địa chỉ **bind tất cả IPv4 interface** của Pod, không phải URL đích dành cho client. Một sidecar chỉ phục vụ nội bộ Pod có thể chủ ý bind `127.0.0.1` để tránh mở cổng trên Pod IP. Ngược lại, một web server cần nhận kết nối từ Service phải lắng nghe trên địa chỉ Pod IP hoặc interface thích hợp, thường là `0.0.0.0` đối với IPv4. Với IPv6, cách bind `::` và IPv4/IPv6 dual-stack phụ thuộc ứng dụng và hệ điều hành.

**Hệ quả cho probe:** các probe HTTP/TCP thông thường do kubelet thực hiện đến **Pod IP**, không mặc nhiên dùng loopback bên trong container. Nếu web server chỉ bind `127.0.0.1`, `readinessProbe` kiểu `httpGet` hoặc `tcpSocket` có thể thất bại dù sidecar vẫn gọi `localhost` thành công. Để kiểm tra một listener chỉ phục vụ loopback, cần thiết kế probe phù hợp, ví dụ `exec` probe trong container, hoặc bố trí endpoint sẵn sàng trên địa chỉ được kubelet truy cập.

## 5. Pod network được thiết lập như thế nào?

Kubernetes định nghĩa mô hình mạng ở cấp Pod; phần hiện thực phụ thuộc container runtime và mạng cluster:

1. **Scheduler** chọn một node cho toàn bộ Pod, dựa trên tài nguyên, taint/toleration, affinity và các ràng buộc liên quan.
2. **Kubelet** trên node phối hợp container runtime tạo Pod sandbox và các container.
3. Thành phần mạng của cluster, thường thông qua **CNI plugin** hoặc cơ chế tương đương, cấu hình interface/route, cấp IP và khả năng kết nối cho Pod.
4. Các container trong Pod tham gia môi trường mạng chung; khi đã sẵn sàng, các listener có thể nhận kết nối nội Pod qua `localhost` hoặc liên Pod qua Pod IP.
5. Thành phần Service dataplane (ví dụ `kube-proxy` hoặc triển khai khác) và DNS phục vụ đường truy cập ổn định theo Service, tách khỏi IP Pod cụ thể.

```mermaid
flowchart TD
    A["Deployment/Pod spec<br/>trạng thái mong muốn"] --> B["Scheduler chọn node"]
    B --> C["Kubelet và runtime tạo Pod sandbox"]
    C --> D["CNI/cơ chế mạng gán Pod IP, route"]
    D --> E["Container web và sidecar dùng chung mạng Pod"]
    E --> F["Pod IP: giao tiếp với Pod khác"]
    E --> G["localhost: giao tiếp trong cùng Pod"]
    H["Service + DNS + EndpointSlice"] --> F
```

Một số CNI dùng overlay, một số dùng route trực tiếp hoặc dataplane dựa trên eBPF. Bạn **không cần biết chi tiết implementation của từng CNI** để áp dụng quy tắc `localhost`, nhưng cần biết CNI, NetworkPolicy và cấu hình cloud có thể gây khác biệt về kết nối Pod-to-Pod.

### 5.1. Pod có chung IP nhưng không có IP cố định lâu dài

- **Nhiều container cùng Pod:** chung Pod IP, có thể restart độc lập theo chính sách; Pod vẫn là đơn vị scheduling.
- **Pod mới do Deployment tạo:** là đối tượng khác, có thể có IP khác.
- **Service:** có DNS và VIP logic để client không phải theo dõi từng lần thay Pod; controller cập nhật EndpointSlice khi tập Pod sẵn sàng thay đổi.
- **StatefulSet:** cho tên Pod/định danh mạng ổn định hơn qua headless Service và DNS, nhưng bản thân **Pod IP vẫn có thể thay đổi** khi Pod được tạo lại.

## 6. Thiết kế multi-container Pod và ranh giới bảo mật

Một mô hình phổ biến là **sidecar**: ứng dụng và thành phần phụ trợ cần gần nhau về lifecycle, dữ liệu hoặc network. Ví dụ:

- Sidecar proxy lắng nghe trên `0.0.0.0:8080` để nhận traffic từ Service và chuyển tiếp tới app chỉ bind `127.0.0.1:9000`.
- Sidecar thu thập log/telemetry giao tiếp với ứng dụng qua cổng nội Pod; hai container có thể mount chung một `emptyDir` nếu cần chia sẻ file.
- Container phụ trợ kiểm tra endpoint nội bộ của ứng dụng trước khi gửi dữ liệu ra hệ thống giám sát.

Đừng gom hai dịch vụ độc lập vào cùng Pod chỉ vì chúng cần gọi nhau. Các container trong cùng Pod **cùng lịch scheduling lên một node**, thường được tạo/xóa cùng Pod, cùng chia sẻ sự cố mạng Pod và không thể scale số replica độc lập. Hai Deployment riêng với Service cho phép mở rộng và cập nhật riêng khi ứng dụng không cần kết hợp chặt.

### 6.1. Vì sao localhost giữa container không phải ranh giới an toàn?

Các container cùng Pod chia sẻ network namespace, nên **bất kỳ container nào trong Pod** có thể cố kết nối tới listener ở `127.0.0.1` hoặc Pod IP, tùy ứng dụng. Listener chỉ bind loopback ngăn truy cập thông thường **từ Pod khác**, nhưng **không cô lập giữa container cùng Pod**.

Kubernetes `NetworkPolicy` chủ yếu chọn và kiểm soát luồng **giữa các Pod hoặc giữa Pod và địa chỉ mạng khác** theo khả năng plugin; nó không cung cấp cơ chế cách ly mạng độc lập giữa các container trong cùng network namespace. Vì vậy:

- Chỉ đặt các container có mức độ tin cậy phù hợp vào cùng Pod.
- Hạn chế quyền Linux/capabilities, tài khoản dịch vụ, mount Secret và quyền filesystem cho từng container.
- Tránh chạy container phụ trợ không tin cậy với quyền `privileged` hoặc `CAP_NET_ADMIN`, vì nó có thể ảnh hưởng môi trường mạng mà các container khác đang dùng.
- Dùng xác thực/mTLS ở lớp ứng dụng nếu dữ liệu nhạy cảm cần bảo vệ ngay cả giữa thành phần gần nhau; không giả định `localhost` tự mang cơ chế xác thực.
- Hạn chế RBAC `pods/exec`, `pods/attach` và `pods/portforward`; những quyền này có thể cho phép truy cập tiến trình hoặc đường mạng nhạy cảm để chẩn đoán.

### 6.2. Ngoại lệ `hostNetwork: true`

Khi Pod bật `spec.hostNetwork: true`, Pod dùng **mạng của node** thay vì mạng Pod tách biệt như trường hợp thông thường. Khi đó `localhost` trong Pod có thể tương ứng loopback của node; cổng host có thể bị chiếm hoặc xung đột với Pod/tiến trình khác trên node, và `Pod IP` thường bằng IP node. Cấu hình DNS cũng cần xem xét, chẳng hạn `dnsPolicy: ClusterFirstWithHostNet` nếu muốn giữ hành vi phân giải Service DNS phù hợp.

Chỉ dùng `hostNetwork` cho nhu cầu cụ thể, có đánh giá bảo mật và rủi ro xung đột cổng. **Không áp dụng `hostNetwork` cho lab bên dưới**: lab cần mô hình Pod network tách biệt để quan sát đúng phạm vi `localhost`.

## 7. Lab: hai container chung Pod IP, một client Pod riêng và một Service

**Mục tiêu:** chứng minh thực nghiệm ba điều:

1. Container `checker` gọi được nginx bằng `http://127.0.0.1:80` vì cùng Pod.
2. Pod `client` khác **không thể** gọi nginx bằng `127.0.0.1:80` của chính nó.
3. Pod `client` gọi được nginx bằng **Pod IP của `shared-net` hoặc DNS Service `web-internal`**, khi mạng cluster không có chính sách chặn.

### 7.1. Chuẩn bị an toàn

Dùng cluster **kind/minikube/lab** đang hoạt động, có `kubectl`, đủ CPU/RAM cho ba container. Bạn cần quyền tạo/xóa namespace, Pod, Service và đọc log/`exec` trong namespace lab. **Không chạy trên context production.**

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get namespace pod-net-lab
```

**Thay `LAB_CONTEXT` bằng tên context thật** sau khi kiểm tra. Lệnh `get namespace` dùng để xem liệu tên `pod-net-lab` đã được sử dụng chưa; nếu namespace đã có nội dung của người khác, hãy chọn một tên namespace lab riêng và sửa đồng nhất các tên namespace trong manifest/lệnh trước khi thực hành.

### 7.2. Tạo manifest

Lưu nội dung sau thành file `pod-network-demo.yaml` trên máy thực hành:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: pod-net-lab
---
apiVersion: v1
kind: Pod
metadata:
  name: shared-net
  namespace: pod-net-lab
  labels:
    app: shared-net
spec:
  containers:
    - name: web
      image: nginx:stable-alpine
      ports:
        - name: http
          containerPort: 80
      readinessProbe:
        httpGet:
          path: /
          port: http
        periodSeconds: 5
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          cpu: 200m
          memory: 128Mi
    - name: checker
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          while true; do
            if wget -q -O /dev/null http://127.0.0.1:80; then
              echo "checker: localhost web OK"
            else
              echo "checker: waiting for web"
            fi
            sleep 5
          done
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: client
  namespace: pod-net-lab
spec:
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
---
apiVersion: v1
kind: Service
metadata:
  name: web-internal
  namespace: pod-net-lab
spec:
  type: ClusterIP
  selector:
    app: shared-net
  ports:
    - name: http
      port: 80
      targetPort: http
```

Manifest tạo hai Pod:

- **`shared-net`**: container `web` chạy nginx trên cổng `80` và container `checker` liên tục gọi `127.0.0.1:80`.
- **`client`**: một Pod khác có BusyBox để thử kết nối đến nginx từ bên ngoài Pod `shared-net`.

Service `web-internal` chọn Pod theo nhãn `app: shared-net`. `targetPort: http` tham chiếu tới **tên cổng `http`** của container web trong Pod; Service không nhắm vào tên container.

Đây là lab quan sát ngắn hạn. Trong production, muốn tự phục hồi Pod sau lỗi hoặc node mất, thường đặt Pod template trong `Deployment` (hoặc workload controller phù hợp) thay vì duy trì Pod độc lập; việc thay Pod có thể đổi Pod IP nhưng Service vẫn biểu diễn endpoint logic của ứng dụng.

### 7.3. Triển khai và xem địa chỉ

```bash
kubectl --context LAB_CONTEXT apply -f pod-network-demo.yaml
kubectl --context LAB_CONTEXT -n pod-net-lab wait --for=condition=Ready pod/shared-net --timeout=120s
kubectl --context LAB_CONTEXT -n pod-net-lab wait --for=condition=Ready pod/client --timeout=120s
kubectl --context LAB_CONTEXT -n pod-net-lab get pods -o wide
kubectl --context LAB_CONTEXT -n pod-net-lab get service web-internal -o wide
kubectl --context LAB_CONTEXT -n pod-net-lab get endpointslices -l kubernetes.io/service-name=web-internal
```

Kỳ vọng: `shared-net` có **2/2** container Ready và **một** Pod IP; `client` có **1/1** Ready và **một Pod IP khác**. Service có `ClusterIP`, còn EndpointSlice chứa endpoint trỏ tới Pod `shared-net`. Nếu chưa Ready, kiểm tra `describe pod`, `logs` và tình trạng pull image trước khi thử mạng.

Lấy riêng địa chỉ:

```bash
kubectl --context LAB_CONTEXT -n pod-net-lab get pod shared-net -o jsonpath='{.status.podIP}'
kubectl --context LAB_CONTEXT -n pod-net-lab get pod client -o jsonpath='{.status.podIP}'
```

**Quan sát cần ghi:** hai container `web` và `checker` nằm trong **cùng bản ghi Pod `shared-net`** và do đó có cùng địa chỉ IP; Pod `client` có network namespace riêng, nên `localhost` của nó không trỏ sang `shared-net`.

### 7.4. Thử từ container `checker` cùng Pod

```bash
kubectl --context LAB_CONTEXT -n pod-net-lab logs pod/shared-net -c checker --tail=15
kubectl --context LAB_CONTEXT -n pod-net-lab exec pod/shared-net -c checker -- wget -q -O - http://127.0.0.1:80
```

Kỳ vọng: log có dòng `checker: localhost web OK`, còn `wget` trả HTML trang chào nginx. Lúc khởi động, `checker` có thể in `waiting for web` vì hai container bắt đầu gần nhau, nginx chưa kịp lắng nghe; nếu các dòng thành công xuất hiện sau đó thì cơ chế đã hoạt động.

Điểm cần chú ý: lệnh `exec` chạy **trong container checker**, nhưng request đến `127.0.0.1:80` lại được xử lý bởi nginx trong **container web**. Đây chính là hệ quả của network namespace chia sẻ.

### 7.5. Thử `localhost` từ Pod khác

```bash
kubectl --context LAB_CONTEXT -n pod-net-lab exec pod/client -c client -- wget -q -O - http://127.0.0.1:80
```

**Kỳ vọng:** request thất bại (`Connection refused` hoặc thông báo tương đương), vì Pod `client` không có ứng dụng nào lắng nghe ở `127.0.0.1:80`. Lệnh trả mã thoát khác 0 là **kết quả dự kiến của bước kiểm chứng**, không phải lỗi cần sửa.

### 7.6. Thử Pod IP và DNS của Service từ Pod khác

Đầu tiên, lấy IP của `shared-net` ở bước 7.3. Thay `POD_IP_CUA_SHARED_NET` trong lệnh sau bằng giá trị thực, không dùng nguyên chuỗi giả định:

```bash
kubectl --context LAB_CONTEXT -n pod-net-lab exec pod/client -c client -- wget -q -O - http://POD_IP_CUA_SHARED_NET:80
```

Tiếp theo, không cần biết Pod IP:

```bash
kubectl --context LAB_CONTEXT -n pod-net-lab exec pod/client -c client -- wget -q -O - http://web-internal:80
kubectl --context LAB_CONTEXT -n pod-net-lab exec pod/client -c client -- wget -q -O - http://web-internal.pod-net-lab:80
```

Kỳ vọng: nhận HTML nginx qua cả địa chỉ Pod IP và DNS Service. Nếu kết nối bằng Pod IP được nhưng bằng Service DNS thất bại, kiểm tra CoreDNS, cấu hình DNS của Pod, Service và EndpointSlice. Nếu DNS phân giải đúng nhưng không kết nối được, kiểm tra targetPort, readiness, CNI/NetworkPolicy và log.

> Với cluster IPv6-only, cú pháp URL khi dùng IP dạng IPv6 phải đặt địa chỉ trong ngoặc vuông, ví dụ `http://[fd00::1234]:80`. Khi thử lab IPv4 ở trên, thay token bằng đúng định dạng URL phù hợp với `Pod IP` của cluster.

### 7.7. Phân biệt localhost của laptop với localhost trong Pod

Mở terminal riêng trên **máy chạy kubectl**:

```bash
kubectl --context LAB_CONTEXT -n pod-net-lab port-forward service/web-internal 8080:80 --address 127.0.0.1
```

Khi lệnh đang chạy, mở `http://127.0.0.1:8080` bằng trình duyệt trên máy đó. Lúc này `localhost` của laptop truy cập được nginx **vì có phiên port-forward chuyển tiếp**, không phải vì laptop dùng chung network namespace với Pod. Nhấn `Ctrl+C` để ngắt phiên.

Đây là đường chẩn đoán tạm thời, không phải Ingress hay LoadBalancer phục vụ người dùng thật. Mặc định nên giữ `--address 127.0.0.1` để tránh vô tình mở cổng chẩn đoán cho thiết bị khác trên mạng.

### 7.8. Dọn tài nguyên sau lab

Chỉ thực hiện khi namespace `pod-net-lab` là **namespace do bài lab này tạo và không chứa tài nguyên khác**:

```bash
kubectl --context LAB_CONTEXT delete namespace pod-net-lab --wait=false
kubectl --context LAB_CONTEXT get namespace pod-net-lab
```

Trong thời gian cleanup, namespace có thể tạm ở `Terminating`. Quan sát cho tới khi `NotFound`; nếu còn kẹt, kiểm tra resource và finalizer trước khi can thiệp. Đừng xóa cả cluster, vì cluster có thể còn phục vụ các bài thực hành khác.

## 8. Lỗi mạng thường gặp và cách phân tích

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra / xử lý |
| --- | --- | --- |
| Sidecar gọi `127.0.0.1:8080` thất bại | App chưa khởi động, dùng port khác hoặc chỉ bind IP khác | `logs` từng container, `describe pod`, xác minh ứng dụng lắng nghe cổng nào |
| Hai container cùng Pod báo `address already in use` | Cả hai cùng bind một địa chỉ/protocol/port | Tách port hoặc thiết kế proxy; `containerPort` không tự giải quyết xung đột |
| Gọi `localhost` từ Pod A không đến Pod B | `localhost` chỉ có phạm vi network namespace | Dùng Service DNS hoặc Pod IP của B |
| Trong Pod gọi `127.0.0.1` được, Pod khác gọi Pod IP thất bại | App chỉ bind `127.0.0.1` hoặc NetworkPolicy/CNI chặn | Kiểm tra địa chỉ bind, Service targetPort, NetworkPolicy, routing |
| Service có ClusterIP nhưng không có endpoint Ready | Label selector không khớp hoặc Pod chưa Ready | `get pods --show-labels`, `get endpointslices`, `describe pod` |
| Từ Pod gọi Pod IP được, gọi Service DNS báo `bad address` | DNS không hoạt động, sai tên/namespace, sai search domain | `get svc`, `cat /etc/resolv.conf` trong client, kiểm tra CoreDNS |
| DNS phân giải ra ClusterIP nhưng kết nối timeout | Service dataplane, policy, port hoặc endpoints không đúng | Kiểm tra Service, EndpointSlice, NetworkPolicy, CNI, node logs theo quyền |
| Pod IP thay đổi sau cập nhật Deployment | Pod cũ bị thay thế và Pod mới nhận IP khác | Dùng Service DNS; không lưu Pod IP trong cấu hình client dài hạn |
| Client bên ngoài không truy cập được Pod bằng `127.0.0.1` | Đây là localhost của máy client, không phải của Pod | Dùng `port-forward`, Ingress hoặc Service exposure thích hợp |
| Pod bật `hostNetwork` chiếm cổng node | Đang chia sẻ network namespace của node | Rà soát hostNetwork, port/listener trên node và chính sách triển khai |

Một số lệnh quan sát trước khi thay đổi cấu hình:

```bash
kubectl --context LAB_CONTEXT -n pod-net-lab get pods -o wide
kubectl --context LAB_CONTEXT -n pod-net-lab describe pod shared-net
kubectl --context LAB_CONTEXT -n pod-net-lab logs pod/shared-net -c web --tail=60
kubectl --context LAB_CONTEXT -n pod-net-lab logs pod/shared-net -c checker --tail=60
kubectl --context LAB_CONTEXT -n pod-net-lab get service web-internal -o yaml
kubectl --context LAB_CONTEXT -n pod-net-lab get endpointslices -l kubernetes.io/service-name=web-internal -o wide
kubectl --context LAB_CONTEXT -n pod-net-lab get events --sort-by=.metadata.creationTimestamp
```

Lệnh `logs` cần quyền `get` đối với `pods/log`; `exec` dùng quyền đối với `pods/exec` (thường là `create`). Khi gặp `Forbidden`, kiểm tra namespace, ServiceAccount/user trong kubeconfig và RoleBinding theo nguyên tắc quyền tối thiểu. Đừng cấp `cluster-admin` chỉ để chạy bài thử mạng.

## 9. Các tình huống dễ hiểu sai

### 9.1. “Hai container có chung `localhost`, vậy có chung filesystem?”

Không. Mạng và filesystem là những phạm vi khác nhau. Container A có thể gọi HTTP tới B qua `localhost` nhưng không tự nhiên thấy file do B ghi trong thư mục của image. Nếu cần chia sẻ file, khai báo cùng một volume (ví dụ `emptyDir`) và mount ở cả hai container; cần kiểm soát permission và vòng đời dữ liệu.

### 9.2. “Container chỉ bind `127.0.0.1`, tại sao sidecar truy cập được nhưng Service không?”

Vì sidecar cùng network namespace nên nhìn thấy loopback listener. Service thường chuyển traffic đến **Pod IP**: nếu server không lắng nghe trên interface của Pod IP, traffic từ bên ngoài Pod không đến được. Kiểm tra `bind address` trước khi nghi ngờ CNI.

### 9.3. “Hai Pod chạy trên cùng node, sao `localhost` không kết nối được?”

Node giống nhau **không có nghĩa chia sẻ network namespace**. Trừ trường hợp mạng đặc biệt như `hostNetwork`, mỗi Pod có phạm vi mạng riêng; muốn giao tiếp giữa Pod cần dùng Pod IP/Service và để CNI định tuyến.

### 9.4. “Đã khai báo `containerPort: 8080` mà không truy cập được?”

`containerPort` mô tả cổng cho API/Service/probe và tài liệu cấu hình, **không khởi chạy listener**. Hãy kiểm tra log ứng dụng, startup command, địa chỉ bind và `targetPort`. Việc thêm `containerPort` không làm ứng dụng chuyển từ cổng `3000` sang `8080`.

### 9.5. “Một Pod có hai container thì `NetworkPolicy` tách quyền truy cập của chúng được không?”

Thông thường **không**: chúng dùng chung địa chỉ IP và loopback của Pod. NetworkPolicy chọn Pod theo nhãn và điều khiển traffic đi/đến Pod theo năng lực CNI; nó không cung cấp firewall riêng cho mỗi container cùng Pod. Nếu cần mạng hoặc phạm vi tin cậy độc lập, tách thành các Pod/Deployment và dùng Service cùng chính sách phù hợp.

### 9.6. “Init container và app container có giao tiếp localhost đồng thời không?”

**Init container thông thường** chạy và hoàn tất trước khi app container bắt đầu, nên không có giai đoạn chạy đồng thời để trao đổi qua HTTP với app container. Với **native sidecar container** (init container có `restartPolicy: Always`, trên phiên bản Kubernetes hỗ trợ), sidecar có thể tiếp tục chạy cùng app container; khi đó các container đang chạy chung Pod vẫn dùng cùng môi trường mạng. Phải phân biệt mô hình lifecycle khi thiết kế phụ thuộc khởi động.

## 10. Tự kiểm tra

1. **Hai container A/B trong cùng Pod đều muốn bind `0.0.0.0:9000`. Điều gì thường xảy ra?** Chúng tranh chấp cùng socket address/protocol/port; một listener có thể không khởi động được. Hãy phân chia port hoặc điều chỉnh kiến trúc proxy.
2. **Pod X gọi `http://127.0.0.1:80` có tự đến Pod Y trên cùng node không?** Không. Loopback thuộc network namespace của Pod X, trừ cấu hình mạng đặc biệt như `hostNetwork`.
3. **Vì sao container checker trong lab gọi được nginx bằng localhost?** Chúng thuộc cùng Pod `shared-net`, chia sẻ IP, interface và namespace cổng.
4. **Pod client nên dùng địa chỉ nào để gọi web khi Pod đích có thể bị thay thế?** Service DNS như `http://web-internal:80`, thay vì lưu cứng Pod IP.
5. **Ứng dụng chỉ bind `127.0.0.1:8080` nhưng có Service `targetPort: 8080`. Client ở Pod khác có kết nối được không?** Thường không; Service gửi đến Pod IP. Cần một listener phù hợp trên Pod IP hoặc proxy tiếp nhận bên ngoài.
6. **Có phải `containerPort` khởi tạo listener?** Không; tiến trình ứng dụng phải thực sự lắng nghe.
7. **Pod `hostNetwork: true` khác lab ở điểm nào?** Nó dùng mạng node, `localhost` trỏ vào network namespace của node và có thể gây xung đột cổng trên host.
8. **Có thể dùng NetworkPolicy để cách ly port localhost giữa hai container cùng Pod không?** Không theo mô hình NetworkPolicy thông thường; cả hai cùng network namespace. Cần tách Pod hoặc áp dụng biện pháp bảo mật ở lớp ứng dụng.

### Ghi nhớ

- **Pod là ranh giới mạng:** các container cùng Pod chia sẻ IP, interface, route và cổng; `localhost` chung trong Pod.
- **Hai Pod khác nhau có `localhost` khác nhau:** dùng Pod IP hoặc, tốt hơn cho ứng dụng thay đổi replica, **Service DNS** để giao tiếp.
- **Địa chỉ bind quyết định khả năng tiếp cận:** `127.0.0.1` phục vụ loopback Pod; `0.0.0.0` có thể tiếp nhận traffic từ interface Pod; khai báo `containerPort` không tự mở port.
- **Pod IP không phải địa chỉ ổn định dài hạn:** Deployment có thể thay Pod khi rollout, reschedule và tự phục hồi; Service và EndpointSlice giúp client tách khỏi vòng đời Pod.
- **Chia sẻ mạng cũng là chia sẻ phạm vi tin cậy:** thiết kế sidecar cẩn thận, bảo vệ quyền exec/port-forward, tránh dùng `hostNetwork` hoặc đặc quyền mạng nếu không thật sự cần.

Khi điều tra lỗi mạng Kubernetes, hãy xác định trước **request xuất phát từ network namespace nào**, **đang gọi `localhost`, Pod IP hay Service**, và **ứng dụng thực sự bind địa chỉ/cổng nào**. Ba câu hỏi này thường giúp khoanh vùng nhanh nguyên nhân trước khi kiểm tra chi tiết CNI, DNS, NetworkPolicy hoặc controller.
