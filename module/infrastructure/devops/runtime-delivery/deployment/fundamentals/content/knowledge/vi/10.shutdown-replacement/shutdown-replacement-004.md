# Thời gian chờ của bộ cân bằng tải, ứng dụng và nền tảng chạy

Khi thay một phiên bản ứng dụng, hệ thống phải dừng instance cũ trong lúc instance mới được đưa vào phục vụ. Nếu nền tảng dừng tiến trình cũ quá sớm, bộ cân bằng tải có thể vẫn gửi yêu cầu đến một instance đã tắt. Nếu ứng dụng đóng kết nối ngay khi nhận tín hiệu dừng, các request đang xử lý có thể bị ngắt giữa chừng. Nếu nền tảng chờ quá lâu mà không có giới hạn, rollout và việc giải phóng tài nguyên có thể bị treo.

Vì vậy, thời gian dừng cần được phối hợp giữa ba bên: bộ cân bằng tải ngừng gửi yêu cầu mới, ứng dụng hoàn tất công việc đang xử lý, và nền tảng chạy dành đủ thời gian trước khi buộc tiến trình kết thúc. Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, đây là một phần của quy trình thay thế an toàn: instance mới phải sẵn sàng trước khi instance cũ rời khỏi nhóm phục vụ, còn instance cũ cần có khoảng thời gian thoát có kiểm soát.

## 1. Vì sao dừng ứng dụng cần có trình tự?

Một request có thể đi qua nhiều lớp trước khi đến ứng dụng:

~~~text
Client
  |
  v
Load balancer / Ingress
  |
  v
Service endpoint
  |
  v
Application instance
  |
  +---- Database
  +---- Message broker
  +---- External services
~~~

Khi thay instance, từng lớp có thể nhận biết việc dừng ở thời điểm khác nhau. Bộ điều phối có thể bắt đầu loại instance khỏi endpoint, load balancer cần thời gian cập nhật target, ứng dụng cần xử lý tín hiệu kết thúc, còn nền tảng có một deadline để thu hồi tiến trình.

Nếu thứ tự không phù hợp, có thể xảy ra các tình huống:

- Load balancer vẫn gửi request đến instance đã ngừng lắng nghe.
- Request đang chạy bị ngắt khi tiến trình nhận tín hiệu kết thúc.
- Kết nối dài như WebSocket bị đóng đột ngột.
- Worker dừng trước khi xác nhận message đang xử lý, dẫn đến message được gửi lại hoặc bị xử lý trùng.
- Ứng dụng chờ vô hạn vì không nhận biết deadline của nền tảng.
- Nền tảng hết thời gian chờ và gửi tín hiệu buộc dừng trước khi ứng dụng hoàn tất.

Graceful shutdown là quy trình cho phép ứng dụng ngừng nhận công việc mới, hoàn tất hoặc bàn giao công việc đang làm, giải phóng tài nguyên và kết thúc trong một khoảng thời gian được giới hạn. Nó cần phối hợp với routing và vòng đời của nền tảng.

## 2. Ba nhóm thời gian chờ cần phối hợp

Ba thành phần thường có các bộ đếm thời gian độc lập:

| Thành phần | Khoảng thời gian | Mục đích |
|---|---|---|
| Load balancer / ingress | Deregistration delay, connection draining hoặc thời gian cập nhật target | Ngừng gửi request mới và cho kết nối đang tồn tại hoàn tất theo chính sách |
| Ứng dụng | Graceful shutdown timeout hoặc drain timeout | Ngừng nhận công việc mới, chờ request/job đang chạy và đóng tài nguyên |
| Nền tảng chạy | Termination grace period hoặc stop timeout | Cho ứng dụng thời gian thoát trước khi nền tảng buộc kết thúc tiến trình |

Các tên gọi cụ thể tùy nền tảng. Một load balancer có thể dùng deregistration delay; Kubernetes Pod có terminationGracePeriodSeconds; Docker có stop timeout; ứng dụng có thể cấu hình shutdown timeout riêng.

Các giá trị này không thể đặt độc lập. Ví dụ, nếu nền tảng chỉ chờ 30 giây nhưng ứng dụng cần 45 giây để hoàn tất request đang chạy, nền tảng có thể buộc dừng ứng dụng trước khi ứng dụng kết thúc. Nếu load balancer cần 25 giây để ngừng gửi traffic nhưng ứng dụng đóng listener ngay lập tức, các request mới vẫn có thể bị lỗi trong khoảng chuyển tiếp.

## 3. Trình tự dừng và thay thế an toàn

Một quy trình phổ biến có thể được chia thành các giai đoạn:

1. **Chuẩn bị instance mới:** khởi động phiên bản mới, kiểm tra cấu hình và dependency, chờ readiness đạt.
2. **Bắt đầu loại instance cũ:** đánh dấu instance cũ không nhận traffic mới hoặc yêu cầu load balancer deregister target.
3. **Chờ routing cập nhật:** cho control plane, service discovery và load balancer truyền trạng thái mới đến các điểm xử lý request.
4. **Bắt đầu graceful shutdown:** ứng dụng ngừng nhận công việc mới và xử lý các request hoặc job đang chạy.
5. **Đóng tài nguyên:** đóng listener, connection pool, consumer và các tài nguyên theo đúng thứ tự.
6. **Kết thúc tiến trình:** ứng dụng thoát trước deadline; nền tảng chỉ buộc dừng khi hết thời gian cho phép.
7. **Xác nhận thay thế:** kiểm tra instance mới tiếp tục phục vụ và instance cũ đã rời khỏi nhóm.

Việc chuẩn bị instance mới trước khi dừng instance cũ giúp duy trì capacity trong rollout. Nếu nền tảng hoặc chiến lược triển khai không thể chạy hai phiên bản cùng lúc, cần xác định rõ khoảng gián đoạn có thể xảy ra và cách thông báo hoặc giảm tác động.

Không nên coi readiness false, deregistration và process termination là cùng một hành động. Readiness báo rằng instance không nên nhận traffic theo cơ chế điều phối; deregistration yêu cầu load balancer loại target theo chính sách của nó; termination kết thúc tiến trình. Các lớp này cần được phối hợp và xác minh riêng.

## 4. Load balancer cần thời gian ngừng gửi request mới

Khi target bị deregister hoặc bị loại khỏi pool, load balancer có thể cần thời gian để cập nhật trạng thái trên các node, gateway hoặc điểm hiện diện. Trong thời gian đó, một số request mới vẫn có thể đến target cũ tùy nền tảng và cơ chế routing.

**Connection draining** là quá trình ngừng tạo kết nối hoặc request mới đến target đang rời nhóm, đồng thời cho các kết nối đang tồn tại hoàn tất trong một khoảng thời gian. **Deregistration delay** thường là giới hạn mà load balancer dành cho giai đoạn này; hành vi cụ thể phụ thuộc sản phẩm và giao thức.

Nhóm cần kiểm tra:

- Khi nào target được xem là không còn nhận request mới?
- Thay đổi có được truyền đồng bộ đến mọi node hoặc gateway không?
- Kết nối keep-alive hiện tại có được tiếp tục sử dụng không?
- HTTP/2 multiplexing, WebSocket, streaming hoặc TCP connection dài được xử lý ra sao?
- Hết thời gian drain thì load balancer đóng kết nối, reset hay tiếp tục giữ theo chính sách nào?
- Có thể quan sát trạng thái target đang draining hay không?

Một kết nối đã được thiết lập có thể mang nhiều request. Việc không gửi request mới đến target không đồng nghĩa mọi kết nối đã đóng. Với HTTP/2 hoặc WebSocket, thời gian tồn tại của kết nối có thể dài hơn nhiều so với request thông thường. Ứng dụng và load balancer cần có chính sách riêng cho các kết nối này, chẳng hạn gửi tín hiệu đóng có kiểm soát, ngừng nhận stream mới hoặc yêu cầu client kết nối lại.

Không nên mặc định rằng load balancer sẽ chờ vô hạn. Nếu thời gian drain kết thúc trước khi ứng dụng hoàn tất, các kết nối còn lại có thể bị đóng. Hãy cấu hình giới hạn dựa trên thời lượng request và kết nối dài thực tế.

## 5. Ứng dụng cần tự ngừng nhận công việc mới

Ứng dụng thường nhận tín hiệu kết thúc từ hệ điều hành hoặc runtime, chẳng hạn SIGTERM trên Linux. Khi nhận tín hiệu, handler graceful shutdown nên chuyển ứng dụng sang trạng thái draining.

Một trình tự phía ứng dụng thường gồm:

1. Đánh dấu trạng thái nội bộ là đang dừng.
2. Không nhận request hoặc công việc mới theo chính sách của ứng dụng.
3. Nếu dùng readiness endpoint, trả trạng thái không sẵn sàng để bộ điều phối loại instance khỏi nhóm phục vụ.
4. Cho các request đang xử lý hoàn tất trong giới hạn.
5. Dừng nhận message mới từ broker hoặc queue.
6. Hoàn tất, xác nhận hoặc bàn giao các job đang xử lý theo hợp đồng message.
7. Đóng server listener, connection pool, telemetry exporter và tài nguyên khác.
8. Kết thúc tiến trình trước deadline.

Việc đánh dấu readiness không thay thế bước ngừng nhận request trong ứng dụng. Routing có thể cần thời gian cập nhật; trong khoảng chuyển tiếp, instance vẫn có thể nhận một số yêu cầu. Ứng dụng nên xử lý trường hợp đó có chủ đích, ví dụ từ chối request mới bằng phản hồi phù hợp hoặc giữ listener trong giai đoạn chờ deregistration tùy kiến trúc.

Ứng dụng nên xử lý tín hiệu kết thúc một cách idempotent. Nếu nhận nhiều tín hiệu dừng hoặc nhiều callback shutdown, quá trình đóng tài nguyên không được chạy chồng lấn gây lỗi. Một tín hiệu thứ hai có thể được dùng như yêu cầu kết thúc nhanh hơn theo chính sách, nhưng cần dự đoán được.

## 6. Phân biệt request đang chạy và request mới

Một server có thể có nhiều loại công việc cùng lúc:

- Request HTTP đang xử lý.
- Request đã được nhận nhưng đang chờ trong queue nội bộ.
- Kết nối keep-alive chưa gửi request tiếp theo.
- WebSocket hoặc stream đang mở.
- Background task được kích hoạt từ request.
- Scheduled job hoặc consumer đang xử lý message.

Graceful shutdown cần định nghĩa rõ công việc nào được phép hoàn tất, công việc nào phải hủy và công việc nào có thể bàn giao.

Với HTTP request, ứng dụng có thể ngừng accept connection mới, nhưng cần tính đến connection đã mở và request đã được đưa vào hàng đợi. Nếu thời gian xử lý tối đa của request không giới hạn, drain cũng có thể kéo dài vô hạn. Cần đặt deadline cho request hoặc shutdown và có chính sách hủy khi hết thời gian.

Với WebSocket hoặc streaming, server có thể gửi thông báo rằng kết nối sắp đóng để client kết nối lại. Với các tác vụ nền, cần xác định checkpoint hoặc cách lưu trạng thái để không mất tiến độ. Không nên đơn giản kill worker đang xử lý mà không biết message sẽ được xác nhận hay gửi lại.

## 7. Worker và message broker cần dừng theo hợp đồng xử lý

Đối với worker, dừng nhận message mới thường là bước đầu tiên. Sau đó worker cần xử lý message đang thực hiện theo một trong các chính sách:

- Hoàn tất và ACK trước deadline.
- Lưu checkpoint rồi ACK hoặc bàn giao nếu giao thức hỗ trợ.
- NACK hoặc không ACK để broker gửi lại sau khi consumer biến mất.
- Chuyển sang dead-letter hoặc trạng thái lỗi theo chính sách nghiệp vụ.

Nếu worker ACK trước khi công việc được lưu bền vững, tiến trình bị dừng có thể làm mất công việc. Nếu worker không ACK nhưng thao tác đã hoàn tất, broker có thể gửi lại và tạo tác động trùng. Vì vậy, handler cần idempotent hoặc dùng khóa chống xử lý trùng khi nghiệp vụ yêu cầu.

Một consumer có thể cần thời gian dài hơn HTTP server để hoàn tất job. Nên có shutdown deadline riêng cho worker và giới hạn thời lượng xử lý từng message. Nếu một job không thể hoàn tất trước deadline, cần có cơ chế bàn giao hoặc retry rõ ràng.

## 8. Nền tảng chạy cấp thời gian thoát như thế nào?

Nền tảng chạy quản lý vòng đời tiến trình và quyết định khi nào phải buộc dừng. Khi nhận yêu cầu xóa hoặc thay thế workload, nền tảng thường bắt đầu một bộ đếm thời gian kết thúc. Ứng dụng cần hoàn tất trước khi bộ đếm hết hạn.

Một số ví dụ:

- **Kubernetes:** Pod có termination grace period. Trong quy trình kết thúc, kubelet chạy lifecycle preStop hook nếu được khai báo; sau đó gửi tín hiệu kết thúc đến tiến trình trong container. Thời gian grace bắt đầu trước khi preStop chạy, nên thời gian hook sử dụng làm giảm phần thời gian còn lại cho ứng dụng. Khi hết grace period, tiến trình còn lại có thể bị SIGKILL.
- **Docker:** lệnh stop gửi tín hiệu kết thúc đến tiến trình chính và chờ theo stop timeout; khi hết thời gian, runtime có thể gửi SIGKILL. Giá trị mặc định và cách cấu hình phụ thuộc phiên bản hoặc cách chạy container.
- **systemd hoặc process supervisor:** có thể gửi tín hiệu kết thúc, chờ theo TimeoutStopSec hoặc cấu hình tương đương, rồi buộc dừng tiến trình nếu chưa thoát.

Các nền tảng có thể khác nhau về tín hiệu, thứ tự hook và cách tính thời gian. Cần đọc đúng hành vi của runtime đang dùng và kiểm tra bằng thử nghiệm; không nên giả định mọi nền tảng đều có cùng trình tự.

### Riêng với Kubernetes

Khi Pod bị xóa, thời gian termination grace bắt đầu. Nếu có preStop hook, hook chạy trước khi kubelet gửi tín hiệu kết thúc đến process trong container. Song song, trạng thái endpoint được cập nhật để các thành phần định tuyến ngừng gửi traffic đến Pod đang kết thúc; quá trình cập nhật này có thể bất đồng bộ.

Điều này tạo ra một điểm cần thiết kế: preStop hook có thể dùng để kích hoạt drain hoặc chờ một khoảng thời gian cho routing cập nhật, nhưng thời gian đó nằm trong termination grace period. Nếu hook chờ quá lâu, ứng dụng sẽ còn ít thời gian hơn để hoàn tất request sau khi nhận SIGTERM.

Readiness probe có thể giúp loại Pod khỏi endpoint phục vụ trước hoặc trong quá trình kết thúc, nhưng không nên dựa vào một giả định rằng mọi load balancer bên ngoài đã cập nhật tức thì. Nếu dùng ingress controller hoặc cloud load balancer, cần xác minh cơ chế đồng bộ endpoint và target deregistration của chính thành phần đó.

## 9. Tính ngân sách thời gian cho cả chuỗi

Để chọn timeout, trước hết cần đo hoặc xác định:

- \(T_{route}\): thời gian để readiness, service discovery và load balancer ngừng gửi request mới.
- \(T_{app}\): thời gian ứng dụng cần để hoàn tất request, stream hoặc job đang chạy sau khi bắt đầu drain.
- \(T_{hook}\): thời gian preStop hoặc bước chờ trước khi ứng dụng nhận tín hiệu kết thúc, nếu có.
- \(T_{margin}\): khoảng dự phòng cho dao động, scheduler, network và thao tác đóng tài nguyên.
- \(T_{platform}\): tổng thời gian nền tảng cho phép trước khi buộc kết thúc.

Nếu preStop được dùng để chờ routing cập nhật rồi mới gửi SIGTERM, một quan hệ ngân sách đơn giản là:

\[
T_{platform} \geq T_{hook} + T_{app} + T_{margin}
\]

Trong đó \(T_{hook}\) phải đủ để routing hoàn tất theo chính sách đã xác minh. Nếu ứng dụng bắt đầu drain đồng thời với quá trình loại target, cần tính thời gian ứng dụng còn nhận request trong giai đoạn routing lan truyền; không thể chỉ cộng các timeout trên một cách máy móc.

Ví dụ minh họa:

| Giai đoạn | Ngân sách dự kiến |
|---|---:|
| Routing và target deregistration | 20 giây |
| Ứng dụng hoàn tất request đang chạy | 30 giây |
| Đóng connection pool và tài nguyên | 5 giây |
| Dự phòng | 10 giây |
| Tổng thời gian nền tảng cần cấp | Ít nhất 65 giây |

Nếu dùng preStop để chờ 20 giây cho routing, sau đó ứng dụng cần 35 giây để drain và đóng tài nguyên, cộng 10 giây dự phòng, termination grace nên lớn hơn hoặc bằng 65 giây. Con số thực tế cần dựa trên số liệu của ứng dụng và hành vi nền tảng, không lấy nguyên ví dụ này làm mặc định.

Nên đo p95 hoặc p99 của thời gian request/job đang chạy, không chỉ dùng thời gian trung bình. Nếu có request dài hơn giới hạn shutdown, cần đặt timeout hoặc cơ chế hủy rõ ràng. Không tăng termination grace vô hạn để che giấu request không có deadline.

## 10. Ví dụ cấu hình Kubernetes minh họa

Một Pod có thể khai báo preStop hook và termination grace period:

~~~yaml
spec:
  terminationGracePeriodSeconds: 70
  containers:
    - name: order-api
      image: registry.example.com/order-api@sha256:VERIFIED_DIGEST
      lifecycle:
        preStop:
          exec:
            command: ["/app/bin/begin-drain"]
~~~

Trong ví dụ này, lệnh **begin-drain** là chương trình hoặc script do ứng dụng cung cấp để kích hoạt trạng thái drain hoặc thực hiện bước chờ routing theo thiết kế. Nó không tự động bảo đảm load balancer đã ngừng traffic; nhóm cần xác minh thành phần định tuyến thực tế và thời gian cập nhật.

Vì preStop chạy trong termination grace period, thời gian của hook phải được tính vào ngân sách. Sau hook, ứng dụng nhận SIGTERM và cần hoàn tất công việc trong phần thời gian còn lại. Nếu hook chỉ sleep cố định mà không kiểm tra trạng thái routing, nó có thể chờ quá lâu hoặc kết thúc quá sớm.

Trong thực tế, nên kết hợp:

- Readiness chuyển sang không sẵn sàng khi bắt đầu kết thúc.
- PreStop hoặc controller điều phối drain nếu nền tảng cần một khoảng lan truyền.
- Ứng dụng xử lý SIGTERM và có shutdown timeout nhỏ hơn thời gian grace còn lại.
- Load balancer có deregistration delay phù hợp với thời lượng request và kết nối.
- Giám sát để biết target đã draining, request đang xử lý và thời điểm process thoát.

## 11. Các lỗi cấu hình thường gặp

### Nền tảng buộc dừng trước khi ứng dụng hoàn tất

Nếu termination grace ngắn hơn tổng thời gian hook và drain, tiến trình bị SIGKILL khi còn công việc. Người dùng có thể thấy reset connection; worker có thể phải xử lý lại message. Cần đo thời gian thực tế, tăng ngân sách hợp lý và đặt deadline bên trong ứng dụng.

### Ứng dụng đóng listener trước khi routing cập nhật

Load balancer hoặc ingress có thể tiếp tục gửi request mới trong thời gian trạng thái endpoint lan truyền. Các request này bị từ chối hoặc reset. Cần phối hợp readiness, deregistration và thời điểm ứng dụng ngừng accept; kiểm thử cả đường đi bên ngoài.

### Load balancer chờ lâu hơn thời gian nền tảng cấp

Target vẫn có thể được xem là đang draining khi nền tảng đã kết thúc container. Các kết nối còn lại bị cắt. Cần điều chỉnh deregistration delay và termination grace theo cùng một ngân sách.

### Request hoặc job không có giới hạn thời gian

Một request treo hoặc job chạy vô hạn có thể giữ instance mãi. Cần timeout, cancellation, checkpoint hoặc chính sách bàn giao.

### Nhiều instance dừng cùng lúc

Nếu rollout hoặc autoscaling loại bỏ nhiều instance đồng thời, capacity còn lại có thể không đủ xử lý traffic. Cần giới hạn số instance unavailable, duy trì capacity dự phòng và theo dõi tải trong quá trình thay thế.

### Dùng liveness để xử lý dependency tạm mất

Nếu liveness phụ thuộc trực tiếp vào database hoặc broker, sự cố của dependency có thể khiến nhiều instance restart cùng lúc. Dùng readiness để ngừng nhận traffic khi không thể phục vụ và giữ liveness tập trung vào tình trạng tiến trình.

## 12. Kết hợp shutdown với rolling replacement

Trong rolling update, phiên bản mới được tạo theo từng đợt và phiên bản cũ được loại bỏ dần. Mỗi instance cũ cần trải qua cùng quy trình drain, nhưng tổng thể rollout còn phải duy trì capacity.

Nhóm nên xem xét:

- Số instance mới được tạo song song.
- Số instance cũ được phép dừng cùng lúc.
- Điều kiện readiness trước khi loại instance cũ tiếp theo.
- Thời gian drain của load balancer.
- Thời gian hoàn tất request và job.
- Giới hạn tài nguyên khi hai phiên bản cùng chạy.
- Khả năng tương thích giữa phiên bản cũ và mới với database, message và API.

Nếu instance mới chưa ready mà instance cũ đã bị dừng, số endpoint phục vụ có thể giảm dưới mức an toàn. Ngược lại, nếu instance cũ không bao giờ thoát vì shutdown hook bị treo, rollout có thể không tiến triển và tài nguyên bị giữ lại.

Với worker, việc thay thế còn cần bảo đảm số consumer đang hoạt động không giảm quá thấp và message được xử lý theo semantics của broker. Với API, cần theo dõi số request in-flight và lỗi phát sinh khi target chuyển trạng thái.

## 13. Đo lường và kiểm thử quy trình shutdown

Không thể chọn timeout đáng tin cậy chỉ bằng phỏng đoán. Cần đo thời gian ở từng giai đoạn và kiểm thử trong điều kiện gần với môi trường thực tế.

Các tín hiệu hữu ích:

- Thời điểm bắt đầu termination và thời điểm ứng dụng nhận SIGTERM.
- Thời gian preStop hook chạy.
- Thời điểm target bắt đầu draining và thời điểm ngừng nhận request mới.
- Số request hoặc job đang xử lý khi shutdown bắt đầu.
- Thời gian drain p50, p95 và p99.
- Số request bị reset, timeout hoặc lỗi trong quá trình thay thế.
- Số worker message được hoàn tất, retry hoặc bàn giao.
- Số tiến trình bị buộc dừng sau khi hết grace period.

Nên thử các tình huống:

1. Dừng instance khi không có traffic.
2. Dừng instance khi có request ngắn đang chạy.
3. Dừng instance khi có request gần chạm timeout.
4. Dừng instance khi có WebSocket hoặc stream dài.
5. Dừng worker giữa lúc xử lý message.
6. Dừng nhiều instance theo đúng giới hạn rollout.
7. Mô phỏng load balancer cập nhật chậm hoặc dependency chậm.

Kết quả cần xác nhận rằng request mới được định tuyến sang instance còn phục vụ, công việc đang chạy được hoàn tất hoặc bàn giao theo chính sách, và không có tiến trình bị buộc dừng ngoài dự kiến. Kiểm thử cần quan sát cả phía client, load balancer, ứng dụng và nền tảng.

## 14. Checklist phối hợp thời gian dừng

Trước khi bật rolling replacement hoặc autoscaling, nhóm có thể rà soát:

- [ ] Instance mới đạt readiness trước khi instance cũ bị loại khỏi nhóm phục vụ.
- [ ] Readiness, deregistration và process termination được xem là các bước riêng.
- [ ] Load balancer có connection draining và thời gian deregistration phù hợp.
- [ ] Ứng dụng xử lý tín hiệu kết thúc, ngừng nhận công việc mới và drain request/job đang chạy.
- [ ] Kết nối dài, WebSocket, streaming và keep-alive có chính sách đóng hoặc reconnect.
- [ ] Worker dừng nhận message mới và xử lý ACK, NACK hoặc checkpoint đúng hợp đồng.
- [ ] Request và job có timeout hoặc deadline để shutdown không chờ vô hạn.
- [ ] Thời gian preStop, app drain và phần dự phòng nằm trong termination grace period.
- [ ] Liveness không làm restart hàng loạt chỉ vì dependency bên ngoài tạm gián đoạn.
- [ ] Rollout duy trì đủ capacity khi các instance được thay thế.
- [ ] Metrics và logs ghi nhận thời gian drain, lỗi kết nối và số lần bị buộc dừng.
- [ ] Quy trình đã được thử nghiệm khi có tải và khi dependency hoặc routing chậm.

Thay thế instance an toàn đòi hỏi ba bộ đếm thời gian cùng tuân theo một trình tự. Load balancer cần ngừng gửi request mới và xử lý kết nối đang tồn tại; ứng dụng cần hoàn tất hoặc bàn giao công việc trong deadline; nền tảng cần cấp đủ thời gian cho cả hook lẫn quá trình shutdown trước khi buộc dừng. Khi các khoảng thời gian được đo, phối hợp và kiểm thử cùng nhau, rollout có thể thay phiên bản mà giảm nguy cơ ngắt request, mất công việc hoặc giữ tài nguyên quá lâu.
