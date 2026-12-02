# Chọn chu kỳ, thời gian chờ và ngưỡng thất bại phù hợp

Kubernetes dùng các probe để kiểm tra trạng thái container và quyết định khi nào workload được nhận lưu lượng hoặc cần khởi động lại. Cấu hình probe không chỉ là chọn một URL trả về HTTP 200. Chu kỳ kiểm tra, thời gian chờ, số lần thất bại liên tiếp và thời gian khởi động của ứng dụng quyết định hệ thống phát hiện sự cố nhanh đến đâu, chịu được dao động ngắn như thế nào và có vô tình khởi động lại một ứng dụng vẫn đang hoạt động hay không.

Nếu probe quá nhạy, một đợt tăng tải hoặc độ trễ ngắn có thể làm Pod liên tục bị đánh dấu không sẵn sàng hoặc bị restart. Nếu probe quá chậm, hệ thống có thể tiếp tục gửi request đến một Pod đã hỏng trong thời gian dài. Cấu hình phù hợp cần dựa trên hành vi thực tế của ứng dụng, thời gian khởi động, độ trễ bình thường, cách xử lý dependency và mục tiêu phục hồi của workload.

## Ba loại probe và quyết định mà chúng điều khiển

Kubernetes cung cấp ba loại probe chính. Chúng có thể dùng cùng một cơ chế kiểm tra, nhưng mang ý nghĩa vận hành khác nhau.

| Probe | Câu hỏi | Khi thất bại liên tiếp đủ ngưỡng |
|---|---|---|
| `startupProbe` | Ứng dụng đã hoàn tất khởi động chưa? | Kubelet kết thúc container; hành vi tiếp theo tuân theo `restartPolicy` của Pod. |
| `readinessProbe` | Ứng dụng hiện có thể nhận request mới không? | Container/Pod bị đánh dấu chưa sẵn sàng; endpoint không còn được coi là backend Ready thông thường. Container không bị restart chỉ vì readiness thất bại. |
| `livenessProbe` | Tiến trình còn hoạt động theo tiêu chí sống của ứng dụng không? | Kubelet kết thúc container; với workload có restart policy phù hợp, container được khởi động lại. |

Ba câu hỏi này không thay thế nhau. Một ứng dụng có thể đã khởi động xong nhưng chưa kết nối được database; khi đó startup đã thành công nhưng readiness có thể vẫn thất bại. Một ứng dụng có thể tạm thời không phục vụ request vì đang quá tải nhưng tiến trình vẫn khỏe; readiness nên loại nó khỏi backend, còn liveness không nên restart nó chỉ vì tải cao.

```mermaid
flowchart TD
    A[Container bắt đầu chạy] --> B[startupProbe]
    B -->|Chưa thành công| C[Tiếp tục kiểm tra trong ngân sách startup]
    C -->|Vượt failureThreshold| D[Kết thúc container và xử lý theo restartPolicy]
    C -->|Thành công| E[Startup hoàn tất]
    E --> F[readinessProbe]
    E --> G[livenessProbe]
    F -->|Thành công| H[Pod có thể nhận traffic nếu các điều kiện khác cũng đạt]
    F -->|Thất bại đủ ngưỡng| I[Pod chưa Ready; ngừng nhận traffic mới qua Service thông thường]
    G -->|Thành công| J[Tiếp tục chạy]
    G -->|Thất bại đủ ngưỡng| D
```

### Startup probe: bảo vệ giai đoạn khởi động chậm

Một số ứng dụng cần thời gian để nạp dữ liệu, giải mã cấu hình, khôi phục cache, chạy migration hoặc đồng bộ trạng thái ban đầu. Nếu liveness probe bắt đầu quá sớm, kubelet có thể kết luận ứng dụng bị treo và restart nó trước khi quá trình khởi động hoàn tất. Việc restart liên tục khiến ứng dụng không bao giờ có đủ thời gian để sẵn sàng.

`startupProbe` dành cho giai đoạn này. Khi được khai báo, kubelet chưa thực hiện liveness và readiness probe cho đến khi startup probe thành công. Nếu startup probe thất bại đủ `failureThreshold`, kubelet kết thúc container. Nhờ vậy, có thể cấp một ngân sách khởi động rộng hơn mà vẫn giữ liveness probe chặt chẽ cho giai đoạn vận hành bình thường.

Ví dụ, ứng dụng thường khởi động trong 40 giây nhưng đôi lúc cần đến 150 giây khi cache lạnh. Có thể dùng startup probe với chu kỳ 5 giây và ngưỡng thất bại 36 lần, tạo ngân sách xấp xỉ 180 giây. Giá trị này cần được kiểm chứng bằng số đo khởi động thực tế và có khoảng dự phòng hợp lý.

### Readiness probe: điều khiển khả năng nhận lưu lượng

Readiness probe xác định container có thể phục vụ request mới hay chưa. Khi probe thất bại đủ ngưỡng, Pod được đánh dấu chưa Ready. EndpointSlice phản ánh trạng thái endpoint; data plane thông thường sẽ ngừng gửi lưu lượng mới đến backend đó.

Readiness có thể thất bại trong các trường hợp như ứng dụng đang khởi tạo cache, đang drain, đã chạm giới hạn concurrency hoặc mất một dependency thiết yếu khiến request không thể hoàn tất. Khi ứng dụng phục hồi và probe thành công đủ số lần theo `successThreshold`, Pod có thể trở lại trạng thái Ready.

Readiness không khởi động lại container. Đây là điểm quan trọng khi xử lý quá tải: loại Pod khỏi lưu lượng có thể giúp nó hồi phục, trong khi restart liên tục có thể làm tình hình xấu hơn.

### Liveness probe: phát hiện tiến trình cần được khởi động lại

Liveness probe dùng để phát hiện trạng thái mà ứng dụng không thể tự phục hồi nếu tiếp tục chạy, ví dụ event loop bị deadlock, tiến trình mắc kẹt hoặc worker không còn xử lý công việc dù container vẫn tồn tại.

Khi liveness thất bại liên tiếp đủ ngưỡng, kubelet kết thúc container. Với Deployment thường dùng `restartPolicy: Always`, container sẽ được khởi động lại. Việc restart có thể giải phóng trạng thái bị kẹt, nhưng cũng làm mất dữ liệu trong bộ nhớ và tạo thêm tải khởi động.

Không nên dùng liveness để kiểm tra mọi dependency bên ngoài. Nếu database hoặc API dùng chung bị gián đoạn, tất cả Pod có thể đồng loạt thất bại liveness và restart cùng lúc. Điều đó tạo ra một đợt khởi động lại không cần thiết, tăng tải lên dependency đang gặp sự cố và kéo dài thời gian phục hồi. Hãy dùng readiness để thể hiện khả năng phục vụ khi dependency quan trọng không sẵn sàng; chỉ dùng liveness cho tình trạng nội bộ mà restart thực sự có thể khắc phục.

## Các tham số thời gian và ngưỡng

Các probe có thể khai báo những tham số kiểm tra chính sau. `terminationGracePeriodSeconds` là thời gian kết thúc container; có thể đặt ở Pod spec và, trên các phiên bản Kubernetes hỗ trợ, ghi đè ở cấp liveness/startup probe.

| Tham số | Mặc định | Ý nghĩa |
|---|---:|---|
| `initialDelaySeconds` | `0` | Số giây chờ sau khi container bắt đầu trước khi thực hiện probe. |
| `periodSeconds` | `10` | Khoảng thời gian mục tiêu giữa các lần probe. |
| `timeoutSeconds` | `1` | Thời gian tối đa chờ một lần probe hoàn tất; hết thời gian được tính là thất bại. |
| `successThreshold` | `1` | Số lần thành công liên tiếp cần có để probe được xem là thành công sau trạng thái thất bại. |
| `failureThreshold` | `3` | Số lần thất bại liên tiếp trước khi probe được xem là thất bại. |
| `terminationGracePeriodSeconds` | Theo Pod nếu không ghi đè | Thời gian cho phép container kết thúc trước khi bị buộc dừng sau lỗi startup/liveness; probe-level override chỉ áp dụng cho startup và liveness, không áp dụng cho readiness. |

Các tham số thời gian tính bằng giây. `periodSeconds`, `timeoutSeconds`, `successThreshold` và `failureThreshold` phải có giá trị nguyên dương. `successThreshold` của startup và liveness phải bằng `1`; readiness có thể dùng giá trị lớn hơn để tránh đưa Pod trở lại nhận traffic sau chỉ một lần kiểm tra thành công thoáng qua.

`initialDelaySeconds` là thời gian chờ ban đầu, không phải thời gian timeout của probe. `timeoutSeconds` giới hạn thời gian cho từng lần kiểm tra. `periodSeconds` điều khiển tần suất kiểm tra. `failureThreshold` và `successThreshold` tạo bộ lọc theo chuỗi kết quả liên tiếp để tránh phản ứng với một lần lỗi đơn lẻ.

Khi có `startupProbe`, liveness và readiness chỉ bắt đầu sau khi startup probe thành công. Thời gian chờ ban đầu của hai probe này được tính từ giai đoạn sau khi startup hoàn tất. Vì vậy, startup probe thường là cách rõ ràng hơn để xử lý ứng dụng khởi động chậm thay vì đặt `initialDelaySeconds` rất lớn cho liveness.

## Ước lượng thời gian phát hiện lỗi

Giả sử một probe có `periodSeconds = P`, `timeoutSeconds = T` và `failureThreshold = F`. Sau khi ứng dụng bắt đầu lỗi, kubelet cần quan sát đủ F lần thất bại liên tiếp. Thời gian phát hiện phụ thuộc thời điểm lỗi xảy ra so với lần probe kế tiếp, thời gian mỗi lần probe hoàn tất và lịch thực thi trên node.

Để lập kế hoạch ban đầu, có thể ước lượng thời gian phát hiện ở mức gần đúng:

\[
T_{detect} \approx (F-1)P + T \quad \text{đến khoảng} \quad FP + T
\]

Đây là khoảng ước lượng thực hành, không phải cam kết thời gian chính xác của kubelet. Lỗi có thể xuất hiện ngay trước hoặc ngay sau một lần probe; probe có thể trả về lỗi sớm hoặc chờ đến timeout. Thời gian restart còn bao gồm `terminationGracePeriodSeconds`, thời gian tạo container và backoff nếu container tiếp tục thất bại.

Ví dụ với `periodSeconds: 10`, `timeoutSeconds: 2`, `failureThreshold: 3`, một lỗi liveness có thể được phát hiện sau khoảng 22 đến 32 giây, cộng thêm thời gian kết thúc container và khởi động lại. Nếu đặt `failureThreshold: 1`, phản ứng nhanh hơn nhưng cũng nhạy hơn với lỗi thoáng qua.

Với startup probe, ngân sách khởi động thường được ước lượng gần bằng `failureThreshold × periodSeconds`, cộng phần trễ ban đầu nếu có và thời gian hoàn tất lần probe cuối. Ví dụ `periodSeconds: 5` và `failureThreshold: 36` cho khoảng ngân sách xấp xỉ 180 giây. Không nên dùng công thức này thay cho kiểm thử; hãy đo thời gian khởi động ở điều kiện tải và dữ liệu thực tế.

Readiness cũng có độ trễ tương tự khi loại endpoint hoặc đưa endpoint trở lại tập backend. Nếu cần ngừng nhận traffic nhanh khi ứng dụng bắt đầu drain, có thể kết hợp readiness state của ứng dụng với `preStop` và `terminationGracePeriodSeconds` để dành thời gian đóng kết nối đang mở.

## Chọn timeout dựa trên độ trễ bình thường

`timeoutSeconds` quá thấp có thể tạo false positive khi node bận, CPU bị throttling, ứng dụng đang garbage collection hoặc handler health tạm thời chậm. Timeout quá cao làm kéo dài thời gian phát hiện khi tiến trình thực sự bị treo.

Để chọn timeout:

1. Đo thời gian phản hồi của health handler trong điều kiện bình thường và khi tải cao.
2. Kiểm tra p95/p99 latency, thời gian pause của runtime và ảnh hưởng của CPU throttling.
3. Chọn timeout lớn hơn độ trễ bình thường có biên dự phòng, nhưng vẫn đủ nhỏ để phát hiện tình trạng treo trong thời gian mục tiêu.
4. Kiểm tra handler không thực hiện truy vấn nặng hoặc chờ dependency lâu hơn timeout.
5. Quan sát số lần probe timeout trong production và điều chỉnh theo dữ liệu.

Ví dụ, nếu endpoint health thường phản hồi dưới 50 ms và p99 dưới 300 ms trong tải cao, `timeoutSeconds: 1` có thể đủ. Nếu ứng dụng có thời điểm pause dài hơn, cần tìm nguyên nhân trước khi tăng timeout tùy tiện. Probe nên nhẹ, có giới hạn thời gian và không tạo thêm tải đáng kể lên hệ thống đang quá tải.

## Chọn period và failure threshold theo mục tiêu phát hiện

`periodSeconds` quyết định tần suất kiểm tra. Chu kỳ ngắn giúp phát hiện lỗi nhanh hơn nhưng tăng số lần handler được gọi và có thể làm nhiều Pod đồng thời kiểm tra cùng một dependency. Chu kỳ dài giảm overhead nhưng kéo dài thời gian Pod ở trạng thái không phù hợp trước khi kubelet phản ứng.

`failureThreshold` quyết định mức kiên nhẫn với lỗi liên tiếp. Giá trị cao giúp chịu được lỗi ngắn hoặc dao động mạng; giá trị thấp phản ứng nhanh nhưng dễ nhầm sự cố thoáng qua với lỗi kéo dài.

Không nên chỉ tối ưu cho tốc độ phát hiện. Hãy cân bằng:

- Mức độ ảnh hưởng nếu Pod lỗi tiếp tục nhận traffic.
- Khả năng tự phục hồi của ứng dụng mà không cần restart.
- Thời gian chấp nhận được để loại Pod khỏi Service.
- Tải phát sinh từ probe khi có nhiều replica.
- Khả năng một lỗi chung làm tất cả replica cùng thất bại.
- Thời gian khởi động lại và đồng bộ dữ liệu sau restart.

Với readiness, `successThreshold` lớn hơn 1 có thể yêu cầu ứng dụng khỏe ổn định qua nhiều lần kiểm tra trước khi trở lại nhận traffic. Điều này giảm hiện tượng endpoint liên tục vào/ra khi ứng dụng chập chờn, nhưng làm chậm thời gian phục hồi lưu lượng. Với liveness và startup, `successThreshold` phải là 1.

## Chọn kiểu probe handler phù hợp

Kubernetes hỗ trợ nhiều cách kiểm tra:

| Handler | Cách hoạt động | Khi phù hợp | Hạn chế cần lưu ý |
|---|---|---|---|
| `httpGet` | Gửi HTTP GET đến địa chỉ và port của container. Mã trạng thái từ 200 đến dưới 400 được xem là thành công. | API hoặc ứng dụng có endpoint health riêng. | Handler phải nhẹ; kiểm tra HTTP không chứng minh mọi nghiệp vụ đều hoạt động. |
| `tcpSocket` | Thử mở kết nối TCP đến port. | Dịch vụ không có HTTP endpoint nhưng cần xác nhận port đang accept kết nối. | Port mở không chứng minh ứng dụng xử lý request đúng hoặc đã đồng bộ dữ liệu. |
| `exec` | Chạy lệnh trong container; exit code `0` là thành công. | Ứng dụng có công cụ kiểm tra nội bộ hoặc giao thức riêng. | Tạo tiến trình phụ mỗi lần kiểm tra; script nặng có thể tăng CPU và gây lỗi do thiếu binary. |
| `grpc` | Gọi gRPC Health Checking Protocol trên port chỉ định. | Ứng dụng triển khai chuẩn gRPC health service. | Cần bật health service; probe native có giới hạn cấu hình, ví dụ port phải là số và không hỗ trợ TLS/auth tùy chỉnh như client đầy đủ. |

Ví dụ HTTP probe:

```yaml
readinessProbe:
  httpGet:
    path: /readyz
    port: http
    scheme: HTTP
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 2
  successThreshold: 2
```

HTTP probe gửi request đến địa chỉ Pod/container trên node, không gọi qua ClusterIP của Service. Vì vậy, probe không kiểm tra toàn bộ đường đi từ client qua DNS, Ingress, load balancer và Service. Nếu cần kiểm thử đường truy cập end-to-end, hãy dùng synthetic monitoring hoặc kiểm thử bên ngoài riêng biệt.

Ví dụ TCP probe:

```yaml
livenessProbe:
  tcpSocket:
    port: 5432
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

Probe này chỉ xác nhận có thể mở kết nối TCP đến port `5432`. Database có thể accept TCP nhưng chưa hoàn tất recovery hoặc chưa có khả năng xử lý truy vấn. Với database, nên dùng health check chuyên biệt hoặc readiness endpoint phản ánh trạng thái phục vụ thực tế.

Ví dụ exec probe:

```yaml
readinessProbe:
  exec:
    command:
      - /app/bin/healthcheck
      - --mode=ready
  periodSeconds: 10
  timeoutSeconds: 3
  failureThreshold: 2
```

Binary `/app/bin/healthcheck` phải có trong image, chạy nhanh và trả exit code rõ ràng. Tránh dùng shell script gọi nhiều dịch vụ hoặc in cấu hình chứa credential ra stdout/stderr.

## Thiết kế endpoint health có ý nghĩa

Với HTTP service, có thể tách endpoint theo mục đích:

- `/startupz`: trả thành công khi quá trình khởi tạo bắt buộc đã hoàn tất.
- `/livez`: trả thành công khi tiến trình còn có thể tiếp tục hoạt động; không kiểm tra mọi dịch vụ bên ngoài.
- `/readyz`: trả thành công khi instance có thể nhận loại request mà Service đang phân phối.

Không bắt buộc phải dùng đúng tên này; điều quan trọng là mỗi endpoint có ngữ nghĩa nhất quán. Endpoint liveness không nên chờ database hoặc một API bên ngoài nếu ứng dụng có thể tự phục hồi khi dependency trở lại. Endpoint readiness có thể xét dependency thiết yếu, nhưng cần tránh làm toàn bộ replica đồng loạt unready do một dependency chung bị chập chờn nếu ứng dụng vẫn có thể phục vụ một phần chức năng.

Health handler nên:

- Trả kết quả nhanh, ổn định và có giới hạn thời gian.
- Không thực hiện truy vấn ghi hoặc thay đổi trạng thái dữ liệu.
- Không log token, connection string hoặc thông tin xác thực.
- Không phụ thuộc vào một đường xử lý nặng có thể bị nghẽn giống request nghiệp vụ.
- Phân biệt trạng thái process, khả năng phục vụ và trạng thái dependency.
- Có thể trả lỗi phù hợp khi instance đang drain hoặc chưa hoàn tất bootstrap.

Nếu dùng cùng một endpoint cho liveness và readiness, hãy xác định rõ việc endpoint thất bại có thực sự nên restart container hay chỉ nên ngừng nhận traffic. Tách endpoint thường giúp thể hiện chính sách rõ hơn.

## Ví dụ cấu hình đủ startup, liveness và readiness

Ví dụ dưới đây minh họa API khởi động chậm, sau đó cần liveness tương đối nhạy và readiness yêu cầu hai lần thành công liên tiếp trước khi nhận traffic:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: api
          image: registry.example.com/catalog/api:v2.1.0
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
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 2
```

Giải thích các lựa chọn:

- Startup probe có ngân sách xấp xỉ 180 giây để chịu được khởi động chậm; liveness và readiness chưa chạy cho đến khi startup thành công.
- Liveness kiểm tra mỗi 10 giây, timeout 2 giây và cần ba lần lỗi liên tiếp trước khi kết thúc container.
- Readiness kiểm tra mỗi 5 giây, timeout 2 giây; hai lần thành công liên tiếp mới đưa Pod trở lại trạng thái sẵn sàng sau một lần thất bại.
- Pod có 30 giây để kết thúc graceful khi bị dừng. Ứng dụng cần nhận tín hiệu kết thúc, ngừng nhận công việc mới và đóng kết nối trong khoảng thời gian này.

Đây là cấu hình minh họa, không phải bộ giá trị mặc định nên sao chép cho mọi ứng dụng. Cần thay endpoint, thời gian và ngưỡng dựa trên phép đo của workload. Nếu startup thực tế có thể vượt 180 giây, hãy tăng ngân sách hoặc tối ưu quá trình khởi động; nếu thường hoàn tất trong vài giây, không cần giữ ngưỡng lớn như ví dụ.

## Chọn tham số theo loại workload

### HTTP API stateless

API stateless thường khởi động nhanh. Startup probe có thể không cần nếu thời gian khởi động ổn định và ngắn; tuy nhiên vẫn nên dùng nếu có tải model, warm cache hoặc bước khởi tạo kéo dài. Readiness nên kiểm tra instance có thể nhận request. Liveness nên phát hiện event loop hoặc worker thread bị kẹt mà không phụ thuộc vào mọi API bên ngoài.

Chu kỳ readiness 3–5 giây có thể phù hợp với dịch vụ cần loại backend nhanh; liveness 10–15 giây với vài lần thất bại liên tiếp thường ít nhạy hơn. Các con số chỉ là điểm bắt đầu để thử nghiệm, cần căn cứ mục tiêu thời gian và tải thực tế.

### Worker xử lý hàng đợi

Worker có thể không mở port HTTP. Có thể dùng exec probe hoặc gRPC health service. Readiness nên phản ánh worker có thể nhận thêm job hay không, ví dụ đang drain, hết quota nội bộ hoặc mất kết nối broker. Liveness nên kiểm tra vòng lặp xử lý còn tiến triển, tránh kiểm tra một job cụ thể có thể chạy lâu.

Nếu job có thời gian xử lý dài, không nên để probe timeout theo thời lượng job. Health check cần đo trạng thái worker, heartbeat hoặc tiến trình event loop; job có timeout và retry policy riêng.

### Database và stateful workload

Database có thể mất nhiều thời gian để recovery log, replay WAL hoặc đồng bộ replica. Startup probe nên có ngân sách phù hợp với dữ liệu lớn nhất dự kiến. Readiness chỉ thành công khi instance có thể phục vụ vai trò của nó, chẳng hạn primary nhận ghi hoặc replica đã đồng bộ đủ mức cho truy vấn đọc.

Liveness không nên thất bại chỉ vì replication lag hoặc mất kết nối tạm thời đến một peer nếu tiến trình database vẫn có thể phục hồi. Restart database trong lúc storage chậm có thể kéo dài recovery và tăng tải I/O. Dùng health check của database hoặc operator để phân biệt process health, member health và khả năng nhận truy vấn.

## Tránh false positive và vòng lặp restart

False positive xảy ra khi probe báo lỗi dù ứng dụng chưa ở trạng thái cần restart hoặc loại khỏi traffic. Một số nguyên nhân:

- Timeout quá ngắn so với độ trễ khi CPU bị throttling hoặc runtime pause.
- Handler health truy vấn database hoặc dịch vụ bên ngoài đang chập chờn.
- Probe chạy một lệnh nặng, phụ thuộc binary không có trong image hoặc bị giới hạn quyền.
- `failureThreshold` quá thấp, khiến một lỗi thoáng qua bị coi là sự cố kéo dài.
- Nhiều Pod cùng kiểm tra một dependency theo chu kỳ ngắn, làm dependency chịu thêm tải.
- Readiness phản ánh quá nhiều dependency tùy chọn, khiến toàn bộ backend bị loại khi chỉ một chức năng phụ bị lỗi.

Nếu liveness quá nhạy, container có thể restart liên tục và xuất hiện `CrashLoopBackOff`. Khi đó, đừng chỉ tăng `failureThreshold` một cách máy móc. Hãy xem log, event, CPU/memory, thời gian khởi động và nguyên nhân endpoint health thất bại. Nếu ứng dụng thực sự deadlock, tăng ngưỡng chỉ kéo dài thời gian phục hồi.

Đối với sự cố dependency chung, readiness có thể loại một phần hoặc toàn bộ Pod tùy khả năng phục vụ của ứng dụng. Liveness nên tiếp tục phản ánh sức khỏe nội bộ. Kết hợp timeout, circuit breaker, retry có giới hạn và backoff ở tầng ứng dụng để tránh tạo bão request khi dependency trở lại.

## Kết hợp probe với shutdown và rollout

Khi Pod bị xóa hoặc thay thế trong rollout, Kubernetes gửi tín hiệu kết thúc đến container và thực hiện quy trình shutdown. Ứng dụng cần ngừng nhận request mới, xử lý hoặc từ chối công việc mới, hoàn tất request đang mở và đóng kết nối trước khi hết `terminationGracePeriodSeconds`.

Readiness có thể được chuyển sang thất bại khi ứng dụng bắt đầu drain để endpoint ngừng nhận traffic mới. `preStop` hook có thể hỗ trợ trình tự drain, nhưng thời gian hook chạy cũng nằm trong khoảng termination grace. Không nên đặt hook ngủ một khoảng dài mà không tính vào ngân sách kết thúc.

Probe không thay thế `PodDisruptionBudget` hoặc chiến lược rollout. PDB giới hạn một số gián đoạn tự nguyện; readiness phản ánh khả năng phục vụ của từng Pod; `maxUnavailable` và `maxSurge` kiểm soát rollout của Deployment. Cần phối hợp chúng để tránh cập nhật quá nhiều replica cùng lúc.

## Chẩn đoán probe thất bại

Khi Pod không Ready hoặc container bị restart, bắt đầu bằng trạng thái và sự kiện:

```bash
# Xem trạng thái restart và readiness của Pod
kubectl get pods -n production -o wide

# Xem probe, condition và event chi tiết
kubectl describe pod <pod-name> -n production

# Xem log container hiện tại
kubectl logs <pod-name> -n production

# Xem log lần chạy trước nếu container đã restart
kubectl logs <pod-name> -n production --previous

# Xem sự kiện gần đây trong namespace
kubectl get events -n production --sort-by=.metadata.creationTimestamp
```

Đọc event để phân biệt `Startup probe failed`, `Readiness probe failed` và `Liveness probe failed`. Sau đó xác minh:

1. Endpoint hoặc lệnh probe có tồn tại trong image và đúng port/path không?
2. Ứng dụng có bind vào địa chỉ/port mà kubelet có thể truy cập không?
3. Timeout có ngắn hơn độ trễ bình thường hoặc thời gian pause không?
4. Probe có phụ thuộc database, DNS hoặc API bên ngoài không?
5. Startup budget có đủ cho dữ liệu và tải khởi động thực tế không?
6. Container có bị OOMKilled, CPU throttling hoặc thiếu tài nguyên không?
7. Ứng dụng có xử lý graceful shutdown trong termination grace không?

Nếu cần kiểm tra cấu hình probe mà không xuất các giá trị Secret, có thể lấy riêng phần liveness/readiness/startup từ Pod spec qua công cụ đã được phê duyệt. Tránh chia sẻ toàn bộ YAML Pod nếu manifest có literal credential hoặc thông tin nhạy cảm.

Khi probe HTTP thất bại, kiểm tra log ứng dụng và trạng thái endpoint từ bên trong container hoặc bằng công cụ debug được phê duyệt. Nhớ rằng probe chạy từ kubelet đến Pod, còn truy cập từ client đi qua Service/Ingress; hai đường này có thể có kết quả khác nhau.

## Quy trình tinh chỉnh probe trong production

Không nên chọn tham số chỉ dựa trên ví dụ. Có thể tinh chỉnh theo quy trình sau:

1. **Định nghĩa ngữ nghĩa:** xác định rõ điều kiện startup hoàn tất, instance sống và instance nhận traffic.
2. **Đo baseline:** thu thập thời gian khởi động, latency health endpoint, thời gian pause, CPU throttling và các lỗi tạm thời.
3. **Đặt ngân sách phát hiện:** xác định thời gian tối đa chấp nhận để readiness loại Pod hoặc liveness phát hiện deadlock.
4. **Chọn chu kỳ và timeout:** dùng số đo bình thường và tải cao, có biên dự phòng.
5. **Chọn failure/success threshold:** quyết định mức chịu lỗi ngắn và mức ổn định cần có trước khi đưa Pod trở lại traffic.
6. **Thử tình huống lỗi:** mô phỏng startup chậm, endpoint treo, dependency mất kết nối, CPU throttling và shutdown.
7. **Theo dõi sau triển khai:** quan sát probe failure, restart count, thời gian Ready, rollout duration và tỷ lệ request lỗi.
8. **Điều chỉnh có kiểm soát:** thay đổi từng nhóm tham số và so sánh kết quả trước/sau.

Các chỉ số hữu ích gồm số lần probe thất bại theo loại, restart count, thời gian từ Pod creation đến Ready, thời gian phục hồi sau restart, p95/p99 của health handler và tỷ lệ endpoint không Ready. Cần tránh đưa dữ liệu nhạy cảm vào metric label hoặc log khi theo dõi probe.

## Ghi nhớ

Startup probe bảo vệ giai đoạn khởi động; readiness probe quyết định Pod có nhận traffic mới hay không; liveness probe phát hiện tiến trình cần được khởi động lại. `periodSeconds` quyết định tần suất kiểm tra, `timeoutSeconds` giới hạn thời gian một lần kiểm tra, còn `failureThreshold` và `successThreshold` xác định số kết quả liên tiếp cần có trước khi đổi trạng thái.

Hãy dùng startup probe cho ứng dụng khởi động chậm, giữ liveness tập trung vào tình trạng nội bộ có thể khắc phục bằng restart và thiết kế readiness theo khả năng phục vụ thực tế. Chọn chu kỳ, timeout và ngưỡng dựa trên số đo cùng mục tiêu phục hồi; kiểm tra false positive, dependency, shutdown và rollout trước khi áp dụng rộng.
