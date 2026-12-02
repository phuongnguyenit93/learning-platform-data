# Chọn ngưỡng thất bại, chu kỳ kiểm tra và thời gian khởi động phù hợp

Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, health check giúp nền tảng xác định một instance đã khởi động, có thể nhận traffic hay cần được khởi động lại. Trên Kubernetes, startup probe, readiness probe và liveness probe có mục tiêu khác nhau. Việc chọn `failureThreshold`, `periodSeconds`, `timeoutSeconds`, `successThreshold` và ngân sách khởi động không phù hợp có thể làm Pod bị restart quá sớm, nhận traffic khi chưa sẵn sàng hoặc tiếp tục giữ traffic dù ứng dụng đã lỗi.

Một cấu hình tốt phải cân bằng ba mục tiêu: phát hiện lỗi đủ nhanh, không nhầm trạng thái khởi động chậm hoặc sự cố dependency tạm thời thành lỗi chết tiến trình, và không tạo thêm tải hay gián đoạn trong lúc hệ thống đang phục hồi. Ngưỡng probe cần dựa trên số liệu startup thực tế, thời gian xử lý request, đặc tính dependency và SLO của dịch vụ.

## 1. Ba loại probe và hành động của Kubernetes

| Probe | Câu hỏi | Khi thất bại liên tiếp đủ ngưỡng | Mục đích chính |
|---|---|---|---|
| Startup | Ứng dụng đã hoàn tất khởi tạo chưa? | Container bị restart | Cho ứng dụng thời gian khởi động dài hoặc không ổn định |
| Readiness | Instance hiện có thể nhận request mới không? | Pod bị đánh dấu NotReady và không được chọn làm endpoint sẵn sàng của Service | Điều khiển traffic vào instance |
| Liveness | Tiến trình còn hoạt động và có khả năng tự phục hồi không? | Container bị restart | Phát hiện deadlock hoặc trạng thái không thể phục hồi |

Ba probe không thay thế nhau. Readiness thất bại không tự restart container; liveness thất bại có thể restart container; startup probe ngăn liveness/readiness chạy cho đến khi ứng dụng vượt qua giai đoạn khởi động.

```mermaid
flowchart TD
    A[Container bắt đầu chạy] --> B[Startup probe]
    B -->|Chưa đạt ngưỡng thất bại| B
    B -->|Thành công| C[Readiness và Liveness bắt đầu]
    C --> D{Readiness đạt?}
    D -->|Có| E[Pod có thể nhận traffic]
    D -->|Không| F[Pod NotReady, ngừng nhận traffic mới]
    E --> G{Liveness đạt?}
    F --> G
    G -->|Có| C
    G -->|Thất bại liên tiếp đủ ngưỡng| H[Restart container]
    B -->|Thất bại liên tiếp đủ ngưỡng| H
```

### 1.1. Startup probe

Startup probe dành cho ứng dụng cần thời gian khởi động, ví dụ phải tải model, dựng cache, chạy migration an toàn, nạp cấu hình hoặc thiết lập kết nối ban đầu. Trong khi startup probe chưa thành công, Kubernetes chưa chạy liveness và readiness probe của container đó.

Nếu startup probe thất bại liên tiếp đến `failureThreshold`, Kubernetes kết luận container chưa khởi động thành công và restart nó. Vì vậy, startup probe cần cho phép thời gian khởi động lớn nhất hợp lý, nhưng vẫn phải có giới hạn để phát hiện tiến trình treo ngay từ lúc khởi tạo.

### 1.2. Readiness probe

Readiness probe quyết định Pod có nên nhận traffic mới hay không. Khi probe thất bại, Pod được đánh dấu NotReady và endpoint tương ứng được loại khỏi tập endpoint sẵn sàng của Service sau khi trạng thái được truyền qua control plane/dataplane.

Readiness phù hợp để kiểm tra ứng dụng đã nạp cấu hình, mở listener, khởi tạo route và có thể xử lý loại request được giao. Nó cũng có thể kiểm tra dependency thiết yếu nếu ứng dụng thực sự không thể phục vụ khi dependency đó mất. Không nên đưa mọi dependency tùy chọn vào readiness vì một sự cố phụ có thể làm toàn bộ Pod cùng NotReady.

### 1.3. Liveness probe

Liveness probe xác định tiến trình có còn hoạt động theo cách có thể tự phục hồi không. Ví dụ, endpoint health có thể phát hiện event loop bị deadlock hoặc worker chính không còn tiến triển.

Không nên để liveness phụ thuộc trực tiếp vào database, cache, DNS hoặc API bên ngoài nếu các dependency đó có thể gặp sự cố độc lập. Nếu database ngừng hoạt động, mọi Pod cùng liveness fail rồi restart hàng loạt; điều này làm mất connection, tăng tải khởi động và có thể khiến sự cố nặng hơn. Với lỗi dependency, readiness thường phù hợp hơn nếu instance thực sự không thể nhận request.

## 2. Ý nghĩa các tham số probe

| Tham số | Ý nghĩa | Ảnh hưởng khi tăng giá trị |
|---|---|---|
| `initialDelaySeconds` | Số giây chờ trước khi bắt đầu probe | Trì hoãn lần kiểm tra đầu; có thể bỏ lỡ lỗi sớm nếu đặt quá lớn |
| `periodSeconds` | Khoảng thời gian giữa các lần probe | Giảm tần suất kiểm tra, giảm overhead nhưng phát hiện lỗi chậm hơn |
| `timeoutSeconds` | Thời gian tối đa một lần probe được phép chạy | Dung sai với phản hồi chậm hơn nhưng có thể làm chậm phát hiện probe bị treo |
| `failureThreshold` | Số lần thất bại liên tiếp để probe bị xem là thất bại | Chống flapping tốt hơn nhưng kéo dài thời gian phát hiện lỗi |
| `successThreshold` | Số lần thành công liên tiếp để chuyển về trạng thái thành công sau khi đã fail | Giảm việc chuyển Ready/NotReady liên tục nhưng tăng thời gian phục hồi trạng thái |
| `terminationGracePeriodSeconds` | Thời gian container được phép kết thúc sau khi bị restart do probe hoặc khi Pod dừng, tùy cấu hình áp dụng | Cho phép shutdown có kiểm soát nhưng kéo dài thời gian thay thế container |

Một số ràng buộc quan trọng của Kubernetes:

- `periodSeconds` và `timeoutSeconds` có giá trị mặc định 10 giây và 1 giây nếu không khai báo.
- `failureThreshold` mặc định là 3.
- `successThreshold` mặc định là 1.
- Với liveness và startup probe, `successThreshold` phải bằng 1.
- `successThreshold` của readiness có thể lớn hơn 1 để yêu cầu nhiều lần thành công liên tiếp trước khi đưa Pod trở lại Ready.
- `initialDelaySeconds` mặc định là 0; khi dùng startup probe, liveness/readiness chỉ bắt đầu sau khi startup probe thành công.

Giá trị mặc định không phải khuyến nghị chung. Hãy điều chỉnh theo SLO, tải, thời gian startup và mức độ nghiêm trọng của lỗi.

## 3. Tính thời gian phát hiện lỗi từ period và failure threshold

`periodSeconds` xác định tần suất probe; `failureThreshold` xác định cần bao nhiêu lần thất bại liên tiếp trước khi Kubernetes thực hiện hành động tương ứng.

Ước lượng đơn giản:

\[
T_{detect}\approx failureThreshold\times periodSeconds
\]

Đây là ước lượng để lập kế hoạch, không phải thời gian chính xác tuyệt đối. Thời điểm lỗi có thể xảy ra ngay trước hoặc ngay sau một lần probe; thời gian chạy probe, lịch thực thi của kubelet và cập nhật endpoint cũng ảnh hưởng thời điểm quan sát được. Đối với liveness, sau khi đạt ngưỡng còn có thời gian termination grace và khởi động container mới.

Ví dụ liveness:

- `periodSeconds: 10`
- `timeoutSeconds: 2`
- `failureThreshold: 3`

Nếu endpoint liên tục timeout, ngưỡng thất bại thường được phát hiện trong khoảng vài chục giây, xấp xỉ 30 giây theo công thức lập kế hoạch. Sau đó container mới bắt đầu quá trình kết thúc/restart; người vận hành cần tính thêm thời gian này khi đánh giá thời gian phục hồi.

### 3.1. Chọn failureThreshold theo loại probe

| Loại probe | Cách chọn ngưỡng | Lý do |
|---|---|---|
| Startup | Đủ lớn để bao phủ startup chậm hợp lệ | Không restart ứng dụng chỉ vì khởi tạo lâu |
| Readiness | Cân bằng giữa loại Pod lỗi nhanh và tránh flapping | Tránh đưa Pod vào/ra Service liên tục do một lỗi thoáng qua |
| Liveness | Chỉ restart khi có bằng chứng tiến trình không thể tự phục hồi | Tránh restart loop khi dependency hoặc hạ tầng gặp sự cố tạm thời |

Không nên đặt `failureThreshold: 1` cho mọi probe chỉ để phát hiện nhanh. Một lần timeout có thể do CPU contention, GC pause, network jitter hoặc kubelet bận. Ngược lại, đặt ngưỡng quá cao làm Pod lỗi tiếp tục nhận traffic lâu hơn cần thiết hoặc khiến tiến trình treo giữ tài nguyên.

## 4. Chọn periodSeconds và timeoutSeconds

### 4.1. PeriodSeconds

Chu kỳ kiểm tra quyết định mức độ thường xuyên kubelet hỏi trạng thái container.

- Chu kỳ ngắn giúp phát hiện trạng thái thay đổi nhanh hơn, nhưng tăng số lần probe và tải lên ứng dụng.
- Chu kỳ dài giảm overhead nhưng làm readiness phản ứng chậm khi instance đã khỏe trở lại hoặc vừa gặp lỗi.
- Nhiều container trong nhiều Pod có cùng chu kỳ có thể tạo đợt probe đồng thời; endpoint cần nhẹ và không thực hiện công việc nặng.

Đối với readiness của API có traffic cao, chu kỳ 3–5 giây có thể phù hợp nếu endpoint rất nhẹ và cần cập nhật traffic tương đối nhanh. Liveness có thể dùng chu kỳ 10–15 giây nếu ứng dụng không cần phát hiện deadlock tức thời. Đây chỉ là điểm bắt đầu để thử nghiệm, không phải cấu hình chuẩn cho mọi dịch vụ.

### 4.2. TimeoutSeconds

Timeout phải lớn hơn thời gian phản hồi bình thường của endpoint probe trong điều kiện tải dự kiến, nhưng đủ ngắn để phát hiện endpoint bị treo. Nếu endpoint readiness gọi database hoặc API ngoài, timeout của probe có thể bị kéo dài bởi dependency không cần thiết.

Probe endpoint nên:

- Trả kết quả nhanh và ổn định.
- Không thực hiện truy vấn lớn, scan bảng hoặc gọi nhiều dịch vụ.
- Không tạo side effect.
- Không phụ thuộc vào traffic người dùng hoặc queue backlog nếu các yếu tố đó không quyết định khả năng nhận request.
- Có timeout nội bộ ngắn hơn hoặc bằng timeout của probe.

Nếu probe timeout 1 giây nhưng endpoint thường mất 1,5 giây khi GC hoặc CPU cao, Pod có thể liên tục fail readiness dù request bình thường vẫn xử lý được. Nếu timeout 30 giây, hệ thống có thể mất quá lâu mới nhận ra endpoint bị treo. Hãy dùng histogram thời gian phản hồi của endpoint và thử dưới tải.

## 5. Tính startup budget bằng startupProbe

Startup time nên đo từ lúc tiến trình container bắt đầu đến khi ứng dụng thực sự sẵn sàng, không chỉ đến lúc cổng TCP mở. Các công việc có thể kéo dài:

- Nạp cấu hình và secrets.
- Khởi tạo framework, dependency injection và route.
- Tải model, rule, cache hoặc dữ liệu tham chiếu.
- Kiểm tra schema hoặc thực hiện bước khởi tạo cần thiết.
- Thiết lập pool kết nối và xác minh dependency thiết yếu.

Với startup probe, ngân sách xấp xỉ:

\[
T_{startup\ budget}\approx failureThreshold\times periodSeconds
\]

Ví dụ:

```yaml
startupProbe:
  httpGet:
    path: /startupz
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 36
```

Ngân sách startup xấp xỉ `36 × 5 = 180 giây`. Nếu ứng dụng khởi động hợp lệ trong tối đa 120 giây ở điều kiện tải và tài nguyên đã kiểm chứng, ngân sách 180 giây tạo khoảng dự phòng. Nếu startup vượt 180 giây, container sẽ bị restart theo hành vi startup probe.

Startup probe chỉ bắt đầu sau khi container đã chạy; nó không bao gồm thời gian Pod chờ schedule, kéo image hoặc chạy init container. Những giai đoạn đó cần được quan sát riêng khi phân tích thời gian rollout.

### 5.1. Vì sao startupProbe tốt hơn initialDelaySeconds lớn?

`initialDelaySeconds` trì hoãn probe một khoảng cố định. Nếu ứng dụng khởi động nhanh, hệ thống vẫn phải chờ hết delay mới kiểm tra; nếu ứng dụng khởi động chậm hơn dự kiến, liveness có thể bắt đầu quá sớm sau delay.

Startup probe kiểm tra liên tục cho đến khi thành công, trong giới hạn ngân sách. Ứng dụng khởi động nhanh được đánh dấu startup complete sớm; ứng dụng khởi động chậm vẫn có thời gian hợp lệ. Sau khi startup thành công, readiness và liveness bắt đầu theo cấu hình của chúng.

Không dùng startup probe để che giấu một ứng dụng bị treo vô hạn. Ngân sách cần dựa trên phân bố startup thực tế, có giới hạn và cảnh báo khi gần chạm ngưỡng.

## 6. Thiết kế endpoint health đúng mục tiêu

Nên cung cấp endpoint riêng cho từng mục tiêu:

| Endpoint ví dụ | Probe sử dụng | Nội dung kiểm tra |
|---|---|---|
| `/startupz` | Startup | Khởi tạo thiết yếu đã hoàn tất, cấu hình đã nạp, listener sẵn sàng |
| `/readyz` | Readiness | Instance có thể nhận loại request được giao ở thời điểm hiện tại |
| `/livez` | Liveness | Event loop/process còn tiến triển, không bị deadlock hoặc trạng thái nội bộ không thể phục hồi |

Không nên dùng một endpoint duy nhất kiểm tra mọi dependency cho cả ba probe. Nếu `/health` gọi database, Redis, Kafka, API ngoài và mọi thành phần phụ, một sự cố dependency có thể khiến liveness restart tất cả Pod.

### 6.1. Readiness và dependency

Chỉ đưa dependency vào readiness khi thiếu nó đồng nghĩa instance không thể phục vụ an toàn. Ví dụ, API đọc đơn hàng có thể vẫn phục vụ cache hoặc một số endpoint khi search service lỗi; không nên đánh dấu toàn Pod NotReady nếu chỉ một tính năng tùy chọn bị ảnh hưởng.

Với dependency dùng chung đang gặp sự cố, hãy cân nhắc tác động nếu mọi Pod cùng NotReady: traffic có thể bị dồn sang region khác, tạo quá tải hoặc làm mất toàn bộ capacity dù ứng dụng vẫn có thể phục vụ một phần request.

### 6.2. Liveness phải kiểm tra khả năng tự phục hồi

Liveness nên phát hiện tình trạng mà restart có khả năng khôi phục, chẳng hạn deadlock hoặc event loop ngừng tiến triển. Không dùng liveness để kiểm tra “mọi dependency đều khỏe”. Restart không sửa được database outage, DNS outage hay quota của dịch vụ ngoài; nó chỉ làm tăng số kết nối mới và áp lực lên hệ thống.

## 7. Chọn loại probe: HTTP, TCP, exec và gRPC

| Loại | Cách kiểm tra | Phù hợp | Lưu ý |
|---|---|---|---|
| HTTP GET | Gọi endpoint trong container | Web/API có endpoint health riêng | Mã trạng thái 200–399 được xem là thành công; endpoint phải nhẹ |
| TCP socket | Thử mở kết nối đến port | Dịch vụ TCP không có HTTP health endpoint | Chỉ chứng minh port nhận kết nối, không chứng minh nghiệp vụ sẵn sàng |
| Exec | Chạy command trong container | Kiểm tra trạng thái cục bộ đặc thù | Command tốn CPU hoặc tạo process liên tục có thể tăng overhead |
| gRPC | Gọi gRPC Health Checking Protocol | Service có triển khai health service tương thích | Cần khai báo đúng port/service; không thay thế kiểm tra khả năng phục vụ nghiệp vụ |

TCP probe thường quá nông cho API: port có thể mở trong khi ứng dụng chưa nạp route hoặc worker pool chưa hoạt động. Exec probe có thể hữu ích nhưng không nên chạy script nặng mỗi vài giây. gRPC probe yêu cầu service triển khai đúng health protocol; chỉ mở cổng gRPC không đủ để probe thành công.

## 8. Ví dụ cấu hình Kubernetes cho API khởi động chậm

Ví dụ sau minh họa một API cần tối đa khoảng ba phút để khởi động. Startup probe bảo vệ giai đoạn khởi tạo; readiness và liveness bắt đầu sau khi startup thành công.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 4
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
          image: registry.example.com/checkout-api:v2
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 1
            failureThreshold: 2
            successThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
```

Giải thích cấu hình minh họa:

- Startup cho tối đa khoảng 180 giây theo `36 × 5`; một lần startup probe thành công sẽ cho phép các probe còn lại bắt đầu.
- Readiness kiểm tra mỗi 5 giây; hai lần thất bại liên tiếp đưa Pod về NotReady. Hai lần thành công liên tiếp mới đưa Pod trở lại Ready, giúp giảm flapping.
- Liveness kiểm tra mỗi 10 giây; ba lần thất bại liên tiếp kích hoạt restart. Endpoint `/livez` phải độc lập với dependency bên ngoài.

Các giá trị cần được xác nhận bằng startup histogram và thử nghiệm tải của chính dịch vụ. `successThreshold: 2` ở readiness làm chậm thời điểm nhận traffic trở lại; đó là lựa chọn có chủ đích nếu endpoint có thể dao động, nhưng không nên đặt quá cao vì kéo dài thời gian phục hồi.

## 9. Ví dụ chọn ngưỡng theo số liệu startup và SLO

Giả sử checkout API có số liệu startup từ staging và production:

| Phân vị startup | Thời gian |
|---|---:|
| p50 | 24 giây |
| p95 | 48 giây |
| p99 | 75 giây |
| p99.9 | 105 giây |
| Giới hạn hợp lệ đã kiểm chứng | 120 giây |

Nhóm chọn startup budget 180 giây để có dự phòng cho cold cache hoặc node bận, thay vì chỉ đặt 75 giây theo p99. Ngưỡng này vẫn hữu hạn và đủ thấp để phát hiện startup bị treo.

Với readiness, nếu endpoint phản hồi bình thường trong 20–80 ms và cần phát hiện Pod không sẵn sàng trong khoảng 10–15 giây, có thể bắt đầu với `periodSeconds: 5`, `timeoutSeconds: 1`, `failureThreshold: 2`. Với liveness, nếu deadlock cần phát hiện trong khoảng 30–40 giây và một lần GC pause ngắn không nên gây restart, có thể dùng `periodSeconds: 10`, `timeoutSeconds: 2`, `failureThreshold: 3`.

Sau khi deploy, đo thời gian từ lúc lỗi xuất hiện đến khi Pod NotReady hoặc container restart. Nếu thực tế chậm hơn SLO, kiểm tra lịch probe và endpoint trước khi giảm threshold. Nếu restart tăng trong giờ cao điểm, kiểm tra probe timeout và CPU throttling trước khi kết luận ứng dụng chết.

## 10. Tránh flapping, restart loop và cascading failure

### 10.1. Flapping readiness

Readiness flapping xảy ra khi Pod liên tục chuyển Ready/NotReady do endpoint health có kết quả không ổn định. Nguyên nhân thường là:

- Endpoint probe phụ thuộc vào một dịch vụ chập chờn.
- `timeoutSeconds` quá thấp so với độ trễ thực tế khi tải cao.
- `failureThreshold` quá nhỏ.
- Probe endpoint thực hiện truy vấn nặng hoặc cạnh tranh connection pool với request thật.
- Readiness chỉ kiểm tra một thành phần tùy chọn không quyết định khả năng phục vụ toàn bộ request.

Giải pháp là làm endpoint nhẹ, giới hạn timeout nội bộ, chọn threshold phù hợp, phân biệt dependency thiết yếu và tùy chọn, đồng thời theo dõi số lần chuyển trạng thái.

### 10.2. Liveness restart loop

Nếu liveness quá nhạy, một đợt CPU throttling hoặc database outage có thể làm tất cả Pod fail cùng lúc. Kubernetes restart container, ứng dụng đồng loạt khởi tạo lại, tải database tăng thêm và thời gian phục hồi dài hơn.

Chỉ dùng liveness cho tình trạng process không thể tự phục hồi. Nếu hệ thống cần thời gian phục hồi sau dependency outage, hãy để ứng dụng retry có backoff và giữ liveness ổn định; readiness có thể tạm rút instance khỏi traffic nếu cần.

### 10.3. Probe không được trở thành nguồn tải

Một probe chạy mỗi giây trên hàng trăm Pod, mỗi lần gọi nhiều dependency, có thể tạo hàng trăm hoặc hàng nghìn request kiểm tra mỗi giây. Thiết kế endpoint O(1), tránh truy vấn lớn, tránh ghi log mỗi lần thành công và không dùng probe thay cho synthetic monitoring.

## 11. Health check trong rollout và autoscaling

Health check ảnh hưởng trực tiếp đến tốc độ và an toàn của deployment:

| Chiến lược | Vai trò probe | Rủi ro cần chú ý |
|---|---|---|
| Recreate | Chỉ đưa phiên bản mới vào phục vụ khi startup và readiness đạt | Nếu startup budget quá ngắn, phiên bản mới restart liên tục và downtime kéo dài |
| Rolling Update | Readiness xác định Pod mới có thể nhận traffic; liveness phát hiện process hỏng | Readiness quá dễ có thể gửi traffic sớm; quá chặt có thể làm rollout thiếu capacity |
| Blue-Green | Xác minh Green sẵn sàng trước khi chuyển route; tiếp tục theo dõi sau cutover | Probe nội bộ khỏe không bảo đảm global route hoặc dependency ngoài khỏe |
| Canary | So sánh health và metric theo version/cohort trước khi tăng traffic | Probe chung có thể che lỗi chỉ xuất hiện ở một route hoặc một nhóm người dùng |

Probe cũng ảnh hưởng autoscaling. Pod mới có thể được tạo nhưng chưa Ready; HPA hoặc hệ thống autoscaling cần phân biệt capacity đã tạo với capacity thực sự phục vụ. Nếu startup lâu, queue hoặc request có thể dồn lên Pod cũ trong lúc chờ Pod mới sẵn sàng.

Readiness không thay thế metric SLO. Một Pod có thể trả `/readyz` thành công nhưng vẫn có error rate cao cho một API cụ thể. Canary cần kết hợp health check với error rate, latency, saturation và chỉ số nghiệp vụ.

## 12. Health check ở cloud load balancer

Cloud load balancer thường có health check riêng với readiness/liveness của Kubernetes. Một target có thể được coi là healthy ở load balancer nhưng Pod đã NotReady, hoặc ngược lại, tùy đường đi và thời gian propagation.

Khi cấu hình, xác định:

- Health check đang kiểm tra node, Pod, ingress hay ứng dụng cuối?
- Probe path có xác thực hoặc yêu cầu header đặc biệt không?
- Interval, timeout, healthy threshold và unhealthy threshold của load balancer là bao nhiêu?
- Thời gian deregistration/draining có đủ cho request đang chạy không?
- Trạng thái healthy có được cập nhật đồng bộ với EndpointSlice và ingress không?
- Có region hoặc target group nào dùng ngưỡng khác không?

Không nên dùng cùng một endpoint liveness cho load balancer nếu mục tiêu của load balancer là xác định khả năng nhận traffic. Thường endpoint readiness phù hợp hơn. Health check của load balancer cần được kiểm thử cùng Kubernetes probes để tránh hai hệ thống đưa ra quyết định trái ngược.

## 13. Quy trình chọn ngưỡng thực tế

1. **Đo startup:** thu thập p50/p95/p99/p99.9 từ lúc process bắt đầu đến lúc thực sự sẵn sàng; phân biệt cold start, warm start và tải cao.
2. **Xác định hành vi lỗi:** phân loại lỗi khởi tạo, không sẵn sàng tạm thời, deadlock và dependency outage.
3. **Thiết kế endpoint:** tách `/startupz`, `/readyz`, `/livez`; bảo đảm mỗi endpoint trả lời đúng một câu hỏi.
4. **Đặt startup budget:** dùng `failureThreshold × periodSeconds` để lập ngân sách, có dự phòng nhưng vẫn hữu hạn.
5. **Đặt readiness:** chọn period, timeout và failure/success threshold theo thời gian rút Pod khỏi traffic và phục hồi Ready mong muốn.
6. **Đặt liveness:** chọn ngưỡng đủ khoan dung với pause ngắn nhưng phát hiện process không thể tự phục hồi trong giới hạn SLO.
7. **Kiểm thử dưới tải:** tạo CPU pressure, GC pause, dependency outage và startup chậm để xem probe phản ứng.
8. **Quan sát sau rollout:** theo dõi restart count, readiness transition, probe latency, startup duration và lỗi theo version.
9. **Điều chỉnh có kiểm soát:** thay một nhóm tham số mỗi lần, ghi nhận lý do và so sánh trước/sau.

## 14. Ví dụ thực hành: chọn probe cho API checkout

Giả sử API checkout có startup p99 là 75 giây, cold start tối đa đã kiểm chứng là 120 giây. API xử lý request ngắn nhưng cần kết nối database chính; Redis chỉ phục vụ cache tùy chọn. Nhóm cần rollout không gửi traffic đến Pod trước khi route và pool kết nối đã sẵn sàng.

**Startup:** `/startupz` chỉ thành công sau khi cấu hình đã nạp, listener và connection pool thiết yếu đã khởi tạo. Chọn period 5 giây, timeout 2 giây, failure threshold 36, tương ứng budget khoảng 180 giây.

**Readiness:** `/readyz` kiểm tra listener, cấu hình route và khả năng dùng database chính theo cách nhẹ. Không fail readiness chỉ vì Redis cache tạm thời mất kết nối nếu API vẫn có thể phục vụ bằng fallback. Chọn period 5 giây, timeout 1 giây, failure threshold 2 và success threshold 2 để tránh flapping.

**Liveness:** `/livez` kiểm tra event loop và trạng thái process nội bộ. Không gọi database hoặc Redis. Chọn period 10 giây, timeout 2 giây, failure threshold 3 để không restart vì một pause ngắn.

**Kiểm thử:** tạo database outage ngắn, CPU throttling và deadlock giả lập trong staging. Database outage làm readiness thay đổi theo khả năng phục vụ nhưng không làm liveness restart toàn bộ Pod; deadlock làm liveness fail và container được restart; startup chậm trong 100 giây vẫn được chấp nhận.

**Đánh giá rollout:** trong Rolling Update, chỉ Pod Ready mới nhận traffic; trong Canary, ngoài probe cần theo dõi metric theo version. Nếu probe thành công nhưng checkout error rate tăng, dừng rollout theo guardrail ứng dụng thay vì kết luận phiên bản khỏe chỉ dựa trên endpoint probe.

## 15. Checklist trước khi đưa probe vào production

### Mục tiêu và endpoint

- [ ] Startup, readiness và liveness trả lời ba câu hỏi riêng biệt.
- [ ] Liveness chỉ phát hiện trạng thái process không thể tự phục hồi.
- [ ] Readiness chỉ phụ thuộc vào khả năng nhận request thực tế; dependency tùy chọn có fallback phù hợp.
- [ ] Probe endpoint nhanh, nhẹ, không side effect và không ghi log quá mức.
- [ ] Loại probe HTTP/TCP/exec/gRPC phù hợp với giao thức và mục tiêu.

### Ngưỡng và thời gian

- [ ] Startup budget dựa trên p95/p99/p99.9 và cold start đã đo.
- [ ] `failureThreshold × periodSeconds` đáp ứng thời gian phát hiện mong muốn.
- [ ] `timeoutSeconds` lớn hơn độ trễ probe bình thường nhưng đủ ngắn để phát hiện treo.
- [ ] `successThreshold` readiness được chọn để tránh flapping mà không làm phục hồi quá chậm.
- [ ] Liveness/startup `successThreshold` bằng 1.
- [ ] Đã tính thời gian termination/restart và readiness propagation vào thời gian rollout.

### Vận hành

- [ ] Đã kiểm thử startup chậm, dependency outage, CPU pressure và deadlock.
- [ ] Theo dõi restart count, probe failures, startup duration và Ready transition.
- [ ] Cloud load balancer, ingress và Kubernetes probes có mục tiêu và ngưỡng nhất quán.
- [ ] Có cảnh báo khi Pod NotReady kéo dài hoặc restart loop.
- [ ] Có thể rollback khi lỗi ứng dụng xuất hiện dù probe vẫn thành công.

Ngưỡng probe phù hợp không phải là ngưỡng phát hiện nhanh nhất bằng mọi giá. Nó là điểm cân bằng giữa tốc độ phát hiện lỗi, độ ổn định của trạng thái, thời gian khởi động thực tế và khả năng phục hồi của dịch vụ. Hãy tách rõ startup, readiness và liveness, đo startup theo phân vị, tính ngân sách bằng threshold và period, rồi xác minh hành vi trong rollout thực tế.
