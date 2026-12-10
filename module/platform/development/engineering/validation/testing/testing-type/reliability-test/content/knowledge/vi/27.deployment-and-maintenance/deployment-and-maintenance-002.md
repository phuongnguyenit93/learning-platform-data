# Graceful shutdown và xử lý request đang thực hiện

Graceful shutdown là cách một tiến trình hoặc instance dừng hoạt động có trật tự để các request đang xử lý có cơ hội hoàn tất, trong khi request mới được chuyển sang instance khác hoặc bị từ chối có kiểm soát. Cơ chế này đặc biệt quan trọng khi triển khai phiên bản mới, scale in, thay node, bảo trì hoặc phục hồi sau sự cố. Nếu tiến trình dừng đột ngột, request có thể bị ngắt giữa chừng, giao dịch có kết quả không rõ ràng, message bị xử lý lặp và người dùng phải thử lại.

Trong kiểm thử độ tin cậy, cần xác minh toàn bộ vòng đời dừng: instance được rút khỏi lưu lượng, ngừng nhận công việc mới, xử lý các request đang chạy, hoàn tất hoặc bàn giao tác vụ nền, đóng kết nối và thoát trước thời hạn cho phép. Một tiến trình thoát với mã thành công chưa đủ chứng minh dịch vụ đã dừng an toàn; phải kiểm tra kết quả đầu cuối và dữ liệu sau khi dừng.

## 1. Vì sao cần graceful shutdown?

Một instance đang phục vụ có thể đồng thời giữ nhiều loại công việc:

- Request HTTP đang đọc hoặc ghi dữ liệu.
- RPC hoặc lời gọi nội bộ đang chờ một dịch vụ phụ thuộc.
- Giao dịch database đã bắt đầu nhưng chưa commit hoặc rollback.
- Message đã được nhận khỏi queue nhưng chưa được xác nhận hoàn tất.
- Tác vụ nền đang xử lý batch, tạo báo cáo hoặc ghi file.
- Kết nối dài hạn như WebSocket, streaming response hoặc server-sent events.

Nếu tiến trình bị kết thúc ngay, các công việc này có thể bị cắt ngang. Ví dụ, client đã gửi yêu cầu tạo đơn nhưng kết nối bị đóng trước khi nhận phản hồi. Server có thể đã commit giao dịch, trong khi client không biết kết quả và gửi lại. Nếu thao tác không idempotent, đơn hàng có thể bị tạo trùng.

Graceful shutdown giúp giảm lỗi do triển khai và bảo trì, bảo vệ tính toàn vẹn dữ liệu, hạn chế gián đoạn và làm cho thời gian ngừng instance có thể dự đoán. Nó không bảo đảm mọi request đều hoàn tất: request có thể vượt quá thời hạn dừng, phụ thuộc có thể không phản hồi hoặc hệ điều hành có thể buộc kết thúc tiến trình. Vì vậy, ứng dụng vẫn cần deadline, timeout, idempotency và cơ chế phục hồi.

## 2. Các giai đoạn của một lần shutdown có trật tự

Một quy trình phổ biến gồm các giai đoạn sau:

1. **Nhận tín hiệu dừng:** tiến trình nhận yêu cầu shutdown từ bộ điều phối, hệ điều hành hoặc người vận hành.
2. **Ngừng nhận lưu lượng mới:** instance chuyển sang trạng thái không sẵn sàng (not ready) để load balancer hoặc orchestrator ngừng định tuyến request mới đến nó.
3. **Ngừng nhận công việc mới ở bên trong:** đóng cổng nhận request hoặc từ chối công việc mới từ queue, scheduler và consumer.
4. **Drain request đang chạy:** cho các request đã được nhận tiếp tục hoàn tất trong khoảng thời gian giới hạn.
5. **Hoàn tất hoặc bàn giao tác vụ nền:** xử lý xong, lưu checkpoint hoặc nhả lease/visibility để worker khác có thể tiếp tục an toàn.
6. **Đóng kết nối và tài nguyên:** hoàn tất response, đóng listener, pool kết nối, client phụ thuộc, file và telemetry exporter theo thứ tự.
7. **Thoát tiến trình:** kết thúc trước deadline shutdown; nếu vượt deadline, bộ quản lý có thể buộc dừng theo chính sách.

Thứ tự cụ thể phụ thuộc kiến trúc. Ví dụ, consumer queue có thể cần ngừng nhận message trước khi đánh dấu toàn bộ instance not ready; một API có thể cần đánh dấu not ready trước, chờ propagation của load balancer rồi mới đóng listener. Điều quan trọng là xác định rõ mỗi bước có tín hiệu xác nhận nào và bước sau chỉ bắt đầu khi điều kiện cần thiết đã đạt.

## 3. Ngừng nhận request mới và rút instance khỏi lưu lượng

Khi shutdown bắt đầu, instance cần được loại khỏi đường định tuyến. Có thể thực hiện bằng readiness probe, service registry, load balancer draining hoặc cơ chế điều phối tương đương. Readiness thể hiện instance có nên nhận traffic hay không; liveness thể hiện tiến trình có còn hoạt động hay cần khởi động lại. Không nên dùng liveness thay cho readiness trong quy trình drain.

Việc cập nhật readiness không có hiệu lực tức thời ở mọi nơi. Load balancer, DNS cache, service mesh, proxy hoặc client có thể còn giữ thông tin định tuyến cũ. Do đó, cần tính đến khoảng trễ propagation và có thể duy trì listener trong một khoảng ngắn để xử lý kết nối đã được thiết lập hoặc request còn đến muộn.

Các hành vi cần xác minh:

- Readiness chuyển sang not ready ngay khi bắt đầu drain.
- Bộ điều phối hoặc load balancer ngừng gửi request mới sau thời gian propagation dự kiến.
- Request đến muộn được xử lý theo chính sách: hoàn tất nếu đã vào hệ thống hoặc nhận lỗi có thể thử lại nếu chưa được nhận.
- Listener không đóng trước khi các request đang được nhận đã được phân loại.
- Instance khác có đủ năng lực tiếp nhận lưu lượng chuyển sang; nếu không, rollout hoặc scale in có thể gây quá tải phần còn lại.

Không nên chỉ kiểm tra trạng thái readiness của ứng dụng. Cần gửi request qua đường truy cập thực để xác minh lưu lượng thực sự đã rời instance đang dừng.

## 4. Drain request đang thực hiện

Drain là quá trình cho request đã được nhận tiếp tục đến một điểm kết thúc an toàn. Ứng dụng cần theo dõi số request đang chạy, thời gian xử lý, trạng thái hủy và deadline còn lại.

Với mỗi request, cần xác định:

- Request đã được nhận và có bắt đầu xử lý nghiệp vụ chưa?
- Có thể hoàn tất trong thời gian shutdown còn lại không?
- Có đang chờ phụ thuộc hoặc giữ transaction/lock không?
- Nếu không thể hoàn tất, có thể hủy an toàn, rollback hoặc lưu trạng thái để tiếp tục không?
- Client sẽ nhận response, lỗi retryable hay trạng thái chưa xác định?

Request ngắn thường có thể hoàn tất trong cửa sổ drain. Request dài, streaming hoặc chờ phụ thuộc cần chính sách riêng. Không nên giữ tiến trình vô thời hạn chỉ vì còn một request treo. Mỗi request cần timeout/deadline hữu hạn và tổng thời gian drain phải nằm trong ngân sách shutdown.

### HTTP keep-alive và HTTP/2

Với HTTP/1.1 keep-alive, client có thể tái sử dụng kết nối để gửi request tiếp theo. Khi drain, server cần ngừng nhận request mới trên kết nối theo cách phù hợp, đồng thời cho response đang chạy hoàn tất. Có thể dùng cơ chế đóng kết nối sau response cuối hoặc thông báo connection close theo giao thức và framework.

Với HTTP/2, một kết nối có thể mang nhiều stream đồng thời. Server có thể gửi GOAWAY để báo không nhận stream mới, trong khi cho các stream đã được chấp nhận hoàn tất trong giới hạn. Cần kiểm tra hành vi của proxy và client vì việc retry stream phụ thuộc mã lỗi, trạng thái xử lý và thư viện.

Với WebSocket hoặc kết nối streaming dài hạn, cần thông báo đóng theo giao thức, đặt thời gian cho client reconnect và xác định cách lưu checkpoint hoặc vị trí đã xử lý. Nếu đóng ngay mà không có quy ước, client có thể mất sự kiện hoặc lặp xử lý.

## 5. Deadline shutdown và xử lý khi hết thời gian

Shutdown cần có giới hạn tổng thể. Gọi:

- T_propagation là thời gian để readiness và thay đổi định tuyến có hiệu lực.
- T_drain là thời gian dành cho request đang chạy hoàn tất.
- T_background là thời gian hoàn tất hoặc checkpoint tác vụ nền.
- T_close là thời gian đóng tài nguyên và telemetry.
- T_margin là phần dự phòng cho scheduler, runtime và sai lệch thời gian.

Ngân sách shutdown cần đáp ứng:

T_shutdown >= T_propagation + max(T_drain, T_background) + T_close + T_margin

Nếu drain request và tác vụ nền được thực hiện tuần tự, cần cộng thời gian của chúng thay vì lấy giá trị lớn nhất. Đây là mô hình lập kế hoạch; thời gian thực tế phải được đo trong môi trường triển khai.

Deadline của từng request phải ngắn hơn hoặc phù hợp với thời gian còn lại của shutdown. Khi gần hết thời gian:

1. Ngừng nhận thêm request và công việc nền.
2. Cho công việc có thể hoàn tất nhanh kết thúc.
3. Hủy các lời gọi phụ thuộc còn chờ theo deadline.
4. Rollback transaction chưa commit hoặc lưu checkpoint theo thiết kế.
5. Nhả lease hoặc không xác nhận message chưa hoàn tất để worker khác xử lý lại.
6. Đóng tài nguyên và thoát trước thời điểm bộ quản lý buộc kết thúc.

Không nên kéo dài deadline vô hạn khi một phụ thuộc bị treo. Nếu thời hạn kết thúc mà request vẫn còn chạy, cần ghi rõ request bị hủy hay kết quả chưa xác định và dựa vào idempotency/đối soát để xử lý sau đó.

## 6. Xử lý tác vụ nền và message queue

Worker cần dừng nhận công việc mới trước khi thoát. Với queue, quy trình thường gồm ngừng poll hoặc consume, chờ các message đang xử lý hoàn tất, sau đó ack các message thành công. Message chưa hoàn tất phải được nack/requeue, để lease hoặc visibility timeout hết hạn, hoặc được lưu checkpoint theo hợp đồng của hệ thống.

Các quy tắc cần kiểm tra:

- Chỉ ack message sau khi hiệu ứng nghiệp vụ đã được commit theo đúng hợp đồng.
- Nếu tiến trình dừng sau commit nhưng trước ack, message có thể được giao lại; handler cần idempotent hoặc có cơ chế deduplication.
- Nếu tiến trình ack trước khi commit, việc shutdown có thể làm mất công việc.
- Khi checkpoint, lưu offset hoặc cursor theo thứ tự nhất quán với dữ liệu đã commit.
- Không để consumer mới và consumer cũ cùng xử lý một partition/lease nếu cơ chế điều phối chưa cho phép.
- Queue backlog và tuổi message phải được theo dõi sau khi instance dừng.

Với batch job dài, có thể chia thành đơn vị công việc nhỏ và lưu checkpoint sau mỗi đơn vị hoàn tất. Nếu không thể checkpoint, cần chọn giữa chờ hoàn tất trong giới hạn, hủy và chạy lại an toàn, hoặc chuyển công việc sang một worker khác.

## 7. Transaction, tính idempotent và kết quả chưa xác định

Một request có thể bị ngắt ở nhiều thời điểm khác nhau: trước khi ghi, trong transaction, sau commit nhưng trước response hoặc khi đang gọi một phụ thuộc ngoài. Mỗi thời điểm có kết quả khác nhau.

| Thời điểm shutdown | Rủi ro | Hành vi cần xác minh |
| --- | --- | --- |
| Trước khi bắt đầu nghiệp vụ | Request chưa tạo hiệu ứng | Trả lỗi có thể thử lại hoặc không nhận request |
| Trong transaction chưa commit | Lock hoặc thay đổi chưa hoàn tất | Rollback đúng và giải phóng tài nguyên |
| Sau commit, trước response | Client không biết thao tác đã thành công | Tra cứu trạng thái hoặc retry với idempotency key |
| Sau khi gửi message, trước khi lưu trạng thái gửi | Có thể phát message trùng hoặc mất | Dùng outbox/inbox hoặc cơ chế giao nhận nhất quán |
| Đang gọi dịch vụ ngoài | Kết quả từ phụ thuộc có thể chưa rõ | Dùng deadline, operation ID và đối soát trạng thái |

Graceful shutdown không thể bảo đảm response đến client nếu kết nối đã mất. Với thao tác ghi quan trọng, API nên hỗ trợ idempotency key hoặc operation ID ổn định để client có thể hỏi trạng thái và gửi lại an toàn. Hệ thống cũng cần lưu trạng thái giao dịch đủ để phân biệt chưa bắt đầu, đang xử lý, đã commit và kết quả chưa xác định.

## 8. Đóng tài nguyên theo đúng thứ tự

Sau khi request và tác vụ nền đã drain, tiến trình cần đóng các tài nguyên theo thứ tự phù hợp:

- Đóng listener và ngăn tạo thêm công việc mới.
- Chờ hoặc hủy các lời gọi phụ thuộc còn lại.
- Hoàn tất transaction và giải phóng connection pool.
- Flush log, metric và trace trong giới hạn thời gian.
- Đóng file, socket, thread pool và client.
- Kết thúc tiến trình với trạng thái có thể quan sát.

Telemetry cần được flush trước khi exporter hoặc mạng bị đóng. Tuy nhiên, không để việc gửi log bị treo làm vượt toàn bộ deadline. Đặt timeout cho flush và ghi nhận nếu telemetry không thể gửi hết. Cần có log hoặc metric bên ngoài tiến trình để nhận biết instance đã bắt đầu shutdown, drain bao nhiêu request và thoát như thế nào.

## 9. Kiểm thử graceful shutdown trong triển khai và bảo trì

Một kịch bản kiểm thử cần tái tạo shutdown khi có lưu lượng thực tế hoặc tải đại diện, đồng thời ghi nhận request nào đã được nhận trước và sau tín hiệu dừng.

### Kịch bản cơ bản

1. Chạy ít nhất hai instance của dịch vụ và gửi request liên tục qua load balancer.
2. Tạo một nhóm request ngắn, một nhóm request kéo dài và một số request ghi dữ liệu có thể đối soát.
3. Kích hoạt shutdown trên một instance đang phục vụ.
4. Ghi timestamp lúc nhận tín hiệu, readiness đổi trạng thái, load balancer ngừng gửi traffic mới, request cuối bắt đầu và request cuối hoàn tất.
5. Xác minh request mới được định tuyến sang instance còn lại.
6. Xác minh request đang chạy trên instance dừng được hoàn tất hoặc xử lý theo chính sách timeout/cancel.
7. Xác minh tiến trình thoát trước deadline và không còn kết nối hoặc worker giữ tài nguyên.
8. Đối soát dữ liệu, message và các thao tác ghi để phát hiện mất hoặc trùng.

### Các biến thể cần kiểm tra

| Tình huống | Tác động tạo ra | Kết quả mong đợi |
| --- | --- | --- |
| Request ngắn và dài đồng thời | Shutdown trong lúc request đang xử lý | Request ngắn hoàn tất; request dài hoàn tất trong deadline hoặc được xử lý theo chính sách đã định |
| Client gửi request sát thời điểm drain | Request đến trong lúc readiness đang propagation | Request không bị mất âm thầm; được nhận có kiểm soát hoặc trả lỗi retryable |
| Phụ thuộc phản hồi chậm | Request đang chờ database hoặc API ngoài | Deadline giới hạn thời gian chờ; tài nguyên được giải phóng |
| Queue có message đang xử lý | Worker shutdown sau khi nhận message | Chỉ ack sau commit; message chưa hoàn tất được giao lại an toàn |
| WebSocket hoặc streaming | Kết nối dài hạn đang mở | Có thông báo đóng, client reconnect và không mất/nhân đôi sự kiện ngoài hợp đồng |
| Shutdown vượt deadline | Tạo request treo hoặc worker không kết thúc | Hệ thống dừng theo giới hạn; giao dịch và message có trạng thái có thể đối soát |
| Shutdown lặp lại | Gửi nhiều tín hiệu dừng | Cleanup an toàn, không chạy lặp hành động gây hỏng dữ liệu |
| Rolling deployment | Nhiều instance lần lượt được thay thế | Năng lực còn lại đủ tải; không có khoảng trống phục vụ ngoài SLO |

Không chỉ kiểm thử khi dịch vụ khỏe. Cần thử shutdown khi phụ thuộc chậm hoặc một phần tài nguyên đang thiếu để xác minh quy trình vẫn có giới hạn thời gian và không mắc kẹt trong drain.

## 10. Triển khai rolling update và orchestration

Trong rolling update, bộ điều phối thường khởi tạo instance mới rồi lần lượt loại instance cũ. Cần phối hợp readiness, pre-stop hook hoặc lifecycle hook, thời gian termination grace, tín hiệu dừng của ứng dụng và cấu hình load balancer.

Một số nguyên tắc:

- Instance mới phải sẵn sàng trước khi giảm năng lực của instance cũ nếu chiến lược rollout yêu cầu duy trì capacity.
- Readiness phải phản ánh khả năng phục vụ thực tế, không chỉ trạng thái process.
- Thời gian chờ propagation và drain phải nằm trong termination grace period.
- Thời hạn ở bộ điều phối phải lớn hơn tổng thời gian ứng dụng cần để drain và đóng tài nguyên, có phần dự phòng.
- Nếu orchestrator gửi tín hiệu kết thúc sau lifecycle hook, cần biết chính xác hook chạy trước hay sau thời điểm readiness thay đổi.
- Pod hoặc instance bị force delete, node mất điện hay kernel kill có thể bỏ qua graceful path; hệ thống vẫn cần chịu được restart và retry.

Trong môi trường Kubernetes, các cấu hình như readiness probe, preStop hook và terminationGracePeriodSeconds có thể tham gia quy trình, nhưng thứ tự và thời gian thực tế cần kiểm tra theo phiên bản, runtime và cấu hình cluster. Không giả định preStop tự động drain mọi kết nối hoặc ứng dụng tự hiểu tín hiệu dừng. Ứng dụng phải triển khai hành vi nhận tín hiệu và kết thúc rõ ràng.

## 11. Chỉ số và bằng chứng cần thu thập

Để chứng minh shutdown an toàn, cần liên kết tín hiệu điều phối với hoạt động thực tế của ứng dụng:

- Thời điểm nhận tín hiệu shutdown và nguồn phát.
- Thời điểm readiness chuyển not ready và thời gian propagation.
- Số request đang chạy khi bắt đầu drain, số request hoàn tất, bị hủy hoặc vượt deadline.
- Số request mới đến sau khi bắt đầu drain và cách chúng được xử lý.
- Thời gian drain p50/p95/p99, tổng thời gian shutdown và số lần vượt grace period.
- Số message đang xử lý, ack/nack/requeue, checkpoint và queue backlog sau shutdown.
- Số transaction commit/rollback, thao tác có kết quả chưa xác định và kết quả đối soát.
- Thời điểm đóng listener, connection pool, telemetry exporter và thoát tiến trình.
- Tỷ lệ lỗi, độ trễ và throughput của toàn dịch vụ trong lúc rollout.

Metric có thể gồm inflight_requests, shutdown_in_progress, drain_duration, shutdown_timeout_total, active_workers, unacked_messages và termination_reason. Dùng nhãn có tập giá trị giới hạn như service, instance pool, kết quả và loại request; không gắn request ID hoặc user ID làm nhãn metric. Log và trace có thể giữ ID tương quan để điều tra các request cụ thể.

Một báo cáo nên tách rõ: instance đã ngừng nhận traffic lúc nào, request cuối cùng hoàn tất lúc nào, tiến trình thoát lúc nào và dịch vụ toàn cục có duy trì SLI/SLO hay không.

## 12. Những lỗi thường gặp

- Chỉ gửi SIGTERM hoặc tín hiệu dừng mà không triển khai handler shutdown trong ứng dụng.
- Đóng listener ngay lập tức trước khi load balancer ngừng định tuyến.
- Chuyển readiness sang not ready nhưng vẫn để worker nhận message mới.
- Chờ request vô thời hạn vì không có deadline hoặc không hủy lời gọi phụ thuộc.
- Force kill trước khi transaction rollback, message được nhả hoặc dữ liệu được checkpoint.
- Ack message trước khi hiệu ứng nghiệp vụ được commit.
- Đóng connection pool hoặc telemetry exporter quá sớm khi request còn sử dụng.
- Cho rằng HTTP 200 từ health endpoint đồng nghĩa request đầu cuối đã được xử lý.
- Không tính thời gian propagation của load balancer và service registry.
- Không kiểm tra capacity còn lại khi nhiều instance shutdown trong cùng một rollout.
- Không có idempotency nên client retry sau khi mất response tạo giao dịch trùng.
- Chỉ kiểm thử shutdown lúc không có traffic, bỏ qua request dài, stream và tác vụ nền.

## 13. Checklist xác nhận graceful shutdown

- [ ] Ứng dụng nhận và xử lý tín hiệu shutdown một cách xác định.
- [ ] Readiness chuyển not ready và lưu lượng mới rời instance sau thời gian propagation dự kiến.
- [ ] Listener, HTTP keep-alive và HTTP/2 stream được drain theo chính sách.
- [ ] Request đang chạy có deadline và được hoàn tất, hủy hoặc ghi nhận trạng thái chưa xác định đúng cách.
- [ ] Worker ngừng nhận công việc mới; message chỉ được ack sau khi xử lý thành công.
- [ ] Transaction, checkpoint, lease và idempotency bảo vệ dữ liệu khi dừng giữa chừng.
- [ ] Kết nối, pool, file và telemetry được đóng trong ngân sách thời gian.
- [ ] Tiến trình thoát trước termination grace hoặc ghi nhận rõ trường hợp vượt hạn.
- [ ] Rolling update duy trì đủ capacity và SLI/SLO toàn dịch vụ.
- [ ] Dữ liệu, queue và giao dịch sau shutdown được đối soát.
- [ ] Có metric, log và timestamp đủ để tái dựng toàn bộ quá trình.

Graceful shutdown là một quy trình phối hợp giữa ứng dụng, bộ điều phối, load balancer và các worker nền. Khi ngừng nhận công việc mới đúng lúc, drain request có deadline, xử lý message và transaction an toàn, rồi xác minh dữ liệu sau khi dừng, nhóm có thể triển khai và bảo trì dịch vụ với ít gián đoạn hơn mà vẫn kiểm soát được các trường hợp không thể hoàn tất trong thời hạn.
