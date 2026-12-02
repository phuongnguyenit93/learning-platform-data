# Phân biệt tiến trình đang chạy với ứng dụng sẵn sàng phục vụ

Một container có thể đang chạy nhưng ứng dụng bên trong vẫn chưa thể xử lý yêu cầu. Tiến trình có thể còn sống trong khi đang nạp dữ liệu, khởi tạo kết nối, chạy migration, bị treo ở một thao tác I/O hoặc mất khả năng phục vụ do cạn tài nguyên. Nếu chỉ kiểm tra container có tồn tại hay không, hệ thống có thể gửi lưu lượng đến một bản sao chưa sẵn sàng hoặc giữ một tiến trình đã kẹt quá lâu.

Kubernetes phân biệt trạng thái thực thi của container với trạng thái sẵn sàng của workload thông qua các **health probes**. Ba loại probe chính là `startupProbe`, `readinessProbe` và `livenessProbe`. Chúng trả lời ba câu hỏi khác nhau: ứng dụng đã khởi động xong chưa, hiện có thể nhận lưu lượng chưa, và tiến trình có cần được khởi động lại hay không.

Trong module **DevOps Orchestration Fundamentals**, người học cần hiểu vòng đời workload, tự phục hồi và cách cluster duy trì trạng thái mong muốn. Bài học này tập trung vào việc phân biệt một tiến trình đang chạy với một ứng dụng sẵn sàng phục vụ, lựa chọn probe đúng mục tiêu và hiểu tác động của probe đến routing, restart và rollout.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt Pod phase `Running`, trạng thái container đang chạy và condition `Ready`.
- Giải thích mục đích riêng của startup, readiness và liveness probe.
- Chọn kiểu kiểm tra HTTP, TCP, exec hoặc gRPC phù hợp với ứng dụng.
- Cấu hình thời gian chờ, chu kỳ, ngưỡng thành công/thất bại để tránh restart hoặc loại endpoint sai.
- Mô tả ảnh hưởng của readiness đến Service, EndpointSlice và rollout.
- Chẩn đoán Pod chưa Ready, container restart liên tục hoặc startup kéo dài bằng trạng thái, Events và log.

## 1. Tiến trình còn sống chưa có nghĩa ứng dụng khỏe

Ở mức hệ điều hành, một tiến trình có thể tồn tại và chưa thoát. Ở mức container, runtime có thể báo container đang chạy. Nhưng điều đó chỉ xác nhận tiến trình khởi chạy được, không chứng minh nó có thể phục vụ đúng chức năng.

Ví dụ, một dịch vụ web có thể ở trạng thái container `Running` nhưng:

- Đang nạp cache hoặc dữ liệu lớn vào bộ nhớ.
- Chưa kết nối được database hoặc message broker bắt buộc.
- Đã mở cổng nhưng worker pool chưa sẵn sàng.
- Bị deadlock hoặc kẹt khi xử lý một tác vụ nội bộ.
- Đang dừng để hoàn tất request đang xử lý.

Nếu Service chuyển request đến Pod đó quá sớm, client có thể nhận lỗi dù Pod vẫn `Running`. Ngược lại, nếu một tiến trình thực sự bị treo nhưng container vẫn còn tồn tại, hệ thống cần phát hiện và khởi động lại để khôi phục.

Vì vậy, cần phân biệt ba lớp trạng thái:

1. **Process/container state:** tiến trình đã được tạo, đang chạy, đã thoát hay đang được restart.
2. **Pod phase:** trạng thái tổng quát của Pod như `Pending`, `Running`, `Succeeded` hoặc `Failed`.
3. **Pod conditions và container readiness:** Pod hoặc container có đáp ứng điều kiện để được xem là sẵn sàng hay không.

Pod phase `Running` thường chỉ cho biết Pod đã được gán node và các container đã được tạo; nó không đồng nghĩa Pod Ready. Cột `READY` trong `kubectl get pods` phản ánh số container đã sẵn sàng trên tổng số container, còn condition `Ready` của Pod còn có thể phụ thuộc readiness gates.

## 2. Ba probe trả lời ba câu hỏi khác nhau

| Probe | Câu hỏi | Khi thất bại | Tác động chính |
|---|---|---|---|
| `startupProbe` | Ứng dụng đã hoàn tất giai đoạn khởi động chưa? | Kubelet kết thúc container sau khi vượt ngưỡng thất bại | Container được restart theo restart policy của Pod |
| `readinessProbe` | Ứng dụng hiện có thể nhận lưu lượng không? | Container không được xem là Ready | Pod không đủ điều kiện nhận lưu lượng Service thông thường |
| `livenessProbe` | Tiến trình còn hoạt động theo cách có thể phục hồi tại chỗ không? | Kubelet kết thúc container sau khi vượt ngưỡng thất bại | Container được restart theo restart policy của Pod |

```mermaid
flowchart TD
    A[Container bat dau] --> B{Co startupProbe?}
    B -->|Co| C[Chay startup probe]
    C --> D{Startup thanh cong?}
    D -->|Chua, chua vuot nguong| C
    D -->|Vuot nguong that bai| E[Kubelet restart container]
    D -->|Co| F[Bat dau readiness va liveness]
    B -->|Khong| F
    F --> G[Readiness: du dieu kien nhan traffic?]
    F --> H[Liveness: tien trinh con phuc hoi duoc?]
    G -->|That bai| I[Pod/container chua Ready]
    G -->|Thanh cong| J[Pod co the Ready neu cac dieu kien khac deu dat]
    H -->|That bai vuot nguong| E
    H -->|Thanh cong| K[Tiep tuc chay]
```

Khi khai báo `startupProbe`, kubelet chưa chạy readiness và liveness probe cho container đó cho đến khi startup probe thành công. Cơ chế này bảo vệ ứng dụng khởi động chậm khỏi bị liveness probe kết luận nhầm là đã treo.

## 3. Startup probe: xác nhận ứng dụng đã khởi động xong

Một số ứng dụng cần thời gian khởi động dài và biến động theo lượng dữ liệu hoặc môi trường. Nếu liveness probe bắt đầu kiểm tra quá sớm, nó có thể thất bại nhiều lần rồi restart container trước khi ứng dụng có cơ hội hoàn tất startup.

`startupProbe` giải quyết trường hợp này. Kubelet chỉ bắt đầu kiểm tra readiness và liveness sau khi startup probe thành công. Nếu startup probe thất bại liên tiếp đến `failureThreshold`, kubelet kết thúc container và áp dụng restart policy của Pod.

Ví dụ:

```yaml
startupProbe:
  httpGet:
    path: /startupz
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 30
```

Với `periodSeconds: 5` và `failureThreshold: 30`, ứng dụng có khoảng thời gian kiểm tra xấp xỉ 150 giây trước khi startup probe vượt ngưỡng thất bại, tùy thời điểm probe bắt đầu và thời gian mỗi lần kiểm tra. Đây là ngân sách khởi động, không phải cam kết ứng dụng sẽ sẵn sàng đúng 150 giây.

Startup probe nên kiểm tra một điều kiện thể hiện quá trình khởi động đã hoàn tất, ví dụ runtime đã nạp cấu hình, hoàn thành bước khôi phục nội bộ và có thể bắt đầu nhận các kiểm tra readiness. Không nên dùng endpoint luôn trả thành công ngay khi web server vừa mở cổng nếu ứng dụng còn nhiều bước khởi tạo bắt buộc phía sau.

Nếu ứng dụng có thời gian khởi động ổn định và ngắn, startup probe có thể không cần thiết. Với ứng dụng khởi động lâu, nó giúp tránh phải đặt `initialDelaySeconds` rất lớn cho liveness và readiness.

## 4. Readiness probe: xác nhận khả năng nhận lưu lượng

`readinessProbe` xác định container có sẵn sàng phục vụ tại thời điểm hiện tại hay không. Nếu readiness thất bại, container vẫn tiếp tục chạy; kubelet đánh dấu container chưa Ready và Pod có thể chuyển condition `Ready` thành false.

Với Service chọn Pod qua selector, EndpointSlice controller phản ánh trạng thái endpoint. Endpoint không Ready thông thường không được chọn cho lưu lượng Service mới. Khi readiness thành công trở lại, endpoint có thể tham gia phục vụ lần nữa.

Readiness phù hợp để kiểm tra:

- Ứng dụng đã nạp xong cấu hình và dữ liệu bắt buộc.
- Worker pool hoặc thành phần xử lý request đã sẵn sàng.
- Ứng dụng còn khả năng nhận request theo điều kiện phục vụ đã định nghĩa.
- Một dependency bắt buộc đang ở trạng thái mà ứng dụng có thể tiếp tục phục vụ an toàn, nếu kiến trúc yêu cầu điều đó.

Ví dụ:

```yaml
readinessProbe:
  httpGet:
    path: /readyz
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
  successThreshold: 1
```

Không nên đưa mọi dependency bên ngoài vào readiness một cách máy móc. Nếu database dùng chung gặp sự cố ngắn hạn và tất cả Pod đồng loạt báo NotReady, Service có thể không còn endpoint nào. Trong một số hệ thống, ứng dụng vẫn có thể phục vụ request đọc cache hoặc trả lỗi có kiểm soát khi database tạm thời không truy cập được. Readiness cần phản ánh khả năng phục vụ thực tế và chính sách của ứng dụng, không chỉ trạng thái của mọi dịch vụ phụ thuộc.

Readiness cũng không phải công cụ cân bằng tải theo tải hiện tại. Nó trả lời có đủ điều kiện nhận traffic hay không, không đánh giá Pod nào ít tải nhất. Việc phân phối request vẫn do Service dataplane hoặc proxy/gateway thực hiện.

## 5. Liveness probe: phát hiện tiến trình cần khởi động lại

`livenessProbe` giúp kubelet phát hiện tình huống tiến trình còn tồn tại nhưng không còn hoạt động đúng và khó tự phục hồi. Khi liveness thất bại liên tiếp đến `failureThreshold`, kubelet kết thúc container; container runtime khởi chạy lại theo `restartPolicy` của Pod.

Liveness phù hợp để phát hiện các lỗi như:

- Deadlock khiến event loop hoặc worker chính ngừng tiến triển.
- Tiến trình bị kẹt ở trạng thái nội bộ không thể tự phục hồi.
- Một thành phần cốt lõi của ứng dụng ngừng hoạt động và restart là cách phục hồi đã được thiết kế.

Ví dụ:

```yaml
livenessProbe:
  httpGet:
    path: /healthz
    port: http
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

Liveness cần kiểm tra sức khỏe nội bộ của tiến trình và trả lời nhanh. Nếu endpoint liveness kiểm tra database, cache hoặc API bên ngoài, sự cố dependency có thể làm tất cả container bị restart cùng lúc. Điều này tạo thêm kết nối, tải khởi động và áp lực lên dependency vốn đang lỗi, dẫn đến vòng lặp phục hồi xấu hơn.

Không dùng liveness để kiểm tra xem Pod có nên nhận traffic hay không. Nếu ứng dụng còn chạy nhưng tạm thời quá tải hoặc chưa sẵn sàng, readiness là tín hiệu phù hợp hơn. Restart container là hành động mạnh, có thể làm mất trạng thái trong bộ nhớ và làm gián đoạn request đang xử lý.

## 6. Các kiểu probe và cách chọn

Kubernetes hỗ trợ một số cách thực hiện probe:

| Kiểu | Cách kiểm tra | Khi phù hợp | Giới hạn |
|---|---|---|---|
| HTTP GET | Gửi HTTP request đến path và port; mã phản hồi 200–399 được xem là thành công | Web/API có health endpoint riêng | Endpoint cần phản ánh đúng điều kiện; không nên trả thành công chỉ vì socket mở |
| TCP socket | Thử mở kết nối TCP đến port | Dịch vụ TCP không có HTTP health endpoint | Chỉ chứng minh có thể thiết lập kết nối, không chứng minh xử lý nghiệp vụ đúng |
| Exec | Chạy lệnh trong container; exit code 0 là thành công | Ứng dụng có lệnh kiểm tra cục bộ phù hợp | Tạo tiến trình phụ, tốn tài nguyên và phụ thuộc công cụ trong image |
| gRPC | Gọi gRPC Health Checking Protocol trên port được khai báo | Dịch vụ gRPC triển khai health service chuẩn | Cần server hỗ trợ protocol; probe tích hợp không cung cấp TLS hoặc authentication tùy biến |

### HTTP probe

HTTP probe thường phù hợp với web application. Nên cung cấp endpoint riêng cho startup, readiness và liveness nếu chúng đại diện cho các điều kiện khác nhau. Endpoint cần trả kết quả nhanh, có timeout và tránh thực hiện truy vấn nặng mỗi lần được gọi.

### TCP probe

TCP probe hữu ích với database hoặc dịch vụ không có HTTP health endpoint. Tuy nhiên, cổng mở chỉ chứng minh tiến trình đang listen; nó không xác nhận ứng dụng đã nạp schema, xử lý query hoặc có đủ tài nguyên.

### Exec probe

Exec probe chạy command bên trong container. Lệnh cần có sẵn trong image và trả exit code chính xác. Tránh dùng script nặng, truy vấn mạng phức tạp hoặc tạo nhiều tiến trình con ở chu kỳ ngắn.

### gRPC probe

Với gRPC, ứng dụng có thể triển khai health checking service theo protocol. Probe có thể chỉ định service name để phân biệt sức khỏe của các service logic. Cần kiểm tra tương thích phiên bản Kubernetes và implementation của ứng dụng.

## 7. Các tham số thời gian và ngưỡng

Probe có một số tham số ảnh hưởng trực tiếp đến tốc độ phát hiện và khả năng tránh false positive.

| Tham số | Ý nghĩa | Lưu ý |
|---|---|---|
| `initialDelaySeconds` | Thời gian chờ trước khi bắt đầu probe | Nếu có startup probe, readiness/liveness chỉ bắt đầu sau khi startup thành công |
| `periodSeconds` | Khoảng cách giữa các lần probe | Chu kỳ quá ngắn có thể tạo tải kiểm tra không cần thiết |
| `timeoutSeconds` | Thời gian tối đa cho một lần kiểm tra | Nên đủ cho độ trễ bình thường nhưng không quá dài |
| `failureThreshold` | Số lần thất bại liên tiếp để coi probe thất bại | Giá trị lớn tăng khả năng chịu dao động nhưng làm chậm phát hiện |
| `successThreshold` | Số lần thành công liên tiếp để coi probe thành công trở lại | Với startup và liveness phải là 1; readiness có thể lớn hơn 1 |
| `terminationGracePeriodSeconds` | Thời gian cho container kết thúc sau khi bị kubelet yêu cầu dừng, nếu được cấu hình cho probe hỗ trợ | Có thể điều chỉnh hành vi dừng khi liveness/startup thất bại; cần kiểm tra phiên bản cluster |

Các giá trị mặc định phổ biến gồm `periodSeconds: 10`, `timeoutSeconds: 1`, `failureThreshold: 3`, `successThreshold: 1` và `initialDelaySeconds: 0`. Không nên sao chép mặc định mà không xem xét thời gian phản hồi và hành vi thực tế của ứng dụng.

Một ước lượng đơn giản cho thời gian phát hiện lỗi là khoảng `periodSeconds × failureThreshold`, cộng thêm thời gian kiểm tra và độ trễ lập lịch probe. Đây chỉ là ước lượng vận hành; thời điểm bắt đầu, thời gian timeout, jitter và trạng thái container có thể làm kết quả thực tế khác đi.

Ví dụ, readiness probe chạy mỗi 5 giây và có `failureThreshold: 3` thường cần một vài chu kỳ thất bại trước khi đánh dấu container NotReady. Nếu đặt period 1 giây và threshold 1, một lần chậm ngắn có thể loại Pod khỏi Service. Nếu đặt period 60 giây, sự cố kéo dài có thể được phát hiện quá muộn.

## 8. Kết hợp ba probe trong một Deployment

Một cấu hình thực tế thường dùng startup probe để bảo vệ giai đoạn khởi động, readiness probe để điều khiển việc nhận lưu lượng và liveness probe để phát hiện tình trạng cần restart.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
spec:
  replicas: 3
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
        - name: catalog
          image: registry.example.com/shop/catalog:2.4.1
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
            failureThreshold: 3
            successThreshold: 1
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
              cpu: "1"
              memory: 512Mi
```

Trong ví dụ:

1. Kubelet kiểm tra `/startupz` mỗi 5 giây. Với ngưỡng 30 lần thất bại, ứng dụng có khoảng 150 giây để hoàn tất khởi động theo ngân sách probe.
2. Khi startup thành công, readiness và liveness mới bắt đầu.
3. `/readyz` quyết định container có đủ điều kiện nhận lưu lượng hay không. Nếu thất bại, container vẫn chạy nhưng không Ready.
4. `/healthz` phát hiện tình trạng tiến trình cần restart. Nếu thất bại liên tiếp đủ ngưỡng, kubelet kết thúc container và runtime khởi chạy lại.

Các endpoint trong ví dụ cần được triển khai trong ứng dụng với semantics tương ứng. Không nên dùng chung một endpoint chỉ trả HTTP 200 cho cả ba probe nếu chúng cần phát hiện ba điều kiện khác nhau.

## 9. Readiness, Service và rollout liên kết như thế nào?

Readiness không chỉ là thông tin hiển thị. Nó ảnh hưởng trực tiếp đến tập endpoint mà Service có thể dùng.

```mermaid
sequenceDiagram
    participant K as Kubelet
    participant P as Pod
    participant E as EndpointSlice controller
    participant D as Service dataplane
    K->>P: Readiness probe
    P-->>K: Thanh cong / that bai
    K->>P: Cap nhat container Ready condition
    P-->>E: Pod status thay doi qua API
    E->>D: Cap nhat endpoint conditions
    D->>D: Chon endpoint Ready cho ket noi moi
```

Trong rolling update, Deployment controller có thể tạo Pod mới nhưng không nên giảm Pod cũ quá sớm nếu Pod mới chưa Ready. Readiness probe cung cấp tín hiệu để Deployment đánh giá tiến độ rollout. Khi Pod mới Ready, endpoint mới tham gia phục vụ; Pod cũ sau đó được scale down theo chiến lược cập nhật.

Nếu readiness probe quá lỏng, Pod lỗi có thể được đưa vào Service và làm tăng lỗi request. Nếu quá nghiêm ngặt, Pod khỏe có thể bị loại khỏi Service và rollout có thể không tiến triển. Cần kiểm thử endpoint readiness trong các tình huống startup, tải cao, dependency chập chờn và graceful shutdown.

## 10. Thiết kế endpoint health check tốt

Health endpoint nên có semantics rõ ràng, thời gian phản hồi ngắn và ít tác động đến hệ thống.

**Startup endpoint** trả thành công khi ứng dụng hoàn tất các bước khởi tạo bắt buộc. Nó không nhất thiết phải chứng minh mọi dependency tùy chọn đều sẵn sàng.

**Readiness endpoint** trả thành công khi instance có thể nhận request theo hợp đồng phục vụ. Nếu ứng dụng có thể phục vụ một phần chức năng khi dependency phụ bị lỗi, readiness không nên loại toàn bộ Pod chỉ vì dependency đó.

**Liveness endpoint** nên phản ánh tình trạng nội bộ mà restart có thể khắc phục, chẳng hạn event loop còn tiến triển hoặc worker chính không bị deadlock. Không nên để liveness phụ thuộc vào database hoặc dịch vụ mạng bên ngoài.

Một số nguyên tắc:

- Dùng endpoint riêng, dễ hiểu và có tài liệu semantics.
- Không thực hiện truy vấn database nặng hoặc gọi nhiều API ngoài trong mỗi lần probe.
- Đặt timeout lớn hơn độ trễ bình thường nhưng đủ nhỏ để phát hiện kẹt.
- Cân nhắc tải tổng do hàng trăm Pod cùng probe tạo ra.
- Trả lỗi có ý nghĩa và ghi log phía ứng dụng khi điều kiện sức khỏe thay đổi.
- Không đưa thông tin bí mật hoặc chi tiết nội bộ nhạy cảm vào response health endpoint.
- Không dùng probe để thay thế monitoring, alerting, tracing hoặc synthetic tests từ bên ngoài.

Health probe trả lời câu hỏi cục bộ theo góc nhìn kubelet. Monitoring và synthetic test cần kiểm tra trải nghiệm người dùng, luồng request qua gateway, DNS, dependency và các hành vi nghiệp vụ.

## 11. Graceful shutdown và probe khi Pod kết thúc

Khi Deployment thay thế Pod hoặc node drain, Pod đi vào quá trình termination. Kubernetes cập nhật trạng thái endpoint để lưu lượng mới ngừng được gửi đến Pod đang kết thúc theo cơ chế và thời điểm cập nhật của cluster. Container nhận tín hiệu dừng, thường là `SIGTERM`, và có một khoảng thời gian grace để hoàn tất công việc trước khi bị buộc dừng.

Ứng dụng nên:

1. Ngừng nhận request mới khi bắt đầu shutdown.
2. Hoàn tất hoặc hủy có kiểm soát các request đang xử lý.
3. Đóng kết nối và flush dữ liệu cần thiết.
4. Kết thúc trước khi hết `terminationGracePeriodSeconds`.

Readiness có thể được dùng để báo instance không còn nhận traffic trước khi tiến trình thoát. Tuy nhiên, không nên dựa vào một vòng probe duy nhất để bảo đảm toàn bộ mạng đã cập nhật tức thì; cần có graceful shutdown và thời gian drain phù hợp với gateway/load balancer.

Liveness probe không nên tiếp tục ép restart một container đang shutdown hợp lệ. Thiết kế lifecycle, probe và thời gian grace phải phối hợp để tránh kill tiến trình khi nó đang hoàn tất request hoặc ghi dữ liệu.

## 12. Chẩn đoán tình huống thường gặp

| Biểu hiện | Ý nghĩa có thể có | Hướng kiểm tra |
|---|---|---|
| Pod `Running` nhưng `0/1 Ready` | Container chạy nhưng readiness chưa đạt hoặc Pod readiness gate chưa đạt | `describe pod`, readiness probe, readiness gates và log |
| `Startup probe failed` | Ứng dụng chưa hoàn tất startup trong ngân sách hoặc endpoint startup lỗi | Thời gian khởi động, log, config và dependency bắt buộc |
| `Readiness probe failed` | Instance chưa đủ điều kiện nhận traffic | Endpoint/path/port, tải, dependency và semantics readiness |
| `Liveness probe failed` | Probe cho rằng container cần restart | Log, thread/event loop, timeout, CPU throttling và endpoint liveness |
| Container restart liên tục | Startup/liveness thất bại, ứng dụng thoát hoặc bị OOMKilled | Restart count, exit code, `--previous` logs và Events |
| Pod Ready nhưng request vẫn lỗi | Probe quá nông hoặc lỗi nằm ở luồng nghiệp vụ/gateway | Request logs, dependency, ingress/gateway và synthetic tests |
| Rollout đứng ở `Progressing` | Pod mới không Ready hoặc thời gian khởi động vượt dự kiến | Deployment conditions, ReplicaSet, Pod events và probe settings |
| Tất cả replica đồng loạt NotReady | Dependency dùng chung lỗi hoặc probe quá phụ thuộc dịch vụ ngoài | Readiness design, dependency health và endpoint list |

Các lệnh kiểm tra:

```bash
kubectl get pods -l app=catalog
kubectl describe pod <pod-name>
kubectl get pod <pod-name> -o yaml
kubectl logs <pod-name> -c catalog
kubectl logs <pod-name> -c catalog --previous
kubectl get events --sort-by=.lastTimestamp
kubectl rollout status deployment/catalog
kubectl get endpointslice -l kubernetes.io/service-name=catalog
```

`kubectl describe pod` thường hiển thị Events như `Unhealthy`, `Killing` hoặc lý do container restart. `--previous` hữu ích khi container hiện tại đã restart và log của lần chạy trước còn được runtime lưu. Hãy kiểm tra `lastState`, exit code, restart count và thời gian probe để phân biệt lỗi ứng dụng với probe cấu hình quá nhạy.

## 13. Những lỗi cấu hình probe thường gặp

**Dùng liveness để kiểm tra database.** Khi database mất kết nối, mọi Pod có thể bị restart đồng loạt. Hãy tách sức khỏe nội bộ khỏi khả năng phục vụ và xử lý dependency theo thiết kế ứng dụng.

**Không dùng startup probe cho ứng dụng khởi động lâu.** Liveness bắt đầu quá sớm có thể liên tục restart ứng dụng trước khi startup hoàn tất. Hãy dùng startup probe với ngân sách thời gian dựa trên số liệu thực tế.

**Readiness luôn trả thành công ngay khi mở port.** Pod có thể nhận traffic khi chưa nạp xong cấu hình hoặc chưa có worker. Endpoint readiness cần phản ánh khả năng xử lý request thật.

**Timeout quá ngắn.** Probe có thể thất bại do CPU throttling hoặc độ trễ ngắn, làm Pod bị loại hoặc restart không cần thiết. Đo p95/p99 thời gian phản hồi rồi đặt timeout có khoảng dự phòng.

**Probe quá nặng hoặc quá thường xuyên.** Một endpoint gọi database nhiều lần có thể tự tạo tải và làm hệ thống suy yếu khi đang có sự cố. Giữ phép kiểm tra nhỏ, cục bộ và nhanh.

**Dùng cùng một endpoint cho mọi mục đích.** Startup, readiness và liveness có ý nghĩa khác nhau. Nếu endpoint không phân biệt, Kubernetes không thể đưa ra quyết định đúng cho từng giai đoạn.

**Bỏ qua readiness gates hoặc sidecar.** Pod có thể chưa Ready dù container ứng dụng đã Ready vì còn container khác hoặc custom readiness condition chưa đạt. Cần xem toàn bộ Pod conditions và container statuses.

## 14. Nguyên tắc vận hành

- **Tách rõ ba câu hỏi:** startup xác nhận khởi động xong, readiness xác nhận có thể nhận traffic, liveness xác nhận có cần restart.
- **Dùng startup probe cho startup dài:** tránh liveness kết luận nhầm trong thời gian khởi động.
- **Readiness phản ánh khả năng phục vụ:** dùng tín hiệu này để điều khiển endpoint và tiến độ rollout.
- **Liveness chỉ kiểm tra lỗi có thể phục hồi bằng restart:** tránh phụ thuộc dịch vụ ngoài hoặc kiểm tra nghiệp vụ nặng.
- **Chọn timeout và threshold từ số liệu:** cân bằng giữa tốc độ phát hiện và false positive.
- **Phối hợp với Service và shutdown:** bảo đảm Pod chỉ nhận traffic khi sẵn sàng và dừng có kiểm soát.
- **Theo dõi trạng thái cùng log:** kiểm tra Pod conditions, container state, restart count, Events và EndpointSlice.
- **Dùng monitoring cho góc nhìn toàn hệ thống:** probe không thay thế quan sát request, latency, error rate và trải nghiệm người dùng.

Một tiến trình còn sống chỉ cho biết container chưa kết thúc. Ứng dụng sẵn sàng phục vụ cần vượt qua điều kiện readiness; ứng dụng khởi động chậm cần được bảo vệ bằng startup probe; và tiến trình bị kẹt chỉ nên bị restart khi liveness xác nhận lỗi thuộc loại có thể phục hồi bằng khởi động lại. Khi ba tín hiệu được thiết kế đúng mục tiêu, Kubernetes có thể điều phối endpoint, rollout và tự phục hồi mà không gây gián đoạn không cần thiết.
