# Kiểm tra graceful shutdown trong lúc vẫn có công việc

Một dịch vụ đang xử lý request hoặc tác vụ nền không thể luôn dừng ngay khi nhận lệnh shutdown. Nếu process thoát tức thì, request đang chạy có thể bị ngắt, transaction có thể ở trạng thái chưa xác định, message đã nhận có thể chưa được xác nhận hoặc job có thể bị thực hiện lại. **Graceful shutdown** là quá trình ngừng nhận công việc mới, cho công việc đang thực hiện một khoảng thời gian để hoàn tất hoặc bàn giao an toàn, giải phóng tài nguyên và kết thúc process trong một giới hạn thời gian đã định.

Kiểm thử graceful shutdown cần xác minh hành vi trong lúc còn request, transaction, message, job hoặc stream đang hoạt động. Mục tiêu là bảo đảm dịch vụ dừng có kiểm soát, không nhận thêm công việc sau thời điểm ngừng nhận, không mất hoặc tạo hiệu ứng trùng, và không vượt quá shutdown deadline. Cần kiểm tra cả đường dừng bình thường lẫn trường hợp công việc bị treo, phụ thuộc không phản hồi hoặc tiến trình bị buộc dừng khi hết thời hạn.

## 1. Mục tiêu và các giai đoạn của graceful shutdown

Một quy trình dừng có kiểm soát thường gồm các giai đoạn:

1. **Nhận tín hiệu dừng:** process nhận SIGTERM, lệnh từ runtime, orchestrator hoặc cơ chế quản trị tương đương.
2. **Đánh dấu không nhận traffic mới:** readiness chuyển sang trạng thái không sẵn sàng; load balancer hoặc service discovery ngừng định tuyến request mới đến instance.
3. **Ngừng nhận công việc mới:** listener HTTP, consumer, scheduler hoặc worker ngừng nhận request/job/message mới.
4. **Drain công việc đang chạy:** request, transaction, message handler và job đang hoạt động được phép hoàn tất trong thời gian giới hạn.
5. **Bàn giao hoặc lưu trạng thái:** công việc chưa thể hoàn tất được checkpoint, release lease, trả message về queue hoặc chuyển cho worker khác theo hợp đồng.
6. **Đóng tài nguyên:** flush dữ liệu cần thiết, đóng connection pool, client, executor, socket và file.
7. **Kết thúc process:** process thoát trước deadline; nếu không, runtime có thể gửi tín hiệu buộc dừng.

Các giai đoạn có thể chồng lấn tùy kiến trúc. Điều quan trọng là thứ tự và điều kiện chuyển trạng thái phải rõ ràng. Ví dụ, nếu đóng database pool trước khi request đang chạy hoàn tất, các request đó sẽ thất bại trong lúc shutdown. Nếu dừng consumer sau khi đã đóng broker client, việc hoàn tất hoặc trả message có thể không còn khả thi.

## 2. Phân biệt readiness, liveness và trạng thái shutdown

Readiness cho biết instance có nên nhận traffic mới hay không. Liveness cho biết process có còn hoạt động và cần được giữ hay khởi động lại. Khi bắt đầu shutdown:

- Readiness nên chuyển sang not ready để giảm traffic mới.
- Liveness không nên khiến orchestrator restart process đang chủ động drain.
- Endpoint hoặc metric trạng thái shutdown cần thể hiện instance đang draining.
- Service discovery/load balancer cần có thời gian cập nhật endpoint trước khi listener bị đóng hoàn toàn.

Một process có thể vẫn live nhưng không còn ready. Nếu readiness và liveness dùng chung một endpoint hoặc cùng một điều kiện, orchestrator có thể hiểu nhầm trạng thái và khởi động lại instance khi nó đang drain.

Kiểm thử cần xác minh:

- Readiness chuyển trạng thái theo đúng thời điểm nhận shutdown.
- Traffic mới giảm về 0 sau thời gian propagation đã định.
- Request đã được định tuyến trước đó có đủ thời gian đến instance.
- Liveness vẫn đạt trong giai đoạn drain nếu process còn hoạt động bình thường.
- Instance không được đưa trở lại service discovery khi đang shutdown.

Không giả định việc readiness trả 503 đồng nghĩa load balancer đã ngừng gửi traffic ngay lập tức. Cần tính đến chu kỳ health check, cache endpoint, connection reuse, keep-alive và thời gian propagation ở từng lớp.

## 3. Xác định loại công việc đang hoạt động

Mỗi loại công việc có quy tắc kết thúc và bàn giao khác nhau:

| Loại công việc | Điều cần bảo vệ khi shutdown | Bằng chứng hoàn tất hoặc bàn giao |
| --- | --- | --- |
| HTTP request ngắn | Response hoàn tất đúng hợp đồng hoặc lỗi có kiểm soát | Request count, status, latency và trace |
| Request dài/streaming | Kết thúc theo deadline hoặc thông báo đóng stream rõ ràng | Thời điểm stream kết thúc, bytes và trạng thái client |
| Database transaction | Commit/rollback xác định; không giữ transaction mở vô hạn | Commit/rollback log, transaction ID và đối soát |
| Message consumer | Ngừng nhận message mới; ack sau khi xử lý hoặc trả lại để redelivery | Offset/ack, queue state, delivery count |
| Background job | Hoàn tất, checkpoint hoặc release lease để worker khác tiếp tục | Job ID, checkpoint, lease owner và trạng thái |
| Scheduled task | Không bắt đầu lần chạy mới; xử lý lần đang chạy | Scheduler state, active task count |
| WebSocket/session | Thông báo đóng, drain hoặc reconnect theo hợp đồng | Close code, session count và reconnect result |
| Batch/stream processor | Lưu checkpoint nhất quán và bàn giao partition | Checkpoint, offset, watermark và ownership |

Không thể dùng một timeout chung mà không hiểu loại công việc. Một request đọc ngắn có thể được drain trong vài giây; một batch job có thể cần checkpoint để tiếp tục sau khi process thoát.

## 4. Ngừng nhận công việc mới trước khi drain

Thứ tự phổ biến là ngừng nhận việc mới trước, sau đó chờ công việc hiện tại. Nếu worker tiếp tục nhận job trong lúc đang shutdown, số công việc cần drain có thể tăng mãi hoặc vượt deadline.

Với HTTP service:

- Readiness chuyển not ready.
- Server ngừng accept connection mới theo chính sách.
- Request đang chạy trên connection hiện hữu được phép hoàn tất.
- Keep-alive connection cần được xử lý để client không gửi thêm request mới vào instance đang drain.
- Request đến sau thời điểm cutoff phải được từ chối hoặc định tuyến lại với response phù hợp.

Với message consumer:

- Pause fetch/poll hoặc ngừng nhận message mới.
- Chờ handler đang chạy hoàn tất trong giới hạn.
- Chỉ ack message sau khi hiệu ứng nghiệp vụ đã được commit.
- Message chưa hoàn tất phải được redelivery hoặc tiếp tục từ checkpoint.
- Release partition/lease đúng quy trình để consumer khác tiếp quản.

Với scheduler:

- Không lập lịch lần chạy mới sau cutoff.
- Chờ hoặc checkpoint lần chạy hiện tại.
- Bảo đảm hai instance không cùng thực hiện một job nếu cơ chế lease/lock yêu cầu độc quyền.

## 5. Drain request HTTP đang thực hiện

HTTP server thường có cơ chế graceful shutdown riêng. Khi shutdown bắt đầu, server có thể ngừng nhận kết nối mới nhưng vẫn chờ request đang chạy. Tuy nhiên, hành vi với HTTP/1.1 keep-alive, HTTP/2 multiplexing, streaming và request đang chờ trong queue có thể khác nhau.

Các điểm cần kiểm tra:

- Request đã vào handler trước cutoff có được drain không?
- Request đang chờ thread pool có được thực hiện hay bị từ chối?
- Connection mới sau cutoff bị đóng hoặc chuyển hướng đúng không?
- Keep-alive connection có nhận request mới sau khi instance bắt đầu drain không?
- HTTP/2 GOAWAY hoặc cơ chế tương đương được gửi đúng lúc?
- Client nhận response hoàn chỉnh hay lỗi kết nối có thể nhận diện?
- Request vượt quá shutdown deadline bị hủy theo chính sách và được ghi nhận?

Không nên mặc định mọi request đang mở đều có thể hoàn tất. Một request có thể bị treo do dependency hoặc client ngừng đọc response. Cần deadline ở tầng request, query và network để drain không bị giữ vô hạn.

### Ví dụ với Spring Boot

Spring Boot hỗ trợ graceful shutdown cho embedded web server qua cấu hình phù hợp phiên bản. Ví dụ cấu hình minh họa:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
```

Giá trị 20 giây chỉ là ví dụ; phải phối hợp với shutdown grace period của container/orchestrator và thời gian drain của load balancer. Cần xác minh phiên bản Spring Boot và server đang dùng vì chi tiết xử lý có thể khác nhau.

## 6. Deadline và ngân sách thời gian shutdown

Shutdown cần có deadline tổng. Nếu orchestrator chỉ cho process 30 giây trước khi gửi SIGKILL, ứng dụng không thể dành 30 giây cho từng giai đoạn độc lập.

Một ngân sách minh họa:

| Giai đoạn | Ngân sách ví dụ |
| --- | ---: |
| Readiness propagation và ngừng traffic | 5 giây |
| Drain request/job đang chạy | 15 giây |
| Flush/checkpoint và đóng client | 5 giây |
| Dự phòng và thoát process | 5 giây |
| **Tổng** | **30 giây** |

Đây chỉ là ví dụ lập ngân sách. Thời gian thật cần dựa trên thời lượng request/job, propagation của load balancer, thời gian flush, khả năng dependency và grace period của nền tảng.

Các timeout con phải nằm trong deadline tổng:

- Request deadline không vượt thời gian còn lại của shutdown.
- Database query/transaction timeout phải cho phép rollback hoặc hoàn tất.
- Executor termination timeout phải hữu hạn.
- Flush/close timeout phải hữu hạn.
- Mỗi bước cần biết thời gian còn lại và có đường xử lý khi hết hạn.

Nếu mỗi thành phần tự chờ timeout riêng mà không dùng deadline chung, tổng thời gian có thể vượt grace period và process bị kill giữa lúc ghi dữ liệu.

## 7. Xử lý công việc không thể hoàn tất trong thời gian drain

Một số công việc không thể hoàn tất trước shutdown deadline. Khi đó, cần một chính sách rõ ràng:

- **Checkpoint:** lưu tiến độ nhất quán để worker khác tiếp tục.
- **Release lease:** nhả quyền sở hữu job/partition để instance khác tiếp quản.
- **Requeue:** trả message về queue hoặc để broker redeliver khi consumer mất kết nối.
- **Cancel an toàn:** hủy thao tác trước commit và rollback transaction.
- **Từ chối có kiểm soát:** trả lỗi/retryable response cho request mới.
- **Chờ đến deadline:** cho công việc còn lại hoàn tất nếu vẫn trong ngân sách.

Không được đánh dấu công việc hoàn tất trước khi hiệu ứng bền vững đã được xác nhận. Với message, ack trước commit có thể làm mất công việc nếu process chết ngay sau đó. Ngược lại, commit xong nhưng chết trước ack có thể dẫn đến redelivery; handler phải idempotent hoặc có deduplication.

Với job dài, checkpoint phải ghi cả dữ liệu tiến độ và trạng thái cần thiết để tiếp tục. Nếu checkpoint không nguyên tử hoặc không gắn với version, worker mới có thể tiếp tục từ trạng thái không nhất quán.

## 8. Transaction và kết quả chưa xác định

Shutdown có thể xảy ra ở bất kỳ thời điểm nào trong transaction:

| Thời điểm | Rủi ro | Hành vi cần xác minh |
| --- | --- | --- |
| Trước khi bắt đầu transaction | Request chưa tạo thay đổi | Request mới bị từ chối hoặc retry an toàn |
| Trong transaction trước commit | Lock và thay đổi chưa commit | Rollback hoặc connection close khiến DB rollback đúng |
| Trong lúc commit | Client chưa biết commit đã thành công hay chưa | Tra cứu trạng thái bằng operation ID/idempotency key |
| Sau commit, trước response | Dữ liệu đã ghi nhưng client không nhận xác nhận | Retry không tạo giao dịch trùng |
| Sau khi gửi message, trước ack | Message có thể được giao lại | Consumer idempotent hoặc dedupe |

Không thể suy ra transaction đã rollback chỉ vì client nhận lỗi connection. Nếu commit đã thành công nhưng response bị mất, thao tác retry có thể tạo tác dụng lặp. Bài test cần đối soát source of truth bằng transaction ID hoặc business key.

Trong giai đoạn shutdown, connection pool nên còn hoạt động đủ lâu để request đang drain hoàn tất. Chỉ đóng pool sau khi server/worker không còn công việc cần database, hoặc khi deadline yêu cầu hủy có kiểm soát.

## 9. Message consumer và bảo đảm không mất hoặc xử lý trùng

Với broker, graceful shutdown thường gồm pause consumer, chờ handler hiện tại, commit offset/ack sau khi xử lý và release partition hoặc connection.

Các tình huống:

- Consumer nhận message nhưng chưa bắt đầu xử lý khi shutdown đến.
- Handler đang chạy và hoàn tất trước deadline.
- Handler đang chạy nhưng deadline hết.
- Business effect đã commit nhưng ack chưa gửi.
- Ack đã gửi nhưng process chưa ghi nhận kết quả.
- Consumer bị rebalance trong lúc xử lý.
- Worker mới nhận lại message sau khi instance cũ dừng.

Kiểm tra các invariant:

- Không ack message trước khi hiệu ứng nghiệp vụ đã được commit.
- Message chưa hoàn tất có thể được redeliver.
- Redelivery không tạo hiệu ứng nghiệp vụ trùng.
- Offset/checkpoint không vượt qua message chưa xử lý nếu semantics yêu cầu thứ tự.
- Consumer mới chỉ tiếp quản sau khi ownership cũ được giải phóng hoặc hết lease.
- Shutdown không làm mất message đang chờ trong buffer nội bộ.

Với Kafka, cần quan tâm consumer poll loop, partition assignment, offset commit và rebalance. Với broker khác, semantics ack/requeue có thể khác; test phải dùng đúng giao thức và cấu hình thực tế.

## 10. Background worker, scheduler và lease

Worker thường chạy công việc dài hơn HTTP request. Khi shutdown, worker phải ngừng lấy job mới, hoàn tất hoặc checkpoint job hiện tại và release lease.

Một quy trình kiểm tra:

1. Tạo job có ID duy nhất và thời lượng đủ dài để quan sát.
2. Xác nhận worker A nhận job và bắt đầu xử lý.
3. Gửi shutdown đến worker A khi job đang chạy.
4. Xác minh worker A không nhận job mới.
5. Nếu job hoàn tất trong deadline, kiểm tra trạng thái DONE và hiệu ứng đúng một lần.
6. Nếu không hoàn tất, xác minh checkpoint/lease được lưu hoặc hết hạn an toàn.
7. Khởi động worker B và xác minh nó tiếp tục từ điểm hợp lệ.
8. Đối soát kết quả để phát hiện mất, trùng hoặc bỏ qua bước.

Lease cần có expiry và fencing token nếu worker cũ có thể tiếp tục chạy sau khi mất quyền sở hữu. Nếu chỉ dựa vào timeout lease, worker A có thể tỉnh lại và ghi dữ liệu sau khi worker B đã tiếp quản. Fencing token hoặc kiểm tra owner/version ở nơi ghi giúp từ chối thao tác từ worker cũ.

Scheduler cần tránh bắt đầu một lần chạy mới trong thời gian drain. Nếu job định kỳ chạy theo cron, xác minh lần chạy tiếp theo được bỏ qua, trì hoãn hoặc tiếp quản theo chính sách, không tạo hai lần chạy cùng kỳ.

## 11. WebSocket, streaming và kết nối dài

Kết nối dài có thể giữ session, buffer và tài nguyên trong thời gian shutdown. Cần xác định cách thông báo cho client:

- Gửi close frame hoặc event báo server đang shutdown.
- Ngừng nhận message mới theo hợp đồng.
- Cho phép message đang xử lý hoàn tất trong thời gian giới hạn.
- Client reconnect đến instance khác với backoff và jitter.
- Session state được lưu hoặc khôi phục nếu sản phẩm yêu cầu.
- Không phát lại event đã xác nhận nếu semantics không cho phép.

Với streaming response, server có thể gửi tín hiệu kết thúc hoặc cắt stream theo deadline. Test cần kiểm tra client phân biệt kết thúc bình thường với kết nối bị reset, và có thể resume từ cursor/checkpoint nếu giao thức hỗ trợ.

Không để một kết nối idle vô thời hạn giữ shutdown. Có thể áp dụng deadline đóng session, nhưng phải thống nhất với hợp đồng người dùng và chính sách reconnect.

## 12. Tích hợp với orchestrator và load balancer

Trong Kubernetes hoặc nền tảng điều phối tương tự, việc dừng pod thường gồm nhiều thành phần: pod nhận tín hiệu kết thúc, endpoint readiness thay đổi, load balancer cập nhật danh sách backend, lifecycle hook có thể chạy, process nhận SIGTERM và sau grace period có thể bị SIGKILL.

Các điểm cần xác minh:

- Readiness chuyển not ready và endpoint được loại khỏi service.
- PreStop hook, nếu có, không tiêu thụ hết grace period trước khi process bắt đầu drain.
- Ứng dụng nhận SIGTERM và bắt đầu shutdown đúng lúc.
- terminationGracePeriodSeconds đủ cho propagation, drain và cleanup.
- Load balancer không gửi request mới sau thời gian propagation đã định.
- Process thoát trước deadline; nếu không, bằng chứng cho thấy bước nào bị treo.
- Pod thay thế trở nên ready để capacity không giảm dưới ngưỡng.

Thời gian trong PreStop hook thường nằm trong grace period tổng, nên không cộng ngân sách hook ngoài deadline. Cần tránh cấu hình hook ngủ lâu rồi mới gửi tín hiệu cho ứng dụng, khiến thời gian drain thực tế bị rút ngắn.

Với rolling deployment, cần kiểm tra surge/unavailable settings và capacity còn lại trong lúc một hoặc nhiều instance đang drain. Một instance dừng đúng quy trình nhưng nhiều instance dừng đồng thời có thể làm dịch vụ thiếu capacity.

## 13. Kiểm thử đồng thời nhiều instance và rolling shutdown

Một dịch vụ có thể có nhiều replica. Khi rollout hoặc scale-in, nhiều instance có thể nhận shutdown gần nhau. Test cần xác minh:

- Số instance ready còn lại đủ phục vụ tải.
- Load balancer phân phối traffic đến instance còn nhận request.
- Instance đang drain không nhận thêm công việc.
- Consumer group/partition/lease được chuyển giao đúng.
- Không có hai worker cùng sở hữu job độc quyền.
- Cache/session state được xử lý đúng khi instance rời cụm.
- Shutdown của một instance không làm mất quorum hoặc capacity của dependency.

Có thể chạy workload liên tục, lần lượt gửi shutdown đến từng instance và quan sát SLI/SLO. Sau đó tăng tốc độ rollout để tìm giới hạn số instance có thể drain đồng thời. Không dùng một test dừng tất cả replica cùng lúc để đại diện cho rolling shutdown có kiểm soát.

## 14. Thiết kế bài kiểm thử graceful shutdown

Một kịch bản tổng quát:

### Chuẩn bị

1. Xác định loại công việc: request, transaction, message, job, stream hoặc tổ hợp.
2. Định nghĩa shutdown signal, cutoff nhận việc mới và deadline tổng.
3. Xác định số công việc đang chạy, thời lượng dự kiến và cách nhận diện từng công việc.
4. Ghi baseline SLI/SLO, capacity, queue, pool và số instance.
5. Chuẩn bị dữ liệu đối soát, idempotency key, checkpoint hoặc lease nếu cần.
6. Xác định điều kiện dừng an toàn và cách khôi phục môi trường.

### Thực hiện

1. Khởi động dịch vụ và dependency ở trạng thái khỏe.
2. Gửi workload để tạo request/job/message đang hoạt động.
3. Xác minh các công việc đã bắt đầu và ghi ID/timestamp.
4. Gửi shutdown signal trong khi công việc còn đang chạy.
5. Theo dõi readiness, traffic mới, active work, queue, transaction và log lifecycle.
6. Gửi thêm request sau cutoff để xác minh instance không nhận công việc mới.
7. Chờ drain hoặc hết deadline theo từng loại công việc.
8. Xác minh checkpoint, requeue, rollback, commit hoặc lease handoff.
9. Xác minh process thoát đúng deadline và tài nguyên được đóng.
10. Khởi động instance thay thế hoặc worker mới; xác minh công việc tiếp tục an toàn.
11. Đối soát dữ liệu, message, response và SLI/SLO.

### Kiểm tra đường buộc dừng

Thực hiện riêng một tình huống công việc không thể hoàn tất trong deadline. Xác minh:

- Process không chờ vô hạn.
- Timeout tổng có hiệu lực.
- Công việc chưa hoàn tất được xử lý theo chính sách crash/restart.
- Không ack hoặc đánh dấu DONE trước khi hiệu ứng bền vững.
- Worker mới có thể tiếp tục hoặc retry an toàn.
- Có cảnh báo và bằng chứng cho việc shutdown bị buộc dừng.

Không nên dùng SIGKILL làm đường shutdown bình thường. Nó chỉ nên đại diện cho tình huống hết grace period hoặc process không phản hồi, để kiểm tra tính bền vững của dữ liệu và khả năng phục hồi sau crash.

## 15. Ma trận tình huống cần kiểm tra

| Tình huống | Cách tạo | Kết quả mong đợi |
| --- | --- | --- |
| Request ngắn đang chạy | Gửi request rồi shutdown trước khi response hoàn tất | Request được drain và response hoàn chỉnh trong deadline |
| Request mới sau cutoff | Tiếp tục gửi request sau khi readiness chuyển not ready | Instance từ chối hoặc không nhận request mới theo hợp đồng |
| Keep-alive/HTTP2 | Giữ kết nối lâu và gửi request mới khi drain | Không nhận thêm stream/request ngoài chính sách |
| Request treo ở dependency | Làm dependency chậm hoặc không phản hồi | Request timeout; shutdown không vượt deadline |
| Transaction trước commit | Shutdown giữa transaction | Rollback hoặc trạng thái được xác định, không để transaction treo |
| Mất response sau commit | Ngắt response sau khi commit | Retry không tạo giao dịch trùng |
| Consumer đang xử lý | Shutdown khi handler đang chạy | Handler hoàn tất hoặc message được redeliver an toàn |
| Worker job dài | Shutdown khi job chưa hoàn tất | Checkpoint/lease handoff đúng; worker mới tiếp tục |
| Scheduler | Shutdown sát thời điểm cron | Không tạo lần chạy trùng hoặc bỏ sót ngoài chính sách |
| WebSocket/stream | Duy trì kết nối dài khi shutdown | Client nhận close/reconnect behavior rõ ràng |
| Nhiều replica rollout | Drain lần lượt nhiều instance | Capacity và SLI/SLO vẫn trong giới hạn |
| Hết grace period | Giữ công việc quá deadline | Process bị dừng theo chính sách; dữ liệu vẫn có thể phục hồi |
| Cleanup lỗi | Làm một client close/flush thất bại | Lỗi được ghi nhận; process vẫn tuân thủ deadline |

Mỗi tình huống cần có fault profile, deadline, dữ liệu đầu vào, tiêu chí pass/fail và cách khôi phục. Không kết luận graceful shutdown đạt chỉ từ log “shutdown complete”; phải đối chiếu công việc và dữ liệu.

## 16. Metric, log và bằng chứng cần thu thập

Theo dõi các chỉ số:

- Shutdown signal received và shutdown reason.
- Thời gian từ signal đến readiness false.
- Thời gian propagation để ngừng nhận traffic.
- Số request mới sau cutoff.
- Active request, active job, in-flight transaction và active handler.
- Queue depth, message in-flight, ack/requeue và consumer lag.
- Số job checkpointed, completed, cancelled hoặc handed off.
- Thời gian drain, flush, close từng dependency và tổng shutdown duration.
- Số connection/socket/thread còn lại khi process thoát.
- Exit code, termination reason và việc có bị SIGKILL hay không.
- Error rate, latency và throughput trong lúc rolling shutdown.

Log cần có lifecycle event rõ ràng như shutdown_started, readiness_disabled, accepting_work_stopped, drain_started, drain_deadline_reached, checkpoint_saved, lease_released, resources_closed và process_exit. Tên event là ví dụ; hệ thống có thể dùng schema khác nhưng phải truy vết được thứ tự.

Gắn Run ID, instance ID, release/config revision và job/request ID vào log hoặc trace. Tránh dùng ID duy nhất làm metric label có cardinality cao. Timestamp giữa các thành phần cần đồng bộ; thời lượng trong cùng process nên đo bằng monotonic clock.

## 17. Tiêu chí đánh giá

Một bài graceful shutdown đạt yêu cầu khi các điều kiện liên quan được xác minh:

**Ngừng nhận công việc**

- Readiness và routing thay đổi đúng thời điểm.
- Không có công việc mới được nhận sau cutoff ngoài phần đã nằm trong propagation window.
- Consumer/scheduler ngừng nhận việc mới.

**Drain và bàn giao**

- Công việc hoàn tất đúng hợp đồng hoặc được checkpoint/requeue/release lease.
- Transaction có kết quả xác định hoặc có thể đối soát.
- Message không bị mất; redelivery không tạo hiệu ứng trùng.
- Request đang chạy được drain hoặc kết thúc theo deadline rõ ràng.

**Thời gian và tài nguyên**

- Tổng shutdown duration nằm trong grace period.
- Timeout con không vượt deadline tổng.
- Client, pool, executor, socket và file được đóng theo thứ tự.
- Process thoát sạch hoặc đường buộc dừng có thể phục hồi an toàn.

**Dịch vụ toàn cụm**

- Capacity còn lại đủ trong rolling shutdown.
- SLI/SLO không vi phạm ngoài ngân sách cho phép.
- Instance mới/worker mới tiếp quản và xử lý công việc còn lại.

Nếu process thoát đúng deadline nhưng mất message hoặc tạo giao dịch trùng, bài test vẫn fail. Nếu dữ liệu an toàn nhưng process vượt grace period và bị kill, tiêu chí thời gian vẫn fail. Cần đánh giá riêng từng chiều.

## 18. Những lỗi thiết kế và kiểm thử thường gặp

- Đóng database pool trước khi request đang chạy hoàn tất.
- Chuyển readiness chậm khiến load balancer tiếp tục gửi traffic mới.
- Chỉ kiểm tra HTTP request mà bỏ qua message, scheduler và worker.
- Dùng timeout riêng cho từng thành phần khiến tổng thời gian vượt grace period.
- Ack message trước khi commit hiệu ứng nghiệp vụ.
- Không idempotent khi message được redeliver sau shutdown.
- Không checkpoint job dài hoặc không release lease.
- Để worker cũ tiếp tục ghi sau khi worker mới đã tiếp quản.
- Coi process exit code 0 là bằng chứng mọi công việc đã hoàn tất.
- Không kiểm tra request mới trên keep-alive hoặc HTTP/2 trong lúc drain.
- Dùng SIGKILL làm đường dừng thông thường.
- Rollout quá nhiều replica cùng lúc làm capacity tụt dưới ngưỡng.
- Không giữ log/bằng chứng trước khi container và volume bị dọn.

## 19. Checklist kiểm thử graceful shutdown

- [ ] Shutdown signal và tổng grace period được xác định rõ.
- [ ] Readiness chuyển not ready trước khi ngừng listener theo chính sách.
- [ ] Liveness không khiến instance bị restart trong lúc drain hợp lệ.
- [ ] HTTP server, consumer và scheduler ngừng nhận việc mới.
- [ ] Request, stream, transaction, message và job đang chạy được thống kê.
- [ ] Công việc có thể hoàn tất được drain trong deadline.
- [ ] Công việc chưa hoàn tất được checkpoint, requeue, rollback hoặc bàn giao.
- [ ] Ack/commit và idempotency ngăn mất hoặc xử lý trùng.
- [ ] Lease/fencing ngăn worker cũ ghi sau khi worker mới tiếp quản.
- [ ] Timeout con nằm trong deadline tổng và không chờ vô hạn.
- [ ] Connection pool, client, executor và tài nguyên được đóng đúng thứ tự.
- [ ] Process thoát trước grace period hoặc đường forced termination phục hồi an toàn.
- [ ] Rolling shutdown giữ đủ capacity và SLI/SLO.
- [ ] Metric, log, timeline và đối soát dữ liệu được lưu đầy đủ.

Graceful shutdown đáng tin cậy phải bảo vệ công việc đang diễn ra từ lúc ngừng nhận việc mới đến khi process thoát. Kiểm thử cần bao phủ request, transaction, message, job và kết nối dài; kiểm tra deadline tổng, checkpoint, idempotency, lease handoff và hành vi khi buộc dừng. Khi đối chiếu cả thời gian shutdown lẫn dữ liệu sau khi instance mới tiếp quản, nhóm có thể chứng minh việc triển khai, scale-in hoặc bảo trì không làm mất công việc và không tạo tác dụng nghiệp vụ trùng.
