# Kết hợp kiểm tra kỹ thuật với kiểm chứng chức năng nghiệp vụ

Một Pod ở trạng thái `Running` chưa chắc ứng dụng đang phục vụ tốt. Tiến trình có thể còn sống nhưng không nhận request; HTTP endpoint có thể trả `200` trong khi chức năng tạo đơn hàng bị lỗi; một request có thể đi qua gateway và tới API nhưng dữ liệu cuối cùng không được ghi đúng vào database.

Để đánh giá sức khỏe workload đầy đủ, cần kết hợp kiểm tra kỹ thuật với kiểm chứng chức năng nghiệp vụ. Kubernetes probes giúp kubelet biết khi nào container đã khởi động, có thể nhận traffic hoặc cần khởi động lại. Các kiểm tra nghiệp vụ và synthetic monitoring xác minh rằng một hành trình thực tế vẫn hoạt động đúng, chẳng hạn người dùng có thể đăng nhập, tạo đơn hàng thử nghiệm và đọc lại trạng thái đơn hàng.

Ba lớp kiểm tra trả lời ba câu hỏi khác nhau:

1. **Tiến trình có còn hoạt động đúng về mặt kỹ thuật không?** Đây là trọng tâm của liveness và startup probe.
2. **Workload có thể nhận và xử lý traffic tại thời điểm này không?** Đây là trọng tâm của readiness probe.
3. **Hành trình nghiệp vụ mà người dùng cần có thực sự hoàn tất và cho kết quả đúng không?** Đây là trọng tâm của functional checks, synthetic tests và monitoring end-to-end.

Không nên gộp mọi kiểm tra vào một endpoint health duy nhất. Nếu một phép kiểm tra nghiệp vụ chậm hoặc một dịch vụ phụ thuộc tạm thời lỗi, việc dùng kết quả đó làm liveness có thể khiến kubelet restart hàng loạt container đang hoạt động, làm sự cố lan rộng.

## 1. Các lớp kiểm tra sức khỏe

### 1.1. Process health

Process health kiểm tra tiến trình chính có còn chạy và có thể tiếp tục hoạt động không. Ví dụ, event loop của API server còn phản hồi, worker thread không bị deadlock và tiến trình không rơi vào trạng thái nội bộ không thể phục hồi.

Trong Kubernetes, liveness probe thường được dùng để phát hiện tình huống tiến trình vẫn tồn tại nhưng không còn hoạt động đúng cách. Khi liveness thất bại đủ số lần theo cấu hình, kubelet kết thúc container và khởi động lại theo `restartPolicy`.

Liveness nên kiểm tra trạng thái nội bộ mà ứng dụng có thể tự phục hồi bằng restart. Nó thường không nên phụ thuộc vào database, message broker hoặc API bên ngoài. Nếu database ngừng hoạt động, restart mọi API Pod không làm database khỏe lại và có thể khiến hệ thống chịu thêm tải khi các Pod đồng loạt khởi động.

### 1.2. Startup health

Startup health xác định ứng dụng đã hoàn tất giai đoạn khởi tạo chưa. Một ứng dụng có thể cần thời gian để đọc cấu hình, nạp model, chạy warm-up, khôi phục dữ liệu hoặc hoàn tất bước bootstrap.

Startup probe cho phép Kubernetes chờ ứng dụng khởi động trong khoảng thời gian có giới hạn. Khi startup probe chưa thành công, kubelet chưa thực hiện liveness và readiness probe theo cách thông thường. Nếu startup probe thất bại vượt ngưỡng, kubelet kết thúc container; container được khởi động lại theo restart policy.

Startup probe hữu ích khi thời gian khởi động biến động hoặc dài. Nó tránh việc liveness probe bắt đầu quá sớm và kết luận nhầm rằng ứng dụng bị treo trong khi ứng dụng vẫn đang khởi tạo hợp lệ.

### 1.3. Readiness health

Readiness health xác định workload có thể nhận traffic hay chưa. Ứng dụng có thể đang chạy nhưng chưa sẵn sàng vì chưa nạp xong cấu hình, chưa kết nối được tới phụ thuộc bắt buộc, chưa hoàn tất recovery hoặc đang drain trước khi dừng.

Khi readiness probe thất bại, container không nhất thiết bị restart. Pod được đánh dấu không sẵn sàng; endpoint tương ứng thường không được dùng để nhận traffic mới qua Service. Khi readiness thành công trở lại, Pod có thể được đưa vào tập endpoint phục vụ.

Readiness cần phản ánh khả năng phục vụ thực tế của workload. Nếu API không thể xử lý request nào khi connection pool database chưa khởi tạo, readiness có thể kiểm tra điều kiện đó. Nếu một tính năng phụ không ảnh hưởng tới request chính bị lỗi, không nhất thiết phải đánh dấu toàn bộ API NotReady.

### 1.4. Functional health

Functional health kiểm tra kết quả nghiệp vụ mà người dùng quan tâm. Ví dụ:

- Người dùng thử nghiệm có thể đăng nhập và nhận session hợp lệ.
- API tạo một đơn hàng thử nghiệm và trả mã đơn hàng.
- Trạng thái đơn hàng được ghi vào nguồn dữ liệu có thẩm quyền và đọc lại đúng.
- Worker nhận một message thử nghiệm, xử lý đúng và ghi nhận kết quả.
- Dịch vụ thanh toán giả lập hoàn tất luồng authorize/capture trong môi trường test.

Các kiểm tra này thường cần chạy qua nhiều thành phần: DNS, gateway, Service, API, database, queue và worker. Chúng có thể được thực hiện bởi synthetic monitor, CronJob, hệ thống kiểm thử liên tục hoặc một dịch vụ giám sát bên ngoài.

Không phải mọi functional check đều phù hợp để làm readiness probe. Một giao dịch nghiệp vụ đầy đủ có thể chậm, tốn tài nguyên hoặc tạo dữ liệu. Hãy tách các phép kiểm tra định kỳ bên ngoài khỏi probe chạy thường xuyên trên từng container, trừ khi có lý do rõ ràng để đưa một điều kiện nghiệp vụ nhỏ và thiết yếu vào readiness.

## 2. Phân biệt startup, readiness và liveness probe

| Probe | Câu hỏi | Khi thất bại | Có tự restart container không? |
| --- | --- | --- | --- |
| `startupProbe` | Ứng dụng đã khởi động hoàn tất chưa? | Kubelet coi startup thất bại khi vượt ngưỡng | Có, kubelet kết thúc container và xử lý theo restart policy |
| `readinessProbe` | Ứng dụng có thể nhận traffic không? | Pod/container không được xem là Ready; endpoint có thể bị loại khỏi traffic mới | Không |
| `livenessProbe` | Ứng dụng còn hoạt động đúng cách không? | Kubelet kết thúc container sau số lần thất bại đã cấu hình | Có |

Một container có thể đang `Running`, liveness thành công nhưng readiness thất bại. Điều này có nghĩa tiến trình còn hoạt động nhưng hiện chưa nên nhận traffic. Đây là trạng thái hợp lệ trong lúc warm-up, phụ thuộc bắt buộc tạm thời chưa sẵn sàng hoặc ứng dụng đang drain.

### 2.1. Quan hệ giữa các probe

Khi cấu hình startup probe, kubelet chờ startup probe thành công trước khi bắt đầu thực hiện liveness và readiness probe. Vì vậy, thời gian cho startup có thể được tính gần đúng bằng:

\[
T_{startup} \approx periodSeconds \times failureThreshold
\]

Đây là ước lượng để thiết kế ngưỡng; thời điểm thực tế còn phụ thuộc `initialDelaySeconds`, `timeoutSeconds`, lịch thực thi và thời gian handler phản hồi. Ví dụ, `periodSeconds: 5` và `failureThreshold: 30` cho khoảng chờ danh nghĩa tối đa xấp xỉ 150 giây trước khi startup bị xem là thất bại.

Khi startup probe không được cấu hình, readiness và liveness có thể bắt đầu theo `initialDelaySeconds` và các thông số riêng của chúng. Với ứng dụng khởi động lâu, startup probe thường dễ kiểm soát hơn việc đặt `initialDelaySeconds` rất lớn cho liveness.

### 2.2. Probe thành công không chứng minh toàn bộ hệ thống khỏe

Một HTTP liveness endpoint trả `200` chỉ chứng minh handler đó trả về mã thành công. Nó không tự chứng minh:

- DNS public đang phân giải đúng.
- Ingress/Gateway có route đúng tới Service.
- Database có thể ghi transaction mới.
- Queue có consumer đang xử lý message.
- Người dùng có thể hoàn tất toàn bộ hành trình nghiệp vụ.

Những điều kiện này cần kiểm tra ở lớp phù hợp, thông qua readiness nếu chúng là điều kiện thiết yếu để nhận traffic, hoặc thông qua functional monitoring nếu cần xác minh toàn bộ luồng.

## 3. Các kiểu probe handler

Kubernetes hỗ trợ một số kiểu kiểm tra cơ bản:

| Handler | Cách kiểm tra | Thành công khi |
| --- | --- | --- |
| `httpGet` | Gửi HTTP request tới địa chỉ và path trong container | HTTP status code thuộc khoảng `200` đến `399` |
| `tcpSocket` | Thử mở kết nối TCP tới port | Kết nối TCP được thiết lập |
| `exec` | Chạy lệnh bên trong container | Process kết thúc với exit code `0` |
| `grpc` | Gọi gRPC health checking protocol | Server trả trạng thái `SERVING` |

HTTP phù hợp với ứng dụng web có endpoint health riêng. TCP chỉ xác nhận port có thể kết nối; nó không chứng minh ứng dụng xử lý request đúng. Exec có thể kiểm tra một điều kiện cục bộ nhưng mỗi lần chạy tạo thêm process và tiêu thụ tài nguyên. gRPC phù hợp với ứng dụng triển khai chuẩn gRPC health checking protocol.

Ví dụ HTTP probe:

```yaml
readinessProbe:
  httpGet:
    path: /readyz
    port: 8080
    scheme: HTTP
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
  successThreshold: 1
```

Ví dụ TCP probe:

```yaml
livenessProbe:
  tcpSocket:
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

Ví dụ exec probe:

```yaml
readinessProbe:
  exec:
    command:
      - /app/bin/check-ready
  periodSeconds: 10
  timeoutSeconds: 3
  failureThreshold: 2
```

Ví dụ gRPC probe:

```yaml
livenessProbe:
  grpc:
    port: 50051
    service: liveness
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

Với gRPC probe tích hợp, ứng dụng cần triển khai health checking protocol tương ứng. Cấu hình probe gRPC có giới hạn riêng về cách xác thực và TLS; nếu endpoint health yêu cầu cơ chế bảo vệ đặc thù, hãy kiểm tra khả năng của phiên bản Kubernetes và chọn cách triển khai phù hợp.

## 4. Thiết kế endpoint health đúng mục đích

Một ứng dụng HTTP có thể cung cấp ba endpoint riêng:

| Endpoint ví dụ | Mục đích | Nội dung nên kiểm tra |
| --- | --- | --- |
| `/startupz` | Khởi tạo đã hoàn tất chưa? | Cấu hình đã parse, schema/version tương thích, cache/model cần thiết đã sẵn sàng |
| `/readyz` | Có thể nhận request không? | Listener sẵn sàng, connection pool thiết yếu hoạt động, trạng thái drain chưa bật |
| `/livez` | Tiến trình còn hoạt động đúng cách không? | Event loop/worker nội bộ không deadlock, trạng thái tiến trình có thể tự phục hồi |

Tên endpoint chỉ là quy ước của ứng dụng; Kubernetes không bắt buộc dùng các đường dẫn này. Điều quan trọng là mỗi endpoint có hợp đồng rõ ràng và không thực hiện thao tác nặng.

### 4.1. Liveness nên kiểm tra trạng thái cục bộ

Liveness nên nhanh, ổn định và tập trung vào lỗi mà restart có khả năng khắc phục. Ví dụ, ứng dụng có thể phát hiện event loop bị kẹt hoặc một worker thiết yếu không còn tiến triển.

Không nên kiểm tra toàn bộ database, queue, payment provider và API ngoài trong liveness. Nếu một phụ thuộc gặp sự cố, mọi Pod có thể đồng loạt liveness fail, bị restart và tạo thêm kết nối hoặc request retry tới chính hệ thống đang lỗi.

### 4.2. Readiness có thể xét phụ thuộc thiết yếu

Readiness có thể kiểm tra phụ thuộc nếu không có phụ thuộc đó thì workload không thể xử lý request một cách đúng đắn. Ví dụ, API chỉ nhận request tạo đơn hàng khi database chính đã kết nối và schema ở phiên bản tương thích.

Tuy nhiên, cần phân loại phụ thuộc:

- **Bắt buộc cho mọi request:** có thể ảnh hưởng readiness.
- **Chỉ cần cho một tính năng phụ:** nên để API vẫn phục vụ các tính năng khác nếu có thể.
- **Phụ thuộc có thể retry hoặc degraded mode:** cân nhắc giữ Pod Ready và trả lỗi có kiểm soát cho chức năng liên quan.
- **Dịch vụ ngoài không ổn định:** tránh probe gọi dịch vụ ngoài quá thường xuyên hoặc đồng loạt từ mọi Pod.

Nếu readiness kiểm tra phụ thuộc, nên dùng timeout ngắn, cache kết quả ở mức hợp lý và giới hạn tần suất kiểm tra. Tránh tạo một request health check mới tới database cho mỗi lần probe nếu điều đó gây tải đáng kể.

### 4.3. Startup nên phản ánh trạng thái khởi tạo

Startup có thể bao gồm nạp cấu hình, kiểm tra tương thích schema, khôi phục cache hoặc đồng bộ dữ liệu ban đầu. Không nên để startup thành một phép kiểm tra end-to-end kéo dài không giới hạn. Nếu phụ thuộc chưa sẵn sàng, ứng dụng cần có retry/backoff và giới hạn thời gian hợp lý.

## 5. Cấu hình probe và ngưỡng

Các trường cấu hình thường dùng:

| Trường | Ý nghĩa |
| --- | --- |
| `initialDelaySeconds` | Thời gian chờ trước khi bắt đầu probe; startup probe thường giúp kiểm soát startup rõ hơn |
| `periodSeconds` | Khoảng thời gian giữa các lần kiểm tra |
| `timeoutSeconds` | Thời gian tối đa chờ một lần kiểm tra |
| `failureThreshold` | Số lần thất bại liên tiếp trước khi probe bị xem là thất bại |
| `successThreshold` | Số lần thành công liên tiếp để chuyển từ thất bại sang thành công; với liveness/startup phải là `1` |
| `terminationGracePeriodSeconds` | Thời gian chờ kết thúc container khi liveness hoặc startup thất bại, nếu cấu hình ở probe và phiên bản hỗ trợ; nếu không, dùng thời gian grace của Pod |

Ngưỡng quá nhạy có thể tạo false positive: ứng dụng chỉ chậm trong một khoảng ngắn nhưng bị đánh dấu lỗi hoặc restart. Ngưỡng quá lỏng có thể khiến lỗi thực kéo dài trước khi được phát hiện.

Khi chọn tham số, xem xét:

- Thời gian phản hồi bình thường và ở đỉnh tải.
- Thời gian khởi động lạnh và warm-up.
- Độ trễ của handler và phụ thuộc mà readiness kiểm tra.
- Khả năng ứng dụng tự phục hồi.
- Số replica và tác động khi nhiều Pod cùng probe thất bại.
- Thời gian graceful shutdown và công việc cần hoàn tất.

Ví dụ cấu hình đầy đủ cho một API:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: api
          image: example/order-api:1.0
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
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
```

Ví dụ dùng startup probe cho tối đa khoảng 150 giây theo chu kỳ và failure threshold danh nghĩa. Liveness chỉ bắt đầu sau khi startup thành công. Readiness kiểm tra khả năng nhận traffic; liveness kiểm tra khả năng tiến trình tiếp tục hoạt động. Các endpoint cần được ứng dụng triển khai đúng hợp đồng đã mô tả.

## 6. Kiểm chứng chức năng nghiệp vụ

### 6.1. Từ endpoint kỹ thuật đến hành trình người dùng

Một endpoint `/readyz` có thể xác nhận API đã kết nối database, nhưng vẫn bỏ sót lỗi ở logic nghiệp vụ. Ví dụ API trả `200` cho request tạo đơn hàng nhưng ghi sai trạng thái, tính sai tổng tiền hoặc worker không phát message để xử lý bước tiếp theo.

Functional check nên xác minh kết quả mà người dùng hoặc hệ thống phụ thuộc cần nhận. Với luồng đơn hàng, một kiểm tra có thể gồm:

1. Xác thực bằng tài khoản synthetic dành riêng cho monitoring.
2. Tạo đơn hàng thử nghiệm với mã idempotency duy nhất.
3. Kiểm tra API trả mã đơn và trạng thái hợp lệ.
4. Đọc lại đơn hàng từ API hoặc nguồn dữ liệu có thẩm quyền.
5. Xác nhận worker đã xử lý sự kiện tiếp theo nếu luồng yêu cầu.
6. Xóa hoặc đánh dấu dữ liệu thử nghiệm theo chính sách retention.

Kiểm tra này bao phủ nhiều thành phần và cho biết hành trình nghiệp vụ có hoạt động. Nó không nhất thiết nên chạy trong mỗi readiness probe của từng Pod; thường phù hợp hơn với synthetic monitor hoặc job chạy theo lịch.

### 6.2. Kiểm tra bất biến nghiệp vụ

Ngoài việc kiểm tra một request thành công, cần xác minh các điều kiện bất biến (invariants) mà hệ thống phải duy trì. Ví dụ:

- Tổng tiền của đơn bằng tổng các dòng hàng và phí theo quy tắc làm tròn.
- Một idempotency key không tạo nhiều đơn hàng hoặc nhiều lần trừ tiền.
- Một giao dịch đã capture không quay lại trạng thái pending mà không có sự kiện bù trừ.
- Số dư không âm nếu nghiệp vụ không cho phép âm.
- Message đã xử lý không bị thực hiện lặp gây side effect trùng.
- Dữ liệu đọc lại phản ánh transaction đã được xác nhận commit.

Những kiểm tra này thường cần dữ liệu thử nghiệm hoặc truy vấn kiểm toán riêng. Không nên biến một phép kiểm tra toàn bộ dữ liệu production thành probe chạy vài giây một lần.

### 6.3. Synthetic monitoring và canary checks

Synthetic monitoring chạy các hành trình giả lập từ góc nhìn client, có thể từ bên ngoài cluster hoặc từ một vị trí mạng riêng. Nó kiểm tra DNS, TLS, gateway, authentication, API và kết quả nghiệp vụ theo lịch.

Canary check có thể gửi một tỷ lệ nhỏ traffic thử nghiệm tới phiên bản mới, sau đó so sánh latency, error rate và kết quả nghiệp vụ với phiên bản ổn định. Canary cần dùng dữ liệu an toàn, có thể phân biệt và không gây side effect thật.

Functional checks nên được thiết kế để:

- Dùng tenant/tài khoản synthetic có quyền giới hạn.
- Dùng payment sandbox hoặc mock service thay vì giao dịch tài chính thật.
- Gắn correlation ID để truy vết qua log và trace.
- Có idempotency để retry không tạo dữ liệu trùng.
- Dọn hoặc lưu dữ liệu thử nghiệm theo chính sách rõ ràng.
- Giới hạn tần suất, timeout và số lần retry.
- Không ghi credential, token hoặc dữ liệu cá nhân vào log.

## 7. Mô hình kiểm tra nhiều lớp

```mermaid
flowchart TD
    A[Tiến trình trong container] --> B[Startup probe: khởi tạo xong?]
    B -->|Thành công| C[Liveness probe: process còn hoạt động?]
    B -->|Thất bại vượt ngưỡng| X[Kubelet kết thúc và restart container]
    C -->|Thất bại vượt ngưỡng| X
    C -->|Thành công| D[Readiness probe: có thể nhận traffic?]
    D -->|Không sẵn sàng| E[Không đưa Pod vào endpoint phục vụ]
    D -->|Sẵn sàng| F[Service / Gateway gửi traffic]
    F --> G[Functional synthetic check]
    G --> H[Kiểm chứng hành trình và dữ liệu nghiệp vụ]
    H --> I[Metrics, logs, traces và cảnh báo]
```

Probe là tín hiệu điều khiển vòng đời workload; functional monitoring là tín hiệu quan sát chất lượng dịch vụ. Hai loại tín hiệu có thể bổ trợ nhưng cần giữ đúng mục tiêu để tránh một lỗi nghiệp vụ đơn lẻ làm toàn bộ Pod bị restart.

## 8. Kết hợp với metrics, logs và traces

Một phép kiểm tra thất bại cho biết có vấn đề, nhưng thường chưa đủ để tìm nguyên nhân. Cần liên kết kết quả probe với telemetry:

| Tín hiệu | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| Probe result và Kubernetes events | Kubelet đã làm gì với container/Pod? | Readiness failed, liveness failed, container restarted |
| Metrics | Mức độ và xu hướng ảnh hưởng ra sao? | Request rate, error rate, latency p95/p99, CPU, memory, queue depth |
| Logs | Thành phần ghi nhận lỗi gì? | Connection timeout, invalid config, transaction rollback |
| Traces | Request bị chậm hoặc lỗi ở bước nào? | Gateway → API → database → message broker |
| Synthetic result | Người dùng có hoàn tất hành trình không? | Login thành công nhưng checkout thất bại ở bước xác nhận đơn |

Nên gắn cùng timestamp, service name, version, environment và correlation ID để đối chiếu. Probe logs có thể rất nhiều; tránh log toàn bộ mỗi lần thành công. Hãy ghi chi tiết khi trạng thái đổi hoặc khi có lỗi.

### 8.1. SLO và alert

SLO mô tả mục tiêu độ tin cậy của dịch vụ, chẳng hạn tỷ lệ request thành công và latency dưới một ngưỡng trong cửa sổ thời gian. Probe là tín hiệu cục bộ giúp kubelet điều khiển Pod; SLO nên dựa trên trải nghiệm request hoặc hành trình nghiệp vụ tổng thể.

Alert nên phản ánh ảnh hưởng có ý nghĩa. Ví dụ, một readiness failure ngắn ở một Pod có thể được controller và các replica khác hấp thụ; nếu toàn bộ replica NotReady hoặc synthetic checkout liên tục thất bại thì mức độ nghiêm trọng cao hơn. Tránh cảnh báo theo từng lần probe thất bại đơn lẻ mà không xét thời gian, tỷ lệ và phạm vi ảnh hưởng.

## 9. Anti-pattern khi thiết kế health check

- **Dùng một endpoint cho cả liveness và readiness nhưng không phân biệt hợp đồng.** Có thể dẫn tới restart khi chỉ cần ngừng nhận traffic, hoặc giữ Pod Ready khi không phục vụ được.
- **Liveness gọi database hoặc API bên ngoài.** Sự cố phụ thuộc có thể khiến mọi Pod restart đồng loạt.
- **Readiness chạy giao dịch nghiệp vụ đầy đủ quá thường xuyên.** Tạo tải và side effect không cần thiết.
- **TCP probe được xem là bằng chứng ứng dụng khỏe.** Port mở không chứng minh request hợp lệ hoặc dữ liệu chính xác.
- **Health endpoint luôn trả `200` dù ứng dụng không hoạt động.** Probe mất giá trị điều khiển và che giấu sự cố.
- **Probe phụ thuộc vào endpoint đi qua chính gateway đang cần kiểm tra.** Lỗi gateway có thể khiến probe nội bộ thất bại và gây restart sai nguyên nhân.
- **Dùng ngưỡng quá ngắn.** Tải tăng hoặc GC pause ngắn có thể gây false positive và restart loop.
- **Không kiểm tra nghiệp vụ end-to-end.** Các probe xanh nhưng người dùng vẫn không thể hoàn tất công việc.
- **Functional check tạo dữ liệu hoặc thanh toán thật.** Monitoring gây side effect, chi phí hoặc rủi ro dữ liệu.
- **Không có correlation ID và telemetry.** Biết hành trình thất bại nhưng không xác định được thành phần gây lỗi.

## 10. Quy trình thiết kế health checks

1. **Xác định hợp đồng workload:** ứng dụng cần làm gì trước khi khởi động, khi nhận traffic và khi không thể tự phục hồi?
2. **Thiết kế startup endpoint:** chỉ trả thành công khi bootstrap thiết yếu đã hoàn tất.
3. **Thiết kế liveness endpoint:** kiểm tra trạng thái nội bộ có thể khắc phục bằng restart; không phụ thuộc vào dịch vụ bên ngoài.
4. **Thiết kế readiness endpoint:** phản ánh khả năng xử lý request và các phụ thuộc thật sự bắt buộc.
5. **Chọn handler và ngưỡng:** HTTP/TCP/exec/gRPC; đặt period, timeout, failure threshold theo số liệu thực tế.
6. **Thiết kế functional journey:** chọn hành trình nghiệp vụ quan trọng và xác định kết quả cần xác minh.
7. **Cô lập dữ liệu thử nghiệm:** dùng synthetic identity, idempotency, sandbox và cleanup.
8. **Liên kết telemetry:** ghi metrics, logs, traces và correlation ID để tìm nguyên nhân.
9. **Kiểm thử lỗi có kiểm soát:** thử phụ thuộc mất kết nối, khởi động chậm, Pod drain và lỗi nghiệp vụ trong môi trường lab.
10. **Rà soát sau triển khai:** đo false positive, restart count, readiness duration, error budget và chi phí synthetic check.

## 11. Chẩn đoán các tình huống phổ biến

| Triệu chứng | Cách diễn giải | Việc cần kiểm tra |
| --- | --- | --- |
| Pod Running nhưng NotReady | Container chạy nhưng readiness chưa thành công | Readiness endpoint, phụ thuộc bắt buộc, startup, events và EndpointSlice |
| Container restart liên tục | Liveness/startup thất bại, tiến trình tự thoát hoặc OOM | `lastState`, exit code, reason, log `--previous`, probe events và resource limits |
| Startup probe thất bại | Ứng dụng chưa khởi tạo trong thời gian cho phép hoặc endpoint startup sai | Thời gian cold start, cấu hình, migration, timeout và failure threshold |
| Readiness xanh nhưng checkout lỗi | Probe không bao phủ hành trình nghiệp vụ hoặc kiểm tra quá nông | Synthetic journey, API response, database commit, queue/worker và business invariants |
| Mọi Pod cùng NotReady khi database lỗi | Readiness phụ thuộc database; traffic bị ngừng trên toàn bộ replica | Phân loại phụ thuộc, degraded mode, cache, failover và khả năng phục vụ từng chức năng |
| Mọi Pod restart khi dịch vụ ngoài lỗi | Liveness đang kiểm tra dependency ngoài | Chuyển kiểm tra dependency sang readiness/monitoring phù hợp; giữ liveness cục bộ |
| Gateway trả 503 dù Pod Running | Không có endpoint Ready hoặc route/backend lỗi | Service selector, EndpointSlice, readiness, Ingress/Gateway route và gateway logs |
| Synthetic test thất bại nhưng probes xanh | Lỗi ở đường đi bên ngoài hoặc logic nghiệp vụ | DNS, TLS, gateway, authentication, transaction và trace end-to-end |

Các lệnh hỗ trợ:

```bash
kubectl get pods -n <namespace> -o wide
kubectl describe pod <pod-name> -n <namespace>
kubectl logs <pod-name> -c <container-name> -n <namespace> --previous
kubectl get events -n <namespace> --sort-by=.lastTimestamp
kubectl get endpointslice -n <namespace> -l kubernetes.io/service-name=<service-name>
kubectl get deployment <deployment-name> -n <namespace> -o yaml
```

Khi kiểm tra YAML của Deployment, chú ý cả `startupProbe`, `readinessProbe`, `livenessProbe`, resource requests/limits, `terminationGracePeriodSeconds` và số replica. Không chia sẻ output chứa Secret hoặc thông tin xác thực.

## 12. Bài thực hành

### Bài 1: Phân biệt ba probe

Triển khai một API lab có ba endpoint `/startupz`, `/readyz` và `/livez`. Cấu hình startup probe với ngưỡng đủ dài, readiness probe kiểm tra trạng thái phục vụ và liveness probe kiểm tra trạng thái tiến trình.

Tạo các tình huống: khởi động chậm, readiness thất bại nhưng process vẫn chạy, và liveness thất bại. Quan sát Pod Ready, EndpointSlice, restart count và events.

Trả lời: Tình huống nào làm Pod bị loại khỏi traffic? Tình huống nào làm container restart? Startup probe thay đổi thời điểm bắt đầu hai probe còn lại ra sao?

### Bài 2: Kiểm tra phụ thuộc bắt buộc

Cho API lab phụ thuộc vào database. Tắt database trong namespace thử nghiệm và quan sát readiness/liveness. Thiết kế để API ngừng nhận request cần database nhưng không restart liên tục chỉ vì database tạm lỗi.

Trả lời: Vì sao readiness có thể kiểm tra database trong trường hợp này nhưng liveness thường không nên làm vậy?

### Bài 3: Functional check cho hành trình đơn hàng

Tạo một tài khoản synthetic và luồng đặt hàng thử nghiệm. Viết một kiểm tra định kỳ tạo đơn với idempotency key, đọc lại trạng thái và xác minh worker xử lý message. Đảm bảo dữ liệu không gây thanh toán hoặc giao hàng thật và có quy trình cleanup.

Trả lời: Endpoint kỹ thuật nào có thể xanh trong khi hành trình này thất bại? Những dữ liệu và dấu vết nào cần thu thập?

### Bài 4: Đối chiếu telemetry

Gắn correlation ID cho synthetic request, sau đó đối chiếu kết quả với gateway log, API log, database metrics và trace. Tìm bước tạo latency hoặc lỗi nghiệp vụ.

## 13. Checklist đánh giá sức khỏe workload

- [ ] Startup probe phản ánh đúng thời điểm bootstrap hoàn tất chưa?
- [ ] Liveness chỉ kiểm tra lỗi nội bộ có thể khắc phục bằng restart chưa?
- [ ] Readiness phản ánh khả năng nhận traffic và phụ thuộc thiết yếu chưa?
- [ ] Probe handler có nhanh, ổn định và ít side effect không?
- [ ] Timeout, period và failure threshold có dựa trên số liệu không?
- [ ] Readiness failure có loại endpoint khỏi traffic mới như mong đợi không?
- [ ] Ứng dụng có xử lý degraded mode khi một phụ thuộc phụ bị lỗi không?
- [ ] Có functional check cho hành trình nghiệp vụ quan trọng không?
- [ ] Synthetic test có dùng danh tính/dữ liệu thử nghiệm và idempotency không?
- [ ] Functional check có xác minh kết quả ghi/đọc và tác vụ nền không?
- [ ] Metrics, logs, traces và correlation ID có đủ để chẩn đoán không?
- [ ] Alert dựa trên ảnh hưởng và SLO thay vì một lần probe thất bại đơn lẻ không?
- [ ] Có kiểm thử startup chậm, dependency outage, drain và restart trong môi trường lab không?

Người học nắm vững chủ đề khi có thể thiết kế startup/readiness/liveness đúng mục đích, giải thích tác động của từng probe lên traffic và vòng đời container, đồng thời xây dựng functional check xác minh hành trình nghiệp vụ qua nhiều thành phần. Sự kết hợp này giúp phân biệt một Pod đang chạy với một dịch vụ thực sự có thể phục vụ người dùng đúng cách.
