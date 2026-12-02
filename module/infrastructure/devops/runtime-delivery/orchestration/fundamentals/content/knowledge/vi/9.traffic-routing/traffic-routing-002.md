# Vai trò của cân bằng tải giữa các bản sao sẵn sàng

Một dịch vụ Kubernetes thường chạy nhiều Pod để tăng khả năng phục vụ và duy trì hoạt động khi một bản sao gặp lỗi. Tuy nhiên, việc tạo nhiều Pod chưa đủ để ứng dụng sử dụng được chúng. Client cần một điểm truy cập ổn định, cluster cần biết Pod nào có thể nhận lưu lượng, và mặt phẳng dữ liệu phải phân phối kết nối đến các bản sao phù hợp.

Trong Kubernetes, Service cung cấp địa chỉ truy cập ổn định cho một nhóm endpoint. EndpointSlice phản ánh các địa chỉ Pod thuộc nhóm dịch vụ và điều kiện sẵn sàng của chúng. Cơ chế dataplane của cluster sử dụng thông tin này để chuyển kết nối đến một endpoint phù hợp. Nhờ vậy, client không cần theo dõi IP thay đổi của từng Pod khi Deployment scale, rollout hoặc tự phục hồi.

Trong module **DevOps Orchestration Fundamentals**, người học cần hiểu cách workload được điều phối qua discovery, scheduling và vòng đời Pod, đồng thời bảo đảm lưu lượng đến đúng bản sao có thể phục vụ. Bài học này tập trung vào vai trò của cân bằng tải giữa các bản sao sẵn sàng, cách Kubernetes hình thành tập endpoint và các giới hạn cần lưu ý khi vận hành.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao Service cung cấp điểm truy cập ổn định cho nhóm Pod thay đổi theo thời gian.
- Mô tả quan hệ giữa selector, EndpointSlice và điều kiện Ready của Pod.
- Phân biệt cân bằng tải ở lớp kết nối với cân bằng tải theo từng HTTP request.
- Giải thích cách kube-proxy hoặc dataplane tương đương phân phối kết nối đến endpoint.
- Nhận diện ảnh hưởng của readiness, session affinity, kết nối lâu dài và topology đến phân phối lưu lượng.
- Dùng kubectl để kiểm tra endpoint và chẩn đoán trường hợp Service không chuyển được lưu lượng.

## 1. Vì sao cần cân bằng tải giữa các bản sao?

Giả sử một dịch vụ `catalog` có bốn Pod cùng chạy một phiên bản ứng dụng. Nếu client gọi trực tiếp IP của một Pod, client phải tự biết IP đó, theo dõi khi Pod bị thay thế và chọn Pod khác khi bản sao gặp sự cố. Cách truy cập này khiến client phụ thuộc vào vòng đời nội bộ của workload.

Service giải quyết vấn đề bằng một địa chỉ và tên DNS ổn định. Client gửi kết nối đến Service; dataplane của cluster chọn một endpoint thuộc Service để chuyển lưu lượng. Khi Pod được thêm, xóa hoặc thay đổi trạng thái Ready, tập endpoint được cập nhật và các kết nối mới có thể được phân phối theo danh sách mới.

Cân bằng tải mang lại một số lợi ích:

- **Chia sẻ lưu lượng:** nhiều bản sao có thể cùng phục vụ thay vì dồn toàn bộ yêu cầu vào một Pod.
- **Che giấu thay đổi IP:** client dùng địa chỉ Service ổn định trong khi Pod có thể được tạo lại hoặc chuyển node.
- **Loại endpoint chưa sẵn sàng:** Pod chưa đạt điều kiện phục vụ có thể được loại khỏi tập endpoint nhận lưu lượng thông thường.
- **Hỗ trợ mở rộng:** khi số replica tăng, các endpoint mới có thể tham gia phân phối kết nối sau khi được cập nhật.
- **Tăng khả năng chịu lỗi:** khi một Pod không còn đủ điều kiện phục vụ, lưu lượng mới có thể được chuyển đến các endpoint còn lại.

Cân bằng tải không tự làm cho ứng dụng có tính sẵn sàng cao. Các Pod cần được phân bố hợp lý, có tài nguyên, readiness probe chính xác và dependency đủ năng lực. Nếu tất cả replica cùng phụ thuộc vào một database đã quá tải, phân phối lưu lượng đều hơn cũng không giải quyết được nút thắt đó.

## 2. Service tạo điểm truy cập ổn định

Một Service thông thường có `ClusterIP` cung cấp địa chỉ IP ảo trong cluster. DNS nội bộ thường tạo tên như `catalog.shop.svc.cluster.local` cho Service `catalog` trong namespace `shop`; client có thể dùng tên ngắn hơn nếu cùng namespace và cấu hình DNS cho phép.

Ví dụ Service chọn các Pod có nhãn `app: catalog`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: shop
spec:
  type: ClusterIP
  selector:
    app: catalog
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
```

Trong cấu hình này:

- `port: 80` là cổng client sử dụng khi gọi Service.
- `targetPort: 8080` là cổng đích trên endpoint Pod.
- `selector` xác định nhóm Pod mà Service theo dõi.
- `ClusterIP` là địa chỉ ổn định trong phạm vi mạng cluster.

Service không khởi chạy Pod và cũng không trực tiếp kiểm tra logic nghiệp vụ. Nó định nghĩa cách nhận diện một nhóm endpoint và cung cấp điểm truy cập. Controller và dataplane của Kubernetes phối hợp để biến định nghĩa đó thành đường đi lưu lượng.

Service có thể được công bố theo những cách khác nhau. `ClusterIP` phục vụ giao tiếp nội bộ; `NodePort` mở một cổng trên node; `LoadBalancer` yêu cầu tích hợp hạ tầng cung cấp bộ cân bằng tải bên ngoài. Dù cách truy cập khác nhau, Service vẫn có thể dùng tập endpoint được tạo từ selector để chuyển lưu lượng đến Pod.

## 3. EndpointSlice và danh sách bản sao có thể nhận lưu lượng

Khi Service có selector, EndpointSlice controller theo dõi các Pod phù hợp và tạo hoặc cập nhật các **EndpointSlice**. EndpointSlice lưu thông tin endpoint như địa chỉ IP, cổng, node và các condition liên quan đến trạng thái phục vụ.

Một endpoint có thể có các condition quan trọng:

- `ready`: endpoint có được xem là sẵn sàng nhận lưu lượng thông thường hay không.
- `serving`: endpoint có đang phục vụ hay không; hữu ích khi phân biệt trạng thái phục vụ với quá trình kết thúc.
- `terminating`: endpoint đang trong quá trình kết thúc hay không.

Trong trường hợp thông thường, Pod chỉ trở thành Ready sau khi các container cần thiết chạy và readiness probe thành công. EndpointSlice controller phản ánh trạng thái đó để dataplane có thể chọn endpoint phù hợp. Pod chưa Ready thường không được dùng cho lưu lượng Service thông thường.

```mermaid
flowchart TD
    A[Pod labels va trang thai] --> B[Service selector]
    B --> C[EndpointSlice controller]
    C --> D[EndpointSlice: IP, port, conditions]
    D --> E[Cluster dataplane]
    F[Client] --> G[Service ClusterIP va port]
    G --> E
    E --> H[Endpoint Pod Ready 1]
    E --> I[Endpoint Pod Ready 2]
    E --> J[Endpoint Pod Ready 3]
```

Nếu Service không có selector, Kubernetes không tự tìm Pod theo nhãn. Người vận hành hoặc một controller khác phải quản lý EndpointSlice/endpoint tương ứng. Cách này có thể dùng để đại diện cho dịch vụ nằm ngoài cluster, nhưng cần quản lý địa chỉ và vòng đời endpoint riêng.

### Readiness quyết định bản sao có tham gia phục vụ hay không

Readiness probe kiểm tra khả năng nhận lưu lượng của container ứng dụng. Ví dụ, ứng dụng có thể đã mở cổng nhưng chưa nạp xong cache hoặc chưa thiết lập kết nối đến dependency cần thiết. Readiness endpoint chỉ trả thành công khi ứng dụng thật sự có thể xử lý yêu cầu.

Ví dụ cấu hình trong Pod template:

```yaml
readinessProbe:
  httpGet:
    path: /readyz
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
```

Khi probe thất bại, Pod có thể vẫn ở phase `Running`, nhưng condition `Ready` trở thành false. Endpoint tương ứng thường không được chọn cho lưu lượng mới qua Service thông thường. Khi probe thành công trở lại, endpoint có thể tham gia phục vụ lần nữa.

Readiness cần phản ánh đúng điều kiện phục vụ. Nếu probe quá đơn giản, Pod có thể được đánh dấu Ready trong khi ứng dụng chưa thực sự xử lý được yêu cầu. Nếu probe quá nghiêm ngặt hoặc phụ thuộc vào một dịch vụ chập chờn, nhiều Pod có thể đồng thời bị loại khỏi endpoint, khiến dịch vụ mất khả năng phục vụ dù tiến trình vẫn chạy.

Readiness probe cũng không phải cơ chế kiểm tra mọi request. Nó là tín hiệu định kỳ để Kubernetes cập nhật trạng thái sẵn sàng. Ứng dụng vẫn cần xử lý lỗi từng request, timeout và dependency trong thời gian chạy.

## 4. Dataplane phân phối kết nối như thế nào?

Khi client kết nối đến ClusterIP và port của Service, dataplane trên node chuyển kết nối đến một endpoint tương ứng. Trong cấu hình Kubernetes truyền thống, kube-proxy theo dõi Service và EndpointSlice rồi lập trình luật chuyển tiếp trên node. Cách triển khai có thể sử dụng iptables hoặc IPVS; một số cluster dùng dataplane dựa trên eBPF hoặc giải pháp mạng khác thay thế kube-proxy.

Ở mức khái quát, đường đi của một kết nối như sau:

1. Client phân giải tên Service qua DNS hoặc sử dụng ClusterIP đã biết.
2. Client mở kết nối đến ClusterIP và Service port.
3. Dataplane tra cứu luật Service và tập endpoint đủ điều kiện.
4. Một endpoint được chọn; địa chỉ đích được chuyển thành IP Pod và target port.
5. Gói tin đi qua mạng cluster đến node chứa Pod đích.
6. Pod nhận kết nối và ứng dụng xử lý request.

```mermaid
sequenceDiagram
    participant C as Client Pod
    participant S as Service ClusterIP
    participant D as Dataplane
    participant P1 as Pod catalog-1
    participant P2 as Pod catalog-2
    C->>S: Ket noi TCP den port 80
    S->>D: Chuyen tiep theo Service rules
    D->>P2: Chon endpoint va gui den port 8080
    P2-->>C: Phan hoi qua ket noi
```

Điểm quan trọng là Service abstraction không yêu cầu mọi cluster phải dùng cùng một implementation dataplane. Người vận hành cần hiểu cluster đang dùng kube-proxy, eBPF hay một giải pháp khác khi điều tra đường đi gói tin.

## 5. Cân bằng tải không đồng nghĩa chia đều từng request

Một Service thông thường phân phối kết nối theo cơ chế của dataplane, thường ở lớp mạng hoặc lớp transport. Trong nhiều cấu hình, endpoint được chọn khi một kết nối mới được tạo; các gói tin thuộc cùng kết nối tiếp tục đến cùng endpoint nhờ trạng thái connection tracking hoặc cơ chế tương đương.

Điều đó có một số hệ quả:

- Một kết nối TCP lâu dài có thể gửi hàng nghìn HTTP request đến cùng một Pod.
- Một client mở nhiều kết nối có thể được phân phối đến nhiều Pod, nhưng không nhất thiết mỗi Pod nhận đúng cùng số request.
- Một số kết nối có thời gian xử lý dài hoặc lưu lượng lớn hơn, nên số kết nối bằng nhau cũng không bảo đảm CPU hay request load bằng nhau.
- Khi endpoint thay đổi, các kết nối đang tồn tại không nhất thiết được chuyển sang Pod khác. Kết nối hiện tại có thể tiếp tục, timeout hoặc bị đóng tùy trạng thái và implementation.

Vì vậy, nếu yêu cầu là phân phối từng HTTP request theo độ trễ, tải hiện tại hoặc trọng số, một Service L4 đơn giản có thể không đủ. Có thể cần proxy hoặc ingress/gateway ở lớp L7 có khả năng hiểu HTTP, thực hiện health check, retry có kiểm soát, circuit breaking hoặc weighted routing. Các tính năng này phụ thuộc sản phẩm và cấu hình gateway.

Không nên giả định cân bằng tải mặc định luôn round-robin hoàn hảo. Thuật toán và tính chất phân phối phụ thuộc dataplane. Ngay cả khi lựa chọn endpoint có vẻ đều, connection reuse và khác biệt thời gian xử lý vẫn làm mức tải thực tế lệch nhau.

## 6. Session affinity và ảnh hưởng đến phân phối

Một số ứng dụng có trạng thái phiên lưu cục bộ trong bộ nhớ của Pod. Nếu request tiếp theo của cùng client đến một Pod khác, ứng dụng có thể không tìm thấy session. Cách thiết kế bền vững hơn là lưu session ở kho dùng chung hoặc dùng token/stateless session. Tuy nhiên, Kubernetes Service có tùy chọn `sessionAffinity: ClientIP` để giữ các kết nối từ cùng địa chỉ client gắn với cùng endpoint trong một khoảng thời gian.

Ví dụ:

```yaml
spec:
  selector:
    app: catalog
  sessionAffinity: ClientIP
  sessionAffinityConfig:
    clientIP:
      timeoutSeconds: 10800
  ports:
    - port: 80
      targetPort: 8080
```

Session affinity có thể giúp một số ứng dụng cũ duy trì tính liên tục của phiên, nhưng nó làm giảm mức phân tán. Nhiều người dùng có thể đi qua cùng một NAT hoặc proxy và cùng xuất hiện dưới một địa chỉ client, khiến lưu lượng dồn vào một endpoint. Affinity cũng không phải bảo đảm tuyệt đối rằng dữ liệu session sẽ sống sót khi Pod bị thay thế.

Với ứng dụng cần khả năng mở rộng và tự phục hồi, nên ưu tiên lưu trạng thái phiên ở hệ thống dùng chung hoặc thiết kế request stateless. Chỉ bật affinity khi có lý do cụ thể và đã đo tác động đến phân phối tải.

## 7. Topology và vị trí của endpoint

Trong cluster nhiều node hoặc nhiều zone, endpoint có thể nằm gần hoặc xa client về mặt mạng. Phân phối đến endpoint gần có thể giảm độ trễ và lưu lượng liên zone, nhưng nếu chỉ ưu tiên endpoint cục bộ, một zone ít replica hoặc đang chịu tải cao có thể trở thành điểm nóng.

Kubernetes có các cơ chế hỗ trợ phân phối theo topology, như topology-aware routing/hints hoặc các thiết lập traffic distribution tùy phiên bản và dataplane. Cấu hình có thể hướng client đến endpoint trong cùng zone khi phù hợp, nhưng hành vi phụ thuộc số endpoint, topology và chính sách cluster. Nếu không đủ điều kiện, dataplane có thể dùng endpoint ở zone khác để bảo đảm khả năng phục vụ.

Ngoài ra, Service có `internalTrafficPolicy: Local` để giới hạn lưu lượng nội bộ đến endpoint trên cùng node; `externalTrafficPolicy: Local` có thể giữ nguồn client khi nhận lưu lượng qua NodePort hoặc LoadBalancer, tùy đường đi. Những tùy chọn này thay đổi tập endpoint có thể được chọn và có thể gây mất khả năng phục vụ nếu node nhận traffic không có endpoint cục bộ. Chỉ dùng sau khi đã thiết kế phân bố Pod và health check phù hợp.

## 8. Cân bằng tải trong quá trình rollout và tự phục hồi

Khi Deployment cập nhật phiên bản, controller tạo Pod mới theo chiến lược rollout. Pod mới chỉ nên nhận lưu lượng sau khi readiness probe thành công và endpoint được cập nhật. Pod cũ được đánh dấu kết thúc và bị loại khỏi tập endpoint phù hợp khi quá trình termination diễn ra.

Trình tự tổng quát:

1. Deployment controller tạo Pod mới.
2. Pod mới được schedule và container khởi chạy.
3. Readiness probe xác nhận Pod mới có thể phục vụ.
4. EndpointSlice phản ánh endpoint mới đủ điều kiện nhận lưu lượng.
5. Deployment tiếp tục giảm Pod cũ theo chiến lược cập nhật.
6. Pod cũ kết thúc theo grace period; ứng dụng nên ngừng nhận request mới và hoàn tất request đang xử lý nếu có thể.

Khi Pod không còn Ready, endpoint thường không nhận kết nối mới. Nếu Pod bị xóa, EndpointSlice được cập nhật để loại endpoint đó. Controller của workload có thể tạo Pod thay thế; sau khi Pod mới Ready, endpoint mới tham gia phân phối.

`terminationGracePeriodSeconds` và cơ chế graceful shutdown cần được thiết kế cùng readiness. Khi bắt đầu dừng, ứng dụng nên ngừng nhận request mới, xử lý nốt request đang chạy trong thời gian cho phép rồi kết thúc. Nếu tiến trình thoát ngay hoặc endpoint bị loại quá muộn, client có thể gặp lỗi trong lúc rollout.

## 9. Ví dụ hoàn chỉnh: Deployment và Service

Manifest sau tạo ba replica của dịch vụ `catalog` và một Service chọn chúng. Readiness probe chỉ đánh dấu Pod sẵn sàng khi endpoint `/readyz` phản hồi thành công.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  labels:
    app: catalog
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:2.2.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
---
apiVersion: v1
kind: Service
metadata:
  name: catalog
spec:
  type: ClusterIP
  selector:
    app: catalog
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
```

Áp dụng và kiểm tra:

```bash
kubectl apply -f catalog.yaml
kubectl rollout status deployment/catalog
kubectl get pods -l app=catalog -o wide
kubectl get service catalog
kubectl get endpointslice -l kubernetes.io/service-name=catalog
```

Khi cả ba Pod Ready, EndpointSlice thông thường sẽ chứa ba endpoint đủ điều kiện phục vụ. Nếu một Pod mất readiness, điều kiện endpoint thay đổi và dataplane cập nhật đường đi cho các kết nối mới. Khi scale Deployment lên năm replica, controller tạo thêm Pod; các endpoint mới chỉ tham gia sau khi chúng đáp ứng điều kiện Ready.

## 10. Chẩn đoán khi Service không phân phối lưu lượng như mong đợi

Nên kiểm tra từ định nghĩa Service đến Pod và dataplane theo thứ tự:

| Biểu hiện | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Service có ClusterIP nhưng không có endpoint | Selector không khớp nhãn Pod, Pod chưa tồn tại hoặc không Ready | `kubectl describe service`, `kubectl get pods --show-labels`, EndpointSlice |
| EndpointSlice có địa chỉ nhưng không Ready | Readiness probe thất bại hoặc Pod đang kết thúc | `kubectl describe pod`, container logs và endpoint conditions |
| Một số Pod không nhận traffic | Nhãn không đồng nhất, readiness không đạt hoặc topology/policy giới hạn endpoint | Pod labels, EndpointSlice, topology và traffic policy |
| Request lỗi khi rollout | Graceful shutdown chưa đúng, readiness báo quá sớm hoặc quá muộn | Deployment rollout, Pod events, probe và log ứng dụng |
| Tải dồn vào một Pod | Kết nối lâu dài, session affinity, NAT hoặc phân phối theo connection | Số connection, request rate từng Pod, Service affinity và dataplane |
| Client không kết nối được ClusterIP | Network policy, dataplane, route hoặc port/targetPort sai | DNS, Service ports, EndpointSlice, CNI và kube-proxy/eBPF logs |
| Pod Ready nhưng request vẫn lỗi | Readiness không phản ánh đúng khả năng xử lý hoặc lỗi nằm ở tầng ứng dụng | Kiểm tra endpoint health, dependency và log request |

Các lệnh hữu ích:

```bash
kubectl describe service catalog
kubectl get pods -l app=catalog --show-labels
kubectl get endpointslice -l kubernetes.io/service-name=catalog -o yaml
kubectl describe pod <pod-name>
kubectl logs <pod-name> -c catalog
kubectl get events --sort-by=.lastTimestamp
```

Nếu EndpointSlice đúng nhưng kết nối vẫn thất bại, tiếp tục kiểm tra dataplane của cluster, CNI, network policy, firewall và đường đi giữa node. Nếu chỉ một số client gặp vấn đề, kiểm tra DNS cache, connection reuse, proxy/NAT và chính sách affinity của Service.

## 11. Nguyên tắc thiết kế cân bằng tải đáng tin cậy

- **Dùng Service làm điểm truy cập ổn định:** client nên gọi tên Service thay vì giữ IP Pod.
- **Đồng bộ selector với Pod labels:** selector phải chọn đúng nhóm workload và tránh trùng nhãn với ứng dụng khác.
- **Thiết kế readiness có ý nghĩa:** chỉ báo Ready khi ứng dụng thực sự có thể nhận request; tránh probe quá nông hoặc quá nhạy.
- **Đo tải theo request và connection:** số kết nối không phản ánh đầy đủ số request, thời gian xử lý hoặc mức sử dụng tài nguyên.
- **Hiểu dataplane của cluster:** xác định kube-proxy, IPVS, iptables hay eBPF đang xử lý Service để chẩn đoán đúng.
- **Cẩn trọng với session affinity và topology:** chúng có thể cải thiện tính liên tục hoặc độ trễ nhưng cũng làm giảm lựa chọn endpoint.
- **Phối hợp readiness với graceful shutdown:** tránh đưa Pod chưa sẵn sàng vào phục vụ hoặc để request mới đi vào Pod đang dừng.
- **Quan sát từng bản sao:** theo dõi request rate, error rate, latency, connection count và trạng thái Ready trên từng Pod.

Service cung cấp điểm truy cập ổn định; EndpointSlice mô tả các endpoint và điều kiện phục vụ; dataplane chuyển kết nối đến một bản sao phù hợp. Khi readiness, phân bố Pod, chính sách affinity và vòng đời rollout được thiết kế đồng bộ, cân bằng tải giúp tận dụng nhiều replica và duy trì khả năng phục vụ khi workload thay đổi.
