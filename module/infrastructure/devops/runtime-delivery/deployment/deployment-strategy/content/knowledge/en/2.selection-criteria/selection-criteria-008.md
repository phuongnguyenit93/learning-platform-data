# Lựa chọn chiến lược theo đặc điểm thay đổi thay vì dùng một mẫu cho mọi lần

## 1. Mục tiêu: chọn cách phát hành phù hợp với thay đổi

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, bạn học cách triển khai ứng dụng trên Kubernetes hoặc nền tảng cloud, chuyển lưu lượng có kiểm soát, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback khi cần. Bài này tập trung vào câu hỏi: **với một thay đổi cụ thể, nên dùng Recreate, Rolling Update, Blue-Green hay Canary?**

Không có chiến lược tốt nhất cho mọi hệ thống. Một bản sửa lỗi nhỏ, stateless có thể phù hợp với Rolling Update. Một thay đổi cần kiểm tra trên nhóm người dùng thật có thể cần Canary. Một hệ thống ít chấp nhận gián đoạn nhưng muốn chuyển toàn bộ traffic trong một thao tác có thể chọn Blue-Green. Một ứng dụng nội bộ có cửa sổ bảo trì rõ ràng và giới hạn tài nguyên có thể chấp nhận Recreate.

Quyết định cần dựa trên ít nhất năm yếu tố:

- **Downtime chấp nhận được:** dịch vụ có thể dừng bao lâu, vào thời điểm nào và ảnh hưởng đến ai?
- **Tài nguyên:** có đủ CPU, memory, node, kết nối CSDL và chi phí để chạy hai phiên bản cùng lúc không?
- **Mức rủi ro:** lỗi có thể ảnh hưởng một nhóm request, toàn bộ người dùng, dữ liệu chung hay tác vụ nền?
- **Khả năng quan sát và điều khiển traffic:** có thể phân biệt phiên bản, chuyển traffic theo tỷ lệ hoặc nhóm người dùng và dừng phát hành nhanh không?
- **Khả năng tương thích và rollback:** phiên bản cũ có chạy được với schema, dữ liệu, event và trạng thái do phiên bản mới tạo ra không?

## 2. So sánh nhanh bốn chiến lược

| Tiêu chí | Recreate | Rolling Update | Blue-Green | Canary |
| --- | --- | --- | --- | --- |
| Cách thay phiên bản | Dừng bản cũ, sau đó khởi động bản mới | Thay Pod theo từng đợt | Chuẩn bị môi trường mới song song, rồi chuyển traffic | Chuyển một phần traffic hoặc một nhóm người dùng sang bản mới |
| Downtime | Có downtime trong lúc chuyển; phụ thuộc thời gian dừng và khởi động | Có thể gần như không downtime nếu đủ capacity, readiness và xử lý kết nối đúng | Có thể rất thấp khi cutover; vẫn cần tính đến kết nối đang mở và lỗi phụ thuộc | Thường không cần downtime; lỗi có thể chỉ xuất hiện ở nhóm thử nghiệm |
| Tài nguyên | Thấp nhất trong giai đoạn chuyển vì không duy trì hai nhóm ứng dụng | Tăng tạm thời theo `maxSurge` | Cao; thường cần đủ tài nguyên cho hai môi trường ứng dụng | Tăng theo số Pod của bản mới và hạ tầng routing/telemetry |
| Phạm vi traffic ban đầu | Bản mới nhận traffic sau khi bản cũ dừng | Traffic có thể đồng thời đến Pod cũ và mới trong rollout | Có thể giữ traffic chính ở Blue rồi chuyển sang Green | Giới hạn theo tỷ lệ, route, tenant, user hoặc cohort nếu hạ tầng hỗ trợ |
| Rủi ro nổi bật | Gián đoạn và khởi động thất bại khiến dịch vụ ngừng lâu hơn | Hai phiên bản cùng tồn tại; lỗi cấu hình hoặc tương thích có thể lan trong rollout | Cắt chuyển toàn bộ traffic có thể phơi bày lỗi trên diện rộng; dữ liệu chung vẫn là rủi ro | Khó đo nếu traffic ít; tác động dữ liệu hoặc tài nguyên chung có thể vượt nhóm Canary |
| Rollback ứng dụng | Khởi động lại bản cũ; có thể cần downtime lần nữa | Có thể quay lại Pod template trước nếu lịch sử rollout còn | Chuyển traffic về Blue nếu Blue còn sẵn sàng | Đưa traffic bản mới về 0 hoặc cohort ban đầu |
| Phù hợp khi | Chấp nhận cửa sổ bảo trì, ít tài nguyên, ứng dụng đơn giản | Thay đổi thường xuyên, tương thích ngược, muốn quy trình mặc định đơn giản | Cần cutover nhanh, có tài nguyên dư và môi trường song song | Thay đổi có độ bất định cao, cần xác thực trên traffic thật theo từng bước |

Các đánh giá “thấp”, “cao” hay “gần như không downtime” chỉ là xu hướng. Chúng phụ thuộc thiết kế ứng dụng, nền tảng, số replica, tải thực tế, probe, cơ chế routing, khả năng drain kết nối và quy trình vận hành. Một chiến lược không thể tự bảo đảm SLA nếu các điều kiện nền tảng không đáp ứng.

## 3. Hiểu rõ chi phí downtime và tài nguyên

### Recreate: tiết kiệm tài nguyên, đổi lại có khoảng dừng

Recreate dừng các instance cũ trước khi tạo instance mới. Trong khoảng giữa hai bước, không có Pod của ứng dụng để nhận request. Nếu ứng dụng có một replica hoặc không có lớp dự phòng khác, downtime thường hiện rõ. Với ứng dụng có thể chạy song song ở nhiều vùng hoặc có hàng đợi tiếp nhận công việc, mức gián đoạn người dùng có thể giảm, nhưng đó là nhờ kiến trúc xung quanh chứ không phải do Recreate.

Ưu điểm là cách vận hành dễ hiểu, không cần duy trì hai phiên bản ứng dụng cùng lúc và tránh một số vấn đề do request luân phiên giữa hai phiên bản. Chiến lược này hữu ích khi phiên bản cũ và mới không thể chạy đồng thời do khóa tài nguyên, giao thức độc quyền hoặc giới hạn môi trường. Tuy nhiên, nếu bản mới không khởi động được, hệ thống tiếp tục gián đoạn cho đến khi sửa lỗi hoặc đưa bản cũ trở lại.

### Rolling Update: cân bằng giữa tài nguyên và tính liên tục

Rolling Update thay Pod theo từng đợt. Khi cấu hình `maxSurge` lớn hơn 0, Kubernetes có thể tạo thêm Pod mới trước khi xóa Pod cũ. `maxUnavailable` kiểm soát số Pod tối đa có thể không khả dụng trong quá trình cập nhật. Cấu hình thường dùng cho dịch vụ stateless là `maxUnavailable: 0` cùng `maxSurge` nhỏ, nhưng cách đặt giá trị phải phù hợp capacity và tốc độ khởi động của ứng dụng.

Chiến lược này cần đủ tài nguyên tạm thời để chạy Pod mới trong lúc Pod cũ vẫn còn. Ví dụ Deployment có 6 replica, `maxSurge: 2` có thể cần capacity cho tối đa 8 Pod trong quá trình rollout. Con số thực tế còn chịu ảnh hưởng của trạng thái Pod, scheduling, quota và các giới hạn khác. Nếu cluster đã sát ngưỡng CPU/memory, Pod mới có thể Pending và rollout bị kéo dài.

Rolling Update không mặc nhiên bảo đảm không downtime. Readiness probe sai, Pod cũ bị dừng trước khi Pod mới thực sự phục vụ, node thiếu tài nguyên, `terminationGracePeriodSeconds` quá ngắn hoặc ứng dụng không drain kết nối đều có thể làm request thất bại.

### Blue-Green: trả giá bằng tài nguyên để có điểm chuyển rõ ràng

Blue là môi trường hiện đang phục vụ; Green là môi trường mới được dựng song song. Sau khi kiểm tra Green, người vận hành chuyển route hoặc load balancer sang Green. Blue có thể được giữ lại trong một khoảng thời gian để quay lại nhanh nếu phát hiện lỗi.

Vì hai môi trường cùng tồn tại, tài nguyên cho lớp ứng dụng thường gần gấp đôi nếu cả hai có capacity đầy đủ. Không nhất thiết toàn bộ hạ tầng phải nhân đôi: database, queue hoặc một số dịch vụ dùng chung có thể được chia sẻ. Chính việc dùng chung đó cũng tạo ra rủi ro tương thích. Nếu Green ghi schema mà Blue không đọc được, khả năng chuyển traffic về Blue sẽ không còn là rollback an toàn.

Cutover có thể nhanh, nhưng cần kiểm tra health của Green trước khi chuyển, cấu hình routing, DNS/load balancer, session, kết nối dài và thời gian propagation. Nếu Blue bị xóa ngay sau cutover, lợi ích rollback nhanh sẽ mất đi.

### Canary: tăng dần mức tiếp xúc, đổi lại cần quan sát tốt

Canary đưa một phần traffic hoặc một cohort người dùng đến bản mới, sau đó tăng dần khi các chỉ số vẫn trong ngưỡng. Ví dụ có thể đi từ 1% lên 5%, 20%, 50% rồi 100%; các mốc là ví dụ, cần chọn theo lưu lượng, mức rủi ro và thời gian đủ để quan sát.

Canary giúp phát hiện vấn đề chỉ xuất hiện trên traffic thật, dữ liệu thật hoặc một nhóm client cụ thể. Nhưng nó đòi hỏi định tuyến có khả năng phân nhóm hoặc chia trọng số, metric và log tách theo release, cùng người hoặc tự động hóa có quyền dừng rollout. Với lưu lượng thấp, 1% có thể chỉ là vài request và không đủ dữ liệu để kết luận. Một thay đổi migration database, cache dùng chung hoặc event schema vẫn có thể ảnh hưởng 100% hệ thống dù Canary chỉ nhận 1% request.

**Lưu ý Kubernetes:** Deployment và Service mặc định không cung cấp chính sách chia traffic HTTP chính xác theo trọng số giữa hai Deployment. Để thực hiện Canary theo phần trăm hoặc header/cookie, cần tính năng từ Ingress controller, Gateway API implementation, service mesh hoặc cloud load balancer đang sử dụng. Phải kiểm tra hành vi cụ thể của nền tảng; không suy ra tỷ lệ traffic từ tỷ lệ số Pod.

## 4. Chọn chiến lược theo đặc điểm thay đổi

| Đặc điểm của lần phát hành | Lựa chọn thường hợp lý | Lý do và điều kiện cần kiểm tra |
| --- | --- | --- |
| Bản sửa nhỏ, stateless, tương thích ngược, cần phát hành thường xuyên | Rolling Update | Đơn giản, dễ tích hợp CI/CD; cần readiness, capacity và drain đúng |
| Ứng dụng nội bộ chỉ dùng trong giờ làm việc, có cửa sổ bảo trì, tài nguyên hạn chế | Recreate | Chấp nhận downtime ngắn đã thông báo; cần xác nhận bản cũ có thể khởi động lại |
| Bản mới cần dựng và kiểm tra đầy đủ trước khi chuyển toàn bộ traffic | Blue-Green | Có thể test Green trước cutover và quay về Blue nhanh; cần tài nguyên song song và dữ liệu tương thích |
| Thay đổi thuật toán, dependency, hiệu năng hoặc hành vi nghiệp vụ chưa chắc chắn | Canary | Kiểm tra trên nhóm nhỏ rồi tăng dần; cần cohort rõ ràng, metric đủ mẫu và cơ chế dừng |
| Thay đổi API có client cũ vẫn hoạt động | Rolling Update hoặc Canary | Chỉ an toàn khi contract tương thích; kiểm thử cả client cũ với server mới và ngược lại nếu cần |
| Migration dữ liệu lớn hoặc thay đổi schema có thể phá vỡ bản cũ | Chưa chọn chiến lược traffic trước khi có kế hoạch dữ liệu | Triển khai migration theo hướng tương thích, tách giai đoạn expand/migrate/contract; chiến lược traffic không sửa được schema không tương thích |
| Ứng dụng stateful, single-writer hoặc giữ khóa độc quyền | Recreate hoặc quy trình chuyển đổi chuyên biệt | Phải kiểm soát quyền sở hữu dữ liệu, leader, fencing và thứ tự dừng/khởi động |
| Cần thử trên một tenant, vùng hoặc nhóm nhân viên cụ thể | Canary theo cohort | Routing và telemetry phải nhận diện được cohort; cần tránh rò rỉ nhóm thử nghiệm |

Hãy phân biệt **rủi ro của việc đưa binary mới lên chạy** với **rủi ro của thay đổi dữ liệu và nghiệp vụ**. Có thể dùng Blue-Green để chuyển traffic rất nhanh, nhưng nếu migration đã phá tương thích thì chuyển về Blue vẫn không khôi phục được tính đúng đắn. Tương tự, Canary hạn chế số request mới nhưng không cách ly được mọi side effect trên database hoặc queue chung.

## 5. Quy trình ra quyết định có thể áp dụng cho mỗi release

Trước khi chọn chiến lược, trả lời lần lượt các câu hỏi sau:

1. **Downtime tối đa là bao nhiêu?** Nếu yêu cầu bằng 0 hoặc rất thấp, loại Recreate trừ khi có cơ chế dự phòng khác đã được kiểm chứng.
2. **Có đủ capacity cho overlap không?** Tính Pod mới, Pod cũ, giới hạn node, autoscaling, quota, kết nối DB và chi phí. Nếu không đủ, giảm phạm vi rollout, bổ sung capacity hoặc cân nhắc Recreate trong maintenance window.
3. **Có cần thử trên một phần người dùng không?** Nếu cần, xác định cohort và routing hỗ trợ Canary. Nếu chỉ cần kiểm tra môi trường trước cutover, Blue-Green có thể phù hợp hơn.
4. **Có cần quay lại nhanh không?** Blue-Green giữ Blue khỏe thường có điểm chuyển rõ; Rolling Update có thể rollback workload qua rollout history; Canary có thể đưa traffic mới về 0. Cả ba đều cần tương thích dữ liệu.
5. **Chỉ số nào cho biết release đang tốt?** Xác định SLI/SLO, baseline, cửa sổ quan sát, số request tối thiểu và ngưỡng dừng trước khi bắt đầu.
6. **Thay đổi có tương thích trong giai đoạn overlap không?** Kiểm tra API, schema, cache, event, job, session và client cũ. Nếu chưa chứng minh được, xử lý tương thích trước khi mở traffic.

Một cách ghi quyết định ngắn gọn trong change plan:

| Mục | Ví dụ cho bản checkout v2 |
| --- | --- |
| Thay đổi | Thêm kiểm tra phương thức thanh toán và thay đổi logic tính phí |
| Mức ảnh hưởng nếu lỗi | Có thể làm giảm tỷ lệ thanh toán thành công |
| Downtime chấp nhận | Rất thấp |
| Capacity overlap | Đủ thêm 2 Pod ứng dụng; database connection pool còn giới hạn |
| Phạm vi ban đầu | Canary theo tenant nội bộ, sau đó mở rộng theo nhóm |
| Điều kiện tăng traffic | 5xx, p95, tỷ lệ thanh toán thành công và lỗi đối soát nằm trong ngưỡng đã thống nhất |
| Điều kiện dừng | Lỗi thanh toán tăng, sai lệch số tiền hoặc queue lag vượt ngưỡng |
| Rollback | Đưa traffic v2 về 0, giữ schema tương thích, đối soát giao dịch phát sinh |

Ví dụ này minh họa cách lập kế hoạch; các ngưỡng số phải lấy từ baseline và SLO của hệ thống thực tế.

## 6. Thực hành trên Kubernetes

Các ví dụ sau dùng namespace `demo` và ứng dụng `checkout`. Hãy thay image, namespace, probe và tài nguyên theo môi trường lab. Không áp dụng trực tiếp lên production nếu chưa kiểm tra context và quyền thao tác.

### 6.1. Recreate

Khai báo chiến lược trong Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: demo
spec:
  replicas: 3
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
        version: v2
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
```

Khi cập nhật Deployment theo chiến lược Recreate, controller dừng các Pod thuộc ReplicaSet cũ trước khi tạo Pod cho phiên bản mới. Quan sát số endpoint sẵn sàng trong thời gian chuyển để thấy khoảng gián đoạn. Readiness probe giúp xác nhận Pod mới đã sẵn sàng trước khi nhận traffic, nhưng không loại bỏ khoảng trống khi Pod cũ đã dừng.

### 6.2. Rolling Update

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: demo
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
        version: v2
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
```

Với 4 replica, cấu hình trên cho phép tạo tối đa 1 Pod vượt số replica mong muốn và đặt mục tiêu không giảm số Pod khả dụng trong rollout. Cần đủ capacity cho Pod bổ sung. `terminationGracePeriodSeconds` cho ứng dụng thời gian kết thúc có kiểm soát; ứng dụng vẫn phải xử lý tín hiệu dừng và ngừng nhận request mới đúng cách.

### 6.3. Blue-Green bằng hai Deployment và một Service

Trong mô hình đơn giản, tạo hai Deployment với nhãn khác nhau, ví dụ `version: blue` và `version: green`. Service chọn Blue khi đang phục vụ:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout
  namespace: demo
spec:
  selector:
    app: checkout
    version: blue
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

Sau khi triển khai và kiểm tra Green, có thể đổi selector của Service sang `version: green` bằng manifest đã chuẩn bị hoặc quy trình triển khai được kiểm soát. Trước khi cutover, xác nhận Green Ready, test endpoint, kiểm tra cấu hình và xác nhận dữ liệu tương thích. Giữ Blue chạy trong thời gian quan sát để có thể chuyển selector về Blue nếu cần. Việc đổi selector không tự xử lý session, request đang chạy, WebSocket hoặc migration database.

### 6.4. Canary

Một cách triển khai Canary là tạo Deployment `checkout-v1` và `checkout-v2`, sau đó cấu hình Gateway, Ingress controller, service mesh hoặc cloud load balancer chia traffic. Ví dụ chính sách có trọng số có thể mang dạng sau, nhưng cấu trúc thực tế phụ thuộc controller và API được cài đặt:

```yaml
# Ví dụ minh họa khái niệm; không phải manifest dùng chung cho mọi cluster.
routes:
  - destination: checkout-v1
    weight: 95
  - destination: checkout-v2
    weight: 5
```

Trước khi dùng, xác minh tài liệu và CRD/API của thành phần routing trong cluster. Kiểm tra số request thực tế theo phiên bản và xác nhận cách xử lý retry, sticky session, header, cookie và kết nối dài. Nếu không có bộ định tuyến hỗ trợ trọng số, có thể dùng cohort cố định hoặc feature flag ở tầng ứng dụng, nhưng phải đo được nhóm nào đã tiếp xúc với bản mới.

### 6.5. Quan sát và xác minh rollout

```bash
# Xác nhận context và namespace trước khi thao tác.
kubectl config current-context
kubectl -n demo get deployments

# Theo dõi rollout và trạng thái Pod.
kubectl -n demo rollout status deployment/checkout --timeout=180s
kubectl -n demo get pods -l app=checkout -L version -w

# Kiểm tra Service và EndpointSlice đang nhận traffic.
kubectl -n demo get service checkout -o yaml
kubectl -n demo get endpointslices -l kubernetes.io/service-name=checkout

# Xem lịch sử và quay lại Pod template trước nếu cần.
kubectl -n demo rollout history deployment/checkout
kubectl -n demo rollout undo deployment/checkout
```

Lệnh `rollout status` chỉ xác nhận tiến trình Deployment theo điều kiện Kubernetes. Nó không chứng minh nghiệp vụ đúng, không đo tỷ lệ traffic thực tế và không xác nhận dữ liệu tương thích. Chỉ chạy `rollout undo` khi đã xác định đúng Deployment, phiên bản cần quay lại và ảnh hưởng dữ liệu; lệnh này không hoàn tác migration hoặc side effect bên ngoài.

## 7. Health check và quan sát quyết định phát hành

Ba loại probe của Kubernetes có vai trò khác nhau:

- **Startup probe:** cho ứng dụng thời gian khởi động; khi probe này chưa thành công, liveness/readiness chưa được dùng theo cách thông thường.
- **Readiness probe:** xác định Pod có nên nhận traffic hay không. Khi readiness thất bại, endpoint thường bị loại khỏi tập endpoint sẵn sàng của Service.
- **Liveness probe:** xác định container có cần được khởi động lại hay không. Cấu hình quá nhạy có thể tạo vòng lặp restart khi ứng dụng chỉ đang tải cao hoặc phụ thuộc tạm thời bị chậm.

Probe nên phản ánh trạng thái thực tế. Không nên để readiness chỉ trả HTTP 200 trong khi ứng dụng chưa thể xử lý request. Cũng không nên để liveness phụ thuộc cứng vào database hoặc dịch vụ ngoài nếu sự cố của dependency sẽ khiến mọi Pod restart liên tục. Cần kiểm tra cả thời gian startup, timeout, ngưỡng thất bại và hành vi khi dependency lỗi.

Theo dõi tối thiểu các tín hiệu sau, tách theo `version`, `release`, route hoặc cohort khi có thể:

| Nhóm | Chỉ số hoặc dấu hiệu | Ý nghĩa |
| --- | --- | --- |
| Khả dụng | Ready replicas, endpoint sẵn sàng, restart, OOMKilled, Pod Pending | Phát hiện thiếu capacity hoặc ứng dụng không khởi động |
| HTTP | Tỷ lệ 5xx, timeout, throughput, p95/p99 latency | So sánh hành vi bản mới với baseline |
| Nghiệp vụ | Thanh toán thành công, đơn tạo đúng, tỷ lệ retry, lỗi đối soát | Phát hiện lỗi dù HTTP vẫn trả 2xx |
| Tài nguyên chung | CPU/memory node, DB connection, lock wait, cache error | Nhận diện tác động vượt khỏi nhóm traffic mới |
| Bất đồng bộ | Queue lag, retry, dead-letter, event xử lý trùng | Phát hiện lỗi xuất hiện sau request ban đầu |
| Routing | Tỷ lệ request thực tế theo version, tenant hoặc cohort | Xác nhận chính sách chuyển traffic có hiệu lực |

Trước release, định nghĩa baseline, ngưỡng dừng, cửa sổ quan sát và người có quyền quyết định. Ví dụ: dừng tăng Canary nếu tỷ lệ thanh toán thành công giảm vượt ngưỡng đã thống nhất, lỗi 5xx của v2 tăng rõ rệt hoặc queue lag tăng liên tục. Không sử dụng một con số ngưỡng chung cho mọi dịch vụ; phải dựa trên SLO, biến động bình thường và lượng request đủ lớn.

## 8. Tương thích dữ liệu quyết định rollback có an toàn hay không

Trong Rolling Update, Blue-Green và Canary, phiên bản cũ và mới có thể cùng đọc/ghi database, cache, queue hoặc session. Ngay cả Recreate cũng không loại bỏ rủi ro dữ liệu mới khiến phiên bản cũ không thể chạy lại. Vì vậy, hãy đánh giá tương thích trước khi chọn cách chuyển traffic.

Kiểm tra tối thiểu các tình huống:

| Tình huống | Câu hỏi cần trả lời |
| --- | --- |
| v2 đọc dữ liệu cũ | Có xử lý được record chưa backfill, field null và enum cũ không? |
| v1 đọc dữ liệu do v2 ghi | v1 có hiểu field, enum, trạng thái và định dạng mới không? |
| Client cũ gọi API mới | API mới có giữ contract mà client đang dùng không? |
| Worker cũ nhận event mới | Consumer cũ có bỏ qua field tùy chọn hoặc xử lý schema mới an toàn không? |
| Rollback ứng dụng | v1 có thể chạy trên schema hiện tại và xử lý event đang tồn không? |

Với thay đổi schema, ưu tiên mô hình **Expand → Migrate → Contract**:

1. **Expand:** thêm cột hoặc field mới theo cách phiên bản cũ vẫn chạy được; chưa xóa hoặc đổi ý nghĩa trường cũ.
2. **Migrate:** triển khai code đọc được cả định dạng cũ và mới; backfill dữ liệu theo lô có thể chạy lại; nếu dual-write, xác định nguồn dữ liệu chuẩn và xử lý trường hợp một lần ghi thất bại.
3. **Contract:** chỉ xóa trường hoặc ngừng hỗ trợ định dạng cũ sau khi xác nhận không còn Pod, client, job hay kế hoạch rollback phụ thuộc nó.

Ví dụ thay `customer_name` bằng `buyer_name`: thêm `buyer_name`, cho code mới đọc fallback từ `customer_name`, đồng bộ dữ liệu và kiểm tra cả hai phiên bản. Chỉ xóa `customer_name` ở một release sau khi đã hết nhu cầu tương thích. Quy tắc tương tự áp dụng cho cache key, serializer, event schema, token và tác vụ nền.

## 9. Thiết kế rollback theo từng chiến lược

| Chiến lược | Hành động quay lại | Kiểm tra bắt buộc sau khi quay lại |
| --- | --- | --- |
| Recreate | Dừng bản mới và triển khai lại image/config cũ | Bản cũ khởi động được trên schema hiện tại; tính downtime phát sinh lần nữa |
| Rolling Update | Dùng rollout history/undo hoặc triển khai lại revision đã biết | Pod cũ Ready, Service có endpoint đúng, lỗi và latency trở về baseline |
| Blue-Green | Chuyển route hoặc selector về Blue | Blue vẫn khỏe, dữ liệu do Green ghi tương thích với Blue, request đang mở được xử lý |
| Canary | Dừng tăng rollout, đưa traffic/cohort về v1 hoặc 0% v2 | Không còn request mới vào v2; kiểm tra event, cache, DB và side effect đã phát sinh |

Rollback ứng dụng và rollback dữ liệu là hai việc khác nhau. `kubectl rollout undo` chỉ khôi phục Pod template của Deployment; nó không tự đảo migration, xóa record mới, hoàn tác thanh toán, thu hồi email hoặc đảo ngược event đã phát. Trước release, phải phân loại migration nào có thể đảo ngược, migration nào cần forward-fix và dữ liệu nào cần đối soát hoặc thao tác bù.

Một quy trình xử lý khi phát hiện lỗi:

1. Dừng mở rộng traffic hoặc đóng feature flag liên quan.
2. Lưu release ID, thời điểm, log/trace cần thiết, migration version và thông tin event đang tồn.
3. Xác định v1 có thể chạy an toàn với dữ liệu hiện tại không.
4. Khôi phục workload hoặc routing theo kế hoạch đã thử nghiệm.
5. Kiểm tra lại metric ứng dụng, database, cache, queue và nghiệp vụ; xử lý giao dịch hoặc side effect chưa hoàn tất.

Không kết thúc rollback chỉ vì Pod cũ đã Ready. Chỉ coi hệ thống ổn định khi các luồng nghiệp vụ, dữ liệu và tác vụ bất đồng bộ cũng trở lại trạng thái chấp nhận được.

## 10. Bài tập tình huống

Một dịch vụ đặt hàng có 4 replica, phục vụ liên tục. Release v2 thay đổi cách tính phí vận chuyển, thêm giá trị `EXPRESS` vào enum phương thức giao hàng và thay cấu trúc cache giỏ hàng. Client mobile cũ vẫn được hỗ trợ trong ít nhất hai tháng. Cluster hiện có thể cấp thêm tối đa 2 Pod trong giờ cao điểm; team có Gateway hỗ trợ weighted routing và dashboard phân biệt release.

Hãy chọn chiến lược và lập kế hoạch theo các yêu cầu:

1. Nêu downtime có thể chấp nhận và đánh giá Recreate.
2. Tính nhu cầu tài nguyên tạm thời của Rolling Update với `maxSurge: 1` và `maxSurge: 2`; xác định điều kiện khiến rollout bị Pending.
3. Đánh giá Blue-Green khi cần giữ cả hai môi trường và kiểm tra khả năng tương thích dữ liệu khi chuyển ngược.
4. Thiết kế các bước Canary theo cohort hoặc trọng số, cùng metric và ngưỡng dừng.
5. Chứng minh client cũ và phiên bản v1 có thể xử lý dữ liệu do v2 tạo ra.
6. Viết kế hoạch rollback bao gồm ứng dụng, cache, database và event.

Một hướng giải quyết tham khảo là dùng **Canary sau khi hoàn thành công việc tương thích dữ liệu**. Trước hết, mở rộng schema hoặc enum theo cách v1 và client cũ vẫn hoạt động; đổi cache key hoặc duy trì định dạng đọc tương thích; triển khai consumer có thể xử lý event mới. Sau đó đưa một cohort nội bộ hoặc tỷ lệ nhỏ traffic sang v2, quan sát tỷ lệ tính phí đúng, lỗi API, latency và cache error. Chỉ tăng tỷ lệ khi có đủ mẫu và mọi chỉ số trong ngưỡng. Nếu lỗi xuất hiện, đưa traffic về v1, giữ schema tương thích và đối soát các đơn đã được tính phí bằng logic mới.

Canary phù hợp trong tình huống này vì có Gateway và dashboard theo release, đồng thời thay đổi nghiệp vụ có thể được kiểm tra theo nhóm. Rolling Update vẫn có thể phù hợp nếu ưu tiên đơn giản và thay đổi đã được chứng minh tương thích; Blue-Green hữu ích nếu cần kiểm tra toàn bộ môi trường mới trước cutover nhưng tiêu tốn nhiều capacity; Recreate không đáp ứng tốt yêu cầu phục vụ liên tục. Lựa chọn cuối cùng phải dựa trên kết quả kiểm tra tương thích và SLO thực tế.

## 11. Checklist trước khi chốt chiến lược

- [ ] Đã xác định downtime tối đa và nhóm người dùng chịu ảnh hưởng.
- [ ] Đã tính capacity cho giai đoạn phiên bản cũ và mới cùng chạy.
- [ ] Đã xác nhận cơ chế routing thực sự hỗ trợ cách chuyển traffic dự kiến.
- [ ] Đã kiểm tra startup, readiness, liveness và quá trình drain kết nối.
- [ ] Đã có dashboard tách theo version/release và chỉ số nghiệp vụ.
- [ ] Đã đặt ngưỡng dừng, cửa sổ quan sát và người có quyền quyết định.
- [ ] Đã kiểm thử tương thích API, schema, cache, event, job và client cũ.
- [ ] Đã xác định rollback ứng dụng, dữ liệu và side effect bên ngoài.
- [ ] Đã diễn tập quy trình rollback trong môi trường phù hợp.

Hãy chọn chiến lược dựa trên thay đổi, giới hạn tài nguyên, mức downtime, cách kiểm soát traffic và khả năng phục hồi. Recreate tối ưu sự đơn giản và tài nguyên khi có thể chấp nhận dừng dịch vụ; Rolling Update phù hợp với phát hành thường xuyên và tương thích tốt; Blue-Green ưu tiên điểm chuyển rõ cùng khả năng quay lại nhanh; Canary ưu tiên giảm dần mức tiếp xúc với thay đổi chưa chắc chắn. Trong mọi trường hợp, chất lượng health check, quan sát và tương thích dữ liệu mới quyết định liệu lần phát hành có thực sự an toàn hay không.
