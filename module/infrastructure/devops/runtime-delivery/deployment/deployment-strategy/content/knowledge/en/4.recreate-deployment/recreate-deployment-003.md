# Xác định trường hợp chấp nhận gián đoạn hoặc không thể chạy hai phiên bản

> **Chương: Triển khai Recreate.** Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bài này giúp xác định khi nào **Recreate là lựa chọn phù hợp vì hệ thống có thể chấp nhận một khoảng bảo trì hoặc không thể để hai phiên bản cùng hoạt động**, đồng thời lập kế hoạch để khoảng gián đoạn được dự báo và kiểm soát.

## 1. Recreate là gì?

Recreate là chiến lược triển khai của Kubernetes Deployment trong đó các Pod thuộc phiên bản hiện tại được đưa về 0 trước khi Deployment tạo Pod cho phiên bản mới. Trong một lần rollout theo chiến lược này, Kubernetes chấm dứt nhóm Pod cũ rồi mới khởi tạo nhóm Pod mới. Vì vậy, dịch vụ có thể không có Pod sẵn sàng trong một khoảng thời gian.

Ví dụ với Deployment có ba replica:

```text
Trước khi phát hành
  v1: [Pod A] [Pod B] [Pod C]       Traffic -> v1

Giai đoạn dừng phiên bản cũ
  v1: [đang dừng] [đang dừng] [đang dừng]
  v2: chưa tạo
  Traffic -> không có backend sẵn sàng

Giai đoạn khởi động phiên bản mới
  v1: 0 Pod
  v2: [Starting] [Starting] [Starting]
  Traffic -> chờ readiness

Sau khi phiên bản mới sẵn sàng
  v1: 0 Pod
  v2: [Ready] [Ready] [Ready]       Traffic -> v2
```

Trong manifest Deployment, lựa chọn này được khai báo bằng:

```yaml
spec:
  strategy:
    type: Recreate
```

Kubernetes không chủ động duy trì Pod cũ phục vụ trong khi Pod mới khởi động như Rolling Update. Recreate do đó **chấp nhận khoảng gián đoạn ở tầng workload**. Thời gian gián đoạn mà người dùng thực sự thấy còn phụ thuộc vào cách Service, Ingress, load balancer, DNS, client retry và trang bảo trì được cấu hình.

Recreate không phải là lệnh xóa toàn bộ cluster rồi tạo lại. Deployment vẫn quản lý ReplicaSet, revision và trạng thái rollout. Nó cũng không tự động sao lưu database, xử lý migration, bảo vệ giao dịch đang chạy hay khôi phục dữ liệu khi bản mới gặp lỗi.

## 2. Khi nào nên chọn Recreate?

Chọn Recreate khi có ít nhất một lý do kỹ thuật hoặc vận hành rõ ràng khiến việc chạy đồng thời hai phiên bản không phù hợp, và tổ chức đã chấp nhận downtime trong một cửa sổ xác định.

### 2.1. Ứng dụng không tương thích khi hai phiên bản cùng chạy

Một số ứng dụng có trạng thái hoặc giao thức nội bộ không được thiết kế để nhiều phiên bản khác nhau cùng truy cập:

- Hai phiên bản dùng chung một file dữ liệu cục bộ nhưng khác định dạng, cùng ghi có thể làm hỏng file.
- Bản mới thay đổi giao thức nội bộ hoặc cấu trúc message theo cách mà bản cũ không thể đọc.
- Một tiến trình dùng singleton state trong bộ nhớ hoặc cơ chế leader không có fencing, khiến hai phiên bản cùng chạy có thể xử lý trùng công việc.
- Ứng dụng chỉ hỗ trợ một phiên bản đang hoạt động vì ràng buộc của thư viện, runtime hoặc nhà cung cấp.

Trong các trường hợp này, Recreate giúp bảo đảm nhóm Pod cũ được dừng trước khi nhóm Pod mới được tạo trong rollout của Deployment. Tuy vậy, nếu hệ thống có nhiều worker, scheduler hoặc dịch vụ độc lập cùng sử dụng trạng thái chung, chỉ đổi chiến lược của một Deployment chưa đủ để bảo đảm toàn hệ thống không chạy hai phiên bản.

### 2.2. Tài nguyên hoặc thiết bị chỉ cho phép một nhóm tiến trình sử dụng

Ví dụ:

- Một tiến trình cần độc quyền thiết bị phần cứng hoặc cổng kết nối.
- Ứng dụng sử dụng giấy phép phần mềm giới hạn một instance hoạt động.
- Một tác vụ cần khóa độc quyền trên hệ thống bên ngoài.
- Một workload gắn với tài nguyên lưu trữ có quy tắc attach/detach hoặc quyền truy cập đặc biệt.

Recreate có thể giảm khả năng phiên bản cũ và mới cùng tranh chấp tài nguyên. Nhưng phải kiểm tra vòng đời thực tế của tài nguyên: Pod cũ đã kết thúc, tiến trình đã nhả lock, volume đã detach và thiết bị đã sẵn sàng cho tiến trình mới hay chưa.

Không nên suy luận rằng `ReadWriteOnce` đồng nghĩa chỉ có đúng một Pod được mount volume. Trong Kubernetes, access mode này chủ yếu giới hạn quyền read-write theo node; nhiều Pod trên cùng node vẫn có thể dùng volume tùy driver. Nếu cần ràng buộc một Pod, xem xét `ReadWriteOncePod` khi CSI driver và cluster hỗ trợ, đồng thời xác minh quy tắc của storage backend.

### 2.3. Không đủ tài nguyên để chạy đồng thời hai phiên bản

Một node hoặc cluster nhỏ có thể không đủ CPU/RAM để chạy nhóm Pod mới trong khi nhóm cũ vẫn chiếm tài nguyên. Rolling Update với `maxSurge` có thể không xếp lịch được Pod mới; Blue-Green cần duy trì hai nhóm workload nên còn tốn tài nguyên hơn.

Recreate giải phóng tài nguyên của nhóm cũ trước khi tạo nhóm mới, vì vậy thường giảm nhu cầu tài nguyên tăng thêm trong lúc rollout. Đổi lại, dịch vụ phải chờ nhóm mới được lập lịch, tải image, khởi động và vượt qua readiness check. Nếu node không đủ tài nguyên ngay cả cho nhóm mới, Recreate cũng sẽ thất bại.

### 2.4. Có cửa sổ bảo trì được chấp thuận

Recreate thường phù hợp với:

- Công cụ nội bộ chỉ dùng trong giờ hành chính và có thể bảo trì ban đêm.
- Hệ thống báo cáo/batch chạy theo lịch, có thể tạm dừng giữa hai chu kỳ.
- Dịch vụ ít quan trọng có SLO cho phép một lượng downtime đã được tính toán.
- Ứng dụng cũ không thể thay đổi ngay để hỗ trợ rolling deployment.

Phải xác định rõ người dùng nào bị ảnh hưởng, thời điểm bắt đầu/kết thúc, cách thông báo và hành vi của request trong cửa sổ bảo trì. “Chỉ mất vài phút” không phải là tiêu chí nghiệm thu nếu chưa có số đo.

### 2.5. Ưu tiên cách vận hành đơn giản, ít thành phần điều phối

Recreate không cần bộ điều phối traffic theo tỷ lệ như Canary và không cần giữ hai môi trường chạy song song như Blue-Green. Với hệ thống nhỏ, ít người dùng và có thể bảo trì, quy trình đơn giản có thể giảm chi phí vận hành.

Tuy nhiên, đơn giản về rollout không đồng nghĩa rủi ro tổng thể thấp. Một lỗi startup, image không tải được hoặc migration kéo dài sẽ khiến downtime vượt cửa sổ. Phải có kiểm tra trước phát hành và phương án phục hồi.

## 3. Khi nào không nên chọn Recreate?

| Điều kiện của dịch vụ | Vì sao Recreate không phù hợp |
| --- | --- |
| API công khai phải tiếp tục nhận request trong toàn bộ quá trình phát hành | Khoảng không có backend Ready có thể làm request lỗi hoặc timeout |
| Hệ thống có SLO rất nghiêm ngặt và error budget không đủ cho downtime dự kiến | Một lần rollout có thể tiêu thụ vượt ngân sách lỗi |
| Không có cửa sổ bảo trì và người dùng không chấp nhận gián đoạn | Không có thời gian để dừng toàn bộ phiên bản cũ |
| Khởi động lại mất nhiều thời gian hoặc cần warm cache lâu | Khoảng trống phục vụ kéo dài |
| Tác vụ đang chạy không thể dừng an toàn | Có nguy cơ mất, xử lý trùng hoặc làm sai lệch công việc |
| Không có phương án khôi phục nếu migration làm thay đổi dữ liệu | Rollback ứng dụng có thể không khôi phục được chức năng |
| Hệ thống cần triển khai theo tỷ lệ traffic và quan sát nhóm nhỏ trước | Recreate chuyển workload sang phiên bản mới sau giai đoạn dừng, không phải cơ chế Canary |

Nếu yêu cầu là không gián đoạn, hãy ưu tiên thiết kế để hai phiên bản tương thích trong một khoảng chuyển tiếp, sau đó cân nhắc Rolling Update, Blue-Green hoặc Canary. Nếu thực sự không thể chạy hai phiên bản đồng thời, cần thay đổi kiến trúc hoặc thương lượng cửa sổ bảo trì; không có cấu hình Recreate nào vừa bảo đảm không chạy đồng thời vừa bảo đảm luôn có backend thay thế trong khoảng chuyển đổi.

## 4. Đánh giá downtime trước khi quyết định

Downtime cần được đo từ góc nhìn luồng nghiệp vụ. Với Recreate, có thể ước lượng:

```text
Downtime dự kiến =
    thời gian drain và dừng phiên bản cũ
  + thời gian chờ tài nguyên / attach volume
  + thời gian tải image (nếu chưa có trên node)
  + thời gian khởi động ứng dụng
  + thời gian readiness và warm-up
  + thời gian cập nhật endpoint / load balancer
  + thời gian kiểm thử giao dịch trước khi mở lại traffic
```

Đây là mô hình lập kế hoạch, không phải công thức đảm bảo chính xác. Một số công việc có thể diễn ra chồng lấp hoặc đã được chuẩn bị trước; số đo thực tế phải lấy từ log, metric và kiểm thử bên ngoài.

### 4.1. Ví dụ tính cửa sổ bảo trì

Giả sử dịch vụ có thời gian dừng và khởi động như sau:

| Công đoạn | Thời gian dự kiến |
| --- | ---: |
| Hoàn tất request và dừng Pod cũ | 30 giây |
| Lập lịch, attach volume và tải image | 45 giây |
| Khởi động process | 40 giây |
| Readiness và warm-up | 35 giây |
| Cập nhật routing và kiểm thử smoke | 20 giây |
| **Tổng thời gian dự kiến** | **170 giây (2 phút 50 giây)** |

Đội vận hành không nên thông báo cửa sổ chỉ 2 phút 50 giây. Cần cộng biên dự phòng cho node thiếu tài nguyên, registry chậm, volume detach lâu, dependency khởi động chậm và thao tác rollback. Có thể lập kế hoạch cửa sổ 10 phút dựa trên số liệu thử nghiệm, nhưng con số phải được hiệu chỉnh bằng percentile và diễn tập thực tế.

Đo tối thiểu:

- Thời điểm request nghiệp vụ cuối cùng của phiên bản cũ thành công.
- Thời điểm phiên bản cũ không còn nhận request mới.
- Thời điểm Pod mới bắt đầu Ready.
- Thời điểm request nghiệp vụ đầu tiên của phiên bản mới thành công.
- Thời điểm tỷ lệ lỗi và latency trở lại trong ngưỡng bình thường.

Nếu Pod Ready lúc 10:05 nhưng giao dịch tạo đơn đầu tiên thành công lúc 10:07, downtime nghiệp vụ kết thúc lúc 10:07. Không nên lấy riêng thời điểm Pod Ready làm mốc phục hồi.

### 4.2. Đối chiếu SLO và error budget

Nếu SLO khả dụng được tính theo thời gian trong 30 ngày, ngân sách downtime tham khảo là:

| SLO | Ngân sách downtime trong 30 ngày |
| --- | ---: |
| 99,5% | 3 giờ 36 phút |
| 99,9% | 43 phút 12 giây |
| 99,95% | 21 phút 36 giây |
| 99,99% | Khoảng 4 phút 19 giây |

Ví dụ, một dịch vụ có SLO 99,9% đã dùng 30 phút error budget vì sự cố trước đó. Nếu lần Recreate dự kiến cần 5 phút downtime và còn biên dự phòng cho rollback, nhóm phải kiểm tra ngân sách còn lại trước khi phê duyệt.

Các số trên chỉ áp dụng cho SLO dựa trên thời gian khả dụng với kỳ đo 30 ngày. Nếu SLI tính theo request thành công, cần tính error budget theo số request đủ điều kiện; không thể đổi thẳng thành số phút khi traffic thay đổi theo giờ.

## 5. So sánh Recreate với các chiến lược khác

| Tiêu chí | Recreate | Rolling Update | Blue-Green | Canary |
| --- | --- | --- | --- | --- |
| Hai phiên bản cùng chạy | Tránh overlap trong rollout của Deployment | Có giai đoạn cùng tồn tại | Có hai môi trường cùng tồn tại | Có bản ổn định và bản thử nghiệm cùng tồn tại |
| Downtime | Có khoảng trống phục vụ | Có thể gần như không gián đoạn nếu đủ replica và readiness | Có thể chuyển gần như không gián đoạn | Có thể gần như không gián đoạn |
| Tài nguyên bổ sung | Thấp, không chủ động tạo surge | Tăng theo `maxSurge` | Cao, thường cần hai môi trường | Tăng theo quy mô Canary và hệ thống điều phối |
| Phạm vi ảnh hưởng khi bản mới lỗi | Có thể ảnh hưởng toàn dịch vụ trong lúc phục hồi | Tăng dần theo số Pod mới | Có thể ảnh hưởng lớn sau cutover; chuyển lại môi trường cũ nếu còn tương thích | Có thể giới hạn ở nhóm nhận traffic Canary |
| Độ phức tạp | Thấp đến vừa | Vừa | Vừa đến cao | Cao |
| Điều kiện quan trọng | Chấp nhận downtime, không cần overlap | Phiên bản tương thích và có capacity | Có thể chạy song song, routing chuyển được | Có traffic splitting và metric theo phiên bản |

Recreate thường phù hợp khi yêu cầu “không được chạy đồng thời hai phiên bản” là ràng buộc thật sự. Nếu chỉ lo ngại thiếu tài nguyên, hãy so sánh chi phí downtime với chi phí tăng node hoặc giảm `maxSurge`. Với dịch vụ quan trọng, mua thêm capacity có thể rẻ hơn nhiều so với lỗi giao dịch trong thời gian dừng.

## 6. Các điều kiện cần kiểm tra trước khi dùng Recreate

### 6.1. Xác nhận downtime được chấp nhận

Ghi rõ:

- SLO/SLA và error budget còn lại.
- Thời lượng bảo trì tối đa và biên dự phòng.
- Người dùng, API hoặc chức năng bị ảnh hưởng.
- Request đang xử lý được hoàn tất, retry hay hủy theo quy tắc nào.
- Ai phê duyệt, ai trực theo dõi và ai quyết định rollback.
- Cách hiển thị maintenance page hoặc phản hồi có thể retry cho client.

Không giả định load balancer sẽ tự hiển thị trang bảo trì. Khi Service không còn endpoint Ready, một số gateway trả 503, một số trả 502 hoặc timeout. Nếu cần thông báo thân thiện, phải cấu hình maintenance response ở lớp có thể hoạt động độc lập với workload đang dừng.

### 6.2. Kiểm tra khả năng dừng ứng dụng an toàn

Ứng dụng cần xử lý SIGTERM và dừng nhận công việc mới trước khi process kết thúc. Với HTTP server, cần ngừng nhận request mới, hoàn tất request đang chạy trong giới hạn cho phép, đóng kết nối và flush log. Với worker, cần hoàn tất hoặc đưa message về queue theo semantics của hệ thống.

Kubernetes dùng `terminationGracePeriodSeconds` để giới hạn thời gian chờ Pod kết thúc. Nếu process không dừng trong thời gian này, kubelet có thể gửi SIGKILL. Chọn giá trị quá ngắn có thể làm mất công việc; quá dài làm cửa sổ bảo trì kéo dài. `preStop` hook, nếu có, tiêu thụ trong cùng khoảng thời gian grace period.

### 6.3. Kiểm tra dependency và startup

Trước khi dừng bản cũ, xác nhận:

- Image mới đã tồn tại trong registry, đúng digest và node có thể pull.
- Secret, ConfigMap, service account và quyền truy cập đã sẵn sàng.
- Database, queue, DNS và dịch vụ phụ thuộc có thể phục vụ bản mới.
- Resource requests/limits phù hợp với node capacity.
- Startup probe đủ thời gian cho ứng dụng khởi động bình thường.
- Readiness probe chỉ trả thành công khi ứng dụng thực sự nhận được request nghiệp vụ.
- Có smoke test từ đường truy cập tương tự người dùng.

Readiness probe không thay thế kiểm thử giao dịch. Nếu endpoint readiness chỉ kiểm tra process sống, Pod có thể Ready trong khi không kết nối được database hoặc không thực hiện được nghiệp vụ.

### 6.4. Kiểm tra dữ liệu và migration

Recreate tránh chạy hai phiên bản ứng dụng cùng lúc trong rollout, nhưng không làm cho database tự tương thích. Trước khi phát hành:

1. Xác định migration nào cần chạy và có khóa/giữ bảng trong bao lâu.
2. Đánh giá migration có thể chạy khi ứng dụng đã dừng hay cần bước chuẩn bị trước.
3. Xác định backup/snapshot, RPO và thời gian phục hồi.
4. Kiểm tra phiên bản cũ có đọc được schema sau migration không nếu cần rollback.
5. Nếu migration không thể đảo ngược, chuẩn bị forward-fix hoặc phục hồi dữ liệu được phê duyệt.

Nếu bản mới xóa cột mà phiên bản cũ cần, rollback image cũ sẽ không khôi phục cột đã mất. Recreate không biến migration phá hủy thành migration an toàn.

### 6.5. Kiểm tra tài nguyên và lưu trữ

Xác nhận cluster có đủ tài nguyên cho toàn bộ replica mới sau khi Pod cũ dừng. Kiểm tra quota, node selector, affinity, taint/toleration, topology spread, image pull secret và storage attach. Nếu workload dùng PVC, dự trù thời gian detach/attach và quyền truy cập.

Với tài nguyên độc quyền hoặc lock ngoài Kubernetes, cần cơ chế fencing/lease để bảo đảm phiên bản cũ thực sự mất quyền thao tác trước khi phiên bản mới tiếp quản. Chỉ dựa vào việc Pod hiển thị `Terminating` hay biến mất khỏi danh sách chưa chắc đã chứng minh hệ thống ngoài đã nhả tài nguyên.

## 7. Cấu hình Deployment Recreate trên Kubernetes

Ví dụ dưới đây triển khai ba replica của `orders-api`. Các image, endpoint và ngưỡng là minh họa; cần thay bằng giá trị của hệ thống thực tế.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  revisionHistoryLimit: 5
  progressDeadlineSeconds: 600
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.com/team/orders-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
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
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 512Mi
```

Các trường có ý nghĩa:

- `strategy.type: Recreate`: yêu cầu Deployment dừng nhóm Pod hiện tại trước khi tạo nhóm Pod mới trong rollout.
- `replicas: 3`: sau rollout, controller hướng tới ba Pod; trong khoảng dừng có thể không có Pod Ready nào.
- `revisionHistoryLimit`: giữ một số ReplicaSet cũ để hỗ trợ xem lịch sử và rollback; đây không phải backup image hoặc database.
- `progressDeadlineSeconds`: giới hạn thời gian Deployment được đánh giá là đang tiến triển trước khi báo điều kiện tiến triển thất bại. Nó không tự rollback.
- `terminationGracePeriodSeconds`: cho ứng dụng thời gian xử lý shutdown.
- `startupProbe`: dành cho ứng dụng khởi động chậm.
- `readinessProbe`: kiểm soát thời điểm Pod được xem là sẵn sàng nhận traffic.
- `livenessProbe`: phát hiện process bị kẹt và cần khởi động lại. Không nên biến lỗi phụ thuộc tạm thời thành restart loop bằng cách kiểm tra quá nhiều dịch vụ ngoài trong liveness.

Không khai báo `maxSurge` hoặc `maxUnavailable` trong chiến lược Recreate; hai trường này thuộc cấu hình RollingUpdate.

Service có thể tiếp tục giữ selector ổn định:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: production
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
```

Trong giai đoạn không có Pod Ready phù hợp, EndpointSlice của Service sẽ không có backend sẵn sàng cho traffic mới. Ingress hoặc gateway phía trước có thể trả lỗi tùy cấu hình. Nếu cần trang bảo trì, triển khai response đó ở gateway/CDN hoặc một backend độc lập.

### 7.1. Những điều cấu hình không tự bảo đảm

- `terminationGracePeriodSeconds` không tự làm ứng dụng graceful shutdown; code phải xử lý tín hiệu dừng.
- `readinessProbe` không tự kiểm tra toàn bộ nghiệp vụ; endpoint phải phản ánh đúng khả năng phục vụ.
- `progressDeadlineSeconds` không tự khôi phục phiên bản trước.
- `revisionHistoryLimit` không bảo đảm image cũ còn trong registry hoặc database có thể rollback.
- PodDisruptionBudget chủ yếu kiểm soát eviction tự nguyện qua Eviction API; không phải cơ chế ngăn Deployment controller thực hiện rollout Recreate theo chiến lược đã khai báo.
- Recreate trên Deployment không phải một bảo đảm độc quyền cho mọi workload khác đang truy cập cùng database, volume, queue hoặc thiết bị.

Nếu workload thực chất là stateful service, cần chọn controller và cơ chế update phù hợp. StatefulSet có `updateStrategy` riêng như `RollingUpdate` hoặc `OnDelete`; không thể đặt `strategy.type: Recreate` của Deployment vào StatefulSet. Với singleton stateful workload, phải thiết kế quy trình stop/start, storage và fencing riêng.

## 8. Quy trình phát hành Recreate có kiểm soát

### Giai đoạn A — Chuẩn bị

1. Chốt release ID, source commit và image digest.
2. Xác minh image pull được trên cluster và cấu hình production đã tồn tại.
3. Kiểm tra migration, backup, schema compatibility và kế hoạch dữ liệu.
4. Đo thời gian startup/health check của phiên bản mới trên staging.
5. Kiểm tra capacity, PVC, quota và dependency.
6. Chốt maintenance window, người trực, thông báo và tiêu chí rollback.
7. Lưu release hiện tại cùng image/config revision để có thể phục hồi.

### Giai đoạn B — Bắt đầu cửa sổ bảo trì

1. Thông báo hoặc bật maintenance response ở gateway nếu cần.
2. Ngừng nhận công việc mới; drain kết nối và worker theo thiết kế ứng dụng.
3. Xác nhận tác vụ quan trọng đã hoàn tất hoặc được đưa về trạng thái có thể retry.
4. Ghi lại baseline error rate, latency và trạng thái dữ liệu trước khi thay đổi.

### Giai đoạn C — Thực hiện rollout

Áp dụng manifest đã được review:

```bash
kubectl apply -f orders-api-deployment.yaml
kubectl rollout status deployment/orders-api -n production --timeout=10m
kubectl get deployment,replicaset,pods -n production -l app=orders-api -o wide
```

Quan sát:

- Pod cũ đã kết thúc và tài nguyên độc quyền đã được nhả.
- Pod mới được lập lịch trên node phù hợp.
- Image pull thành công, container khởi động không crash loop.
- Startup và readiness probe đạt.
- Số replica Ready đạt mục tiêu.
- Service/EndpointSlice và Ingress đã nhận backend mới.

Nếu rollout vượt thời gian dự kiến, không tiếp tục mở traffic chỉ vì Pod đã được tạo. Kiểm tra Events, Pod conditions, image pull, volume attach, resource pressure và log ứng dụng.

### Giai đoạn D — Xác minh nghiệp vụ và kết thúc bảo trì

1. Chạy smoke test qua đường truy cập thực tế.
2. Thực hiện một giao dịch kiểm thử an toàn, kiểm tra kết quả và dữ liệu.
3. Theo dõi error rate, latency, saturation, queue lag và log.
4. Xác nhận các chức năng trọng yếu hoạt động.
5. Chỉ tắt maintenance response khi các tiêu chí nghiệm thu đạt.
6. Ghi thời gian downtime thực tế, kết quả và release ID.

## 9. Rollback khi bản mới không hoạt động

Với Deployment, có thể xem lịch sử và revision:

```bash
kubectl rollout history deployment/orders-api -n production
kubectl describe deployment/orders-api -n production
```

Nếu phiên bản trước đã được xác minh còn tương thích với trạng thái dữ liệu hiện tại, có thể hoàn nguyên Pod template:

```bash
kubectl rollout undo deployment/orders-api -n production
kubectl rollout status deployment/orders-api -n production --timeout=10m
kubectl get pods -n production -l app=orders-api -o wide
```

Rollback theo revision cụ thể:

```bash
kubectl rollout history deployment/orders-api -n production
kubectl rollout undo deployment/orders-api -n production --to-revision=3
```

Recreate cũng áp dụng khi rollback template: Pod phiên bản mới sẽ bị dừng trước khi Pod phiên bản cũ được tạo lại. Vì vậy rollback có thể tạo thêm một khoảng downtime. Hãy tính thời gian này vào RTO và cửa sổ bảo trì.

### 9.1. Khi nào không được rollback ứng dụng ngay?

Không nên chỉ chạy `rollout undo` khi:

- Migration đã xóa/đổi dữ liệu mà bản cũ không hiểu.
- Bản mới đã ghi event/message theo schema không tương thích.
- Secret hoặc credential cũ đã bị thu hồi.
- Image cũ đã bị xóa khỏi registry hoặc không còn được phép tải.
- Bản cũ có lỗi bảo mật nghiêm trọng hoặc phụ thuộc đã ngừng hoạt động.

Trong các trường hợp này, chọn forward-fix, phục hồi dữ liệu hoặc quy trình ứng phó đã phê duyệt. Rollback mã ứng dụng không đồng nghĩa rollback database. Trước khi phát hành, cần biết điều kiện nào cho phép quay lại và điều kiện nào buộc phải sửa tiến về phía trước.

## 10. Tình huống thực tế để quyết định

### Tình huống A — Ứng dụng desktop gateway nội bộ

Một dịch vụ nội bộ có một Deployment, chỉ được dùng trong giờ làm việc. Bản mới thay đổi định dạng file cache dùng chung; hai phiên bản cùng truy cập cache có thể làm hỏng dữ liệu. Đội vận hành có cửa sổ bảo trì 15 phút vào ban đêm và đã có thể xóa/tạo lại cache.

**Đánh giá:** Recreate phù hợp nếu thời gian dừng, khởi tạo và warm cache nằm trong cửa sổ 15 phút. Trước khi triển khai cần drain request, bảo đảm không còn tiến trình cũ sử dụng file, lưu cache cần thiết hoặc xác nhận cache có thể tái tạo, rồi kiểm tra giao dịch sau khi chạy.

### Tình huống B — API thanh toán công khai

API có SLO 99,99%, phục vụ 24/7 và không được ngừng nhận giao dịch. Phiên bản mới chỉ sửa logic tính phí, có thể tương thích ngược với schema và message hiện tại.

**Đánh giá:** Recreate không phù hợp vì downtime dự kiến có thể vượt ngân sách lỗi. Rolling Update hoặc Canary phù hợp hơn nếu đủ capacity, readiness và quan sát theo phiên bản. Cần thử nghiệm tương thích trước khi phát hành.

### Tình huống C — Worker có license độc quyền

Một worker xử lý file cần license chỉ cho phép một instance hoạt động. Công việc có thể tạm dừng trong 5 phút, queue giữ message và worker hỗ trợ graceful shutdown. Phiên bản cũ và mới không được cùng giữ license.

**Đánh giá:** Recreate có thể phù hợp. Cần dừng nhận message, đợi worker hoàn tất hoặc trả message về queue, xác nhận license đã được nhả rồi mới khởi tạo bản mới. Kiểm tra idempotency để xử lý an toàn khi message được gửi lại.

### Tình huống D — Dịch vụ singleton dùng PVC

Một workload chỉ có một Pod và ghi vào volume. Nhóm nghĩ rằng chọn Recreate sẽ bảo đảm volume không bị hai Pod ghi đồng thời.

**Đánh giá:** Chưa đủ căn cứ. Phải xác minh access mode, CSI driver, quy tắc attach/detach và việc ứng dụng đóng file sạch. Nếu cần độc quyền theo Pod, xem xét `ReadWriteOncePod` khi được hỗ trợ và dùng fencing/lock ở tầng dữ liệu. Nếu đây là stateful workload, đánh giá StatefulSet hoặc controller phù hợp thay vì áp dụng Deployment một cách máy móc.

## 11. Bài thực hành: lập kế hoạch Recreate

### Bối cảnh

Một ứng dụng quản lý báo cáo nội bộ có ba replica trên Kubernetes. Phiên bản mới thay đổi cấu trúc cache cục bộ. Hai phiên bản không thể cùng sử dụng cache; ứng dụng có thể dừng trong tối đa 10 phút vào ban đêm. Cluster không đủ tài nguyên để chạy sáu Pod, nhưng có đủ tài nguyên để chạy ba Pod sau khi nhóm cũ dừng.

Thông tin thử nghiệm trên staging:

| Công đoạn | Thời gian đo |
| --- | ---: |
| Drain và dừng Pod cũ | 25 giây |
| Lập lịch và tải image | 40 giây |
| Khởi động ứng dụng | 55 giây |
| Readiness và warm cache | 70 giây |
| Smoke test | 30 giây |

### Nhiệm vụ

1. Xác định vì sao Rolling Update có nguy cơ không phù hợp.
2. Tính thời gian dự kiến từ khi bắt đầu dừng Pod cũ đến khi smoke test xong.
3. Đề xuất biên dự phòng cho maintenance window 10 phút.
4. Liệt kê kiểm tra cần hoàn tất trước khi dừng nhóm Pod cũ.
5. Chọn các probe và thời gian graceful shutdown phù hợp.
6. Viết tiêu chí mở lại traffic sau khi bản mới Ready.
7. Xác định điều kiện rollback và thời gian rollback dự kiến.

### Gợi ý lời giải

Tổng thời gian theo số đo staging là 220 giây (3 phút 40 giây). Cửa sổ 10 phút còn 6 phút 20 giây cho biến động và thao tác phục hồi; nhóm vẫn cần xác minh phân bố thời gian thực tế qua nhiều lần chạy. Rolling Update không phù hợp nếu hai phiên bản cùng truy cập cache có thể làm hỏng dữ liệu và cluster không đủ capacity cho surge. Recreate có thể được chọn vì downtime đã được chấp thuận và nhóm cũ cần dừng trước khi nhóm mới khởi động.

Trước khi phát hành phải xác nhận cache có thể xóa/tái tạo, request đang chạy đã drain, image/config mới sẵn sàng, node đủ tài nguyên và có phương án khôi phục. Chỉ mở traffic khi đủ replica Ready, smoke test thành công và giao dịch nghiệp vụ không lỗi. Nếu bản mới thất bại, quay lại release trước khi dữ liệu/cache bị thay đổi theo cách không tương thích; nếu đã có thay đổi không thể đảo ngược, dùng phương án forward-fix hoặc phục hồi đã phê duyệt.

## 12. Checklist quyết định và vận hành

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Có lý do thật sự không thể chạy hai phiên bản cùng lúc? | Tài liệu về cache, schema, lock, license, thiết bị hoặc protocol |
| Người dùng có chấp nhận downtime? | SLO/SLA, error budget, phê duyệt maintenance window |
| Cửa sổ có đủ dài? | Số đo drain, scheduling, startup, readiness, warm-up, smoke test và rollback |
| Ứng dụng dừng an toàn? | SIGTERM handling, graceful shutdown, worker drain, idempotency |
| Tài nguyên sẵn sàng? | Node capacity, quota, image, PVC và dependency |
| Cấu hình mới hợp lệ? | Image digest, ConfigMap, Secret reference, manifest đã review |
| Dữ liệu có thể phục hồi? | Migration plan, backup, RPO, schema compatibility, forward-fix |
| Có thể xác nhận bản mới hoạt động? | Readiness, smoke test và metric nghiệp vụ |
| Có thể quay lại? | Artifact/config cũ, release ID, dữ liệu tương thích, thời gian rollback |
| Có người chịu trách nhiệm? | Người trực, người quyết định dừng/mở traffic, kênh thông báo |

Chỉ chọn Recreate khi các câu hỏi quan trọng đã có câu trả lời và downtime nằm trong giới hạn được chấp nhận. Nếu không thể chứng minh điều đó, chưa nên bắt đầu rollout.

## Ghi nhớ

Recreate là lựa chọn hợp lý khi tổ chức **chấp nhận khoảng gián đoạn có kế hoạch** hoặc ứng dụng có ràng buộc thực tế khiến hai phiên bản không thể cùng hoạt động. Chiến lược này tiết kiệm tài nguyên surge và giữ quy trình rollout đơn giản, nhưng downtime có thể bao gồm cả thời gian dừng, lập lịch, tải image, khởi động, readiness, warm-up và xác minh nghiệp vụ.

Trước khi dùng, hãy chứng minh ba điều: lý do không thể chạy song song là có thật; downtime và rollback nằm trong ngân sách đã duyệt; dữ liệu cùng tài nguyên có thể chuyển giao an toàn giữa phiên bản cũ và mới. Kubernetes có thể điều phối thứ tự dừng/tạo Pod, còn tính đúng đắn của ứng dụng, database và quy trình phục hồi vẫn cần được thiết kế và kiểm chứng riêng.
