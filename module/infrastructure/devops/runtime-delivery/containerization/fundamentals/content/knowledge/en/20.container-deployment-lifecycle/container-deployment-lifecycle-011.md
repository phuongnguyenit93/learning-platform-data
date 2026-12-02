# Khái niệm blue-green hoặc rolling và vai trò của proxy hoặc orchestrator

Blue-green deployment và rolling deployment là hai chiến lược cập nhật ứng dụng nhằm giảm gián đoạn khi đưa phiên bản mới vào vận hành. Blue-green duy trì hai môi trường có khả năng phục vụ tương đương: môi trường đang nhận traffic và môi trường mới được chuẩn bị song song. Khi phiên bản mới đã sẵn sàng, hệ thống chuyển traffic sang môi trường đó. Rolling deployment cập nhật từng nhóm replica theo từng đợt, giữ một phần phiên bản cũ tiếp tục phục vụ trong khi phiên bản mới được khởi chạy và kiểm tra.

Proxy hoặc load balancer thường đứng trước ứng dụng để định tuyến request tới các instance phù hợp, quản lý kết nối và ngừng gửi traffic tới instance cần rút khỏi dịch vụ. Orchestrator quản lý trạng thái mong muốn của workload, tạo hoặc thay thế replica, kiểm tra readiness và điều phối tốc độ rollout. Proxy và orchestrator có thể phối hợp: orchestrator tạo endpoint mới, readiness xác nhận endpoint dùng được, còn proxy hoặc service routing đưa traffic tới endpoint đó.

Không có chiến lược nào tự bảo đảm zero downtime. Kết quả phụ thuộc khả năng tương thích của ứng dụng và database, readiness check, xử lý session, connection draining, dung lượng dự phòng, cấu hình proxy, hành vi của client và cách rollback. Trong chương **Vòng đời triển khai và cập nhật ứng dụng an toàn**, người học cần hiểu các cơ chế này để chọn cách phát hành phù hợp, kiểm chứng phiên bản đang chạy và giảm rủi ro khi cập nhật.

Nội dung thuộc module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, nơi người học thực hành đóng gói, phân phối và chạy image, quản lý network, storage, tài nguyên, bảo mật và vòng đời triển khai.

## 1. Vì sao cần chiến lược triển khai?

Nếu dừng toàn bộ phiên bản cũ rồi mới khởi động phiên bản mới, dịch vụ có thể ngừng phục vụ trong khoảng thời gian:

1. Dừng tiến trình hoặc container cũ.
2. Tạo container mới và khởi tạo ứng dụng.
3. Kết nối database, cache và dependency.
4. Nạp cấu hình, warm up cache hoặc biên dịch JIT.
5. Xác nhận ứng dụng sẵn sàng nhận request.

Với ứng dụng có người dùng liên tục, khoảng gián đoạn này có thể gây lỗi request, mất kết nối hoặc ảnh hưởng giao dịch đang xử lý. Chiến lược triển khai giúp tổ chức việc thay phiên bản để giảm khoảng trống phục vụ và tạo điểm kiểm soát trước khi chuyển toàn bộ traffic.

Một chiến lược triển khai cần trả lời:

- Phiên bản mới được khởi chạy ở đâu và khi nào?
- Phiên bản cũ tiếp tục phục vụ trong bao lâu?
- Điều kiện nào chứng minh phiên bản mới đã sẵn sàng?
- Ai hoặc thành phần nào chuyển traffic?
- Làm sao ngừng nhận request mới nhưng để request đang chạy hoàn tất?
- Khi có lỗi, có thể quay lại phiên bản trước bằng cách nào?
- Database, message schema và dữ liệu có tương thích giữa hai phiên bản không?
- Có đủ CPU, memory, connection và capacity để chạy đồng thời hai phiên bản không?

## 2. Blue-green deployment là gì?

Blue-green deployment duy trì hai môi trường triển khai có cấu hình tương đương:

- **Blue:** phiên bản hiện đang nhận traffic.
- **Green:** phiên bản mới được triển khai và kiểm tra trước khi nhận traffic.

Trong một thời điểm, một môi trường thường nhận phần lớn hoặc toàn bộ traffic production. Khi Green đã sẵn sàng, proxy, load balancer, router hoặc cơ chế điều phối traffic chuyển request sang Green. Blue được giữ lại trong một khoảng thời gian để có thể rollback nhanh nếu phát hiện vấn đề.

~~~text
                    Client
                       |
                       v
                Proxy / Load balancer
                       |
             traffic đang trỏ tới Blue
                       |
          +------------+------------+
          |                         |
          v                         v
      Blue v1                    Green v2
      phục vụ                    triển khai,
      production                 kiểm thử

Sau khi Green đạt readiness:

                    Client
                       |
                       v
                Proxy / Load balancer
                       |
             traffic chuyển sang Green
                       |
          +------------+------------+
          |                         |
          v                         v
      Blue v1                    Green v2
      giữ lại để                 phục vụ
      rollback                   production
~~~

### 2.1. Quy trình blue-green

1. Blue đang phục vụ traffic production.
2. Triển khai Green với image digest và cấu hình đã phê duyệt.
3. Chạy smoke test, readiness check và kiểm tra dependency trên Green.
4. Kiểm tra tương thích database, session, queue và dữ liệu.
5. Cập nhật proxy hoặc routing để chuyển traffic sang Green.
6. Theo dõi error rate, latency, saturation và log sau chuyển đổi.
7. Nếu ổn định, giữ Green làm phiên bản chính và đưa Blue vào trạng thái chờ hoặc xóa theo retention.
8. Nếu có lỗi, chuyển traffic về Blue khi trạng thái dữ liệu cho phép.

### 2.2. Điểm mạnh

- Có thể kiểm tra phiên bản mới trước khi đưa người dùng production vào.
- Chuyển traffic nhanh nếu routing được chuẩn bị tốt.
- Rollback ở tầng traffic thường đơn giản: đổi upstream hoặc selector về môi trường cũ.
- Hai môi trường có thể được kiểm tra độc lập.
- Có thể giảm thời gian gián đoạn khi chuyển phiên bản.

### 2.3. Hạn chế

- Cần capacity đủ để chạy đồng thời hai môi trường, đôi khi gần gấp đôi tài nguyên ứng dụng.
- Hai môi trường phải tương thích với database, cache, queue và hệ thống dùng chung.
- Chuyển traffic không tự di chuyển session hoặc request đang chạy.
- Nếu cả hai môi trường dùng chung database, thay đổi schema phải tương thích ngược và xuôi trong giai đoạn chuyển đổi.
- Cấu hình proxy, DNS hoặc selector sai có thể chuyển traffic tới môi trường chưa sẵn sàng.
- Blue không phải bản sao an toàn nếu dữ liệu đã bị Green thay đổi theo cách phiên bản cũ không hiểu.

### 2.4. Blue-green không có nghĩa phải nhân đôi mọi thành phần

Hai môi trường ứng dụng có thể dùng chung database, message broker hoặc object storage. Tuy nhiên, dùng chung làm tăng yêu cầu tương thích và cô lập dữ liệu. Nếu Green chạy migration phá vỡ schema cũ, Blue có thể không còn hoạt động sau khi chuyển traffic trở lại.

Nếu cần database độc lập để kiểm thử, phải có dữ liệu phù hợp và quy trình đồng bộ riêng. Không nên sao chép dữ liệu production nhạy cảm sang môi trường thử nghiệm mà thiếu kiểm soát truy cập và masking.

## 3. Rolling deployment là gì?

Rolling deployment cập nhật các replica theo từng nhóm nhỏ. Thay vì dừng tất cả phiên bản cũ cùng lúc, hệ thống lần lượt tạo replica mới, chờ replica đó sẵn sàng, đưa nó vào phục vụ rồi mới thay nhóm tiếp theo.

~~~text
Ban đầu:
  [v1] [v1] [v1] [v1]     tất cả replica chạy phiên bản cũ

Đợt 1:
  [v2] [v1] [v1] [v1]     một replica mới đã sẵn sàng

Đợt 2:
  [v2] [v2] [v1] [v1]     tiếp tục thay một nhóm

Đợt 3:
  [v2] [v2] [v2] [v1]

Hoàn tất:
  [v2] [v2] [v2] [v2]     tất cả replica dùng phiên bản mới
~~~

Trong rolling update, có thể tồn tại đồng thời nhiều phiên bản ứng dụng trong cùng một service. Vì vậy, phiên bản mới và cũ phải tương thích với nhau trong thời gian chuyển tiếp.

### 3.1. Quy trình rolling

1. Xác định số replica hiện tại và mức capacity tối thiểu cần duy trì.
2. Tạo một hoặc một nhóm replica mới với image digest mới.
3. Chờ readiness probe thành công.
4. Thêm endpoint mới vào routing và ngừng cấp traffic cho replica cũ cần thay.
5. Chờ request đang xử lý trên replica cũ hoàn tất theo drain timeout.
6. Dừng và xóa replica cũ.
7. Lặp lại cho tới khi mọi replica dùng phiên bản mới.
8. Xác minh trạng thái rollout và phiên bản runtime của tất cả replica.

### 3.2. Tham số điều khiển rolling

Orchestrator thường có các tham số để kiểm soát tốc độ và capacity:

| Tham số | Ý nghĩa |
|---|---|
| maxSurge | Số replica vượt trên desired replica count có thể được tạo tạm thời |
| maxUnavailable | Số replica tối đa có thể không sẵn sàng trong rollout |
| minReadySeconds | Thời gian replica phải duy trì trạng thái ready trước khi được xem là ổn định |
| progressDeadlineSeconds | Khoảng thời gian rollout phải thể hiện tiến triển trước khi bị xem là stalled |
| terminationGracePeriodSeconds | Thời gian tiến trình có cơ hội shutdown có kiểm soát |

Tên và hành vi tham số phụ thuộc orchestrator. Trong Kubernetes Deployment, maxSurge và maxUnavailable điều khiển chiến lược RollingUpdate; các tham số readiness và termination có vai trò riêng trong vòng đời Pod.

### 3.3. Điểm mạnh

- Không cần duy trì hai môi trường hoàn chỉnh tách biệt.
- Có thể cập nhật với capacity bổ sung nhỏ hơn blue-green.
- Tốc độ rollout có thể điều chỉnh theo tải và mức rủi ro.
- Orchestrator có thể tự thay replica, theo dõi readiness và báo rollout bị kẹt.
- Phù hợp với service stateless có nhiều replica và khả năng chạy song song phiên bản.

### 3.4. Hạn chế

- Phiên bản cũ và mới cùng chạy trong một khoảng thời gian.
- Lỗi tương thích API, message hoặc database có thể xuất hiện khi hai phiên bản tương tác.
- Nếu readiness check sai, replica chưa thực sự phục vụ được vẫn có thể nhận traffic.
- Rollout chậm hoặc bị kẹt nếu replica mới không đạt readiness.
- Rollback có thể phức tạp nếu migration hoặc side effect đã thay đổi dữ liệu.
- Không bảo đảm zero downtime nếu số replica quá ít, capacity thiếu hoặc quá trình drain không được thiết kế đúng.

## 4. So sánh blue-green và rolling

| Tiêu chí | Blue-green | Rolling |
|---|---|---|
| Cách thay phiên bản | Chuẩn bị môi trường mới rồi chuyển traffic | Thay replica theo từng đợt |
| Môi trường chạy đồng thời | Hai nhóm môi trường tương đương | Replica cũ và mới cùng tồn tại trong rollout |
| Capacity bổ sung | Có thể cần gần một môi trường ứng dụng thứ hai | Thường cần capacity cho maxSurge hoặc nhóm mới |
| Chuyển traffic | Thường có một điểm chuyển routing tương đối rõ | Traffic thay đổi dần theo endpoint ready |
| Rollback | Có thể chuyển routing về môi trường cũ nếu dữ liệu tương thích | Orchestrator có thể rollout lại revision trước |
| Phụ thuộc proxy | Thường cần cơ chế switch traffic rõ ràng | Cần routing tới replica ready và loại replica cũ |
| Phụ thuộc orchestrator | Có thể triển khai thủ công hoặc bằng orchestrator | Thường cần controller điều phối replica |
| Rủi ro tương thích phiên bản | Hai môi trường có thể cùng dùng dependency và dữ liệu | Nhiều phiên bản cùng phục vụ một service |
| Phù hợp | Ứng dụng cần điểm chuyển traffic rõ và có capacity | Service nhiều replica, stateless, rollout liên tục |

Không có lựa chọn tốt nhất cho mọi ứng dụng. Blue-green phù hợp khi cần kiểm tra toàn bộ môi trường mới và chuyển traffic tại một thời điểm kiểm soát. Rolling phù hợp khi service có nhiều replica, tương thích phiên bản và cần cập nhật dần mà không duy trì hai stack hoàn chỉnh.

## 5. Vai trò của proxy hoặc load balancer

Proxy hoặc load balancer đứng giữa client và backend. Nó nhận request, chọn backend, quản lý kết nối và có thể áp dụng TLS termination, routing theo host/path, giới hạn lưu lượng hoặc health-based selection.

Trong triển khai:

- Với blue-green, proxy thường là điểm chuyển traffic từ Blue sang Green.
- Với rolling, proxy hoặc service routing nhận danh sách endpoint mới khi chúng ready và loại endpoint cũ khi chúng draining hoặc không còn ready.
- Proxy có thể giữ kết nối keep-alive, WebSocket hoặc HTTP/2; vì vậy chuyển routing không đồng nghĩa mọi kết nối hiện tại lập tức biến mất.
- Proxy có thể thực hiện weighted routing để chia traffic theo tỷ lệ nếu được cấu hình và hỗ trợ.

### 5.1. Proxy không tự biết phiên bản mới đã an toàn

Proxy chỉ có thể định tuyến dựa trên cấu hình, health check hoặc tín hiệu được tích hợp. Nó không tự hiểu rằng một phiên bản mới có lỗi nghiệp vụ, migration không tương thích hoặc dữ liệu sai.

Readiness endpoint phải phản ánh khả năng phục vụ request thực tế. Nếu endpoint luôn trả 200 ngay khi process khởi động, proxy có thể gửi traffic trước khi ứng dụng kết nối xong database hoặc nạp cấu hình.

### 5.2. Chuyển upstream trong blue-green

Một proxy có thể có hai upstream:

~~~nginx
upstream orders_blue {
    server orders-blue-1:8080;
    server orders-blue-2:8080;
}

upstream orders_green {
    server orders-green-1:8080;
    server orders-green-2:8080;
}

server {
    listen 80;
    location / {
        proxy_pass http://orders_blue;
    }
}
~~~

Trong ví dụ, traffic đang trỏ tới Blue. Sau khi Green được kiểm tra, cấu hình upstream được thay đổi để proxy_pass tới orders_green, sau đó proxy reload theo cách an toàn của sản phẩm proxy đang dùng.

Đây là cấu hình minh họa; tên service, DNS, cách reload và xử lý connection draining phụ thuộc môi trường. Không ghi đè file proxy trực tiếp nếu hệ thống có controller hoặc pipeline quản lý cấu hình.

### 5.3. Weighted routing

Một số proxy/load balancer cho phép chia traffic theo trọng số. Ví dụ ban đầu có thể gửi phần lớn request tới Blue và một tỷ lệ nhỏ tới Green, sau đó tăng dần tỷ lệ khi metrics ổn định.

Weighted routing gần với canary release hơn blue-green thuần túy. Blue-green truyền thống thường chuyển toàn bộ traffic sau một điểm xác nhận; có thể kết hợp blue-green với canary để giảm rủi ro trước khi chuyển hẳn.

Tỷ lệ traffic phải dựa trên capacity, loại request, khả năng phân đoạn người dùng và chất lượng telemetry. Không chỉ tăng phần trăm theo thời gian nếu error rate hoặc latency đang xấu đi.

### 5.4. Connection draining

Khi loại một backend khỏi pool, proxy nên ngừng gửi request mới tới backend đó nhưng cho request đang chạy hoàn tất trong khoảng thời gian hợp lý. Đây là connection draining.

Các tình huống cần chú ý:

- Request HTTP dài hoặc upload/download lớn.
- WebSocket và kết nối streaming.
- HTTP/2 multiplexing.
- Consumer giữ kết nối tới broker hoặc database.
- Request ghi dữ liệu đang trong giao dịch.

Thời gian drain phải tương thích với timeout của proxy, ứng dụng và orchestrator. Nếu container bị kill trước khi request hoàn tất, client có thể nhận lỗi hoặc phải retry.

## 6. Vai trò của orchestrator

Orchestrator quản lý workload theo trạng thái mong muốn. Người vận hành khai báo số replica, image, resource limits, health checks và chiến lược cập nhật; orchestrator tạo, theo dõi và thay thế container để đưa hệ thống về trạng thái đó.

Trong rolling deployment, orchestrator thường:

- Tạo replica mới theo revision mới.
- Chờ readiness trước khi tính replica là khả dụng.
- Kiểm soát số replica tạo thêm và số replica được phép unavailable.
- Đưa endpoint mới vào service routing khi ready.
- Dừng replica cũ theo thứ tự và thời gian graceful shutdown.
- Theo dõi tiến độ rollout và báo trạng thái stalled/failed.
- Có thể rollback về revision trước theo khả năng của nền tảng.

Orchestrator không tự bảo đảm ứng dụng tương thích dữ liệu hoặc rollback an toàn. Nó điều khiển vòng đời workload theo khai báo; nhóm ứng dụng phải thiết kế readiness, shutdown, schema migration và chính sách release phù hợp.

### 6.1. Kubernetes Deployment rolling update

Ví dụ:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/team/orders-api@sha256:FULL_DIGEST
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
          lifecycle:
            preStop:
              exec:
                command: ["/app/drain"]
          terminationGracePeriodSeconds: 30
~~~

Manifest minh họa một Deployment bốn replica, cho phép tạo thêm tối đa một replica và có tối đa một replica unavailable trong rollout. Readiness probe kiểm tra endpoint /ready; preStop và grace period cho ứng dụng thời gian ngừng nhận traffic và kết thúc công việc đang chạy. Executable /app/drain phải tồn tại trong image; không dùng shell nếu image distroless không có shell.

Với Kubernetes, readiness của Pod ảnh hưởng việc Pod được đưa vào Service endpoint. Liveness probe có mục tiêu khác: phát hiện container cần được khởi động lại. Không dùng liveness thay readiness.

### 6.2. Theo dõi rollout

~~~bash
kubectl rollout status deployment/orders-api
kubectl get deployment orders-api
kubectl get pods -l app=orders-api -o wide
~~~

Các lệnh giúp theo dõi tiến độ và replica. Sau rollout, kiểm tra image reference và imageID của từng Pod/container để xác nhận tất cả đã dùng artifact mong muốn.

### 6.3. Rollback Kubernetes

~~~bash
kubectl rollout history deployment/orders-api
kubectl rollout undo deployment/orders-api
kubectl rollout status deployment/orders-api
~~~

Lệnh undo quay về revision trước theo lịch sử Deployment. Nếu policy yêu cầu rollback tới digest cụ thể, xác minh Pod template của revision đích và image digest thực tế; không chỉ dựa vào số revision.

### 6.4. Blue-green với Service selector

Blue-green có thể được thực hiện bằng hai Deployment và một Service. Blue và Green dùng label khác nhau; Service selector ban đầu trỏ tới Blue. Sau khi Green đạt readiness, cập nhật selector để Service chọn Green.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
spec:
  selector:
    app: orders-api
    track: blue
  ports:
    - port: 80
      targetPort: 8080
~~~

Khi Green sẵn sàng, selector có thể đổi track thành green. Cần bảo đảm label của Pod template khớp selector mới và endpoint đã sẵn sàng trước khi chuyển. Cập nhật Service selector là thay đổi routing; nó không tự kiểm tra logic nghiệp vụ của Green.

## 7. Docker Compose và proxy trong triển khai blue-green

Docker Compose phù hợp để mô tả và chạy một nhóm container trên một Docker host hoặc trong các workflow đơn giản. Compose không phải orchestrator đầy đủ cho rolling update đa node và không tự cung cấp mọi cơ chế rollout, scheduler, health-aware traffic shifting hoặc rollback.

Có thể mô phỏng blue-green bằng hai nhóm service hoặc hai project Compose:

~~~yaml
services:
  api-blue:
    image: registry.example.com/team/orders-api@sha256:BLUE_DIGEST
    networks:
      - edge
      - app
  api-green:
    image: registry.example.com/team/orders-api@sha256:GREEN_DIGEST
    networks:
      - edge
      - app
  proxy:
    image: nginx:stable
    ports:
      - "80:80"
    volumes:
      - ./nginx.conf:/etc/nginx/conf.d/default.conf:ro
    networks:
      - edge
networks:
  edge:
  app:
    internal: true
~~~

Ví dụ cho thấy hai phiên bản có thể cùng chạy trong khi proxy chọn upstream. Cấu hình thực tế cần health check, tên DNS/service phù hợp, volume/config management và quy trình reload proxy. Không để cả hai service cùng publish một host port.

### 7.1. Chuyển traffic thủ công

Quy trình đơn giản:

1. Chạy api-green với digest mới.
2. Kiểm tra log, health và request test qua network nội bộ.
3. Cập nhật nginx.conf để upstream trỏ tới api-green.
4. Kiểm tra cú pháp proxy config.
5. Reload proxy theo cách được hỗ trợ.
6. Theo dõi metrics và lỗi.
7. Giữ api-blue để rollback trong thời gian quan sát.

Proxy cần nhìn thấy DNS/service name của backend. Nếu container được thay thế và IP thay đổi, cần bảo đảm proxy cập nhật DNS hoặc cấu hình upstream theo cách phù hợp. Không giả định một IP container luôn ổn định.

### 7.2. Hạn chế của cách thủ công

Nếu thay đổi proxy và triển khai ứng dụng không được điều phối trong cùng một workflow, có thể xuất hiện trạng thái không nhất quán: proxy trỏ tới Green trước khi Green ready, hoặc Green bị xóa trong khi proxy vẫn gửi request tới nó.

Pipeline cần có bước kiểm tra, chuyển traffic, xác nhận và rollback. Với nhiều host hoặc nhiều replica, dùng orchestrator hoặc nền tảng deployment có cơ chế rollout rõ ràng sẽ dễ kiểm soát hơn.

## 8. Readiness, health check và điều kiện nhận traffic

Readiness xác định instance đã sẵn sàng phục vụ request hay chưa. Liveness xác định tiến trình còn khỏe theo tiêu chí khởi động lại. Startup probe có thể bảo vệ ứng dụng khởi động chậm khỏi bị liveness probe kết luận lỗi quá sớm.

Một readiness check tốt nên kiểm tra những điều kiện thực sự cần để phục vụ:

- Ứng dụng đã nạp cấu hình.
- Listener đã mở.
- Dependency bắt buộc đã kết nối hoặc có chiến lược degraded mode.
- Migration tương thích đã hoàn tất.
- Worker hoặc cache cần thiết đã sẵn sàng.

Không nên đưa mọi dependency tùy chọn vào readiness nếu một dependency chậm có thể làm toàn bộ replica bị loại khỏi traffic dù ứng dụng vẫn phục vụ được một phần chức năng. Readiness cần phản ánh hợp đồng phục vụ thực tế.

### 8.1. Health check không thay thế kiểm thử nghiệp vụ

Endpoint trả HTTP 200 chỉ chứng minh logic của endpoint đó trả thành công. Nó không chứng minh toàn bộ request path, thanh toán, ghi dữ liệu hoặc tích hợp bên ngoài hoạt động đúng. Dùng smoke test và synthetic transaction có giới hạn để kiểm tra chức năng quan trọng trước và sau khi chuyển traffic.

### 8.2. Tránh readiness flapping

Nếu readiness thay đổi liên tục do timeout quá ngắn hoặc dependency chập chờn, endpoint có thể liên tục bị thêm/xóa khỏi routing. Cấu hình timeout, period, failure threshold và success threshold phù hợp; theo dõi số lần chuyển trạng thái và thời gian ready ổn định.

## 9. Graceful shutdown và connection draining

Khi một replica bị thay thế, nó cần ngừng nhận request mới nhưng hoàn tất request đang chạy. Trình tự thường gồm:

1. Đánh dấu instance không còn ready hoặc yêu cầu proxy ngừng gửi traffic mới.
2. Chờ endpoint được loại khỏi routing.
3. Cho request đang xử lý hoàn tất trong thời gian drain.
4. Gửi SIGTERM tới tiến trình chính.
5. Ứng dụng đóng listener, hoàn tất giao dịch, flush log và đóng kết nối.
6. Nếu hết grace period mà tiến trình chưa kết thúc, runtime có thể gửi SIGKILL.

Thời gian drain, proxy timeout và termination grace period phải được thiết kế cùng nhau. Nếu proxy chờ 60 giây nhưng orchestrator kill container sau 10 giây, request dài vẫn có thể bị ngắt.

### 9.1. PID 1 và signal

Ứng dụng nên nhận signal từ runtime và xử lý shutdown có kiểm soát. Dùng exec form cho ENTRYPOINT/CMD để tiến trình ứng dụng nhận signal trực tiếp hơn. Nếu có wrapper script, dùng exec để thay shell bằng tiến trình ứng dụng khi phù hợp.

Không giả định shell hoặc init process có sẵn trong image distroless. Nếu ứng dụng tạo child process, cần xử lý việc thu hồi tiến trình con và shutdown theo thiết kế.

## 10. Tương thích database và dữ liệu trong rollout

Trong cả blue-green và rolling, phiên bản cũ và mới có thể cùng truy cập database trong một khoảng thời gian. Migration phá vỡ schema có thể làm phiên bản cũ lỗi ngay cả khi traffic đã chuyển về bản mới.

Một chiến lược phổ biến là expand-contract:

1. **Expand:** thêm cột/bảng/index mới theo cách vẫn tương thích với phiên bản cũ.
2. **Deploy:** phát hành ứng dụng mới có thể đọc/ghi schema cũ và mới theo giai đoạn.
3. **Migrate:** chuyển dữ liệu hoặc backfill theo tiến trình có kiểm soát.
4. **Switch:** chuyển toàn bộ workload sang code mới và xác minh.
5. **Contract:** chỉ xóa cột hoặc cấu trúc cũ sau khi không còn consumer phiên bản cũ.

Không chạy migration phá vỡ trước khi chắc chắn không còn replica cũ hoặc consumer cũ. Rollback ứng dụng không tự rollback dữ liệu database; cần kế hoạch riêng cho migration và dữ liệu.

### 10.1. Message schema và event compatibility

Nếu các phiên bản cũ/mới cùng đọc ghi message queue, schema message phải tương thích trong giai đoạn rollout. Dùng thay đổi additive, versioning và consumer có thể xử lý trường chưa biết. Không phát hành producer mới gửi định dạng mà consumer cũ không thể đọc nếu chúng còn chạy.

### 10.2. Session và cache

Nếu session nằm trong memory của container, chuyển traffic sang môi trường khác có thể làm mất session. Có thể dùng external session store, token stateless hoặc cơ chế affinity có chủ đích. Sticky session giảm một số lần đổi backend nhưng không giải quyết việc instance cũ bị xóa hoặc rollback.

Cache có thể chứa dữ liệu theo format hoặc semantics của phiên bản. Khi hai phiên bản cùng dùng cache, key versioning và compatibility cần được xem xét.

## 11. Capacity và giới hạn tài nguyên

Blue-green cần đủ tài nguyên để chạy môi trường mới trong khi môi trường cũ vẫn phục vụ. Rolling cần đủ tài nguyên cho số replica tăng thêm do maxSurge và cho quá trình warm-up.

Trước rollout, tính:

- CPU và memory request/limit của replica mới.
- Số connection database và connection pool tổng khi chạy hai phiên bản.
- Giới hạn file descriptor, thread và process.
- Băng thông, storage I/O và cache warm-up.
- Capacity của proxy/load balancer.
- Tải tăng do health check, smoke test và traffic replay.

Nếu host đã sát memory limit, tạo thêm replica có thể khiến container bị OOM kill. Orchestrator có thể không schedule được Pod mới nếu thiếu capacity; rollout sẽ bị chậm hoặc stalled.

### 11.1. Không đánh đổi capacity tối thiểu để rollout nhanh

maxUnavailable quá cao có thể làm giảm số replica phục vụ dưới mức chịu tải. maxSurge quá cao có thể làm scheduler thiếu tài nguyên hoặc tăng tải dependency đột ngột. Chọn giá trị theo số replica, mức redundancy, tải thực tế và khả năng phục hồi.

Với service chỉ có một replica, rolling update có thể tạo khoảng gián đoạn nếu không có surge capacity hoặc cơ chế khác. Cần ít nhất một instance bổ sung hoặc thiết kế chuyển traffic phù hợp để duy trì phục vụ.

## 12. Rollback và tiêu chí dừng rollout

Rollback nên được kích hoạt theo tiêu chí đo được, không chỉ theo cảm nhận. Một số tín hiệu:

- Error rate vượt ngưỡng.
- Latency p95/p99 tăng đáng kể.
- Readiness thất bại hoặc replica liên tục restart.
- Tỷ lệ request thành công của synthetic test giảm.
- Queue lag hoặc thời gian xử lý tăng.
- Saturation CPU/memory hoặc throttling vượt ngưỡng.
- Database error, connection exhaustion hoặc deadlock tăng.

### 12.1. Rollback blue-green

Nếu Green gặp lỗi sau khi nhận traffic, proxy có thể chuyển routing về Blue nếu:

- Blue vẫn đang chạy và đủ capacity.
- Blue vẫn tương thích với trạng thái database và message hiện tại.
- Không có dữ liệu chỉ phiên bản Green mới hiểu hoặc ghi theo schema phá vỡ.
- Các kết nối và session được xử lý phù hợp.

Không xóa Blue ngay sau chuyển traffic nếu yêu cầu rollback nhanh. Nhưng cũng không giữ môi trường cũ vô thời hạn mà không có patch, quyền truy cập và chính sách cleanup.

### 12.2. Rollback rolling

Orchestrator có thể triển khai lại revision trước hoặc đặt image digest cũ. Cần xác minh revision trước vẫn tương thích với schema, secret và config hiện tại. Nếu rollout bị stalled, dừng tiến trình rollout và thu thập trạng thái, event, log trước khi thử lại.

### 12.3. Rollback không đảo ngược side effect

Nếu phiên bản mới gửi email, thực hiện thanh toán, tạo record hoặc phát message, chuyển traffic về phiên bản cũ không xóa những side effect đó. Ứng dụng cần idempotency, transaction, outbox hoặc quy trình bù trừ khi nghiệp vụ yêu cầu.

## 13. Canary là gì và liên hệ với blue-green/rolling

Canary deployment gửi một tỷ lệ nhỏ traffic tới phiên bản mới trước khi tăng dần. Đây là chiến lược kiểm soát rủi ro bằng cách giới hạn phạm vi người dùng hoặc request tiếp xúc với phiên bản mới.

Canary có thể dùng cùng proxy weighted routing, service mesh hoặc orchestrator hỗ trợ traffic splitting. Nó khác rolling thuần túy ở điểm traffic được phân tỷ lệ có chủ đích; trong rolling, replica mới thường được đưa vào pool khi ready và replica cũ được thay dần.

Blue-green có thể mở rộng thành canary nếu proxy chuyển một phần traffic sang Green trước khi chuyển toàn bộ. Khi đó cần xác định rõ tiêu chí tăng tỷ lệ, nhóm người dùng, khả năng rollback và cách tránh bias trong metrics.

## 14. Vai trò và giới hạn của từng thành phần

| Thành phần | Trách nhiệm chính | Không tự bảo đảm |
|---|---|---|
| Reverse proxy | Nhận request, chọn upstream, TLS, connection draining, weighted routing nếu hỗ trợ | Không tự đánh giá logic nghiệp vụ hoặc schema compatibility |
| Load balancer | Phân phối traffic và loại backend theo health/config | Không tự tạo hoặc thay container nếu không tích hợp orchestrator |
| Orchestrator | Desired state, scheduling, replica lifecycle, readiness, rollout và rollback theo khả năng nền tảng | Không bảo đảm migration dữ liệu hoặc ứng dụng tương thích |
| Service discovery | Công bố endpoint và cập nhật địa chỉ backend | Không tự xác nhận endpoint phục vụ nghiệp vụ đúng |
| Application | Readiness, graceful shutdown, backward compatibility và xử lý side effect | Không tự điều phối toàn bộ hạ tầng |
| CI/CD pipeline | Build, kiểm tra, phát hành, cập nhật cấu hình và lưu release evidence | Không bảo đảm runtime đã chạy đúng nếu không xác minh sau rollout |

Một hệ thống triển khai an toàn cần ghép các thành phần này thành một workflow có kiểm soát.

## 15. Quan sát rollout trong vận hành

Trong rollout, thu thập ít nhất:

- Desired replica count và available replica count.
- Phiên bản image/digest của từng replica.
- Trạng thái readiness và thời gian chuyển ready.
- Số request, error rate và latency theo phiên bản.
- CPU, memory, throttling và restart count.
- Connection count, queue lag và database errors.
- Số kết nối đang drain và timeout.
- Sự kiện tạo, start, die, stop, destroy hoặc rollout event.
- Deployment ID, source revision và thời điểm bắt đầu/kết thúc.

Không chỉ theo dõi trạng thái Deployment tổng. Trong quá trình rolling, một số replica có thể đã dùng image mới trong khi replica khác vẫn dùng image cũ. Cần đối chiếu từng container hoặc Pod với digest mục tiêu.

### 15.1. Correlation ID và phiên bản ứng dụng

Log và trace nên có service name, deployment ID, version/revision và instance identity. Khi request đi qua proxy tới nhiều replica, trace giúp xác định phiên bản backend đã xử lý request. Không ghi secret hoặc thông tin cá nhân không cần thiết vào log.

### 15.2. Phát hiện rollout bị kẹt

Rollout có thể bị kẹt vì image pull error, thiếu capacity, readiness thất bại, crash loop, quota hoặc admission policy. Cần xem event, Pod/container status, log và scheduler message để xác định nguyên nhân. Không tăng maxSurge hoặc bỏ readiness chỉ để làm cho trạng thái rollout chuyển sang complete.

## 16. Ví dụ chọn chiến lược

### 16.1. API stateless có nhiều replica

Một API có 8 replica, session lưu ở token stateless và database schema hỗ trợ hai phiên bản. Rolling update có thể phù hợp:

- Tạo tối đa một hoặc hai replica mới mỗi đợt.
- Chờ readiness ổn định.
- Thay replica cũ sau connection drain.
- Theo dõi error rate và latency theo revision.
- Dừng rollout nếu replica mới không ready hoặc lỗi tăng.

### 16.2. Ứng dụng cần kiểm tra môi trường hoàn chỉnh

Một hệ thống gồm web, API và worker có nhiều cấu hình phụ thuộc. Blue-green có thể phù hợp nếu có capacity:

- Dựng cả stack Green với digest đã cố định.
- Chạy smoke test trên đường truy cập nội bộ.
- Kiểm tra worker không xử lý trùng message với Blue.
- Xác minh database migration tương thích.
- Chuyển proxy sang Green.
- Giữ Blue để rollback khi có lỗi.

### 16.3. Service chỉ có một replica

Rolling với một replica và maxUnavailable cho phép dừng replica cũ trước khi replica mới sẵn sàng sẽ tạo downtime. Có thể tăng replica, dùng maxSurge phù hợp, hoặc triển khai blue-green phía sau proxy. Phải tính resource capacity và session/data compatibility.

## 17. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Traffic được chuyển sang phiên bản mới nhưng request lỗi | Chuyển trước readiness hoặc smoke test chưa đủ | Kiểm tra readiness và test luồng nghiệp vụ |
| Proxy tiếp tục gửi request tới container cũ | DNS/upstream hoặc endpoint update chậm | Kiểm tra service discovery, reload và drain |
| Request đang chạy bị ngắt khi rollout | Grace period ngắn hoặc proxy không drain | Đồng bộ timeout proxy, ứng dụng và orchestrator |
| Rolling rollout không tiến triển | Pod mới không ready, thiếu capacity hoặc image pull lỗi | Kiểm tra events, readiness, scheduler và registry |
| Blue rollback được nhưng ứng dụng cũ lỗi database | Migration phá vỡ tương thích | Dùng expand-contract và kiểm tra schema compatibility |
| Phiên người dùng mất sau switch | Session nằm trong memory của instance | Dùng external session store hoặc token stateless |
| Phiên bản cũ và mới xử lý message không tương thích | Message schema thay đổi phá vỡ | Dùng versioning và thay đổi tương thích |
| Hai stack blue-green tranh chấp port | Cả hai publish cùng host port | Chỉ proxy publish port hoặc dùng port/backend network riêng |
| Rollout complete nhưng người dùng vẫn gặp lỗi | Readiness không phản ánh nghiệp vụ hoặc metrics không phân phiên bản | Thêm smoke test, synthetic test và version-aware telemetry |
| Rollback không khôi phục trạng thái trước | Side effect hoặc dữ liệu đã thay đổi | Thiết kế idempotency, migration và quy trình bù trừ |

## 18. Quy trình triển khai có kiểm soát

1. Chọn blue-green hoặc rolling theo topology, capacity và compatibility.
2. Cố định image digest và ghi release ID.
3. Kiểm tra config, secret reference, resource limits và network.
4. Xác nhận migration tương thích với phiên bản cũ và mới.
5. Xây readiness/liveness/startup checks đúng mục đích.
6. Chuẩn bị proxy route, service selector hoặc orchestrator strategy.
7. Xác định maxSurge, maxUnavailable, drain timeout và grace period nếu dùng rolling.
8. Triển khai phiên bản mới trong phạm vi giới hạn.
9. Chạy smoke test và xác nhận readiness.
10. Chuyển traffic hoặc tiếp tục thay replica theo từng đợt.
11. Theo dõi metrics, logs, traces và event theo phiên bản.
12. Dừng rollout hoặc rollback nếu vượt ngưỡng lỗi.
13. Xác minh mọi replica đang chạy digest mục tiêu.
14. Giữ phiên bản cũ theo thời gian rollback cần thiết.
15. Cleanup tài nguyên cũ sau khi xác nhận dữ liệu và traffic ổn định.

## 19. Checklist trước khi phát hành

- Chiến lược blue-green hoặc rolling phù hợp với số replica và capacity.
- Image được pin bằng digest và release ID được ghi nhận.
- Phiên bản cũ và mới tương thích với database/schema trong giai đoạn chuyển tiếp.
- Message schema, cache key và session được xử lý tương thích.
- Readiness phản ánh khả năng nhận traffic thực tế.
- Proxy hoặc service routing có thể loại backend và drain kết nối.
- Graceful shutdown và termination grace period được kiểm thử.
- Rolling có maxSurge/maxUnavailable phù hợp nếu dùng orchestrator hỗ trợ.
- Blue-green có bước kiểm tra Green và điểm chuyển traffic rõ ràng.
- Có tiêu chí dừng rollout và rollback đo được.
- Metrics phân biệt phiên bản và replica.
- Mọi replica/pod được kiểm tra image digest sau rollout.
- Có kế hoạch xử lý side effect và migration nếu rollback.
- Phiên bản cũ được giữ đủ lâu nhưng có lịch cleanup.
- Deployment evidence và thời điểm chuyển traffic được lưu an toàn.

## 20. Nguyên tắc kết luận

Blue-green chuẩn bị môi trường mới song song rồi chuyển traffic qua proxy, load balancer hoặc service routing. Rolling thay replica theo từng đợt, thường do orchestrator quản lý desired state, readiness, capacity và vòng đời container. Proxy định tuyến request và drain kết nối; orchestrator tạo/thay workload và điều phối rollout. Hai thành phần phối hợp để cập nhật có kiểm soát, nhưng không thay thế việc kiểm tra tương thích ứng dụng và dữ liệu.

Để giảm downtime, cần readiness đúng, graceful shutdown, connection draining, capacity dự phòng, telemetry theo phiên bản và kế hoạch rollback. Database migration, session, cache, message schema và side effect phải tương thích khi phiên bản cũ/mới cùng tồn tại. Sau rollout, xác minh digest và trạng thái của mọi replica thay vì chỉ dựa vào trạng thái tổng của service.
