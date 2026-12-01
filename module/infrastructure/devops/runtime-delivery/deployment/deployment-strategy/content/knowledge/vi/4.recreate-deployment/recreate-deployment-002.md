# Phân biệt Recreate với thay đổi đồng loạt không kiểm soát

**Chương: Triển khai Recreate**

Bài học thuộc dịch vụ `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. Trong quy trình runtime delivery, Recreate là một chiến lược rollout do Kubernetes Deployment controller điều phối. Chiến lược này dừng các Pod của phiên bản hiện tại trước khi tạo Pod của phiên bản mới. Vì vậy, nó tạo ra một khoảng gián đoạn có chủ đích và có thể dự đoán trong kế hoạch phát hành.

Điểm cần phân biệt là **Recreate có trình tự, trạng thái mong muốn và cơ chế theo dõi rõ ràng**. Một thay đổi đồng loạt không kiểm soát thường tác động nhiều Pod hoặc tài nguyên cùng lúc mà không có kế hoạch về thứ tự, điều kiện sức khỏe, phạm vi ảnh hưởng và phục hồi. Cả hai đều có thể làm dịch vụ gián đoạn, nhưng chỉ Recreate là chính sách rollout được khai báo trong Deployment và thực thi bởi controller.

## 1. Recreate thực sự làm gì?

Deployment quản lý ReplicaSet; ReplicaSet duy trì số Pod theo cấu hình. Khi Pod template của Deployment thay đổi, Deployment controller tạo một revision mới và thực hiện rollout theo strategy được khai báo.

Với `type: Recreate`, trình tự tổng quát là:

1. Deployment yêu cầu giảm số Pod của ReplicaSet cũ về 0.
2. Các Pod cũ kết thúc theo cơ chế shutdown của Kubernetes, bao gồm thời gian graceful termination nếu được cấu hình.
3. Sau khi các Pod cũ đã kết thúc, Deployment mới bắt đầu tạo Pod từ ReplicaSet mới.
4. Pod mới khởi động, chạy startup/readiness checks và chỉ được Service đưa vào endpoint khi Ready.
5. Rollout hoàn tất khi Deployment đạt trạng thái mong muốn và các Pod mới trở nên khả dụng.

Sơ đồ thời gian:

~~~mermaid
flowchart TD
    A["Deployment đang chạy phiên bản A"] --> B["Thay đổi Pod template sang phiên bản B"]
    B --> C["Controller scale ReplicaSet A về 0"]
    C --> D["Pod A kết thúc"]
    D --> E["Khoảng thời gian không có Pod phục vụ"]
    E --> F["Controller tạo Pod B"]
    F --> G["Startup và readiness checks"]
    G --> H{"Pod B Ready và khả dụng?"}
    H -->|Chưa| G
    H -->|Rồi| I["Service đưa endpoint B vào phục vụ"]
    I --> J["Rollout hoàn tất"]
~~~

Trong khoảng từ khi Pod cũ ngừng phục vụ đến khi Pod mới Ready, Service có thể không có endpoint khả dụng. Request mới có thể thất bại hoặc timeout tùy client, load balancer và cơ chế retry. Do đó, Recreate thường có downtime và phải được chọn khi dịch vụ chấp nhận được khoảng gián đoạn này.

Recreate không có nghĩa là Kubernetes xóa Deployment rồi tạo lại từ đầu. Deployment, cấu hình selector và lịch sử ReplicaSet vẫn do controller quản lý. Điều được thay thế là các Pod thuộc revision cũ bằng Pod của revision mới theo thứ tự dừng trước, tạo sau.

## 2. Vì sao Recreate khác thay đổi đồng loạt không kiểm soát?

Cần phân biệt **kết quả nhìn thấy** và **cơ chế tạo ra kết quả**. Cả hai cách đều có thể khiến nhiều Pod ngừng hoạt động trong cùng một khoảng thời gian. Tuy nhiên, Recreate có một chính sách cụ thể trong đối tượng Deployment; thay đổi không kiểm soát thường là các thao tác rời rạc hoặc hàng loạt thiếu điều kiện vận hành.

| Khía cạnh | Recreate có kiểm soát | Thay đổi đồng loạt không kiểm soát |
|---|---|---|
| Chủ thể điều phối | Deployment controller và ReplicaSet | Người vận hành, script hoặc nhiều thao tác độc lập |
| Phạm vi | Pod thuộc Deployment được cập nhật | Có thể tác động nhầm nhiều workload, namespace hoặc node |
| Trình tự | Dừng Pod cũ trước, sau đó mới tạo Pod mới | Có thể xóa, restart hoặc đổi cấu hình đồng thời mà không có trình tự rõ |
| Phiên bản | Pod template mới xác định image và cấu hình của revision mới | Có thể trộn image, config hoặc secret khác nhau nếu cập nhật từng đối tượng không nhất quán |
| Health check | Pod mới phải qua readiness để được Service đưa vào endpoint | Có thể không chờ readiness hoặc không kiểm tra trạng thái sau thao tác |
| Theo dõi | Có Deployment revision, ReplicaSet, rollout status và events | Khó biết thao tác nào đã chạy, đối tượng nào đã đổi và còn thiếu bước nào |
| Phục hồi | Có thể dùng revision cũ để triển khai lại nếu lịch sử còn và dữ liệu tương thích | Phải tự xác định và hoàn tác từng thay đổi; có thể không biết trạng thái ban đầu |
| Tính lặp lại | Cùng manifest và image có thể áp dụng lại theo quy trình | Kết quả phụ thuộc thứ tự thao tác, script và trạng thái từng tài nguyên |

Ví dụ, khi cập nhật image trong Deployment có strategy Recreate, controller quản lý việc dừng revision cũ và tạo revision mới. Ngược lại, nếu người vận hành xóa đồng loạt Pod bằng selector rộng, sửa image trực tiếp ở nhiều manifest, thay ConfigMap hoặc Secret không theo kế hoạch rồi restart nhiều workload, hệ thống có thể rơi vào trạng thái khó xác định.

Một thao tác xóa Pod thuộc Deployment thường khiến ReplicaSet tạo Pod thay thế theo Pod template hiện tại. Điều đó **không tự tạo một release mới** và cũng không tương đương với Recreate. Nếu xóa tất cả Pod cùng lúc, workload vẫn phải chờ các Pod thay thế khởi động; nếu thao tác nhầm selector, có thể ảnh hưởng cả Pod của ứng dụng khác.

Thay đổi đồng loạt không kiểm soát không phải là một strategy của Kubernetes. Đó là cách vận hành thiếu cơ chế giới hạn phạm vi, trình tự, kiểm tra và phục hồi.

## 3. Recreate được khai báo trong Deployment như thế nào?

Ví dụ dưới đây mô tả một Deployment có ba replica. Khi Pod template thay đổi từ image phiên bản 1.8.0 sang 1.9.0, Deployment dùng Recreate để thay toàn bộ nhóm Pod cũ trước khi tạo nhóm mới.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory-api
  namespace: staging
spec:
  replicas: 3
  revisionHistoryLimit: 5
  progressDeadlineSeconds: 600
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: inventory-api
  template:
    metadata:
      labels:
        app: inventory-api
        version: "1.9.0"
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: api
          image: registry.example.com/inventory-api:1.9.0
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
~~~

Các điểm cần hiểu trong manifest:

- `strategy.type: Recreate` chọn trình tự dừng nhóm Pod cũ rồi mới tạo nhóm Pod mới.
- `replicas: 3` là số Pod mong muốn sau khi rollout hoàn tất. Trong khoảng chuyển đổi, số Pod phục vụ có thể giảm về 0.
- `revisionHistoryLimit` giữ lại số revision cũ để hỗ trợ xem lịch sử và rollback. Revision cũ có thể bị dọn khi vượt giới hạn.
- `progressDeadlineSeconds` giúp Deployment ghi nhận rollout không tiến triển trong thời gian quy định; nó không tự sửa lỗi ứng dụng hoặc tự bảo đảm rollback.
- `terminationGracePeriodSeconds` cho tiến trình thời gian kết thúc có kiểm soát. Ứng dụng nên ngừng nhận request mới, hoàn tất hoặc đóng các request đang chạy và đóng kết nối phù hợp.
- `startupProbe` dành cho ứng dụng khởi động chậm; `readinessProbe` quyết định Pod đã sẵn sàng nhận traffic chưa; `livenessProbe` phát hiện tiến trình bị kẹt hoặc không còn khỏe.

Với Recreate, các tham số `maxSurge` và `maxUnavailable` của RollingUpdate không điều khiển rollout. Không thể dùng chúng để giữ lại một phần Pod cũ trong lúc tạo Pod mới. Nếu yêu cầu là luôn có Pod cũ phục vụ trong khi Pod mới khởi động, cần xem xét Rolling Update hoặc một chiến lược routing khác.

Trong thực tế, nên dùng image tag bất biến hoặc image digest đã được xác nhận. Tag có thể bị ghi đè khiến cùng một manifest tham chiếu đến nội dung image khác nhau ở các thời điểm. Một release cần truy vết được chính xác image, commit, cấu hình và thời điểm triển khai.

## 4. Readiness giúp kiểm soát điều gì, và không kiểm soát điều gì?

Health checks giúp xác định Pod mới có thể tham gia phục vụ hay chưa. Chúng không xóa bỏ khoảng trống dịch vụ vốn có trong trình tự Recreate.

| Cơ chế | Vai trò trong Recreate | Giới hạn |
|---|---|---|
| Startup probe | Chờ ứng dụng hoàn tất khởi động trước khi các probe khác bắt đầu | Không giữ Pod cũ sống trong khi Pod mới khởi động |
| Readiness probe | Chỉ đưa Pod mới vào endpoint Service khi nó có thể nhận request | Nếu Pod mới không Ready, dịch vụ có thể tiếp tục không có endpoint |
| Liveness probe | Khởi động lại container khi tiến trình không còn hoạt động đúng theo điều kiện probe | Restart liên tục có thể kéo dài downtime |
| Graceful termination | Cho ứng dụng thời gian dừng nhận request và đóng kết nối | Không bảo đảm không có khoảng downtime giữa hai revision |
| Rollout status | Cho biết Deployment có tiến triển và đạt trạng thái mong muốn không | Không thay thế kiểm thử nghiệp vụ hoặc quan sát metrics |

Readiness endpoint nên phản ánh khả năng phục vụ request thực tế. Nếu ứng dụng cần nạp cấu hình, khởi tạo cache hoặc thiết lập kết nối database trước khi nhận request, readiness chỉ nên thành công sau khi các bước bắt buộc đã hoàn tất.

Liveness không nên kiểm tra sâu mọi dependency bên ngoài một cách máy móc. Khi database tạm thời chậm, nếu mọi Pod đều liveness-fail và restart, sự cố có thể lan rộng hơn. Hãy phân biệt lỗi tiến trình với lỗi phụ thuộc để tránh tạo vòng lặp restart.

Sau khi Pod Ready, cần kiểm tra thêm một request nghiệp vụ hoặc smoke test phù hợp. Một endpoint `/readyz` trả HTTP 200 chưa chứng minh luồng tạo đơn hàng, truy vấn dữ liệu hay xử lý message hoạt động đúng.

## 5. Kiểm soát phạm vi và quan sát rollout

Trước khi triển khai Recreate, người vận hành cần biết chính xác Deployment nào sẽ thay đổi và dịch vụ nào sẽ chịu downtime.

Quy trình kiểm soát đề xuất:

1. Xác định namespace, tên Deployment, selector và số replica hiện tại.
2. Ghi nhận image đang chạy, revision hiện tại, cấu hình liên quan và trạng thái Service.
3. Kiểm tra image mới đã được đẩy lên registry, có thể pull và đã qua kiểm thử.
4. Xác nhận thời gian bảo trì, người trực, thông báo cho bên liên quan và phương án phục hồi.
5. Kiểm tra database migration, API, message format và các dependency có tương thích với phiên bản mới không.
6. Áp dụng thay đổi trong phạm vi Deployment đã xác định.
7. Theo dõi quá trình kết thúc Pod cũ, tạo Pod mới và readiness.
8. Chạy smoke test, quan sát metrics/logs và xác nhận chỉ số nghiệp vụ.
9. Chỉ kết thúc đợt phát hành khi dịch vụ ổn định và có bằng chứng xác minh.

Một số lệnh chỉ đọc để kiểm tra trước và trong rollout:

~~~bash
kubectl get deployment inventory-api -n staging
kubectl describe deployment inventory-api -n staging
kubectl get replicasets -n staging -l app=inventory-api
kubectl get pods -n staging -l app=inventory-api -o wide
kubectl rollout history deployment/inventory-api -n staging
kubectl rollout status deployment/inventory-api -n staging --timeout=10m
kubectl get events -n staging --sort-by=.lastTimestamp
~~~

Áp dụng manifest đã được review:

~~~bash
kubectl apply -f inventory-api-deployment.yaml
~~~

Khi rollout chạy, có thể quan sát Pod và Deployment ở các terminal hoặc dashboard:

~~~bash
kubectl get pods -n staging -l app=inventory-api -w
kubectl get deployment inventory-api -n staging -w
~~~

Các tín hiệu cần quan sát:

- Số Pod cũ đã kết thúc và số Pod mới đang khởi động.
- Pod mới ở trạng thái Pending, ContainerCreating, Running, Ready hay CrashLoopBackOff.
- Image pull error, mount lỗi, thiếu quota hoặc thiếu tài nguyên node.
- Startup/readiness/liveness probe thất bại.
- Deployment condition và event báo rollout bị chặn.
- Error rate, latency, request timeout, số kết nối và chỉ số nghiệp vụ sau khi dịch vụ hoạt động lại.

Nếu rollout bị chậm, hãy xác định nguyên nhân từ Pod events, container logs, resource requests/limits, registry và dependency. Không xóa Pod liên tục hoặc sửa nhiều đối tượng cùng lúc khi chưa biết nguyên nhân; hành động đó có thể làm mất thêm dữ liệu chẩn đoán và kéo dài thời gian phục hồi.

## 6. Tình huống Recreate phù hợp và không phù hợp

**Có thể cân nhắc Recreate khi:**

- Workload chấp nhận khoảng downtime đã được lên lịch.
- Chỉ cho phép một phiên bản của tiến trình chạy tại một thời điểm, chẳng hạn ứng dụng có trạng thái hoặc tác vụ không hỗ trợ chạy song song.
- Việc hai phiên bản cùng truy cập tài nguyên dùng chung có thể gây xung đột và nhóm phát triển đã xác nhận dừng trước, chạy sau là yêu cầu đúng.
- Môi trường có tài nguyên hạn chế và không thể duy trì hai nhóm Pod trong quá trình chuyển phiên bản.
- Quy trình bảo trì đã có thông báo, kiểm thử và phương án khôi phục.

**Không nên chọn Recreate khi:**

- Dịch vụ yêu cầu gần như không downtime.
- Không có maintenance window hoặc không thể chấp nhận request thất bại trong lúc khởi động.
- Ứng dụng mới thường xuyên khởi động lâu hoặc cần thời gian warm-up đáng kể.
- Chưa có phương án xử lý khi image mới không khởi động được.
- Database migration không tương thích và có thể làm phiên bản cũ không chạy lại được.
- Không có telemetry đủ để xác định thời điểm dịch vụ phục hồi.

Ví dụ: một worker nội bộ chỉ được phép chạy một instance để tránh hai tiến trình cùng xử lý một batch có thể phù hợp với Recreate nếu có cơ chế khóa và phục hồi tác vụ. Một API thanh toán công khai có SLO nghiêm ngặt thường không phù hợp với khoảng downtime mặc định của Recreate; cần đánh giá Rolling Update, Blue-Green hoặc Canary cùng khả năng tương thích dữ liệu.

Recreate cũng không phải cách thay thế cho cơ chế leader election, distributed lock hoặc idempotency. Nếu yêu cầu chỉ một tiến trình được xử lý dữ liệu tại một thời điểm, ứng dụng vẫn cần bảo vệ tính đúng đắn đó khi có sự cố node, thao tác thủ công hoặc nhiều controller cùng tồn tại.

## 7. Rollback khi phiên bản mới không hoạt động

Recreate không tự động khôi phục revision cũ chỉ vì Pod mới không Ready. Khi nhóm Pod cũ đã kết thúc và nhóm mới gặp lỗi, dịch vụ có thể tiếp tục không khả dụng cho đến khi người vận hành quyết định rollback hoặc triển khai bản sửa lỗi.

Nếu Deployment còn giữ ReplicaSet cũ, có thể xem lịch sử và đưa Deployment về revision trước:

~~~bash
kubectl rollout history deployment/inventory-api -n staging
kubectl rollout undo deployment/inventory-api -n staging
kubectl rollout status deployment/inventory-api -n staging --timeout=10m
~~~

Sau khi rollback, kiểm tra:

- ReplicaSet cũ đã được scale lên và Pod cũ đã Ready chưa?
- Service đã có endpoint khỏe mạnh chưa?
- Image và cấu hình đang chạy có đúng revision dự kiến không?
- Error rate, latency và tỷ lệ thành công nghiệp vụ đã trở về mức chấp nhận chưa?
- Database, cache, message và file đã bị phiên bản mới thay đổi có còn tương thích với bản cũ không?

Rollback ứng dụng không tự động rollback dữ liệu. Nếu phiên bản mới đã chạy migration phá hủy hoặc thay đổi dữ liệu không thể đảo ngược, việc khôi phục image cũ có thể khiến ứng dụng cũ không đọc được dữ liệu. Vì vậy, thay đổi schema nên theo hướng tương thích mở rộng trước, chuyển logic đọc/ghi sau, và chỉ xóa cấu trúc cũ khi không còn phiên bản phụ thuộc.

Nếu revision cũ không còn trong lịch sử ReplicaSet, cần triển khai lại manifest và image đã lưu trong release record. Đây là lý do cần giữ artifact, image digest, cấu hình và thông tin revision trước khi bắt đầu.

Một rollback chỉ được xem là hoàn tất khi dịch vụ đã phục hồi và có bằng chứng từ health check, endpoint, metrics và kiểm thử nghiệp vụ. Lệnh undo thành công chỉ cho biết thao tác điều khiển đã được chấp nhận.

## 8. Những lỗi vận hành thường gặp

| Sai lầm | Hậu quả | Cách kiểm soát |
|---|---|---|
| Nghĩ Recreate là không downtime vì Kubernetes tự quản lý | Kế hoạch phát hành không dự trù thời gian dịch vụ không có endpoint | Xác định và thông báo maintenance window |
| Xóa Pod bằng selector rộng để “làm mới” ứng dụng | Có thể xóa nhầm workload hoặc làm tất cả replica cùng unavailable | Dùng manifest và đúng Deployment; xác minh selector trước thao tác |
| Không chờ Pod mới Ready | Kết thúc phát hành khi ứng dụng chưa thể phục vụ | Theo dõi rollout status và readiness |
| Liveness probe kiểm tra mọi dependency | Sự cố dependency có thể khiến nhiều Pod restart liên tục | Thiết kế probe theo đúng trách nhiệm của từng loại |
| Dùng image tag có thể bị ghi đè | Không xác định được chính xác binary đang chạy | Dùng tag bất biến hoặc digest |
| Xóa ReplicaSet cũ quá sớm | Mất đường rollback thuận tiện | Thiết lập revision history và lưu release artifact |
| Chỉ kiểm tra Pod Running | Container có thể Running nhưng chưa Ready hoặc nghiệp vụ lỗi | Kiểm tra endpoint, smoke test và metrics |
| Rollback code mà không kiểm tra schema | Phiên bản cũ có thể lỗi khi đọc dữ liệu mới | Duy trì tương thích schema trong giai đoạn chuyển đổi |

## 9. Bài thực hành: triển khai Recreate có kiểm soát

Thực hiện trong namespace lab hoặc staging có thể khôi phục. Không thực hiện thao tác gây gián đoạn trên production khi chưa có kế hoạch được phê duyệt.

**Bước 1 – Ghi nhận trạng thái ban đầu**

- Chọn một Deployment thử nghiệm có hai image phiên bản khác nhau.
- Ghi lại namespace, selector, replica, image, revision và endpoint Service.
- Gửi request kiểm tra định kỳ để quan sát thời gian gián đoạn.
- Ghi baseline về error rate và latency.

**Bước 2 – Khai báo Recreate**

- Đặt `strategy.type: Recreate` trong manifest Deployment.
- Kiểm tra selector khớp với nhãn Pod template.
- Xác nhận image mới tồn tại và có thể pull.
- Review readiness, startup, liveness probe và thời gian graceful termination.

**Bước 3 – Triển khai phiên bản mới**

- Cập nhật Pod template sang image phiên bản mới.
- Áp dụng manifest.
- Quan sát Pod cũ kết thúc trước khi Pod mới được tạo.
- Ghi lại thời điểm không còn endpoint, thời điểm Pod mới Ready và thời điểm request thành công trở lại.

**Bước 4 – Xác minh**

- Kiểm tra Deployment và ReplicaSet đã đạt trạng thái mong muốn.
- Xác nhận tất cả Pod mới chạy đúng image.
- Gọi endpoint sức khỏe và ít nhất một luồng nghiệp vụ đại diện.
- Đối chiếu error rate, latency và log trong toàn bộ khoảng phát hành.

**Bước 5 – Thử rollback trong lab**

- Ghi lại revision và image cũ trước khi thử.
- Đưa Deployment về revision cũ bằng rollout undo.
- Quan sát trình tự Recreate khi khôi phục.
- Xác nhận Pod cũ Ready, Service có endpoint và request nghiệp vụ hoạt động.
- Ghi nhận thời gian rollback và mọi thay đổi dữ liệu không được tự khôi phục.

### Phiếu ghi nhận

| Nội dung | Kết quả cần ghi |
|---|---|
| Deployment / namespace | Tên tài nguyên và phạm vi tác động |
| Revision cũ / mới | Revision, image tag hoặc digest |
| Trình tự rollout | Thời điểm Pod cũ kết thúc và Pod mới bắt đầu |
| Downtime đo được | Khoảng thời gian không có endpoint phục vụ và số request bị ảnh hưởng |
| Health checks | Startup, readiness, liveness và kết quả |
| Observability | Error rate, latency, logs, events và chỉ số nghiệp vụ |
| Tài nguyên | CPU, memory, replica và thời gian khởi động |
| Rollback | Revision được khôi phục, thời gian và kết quả kiểm chứng |
| Tương thích dữ liệu | Phiên bản cũ có hoạt động với dữ liệu sau phát hành không |

## 10. Tiêu chí xác định một lần Recreate được kiểm soát

Một lần triển khai Recreate được kiểm soát khi nhóm vận hành chứng minh được:

- Đúng Deployment, namespace và Pod selector được thay đổi.
- Pod template mới chỉ rõ image và cấu hình của release.
- Trình tự dừng revision cũ rồi tạo revision mới được theo dõi.
- Downtime đã được dự kiến và đo lường.
- Pod mới phải đạt readiness trước khi nhận traffic qua Service.
- Có logs, events, metrics và kiểm thử nghiệp vụ để xác nhận kết quả.
- Có image, manifest và revision cũ để khôi phục.
- Database và các dữ liệu dùng chung vẫn tương thích sau rollback.

Recreate là một lựa chọn triển khai có chủ đích khi dịch vụ chấp nhận dừng trong lúc thay phiên bản hoặc khi không thể chạy hai phiên bản đồng thời. Giá trị của nó nằm ở trình tự được Deployment controller quản lý, trạng thái mong muốn có thể kiểm tra và lịch sử rollout có thể truy vết. Khi thiếu phạm vi rõ ràng, health checks, quan sát và phương án phục hồi, một thao tác thay đổi hàng loạt có thể tạo ra downtime tương tự nhưng không có các điểm kiểm soát cần thiết.
