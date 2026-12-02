# Thực hành tổng hợp

## Mô phỏng khởi động chậm và kiểm tra readiness không đạt

Trong bài thực hành này, bạn triển khai một phiên bản ứng dụng có thời gian khởi động dài hơn bình thường. Ứng dụng khởi tạo runtime, nạp cấu hình, kết nối database và làm nóng cache trước khi sẵn sàng nhận traffic. Nếu probe được cấu hình sai, Kubernetes có thể liên tục khởi động lại container hoặc giữ Pod ở trạng thái NotReady. Deployment vì thế không hoàn tất, dù image đã được tải và process có thể vẫn đang chạy.

Mục tiêu của capstone là chẩn đoán nguyên nhân dựa trên trạng thái thực tế, phân biệt **startupProbe**, **readinessProbe** và **livenessProbe**, điều chỉnh cấu hình phù hợp rồi xác minh rollout. Bạn cũng sẽ thực hành phân biệt một ứng dụng khởi động chậm nhưng khỏe với một ứng dụng đã khởi động nhưng không thể phục vụ request.

Bài tập dùng một service mẫu tên **orders-api** và một namespace lab riêng. Các lệnh minh họa dùng Kubernetes CLI; điều chỉnh tên resource và endpoint theo ứng dụng thực tế. Chỉ thực hiện fault injection trong môi trường thử nghiệm được kiểm soát.

### 1. Mục tiêu và kết quả cần đạt

Sau bài thực hành, bạn có thể:

- Đọc trạng thái Deployment, ReplicaSet, Pod và container để xác định rollout đang dừng ở đâu.
- Phân biệt Pod Pending, ContainerCreating, Running/NotReady và CrashLoopBackOff.
- Giải thích tác động riêng của startup, readiness và liveness probe.
- Tính khoảng thời gian startup được phép trước khi probe kết luận thất bại.
- Xác định readiness failure do ứng dụng chưa sẵn sàng, dependency bắt buộc hoặc cấu hình sai.
- Thiết kế probe endpoint nhẹ, có timeout và phản ánh đúng hợp đồng health.
- Điều chỉnh rollout để phiên bản mới không loại bỏ toàn bộ capacity đang phục vụ.
- Xác minh traffic chỉ đi đến endpoint Ready.
- Ghi lại timeline, nguyên nhân gốc, thay đổi cấu hình và bằng chứng sau khắc phục.

Kết quả cuối cùng không chỉ là Pod chuyển sang Ready. Bạn cần chứng minh rollout hoàn tất, mọi replica mong muốn hoạt động, request thử nghiệm thành công và không còn dấu hiệu restart hoặc lỗi readiness bất thường.

### 2. Bối cảnh tình huống

Nhóm phát hành **orders-api 3.8.0** lên môi trường staging. Phiên bản mới bổ sung bước khởi tạo cache và nạp metadata từ database. Ở lần khởi động đầu tiên, ứng dụng cần khoảng 140–180 giây để hoàn tất warm-up. Sau đó, readiness endpoint mới trả HTTP 200.

Manifest hiện tại được tạo cho phiên bản cũ, vốn thường khởi động trong 20 giây. Cấu hình probe không phản ánh thời gian khởi động mới:

- Liveness bắt đầu kiểm tra sớm và có ngưỡng thất bại ngắn.
- Readiness cũng bắt đầu trước khi ứng dụng hoàn tất initialization.
- Không có startup probe để bảo vệ giai đoạn khởi động.
- Rolling update yêu cầu giữ capacity cũ, nhưng cluster có thể thiếu tài nguyên cho Pod surge.

Kết quả quan sát ban đầu:

- Pod mới được tạo và image pull thành công.
- Container bắt đầu chạy nhưng chưa hoàn tất warm-up.
- Readiness trả HTTP 503.
- Nếu liveness probe cũng thất bại, container bị restart trước khi warm-up hoàn tất.
- Deployment không đạt số replica Available trong thời hạn rollout.
- Các Pod phiên bản cũ tiếp tục phục vụ một phần traffic nếu chiến lược rollout còn giữ chúng.

Bạn được giao điều tra và khôi phục rollout an toàn. Không giả định readiness failure luôn là lỗi probe: nó có thể phản ánh đúng việc ứng dụng chưa có khả năng phục vụ.

### 3. Mô hình probe cần hiểu trước khi điều tra

Ba probe có mục đích khác nhau:

| Probe | Câu hỏi | Khi thất bại | Tác động |
|---|---|---|---|
| startupProbe | Ứng dụng đã hoàn tất giai đoạn khởi động chưa? | Sau đủ số lần thất bại, container bị restart | Bảo vệ ứng dụng khởi động chậm khỏi liveness quá sớm |
| readinessProbe | Instance hiện có thể nhận request mới không? | Pod bị loại khỏi Service endpoint phù hợp | Không tự restart container |
| livenessProbe | Process có còn hoạt động và có thể tự phục hồi không? | Container bị restart sau ngưỡng thất bại | Phục hồi process bị treo hoặc không còn tiến triển |

Khi một container có startupProbe, Kubernetes chưa chạy readiness và liveness probe cho container đó cho đến khi startup probe thành công. Điều này cho phép startup có thời gian riêng mà không bị liveness kết luận quá sớm.

Readiness thất bại thường không restart container. Nó ngăn Pod nhận traffic mới qua Service endpoint. Đây là hành vi đúng khi process vẫn chạy nhưng chưa thể phục vụ request.

Liveness không nên phụ thuộc vào mọi dịch vụ bên ngoài. Nếu database tạm thời chậm và liveness kiểm tra database trực tiếp, tất cả Pod có thể bị restart cùng lúc, làm tăng tải database và tạo vòng lặp lỗi. Liveness nên tập trung vào khả năng tiến triển của process; readiness mới đánh giá các dependency bắt buộc để phục vụ request.

### 4. Chuẩn bị môi trường lab

Sử dụng namespace riêng để giới hạn phạm vi:

~~~bash
kubectl create namespace deployment-lab
kubectl get namespace deployment-lab
~~~

Chuẩn bị:

- Một cluster lab có đủ tài nguyên để chạy phiên bản cũ và ít nhất một Pod surge.
- Một image ứng dụng mẫu có log startup và các endpoint health.
- Quyền đọc Deployment, Pod, ReplicaSet, Event, Service và EndpointSlice.
- Quyền cập nhật manifest trong namespace lab.
- Một Service hoặc route test để kiểm tra endpoint.
- Dashboard hoặc lệnh quan sát restart, readiness và request.

Ứng dụng mẫu nên cung cấp các endpoint với semantics rõ ràng:

| Endpoint | Trả thành công khi | Không nên kiểm tra |
|---|---|---|
| /health/startup | Initialization bắt buộc đã hoàn tất | Các dependency tùy chọn |
| /health/ready | Instance có thể nhận request theo service contract | Tác vụ nặng hoặc giao dịch có side effect |
| /health/live | Process còn tiến triển và không bị deadlock | Mọi dependency từ xa hoặc truy vấn tốn kém |

Nếu ứng dụng chưa có ba endpoint riêng, hãy xác định endpoint hiện tại đang đại diện cho điều kiện nào. Không gán cùng một endpoint cho cả ba probe nếu chúng có ngữ nghĩa khác nhau.

### 5. Ghi nhận baseline trước khi tạo lỗi

Trước khi triển khai phiên bản có warm-up chậm, lưu trạng thái ban đầu:

~~~bash
kubectl get deployment,replicaset,pods -n deployment-lab -o wide
kubectl get service,endpointslice -n deployment-lab
kubectl rollout status deployment/orders-api -n deployment-lab --timeout=2m
~~~

Ghi lại:

- Số replica mong muốn và số replica Ready/Available.
- Image digest hoặc revision đang chạy.
- Restart count của từng container.
- Node/zone đang chạy các Pod.
- Thời gian startup thông thường.
- Readiness và liveness probe hiện tại.
- Error rate, latency và traffic baseline.
- Số endpoint đang được Service quảng bá.

Baseline giúp phân biệt lỗi mới với tình trạng đã tồn tại. Nếu không có baseline, bạn có thể nhầm một restart cũ hoặc một cảnh báo tài nguyên không liên quan thành nguyên nhân của rollout hiện tại.

### 6. Mô phỏng khởi động chậm

Trong lab, dùng image/harness hỗ trợ cấu hình độ trễ startup. Ví dụ, ứng dụng mẫu có thể đọc biến **SIMULATED_STARTUP_DELAY_SECONDS** và chờ trước khi báo startup hoàn tất.

~~~bash
kubectl set env deployment/orders-api SIMULATED_STARTUP_DELAY_SECONDS=180 -n deployment-lab
kubectl rollout status deployment/orders-api -n deployment-lab --timeout=8m
~~~

Lệnh trên chỉ có tác dụng nếu ứng dụng mẫu thực sự hỗ trợ biến môi trường này. Nếu không, dùng một image lab có hành vi tương đương hoặc một test harness chuyên dụng. Không thêm lệnh sleep giả tạo vào image production để kiểm thử.

Quan sát Pod trong lúc khởi động:

~~~bash
kubectl get pods -n deployment-lab -w
~~~

Ở cửa sổ terminal khác:

~~~bash
kubectl get events -n deployment-lab --sort-by=.lastTimestamp
kubectl get pods -n deployment-lab -o wide
~~~

Ghi lại thời điểm container bắt đầu, lần probe đầu tiên, readiness success/failure và restart. Timeline là bằng chứng quan trọng để xác định probe đã cho ứng dụng đủ thời gian hay chưa.

### 7. Đọc trạng thái Pod trước khi thay đổi probe

Khi rollout bị kẹt, lấy trạng thái Deployment và Pod:

~~~bash
kubectl describe deployment orders-api -n deployment-lab
kubectl get pods -n deployment-lab -o wide
kubectl describe pod <pod-name> -n deployment-lab
kubectl logs <pod-name> -n deployment-lab -c app --since=15m
kubectl logs <pod-name> -n deployment-lab -c app --previous --since=15m
~~~

Tùy chọn --previous hữu ích khi container đã restart và bạn cần đọc log của lần chạy trước. Thay <pod-name> bằng Pod thực tế; nếu container có tên khác, thay app bằng tên container tương ứng.

Tìm các dấu hiệu:

- Unhealthy và thông báo probe failed.
- Back-off restarting failed container.
- Readiness probe failed nhưng restart count không tăng.
- Liveness probe failed hoặc Startup probe failed.
- FailedScheduling, thiếu CPU/memory hoặc quota.
- ImagePullBackOff hoặc lỗi mount secret/config.
- Log cho thấy initialization đang tiến triển hay bị treo.
- Lỗi database connection, DNS, TLS hoặc authentication.

Đừng sửa timeout ngay khi thấy readiness 503. Trước tiên xác định ứng dụng đang khởi động bình thường, chưa sẵn sàng do dependency, hay thực sự bị lỗi.

### 8. Phân biệt các trạng thái thường gặp

| Trạng thái quan sát | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Pod Pending | Scheduler chưa tìm được node, thiếu quota hoặc tài nguyên | Events, requests/limits, taints, affinity, topology spread |
| ContainerCreating | Đang pull image, mount volume hoặc chuẩn bị sandbox | Events, registry, CSI/volume, node condition |
| Running nhưng 0/1 Ready | Readiness chưa đạt hoặc startup probe chưa thành công | Probe event, app log, readiness endpoint |
| CrashLoopBackOff | Process thoát hoặc probe startup/liveness liên tục thất bại | Previous logs, exit code, probe thresholds |
| Pod Ready nhưng request lỗi | Readiness contract yếu, dependency hoặc logic request lỗi | Smoke test, app logs, dependency metrics |
| Deployment ProgressDeadlineExceeded | Rollout không đạt tiến độ trong thời hạn | Replica status, events, capacity, readiness và image |

Running chỉ cho biết container đang chạy theo trạng thái của runtime. Nó không đồng nghĩa Pod đã Ready. Ready cũng chỉ phản ánh điều kiện readiness được cấu hình, không chứng minh mọi luồng nghiệp vụ đều đúng.

### 9. Tính thời gian startup được phép

Với startup probe, thời gian cho phép có thể ước lượng bằng:

~~~text
T_startup ≈ initialDelaySeconds + failureThreshold × periodSeconds
~~~

Đây là ước lượng để thiết kế, không phải cam kết thời gian chính xác đến từng giây. Cần tính thêm thời gian xử lý probe, scheduling và biến động startup thực tế.

Ví dụ:

- Thời gian startup quan sát được: 140–180 giây.
- initialDelaySeconds: 0.
- periodSeconds: 10.
- failureThreshold: 30.
- Ngân sách startup xấp xỉ: 300 giây.

Ngân sách này cho phép ứng dụng khởi động chậm đến khoảng 5 phút trước khi startup probe kết luận thất bại. Nếu startup vẫn không hoàn tất sau ngưỡng, cần điều tra nguyên nhân thay vì tăng ngưỡng vô hạn.

Chọn ngân sách dựa trên phân bố startup thực tế, gồm cold start, node bận, cache warm-up và tải dependency. Dùng p95/p99 có ý nghĩa hơn chỉ lấy một lần đo nhanh nhất.

### 10. Cấu hình probe cho ứng dụng khởi động chậm

Ví dụ Deployment dưới đây minh họa cách tách ba probe và giữ capacity trong rolling update:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: deployment-lab
spec:
  replicas: 3
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: app
          image: registry.example.internal/orders-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
            successThreshold: 1
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
~~~

Manifest chỉ là ví dụ. Thay image, digest, port và endpoint theo ứng dụng. Probe phải được kiểm thử với hành vi thực tế của app; không sao chép ngưỡng vào production mà chưa đo startup và failure mode.

Trong ví dụ:

- Startup probe cho tối đa khoảng 5 phút để initialization hoàn tất.
- Readiness kiểm tra khả năng nhận request sau khi startup đã thành công.
- Liveness kiểm tra process còn sống và có thể tiến triển.
- maxUnavailable: 0 giữ các replica hiện tại trong lúc Pod mới chưa Ready.
- maxSurge: 1 cho phép tạo thêm một Pod để rollout mà không giảm ngay số replica đang phục vụ.
- minReadySeconds: 10 yêu cầu Pod duy trì Ready trước khi được tính là Available.
- progressDeadlineSeconds: 600 giới hạn thời gian Deployment chờ tiến triển; hết hạn sẽ báo rollout không đạt tiến độ.

maxSurge: 1 cần thêm capacity. Nếu cluster không còn tài nguyên, Pod mới có thể Pending và rollout vẫn dừng. Vì vậy, probe tuning không thay thế capacity planning.

### 11. Readiness nên kiểm tra điều gì?

Readiness trả lời câu hỏi: “Nếu gửi request mới đến instance này ngay bây giờ, instance có thể phục vụ đúng service contract không?”

Có thể kiểm tra:

- Initialization bắt buộc đã hoàn tất.
- Cấu hình và secret cần thiết đã được nạp.
- Connection pool hoặc dependency bắt buộc đã sẵn sàng.
- Instance không đang drain hoặc ở chế độ maintenance.
- Các tài nguyên nội bộ cần cho request đã được khởi tạo.

Không nên:

- Thực hiện truy vấn nặng mỗi vài giây.
- Chờ một dependency tùy chọn không ảnh hưởng chức năng cốt lõi.
- Dùng readiness để chạy giao dịch có side effect.
- Trả 200 chỉ vì process đang chạy.
- Trả 503 kéo dài vì một cảnh báo không ảnh hưởng khả năng phục vụ.

Nếu database là dependency bắt buộc để xử lý request, readiness có thể kiểm tra một tín hiệu kết nối nhẹ có timeout. Nếu analytics hoặc email provider là dependency tùy chọn, lỗi của chúng không nhất thiết phải loại toàn bộ Pod khỏi traffic.

### 12. Liveness nên kiểm tra điều gì?

Liveness giúp phát hiện process bị treo, deadlock hoặc không còn tiến triển và cần restart. Endpoint nên nhẹ, nhanh và không tạo thêm áp lực lên dependency.

Liveness không nên kiểm tra trực tiếp:

- Mọi database query.
- Tất cả external API.
- Cache hoặc broker nếu ứng dụng có thể tiếp tục phục vụ một phần chức năng.
- Một thao tác phụ thuộc network có thể bị chậm trên toàn cluster.

Nếu database tạm thời unavailable và liveness thất bại trên mọi Pod, Kubernetes có thể restart đồng loạt các container. Việc này làm mất connection pool, tăng tải khởi động và khiến sự cố nặng hơn. Readiness có thể loại instance khỏi traffic trong lúc dependency lỗi; liveness chỉ nên restart process khi có dấu hiệu process không thể tự phục hồi.

### 13. Phân tích ba biến thể của sự cố

**Biến thể A — Startup chậm nhưng cuối cùng thành công**

- Log cho thấy initialization tiến triển.
- Startup endpoint chưa thành công trong 150 giây đầu.
- Container không crash nếu không bị liveness restart.
- Sau warm-up, startup thành công rồi readiness chuyển sang Ready.

Hướng xử lý: thêm hoặc điều chỉnh startup probe theo thời gian startup thực tế; giữ readiness và liveness riêng biệt.

**Biến thể B — Startup hoàn tất nhưng readiness vẫn thất bại**

- Startup probe thành công.
- Process vẫn chạy và liveness đạt.
- Readiness tiếp tục trả 503.
- Log có thể cho thấy database authentication failure, DNS failure hoặc secret không được resolve.

Hướng xử lý: điều tra dependency và cấu hình. Tăng failureThreshold không sửa được credential sai hoặc network bị chặn.

**Biến thể C — Readiness lúc đạt lúc không**

- Pod luân phiên Ready/NotReady.
- Endpoint có thể timeout do probe quá ngắn hoặc readiness check quá nặng.
- Dependency dao động hoặc connection pool cạn.
- Endpoint list thay đổi liên tục, traffic bị phân phối không ổn định.

Hướng xử lý: kiểm tra latency của readiness handler, timeout, dependency metrics và cách cache trạng thái. Không làm probe trở nên quá dễ để che giấu tình trạng thực.

### 14. Fault injection cho readiness failure

Nếu ứng dụng lab hỗ trợ cờ mô phỏng, có thể tạo tình huống readiness không đạt sau khi startup đã hoàn tất:

~~~bash
kubectl set env deployment/orders-api READINESS_SIMULATED_FAILURE=true -n deployment-lab
kubectl rollout status deployment/orders-api -n deployment-lab --timeout=8m
kubectl get pods -n deployment-lab -w
~~~

Biến môi trường chỉ có tác dụng nếu test harness được thiết kế để đọc nó. Nếu không có, dùng một bản build lab chuyên dụng hoặc một dependency thử nghiệm có thể làm readiness thất bại có kiểm soát.

Quan sát:

- Startup probe có thành công không?
- Container có tiếp tục Running không?
- Readiness có thất bại mà không tăng restart count không?
- Pod có bị loại khỏi EndpointSlice không?
- Phiên bản cũ có tiếp tục nhận traffic không?
- Deployment có bị giữ ở trạng thái chưa hoàn tất không?

Không dùng cờ fault injection trên workload production. Không mô phỏng lỗi bằng cách sửa secret hoặc chặn network của một hệ thống thật nếu chưa có phạm vi và kế hoạch được phê duyệt.

### 15. Quan sát Service endpoint và traffic

Readiness failure cần được phản ánh ở endpoint routing. Kiểm tra EndpointSlice:

~~~bash
kubectl get endpointslice -n deployment-lab -l kubernetes.io/service-name=orders-api -o wide
kubectl get service orders-api -n deployment-lab -o yaml
~~~

Xác minh:

- Pod NotReady không được đưa vào tập endpoint phục vụ bình thường.
- Endpoint của phiên bản stable vẫn tồn tại trong lúc rollout.
- Không có route riêng hoặc direct Pod IP khiến traffic bỏ qua readiness.
- Khi readiness đạt, endpoint được thêm vào sau thời gian hội tụ hợp lý.
- Traffic thực tế khớp với rollout strategy và routing policy.

EndpointSlice là bằng chứng về trạng thái endpoint do Kubernetes quản lý; vẫn cần kiểm tra ingress, gateway, service mesh hoặc load balancer nếu traffic đi qua các lớp đó.

### 16. Kiểm tra tài nguyên và nguyên nhân startup chậm

Nếu thời gian startup dài hơn dự kiến, hãy kiểm tra các nguyên nhân thực tế:

- CPU throttling khiến initialization chậm.
- Memory limit thấp gây garbage collection hoặc OOM.
- Image lớn hoặc registry chậm làm kéo dài image pull.
- Volume mount hoặc CSI secret retrieval chậm.
- DNS/TLS handshake hoặc kết nối database mất thời gian.
- Migration hoặc cache warm-up chạy đồng bộ trong startup.
- Thread pool hoặc connection pool chờ tài nguyên.
- Node đang quá tải hoặc autoscaler chưa bổ sung node.

Lệnh quan sát:

~~~bash
kubectl top pods -n deployment-lab
kubectl describe node <node-name>
kubectl get events -n deployment-lab --sort-by=.lastTimestamp
kubectl logs <pod-name> -n deployment-lab -c app --since=15m
~~~

Nếu metrics server hoặc quyền đọc node không có trong lab, ghi nhận giới hạn đó và dùng log/event thay thế. Không suy đoán startup chậm chỉ do probe khi log cho thấy ứng dụng đang chờ database hoặc bị CPU throttle.

### 17. Điều chỉnh rollout để bảo toàn capacity

Probe đúng vẫn chưa đủ nếu chiến lược rollout làm mất capacity quá sớm. Với maxUnavailable bằng 0 và maxSurge bằng 1, Deployment giữ số replica cũ cho đến khi Pod mới Ready, nhưng cần tài nguyên cho Pod surge.

Trước khi rollout:

- Xác minh node còn CPU/memory để chạy Pod surge.
- Kiểm tra quota, affinity, taints và topology spread.
- Đảm bảo readiness không quá nghiêm ngặt khiến Pod tốt bị giữ NotReady.
- Đảm bảo readiness không quá lỏng khiến Pod chưa sẵn sàng nhận traffic.
- Chọn progressDeadlineSeconds lớn hơn thời gian startup và rollout dự kiến, có headroom hợp lý.
- Giữ đủ capacity stable trong lúc Pod mới warm-up.

Không tăng progressDeadlineSeconds để che giấu rollout không tiến triển. Deadline chỉ điều khiển thời gian chờ của Deployment; nó không sửa lỗi probe, dependency hoặc thiếu tài nguyên.

### 18. Phân biệt probe failure với rollout deadline

progressDeadlineSeconds không phải timeout của probe. Hai cơ chế giải quyết vấn đề khác nhau:

- Probe xác định trạng thái của từng container/Pod.
- Deployment progress deadline xác định rollout đã tiến triển đủ trong khoảng thời gian hay chưa.

Ví dụ, startup probe cho phép 5 phút, nhưng Deployment progress deadline chỉ là 120 giây. Deployment có thể báo ProgressDeadlineExceeded trước khi startup probe hết ngân sách. Ngược lại, progress deadline dài không ngăn container bị restart do startup/liveness probe thất bại.

Thiết kế cần đồng bộ:

1. Startup budget dựa trên startup latency.
2. Readiness behavior dựa trên thời gian dependency/warm-up.
3. Rollout deadline bao gồm startup, readiness, minReadySeconds và các bước rollout.
4. Observation window đủ để xác nhận ổn định trước khi promote.

### 19. Thực hiện khắc phục và triển khai lại

Sau khi xác định nguyên nhân, thực hiện một thay đổi có mục tiêu. Ví dụ với startup chậm nhưng khỏe:

1. Bổ sung startup probe với ngân sách startup đã đo.
2. Giữ readiness endpoint riêng để chỉ báo khả năng nhận traffic.
3. Giữ liveness endpoint nhẹ, không phụ thuộc trực tiếp vào external dependency.
4. Kiểm tra request/limit để ứng dụng có đủ tài nguyên khởi động.
5. Kiểm tra capacity cho Pod surge.
6. Áp dụng manifest trong namespace lab.
7. Theo dõi rollout và ghi timeline mới.

Nếu nguyên nhân là readiness failure do dependency:

1. Xác minh DNS, network, TLS, identity và secret reference.
2. Kiểm tra database/service dependency có khỏe không.
3. Đánh giá dependency có thực sự bắt buộc để nhận request không.
4. Sửa cấu hình hoặc xử lý dependency theo đúng owner.
5. Chỉ điều chỉnh readiness contract nếu logic hiện tại không phản ánh đúng service behavior.
6. Chạy lại test trong lab và xác minh endpoint.

Không tăng ngưỡng probe để che giấu dependency sai hoặc ứng dụng bị treo.

### 20. Xác minh sau khi khắc phục

Sau khi áp dụng manifest đã sửa:

~~~bash
kubectl rollout status deployment/orders-api -n deployment-lab --timeout=8m
kubectl get deployment orders-api -n deployment-lab
kubectl get pods -n deployment-lab -o wide
kubectl get endpointslice -n deployment-lab -l kubernetes.io/service-name=orders-api -o wide
kubectl get events -n deployment-lab --sort-by=.lastTimestamp
~~~

Kiểm tra các điều kiện:

- Tất cả replica mong muốn đã Available.
- Pod mới chạy đúng image digest.
- Startup probe thành công trong ngân sách đã đặt.
- Readiness đạt sau khi initialization và dependency bắt buộc sẵn sàng.
- Liveness không tạo restart loop.
- Restart count không tiếp tục tăng bất thường.
- EndpointSlice chỉ chứa endpoint có thể nhận traffic.
- Không có Pod cũ/lỗi còn nhận request ngoài kế hoạch.
- Smoke test trả response và nội dung đúng.
- Error rate, latency và resource saturation nằm trong ngưỡng.

Nếu rollout hoàn tất nhưng smoke test nghiệp vụ thất bại, không đánh dấu release thành công. Deployment success và release success là hai trạng thái khác nhau.

### 21. Rollback trong bài lab

Nếu thay đổi probe hoặc ứng dụng mới làm tình trạng xấu hơn, dừng rollout và dùng revision stable đã biết. Trong lab, có thể xem lịch sử:

~~~bash
kubectl rollout history deployment/orders-api -n deployment-lab
~~~

Nếu deployment revision trước đó là bản stable phù hợp, thực hành rollback:

~~~bash
kubectl rollout undo deployment/orders-api -n deployment-lab
kubectl rollout status deployment/orders-api -n deployment-lab --timeout=8m
~~~

Chỉ chạy lệnh rollback trong namespace lab của bài tập. Trong hệ thống GitOps, thay đổi desired state trong repository hoặc nguồn khai báo có thẩm quyền; thao tác trực tiếp có thể bị controller reconcile ngược lại.

Sau rollback, xác minh lại artifact, replica, endpoint, traffic và smoke test. Rollback ứng dụng không tự đảo ngược migration hoặc dữ liệu đã phát sinh.

### 22. Timeline và bằng chứng cần ghi

Tạo một timeline ngắn cho mỗi lần chạy:

| Mốc | Bằng chứng cần ghi |
|---|---|
| T0 — yêu cầu rollout | Release ID, image digest, manifest revision |
| T1 — Pod được schedule | Node, zone, Pod condition |
| T2 — container start | Container start time và log đầu tiên |
| T3 — probe đầu tiên | Probe type, kết quả, latency và event |
| T4 — startup success | Thời điểm startup probe thành công |
| T5 — readiness success | Thời điểm Pod được đánh dấu Ready |
| T6 — endpoint update | EndpointSlice và routing state |
| T7 — rollout complete | Desired/available/updated replicas |
| T8 — post-deploy verification | Smoke test, metric và business check |

Ghi thêm restart count, lý do fail, dependency error và mọi thay đổi cấu hình giữa các lần chạy. Không ghi secret hoặc token vào báo cáo.

### 23. Bài tập mở rộng

Sau khi hoàn tất tình huống chính, thực hiện các biến thể trong lab:

**Bài A — Startup kéo dài hơn ngân sách**

- Đặt simulated startup delay lớn hơn startup budget.
- Quan sát startup probe thất bại và container restart.
- Tính lại ngân sách dựa trên thời gian startup có căn cứ.
- Xác định khi nào nên điều tra startup bị treo thay vì tăng timeout.

**Bài B — Dependency bắt buộc không truy cập được**

- Làm dependency test trong lab trả lỗi hoặc timeout.
- Xác minh startup có hoàn tất không.
- Quan sát readiness giữ NotReady trong khi liveness vẫn đạt.
- Khôi phục dependency và xác minh Pod Ready mà không cần restart nếu ứng dụng hỗ trợ recovery.

**Bài C — Readiness endpoint quá chậm**

- Mô phỏng handler readiness thực hiện một thao tác quá nặng.
- Quan sát timeout và trạng thái Ready/NotReady dao động.
- Đo latency handler, giảm công việc trong probe và chuyển kiểm tra sâu sang smoke/monitoring.

**Bài D — Thiếu capacity cho surge**

- Giới hạn tài nguyên lab để Pod surge không schedule được.
- Quan sát FailedScheduling và rollout không tiến triển.
- Kiểm tra requests/limits, quota, topology và node capacity.
- Đưa capacity về mức đủ và xác minh rollout tiếp tục.

**Bài E — Readiness đạt nhưng nghiệp vụ sai**

- Dùng test harness trả readiness 200 nhưng một luồng nghiệp vụ trả kết quả sai.
- Chạy smoke test có assertion nội dung.
- Giải thích vì sao readiness không thay thế post-deployment verification.

### 24. Tiêu chí hoàn thành capstone

Capstone được xem là hoàn thành khi có đủ bằng chứng sau:

- [ ] Môi trường lab và phạm vi fault injection được xác định.
- [ ] Baseline về replica, digest, restart, endpoint và health được ghi lại.
- [ ] Tái hiện được startup chậm hoặc readiness failure.
- [ ] Xác định được probe nào thất bại và tác động của nó.
- [ ] Phân biệt được readiness failure với container restart.
- [ ] Tính được startup budget và giải thích các tham số probe.
- [ ] Manifest có startup/readiness/liveness semantics riêng.
- [ ] Rollout strategy giữ đủ capacity trong lúc Pod mới khởi động.
- [ ] Endpoint và traffic chỉ đưa request đến Pod Ready.
- [ ] Rollout đạt số replica mong muốn.
- [ ] Smoke test và post-deployment verification đạt.
- [ ] Không còn restart loop, probe flap hoặc lỗi dependency chưa xử lý.
- [ ] Có timeline, nguyên nhân gốc, thay đổi và bằng chứng sau khắc phục.
- [ ] Nếu rollback, actual state sau rollback đã được xác minh.

### 25. Câu hỏi tự đánh giá

1. Vì sao một Pod ở trạng thái Running vẫn có thể không nhận traffic?
2. Readiness probe thất bại có làm container restart không? Giải thích.
3. Startup probe bảo vệ ứng dụng khởi động chậm khỏi tình huống nào?
4. Vì sao liveness không nên kiểm tra trực tiếp mọi dependency bên ngoài?
5. Với startup latency p95 là 160 giây, bạn sẽ thu thập thêm bằng chứng nào trước khi chọn startup budget?
6. Điều gì xảy ra nếu progressDeadlineSeconds ngắn hơn startup budget?
7. Vì sao maxUnavailable bằng 0 vẫn có thể làm rollout bị kẹt?
8. Khi readiness liên tục dao động, cần kiểm tra probe handler hay dependency nào trước?
9. Vì sao endpoint health trả 200 chưa chứng minh release thành công?
10. Sau rollback, cần xác minh những thành phần nào ngoài Deployment chính?

### 26. Rubric đánh giá

| Tiêu chí | Đạt | Cần cải thiện |
|---|---|---|
| Chẩn đoán | Dùng events, logs, Pod condition và timeline để xác định nguyên nhân | Chỉ tăng timeout hoặc restart Pod mà không xác định nguyên nhân |
| Hiểu probe | Phân biệt đúng startup, readiness và liveness | Dùng một endpoint/ngưỡng cho mọi probe mà không xét semantics |
| Thiết kế rollout | Giữ capacity, tính surge và deadline hợp lý | Không xét tài nguyên hoặc để rollout thay toàn bộ stable quá sớm |
| Xác minh traffic | Đối chiếu EndpointSlice/routing và smoke test | Chỉ nhìn Pod Ready hoặc rollout command |
| Phục hồi | Có rollback/khắc phục và xác minh actual state | Coi exit code 0 là bằng chứng phục hồi |
| Bằng chứng | Có digest, timeline, metric, log và kết quả test | Báo cáo chỉ ghi “đã sửa, chạy tốt” |

### 27. Checklist vận hành khi readiness không đạt

- [ ] Xác định Pod, container, node và release digest.
- [ ] Đọc Pod conditions, events và restart count.
- [ ] Phân biệt startup, readiness và liveness failure.
- [ ] Đọc log hiện tại và log của container trước nếu đã restart.
- [ ] Xác minh initialization có tiến triển hay bị treo.
- [ ] Kiểm tra config, secret, identity và dependency bắt buộc.
- [ ] Kiểm tra CPU/memory, throttling, OOM và scheduling.
- [ ] Đo thời gian startup thực tế trước khi điều chỉnh probe.
- [ ] Kiểm tra EndpointSlice, gateway và traffic routing.
- [ ] Giữ capacity stable trong khi điều tra.
- [ ] Chỉ thay đổi một nhóm tham số có mục tiêu mỗi lần.
- [ ] Chạy lại rollout và post-deployment verification.
- [ ] Ghi timeline, nguyên nhân, hành động và kết quả.

### Kết luận

Khởi động chậm và readiness không đạt là hai trạng thái có thể liên quan nhưng không đồng nghĩa. Startup probe bảo vệ giai đoạn initialization; readiness quyết định instance có thể nhận request; liveness phát hiện process không còn tiến triển. Chẩn đoán đúng cần kết hợp Pod condition, event, log, tài nguyên, dependency và endpoint routing. Sau khi điều chỉnh probe và rollout, phải xác minh mọi replica, EndpointSlice, traffic, smoke test và metric. Một lần lệnh rollout thành công chưa đủ; chỉ hoàn tất capstone khi trạng thái thực tế và hành vi ứng dụng đều đạt tiêu chí đã đặt.
