# Hiểu cơ chế dừng phiên bản cũ rồi khởi chạy phiên bản mới

Recreate là chiến lược triển khai theo nguyên tắc **dừng toàn bộ workload của phiên bản cũ trước, sau đó mới tạo workload cho phiên bản mới**. Trong khoảng chuyển tiếp, dịch vụ có thể không có Pod hoặc instance sẵn sàng nhận request. Vì vậy Recreate thường tạo downtime có chủ đích; đổi lại, cách vận hành tương đối đơn giản, không cần duy trì hai phiên bản của cùng một Deployment cùng phục vụ và thường cần ít tài nguyên bổ sung hơn các phương án chạy song song.

Chiến lược này phù hợp khi ứng dụng không thể chạy đồng thời hai phiên bản, cần độc quyền một tài nguyên, hoặc tổ chức đã chấp nhận cửa sổ bảo trì. Người vận hành phải dự tính thời gian dừng, khởi động, kiểm tra sức khỏe và khôi phục; đồng thời xác minh rằng dữ liệu vẫn dùng được nếu phải quay lại phiên bản cũ.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả đúng thứ tự dừng phiên bản cũ và tạo phiên bản mới trong Recreate.
2. Giải thích vì sao Recreate thường gây downtime và cách ước lượng khoảng gián đoạn.
3. Cấu hình `strategy.type: Recreate` trong Kubernetes Deployment và theo dõi quá trình rollout.
4. Chuẩn bị readiness/health check, graceful shutdown, dữ liệu và phương án rollback.
5. Nhận diện tình huống phù hợp và các trường hợp không nên dùng Recreate.

## 1. Recreate hoạt động như thế nào?

Giả sử dịch vụ `orders-api` đang chạy ba Pod phiên bản `v1`. Khi cập nhật Pod template sang `v2`, Recreate thực hiện theo trình tự khái quát:

1. Controller bắt đầu thu hồi các Pod thuộc ReplicaSet cũ.
2. Các Pod cũ kết thúc theo quy trình shutdown và thời gian grace period được cấu hình.
3. Khi các Pod cũ đã bị xóa, Deployment mới bắt đầu tạo Pod từ template `v2`.
4. Pod mới được lập lịch, tải image nếu cần, khởi động container và thực hiện các health check.
5. Khi Pod mới đạt trạng thái Ready, Service có thể đưa Pod đó vào danh sách endpoint phục vụ traffic.

```text
Thời gian  ─────────────────────────────────────────────────────>

Phiên bản v1   [Pod 1 phục vụ] [Pod 2 phục vụ] [Pod 3 phục vụ]
               [dừng Pod 1]   [dừng Pod 2]     [dừng Pod 3]

Endpoint       [còn endpoint khỏe] [không còn endpoint v1]
                                      |<-- downtime -->|

Phiên bản v2                                      [Pod mới khởi động]
                                                  [startup/health check]
                                                  [Ready và phục vụ]
```

Trong giai đoạn không còn endpoint cũ khỏe nhưng endpoint mới chưa sẵn sàng, request có thể bị từ chối, timeout hoặc phải chờ ở tầng phía trước. Thời điểm bắt đầu downtime thực tế phụ thuộc lúc endpoint cũ cuối cùng ngừng nhận traffic; thời điểm kết thúc phụ thuộc lúc endpoint mới được công bố và các thành phần định tuyến cập nhật.

### 1.1. Recreate trong Kubernetes Deployment

Kubernetes Deployment hỗ trợ Recreate thông qua trường `spec.strategy.type`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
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
      containers:
        - name: api
          image: registry.example.com/orders-api:2.4.0
          ports:
            - name: http
              containerPort: 8080
```

Khi Pod template thay đổi, Deployment controller dừng các Pod của ReplicaSet cũ trước khi tạo Pod cho phiên bản mới. Trong lúc đó, số Pod sẵn sàng của Deployment có thể giảm về 0. Recreate không sử dụng các tham số `maxSurge` và `maxUnavailable`; hai tham số này thuộc chiến lược RollingUpdate.

Điểm cần hiểu chính xác: Recreate áp dụng cho quá trình thay Pod template của Deployment đó. Nó không dừng mọi workload khác trong namespace hoặc cluster. Một Deployment khác, Job, CronJob hay hệ thống bên ngoài vẫn có thể chạy phiên bản hoặc tiến trình liên quan. Nếu yêu cầu là tuyệt đối không có hai tiến trình truy cập cùng tài nguyên, cần kiểm soát cả các workload và tác nhân bên ngoài Deployment.

### 1.2. Trình tự vòng đời Pod và thời gian chờ

Khi Pod bị xóa, Kubernetes đánh dấu Pod đang kết thúc, thực hiện lifecycle hook nếu có và gửi tín hiệu kết thúc tới tiến trình trong container. Tiến trình nên xử lý `SIGTERM`, ngừng nhận request mới, hoàn tất hoặc đóng kết nối đang xử lý và thoát trong thời gian grace period. Nếu tiến trình không kết thúc đúng hạn, container có thể bị buộc dừng.

`terminationGracePeriodSeconds` xác định thời gian cho quá trình kết thúc có kiểm soát. Hook `preStop`, nếu cấu hình, chạy trong khoảng grace period này. Thời gian grace period quá ngắn có thể làm request đang xử lý bị cắt; quá dài có thể kéo dài thời gian giải phóng tài nguyên và làm tăng downtime trước khi Pod mới được tạo. Cần đo thời gian shutdown thực tế để đặt giá trị phù hợp.

Khi Pod mới được tạo, trạng thái `Running` chưa có nghĩa là ứng dụng sẵn sàng. Image có thể cần tải, ứng dụng cần nạp cấu hình, mở kết nối database, warm cache hoặc hoàn tất startup. Readiness probe nên chỉ báo thành công khi ứng dụng thực sự có thể nhận request hợp lệ.

## 2. Downtime và tài nguyên trong Recreate

### 2.1. Ước lượng thời gian gián đoạn

Một cách ước lượng thực tế là phân rã thời gian chuyển đổi thành các phần:

\[
T_{outage} \approx T_{stop} + T_{schedule} + T_{startup} + T_{ready} + T_{routing}
\]

Trong đó:

- `T_stop`: thời gian drain, kết thúc request đang chạy và dừng Pod cũ.
- `T_schedule`: thời gian Kubernetes tìm node phù hợp và cấp phát Pod mới.
- `T_startup`: thời gian kéo image, khởi tạo container và ứng dụng.
- `T_ready`: thời gian để các probe và kiểm tra phụ thuộc xác nhận ứng dụng sẵn sàng.
- `T_routing`: thời gian Service, proxy hoặc load balancer cập nhật endpoint và bắt đầu chuyển request đến Pod mới.

Công thức chỉ là mô hình lập kế hoạch. Một số giai đoạn có thể chồng lấp hoặc phụ thuộc vào nền tảng; cần đo trên hệ thống thực tế. Với Recreate, không có Pod cũ của Deployment tiếp tục phục vụ trong khi Pod mới khởi động, nên các khoảng chờ sau khi phiên bản cũ dừng thường biểu hiện trực tiếp thành downtime.

Ví dụ, nếu dừng Pod cũ mất 15 giây, scheduling và startup mất 35 giây, kiểm tra readiness mất 10 giây và cập nhật định tuyến mất 5 giây, thời gian gián đoạn ước tính khoảng 65 giây. Hãy lấy số liệu từ nhiều lần triển khai và dùng mức bảo thủ để lập kế hoạch cửa sổ bảo trì.

### 2.2. Nhu cầu tài nguyên

Recreate thường giảm nhu cầu chạy song song hai phiên bản của cùng Deployment. Với ba Pod cũ và ba Pod mới, hệ thống không cần giữ sáu Pod của hai phiên bản đó cùng hoạt động trong giai đoạn cập nhật. Tuy nhiên, cần lưu ý:

- Pod cũ có thể còn chiếm CPU, memory và tài nguyên node trong lúc graceful shutdown.
- Pod mới vẫn cần đủ capacity để được lập lịch sau khi Pod cũ kết thúc.
- Image lớn, node thiếu dung lượng hoặc quota bị giới hạn có thể làm `T_schedule` và `T_startup` tăng đáng kể.
- Nếu có workload khác tranh chấp tài nguyên, việc dừng Pod cũ không đảm bảo Pod mới sẽ lập lịch ngay.
- Recreate không loại bỏ nhu cầu dự phòng capacity cho vận hành bình thường, autoscaling, daemon hoặc các workload dùng chung.

Vì vậy, Recreate thường cần ít tài nguyên bổ sung trong thời điểm rollout hơn Blue-Green, nhưng đổi lại phải chấp nhận khoảng trống phục vụ và phụ thuộc vào tốc độ cấp phát phiên bản mới.

### 2.3. Đánh đổi chính

| Tiêu chí | Đặc điểm của Recreate |
| --- | --- |
| Downtime | Thường có; kéo dài từ khi phiên bản cũ ngừng phục vụ đến khi phiên bản mới Ready và nhận traffic |
| Tài nguyên bổ sung | Thường thấp hơn cách chạy song song hai phiên bản của cùng workload |
| Đồng thời hai phiên bản | Deployment không tạo phiên bản mới cho đến khi Pod cũ bị dừng theo quy trình Recreate |
| Độ phức tạp | Cấu hình đơn giản; cần quy trình bảo trì, kiểm tra và phục hồi rõ ràng |
| Phạm vi lỗi | Có thể ảnh hưởng toàn bộ dịch vụ khi phiên bản mới không khởi động hoặc không đạt health check |
| Rollback | Có thể triển khai lại template cũ nhưng thường gây thêm một lần gián đoạn |

## 3. Khi nào nên và không nên dùng Recreate?

### 3.1. Trường hợp phù hợp

Recreate là ứng viên hợp lý khi một hoặc nhiều điều kiện sau đúng:

- Ứng dụng chỉ hỗ trợ một phiên bản hoạt động tại một thời điểm, ví dụ không tương thích giữa các phiên bản do giao thức nội bộ hoặc cấu trúc file dùng chung.
- Tiến trình cần độc quyền tài nguyên như thiết bị, file lock, thư mục ghi cục bộ hoặc một tác vụ singleton; cần xác minh phạm vi độc quyền trước khi dựa vào Recreate.
- Tổ chức đã có maintenance window và downtime nằm trong mức chấp nhận được.
- Dịch vụ ít người dùng hoặc có thể chuyển sang read-only, hàng đợi hoặc trang bảo trì trong thời gian chuyển đổi.
- Môi trường development, test, demo hoặc workload nội bộ không yêu cầu phục vụ liên tục.
- Tài nguyên hạn chế khiến việc chạy đồng thời hai phiên bản không khả thi, trong khi người dùng chấp nhận thời gian dừng.

### 3.2. Trường hợp nên cân nhắc chiến lược khác

Không nên chọn Recreate nếu:

- Dịch vụ có yêu cầu availability cao và không có cửa sổ downtime được chấp thuận.
- API giao dịch hoặc luồng xử lý quan trọng không có cơ chế xếp hàng, retry an toàn hoặc thông báo gián đoạn.
- Thời gian khởi động mới dài, cần warm-up phức tạp hoặc phụ thuộc bên ngoài thường không ổn định.
- Không thể xác định thời gian phục hồi trong giới hạn bảo trì.
- Rollback cần quay lại ngay nhưng bản cũ không tương thích với dữ liệu mới.

Trong những trường hợp này, Rolling Update có thể phù hợp nếu hai phiên bản tương thích khi chạy cùng lúc; Blue-Green nếu cần kiểm tra toàn bộ môi trường mới và có tài nguyên dự phòng; Canary nếu cần mở traffic dần và có routing/metrics hỗ trợ. Lựa chọn cuối cùng vẫn phải dựa trên yêu cầu downtime, capacity, rủi ro và dữ liệu.

### 3.3. Recreate không phải cơ chế khóa tài nguyên toàn hệ thống

Recreate đảm bảo trình tự thay Pod template trong một Deployment theo chiến lược đã chọn. Nó không tự bảo đảm chỉ có một tiến trình trên toàn cluster hoặc toàn bộ hệ thống. Ví dụ:

- Một CronJob có thể khởi chạy cùng chương trình trong lúc Deployment đang thay phiên bản.
- Một Deployment khác có thể vẫn truy cập cùng database hoặc file share.
- Một tiến trình bên ngoài Kubernetes có thể giữ lock hoặc thực hiện migration.
- Pod cũ có thể chưa thoát nếu shutdown kéo dài hoặc bị kẹt ở trạng thái terminating.

Nếu ứng dụng yêu cầu độc quyền thực sự, hãy dùng thêm cơ chế khóa phân tán, lease, leader election hoặc ràng buộc ở tầng tài nguyên; xác định hành vi khi mất kết nối và khi lock hết hạn. Không coi `strategy: Recreate` là distributed lock.

## 4. Cấu hình Recreate có health check và shutdown phù hợp

Manifest sau minh họa một Deployment có ba replica, Recreate, startup/readiness/liveness probe và thời gian kết thúc có kiểm soát:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  strategy:
    type: Recreate
  minReadySeconds: 5
  progressDeadlineSeconds: 600
  revisionHistoryLimit: 5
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
          image: registry.example.com/orders-api:2.4.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            failureThreshold: 3
```

Các trường có ý nghĩa:

- `strategy.type: Recreate`: dừng Pod của phiên bản cũ trước khi tạo Pod cho template mới.
- `minReadySeconds`: yêu cầu Pod mới duy trì trạng thái Ready đủ thời gian trước khi Deployment xem là Available.
- `progressDeadlineSeconds`: giới hạn thời gian Deployment được phép không tiến triển trước khi báo điều kiện rollout thất bại. Kubernetes không tự động rollback chỉ vì vượt deadline.
- `revisionHistoryLimit`: số ReplicaSet cũ được giữ lại cho lịch sử rollout; không thay thế việc lưu image và cấu hình cần thiết để khôi phục.
- `terminationGracePeriodSeconds`: khoảng thời gian cho ứng dụng kết thúc có kiểm soát khi Pod bị xóa.
- `startupProbe`: cho ứng dụng thời gian khởi động; khi startup probe chưa thành công, liveness và readiness chưa bắt đầu kiểm tra theo chu kỳ bình thường.
- `readinessProbe`: quyết định Pod đã sẵn sàng nhận traffic hay chưa.
- `livenessProbe`: phát hiện tiến trình bị kẹt cần khởi động lại; không nên dùng liveness để kiểm tra dependency tạm thời mà ứng dụng không thể tự khắc phục.

Các endpoint `/health/startup`, `/ready` và `/health/live` là ví dụ. Ứng dụng phải triển khai đúng hành vi cho từng endpoint; không sao chép cấu hình nếu endpoint không tồn tại hoặc trả kết quả không phản ánh sức khỏe thực tế.

Service có thể định tuyến đến Pod Ready thông qua selector tương ứng:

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
```

Trong giai đoạn không có Pod Ready, Service không có endpoint sẵn sàng cho ứng dụng. Cấu hình probe đúng giúp Service ngừng gửi traffic đến Pod không khỏe, nhưng không tạo ra phiên bản dự phòng trong lúc Recreate.

## 5. Chuẩn bị shutdown và bảo vệ request đang xử lý

### 5.1. Graceful shutdown

Ứng dụng nên xử lý tín hiệu kết thúc theo trình tự có kiểm soát:

1. Nhận tín hiệu `SIGTERM` khi container được dừng.
2. Ngừng nhận request hoặc công việc mới.
3. Cho request đang xử lý hoàn tất trong giới hạn thời gian cho phép.
4. Đóng connection pool, flush dữ liệu cần thiết và giải phóng lock.
5. Thoát trước khi hết `terminationGracePeriodSeconds`.

Nếu ứng dụng không hỗ trợ graceful shutdown, việc xóa Pod có thể cắt request đang xử lý hoặc để lại tác vụ dở dang. Cần kiểm thử với request kéo dài, stream, WebSocket, consumer queue và tác vụ nền, không chỉ request HTTP ngắn.

### 5.2. Readiness và liveness có mục đích khác nhau

Readiness xác định Pod có thể nhận request. Khi Pod không Ready hoặc đang kết thúc, endpoint controller sẽ loại Pod khỏi các endpoint phục vụ phù hợp. Liveness xác định tiến trình có bị kẹt đến mức cần restart hay không. Startup probe bảo vệ ứng dụng khởi động chậm khỏi bị liveness kiểm tra quá sớm.

Một lỗi cấu hình thường gặp là readiness trả thành công ngay khi process mở port, dù ứng dụng chưa kết nối được database hoặc chưa nạp xong cấu hình. Khi đó traffic có thể đến quá sớm. Ngược lại, readiness phụ thuộc vào mọi dịch vụ bên ngoài có thể khiến tất cả Pod đồng loạt NotReady khi một dependency tạm thời chập chờn. Hãy định nghĩa readiness theo khả năng phục vụ request thực tế và cách hệ thống xử lý dependency lỗi.

### 5.3. Cân nhắc queue và retry

Nếu client gọi API trong thời gian downtime, cần xác định hành vi:

- Trả lỗi có thể retry kèm backoff và jitter.
- Đưa công việc vào queue trước khi gọi dịch vụ đang bảo trì.
- Trả trang bảo trì hoặc trạng thái tạm thời rõ ràng.
- Dùng idempotency key để tránh tạo giao dịch trùng khi client retry.

Retry quá nhanh có thể làm tăng tải khi dịch vụ vừa khởi động. Hàng đợi cũng cần giới hạn dung lượng, thời gian lưu và chính sách xử lý message lỗi. Recreate không tự giải quyết các vấn đề này; chúng là phần thiết kế khả năng phục hồi của hệ thống.

## 6. Dữ liệu, migration và rollback

### 6.1. Dừng phiên bản cũ không có nghĩa dữ liệu tự an toàn

Vì Recreate không chủ động chạy hai phiên bản trong cùng Deployment đồng thời, một số xung đột tương thích runtime có thể tránh được. Tuy nhiên, database và dữ liệu bền vững vẫn tồn tại xuyên suốt quá trình phát hành. Migration sai có thể khiến phiên bản mới lỗi khi khởi động hoặc khiến phiên bản cũ không thể chạy lại.

Trước khi triển khai, xác định:

- Migration có thay đổi schema, index, constraint, kiểu dữ liệu hoặc quyền truy cập không?
- Có cần backup và đã kiểm tra khả năng restore chưa?
- Migration có thể chạy lại an toàn hay không nếu job bị gián đoạn?
- Dữ liệu đã ghi bởi phiên bản mới có thể được phiên bản cũ đọc không?
- Có message, event, cache hoặc file nào thay đổi định dạng không?
- Nếu không thể rollback schema, có phương án forward-fix hoặc phục hồi dữ liệu được duyệt không?

### 6.2. Expand, migrate, contract

Ngay cả khi Recreate không chạy hai phiên bản đồng thời, lộ trình mở rộng rồi thu hẹp schema vẫn giúp giảm rủi ro:

1. **Expand:** thêm cấu trúc mới mà ứng dụng hiện tại vẫn hoạt động được.
2. **Migrate:** chuyển ứng dụng và dữ liệu sang cấu trúc mới; xác minh dữ liệu và các consumer.
3. **Contract:** chỉ xóa cấu trúc cũ sau khi xác nhận không còn thành phần phụ thuộc và thời gian rollback đã kết thúc.

Nếu ứng dụng thực sự không tương thích với schema trung gian, cần một quy trình migration có cửa sổ riêng và đánh giá kỹ khả năng phục hồi. Không chạy migration không thể đảo ngược trước khi có bản backup/restore đã xác minh và quyết định được phê duyệt.

### 6.3. Rollback Recreate

Nếu phiên bản mới không đạt health check hoặc smoke test, có thể đưa Deployment về revision trước:

```bash
kubectl -n production rollout history deployment/orders-api
kubectl -n production rollout undo deployment/orders-api
kubectl -n production rollout status deployment/orders-api --timeout=300s
```

Theo dõi Pod và kiểm tra lại dịch vụ:

```bash
kubectl -n production get pods -l app=orders-api
kubectl -n production get endpoints orders-api
kubectl -n production describe deployment orders-api
```

Lệnh `rollout undo` thay lại Pod template theo revision trước. Với Recreate, quá trình quay lại cũng phải dừng Pod phiên bản mới rồi khởi chạy Pod cũ, do đó có thể phát sinh thêm downtime. Rollback workload không tự đảo ngược database migration, message đã phát, giao dịch đã ghi hoặc tác động lên hệ thống bên ngoài.

Nếu ReplicaSet cũ không còn trong lịch sử, image cũ không còn truy cập được hoặc cấu hình phụ thuộc đã thay đổi, lệnh rollback có thể không đưa dịch vụ về trạng thái hoạt động. Cần lưu image digest, manifest, cấu hình và migration tương ứng với từng bản phát hành.

### 6.4. Rollback hay forward-fix?

Rollback phù hợp khi phiên bản cũ còn an toàn và tương thích với dữ liệu hiện tại. Forward-fix có thể phù hợp hơn khi migration không thể đảo ngược nhưng có thể sửa lỗi nhanh bằng một phiên bản mới. Quyết định phải dựa trên tình trạng dữ liệu, mức ảnh hưởng và thời gian phục hồi, không chỉ dựa trên việc lệnh `rollout undo` có chạy được hay không.

## 7. Thực hành triển khai Recreate trên Kubernetes

### 7.1. Trước khi bắt đầu

Trong môi trường lab hoặc cluster được phép thử nghiệm:

1. Xác nhận đúng cluster và namespace.
2. Kiểm tra Deployment hiện tại, số replica, image và trạng thái Pod.
3. Xác định image phiên bản mới và cũ; bảo đảm cả hai đều có thể tải.
4. Kiểm tra readiness/startup probe và thời gian shutdown.
5. Xác định cửa sổ downtime và người quan sát.
6. Chuẩn bị smoke test, metrics và lệnh rollback.

Các lệnh quan sát ban đầu:

```bash
kubectl config current-context
kubectl -n production get deployment orders-api
kubectl -n production get pods -l app=orders-api -o wide
kubectl -n production get service orders-api
```

### 7.2. Cập nhật phiên bản

Sau khi xác nhận Change ID và cửa sổ phát hành, cập nhật image:

```bash
kubectl -n production set image deployment/orders-api api=registry.example.com/orders-api:2.4.0
kubectl -n production rollout status deployment/orders-api --timeout=600s
```

Trong lúc rollout, quan sát Pod cũ kết thúc và Pod mới được tạo:

```bash
kubectl -n production get pods -l app=orders-api -w
```

Không coi lệnh `set image` thành công là bằng chứng bản mới đã phục vụ. Kiểm tra rollout hoàn tất, Pod Ready, Service có endpoint và smoke test qua đường truy cập thực tế.

### 7.3. Kiểm tra sau phát hành

Xác minh tối thiểu:

- Deployment đạt số replica mong muốn và không còn rollout chưa hoàn tất.
- Pod mới Ready, không lặp restart hoặc báo lỗi image/config.
- Service có endpoint khỏe.
- Smoke test các luồng quan trọng thành công.
- Tỷ lệ lỗi, latency, tài nguyên và dependency không vượt ngưỡng.
- Log không có lỗi migration, quyền truy cập hoặc mất kết nối.

Các lệnh hỗ trợ:

```bash
kubectl -n production rollout status deployment/orders-api
kubectl -n production get deployment orders-api
kubectl -n production get pods -l app=orders-api
kubectl -n production get endpoints orders-api
kubectl -n production rollout history deployment/orders-api
```

Nếu có vấn đề, pause các thay đổi tiếp theo, đánh giá dữ liệu và kích hoạt rollback hoặc forward-fix theo runbook đã duyệt.

## 8. Recreate trên nền tảng cloud

Tên gọi và cơ chế cụ thể khác nhau giữa các nền tảng. Mô hình tương đương Recreate thường là **stop-first replacement**: dừng nhóm instance hoặc task cũ, sau đó mới tạo nhóm instance/task mới từ image hay revision mới. Khi áp dụng, hãy xác minh nền tảng có thực sự chờ workload cũ kết thúc trước khi tạo workload mới hay có cơ chế thay thế song song mặc định.

Các thành phần cần kiểm tra trên cloud:

- **Compute/service scheduler:** chính sách thay thế instance/task, thời gian drain và giới hạn số workload cùng lúc.
- **Load balancer:** khi nào instance bị đưa khỏi target pool, thời gian deregistration delay và health check.
- **Network/DNS:** thời gian cập nhật route, cache DNS và kết nối persistent.
- **Storage:** volume có được detach/attach an toàn không, file lock và quyền sở hữu dữ liệu ra sao.
- **Secrets/config:** phiên bản secret, biến môi trường và cấu hình có khớp artifact đã duyệt không.
- **Monitoring:** dashboard, log, alert và metrics theo revision để xác nhận phiên bản mới hoạt động.

Đừng suy luận chỉ từ nhãn “replace” hoặc “recreate” trong giao diện cloud. Đọc chính sách rollout của dịch vụ, thử trong staging và đo xem instance cũ có còn nhận traffic khi instance mới bắt đầu chạy hay không.

## 9. Tình huống vận hành

### Tình huống A — Ứng dụng nội bộ có cửa sổ bảo trì

Một công cụ báo cáo chỉ được sử dụng giờ hành chính. Đội vận hành có thể bảo trì lúc 22:00 và người dùng chấp nhận downtime tối đa năm phút. Phiên bản mới cần thay đổi một thư viện không tương thích khi chạy song song.

**Phân tích:** Recreate có thể phù hợp nếu đã đo thời gian dừng, startup và smoke test dưới năm phút. Cần thông báo người dùng, chuẩn bị image cũ, kiểm tra dữ liệu và dành buffer cho rollback. Nếu thời gian đo được vượt giới hạn, phải chọn khung giờ khác hoặc thay đổi thiết kế ứng dụng.

### Tình huống B — Dịch vụ API có yêu cầu hoạt động liên tục

API nhận giao dịch cả ngày, client không có retry an toàn và SLA không cho phép downtime trong lúc phát hành.

**Phân tích:** Recreate không phù hợp vì sẽ tạo khoảng thời gian không có endpoint phục vụ. Rolling Update có thể là lựa chọn nếu hai phiên bản tương thích; Blue-Green hoặc Canary có thể phù hợp khi cần kiểm soát traffic và có capacity/routing. Cần kiểm tra graceful shutdown và dữ liệu cho dù dùng chiến lược nào.

### Tình huống C — Ứng dụng dùng tài nguyên độc quyền

Một tiến trình nội bộ ghi vào thiết bị hoặc file share chỉ cho phép một writer tại một thời điểm. Hai phiên bản cùng chạy có thể gây hỏng dữ liệu.

**Phân tích:** Recreate giảm khả năng hai Pod thuộc Deployment cùng chạy trong lúc đổi template, nhưng phải kiểm tra Pod cũ đã thực sự giải phóng thiết bị/file lock trước khi tiến trình mới bắt đầu. Nếu có tiến trình ngoài Deployment, cần cơ chế khóa hoặc điều phối độc quyền riêng.

### Tình huống D — Phiên bản mới khởi động nhưng không Ready

Sau khi Recreate dừng bản cũ, Pod mới liên tục restart vì không kết nối được database. `rollout status` hết timeout.

**Phân tích:** Không tiếp tục chờ vô hạn. Kiểm tra events, logs, secret, network policy và trạng thái database; xác định lỗi do cấu hình hay migration. Nếu bản cũ tương thích dữ liệu và có thể phục hồi, thực hiện rollback theo runbook. Ghi nhận thời gian downtime và nguyên nhân để điều chỉnh readiness, kiểm tra trước phát hành hoặc capacity.

## 10. Checklist Recreate

### Trước triển khai

- [ ] Downtime được chấp thuận và có maintenance/change window phù hợp.
- [ ] Image mới và image cũ còn truy cập được; artifact đã được kiểm thử.
- [ ] Deployment, namespace, cluster và selector được xác nhận đúng.
- [ ] Capacity đủ để lập lịch phiên bản mới sau khi Pod cũ dừng.
- [ ] Startup/readiness/liveness probe phản ánh đúng trạng thái ứng dụng.
- [ ] Ứng dụng xử lý SIGTERM và request đang chạy; grace period đã được đo.
- [ ] Migration, backup/restore và tương thích dữ liệu đã được đánh giá.
- [ ] Smoke test, dashboard, alert, người trực và rollback plan sẵn sàng.

### Trong triển khai

- [ ] Xác nhận đúng image và Change ID trước thao tác.
- [ ] Theo dõi Pod cũ kết thúc và Pod mới được tạo.
- [ ] Theo dõi scheduling, startup, readiness, restart và events.
- [ ] Không bỏ qua health check chỉ để kết thúc rollout trong cửa sổ.
- [ ] Nếu không đạt tiêu chí, dừng và quyết định rollback/forward-fix theo runbook.

### Sau triển khai

- [ ] Deployment hoàn tất và đủ replica Ready.
- [ ] Service có endpoint khỏe; smoke test thành công.
- [ ] Metrics, log và KPI nghiệp vụ nằm trong ngưỡng.
- [ ] Ghi nhận downtime thực tế, image digest, kết quả và mọi sai lệch.
- [ ] Xác nhận bản cũ có thể khôi phục hoặc ghi rõ điều kiện không thể rollback.

## 11. Bài tập thực hành

### Bài tập 1 — Tính downtime

Một Deployment có bốn Pod. Thời gian dừng Pod cũ tối đa 12 giây, scheduling và kéo image mất 18 giây, startup mất 20 giây, readiness mất 8 giây và cập nhật routing mất 4 giây. Ước lượng downtime theo mô hình của bài học. Nếu change window chỉ cho phép 45 giây downtime, bạn có chọn Recreate không?

**Gợi ý:** cộng các khoảng thời gian theo giả định không chồng lấp để có ước lượng bảo thủ. So sánh với giới hạn 45 giây, sau đó bổ sung sai số đo và buffer rollback. Không chỉ dựa vào một lần chạy thử.

### Bài tập 2 — Chọn probe

Ứng dụng mất 90 giây để nạp cấu hình và kết nối database. Sau khi mở port, nó vẫn chưa thể tạo đơn trong 20 giây tiếp theo. Hãy xác định startup, readiness và liveness nên phản ánh điều gì.

**Gợi ý:** startup cho phép ứng dụng có thời gian khởi động; readiness chỉ thành công khi có thể xử lý request tạo đơn theo điều kiện phục vụ; liveness tập trung vào tình trạng process bị kẹt, tránh restart chỉ vì database tạm thời không truy cập được.

### Bài tập 3 — Đánh giá khả năng rollback

Phiên bản `v2` chạy migration đổi kiểu dữ liệu cột `amount`. Sau đó `v2` lỗi và đội muốn chạy `v1` lại bằng `kubectl rollout undo`. Hãy liệt kê điều kiện cần xác minh trước khi rollback.

**Gợi ý:** kiểm tra `v1` có đọc được schema và dữ liệu hiện tại không; migration có thể đảo ngược không; backup/restore có được xác minh không; giao dịch đã ghi theo định dạng mới có cần chuyển đổi không. Rollback Pod template không tự sửa schema.

### Bài tập 4 — Recreate có đảm bảo độc quyền không?

Deployment `worker` dùng Recreate, nhưng một CronJob khác cũng khởi chạy cùng binary và truy cập chung file share. Có thể khẳng định chỉ một writer tồn tại không?

**Gợi ý:** không. Recreate chỉ điều phối các Pod thuộc Deployment đang cập nhật; CronJob là workload riêng. Cần thêm khóa/lease hoặc cơ chế điều phối độc quyền và xác minh writer cũ đã giải phóng tài nguyên.

## Ghi nhớ

- Recreate dừng các Pod cũ của Deployment trước khi tạo Pod mới khi Pod template thay đổi.
- Khoảng thời gian không có endpoint Ready thường tạo downtime; phải tính thời gian shutdown, scheduling, startup, health check và routing.
- Recreate thường cần ít tài nguyên chạy song song hơn, nhưng yêu cầu capacity để khởi chạy phiên bản mới sau khi phiên bản cũ kết thúc.
- Readiness, startup probe và graceful shutdown giúp quá trình chuyển đổi có thể dự đoán; chúng không loại bỏ downtime của Recreate.
- Recreate không phải distributed lock và không kiểm soát các workload khác ngoài Deployment đang cập nhật.
- `kubectl rollout undo` có thể đưa Pod template về revision cũ nhưng không hoàn tác dữ liệu; rollback Recreate cũng có thể gây thêm downtime.
- Chỉ chọn Recreate khi downtime được chấp thuận, thời gian phục hồi được đo và có phương án xử lý dữ liệu cùng rollback rõ ràng.
