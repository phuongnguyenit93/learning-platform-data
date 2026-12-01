# Ước lượng thời gian dừng từ shutdown, khởi động và kiểm tra sẵn sàng

## 1. Bài toán downtime khi dùng Recreate

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu downtime, tài nguyên và mức rủi ro. Bài học này đi sâu vào Recreate: khi toàn bộ Pod của phiên bản cũ được dừng trước khi Pod phiên bản mới được tạo, nhóm vận hành cần ước lượng khoảng thời gian dịch vụ không có endpoint sẵn sàng.

Recreate phù hợp với một số ứng dụng cần tránh hai phiên bản chạy đồng thời, chẳng hạn tiến trình chỉ cho phép một instance giữ khóa độc quyền hoặc ứng dụng có giới hạn tương thích khi chạy song song. Đổi lại, trong thời gian chuyển phiên bản, Deployment không duy trì Pod cũ để phục vụ request. Vì vậy, downtime cần được dự toán, đo trong môi trường thử nghiệm và đối chiếu với SLO hoặc cửa sổ bảo trì.

Sau bài học, người học có thể:

1. Mô tả trình tự từ khi Deployment bắt đầu thay phiên bản cũ đến khi phiên bản mới nhận được request.
2. Phân biệt thời gian shutdown, thời gian chờ Pod mới được lập lịch, thời gian khởi động và thời gian readiness.
3. Tính một khoảng downtime dự kiến từ số đo thực tế, đồng thời nhận biết những khoảng thời gian chạy song song để tránh cộng trùng.
4. Cấu hình health probe và graceful shutdown phù hợp trên Kubernetes.
5. Đo downtime bằng request liên tục, Pod state, EndpointSlice và log có dấu thời gian.
6. Ước lượng thời gian rollback và đánh giá ảnh hưởng của thay đổi dữ liệu.

## 2. Recreate hoạt động theo trình tự nào?

Với Deployment có chiến lược Recreate, Kubernetes dừng các Pod hiện tại của Deployment trước khi tạo Pod của ReplicaSet mới. Chiến lược này bảo đảm các Pod thuộc phiên bản cũ và phiên bản mới của chính Deployment đó không chạy đồng thời trong quá trình cập nhật. Nó không tự kiểm soát những workload khác, chẳng hạn CronJob, worker thuộc Deployment khác hoặc tiến trình ngoài cụm.

Ví dụ, Deployment catalog đang có ba Pod phiên bản 1.4.2. Khi cập nhật sang 1.5.0, cả ba Pod cũ được kết thúc; sau khi nhóm Pod cũ đã dừng, ReplicaSet mới mới được mở rộng để tạo Pod phiên bản mới. Trong khoảng chuyển tiếp, Service có thể không còn endpoint Ready để nhận request.

~~~mermaid
flowchart TD
    A["Bắt đầu cập nhật Deployment"] --> B["Dừng Pod phiên bản cũ"]
    B --> C["Ngừng nhận request mới và drain kết nối"]
    C --> D["Ứng dụng hoàn tất shutdown"]
    D --> E["Pod cũ đã kết thúc"]
    E --> F["Scheduler chọn node cho Pod mới"]
    F --> G["Pull image, chạy init container"]
    G --> H["Ứng dụng khởi động"]
    H --> I["Startup probe thành công"]
    I --> J["Readiness probe thành công"]
    J --> K["EndpointSlice và đường định tuyến cập nhật"]
    K --> L["Phiên bản mới nhận request"]
~~~

Các giai đoạn có ý nghĩa vận hành khác nhau:

| Giai đoạn | Điều gì xảy ra? | Tín hiệu cần quan sát |
|---|---|---|
| Bắt đầu cập nhật | Deployment nhận Pod template mới và điều khiển ReplicaSet | Revision, sự kiện Deployment |
| Ngừng phục vụ phiên bản cũ | Pod bị đánh dấu kết thúc; readiness hoặc endpoint thay đổi; ứng dụng drain kết nối | Pod condition, EndpointSlice, request |
| Shutdown | Hook và tiến trình ứng dụng xử lý tín hiệu dừng trong thời hạn cho phép | Log shutdown, thời điểm Pod biến mất |
| Chờ phiên bản cũ kết thúc | Recreate chưa mở rộng ReplicaSet mới khi Pod cũ còn chạy theo tiến trình cập nhật | Số Pod cũ còn tồn tại |
| Chuẩn bị Pod mới | Scheduler, image pull, init container và cấu hình runtime | Pod Pending, event, container state |
| Khởi động và kiểm tra | Ứng dụng khởi động, startup probe rồi readiness probe | Log ứng dụng, probe condition |
| Khôi phục tuyến | Pod Ready được đưa vào EndpointSlice; proxy hoặc load balancer cập nhật backend | EndpointSlice, ingress/gateway, request |
| Hoàn tất rollout | Các replica mới đạt trạng thái Available theo cấu hình Deployment | Lệnh `kubectl rollout status`, Available replicas |

**Downtime của người dùng** là khoảng thời gian request không thể được phục vụ theo tiêu chí đã chọn. Nó không nhất thiết bằng thời gian chạy lệnh cập nhật hoặc thời gian rollout status chờ hoàn tất. Một dịch vụ có thể nhận request trở lại khi Pod đầu tiên Ready, trong khi các Pod còn lại vẫn đang khởi động. Nếu SLO yêu cầu đủ hai replica mới được coi là khôi phục, phải đo đến thời điểm đạt ngưỡng hai replica đó.

## 3. Ước lượng thời gian shutdown của Pod cũ

### 3.1. Ngừng nhận request mới và loại khỏi endpoint

Khi Pod bắt đầu kết thúc, Kubernetes cập nhật trạng thái Pod và EndpointSlice. Readiness không còn đạt hoặc endpoint được đánh dấu không sẵn sàng, khiến các thành phần định tuyến ngừng gửi request mới tới Pod khi thay đổi đã lan truyền.

Việc cập nhật EndpointSlice và lan truyền tới kube-proxy, ingress controller, gateway hoặc load balancer có độ trễ. Kết nối hiện có cũng có thể tiếp tục tồn tại. Vì vậy, cần kiểm tra cả request mới và request đang xử lý, đặc biệt với HTTP keep-alive, WebSocket, gRPC streaming hoặc tác vụ dài.

Ứng dụng nên có cơ chế drain: ngừng nhận công việc mới, từ chối hoặc chuyển hướng request mới theo cách có kiểm soát, rồi hoàn tất request đang chạy. Nếu readiness endpoint có thể chủ động chuyển sang trạng thái không sẵn sàng khi nhận tín hiệu shutdown, việc loại Pod khỏi tuyến có thể diễn ra sớm hơn.

### 3.2. preStop, SIGTERM và terminationGracePeriodSeconds

Khi Pod bị xóa, kubelet bắt đầu quy trình kết thúc container. Nếu có lifecycle hook `preStop`, hook được thực thi trước khi runtime gửi tín hiệu dừng thông thường tới tiến trình. Sau đó container thường nhận SIGTERM. Ứng dụng cần xử lý SIGTERM để dừng nhận công việc mới, drain kết nối và thoát sạch.

`terminationGracePeriodSeconds` là tổng thời gian ân hạn dành cho quá trình kết thúc Pod. Bộ đếm thời gian bắt đầu trước khi chạy `preStop`; thời gian hook tiêu thụ nằm trong khoảng ân hạn này. Nếu tiến trình chưa kết thúc khi hết thời hạn, runtime có thể gửi SIGKILL. Giá trị mặc định thường là 30 giây nếu không khai báo.

Không cộng thời gian `preStop` và `terminationGracePeriodSeconds` như hai khoản độc lập. Hook sử dụng một phần của khoảng ân hạn. Ví dụ, nếu grace period là 30 giây và hook mất 5 giây, tiến trình còn khoảng thời gian trong cùng cửa sổ đó để xử lý SIGTERM và thoát.

| Thành phần | Câu hỏi khi đo | Cách giảm thời gian hoặc rủi ro |
|---|---|---|
| Endpoint removal | Bao lâu trước khi request mới ngừng tới Pod? | Readiness phản ánh đúng khả năng nhận request; kiểm tra thời gian hội tụ của tuyến |
| Drain kết nối | Request đang chạy cần bao lâu để hoàn tất? | Giới hạn thời gian request hợp lý; hỗ trợ graceful shutdown |
| preStop | Hook làm gì và mất bao lâu? | Chỉ giữ thao tác thực sự cần thiết; tránh sleep cố định nếu không có lý do |
| SIGTERM handling | Ứng dụng mất bao lâu để dừng sạch? | Bắt SIGTERM, ngừng nhận việc mới, đóng kết nối và flush dữ liệu cần thiết |
| Grace period | Thời hạn có đủ cho đường shutdown dài nhất không? | Đo p95/p99 shutdown và đặt thời hạn có biên an toàn |
| Pod termination | Pod cũ biến mất khi nào? | Theo dõi Pod condition, deletion timestamp và sự kiện của kubelet |

Một Pod cũ có thể mất nhiều thời gian hơn dự kiến nếu đang xử lý request dài, chờ worker, flush buffer, đóng kết nối database hoặc gặp lỗi shutdown. Với nhiều replica, thời gian Recreate chờ nhóm cũ kết thúc thường bị chi phối bởi Pod kết thúc chậm nhất, không phải tổng thời gian của từng Pod nếu chúng dừng đồng thời.

### 3.3. Không dùng liveness thay cho readiness

Ba loại probe có nhiệm vụ khác nhau:

- **Startup probe** xác định ứng dụng đã khởi động đủ để bắt đầu các probe khác hay chưa. Khi startup probe chưa thành công, liveness và readiness probe chưa được thực hiện.
- **Readiness probe** xác định container có thể nhận request hay không. Khi readiness thất bại, Pod không được xem là endpoint sẵn sàng phục vụ.
- **Liveness probe** phát hiện tiến trình bị treo hoặc không thể tự phục hồi; thất bại liên tiếp có thể khiến container bị khởi động lại.

Readiness thất bại không đồng nghĩa container bị restart. Liveness thất bại có thể làm thời gian phục hồi tăng thêm vì container phải khởi động lại. Không nên để liveness phụ thuộc vào một dịch vụ ngoài như database theo cách khiến một sự cố database làm toàn bộ Pod liên tục restart. Endpoint readiness có thể kiểm tra các dependency thiết yếu để phục vụ request, nhưng cần thiết kế để tránh tạo tải kiểm tra quá mức.

## 4. Ước lượng thời gian khởi động phiên bản mới

Sau khi Pod cũ kết thúc, ReplicaSet mới được mở rộng. Tổng thời gian đến khi Pod mới có thể phục vụ request phụ thuộc vào nhiều thành phần.

### 4.1. Lập lịch và tải image

Scheduler cần tìm node thỏa mãn requests CPU/RAM, affinity, taint/toleration, topology và các ràng buộc khác. Nếu không có node phù hợp, Pod ở trạng thái Pending. Nếu cluster autoscaler phải thêm node, thời gian khởi động node có thể trở thành phần đáng kể của downtime.

Sau khi được lập lịch, node có thể cần tải image. Kích thước image, tốc độ registry, mạng, cache image và giới hạn pull đồng thời đều ảnh hưởng. Image đã có trên node thường khởi động nhanh hơn image cần tải mới, nhưng không nên lấy trường hợp cache nóng làm giả định duy nhất cho production.

Các yếu tố cần đo:

- Thời gian từ Pod được tạo đến khi có node được gán.
- Thời gian tải image hoặc sử dụng image cache.
- Thời gian chạy init container.
- Thời gian mount volume, lấy cấu hình và thiết lập kết nối ban đầu.
- Tình trạng thiếu CPU/RAM, quota hoặc giới hạn số Pod trên node.

### 4.2. Startup và warm-up của ứng dụng

Container ở trạng thái Running chưa chắc ứng dụng đã sẵn sàng. Ứng dụng có thể cần nạp cấu hình, khởi tạo cache, mở connection pool, tải model, đọc dữ liệu cục bộ hoặc thực hiện warm-up.

Cần phân biệt:

- **Process started:** tiến trình đã chạy.
- **Application initialized:** ứng dụng đã hoàn tất khởi tạo thiết yếu.
- **Ready to serve:** ứng dụng có thể nhận request đúng yêu cầu.

Startup probe nên cho ứng dụng đủ thời gian khởi động trước khi liveness bắt đầu đánh giá. Nếu probe cấu hình quá gắt, một ứng dụng khởi động chậm có thể bị restart liên tục và không bao giờ đạt readiness.

### 4.3. Readiness và cập nhật đường định tuyến

Khi startup probe thành công, readiness probe bắt đầu kiểm tra theo cấu hình. Khi readiness đạt, Kubernetes cập nhật endpoint phù hợp. Các proxy, ingress, gateway hoặc load balancer có thể cần thêm thời gian để nhận backend mới.

Không nên kết luận dịch vụ đã phục hồi chỉ vì Pod có trạng thái Running hoặc Ready. Hãy gửi request qua đúng đường truy cập của người dùng để xác nhận Service/Gateway đã chuyển tuyến và ứng dụng trả kết quả hợp lệ.

### 4.4. minReadySeconds và rollout completion

`minReadySeconds` của Deployment là khoảng thời gian Pod mới phải duy trì trạng thái Ready liên tục trước khi được tính là Available. Tham số này ảnh hưởng tới trạng thái Available và việc rollout được báo hoàn tất; nó không phải bộ đếm trì hoãn đưa Pod vào Service endpoint sau khi readiness đạt.

`progressDeadlineSeconds` quy định thời hạn Deployment được phép không có tiến triển trước khi báo trạng thái ProgressDeadlineExceeded. Nó không tự động rollback và không phải thời gian downtime tối đa.

## 5. Công thức ước lượng downtime

Trước hết, thống nhất điểm bắt đầu và điểm kết thúc của phép đo.

- **T_old_last_routeable:** thời điểm endpoint cũ cuối cùng không còn nhận request mới theo đường truy cập đang đo.
- **T_new_first_routeable:** thời điểm endpoint mới đầu tiên nhận được request thành công qua đường truy cập đó.
- **Downtime đo được:** khoảng chênh giữa hai mốc trên nếu khoảng này dương.

~~~text
Downtime = max(0, T_new_first_routeable - T_old_last_routeable)
~~~

Với Recreate, sau khi endpoint cũ cuối cùng ngừng phục vụ, Deployment còn phải chờ các Pod cũ kết thúc, sau đó tạo Pod mới, khởi động và chờ readiness cùng đường định tuyến hội tụ. Một ước lượng thực hành có thể viết:

~~~text
D_estimate ≈ T_old_termination_remaining
           + T_new_scheduling_and_image_pull
           + T_init_and_application_startup
           + T_readiness_detection
           + T_new_route_convergence
           + Safety_margin
~~~

Đây là mô hình dự toán, không phải công thức cố định của Kubernetes. Các thành phần có thể chồng lấn tùy hệ thống và cách đo. Ví dụ, EndpointSlice có thể cập nhật trong lúc ứng dụng đang drain; nếu số đo shutdown đã bao gồm thời gian drain thì không cộng thời gian đó lần nữa. Với nhiều Pod cũ dừng song song, dùng thời gian của Pod cuối cùng kết thúc. Với nhiều Pod mới khởi động song song, thời điểm khôi phục năng lực đầy đủ thường phụ thuộc Pod chậm nhất hoặc số đợt lập lịch do thiếu capacity.

Nên ghi riêng ba mốc:

| Chỉ số | Định nghĩa | Dùng để trả lời |
|---|---|---|
| Time to first endpoint | Từ khi endpoint cũ cuối cùng ngừng phục vụ đến khi endpoint mới đầu tiên nhận request | Khi nào request có thể bắt đầu thành công trở lại? |
| Time to required capacity | Thời điểm số endpoint Ready đạt ngưỡng phục vụ đã đặt, ví dụ 2/3 replica | Khi nào hệ thống đạt năng lực tối thiểu theo SLO? |
| Rollout completion time | Từ lúc bắt đầu cập nhật đến khi Deployment báo rollout hoàn tất | Khi nào quá trình phát hành hoàn tất theo trạng thái Kubernetes? |

### 5.1. Ví dụ tính downtime

Giả sử phép đo trong môi trường staging cho thấy:

| Thành phần | Thời gian đo |
|---|---:|
| Pod cũ kết thúc sau khi endpoint cuối cùng ngừng nhận request | 12 giây |
| Scheduler và tải image cho nhóm Pod mới | 18 giây |
| Init container và ứng dụng khởi động | 22 giây |
| Chờ readiness probe đạt | 6 giây |
| Endpoint và gateway cập nhật tuyến mới | 4 giây |
| Biên dự phòng | 15 giây |

Ước lượng:

~~~text
D_estimate = 12 + 18 + 22 + 6 + 4 + 15
           = 77 giây
~~~

Trong ví dụ này, nhóm nên dự toán khoảng 77 giây cho khoảng gián đoạn theo giả định các giai đoạn sau endpoint cũ ngừng phục vụ diễn ra tuần tự. Nếu phép đo cho thấy một phần thời gian chồng lấn, cần hiệu chỉnh mô hình theo timestamp thực tế. Không nên lấy một lần triển khai nhanh nhất làm cam kết; hãy dùng nhiều lần chạy, xem p50/p95/p99 và chọn mức dự phòng theo mức quan trọng của dịch vụ.

### 5.2. Đo đủ số replica và năng lực phục vụ

Nếu ứng dụng có ba replica và SLO yêu cầu tối thiểu hai endpoint Ready, thời điểm phục hồi không phải lúc Pod đầu tiên Ready. Hãy đo khi endpoint Ready thứ hai có thể nhận request thành công. Nếu các Pod khởi động song song, thời gian đạt ngưỡng thường gần thời gian Pod thứ hai sẵn sàng; nếu thiếu tài nguyên và Pod được lập lịch theo từng đợt, thời gian có thể dài hơn.

Khi tính full capacity, ghi nhận thời điểm tất cả replica mới Ready và Available. Không dùng `minReadySeconds` để cộng vào downtime của request đầu tiên; chỉ cộng vào chỉ số rollout completion nếu nó ảnh hưởng tới thời điểm Deployment được báo Available.

## 6. Ví dụ cấu hình Deployment Recreate

Manifest sau minh họa một ứng dụng catalog có ba replica, image được tham chiếu bằng digest và có đủ ba probe. Thay digest giữ chỗ bằng digest thật của artifact trước khi áp dụng.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  labels:
    app: catalog
spec:
  replicas: 3
  strategy:
    type: Recreate
  minReadySeconds: 10
  progressDeadlineSeconds: 300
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
        - name: app
          image: registry.example.com/catalog@sha256:REPLACE_WITH_FULL_DIGEST
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 3
            timeoutSeconds: 1
            failureThreshold: 1
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
~~~

Trong ví dụ:

- `strategy.type: Recreate` chọn hành vi dừng nhóm Pod cũ trước khi tạo nhóm mới.
- `terminationGracePeriodSeconds: 30` dành tối đa 30 giây cho quy trình kết thúc Pod; ứng dụng cần xử lý SIGTERM trong thời hạn này.
- `startupProbe` cho phép ứng dụng có thời gian khởi động. Với chu kỳ 5 giây và failure threshold 24, cửa sổ kiểm tra xấp xỉ tối đa 120 giây, tùy thời gian phản hồi và cách kubelet lên lịch probe.
- `readinessProbe` xác nhận ứng dụng có thể nhận request. Endpoint này nên phản ánh trạng thái phục vụ thật.
- `livenessProbe` phát hiện tiến trình mắc kẹt; không nên biến lỗi dependency tạm thời thành restart loop.
- `minReadySeconds: 10` yêu cầu Pod duy trì Ready liên tục 10 giây trước khi được tính là Available trong Deployment.
- `progressDeadlineSeconds: 300` khiến Deployment báo không tiến triển nếu quá thời hạn; nó không tự rollback.

Nếu ứng dụng cần drain trước khi thoát, có thể bổ sung `preStop` hook hoặc cơ chế shutdown trong ứng dụng. Hãy đo tổng thời gian hook và xử lý SIGTERM trong cùng khoảng grace period. Không đặt một lệnh sleep dài chỉ để chờ endpoint cập nhật nếu chưa chứng minh đó là yêu cầu của hạ tầng định tuyến.

## 7. Đo downtime trong Kubernetes

### 7.1. Chuẩn bị trước khi cập nhật

Dùng namespace thử nghiệm, một Service trỏ tới Deployment catalog và một client gửi request liên tục. Đảm bảo response có thông tin phiên bản để phân biệt request được phục vụ bởi bản cũ hay bản mới.

Ghi baseline trước khi triển khai:

~~~bash
kubectl get deployment catalog
kubectl get pods -l app=catalog -o wide
kubectl get endpointslices -l kubernetes.io/service-name=catalog
kubectl rollout history deployment/catalog
~~~

Kiểm tra readiness probe hoạt động đúng và endpoint cũ đang nhận request. Ghi lại digest/image cũ, số replica Ready, tài nguyên còn trống và trạng thái database.

### 7.2. Gửi request liên tục

Từ một máy có thể truy cập Service hoặc ingress, chạy vòng lặp gửi request và lưu timestamp, HTTP status cùng thời gian phản hồi:

~~~bash
SERVICE_URL="http://catalog.example.test/"
OUT="recreate-requests.log"

while true; do
  printf '%s ' "$(date -Is)" >> "$OUT"
  curl -sS -o /dev/null \
    -w 'status=%{http_code} total=%{time_total}\n' \
    --max-time 3 "$SERVICE_URL" >> "$OUT" 2>&1 \
    || printf 'request_failed\n' >> "$OUT"
  sleep 0.2
done
~~~

Đường URL cần đi qua đúng Service, ingress hoặc gateway mà người dùng sử dụng. Nếu chỉ gọi trực tiếp Pod IP, phép đo có thể bỏ qua thời gian hội tụ của tuyến thật. Khoảng sleep và timeout phải phù hợp với tốc độ request và SLO của bài lab.

### 7.3. Quan sát Pod và EndpointSlice

Mở các terminal riêng để theo dõi trạng thái Pod và endpoint:

~~~bash
kubectl get pods -l app=catalog -w
~~~

~~~bash
kubectl get endpointslices \
  -l kubernetes.io/service-name=catalog -w
~~~

Bắt đầu cập nhật image đã được chuẩn bị:

~~~bash
kubectl set image deployment/catalog \
  app=registry.example.com/catalog@sha256:REPLACE_WITH_NEW_FULL_DIGEST
~~~

Theo dõi trạng thái rollout:

~~~bash
kubectl rollout status deployment/catalog --timeout=5m
kubectl get deployment catalog
kubectl get pods -l app=catalog -o wide
~~~

Dừng vòng lặp request sau khi phép đo hoàn tất. Đối chiếu log request với sự kiện Pod, EndpointSlice và log ứng dụng. Ghi các mốc:

1. Lệnh cập nhật bắt đầu.
2. Endpoint cũ cuối cùng ngừng nhận request.
3. Pod cũ cuối cùng kết thúc.
4. Pod mới đầu tiên được tạo và được gán node.
5. Container mới bắt đầu chạy.
6. Startup probe thành công.
7. Readiness probe thành công.
8. Endpoint mới xuất hiện và request đầu tiên thành công.
9. Tất cả replica mới Ready/Available và rollout hoàn tất.

Không phải mọi mốc đều có sẵn trong cùng một log. Có thể cần kết hợp timestamp từ client, Kubernetes events, log ứng dụng và metric của gateway. Đồng bộ thời gian giữa các máy và hệ thống quan sát để phép tính không bị sai lệch.

## 8. Các yếu tố làm downtime dài hơn dự kiến

| Yếu tố | Biểu hiện | Cách kiểm tra hoặc xử lý |
|---|---|---|
| Shutdown chậm | Pod cũ ở Terminating lâu | Kiểm tra preStop, SIGTERM handler, request dài và grace period |
| Image lớn hoặc registry chậm | Pod mới ở ContainerCreating lâu | Đo image pull, giảm image không cần thiết, kiểm tra cache và mạng registry |
| Thiếu tài nguyên | Pod mới Pending | Kiểm tra requests, quota, node capacity và autoscaler |
| Init container chậm | Container chính chưa khởi động | Đo từng init container, tối ưu migration hoặc tác vụ chuẩn bị |
| Startup probe quá nghiêm | Container restart trước khi khởi động xong | Điều chỉnh chu kỳ, timeout và failure threshold theo số đo |
| Readiness probe sai | Ứng dụng đã chạy nhưng không vào endpoint | Kiểm tra endpoint, dependency và điều kiện trả về |
| Warm-up dài | Probe đạt nhưng request thật chậm hoặc lỗi | Bổ sung warm-up phù hợp trước khi đánh dấu Ready |
| Endpoint/gateway hội tụ chậm | Pod Ready nhưng client vẫn lỗi | Quan sát EndpointSlice, controller và load balancer |
| Kết nối dài | Request cũ tiếp tục hoặc bị ngắt đột ngột | Thiết kế drain, timeout và graceful shutdown |
| Migration đồng bộ lúc startup | Pod mới chờ hoặc tranh khóa dữ liệu | Tách migration khỏi startup nếu phù hợp; thiết kế migration có thời gian dự kiến và tương thích |

Một lần triển khai trên node có image cache nóng có thể nhanh hơn nhiều so với lần đầu kéo image. Khi lập ngân sách downtime, cần đo cả tình huống cache lạnh hoặc node mới, tải cao và tài nguyên hạn chế. Nếu môi trường production phụ thuộc autoscaler, hãy tính thời gian node mới sẵn sàng vào kịch bản xấu hợp lý.

## 9. Rollback cũng có downtime với Recreate

Với Recreate, rollback về image cũ vẫn là một lần thay phiên bản. Deployment phải dừng nhóm Pod hiện tại rồi tạo lại Pod của revision trước; vì vậy dịch vụ có thể tiếp tục gián đoạn. Hãy ước lượng rollback bằng cùng mô hình shutdown, scheduling, startup và readiness.

Có thể xem lịch sử và yêu cầu undo:

~~~bash
kubectl rollout history deployment/catalog
kubectl rollout undo deployment/catalog
kubectl rollout status deployment/catalog --timeout=5m
~~~

Nếu dùng image digest cụ thể, có thể cập nhật Deployment về digest cũ đã lưu trong release record. Sau rollback, xác minh image reference, số Pod Ready, endpoint và request thực tế. Không dựa vào một tag có thể bị ghi đè để nhận diện phiên bản trước.

Rollback ứng dụng không tự hoàn tác dữ liệu đã ghi hoặc database migration. Nếu phiên bản mới đã thay đổi schema, API, event hoặc dữ liệu, cần kiểm tra khả năng phiên bản cũ tiếp tục hoạt động. Với thay đổi schema, ưu tiên quy trình expand–migrate–contract: mở rộng schema tương thích trước, chuyển dữ liệu và code có kiểm soát, chỉ xóa cấu trúc cũ sau khi hết cửa sổ rollback.

Trước khi phát hành, ghi lại:

- Digest và cấu hình của phiên bản hiện tại.
- Thời gian rollback dự kiến và thời gian đã diễn tập.
- Điều kiện kích hoạt rollback, người ra quyết định và cách xác nhận phục hồi.
- Migration đã chạy, dữ liệu có thể bị ảnh hưởng và phương án phục hồi riêng.

## 10. Khi nào downtime Recreate có thể chấp nhận được?

Recreate có thể là lựa chọn phù hợp khi:

- Ứng dụng hoặc quy trình vận hành không cho phép hai phiên bản chạy đồng thời.
- Có cửa sổ bảo trì được phê duyệt và người dùng chấp nhận gián đoạn.
- Dịch vụ có thể dừng an toàn, không mất công việc đang xử lý hoặc đã có cơ chế lưu/tiếp tục công việc.
- Thời gian shutdown, startup và readiness đã được đo; tổng downtime nằm trong ngân sách cho phép.
- Có phương án rollback đã diễn tập và dữ liệu tương thích với phiên bản cũ.

Không nên chọn Recreate cho một API cần phục vụ liên tục chỉ vì manifest đơn giản. Nếu SLO không cho phép khoảng trống endpoint, hãy xem xét Rolling Update, Blue-Green hoặc Canary tùy khả năng chạy song song, tài nguyên và điều phối lưu lượng. Recreate cũng không tự giải quyết độc quyền tài nguyên bên ngoài; khóa, database migration và các workload khác cần được thiết kế riêng.

## 11. Bài thực hành: dự toán và kiểm chứng downtime

### Mục tiêu

Dùng một ứng dụng demo có ba replica để đo thời gian dừng khi cập nhật từ v1 sang v2 bằng Recreate, rồi diễn tập rollback. Thực hiện trong namespace thử nghiệm, có công cụ gửi request liên tục và quyền xem Pod/EndpointSlice.

### Nhiệm vụ

1. Ghi lại baseline: số replica Ready, image digest, tài nguyên, thời gian phản hồi và trạng thái endpoint.
2. Xác nhận startup, readiness và liveness probe đang phản ánh đúng ba trạng thái khác nhau.
3. Ghi log request liên tục qua đường truy cập giống người dùng.
4. Cập nhật sang v2 bằng chiến lược Recreate.
5. Ghi timestamp của các mốc shutdown, Pod cũ kết thúc, Pod mới khởi động, readiness và request thành công đầu tiên.
6. Tính downtime thực tế và so sánh với dự toán.
7. Lặp lại trong điều kiện image cache lạnh hoặc startup chậm hơn để quan sát độ biến thiên.
8. Thực hiện rollback về digest v1, đo lại downtime và xác nhận dữ liệu vẫn tương thích.
9. Viết nhận xét về mức downtime tối đa có thể xảy ra và biên an toàn cần dành.

### Bảng ghi số liệu

| Mốc đo | Timestamp | Thời gian kể từ mốc trước |
|---|---|---:|
| Bắt đầu cập nhật |  |  |
| Endpoint cũ cuối cùng ngừng phục vụ |  |  |
| Pod cũ cuối cùng kết thúc |  |  |
| Pod mới được lập lịch |  |  |
| Image pull và init hoàn tất |  |  |
| Ứng dụng khởi động xong |  |  |
| Readiness thành công |  |  |
| Request mới đầu tiên thành công |  |  |
| Đạt số replica Ready yêu cầu |  |  |
| Rollout hoàn tất |  |  |

### Câu hỏi phân tích

- Phần nào chiếm nhiều thời gian nhất: shutdown, scheduling/pull, startup, readiness hay routing?
- Có khoảng thời gian nào đang bị cộng hai lần trong dự toán không?
- Request bắt đầu thành công khi Pod đầu tiên Ready hay khi đủ số replica tối thiểu? Điều đó có đáp ứng SLO không?
- Nếu image chưa có cache hoặc node cần autoscale, downtime thay đổi ra sao?
- Nếu request đang xử lý kéo dài hơn grace period, người dùng thấy điều gì?
- Rollback có cùng thời gian với phát hành không? Yếu tố nào làm hai lần đo khác nhau?
- Database migration hoặc dữ liệu do v2 ghi có cho phép quay lại v1 không?

### Tiêu chí hoàn thành

- Có timeline với timestamp từ client và Kubernetes.
- Tính được time to first endpoint và time to required capacity.
- Giải thích được vai trò của startup, readiness, liveness và minReadySeconds.
- Dự toán có biên an toàn dựa trên nhiều lần đo, không dựa vào một lần chạy thuận lợi.
- Diễn tập rollback và xác minh endpoint, request, artifact cùng tính tương thích dữ liệu.

## 12. Checklist trước khi dùng Recreate

- [ ] Đã xác định ngân sách downtime theo SLO hoặc cửa sổ bảo trì.
- [ ] Đã đo thời gian drain và shutdown của Pod cũ.
- [ ] terminationGracePeriodSeconds đủ cho đường shutdown thực tế.
- [ ] preStop không tiêu thụ quá nhiều thời gian ân hạn.
- [ ] Ứng dụng xử lý SIGTERM và hoàn tất request đang chạy.
- [ ] Có đủ CPU/RAM, quota và node capacity để tạo nhóm Pod mới.
- [ ] Image có thể tải được; đã xem xét tình huống cache lạnh.
- [ ] Startup probe cho phép thời gian khởi động phù hợp.
- [ ] Readiness probe phản ánh khả năng phục vụ request thật.
- [ ] Đã kiểm tra EndpointSlice và đường truy cập thực tế.
- [ ] Có log/metric để phân biệt phiên bản cũ và mới.
- [ ] Đã lưu digest, cấu hình và lịch sử release trước đó.
- [ ] Đã kiểm tra migration và tương thích dữ liệu khi rollback.
- [ ] Đã diễn tập phát hành và rollback, có số đo downtime.

## 13. Tự đánh giá

Người học hoàn thành bài khi có thể giải thích rõ vì sao Recreate tạo ra khoảng gián đoạn, xác định được các giai đoạn tạo nên downtime và dùng số liệu để dự toán thời gian khôi phục. Cần phân biệt thời điểm request đầu tiên thành công với thời điểm toàn bộ replica sẵn sàng, hiểu giới hạn của probe và biết cách kiểm tra đường định tuyến thực tế.

**Sai lầm cần tránh:** cộng trùng preStop với termination grace period; coi container Running là đã sẵn sàng; dùng liveness thay readiness; coi minReadySeconds là thời gian chờ trước khi nhận traffic; lấy rollout completion làm downtime mà không xác định tiêu chí phục vụ; hoặc cho rằng rollback image có thể hoàn tác migration và dữ liệu.

Kết quả cuối cùng là một bảng dự toán downtime có số đo shutdown, scheduling/image pull, startup, readiness và routing, kèm biên an toàn cùng bằng chứng diễn tập rollback. Từ đó, nhóm có thể quyết định Recreate có đáp ứng yêu cầu dịch vụ hay cần một chiến lược triển khai khác.

