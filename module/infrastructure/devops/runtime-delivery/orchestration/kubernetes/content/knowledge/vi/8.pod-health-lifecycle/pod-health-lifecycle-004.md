# Readiness probe và điều kiện Pod được đưa vào các endpoint sẵn sàng

> **Chương: Sức khỏe và vòng đời.** Bài học thuộc mô-đun `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`: nắm cơ chế điều phối Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn** và nguyên tắc vận hành an toàn. Trọng tâm ở đây là hiểu chính xác khi nào một Pod được Kubernetes coi là sẵn sàng nhận lưu lượng qua Service.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `readinessProbe` đánh giá **khả năng nhận request hiện tại** của container như thế nào, và phân biệt với `livenessProbe`, `startupProbe`.
2. Phân biệt các trạng thái **Pod Running**, **ContainersReady**, **Pod Ready**, **EndpointSlice endpoint ready** và **Service có thể định tuyến**.
3. Mô tả chuỗi điều kiện để Pod được công bố trong EndpointSlice dưới dạng endpoint sẵn sàng, kể cả `readinessGates` và các ngoại lệ.
4. Cấu hình HTTP readiness probe cho Deployment, liên kết Pod với Service, xem EndpointSlice và kiểm tra rollout.
5. Chẩn đoán tình huống Pod vẫn Running nhưng `READY 0/1`, Service không có backend sẵn sàng hoặc readiness liên tục dao động.
6. Thiết kế health endpoint, ngưỡng probe và quy trình triển khai/thoát lưu lượng phù hợp với yêu cầu vận hành an toàn.

## 1. Readiness là lời khẳng định về khả năng nhận lưu lượng

**Readiness** trả lời câu hỏi: *“Ngay lúc này tiến trình trong container đã có thể xử lý loại request mà nó được giao hay chưa?”* Một tiến trình có thể **đang chạy** nhưng chưa nạp xong dữ liệu, chưa khởi tạo kết nối cần thiết, đang quá tải hoặc đang shutdown. Trong những khoảng thời gian đó, đưa request tới nó có thể gây lỗi hoặc tăng độ trễ.

Kubernetes cho phép khai báo **readiness probe** cho từng container. Kubelet trên node thực hiện probe định kỳ và cập nhật trạng thái container/Pod qua API. Với một Service có selector thông thường, các bộ điều khiển EndpointSlice dựa trên Pod và điều kiện sẵn sàng để công bố backend mà dataplane sẽ ưu tiên đưa lưu lượng mới đến.

```mermaid
flowchart TD
    A["Container bắt đầu chạy"] --> B["Kubelet kiểm tra readiness"]
    B --> C{"Probe thành công theo ngưỡng?"}
    C -->|Không| U["Container chưa Ready"]
    C -->|Có| R["Container Ready"]
    U --> B
    R --> D{"Các container cần thiết đã Ready và readiness gates đạt?"}
    D -->|Không| P0["Pod Ready = False"]
    D -->|Có| P1["Pod Ready = True"]
    P0 --> E["Endpoint không sẵn sàng cho traffic thông thường"]
    P1 --> F["EndpointSlice phản ánh endpoint sẵn sàng"]
    F --> G["Service dataplane có thể chọn Pod"]
```

Sơ đồ mô tả **đường đi thông thường** của Service chọn Pod bằng nhãn. Nó lược bỏ các trường hợp đặc biệt như Service bật `publishNotReadyAddresses`, EndpointSlice do người vận hành tự quản lý hoặc endpoint đang kết thúc; các ngoại lệ này được giải thích phía dưới.

Không nên diễn giải “readiness thành công” thành “chắc chắn mọi request đều thành công”: probe kiểm tra **một tín hiệu cụ thể tại một thời điểm**. Khả năng phục vụ thật còn phụ thuộc mạng, DNS, đường Service, tài nguyên, dữ liệu, cấu hình ứng dụng và thời gian cập nhật trạng thái.

## 2. Phân biệt năm tầng trạng thái rất dễ nhầm

| Tín hiệu | Ý nghĩa | Điều **không thể** kết luận |
|---|---|---|
| `Pod.status.phase: Running` | Pod đã được gán node, container đã được tạo và ít nhất một container đang hoặc đang khởi động lại. | Ứng dụng đã sẵn sàng; tất cả container đều khỏe. |
| `containerStatuses[].ready` | Trạng thái Ready của một container, chịu ảnh hưởng readiness probe và vòng đời. | Toàn Pod đã Ready nếu còn container khác chưa Ready hoặc readiness gate chưa đạt. |
| `Pod.status.conditions[type=ContainersReady]` | Các container áp dụng đã đạt trạng thái sẵn sàng theo kubelet. | Các điều kiện readiness tùy chỉnh của Pod đã đạt. |
| `Pod.status.conditions[type=Ready]` | Pod Ready theo các container và các điều kiện bổ sung được cấu hình. | Service selector chọn đúng Pod, hoặc client chắc chắn kết nối được. |
| `EndpointSlice.endpoints[].conditions.ready` | Endpoint được công bố là sẵn sàng theo cơ chế EndpointSlice, có các ngoại lệ về Service và Pod terminating. | Mỗi client request đã hoặc sẽ đến endpoint này; quá trình truyền trạng thái không có độ trễ. |

Ví dụ:

```text
NAME                    READY   STATUS    RESTARTS   AGE
web-6c58d6c8d7-k2m8p   0/1     Running   0          25s
```

Dòng `0/1 Running` có thể hoàn toàn hợp lý: tiến trình container đang chạy nhưng readiness probe chưa thành công. Trạng thái `Running` **không phải** lý do để Service mặc nhiên gửi request đến Pod.

### 2.1 Kết quả readiness của container và điều kiện Ready của Pod

Một Pod có thể có một hoặc nhiều app container. Với mỗi container, kubelet xác định readiness dựa trên probe nếu được khai báo, hoặc dựa trên trạng thái chạy theo cơ chế mặc định khi **không có** readiness probe. Sau đó Kubernetes tổng hợp tình trạng container vào `ContainersReady` và `Ready`.

- **Có readiness probe:** khi probe chưa thành công theo quy tắc, container được coi là **chưa Ready** dù tiến trình đã chạy; probe có thể tiếp tục được gọi trong thời gian Pod tồn tại.
- **Không có readiness probe:** sau khi container chạy và các điều kiện liên quan thỏa mãn, container có thể được coi là Ready **mà không hề kiểm tra** HTTP/TCP hay khả năng xử lý request của ứng dụng.
- **Nhiều container trong cùng Pod:** một container chưa Ready có thể khiến `ContainersReady=False` và `Pod Ready=False`, kể cả khi container web có thể xử lý HTTP bình thường.
- **Có `spec.readinessGates`:** Pod Ready còn đòi hỏi các điều kiện tùy chỉnh đã khai báo phải mang trạng thái `True`; thiếu điều kiện hoặc điều kiện `False/Unknown` thì Pod chưa Ready.

Điều này giúp giải thích vì sao Pod chạy ứng dụng đã phản hồi `curl localhost` nhưng cột `READY` vẫn là `0/2`, và vì sao đôi khi Pod `1/1 Ready` dù Service chưa có endpoint phù hợp.

### 2.2 Readiness không tự khởi động lại container

Một lần readiness probe thất bại thường làm container/Pod bị đánh dấu **NotReady**, từ đó giảm khả năng nhận lưu lượng mới qua các Service chọn Pod đó. **Readiness failure không tự restart container.** Nếu tiến trình bị treo hoặc không thể tự phục hồi, cần đánh giá thiết kế `livenessProbe`, `startupProbe`, ứng dụng và các cơ chế khôi phục khác.

Readiness có thể đảo chiều:

```text
Ứng dụng khởi động → NotReady → Ready → NotReady → Ready → ... → Terminating
                      chưa nạp    phục vụ   quá tải    hồi phục    thoát lưu lượng
```

Nếu luôn trả về Ready chỉ vì process còn sống, Service có thể gửi traffic trước khi ứng dụng có khả năng phục vụ. Ngược lại, nếu readiness phụ thuộc quá nhiều dịch vụ bên ngoài, lỗi ngắn hạn ở một dependency có thể khiến **tất cả replica cùng NotReady**, làm sự cố lan rộng.

## 3. Ba loại probe và thời điểm dùng

| Loại | Câu hỏi | Hệ quả chính khi thất bại lặp lại |
|---|---|---|
| **Readiness** | Container hiện đã sẵn sàng nhận request chưa? | Container/Pod bị đánh dấu NotReady; các endpoint thông thường không được chọn cho request mới. **Không restart chỉ vì readiness fail.** |
| **Liveness** | Tiến trình có rơi vào trạng thái cần khởi động lại để hồi phục không? | Kubelet có thể restart container theo `restartPolicy` của Pod sau khi vượt ngưỡng. |
| **Startup** | Ứng dụng đã hoàn tất khởi động ban đầu chưa? | Trong thời gian startup probe chưa thành công, liveness và readiness probe được trì hoãn; vượt ngưỡng thất bại có thể dẫn đến restart container. |

**Readiness** phù hợp để biểu diễn giai đoạn nạp cache ban đầu, khởi động server, mở listener hoặc tạm không đủ khả năng nhận request. **Liveness** chỉ nên báo lỗi khi việc restart có khả năng giúp tiến trình hồi phục. **Startup** hữu ích cho tiến trình khởi động lâu, tránh liveness khởi động lại quá sớm.

### 3.1 Cơ chế probe được hỗ trợ

Kubernetes hỗ trợ các kiểu kiểm tra phổ biến:

| Kiểu probe | Cách thực hiện | Thành công khi | Điều cần tránh |
|---|---|---|---|
| `httpGet` | Kubelet gửi HTTP GET tới IP/cổng/path của Pod, trừ khi cấu hình host khác. | Mã HTTP trong khoảng **200 đến 399**, theo quy tắc probe HTTP. | Kiểm tra path không tồn tại, sai cổng, redirect bất thường hoặc endpoint luôn trả 200 dù app chưa sẵn sàng. |
| `tcpSocket` | Kubelet thử mở kết nối TCP đến cổng đích. | Bắt tay TCP thành công. | Cho rằng chỉ mở TCP đã chứng minh nghiệp vụ/database khỏe. |
| `exec` | Chạy lệnh kiểm tra **bên trong container**. | Lệnh thoát với mã `0`. | Lệnh nặng, chậm, cần shell/tool không có trong image hoặc gây side effect. |
| `grpc` | Kubelet gọi gRPC health checking protocol. | Health check trả trạng thái phục vụ theo giao thức. | Dùng cổng đặt tên thay cổng số hoặc quên triển khai dịch vụ health của gRPC. |

Kubelet HTTP/TCP probe thường kiểm tra **Pod IP** chứ không phải Service IP. Nếu ứng dụng chỉ nghe `127.0.0.1:8080` trong network namespace của Pod, probe HTTP từ kubelet tới Pod IP:8080 có thể thất bại dù `curl localhost` bên trong Pod thành công. Khi đó cần sửa **địa chỉ bind** của ứng dụng, không chỉ sửa `containerPort` trong YAML.

### 3.2 Các thông số điều khiển thời gian và ngưỡng

| Trường | Vai trò | Giá trị mặc định thường dùng của probe |
|---|---|---|
| `initialDelaySeconds` | Trì hoãn kiểm tra từ lúc container bắt đầu, nếu không bị cơ chế startup probe thay thế. | `0` |
| `periodSeconds` | Khoảng thời gian giữa các lần kiểm tra theo cấu hình. Khi chưa Ready, kubelet có thể chạy readiness probe sớm hơn để cập nhật nhanh. | `10` giây |
| `timeoutSeconds` | Giới hạn thời gian của một lần probe. | `1` giây |
| `successThreshold` | Số lần thành công liên tiếp cần đạt để được coi là thành công sau khi thất bại. | `1`; với liveness/startup phải là `1` |
| `failureThreshold` | Số lần thất bại liên tiếp trước khi chuyển sang trạng thái thất bại. | `3` |

**Ví dụ:** `periodSeconds: 5`, `failureThreshold: 3` nghĩa là sau khi ứng dụng đang Ready gặp lỗi liên tục, cần khoảng ba lần thử thất bại (chưa kể thời gian thực thi và lịch kiểm tra thực tế) mới chuyển thành NotReady. **Không** dùng phép nhân hai số này làm cam kết cứng về thời điểm ngừng traffic: kubelet, EndpointSlice controller và dataplane đều có độ trễ cập nhật; request cũ có thể vẫn tồn tại.

Tăng `successThreshold` cho readiness có thể giảm dao động Ready/NotReady nhưng làm chậm lúc đưa Pod trở lại nhận traffic. Không cấu hình timeout quá ngắn so với thời gian phản hồi khỏe mạnh thực tế; cũng tránh probe nặng gây thêm tải cho chính ứng dụng.

## 4. Ví dụ hoàn chỉnh: Deployment có readiness và Service chọn Pod

Giả sử namespace lab `health-lab` **đã tồn tại**. Tệp `web.yaml` sau mô tả hai replica Nginx, Service nội bộ và HTTP readiness probe kiểm tra đường dẫn `/` trên cổng container đặt tên `http`.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: health-lab
  labels:
    app: web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
              protocol: TCP
          startupProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            successThreshold: 1
            failureThreshold: 3
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              memory: 256Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: health-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
```

Giải thích đường đi:

1. Nginx trong image minh họa **thường lắng nghe TCP/80 theo cấu hình ứng dụng**; `containerPort: 80` là khai báo, không tự mở socket.
2. `startupProbe` kiểm tra ứng dụng đã khởi động. Cho đến khi nó thành công, các probe readiness và liveness (nếu được cấu hình) chưa hoạt động.
3. `readinessProbe.httpGet.port: http` trỏ tới named port `http`, ở đây tương ứng `80`. Kubelet thử GET `/` vào Pod để xác định container đã sẵn sàng.
4. Hai Pod của Deployment có nhãn `app: web`. Service cũng chọn `app: web` **trong cùng namespace `health-lab`**.
5. Service nhận request tại cổng 80 và dùng `targetPort: http` để trỏ đến cổng được khai báo tên `http` của Pod. Cổng này phải khớp **listener thực tế**.
6. Khi Pod được báo Ready, EndpointSlice cho Service sẽ phản ánh backend đủ điều kiện. Khi readiness thất bại, backend tương ứng thường được loại khỏi tập endpoint sẵn sàng cho lưu lượng mới.

Ở môi trường sản xuất, image, chính sách cấp quyền, resource requests/limits, probe, ngưỡng, quy tắc network và HTTPS cần được thiết kế theo ứng dụng thực; ví dụ này chủ yếu minh họa cơ chế. Một endpoint `/` trả HTTP 200 không kiểm tra đầy đủ sức khỏe hệ thống nghiệp vụ.

### 4.1 Thay đổi readiness mà không đổi mã ứng dụng

Nếu thay `readinessProbe.httpGet.path` thành một đường dẫn **không tồn tại** trong Nginx mặc định, ví dụ `/definitely-not-found`, kubelet thường nhận HTTP 404. Tiến trình Nginx vẫn chạy, Pod có thể hiện `Running` nhưng container không Ready; Service không có endpoint sẵn sàng từ Pod đó. Không cần thay `Service.port` hay `containerPort` để tạo ra tình trạng này.

Chỉ thực hiện thí nghiệm trên **lab được phép**; khôi phục `path: /` sau khi quan sát. Nếu cả hai replica đều dùng readiness path sai, Service có thể còn địa chỉ ClusterIP nhưng **không có backend Ready** để chuyển tiếp traffic.

### 4.2 Vì sao không nên dùng probe để restart ứng dụng quá tải?

Giả sử một ứng dụng trả readiness `503` khi hàng đợi đầy. Kubernetes có thể ngừng chọn Pod đó làm backend cho request mới trong một khoảng, giúp giảm tải; ứng dụng vẫn còn thời gian xử lý công việc đang chạy. Nếu dùng **liveness** cho cùng tín hiệu “đang bận”, kubelet có thể restart Pod đúng lúc xử lý nhiều request, gây mất kết nối và tăng tải trên replica khác.

Chỉ đánh dấu liveness thất bại khi có lý do xác đáng rằng **restart giải quyết tình trạng**. Readiness endpoint nên nhẹ, có giới hạn thời gian, không tự tạo thay đổi dữ liệu và phản ánh khả năng phục vụ cụ thể của ứng dụng.

## 5. Từ Container Ready tới Pod Ready và EndpointSlice

### 5.1 Một Pod chỉ Ready khi các điều kiện cần thiết đều đạt

Một Pod có hai container: `web` và `sidecar`. Nếu `web` Ready nhưng `sidecar` chưa Ready, Pod có thể hiện `READY 1/2` và `ContainersReady=False`. Một Service chọn Pod này thường chưa đưa Pod vào tập backend sẵn sàng, kể cả khi container `web` đang trả HTTP 200.

Khi Pod khai báo các điều kiện tùy chỉnh `readinessGates`, việc **các container đều Ready** vẫn chưa đủ:

```yaml
# Trích đoạn spec của Pod hoặc spec.template.spec trong Deployment.
readinessGates:
  - conditionType: "example.com/ExternalDependencyReady"
```

Đây là **minh họa về cú pháp**, không phải tính năng tự sinh trạng thái. Kubernetes không tự xác nhận điều kiện `example.com/ExternalDependencyReady`; phải có controller/agent có quyền cập nhật `Pod.status.conditions` với `type` tương ứng. Nếu điều kiện bị thiếu hoặc không phải `True`, `Pod Ready` chưa đạt. **Không thêm readiness gate vào workload nếu chưa có thành phần chịu trách nhiệm cập nhật điều kiện.**

Các điều kiện kubelet như `ContainersReady` và `Ready` có thể đọc từ `Pod.status.conditions`. Không tự ghi `status` vào manifest và mong API server biến Pod thành Ready.

### 5.2 Service chọn Pod trước, rồi xét khả năng dùng endpoint

Với Service có `spec.selector` thông thường, chuỗi logic có thể hiểu như sau:

1. **Pod cùng namespace** với Service và có **nhãn phù hợp selector**.
2. Pod có địa chỉ IP và đủ thông tin để được biểu diễn thành endpoint của Service. EndpointSlice controller theo dõi tình trạng Pod.
3. Trạng thái Pod Ready quyết định endpoint có thường được đánh dấu `ready: true` hay không; các trường `serving` và `terminating` giúp diễn đạt trường hợp kết thúc Pod.
4. Dataplane của Service (kube-proxy hoặc cơ chế thay thế) dùng các endpoint đủ điều kiện để phân phối traffic theo hành vi mạng và thiết lập của cluster.

**Kết luận quan trọng:** Pod **không cần được “đưa vào danh sách Service” theo cách thủ công** nếu Service có selector và các controller hoạt động bình thường. Tuy nhiên, Pod có thể được **liệt kê trong EndpointSlice với `ready: false`** thay vì biến mất hoàn toàn; hãy xem các `conditions`, không chỉ đếm địa chỉ IP.

Sơ đồ dưới minh họa cùng một Service có Pod Ready và Pod NotReady:

```mermaid
flowchart LR
    S["Service web:80"] --> ES["EndpointSlice cho web"]
    P1["Pod web-1<br/>Ready=True"] --> ES
    P2["Pod web-2<br/>Ready=False"] --> ES
    ES --> R["Endpoint 1<br/>ready=true"]
    ES --> N["Endpoint 2<br/>ready=false"]
    R --> T["Có thể nhận traffic mới"]
    N --> X["Thông thường không được chọn"]
```

Sơ đồ thể hiện **trạng thái công bố** của endpoint, không diễn tả mọi hành vi traffic đã mở hoặc còn duy trì. Các kết nối tồn tại trước khi Pod chuyển sang NotReady có thể không bị cắt ngay, và quá trình đồng bộ trạng thái cần thời gian.

### 5.3 Các điều kiện `ready`, `serving`, `terminating`

Từ các Kubernetes hiện đại, EndpointSlice có thể biểu diễn:

| Điều kiện | Nghĩa thông dụng với Pod-backed endpoint | Lưu ý |
|---|---|---|
| `conditions.ready` | Endpoint sẵn sàng để Service dùng trong điều kiện thông thường. | Đối với endpoint đang terminating, thường `false`; **ngoại lệ** khi Service bật `publishNotReadyAddresses`. |
| `conditions.serving` | Endpoint hiện vẫn có thể phục vụ traffic theo trạng thái readiness, kể cả khi đang terminating. | Cho phép các dataplane hiểu quá trình drain một cách chi tiết hơn. |
| `conditions.terminating` | Endpoint thuộc Pod đang trong quá trình kết thúc. | Thường cần ngừng đưa request mới và cho ứng dụng thoát lưu lượng theo quy trình. |

**Ví dụ minh họa một phần EndpointSlice**, không phải cấu hình nên `kubectl apply`:

```yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  namespace: health-lab
  labels:
    kubernetes.io/service-name: web
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 80
endpoints:
  - addresses: ["10.244.1.25"]
    conditions:
      ready: true
      serving: true
      terminating: false
    targetRef:
      kind: Pod
      namespace: health-lab
      name: web-example-ready
  - addresses: ["10.244.2.32"]
    conditions:
      ready: false
      serving: false
      terminating: false
    targetRef:
      kind: Pod
      namespace: health-lab
      name: web-example-notready
```

Địa chỉ IP, tên Pod và trường trạng thái ở trên **giả định**. Khi kiểm tra cluster thật, đọc EndpointSlice được API trả về. Một Service có thể có **nhiều EndpointSlice** nên phải kiểm tra đầy đủ, không kết luận từ một slice duy nhất.

Khi Pod bắt đầu **terminating**, endpoint có thể còn xuất hiện nhưng `ready` thường chuyển `false` để tránh nhận lưu lượng mới; `serving` có thể cho biết nó vẫn có khả năng hoàn tất lưu lượng đang xử lý trong quá trình drain. Cơ chế cụ thể của dataplane, Ingress, Gateway, external load balancer và kết nối lâu sống cần được kiểm chứng riêng; readiness **không bảo đảm** xóa tức thì mọi kết nối.

### 5.4 Ngoại lệ quan trọng: `publishNotReadyAddresses`

Service có tùy chọn `spec.publishNotReadyAddresses: true`, thường được dùng trong một số tình huống khám phá peer/bootstrapping của ứng dụng phân tán. Với Service như vậy, các endpoint được xem là ready ở trường `conditions.ready` **mà không phản ánh chặt việc Pod Ready**, phục vụ mục tiêu công bố địa chỉ sớm.

```yaml
# Trích đoạn Service.spec; chỉ bật khi ứng dụng có lý do cụ thể.
publishNotReadyAddresses: true
```

Do đó, nếu thấy một endpoint `ready: true`, cần kiểm tra **Service có bật `publishNotReadyAddresses` không** trước khi kết luận mọi Pod backend đều đã qua readiness probe. Không bật cờ này như cách sửa lỗi probe sai: nó có thể làm client truy cập Pod **chưa sẵn sàng**.

Ngoài ra, Service **không có selector** có thể được gắn với EndpointSlice do người vận hành/controller quản lý trực tiếp; Service kiểu `ExternalName` có cơ chế DNS riêng. Những tình huống này không tuân theo toàn bộ chuỗi tự động “selector → Pod Ready → EndpointSlice” mô tả ở trên.

## 6. Readiness trong rollout, autoscaling và khi kết thúc Pod

### 6.1 Khởi động và RollingUpdate

Với Deployment `replicas: 3`, quá trình cập nhật image có thể diễn ra như sau:

| Thời điểm | Pod mới | Service | Điều cần quan sát |
|---|---|---|---|
| Pod được tạo và scheduled | `Pending` → `Running` nhưng chưa Ready. | Thông thường chưa chọn Pod mới làm backend. | Image pull, startup, readiness events. |
| Startup probe thành công | Readiness bắt đầu được đánh giá. | Vẫn chưa chọn nếu Pod chưa Ready. | Health endpoint, cổng, sự phụ thuộc. |
| Readiness đạt yêu cầu | `Pod Ready=True` (nếu các gate khác cũng đạt). | Endpoint có thể được công bố Ready sau đồng bộ. | EndpointSlice và metric traffic. |
| Pod mất readiness | `Ready=False`; tiến trình có thể vẫn chạy. | Endpoint thường ngừng được chọn cho request mới. | Log ứng dụng, sự cố dependency, tài nguyên. |
| Pod bị xóa có kiểm soát | Pod bắt đầu terminating, chạy `preStop` nếu có và nhận tín hiệu thoát theo cơ chế runtime. | Endpoint được đánh dấu kết thúc; cần thời gian thoát lưu lượng. | `terminationGracePeriodSeconds`, kết nối còn xử lý. |

Deployment có thể cấu hình `minReadySeconds`: một Pod phải Ready liên tục đủ khoảng thời gian đó trước khi được tính **Available**, ngoài các điều kiện khác của Deployment. Do đó `status.readyReplicas` và `status.availableReplicas` không nhất thiết bằng nhau. `kubectl rollout status` giúp theo dõi rollout, nhưng không thay thế kiểm thử HTTP thật từ client hoặc kiểm tra lỗi nghiệp vụ.

**Readiness dao động** có thể khiến ReplicaSet/Deployment không đạt mức khả dụng kỳ vọng, khiến rollout chậm hoặc timeout và ảnh hưởng cân bằng tải. Hãy xem nguyên nhân trong events và các chỉ số ứng dụng thay vì chỉ tăng ngưỡng probe một cách tùy tiện.

### 6.2 Không coi readiness là cơ chế drain duy nhất

Khi ứng dụng nhận tín hiệu shutdown, mục tiêu thường là dừng nhận request mới rồi hoàn tất request đang xử lý. Kubernetes phối hợp các bước termination, endpoint update và thời hạn chờ. Vì các thành phần cập nhật **không tức thì**, ứng dụng nên hỗ trợ graceful shutdown, giới hạn thời gian xử lý và có đủ `terminationGracePeriodSeconds`. Nếu đang dùng Ingress/Gateway, service mesh hoặc external load balancer, cần kiểm tra cơ chế drain riêng.

Readiness probe **không đảm bảo zero-downtime** nếu chỉ có một replica, cấu hình Deployment cho phép không có Pod thay thế, thiếu capacity, readiness sai, hoặc các kết nối vẫn đang chảy đến Pod cũ.

### 6.3 Autoscaling không tự bảo đảm backend Ready

HorizontalPodAutoscaler có thể tăng replica trong điều kiện phù hợp, nhưng Pod mới vẫn phải pull image, schedule, startup và đạt readiness mới trở thành backend thông thường. Nếu autoscaling tạo ra nhiều Pod chưa Ready, số replica mong muốn tăng trong khi khả năng nhận request thực tế chưa tăng tương ứng. Nên theo dõi cùng lúc `desiredReplicas`, `readyReplicas`, độ trễ startup, số endpoint Ready và latency/error rate.

## 7. Thực hành kiểm tra bằng kubectl

Các lệnh dưới đây dùng namespace `health-lab` và ví dụ `web.yaml`. Để chạy ví dụ, cần cluster lab và quyền phù hợp. Tách rõ bước **chỉ đọc**, **tạo tài nguyên** và **quan sát**.

### 7.1 Kiểm tra cluster, namespace và cấu hình (chỉ đọc)

```bash
kubectl config current-context
kubectl get namespace health-lab
kubectl api-resources --api-group=discovery.k8s.io
kubectl explain deployment.spec.template.spec.containers.readinessProbe
kubectl explain service.spec.publishNotReadyAddresses
```

Nếu `health-lab` chưa tồn tại, chỉ tạo trên **cluster lab được phép thay đổi**:

```bash
kubectl create namespace health-lab
```

Nếu không được quyền tạo namespace, hãy dùng namespace lab đã được cấp và **sửa `metadata.namespace` trong cả Deployment lẫn Service**.

### 7.2 Xác thực và triển khai manifest (thay đổi cluster ở bước apply)

```bash
# Kiểm tra schema/admission thông qua API server; không lưu object.
kubectl apply --dry-run=server -f web.yaml

# Xem sự khác biệt dự kiến; có thể trả exit code 1 khi có thay đổi.
kubectl diff -f web.yaml

# Chỉ chạy khi đã xác nhận context đúng cluster lab.
kubectl apply -f web.yaml

# Chờ Deployment hoàn thành rollout theo trạng thái controller.
kubectl rollout status deployment/web -n health-lab --timeout=120s
```

Server-side dry-run đòi hỏi RBAC, namespace và admission tương thích; thành công **không chứng minh** ứng dụng đang trả lời HTTP hay Service dataplane đã đưa traffic vào đúng endpoint.

### 7.3 Kiểm tra Pod Ready và probe (chỉ đọc)

```bash
kubectl get deployment web -n health-lab
kubectl get pods -n health-lab -l app=web -o wide
kubectl describe deployment web -n health-lab
kubectl get events -n health-lab --sort-by=.metadata.creationTimestamp
```

Sau khi biết tên một Pod thực tế, thay `<ten-pod>` trong các lệnh sau:

```bash
kubectl describe pod -n health-lab <ten-pod>
kubectl get pod -n health-lab <ten-pod> -o yaml
kubectl logs -n health-lab <ten-pod> -c nginx
kubectl get pod -n health-lab <ten-pod> -o jsonpath='{.status.conditions}'
```

Tập trung vào:

- `status.containerStatuses[].ready` của từng container và `status.conditions` có `type: ContainersReady`, `type: Ready` hay readiness gate tùy chỉnh.
- Lỗi `Readiness probe failed` trong events: `connection refused`, `timeout` hoặc HTTP code không thành công.
- Log ứng dụng khởi động và đường health thực tế; có thể một Pod `Running` nhưng probe hướng tới sai port/path.
- Nếu không thấy lỗi probe mà Pod vẫn chưa Ready, kiểm tra init/startup, container chưa chạy, `readinessGates` và các điều kiện liên quan.

Để so khớp Service với endpoint:

```bash
kubectl get service web -n health-lab -o yaml
kubectl get pods -n health-lab -l app=web --show-labels
kubectl get endpointslices -n health-lab -l kubernetes.io/service-name=web
kubectl get endpointslices -n health-lab -l kubernetes.io/service-name=web -o yaml
```

Đọc `Service.spec.selector`, `Service.spec.ports[*].targetPort`, `publishNotReadyAddresses` và `EndpointSlice.endpoints[].conditions`. Nếu selector không khớp nhãn Pod hoặc Service và Pod khác namespace, thêm readiness probe sẽ **không** giải quyết việc Service thiếu endpoint.

### 7.4 Kiểm tra request thực tế

Bạn có thể thử kết nối thông qua một Pod kiểm thử **đã được phép chạy** trong cluster để gọi `http://web.health-lab.svc:80/`, kiểm tra DNS, Service và mạng theo đúng đường ứng dụng. Khi không có Pod kiểm thử, có thể dùng port-forward để đánh giá một tuyến khác:

```bash
# Terminal 1: mở đường chuyển tiếp tạm tới một Pod được Service chọn.
kubectl port-forward -n health-lab service/web 18080:80

# Terminal 2: gọi từ máy chạy kubectl.
curl --max-time 5 -v http://127.0.0.1:18080/
```

**Lưu ý:** `kubectl port-forward` sử dụng kênh riêng thông qua API/kubelet và có thể đi trực tiếp tới Pod được chọn; nó **không kiểm tra toàn bộ đường DNS → ClusterIP → EndpointSlice → dataplane** như request từ Pod khác. Thành công của port-forward không đủ để kết luận Service hoạt động cho tất cả client.

## 8. Kịch bản lỗi và cách tìm đúng nguyên nhân

| Quan sát | Khả năng thường gặp | Cách kiểm tra ưu tiên |
|---|---|---|
| Pod `Running`, `READY 0/1`, log app bình thường | Readiness URL/cổng sai; ứng dụng chưa thật sự sẵn sàng. | `kubectl describe pod`, probe path/port, thử health endpoint trong điều kiện phù hợp. |
| Probe `connection refused` | Không có listener ở Pod IP:port; app chỉ bind `127.0.0.1`; app chưa mở cổng. | Kiểm tra log, cấu hình bind, listener thực tế và Pod IP. |
| Probe `HTTP 404` | Đường path không tồn tại hoặc cấu hình reverse proxy/route sai. | Đối chiếu `httpGet.path` và route health thực tế. |
| Probe `timeout` | Ứng dụng phản hồi chậm, `timeoutSeconds` quá ngắn, nghẽn CPU/mạng. | Log/metrics latency, limits/requests, node pressure, cấu hình probe. |
| Một sidecar chưa Ready, web container Ready | Pod tổng thể chưa Ready. | Xem `containerStatuses` và `ContainersReady` của toàn Pod. |
| ContainersReady=True nhưng Pod Ready=False | Có readiness gate chưa được đánh dấu True hoặc điều kiện bổ sung. | Xem `spec.readinessGates` và `status.conditions`. |
| Pod Ready nhưng Service không có endpoint | Selector sai, khác namespace, thiếu Pod IP, EndpointSlice controller/chính sách gặp vấn đề. | So nhãn Pod/Service, namespace và mọi EndpointSlice của Service. |
| EndpointSlice có Pod với `ready: false` | Pod chưa Ready hoặc đang terminating. | Xem `serving`, `terminating`, Pod conditions và thời điểm deletion. |
| EndpointSlice `ready: true` nhưng Pod chưa Ready | Service có thể bật `publishNotReadyAddresses: true` hoặc endpoint được quản lý theo cơ chế khác. | Kiểm tra Service, loại EndpointSlice và controller chịu trách nhiệm. |
| Ready endpoint vẫn trả 5xx | Health endpoint quá đơn giản, vấn đề nghiệp vụ, traffic không đồng nhất. | So sánh readiness signal với metric/error của request thật; kiểm tra app và downstream. |
| Pod Ready rồi NotReady liên tục | Dependency chập chờn, tải cao, ngưỡng probe quá nhạy, health check nặng. | Thống kê tần suất probe, dependency, latency, tài nguyên; điều chỉnh theo dữ liệu. |
| Pod đang xóa vẫn có request | Thời gian cập nhật endpoint, kết nối lâu sống, cơ chế drain ở proxy/LB. | Kiểm tra termination, `serving/terminating`, Ingress/Gateway và graceful shutdown. |

### 8.1 Tránh hai cách xử lý sai

**Sai lầm 1: xóa readiness probe để “cho Pod Ready”.** Pod có thể xuất hiện Ready sớm hơn vì không còn bài kiểm tra, nhưng client sẽ nhận nhiều lỗi hơn nếu ứng dụng chưa sẵn sàng. Cần sửa health endpoint hoặc xử lý nguyên nhân thật.

**Sai lầm 2: tăng `failureThreshold` thật lớn mà không điều tra.** Điều này có thể giữ một backend không khỏe trong tập sẵn sàng lâu hơn. Ngưỡng cần cân bằng giữa độ nhạy và khả năng tránh dao động; chọn theo **thời gian phục hồi và dữ liệu đo được**, không theo cảm giác.

### 8.2 Thiết kế health endpoint là một phần của kiến trúc ứng dụng

Một readiness endpoint tốt thường có các đặc tính:

- **Nhanh, nhẹ, giới hạn thời gian:** tránh truy vấn nặng hoặc thực hiện ghi dữ liệu gây side effect trong mỗi lần kubelet gọi.
- **Phản ánh khả năng phục vụ của chính Pod:** listener và thành phần nội bộ phải sẵn sàng; không đơn giản trả 200 từ process còn sống.
- **Chọn dependency phù hợp:** nếu mọi replica cùng phụ thuộc một database chập chờn, đưa tất cả về NotReady có thể khiến Service hoàn toàn không có backend. Cần cân nhắc cơ chế degrade, circuit breaker, queue hoặc cached response phù hợp nghiệp vụ.
- **Có phân biệt trạng thái phục hồi:** readiness có thể chuyển False rồi True mà không restart, trong khi liveness chỉ dùng cho tình huống thực sự cần restart.
- **Được bảo vệ đúng mức:** path probe không để lộ bí mật, thông tin cấu hình nhạy cảm hoặc cho phép gọi hành động điều khiển hệ thống.

## 9. Bài tập thực hành có kiểm soát

**Bối cảnh:** Nhóm triển khai Nginx hai replica trong namespace lab `health-lab`. Mục tiêu là chứng minh **Pod Running chưa chắc Ready**, readiness quyết định endpoint sẵn sàng và cơ chế phục hồi không cần restart tiến trình.

1. **Đọc manifest:** chỉ ra ba nhóm cấu hình `startupProbe`, `readinessProbe` và `Service.spec.selector/targetPort`. Cho biết phần nào làm Nginx thực sự lắng nghe cổng 80.
2. **Triển khai trong lab:** dùng `kubectl apply --dry-run=server`, `kubectl diff`, sau đó `apply` khi đúng context. Quan sát Pod, Deployment và EndpointSlice.
3. **Ghi nhận trạng thái khỏe:** xem `Pod Ready=True`, `containerStatuses[].ready=true` và endpoint `ready=true` (nếu Service theo mô hình thông thường); kiểm tra HTTP từ client lab.
4. **Thử readiness sai trên bản sao cấu hình lab:** đổi path `/` thành `/definitely-not-found` trong readiness probe rồi rollout. Dự đoán `HTTP 404`, `READY 0/1` và `EndpointSlice.ready=false`; so kết quả với log/Pod events. Không làm thí nghiệm trên production.
5. **Khôi phục:** trả `path: /` và quan sát readiness/endpoint trở lại True. Phân biệt việc hồi phục readiness với container restart.
6. **Giải thích ngoại lệ:** nếu thêm `publishNotReadyAddresses: true` cho Service, trường `ready` của EndpointSlice còn là bằng chứng tin cậy rằng probe thành công không? Vì sao không nên dùng cờ này để che lỗi readiness?
7. **Đánh giá tính khả dụng:** nếu cả hai Pod cùng NotReady, `ClusterIP` có còn tồn tại không? Client có được đảm bảo nhận HTTP 503 không, hay hành vi phụ thuộc dataplane/đường truy cập?

**Gợi ý kết quả:** `ClusterIP` có thể vẫn tồn tại dù không còn backend Ready; lỗi phía client có thể là kết nối thất bại, timeout hoặc 503 tùy tầng xử lý, không nên hứa một mã HTTP cố định. Khi sửa probe đúng và app khỏe, kubelet cập nhật trạng thái, EndpointSlice controller/dataplane đồng bộ rồi Service mới tiếp tục chọn backend; việc này có độ trễ.

## 10. Câu hỏi tự kiểm tra

1. Vì sao một Pod hiển thị `STATUS Running` nhưng `READY 0/1`? Điều gì có thể xảy ra với lưu lượng Service?
2. Có `readinessProbe` thất bại liên tiếp, kubelet có tự restart container không? Probe nào phù hợp để restart container bị deadlock không tự hồi phục?
3. Với Pod hai container, container web Ready nhưng sidecar chưa Ready, `Pod.status.conditions[type=Ready]` thường là gì?
4. `readinessGates` bổ sung điều kiện nào vào việc đánh giá Pod Ready? Điều gì xảy ra nếu controller không tạo điều kiện tùy chỉnh?
5. EndpointSlice có địa chỉ Pod và `ready: false`. Có thể kết luận Pod không còn tồn tại không?
6. Ý nghĩa khác nhau của `EndpointSlice.conditions.ready`, `serving` và `terminating` khi Pod bị xóa là gì?
7. Trường `Service.spec.publishNotReadyAddresses` ảnh hưởng cách suy luận từ `ready: true` ra sao?
8. Vì sao probe HTTP trả 200 chưa đủ chứng minh ứng dụng phục vụ được traffic thật?
9. Vì sao `kubectl port-forward service/web` thành công chưa chắc có nghĩa Pod khác gọi `web.health-lab.svc` thành công?
10. Khi triển khai phiên bản mới, tại sao cần quan sát cả `readyReplicas`, `availableReplicas`, thời gian rollout và EndpointSlice?

**Gợi ý đáp án:** (1) Tiến trình chạy nhưng probe hoặc điều kiện Pod chưa đạt; Service thường không chọn backend đó. (2) Không; liveness có thể restart khi vượt ngưỡng, startup kiểm tra khởi động. (3) Thường False. (4) Cần tất cả điều kiện chỉ định True; thiếu cập nhật giữ Pod chưa Ready. (5) Không, endpoint chưa Ready vẫn có thể được liệt kê. (6) Ready diễn đạt khả dụng thông thường, serving biểu diễn khả năng còn phục vụ khi kết thúc, terminating đánh dấu đang xóa. (7) Có thể đưa endpoint chưa qua readiness vào trạng thái ready; không suy từ ready sang probe success. (8) Endpoint chỉ kiểm tra một tuyến/khả năng; nghiệp vụ và dataplane có thể lỗi. (9) Port-forward qua API/kubelet, không kiểm thử đầy đủ DNS/ClusterIP/policy. (10) Chúng mô tả các lớp khả dụng và độ trễ khác nhau.

## Tài liệu tham khảo chính thức

- [Kubernetes: Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/) — kiểu probe, ngưỡng và cách kubelet xử lý.
- [Kubernetes: Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Pod phase, Pod conditions, readiness gates và vòng đời.
- [Kubernetes: EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — điều kiện `ready`, `serving` và `terminating`.
- [Kubernetes: Services](https://kubernetes.io/docs/concepts/services-networking/service/) — selector, EndpointSlice và `publishNotReadyAddresses`.
- [Kubernetes: Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — triển khai cuốn chiếu và điều kiện khả dụng.

## Kết luận

Readiness là tín hiệu giúp Kubernetes **đưa Pod vào hoặc đưa Pod ra khỏi tập backend sẵn sàng**, nhưng không thay thế việc kiểm tra sức khỏe dịch vụ đầu cuối. Hãy phân biệt rõ **container đang chạy → container Ready → Pod Ready → EndpointSlice ready → dataplane Service có thể chuyển traffic**, đồng thời hiểu các ngoại lệ như `readinessGates`, Pod đang terminating và `publishNotReadyAddresses`. Khi xử lý sự cố, kiểm chứng cả probe, Pod conditions, Service selector, EndpointSlice và request thật để vận hành an toàn theo trạng thái mong muốn.
