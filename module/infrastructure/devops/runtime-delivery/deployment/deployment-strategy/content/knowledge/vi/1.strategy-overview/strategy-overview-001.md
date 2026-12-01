# Chiến lược triển khai là gì và vì sao ảnh hưởng trực tiếp tới rủi ro vận hành

> **Chương:** Tổng quan chiến lược  
> **Phạm vi:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, chi phí tài nguyên và rủi ro; thực hành điều phối lưu lượng, kiểm tra sức khỏe, theo dõi phiên bản, tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **deploy** (đưa phần mềm lên môi trường), **rollout** (đưa phiên bản mới vào phục vụ theo một cách cụ thể) và **release** (cho người dùng tiếp cận tính năng, có thể thông qua feature flag).
2. Giải thích vì sao chiến lược rollout làm thay đổi **thời gian gián đoạn**, **phạm vi người dùng chịu ảnh hưởng**, **tốc độ phát hiện lỗi**, **khả năng khôi phục** và **nhu cầu tài nguyên**.
3. So sánh bốn chiến lược Recreate, Rolling Update, Blue-Green, Canary theo điều kiện vận hành thực tế.
4. Biết cần chuẩn bị gì để chuyển lưu lượng, đặt health check, giám sát và rollback an toàn.
5. Nhận diện rủi ro do **khác phiên bản ứng dụng cùng truy cập dữ liệu** và lựa chọn cách thay đổi schema tương thích.

## 2. Chiến lược triển khai quyết định điều gì?

Giả sử hệ thống đặt hàng có 8 Pod đang chạy phiên bản `v1`. Đội phát triển cần phát hành `v2` để thay đổi cách tính phí. Việc build image, tải image lên registry và khởi chạy container chỉ trả lời câu hỏi **“chạy phần mềm mới bằng cách nào?”**. Vấn đề vận hành quan trọng hơn là:

- Có phải tắt cả 8 Pod `v1` rồi mới bật `v2`, hay thay lần lượt?
- Người dùng được đưa sang `v2` cùng lúc, hay chỉ một phần nhỏ?
- Khi lỗi tính phí xuất hiện, ai bị ảnh hưởng và trong bao lâu?
- Có thể trả lưu lượng về `v1` ngay không? `v1` có đọc được dữ liệu đã được `v2` ghi không?
- Cần chạy thêm bao nhiêu Pod hoặc bao nhiêu môi trường trong thời gian chuyển đổi?

**Chiến lược triển khai (deployment strategy)** là quy tắc tổ chức việc thay phiên bản đang phục vụ bằng phiên bản mới: thứ tự tạo và dừng tài nguyên, điều kiện một phiên bản được nhận lưu lượng, cách tăng mức tiếp xúc, cách phát hiện bất thường và cách quay về trạng thái an toàn.

Chiến lược này tác động trực tiếp tới **rủi ro vận hành** vì cùng một lỗi ứng dụng có thể tạo ra hậu quả khác nhau:

- **Recreate:** tất cả người dùng có thể gặp gián đoạn trong khoảng đổi phiên bản; nếu `v2` lỗi, toàn bộ dịch vụ chưa thể sẵn sàng.
- **Rolling Update:** các Pod `v1` và `v2` cùng tồn tại trong thời gian chuyển đổi; lỗi trên `v2` có thể xuất hiện từng phần rồi lan rộng khi rollout tiếp tục.
- **Blue-Green:** chuẩn bị sẵn môi trường `v2`, sau đó chuyển điểm nhận lưu lượng từ môi trường cũ sang môi trường mới; có thể khôi phục rất nhanh ở tầng định tuyến nếu môi trường cũ vẫn tương thích.
- **Canary:** đưa một tỷ lệ nhỏ yêu cầu hoặc một nhóm người dùng sang `v2`, đo tác động, rồi tăng dần; mục tiêu là **hạn chế phạm vi ảnh hưởng trước khi mở rộng**.

Một mô hình tư duy hữu ích:

> **Thiệt hại kỳ vọng ≈ xác suất lỗi × phạm vi chịu ảnh hưởng × thời gian/mức độ ảnh hưởng.**

Đây là mô hình định tính để ra quyết định, không phải công thức đo SLA. Chiến lược tốt làm giảm ít nhất một thành phần: giảm phạm vi tiếp xúc, rút ngắn thời gian phát hiện và khôi phục, hoặc hạn chế thời gian downtime. Không chiến lược nào tự bảo đảm an toàn nếu ứng dụng thiếu kiểm thử, health check sai hoặc dữ liệu không tương thích.

## 3. Bốn chiến lược nhìn từ luồng lưu lượng

```text
Recreate
  v1: [A][A][A] -> [dừng hết] -> [B][B][B] :v2
                     ^ có thể gián đoạn

Rolling Update
  [A][A][A] -> [A][A][B] -> [A][B][B] -> [B][B][B]
                ^ nhiều phiên bản có thể cùng nhận traffic

Blue-Green
  Blue  [A][A][A] <--- traffic
  Green [B][B][B]      (đã kiểm tra, chờ)
                  chuyển route
  Blue  [A][A][A]      (giữ để rollback)
  Green [B][B][B] <--- traffic

Canary
  v1  <--- 95% traffic     v2 <--- 5% traffic
       -> 75% / 25% -> 50% / 50% -> 0% / 100%
           mỗi bước phải đạt điều kiện quan sát
```

Trong sơ đồ, `A` là phiên bản cũ và `B` là phiên bản mới. “Traffic” có thể được điều hướng bằng Kubernetes Service, Ingress, Gateway, service mesh hoặc bộ cân bằng tải của cloud. Thay số Pod **không đồng nghĩa** với điều khiển chính xác tỷ lệ request; điều đó phụ thuộc cơ chế routing.

| Chiến lược | Downtime dự kiến | Tài nguyên tạm thời | Phạm vi lỗi ban đầu | Cách quay về |
|---|---|---|---|---|
| **Recreate** | Thường có khoảng gián đoạn khi dừng cũ, chờ mới sẵn sàng | Thấp; không cần duy trì hai phiên bản đầy đủ | Thường là toàn dịch vụ | Khởi chạy lại phiên bản cũ; phải chờ nó sẵn sàng |
| **Rolling Update** | Có thể gần như bằng 0 nếu đủ capacity, routing và health check đúng | Tăng theo `maxSurge` (hoặc không tăng nếu chấp nhận bớt capacity) | Tăng dần cùng số instance `v2` | Rollout undo hoặc thay image cũ, đợi Pod cũ sẵn sàng |
| **Blue-Green** | Thường rất ngắn ở tầng routing, nhưng vẫn có rủi ro chuyển kết nối | Cao: thường phải giữ hai nhóm ứng dụng cùng lúc | Có thể toàn bộ lưu lượng ngay sau cutover | Đổi route về Blue nếu Blue và dữ liệu vẫn tương thích |
| **Canary** | Thường không cần downtime để chuyển dần traffic | Tăng theo nhóm Canary; thêm yêu cầu routing/quan sát | Nhỏ ở giai đoạn đầu, nếu traffic được phân chia đúng | Ngừng tăng traffic và đưa trọng số Canary về 0; xử lý request đang chạy |

**Lưu ý:** Đây là khuynh hướng, không phải cam kết tuyệt đối. Blue-Green vẫn có thể lỗi hàng loạt sau khi chuyển 100% traffic; Rolling Update có thể mất khả năng phục vụ nếu `readinessProbe` báo sẵn sàng quá sớm; Canary có thể thất bại khi chỉ số quá ít dữ liệu hoặc luồng xử lý chia sẻ cơ sở dữ liệu bị thay đổi phá vỡ tương thích.

## 4. Đi sâu vào từng chiến lược

### 4.1. Recreate — thay toàn bộ sau khi tắt phiên bản cũ

**Cơ chế:** dừng các instance `v1` trước, rồi khởi tạo `v2`. Với Kubernetes Deployment, `strategy.type: Recreate` diễn đạt cách thay thế này.

**Điểm mạnh:** đơn giản, không yêu cầu `v1` và `v2` chạy đồng thời; phù hợp với một số ứng dụng chỉ được phép có một phiên bản hoạt động tại một thời điểm hoặc môi trường nội bộ chấp nhận bảo trì. Tài nguyên tính toán không cần cấp gấp đôi.

**Đổi lại:** dễ phát sinh downtime do thời gian dừng cũ, kéo image, khởi động, warm-up cache và chờ kết nối phụ thuộc. Rollback không tức thì vì phải triển khai lại `v1`. Nếu cùng lúc có thay đổi DB không tương thích, quay về image cũ vẫn có thể không khôi phục dịch vụ.

**Ví dụ:** công cụ quản trị nội bộ có lịch bảo trì, không có lưu lượng người dùng trong khung giờ nâng cấp. Đội vận hành thông báo bảo trì, xác nhận hàng đợi đã được xử lý hoặc worker đã ngừng nhận job mới, rồi mới Recreate.

### 4.2. Rolling Update — thay từng phần theo capacity và readiness

**Cơ chế:** tạo Pod mới, chờ đạt điều kiện sẵn sàng, sau đó giảm dần Pod cũ. Kubernetes `Deployment` mặc định hỗ trợ RollingUpdate.

Hai tham số quyết định nhịp rollout:

- `maxSurge`: số Pod được phép **vượt quá** số replicas mong muốn trong lúc cập nhật.
- `maxUnavailable`: số Pod tối đa được phép **không sẵn sàng** so với số replicas mong muốn trong lúc cập nhật.

Ví dụ `replicas: 4`, `maxSurge: 1`, `maxUnavailable: 0`: bộ điều khiển có thể chạy tối đa 5 Pod, đồng thời cố giữ ít nhất 4 Pod available trong quá trình cập nhật. Điều đó vẫn chưa phải cam kết “zero downtime” nếu Pod được đánh dấu Ready khi ứng dụng chưa thực sự nhận request, nếu cụm thiếu tài nguyên hoặc nếu kết nối cũ chưa được drain.

**Điểm mạnh:** không cần môi trường thứ hai đầy đủ, có thể cập nhật dần và dùng sẵn cơ chế của Kubernetes.

**Đổi lại:** trong giai đoạn chuyển đổi, hai phiên bản có thể đọc/ghi chung DB, cache, queue. Cần tương thích API và dữ liệu hai chiều. Rolling chỉ điều chỉnh số Pod; nó không tự giám sát tỷ lệ lỗi nghiệp vụ hay tự chọn lại phiên bản an toàn chỉ vì metric xấu.

### 4.3. Blue-Green — chuẩn bị sẵn môi trường thay thế rồi chuyển route

**Cơ chế:** Blue đang phục vụ; Green được triển khai song song, chạy smoke test, warm-up, kiểm tra phụ thuộc và được xác nhận healthy. Sau đó thay Service selector, target group, Gateway/Ingress hoặc load balancer để lưu lượng mới tới Green.

**Điểm mạnh:** có thể kiểm thử Green trước khi tiếp xúc lưu lượng thật; có khả năng chuyển route ngược về Blue nhanh nếu Blue vẫn còn chạy. Người vận hành có một điểm quyết định rõ ràng khi cutover.

**Đổi lại:** cần đủ tài nguyên cho hai nhóm, thường gần gấp đôi capacity ứng dụng trong thời gian chồng lấp. Cutover 100% làm phạm vi ảnh hưởng lớn nếu kiểm tra trước đó bỏ sót lỗi chỉ xuất hiện dưới tải thật. Giữ hai môi trường không giải quyết vấn đề migration dữ liệu hay session/shared state. Kết nối dài, bộ nhớ đệm DNS và cơ chế drain khiến chuyển lưu lượng không phải lúc nào cũng tức thì.

**Ví dụ:** API thanh toán cần cửa sổ kiểm thử với phiên bản mới trước khi đổi một điểm định tuyến. Giữ Blue trong suốt thời gian theo dõi ban đầu để có đường quay về nhanh.

### 4.4. Canary — tăng mức tiếp xúc theo từng ngưỡng

**Cơ chế:** cho `v2` nhận một phần nhỏ request (ví dụ 5%), theo dõi metric và log theo phiên bản, sau đó tăng từng bước 25%, 50%, 100% nếu đạt tiêu chí. Có thể chia theo request, tài khoản, khu vực hoặc nhóm thử nghiệm; cách chia quyết định mức cô lập lỗi.

**Điểm mạnh:** khi bug chỉ lộ ra dưới traffic thật, đội vận hành có cơ hội phát hiện ở nhóm ít người dùng. Khi có cơ chế dừng tự động, rủi ro lan rộng có thể giảm đáng kể.

**Đổi lại:** cần công cụ định tuyến có trọng số hoặc phân nhóm, telemetry đủ tốt, ngưỡng dừng và lưu lượng mẫu đủ đại diện. Canary 5% vẫn có thể ảnh hưởng 100% hệ thống nếu phiên bản mới ghi dữ liệu sai vào DB dùng chung, phát ra message không tương thích hoặc làm cạn tài nguyên chung.

**Ví dụ:** dịch vụ gợi ý sản phẩm thử thuật toán mới ở 5% request. Đo riêng lỗi HTTP, p95 latency, tỷ lệ timeout, mức dùng CPU và tỷ lệ chuyển đổi nghiệp vụ của Canary so với Stable trước khi tăng tiếp.

## 5. Thử triển khai Rolling Update trên Kubernetes

Ví dụ minh họa sau dùng ứng dụng HTTP giả định `checkout-api` chạy cổng 8080, có endpoint `/startup`, `/ready` và `/live`. Các endpoint phải được ứng dụng triển khai thực sự; image bên dưới chỉ là tên minh họa.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 4
  minReadySeconds: 15
  progressDeadlineSeconds: 300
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
      containers:
        - name: api
          image: registry.example.com/checkout-api:v1
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              memory: 512Mi
          startupProbe:
            httpGet:
              path: /startup
              port: 8080
            periodSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /live
              port: 8080
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
```

Khi đã cấu hình Service chọn label `app: checkout-api` và có image thật trong registry, thao tác cơ bản là:

```bash
kubectl apply -f deployment.yaml
kubectl get pods -l app=checkout-api -w

# Dùng phiên bản mới để tạo rollout.
kubectl set image deployment/checkout-api api=registry.example.com/checkout-api:v2
kubectl rollout status deployment/checkout-api --timeout=5m
kubectl rollout history deployment/checkout-api

# Khi phát hiện lỗi và phiên bản trước còn phù hợp:
kubectl rollout undo deployment/checkout-api
kubectl rollout status deployment/checkout-api --timeout=5m
```

Trong sản xuất nên dùng image digest bất biến, lưu manifest trong Git và triển khai qua pipeline có kiểm soát; tag `v1`/`v2` ở đây giúp dễ đọc ví dụ. `rollout status` chỉ phản ánh trạng thái triển khai theo Kubernetes, **không thay thế** kiểm tra lỗi giao dịch hoặc SLO nghiệp vụ.

### Ba loại health probe cần phân biệt

| Probe | Câu hỏi mà Kubernetes cần trả lời | Khi thất bại |
|---|---|---|
| `startupProbe` | Ứng dụng đã khởi động xong chưa? | Cho phép quá trình khởi động có thời gian; khi vượt ngưỡng thì container được khởi động lại |
| `readinessProbe` | Pod hiện có thể nhận request mới không? | Pod bị loại khỏi danh sách endpoint sẵn sàng của Service |
| `livenessProbe` | Tiến trình có cần khởi động lại không? | Kubelet khởi động lại container theo restart policy |

`readinessProbe` nên phản ánh khả năng phục vụ thật, nhưng tránh phụ thuộc quá mức vào một dependency dao động để không loại đồng loạt mọi Pod. `livenessProbe` cần kiểm tra tình trạng tiến trình bị kẹt; nếu cứ DB chập chờn là liveness thất bại, cả đội Pod có thể restart cùng lúc.

Kết hợp với **graceful shutdown**: khi Pod nhận tín hiệu kết thúc, ứng dụng ngừng nhận công việc mới, hoàn tất request đang chạy trong giới hạn thời gian, đóng kết nối phù hợp. Cấu hình `terminationGracePeriodSeconds`, cân nhắc `preStop` theo ứng dụng và kiểm chứng thời gian propagation của endpoint/routing để tránh lỗi khi scale down.

## 6. Chuyển traffic: Blue-Green và Canary

### Blue-Green với Kubernetes Service

Giả sử đã có hai nhóm Deployment với Pod labels như sau:

- Blue: `app: checkout-api` và `track: blue`.
- Green: `app: checkout-api` và `track: green`.

Service phục vụ người dùng ban đầu chọn Blue:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-api
spec:
  selector:
    app: checkout-api
    track: blue
  ports:
    - port: 80
      targetPort: 8080
```

Sau khi Green đã Ready và qua smoke test, có thể đổi selector bằng một thao tác có kiểm soát:

```bash
kubectl patch service checkout-api \
  -p '{"spec":{"selector":{"app":"checkout-api","track":"green"}}}'
kubectl get endpointslices -l kubernetes.io/service-name=checkout-api

# Nếu cần rollback route khi Blue còn an toàn:
kubectl patch service checkout-api \
  -p '{"spec":{"selector":{"app":"checkout-api","track":"blue"}}}'
```

Lệnh trên minh họa cú pháp **Bash**; trên PowerShell cần chú ý quoting JSON. Nếu hệ thống dùng cloud load balancer hoặc Gateway, thao tác cutover có thể là thay target group/backend thay vì sửa Service selector. Trước khi xóa Blue, phải xác nhận Green ổn định đủ lâu và đã có phương án khôi phục dữ liệu; chỉ thấy Pod “Running” là chưa đủ.

### Canary bằng router có trọng số

Để phân phối khoảng 5% lưu lượng HTTP cho Canary, có thể dùng tính năng Canary của **ingress-nginx**. Đoạn sau giả định đã tồn tại một Ingress Stable cùng `host`/`path` và Service `checkout-canary` chỉ trỏ tới Pod `v2`:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: checkout-canary
  annotations:
    nginx.ingress.kubernetes.io/canary: "true"
    nginx.ingress.kubernetes.io/canary-weight: "5"
spec:
  ingressClassName: nginx
  rules:
    - host: checkout.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: checkout-canary
                port:
                  number: 80
```

Các annotation này **phụ thuộc ingress-nginx**; không có ý nghĩa phổ quát với mọi Ingress controller. Giá trị 5 chỉ là tỷ trọng định tuyến dự kiến: tỷ lệ request quan sát được có thể lệch khi ít mẫu, có sticky session hoặc kết nối dài. Các Gateway API, service mesh và cloud load balancer có cú pháp khác; chọn một cơ chế routing cụ thể và đo kết quả thực tế.

**Quy tắc tăng traffic minh họa:** 5% → kiểm tra → 25% → kiểm tra → 50% → kiểm tra → 100%. Mỗi bước cần khoảng quan sát đủ dài và đủ request. Nếu vượt ngưỡng lỗi, đưa trọng số Canary về 0, giữ bằng chứng telemetry, phân tích nguyên nhân rồi mới thử lại. Đừng tăng tiếp chỉ vì Deployment báo thành công.

## 7. Quan sát bản phát hành và ra quyết định dừng

Một rollout an toàn là vòng phản hồi, không phải thao tác “apply xong là hoàn tất”:

```mermaid
flowchart LR
    A[Chuẩn bị phiên bản mới] --> B[Kiểm tra sức khỏe]
    B --> C[Cho nhận lưu lượng có kiểm soát]
    C --> D[Quan sát metric, log, trace]
    D --> E{Đạt tiêu chí?}
    E -->|Có| F[Mở rộng rollout]
    F --> C
    E -->|Không| G[Dừng tăng traffic / rollback]
    G --> H[Điều tra và xác minh phục hồi]
```

Cần đo **theo phiên bản**, đồng thời so với baseline của phiên bản ổn định và theo phân khúc người dùng nếu phù hợp. Tối thiểu quan sát:

| Nhóm tín hiệu | Ví dụ | Ý nghĩa khi rollout |
|---|---|---|
| Khả dụng | HTTP 5xx, timeout, request thành công | Phát hiện lỗi do phiên bản mới |
| Độ trễ | p95/p99 latency, thời gian xử lý queue | Phát hiện hồi quy hiệu năng dù tỷ lệ 200 OK vẫn cao |
| Năng lực | CPU, bộ nhớ, số Pod Ready, restart, saturation | Phát hiện thiếu capacity hoặc rò rỉ bộ nhớ |
| Nghiệp vụ | Đơn hàng tạo thành công, giao dịch thanh toán thất bại, sự kiện xử lý trùng | Phát hiện lỗi không biểu hiện thành HTTP 5xx |
| Dữ liệu | Lỗi truy vấn, schema mismatch, backlog migration, dữ liệu bất thường | Kiểm tra an toàn khi chạy song song nhiều phiên bản |

Ví dụ tiêu chí **chỉ để luyện tập**: tạm dừng nếu tỷ lệ 5xx của Canary vượt 1% và cao đáng kể hơn Stable trong cửa sổ 10 phút có đủ request; tạm dừng ngay khi xuất hiện lỗi thanh toán hoặc tính sai tiền được xác nhận. Trong sản xuất, đặt ngưỡng theo SLO, baseline, tải thực, mùa vụ và mức nghiêm trọng; tránh kết luận từ vài request.

Công cụ có thể gồm `kubectl describe/get events`, metrics server, Prometheus/Grafana, hệ thống log tập trung, distributed tracing và dashboard kinh doanh. Đặt label/version trong metric hoặc log có cardinality phù hợp để so sánh `v1` và `v2`. Hệ thống tự động như Argo Rollouts/Flagger có thể thực hiện progressive delivery, nhưng vẫn cần thiết kế chỉ số và ngưỡng dừng đúng.

## 8. Vì sao tương thích dữ liệu quyết định khả năng rollback?

Ứng dụng có thể quay về image `v1` rất nhanh nhưng **không thể đọc lại dữ liệu** nếu `v2` đã thay schema hoặc định dạng sự kiện theo cách `v1` không hiểu.

Ví dụ nguy hiểm:

1. `v1` đọc cột `customer_name`.
2. `v2` đổi tên cột thành `full_name` và xóa ngay `customer_name`.
3. Canary đang chạy 5%, nhưng cả `v1` và `v2` đều truy cập cùng DB. `v1` bắt đầu lỗi đọc dữ liệu dù chỉ 5% traffic đi tới `v2`.
4. Trả route về `v1` không giúp ích vì schema cũ không còn.

Một cách tiến hóa an toàn hơn là **Expand → Migrate → Contract**:

1. **Expand:** thêm cấu trúc mới mà không phá cấu trúc cũ, ví dụ thêm cột `full_name` có thể null; `v1` vẫn hoạt động.
2. **Migrate:** phát hành `v2` có khả năng đọc dữ liệu cũ/mới và ghi theo kế hoạch tương thích; backfill dữ liệu cũ, đo độ đầy đủ.
3. **Verify:** bảo đảm dữ liệu, message schema, API contract và các worker cũ/mới cùng hoạt động đúng trong thời gian rollout và rollback.
4. **Contract:** chỉ bỏ cột/định dạng cũ sau khi chắc chắn không còn consumer cũ và thời hạn rollback phụ thuộc cấu trúc cũ đã kết thúc.

Các điểm cần xét thêm: queue event có consumer nhiều phiên bản; khóa idempotency để tránh xử lý trùng khi retry; cache key/serialization; session/token; cách duy trì transaction khi chuyển route. Những thay đổi dữ liệu một chiều như xóa trường, mất thông tin hoặc xử lý tác động bên ngoài thường cần kế hoạch **khắc phục dữ liệu riêng**, không thể hoàn tác bằng rollout undo.

## 9. Rollback là một quy trình, không chỉ là một lệnh

Chuẩn bị trước khi rollout:

- **Điều kiện kích hoạt:** ai hoặc cơ chế nào có quyền dừng; metric/alert nào khiến dừng ngay.
- **Điểm khôi phục:** image/config của phiên bản đã biết tốt, manifest và routing trước đó, khả năng khôi phục dependency.
- **Tương thích:** phiên bản cũ còn đọc/ghi được dữ liệu hiện tại; các client và worker liên quan còn giao tiếp được.
- **Capacity:** phiên bản cũ/nhóm Blue vẫn có tài nguyên và có thể nhận lưu lượng trở lại.
- **Xác minh sau rollback:** lỗi/latency trở về baseline, nghiệp vụ bình thường, không còn request mới đi tới bản lỗi; phân tích request hoặc job đang xử lý dở.

Rollback tùy chiến lược: Recreate cần khởi động lại bản cũ; Rolling thay lại image và chờ rollout; Blue-Green đổi route về Blue; Canary đưa trọng số mới về 0. Dù làm theo cách nào cũng phải quan sát **sau** rollback, vì sửa routing không tự khôi phục request thất bại, dữ liệu sai hoặc các sự kiện đã phát ra.

## 10. Lựa chọn chiến lược theo ràng buộc thực tế

| Hoàn cảnh | Ưu tiên cân nhắc | Lý do và điều kiện |
|---|---|---|
| Ứng dụng nội bộ có cửa sổ bảo trì, ít tài nguyên | **Recreate** | Dễ vận hành; downtime đã được chấp nhận và truyền thông |
| API stateless, cần duy trì phục vụ, capacity dự phòng vừa phải | **Rolling Update** | Thay Pod theo health check; cần tương thích giữa hai phiên bản |
| Cần kiểm thử môi trường mới trước cutover và có đủ tài nguyên song song | **Blue-Green** | Cutover rõ ràng, có đường quay lại nhanh nếu DB tương thích |
| Thay đổi có nguy cơ lỗi dưới traffic thật, cần hạn chế số người dùng chịu ảnh hưởng | **Canary** | Bắt đầu nhỏ, tăng theo tín hiệu; cần routing theo trọng số và telemetry đáng tin |
| Thay đổi DB/API phá tương thích | **Chưa rollout ngay** | Sửa kế hoạch migration/contract trước, bất kể chọn chiến lược nào |

Một sản phẩm có thể phối hợp nhiều kỹ thuật: **Rolling Update** cho việc thay Pod bên trong nhóm Stable/Canary; **Canary** để đưa traffic tới nhóm mới; **feature flag** để mở tính năng theo tài khoản mà không phải deploy lại. Việc chọn cơ chế triển khai và cơ chế release có thể độc lập.

## 11. Bài thực hành định hướng trên Kubernetes hoặc cloud

**Tình huống:** triển khai `checkout-api:v2` có thêm đường xử lý khuyến mãi. `v1` đang phục vụ. Mục tiêu là chứng minh việc đổi phiên bản không làm mất request ngoài ngưỡng cho phép, lỗi được phát hiện nhanh, và phương án quay lại `v1` hoạt động.

**Chuẩn bị:** cụm Kubernetes hoặc nền tảng cloud hỗ trợ revision/traffic splitting; image `v1`, `v2` có endpoint `/live` và `/ready`; Service/Ingress; công cụ tạo lưu lượng; dashboard theo phiên bản. Đối với bài thử, có thể cố ý để `v2` trả lỗi trên một endpoint riêng và dùng cơ sở dữ liệu thử nghiệm.

1. **Đo baseline:** tạo lưu lượng đều tới `v1`; ghi tỷ lệ thành công, p95 latency, số Pod Ready, phiên bản trả về trong response hoặc log.
2. **Thử Recreate trên môi trường thử nghiệm:** dùng `strategy.type: Recreate`, cập nhật `v2`; quan sát khoảng thời gian không có endpoint Ready và số request lỗi. Chỉ làm ở môi trường chấp nhận gián đoạn.
3. **Thử Rolling:** cấu hình `maxSurge: 1`, `maxUnavailable: 0` và probes; cập nhật `v2`; quan sát Pod cũ/mới cùng tồn tại, các EndpointSlice thay đổi, kiểm tra request đang xử lý và thực hiện `kubectl rollout undo`.
4. **Thử Blue-Green:** chạy hai Deployment khác label `track`; kiểm thử Green trực tiếp; đổi Service selector từ Blue sang Green; đo thời gian traffic chuyển sang bản mới; đổi ngược về Blue khi tạo lỗi thử nghiệm.
5. **Thử Canary:** dùng gateway/ingress/cloud routing phù hợp; chuyển 5% rồi 25% traffic tới `v2`; so sánh metric và log theo version; tạo lỗi có kiểm soát, giảm tỷ trọng về 0 và xác minh `v1` phục vụ bình thường.
6. **Thử tương thích dữ liệu:** thêm cột mới theo Expand–Migrate–Contract; xác nhận `v1` và `v2` hoạt động cùng schema giai đoạn chuyển đổi; **không** xóa cột cũ trước khi kết thúc cửa sổ rollback.
7. **Ghi báo cáo:** bảng thời gian gián đoạn, tỷ lệ request lỗi, tài nguyên tăng thêm, thời gian phát hiện, thời gian phục hồi và bằng chứng dashboard/command cho mỗi chiến lược.

Trên cloud, có thể thay Deployment bằng revision và dịch vụ routing tương ứng; điều cốt lõi của bài thực hành vẫn là **kiểm soát tỷ trọng lưu lượng, quan sát sức khỏe/hiệu năng, và chứng minh rollback tương thích dữ liệu**.

### Câu hỏi tự kiểm tra

1. Vì sao `maxUnavailable: 0` chưa đủ để bảo đảm không downtime?  
   *Vì ứng dụng có thể báo Ready sai, thiếu capacity, nhận request khi chưa warm-up hoặc dừng Pod chưa drain hết kết nối.*
2. Canary 5% có bảo đảm tối đa 5% người dùng chịu ảnh hưởng không?  
   *Không. Tỷ lệ request khác tỷ lệ người dùng; side effect lên DB, queue hoặc hạ tầng chung có thể ảnh hưởng toàn hệ thống.*
3. Blue-Green đã giữ Blue chạy sẵn, vì sao có lúc vẫn không rollback được?  
   *Do thay đổi dữ liệu/protocol không tương thích, trạng thái chia sẻ không khôi phục được hoặc routing/kết nối cũ chưa ổn định.*
4. Khi nào nên trì hoãn rollout dù tất cả Pod đều Ready?  
   *Khi metric nghiệp vụ xấu, thiếu bằng chứng dữ liệu tương thích, dấu hiệu mất request hoặc chưa có đường khôi phục đã kiểm chứng.*

**Ghi nhớ:** chiến lược triển khai kiểm soát *ai tiếp xúc phiên bản mới, vào lúc nào, với bao nhiêu tài nguyên và có thể quay về nhanh đến đâu*. Để giảm rủi ro thật sự, phải kết hợp rollout với health check đúng, quan sát theo phiên bản, dữ liệu tương thích và một quy trình rollback được thử trước.

