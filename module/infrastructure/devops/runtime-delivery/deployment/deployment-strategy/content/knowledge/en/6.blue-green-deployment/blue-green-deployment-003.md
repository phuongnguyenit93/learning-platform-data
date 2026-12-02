# Kiểm chứng môi trường mới trước khi nhận lưu lượng người dùng

Blue-Green là chiến lược triển khai duy trì hai môi trường hoặc hai nhóm workload có khả năng phục vụ cùng một dịch vụ. Môi trường **Blue** đang nhận lưu lượng người dùng; môi trường **Green** được dựng với phiên bản mới và kiểm chứng trước. Khi Green đạt các điều kiện đã định, hệ thống chuyển điểm nhận lưu lượng sang Green. Blue được giữ lại trong một khoảng thời gian để có thể chuyển lưu lượng quay về nếu phát hiện sự cố.

Điểm cốt lõi của Blue-Green là tách **triển khai phiên bản mới** khỏi **thời điểm người dùng bắt đầu sử dụng phiên bản đó**. Nhóm vận hành có thể chuẩn bị, khởi động, kiểm tra cấu hình, chạy smoke test và đánh giá sức khỏe của Green trước khi thực hiện cutover. Cách làm này thường giảm thời gian chuyển đổi và giúp rollback ở tầng routing nhanh hơn, nhưng cần tài nguyên để giữ hai môi trường cùng tồn tại và phải bảo đảm dữ liệu tương thích khi đổi qua lại.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của Blue, Green, router và thời điểm cutover.
2. Thiết kế các bước kiểm chứng Green trước khi cho người dùng nhận traffic.
3. Tạo hai Deployment và các Service tương ứng trên Kubernetes để minh họa Blue-Green.
4. Chuyển routing sang Green, xác minh endpoint và quay lại Blue khi cần.
5. Đánh giá capacity, session, kết nối đang mở, background worker và tương thích dữ liệu.
6. Xây dựng tiêu chí promote, rollback và thời gian giữ môi trường cũ sau cutover.

## 1. Mô hình Blue-Green

### 1.1. Hai môi trường và một điểm nhận lưu lượng

Blue và Green là hai slot triển khai của cùng một dịch vụ:

- **Blue:** phiên bản đang phục vụ production, có thể là `v1`.
- **Green:** môi trường được dựng cho phiên bản sắp phát hành, ví dụ `v2`.
- **Traffic router:** điểm định tuyến request, có thể là Kubernetes Service, Ingress/Gateway, load balancer hoặc cơ chế routing của nền tảng cloud.
- **Cutover:** thao tác đổi đích định tuyến từ Blue sang Green sau khi Green đạt tiêu chí.

```mermaid
flowchart TD
    U[Người dùng] --> R[Router / Load Balancer]
    R --> B[Blue - v1 đang phục vụ]
    R -. sau cutover .-> G[Green - v2 đã kiểm chứng]
    T[Smoke test / Synthetic test] --> P[Preview endpoint]
    P --> G
    M[Metrics và health checks] --> D{Đủ điều kiện promote?}
    D -- Có --> C[Chuyển router sang Green]
    D -- Không --> X[Giữ Blue, sửa hoặc hủy Green]
    C --> G
```

Trước cutover, request production tiếp tục đi tới Blue; Green nhận traffic kiểm thử qua một đường truy cập riêng, chẳng hạn preview Service nội bộ hoặc hostname staging bị giới hạn quyền. Sau cutover, router gửi request mới tới Green. Blue được giữ lại để rollback trong thời gian đã định.

### 1.2. Vì sao cần kiểm chứng Green độc lập?

Một image build thành công hoặc Pod ở trạng thái Ready chưa đủ chứng minh phiên bản mới có thể phục vụ người dùng. Green cần được kiểm tra trong điều kiện gần production nhất có thể:

- Đúng image digest, biến môi trường, secret, config và quyền truy cập.
- Các Pod đã Ready, Service có endpoint và dependency cần thiết có thể truy cập.
- Các luồng nghiệp vụ quan trọng hoạt động qua đúng đường mạng và cấu hình production.
- Migration và hợp đồng dữ liệu tương thích với Blue trong giai đoạn hai phiên bản có thể cùng tồn tại.
- Tài nguyên, connection pool, cache warm-up và khả năng chịu tải đủ cho traffic dự kiến.
- Log, metrics, trace và alert ghi nhận được phiên bản Green riêng biệt.

Preview endpoint phải được bảo vệ. Nếu Green chưa được duyệt nhận traffic công khai, không để một Ingress hoặc load balancer vô tình đưa người dùng production vào Green trong lúc kiểm thử.

### 1.3. Luồng triển khai điển hình

1. Blue đang phục vụ traffic production.
2. Dựng Green với phiên bản mới, cấu hình và capacity đã xác định.
3. Chờ Green khởi động và đạt readiness; kiểm tra Service endpoint.
4. Chạy smoke test, synthetic test, kiểm thử tích hợp và kiểm tra nghiệp vụ trên preview route.
5. Theo dõi metrics, logs, traces, tài nguyên và dependency trong thời gian quan sát đã định.
6. Nếu đạt tiêu chí, được phê duyệt thì chuyển traffic production sang Green.
7. Tiếp tục theo dõi sau cutover; giữ Blue đủ lâu để rollback.
8. Khi hết thời gian rollback và dữ liệu đã được xác minh, thu hồi Blue theo kế hoạch.

## 2. Kiểm chứng Green trước cutover

### 2.1. Kiểm tra artifact và cấu hình

Trước khi kiểm tra chức năng, xác nhận Green đang chạy đúng thứ sẽ được phát hành:

- Image digest hoặc artifact ID khớp với bản đã build, scan và phê duyệt.
- ConfigMap, Secret, feature flag và biến môi trường đúng môi trường production.
- ServiceAccount, RBAC, network policy và quyền truy cập được giới hạn phù hợp.
- Kết nối tới database, queue, cache, object storage và API bên ngoài dùng đúng endpoint.
- Phiên bản schema, migration và hợp đồng API được kiểm tra.
- Resource requests/limits và số replica đủ để nhận tải dự kiến.

Không chỉ kiểm tra tag image. Tag có thể bị thay đổi; dùng digest bất biến hoặc cơ chế xác minh artifact của tổ chức để bảo đảm Green đã kiểm chứng chính là Green được promote.

### 2.2. Kiểm tra sức khỏe của Pod và Service

Các probe trong Kubernetes có vai trò khác nhau:

- **Startup probe:** cho ứng dụng thời gian khởi động và hoàn tất khởi tạo.
- **Readiness probe:** xác định Pod có thể nhận request qua Service hay chưa.
- **Liveness probe:** phát hiện tiến trình bị kẹt cần restart.

Sau khi Pod Ready, kiểm tra Service của Green có endpoint tương ứng. Nếu Pod Ready nhưng selector Service sai, Green có thể không nhận được request preview. Ngược lại, selector quá rộng có thể chọn nhầm Pod Blue và làm kết quả kiểm chứng không chính xác.

Readiness chỉ là một tín hiệu. Cần chạy request thực tế qua preview Service hoặc preview route, xác minh status code, response body, quyền truy cập, dependency và các luồng nghiệp vụ quan trọng.

### 2.3. Smoke test và synthetic test

Smoke test nên ngắn, ổn định và tập trung vào các luồng thiết yếu. Với `orders-api`, có thể kiểm tra:

1. Health endpoint trả kết quả đúng.
2. Đọc thông tin đơn hàng thử nghiệm thành công.
3. Tạo hoặc cập nhật một bản ghi thử nghiệm theo cách có thể dọn dẹp an toàn.
4. Tích hợp với database và queue hoạt động đúng.
5. Quyền truy cập, xác thực và phân quyền không bị thay đổi ngoài dự kiến.
6. Các response quan trọng tương thích với client hiện tại.

Synthetic test có thể chạy lặp theo lịch trong thời gian Green chờ cutover để phát hiện lỗi trễ. Không dùng dữ liệu khách hàng thật hoặc tạo giao dịch không thể hoàn tác chỉ để kiểm tra; chuẩn bị tenant, tài khoản và dữ liệu thử nghiệm riêng.

### 2.4. Kiểm tra tải và warm-up

Green có thể đạt readiness nhưng chưa sẵn sàng nhận traffic production ở mức cao. Trước cutover, đánh giá:

- Số replica và khả năng scale trong thời gian tải tăng.
- CPU, memory, throttling, connection pool và giới hạn file descriptor.
- Thời gian phản hồi p95/p99, tỷ lệ lỗi và timeout.
- Cache đã warm-up hay sẽ gây tải đột biến lên database khi traffic chuyển sang.
- Database, queue và API bên ngoài có đủ capacity cho cả Blue và Green cùng tồn tại.
- Các job nền có thể chạy trùng giữa hai môi trường hay không.

Nếu Green dùng cache rỗng, request đầu tiên sau cutover có thể làm database tăng tải. Có thể warm-up bằng request kiểm thử hoặc prefetch dữ liệu an toàn, nhưng phải kiểm soát để không tạo side effect nghiệp vụ.

### 2.5. Kiểm tra observability và so sánh phiên bản

Gắn nhãn version/slot vào metrics, logs và traces để phân biệt Blue với Green. Trước cutover, xác nhận dashboard có thể trả lời:

- Green có bao nhiêu Pod Ready và endpoint khỏe?
- Tỷ lệ lỗi và độ trễ của Green so với Blue như thế nào?
- Green có restart, OOM, Pending hoặc lỗi dependency không?
- Tải database, queue và cache có tăng bất thường do Green không?
- Có đủ request và thời gian quan sát để tin vào kết quả không?

Không kết luận Green khỏe chỉ vì dashboard không có alert. Nếu telemetry chưa được cấu hình, không có request kiểm thử hoặc metrics bị mất, đó là thiếu bằng chứng và cần khắc phục trước khi promote.

## 3. Chuyển lưu lượng (cutover)

### 3.1. Những gì thay đổi khi cutover?

Cutover thay đổi nơi request mới được định tuyến. Với Kubernetes Service, cách đơn giản là đổi selector từ nhãn Blue sang nhãn Green. Với cloud load balancer hoặc Gateway, thao tác có thể là đổi target group, backend pool, route hoặc cấu hình listener.

Một thay đổi selector không làm mọi kết nối đang mở lập tức chuyển sang Green. Kết nối TCP keep-alive, WebSocket, gRPC stream hoặc session đang xử lý có thể tiếp tục gắn với backend cũ cho tới khi kết thúc hoặc bị drain. Các controller và proxy cũng cần thời gian nhận cấu hình mới. Do đó cần có kế hoạch connection draining, graceful shutdown và xác minh traffic thực tế sau cutover.

### 3.2. Cutover cần có điểm quyết định rõ ràng

Trước khi chuyển traffic, xác nhận:

- Green đã vượt qua toàn bộ gate đã định nghĩa.
- Đúng Green version/digest được kiểm chứng.
- Capacity của Green đủ nhận tải production; autoscaling và quota hoạt động.
- Database và các dependency chịu được trạng thái hai môi trường cùng hoạt động.
- Người chịu trách nhiệm cutover đang trực và có quyền thực hiện.
- Có lệnh/ thao tác quay về Blue, Blue vẫn khỏe và dữ liệu tương thích.
- Có dashboard, alert và khoảng quan sát sau cutover.

Nếu một điều kiện bắt buộc chưa đạt, giữ traffic trên Blue. Cutover là thao tác có tác động lớn; cần thực hiện theo Change ID, phạm vi và thời gian đã được duyệt.

### 3.3. Chuyển toàn bộ traffic hay chia tỷ lệ?

Blue-Green cổ điển thường chuyển gần như toàn bộ traffic từ Blue sang Green tại một thời điểm. Nếu muốn chuyển 5%, 25% rồi 100%, đó là dạng progressive delivery/weighted routing kết hợp với hai slot; cần router hỗ trợ tỷ lệ và bộ điều khiển/qui trình đánh giá. Kubernetes Service tiêu chuẩn không cung cấp tỷ lệ phần trăm request giữa hai selector.

Không chia tỷ lệ bằng cách chỉ tạo số Pod Blue và Green theo tỷ lệ mong muốn. Request không nhất thiết phân phối đều theo Pod vì connection reuse, session affinity, tải xử lý khác nhau và đặc tính của proxy. Nếu cần traffic weighting, cấu hình tại Ingress/Gateway, service mesh hoặc load balancer có hỗ trợ.

## 4. Triển khai Blue-Green trên Kubernetes

Ví dụ sau dùng hai Deployment riêng và hai Service:

- `orders-blue`: phiên bản hiện đang phục vụ.
- `orders-green`: phiên bản mới cần kiểm chứng.
- `orders-api`: Service production, ban đầu chọn Blue.
- `orders-preview`: Service nội bộ để kiểm tra Green trước cutover.

### 4.1. Deployment Blue và Green

Manifest rút gọn:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-blue
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: orders-api
      slot: blue
  template:
    metadata:
      labels:
        app: orders-api
        slot: blue
        version: "2.3.0"
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:2.3.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-green
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: orders-api
      slot: green
  template:
    metadata:
      labels:
        app: orders-api
        slot: green
        version: "2.4.0"
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:2.4.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
```

Các giá trị image và version là ví dụ. Thay bằng digest hoặc artifact đã được phê duyệt. Hai Deployment cần selector không chồng lấn; nếu selector trùng nhau, controller có thể quản lý nhầm Pod và làm hành vi rollout khó dự đoán.

### 4.2. Service production và preview

Service production ban đầu trỏ tới Blue:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: production
spec:
  selector:
    app: orders-api
    slot: blue
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: orders-preview
  namespace: production
spec:
  type: ClusterIP
  selector:
    app: orders-api
    slot: green
  ports:
    - name: http
      port: 80
      targetPort: http
```

`orders-preview` là ClusterIP nên chỉ có thể truy cập trong cluster hoặc qua một đường truy cập nội bộ được thiết kế riêng. Không tạo public Ingress cho preview nếu chưa có kiểm soát truy cập. Service production tiếp tục chọn Blue trong suốt quá trình dựng và kiểm chứng Green.

### 4.3. Triển khai và kiểm tra Green

Áp dụng Deployment Green và theo dõi trạng thái:

```bash
kubectl -n production apply -f orders-green.yaml
kubectl -n production rollout status deployment/orders-green --timeout=300s
kubectl -n production get pods -l app=orders-api,slot=green -o wide
kubectl -n production get endpointslice -l kubernetes.io/service-name=orders-preview
```

Chạy smoke test từ một Pod kiểm thử nội bộ hoặc runner có quyền truy cập cluster tới `orders-preview`. Ví dụ request health:

```bash
curl -fsS http://orders-preview/ready
```

Sau đó chạy các test nghiệp vụ, tích hợp, kiểm tra auth, metrics và tải. Xác minh endpoint của preview chỉ chứa Pod Green. Đừng kiểm thử qua `orders-api` ở giai đoạn này vì Service đó vẫn đang phục vụ Blue.

### 4.4. Cutover sang Green

Khi các gate đạt và được phê duyệt, đổi selector của Service production:

```bash
kubectl -n production patch service orders-api --type merge -p '{"spec":{"selector":{"app":"orders-api","slot":"green"}}}'
```

Kiểm tra EndpointSlice của Service production và thực hiện smoke test qua hostname production:

```bash
kubectl -n production get endpointslice -l kubernetes.io/service-name=orders-api
kubectl -n production describe service orders-api
```

Theo dõi metrics, logs và traces để xác nhận request mới đi tới Green. EndpointSlice phản ánh backend được chọn nhưng không tự chứng minh tất cả kết nối hoặc cache của proxy đã chuyển; cần kiểm tra ở tầng load balancer/ingress và ứng dụng.

### 4.5. Rollback về Blue

Nếu Green có regression và Blue vẫn tương thích với trạng thái dữ liệu hiện tại, đổi selector về Blue:

```bash
kubectl -n production patch service orders-api --type merge -p '{"spec":{"selector":{"app":"orders-api","slot":"blue"}}}'
kubectl -n production get endpointslice -l kubernetes.io/service-name=orders-api
```

Sau đó xác minh traffic, smoke test và metrics trên Blue. Đừng xóa Green ngay nếu cần giữ log, dữ liệu chẩn đoán hoặc phục vụ điều tra. Nếu Blue không tương thích với dữ liệu Green đã ghi, đổi selector có thể làm dịch vụ lỗi; cần kế hoạch forward-fix hoặc phục hồi dữ liệu.

## 5. Quản lý tài nguyên và hai môi trường song song

### 5.1. Ước lượng capacity

Blue-Green thường cần đủ tài nguyên cho hai môi trường cùng hoạt động. Nếu mỗi môi trường có 4 Pod, mỗi Pod request 500m CPU và 1 GiB memory, tổng resource request của hai slot xấp xỉ:

\[
CPU = 4 \times 0.5 \times 2 = 4\ \text{vCPU}
\]

\[
Memory = 4 \times 1 \times 2 = 8\ \text{GiB}
\]

Đây là tổng request cho workload minh họa, chưa tính system overhead, sidecar, daemon, surge khi cập nhật Green, cache warm-up và headroom cho tải đỉnh. Nếu cluster không đủ capacity, Green có thể Pending và không thể kiểm chứng trước cutover.

### 5.2. Không chỉ tính tài nguyên của Pod

Hai môi trường có thể cùng tạo tải lên:

- Database connection và query.
- Queue consumer, scheduled job hoặc cron task.
- Cache, object storage và API bên ngoài.
- License, quota hoặc giới hạn số phiên kết nối của nhà cung cấp.
- Hệ thống log, trace và metrics.

Nếu Blue và Green cùng chạy worker đọc một queue, chúng có thể xử lý message đồng thời. Nếu cả hai cùng chạy CronJob hoặc scheduler, một tác vụ có thể được thực hiện hai lần. Hãy tách worker khỏi web workload, tắt scheduler ở slot chưa active, dùng leader election hoặc cơ chế idempotency/locking phù hợp.

### 5.3. Khi không đủ tài nguyên cho hai môi trường

Các lựa chọn gồm:

- Tạm tăng node pool hoặc quota trong thời gian phát hành.
- Giảm replica Green trong giai đoạn kiểm chứng, nhưng phải chứng minh có thể scale lên trước cutover.
- Dùng cluster hoặc node pool riêng cho Green nếu có khả năng định tuyến và dữ liệu phù hợp.
- Chọn Rolling Update nếu ứng dụng tương thích hai phiên bản và không cần hai môi trường độc lập.

Không giảm Green xuống một Pod rồi cutover toàn bộ traffic mà không xác minh capacity và autoscaling. Một môi trường kiểm thử nhỏ có thể hoạt động tốt dưới tải thấp nhưng quá tải ngay khi nhận production traffic.

## 6. Dữ liệu và trạng thái dùng chung

### 6.1. Hai phiên bản có thể cùng truy cập một database

Nhiều triển khai Blue-Green dùng chung database để tránh sao chép và đồng bộ dữ liệu. Khi đó Blue và Green cùng tồn tại trong giai đoạn chuẩn bị/cutover. Database phải hỗ trợ hợp đồng schema mà cả hai phiên bản có thể sử dụng.

Ví dụ, nếu Green đổi tên cột `customer_name` thành `display_name` và xóa ngay cột cũ, Blue có thể lỗi khi tiếp tục chạy hoặc khi rollback. Hãy dùng lộ trình **expand → migrate → contract**:

1. **Expand:** thêm cột hoặc cấu trúc mới mà Blue vẫn hoạt động được.
2. **Migrate:** triển khai Green có khả năng đọc/ghi theo hợp đồng tương thích; backfill và đối soát dữ liệu.
3. **Contract:** chỉ xóa cấu trúc cũ khi Blue không còn là lựa chọn rollback và mọi consumer đã chuyển xong.

Nếu Green đã ghi dữ liệu theo định dạng mà Blue không hiểu, rollback routing về Blue có thể thất bại dù Service selector thay đổi thành công. Phải kiểm tra tương thích dữ liệu trước cutover và trong thời gian giữ Blue.

### 6.2. Database riêng cho Blue và Green

Một số hệ thống dùng database riêng hoặc bản sao dữ liệu cho từng môi trường. Cách này tạo mức cô lập cao hơn nhưng phát sinh vấn đề đồng bộ:

- Dữ liệu mới ghi ở Blue trong lúc Green được dựng có được đồng bộ sang Green không?
- Khi cutover, có mất hoặc trùng giao dịch không?
- Khi rollback, các ghi nhận phát sinh ở Green được đưa về Blue thế nào?
- Replication lag có đủ thấp và được kiểm tra trước khi chuyển không?

Nếu không có chiến lược đồng bộ và chuyển quyền ghi rõ ràng, hai database riêng có thể tạo hai nguồn dữ liệu khác nhau. Không coi việc clone database trước phát hành là đủ để bảo đảm rollback.

### 6.3. Session, cache và file

Kiểm tra các trạng thái ngoài database:

- Session lưu trong memory của Pod Blue sẽ không tự xuất hiện trong Green.
- Cache có thể khác nhau giữa hai slot; warm-up không nên tạo side effect.
- File upload hoặc file tạm trên local disk có thể không tồn tại ở Green.
- Token, cookie và session format cần tương thích qua thời điểm cutover.
- WebSocket, gRPC stream và kết nối lâu dài cần drain hoặc cho phép reconnect an toàn.

Ứng dụng stateless với session/cache dùng chung hoặc lưu ngoài Pod thường dễ chuyển Blue-Green hơn. Nếu state gắn với instance, cần kế hoạch chuyển trạng thái hoặc chấp nhận reconnect.

## 7. Rollback và thời gian giữ Blue

### 7.1. Vì sao rollback Blue-Green có thể nhanh?

Nếu Blue vẫn hoạt động, cấu hình và dữ liệu còn tương thích, rollback thường chỉ cần đổi routing về Blue. Không cần build lại image hoặc khởi động toàn bộ workload cũ vì nó đã được giữ sẵn. Tuy nhiên, thời gian thực tế còn phụ thuộc vào propagation của router, connection draining, session, cache và kiểm tra sau khi đổi.

Rollback nhanh ở tầng routing không đồng nghĩa mọi trạng thái hệ thống quay ngược. Các request đã xử lý ở Green, message đã gửi, email đã phát, giao dịch đã ghi hoặc side effect tới dịch vụ ngoài vẫn tồn tại.

### 7.2. Xác định điều kiện rollback

Trước cutover, xác định các điều kiện dừng có thể đo, ví dụ:

- Tỷ lệ 5xx hoặc timeout vượt ngưỡng đã duyệt.
- p95/p99 latency tăng vượt mức chấp nhận.
- Tỷ lệ giao dịch thành công hoặc KPI nghiệp vụ giảm.
- Green restart/OOM, mất readiness hoặc lỗi dependency.
- Database connection, replication lag hoặc queue backlog vượt giới hạn.
- Lỗi bảo mật, phân quyền hoặc rò rỉ dữ liệu.

Các ngưỡng cần so sánh với baseline Blue và SLO thực tế; không sử dụng một con số chung cho mọi dịch vụ. Nếu telemetry không đủ để kết luận, giữ trạng thái an toàn, tạm dừng promote và điều tra.

### 7.3. Giữ Blue bao lâu?

Không xóa Blue ngay sau khi traffic chuyển sang Green. Khoảng giữ Blue phải đủ để:

- Quan sát các chu kỳ tải quan trọng và batch job liên quan.
- Xác minh giao dịch, dữ liệu, queue và KPI nghiệp vụ.
- Phát hiện lỗi trễ chỉ xuất hiện dưới tải hoặc theo thời gian.
- Đưa ra quyết định rollback trong thời gian đã cam kết.

Thời gian giữ có thể là vài giờ hoặc vài ngày tùy hệ thống, nhưng cần dựa trên rủi ro và chi phí tài nguyên. Khi hết thời hạn, chủ dịch vụ xác nhận không còn cần rollback nhanh, dữ liệu đã ổn định và có bản backup/restore hoặc phương án phục hồi phù hợp trước khi thu hồi Blue.

## 8. Tình huống vận hành

### Tình huống A — API có yêu cầu cutover rõ ràng

API `orders` đang chạy Blue `v1`. Green `v2` đã được dựng với cùng số replica. Nhóm muốn kiểm tra endpoint, quyền truy cập và luồng tạo đơn trước khi chuyển traffic production.

**Cách xử lý:** tạo preview Service nội bộ, chạy smoke test với dữ liệu thử nghiệm, xác minh metrics và schema tương thích. Sau khi đạt gate, phê duyệt cutover, đổi selector của Service production sang Green, kiểm tra EndpointSlice và smoke test qua hostname production. Giữ Blue để rollback trong thời gian quan sát.

### Tình huống B — Green Ready nhưng không có endpoint

Pod Green đều Ready, nhưng `orders-preview` không có EndpointSlice.

**Cách xử lý:** kiểm tra selector của Service, label trên Pod, namespace và port/targetPort. Không cutover cho tới khi preview Service chọn đúng Pod Green. Readiness của Pod không sửa được selector sai.

### Tình huống C — Green vượt smoke test nhưng quá tải sau cutover

Green có 1 replica trong giai đoạn test và mọi request mẫu đều thành công. Sau cutover, traffic tăng khiến latency cao và Pod OOM.

**Cách xử lý:** kiểm tra capacity và autoscaling trước cutover; nếu regression vượt ngưỡng, chuyển traffic về Blue khi dữ liệu tương thích. Sau đó tăng replica/resource, chạy load test và kiểm chứng lại Green trước lần promote tiếp theo.

### Tình huống D — Rollback làm phiên bản cũ lỗi schema

Green chạy migration xóa cột mà Blue vẫn sử dụng. Sau cutover, phát hiện lỗi và đổi Service về Blue.

**Cách xử lý:** routing có thể đổi lại nhưng Blue không đọc được schema mới. Cần forward-fix hoặc phục hồi dữ liệu/schema theo runbook. Bài học là kiểm tra tương thích ngược và không thực hiện contract migration khi Blue còn là phương án rollback.

### Tình huống E — Hai slot cùng xử lý background job

Blue và Green đều có CronJob gửi thông báo định kỳ. Khi dựng Green, cả hai slot cùng gửi thông báo cho một khách hàng.

**Cách xử lý:** tách worker/scheduler khỏi web Deployment hoặc bảo đảm chỉ slot active được phép chạy job. Dùng leader election, lease hoặc khóa phân tán phù hợp và thiết kế job idempotent để tránh gửi trùng khi chuyển slot.

## 9. Runbook Blue-Green mẫu

| Giai đoạn | Thao tác | Điều kiện hoàn tất |
| --- | --- | --- |
| Chuẩn bị | Xác nhận Change ID, image digest, capacity, schema và kế hoạch rollback | Artifact và kế hoạch được duyệt |
| Dựng Green | Tạo Deployment/instance mới, config và preview route | Green đủ replica, Ready |
| Kiểm chứng | Smoke test, integration test, load check, auth, metrics | Mọi gate bắt buộc đạt |
| Quyết định | Người chịu trách nhiệm xem bằng chứng và cho phép cutover | Có quyết định promote rõ ràng |
| Cutover | Đổi selector/target group/Gateway route sang Green | Request mới được định tuyến tới Green |
| Theo dõi | Quan sát lỗi, latency, KPI, dependency và traffic | Ổn định qua thời gian quan sát |
| Rollback nếu cần | Đổi route về Blue, xác minh dữ liệu và traffic | Blue phục vụ ổn định hoặc có phương án phục hồi khác |
| Kết thúc | Giữ Blue đủ lâu rồi thu hồi theo kế hoạch | Không còn yêu cầu rollback nhanh; hồ sơ được lưu |

Mẫu quyết định trước cutover:

```text
Change ID:
Service / environment:
Blue version + digest:
Green version + digest:
Green replica Ready:
Preview smoke test:
Integration / security checks:
Database and schema compatibility:
Capacity and dependency headroom:
Rollback route and owner:
Observation window:
Approver / decision time:
Decision: PROMOTE / HOLD
```

## 10. Checklist trước, trong và sau cutover

### Trước khi dựng Green

- [ ] Xác nhận Blue đang khỏe và có đủ metrics baseline.
- [ ] Xác định đúng image digest, cấu hình, secret và quyền truy cập của Green.
- [ ] Kiểm tra capacity cho hai môi trường và dependency dùng chung.
- [ ] Đánh giá migration, schema, session, cache, file và background job.
- [ ] Có preview route được bảo vệ và không nhận traffic production ngoài ý muốn.

### Trước cutover

- [ ] Green đủ replica Ready và preview Service có đúng endpoint.
- [ ] Smoke test, integration test, security check và load/warm-up đạt.
- [ ] Metrics/logs/traces phân biệt được Blue và Green.
- [ ] Database và side effect tương thích với khả năng quay lại Blue.
- [ ] Người trực, người phê duyệt và thao tác rollback đã sẵn sàng.

### Sau cutover

- [ ] Service/router trỏ đúng Green; request production mới tới phiên bản mong muốn.
- [ ] Connection draining và session hoạt động đúng.
- [ ] 5xx, timeout, latency, tài nguyên, dependency và KPI nằm trong ngưỡng.
- [ ] Blue vẫn sẵn sàng trong thời hạn rollback đã thống nhất.
- [ ] Ghi nhận thời gian cutover, digest, kết quả kiểm chứng và quyết định cuối.

### Trước khi xóa Blue

- [ ] Hết thời hạn rollback nhanh và chủ dịch vụ chấp nhận kết quả.
- [ ] Dữ liệu, queue, batch job và side effect đã được đối soát.
- [ ] Có backup/restore hoặc phương án phục hồi còn hiệu lực.
- [ ] Không còn traffic, kết nối hoặc workload phụ thuộc Blue.
- [ ] Thu hồi Blue theo change record và lưu bằng chứng.

## 11. Bài tập thực hành

### Bài tập 1 — Thiết kế preview path

Một dịch vụ có Blue `v1` đang phục vụ qua `orders-api`. Hãy thiết kế cách kiểm thử Green `v2` trước cutover sao cho người dùng production không truy cập nhầm Green.

**Gợi ý:** tạo Service riêng như `orders-preview` chỉ chọn label Green, giữ Service production chọn Blue, giới hạn preview route trong cluster hoặc yêu cầu xác thực. Xác minh EndpointSlice của cả hai Service trước khi chạy test.

### Bài tập 2 — Đánh giá capacity

Blue có 6 Pod, Green cần 6 Pod. Mỗi Pod request 750m CPU và 1.5 GiB memory. Tính tổng request của hai slot khi cùng hoạt động. Nếu cluster chỉ còn 6 vCPU và 12 GiB memory trống, còn cần tính thêm những gì trước khi dựng Green?

**Gợi ý:** workload request tổng cộng 9 vCPU và 18 GiB memory cho 12 Pod, chưa kể system/sidecar, surge, headroom và dependency. Capacity hiện có không đủ theo request giả định; cần tăng capacity hoặc chọn chiến lược khác.

### Bài tập 3 — Quyết định cutover

Green Ready và smoke test đạt, nhưng p95 latency cao hơn Blue 40% trong preview load test. Người phát hành muốn cutover vì cửa sổ sắp kết thúc. Bạn quyết định thế nào?

**Gợi ý:** chưa promote khi regression vượt tiêu chí đã duyệt. Giữ Blue, kiểm tra nguyên nhân, điều chỉnh Green hoặc lập lịch lại. Cửa sổ kết thúc không thay thế gate về hiệu năng và rủi ro.

### Bài tập 4 — Rollback sau migration

Green đã nhận traffic 15 phút và ghi dữ liệu theo schema mới. Blue còn chạy nhưng không đọc được một trường mới. Nếu chuyển routing về Blue, rủi ro là gì và cần chuẩn bị gì trước lần phát hành sau?

**Gợi ý:** Blue có thể lỗi khi đọc dữ liệu Green ghi. Cần expand-contract, bảo đảm phiên bản cũ đọc được schema trung gian, kiểm tra backfill và có forward-fix/restore plan trước cutover.

### Bài tập 5 — Background job chạy trùng

Blue và Green cùng có scheduler gửi email định kỳ. Hãy đề xuất cách ngăn gửi trùng trong thời gian hai slot cùng tồn tại.

**Gợi ý:** tách scheduler khỏi web workload, chỉ bật scheduler ở slot active hoặc dùng leader election/lease. Thiết kế job idempotent và ghi nhận trạng thái xử lý để phục hồi khi chuyển slot.

## Ghi nhớ

- Blue đang phục vụ; Green được dựng và kiểm chứng trước khi nhận traffic production.
- Preview route giúp kiểm tra Green độc lập; cần bảo vệ để người dùng không truy cập nhầm trước cutover.
- Cutover thay đích routing cho request mới; kết nối đang mở và proxy propagation có thể cần thời gian drain.
- Blue-Green cần capacity cho hai môi trường và cả dependency dùng chung.
- Hai phiên bản có thể cùng truy cập dữ liệu; schema, session, cache, file và background job phải được đánh giá.
- Rollback thường nhanh ở tầng routing nếu Blue còn khỏe và tương thích với dữ liệu hiện tại; đổi selector không tự hoàn tác side effect.
- Giữ Blue trong thời gian quan sát và rollback đã định; chỉ thu hồi sau khi dữ liệu, traffic và kết quả phát hành được xác minh.
