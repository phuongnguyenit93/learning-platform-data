# Hiểu không gián đoạn là mục tiêu cần kiểm chứng thay vì thuộc tính mặc định

Trong triển khai phần mềm, cụm từ **zero-downtime deployment** (triển khai không gián đoạn) thường được gắn với Rolling Update, Blue-Green hoặc Canary. Cách gọi này dễ tạo cảm giác rằng chỉ cần chọn một chiến lược là hệ thống tự động không gián đoạn. Thực tế, chiến lược triển khai chỉ quyết định **cách thay thế phiên bản và điều phối lưu lượng**. Trải nghiệm liên tục của người dùng còn phụ thuộc vào khả năng sẵn sàng của ứng dụng, đường đi của yêu cầu, tài nguyên dự phòng, tính tương thích dữ liệu, kết nối đang mở và cách đội vận hành kiểm chứng kết quả.

Bài học này thuộc phần **Tổng quan chiến lược** của `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. Mục tiêu là hiểu cách so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và rủi ro; đồng thời biết cách kiểm chứng việc chuyển lưu lượng, health check, quan sát bản phát hành, tương thích dữ liệu và rollback trên Kubernetes hoặc nền tảng cloud.

## 1. “Không gián đoạn” phải được định nghĩa từ phía người dùng

Một Deployment báo `Successfully rolled out` có nghĩa là bộ điều khiển Kubernetes đã đạt trạng thái triển khai mong muốn theo các tín hiệu mà nó biết. Thông báo này **không chứng minh** rằng mọi request của người dùng đều thành công. Pod có thể ở trạng thái `Ready` nhưng một luồng thanh toán vẫn lỗi; Service có thể đã đổi đích nhưng client giữ kết nối cũ; API vẫn trả HTTP 200 trong khi tác vụ ghi dữ liệu bị bỏ sót.

Ví dụ, một hệ thống đặt hàng có ba luồng: xem sản phẩm, tạo đơn và nhận xác nhận. Khi triển khai phiên bản mới, trang xem sản phẩm vẫn hoạt động nhưng 2% thao tác tạo đơn trả HTTP 503 trong 30 giây. Từ góc nhìn hạ tầng có thể không thấy thời gian “tắt toàn bộ dịch vụ”; từ góc nhìn khách hàng, đợt phát hành **đã gây gián đoạn**.

Cần xác định ranh giới của tuyên bố “không gián đoạn” trước khi triển khai:

| Câu hỏi | Ví dụ về tiêu chí có thể kiểm chứng |
| --- | --- |
| Ai và luồng nào phải được phục vụ? | Người dùng thực hiện đọc sản phẩm, tạo đơn, thanh toán; cả API và tác vụ nền có ảnh hưởng đến đơn |
| Đo trong khoảng nào? | Từ trước khi đổi phiên bản, suốt quá trình chuyển lưu lượng, đến sau khi ổn định |
| Thế nào là yêu cầu thành công? | Phản hồi đúng mã/trạng thái nghiệp vụ, dữ liệu được ghi đúng một lần, không mất đơn |
| Mức ảnh hưởng cho phép? | Không có lỗi 5xx **do bản phát hành gây ra** trong bài kiểm thử; p95 latency không vượt ngưỡng đã định |
| Khi nào dừng hoặc quay lại? | Lỗi tăng vượt ngưỡng, độ trễ xấu đi, health check không đạt, có bất thường dữ liệu |

Một cách biểu đạt chỉ số sẵn sàng theo request là:

\[
\text{Availability}_{\text{request}} =
\frac{\text{số request hợp lệ thành công}}{\text{tổng số request hợp lệ đã nhận}}
\]

Tỷ lệ này cần đi kèm **cửa sổ đo, nguồn lưu lượng, khối lượng mẫu và các luồng nghiệp vụ**. Không có request lỗi trong một phút ít lưu lượng không đủ chứng minh hệ thống an toàn khi cao điểm. Trường hợp không phát sinh request cũng không thể kết luận hệ thống đạt 100% availability.

Trong thực tế, “zero downtime” nên được hiểu như một **mục tiêu chấp nhận phát hành có phạm vi rõ ràng**, thay vì lời bảo đảm tuyệt đối cho mọi tình huống. Đội triển khai cần chứng minh rằng không xuất hiện gián đoạn đáng kể hoặc vượt ngưỡng chấp nhận trong các luồng đã xác định và biết rõ giới hạn của bằng chứng đó.

### Ba lớp thường bị nhầm lẫn

1. **Quá trình triển khai thành công:** Deployment/Release đạt trạng thái dự kiến, Pod mới được tạo, phiên bản cũ được giảm dần.
2. **Hạ tầng vẫn có endpoint phục vụ:** Load balancer/Service nhìn thấy ít nhất một backend sẵn sàng.
3. **Người dùng và dữ liệu không bị gián đoạn:** Request quan trọng hoàn tất đúng, độ trễ chấp nhận được, không rơi việc, không phát sinh dữ liệu sai.

Lớp 1 không tự suy ra lớp 2; lớp 2 cũng không tự suy ra lớp 3. Đây là lý do kiểm chứng phải đi từ endpoint kỹ thuật đến kết quả nghiệp vụ.

## 2. Đường đi của một request có nhiều điểm có thể gián đoạn

```text
Client / Mobile / Browser
          |
          v
DNS / Load Balancer / API Gateway / Ingress
          |
          v
    Kubernetes Service
          |
          v
  EndpointSlice -> Pod Ready
          |
          v
  API v1 hoặc v2 đang phục vụ
          |
          +------> Database / Cache / Message broker
          |
          +------> Worker / External service
```

Mỗi lớp có thể tạo ra khoảng trống riêng. Ví dụ:

- **Lưu lượng:** Bộ định tuyến hoặc endpoint cập nhật chậm; proxy tiếp tục gửi request vào Pod đang tắt; DNS cache giữ địa chỉ cũ.
- **Ứng dụng:** Process mở cổng nhưng chưa nạp cấu hình, chưa làm nóng cache, chưa sẵn sàng xử lý nghiệp vụ.
- **Kết nối:** Request đang chạy, WebSocket, gRPC stream hoặc kết nối giữ lâu bị cắt khi Pod nhận tín hiệu kết thúc.
- **Tài nguyên:** Không còn CPU, RAM, IP hoặc quota để tạo Pod mới; autoscaler chưa tăng node kịp.
- **Dữ liệu:** Phiên bản cũ và mới dùng cùng database nhưng khác cấu trúc hoặc quy ước ghi; rollback mã nguồn khiến dữ liệu mới không còn đọc được.
- **Phụ thuộc:** Database, hàng đợi hoặc dịch vụ ngoài đang lỗi, khiến health check quá đơn giản vẫn báo xanh.

Do đó, việc không gián đoạn là thuộc tính **đầu cuối của hệ thống trong một kịch bản sử dụng**, không phải một cờ cấu hình trên `Deployment`.

## 3. Bốn chiến lược: cơ chế khác nhau, bằng chứng cần thu cũng khác nhau

| Chiến lược | Cách chuyển phiên bản | Downtime kỳ vọng | Nhu cầu tài nguyên | Điểm rủi ro chính | Hướng rollback |
| --- | --- | --- | --- | --- | --- |
| **Recreate** | Dừng toàn bộ bản cũ rồi mới khởi động bản mới | Thường **có khoảng trống phục vụ** nếu chỉ có nhóm Pod này | Thấp, ít phải chạy đồng thời hai bản | Ngừng phục vụ trong lúc thay thế, khởi động mới lỗi | Tạo lại bản cũ; có thể chậm và vẫn có downtime |
| **Rolling Update** | Tăng dần Pod mới và giảm dần Pod cũ | **Có thể gần như không gián đoạn** nếu đủ Pod, sức chứa, readiness và draining tốt | Cần phần tài nguyên tăng thêm theo `maxSurge` | Hai bản cùng chạy; request vào Pod chưa sẵn sàng hoặc đang kết thúc | `rollout undo` / triển khai lại bản trước; không tự hoàn tác dữ liệu |
| **Blue-Green** | Duy trì hai môi trường, kiểm thử bản mới rồi chuyển đích lưu lượng | Có thể giảm khoảng chuyển đổi, nhưng **chuyển route không tuyệt đối tức thời** | Thường cao, có lúc gần gấp đôi lớp ứng dụng | Sai tuyến lưu lượng, phiên kết nối cũ, dữ liệu dùng chung không tương thích | Chuyển route về môi trường cũ nếu dữ liệu còn tương thích |
| **Canary** | Đưa một phần lưu lượng đến bản mới, tăng tỷ lệ theo tín hiệu quan sát | Giảm phạm vi ảnh hưởng ban đầu, **không loại bỏ lỗi cho nhóm canary** | Phụ thuộc quy mô canary và cách định tuyến; cần sức chứa cho cả hai bản | Mẫu nhỏ che giấu lỗi, metric sai, hành vi khác biệt theo nhóm người dùng | Đặt tỷ lệ canary về 0, giữ/khôi phục bản ổn định |

Những kỳ vọng trên **không phải cam kết SLA**. Recreate chủ động chấp nhận một khoảng ngừng phục vụ trong nhiều cấu hình. Rolling, Blue-Green và Canary chỉ tạo điều kiện để đạt mục tiêu không gián đoạn khi các tiền đề còn lại được đáp ứng.

### Chọn chiến lược theo điều kiện thực tế

- **Recreate:** Phù hợp môi trường thử nghiệm, dịch vụ có cửa sổ bảo trì được chấp nhận hoặc ứng dụng không thể chạy song song hai phiên bản. Cần công bố downtime và kế hoạch khởi động lại.
- **Rolling Update:** Thích hợp dịch vụ stateless hoặc các phiên bản có thể tương thích lẫn nhau; ưu tiên khi tài nguyên dự phòng có giới hạn và muốn dùng trực tiếp Deployment của Kubernetes.
- **Blue-Green:** Hữu ích khi cần kiểm thử một môi trường đầy đủ trước lúc đổi lưu lượng và có đủ tài nguyên cho hai môi trường. Cần xem xét trạng thái phiên, dữ liệu và đường đi qua gateway.
- **Canary:** Hữu ích khi bản phát hành có rủi ro chưa biết, có bộ định tuyến hỗ trợ chia lưu lượng và có đủ telemetry để quyết định tăng/giảm tỷ lệ. Canary không thay thế kiểm thử trước phát hành.

Kubernetes Deployment hỗ trợ sẵn `Recreate` và `RollingUpdate`. Blue-Green và Canary thường cần tổ chức thêm nhiều Deployment, Service, Gateway/Ingress, service mesh hoặc công cụ progressive delivery. Một Service Kubernetes thông thường **không có tham số chia 95%/5% lưu lượng giữa hai phiên bản**.

## 4. Các điều kiện tối thiểu để Rolling Update tiến gần mục tiêu

### 4.1. Đủ bản sao và năng lực phục vụ

Với `replicas: 3`, `maxUnavailable: 0` và `maxSurge: 1`, Deployment có thể tạo thêm một Pod mới trong khi giữ số Pod khả dụng mong muốn ở mức ba trong quá trình thay thế. Tuy nhiên:

- Scheduler phải **đặt được Pod mới**; quota và node phải còn chỗ.
- Ba Pod phải đủ xử lý mức lưu lượng thực tế; số lượng replica không tương đương hiệu năng.
- Nếu tất cả Pod cùng nằm trên một node, lỗi node vẫn gây gián đoạn; cân nhắc topology spread, affinity và nhiều failure domain.
- PodDisruptionBudget hỗ trợ kiểm soát một số dạng gián đoạn tự nguyện, **không thay thế** cấu hình Rolling Update hoặc bảo đảm request không lỗi.

### 4.2. Health check đo đúng vòng đời ứng dụng

Ba loại probe trong Kubernetes có mục đích khác nhau:

| Probe | Câu hỏi cần trả lời | Sai lầm thường gặp |
| --- | --- | --- |
| `startupProbe` | Ứng dụng đã khởi động xong chưa? | Không cho ứng dụng đủ thời gian khởi động |
| `readinessProbe` | **Pod này có thể nhận request mới ngay bây giờ không?** | Trả 200 ngay khi process mở cổng, dù nghiệp vụ chưa sẵn sàng |
| `livenessProbe` | Ứng dụng có bị kẹt đến mức cần khởi động lại không? | Phụ thuộc quá chặt vào database bên ngoài, gây restart hàng loạt khi DB trục trặc |

Readiness phải phản ánh năng lực thực sự để xử lý luồng phục vụ; tuy vậy không nên đưa mọi phụ thuộc không thiết yếu vào đó, vì có thể khiến toàn bộ endpoint đồng loạt biến mất khi một phụ thuộc phụ gặp lỗi. Kiểm thử nghiệp vụ độc lập vẫn cần thiết.

### 4.3. Kết thúc Pod có kiểm soát

Khi Pod bắt đầu kết thúc, quá trình cập nhật endpoint và quá trình dừng ứng dụng không diễn ra như một giao dịch nguyên tử. Ứng dụng cần xử lý `SIGTERM`, ngừng nhận request mới khi phù hợp, cho request đang chạy hoàn tất, đóng kết nối/tác vụ nền an toàn và thoát trước `terminationGracePeriodSeconds`. Một `preStop` ngắn có thể giúp tạo khoảng đệm cho việc cập nhật tuyến lưu lượng, nhưng **`sleep` đơn thuần không bảo đảm graceful shutdown**.

Với WebSocket, gRPC stream, upload lớn hoặc job kéo dài, cần định nghĩa hành vi khi kết nối bị ngắt: reconnect, resume, checkpoint hoặc chuyển phiên. Chỉ đếm HTTP 5xx sẽ bỏ sót các gián đoạn này.

### 4.4. Ví dụ Deployment Rolling Update

Manifest sau minh họa các điểm kiểm soát cơ bản cho API chạy trên cổng 8080:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 3
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: registry.example.com/checkout-api:v1
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /healthz
              port: 8080
            periodSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
            successThreshold: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /healthz
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 10"]
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 512Mi
```

Đây là **cấu hình minh họa**, không phải mẫu bảo đảm không gián đoạn: image phải tồn tại; ứng dụng phải cung cấp `/healthz`, `/readyz` và xử lý `SIGTERM`; container phải có `/bin/sh` để chạy ví dụ `preStop`. Với image tối giản không chứa shell, hãy dùng cơ chế drain phù hợp trong ứng dụng. Thời gian probe, grace period, tài nguyên và số replica phải được đo theo tải thật.

Để đưa Pod vào tuyến lưu lượng nội bộ, Service có thể dùng:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-api
spec:
  selector:
    app: checkout-api
  ports:
    - port: 80
      targetPort: 8080
```

Service chọn các Pod theo label; trạng thái readiness quyết định Pod có được coi là endpoint sẵn sàng để nhận lưu lượng hay không. Một client đi qua Ingress, gateway hoặc load balancer bên ngoài vẫn có thêm các thành phần cần kiểm tra.

## 5. Kiểm chứng Rolling Update qua một lần phát hành

Giả sử checkout API đang chạy phiên bản `v1`, muốn phát hành `v2`. Không nên bắt đầu bằng nút “Deploy”, mà bằng **mốc đo trước phát hành**: request rate, tỷ lệ lỗi, p95/p99 latency, số kết nối, thời gian tạo đơn, độ trễ hàng đợi và số đơn hợp lệ.

### Trước khi đổi phiên bản

1. Xác nhận có đủ Pod đang `Ready`, phân bố Pod phù hợp và còn tài nguyên để chạy `maxSurge`.
2. Gửi request thử xuyên qua đúng đường đi của người dùng, gồm **đọc và ghi**; đối chiếu dữ liệu sau ghi.
3. Tạo tải tổng hợp liên tục ở mức phù hợp trong môi trường thử nghiệm; ghi lại các chỉ số trước khi thay đổi.
4. Bảo đảm phiên bản cũ và mới có thể cùng tồn tại với schema, sự kiện và cache hiện tại.
5. Chuẩn bị sẵn cách rollback và tiêu chí tự động/dùng tay để kích hoạt.

### Trong lúc rollout

Các lệnh sau giả định đã tạo Deployment từ manifest và có quyền dùng `kubectl` trong đúng namespace:

```bash
# Quan sát trạng thái ban đầu.
kubectl get deployment checkout-api
kubectl get pods -l app=checkout-api -o wide

# Cập nhật container tên "api" sang phiên bản mới.
kubectl set image deployment/checkout-api api=registry.example.com/checkout-api:v2

# Xác nhận Deployment tiến đến trạng thái mong muốn.
kubectl rollout status deployment/checkout-api --timeout=10m
kubectl get pods -l app=checkout-api -o wide
kubectl get endpointslices -l kubernetes.io/service-name=checkout-api

# Khi có dấu hiệu bất thường, xem lịch sử và quay về bản trước.
kubectl rollout history deployment/checkout-api
kubectl rollout undo deployment/checkout-api
kubectl rollout status deployment/checkout-api --timeout=10m
```

Trong một terminal khác có thể chạy `kubectl get pods -l app=checkout-api --watch` để thấy Pod mới được tạo và Pod cũ kết thúc. Để chứng minh không gián đoạn cần **đồng thời** quan sát nguồn phát tải, gateway/Ingress, log, metric, trace và kết quả nghiệp vụ. Lệnh `rollout status` chỉ là một trong nhiều tín hiệu.

### Sau khi rollout báo thành công

So sánh cửa sổ trước/trong/sau triển khai. Kiểm tra cả lượng request nhận được: giảm đột ngột về 0 có thể là dấu hiệu lưu lượng bị chặn hoặc thất lạc, chứ không phải “không có lỗi”. Kiểm tra đơn hàng trùng, thất lạc hoặc ở trạng thái treo. Để một khoảng quan sát đủ dài cho các tác vụ nền, timeout và retry muộn thể hiện lỗi.

Đặt `maxUnavailable: 0` không ngăn lỗi logic của `v2`, timeout ở gateway, DB migration không tương thích hoặc kết nối bị cắt. Vì thế, **rollout xanh không đồng nghĩa hành trình khách hàng xanh**.

## 6. Blue-Green: kiểm thử bản mới trước khi đổi tuyến

Blue-Green duy trì hai nhóm môi trường (ví dụ `blue=v1`, `green=v2`). Đường phục vụ chính đang trỏ tới Blue; Green được dựng lên, kiểm thử qua đường nội bộ/đường thử riêng rồi mới nhận lưu lượng sản xuất.

```text
                      trước chuyển                   sau chuyển
Client -> Router -> BLUE (v1)          Client -> Router -> GREEN (v2)
                  GREEN (v2) thử trước                   BLUE (v1) giữ để quay về
```

Một cách tổ chức trên Kubernetes là hai Deployment với label `app: checkout-api` và lần lượt `slot: blue` / `slot: green`. Service chính ban đầu chọn Blue:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-api
spec:
  selector:
    app: checkout-api
    slot: blue
  ports:
    - port: 80
      targetPort: 8080
```

Sau khi Green vượt qua smoke test, kiểm thử ghi/đọc và quan sát đầy đủ, có thể cập nhật selector sang `slot: green` (lệnh minh họa):

```bash
kubectl set selector service/checkout-api app=checkout-api,slot=green
kubectl get service checkout-api -o yaml
```

Khi có sự cố, đổi selector về `slot=blue` **nếu dữ liệu và giao thức vẫn cho phép**. Đây là ví dụ Blue-Green dùng Service selector trong cluster; nếu chuyển ở DNS, gateway hoặc cloud load balancer, thời gian lan truyền cấu hình, connection draining và cache của client có thể khác. Một số request/connection đang mở vẫn có thể đi tới Blue sau khi đổi selector; không nên xóa Blue ngay lập tức.

**Bằng chứng cần thu:** trạng thái Green trước chuyển; số request và lỗi ở mỗi slot trước/sau; độ trễ lan truyền thay đổi tuyến; tác vụ đang chạy trên Blue; kết quả rollback thực tế. Khả năng đổi route nhanh chỉ là một thành phần của khả năng phục hồi.

## 7. Canary: giới hạn phạm vi ảnh hưởng rồi mở rộng dựa trên dữ liệu

Canary đưa một tỷ lệ nhỏ request sang phiên bản mới để đánh giá dưới lưu lượng thật. Ví dụ: `95% stable (v1) / 5% canary (v2)`; nếu tín hiệu tốt, tăng lên 25%, 50%, 100%. Tỷ lệ cụ thể, thời gian chờ và ngưỡng quyết định phải phụ thuộc mức traffic và yêu cầu nghiệp vụ.

Nếu cụm đã cài **Gateway API** và có Gateway/controller hỗ trợ `HTTPRoute`, có thể định tuyến có trọng số tới hai Service riêng:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout-route
spec:
  parentRefs:
    - name: edge-gateway
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /checkout
      backendRefs:
        - name: checkout-stable
          port: 80
          weight: 95
        - name: checkout-canary
          port: 80
          weight: 5
```

Mẫu này yêu cầu hai Service, Gateway và controller **đã tồn tại**; không thể áp dụng nguyên trạng trên một cluster chỉ có Kubernetes Service cơ bản. Trọng số thường điều khiển phân phối request/kết nối theo cách thực thi của gateway; nó không bảo đảm chính xác 5% **người dùng duy nhất**, nhất là khi có session, long-lived connection hoặc lưu lượng ít.

Quy trình quyết định có thể mô tả như sau:

```text
Deploy canary -> route 5% -> đủ dữ liệu quan sát?
                                    |
                             chưa --+--> giữ tỷ lệ / quan sát thêm
                                    |
                                   có
                                    |
                        lỗi/latency/nghiệp vụ đạt ngưỡng?
                              /                   \
                            không                  có
                             |                      |
                    route canary về 0         tăng 25% -> 50% -> 100%
                    điều tra và sửa           tiếp tục kiểm tra mỗi chặng
```

Khi dừng Canary, ưu tiên chuyển trọng số về 0 hoặc tắt đường chọn canary, kiểm tra các kết nối còn sống, rồi mới thu hồi Pod. Hãy thiết kế các chốt quyết định dựa trên số mẫu tối thiểu và dữ liệu phân theo phiên bản. Chỉ nhìn error rate toàn hệ thống có thể che khuất lỗi nghiêm trọng ở 5% canary.

Ví dụ, nếu canary xử lý 100 request và chưa có lỗi, bằng chứng vẫn yếu hơn nhiều so với một đợt có hàng chục nghìn request phân bố ở các luồng quan trọng. Nên kiểm tra thêm tỷ lệ chuyển đổi đơn hàng, thanh toán, sự kiện nền và nhóm khách hàng bị ảnh hưởng. Nếu lỗi chỉ xuất hiện ở tài khoản dùng cấu hình cũ, traffic ngẫu nhiên có thể không phát hiện; cần thêm synthetic test hoặc định tuyến theo cohort để kiểm chứng.

## 8. Tương thích dữ liệu: điều kiện thường quyết định rollback có thật sự khả thi

Trong Rolling, Blue-Green và Canary, **hai phiên bản có thể tồn tại đồng thời**. Chúng cũng có thể ghi/đọc trên cùng database, cache hoặc message broker. Nếu bản `v2` đổi schema theo cách bản `v1` không hiểu, việc quay lại `v1` có thể gây hỏng luồng nghiệp vụ dù thao tác Kubernetes thành công.

Ví dụ, bảng `orders` đang dùng cột `shipping_address`. `v2` muốn thay bằng `delivery_address`. Thực hiện ngay `DROP shipping_address` khi còn Pod `v1` sẽ khiến các request qua `v1` lỗi; khi rollback về `v1`, lỗi vẫn còn.

Áp dụng chuỗi **expand → migrate → contract**:

1. **Expand:** Thêm `delivery_address` theo cách tương thích ngược (ví dụ cột nullable); giữ `shipping_address`. Phiên bản ứng dụng chuyển tiếp có thể đọc cả hai và ghi theo thỏa thuận tương thích.
2. **Migrate:** Backfill dữ liệu cũ, quan sát bản mới, kiểm tra tính nhất quán. Trong thời gian hai bản cùng chạy, thống nhất rõ cách ghi/đọc để tránh dữ liệu lệch.
3. **Contract:** Chỉ bỏ cột cũ khi đã xác nhận không còn consumer cũ và đã qua cửa sổ cần rollback. Giai đoạn này thường là **một phát hành riêng**.

```text
Schema A         -> Schema A + B       -> Schema A + B       -> Schema B
App v1           -> App v1 / v2        -> App v2             -> App v2
                      rollback khả thi khi v1 vẫn đọc được dữ liệu phát sinh
```

Tương tự, cần xét định dạng message trên queue, API contract, cache key, event schema và idempotency. Khi client retry do timeout, thao tác tạo đơn phải dùng idempotency key hoặc cơ chế tương đương để không tạo hai đơn. Với consumer, cần xử lý at-least-once delivery và tránh mất hoặc xử lý lặp bản tin.

**Rollback ứng dụng không tự động rollback dữ liệu.** Nếu `v2` đã ghi dữ liệu mà `v1` không đọc được hoặc đã thực hiện migration phá hủy, phương án an toàn có thể là sửa tiến (roll forward), khôi phục dữ liệu có kiểm soát hoặc vô hiệu hóa tính năng bằng feature flag. Quyết định này phải được chuẩn bị trước khi phát hành.

## 9. Quan sát phát hành: đo khác biệt theo phiên bản và theo nghiệp vụ

Một dashboard tối thiểu nên có:

| Nhóm tín hiệu | Cần quan sát | Vì sao cần |
| --- | --- | --- |
| Lưu lượng | Requests/giây và tỷ lệ route theo `release`, `slot` hoặc `version` | Biết có traffic thực sự tới bản mới, có mất traffic không |
| Lỗi | 5xx, timeout, reset connection, lỗi nghiệp vụ theo phiên bản | Nhận ra lỗi của canary bị che trong số trung bình |
| Độ trễ | p50, p95, p99, thời gian end-to-end tại gateway và ứng dụng | Phát hiện “không lỗi nhưng quá chậm” |
| Sức khỏe | Ready/NotReady, restart, OOMKilled, rollout progress, endpoint | Giải thích cơ chế thay thế Pod |
| Tài nguyên | CPU, RAM, quota, pending Pods, autoscaling | Phát hiện rollout thiếu sức chứa |
| Dữ liệu và việc nền | Lỗi ghi DB, độ trễ queue, số job thất bại/lặp, số đơn thành công | Kiểm tra đúng kết quả nghiệp vụ |

Nếu ứng dụng đã xuất metric Prometheus có label ổn định `app`, `release` và `status`, có thể dùng các biểu thức **minh họa** sau. Tên metric/label phải được điều chỉnh theo hệ thống thật:

```promql
# Tỷ lệ 5xx theo bản phát hành trong 5 phút.
sum by (release) (
  rate(http_requests_total{app="checkout-api",status=~"5.."}[5m])
)
/
sum by (release) (
  rate(http_requests_total{app="checkout-api"}[5m])
)
```

```promql
# p95 latency theo bản phát hành.
histogram_quantile(
  0.95,
  sum by (release, le) (
    rate(http_request_duration_seconds_bucket{app="checkout-api"}[5m])
  )
)
```

Chuỗi metric không tồn tại, lưu lượng bằng 0 hoặc số mẫu quá ít **không phải bằng chứng thành công**. Đối chiếu metric từ gateway và phía client với metric bên trong ứng dụng để tìm lỗi không tới được process. Trace gắn version giúp theo dấu request đi qua nhiều thành phần; log cần có correlation/request ID để điều tra.

### Đặt ngưỡng chấp nhận trước khi quan sát

Ví dụ **chỉ dành cho bài thực hành**, nhóm giả định checkout API chịu 20 request/giây với mục tiêu p95 dưới 300 ms:

- Trong cửa sổ thử nghiệm, không có 5xx/timeout **do rollout gây ra** ở các luồng đo được.
- Không có đơn thất lạc hoặc trùng; tỷ lệ ghi đơn thành công không giảm so với baseline.
- p95 không vượt 300 ms và không tăng bất thường so với trước triển khai.
- Số request tại điểm vào và số kết quả được ghi nhận giải thích được với nhau; không có lỗ hổng telemetry.
- Nếu bất kỳ tiêu chí dừng nào bị vi phạm, ngừng tăng lưu lượng và bắt đầu quy trình rollback/điều tra.

Những con số này **không phải tiêu chuẩn chung cho production**. Chúng dùng để biến lời hứa “không gián đoạn” thành một bài kiểm thử có thể pass/fail. Trong hệ thống thật, nhóm phải lấy SLO, khối lượng traffic và tính nghiêm trọng nghiệp vụ để xác định ngưỡng, cửa sổ và độ tin cậy thống kê.

## 10. Thực hành: chứng minh điều đã xảy ra, kể cả lúc lỗi

**Bối cảnh:** `checkout-api:v1` đang phục vụ đơn hàng. Phát hành `v2` bằng Rolling Update trước; sau đó so sánh với cách tổ chức Blue-Green hoặc Canary trên môi trường đã có router thích hợp.

### Phần A — Dựng mốc đo

1. Xác nhận endpoint `/readyz` chỉ thành công khi instance thực sự có thể phục vụ.
2. Tạo lưu lượng liên tục gồm đọc sản phẩm, tạo đơn bằng idempotency key và đọc lại trạng thái đơn. Lưu timestamp, HTTP status, latency, request ID, release ID và mã đơn.
3. Ghi baseline đủ dài để thấy biến động tự nhiên. Không gọi trạng thái “không gián đoạn” nếu chỉ test một request.

### Phần B — Rollout có quan sát

1. Bắt đầu đổi `v1 → v2` bằng Rolling Update, đồng thời quan sát Pod, EndpointSlice, metrics tại ingress và kết quả ghi đơn.
2. Ghi thời điểm Pod mới Ready, thời điểm Pod cũ nhận termination, thời điểm request cuối qua bản cũ và thời điểm toàn bộ traffic sang bản mới.
3. Đối chiếu số request thành công/thất bại, p95, số đơn và backlog trước/trong/sau.
4. Không kết luận PASS chỉ vì `kubectl rollout status` trả exit code 0.

### Phần C — Thử tình huống thất bại có kiểm soát

Trong môi trường thử nghiệm, lần lượt gây một trong các sự cố sau rồi xem hệ thống có phát hiện và quay lại đúng hay không:

| Tình huống | Quan sát mong đợi | Hành động cần đánh giá |
| --- | --- | --- |
| `v2` trả 200 ở readiness khi chưa nạp đủ cấu hình | Pod được route sớm; lỗi nghiệp vụ tăng dù Ready | Siết readiness, thêm smoke test theo đường đi thật |
| Pod đang xử lý request dài bị dừng | Kết nối bị reset/timeout, công việc có thể dở dang | Graceful drain, timeout, resume/retry idempotent |
| Cluster không đủ chỗ cho `maxSurge` | Pod mới Pending, rollout đứng yên | Nâng quota/capacity hoặc điều chỉnh kế hoạch triển khai |
| `v2` dùng schema không tương thích `v1` | Bản cũ lỗi khi chạy song song hoặc sau rollback | Expand–migrate–contract, giữ compatibility window |
| Canary có lỗi 10% nhưng chỉ nhận 5% traffic | Tỷ lệ lỗi tổng thể nhỏ, dễ bị bỏ qua | Đọc metric tách theo phiên bản và đặt gate riêng |

### Phần D — Kiểm tra rollback thật

- **Rolling:** Dùng `kubectl rollout undo`, đo thời gian hệ thống phục hồi và kiểm tra lại thao tác tạo/đọc đơn.
- **Blue-Green:** Chuyển Service/gateway về Blue, xác nhận request mới đến Blue và request còn mở được xử lý; kiểm tra dữ liệu Blue vẫn hiểu.
- **Canary:** Đưa tỷ lệ route của canary về 0, xác nhận metric lưu lượng sang canary giảm; xử lý các kết nối/công việc chưa hoàn tất.

Mỗi lần kiểm tra cần lưu bằng chứng: thời gian bắt đầu/kết thúc, phiên bản đang nhận lưu lượng, biểu đồ lỗi/độ trễ, trạng thái DB/queue và kết quả thao tác nghiệp vụ. Nếu hệ thống chỉ có khả năng “bấm rollback” mà chưa từng kiểm tra đầu cuối, chưa thể khẳng định khả năng phục hồi.

### Phiếu ghi kết quả thực hành

| Phép kiểm | Trước rollout | Trong rollout | Sau/rollback | Kết luận |
| --- | --- | --- | --- | --- |
| Tỷ lệ request thành công và số mẫu | Ghi baseline | Có/không phát sinh lỗi | Trở lại bình thường? | PASS/FAIL |
| p95 latency và timeout | Ghi baseline | So với ngưỡng | Đã phục hồi? | PASS/FAIL |
| Pod Ready, endpoint và traffic theo release | `v1` | `v1` + `v2` | Đúng bản mong muốn? | PASS/FAIL |
| Đơn ghi đúng một lần, đọc lại được | Kiểm tra | Kiểm tra khi hai bản cùng chạy | Kiểm tra sau rollback | PASS/FAIL |
| Kết nối dài và job nền | Kiểm tra | Có bị ngắt/mất việc? | Có cơ chế resume? | PASS/FAIL |

**Tiêu chí hoàn thành bài thực hành:** Người học giải thích được tại sao cấu hình triển khai giúp giảm downtime nhưng không tự bảo đảm zero downtime; thu được số liệu xác minh; phát hiện ít nhất một kiểu gián đoạn vượt ra ngoài trạng thái Pod; và chứng minh rollback không làm hỏng tính nhất quán dữ liệu trong kịch bản đã chọn.

## 11. Quy trình ra quyết định khi phát hành

Trước mỗi đợt triển khai, trả lời theo thứ tự:

1. **Định nghĩa thành công:** Luồng nào không được gián đoạn, SLO/SLI nào phải giữ, ngưỡng lỗi và độ trễ là bao nhiêu?
2. **Kiểm tra tiền đề:** Có đủ capacity, readiness/draining đúng, phiên bản chồng lấp được, dữ liệu tương thích và có telemetry theo release chưa?
3. **Chọn cách chuyển:** Recreate nếu chấp nhận downtime; Rolling khi chồng lấp phiên bản khả thi; Blue-Green khi cần thử môi trường trước chuyển; Canary khi cần giới hạn phạm vi ảnh hưởng và điều khiển theo số liệu.
4. **Tạo bằng chứng:** Synthetic load, kiểm thử đọc/ghi, đo ở client/gateway/app và giám sát sau chuyển.
5. **Chuẩn bị quay lại:** Định nghĩa tín hiệu dừng, người chịu trách nhiệm, tuyến rollback, kiểm tra kết nối còn mở và khả năng đọc dữ liệu của bản cũ.
6. **Kết luận có phạm vi:** Ghi rõ thử nghiệm đã bao phủ luồng nào, cửa sổ nào, lưu lượng bao nhiêu, còn rủi ro nào chưa được kiểm chứng.

Đừng đánh đồng “không thấy downtime” với “đã chứng minh không có downtime”. Một chiến lược triển khai tốt tạo **điều kiện vận hành an toàn**; một quy trình phát hành tốt còn đo được trải nghiệm người dùng, kiểm soát thay đổi dữ liệu và chủ động phục hồi khi thực tế lệch khỏi kỳ vọng.
