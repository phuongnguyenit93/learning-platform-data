# Xác định năng lực điều phối lưu lượng và quan sát theo phiên bản

**Chương: Tiêu chí lựa chọn**

Bài học thuộc dịch vụ `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. Trong quy trình runtime delivery, chiến lược triển khai quyết định phiên bản cũ và phiên bản mới cùng tồn tại trong bao lâu, người dùng được chuyển sang phiên bản mới theo cách nào, hệ thống cần thêm bao nhiêu tài nguyên và phạm vi ảnh hưởng khi bản phát hành gặp lỗi.

Bài học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và rủi ro. Người học sẽ thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, giữ tương thích dữ liệu và rollback trên Kubernetes hoặc nền tảng cloud.

## 1. Năng lực cần có khi triển khai theo phiên bản

Một chiến lược triển khai tốt phải trả lời được sáu câu hỏi:

1. **Phiên bản nào đang nhận lưu lượng?** Có thể xác định chính xác workload, image, revision hoặc release ID đang phục vụ request hay không?
2. **Lưu lượng được chuyển như thế nào?** Chuyển toàn bộ một lần, chuyển theo từng nhóm Pod hay tăng dần theo tỷ lệ phần trăm?
3. **Khi nào phiên bản mới được nhận traffic?** Hệ thống có kiểm tra readiness và khả năng phục vụ request trước khi đưa Pod vào Endpoint hay không?
4. **Làm sao biết bản phát hành đang tốt?** Có thể so sánh tỷ lệ lỗi, độ trễ, tài nguyên và chỉ số nghiệp vụ giữa các phiên bản hay không?
5. **Hai phiên bản có dùng chung dữ liệu an toàn không?** Trong thời gian rollout, phiên bản cũ và mới có thể cùng đọc, ghi vào schema và message format hiện tại không?
6. **Có thể khôi phục nhanh đến đâu?** Có thể chuyển traffic về bản ổn định, khôi phục image cũ và xác minh dịch vụ sau rollback không?

Cần phân biệt ba khái niệm thường bị nhầm lẫn:

- **Health check** xác định một tiến trình đã khởi động, còn sống hoặc sẵn sàng nhận traffic.
- **Observability** cung cấp bằng chứng về hành vi của hệ thống qua metrics, logs và traces, bao gồm cả chất lượng của từng phiên bản.
- **Rollback** là quy trình đưa dịch vụ về trạng thái phát hành an toàn trước đó. Khôi phục Deployment không tự động đảo ngược thay đổi dữ liệu hoặc tác động bên ngoài.

## 2. So sánh bốn chiến lược triển khai

| Tiêu chí | Recreate | Rolling Update | Blue-Green | Canary |
|---|---|---|---|---|
| Cách triển khai | Dừng bản cũ rồi tạo bản mới | Thay Pod theo từng đợt | Dựng môi trường mới song song, sau đó chuyển traffic | Cho một tỷ lệ nhỏ traffic vào bản mới rồi tăng dần |
| Downtime | Thường có downtime trong lúc thay thế | Thường rất thấp hoặc gần 0 nếu đủ capacity và readiness đúng | Có thể gần 0 nếu điểm chuyển traffic hoạt động tốt | Có thể gần 0 nếu routing hoạt động tốt |
| Tài nguyên | Thường chỉ cần một bộ workload tại một thời điểm | Cần phần capacity bổ sung theo `maxSurge` | Cao nhất; thường phải duy trì gần hai bộ workload | Cần workload ổn định và thêm một phần capacity cho canary |
| Phạm vi ảnh hưởng | Toàn bộ người dùng khi bản mới được đưa lên | Tăng theo từng đợt Pod | Chuyển từ 0 lên 100% tại thời điểm cutover | Tăng dần theo tỷ lệ traffic |
| Độ phức tạp | Thấp | Thấp đến trung bình | Trung bình đến cao | Cao; cần routing có trọng số và quan sát tốt |
| Khả năng rollback | Phải triển khai lại bản cũ; dịch vụ có thể gián đoạn lần nữa | Có thể undo rollout nếu revision cũ còn khả dụng | Chuyển Service hoặc load balancer về môi trường cũ | Đưa tỷ lệ canary về 0% hoặc ngừng route đến bản mới |
| Rủi ro nổi bật | Downtime và lỗi ảnh hưởng toàn bộ dịch vụ | Phiên bản lỗi có thể nhận traffic trong lúc rollout; thiếu capacity hoặc probe sai làm rollout thất bại | Cutover chuyển toàn bộ người dùng cùng lúc; hai môi trường có thể không tương đương | Metrics sai hoặc traffic mẫu không đại diện có thể khiến quyết định tăng traffic sai |

Các nhận định về downtime là điều kiện mục tiêu, không phải cam kết tuyệt đối. Session đang mở, kết nối dài, load balancer, thời gian drain connection, capacity, readiness probe và phụ thuộc bên ngoài đều có thể làm thời gian gián đoạn thực tế khác nhau.

### 2.1. Recreate

Recreate dừng các Pod thuộc phiên bản cũ trước khi tạo Pod của phiên bản mới. Trong khoảng thời gian giữa hai bước, Service có thể không còn endpoint sẵn sàng nên request bị lỗi hoặc phải chờ.

**Ưu điểm**

- Cách vận hành đơn giản, dễ hiểu.
- Không cần duy trì đồng thời hai phiên bản của workload.
- Tránh được một số tình huống hai phiên bản cùng xử lý request hoặc cùng ghi dữ liệu trong thời gian chuyển đổi.

**Hạn chế và rủi ro**

- Downtime là đặc tính thường gặp của chiến lược này.
- Nếu bản mới không khởi động được, dịch vụ tiếp tục gián đoạn cho đến khi sửa lỗi hoặc triển khai lại bản cũ.
- Không có giai đoạn cho một nhóm nhỏ người dùng thử bản mới trước khi toàn bộ traffic chuyển sang.

**Khi nên chọn**

Dùng Recreate cho workload nội bộ, tác vụ có lịch bảo trì, dịch vụ chấp nhận được khoảng dừng hoặc trường hợp chỉ có một tiến trình được phép chạy tại một thời điểm. Không nên chọn chỉ vì cấu hình dễ; cần xác nhận rõ thời gian downtime được chấp nhận.

Trong Kubernetes, cấu hình Deployment có thể chọn:

```yaml
spec:
  strategy:
    type: Recreate
```

Khi cập nhật Pod template, Deployment sẽ kết thúc các Pod cũ trước khi tạo Pod mới. Cần có kế hoạch thông báo, xử lý request đang chạy và khôi phục nếu phiên bản mới không hoạt động.

### 2.2. Rolling Update

Rolling Update thay thế Pod theo từng đợt. Một số Pod cũ tiếp tục phục vụ trong khi Pod mới được tạo và kiểm tra. Khi Pod mới Ready, nó có thể được đưa vào Endpoint của Service; các Pod cũ tiếp tục được thay thế theo chính sách rollout.

Hai tham số quan trọng:

- `maxSurge`: số Pod bổ sung tối đa được phép tạo vượt số replica mong muốn trong quá trình cập nhật.
- `maxUnavailable`: số Pod tối đa có thể không khả dụng trong quá trình cập nhật.

Ví dụ Deployment có 4 replica, `maxSurge: 1` và `maxUnavailable: 0`: Kubernetes có thể tạo thêm một Pod mới, nhưng không chủ động làm giảm số Pod khả dụng dưới 4 trong tiến trình rollout. Điều này cần đủ tài nguyên để chạy Pod bổ sung.

Ví dụ cấu hình:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: store-api
spec:
  replicas: 4
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: store-api
  template:
    metadata:
      labels:
        app: store-api
        version: "2.4.0"
    spec:
      containers:
        - name: api
          image: registry.example.com/store-api:2.4.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: "1"
              memory: 512Mi
```

Service có thể chọn tất cả Pod cùng ứng dụng; Pod Ready của phiên bản cũ và mới cùng tham gia phục vụ trong thời gian chuyển tiếp:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: store-api
spec:
  selector:
    app: store-api
  ports:
    - name: http
      port: 80
      targetPort: http
```

Trong ví dụ này, nhãn `version` giúp truy vấn và phân tích theo phiên bản. Selector của Deployment chỉ dùng nhãn ổn định `app`; không đưa nhãn phiên bản thay đổi vào `spec.selector.matchLabels`, vì selector của Deployment là trường bất biến.

**Ưu điểm**

- Giảm hoặc loại bỏ downtime nếu còn đủ Pod khỏe mạnh và capacity.
- Không cần nhân đôi toàn bộ môi trường.
- Có thể giới hạn số Pod bị thay thế cùng lúc.
- Là lựa chọn mặc định phù hợp cho nhiều dịch vụ stateless.

**Hạn chế và rủi ro**

- Hai phiên bản có thể cùng nhận traffic và cùng truy cập dữ liệu trong một khoảng thời gian.
- Nếu readiness probe báo Ready quá sớm, Pod chưa phục vụ được request vẫn có thể nhận traffic.
- Nếu thiếu CPU, memory hoặc quota cho Pod surge, rollout có thể chậm hoặc mắc kẹt.
- Lỗi chỉ xuất hiện dưới tải thực tế có thể xảy ra sau khi một số Pod mới đã nhận request.

Rolling Update phù hợp khi cần phát hành thường xuyên, muốn giảm downtime và ứng dụng có thể chạy tương thích giữa các phiên bản trong giai đoạn chuyển tiếp.

### 2.3. Blue-Green

Blue-Green duy trì hai môi trường độc lập:

- **Blue** là phiên bản hiện tại đang phục vụ người dùng.
- **Green** là phiên bản mới được triển khai và kiểm tra trước khi nhận traffic chính.

Sau khi Green vượt qua kiểm tra sức khỏe, kiểm thử tích hợp và kiểm tra nghiệp vụ, hệ thống chuyển Service hoặc load balancer từ Blue sang Green. Blue được giữ lại trong một khoảng thời gian để có thể chuyển traffic ngược lại nếu cần.

Ví dụ dùng label để phân biệt hai nhóm Pod. Service đang chọn Blue:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: store-api
spec:
  selector:
    app: store-api
    track: blue
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

Deployment Green cần có nhãn tương ứng trong Pod template:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: store-api-green
spec:
  replicas: 4
  selector:
    matchLabels:
      app: store-api
      track: green
  template:
    metadata:
      labels:
        app: store-api
        track: green
        version: "2.4.0"
    spec:
      containers:
        - name: api
          image: registry.example.com/store-api:2.4.0
          ports:
            - containerPort: 8080
```

Trong môi trường thực tế, nên có Service preview riêng chọn `app: store-api` và `track: green` để kiểm tra Green mà không chuyển traffic người dùng. Sau khi xác minh Green khỏe mạnh, chuyển selector của Service chính:

```bash
kubectl patch service store-api --type merge -p '{"spec":{"selector":{"app":"store-api","track":"green"}}}'
```

Nếu phát hiện lỗi sau cutover và Blue vẫn còn hoạt động, chuyển lại:

```bash
kubectl patch service store-api --type merge -p '{"spec":{"selector":{"app":"store-api","track":"blue"}}}'
```

**Ưu điểm**

- Có thể kiểm tra phiên bản mới trong môi trường riêng trước khi phục vụ người dùng.
- Cutover nhanh và đường rollback ở tầng routing rõ ràng.
- Dễ xác định môi trường nào đang nhận traffic chính.

**Hạn chế và rủi ro**

- Cần capacity gần gấp đôi cho workload trong thời gian hai môi trường cùng tồn tại; dữ liệu, cache và dịch vụ phụ trợ có thể làm chi phí thực tế cao hơn.
- Cutover vẫn chuyển phần lớn hoặc toàn bộ traffic cùng lúc. Một lỗi chỉ xuất hiện dưới tải production có thể ảnh hưởng rộng ngay sau chuyển đổi.
- Green phải tương đương Blue về cấu hình, secret, network policy, quyền truy cập và phụ thuộc.
- Chuyển traffic về Blue không tự khôi phục các thay đổi dữ liệu mà Green đã ghi.

Blue-Green phù hợp với dịch vụ quan trọng cần cutover nhanh và rollback rõ ràng, khi ngân sách tài nguyên cho phép duy trì hai môi trường.

### 2.4. Canary

Canary đưa một phần nhỏ traffic đến phiên bản mới trong khi phần còn lại vẫn đến phiên bản ổn định. Đội vận hành quan sát metrics và chỉ tăng tỷ lệ traffic khi kết quả nằm trong ngưỡng chấp nhận.

Một lộ trình minh họa:

```text
Stable 100% / Canary 0%
          |
          v
Stable 95% / Canary 5%
          |
          v
Stable 90% / Canary 10%
          |
          v
Stable 75% / Canary 25%
          |
          v
Stable 50% / Canary 50%
          |
          v
Stable 0%  / Canary 100%
```

Mỗi bước cần có thời gian quan sát và lượng request đủ lớn. Nếu có tín hiệu xấu, giữ nguyên hoặc đưa Canary về 0% trước khi quyết định tiếp tục.

Kubernetes Service thông thường chọn endpoint theo cơ chế cân bằng tải của Service; nó không cung cấp chính sách tỷ lệ phần trăm theo phiên bản. Muốn điều khiển weighted traffic, cần dùng Ingress Controller, service mesh, progressive delivery controller hoặc load balancer cloud có hỗ trợ.

Ví dụ dưới đây minh họa cách cấu hình Canary Ingress với **NGINX Ingress Controller**. Ingress chính đã trỏ đến Service ổn định; Canary Ingress dùng cùng host và path nhưng trỏ đến Service của phiên bản mới:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: store-api-canary
  annotations:
    nginx.ingress.kubernetes.io/canary: "true"
    nginx.ingress.kubernetes.io/canary-weight: "10"
spec:
  ingressClassName: nginx
  rules:
    - host: store.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: store-api-canary
                port:
                  number: 80
```

Với cấu hình này, NGINX Ingress Controller phân phối một tỷ lệ request xấp xỉ 10% đến backend Canary theo chính sách của controller. Tỷ lệ thực tế có thể chịu ảnh hưởng bởi session affinity, kết nối kéo dài và cấu hình routing. Cần xác minh hành vi trên đúng phiên bản controller đang sử dụng.

**Ưu điểm**

- Giới hạn phạm vi ảnh hưởng ban đầu.
- Có thể phát hiện lỗi về hiệu năng hoặc nghiệp vụ dưới tải production trước khi phát hành cho toàn bộ người dùng.
- Có thể dừng hoặc giảm traffic đến bản mới mà không cần thay thế toàn bộ workload.

**Hạn chế và rủi ro**

- Cần cơ chế routing có trọng số và telemetry đủ tin cậy.
- Cần xác định nhóm người dùng hoặc loại request nào được đưa vào Canary; mẫu traffic quá nhỏ hoặc không đại diện có thể bỏ sót lỗi.
- Vận hành phức tạp hơn do phải theo dõi nhiều phiên bản cùng lúc.
- Nếu hai phiên bản không tương thích dữ liệu, Canary vẫn có thể gây lỗi dù tỷ lệ traffic thấp.

Canary phù hợp khi rủi ro phát hành cao, cần xác minh hành vi dưới tải thật và đội vận hành có khả năng so sánh chỉ số giữa phiên bản ổn định với phiên bản mới.

## 3. Chọn chiến lược theo yêu cầu

Không có chiến lược tốt nhất cho mọi dịch vụ. Hãy xác định giới hạn downtime, capacity, mức độ quan trọng của dịch vụ, khả năng điều phối traffic và chất lượng observability trước khi quyết định.

| Yêu cầu ưu tiên | Chiến lược thường phù hợp | Điều kiện cần xác nhận |
|---|---|---|
| Chấp nhận downtime, cần quy trình đơn giản, tài nguyên hạn chế | Recreate | Có maintenance window và phương án phục hồi khi bản mới lỗi |
| Muốn giảm downtime, phát hành thường xuyên, ứng dụng tương thích giữa hai phiên bản | Rolling Update | Có readiness probe đúng, đủ capacity cho surge và schema tương thích |
| Cần kiểm tra môi trường mới trước khi cutover và rollback nhanh | Blue-Green | Có tài nguyên duy trì hai môi trường, cấu hình tương đương và routing chuyển đổi được |
| Muốn giới hạn người dùng chịu ảnh hưởng và đánh giá dần dưới tải production | Canary | Có weighted routing, metrics theo phiên bản, ngưỡng dừng và người chịu trách nhiệm quyết định |

Có thể dùng luồng quyết định sau:

```mermaid
flowchart TD
    A["Xác định downtime được phép"] --> B{"Có chấp nhận downtime?"}
    B -->|Có| C{"Tài nguyên rất hạn chế và workload đơn giản?"}
    C -->|Có| D["Recreate"]
    C -->|Không| E["Cân nhắc Rolling Update"]
    B -->|Không| F{"Có đủ capacity cho hai môi trường?"}
    F -->|Có| G{"Cần kiểm tra toàn bộ môi trường mới trước cutover?"}
    G -->|Có| H["Blue-Green"]
    G -->|Không| I{"Có weighted routing và observability theo phiên bản?"}
    F -->|Không| I
    I -->|Có| J["Canary"]
    I -->|Không| K["Rolling Update và cải thiện health check, capacity, telemetry"]
```

Trước khi chốt lựa chọn, hãy trả lời:

- Downtime tối đa được phép là bao lâu? Có yêu cầu duy trì request đang xử lý không?
- Capacity còn lại đủ để chạy thêm Pod hoặc cả môi trường thứ hai không?
- Hệ thống có thể route theo phiên bản hoặc theo tỷ lệ traffic không?
- Có thể phân biệt metrics, logs và traces của từng phiên bản không?
- Phiên bản cũ và mới có thể cùng chạy trên schema dữ liệu hiện tại không?
- Rollback cần bao nhiêu bước, mất bao lâu và ai có quyền thực hiện?

## 4. Kiểm tra sức khỏe trước khi chuyển traffic

Trong Kubernetes, ba probe có vai trò khác nhau:

| Probe | Câu hỏi | Hành động của Kubernetes |
|---|---|---|
| Startup probe | Ứng dụng đã khởi động xong chưa? | Chưa chạy các probe khác cho đến khi startup thành công |
| Readiness probe | Pod có thể nhận request vào lúc này không? | Pod không Ready sẽ bị loại khỏi endpoint phục vụ của Service |
| Liveness probe | Tiến trình có còn hoạt động bình thường không? | Nếu thất bại liên tiếp theo cấu hình, container được khởi động lại |

Một số nguyên tắc khi thiết kế probe:

- Readiness phải phản ánh khả năng thực sự phục vụ request. Không nên trả thành công ngay khi process vừa mở port nếu ứng dụng còn tải cấu hình hoặc kết nối dependency bắt buộc.
- Liveness nên kiểm tra trạng thái cục bộ của tiến trình. Nếu kiểm tra sâu mọi dependency bên ngoài, sự cố ở một dịch vụ phụ trợ có thể khiến toàn bộ Pod đồng loạt restart.
- Startup probe hữu ích cho ứng dụng khởi động chậm; nó tránh để liveness probe kết luận ứng dụng lỗi quá sớm.
- Timeout, period và failure threshold phải phù hợp với thời gian khởi động và đặc tính tải thực tế.
- Kiểm tra probe trong lúc tải tăng và khi dependency gặp sự cố, không chỉ khi chạy thử ở máy cá nhân.

Pod Ready là điều kiện cần để nhận traffic qua Service, nhưng chưa chứng minh phiên bản mới hoạt động đúng về nghiệp vụ. Vì vậy, health check phải đi cùng quan sát metrics và kiểm thử request thực tế.

## 5. Quan sát bản phát hành theo phiên bản

Trước khi triển khai, ghi nhận baseline của phiên bản ổn định. Trong và sau rollout, so sánh bản mới với baseline dưới điều kiện tải tương đương.

| Nhóm quan sát | Chỉ số nên theo dõi | Dấu hiệu cần điều tra |
|---|---|---|
| Độ tin cậy | Tỷ lệ request thành công, HTTP 5xx, timeout | Error rate tăng sau khi traffic chuyển sang bản mới |
| Độ trễ | p50, p95, p99 latency | p95/p99 tăng dù tỷ lệ lỗi chưa tăng |
| Tài nguyên | CPU, memory, network, số request đồng thời | CPU throttling, OOM, saturation hoặc queue tăng |
| Kubernetes | Pod Ready, restart count, probe failure, rollout progress | Pod liên tục restart hoặc không đạt Ready |
| Nghiệp vụ | Tỷ lệ checkout thành công, thanh toán thành công, job hoàn tất hoặc sự kiện được xử lý | Hạ tầng vẫn xanh nhưng kết quả nghiệp vụ giảm |
| Phụ thuộc | Database latency, connection pool, cache hit rate, queue lag | Bản mới làm tăng tải hoặc gây nghẽn dependency |

Mỗi bản phát hành nên có thông tin nhận diện nhất quán, chẳng hạn image digest, release ID, commit SHA và version. Gắn thông tin này vào log, trace và metric theo cách nền tảng hỗ trợ để có thể trả lời:

- Request lỗi đến từ phiên bản nào?
- Phiên bản mới có độ trễ cao hơn phiên bản cũ không?
- Lỗi bắt đầu từ thời điểm nào so với lúc chuyển traffic?
- Tỷ lệ lỗi có tăng ở một route, nhóm người dùng hoặc vùng triển khai cụ thể không?

Một quy trình quan sát thực tế:

1. Ghi baseline trước phát hành trong một khoảng thời gian có tải đại diện.
2. Bắt đầu rollout hoặc chuyển một tỷ lệ nhỏ traffic.
3. Chờ đủ thời gian và số request để metrics có ý nghĩa.
4. So sánh error rate, latency, saturation và chỉ số nghiệp vụ giữa các phiên bản.
5. Chỉ tăng traffic khi các chỉ số nằm trong ngưỡng đã thống nhất.
6. Dừng rollout hoặc rollback khi xuất hiện điều kiện dừng.

Ví dụ, đội vận hành có thể quy định dừng Canary khi tỷ lệ 5xx vượt ngưỡng cảnh báo, p95 latency tăng đáng kể so với baseline hoặc tỷ lệ giao dịch thành công giảm. Các ngưỡng cụ thể phải dựa trên SLO, đặc điểm traffic và mức biến động bình thường của dịch vụ; không nên dùng một con số cố định cho mọi ứng dụng.

Logs giúp tìm nguyên nhân của request lỗi; traces giúp lần theo request qua nhiều dịch vụ; metrics giúp nhận diện xu hướng và đánh giá mức ảnh hưởng. Cần liên kết cả ba với release ID để việc điều tra sau phát hành có căn cứ.

## 6. Bảo đảm tương thích dữ liệu giữa các phiên bản

Rolling Update, Blue-Green và Canary có thể làm phiên bản cũ và mới cùng chạy. Do đó, thay đổi schema database, message hoặc API nội bộ phải hỗ trợ giai đoạn cùng tồn tại.

Một cách tiếp cận phổ biến là **Expand – Migrate – Contract**:

1. **Expand:** Mở rộng schema theo hướng tương thích, chẳng hạn thêm cột mới có thể null hoặc thêm bảng mới. Chưa xóa hay đổi nghĩa dữ liệu mà phiên bản cũ đang sử dụng.
2. **Deploy tương thích:** Phát hành phiên bản có thể hoạt động với cả schema cũ và schema đã mở rộng. Nếu cần, ứng dụng có thể đọc cả định dạng cũ và mới hoặc ghi đồng thời trong giai đoạn chuyển tiếp.
3. **Migrate:** Backfill dữ liệu cũ sang cấu trúc mới bằng tiến trình có thể theo dõi, giới hạn tải và chạy lại an toàn.
4. **Switch:** Chuyển logic đọc hoặc traffic sang cấu trúc mới sau khi xác minh dữ liệu đầy đủ.
5. **Contract:** Chỉ xóa cột, bảng hoặc logic cũ trong một đợt phát hành sau, khi không còn phiên bản hay consumer nào phụ thuộc vào chúng.

Ví dụ: phiên bản 1 đọc trường `full_name`; phiên bản 2 cần `first_name` và `last_name`. Có thể thêm hai trường mới, triển khai code đọc được cả hai dạng, backfill dữ liệu, chuyển logic ghi/đọc và chỉ xóa `full_name` sau khi toàn bộ workload cũ đã ngừng hoạt động.

Các điểm cần kiểm tra:

- Migration có chạy an toàn khi được thực hiện lại không?
- Phiên bản cũ có tiếp tục hoạt động sau khi schema được mở rộng không?
- Phiên bản mới có xử lý được bản ghi chưa backfill không?
- Hai phiên bản có thể cùng ghi dữ liệu mà không ghi đè hoặc làm mất cập nhật không?
- Consumer cũ có đọc được message mới không? Có cần versioning hoặc hỗ trợ nhiều schema không?
- Có thể khôi phục ứng dụng mà vẫn giữ nguyên schema mới không?

Không mặc định rollback ứng dụng phải đi kèm rollback database. Một migration phá hủy dữ liệu có thể không đảo ngược được. Trong trường hợp đó, cần thiết kế thay đổi tương thích và ưu tiên khôi phục code hoặc chuyển traffic về phiên bản an toàn; nếu dữ liệu đã biến đổi không thể quay lại, có thể phải sửa lỗi bằng một bản phát hành tiến tới (roll-forward).

## 7. Quy trình rollback có kiểm soát

Rollback cần được chuẩn bị trước khi phát hành. Mỗi release nên lưu image bất biến hoặc digest, revision, cấu hình routing, kết quả kiểm tra và người có quyền quyết định.

| Chiến lược | Hành động rollback chính | Điều cần xác minh |
|---|---|---|
| Recreate | Triển khai lại image và cấu hình của bản ổn định | Dịch vụ có thể tiếp tục gián đoạn trong lúc thay thế |
| Rolling Update | Undo về revision Deployment trước đó | ReplicaSet cũ còn khả dụng; schema vẫn tương thích |
| Blue-Green | Chuyển Service/load balancer về Blue | Blue còn khỏe, dữ liệu dùng chung không bị ảnh hưởng |
| Canary | Đưa weight về 0% hoặc xóa route Canary | Traffic thực sự đã rời Canary; metrics ổn định trở lại |

Với Deployment dùng Rolling Update, có thể kiểm tra lịch sử và undo:

```bash
kubectl rollout history deployment/store-api
kubectl rollout undo deployment/store-api
kubectl rollout status deployment/store-api --timeout=5m
kubectl get pods -l app=store-api -L version
```

Nếu cần quay về một revision đã xác định:

```bash
kubectl rollout undo deployment/store-api --to-revision=3
```

Sau rollback, cần xác minh cả trạng thái Kubernetes lẫn hành vi của ứng dụng:

1. Phiên bản mong muốn đã chạy và Pod đã Ready chưa?
2. Endpoint của Service có trỏ đến đúng nhóm Pod không?
3. Error rate và latency đã trở về gần baseline chưa?
4. Chỉ số nghiệp vụ có phục hồi không?
5. Queue, job hoặc request đang xử lý có bị tồn đọng hoặc lặp không?
6. Database và message có còn tương thích với phiên bản vừa khôi phục không?

Không nên xóa môi trường cũ ngay sau Blue-Green cutover. Hãy giữ đủ lâu để quan sát bản mới và xử lý các request đang mở. Với Canary, đặt tỷ lệ về 0% là bước dừng phát hành; sau đó vẫn cần kiểm tra endpoint, metrics và log để xác nhận không còn traffic đến phiên bản lỗi.

Rollback chỉ hoàn tất khi dịch vụ phục hồi và có bằng chứng từ observability. Việc lệnh `kubectl rollout undo` trả về thành công chưa chứng minh nghiệp vụ đã hoạt động bình thường.

## 8. Thực hành trên Kubernetes hoặc cloud

Thực hiện trong môi trường lab hoặc staging có thể khôi phục. Dùng một dịch vụ HTTP đơn giản có hai phiên bản, ví dụ `store-api:1.0.0` và `store-api:2.0.0`, cung cấp endpoint health check và có metrics theo phiên bản.

### Bài thực hành

**Bước 1 – Chuẩn bị**

- Triển khai phiên bản 1 và xác nhận Service có endpoint khỏe mạnh.
- Ghi nhận số replica, CPU/memory, error rate và latency làm baseline.
- Xác nhận image của phiên bản 1 có thể triển khai lại.
- Kiểm tra ứng dụng có hỗ trợ schema dữ liệu dùng chung với phiên bản 2.

**Bước 2 – Thử Recreate**

- Cấu hình Deployment dùng `strategy.type: Recreate`.
- Cập nhật image lên phiên bản 2.
- Theo dõi số endpoint và request lỗi trong lúc thay thế.
- Ghi nhận thời gian từ lúc phiên bản 1 dừng đến khi phiên bản 2 Ready.

**Bước 3 – Thử Rolling Update**

- Chuyển Deployment sang `RollingUpdate`, đặt `maxSurge` và `maxUnavailable` phù hợp capacity lab.
- Cập nhật image.
- Theo dõi rollout bằng `kubectl rollout status` và Pod bằng `kubectl get pods -L version -w`.
- Xác nhận Pod mới chỉ nhận traffic sau khi readiness thành công.
- Thử rollback về revision trước và xác minh metrics.

**Bước 4 – Thử Blue-Green**

- Giữ phiên bản 1 làm Blue, triển khai phiên bản 2 làm Green.
- Dùng Service preview để kiểm tra Green.
- Chuyển selector Service chính sang Green.
- Quan sát metrics sau cutover; nếu có lỗi, chuyển selector về Blue.
- Đo thời gian cutover và rollback.

**Bước 5 – Thử Canary**

- Cấu hình Ingress, service mesh hoặc load balancer hỗ trợ weighted traffic.
- Bắt đầu với tỷ lệ nhỏ, ví dụ 5%.
- Gửi request đủ đa dạng để quan sát lỗi và latency.
- Tăng tỷ lệ theo từng bước sau khi đạt điều kiện chấp nhận.
- Tạo một lỗi có kiểm soát trong lab, xác nhận có thể dừng Canary và đưa traffic về phiên bản ổn định.

**Bước 6 – Kiểm tra tương thích dữ liệu**

- Thêm một trường mới theo hướng tương thích ngược.
- Đảm bảo phiên bản 1 vẫn hoạt động khi schema đã mở rộng.
- Triển khai phiên bản 2 và kiểm tra cả hai phiên bản trong thời gian cùng tồn tại.
- Thử khôi phục phiên bản 1 mà không xóa schema mới.
- Ghi lại bước nào cần roll-forward thay vì đảo ngược migration.

### Phiếu ghi nhận kết quả

| Nội dung | Kết quả cần ghi |
|---|---|
| Chiến lược | Recreate / Rolling Update / Blue-Green / Canary |
| Downtime đo được | Thời điểm bắt đầu, kết thúc và số request bị ảnh hưởng |
| Tài nguyên | Replica tối đa, CPU, memory và capacity bổ sung |
| Điều phối traffic | Cách chuyển traffic, tỷ lệ và thời gian chuyển |
| Health check | Probe nào quyết định Pod được nhận traffic |
| Observability | Error rate, p95/p99 latency, saturation và chỉ số nghiệp vụ theo version |
| Tương thích dữ liệu | Hai phiên bản có thể cùng chạy trên schema hiện tại không |
| Rollback | Thao tác, thời gian phục hồi và bằng chứng dịch vụ đã ổn định |

## 9. Tiêu chí hoàn thành lựa chọn

Một quyết định triển khai có thể được xem là đủ cơ sở khi nhóm vận hành trả lời được:

- Chiến lược được chọn đáp ứng giới hạn downtime và ngân sách tài nguyên.
- Traffic chỉ đến phiên bản mới sau khi đạt điều kiện sức khỏe.
- Có thể nhận diện traffic và lỗi theo release/version.
- Có baseline, ngưỡng tiếp tục và ngưỡng dừng bản phát hành.
- Schema, API và message tương thích trong thời gian hai phiên bản cùng hoạt động.
- Có thao tác rollback cụ thể, người chịu trách nhiệm và cách xác minh phục hồi.

Hãy chọn chiến lược theo khả năng vận hành thực tế của dịch vụ. Recreate tối ưu sự đơn giản khi downtime được chấp nhận; Rolling Update cân bằng giữa tài nguyên và tính liên tục; Blue-Green ưu tiên cutover nhanh với chi phí môi trường song song; Canary ưu tiên giới hạn phạm vi ảnh hưởng và đánh giá dần qua dữ liệu production.
