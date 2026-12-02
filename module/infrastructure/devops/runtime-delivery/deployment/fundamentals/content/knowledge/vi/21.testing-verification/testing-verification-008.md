# Kiểm thử quá trình dừng, thay thế và hoàn tác

Một lần triển khai không kết thúc ở thời điểm phiên bản mới được tạo. Instance cũ phải rời hệ thống có kiểm soát, request đang xử lý cần được hoàn tất hoặc chuyển giao, traffic phải ngừng gửi đến endpoint sắp dừng, và phiên bản mới phải chứng minh rằng nó có thể phục vụ. Nếu rollout thất bại, nhóm cần biết cách dừng tiến trình, chuyển về phiên bản ổn định và xác minh rằng cả ứng dụng lẫn dữ liệu vẫn nhất quán.

Kiểm thử shutdown, replacement và rollback xác nhận toàn bộ quá trình chuyển tiếp này hoạt động như thiết kế. Nó bao gồm đường đi bình thường, tình huống lỗi, thời điểm hủy và các tác động tới dependency. Trong **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, đây là bước xác minh thiết yếu để chứng minh chiến lược rollout có thể duy trì dịch vụ và phục hồi được khi phiên bản mới không đạt yêu cầu.

## 1. Ba hoạt động cần kiểm thử

Ba hoạt động có liên quan nhưng có mục tiêu khác nhau:

- **Shutdown:** dừng một instance hoặc workload và giải phóng tài nguyên mà không làm mất request, job hoặc dữ liệu đang xử lý.
- **Replacement:** tạo instance mới, xác minh trạng thái sẵn sàng, chuyển traffic và loại bỏ instance cũ theo đúng thứ tự.
- **Rollback:** khôi phục phiên bản hoặc cấu hình đã biết là ổn định khi release mới không đạt tiêu chí, đồng thời xử lý các thay đổi dữ liệu và side effect đã phát sinh.

Kiểm thử chỉ xác nhận Pod mới ở trạng thái Ready là chưa đủ. Pod cũ có thể bị kết thúc đột ngột; request đang chạy có thể bị reset; consumer có thể nhận cùng message hai lần; hoặc rollback ứng dụng có thể không tương thích với schema mới.

Một kế hoạch kiểm thử cần kiểm tra cả trạng thái của controller, lưu lượng người dùng, dữ liệu và các dependency bên ngoài.

## 2. Xác định tiêu chí thành công trước khi thử nghiệm

Trước khi chạy thử, nhóm cần xác định kết quả có thể đo được. Các tiêu chí nên bao gồm:

- Không có request bị mất vượt quá mức lỗi đã chấp nhận trong cửa sổ thay thế.
- Request đang xử lý được hoàn tất trong ngân sách thời gian hoặc được retry an toàn.
- Endpoint của instance đang dừng được loại khỏi routing trước khi process kết thúc.
- Instance mới chỉ nhận traffic sau khi vượt qua readiness.
- Số replica sẵn sàng không thấp hơn mức tối thiểu theo chính sách rollout.
- Job và message không bị mất; nếu được giao lại thì consumer xử lý idempotent.
- Database connection được đóng hoặc trả về pool đúng cách.
- Rollback đưa traffic về phiên bản ổn định trong thời gian mục tiêu.
- Dữ liệu đã ghi trong giai đoạn chuyển tiếp vẫn được phiên bản khôi phục đọc đúng.
- Audit, logs và metrics đủ để xác định phiên bản nào đã xử lý request.

Nên định nghĩa các ngưỡng cụ thể như error rate, p95/p99 latency, thời gian drain, số lần retry, replication lag và thời gian phục hồi. Tránh chỉ dùng tiêu chí chung như “không downtime” nếu không có cách đo và giới hạn rõ ràng.

## 3. Shutdown graceful và shutdown đột ngột

**Graceful shutdown** cho ứng dụng thời gian để ngừng nhận công việc mới, hoàn tất công việc đang chạy, đóng kết nối và thoát trước deadline. **Abrupt shutdown** kết thúc process ngay hoặc trước khi ứng dụng kịp dọn dẹp.

Graceful shutdown thường cần các bước:

1. Nhận tín hiệu kết thúc hoặc thông báo lifecycle.
2. Chuyển trạng thái ứng dụng sang draining.
3. Ngừng nhận request mới hoặc ngừng nhận message mới.
4. Chờ load balancer, Service hoặc gateway ngừng gửi traffic.
5. Hoàn tất request, transaction và job đang chạy trong thời hạn cho phép.
6. Đóng listener, connection pool và tài nguyên nền.
7. Thoát process trước khi hết thời gian grace.

Shutdown đột ngột vẫn có thể xảy ra khi node mất điện, process crash, OOM kill hoặc bị cưỡng chế kết thúc sau deadline. Ứng dụng cần bảo đảm dữ liệu được commit hoặc rollback theo transaction, message có thể được giao lại an toàn và request không tạo side effect trùng lặp.

Không thể dựa vào graceful shutdown như bảo đảm duy nhất. Hệ thống phải chịu được việc process biến mất ở bất kỳ thời điểm nào.

## 4. Thứ tự ngừng nhận traffic và kết thúc process

Một lỗi phổ biến là gửi SIGTERM và để process thoát ngay trong khi load balancer vẫn còn gửi request. Một số hệ thống cần thời gian để endpoint cập nhật và routing hội tụ.

Thứ tự nên được thiết kế rõ:

1. Đánh dấu instance không còn nhận traffic mới.
2. Chờ trạng thái endpoint hoặc routing được cập nhật.
3. Giữ listener hoặc connection hiện tại đủ lâu để request đang chạy hoàn tất.
4. Từ chối hoặc chuyển hướng các request mới còn đến trong giai đoạn chuyển tiếp.
5. Đóng listener và thoát process.

Trong Kubernetes, khi Pod bị xóa, endpoint có thể được cập nhật đồng thời với lifecycle termination. Chi tiết thời điểm và thứ tự quan sát được phụ thuộc EndpointSlice, kube-proxy, ingress/gateway, service mesh và ứng dụng. Không nên giả định mọi proxy đều ngừng gửi traffic ngay khi Pod bắt đầu Terminating.

Có thể dùng readiness để loại Pod khỏi Service trước khi shutdown hoàn tất, hoặc triển khai cơ chế drain riêng. Cần thử nghiệm với đúng loại load balancer và network path đang chạy production.

## 5. SIGTERM, SIGKILL và thời gian grace

Trên Linux, SIGTERM là tín hiệu yêu cầu process kết thúc; ứng dụng có thể bắt tín hiệu này và thực hiện graceful shutdown. SIGKILL kết thúc process ngay và không thể bị bắt hoặc xử lý.

Trong Kubernetes, khi Pod bị terminate, kubelet thực hiện lifecycle shutdown theo chính sách của Pod, gửi tín hiệu kết thúc tới process trong container (thường là SIGTERM), chờ trong terminationGracePeriodSeconds, rồi có thể gửi SIGKILL nếu process chưa thoát. Thời gian grace là ngân sách tổng cho quá trình kết thúc, không phải thời gian riêng cho từng bước ứng dụng.

Nhóm cần kiểm tra:

- Process chính có nhận tín hiệu hay không.
- PID 1 trong container có chuyển tiếp tín hiệu tới process ứng dụng không.
- Ứng dụng có deadline shutdown nội bộ không.
- Thời gian drain có nằm trong termination grace period không.
- Có sidecar cần shutdown theo thứ tự đặc biệt không.
- Điều gì xảy ra nếu process không thoát trước deadline.

Nếu shell wrapper làm PID 1 mà không chuyển tiếp tín hiệu đúng cách hoặc không dùng exec để thay thế process, ứng dụng có thể không nhận SIGTERM như mong đợi. Cần kiểm tra entrypoint và cách khởi chạy container.

## 6. Readiness, liveness và startup probe trong quá trình thay thế

Các probe phục vụ những mục đích khác nhau:

- **Startup probe:** cho ứng dụng thời gian khởi động; liveness và readiness chưa được đánh giá cho đến khi startup probe thành công.
- **Readiness probe:** xác định instance có thể nhận traffic hay chưa.
- **Liveness probe:** xác định process có cần được khởi động lại vì không còn hoạt động đúng hay không.

Khi bắt đầu drain, ứng dụng có thể chủ động trả readiness thất bại để được loại khỏi endpoint. Không nên làm liveness thất bại chỉ vì ứng dụng đang shutdown bình thường; điều đó có thể kích hoạt restart hoặc tạo nhiễu trong giai đoạn kết thúc.

Probe cần được kiểm thử với:

- Startup chậm hơn bình thường.
- Dependency tạm thời không sẵn sàng.
- Instance đang drain nhưng vẫn hoàn tất request hiện tại.
- Readiness endpoint không truy cập được.
- Process bị treo và cần liveness restart.
- Probe timeout hoặc bị quá tải khi node chịu áp lực.

Readiness thành công không bảo đảm mọi nghiệp vụ đều khỏe. Sau khi replacement, cần smoke test hoặc synthetic check cho các luồng quan trọng.

## 7. Kubernetes lifecycle hook và preStop

Kubernetes hỗ trợ lifecycle hook như preStop để chạy hành động trước khi container kết thúc. Hook có thể dùng để báo ứng dụng chuyển sang draining hoặc chờ một khoảng thời gian phục vụ quá trình cập nhật endpoint.

Ví dụ minh họa:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
spec:
  replicas: 4
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: app
          image: registry.example.com/order-api@sha256:VERIFIED_DIGEST
          ports:
            - containerPort: 8080
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain
                port: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
            periodSeconds: 3
            failureThreshold: 1
~~~

VERIFIED_DIGEST là giá trị minh họa cần được thay bằng digest đã xác minh. Endpoint /internal/drain là API do ứng dụng cung cấp; Kubernetes không tự tạo endpoint này. Hook phải hoàn tất trong thời gian grace còn lại, vì thời gian chạy hook cũng tiêu thụ ngân sách termination. Cần bảo đảm endpoint drain được bảo vệ và không thể bị gọi tùy tiện từ bên ngoài.

Không nên thêm một delay dài như giải pháp mặc định. Delay có thể giúp routing hội tụ trong một số kiến trúc, nhưng cũng kéo dài thời gian giữ tài nguyên và không chứng minh endpoint đã thực sự ngừng nhận traffic. Tốt hơn là ứng dụng hoặc probe cung cấp tín hiệu trạng thái có thể kiểm tra.

## 8. Connection draining cho HTTP, gRPC và WebSocket

Các giao thức và kiểu kết nối có vòng đời khác nhau:

- **HTTP/1.1:** request đang xử lý cần hoàn tất; keep-alive connection có thể tiếp tục gửi request nếu server chưa đóng hoặc giới hạn connection.
- **HTTP/2 và gRPC:** một connection có thể chứa nhiều stream; server cần ngừng nhận stream mới và cho stream hiện tại hoàn tất theo deadline.
- **WebSocket:** kết nối tồn tại lâu; cần thông báo client reconnect hoặc đóng với mã và lý do phù hợp.
- **Server-Sent Events:** stream có thể kéo dài; client cần cơ chế reconnect và tiếp tục từ vị trí hợp lệ nếu hỗ trợ.

Kiểm thử nên tạo request ngắn, request dài, connection keep-alive, stream gRPC và WebSocket trong lúc drain. Xác minh request mới không đến instance đã rút khỏi routing, request đang chạy hoàn tất hoặc nhận lỗi có thể retry, và client reconnect được đến phiên bản còn hoạt động.

Nếu có sticky session, nhóm cần xác minh phiên được chuyển hoặc tái tạo như thế nào. Không nên giả định load balancer có thể di chuyển một connection TCP đang mở sang instance khác.

## 9. Shutdown worker và consumer của message queue

Worker cần dừng nhận message mới trước khi kết thúc. Với consumer có acknowledgement, quy trình thường là:

1. Ngừng poll hoặc nhận message mới.
2. Hoàn tất message đang xử lý trong giới hạn thời gian.
3. Commit offset hoặc gửi acknowledgement sau khi tác động nghiệp vụ đã commit.
4. Đóng consumer và connection.

Nếu worker bị dừng trước khi ack, broker có thể giao lại message. Điều này an toàn khi consumer có idempotency hoặc deduplication. Nếu ack trước khi commit tác động nghiệp vụ, message có thể bị mất khỏi hàng đợi dù công việc chưa hoàn tất.

Với job dài, có thể cần checkpoint, lease hoặc cơ chế gia hạn visibility timeout. Khi shutdown đến gần deadline, worker nên hoàn tất phần có thể, ghi checkpoint hoặc để message được giao lại theo cách an toàn.

Kiểm thử cần xác nhận không mất message, không tạo side effect trùng và queue lag không tăng vượt ngưỡng sau replacement.

## 10. Database connection và transaction đang mở

Khi shutdown, ứng dụng cần đóng connection pool và xử lý transaction đang mở. Transaction chưa commit cần rollback; transaction đã commit không được thực hiện lại chỉ vì client không nhận được phản hồi.

Các tình huống cần kiểm thử:

- Request bị dừng trước khi bắt đầu transaction.
- Request bị dừng khi transaction đang thực hiện.
- Database đã commit nhưng response chưa gửi về client.
- Pool đang có connection idle và connection đang được sử dụng.
- Database failover xảy ra cùng lúc với rollout.
- Phiên bản mới và cũ dùng chung schema trong lúc migration.

Ứng dụng cần có transaction timeout hợp lý và đảm bảo connection được trả về pool hoặc đóng khi request kết thúc. Nếu kết quả commit không rõ, logic nghiệp vụ cần dùng operation ID hoặc idempotency key để client có thể truy vấn kết quả mà không tạo giao dịch trùng.

## 11. PodDisruptionBudget và năng lực phục vụ trong lúc thay thế

PodDisruptionBudget (PDB) giới hạn mức gián đoạn tự nguyện thông qua các thao tác eviction được Kubernetes hỗ trợ. Nó thường được dùng để bảo vệ số Pod sẵn sàng trong quá trình drain node hoặc bảo trì.

PDB không thay thế chiến lược rolling update của Deployment. Deployment dùng maxSurge và maxUnavailable để điều khiển rollout; PDB không trực tiếp giới hạn mọi lần Pod bị thay bởi workload controller.

Ví dụ:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: order-api
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: order-api
~~~

Ví dụ này yêu cầu tối thiểu ba Pod sẵn sàng cho các voluntary disruption thuộc phạm vi PDB. Nếu workload chỉ có ba replica và một Pod không sẵn sàng, thao tác eviction có thể bị chặn. Điều đó bảo vệ availability nhưng cũng có thể khiến bảo trì node không tiến triển nếu không có capacity tạo Pod thay thế.

Kiểm thử PDB cần xác minh cả tình huống bình thường lẫn khi một replica đã lỗi, cluster thiếu capacity hoặc nhiều node cần drain. Không nên đặt minAvailable bằng toàn bộ replica mà không xem xét khả năng bảo trì và phục hồi.

## 12. Kiểm thử replacement theo từng giai đoạn

Một kịch bản replacement có thể chia thành các mốc:

1. Ghi nhận baseline của phiên bản cũ: version, replica, latency, error rate và dependency.
2. Bắt đầu rollout với batch size đã chọn.
3. Xác minh Pod mới được schedule, khởi động và vượt qua readiness.
4. Xác minh endpoint mới được đưa vào routing.
5. Xác minh instance cũ được drain và không nhận request mới.
6. Xác minh request và job đang chạy hoàn tất hoặc được xử lý lại an toàn.
7. Tiếp tục thay các nhóm còn lại.
8. Xác minh tất cả replica chạy đúng digest.
9. Chạy smoke test và kiểm tra chỉ số nghiệp vụ.
10. Xác minh không còn endpoint hoặc process cũ ngoài dự kiến.

Ở mỗi mốc, lưu timestamp và release ID. Điều này giúp xác định thời gian startup, thời gian drain, thời gian routing hội tụ và khoảng thời gian hai phiên bản cùng nhận traffic.

## 13. Kiểm thử rollback và tiêu chí kích hoạt

Rollback cần được kích hoạt bởi điều kiện đã xác định trước, ví dụ:

- Error rate tăng vượt ngưỡng trong cửa sổ quan sát.
- p95/p99 latency tăng đáng kể so với baseline.
- Tỷ lệ nghiệp vụ thành công giảm.
- Replica mới không đạt Available trong deadline.
- Crash loop, OOMKilled hoặc readiness failure lặp lại.
- Dependency bị quá tải do phiên bản mới.
- Dữ liệu hoặc kết quả nghiệp vụ không qua kiểm tra.

Không nên rollback chỉ vì một mẫu lỗi đơn lẻ nếu đó là nhiễu đã biết; cũng không nên tiếp tục rollout khi các chỉ số quan trọng đã vượt ngưỡng. Cần xác định số mẫu tối thiểu, cửa sổ quan sát và người có quyền quyết định cho các trường hợp cần phán đoán.

Một quy trình rollback thường gồm:

1. Dừng tăng rollout hoặc dừng release flag.
2. Xác định artifact và revision ổn định gần nhất.
3. Kiểm tra schema, message, cache và dữ liệu có tương thích với phiên bản cũ không.
4. Triển khai lại artifact hoặc cấu hình ổn định.
5. Chờ readiness và routing hội tụ.
6. Chạy smoke test và kiểm tra chỉ số nghiệp vụ.
7. Xác minh traffic đã rời phiên bản lỗi.
8. Ghi nhận nguyên nhân, thời điểm và kết quả phục hồi.

Rollback image không tự hoàn tác database migration, message đã gửi, email, thanh toán hoặc tác động bên ngoài. Những thay đổi đó cần forward fix, compensation hoặc quy trình phục hồi dữ liệu riêng.

## 14. Kiểm thử rollback khi schema đã thay đổi

Trước khi phát hành, cần chứng minh phiên bản cũ có thể chạy với schema sau migration trong cửa sổ rollback. Mô hình expand–migrate–contract giúp giữ tương thích:

- Expand thêm cột hoặc bảng mà mã cũ vẫn sử dụng được.
- Deploy mã mới có khả năng đọc dữ liệu cũ và mới.
- Migrate hoặc backfill theo batch.
- Chuyển traffic và xác minh.
- Chỉ contract cấu trúc cũ sau khi release ổn định và hết cửa sổ rollback.

Một bài kiểm thử hữu ích là triển khai phiên bản mới, ghi một số dữ liệu đại diện bằng logic mới, sau đó rollback ứng dụng về phiên bản cũ và xác minh dữ liệu đó vẫn đọc được hoặc được xử lý theo fallback đã thiết kế.

Nếu phiên bản cũ không thể đọc dữ liệu mới, cần chặn rollback tự động và chuyển sang runbook phù hợp. Không nên thực hiện downgrade schema vội vàng vì có thể mất dữ liệu được tạo sau migration.

## 15. Fault injection và tình huống gián đoạn

Chỉ kiểm thử đường đi thành công sẽ không phát hiện được các lỗi xảy ra ở ranh giới giữa hai bước. Có thể chủ động tạo lỗi trong môi trường thử nghiệm để xác minh khả năng phục hồi:

- Gửi SIGTERM khi request dài đang chạy.
- Buộc process thoát ngay khi consumer đang xử lý message.
- Làm readiness thất bại trong lúc rollout.
- Làm image pull thất bại hoặc Pod không schedule được.
- Tạo network delay giữa ứng dụng và database.
- Làm runner mất kết nối sau khi gửi lệnh deploy.
- Hủy pipeline khi một phần replica mới đã chạy.
- Làm rollback bắt đầu khi có request hoặc job đang hoạt động.
- Mô phỏng một node mất kết nối trong lúc thay thế.

Fault injection cần giới hạn phạm vi, có người theo dõi và điều kiện dừng rõ ràng. Bắt đầu trong môi trường staging có dữ liệu và topology đại diện; chỉ thử trên production khi có kế hoạch thử nghiệm được kiểm soát và không vượt quá rủi ro chấp nhận được.

## 16. Kiểm tra khả năng chịu lỗi khi node hoặc zone mất

Replacement thường diễn ra cùng lúc với thay đổi hạ tầng. Nếu node chứa Pod cũ bị mất, controller có thể phải tạo Pod mới trong khi rollout cũng đang tiến hành.

Kịch bản cần thử:

- Mất một node trong zone đang có replica.
- Node trở lại sau khi Pod đã được thay thế.
- Pod bị eviction vì áp lực memory hoặc disk.
- Cluster Autoscaler cần thêm node trong lúc rollout.
- Persistent volume chỉ gắn được ở một zone.
- Topology spread hoặc anti-affinity làm Pod mới không schedule được.

Xác minh rằng số replica còn lại vẫn đáp ứng capacity tối thiểu, traffic không tập trung vào một miền lỗi và controller không tạo ra hai nhóm thay đổi cạnh tranh. Nếu hệ thống không đủ tài nguyên để chịu đồng thời node failure và surge, cần điều chỉnh kế hoạch rollout hoặc capacity trước khi phát hành.

## 17. Dữ liệu và side effect trong lúc rollback

Trong cửa sổ chuyển tiếp, cả phiên bản cũ và mới có thể cùng tạo dữ liệu. Rollback ứng dụng không làm các dữ liệu này biến mất. Cần kiểm tra:

- Bản ghi do phiên bản mới tạo có được phiên bản cũ đọc đúng không?
- Event mới đã phát có consumer cũ hiểu được không?
- Cache key hoặc session mới có được phiên bản cũ hỗ trợ không?
- Job đã gửi sang hệ thống ngoài có thể bị xử lý lại không?
- Email, webhook hoặc thanh toán đã thực hiện có cần compensation không?
- Có dữ liệu cần đối soát hoặc backfill sau rollback không?

Nên dùng operation ID, idempotency key và audit event để theo dõi side effect. Với thao tác không thể đảo ngược, runbook phải mô tả cách đối soát và hành động bù thay vì giả định rollback sẽ khôi phục trạng thái ban đầu.

## 18. Đo thời gian phục hồi và tác động người dùng

Một quy trình rollback chỉ có ích nếu thời gian và kết quả được đo. Các mốc nên ghi:

- Thời điểm phát hiện tín hiệu xấu.
- Thời điểm dừng rollout hoặc release flag.
- Thời điểm bắt đầu rollback.
- Thời điểm phiên bản ổn định được Ready.
- Thời điểm routing chuyển về phiên bản ổn định.
- Thời điểm smoke test và nghiệp vụ xác nhận đạt.

Từ các mốc này, nhóm có thể tính thời gian phát hiện, thời gian quyết định, thời gian thực hiện rollback và thời gian phục hồi dịch vụ. Nên theo dõi thêm số request lỗi, số request retry, message backlog và dữ liệu cần đối soát.

Không nên chỉ đo thời gian lệnh rollout undo hoàn tất. Người dùng chỉ được phục hồi khi endpoint phục vụ đúng, traffic đã chuyển và luồng nghiệp vụ đạt tiêu chí.

## 19. Ví dụ: kiểm thử thay thế và rollback cho order API

Order API đang chạy sáu replica phiên bản 2.3.0. Nhóm chuẩn bị triển khai 2.4.0 bằng rolling update với tối đa hai Pod surge và không chủ động giảm số Pod Available.

**Chuẩn bị:** nhóm ghi baseline error rate, p95 latency, tỷ lệ tạo đơn thành công, database connections và queue lag. Smoke test dùng một test run ID để không tạo đơn trùng nếu phải chạy lại.

**Replacement:** hai Pod 2.4.0 được tạo. Nhóm xác minh image digest, startup, readiness và endpoint. Sau khi Pod mới Available, controller giảm Pod cũ. Log ứng dụng xác nhận process cũ nhận tín hiệu shutdown, ngừng nhận request mới, hoàn tất request đang xử lý và đóng connection pool.

**Fault injection:** một lần thử nghiệm khác gửi request tạo đơn đang chạy trong lúc Pod bị terminate. Nhóm xác minh request được hoàn tất hoặc client nhận kết quả có thể truy vấn bằng idempotency key; không có đơn trùng. Một consumer bị dừng giữa message phải nhận lại message và xử lý idempotent.

**Rollback:** nhóm cố ý tạo ngưỡng error rate vượt tiêu chí trong staging. Pipeline dừng rollout, triển khai lại digest 2.3.0, chờ readiness và routing hội tụ. Smoke test kiểm tra tạo đơn, truy vấn đơn và worker xử lý event. Nhóm xác minh dữ liệu được tạo bởi 2.4.0 vẫn đọc được với schema hiện tại.

**Kết quả:** release chỉ được đánh dấu phục hồi sau khi traffic đã chuyển về 2.3.0, error rate và latency trở lại trong ngưỡng, không còn Pod 2.4.0 nhận traffic và queue backlog ổn định.

## 20. Checklist kiểm thử shutdown, replacement và rollback

Trước khi phát hành, nhóm có thể rà soát:

- [ ] Có tiêu chí đo cho request lỗi, latency, replica sẵn sàng và thời gian phục hồi.
- [ ] Process nhận và xử lý SIGTERM đúng; PID 1 chuyển tiếp tín hiệu.
- [ ] Readiness loại instance khỏi traffic trước khi process kết thúc.
- [ ] Connection draining được kiểm thử với HTTP keep-alive, gRPC stream và WebSocket nếu có.
- [ ] Request và transaction đang chạy được hoàn tất hoặc có thể retry an toàn.
- [ ] Worker ngừng nhận message mới, ack sau commit và xử lý redelivery idempotent.
- [ ] terminationGracePeriodSeconds đủ cho hook và shutdown theo ngân sách thực tế.
- [ ] preStop hook có endpoint an toàn, thời gian giới hạn và không dựa vào delay tùy tiện.
- [ ] PDB, maxSurge và maxUnavailable phù hợp với capacity và failure scenario.
- [ ] Pod mới chỉ nhận traffic sau readiness; mọi replica chạy đúng digest.
- [ ] Có fault injection cho process crash, network delay, Pod Pending và runner interruption.
- [ ] Rollback có trigger, owner, deadline và artifact ổn định đã xác định.
- [ ] Phiên bản cũ tương thích với schema, message, cache và dữ liệu hiện tại.
- [ ] Side effect không thể đảo ngược có idempotency, đối soát hoặc compensation.
- [ ] Smoke test và chỉ số nghiệp vụ đạt sau replacement và rollback.
- [ ] Audit, logs và metrics ghi được release ID, version và timeline.

Kiểm thử shutdown xác nhận instance có thể rời hệ thống mà không làm mất công việc; kiểm thử replacement xác nhận phiên bản mới chỉ nhận traffic khi sẵn sàng; kiểm thử rollback chứng minh hệ thống có thể quay về trạng thái ổn định mà vẫn giữ dữ liệu nhất quán. Khi nhóm thử cả đường đi bình thường lẫn gián đoạn, đo thời gian drain và phục hồi, đồng thời kiểm tra dependency và side effect, quy trình phát hành sẽ có bằng chứng vận hành rõ ràng hơn.
