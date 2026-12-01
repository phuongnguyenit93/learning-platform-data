# Phối hợp startup probe, readiness probe và minReadySeconds

## 1. Vì sao ba cơ chế này cần được phối hợp?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển traffic, kiểm tra sức khỏe, quan sát release, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Khi Kubernetes tạo Pod mới, container có thể đã chạy nhưng ứng dụng vẫn đang khởi tạo. Process có thể cần nạp cấu hình, mở connection pool, khởi tạo runtime, làm nóng cache hoặc tải dữ liệu bắt buộc. Nếu Kubernetes đưa Pod vào Service quá sớm, request thật sẽ tới một backend chưa đủ điều kiện phục vụ. Nếu probe được cấu hình không phù hợp, kubelet có thể restart một ứng dụng chỉ đang khởi động chậm hoặc Deployment có thể tiến hành rollout trước khi Pod ổn định.

Ba cơ chế giải quyết ba vấn đề liên quan nhưng khác nhau:

- **Startup probe** xác định ứng dụng đã hoàn thành giai đoạn khởi động ban đầu hay chưa. Trong lúc startup probe chưa thành công, liveness và readiness probe chưa được chạy cho container đó.
- **Readiness probe** xác định ứng dụng có thể nhận request mới ở thời điểm hiện tại hay không. Khi readiness thất bại, Pod không còn được xem là Ready và endpoint của Service thông thường sẽ không được chọn cho traffic mới.
- **minReadySeconds** quy định Pod phải duy trì trạng thái Ready liên tục trong một khoảng thời gian trước khi Deployment tính Pod đó là Available. Nó giúp Deployment chờ một khoảng ổn định trước khi tiến rollout tiếp.

Điểm cần hiểu rõ nhất là **minReadySeconds không trì hoãn trạng thái Ready và không tự ngăn Service gửi traffic tới Pod**. Khi readiness thành công, Pod có thể được đưa vào EndpointSlice và bắt đầu nhận traffic sau khi data plane hội tụ. minReadySeconds chỉ ảnh hưởng cách Deployment controller tính Available và tiến hành rollout.

Sau bài học, người học có thể:

1. Phân biệt startup probe, readiness probe và liveness probe.
2. Giải thích chính xác vai trò của minReadySeconds trong Deployment.
3. Thiết kế endpoint probe theo khả năng phục vụ thực tế.
4. Tính startup budget dựa trên thời gian khởi tạo và warm-up.
5. Phối hợp readiness với EndpointSlice, Service và backend registration.
6. Chọn minReadySeconds phù hợp với warm-up, flapping và rollout speed.
7. Kết hợp minReadySeconds với maxSurge, maxUnavailable và progressDeadlineSeconds.
8. Quan sát trạng thái Pod Ready, Deployment Available và traffic thực tế.
9. Thực hành xử lý Pod khởi động chậm, readiness flapping và rollout bị đình trệ.

## 2. Vòng đời từ container startup tới Deployment Available

Một trình tự điển hình:

~~~mermaid
flowchart TD
    A["Pod scheduled / container starts"] --> B["Startup probe runs"]
    B -->|Failure within budget| B
    B -->|Success| C["Startup probe stops"]
    C --> D["Readiness and liveness probes run"]
    D --> E["Mandatory warm-up completes"]
    E --> F["Readiness succeeds"]
    F --> G["Pod Ready condition becomes True"]
    G --> H["Service / EndpointSlice can select endpoint"]
    G --> I["minReadySeconds timer starts"]
    I -->|Ready continuously for duration| J["Deployment counts Pod as Available"]
    J --> K["Deployment can progress / scale old ReplicaSet"]
    D -->|Readiness fails| L["Pod becomes NotReady"]
    L --> M["Endpoint removed from normal ready traffic"]
    M --> D
    D -->|Liveness fails repeatedly| N["Container restart"]
~~~

Các bước có thể chồng lấp hoặc hội tụ với độ trễ khác nhau tùy cluster và network data plane. Sơ đồ mô tả mối quan hệ logic:

1. Container bắt đầu chạy.
2. Startup probe kiểm tra giai đoạn khởi động ban đầu.
3. Khi startup probe thành công, kubelet bắt đầu readiness và liveness probe.
4. Ứng dụng hoàn thành các điều kiện warm-up bắt buộc.
5. Readiness probe thành công và Pod chuyển Ready.
6. EndpointSlice và các thành phần routing cập nhật theo trạng thái Ready.
7. Bộ đếm minReadySeconds bắt đầu từ khi Pod được Ready.
8. Nếu Pod giữ Ready liên tục đủ thời gian, Deployment mới tính Pod đó là Available.
9. Deployment có thể dùng số Pod Available để quyết định tiến rollout và giảm ReplicaSet cũ.

Nếu readiness thất bại trong thời gian minReadySeconds, Pod không còn Ready; thời gian ổn định liên tục phải được tích lũy lại. Nếu container restart, Pod cũng không đáp ứng điều kiện Available cho tới khi trở lại Ready và duy trì đủ thời gian.

## 3. Startup probe: bảo vệ ứng dụng khởi động chậm

### 3.1. Startup probe làm gì?

Startup probe cho kubelet biết container đã khởi tạo đủ để chuyển sang giai đoạn kiểm tra thường xuyên hay chưa. Đây là cơ chế bảo vệ các ứng dụng có thời gian startup dài hoặc không ổn định.

Ví dụ ứng dụng có thể cần:

- Nạp cấu hình và kiểm tra cấu hình hợp lệ.
- Đọc secret và chứng thư.
- Khởi tạo framework, route và serializer.
- Mở connection tới các dependency bắt buộc.
- Nạp model hoặc dữ liệu tham chiếu lớn.
- Chạy warm-up code path ban đầu.
- Khởi tạo thread pool và runtime.

Trong thời gian startup probe chưa thành công, kubelet không chạy liveness và readiness probe của container đó. Điều này tránh việc liveness probe kết luận ứng dụng chết chỉ vì nó chưa hoàn tất khởi động.

Khi startup probe thất bại liên tiếp tới ngưỡng cấu hình, kubelet restart container. Vì vậy startup budget cần đủ cho thời gian khởi tạo thực tế, nhưng cũng cần có giới hạn để phát hiện ứng dụng bị kẹt.

### 3.2. Startup probe không đồng nghĩa readiness

Một ứng dụng có thể hoàn thành phần khởi tạo process nhưng vẫn chưa đủ điều kiện nhận request.

Ví dụ:

- HTTP server đã bind port.
- Cấu hình và route đã nạp.
- Process có thể trả lời health endpoint.
- Cache chứa policy bắt buộc vẫn đang được tải.
- Connection pool chưa có khả năng phục vụ truy vấn nghiệp vụ.

Trong trường hợp này startup probe có thể thành công, nhưng readiness vẫn phải trả thất bại cho tới khi warm-up bắt buộc hoàn tất.

Nếu toàn bộ warm-up là một phần của startup không thể phục vụ bất kỳ request nào trước khi xong, có thể để startup probe phản ánh toàn bộ giai đoạn đó. Nếu warm-up tiếp tục sau khi process đã khởi động, hãy tách startup và readiness thành hai tín hiệu rõ ràng.

### 3.3. Chọn startup budget

Startup budget thường được ước lượng từ:

~~~text
startup_budget ≈
  process_initialization_time
  + mandatory_startup_work
  + scheduling_and_dependency_margin
~~~

Với startup probe có periodSeconds và failureThreshold, tổng thời gian cho phép xấp xỉ tích của hai giá trị này, cộng ảnh hưởng của timeout và lịch chạy probe. Đây là ước lượng để thiết kế, không phải cam kết thời gian chính xác tuyệt đối.

Ví dụ:

~~~yaml
startupProbe:
  httpGet:
    path: /startupz
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 30
~~~

Cấu hình trên cho khoảng budget xấp xỉ 150 giây theo chu kỳ probe. Nếu startup thường mất 90 giây nhưng p99 là 170 giây, budget 150 giây có thể khiến một số Pod bị restart dù cuối cùng ứng dụng vẫn khởi động được.

Hãy đo nhiều lần trên loại node và mức tải thực tế. Không chọn budget chỉ theo thời gian startup trung bình.

### 3.4. Khi startup probe thất bại

Khi startup probe không thành công tới failureThreshold:

- Container bị restart theo restart policy.
- Readiness và liveness chưa có cơ hội bắt đầu nếu startup chưa từng thành công.
- Pod có thể rơi vào CrashLoopBackOff nếu tình trạng lặp lại.
- Deployment không nhận được Pod Available để tiếp tục rollout.

Cần xem log khởi động, event, resource pressure, secret/config và dependency. Tăng failureThreshold chỉ hợp lý nếu có bằng chứng ứng dụng cần thêm thời gian; nó không sửa lỗi cấu hình hoặc deadlock.

## 4. Readiness probe: quyết định Pod có nhận traffic mới hay không

### 4.1. Readiness probe làm gì?

Readiness probe kiểm tra ứng dụng có thể xử lý request mới một cách an toàn hay không. Khi probe thành công, container được xem là Ready; nếu các điều kiện readiness khác cũng đạt, Pod Ready condition có thể chuyển True.

Khi readiness thất bại:

- Container không bị restart chỉ vì readiness fail.
- Pod chuyển sang NotReady khi điều kiện Ready không còn đạt.
- Endpoint của Service thông thường không còn được xem là endpoint sẵn sàng cho traffic mới.
- Kubelet tiếp tục chạy readiness probe để phát hiện khi ứng dụng hồi phục.

Readiness có thể phản ánh:

- Warm-up bắt buộc đã hoàn tất.
- Cấu hình và route hợp lệ.
- Connection pool tối thiểu hoạt động.
- Cache hoặc policy cần thiết đã sẵn sàng.
- Ứng dụng chưa ở trạng thái draining.
- Các dependency bắt buộc cho request quan trọng có khả năng phục vụ.

### 4.2. Readiness không phải liveness

Readiness thất bại có nghĩa là tạm thời không nhận traffic mới. Liveness thất bại có thể dẫn tới restart container.

Không dùng readiness để ép restart một Pod khi dependency bên ngoài bị lỗi. Không dùng liveness để kiểm tra mọi dependency vì sự cố database hoặc Redis có thể khiến tất cả Pod restart đồng thời.

Một cách phân chia phổ biến:

| Probe | Câu hỏi | Khi thất bại |
|---|---|---|
| Startup | Khởi tạo ban đầu đã hoàn tất chưa? | Restart container khi vượt failure threshold |
| Readiness | Có thể nhận request mới không? | Pod không Ready; ngừng chọn endpoint cho traffic mới |
| Liveness | Process có còn hoạt động và tự phục hồi được không? | Restart container khi vượt failure threshold |

### 4.3. Readiness endpoint nên phản ánh điều kiện phục vụ

Ví dụ logic:

~~~text
ready =
  startup_completed
  AND mandatory_warmup_completed
  AND required_configuration_valid
  AND mandatory_pool_usable
  AND NOT draining
  AND NOT fatal_local_error
~~~

Đây là logic minh họa. Mỗi service cần xác định dependency thực sự bắt buộc. Nếu một cache có thể miss và fallback an toàn về database, không nhất thiết giữ Pod NotReady cho tới khi cache đạt 100%.

Readiness endpoint nên đọc trạng thái nội bộ đã được cập nhật bởi ứng dụng, phản hồi nhanh và có timeout. Không nên thực hiện nhiều truy vấn nặng tới database hoặc API ngoài ở mỗi lần probe.

### 4.4. Readiness flapping

Readiness flapping xảy ra khi Pod liên tục chuyển Ready và NotReady. Nguyên nhân có thể là:

- Probe timeout quá thấp.
- Endpoint kiểm tra dependency chập chờn.
- Cache warm-up chưa ổn định.
- CPU throttling làm health handler chậm.
- Connection pool cạn trong thời gian tải tăng.
- Readiness logic dùng ngưỡng quá nhạy.

Flapping làm endpoint liên tục thêm/bớt khỏi Service, gây phân phối traffic không ổn định và khiến Deployment khó tiến triển.

Cách xử lý:

- Tách health endpoint nhanh khỏi tác vụ nặng.
- Chọn timeout và period phù hợp.
- Dùng failureThreshold để tránh phản ứng với một lần lỗi ngắn.
- Dùng successThreshold cho readiness nếu cần nhiều lần thành công liên tiếp trước khi phục hồi.
- Đặt hysteresis trong logic readiness nếu tín hiệu đầu vào nhiễu.
- Không biến lỗi dependency tạm thời thành NotReady cho mọi replica nếu request vẫn có fallback an toàn.

## 5. minReadySeconds: thời gian ổn định trước khi Deployment tính Available

### 5.1. minReadySeconds làm gì?

minReadySeconds là trường trong Deployment spec. Nó quy định số giây một Pod phải ở trạng thái Ready liên tục mà không có container crash trước khi Deployment xem Pod đó là Available.

Ví dụ:

~~~yaml
spec:
  replicas: 3
  minReadySeconds: 30
~~~

Nếu Pod chuyển Ready tại thời điểm T0, Deployment chỉ tính Pod đó là Available sau khi nó duy trì Ready trong ít nhất 30 giây. Nếu readiness thất bại trong khoảng đó, Pod không đạt điều kiện Available; thời gian ổn định phải được tích lũy lại sau khi Pod trở lại Ready.

minReadySeconds giúp Deployment tránh tiến rollout quá nhanh qua một Pod chỉ vừa chạm Ready nhưng nhanh chóng mất ổn định.

### 5.2. minReadySeconds không phải probe

minReadySeconds:

- Không gọi endpoint health.
- Không kiểm tra database hoặc cache.
- Không thay thế readiness probe.
- Không restart container khi hết thời gian.
- Không bảo đảm business metric tốt.
- Không tạo slow start hoặc tăng traffic theo weight.
- Không tự đợi cloud load balancer healthy trừ khi trạng thái đó được tích hợp vào Pod readiness bằng cơ chế riêng.

Nó chỉ thay đổi cách Deployment controller tính trạng thái Available dựa trên Ready liên tục.

### 5.3. Ready và Available khác nhau

| Trạng thái | Ý nghĩa | Thành phần sử dụng |
|---|---|---|
| Container Running | Process đang chạy | Runtime/kubelet |
| Pod Ready | Các điều kiện readiness của Pod đạt | Service endpoint selection và controller |
| EndpointSlice ready | Endpoint được công bố là sẵn sàng theo trạng thái Pod và policy | Service data plane, proxy/controller |
| Deployment Available | Pod Ready liên tục đủ minReadySeconds | Deployment controller và rollout accounting |

Một Pod có thể Ready nhưng chưa Available. Trong thời gian này, Pod vẫn có thể nhận traffic qua Service sau khi EndpointSlice và data plane cập nhật.

Đây là điểm thường bị hiểu nhầm: **minReadySeconds không tạo ra khoảng thời gian “không nhận traffic” sau khi readiness thành công**.

### 5.4. minReadySeconds giúp phát hiện điều gì?

Nó hữu ích khi:

- Ứng dụng thường khởi động xong rồi lỗi sau vài giây.
- Readiness có thể chớp thành công trước khi một lỗi runtime xuất hiện.
- Cần cho Deployment quan sát một khoảng Ready liên tục trước khi scale down Pod cũ.
- Muốn giảm khả năng rollout tiến qua các Pod vừa Ready nhưng không ổn định.

Tuy nhiên, nếu lỗi chỉ xuất hiện sau vài phút hoặc khi có traffic đặc biệt, minReadySeconds ngắn không phát hiện được. Khi đó cần canary analysis, smoke test, synthetic transaction và post-deployment observation.

## 6. Phối hợp ba cơ chế trong một Rolling Update

### 6.1. Thứ tự hoạt động

Một trình tự khuyến nghị:

1. Deployment tạo Pod mới.
2. Container bắt đầu chạy.
3. Startup probe chờ quá trình khởi tạo ban đầu hoàn tất.
4. Khi startup probe thành công, readiness và liveness probe bắt đầu.
5. Ứng dụng hoàn tất warm-up bắt buộc.
6. Readiness probe thành công.
7. Pod chuyển Ready và có thể được đưa vào Service endpoint.
8. minReadySeconds bắt đầu tính thời gian Ready liên tục.
9. Khi đủ thời gian, Deployment tính Pod là Available.
10. Deployment có thể giảm số Pod ở ReplicaSet cũ và tiếp tục batch tiếp theo theo maxSurge/maxUnavailable.

Nếu readiness fail trong thời gian minReadySeconds, Pod không còn Ready. Deployment chưa thể tính Pod đó là Available; Service cũng ngừng chọn endpoint cho traffic mới khi trạng thái endpoint hội tụ.

### 6.2. Ví dụ với ba replica

Giả sử:

- Deployment có 3 replica.
- maxSurge = 1.
- maxUnavailable = 0.
- minReadySeconds = 30.
- Startup và warm-up hoàn tất sau khoảng 60 giây.

Trình tự:

| Thời điểm tương đối | Trạng thái | Tác động |
|---|---|---|
| T0 | Pod candidate được tạo | ReplicaSet mới bắt đầu |
| T0–T60 | Startup/warm-up | Chưa Ready, không nhận traffic từ Service |
| T60 | Readiness thành công | Pod Ready; endpoint có thể được thêm sau propagation |
| T60–T90 | Ready liên tục | Pod có thể nhận traffic; Deployment chưa tính Available |
| T90 | Đủ minReadySeconds | Pod được tính Available |
| Sau T90 | Deployment có thể scale down một Pod cũ | Rollout tiến sang bước tiếp theo |

Thời điểm endpoint được sử dụng thực tế còn phụ thuộc EndpointSlice và data plane propagation. Bảng là timeline logic để minh họa quan hệ giữa các trạng thái.

Với maxUnavailable bằng 0, Deployment giữ đủ số Pod Available theo policy trong khi chờ Pod mới trở thành Available. Tuy nhiên, candidate có thể nhận traffic ngay sau khi Ready; minReadySeconds không bảo đảm candidate chưa nhận traffic trong 30 giây.

### 6.3. Nếu Pod mất readiness trước khi đủ thời gian

Giả sử Pod Ready ở T60, readiness fail ở T75 rồi thành công lại ở T82:

- Tại T75 Pod chuyển NotReady khi điều kiện readiness cập nhật.
- Endpoint không còn được chọn cho traffic mới sau khi routing cập nhật.
- Bộ đếm ổn định liên tục không còn đạt điều kiện.
- Khi Pod Ready lại, khoảng minReadySeconds được tính lại.
- Deployment chỉ tính Available sau khi Pod giữ Ready liên tục đủ thời gian.

Điều này làm rollout chậm hơn nhưng giúp tránh scale down Pod cũ dựa trên một candidate không ổn định.

## 7. Ví dụ Deployment YAML phối hợp startup, readiness và minReadySeconds

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  minReadySeconds: 30
  progressDeadlineSeconds: 600
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: app
          image: registry.example.com/orders-api@sha256:APPROVED_DIGEST
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 1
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

Các giá trị là ví dụ, cần điều chỉnh theo service và môi trường.

- Startup probe có budget xấp xỉ 150 giây theo chu kỳ probe.
- Readiness probe kiểm tra khả năng nhận request mới.
- Liveness probe kiểm tra process có còn hoạt động.
- minReadySeconds yêu cầu Pod Ready liên tục 30 giây trước khi Deployment tính Available.
- maxSurge 1 cho phép thêm tối đa một Pod vượt số replica mong muốn trong quá trình rollout.
- maxUnavailable 0 yêu cầu Deployment giữ số Pod Available theo mức mong muốn trong khi rollout tiến triển, với điều kiện cluster đủ tài nguyên.
- progressDeadlineSeconds là giới hạn thời gian Deployment chờ tiến triển trước khi báo trạng thái rollout bị đình trệ.

### 7.1. Hợp đồng của ba endpoint

Ứng dụng cần triển khai endpoint với semantics riêng:

| Endpoint | Trả thành công khi | Không nên kiểm tra |
|---|---|---|
| /startupz | Khởi tạo ban đầu đã hoàn tất | Business transaction nặng |
| /readyz | Có thể nhận request mới và warm-up bắt buộc đã đạt | Toàn bộ dependency tùy chọn |
| /livez | Process còn phản hồi và không bị kẹt không thể phục hồi | Database/Redis/API ngoài như điều kiện duy nhất |

Nếu endpoint /startupz chỉ kiểm tra port đã mở, startup probe không bảo vệ được quá trình khởi tạo. Nếu /readyz chỉ kiểm tra process đang chạy, Pod có thể nhận traffic quá sớm. Nếu /livez gọi database mỗi lần, database incident có thể làm tất cả container restart.

## 8. Chọn minReadySeconds như thế nào?

### 8.1. Dựa trên độ ổn định sau readiness

Đo khoảng thời gian từ lúc Pod Ready tới khi xuất hiện lỗi startup muộn hoặc readiness flap. Chọn minReadySeconds đủ để bắt được dạng bất ổn mà team muốn ngăn trước khi scale down Pod cũ.

Không dùng minReadySeconds để bù cho readiness endpoint sai. Nếu Pod Ready trong khi cache bắt buộc chưa nạp xong, cần sửa readiness logic.

### 8.2. Cân bằng độ an toàn và thời gian rollout

minReadySeconds quá thấp:

- Pod vừa Ready có thể được tính Available gần như ngay.
- Deployment có thể scale down Pod cũ sớm.
- Một lỗi xảy ra ngay sau Ready có thể chưa được phát hiện trước khi rollout tiến.

minReadySeconds quá cao:

- Rollout chậm hơn.
- Pod mới chiếm tài nguyên surge lâu hơn.
- Thời gian giữ đồng thời phiên bản cũ và mới tăng.
- Release có thể khó hoàn thành trong cửa sổ triển khai ngắn.
- Không đảm bảo phát hiện lỗi chỉ xuất hiện sau thời gian dài hơn giá trị đã đặt.

Chọn thời gian theo dữ liệu thực tế và risk appetite. Một service API có startup ổn định có thể dùng thời gian ngắn; một service có cache warm-up và dependency phức tạp cần quan sát kỹ hơn.

### 8.3. Không nhầm minReadySeconds với soak period của Canary

Canary soak period là thời gian quan sát candidate dưới traffic được kiểm soát và đánh giá metric. minReadySeconds chỉ là thời gian Pod phải giữ Ready trước khi Deployment tính Available.

Nếu cần chờ candidate nhận đủ mẫu request hoặc chạy business metric trong 10 phút, hãy dùng rollout controller, analysis job hoặc release gate phù hợp. Đặt minReadySeconds = 600 không tự tạo một Canary analysis.

## 9. Phối hợp với maxSurge và maxUnavailable

### 9.1. maxSurge

maxSurge giới hạn số Pod có thể vượt quá số replica mong muốn trong Rolling Update. Surge Pod cung cấp capacity để khởi tạo phiên bản mới trong khi phiên bản cũ vẫn phục vụ.

Nếu startup và minReadySeconds dài, Pod surge có thể tồn tại lâu hơn trước khi được tính Available. Cần đủ node capacity, quota, IP và tài nguyên cho thời gian overlap.

### 9.2. maxUnavailable

maxUnavailable giới hạn số Pod Available có thể thấp hơn số replica mong muốn trong quá trình rollout.

Với maxUnavailable = 0, Deployment cần Pod mới trở thành Available trước khi có thể giảm Pod cũ theo cách giữ đủ availability. minReadySeconds vì vậy có ảnh hưởng rõ tới tốc độ scale down ReplicaSet cũ.

Nếu maxUnavailable lớn hơn 0, rollout có thể chấp nhận giảm số Pod Available trong giới hạn đó. Đây là trade-off giữa tốc độ, capacity và availability.

### 9.3. Tính capacity

Khi thiết kế:

- Tính số Pod cũ và mới cùng chạy.
- Tính CPU/memory requests và limits.
- Tính connection pool tới database/Redis.
- Tính tải warm-up của candidate.
- Tính traffic mà Pod Ready mới có thể nhận trước khi Available.
- Tính headroom nếu một node hoặc zone mất.

Không giả định Pod chưa Available thì chưa nhận traffic. Khi Ready, nó có thể tham gia routing trước khi minReadySeconds kết thúc.

## 10. progressDeadlineSeconds và rollout bị đình trệ

progressDeadlineSeconds quy định khoảng thời gian Deployment chờ tiến triển trước khi báo ProgressDeadlineExceeded. Deployment controller có thể tiếp tục retry và cập nhật trạng thái; trường này không tự động rollback về revision trước.

Khi đặt deadline, cần tính tới:

- Scheduling và image pull.
- Startup probe budget.
- Mandatory warm-up.
- Readiness probe detection.
- EndpointSlice và backend registration.
- minReadySeconds.
- Thời gian tạo và thay Pod theo batch.
- Các khoảng chờ do quota hoặc node capacity.

Không đặt deadline ngắn hơn khoảng thời gian cần thiết cho một Pod mới hoàn tất startup và trở thành Available. Ngược lại, deadline quá dài làm rollout lỗi bị phát hiện muộn.

Khi Deployment báo ProgressDeadlineExceeded:

1. Xem Deployment condition và events.
2. Xác định Pod đang Pending, starting, NotReady hay chưa Available.
3. Kiểm tra startup/readiness/liveness probe.
4. Kiểm tra warm-up, image pull, quota và node capacity.
5. Kiểm tra minReadySeconds và thời gian ổn định.
6. Kiểm tra EndpointSlice/backend registration.
7. Quyết định sửa nguyên nhân, pause rollout hoặc rollback theo compatibility.

Không xem ProgressDeadlineExceeded là bằng chứng chắc chắn rằng ứng dụng mới lỗi. Nó cho biết rollout không đạt tiến triển theo deadline; nguyên nhân có thể nằm ở scheduling, registry, probe, warm-up hoặc capacity.

## 11. Readiness gate và backend registration

Pod Ready, EndpointSlice ready và cloud load balancer target healthy là các trạng thái liên quan nhưng khác nhau.

### 11.1. EndpointSlice

Khi Pod Ready, EndpointSlice controller có thể cập nhật endpoint tương ứng để Service data plane chọn endpoint đó. Có độ trễ giữa readiness transition và khi mọi proxy/node nhận cập nhật.

minReadySeconds không chờ EndpointSlice propagation. Nó không trì hoãn Pod Ready.

### 11.2. Readiness gate tùy chỉnh

Nếu hệ thống cần đợi controller bên ngoài xác nhận một điều kiện như target registration, có thể dùng readinessGates với custom Pod condition:

~~~yaml
spec:
  readinessGates:
    - conditionType: networking.example.com/target-healthy
~~~

Một controller cần cập nhật condition này. Khi readiness gate chưa True, Pod Ready condition chưa đạt. Đây là cơ chế khác với minReadySeconds.

Không tạo readiness gate nếu không có controller sở hữu condition đó; nếu không Pod có thể bị giữ NotReady vô thời hạn.

### 11.3. Backend registration

Cloud load balancer có thể đăng ký target và chạy health check sau khi Pod hoặc Node được phát hiện. Tùy integration, target có thể cần thêm thời gian để healthy.

Nếu target health là điều kiện bắt buộc trước khi traffic được mở, cần tích hợp tín hiệu đó vào readiness hoặc rollout gate phù hợp. minReadySeconds không thay thế target health check.

## 12. Warm-up và slow start

Readiness quyết định thời điểm backend có thể nhận traffic. minReadySeconds quyết định thời điểm Deployment tính backend là Available. Slow start quyết định tốc độ tăng traffic tới một backend đã healthy.

Ba điều này không thay thế nhau:

| Cơ chế | Mục đích | Có trực tiếp điều chỉnh traffic weight? |
|---|---|---|
| Startup probe | Chờ khởi tạo ban đầu | Không |
| Readiness probe | Cho biết có nhận request mới được không | Gián tiếp, qua endpoint eligibility |
| minReadySeconds | Chờ Ready liên tục trước khi tính Available | Không |
| Load balancer/service mesh slow start | Tăng traffic tới target mới theo thời gian | Có |
| Canary analysis | Quan sát candidate dưới một phần traffic và quyết định promote | Có thể điều khiển weight qua controller |

Nếu backend cần cache warm-up trước khi nhận bất kỳ request nào, readiness phải giữ false. Nếu backend đã có thể phục vụ an toàn nhưng cần tăng traffic dần để tránh spike, dùng slow start ở gateway/load balancer hoặc service mesh.

Không để candidate nhận traffic production chỉ vì minReadySeconds đã hết. Cần health, smoke test và policy gate phù hợp.

## 13. Những cấu hình probe thường gây lỗi

### 13.1. Startup probe budget quá ngắn

Triệu chứng:

- Container restart trong lúc khởi động.
- Pod vào CrashLoopBackOff.
- Deployment không có Pod Available.
- Log cho thấy warm-up vẫn đang chạy khi container bị restart.

Điều tra:

- Đo startup duration p95/p99.
- Kiểm tra node CPU/memory pressure.
- Kiểm tra image pull và secret mount.
- Kiểm tra dependency initialization.
- Đặt lại failureThreshold/period/timeout theo dữ liệu.

### 13.2. Readiness thành công quá sớm

Triệu chứng:

- Pod Ready nhưng request đầu tiên lỗi.
- Latency cao trong giai đoạn đầu.
- Cache miss hoặc connection pool chưa sẵn sàng.
- Smoke test thất bại ngay sau khi endpoint được công bố.

Khắc phục:

- Đưa điều kiện warm-up bắt buộc vào readiness.
- Chỉ trả success khi app thực sự phục vụ được request.
- Chạy synthetic request trước khi mở traffic rộng.
- Dùng slow start nếu backend đã healthy nhưng cần tăng tải dần.

### 13.3. Readiness kiểm tra dependency quá sâu

Triệu chứng:

- Tất cả Pod chuyển NotReady khi database chập chờn.
- Endpoint liên tục biến mất và quay lại.
- Traffic dồn lên ít Pod còn Ready.
- Sự cố dependency bị khuếch đại thành outage.

Khắc phục:

- Kiểm tra dependency tối thiểu cần thiết.
- Dùng timeout ngắn và circuit breaker.
- Dựa trên trạng thái dependency được cache trong app.
- Có fallback an toàn cho dependency tùy chọn.

### 13.4. Dùng liveness để kiểm tra readiness

Triệu chứng:

- Container restart khi downstream tạm lỗi.
- Nhiều Pod restart cùng lúc.
- Kết nối và cache phải warm-up lại.
- Tải dependency tăng thêm do restart.

Khắc phục: tách /livez và /readyz. Liveness chỉ phát hiện process không thể tự phục hồi; readiness quyết định traffic.

### 13.5. minReadySeconds bị hiểu là traffic hold

Triệu chứng:

- Người vận hành kỳ vọng Pod không nhận traffic trong 30 giây sau Ready.
- Nhưng request đã tới Pod trong thời gian đó.
- Metric cho thấy candidate có traffic trước khi Deployment Available.

Khắc phục: nếu cần giữ traffic bằng 0 trong giai đoạn quan sát, dùng route policy hoặc rollout orchestration để giữ candidate ngoài Service/traffic pool cho tới khi gate đạt. minReadySeconds chỉ ảnh hưởng Available accounting.

### 13.6. minReadySeconds quá cao

Triệu chứng:

- Rollout tiến rất chậm dù Pod Ready.
- Replica cũ và mới cùng chạy lâu.
- Surge capacity bị giữ.
- Pipeline có thể vượt thời gian triển khai dự kiến.

Khắc phục: chọn khoảng ổn định có căn cứ; không dùng nó thay cho canary soak period hoặc business analysis.

## 14. Quan sát và chẩn đoán rollout

Cần quan sát cả trạng thái probe, Deployment và routing.

### 14.1. Các lệnh quan sát cơ bản

~~~bash
kubectl get deployment orders-api -w
kubectl get pods -l app=orders-api -w
kubectl describe deployment orders-api
kubectl rollout status deployment/orders-api
kubectl get events --sort-by=.lastTimestamp
kubectl get endpointslice -l kubernetes.io/service-name=orders-api -w
~~~

Các lệnh trên dùng để quan sát. Cần chạy đúng context và namespace của môi trường lab hoặc production được phép.

### 14.2. Đọc trạng thái Deployment

Các trường thường cần đối chiếu:

- desired replicas.
- updated replicas.
- ready replicas.
- available replicas.
- unavailable replicas.
- conditions và reason.
- rollout revision.

Ready replicas phản ánh Pod đã Ready. Available replicas phản ánh điều kiện Available có xét minReadySeconds. Nếu Ready tăng nhưng Available chưa tăng, có thể Pod chưa duy trì Ready đủ thời gian hoặc có container restart.

### 14.3. Metric và log cần theo dõi

| Nhóm | Tín hiệu | Câu hỏi |
|---|---|---|
| Startup | Startup duration, startup probe failures | Pod khởi động có vượt budget không? |
| Readiness | Readiness failures, transition count | Pod có thực sự sẵn sàng và ổn định không? |
| Liveness | Restart count, liveness failures | Process có bị kẹt hoặc restart liên tục không? |
| Deployment | Ready/Available replicas, rollout duration | Controller có thể tiến rollout không? |
| Routing | EndpointSlice ready count, target health | Backend có được routing layer nhận diện không? |
| Traffic | Request count theo release/Pod | Pod Ready có nhận traffic quá sớm hoặc sai tỷ lệ không? |
| Quality | 5xx, timeout, p95/p99 latency | Request có thành công sau khi Pod nhận traffic không? |
| Capacity | CPU, memory, throttling, pool saturation | Warm-up và surge có gây quá tải không? |

Gắn release ID, image digest và Pod identity vào log/trace để phân biệt candidate với stable. Tránh dùng user/session ID làm metric label có cardinality cao.

## 15. Bài thực hành: phối hợp probe và minReadySeconds trong Rolling Update

### Mục tiêu

Triển khai orders-api với startup probe, readiness probe, liveness probe và minReadySeconds. Mô phỏng warm-up chậm, readiness flapping và rollout tiến quá sớm để quan sát sự khác nhau giữa Pod Ready và Deployment Available.

### Chuẩn bị

- Kubernetes cluster thử nghiệm.
- Namespace riêng cho lab.
- Ứng dụng có /startupz, /readyz và /livez.
- Một cơ chế mô phỏng startup duration và warm-up duration.
- Deployment có 3 replica.
- Service trỏ tới Pod theo label.
- Dashboard hoặc lệnh theo dõi Pod, EndpointSlice và Deployment.
- Image stable và candidate riêng.

### Kịch bản A — Startup chậm

1. Deploy phiên bản có startup mất khoảng 90 giây.
2. Cấu hình startup probe chỉ cho budget 60 giây.
3. Quan sát container restart và Pod events.
4. Tăng startup budget lên phù hợp với thời gian đo.
5. Deploy lại và xác minh startup probe thành công.
6. Quan sát readiness/liveness chỉ bắt đầu sau startup success.

Câu hỏi: Vì sao tăng initialDelay của liveness không giải quyết tốt bằng startup probe trong trường hợp này?

### Kịch bản B — Readiness sau warm-up

1. Cho process khởi động trong 20 giây.
2. Cho cache warm-up kéo dài thêm 40 giây.
3. Startup probe thành công khi process initialization hoàn tất.
4. Readiness tiếp tục fail trong khi cache bắt buộc chưa sẵn sàng.
5. Khi warm-up xong, readiness trả success.
6. Quan sát Pod Ready và EndpointSlice.

Câu hỏi: Vì sao startup probe có thể thành công trong khi Pod vẫn NotReady?

### Kịch bản C — minReadySeconds

1. Đặt minReadySeconds = 30, maxSurge = 1, maxUnavailable = 0.
2. Deploy candidate.
3. Ghi thời điểm Pod Ready.
4. Quan sát EndpointSlice và gửi request thử sau khi Pod Ready.
5. Ghi thời điểm Deployment tăng availableReplicas.
6. Làm readiness fail trước khi đủ 30 giây.
7. Quan sát Pod rời Ready và thời gian Available phải chờ lại.

Câu hỏi: Trong khoảng Ready nhưng chưa Available, Pod có thể nhận traffic không? Vì sao?

### Kịch bản D — So sánh thời gian rollout

Chạy các cấu hình:

- minReadySeconds = 0.
- minReadySeconds = 15.
- minReadySeconds = 30.
- minReadySeconds = 60.

Giữ startup, warm-up và số replica như nhau. Ghi tổng thời gian rollout, thời gian giữ Pod cũ và số lần readiness flap. Không thay đổi nhiều biến cùng lúc để kết quả có thể so sánh.

### Bảng ghi kết quả

| Lần chạy | Startup budget | Warm-up | minReadySeconds | Pod Ready lúc | Pod Available lúc | Rollout hoàn tất | Ghi chú |
|---|---:|---:|---:|---|---|---|---|
| A |  |  |  |  |  |  |  |
| B |  |  |  |  |  |  |  |
| C |  |  |  |  |  |  |  |
| D |  |  |  |  |  |  |  |

### Tiêu chí hoàn thành

- Startup probe bảo vệ ứng dụng khởi động chậm.
- Readiness chỉ thành công sau warm-up bắt buộc.
- Liveness không phụ thuộc trực tiếp vào database hoặc API ngoài.
- Phân biệt được Pod Ready và Deployment Available.
- Chứng minh Pod có thể nhận traffic trước khi minReadySeconds kết thúc.
- Quan sát được readiness failure làm endpoint không còn Ready.
- Giải thích được tác động minReadySeconds lên tốc độ Rolling Update.
- Có metric và log để tìm nguyên nhân rollout chậm.

## 16. Checklist cấu hình trước khi rollout

- [ ] Startup probe phản ánh giai đoạn khởi tạo ban đầu.
- [ ] Startup budget dựa trên dữ liệu startup p95/p99 và margin.
- [ ] Readiness probe phản ánh khả năng nhận request mới.
- [ ] Warm-up bắt buộc được đưa vào readiness contract.
- [ ] Liveness chỉ kiểm tra process có thể tự phục hồi.
- [ ] Readiness handler nhanh và không gọi dependency nặng liên tục.
- [ ] failureThreshold, successThreshold, periodSeconds và timeoutSeconds được chọn có căn cứ.
- [ ] minReadySeconds được đặt trong Deployment spec.
- [ ] Hiểu rằng minReadySeconds trì hoãn Available, không trì hoãn Ready hoặc traffic.
- [ ] maxSurge/maxUnavailable phù hợp capacity và mức availability.
- [ ] progressDeadlineSeconds đủ cho startup, warm-up và rollout progress.
- [ ] Có thể phân biệt Ready replicas với Available replicas.
- [ ] EndpointSlice và target health được kiểm tra nếu có external routing.
- [ ] Readiness gates chỉ dùng khi có controller cập nhật custom condition.
- [ ] Slow start hoặc canary analysis được dùng khi cần kiểm soát traffic.
- [ ] Có xử lý readiness flapping và dependency degradation.
- [ ] Có drain và termination grace period phù hợp.
- [ ] Có dashboard cho probe, rollout, routing, latency và error rate.
- [ ] Có tiêu chí pause/rollback khi rollout không tiến triển.
- [ ] Đã diễn tập warm-up chậm và readiness failure trước production.

## 17. Tự đánh giá

Người học hoàn thành bài khi có thể giải thích đúng quan hệ giữa startup probe, readiness probe và minReadySeconds. Người học phải chỉ ra thời điểm ứng dụng hoàn tất startup, thời điểm Pod Ready, thời điểm endpoint được routing và thời điểm Deployment tính Pod Available.

**Sai lầm cần tránh:** dùng startup probe thay readiness; dùng readiness thay liveness; để readiness trả thành công khi warm-up bắt buộc chưa xong; nghĩ minReadySeconds giữ Pod ngoài Service; dùng minReadySeconds như Canary soak period; đặt progressDeadlineSeconds ngắn hơn startup budget; và cho rằng rollout bị đình trệ sẽ tự rollback.

Kết quả cuối cùng là một Deployment có startup budget phù hợp, readiness phản ánh khả năng phục vụ thực tế và minReadySeconds được dùng đúng để kiểm soát tiến độ rollout. Nhờ đó, Kubernetes có đủ tín hiệu để chờ ứng dụng khởi động, chỉ đưa backend vào Service khi sẵn sàng và chỉ tính Pod là Available sau khoảng ổn định đã định nghĩa.

