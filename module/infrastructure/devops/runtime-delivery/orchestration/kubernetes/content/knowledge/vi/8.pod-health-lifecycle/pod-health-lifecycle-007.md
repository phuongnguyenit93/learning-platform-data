# Điều chỉnh độ trễ, chu kỳ, timeout và ngưỡng thất bại của probe trong Kubernetes

## Mục tiêu học tập

Kubernetes dùng **probe** để kiểm tra trạng thái container và quyết định **khi nào có thể chuyển lưu lượng** hoặc **khi nào cần khởi động lại container**. Một probe quá nhạy có thể khiến ứng dụng còn khỏe bị đưa ra khỏi Service hoặc khởi động lại liên tục. Một probe quá chậm khiến lỗi kéo dài trước khi Kubernetes phản ứng. Vì thế, các tham số thời gian của probe cần được chọn dựa trên hành vi thực tế của ứng dụng và mục tiêu vận hành.

Bài học thuộc phần **Sức khỏe và vòng đời**, hỗ trợ quá trình triển khai, cập nhật, giám sát và khắc phục sự cố Pod/Deployment/Service trên cluster theo nguyên tắc trạng thái mong muốn. Sau bài này, bạn có thể:

1. Phân biệt **startup**, **readiness** và **liveness** probe theo mục đích và hậu quả khi chúng thất bại.
2. Hiểu tác dụng, giá trị mặc định và ràng buộc của `initialDelaySeconds`, `periodSeconds`, `timeoutSeconds`, `failureThreshold`, `successThreshold`.
3. Ước lượng cửa sổ phát hiện lỗi và thời gian phục hồi, biết vì sao đó là **ước lượng**, không phải thời hạn cứng.
4. Viết manifest Deployment có cả ba probe; tránh kiểm tra cùng một điều kiện không phù hợp cho mọi loại probe.
5. Quan sát Pod conditions, restart count, Events, log và EndpointSlice để điều chỉnh probe bằng bằng chứng.
6. Kiểm thử thay đổi trong môi trường lab và hiểu tác động tới rollout, Service, autoscaling và trải nghiệm người dùng.

## 1. Ba loại probe: cùng kiểm tra sức khỏe nhưng hành động khác nhau

| Loại probe | Câu hỏi chính | Khi kiểm tra thất bại đủ ngưỡng | Khi thành công |
|---|---|---|---|
| **Startup probe** | Ứng dụng đã **khởi động xong** để các kiểm tra khác bắt đầu chưa? | Kubelet xử lý container như startup thất bại và khởi động lại theo cơ chế áp dụng. | Cho phép liveness và readiness bắt đầu hoạt động. |
| **Readiness probe** | Container **có nên nhận lưu lượng mới** lúc này không? | Container bị đánh dấu NotReady; Pod có thể không còn là endpoint sẵn sàng cho Service. **Không tự restart** container. | Container đủ điều kiện Ready nếu các điều kiện khác cũng đạt. |
| **Liveness probe** | Container có còn **hoạt động đủ để tiếp tục tồn tại** không? | Kubelet kết thúc rồi khởi động lại container theo restart policy/termination grace period. | Không yêu cầu hành động sửa lỗi. |

Trong ví dụ thông dụng, Deployment tạo Pod với `restartPolicy: Always`. Khi liveness hoặc startup probe đạt ngưỡng lỗi, kubelet có thể restart **container trong cùng Pod**, chứ không phải luôn tạo ra Pod object mới. Với readiness lỗi, tiến trình vẫn có thể chạy và Pod `phase: Running` nhưng `Ready=False`.

~~~mermaid
flowchart TD
    A["Container được bắt đầu"]
    S{"Có startupProbe?"}
    ST["Kiểm tra khởi động"]
    SR{"Startup thành công?"}
    F["Đủ failureThreshold<br/>kubelet restart container"]
    LR["Liveness và readiness được phép chạy"]
    L{"Liveness đạt?"}
    R{"Readiness đạt?"}
    READY["Container Ready<br/>Pod đủ điều kiện nhận traffic nếu các điều kiện khác đạt"]
    NOT["Container NotReady<br/>Service thường loại khỏi endpoint sẵn sàng"]
    A --> S
    S -->|"Có"| ST --> SR
    SR -->|"Chưa, vẫn dưới ngưỡng"| ST
    SR -->|"Vượt ngưỡng lỗi"| F --> A
    SR -->|"Có"| LR
    S -->|"Không"| LR
    LR --> L
    LR --> R
    L -->|"Liên tiếp thất bại đủ ngưỡng"| F
    L -->|"Đạt"| LR
    R -->|"Đạt đủ ngưỡng"| READY
    R -->|"Thất bại đủ ngưỡng"| NOT
    READY --> R
    NOT --> R
~~~

Sơ đồ thể hiện quyết định chính; liveness và readiness là những kiểm tra độc lập, kubelet không thực thi chúng theo một chuỗi cố định như nét vẽ. Khi có startup probe, kubelet **không thực hiện** liveness/readiness cho đến khi startup thành công. Điều này phù hợp với ứng dụng mất nhiều thời gian tải cấu hình, warm cache hoặc khởi tạo runtime.

**Lưu ý về Service:** readiness thất bại làm thay đổi trạng thái đủ điều kiện nhận lưu lượng, sau đó bộ điều khiển/dataplane cập nhật endpoint. Việc cập nhật không tức thời tuyệt đối và các kết nối đã thiết lập có thể vẫn còn. Probe cũng không tự kiểm tra toàn bộ đường đi của traffic bên ngoài cluster.

## 2. Năm tham số cần điều chỉnh

Các trường dưới đây nằm bên trong cấu hình từng probe, ví dụ `readinessProbe` hoặc `livenessProbe` của một container.

| Trường | Ý nghĩa | Giá trị mặc định | Điều kiện hợp lệ |
|---|---|---:|---|
| `initialDelaySeconds` | Số giây chờ từ thời điểm thích hợp trước khi bắt đầu probe đầu tiên | `0` | Số nguyên ≥ 0 |
| `periodSeconds` | Khoảng thời gian theo lịch giữa các lần probe | `10` giây | Số nguyên ≥ 1 |
| `timeoutSeconds` | Thời gian tối đa chờ một lần probe phản hồi | `1` giây | Số nguyên ≥ 1 |
| `failureThreshold` | Số lần probe thất bại **liên tiếp** để xác nhận thất bại của loại probe | `3` | Số nguyên ≥ 1 |
| `successThreshold` | Số lần probe thành công **liên tiếp** để chuyển từ thất bại sang thành công | `1` | Số nguyên ≥ 1; **liveness/startup bắt buộc là 1** |

Các giá trị trên được cấu hình riêng cho từng loại probe. Không đặt các trường này ở cấp `Pod.spec` hoặc `Deployment.spec` rồi chờ chúng có tác dụng cho mọi container.

Ví dụ một readiness probe:

~~~yaml
readinessProbe:
  httpGet:
    path: /readyz
    port: http
  initialDelaySeconds: 5
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 2
  successThreshold: 2
~~~

Ý nghĩa: sau điều kiện bắt đầu phù hợp, kubelet dự kiến kiểm tra khoảng mỗi 5 giây; một lần HTTP probe vượt 2 giây được xem là thất bại; hai thất bại liên tiếp có thể khiến container NotReady; để phục hồi Ready từ trạng thái thất bại cần hai kết quả thành công liên tiếp.

**Điểm dễ bỏ sót:** khi container chưa Ready, kubelet có thể chạy readiness probe **nhanh hơn** `periodSeconds` để đưa Pod sẵn sàng sớm. Vì vậy không được xem các phép nhân thời gian bên dưới là deadline chính xác. Độ trễ scheduler, node, runtime, kết nối mạng và thời điểm kubelet thực thi còn ảnh hưởng kết quả.

### 2.1. `initialDelaySeconds`: trì hoãn lần kiểm tra đầu

Dùng khi ứng dụng gần như chắc chắn cần một khoảng thời gian ngắn, tương đối ổn định để khởi động trước khi một kiểu probe có ích. Không nên dùng delay rất lớn để che giấu một quá trình startup **biến thiên mạnh**. Trường hợp đó thường nên dùng `startupProbe` với ngân sách đủ cho khởi động chậm nhất hợp lý.

Khi có `startupProbe`, liveness và readiness được giữ lại cho đến khi startup thành công; độ trễ khởi đầu của chúng được tính theo trình tự sau giai đoạn startup. Đặt một `initialDelaySeconds` dài trong liveness **cùng** một startup probe dài thường khiến phản ứng với lỗi thật chậm hơn cần thiết.

### 2.2. `periodSeconds`: cân bằng độ nhạy và chi phí

`periodSeconds: 2` giúp phát hiện sự thay đổi nhanh hơn trên lý thuyết, nhưng với hàng nghìn Pod sẽ tạo nhiều request HTTP/gRPC hoặc lệnh exec. `periodSeconds: 30` giảm chi phí nhưng có thể phản ứng chậm hơn khi sự cố xảy ra.

Không chọn chu kỳ chỉ theo cảm giác; cần cân nhắc:

- Mục tiêu bao lâu Service cần ngừng gửi traffic đến backend lỗi.
- Độ dài spike/GC pause hoặc đợt CPU throttling thông thường.
- Chi phí xử lý của endpoint probe và số Pod/container trong cluster.
- Khả năng endpoint kiểm tra dùng cùng thread pool hoặc dependency đang quá tải với traffic thật.

### 2.3. `timeoutSeconds`: phát hiện probe bị treo hoặc phản hồi chậm

Đây là **timeout cho mỗi lần kiểm tra**, không phải deadline để Deployment hoàn tất rollout. Nếu ứng dụng thường phản hồi `/readyz` trong 100–300 ms nhưng có các spike hợp lệ tới 1,2 giây, timeout mặc định 1 giây có thể tạo false negative. Ví dụ `timeoutSeconds: 2` hoặc `3` có thể thực tế hơn, nhưng cần đo latency của chính endpoint.

Timeout quá ngắn → đánh dấu lỗi giả; timeout quá dài → không phản ứng kịp với tiến trình thực sự bị treo. Nếu probe handler bị nghẽn chung với ứng dụng, tăng timeout mãi không giải quyết được nguyên nhân.

### 2.4. `failureThreshold`: dung sai với lỗi tạm thời

`failureThreshold: 1` phản ứng sau một lần probe thất bại, phù hợp với một số tín hiệu cực kỳ đáng tin cậy, nhưng dễ làm NotReady hoặc restart vì lỗi mạng/CPU thoáng qua. Giá trị `2`–`3` hoặc cao hơn cho phép chịu một số lần thất bại liên tiếp.

- Với **readiness**, ngưỡng thấp thường loại backend lỗi nhanh hơn, nhưng có thể gây churn EndpointSlice khi probe chập chờn.
- Với **liveness**, ngưỡng thấp có thể gây restart không cần thiết, nhất là khi ứng dụng đang chậm vì phụ thuộc bên ngoài hoặc CPU starvation.
- Với **startup**, ngưỡng lỗi phối hợp chu kỳ quyết định khoảng thời gian chờ khởi động, đặc biệt cho ứng dụng warm-up lâu.

Một lần thành công xen giữa chuỗi thất bại thường ngắt chuỗi thất bại liên tiếp; không tính ba lỗi rải rác cách xa nhau như một chuỗi ba lỗi liên tiếp.

### 2.5. `successThreshold`: tránh bật Ready quá sớm

Tham số này **đặc biệt hữu ích với readiness** khi endpoint có thể dao động giữa OK và lỗi. Ví dụ `successThreshold: 2` yêu cầu hai lần kiểm tra thành công liên tiếp để chuyển từ NotReady về Ready, giúp giảm việc add/remove endpoint liên tục.

Với liveness và startup, Kubernetes chỉ cho phép `successThreshold: 1`. Không đặt `successThreshold: 3` cho hai loại này; yêu cầu tạo/sửa đối tượng có thể bị schema validation từ chối.

Tăng success threshold có chi phí: khi backend đã phục hồi, nó có thể cần thêm thời gian trước khi nhận lại lưu lượng. Hãy cân bằng với yêu cầu sẵn sàng và mức dao động thực tế.

## 3. Ước lượng thời gian phát hiện: hiểu đúng công thức

Một cách ước tính sơ bộ thường dùng:

\[
\text{Ngân sách xấp xỉ} \approx \text{failureThreshold}\times\text{periodSeconds}
\]

Đây là **quy tắc kinh nghiệm**, không phải công thức thời gian chính xác: một probe có thể chạy ngay đầu giai đoạn, mỗi lần có thể chờ tới `timeoutSeconds`, readiness có thể được chạy sớm hơn chu kỳ khi NotReady và có độ trễ khi kubelet/các controller xử lý trạng thái.

### Ví dụ A — Startup mất tối đa khoảng một phút

~~~yaml
startupProbe:
  httpGet:
    path: /health/startup
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 12
~~~

Ngân sách startup thường được mô tả xấp xỉ `12 × 5 = 60 giây` (có biến thiên do lịch thực thi và thời gian probe). Nếu ứng dụng có thể mất tới 45 giây ở percentile cao khi tải cấu hình, khoảng 60 giây có thể là điểm bắt đầu để thử nghiệm, nhưng cần đo thời gian thực trên node chậm hoặc lúc khởi động đồng loạt.

Sau khi startup thành công, **liveness và readiness mới bắt đầu**. Đây là cách tránh liveness liên tục restart một ứng dụng khởi động chậm nhưng vẫn tiến triển.

### Ví dụ B — Liveness có độ trễ ban đầu 20 giây

~~~yaml
livenessProbe:
  httpGet:
    path: /health/live
    port: http
  initialDelaySeconds: 20
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
~~~

Nếu **không có startupProbe** và endpoint liên tục trả lỗi ngay từ đầu, các lần kiểm tra có thể diễn ra gần các mốc 20, 30 và 40 giây tính từ lúc container được khởi động, rồi kubelet xử lý lỗi sau lần thứ ba. Nếu mỗi lần treo cho tới timeout, mốc kết luận có thể trễ thêm thời gian chờ phản hồi. Kubelet không đảm bảo lịch chạy chính xác tại từng mốc.

Ngược lại, nếu sự cố bắt đầu **ngay sau một probe thành công**, thời gian đợi tới lần kế tiếp còn làm kéo dài thời gian phát hiện. Vì thế, không được công bố “chắc chắn restart sau đúng 30 giây” chỉ từ `3 × 10`.

### Ví dụ C — Readiness vừa cần loại backend lỗi, vừa cần ổn định khi phục hồi

~~~yaml
readinessProbe:
  httpGet:
    path: /health/ready
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 2
  successThreshold: 2
~~~

Hai lần thất bại liên tiếp có thể làm backend NotReady. Sau đó phải có hai lần thành công liên tiếp để quay lại Ready. Nhưng readiness có thể chạy nhanh hơn chu kỳ khi NotReady; việc cập nhật Pod status, EndpointSlice và dataplane cũng có thời gian riêng. Do đó, hãy **đo time-to-remove và time-to-return** trong thực tế thay vì chỉ suy từ công thức.

### Bảng đánh đổi cho cùng một ứng dụng

| Cấu hình ví dụ | Phản ứng khi endpoint lỗi liên tục | Nguy cơ |
|---|---|---|
| `period: 2s, failure: 1, timeout: 1s` | Có thể rất nhanh | Dễ phản ứng quá mức trước spike ngắn; chi phí probe cao. |
| `period: 5s, failure: 2, timeout: 2s` | Trung bình | Cần kiểm tra đủ dung sai cho tải đột biến. |
| `period: 10s, failure: 3, timeout: 2s` | Chậm hơn, khoan dung hơn | Backend lỗi có thể tiếp tục được coi là sẵn sàng lâu hơn. |
| `period: 30s, failure: 3, timeout: 5s` | Có thể rất chậm | Phát hiện lỗi dài, không hợp cho backend yêu cầu failover nhanh. |

Các giá trị là **kịch bản so sánh**, không phải cấu hình tối ưu toàn cục. Kết quả còn phụ thuộc loại probe, startup gating, tải máy và tiến trình nghiệp vụ.

## 4. Chọn endpoint kiểm tra cho từng probe

### 4.1. HTTP, TCP, exec và gRPC

Kubernetes hỗ trợ nhiều cơ chế:

| Kiểu | Điều kiện thành công | Phù hợp khi | Giới hạn cần hiểu |
|---|---|---|---|
| `httpGet` | HTTP status code **200–399** | Ứng dụng có endpoint sức khỏe HTTP | Handler có thể trả 200 dù chức năng thật lỗi; chọn endpoint riêng cho live/ready/startup. |
| `tcpSocket` | Kubelet kết nối TCP được tới cổng | Cần kiểm tra port đang mở | Mở kết nối thành công không chứng minh API/DB/function hoạt động. |
| `exec` | Lệnh trong container thoát với exit code 0 | Cần kiểm tra nội bộ có công cụ phù hợp | Mỗi lần chạy phát sinh process; shell không được thêm tự động nếu command không gọi shell. |
| `grpc` | Phản hồi đúng chuẩn gRPC Health Checking Protocol | Dịch vụ gRPC triển khai health checking | Port phải chỉ bằng số, không dùng named port cho gRPC probe; cần đúng giao thức và môi trường hỗ trợ. |

Kubelet thực hiện HTTP/TCP/gRPC probe **từ node tới Pod/container endpoint**, không đi qua Service như một client ứng dụng thông thường. Với exec probe, kubelet yêu cầu runtime thực thi lệnh **bên trong container**. Do đó, kiểm tra probe thành công không tự chứng minh DNS Service, Ingress, LoadBalancer hoặc đường đi của người dùng bên ngoài đều hoạt động.

### 4.2. Thiết kế các endpoint có ý nghĩa khác nhau

| Endpoint minh họa | Dùng cho | Nên kiểm tra |
|---|---|---|
| `/health/startup` | Startup | Quá trình khởi tạo cần thiết đã hoàn tất, ứng dụng có thể bước sang các kiểm tra tiếp theo. |
| `/health/live` | Liveness | Tiến trình còn hoạt động, không kẹt vĩnh viễn và khả năng khôi phục bằng restart có cơ sở. |
| `/health/ready` | Readiness | Instance đã sẵn sàng nhận request mới, đã có điều kiện hoạt động tối thiểu. |

**Tránh kiểm tra dependency quá sâu trong liveness.** Nếu database/Redis bên ngoài bị chập chờn, restart đồng loạt toàn bộ Pod ứng dụng có thể làm hệ thống phục hồi chậm hơn, gây bão kết nối hoặc làm tăng tải. Những phụ thuộc này thường hợp lý hơn ở readiness (với chính sách degrade phù hợp) và trong cơ chế retry/circuit breaker của ứng dụng.

**Tránh kiểm tra liveness chỉ bằng việc port mở** nếu tiến trình có thể vẫn mở socket nhưng không còn xử lý request. Endpoint health cần phản ánh tình trạng mà restart có khả năng giúp khôi phục.

**Tránh dùng endpoint probe quá nặng.** Nếu mỗi lần `/readyz` chạy truy vấn lớn hoặc tải toàn bộ dữ liệu, hàng trăm Pod có thể tự tạo áp lực lên dependency. Tốt hơn là giữ phép kiểm tra nhanh, ổn định, đủ nói lên điều kiện phục vụ.

### 4.3. Các sai sót dễ gặp

- Dùng `httpGet.path` sai khiến HTTP 404, dù container vẫn khỏe.
- Ứng dụng chỉ lắng nghe `127.0.0.1` trong container, trong khi HTTP probe mặc định kết nối tới Pod IP; cần cấu hình listen phù hợp hoặc chọn kiểu probe phù hợp.
- Nhầm `containerPort` trong manifest với việc tự mở cổng; container phải thực sự lắng nghe trên cổng đó.
- Đổi image/port nhưng quên cập nhật tên port của probe.
- Dùng TCP probe đến DNS Service trong `host` và kỳ vọng kubelet luôn giải tên theo DNS Pod; thông thường nên để probe nhắm endpoint container theo Pod IP.
- Dùng `exec` với lệnh yêu cầu shell features như `&&`, `|` mà không gọi `sh -c`.
- Dùng cùng endpoint readiness/liveness bất kể nguyên nhân, khiến mọi lỗi dependency thành restart.

## 5. Manifest thực hành: Deployment Nginx có ba probe

Để thấy cách các tham số hoạt động, dùng Nginx với đường dẫn `/` làm endpoint kiểm tra tối giản. **Trong ứng dụng thật**, nên có endpoint riêng cho live/ready/startup; bài lab chỉ dùng `/` vì Nginx image mặc định cung cấp sẵn trang HTTP.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: probe-lab
  labels:
    app: web
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  minReadySeconds: 5
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:stable
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          startupProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 2
            timeoutSeconds: 2
            failureThreshold: 15
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 0
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 2
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 0
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: probe-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

### Giải thích theo vòng đời Pod

1. Kubelet khởi động container `nginx`. Vì có `startupProbe`, liveness và readiness tạm chưa chạy.
2. Startup kiểm tra khoảng mỗi 2 giây, cho phép tối đa 15 lỗi liên tiếp trước khi kubelet xử lý restart. Khoảng `15 × 2 ≈ 30 giây` là ngân sách thử khởi động **xấp xỉ**.
3. Khi startup thành công, liveness và readiness bắt đầu được phép kiểm tra. Readiness cần hai kết quả thành công liên tiếp để phục hồi từ NotReady; kubelet có thể kiểm tra nhanh hơn lịch khi container chưa Ready.
4. Khi Pod Ready, nó đủ điều kiện nhận lưu lượng qua Service `web` nếu các điều kiện khác đúng.
5. Deployment có `minReadySeconds: 5`: Pod phải liên tục Ready ít nhất khoảng 5 giây mới được Deployment tính là **Available**. Vì vậy `readyReplicas` và `availableReplicas` có thể chênh lệch ngắn hạn.
6. `maxUnavailable: 0` và `maxSurge: 1` hướng tới rollout có Pod cũ vẫn giữ khả dụng khi Pod mới chưa đạt điều kiện; nó không đảm bảo tuyệt đối không gián đoạn nếu hạ tầng thiếu tài nguyên, Pod cũ hỏng hoặc Service/dataplane gặp sự cố.

Không coi image tag `nginx:stable` là cố định theo thời gian; môi trường cần tính tái lập chặt chẽ nên chọn phiên bản/digest được kiểm soát.

## 6. Điều chỉnh probe từ số liệu thực tế

### 6.1. Ghi lại đặc điểm của ứng dụng

Trước khi thay tham số, nên có các thông tin:

- **Thời gian cold start** ở các tình huống bình thường, tải cao, node chậm và khi khởi động đồng loạt; ví dụ percentile 50/95/99.
- **Độ trễ endpoint live/ready** và tỷ lệ timeout/HTTP lỗi trong hoạt động bình thường.
- **Thời gian các đợt chậm tạm thời** như GC pause, CPU throttling, mạng chập chờn hoặc bị overload.
- **Ngân sách phát hiện lỗi**: backend lỗi cần rời Service trong khoảng nào, container deadlock cần restart trong bao lâu.
- **Chi phí restart**: thời gian warm cache, mất kết nối, gián đoạn request hoặc tiêu tốn CPU khi khởi động lại.
- **Điều kiện phục hồi ổn định**: có cần hai lần thành công liên tiếp trước khi đưa endpoint quay lại hay không.

Không có một cấu hình dùng được cho mọi workload. Một API stateless phục hồi rất nhanh khác với ứng dụng JVM cold start 90 giây hoặc worker có checkpoint dài.

### 6.2. Chọn theo thứ tự hợp lý

1. **Chọn đúng loại probe và ý nghĩa endpoint:** xác định điều kiện nào tương ứng startup, live, ready.
2. **Đặt startup budget đủ rộng:** ưu tiên `startupProbe` khi startup biến thiên; đo thời gian chậm nhất hợp lý và có khoảng dự phòng, tránh dùng liveness restart ngay trong lúc ứng dụng đang khởi tạo bình thường.
3. **Đặt timeout theo latency của endpoint:** đủ cao để tránh false timeout ở tải dự kiến, đủ thấp để phát hiện treo.
4. **Đặt period theo tần suất phản ứng mong muốn và chi phí:** probe rẻ có thể chạy thường xuyên; probe đắt hoặc tập trung vào dependency cần giới hạn.
5. **Đặt failureThreshold để chịu lỗi thoáng qua:** liveness thường cần tránh restart chỉ vì một request chậm; readiness có thể nghiêm ngặt hơn nhưng vẫn phải cân bằng churn.
6. **Đặt successThreshold cho readiness nếu cần:** giữ endpoint NotReady cho đến khi đã phục hồi ổn định.
7. **Đo lại sau thay đổi:** theo dõi thời gian nhận lỗi, thời gian trở lại Ready, số lần restart, Pod availability và tỷ lệ request lỗi.

### 6.3. Một ví dụ điều chỉnh thực tế

Giả sử ứng dụng có cold start từ 15–50 giây, endpoint `/health/ready` thường trả trong 100 ms nhưng đôi lúc mất 1,5 giây, và liveness không nên restart vì một GC pause 4 giây.

| Tham số | Điểm bắt đầu để thử trên lab | Vì sao |
|---|---|---|
| Startup: `periodSeconds` | `5` | Không cần gọi startup endpoint quá nhiều. |
| Startup: `failureThreshold` | `12` | Ngân sách ước lượng khoảng 60 giây, cần kiểm chứng với cold start thực. |
| Startup: `timeoutSeconds` | `2` | Cho phép endpoint phản hồi chậm trong một số đợt tải. |
| Liveness: `periodSeconds` | `10` | Giảm chi phí và chống phản ứng quá mức với spike ngắn. |
| Liveness: `timeoutSeconds` | `5` | Chịu được GC pause ngắn; không dùng nếu sự cố yêu cầu phản ứng nhanh hơn. |
| Liveness: `failureThreshold` | `3` | Yêu cầu chuỗi lỗi, tránh restart vì một lần probe chậm. |
| Readiness: `periodSeconds` | `5` | Nhạy hơn trong việc loại backend lỗi. |
| Readiness: `timeoutSeconds` | `2` | Vượt qua độ trễ 1,5 giây đã quan sát. |
| Readiness: `failureThreshold` / `successThreshold` | `2 / 2` | Cân bằng thời gian rời Service và thời gian xác nhận đã ổn định. |

Đây là **giả định minh họa**. Nếu endpoint liveness thực tế có latency lớn hơn, node quá tải hoặc hệ thống có yêu cầu SLO nghiêm ngặt hơn, cần sửa lại bằng dữ liệu. Cũng nên tránh chỉ tăng timeout nhằm che lấp lỗi backend hoặc tài nguyên đang không đủ.

## 7. Thực hành: cố ý làm readiness thất bại trên cluster lab

**Điều kiện:** cluster Kubernetes thử nghiệm (kind, minikube hoặc cluster lab được cấp quyền), kubeconfig đúng, `kubectl`, quyền tạo/xóa namespace và Deployment/Service. Các bước chỉ dùng namespace `probe-lab` **do bạn tự tạo**; không chạy trên production. Ví dụ lệnh patch JSON sử dụng quoting của Bash/zsh.

### Bước 1 — Xác nhận context và tạo namespace

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
kubectl create namespace probe-lab
~~~

Nếu không có quyền tạo namespace, dùng namespace lab được cấp và sửa namespace trong manifest/lệnh tương ứng. Kiểm tra kỹ context trước khi ghi thay đổi.

### Bước 2 — Khởi tạo workload có probe

Lưu manifest ở mục 5 thành file `web.yaml`, rồi:

~~~bash
kubectl apply --dry-run=server -f web.yaml
kubectl diff -f web.yaml
kubectl apply -f web.yaml
kubectl -n probe-lab rollout status deployment/web --timeout=180s
kubectl -n probe-lab get deployments,pods,services -o wide
~~~

`kubectl diff` có thể trả exit code `1` khi tìm thấy khác biệt, đây không nhất thiết là lỗi. Nếu image pull, scheduling hoặc health probe thất bại do điều kiện cluster, hãy dùng `describe` và Events để phân tích trước khi tiếp tục.

### Bước 3 — Xem trạng thái probe và endpoint

~~~bash
kubectl -n probe-lab get pods -l app=web
kubectl -n probe-lab describe deployment web
kubectl -n probe-lab get endpointslices -l kubernetes.io/service-name=web
~~~

Lấy tên một Pod từ `kubectl get pods` rồi:

~~~bash
kubectl -n probe-lab describe pod TEN_POD
kubectl -n probe-lab get pod TEN_POD -o yaml
kubectl -n probe-lab logs TEN_POD -c nginx --tail=100
~~~

Quan sát `Ready`, `ContainersReady`, `containerStatuses.restartCount` và Events liên quan probe. Không đồng nhất cột `STATUS=Running` với việc Pod đã Ready.

### Bước 4 — Thử tình huống readiness lỗi nhưng liveness vẫn tốt

Chỉ trong **namespace lab**, thay đường dẫn readiness từ `/` thành `/not-found-for-probe`. Nginx mặc định trả HTTP 404 tại đường dẫn không tồn tại, còn startup/liveness vẫn kiểm tra `/` thành công:

~~~bash
kubectl -n probe-lab patch deployment web --type=json \
  -p='[{"op":"replace","path":"/spec/template/spec/containers/0/readinessProbe/httpGet/path","value":"/not-found-for-probe"}]'

kubectl -n probe-lab get pods -l app=web --watch
~~~

Lệnh patch thay **Pod template** nên Deployment tạo revision/ReplicaSet mới. Với `maxUnavailable: 0`, Pod cũ có thể tiếp tục phục vụ trong khi Pod mới không Ready. Vì vậy **không mặc định toàn bộ Service mất backend**; hãy quan sát từng Pod, ReplicaSet và EndpointSlice.

Mở terminal khác:

~~~bash
kubectl -n probe-lab get replicasets -l app=web
kubectl -n probe-lab get pods -l app=web -o wide
kubectl -n probe-lab get endpointslices -l kubernetes.io/service-name=web
kubectl -n probe-lab get events --sort-by=.lastTimestamp
~~~

**Kỳ vọng:** các Pod mới có thể ở `Running` nhưng `READY 0/1`; Events có thể ghi `Readiness probe failed` với HTTP 404. Liveness tiếp tục thành công nên việc chưa Ready **không tự gây restart container**. Rollout có thể chờ mãi hoặc báo vượt progress deadline khi điều kiện không được khắc phục.

### Bước 5 — Khôi phục cấu hình readiness

Để hoàn nguyên đúng field đã patch, dùng JSON Patch có chủ đích:

~~~bash
kubectl -n probe-lab patch deployment web --type=json \
  -p='[{"op":"replace","path":"/spec/template/spec/containers/0/readinessProbe/httpGet/path","value":"/"}]'

kubectl -n probe-lab rollout status deployment/web --timeout=180s
kubectl -n probe-lab get pods -l app=web
kubectl -n probe-lab get endpointslices -l kubernetes.io/service-name=web
~~~

**Vì sao khôi phục bằng patch tường minh?** Nếu đang dùng client-side apply, sau khi một tác nhân khác patch live object, chạy lại file YAML **không phải lúc nào** cũng ghi đè field về giá trị cũ do cơ chế so sánh ba chiều. Trong hệ dùng GitOps/server-side apply, nguồn quản lý và field ownership có thể khác; cần dùng quy trình thay đổi tương ứng.

Sau khi hoàn nguyên, quan sát các Pod mới đạt Ready, Deployment dần hoàn tất rollout và endpoint sẵn sàng được cập nhật. Nếu startup/readiness vẫn không đạt, đọc Events/log thay vì chỉnh threshold tùy tiện.

### Bước 6 — Dọn dẹp

Dừng `--watch` bằng Ctrl+C; xác nhận namespace chỉ chứa lab do bạn sở hữu:

~~~bash
kubectl config current-context
kubectl -n probe-lab get deployments,services,pods
kubectl delete namespace probe-lab
~~~

Xóa namespace yêu cầu xóa toàn bộ tài nguyên namespaced bên trong. Không dùng lệnh nếu namespace có workload của người khác hoặc dữ liệu cần giữ.

## 8. Chẩn đoán khi probe khiến Pod không sẵn sàng hoặc restart

### 8.1. Bắt đầu từ dữ liệu quan sát

Các lệnh phổ biến:

~~~bash
kubectl -n probe-lab get pods -o wide
kubectl -n probe-lab describe pod TEN_POD
kubectl -n probe-lab get pod TEN_POD -o yaml
kubectl -n probe-lab logs TEN_POD -c nginx --tail=200
kubectl -n probe-lab logs TEN_POD -c nginx --previous --tail=200
kubectl -n probe-lab get events --sort-by=.lastTimestamp
~~~

Lệnh `--previous` chỉ có dữ liệu khi container trước đó đã chạy và log còn khả dụng; không phải mọi trường hợp đều có log. Khi dùng Pod nhiều container, luôn chỉ rõ `-c` để tránh đọc nhầm container.

### 8.2. Bảng định hướng sự cố

| Triệu chứng | Giả thuyết | Kiểm tra tiếp |
|---|---|---|
| Pod `Running` nhưng `Ready=False` | Readiness thất bại, chưa đủ successThreshold hoặc readiness gate khác chưa đạt | `describe pod`, `conditions`, endpoint và log ứng dụng. |
| `Readiness probe failed: HTTP probe failed with statuscode: 404` | Sai path hoặc endpoint không tồn tại | Kiểm tra `path`, routing của web server và image/version. |
| `Liveness probe failed` rồi `restartCount` tăng | Probe báo lỗi liên tiếp đủ ngưỡng, ứng dụng treo hoặc cấu hình quá nhạy | Events, latency endpoint, CPU throttling, OOM, app logs. |
| `Startup probe failed` và container restart trước khi Ready | Startup quá lâu hoặc endpoint startup lỗi | Thời gian cold start, startup budget, `timeoutSeconds`, log init/app. |
| `Probe failed: context deadline exceeded` / timeout | Endpoint chậm, node/network bất ổn, timeout quá thấp | Đo response time, resource saturation, probe handler. |
| Pod Ready dao động True/False | Dependency chập chờn, success/failure threshold quá thấp, probe nặng | Quan sát timeline, metrics, endpoint và sự kiện. |
| Pod Ready nhưng request người dùng vẫn lỗi | Probe quá nông, Service/Ingress/network hoặc nghiệp vụ bị lỗi | EndpointSlice, DNS, Service port, app metrics và request logs. |
| Rollout `ProgressDeadlineExceeded` | Replica mới không đạt Available đúng hạn | `describe deployment`, ReplicaSet, Pod probe, `minReadySeconds`. |
| Pod `Pending` và `FailedScheduling` | Chưa chạy probe; node/resource/taint/PVC không đáp ứng | Scheduling Events, Pod requests/limits, node allocatable. |
| Pod `ImagePullBackOff` | Image chưa được kéo; probe chưa chạy | Tên image, registry/DNS, pull secret và Events. |

Nếu probe lỗi do TCP/HTTP endpoint không thể kết nối, kiểm tra cả IP/port mà kubelet đang gọi. Chạy `curl localhost` từ một terminal khác không tương đương mọi điều kiện probe tại node. Phân tích đường mạng từ node đến Pod và security policy của cluster khi có dấu hiệu bất thường.

### 8.3. Phân biệt restart vì probe và restart vì nguyên nhân khác

`restartCount` tăng không đồng nghĩa chắc chắn do liveness. Container có thể bị OOMKilled, tiến trình tự exit, gặp sự cố runtime/node hoặc bị startup probe restart. Để xác định nguyên nhân:

1. Đọc `status.containerStatuses[*].lastState.terminated.reason` và exit code.
2. Đối chiếu Events có `Liveness probe failed` hoặc `Startup probe failed` với thời điểm restart.
3. Xem logs `--previous`, metric bộ nhớ/CPU và trạng thái Node.
4. Kiểm tra `resources.limits`, GC, thread pool, dependency và độ trễ handler probe.

Nếu nguyên nhân là OOMKilled, việc tăng `failureThreshold` không giải quyết được memory limit hoặc memory leak.

### 8.4. Readiness và trạng thái Service

Khi một Pod mất Ready, EndpointSlice controller thường cập nhật điều kiện endpoint tương ứng. Service dataplane dùng trạng thái các endpoint để quyết định chọn backend; còn có thể có độ trễ cập nhật và các kết nối đang tồn tại.

~~~bash
kubectl -n probe-lab get service web -o yaml
kubectl -n probe-lab get endpointslices -l kubernetes.io/service-name=web -o yaml
kubectl -n probe-lab get pods -l app=web --show-labels
~~~

Nếu Pod Ready nhưng Service không có backend phù hợp, kiểm tra **selector/label**, targetPort và EndpointSlice; sửa threshold readiness sẽ không chữa một selector sai.

## 9. Những sai lầm vận hành cần tránh

| Sai lầm | Cách tiếp cận tốt hơn |
|---|---|
| Dùng readiness và liveness cùng kiểm tra toàn bộ dependency bên ngoài | Liveness kiểm tra điều kiện restart có thể giúp; readiness đánh giá khả năng nhận traffic, có tính tới dependency thực sự bắt buộc. |
| Tăng `initialDelaySeconds` rất cao cho mọi container | Dùng startup probe nếu khởi động chậm và có độ biến thiên; đo cold start rồi cấp ngân sách hợp lý. |
| Đặt `timeoutSeconds: 1` cho mọi workload | Đo latency của endpoint health và cả lúc node bận; chọn ngưỡng có khoảng dự phòng. |
| Đặt `failureThreshold: 1` cho liveness mà không kiểm thử | Cho phép dung sai hợp lý để tránh restart vì sự cố thoáng qua. |
| Đặt `successThreshold > 1` cho liveness hoặc startup | Hai loại này yêu cầu `successThreshold: 1`; chỉ readiness có thể tăng. |
| Tin `failureThreshold × periodSeconds` là deadline chính xác | Dùng như dự toán, đo thời gian thực trên cluster dưới tải và tính cả propagation. |
| Dùng exec probe chạy chương trình nặng mỗi giây | Giữ kiểm tra nhẹ, đúng chức năng; tránh tự tạo tải cho hệ thống. |
| Coi `Running` là `Ready` | Đọc conditions, containerStatuses, EndpointSlice và probe Events. |
| Tăng threshold để che lỗi CPU/memory hoặc probe endpoint sai | Điều tra root cause bằng log, metric, resource limits và luồng request trước khi tune. |
| Thử cấu hình gây restart/NotReady trên production | Thực hành trên cluster lab, review rollout strategy và có kế hoạch hoàn nguyên. |

## 10. Checklist trước khi áp dụng lên workload thật

- [ ] Đã phân biệt ý nghĩa startup, readiness và liveness theo **hành vi của ứng dụng**.
- [ ] Endpoint từng probe nhẹ, ổn định và có status/exit code phản ánh đúng điều kiện.
- [ ] `startupProbe` có ngân sách phù hợp percentile thời gian khởi động, không che deadlock vô hạn.
- [ ] `timeoutSeconds` có cơ sở từ latency đo được, kể cả lúc node bận.
- [ ] `periodSeconds` phù hợp yêu cầu phản ứng và chi phí probe trên số lượng Pod dự kiến.
- [ ] `failureThreshold`/`successThreshold` cân bằng thời gian loại backend lỗi với độ ổn định khi phục hồi.
- [ ] Đã đo thử thời gian mất Ready, thời gian quay lại Ready và số restart ở tình huống lỗi mô phỏng.
- [ ] Đã xét `minReadySeconds`, `maxUnavailable` và `maxSurge` khi rollout Deployment.
- [ ] Đã kiểm tra khả năng schedule, pull image, volume và Service selector trước khi quy mọi lỗi cho probe.
- [ ] Có dashboard/Events/log để phân biệt probe failed, OOMKilled, app exit và node issues.
- [ ] Đã xác minh kubeconfig context, namespace, RBAC và đường hoàn nguyên trước khi triển khai.

## 11. Câu hỏi tự kiểm tra

1. Readiness probe thất bại ba lần liên tiếp trên Pod `Running`. Kubelet sẽ tự restart container không? Service thường xử lý endpoint đó như thế nào?
2. Vì sao một ứng dụng cold start 50 giây có thể bị liveness probe restart liên tục nếu không có startup probe hoặc delay phù hợp?
3. `periodSeconds: 5`, `failureThreshold: 3` có bảo đảm phát hiện lỗi đúng ở giây thứ 15 không? Những yếu tố nào làm thời gian thay đổi?
4. Ứng dụng thường trả health HTTP trong 100 ms nhưng đôi khi mất 1,4 giây. Rủi ro khi đặt `timeoutSeconds: 1` là gì?
5. `successThreshold: 2` cho readiness có lợi và bất lợi gì khi backend vừa phục hồi?
6. Vì sao cấu hình `successThreshold: 3` cho startup probe không hợp lệ?
7. Endpoint liveness gọi trực tiếp database và thất bại khi database quá tải. Tại sao restart đồng loạt toàn bộ Pod có thể làm sự cố nặng hơn?
8. Deployment có `minReadySeconds: 10`, Pod mới Ready nhưng chưa Available. Điều này ảnh hưởng tiến trình rollout thế nào?
9. Khi thay readiness path thành đường dẫn 404, Pod mới có thể `Running` nhưng không Ready. Lệnh và dữ liệu nào giúp chứng minh liveness vẫn thành công?
10. Tại sao một request bên ngoài lỗi 503 dù Pod Ready không đủ để kết luận cần giảm `failureThreshold`?

**Ghi nhớ:** tuning probe là điều chỉnh **thời điểm Kubernetes tin rằng container đã khởi động, có thể nhận lưu lượng hoặc cần được restart**. Dùng startup để bảo vệ giai đoạn khởi động, readiness để điều tiết traffic, liveness để khôi phục tình trạng container không còn hoạt động. Chọn delay/period/timeout/threshold dựa trên số liệu, đo lại tác động tới rollout và Service, và không dùng probe để che các lỗi ứng dụng hoặc hạ tầng chưa được xử lý.
