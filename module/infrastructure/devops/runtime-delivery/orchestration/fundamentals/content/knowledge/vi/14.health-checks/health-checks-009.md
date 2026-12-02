# Chẩn đoán kiểm tra sức khỏe quá nhạy gây gián đoạn dây chuyền

Probe trong Kubernetes giúp kubelet và các controller biết container đã khởi động xong, còn có thể tiếp tục chạy và sẵn sàng nhận traffic hay chưa. Khi probe được thiết kế quá nhạy, một độ trễ ngắn, lần garbage collection, CPU throttling hoặc sự cố tạm thời của dependency có thể bị hiểu thành ứng dụng đã hỏng. Kết quả là container bị restart liên tục, Pod bị loại khỏi Service rồi được đưa trở lại, hoặc rollout không thể hoàn tất.

Một probe thất bại không phải lúc nào cũng có cùng tác động. **Liveness** và **startup** có thể khiến kubelet khởi động lại container sau khi số lần thất bại liên tiếp đạt ngưỡng. **Readiness** chỉ đánh dấu container/Pod chưa sẵn sàng để nhận traffic thông thường; nó không tự restart container. Nếu cả ba loại probe dùng chung một endpoint hoặc kiểm tra quá nhiều dependency, một lỗi nhỏ có thể lan thành gián đoạn trên toàn bộ workload.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần biết cách nhận diện probe quá nhạy, đọc đúng tín hiệu restart và readiness, đánh giá tác động đến Service và rollout, rồi điều chỉnh probe theo hành vi thực tế của ứng dụng.

## 1. Ba loại probe trả lời ba câu hỏi khác nhau

Kubernetes cung cấp ba loại probe. Mỗi probe có mục tiêu và hành động riêng.

| Probe | Câu hỏi | Khi thất bại liên tiếp đủ ngưỡng |
|---|---|---|
| **startupProbe** | Ứng dụng đã hoàn tất khởi động chưa? | Kubelet kết thúc container; container được khởi động lại theo restartPolicy. |
| **livenessProbe** | Tiến trình còn có thể tiếp tục hoạt động không? | Kubelet kết thúc container; container được khởi động lại theo restartPolicy. |
| **readinessProbe** | Container/Pod hiện có thể nhận yêu cầu không? | Đánh dấu không sẵn sàng; endpoint phục vụ traffic của Service được cập nhật. Không tự restart container. |

~~~mermaid
flowchart TD
    A["Container bắt đầu chạy"] --> B{"Có startupProbe?"}
    B -->|"Có"| C["Chạy startupProbe"]
    B -->|"Không"| D["Có thể chạy readiness và liveness"]
    C --> E{"Startup thành công?"}
    E -->|"Chưa, còn trong ngưỡng"| C
    E -->|"Thất bại đủ ngưỡng"| F["Kubelet kết thúc và khởi động lại container"]
    E -->|"Có"| G["Bắt đầu readiness và liveness"]
    D --> H["Readiness: nhận traffic?"]
    G --> H
    G --> I["Liveness: tiến trình còn hoạt động?"]
    H --> J["EndpointSlice / Service phản ánh trạng thái sẵn sàng"]
    I --> K{"Liveness thất bại đủ ngưỡng?"}
    K -->|"Có"| F
    K -->|"Không"| I
~~~

Một cách nhớ hữu ích:

- Startup bảo vệ giai đoạn khởi động.
- Liveness phát hiện tiến trình bị kẹt hoặc không thể tự phục hồi.
- Readiness quyết định có nên gửi yêu cầu mới đến Pod tại thời điểm hiện tại.

Không dùng liveness để biểu diễn mọi lý do ứng dụng chưa thể phục vụ. Nếu database tạm thời mất kết nối, ứng dụng có thể chưa Ready nhưng tiến trình vẫn sống và có thể phục hồi khi database trở lại. Restart toàn bộ replica trong lúc dependency đang lỗi có thể làm tình hình nặng hơn.

## 2. Probe được thực thi như thế nào?

Probe được cấu hình trong từng container của Pod. Kubelet thực hiện kiểm tra theo chu kỳ và ghi nhận kết quả thành công hoặc thất bại liên tiếp. Một số tham số quan trọng:

| Trường | Mặc định phổ biến | Ý nghĩa |
|---|---:|---|
| **initialDelaySeconds** | 0 giây | Thời gian chờ trước khi bắt đầu probe. |
| **periodSeconds** | 10 giây | Khoảng thời gian giữa các lần probe. |
| **timeoutSeconds** | 1 giây | Thời gian tối đa chờ một lần probe hoàn tất. |
| **failureThreshold** | 3 | Số lần thất bại liên tiếp để coi probe thất bại. |
| **successThreshold** | 1 | Số lần thành công liên tiếp để chuyển về trạng thái thành công. |

successThreshold phải là 1 đối với startupProbe và livenessProbe. ReadinessProbe có thể đặt lớn hơn 1 để yêu cầu nhiều lần thành công liên tiếp trước khi đưa Pod trở lại phục vụ.

Các giá trị mặc định không phải cấu hình phù hợp cho mọi ứng dụng. Ví dụ, timeout 1 giây có thể quá ngắn với ứng dụng khởi động nặng, JVM có pause dài hoặc container thường xuyên bị CPU throttling. Ngược lại, đặt timeout quá dài và chu kỳ quá thưa có thể khiến hệ thống mất nhiều thời gian phát hiện một tiến trình thực sự bị treo.

### 2.1. Ước lượng thời gian trước khi probe bị coi là thất bại

Với probe chạy theo chu kỳ, có thể ước lượng cửa sổ phát hiện lỗi từ periodSeconds, timeoutSeconds và failureThreshold. Ví dụ, nếu probe chạy mỗi 10 giây, mỗi lần chờ tối đa 2 giây và cần 3 lần thất bại liên tiếp, hệ thống sẽ cần nhiều chu kỳ để kết luận lỗi. Thời gian chính xác còn phụ thuộc thời điểm bắt đầu kiểm tra, thời gian thực thi probe và lịch chạy của kubelet.

Với startupProbe, failureThreshold × periodSeconds thường được dùng như ước lượng ngân sách thời gian khởi động. Ví dụ:

~~~yaml
startupProbe:
  httpGet:
    path: /startupz
    port: http
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 30
~~~

Cấu hình này cho ứng dụng một cửa sổ khởi động xấp xỉ 300 giây trước khi startupProbe bị coi là thất bại, tùy lịch thực thi thực tế. Trong thời gian startupProbe chưa thành công, readinessProbe và livenessProbe chưa được thực hiện. Điều này giúp tránh liveness restart một ứng dụng chỉ vì nó cần thời gian khởi tạo dài.

### 2.2. Các kiểu probe

Kubernetes hỗ trợ các kiểu kiểm tra thường dùng:

- **HTTP GET:** kubelet gọi một endpoint HTTP; response thành công trong dải status code 200–399 được coi là probe thành công.
- **TCP socket:** kubelet thử thiết lập kết nối TCP đến địa chỉ và port được cấu hình. Kiểu này xác nhận có listener nhận kết nối, không chứng minh logic nghiệp vụ hoạt động đúng.
- **Exec:** kubelet chạy lệnh trong container; exit code 0 là thành công. Script nặng hoặc tạo nhiều process có thể làm tăng tải.
- **gRPC:** kubelet gọi health checking protocol của gRPC server trên port được cấu hình. Ứng dụng cần triển khai giao thức health checking tương ứng.

Chọn kiểu probe theo khả năng quan sát của ứng dụng. HTTP endpoint thường dễ vận hành cho API; gRPC probe phù hợp khi ứng dụng đã triển khai health protocol; TCP chỉ phù hợp khi mục tiêu là xác nhận listener còn mở.

## 3. Dấu hiệu probe quá nhạy

Probe quá nhạy thường xuất hiện qua một hoặc nhiều dấu hiệu:

- Restart count tăng dù ứng dụng vẫn có lúc phục vụ thành công.
- Pod chuyển Ready/NotReady liên tục trong thời gian ngắn.
- Nhiều container restart gần cùng thời điểm khi cluster tải cao.
- Deployment rollout bị chậm vì Pod mới không duy trì Ready đủ lâu.
- EndpointSlice liên tục thêm và loại endpoint.
- CPU tăng sau mỗi đợt restart do ứng dụng phải khởi tạo lại cache, connection pool hoặc runtime.
- Log có nhiều thông báo probe timeout nhưng không có lỗi ứng dụng tương ứng.
- Dependency bị quá tải hơn sau khi nhiều replica cùng restart hoặc reconnect.

| Triệu chứng | Cơ chế có thể xảy ra | Tác động |
|---|---|---|
| Liveness timeout ngắn | Probe không nhận phản hồi trong một lần GC pause hoặc CPU throttling. | Container bị restart dù tiến trình có thể tự phục hồi. |
| Readiness threshold quá thấp | Một vài lần response chậm làm Pod NotReady. | Traffic bị chuyển sang ít Pod hơn, tăng tải trên replica còn lại. |
| Startup budget quá ngắn | Ứng dụng chưa khởi tạo xong đã bị đánh dấu lỗi. | Restart loop, rollout không thể tiến triển. |
| Probe kiểm tra dependency bên ngoài | Database hoặc API ngoài chậm làm probe thất bại trên nhiều Pod. | Toàn bộ replica có thể restart hoặc bị loại khỏi Service cùng lúc. |
| Probe handler quá nặng | Mỗi lần kiểm tra tạo truy vấn hoặc công việc tốn tài nguyên. | Probe tự làm tăng tải và gây thêm timeout. |
| Timeout quá dài | Probe mất nhiều thời gian mới xác nhận lỗi thật. | Phát hiện chậm, container treo lâu hơn hoặc Pod NotReady kéo dài. |

Probe thất bại không tự chứng minh ứng dụng đã hỏng. Cần đối chiếu thời điểm probe, CPU/memory, restart count, trạng thái dependency, log và trạng thái endpoint.

## 4. Vì sao probe quá nhạy có thể gây gián đoạn dây chuyền?

### 4.1. Restart storm làm giảm năng lực phục vụ

Giả sử Deployment có sáu replica. Một liveness endpoint kiểm tra database với timeout 1 giây. Database bị chậm trong vài giây; các probe đồng loạt timeout. Khi đạt failureThreshold, kubelet restart nhiều container.

Trong lúc restart:

- Các Pod đó tạm thời không phục vụ.
- Ứng dụng phải khởi tạo lại runtime, cache và connection pool.
- Các container mới đồng loạt kết nối lại database.
- Database vốn đang chậm phải nhận thêm một đợt kết nối và truy vấn khởi tạo.
- Những Pod còn lại nhận nhiều traffic hơn, dễ bị quá tải và cũng thất bại probe.

Đây là một vòng phản hồi tiêu cực. Một dependency chậm khiến ứng dụng restart; restart lại tạo thêm tải lên dependency; tải tăng tiếp tục làm probe thất bại.

~~~mermaid
flowchart TD
    A["Database chậm"] --> B["Liveness probe kiểm tra database bị timeout"]
    B --> C["Nhiều container bị restart"]
    C --> D["Cache và connection pool khởi tạo lại"]
    D --> E["Database nhận thêm kết nối và truy vấn"]
    E --> F["Database càng quá tải"]
    F --> B
~~~

Liveness nên kiểm tra khả năng tiếp tục hoạt động của chính tiến trình. Nếu tiến trình vẫn có thể tiếp tục khi database phục hồi, không nên restart nó chỉ vì database đang chậm.

### 4.2. Readiness flapping dồn traffic lên replica còn lại

Readiness probe không restart container, nhưng có thể làm Pod liên tục bị thêm vào hoặc loại khỏi endpoint phục vụ. Nếu nhiều Pod cùng bị NotReady, số endpoint còn lại giảm. Traffic dồn lên các endpoint đó, khiến latency tăng và có thể làm readiness của chúng cũng thất bại.

Ví dụ Deployment có bốn replica, nhưng readiness timeout quá ngắn khiến ba Pod bị loại khỏi Service trong một đợt CPU throttling. Pod còn lại phải nhận phần lớn traffic, tăng queue và latency. Nếu probe của Pod cuối cùng cũng timeout, Service có thể không còn endpoint sẵn sàng.

Readiness cần phản ánh khả năng nhận thêm traffic, nhưng phải có ngưỡng chịu được dao động ngắn. Có thể dùng successThreshold lớn hơn 1 để tránh đưa Pod trở lại quá sớm sau một lần thành công đơn lẻ; failureThreshold cũng cần đủ để không loại Pod chỉ vì một lần chậm bất thường.

### 4.3. Rollout bị kẹt hoặc giảm availability

Deployment thường chờ Pod mới trở nên Ready trước khi giảm số Pod cũ theo chiến lược rolling update. Nếu probe quá nhạy, Pod mới có thể liên tục NotReady hoặc restart. Khi đó:

- updatedReplicas có thể tăng nhưng availableReplicas không đạt mục tiêu.
- Rollout không tiến triển và có thể chạm progressDeadlineSeconds.
- Các Pod cũ tiếp tục chạy lâu hơn dự kiến.
- Nếu cấu hình maxUnavailable cho phép giảm availability, số endpoint phục vụ có thể thấp hơn bình thường.

Readiness là một phần quan trọng trong quá trình rollout. Một probe sai có thể khiến phiên bản tốt bị xem là không sẵn sàng hoặc phiên bản lỗi bị đưa vào phục vụ quá sớm.

### 4.4. Lỗi một dependency lan ra nhiều workload

Nếu nhiều dịch vụ dùng chung một database, một DNS resolver hoặc một API bên ngoài, việc đưa dependency đó vào liveness của từng dịch vụ có thể khiến lỗi tại một điểm gây restart đồng loạt. Các workload có thể mất cache, tạo connection mới và retry cùng lúc, khiến hệ thống phụ thuộc chịu tải lớn hơn.

Không nên để một dependency dùng chung quyết định liveness của mọi ứng dụng. Readiness có thể phản ánh dependency thiết yếu khi ứng dụng thực sự không thể phục vụ request nếu thiếu dependency đó, nhưng cần cân nhắc khả năng degraded mode, cache, queue hoặc fallback.

## 5. Thiết kế endpoint sức khỏe theo đúng ý nghĩa

Một ứng dụng nên cung cấp endpoint riêng cho startup, readiness và liveness nếu semantics khác nhau. Không nhất thiết mọi endpoint phải chạy logic khác nhau hoàn toàn, nhưng hợp đồng của từng endpoint phải rõ ràng.

| Endpoint ví dụ | Trả lời | Nên kiểm tra | Nên tránh |
|---|---|---|---|
| /startupz | Khởi tạo nền tảng của ứng dụng đã hoàn tất chưa? | Load config, tạo cấu trúc cần thiết, mở listener, khởi tạo thành phần bắt buộc. | Chờ toàn bộ tác vụ nền không cần cho request đầu tiên hoặc kiểm tra sâu mọi dependency. |
| /readyz | Pod có thể nhận thêm request tại thời điểm này không? | Trạng thái khởi tạo, khả năng nhận request, tài nguyên nội bộ cần thiết và dependency thật sự bắt buộc. | Truy vấn sâu, không giới hạn tới nhiều hệ thống ngoài trong mỗi lần probe. |
| /livez | Tiến trình có còn khả năng tiếp tục hoạt động không? | Event loop còn phản hồi, worker core không bị deadlock, trạng thái nội bộ không thể tự phục hồi. | Kiểm tra database, message broker hoặc API ngoài chỉ vì chúng đang chậm. |

### 5.1. Liveness nên tập trung vào tiến trình

Một liveness endpoint tốt thường:

- Được phục vụ cục bộ bởi tiến trình ứng dụng.
- Có chi phí rất thấp và thời gian phản hồi ổn định.
- Không tạo transaction hoặc truy vấn database.
- Không gọi fan-out nhiều dependency.
- Trả thất bại khi tiến trình thật sự bị kẹt hoặc không thể tiếp tục xử lý.
- Có timeout và threshold đủ để chịu được dao động ngắn.

Không nên làm liveness quá “thông minh”. Nếu endpoint kiểm tra mọi dependency, nó có thể biến một lỗi tạm thời ở hệ thống khác thành lệnh restart cho chính ứng dụng.

### 5.2. Readiness có thể xét dependency nhưng phải có giới hạn

Readiness trả lời ứng dụng có thể nhận traffic mới hay không. Một số dependency có thể là điều kiện bắt buộc. Ví dụ, một API không thể xử lý bất kỳ request nào nếu database chính hoàn toàn không truy cập được. Khi đó readiness có thể phản ánh trạng thái kết nối tới database, nhưng nên dùng timeout ngắn, cache trạng thái kiểm tra hoặc cơ chế kiểm tra có giới hạn.

Cần cân nhắc:

- Ứng dụng có thể phục vụ một phần chức năng khi dependency lỗi không?
- Có cache hoặc queue để tiếp tục nhận công việc không?
- Một lỗi dependency có làm tất cả replica đồng loạt NotReady không?
- Readiness check có tạo thêm tải lên dependency không?
- Có hysteresis hoặc threshold để tránh trạng thái thay đổi liên tục không?

Nếu mọi replica cùng kiểm tra database mỗi vài giây, probe có thể tạo một lượng truy vấn nền đáng kể. Với cluster lớn, nên tránh probe fan-out và ưu tiên tín hiệu nội bộ đã được cập nhật có kiểm soát.

### 5.3. Startup nên cho phép thời gian khởi tạo thực tế

Startup probe hữu ích cho ứng dụng có thời gian khởi động dài hoặc biến động. Thay vì đặt initialDelaySeconds lớn cho mọi trường hợp, có thể dùng startupProbe với period và failureThreshold phản ánh thời gian tối đa chấp nhận được.

Startup nên kiểm tra ứng dụng đã sẵn sàng chuyển sang giai đoạn readiness/liveness. Nếu ứng dụng có bước migration dài hoặc cần nạp dữ liệu lớn, cần phân biệt tác vụ khởi tạo bắt buộc với công việc nền có thể hoàn tất sau khi Pod bắt đầu phục vụ.

Không tăng startup budget vô hạn để che giấu lỗi khởi động. Nếu ứng dụng không thể hoàn tất trong cửa sổ dự kiến, cần kiểm tra log, dependency, image, cấu hình và tài nguyên.

## 6. Ví dụ cấu hình probe tránh restart vì dependency chậm

Một API có thể khai báo startup, readiness và liveness riêng:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: example/catalog-api:2.1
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
            timeoutSeconds: 2
            failureThreshold: 3
            successThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 3
            failureThreshold: 3
          resources:
            requests:
              cpu: "250m"
              memory: "256Mi"
            limits:
              cpu: "1"
              memory: "512Mi"
~~~

Đây là cấu hình minh họa; các giá trị cần được hiệu chỉnh theo thời gian khởi động, latency endpoint, tải và mục tiêu availability của ứng dụng.

- Startup probe chạy mỗi 5 giây, timeout 2 giây và cần 36 lần thất bại liên tiếp mới kết luận startup lỗi. Cửa sổ khởi động xấp xỉ 180 giây.
- Readiness probe yêu cầu hai lần thành công liên tiếp trước khi đưa Pod trở lại Ready. Ba lần thất bại liên tiếp sẽ đánh dấu Pod không sẵn sàng.
- Liveness probe kiểm tra tiến trình mỗi 10 giây và cho phép ba lần thất bại liên tiếp trước khi kubelet restart container.
- Readiness và liveness không dùng chung endpoint để có thể phản ánh hai trạng thái khác nhau.

Endpoint /livez trong ví dụ không kiểm tra database. /readyz có thể kiểm tra trạng thái ứng dụng và dependency thiết yếu theo cách có giới hạn. Nếu database chậm nhưng ứng dụng có thể tiếp tục phục vụ request đọc từ cache hoặc chuyển sang chế độ degraded, readiness nên phản ánh đúng khả năng đó thay vì tự động loại toàn bộ Pod.

## 7. Chọn timeout và threshold dựa trên số liệu

Không nên chọn timeout chỉ theo cảm giác hoặc sao chép từ một workload khác. Hãy đo thời gian phản hồi endpoint probe dưới các điều kiện:

- Tải bình thường và peak.
- CPU throttling hoặc node có contention.
- Garbage collection hoặc pause runtime.
- Startup lạnh sau khi image được pull.
- Dependency chậm hoặc mất kết nối.
- Node drain hoặc rollout đồng thời.

Nếu p99 của endpoint liveness trong điều kiện tải hợp lệ là 1.5 giây, timeout 1 giây có thể gây false failure. Tuy nhiên, tăng timeout lên 30 giây cũng có thể khiến tiến trình thực sự bị treo mất quá lâu mới được restart. Cần đặt timeout cao hơn latency bình thường có biên an toàn, nhưng vẫn phù hợp mục tiêu phát hiện lỗi.

### 7.1. Điều chỉnh từng tham số

| Tham số | Khi quá thấp | Khi quá cao |
|---|---|---|
| timeoutSeconds | Một lần phản hồi chậm bị coi là thất bại. | Phát hiện tiến trình treo chậm; probe có thể giữ tài nguyên lâu. |
| periodSeconds | Probe chạy dày, tạo tải và dễ bắt trúng dao động ngắn. | Phát hiện lỗi chậm và readiness cập nhật chậm. |
| failureThreshold | Một số ít lần lỗi tạm thời gây restart hoặc NotReady. | Lỗi thật kéo dài lâu mới được xử lý. |
| successThreshold (readiness) | Pod có thể flapping trở lại Ready sau một lần thành công. | Pod phục hồi chậm hơn trước khi nhận traffic. |
| initialDelaySeconds | Probe bắt đầu trước khi ứng dụng có thể phản hồi. | Trì hoãn phát hiện lỗi khởi động nếu không dùng startupProbe. |

Thay đổi một tham số mỗi lần giúp xác định yếu tố nào đang gây false failure. Sau mỗi thay đổi, theo dõi restart count, Pod Ready, endpoint count, latency và rollout duration.

### 7.2. Hysteresis và tránh flapping

Hysteresis nghĩa là không thay đổi trạng thái quá dễ dàng khi tín hiệu dao động quanh một ngưỡng. Trong probe, failureThreshold và successThreshold tạo một dạng hysteresis đơn giản:

- Cần nhiều lần thất bại liên tiếp trước khi chuyển sang NotReady hoặc restart.
- Có thể cần nhiều lần thành công liên tiếp trước khi chuyển về Ready.

Với readiness, successThreshold lớn hơn 1 có thể giảm flapping. Không nên đặt threshold quá cao nếu ứng dụng cần phục hồi nhanh. Mục tiêu là cân bằng giữa độ ổn định và thời gian phản ứng.

## 8. Probe, Service và rollout tương tác với nhau như thế nào?

Khi readiness thất bại, Pod không được xem là Ready và endpoint tương ứng thường không được dùng để phục vụ traffic thông thường qua Service. EndpointSlice phản ánh trạng thái endpoint. Khi readiness phục hồi, endpoint có thể được đưa trở lại.

Khi liveness hoặc startup thất bại đủ ngưỡng, kubelet kết thúc container. Với Pod do Deployment quản lý, restartPolicy là Always nên kubelet thử chạy lại container trong cùng Pod. Nếu Pod bị xóa hoặc không còn tồn tại, ReplicaSet có thể tạo Pod thay thế để duy trì replica.

~~~mermaid
sequenceDiagram
    participant K as Kubelet
    participant P as Pod / Container
    participant A as Kubernetes API server
    participant C as EndpointSlice controller
    participant E as EndpointSlice
    participant S as Service traffic
    K->>P: Chạy readiness probe
    P-->>K: Timeout hoặc failure
    K->>A: Cập nhật Pod status condition
    A-->>C: Thông báo thay đổi Pod status
    C->>E: Cập nhật endpoint condition
    E-->>S: Endpoint không phục vụ traffic thông thường
    K->>P: Chạy liveness probe
    P-->>K: Thất bại đủ ngưỡng
    K->>P: Kết thúc và restart container
    K->>P: Probe lại sau khi container chạy
~~~

### 8.1. Readiness sai có thể làm Service hết endpoint

Nếu readiness endpoint kiểm tra một dependency đang lỗi và mọi replica cùng đánh dấu NotReady, Service có thể không còn endpoint phục vụ. DNS của Service vẫn có thể phân giải ClusterIP; vấn đề nằm ở tập backend sẵn sàng.

Khi gặp tình trạng này, kiểm tra:

~~~bash
kubectl get pods -n production -l app=catalog-api
kubectl get endpointslices -n production \
  -l kubernetes.io/service-name=catalog-api -o wide
kubectl describe service catalog-api -n production
~~~

Đếm endpoint Ready và đối chiếu với Pod conditions. Đừng chỉ kiểm tra Pod phase Running; Running không đồng nghĩa Ready.

### 8.2. Liveness sai có thể gây restart hàng loạt

Nếu liveness kiểm tra database hoặc một endpoint ngoài cluster, một sự cố chung có thể khiến nhiều Pod restart cùng lúc. Sau khi sửa probe, theo dõi:

~~~bash
kubectl get pods -n production -l app=catalog-api -w
kubectl get pods -n production -l app=catalog-api \
  -o custom-columns=NAME:.metadata.name,RESTARTS:.status.containerStatuses[*].restartCount,READY:.status.containerStatuses[*].ready
kubectl get events -n production --sort-by=.lastTimestamp
~~~

Nếu restart count tăng theo đợt, đối chiếu thời điểm với CPU throttling, memory pressure, dependency latency và probe events. Một đợt restart đồng loạt thường gợi ý nguyên nhân chung hơn là lỗi ngẫu nhiên độc lập của từng container.

### 8.3. Readiness ảnh hưởng rollout nhưng PDB không sửa probe

Deployment sử dụng readiness để đánh giá Pod mới có thể phục vụ hay chưa. Nếu readiness quá nhạy, rollout có thể không đạt số replica available và không tiến triển.

PodDisruptionBudget giới hạn một số gián đoạn tự nguyện thông qua Eviction API. PDB không ngăn kubelet restart container do liveness/startup probe thất bại và không sửa được readiness endpoint sai. Không dùng PDB như biện pháp thay thế cho probe đúng.

## 9. Chẩn đoán probe quá nhạy theo trình tự

Khi Pod restart hoặc liên tục NotReady, cần thu thập bằng chứng trước khi tăng timeout hoặc xóa Pod.

### Bước 1: Xác định probe nào thất bại

~~~bash
kubectl describe pod <pod-name> -n production
~~~

Trong Events, tìm thông báo như:

- Liveness probe failed
- Readiness probe failed
- Startup probe failed
- Back-off restarting failed container

Đọc đúng tên container và loại probe. Nếu chỉ readiness thất bại, restart count có thể không tăng.

### Bước 2: Xem trạng thái container và lần chạy trước

~~~bash
kubectl get pod <pod-name> -n production -o yaml
kubectl logs <pod-name> -n production -c api --previous
~~~

Kiểm tra restartCount, lastState, reason, exitCode, startedAt và finishedAt. Log --previous hữu ích khi container đã restart và log lần chạy trước còn được runtime giữ.

Nếu reason là OOMKilled, điều tra memory usage và limit; đừng quy mọi lần restart cho liveness probe chỉ vì chúng xảy ra gần nhau.

### Bước 3: Đối chiếu cấu hình probe với thời gian phản hồi

Kiểm tra timeoutSeconds, periodSeconds, failureThreshold, successThreshold, initialDelaySeconds và startupProbe. Đo endpoint probe từ trong Pod hoặc bằng phương pháp tương đương với cách kubelet kiểm tra.

Nếu endpoint chỉ chậm khi CPU throttling, xem CPU limit và throttling metrics. Nếu endpoint chậm trong GC pause, xem runtime metrics và pause duration. Nếu endpoint chậm do dependency, kiểm tra xem dependency có thực sự cần thiết cho liveness hay không.

### Bước 4: Xem readiness và endpoint của Service

~~~bash
kubectl get pods -n production -o wide
kubectl get endpointslices -n production \
  -l kubernetes.io/service-name=<service-name> -o yaml
~~~

Xác định số Pod Ready, endpoint đang serving và thời điểm endpoint bị loại. Nếu tất cả Pod cùng NotReady, tìm dependency hoặc node condition chung trước khi sửa từng Pod.

### Bước 5: Kiểm tra rollout và availability

~~~bash
kubectl rollout status deployment/<deployment-name> -n production
kubectl describe deployment <deployment-name> -n production
kubectl get replicasets -n production -l app=<app-label>
~~~

Đối chiếu updatedReplicas, readyReplicas, availableReplicas, Deployment conditions và events. Nếu Pod mới không Ready, kiểm tra probe cùng log khởi động. Nếu rollout đang giảm Pod cũ quá sớm, xem maxUnavailable, maxSurge và cấu hình minReadySeconds.

### Bước 6: Tìm nguyên nhân chung ở node hoặc dependency

- Node CPU pressure, memory pressure hoặc disk pressure.
- CPU throttling và giới hạn tài nguyên container.
- Database, DNS, message broker hoặc API ngoài bị chậm.
- NetworkPolicy, CNI hoặc Service endpoint thay đổi.
- Probe handler tạo truy vấn hoặc công việc quá nặng.
- Nhiều workload cùng dùng một endpoint health check hoặc dependency.

Sau khi xác định nguyên nhân, điều chỉnh probe và/hoặc tài nguyên ứng dụng, rồi theo dõi một khoảng tải đủ đại diện để xác nhận false failure đã giảm mà lỗi thật vẫn được phát hiện.

## 10. Ví dụ sự cố: liveness kiểm tra database gây restart storm

Một Deployment có tám replica. Liveness endpoint /health thực hiện truy vấn SELECT 1 tới database với timeout 1 giây. Database gặp tải cao trong 5 giây. Tất cả Pod đều có thể bị probe timeout ba lần liên tiếp.

Hậu quả:

1. Kubelet restart container trên nhiều Pod.
2. Mỗi container mới mở connection pool và nạp cache.
3. Database nhận một đợt kết nối mới đồng thời.
4. Pod chưa Ready trong thời gian khởi động; traffic dồn lên số replica còn lại.
5. Database và các Pod còn lại tiếp tục chịu tải tăng.
6. Liveness lại thất bại, làm chu kỳ lặp lại.

Cách xử lý phù hợp:

- Tách /livez khỏi /readyz.
- /livez chỉ kiểm tra tiến trình có thể tiếp tục hoạt động.
- /readyz phản ánh khả năng nhận traffic, có thể dùng trạng thái dependency được cập nhật với timeout và tần suất giới hạn.
- Đặt connection pool có giới hạn, tránh reconnect storm.
- Đặt timeout và retry có giới hạn cho database request.
- Điều chỉnh readiness threshold để tránh flapping khi database latency dao động ngắn.
- Theo dõi database connection count, probe latency, restart count và endpoint count sau thay đổi.

Nếu database thực sự không thể phục vụ bất kỳ request nào, readiness có thể loại Pod khỏi Service để tránh trả lỗi liên tục. Nhưng việc restart tiến trình không làm database khỏe lại; nó chỉ tạo thêm tiến trình mới kết nối tới cùng dependency đang lỗi.

## 11. Các nguyên tắc thiết kế để tránh gián đoạn dây chuyền

1. **Định nghĩa riêng ba trạng thái:** khởi động xong, có thể tiếp tục chạy và sẵn sàng nhận traffic.
2. **Không dùng dependency ngoài cho liveness:** trừ khi ứng dụng không thể tự phục hồi nếu thiếu dependency đó và quyết định restart đã được đánh giá rõ.
3. **Giữ probe nhẹ:** không chạy truy vấn nặng, fan-out nhiều service hoặc tạo tài nguyên mới trong mỗi lần probe.
4. **Đặt timeout theo số liệu:** đo p95/p99 của endpoint dưới tải và có biên an toàn.
5. **Dùng startupProbe cho startup dài:** không dùng liveness để ép ứng dụng khởi động nhanh hơn.
6. **Chống readiness flapping:** chọn failureThreshold và successThreshold phù hợp, quan sát endpoint churn.
7. **Phân tán rủi ro:** tránh mọi replica cùng phụ thuộc vào một probe endpoint hoặc dependency có thể gây lỗi đồng loạt.
8. **Giữ connection pool có giới hạn:** restart và scale không được tạo số kết nối vượt khả năng dependency.
9. **Kiểm tra rollout:** bảo đảm readiness, maxSurge, maxUnavailable và minReadySeconds phù hợp với số replica.
10. **Theo dõi kết quả sau thay đổi:** restart count, availability, endpoint count, latency, error rate và thời gian rollout.

Không có bộ giá trị probe tối ưu cho mọi ứng dụng. Mục tiêu là phát hiện lỗi thật đủ nhanh, đồng thời không biến dao động ngắn thành hành động phá vỡ khả năng phục vụ.

## 12. Những hiểu lầm thường gặp

- **“Mọi probe thất bại đều restart container.”** Chỉ startup và liveness có thể dẫn đến restart sau khi vượt failureThreshold; readiness chỉ ảnh hưởng trạng thái sẵn sàng.
- **“Liveness phải kiểm tra database để biết ứng dụng khỏe.”** Database chậm không đồng nghĩa tiến trình bị kẹt; đưa dependency vào liveness có thể tạo restart storm.
- **“Readiness thất bại nghĩa Pod đã dừng.”** Container có thể vẫn Running; Pod chỉ không được xem là Ready để nhận traffic thông thường.
- **“Tăng timeout càng cao càng an toàn.”** Timeout quá cao làm phát hiện lỗi thật chậm và có thể giữ request/probe lâu hơn.
- **“Startup probe chỉ là initialDelaySeconds.”** Startup probe kiểm tra tiến trình khởi động và có threshold; trong thời gian chưa thành công, liveness/readiness chưa chạy.
- **“PodDisruptionBudget ngăn mọi loại gián đoạn.”** PDB áp dụng cho một số voluntary disruption qua Eviction API; nó không ngăn liveness restart hoặc mọi sự cố ngoài dự kiến.
- **“Pod Running nghĩa là Service có thể gửi traffic.”** Readiness và EndpointSlice quyết định endpoint có phục vụ traffic thông thường hay không.
- **“Probe handler có thể làm bất kỳ kiểm tra sâu nào.”** Probe nặng có thể tự tạo tải và làm hệ thống chậm hơn.
- **“Restart nhiều lần là cách tự phục hồi tốt.”** Restart chỉ hữu ích khi tiến trình có thể phục hồi sau khi được khởi chạy lại; lỗi dependency hoặc cấu hình thường vẫn còn.

## 13. Câu hỏi tự kiểm tra

1. StartupProbe, livenessProbe và readinessProbe trả lời những câu hỏi khác nhau nào?
2. Vì sao readiness thất bại không làm restart container nhưng vẫn có thể gây gián đoạn dịch vụ?
3. failureThreshold, periodSeconds và timeoutSeconds phối hợp thế nào để xác định thời điểm probe bị coi là thất bại?
4. Vì sao startupProbe giúp tránh restart ứng dụng khởi động chậm?
5. Khi database chậm, liveness kiểm tra database có thể gây ra chuỗi sự kiện nào?
6. successThreshold của readiness giúp giảm flapping ra sao?
7. Vì sao nhiều Pod cùng NotReady có thể làm các replica còn lại quá tải?
8. PodDisruptionBudget có ngăn kubelet restart container do liveness failure không?
9. Khi Pod restart, cần kiểm tra những trường và event nào để xác định nguyên nhân?
10. Làm thế nào chứng minh sau khi nới probe, hệ thống vẫn phát hiện được lỗi thật?

Probe là tín hiệu điều khiển vòng đời workload, vì vậy cấu hình quá nhạy có thể tự tạo ra sự cố mà nó được thiết kế để phát hiện. Startup bảo vệ quá trình khởi tạo, liveness nhận diện tiến trình không thể tiếp tục hoạt động, còn readiness kiểm soát việc nhận traffic. Khi các endpoint nhẹ, có semantics rõ ràng và timeout/threshold dựa trên số liệu, cluster có thể loại bỏ Pod thật sự không sẵn sàng mà không biến một đợt chậm ngắn thành restart storm hoặc gián đoạn dây chuyền.

