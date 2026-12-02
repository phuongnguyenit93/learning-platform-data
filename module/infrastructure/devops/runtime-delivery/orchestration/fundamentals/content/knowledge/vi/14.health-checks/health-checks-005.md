# Tránh khởi động lại ứng dụng chỉ vì phụ thuộc tạm thời gặp lỗi

## Một lỗi phụ thuộc không đồng nghĩa tiến trình đã chết

Một ứng dụng chạy trong Kubernetes thường phụ thuộc vào database, cache, message broker, dịch vụ xác thực hoặc API bên ngoài. Những thành phần này có thể tạm thời chậm, mất kết nối hoặc đang failover. Trong lúc đó, tiến trình ứng dụng vẫn có thể hoạt động, nhận request, trả dữ liệu cache, ghi request vào hàng đợi hoặc phục hồi kết nối khi dependency sẵn sàng trở lại.

Nếu health check được thiết kế sai, một sự cố ở dependency có thể khiến tất cả Pod của ứng dụng bị đánh dấu không khỏe. Đặc biệt, khi **liveness probe** kiểm tra trực tiếp database hoặc API bên ngoài, một đợt gián đoạn ngắn có thể khiến kubelet kết thúc và khởi động lại container liên tục. Việc restart không sửa được database đang lỗi; nó chỉ làm mất trạng thái trong tiến trình, tăng tải khởi động và có thể khiến hệ thống phục hồi chậm hơn.

Trong Kubernetes, cần phân biệt ba câu hỏi:

- **Startup:** ứng dụng đã hoàn tất khởi tạo để bắt đầu được kiểm tra bình thường chưa?
- **Liveness:** tiến trình có còn hoạt động và có khả năng tự tiếp tục xử lý không?
- **Readiness:** instance này hiện có thể nhận và xử lý lưu lượng theo chức năng mà Service công bố không?

Ba loại probe có mục tiêu khác nhau. Chúng không phải ba mức độ nghiêm trọng của cùng một phép kiểm tra. Thiết kế đúng giúp Kubernetes khởi động lại container khi tiến trình thực sự bị kẹt, tạm ngừng gửi traffic đến instance chưa thể phục vụ, và cho ứng dụng thời gian vượt qua sự cố phụ thuộc tạm thời.

## Kubernetes xử lý ba loại probe như thế nào?

| Probe | Câu hỏi được trả lời | Khi probe thất bại liên tiếp |
|---|---|---|
| `startupProbe` | Ứng dụng đã khởi tạo xong chưa? | Kubelet kết thúc container sau khi vượt `failureThreshold`; container được xử lý theo `restartPolicy` |
| `livenessProbe` | Tiến trình có còn sống và có thể tự phục hồi không? | Kubelet kết thúc container; với workload như Deployment có `restartPolicy: Always`, container sẽ được khởi động lại |
| `readinessProbe` | Container có thể nhận traffic ngay lúc này không? | Container vẫn chạy; Pod bị đánh dấu chưa sẵn sàng và thường bị loại khỏi endpoint nhận traffic của Service |

Khi một Pod có startup probe, kubelet chưa thực hiện liveness và readiness probe cho container đó cho đến khi startup probe thành công. Cơ chế này cho phép ứng dụng khởi động chậm mà không bị liveness probe kết luận lỗi quá sớm.

Probe được kubelet thực hiện đối với container trên node đang chạy Pod. HTTP probe thường gọi trực tiếp địa chỉ Pod và cổng đã cấu hình, không cần đi qua Service hoặc Ingress. Vì vậy, probe kiểm tra trạng thái của instance cụ thể; nó không kiểm tra toàn bộ đường truy cập từ người dùng qua load balancer, DNS, gateway và Service.

## Liveness chỉ nên kiểm tra tiến trình có thể tự tiếp tục hay không

Liveness probe phù hợp để phát hiện tình trạng tiến trình không còn khả năng phục hồi nội bộ, ví dụ:

- Event loop bị deadlock và không xử lý được công việc.
- Server nội bộ bị kẹt, không phản hồi health endpoint dù tiến trình vẫn tồn tại.
- Worker rơi vào trạng thái lỗi không thể tự thoát hoặc khôi phục.
- Một thành phần nội bộ thiết yếu bị hỏng và cách phục hồi phù hợp là khởi động lại tiến trình.

Liveness không nên trở thành phép kiểm tra tổng hợp mọi dependency. Nếu endpoint liveness thực hiện truy vấn database, gọi API xác thực hoặc chờ cache phản hồi, sự cố của dependency sẽ bị diễn giải thành lỗi của chính tiến trình.

Ví dụ không nên dùng cho liveness:

```text
GET /health/live
  -> SELECT 1 FROM database
  -> gọi identity-provider /health
  -> kiểm tra cache
  -> trả 500 nếu bất kỳ dependency nào lỗi
```

Khi database tạm mất kết nối, mọi replica có thể trả lỗi liveness cùng lúc. Kubelet sẽ kết thúc container ở từng Pod sau khi đủ số lần probe thất bại. Khi container khởi động lại, chúng lại cố kết nối database; nếu database vẫn đang phục hồi, vòng lặp tiếp tục. Một lỗi phụ thuộc ở bên ngoài vì vậy có thể biến thành một đợt restart diện rộng.

Liveness nên phản ánh sức khỏe nội bộ của tiến trình, chẳng hạn khả năng xử lý vòng lặp chính hoặc một endpoint nhẹ không cần gọi dịch vụ từ xa. Nếu tiến trình vẫn hoạt động và có thể tự retry kết nối database, việc giữ tiến trình chạy thường có ích hơn restart nó.

## Readiness quyết định có nên gửi traffic đến instance hay không

Readiness probe kiểm tra khả năng phục vụ tại thời điểm hiện tại. Khi readiness thất bại, container không bị restart chỉ vì probe đó. Pod được đánh dấu `Ready=False`; endpoint của Pod thường được đánh dấu chưa sẵn sàng trong EndpointSlice và không được Service dataplane chọn cho traffic thông thường.

Readiness có thể xem xét dependency nếu dependency đó thực sự cần thiết cho các request mà instance nhận. Ví dụ, API chỉ có thể xử lý mọi request quan trọng khi kết nối đến database chính còn hoạt động. Nếu database không thể truy cập, đánh dấu Pod chưa sẵn sàng có thể giúp Service ngừng gửi request mới đến Pod đó.

Tuy nhiên, cần cân nhắc hành vi của ứng dụng trước khi đưa dependency vào readiness:

- Nếu ứng dụng có thể phục vụ request đọc từ cache hoặc trả kết quả suy giảm có kiểm soát, không nhất thiết phải đánh dấu toàn bộ Pod `NotReady` khi một dependency phụ trợ tạm lỗi.
- Nếu chỉ một nhóm chức năng phụ thuộc vào dịch vụ bên ngoài, có thể để Pod tiếp tục nhận traffic và trả lỗi có kiểm soát cho chức năng đó, thay vì loại toàn bộ instance khỏi Service.
- Nếu dependency là điều kiện bắt buộc cho mọi request, readiness thất bại có thể là hành vi đúng. Cần bảo đảm ứng dụng trả trạng thái phù hợp và có kế hoạch khi tất cả replica cùng `NotReady`.
- Nếu mọi replica cùng kiểm tra một dependency đang lỗi và cùng chuyển sang `NotReady`, Service có thể không còn endpoint nào. Đây là kết quả có chủ đích chỉ khi ứng dụng thực sự không thể phục vụ bất kỳ request nào.

Readiness không phải công cụ chữa lỗi dependency. Nó chỉ điều khiển việc một instance có tham gia nhận traffic hay không. Client vẫn cần timeout, retry có giới hạn và xử lý lỗi; dependency vẫn cần được phục hồi độc lập.

## Startup probe bảo vệ giai đoạn khởi tạo

Một số ứng dụng cần thời gian để nạp dữ liệu, chạy migration an toàn, làm nóng cache, khôi phục journal hoặc dựng cấu trúc nội bộ. Nếu liveness bắt đầu quá sớm, container có thể bị restart trước khi hoàn tất khởi tạo.

Startup probe cho phép khai báo một khoảng thời gian kiểm tra riêng cho giai đoạn này. Khi startup probe chưa thành công, liveness và readiness chưa được thực hiện. Nếu startup probe vượt `failureThreshold`, kubelet kết thúc container và xử lý restart theo chính sách của Pod.

Ví dụ, ứng dụng cần khoảng hai phút để khởi tạo:

```yaml
startupProbe:
  httpGet:
    path: /health/startup
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 30
```

Với chu kỳ 5 giây và ngưỡng 30 lần thất bại, ngân sách kiểm tra xấp xỉ 150 giây, chưa tính các yếu tố như thời gian phản hồi và lịch thực thi thực tế. Hãy đặt ngưỡng dựa trên thời gian khởi tạo quan sát được, có dư địa hợp lý nhưng vẫn phát hiện được tiến trình khởi động treo.

Startup probe nên kiểm tra việc khởi tạo của chính ứng dụng đã hoàn tất. Không nên để startup probe chờ vô hạn một dependency bên ngoài nếu ứng dụng có thể khởi động ở chế độ suy giảm và retry dependency sau đó.

## Ví dụ cấu hình ba probe không phụ thuộc lẫn nhau

Một API có thể cung cấp ba endpoint riêng:

- `/health/startup`: trả thành công khi cấu trúc nội bộ và bước khởi tạo bắt buộc đã hoàn tất.
- `/health/live`: trả thành công khi tiến trình và vòng xử lý chính còn hoạt động.
- `/health/ready`: trả thành công khi instance có thể nhận loại traffic mà Service công bố; có thể xem xét dependency thiết yếu theo chính sách của ứng dụng.

Ví dụ Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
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
          image: registry.example.com/orders-api:2.3.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 2
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              memory: 512Mi
```

Trong cấu hình này, startup probe cho ứng dụng thời gian hoàn tất khởi tạo. Sau khi startup thành công, liveness kiểm tra tiến trình mỗi 10 giây và chỉ kết thúc container khi có ba lần thất bại liên tiếp. Readiness kiểm tra khả năng nhận traffic thường xuyên hơn; cần hai lần thành công liên tiếp để đánh dấu sẵn sàng trở lại sau khi từng bị lỗi.

`successThreshold` có thể lớn hơn 1 cho readiness để giảm hiện tượng Pod liên tục chuyển qua lại giữa Ready và NotReady khi dependency chập chờn. Với startup và liveness, `successThreshold` phải là 1. Các giá trị trong ví dụ là điểm bắt đầu; cần điều chỉnh theo thời gian phản hồi và đặc tính thực tế của ứng dụng.

## Chọn loại probe phù hợp

Kubernetes hỗ trợ nhiều cách thực hiện probe:

| Loại probe | Cách kiểm tra | Phù hợp khi | Hạn chế cần lưu ý |
|---|---|---|---|
| HTTP GET | Gửi HTTP request đến địa chỉ và path đã khai báo | Ứng dụng có endpoint health nhẹ | Endpoint không nên thực hiện truy vấn sâu hoặc chờ dependency lâu |
| TCP socket | Thử mở kết nối TCP đến cổng | Cần xác nhận server đang lắng nghe cổng | Cổng mở không chứng minh request nghiệp vụ có thể xử lý |
| Exec | Chạy lệnh trong container; exit code 0 là thành công | Cần kiểm tra nội bộ không có endpoint mạng | Lệnh nặng hoặc tạo process thường xuyên có thể gây overhead |
| gRPC | Gọi health checking protocol của gRPC | Ứng dụng triển khai gRPC health service | Cần cấu hình port số; không tích hợp trực tiếp TLS hoặc authentication trong probe chuẩn |

TCP probe chỉ chứng minh có thể thiết lập kết nối TCP. Một server có thể mở cổng nhưng thread xử lý request đã bị treo. HTTP probe cho phép ứng dụng trả kết quả dựa trên trạng thái nội bộ rõ hơn. Exec probe linh hoạt nhưng cần giữ lệnh nhẹ, nhanh và có sẵn trong image.

Với gRPC, ứng dụng cần triển khai giao thức health checking tương ứng. Probe chuẩn không cung cấp trường TLS hoặc credential để gọi một health endpoint được bảo vệ như client thông thường; cần thiết kế endpoint/protocol phù hợp với cơ chế probe.

## Các tham số probe và cách tránh trạng thái chập chờn

Các tham số quan trọng gồm:

| Tham số | Ý nghĩa | Cách chọn |
|---|---|---|
| `initialDelaySeconds` | Chờ trước khi bắt đầu probe | Dùng khi không có startup probe; nếu có startup probe, liveness/readiness được trì hoãn đến khi startup thành công |
| `periodSeconds` | Khoảng cách giữa các lần kiểm tra | Cân bằng giữa tốc độ phát hiện và tải do probe tạo ra |
| `timeoutSeconds` | Thời gian tối đa chờ một lần kiểm tra | Phải lớn hơn thời gian phản hồi bình thường nhưng không quá dài để kéo chậm phát hiện lỗi |
| `failureThreshold` | Số lần thất bại liên tiếp trước khi probe được xem là thất bại | Tăng ngưỡng để chịu được dao động ngắn; tránh đặt quá cao nếu cần phát hiện lỗi nhanh |
| `successThreshold` | Số lần thành công liên tiếp để chuyển về trạng thái thành công | Với readiness, có thể tăng để tránh flapping; startup/liveness yêu cầu giá trị 1 |
| `terminationGracePeriodSeconds` | Ghi đè thời gian chờ dừng container khi startup hoặc liveness probe thất bại, nếu được cấu hình ở probe | Cho ứng dụng thời gian dọn dẹp hợp lý; cần tương thích với shutdown behavior. Trường này không dùng cho readiness probe |

Probe quá nhạy có thể biến độ trễ nhất thời thành sự kiện lỗi. Ví dụ, nếu endpoint health đôi lúc mất 1,5 giây nhưng `timeoutSeconds` chỉ là 1, liveness có thể thất bại dù tiến trình vẫn phục vụ request bình thường. Ngược lại, timeout quá dài làm chậm việc phát hiện tiến trình bị treo.

Không nên chọn `periodSeconds: 1` cho mọi workload chỉ để phát hiện lỗi nhanh. Mỗi Pod sẽ tạo thêm request hoặc process định kỳ; khi số lượng replica lớn, chi phí probe cũng tăng. Health endpoint cần nhẹ và không tranh chấp tài nguyên với đường xử lý request chính.

## Thiết kế health endpoint không khuếch đại lỗi dependency

Một endpoint health tốt cần có ngữ nghĩa rõ ràng và thời gian phản hồi giới hạn. Có thể tổ chức kiểm tra theo các lớp:

1. **Process health:** event loop, thread pool hoặc vòng xử lý chính có còn hoạt động không?
2. **Initialization state:** cấu hình, schema nội bộ và thành phần bắt buộc đã khởi tạo xong chưa?
3. **Serving capability:** instance có thể nhận request theo hợp đồng phục vụ của nó không?
4. **Dependency diagnostics:** database, cache, broker hoặc API ngoài đang ở trạng thái nào? Thông tin này có thể xuất ra metrics/diagnostic endpoint riêng thay vì buộc liveness thất bại.

Không nhất thiết phải tạo một endpoint tổng hợp duy nhất cho mọi loại kiểm tra. Tách `/health/live`, `/health/ready` và `/health/dependencies` giúp người vận hành hiểu nguyên nhân và chọn chính sách phù hợp. Endpoint diagnostics có thể yêu cầu xác thực hoặc chỉ mở trong mạng quản trị; không nên công khai thông tin nhạy cảm về dependency cho client bên ngoài.

Nếu readiness cần kiểm tra database, hãy đặt timeout rất ngắn và có giới hạn. Không để mỗi lần probe tạo một truy vấn nặng, mở một connection mới không giới hạn hoặc chờ nhiều dependency tuần tự. Có thể dùng trạng thái kết nối gần nhất do connection pool theo dõi, nhưng cần giới hạn độ cũ của thông tin để không báo Ready dựa trên trạng thái đã lỗi thời.

## Xử lý dependency tạm thời ở tầng ứng dụng

Khi database hoặc dịch vụ bên ngoài tạm lỗi, ứng dụng nên có cơ chế phục hồi ở chính tầng gọi dependency:

- **Timeout:** đặt thời gian chờ kết nối và request rõ ràng; không giữ request hoặc thread vô thời hạn.
- **Retry có giới hạn:** chỉ retry lỗi tạm thời và thao tác an toàn; dùng exponential backoff để tránh gọi liên tục.
- **Jitter:** thêm độ ngẫu nhiên vào thời gian retry để các replica không đồng loạt kết nối lại cùng một thời điểm.
- **Circuit breaker:** tạm ngừng gửi request đến dependency đang lỗi sau khi vượt ngưỡng; định kỳ cho phép một số request thử lại để phát hiện phục hồi.
- **Bulkhead:** giới hạn số request hoặc connection dành cho dependency để một dịch vụ chậm không chiếm hết tài nguyên của tiến trình.
- **Graceful degradation:** dùng cache, dữ liệu dự phòng, hàng đợi hoặc chức năng giới hạn khi nghiệp vụ cho phép.
- **Idempotency:** bảo đảm thao tác ghi có thể được đối soát an toàn nếu client không biết request trước đã hoàn tất hay chưa.

Ví dụ, API đơn hàng có thể tiếp tục phục vụ trang sản phẩm từ cache khi dịch vụ khuyến mãi tạm lỗi, đồng thời trả thông báo rõ ràng cho chức năng cần giá khuyến mãi mới. Nếu database giao dịch chính không truy cập được, API có thể từ chối thao tác ghi bằng lỗi có kiểm soát. Liveness vẫn thành công vì tiến trình còn hoạt động; readiness phụ thuộc vào hợp đồng phục vụ mà nhóm đã chọn.

Không nên retry vô hạn ở nhiều tầng cùng lúc. Nếu client, API, thư viện database và proxy đều tự retry nhiều lần, một request có thể tạo ra số lần gọi lớn hơn nhiều so với dự kiến. Hãy xác định một ngân sách retry tổng thể, timeout đầu-cuối và giới hạn tải cho dependency.

## Vì sao restart liên tục làm sự cố nặng hơn?

Giả sử database có một đợt failover kéo dài 40 giây. Nếu liveness probe gọi database, nhiều Pod có thể cùng thất bại sau một vài lần kiểm tra. Kubelet restart container; ứng dụng mất connection pool, cache trong bộ nhớ và các tác vụ đang xử lý. Khi khởi động lại, mọi replica đồng thời tạo kết nối mới, tải cấu hình và chạy warm-up. Database vừa phục hồi phải tiếp nhận một đợt kết nối dồn dập, có thể tiếp tục quá tải.

```mermaid
flowchart TD
    A[Database tạm gián đoạn] --> B[Liveness endpoint gọi database]
    B --> C[Probe thất bại trên nhiều Pod]
    C --> D[Kubelet restart container hàng loạt]
    D --> E[Connection pool và trạng thái trong tiến trình bị mất]
    E --> F[Replica đồng loạt khởi tạo và kết nối lại]
    F --> G[Database vừa phục hồi bị dồn tải]
    G --> H[Thời gian phục hồi kéo dài]
    H --> A
```

Đây là vòng khuếch đại lỗi. Restart có ích khi tiến trình bị kẹt và không thể tự phục hồi; restart không phải cách xử lý mặc định cho mọi lỗi phụ thuộc. Backoff của kubelet có thể làm chậm nhịp restart nhưng không thay thế timeout, retry và circuit breaker ở tầng ứng dụng.

## Phối hợp readiness với rollout và autoscaling

Readiness ảnh hưởng đến việc Pod có nhận traffic và có được tính là sẵn sàng trong quá trình rollout hay không. Deployment thường chờ Pod mới đạt Ready trước khi tiếp tục thay thế các Pod cũ theo chiến lược cập nhật. Nếu readiness kiểm tra một dependency đang gián đoạn, rollout có thể bị đình trệ dù tiến trình ứng dụng đã khởi động thành công.

Khi tất cả Pod cùng `NotReady`, Service có thể không còn endpoint sẵn sàng. Điều đó có thể đúng nếu ứng dụng không thể xử lý request nào; nhưng nếu ứng dụng vẫn có thể phục vụ một phần chức năng, readiness quá rộng có thể làm mất khả năng phục vụ không cần thiết. Cần định nghĩa rõ “Ready” có nghĩa là instance đáp ứng hợp đồng nào, không chỉ là “mọi dependency đều xanh”.

Autoscaling cũng cần được xem xét cùng dependency. Nếu API scale từ 5 lên 50 Pod, tổng connection đến database có thể tăng gấp mười. HPA dựa trên CPU hoặc request rate không tự biết database đang gần đạt connection limit. Có thể cần giới hạn max replicas, connection pool theo Pod, queue-based scaling hoặc custom metrics phản ánh khả năng xử lý của dependency.

Readiness không phải tín hiệu trực tiếp để HPA giảm số replica. Nó chủ yếu ảnh hưởng việc định tuyến traffic và trạng thái rollout; HPA dùng metrics đã cấu hình để quyết định replica. Nếu một dependency chậm khiến Pod không Ready, cần kiểm tra riêng hành vi autoscaling, tránh để hệ thống tăng replica liên tục và tạo thêm tải lên dependency đang yếu.

## Phân biệt health probe với monitoring và alerting

Probe là cơ chế điều khiển vòng đời workload ở cấp node/kubelet. Monitoring thu thập metrics và log để người vận hành quan sát xu hướng, còn alerting phát hiện điều kiện cần phản ứng. Một health endpoint trả `200` không chứng minh toàn hệ thống khỏe; một endpoint trả `503` cũng không tự cho biết cần restart container.

Nên theo dõi thêm:

- Tỷ lệ liveness/readiness/startup probe thất bại theo Pod và container.
- Số lần restart, `lastState`, exit code và reason của container.
- Số Pod Ready/NotReady và số endpoint sẵn sàng của Service.
- Thời gian phản hồi health endpoint và tỷ lệ timeout.
- Trạng thái dependency: latency, error rate, connection count, queue depth và circuit breaker state.
- Thời gian rollout, số replica cập nhật và số replica khả dụng.

Các chỉ số này giúp phân biệt tiến trình thực sự bị treo với dependency đang lỗi, probe cấu hình quá nhạy hoặc ứng dụng chưa khởi tạo xong.

## Chẩn đoán khi Pod bị restart hoặc mất Ready

Khi thấy container restart liên tục, trước hết xác định probe nào thất bại và lý do kubelet kết thúc container. Không nên chỉ dựa vào trạng thái tổng quát của Pod.

```bash
# Xem Pod, trạng thái và số lần restart
kubectl get pods -n production -o wide

# Xem probe, events và Last State của container
kubectl describe pod <pod-name> -n production

# Đọc log của lần chạy hiện tại
kubectl logs <pod-name> -n production -c api

# Đọc log của container trước lần restart gần nhất
kubectl logs <pod-name> -n production -c api --previous

# Xem Pod condition và container status
kubectl get pod <pod-name> -n production -o yaml

# Kiểm tra endpoint của Service
kubectl get endpointslice -n production -l kubernetes.io/service-name=orders-api

# Kiểm tra rollout
kubectl rollout status deployment/orders-api -n production
```

Trong `kubectl describe pod`, chú ý events như `Liveness probe failed`, `Readiness probe failed` hoặc `Startup probe failed`. Xem `Last State`, `Reason`, `Exit Code`, thời điểm bắt đầu/kết thúc và log `--previous` để xác định container đã bị kubelet kết thúc hay tự thoát.

| Dấu hiệu | Cách diễn giải | Hướng điều tra |
|---|---|---|
| `Liveness probe failed` rồi restart count tăng | Kubelet kết thúc container sau khi liveness vượt ngưỡng thất bại | Kiểm tra endpoint có gọi dependency không, timeout, deadlock và tài nguyên |
| `Readiness probe failed`, restart count không tăng | Container vẫn chạy nhưng Pod không sẵn sàng nhận traffic | Kiểm tra dependency thiết yếu, endpoint readiness và EndpointSlice |
| `Startup probe failed` rồi restart | Ứng dụng chưa báo hoàn tất khởi tạo trong ngân sách cho phép | Kiểm tra thời gian startup, migration, warm-up và ngưỡng probe |
| Probe timeout tăng khi tải cao | Endpoint health bị chậm do tranh chấp CPU/thread hoặc kiểm tra quá nặng | Kiểm tra resource limits, thời gian endpoint và tải probe |
| Nhiều Pod đồng loạt NotReady khi một dependency lỗi | Readiness có thể phụ thuộc quá rộng vào cùng một dependency | Xác định chức năng nào thực sự không thể phục vụ và có chế độ degraded không |
| Nhiều Pod restart cùng lúc khi dependency lỗi | Liveness có thể đang phản ánh lỗi dependency thay vì lỗi tiến trình | Tách liveness khỏi dependency, thêm timeout/retry/circuit breaker |

Khi nghi ngờ liveness kiểm tra dependency, so sánh log health endpoint với log kết nối database/API và thời điểm restart. Kiểm tra mã xử lý endpoint: nó có gọi network, mở connection mới hoặc chạy query mỗi lần probe không? Nếu có, cân nhắc tách phép kiểm tra đó sang readiness hoặc diagnostics tùy hợp đồng phục vụ.

## Quy trình thiết kế và kiểm thử health checks

1. **Xác định trạng thái ứng dụng:** liệt kê điều kiện khởi tạo xong, dấu hiệu tiến trình không thể tự phục hồi và điều kiện instance có thể nhận traffic.
2. **Tách endpoint:** tạo startup, liveness và readiness với ngữ nghĩa riêng; tránh dùng chung một endpoint thực hiện mọi dependency check.
3. **Xác định dependency bắt buộc:** phân loại dependency nào cần cho mọi request, dependency nào chỉ phục vụ một tính năng và dependency nào có thể thay bằng cache/queue.
4. **Đặt timeout và ngưỡng:** đo thời gian phản hồi thực tế, chọn `timeoutSeconds`, `periodSeconds`, `failureThreshold` và `successThreshold` phù hợp.
5. **Kiểm thử dependency outage:** trong môi trường thử nghiệm, mô phỏng database hoặc API ngoài bị timeout; xác minh container không restart chỉ vì dependency tạm lỗi.
6. **Kiểm thử process failure:** mô phỏng deadlock hoặc làm endpoint liveness thất bại; xác minh kubelet restart container khi đúng điều kiện.
7. **Kiểm thử startup chậm:** tăng thời gian warm-up; xác minh startup probe cho phép hoàn tất trong ngân sách và liveness chưa can thiệp sớm.
8. **Kiểm thử readiness:** làm instance mất khả năng phục vụ; xác minh Pod chuyển NotReady và endpoint Service được cập nhật đúng.
9. **Kiểm thử phục hồi:** khôi phục dependency; xác minh retry có giới hạn, circuit breaker đóng lại và readiness trở về Ready ổn định.
10. **Quan sát rollout và autoscaling:** kiểm tra việc thay Pod và tăng replica không tạo đợt kết nối dồn lên dependency.

## Tình huống tổng hợp: database tạm gián đoạn

Một hệ thống có ba replica API. Database chính thực hiện failover trong khoảng 30 giây. Trong thời gian này, connection pool mất kết nối và các request ghi không thể hoàn thành.

Thiết kế phù hợp có thể gồm:

- Liveness chỉ kiểm tra event loop và khả năng xử lý nội bộ của API; không gọi database.
- Readiness kiểm tra ứng dụng có thể phục vụ các request được Service công bố hay không. Nếu mọi request cần database, readiness có thể thất bại sau một khoảng timeout ngắn; nếu ứng dụng hỗ trợ đọc cache và chỉ một số thao tác ghi bị ảnh hưởng, có thể giữ instance Ready và trả lỗi có kiểm soát cho thao tác ghi.
- Ứng dụng dùng timeout kết nối, retry có giới hạn, exponential backoff và jitter; không tạo connection mới liên tục trong lúc database đang failover.
- Circuit breaker tạm ngừng request đến database khi vượt ngưỡng lỗi và cho phép thử lại có kiểm soát.
- Khi database phục hồi, connection pool tạo kết nối mới theo nhịp có giới hạn; ứng dụng xử lý lại các thao tác có thể retry an toàn.
- Metrics và alert ghi nhận thời gian dependency lỗi, connection failure, query latency, Pod readiness và restart count.

```mermaid
flowchart TD
    A[Database failover tạm thời] --> B[API giữ tiến trình hoạt động]
    B --> C[Timeout và retry có giới hạn]
    C --> D[Circuit breaker giảm request đến dependency]
    D --> E{API còn phục vụ được request nào?}
    E -->|Có, ở chế độ suy giảm| F[Giữ Ready theo hợp đồng phục vụ]
    E -->|Không thể phục vụ| G[Readiness chuyển NotReady]
    F --> H[Database phục hồi]
    G --> H
    H --> I[Thử kết nối lại có backoff và jitter]
    I --> J[Readiness trở lại Ready khi đủ điều kiện]
    J --> K[Traffic tiếp tục bình thường]
```

Kết quả mong muốn là tiến trình không bị restart chỉ vì database gián đoạn. Kubernetes tiếp tục quản lý vòng đời Pod; ứng dụng xử lý lỗi phụ thuộc; readiness điều khiển việc nhận traffic theo khả năng thực tế; monitoring giúp người vận hành biết khi nào hệ thống suy giảm và đã phục hồi.

## Nguyên tắc lựa chọn cuối cùng

Hãy dùng liveness để phát hiện tiến trình cần được khởi động lại, readiness để quyết định instance có nên nhận traffic, và startup để bảo vệ giai đoạn khởi tạo. Dependency tạm thời nên được xử lý bằng timeout, retry có giới hạn, backoff, circuit breaker và chế độ phục vụ suy giảm phù hợp với nghiệp vụ.

Trước khi đưa probe vào production, hãy xác định rõ điều gì sẽ xảy ra khi probe thất bại. Nếu liveness thất bại, container có thể bị kết thúc và restart; nếu readiness thất bại, Pod có thể bị loại khỏi endpoint Service; nếu startup thất bại, container không được chuyển sang giai đoạn probe bình thường. Khi hiểu trước tác động này và kiểm thử cả lỗi tiến trình lẫn lỗi dependency, health check sẽ giúp Kubernetes tự phục hồi đúng lúc mà không khuếch đại một sự cố tạm thời thành gián đoạn toàn hệ thống.
