# Xác minh điều kiện khởi động, kiểm tra sẵn sàng và dừng an toàn

Một dịch vụ chỉ nên nhận lưu lượng khi đã khởi tạo đủ các thành phần cần thiết, có cấu hình hợp lệ và có khả năng xử lý công việc theo hợp đồng đã công bố. Khi cần dừng hoặc thay thế instance, dịch vụ phải ngừng nhận công việc mới, hoàn tất hoặc bàn giao công việc đang xử lý và giải phóng tài nguyên trong thời gian cho phép. Hai giai đoạn khởi động và dừng vì thế là một phần của khả năng vận hành, không chỉ là chi tiết triển khai.

Xác minh điều kiện khởi động (startup validation), kiểm tra sẵn sàng (readiness) và dừng an toàn (graceful shutdown) giúp nền tảng biết khi nào một instance có thể phục vụ, khi nào cần loại nó khỏi lưu lượng và cách kết thúc tiến trình mà không làm mất dữ liệu hoặc tạo lỗi không cần thiết. Trong Operational Readiness, nhóm phải chứng minh các cơ chế này hoạt động khi triển khai bình thường, khi phụ thuộc chậm hoặc lỗi, khi scale in, khi rollout và khi tiến trình bị yêu cầu dừng.

Với module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, các kiểm soát này liên quan trực tiếp đến năng lực hệ thống, SLI/SLO, cảnh báo, runbook và ứng phó sự cố. Một readiness probe luôn trả về thành công có thể đưa instance chưa khởi tạo vào nhận traffic. Một liveness probe kiểm tra mọi dependency có thể khiến cả cụm khởi động lại khi database gặp sự cố. Một tiến trình thoát ngay khi nhận tín hiệu dừng có thể làm mất yêu cầu đang xử lý. Vì vậy, mỗi loại kiểm tra cần có mục đích, điều kiện và hành vi lỗi riêng.

## Vòng đời của một instance dịch vụ

Một instance thường đi qua các trạng thái: được tạo, khởi tạo, kiểm tra điều kiện, sẵn sàng nhận việc, đang phục vụ, chuyển sang dừng, drain công việc và kết thúc. Tên trạng thái có thể khác nhau theo nền tảng, nhưng hợp đồng vận hành cần trả lời ba câu hỏi:

- Khi nào instance được phép nhận request hoặc message mới?
- Khi nào nền tảng cần khởi động lại instance vì tiến trình không còn hoạt động đúng?
- Khi nào instance phải ngừng nhận việc mới và hoàn tất việc đang xử lý trước khi thoát?

```mermaid
stateDiagram-v2
    [*] --> Starting
    Starting --> Initializing
    Initializing --> Ready: Điều kiện khởi động đạt
    Initializing --> Failed: Cấu hình hoặc khởi tạo lỗi không thể phục hồi
    Ready --> Serving: Nhận lưu lượng
    Serving --> NotReady: Dependency hoặc năng lực không đáp ứng
    NotReady --> Serving: Điều kiện phục hồi
    Serving --> Draining: Nhận yêu cầu dừng
    NotReady --> Draining: Nhận yêu cầu dừng
    Draining --> Stopped: Hoàn tất hoặc bàn giao công việc
    Failed --> [*]
    Stopped --> [*]
```

Trong thực tế, readiness có thể thay đổi nhiều lần trong suốt vòng đời. Một instance đang phục vụ có thể tạm thời không đủ điều kiện nhận thêm traffic do quá tải hoặc mất một dependency thiết yếu. Khi điều kiện phục hồi, nó có thể trở lại ready nếu chính sách và trạng thái ứng dụng cho phép. Trạng thái draining là trạng thái kết thúc có chủ đích; instance không nên tự trở lại nhận công việc mới trong quá trình đó.

## Xác minh điều kiện trước khi khởi động

Trước khi mở cổng phục vụ, ứng dụng cần xác nhận các điều kiện tối thiểu để khởi tạo an toàn. Mục tiêu là phát hiện sớm lỗi cấu hình hoặc lỗi môi trường có thể khiến instance chạy sai, đồng thời tránh chờ vô hạn một phụ thuộc không thể phục hồi.

### Cấu hình và bí mật

Kiểm tra các cấu hình bắt buộc có mặt, đúng định dạng và thuộc phạm vi môi trường hiện tại. Ví dụ: địa chỉ endpoint, port, tên database, giới hạn connection pool, timeout, tên topic/queue, feature flag, chứng thư và tham chiếu đến secret. Không ghi giá trị secret vào log khi kiểm tra lỗi; chỉ ghi tên cấu hình hoặc mã lỗi đủ để người vận hành tra cứu.

Phân biệt cấu hình bắt buộc với cấu hình tùy chọn. Nếu thiếu một cấu hình thiết yếu như khóa mã hóa hoặc endpoint database, ứng dụng nên dừng khởi động với thông báo rõ ràng thay vì tiếp tục trong trạng thái không an toàn. Nếu một tính năng tùy chọn không có cấu hình, ứng dụng có thể tắt tính năng đó và công bố trạng thái suy giảm theo thiết kế.

### Danh tính và quyền truy cập

Xác minh workload identity hoặc service account được cấp, token/chứng thư còn hiệu lực và quyền tối thiểu cần thiết có thể được sử dụng. Không nên yêu cầu quyền quản trị chỉ để vượt qua lỗi khởi động. Nếu quyền không đủ, log cần nêu tài nguyên và thao tác bị từ chối mà không làm lộ token, khóa hoặc dữ liệu nhạy cảm.

### Mạng và tài nguyên cục bộ

Kiểm tra port cần bind, DNS resolver, route, giới hạn file descriptor, dung lượng tạm, quyền thư mục, mount, thời gian hệ thống và các tài nguyên cục bộ cần thiết. Với workload phụ thuộc vào file hoặc socket được mount, xác nhận mount có sẵn và có quyền truy cập. Không nên kiểm tra mọi endpoint bên ngoài bằng một loạt lệnh ping; hãy xác minh đúng giao thức và hành vi ứng dụng thực sự cần dùng.

### Dependency và thứ tự khởi tạo

Liệt kê dependency theo mức độ thiết yếu. Ví dụ, API có thể cần database để phục vụ giao dịch nhưng vẫn có thể khởi động khi một hệ thống báo cáo không khả dụng. Worker có thể cần broker để nhận message, trong khi một tiến trình chỉ phục vụ health endpoint không cần chờ toàn bộ hệ thống downstream.

Với dependency thiết yếu, chọn chiến lược rõ ràng:

- **Fail fast:** dừng khởi động khi cấu hình hoặc điều kiện không thể phục hồi là sai, chẳng hạn schema không tương thích hoặc thiếu khóa bắt buộc.
- **Retry có giới hạn:** thử lại kết nối khi dependency có thể tạm thời chưa sẵn sàng; dùng timeout, backoff và jitter để tránh nhiều instance cùng retry dồn dập.
- **Khởi động ở chế độ hạn chế:** cho phép tiến trình khởi tạo nhưng giữ readiness false cho đến khi chức năng thiết yếu có thể hoạt động.
- **Chế độ suy giảm:** tiếp tục phục vụ những chức năng không phụ thuộc vào thành phần đang lỗi nếu hợp đồng sản phẩm cho phép và người dùng được xử lý nhất quán.

Không mặc định mọi dependency phải sẵn sàng trước khi process bắt đầu. Cơ chế retry ở ứng dụng thường bền vững hơn việc dựa vào thứ tự khởi động cố định của các máy hoặc container. Tuy nhiên, retry phải có giới hạn và có trạng thái để người vận hành phân biệt “đang chờ dependency” với “khởi động thất bại”.

### Schema và migration dữ liệu

Kiểm tra phiên bản schema và khả năng tương thích trước khi nhận traffic. Tránh để mọi replica đồng thời chạy migration có thể gây khóa hoặc xung đột. Với thay đổi cần điều phối, dùng migration job hoặc bước triển khai riêng có kiểm soát, lưu kết quả và bảo đảm phiên bản ứng dụng cũ/mới tương thích trong giai đoạn rollout.

Nếu schema không tương thích, ứng dụng cần báo lỗi rõ ràng và không nhận traffic có thể làm hỏng dữ liệu. Không tự động rollback migration phá hủy dữ liệu chỉ vì process khởi động thất bại. Quy trình migration và phục hồi phải được thiết kế, kiểm thử riêng.

## Phân biệt startup, readiness và liveness probe

Ba loại probe thường được nền tảng điều phối sử dụng để trả lời ba câu hỏi khác nhau. Dù nền tảng gọi bằng tên khác, nhóm nên giữ đúng ngữ nghĩa.

| Kiểm tra | Câu hỏi | Khi thất bại | Điều cần tránh |
|---|---|---|---|
| Startup probe | Ứng dụng đã hoàn tất giai đoạn khởi tạo ban đầu chưa? | Nền tảng có thể kết luận lần khởi động thất bại và khởi động lại theo chính sách | Đặt ngưỡng quá ngắn khiến ứng dụng khởi tạo chậm bị restart liên tục |
| Readiness probe | Instance có thể nhận thêm request hoặc message mới ngay lúc này không? | Nền tảng loại instance khỏi endpoint nhận traffic hoặc không phân phối công việc mới | Trả thành công khi đang khởi tạo, draining hoặc không đủ khả năng phục vụ |
| Liveness probe | Process còn hoạt động và có thể tiếp tục tiến triển không? | Nền tảng khởi động lại container/process theo chính sách | Kiểm tra sâu mọi dependency khiến sự cố chung tạo restart storm |

### Startup probe: bảo vệ giai đoạn khởi tạo

Startup probe phù hợp với ứng dụng có thời gian khởi động dài, cần nạp cache, biên dịch, khôi phục trạng thái cục bộ hoặc thực hiện khởi tạo có kiểm soát. Trong Kubernetes, khi cấu hình `startupProbe`, kubelet chưa chạy liveness và readiness probe cho đến khi startup probe thành công. Nhờ đó, liveness có thể dùng ngưỡng ổn định cho hoạt động bình thường mà không giết ứng dụng trong lúc khởi động hợp lệ.

Startup probe nên chuyển sang thành công khi ứng dụng đã hoàn tất các bước khởi tạo cần thiết để bắt đầu đánh giá readiness. Không nên dùng nó như một phép thử toàn diện cho mọi dependency trong suốt vòng đời. Nếu khởi tạo thất bại vì cấu hình sai không thể phục hồi, ứng dụng nên thoát với log rõ ràng thay vì chờ hết thời gian dài.

### Readiness probe: quyết định nhận traffic

Readiness là điều kiện để instance tham gia phục vụ. Trước khi ready, instance không nên nhận request nghiệp vụ hoặc message mới từ cơ chế phân phối được quản lý. Readiness có thể phụ thuộc vào trạng thái nội bộ, ví dụ server đã bind port, route đã đăng ký, cache tối thiểu đã nạp, pool đã sẵn sàng và dependency thiết yếu có thể được sử dụng.

Readiness có thể chuyển false trong khi process vẫn khỏe. Ví dụ, instance đang drain, đạt giới hạn concurrency, đang khôi phục trạng thái hoặc tạm mất database thiết yếu. Khi đó, nền tảng cần ngừng gửi thêm công việc đến instance để giảm lỗi và cho phép nó phục hồi.

Không nên để readiness phụ thuộc vào tất cả hệ thống bên ngoài một cách máy móc. Nếu một dependency không thiết yếu bị lỗi nhưng API vẫn phục vụ được các chức năng chính, đánh dấu toàn bộ instance unready có thể loại hết replica khỏi load balancer. Ngược lại, nếu một dependency là bắt buộc để xử lý mọi request hợp lệ, readiness cần phản ánh việc không thể sử dụng dependency đó. Quyết định phải dựa trên hợp đồng chức năng và tác động người dùng.

### Liveness probe: quyết định có cần restart

Liveness phát hiện process bị treo hoặc không thể tiến triển dù vẫn còn tồn tại. Kiểm tra nên nhẹ, nhanh và tập trung vào sức khỏe cục bộ của ứng dụng, ví dụ event loop còn phản hồi, deadlock quan trọng không xảy ra hoặc internal watchdog vẫn cập nhật.

Không nên để liveness thất bại chỉ vì database, broker hoặc API bên ngoài tạm thời không khả dụng. Nếu tất cả replica cùng phụ thuộc vào một database đang gặp sự cố và liveness của mỗi replica kiểm tra database, nền tảng có thể restart toàn bộ replica liên tục. Điều này làm tăng tải khởi tạo, tạo thêm kết nối và kéo dài sự cố. Readiness thường phù hợp hơn để phản ánh việc instance tạm thời không thể phục vụ do dependency.

Nếu ứng dụng thực sự bị treo vì một dependency hoặc thread pool bị kẹt và không thể phục hồi, liveness có thể phát hiện qua chỉ báo tiến triển nội bộ. Tiêu chí phải được kiểm chứng để tránh biến một lỗi bên ngoài thành vòng lặp restart.

## Thiết kế endpoint health check

Với HTTP service, có thể cung cấp các endpoint riêng, chẳng hạn `/health/startup`, `/health/ready` và `/health/live`. Tên endpoint không quan trọng bằng hợp đồng và cách nền tảng sử dụng kết quả.

Một health endpoint tốt cần:

- Phản hồi nhanh, có timeout rõ ràng và không tạo tải đáng kể lên dependency.
- Không trả dữ liệu nhạy cảm, cấu hình bí mật, stack trace hoặc thông tin nội bộ không cần thiết.
- Phân biệt lỗi khởi tạo, không sẵn sàng và process không còn hoạt động đúng.
- Có hành vi xác định khi telemetry hoặc dependency chưa phản hồi.
- Không thực hiện thao tác ghi dữ liệu hoặc side effect mỗi lần probe được gọi.
- Có thể kiểm thử từ đúng network path và identity mà nền tảng sử dụng.

Health check không nên chỉ kiểm tra rằng port đang mở. Một process có thể bind port nhưng chưa đăng ký route, chưa nạp cấu hình hoặc chưa sẵn sàng xử lý. Ngược lại, endpoint health quá sâu có thể tự tạo tải và làm tình trạng quá tải nghiêm trọng hơn. Giữ phép kiểm tra nhỏ và phù hợp với câu hỏi cần trả lời.

Ví dụ hợp đồng phản hồi:

| Endpoint | HTTP thành công khi | Thất bại khi |
|---|---|---|
| `/health/startup` | Các bước khởi tạo bắt buộc đã hoàn tất | Đang khởi tạo hoặc khởi tạo thất bại |
| `/health/ready` | Instance được phép nhận request mới | Chưa khởi tạo, đang drain hoặc không đáp ứng điều kiện phục vụ thiết yếu |
| `/health/live` | Process còn tiến triển và có thể tiếp tục chạy | Process bị treo hoặc trạng thái nội bộ không thể tự phục hồi |

Không công khai endpoint chẩn đoán sâu ra internet nếu không cần thiết. Có thể đặt health endpoint trong mạng nội bộ hoặc giới hạn bằng network policy. Tuy nhiên, bảo vệ endpoint không được khiến kubelet hoặc hệ thống giám sát không thể gọi nó theo cấu hình đã duyệt.

## Cấu hình probe trong Kubernetes

Ví dụ sau minh họa cách cấu hình ba probe cho một container HTTP. Các ngưỡng chỉ mang tính minh họa; cần đo thời gian khởi động, độ trễ endpoint và đặc tính ứng dụng trước khi chọn giá trị production.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: example-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: example-api
  template:
    metadata:
      labels:
        app: example-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: example-api:release
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 1
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
```

Trong ví dụ, startup probe có thể cho phép khoảng ba phút kiểm tra trước khi thất bại theo chu kỳ và ngưỡng đã cấu hình. Khi startup probe thành công, readiness và liveness bắt đầu hoạt động. Readiness nhạy hơn để loại một instance khỏi traffic sau một số lần kiểm tra thất bại; liveness có ngưỡng rộng hơn để tránh restart vì một lần phản hồi chậm. Các giá trị cần điều chỉnh theo phép đo thực tế, không sao chép nguyên mẫu cho mọi dịch vụ.

Với gRPC, TCP hoặc exec probe, chọn loại kiểm tra phù hợp. TCP chỉ xác nhận kết nối có thể mở, không xác nhận ứng dụng đã sẵn sàng xử lý nghiệp vụ. Exec probe có thể kiểm tra trạng thái cục bộ nhưng lệnh phải nhẹ, có timeout và không phụ thuộc công cụ không có trong image. gRPC health protocol cần được cấu hình nhất quán giữa ứng dụng và kubelet.

## Dừng an toàn và drain công việc

Dừng an toàn là quá trình kết thúc có trật tự khi nhận yêu cầu terminate, scale in, rollout, bảo trì hoặc shutdown node. Mục tiêu là ngừng nhận việc mới, hoàn tất hoặc bàn giao việc đang xử lý, lưu trạng thái cần thiết, giải phóng tài nguyên và thoát trước deadline của nền tảng.

Một trình tự điển hình:

1. Nhận tín hiệu dừng hoặc lệnh drain.
2. Chuyển readiness sang false để ngừng nhận công việc mới.
3. Ngừng nhận request mới, ngừng nhận message hoặc tạm dừng consumer.
4. Chờ lưu lượng được rút khỏi instance và hoàn tất request đang xử lý trong giới hạn cho phép.
5. Commit hoặc rollback transaction theo quy tắc nghiệp vụ; ack message chỉ sau khi xử lý thành công.
6. Flush log, metric, trace và dữ liệu trạng thái cần lưu.
7. Đóng connection pool, client, listener, thread và giải phóng lock/lease.
8. Thoát process trước khi hết thời gian grace period.

Thứ tự một số bước có thể thay đổi theo kiến trúc. Ví dụ, worker nên dừng poll message mới trước khi chờ tác vụ đang chạy. API cần ngừng nhận request mới nhưng vẫn giữ server và dependency hoạt động để hoàn tất request đang xử lý. Nếu đóng database pool quá sớm, các request còn lại có thể thất bại giữa chừng.

### Drain request đang xử lý

Khi chuyển sang draining, ứng dụng cần ngừng nhận request mới ở tầng server hoặc middleware. Request đã được nhận có thể tiếp tục trong giới hạn timeout và deadline đã định nghĩa. Không nên chờ vô hạn vì một client không gửi đủ dữ liệu hoặc một dependency không phản hồi.

Xác định rõ:

- Thời gian tối đa cho request đang chạy.
- Cách xử lý request streaming, WebSocket, long polling và kết nối lâu dài.
- Cách thông báo cho client retry nếu request chưa được xử lý.
- Quy tắc idempotency để client retry không tạo giao dịch trùng.
- Thời điểm đóng listener và connection pool.

Với request không thể hoàn tất trước deadline, trả lỗi hoặc đóng kết nối theo hợp đồng đã định nghĩa. Nếu thao tác có thể được retry, dùng idempotency key hoặc cơ chế deduplication để tránh tác dụng phụ lặp lại.

### Drain worker và message consumer

Worker cần dừng nhận message mới trước khi kết thúc. Với message đang xử lý, chỉ ack sau khi kết quả đã được commit bền vững. Nếu deadline đến trước khi xử lý xong, không ack message; broker có thể giao lại theo cơ chế visibility timeout hoặc lease. Handler phải chịu được redelivery và tránh ghi dữ liệu trùng.

Nếu worker có batch, cần xác định có thể hoàn tất batch, lưu checkpoint hay trả lại phần chưa xử lý. Với partition hoặc consumer group, dừng cần giải phóng lease và cho phép thành viên khác nhận partition. Kiểm tra rebalance có làm tăng độ trễ hoặc tạo khoảng trống xử lý hay không.

### Giải phóng lock, lease và tài nguyên

Nếu instance giữ leader lease, distributed lock hoặc ownership của một shard, cần nhả theo giao thức an toàn hoặc để lease hết hạn theo thiết kế. Không xóa lock một cách mù quáng khi chưa biết tiến trình khác đã tiếp quản hay chưa. Các thao tác giải phóng phải idempotent để có thể chạy lại khi shutdown bị gọi nhiều lần.

Đóng connection, thread pool, file handle, socket và client theo thứ tự tránh tạo lỗi mới. Flush telemetry trước khi tắt exporter nhưng cần đặt timeout để shutdown không bị treo vì hệ thống quan sát đang lỗi.

## Tín hiệu dừng và thời gian grace period

Trong môi trường Linux/container, process thường nhận `SIGTERM` trước khi bị buộc kết thúc bằng `SIGKILL` khi hết thời gian grace. Ứng dụng cần đăng ký signal handler hoặc hook shutdown để chuyển sang draining và hoàn tất công việc. Handler không nên thực hiện công việc dài trực tiếp trong signal handler cấp thấp; hãy chuyển yêu cầu sang cơ chế shutdown của runtime.

Trong Kubernetes, khi Pod bị terminate, nền tảng bắt đầu quá trình loại endpoint khỏi service routing và thực hiện `preStop` hook nếu có; sau đó container nhận tín hiệu dừng. Thời gian thực hiện `preStop` được tính trong `terminationGracePeriodSeconds`. Khi grace period hết, tiến trình còn chạy có thể bị kết thúc cưỡng bức. Vì vậy, tổng thời gian drain, hoàn tất request, đóng tài nguyên và hook phải nằm trong ngân sách thời gian này.

Không dựa vào một khoảng `sleep` tùy tiện để hy vọng mọi proxy đã cập nhật endpoint. Nếu cần thời gian lan truyền, đo hành vi của ingress, service mesh và load balancer, sau đó cấu hình khoảng chờ có căn cứ. Ứng dụng vẫn phải từ chối công việc mới sau khi vào draining vì không thể giả định mọi thành phần định tuyến cập nhật đồng thời.

Ví dụ cấu hình lifecycle cho Kubernetes:

```yaml
spec:
  terminationGracePeriodSeconds: 60
  containers:
    - name: api
      lifecycle:
        preStop:
          httpGet:
            path: /internal/drain
            port: http
```

Endpoint `/internal/drain` trong ví dụ cần chuyển ứng dụng sang trạng thái draining và trả về nhanh sau khi trạng thái đã được ghi nhận. Ứng dụng tiếp tục xử lý shutdown khi nhận tín hiệu terminate. Thời gian chạy hook nằm trong grace period, vì vậy không được để hook chờ vô hạn. Endpoint nội bộ này cần được giới hạn truy cập phù hợp.

Với VM hoặc systemd, có thể dùng `ExecStop`, `TimeoutStopSec` và cơ chế nhận tín hiệu của service. Với nền tảng khác, tìm hiểu chính xác thứ tự lifecycle, thời gian chờ và hành vi khi deadline hết. Không giả định mọi runtime gửi tín hiệu hoặc gọi hook theo cùng một trình tự.

## Lập ngân sách thời gian shutdown

Thời gian dừng phải dựa trên công việc thực tế cần drain. Một cách ước lượng là:

\[
T_{shutdown}=T_{drain}+T_{finish}+T_{flush}+T_{close}+T_{margin}
\]

Trong đó:

- `T_drain`: thời gian ngừng nhận công việc mới và để routing cập nhật.
- `T_finish`: thời gian tối đa cho request, transaction hoặc message đang xử lý.
- `T_flush`: thời gian ghi log, metric, trace và checkpoint.
- `T_close`: thời gian đóng connection, client và tài nguyên.
- `T_margin`: khoảng dự phòng cho scheduler, network và biến động thời gian.

Đây là mô hình lập kế hoạch, không phải công thức bảo đảm. Cần đo phân vị thời gian shutdown trong thử nghiệm và kiểm tra ở tải đại diện. Nếu công việc dài hơn grace period, thiết kế phải có checkpoint, chia nhỏ công việc, lease hoặc cơ chế chuyển tiếp. Chỉ tăng grace period không giải quyết được một tác vụ có thể treo vô hạn.

## Ví dụ xử lý lifecycle cho API và worker

### API nhận giao dịch

Khi process bắt đầu, API kiểm tra cấu hình, nạp chứng thư, mở connection pool và đăng ký route. Startup probe chuyển thành công khi khởi tạo nội bộ hoàn tất. Readiness chỉ chuyển thành công khi API có thể xử lý hành trình giao dịch thiết yếu. Liveness kiểm tra event loop hoặc watchdog nội bộ.

Khi database tạm thời không khả dụng, readiness có thể chuyển false nếu mọi giao dịch đều cần database. Liveness vẫn thành công nếu process còn hoạt động và có thể phục hồi khi database trở lại. Nếu API hỗ trợ chức năng đọc cache không cần database, nhóm cần quyết định liệu chế độ suy giảm đó có đủ điều kiện nhận traffic hay không và xử lý lỗi theo hợp đồng.

Khi nhận `SIGTERM`, API đặt trạng thái draining, readiness false, ngừng nhận request mới và chờ request hiện tại. Sau thời gian tối đa, request chưa hoàn tất được kết thúc theo chính sách timeout; ứng dụng flush telemetry, đóng pool và thoát. Client có thể retry các request an toàn dựa trên idempotency key.

### Worker tiêu thụ message

Worker khởi tạo cấu hình, xác thực với broker, tạo handler và xác nhận các dependency cần thiết. Readiness chỉ thành công khi consumer có thể nhận partition hoặc message theo mô hình broker. Liveness theo dõi tiến triển nội bộ, chẳng hạn heartbeat hoặc watchdog của worker, thay vì chỉ kiểm tra broker có trả lời mỗi lần probe hay không.

Khi dừng, worker ngừng poll hoặc fetch message mới, chờ message đang xử lý trong giới hạn, commit kết quả rồi ack. Nếu không thể hoàn tất trước deadline, worker không ack và để broker giao lại. Handler sử dụng idempotency hoặc deduplication để xử lý redelivery an toàn. Cuối cùng, worker rời consumer group, flush telemetry và đóng kết nối.

## Kiểm thử điều kiện khởi động và dừng an toàn

Không thể xác nhận lifecycle chỉ bằng cách đọc manifest hoặc nhìn trạng thái Pod `Running`. Cần kiểm thử các tình huống thành công và thất bại có kiểm soát, đồng thời lưu bằng chứng về thời gian và hành vi thực tế.

| Tình huống | Cách kiểm thử | Kết quả mong đợi |
|---|---|---|
| Thiếu cấu hình bắt buộc | Bỏ một biến cấu hình thiết yếu trong môi trường thử | Startup thất bại rõ ràng; log chỉ ra tên cấu hình, không lộ secret |
| Dependency khởi động chậm | Làm chậm database hoặc broker trong giới hạn thử nghiệm | Retry có backoff; readiness false cho đến khi đủ điều kiện; không restart storm |
| Dependency không khả dụng | Từ chối kết nối đến dependency thiết yếu | Ứng dụng thể hiện trạng thái không sẵn sàng hoặc fail fast theo thiết kế; có alert phù hợp |
| Khởi tạo kéo dài | Tạo dữ liệu/cache khởi tạo có kích thước đại diện | Startup probe cho đủ thời gian; liveness không restart sớm |
| Process bị treo | Tạo tình huống deadlock hoặc ngừng watchdog trong môi trường thử | Liveness phát hiện sau ngưỡng; instance được restart theo chính sách |
| Instance quá tải | Tạo concurrency hoặc queue depth vượt ngưỡng đã định | Readiness hoặc admission control giảm nhận việc; liveness không restart chỉ vì quá tải tạm thời |
| Rollout/scale in | Thay thế Pod hoặc dừng VM trong khi có request đang chạy | Instance drain, ngừng nhận việc mới, request trong giới hạn được hoàn tất hoặc retry an toàn |
| Worker đang xử lý message | Gửi yêu cầu terminate trong khi handler đang chạy | Message được commit/ack đúng thứ tự hoặc redeliver an toàn; không mất message |
| Shutdown vượt deadline | Làm một handler kéo dài hơn grace period | Có timeout và hành vi kết thúc xác định; không treo vô hạn; dữ liệu không bị xác nhận thành công sai |
| Dừng lặp lại | Gửi nhiều yêu cầu shutdown hoặc hook được gọi lại | Quy trình idempotent, không đóng tài nguyên nhiều lần gây lỗi nghiêm trọng |

Các thử nghiệm fault injection cần giới hạn phạm vi, có người giám sát và điều kiện dừng. Không tạo lỗi trên production nếu chưa có kế hoạch và phê duyệt phù hợp. Có thể dùng môi trường staging, test cluster hoặc canary an toàn để kiểm chứng những hành vi phụ thuộc nền tảng.

## Quan sát và cảnh báo cho lifecycle

Các trạng thái khởi động và dừng cần có tín hiệu để người trực biết instance đang chờ, lỗi hay bị drain. Các metric hữu ích gồm:

- Thời gian từ process start đến startup complete và ready.
- Số lần startup thất bại, liveness restart và readiness transition.
- Số instance chưa ready theo service, zone hoặc phiên bản.
- Thời gian drain và shutdown, bao gồm phân vị cao.
- Số request hoặc message đang xử lý khi shutdown bắt đầu.
- Số request bị timeout, connection reset hoặc retry trong rollout.
- Số message redelivery, consumer rebalance và checkpoint thất bại.
- Số lần shutdown vượt grace period hoặc bị kết thúc cưỡng bức.

Log lifecycle nên ghi timestamp, instance identity, release version, trạng thái trước/sau, nguyên nhân chuyển trạng thái và thời gian thực hiện. Tránh log mỗi lần probe thành công ở tần suất cao vì có thể tạo nhiễu. Cảnh báo nên tập trung vào dấu hiệu có ảnh hưởng, chẳng hạn nhiều instance không ready kéo dài, restart tăng bất thường, rollout gây tăng lỗi, shutdown vượt deadline hoặc message redelivery tăng mạnh.

Khi probe thất bại, cần có runbook trả lời: kiểm tra log khởi động ở đâu, dependency nào liên quan, cấu hình nào vừa đổi, cách xác định restart loop, cách rollback phiên bản và cách giữ dịch vụ ở trạng thái an toàn. Với shutdown không hoàn tất, kiểm tra request/handler dài, deadlock, flush telemetry, hook chậm và grace period có đủ hay không.

## Tích hợp vào Operational Readiness Review

Trong ORR, nhóm cần cung cấp bằng chứng cho cả startup, readiness, liveness và graceful shutdown. Người đánh giá nên hỏi:

1. Các cấu hình và dependency thiết yếu có được xác minh trước khi nhận traffic không?
2. Startup probe có phản ánh hoàn tất khởi tạo và cho phép thời gian hợp lý không?
3. Readiness có loại instance chưa sẵn sàng hoặc đang draining khỏi traffic không?
4. Liveness có phát hiện process bị treo mà không restart toàn cụm khi dependency chung gặp lỗi không?
5. Health endpoint có nhẹ, có timeout và không làm lộ thông tin nhạy cảm không?
6. Ứng dụng xử lý dependency chậm hoặc không khả dụng theo chiến lược đã định không?
7. Khi scale in hoặc rollout, API và worker có ngừng nhận việc mới, hoàn tất hoặc bàn giao việc đang xử lý không?
8. Grace period có dựa trên số đo, bao gồm thời gian hook và khoảng dự phòng không?
9. Các tình huống dừng cưỡng bức, redelivery và retry có được kiểm thử an toàn không?
10. Dashboard, cảnh báo, runbook và owner cho các lỗi lifecycle đã được xác định chưa?

Bằng chứng có thể gồm manifest đã triển khai, cấu hình probe, kết quả kiểm thử dependency chậm, log startup, số đo drain, báo cáo rollout, bản ghi worker redelivery và kết quả diễn tập shutdown. Cần ghi rõ phiên bản ứng dụng, môi trường, tải và điều kiện thử để người đánh giá hiểu kết quả áp dụng đến đâu.

Nếu ứng dụng chưa có readiness đáng tin cậy, không thể drain công việc hoặc có nguy cơ mất dữ liệu khi terminate, đây là khoảng trống readiness cần được xử lý trước khi phát hành theo mức độ quan trọng của dịch vụ. Nếu có ngoại lệ, phải nêu người chấp nhận, biện pháp giảm thiểu, phạm vi rollout và điều kiện dừng.

## Checklist xác minh lifecycle

- [ ] Cấu hình bắt buộc, secret reference, danh tính và quyền được xác minh an toàn khi khởi động.
- [ ] Dependency được phân loại thiết yếu/tùy chọn; retry có timeout, backoff và giới hạn.
- [ ] Startup probe phản ánh hoàn tất khởi tạo và không restart ứng dụng khởi động chậm hợp lệ.
- [ ] Readiness chỉ thành công khi instance có thể nhận công việc mới và chuyển false khi draining.
- [ ] Liveness kiểm tra tiến triển cục bộ, không phụ thuộc mọi hệ thống bên ngoài.
- [ ] Health endpoint phản hồi nhanh, không tạo side effect và không tiết lộ dữ liệu nhạy cảm.
- [ ] Schema/migration có quy trình riêng và tương thích trong giai đoạn rollout.
- [ ] API ngừng nhận request mới và drain request đang chạy trong giới hạn thời gian.
- [ ] Worker ngừng poll, xử lý ack/commit và redelivery theo nguyên tắc an toàn.
- [ ] Lock, lease, connection, thread và telemetry được giải phóng có kiểm soát.
- [ ] Grace period bao gồm hook, drain, finish, flush, close và khoảng dự phòng.
- [ ] Có kiểm thử startup chậm, dependency lỗi, process treo, rollout, scale in và shutdown timeout.
- [ ] Có metric, alert, runbook, owner và bằng chứng kiểm thử gắn với release candidate.

Mục không áp dụng cần có lý do, còn mục được đánh dấu đạt phải liên kết với bằng chứng. Không kết luận sẵn sàng chỉ vì container ở trạng thái `Running` hoặc endpoint health trả HTTP 200; phải xác minh đúng hợp đồng mà nền tảng sử dụng.

## Những sai lầm thường gặp

- **Dùng một endpoint cho mọi loại probe:** startup, readiness và liveness trả lời những câu hỏi khác nhau. Tách hợp đồng hoặc ít nhất tách logic để nền tảng có thể hành động đúng.
- **Readiness luôn trả thành công:** instance chưa nạp cấu hình hoặc đang drain vẫn có thể nhận traffic. Gắn trạng thái với khả năng phục vụ thật.
- **Liveness kiểm tra database và mọi dependency:** sự cố chung có thể gây restart storm. Dùng readiness cho điều kiện phục vụ và liveness cho tiến triển của process.
- **Probe thực hiện truy vấn nặng:** health check tự tạo tải, làm dependency yếu hơn và gây timeout dây chuyền. Giữ kiểm tra nhẹ, có timeout và cache trạng thái khi phù hợp.
- **Khởi động chờ dependency vô hạn:** instance không bao giờ ready và log khó phân biệt lỗi. Dùng retry có giới hạn, backoff và trạng thái chờ rõ ràng.
- **Migration chạy đồng thời ở mọi replica:** tạo race condition, khóa hoặc thay đổi schema không tương thích. Điều phối migration như một bước triển khai riêng.
- **Thoát ngay khi nhận SIGTERM:** request hoặc message đang xử lý có thể mất. Chuyển sang draining và hoàn tất hoặc bàn giao công việc trong deadline.
- **Ack message trước khi commit kết quả:** worker bị dừng có thể làm mất công việc. Chỉ ack sau khi kết quả bền vững và thiết kế handler chịu được redelivery.
- **Grace period chỉ dựa trên phỏng đoán:** process bị SIGKILL trước khi flush hoặc hoàn tất. Đo thời gian shutdown và dành khoảng dự phòng.
- **Dựa hoàn toàn vào preStop hoặc sleep:** routing có thể cập nhật chậm khác nhau và hook tiêu thụ grace period. Ứng dụng phải tự chuyển trạng thái draining và từ chối công việc mới.
- **Không kiểm thử shutdown trong lúc có tải:** lỗi chỉ xuất hiện khi rollout hoặc scale in. Thử terminate có kiểm soát trong lúc request và message đang chạy.

Khởi động có kiểm soát, probe đúng ngữ nghĩa và dừng an toàn giúp nền tảng điều phối instance mà không đưa thành phần chưa sẵn sàng vào phục vụ hoặc làm mất công việc khi thay thế. Khi các hành vi này được đo, kiểm thử và ghi thành bằng chứng, nhóm có thể đưa ra quyết định phát hành và bàn giao vận hành dựa trên năng lực thực tế của dịch vụ.
