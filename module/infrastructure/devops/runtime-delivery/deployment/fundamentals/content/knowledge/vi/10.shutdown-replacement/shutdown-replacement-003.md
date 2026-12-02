# Rút lưu lượng và xử lý yêu cầu đang thực hiện

Trong một lần triển khai, nền tảng thường tạo instance mới rồi thay thế instance cũ. Nếu dừng instance cũ ngay khi instance mới xuất hiện, request đang xử lý, kết nối dài hạn hoặc message chưa hoàn tất có thể bị ngắt. Người dùng có thể nhận lỗi, client phải retry và một số tác vụ có thể bị xử lý trùng.

**Rút lưu lượng (traffic draining)** là quá trình ngừng đưa công việc mới tới một instance trước khi kết thúc tiến trình. **Dừng có trật tự (graceful shutdown)** là quá trình cho instance hoàn tất hoặc chuyển giao công việc đang xử lý, đóng tài nguyên và thoát trong khoảng thời gian được cấp. Hai việc này phối hợp để thay thế instance mà giảm gián đoạn.

Mục tiêu là đưa instance vào trạng thái không nhận công việc mới, cho các request hoặc message đang chạy có thời gian kết thúc, sau đó đóng kết nối và thoát. Thời gian chờ phải có giới hạn; nếu tiến trình không dừng trước deadline của nền tảng, nó có thể bị kết thúc cưỡng bức.

## 1. Vòng đời thay thế một instance

Một quy trình thay thế thường đi qua các giai đoạn sau:

1. **Tạo instance mới:** nền tảng khởi chạy phiên bản mới với artifact và cấu hình đã chọn.
2. **Kiểm tra sẵn sàng:** instance mới khởi tạo, qua startup check và readiness check.
3. **Đưa instance mới vào phục vụ:** bộ cân bằng tải hoặc service discovery bắt đầu gửi công việc mới tới instance mới.
4. **Đánh dấu instance cũ cần rút:** instance cũ chuyển readiness sang trạng thái không sẵn sàng hoặc nhận lệnh drain.
5. **Ngừng nhận công việc mới:** bộ điều phối và load balancer cập nhật endpoint; ứng dụng từ chối hoặc ngừng nhận request/message mới theo giao thức.
6. **Hoàn tất công việc đang chạy:** request được xử lý đến giới hạn cho phép, message được xác nhận hoặc trả lại queue, kết nối được đóng có trật tự.
7. **Đóng tài nguyên và thoát:** ứng dụng đóng listener, connection pool, telemetry exporter và các tài nguyên khác rồi kết thúc process.
8. **Xác nhận thay thế:** nền tảng kiểm tra số instance mới sẵn sàng và instance cũ đã kết thúc trước khi hoàn tất rollout.

```mermaid
flowchart TD
    A[Tao instance moi] --> B[Startup va readiness dat]
    B --> C[Instance moi nhan traffic]
    C --> D[Instance cu chuyen sang drain]
    D --> E[Ngung nhan cong viec moi]
    E --> F[Hoan tat hoac chuyen giao cong viec dang chay]
    F --> G[Dong tai nguyen va thoat]
    G --> H[Xac nhan rollout]
```

Các giai đoạn có thể chồng lấn tùy nền tảng. Điều quan trọng là không giả định instance mới đã sẵn sàng chỉ vì process đã chạy, hoặc instance cũ đã ngừng nhận traffic ngay khi readiness chuyển sang thất bại.

## 2. Readiness và traffic draining có liên quan nhưng không đồng nghĩa

Readiness cho bộ điều phối biết instance có nên nhận công việc mới hay không. Khi readiness thất bại, endpoint thường được loại khỏi nhóm đích phục vụ traffic mới. Tuy nhiên, việc cập nhật EndpointSlice, service proxy, ingress, load balancer và cache ở client có thể cần thời gian lan truyền.

Readiness cũng không tự đóng các kết nối đã được thiết lập. Một kết nối HTTP keep-alive, HTTP/2, WebSocket, TCP hoặc gRPC stream có thể tiếp tục tồn tại sau khi instance không còn được chọn cho kết nối mới. Ứng dụng cần xử lý các kết nối này theo giao thức.

Một quy trình drain nên có các hành động rõ ràng:

- Đánh dấu instance không còn nhận request hoặc message mới.
- Ngừng nhận kết nối mới tại listener hoặc yêu cầu load balancer ngừng phân phối.
- Cho phép request đang chạy hoàn tất trong thời hạn đã định.
- Đóng kết nối idle và thông báo cho kết nối dài hạn biết instance sắp dừng.
- Chuyển hoặc trả lại công việc chưa hoàn tất theo semantics của hệ thống.

Không nên chỉ đổi readiness rồi lập tức đóng socket. Cũng không nên giữ readiness thành công trong khi ứng dụng đã từ chối mọi request mới, vì load balancer có thể tiếp tục gửi traffic và tạo lỗi không cần thiết.

## 3. Thiết kế endpoint hoặc tín hiệu bắt đầu drain

Ứng dụng có thể bắt đầu drain khi nhận tín hiệu shutdown, hoặc thông qua một endpoint quản trị nội bộ được gọi trước khi process nhận tín hiệu dừng. Endpoint drain nên được bảo vệ và chỉ cho phép nền tảng hoặc tác nhân vận hành hợp lệ gọi.

Khi bắt đầu drain, ứng dụng nên:

1. Chuyển trạng thái nội bộ sang `DRAINING`.
2. Làm readiness trả về không sẵn sàng.
3. Ngừng nhận request mới hoặc trả phản hồi phù hợp nếu request vẫn tới trong thời gian lan truyền.
4. Ngừng nhận message mới từ broker hoặc scheduler.
5. Giữ các request đang chạy trong giới hạn timeout, đồng thời ghi nhận số lượng công việc còn lại.
6. Sau khi hoàn tất hoặc hết thời hạn, đóng tài nguyên và kết thúc.

Endpoint drain không nên là endpoint công khai không xác thực. Nếu bất kỳ client nào cũng có thể gọi nó, một request trái phép có thể làm instance ngừng phục vụ. Nên giới hạn network, danh tính gọi và quyền truy cập; đồng thời ghi audit sự kiện bắt đầu drain.

## 4. Xử lý request đang thực hiện

Đối với HTTP API, graceful shutdown thường gồm ngừng nhận request mới, chờ request đang xử lý kết thúc và đóng các kết nối còn lại trước deadline. Cần xác định thời gian tối đa hợp lý cho request; một request không có giới hạn có thể giữ instance ở trạng thái draining mãi cho đến khi nền tảng kết thúc cưỡng bức.

Các điểm cần thiết kế:

- **Request timeout:** đặt deadline ở ứng dụng và gateway để request không chạy vượt thời gian cho phép.
- **In-flight tracking:** theo dõi số request đang xử lý và chỉ thoát sau khi số lượng về 0 hoặc hết drain deadline.
- **Idle keep-alive:** đóng kết nối nhàn rỗi để client tạo kết nối mới tới instance còn phục vụ.
- **HTTP/2 và gRPC:** gửi tín hiệu GOAWAY hoặc cơ chế tương đương để client không mở stream mới trên connection cũ; cho stream đang chạy thời gian hoàn tất.
- **WebSocket:** thông báo server đang bảo trì/dừng, cho client reconnect tới instance khác và xử lý trạng thái phiên phù hợp.
- **Request không thể hoàn tất:** trả lỗi có thể retry nếu giao thức và nghiệp vụ cho phép; dùng idempotency key để tránh tác động trùng.

Ứng dụng không thể bảo đảm mọi request đều hoàn tất nếu client ngắt kết nối, mạng lỗi hoặc deadline đã hết. Vì vậy, API và client cần có retry policy giới hạn, backoff và cơ chế idempotency cho thao tác có side effect.

## 5. Xử lý message và tác vụ nền

Worker tiêu thụ queue cần drain theo semantics của message broker. Khi bắt đầu dừng, worker nên ngừng poll hoặc nhận message mới, nhưng phải xử lý an toàn message đã nhận.

Một trình tự phổ biến:

1. Tạm dừng nhận message mới hoặc giảm consumer concurrency về 0.
2. Tiếp tục xử lý message đang chạy nếu có thể hoàn tất trước deadline.
3. Chỉ ACK sau khi kết quả đã được ghi nhận bền vững.
4. Nếu không thể hoàn tất, NACK/requeue hoặc để visibility timeout hết hạn theo cấu hình broker.
5. Đóng consumer và connection sau khi trạng thái công việc đã an toàn.

Không ACK message trước khi lưu kết quả chỉ để tránh message được gửi lại. Nếu process bị kill sau ACK nhưng trước khi ghi dữ liệu, công việc có thể mất. Ngược lại, nếu đã ghi kết quả nhưng chưa ACK, message có thể được gửi lại; xử lý idempotent giúp tránh tạo tác động trùng.

Với job dài, cần checkpoint để có thể tiếp tục từ phần đã hoàn thành. Cần ghi execution ID, attempt number và trạng thái từng phần. Khi thay thế worker, không nên giả định mọi tác vụ đang chạy sẽ tự tiếp tục ở instance mới.

## 6. Tín hiệu hệ điều hành và giới hạn thời gian dừng

Trong môi trường Linux, nền tảng container thường gửi `SIGTERM` để yêu cầu process dừng có trật tự. Ứng dụng cần bắt tín hiệu này, bắt đầu drain, đóng tài nguyên và thoát. Nếu hết thời gian ân hạn mà process vẫn còn chạy, nền tảng có thể gửi `SIGKILL`; tín hiệu này không thể được process bắt hoặc xử lý.

Một số lỗi thường gặp:

- Process chính không nhận được `SIGTERM` vì container khởi chạy shell wrapper không chuyển tiếp tín hiệu.
- Ứng dụng bắt tín hiệu nhưng chỉ dừng listener, không chờ request hoặc job đang chạy.
- Thread hoặc goroutine không kiểm tra cancellation và không thoát.
- Connection pool, telemetry exporter hoặc file handle không được đóng.
- Shutdown hook bị treo vì chờ một dependency đã mất kết nối.
- Grace period ngắn hơn thời gian drain cần thiết.

Nếu dùng shell script làm entrypoint, cần bảo đảm process ứng dụng nhận tín hiệu trực tiếp, ví dụ dùng `exec` để thay thế shell bằng process chính. Thời gian shutdown phải hữu hạn và có bước kết thúc cưỡng bức nội bộ trước khi nền tảng hết grace period.

## 7. Cấu hình graceful shutdown trong Kubernetes

Kubernetes dùng `terminationGracePeriodSeconds` để quy định thời gian tối đa cho quá trình kết thúc Pod. Khi Pod bị xóa hoặc thay thế, kubelet bắt đầu bộ đếm grace period, thực hiện `preStop` hook nếu có, rồi gửi tín hiệu dừng tới process trong container. Khi hết thời gian, process còn lại có thể bị kết thúc cưỡng bức.

Ví dụ minh họa:

```yaml
spec:
  terminationGracePeriodSeconds: 60
  containers:
    - name: orders-api
      image: registry.example.com/orders-api:2.5.0
      lifecycle:
        preStop:
          httpGet:
            path: /internal/drain
            port: 8080
      readinessProbe:
        httpGet:
          path: /health/ready
          port: 8080
        periodSeconds: 5
      livenessProbe:
        httpGet:
          path: /health/live
          port: 8080
        periodSeconds: 10
```

Trong ví dụ, `preStop` gọi endpoint nội bộ để ứng dụng chuyển sang trạng thái draining trước khi kubelet gửi tín hiệu dừng. Ứng dụng vẫn cần xử lý `SIGTERM` để hoàn tất quy trình. Endpoint phải được bảo vệ và phản hồi nhanh; không nên dùng hook để chờ vô hạn.

`terminationGracePeriodSeconds` là ngân sách chung cho cả hook và quá trình process dừng, không phải thời gian riêng chỉ dành cho ứng dụng sau khi nhận `SIGTERM`. Vì vậy, cần tính thời gian cho `preStop`, thời gian lan truyền việc rút traffic, thời gian xử lý request/message còn lại và thời gian đóng tài nguyên. Các bước có thể chồng lấn, nhưng tổng thời gian thực tế phải nằm trong grace period.

Việc Pod được đánh dấu terminating và cập nhật endpoint không đồng nghĩa mọi load balancer đã ngừng gửi request ngay lập tức. Ứng dụng vẫn nên chịu được request mới tới trong khoảng lan truyền, ví dụ trả lỗi retryable hoặc đóng kết nối theo giao thức.

## 8. Lập ngân sách thời gian drain

Thời gian dừng cần dựa trên dữ liệu vận hành. Một công thức lập kế hoạch đơn giản là:

\[
T_{grace} \geq T_{preStop} + T_{drain} + T_{cleanup} + T_{margin}
\]

Trong đó:

- `T_preStop`: thời gian hook hoặc thao tác khởi động drain.
- `T_drain`: khoảng thời gian dành cho request, stream hoặc message đang chạy hoàn tất.
- `T_cleanup`: thời gian đóng connection, flush telemetry và giải phóng tài nguyên.
- `T_margin`: phần dự phòng cho scheduler, network và dao động tải.

Nếu hook đã thực hiện một phần công việc drain, hãy tính phần thời gian đó đúng một lần khi lập ngân sách. Không đặt grace period chỉ bằng p50 của request; nên xem xét phân phối latency, request dài, tác vụ nền và giới hạn SLO.

Ví dụ, API có request timeout tối đa 20 giây, drain window 25 giây, cleanup 5 giây và dự phòng 10 giây. Nếu preStop cần thêm 5 giây, ngân sách tham khảo là 45 giây; có thể chọn grace period 60 giây để có biên an toàn, sau đó xác minh bằng thử nghiệm. Các con số phải phản ánh đặc tính thật của ứng dụng.

Nếu công việc có thể chạy lâu hơn grace period, cần thay đổi thiết kế: checkpoint, chuyển công việc sang worker khác, dừng nhận job mới sớm hơn hoặc tách tác vụ dài khỏi vòng đời request của service.

## 9. Kết hợp draining với rolling update và giới hạn capacity

Trong rolling update, nền tảng thay instance theo từng đợt. Cấu hình rollout cần bảo đảm còn đủ capacity trong lúc instance mới khởi động và instance cũ drain.

Các yếu tố cần cân nhắc:

- **Max unavailable:** số instance tối đa có thể không sẵn sàng trong rollout.
- **Max surge:** số instance bổ sung có thể được tạo vượt số replica mong muốn.
- **Readiness gate:** chỉ đưa instance mới vào traffic khi nó thực sự sẵn sàng.
- **Drain time:** giữ instance cũ đủ lâu để request và kết nối hiện tại kết thúc.
- **Capacity headroom:** cluster còn CPU, memory và network để chạy đồng thời instance cũ và mới.
- **PodDisruptionBudget:** trong Kubernetes, PDB giới hạn một số voluntary disruption thông qua Eviction API; nó không thay thế `maxUnavailable` của Deployment rollout và không bảo vệ khỏi mọi loại gián đoạn.

Nếu max surge quá thấp, rollout có thể chậm vì phải đợi instance cũ drain. Nếu max unavailable quá cao, capacity phục vụ có thể giảm dưới mức cần thiết. Cần tính tới cả thời gian startup của instance mới và thời gian shutdown của instance cũ.

## 10. Kết nối dài hạn, session và trạng thái cục bộ

Các kết nối dài hạn có hành vi khác request HTTP ngắn. WebSocket, gRPC stream, TCP session và kết nối database có thể tồn tại lâu hơn thời gian drain thông thường.

Để thay thế an toàn:

- Đặt giới hạn tuổi tối đa cho connection hoặc stream nếu phù hợp.
- Gửi thông báo shutdown/GOAWAY để client ngừng tạo stream mới.
- Thiết kế client reconnect với backoff và jitter.
- Lưu session hoặc trạng thái quan trọng ở nơi dùng chung/bền vững thay vì chỉ trong memory của instance.
- Nếu cần sticky session, xác định hành vi khi instance bị loại khỏi pool và thời điểm session hết hạn.
- Không xóa instance cũ khi vẫn còn trạng thái duy nhất chưa được chuyển giao hoặc lưu bền vững.

Nếu ứng dụng giữ giỏ hàng, workflow hoặc trạng thái phiên chỉ trong RAM, việc thay thế có thể làm mất trạng thái đó. Cần chuyển state sang database/cache dùng chung hoặc có cơ chế serialize và khôi phục phù hợp trước khi kết thúc process.

## 11. Dừng và thay thế workload có trạng thái

Database, queue broker, StatefulSet, worker có checkpoint và dịch vụ giữ leader thường cần quy trình dừng riêng. Việc kết thúc process không bảo đảm vai trò hoặc dữ liệu đã được chuyển giao an toàn.

Ví dụ cần chú ý:

- **Leader-based service:** từ bỏ lease hoặc leadership trước khi thoát để tránh hai instance cùng nghĩ mình là leader.
- **Database:** ngừng nhận transaction mới, chờ transaction đang chạy, đóng session và bảo đảm replica/failover ở trạng thái phù hợp.
- **Queue consumer:** dừng poll, hoàn tất hoặc trả lại message và chỉ ACK sau khi kết quả bền vững.
- **Stateful workload:** kiểm tra volume detach/attach, identity ổn định và thứ tự dừng/khởi động theo yêu cầu của ứng dụng.
- **Batch job:** lưu checkpoint và trạng thái execution để instance thay thế không chạy lại toàn bộ ngoài ý muốn.

Với dữ liệu có thể thay đổi, cần xác định phiên bản cũ và mới có thể cùng đọc/ghi trong giai đoạn rollout không. Graceful shutdown không giải quyết được incompatibility của schema hoặc message format; những thay đổi đó cần chiến lược tương thích riêng.

## 12. Quan sát quá trình drain và xác minh thay thế

Để biết drain có hoạt động đúng, cần đo được trạng thái thay vì chỉ nhìn Pod đã biến mất.

Các tín hiệu nên theo dõi:

- Số request in-flight khi drain bắt đầu và khi process thoát.
- Thời gian từ readiness failure tới khi traffic mới ngừng đến.
- Số request bị reset, timeout hoặc trả lỗi trong giai đoạn thay thế.
- Số connection/stream còn mở và thời gian đóng kết nối cuối cùng.
- Số message đang xử lý, requeue, redelivery và ACK.
- Thời gian shutdown, số lần hết grace period và số process bị SIGKILL.
- Số replica ready so với desired replicas trong rollout.
- Lỗi nghiệp vụ, duplicate operation và backlog sau khi thay thế.

Log nên ghi sự kiện `drain_started`, `readiness_disabled`, `stop_accepting`, `inflight_remaining`, `shutdown_complete` và lý do kết thúc, gắn với instance ID và deployment ID. Không ghi payload nhạy cảm hoặc token vào log.

Sau khi thay thế, xác minh instance mới đã nhận traffic, request thành công, message được xử lý, session có thể reconnect và không còn công việc bị bỏ sót. Nếu một instance cũ phải bị kill cưỡng bức, cần điều tra vì sao drain không hoàn tất và đánh giá khả năng xử lý trùng hoặc mất dữ liệu.

## 13. Ví dụ: thay thế một worker xử lý đơn hàng

Giả sử `order-worker` liên tục đọc message từ queue và mỗi message có thể mất 8 đến 25 giây để xử lý. Khi rollout, worker mới được khởi động trước. Worker cũ cần dừng nhận message mới, hoàn tất message đang chạy và thoát.

Quy trình có thể là:

1. Worker mới khởi động, kết nối queue và báo readiness khi có thể tiêu thụ.
2. Worker cũ nhận lệnh drain, ngừng poll message mới.
3. Worker cũ hoàn tất message hiện tại và ghi kết quả bền vững.
4. Worker ACK message sau khi commit thành công.
5. Nếu hết drain deadline, worker không ACK message chưa hoàn tất; broker có thể giao lại theo visibility timeout hoặc cơ chế requeue.
6. Worker cũ đóng consumer và kết nối, rồi thoát.
7. Worker mới tiếp tục xử lý queue và metric xác nhận backlog giảm bình thường.

Nếu worker đã ghi kết quả nhưng bị kill trước ACK, message có thể được giao lại. Vì vậy, xử lý đơn hàng cần idempotency key hoặc kiểm tra trạng thái để lần giao lại không tạo đơn hoặc trừ tiền lần thứ hai.

## 14. Checklist trước khi triển khai cơ chế shutdown

Trước khi phát hành, hãy xác nhận:

- [ ] Ứng dụng có trạng thái drain rõ ràng và có cách bắt đầu drain.
- [ ] Readiness chuyển sang không sẵn sàng trước khi instance ngừng nhận công việc mới.
- [ ] Có tính đến thời gian lan truyền endpoint và load balancer.
- [ ] Request mới trong giai đoạn chuyển tiếp được xử lý theo chính sách retry phù hợp.
- [ ] Request/stream đang chạy có deadline và cơ chế đóng kết nối đúng giao thức.
- [ ] Worker ngừng poll và xử lý ACK/NACK/requeue an toàn.
- [ ] Tác vụ dài có checkpoint hoặc cơ chế tiếp tục sau khi instance bị thay thế.
- [ ] Process chính nhận được SIGTERM và có shutdown handler.
- [ ] preStop hook, drain window, cleanup và grace period được tính chung.
- [ ] Có đủ capacity trong lúc instance mới khởi động và instance cũ drain.
- [ ] Session/state quan trọng không chỉ tồn tại trong memory của instance sắp dừng.
- [ ] Có metric/log cho drain duration, in-flight work, forced kill và kết quả rollout.
- [ ] Đã thử nghiệm shutdown trong điều kiện tải, request dài và dependency chậm.

## 15. Những sai lầm thường gặp

- **Chỉ xóa Pod hoặc dừng process:** request và message đang chạy có thể bị ngắt giữa chừng.
- **Cho rằng readiness failure ngắt mọi kết nối ngay lập tức:** endpoint và load balancer cần thời gian cập nhật; kết nối cũ vẫn có thể tồn tại.
- **Đặt grace period quá ngắn:** ứng dụng bị SIGKILL trước khi hoàn tất drain và cleanup.
- **Dùng preStop để chờ lâu mà không tính ngân sách:** hook tiêu thụ chính thời gian grace period dành cho toàn bộ quá trình dừng.
- **Không chuyển tiếp SIGTERM tới process chính:** shell wrapper giữ tín hiệu và ứng dụng không chạy shutdown handler.
- **ACK message trước khi lưu kết quả:** process có thể bị dừng sau ACK và làm mất công việc.
- **Retry request không có idempotency:** client gửi lại thao tác đã được xử lý có thể tạo tác động trùng.
- **Chỉ kiểm tra process đã thoát:** không biết traffic, stream hoặc message có được xử lý an toàn hay không.
- **Không tính capacity trong rolling update:** các instance còn lại bị quá tải trong khi instance mới chưa sẵn sàng.
- **Chỉ thử nghiệm với request ngắn:** lỗi chỉ xuất hiện khi có stream, upload hoặc job kéo dài.

Một quy trình thay thế an toàn cần đồng bộ readiness, traffic routing, xử lý công việc đang chạy và thời hạn shutdown. Khi ứng dụng biết dừng nhận việc mới, hoàn tất hoặc chuyển giao phần việc còn lại, rồi thoát trước deadline, nền tảng có thể thay instance theo từng đợt mà giảm lỗi gián đoạn và hạn chế mất hoặc xử lý trùng công việc.
