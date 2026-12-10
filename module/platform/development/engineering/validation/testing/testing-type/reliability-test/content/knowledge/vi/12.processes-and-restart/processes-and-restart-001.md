# Dừng mềm, dừng đột ngột và sự khác biệt về cleanup

Một tiến trình (process) có thể kết thúc theo cách có trật tự hoặc dừng bất ngờ. Khi được yêu cầu dừng mềm, ứng dụng có cơ hội ngừng nhận công việc mới, hoàn tất hoặc chuyển giao công việc đang xử lý, lưu trạng thái cần thiết và đóng tài nguyên. Khi bị kill đột ngột, crash hoặc bị hệ điều hành chấm dứt, các bước cleanup do ứng dụng thực hiện có thể không chạy.

Sự khác biệt này ảnh hưởng trực tiếp đến độ tin cậy. Một tiến trình tự khởi động lại có thể giúp dịch vụ nhanh chóng hoạt động trở lại, nhưng không tự bảo đảm request đang xử lý đã hoàn tất, message không bị mất, transaction không bị trùng hoặc dữ liệu đã nhất quán. Kiểm thử cần xác minh cả cách tiến trình rời đi, cách supervisor khởi động lại và trạng thái nghiệp vụ sau khi nó quay lại.

Bài học này thuộc chương **Tiến trình và khởi động lại** của module **kiểm thử độ tin cậy**. Mục tiêu là phân biệt dừng mềm với dừng đột ngột, hiểu cleanup nào có thể và không thể dựa vào, kiểm tra chính sách tự khởi động lại, rồi xác minh phục hồi bằng SLI/SLO, tính nhất quán dữ liệu và bằng chứng vận hành.

## 1. Vòng đời của một tiến trình

Một service thường có một hoặc nhiều process thực hiện request, xử lý message, chạy scheduler hoặc thực hiện tác vụ nền. Process có thể kết thúc vì:

- Ứng dụng chủ động hoàn tất công việc và gọi thao tác exit.
- Hệ điều hành hoặc process supervisor gửi tín hiệu yêu cầu dừng.
- Người vận hành hoặc automation yêu cầu restart.
- Process gặp exception không được xử lý, assertion failure hoặc lỗi runtime.
- Process vượt giới hạn tài nguyên và bị OOM killer hoặc nền tảng chấm dứt.
- Host, container runtime hoặc máy ảo bị dừng đột ngột.
- Process bị buộc kết thúc sau khi hết thời gian shutdown grace period.

Khi process kết thúc, hệ điều hành thu hồi các tài nguyên thuộc process như bộ nhớ và handle; socket hoặc file descriptor cũng được đóng theo cơ chế của hệ điều hành. Tuy nhiên, việc thu hồi tài nguyên hệ điều hành không tương đương với cleanup nghiệp vụ. Một giao dịch có thể chưa commit, một message có thể chưa được ack, một file tạm có thể còn lại, một lease có thể vẫn được xem là đang sở hữu cho đến khi hết hạn, hoặc một request bên ngoài đã tạo side effect mà process không kịp ghi nhận.

Vì vậy, cần phân biệt ba lớp:

1. **Process lifecycle:** process nhận yêu cầu dừng, kết thúc và được thay thế như thế nào.
2. **Resource cleanup:** connection, file, socket, lock, buffer, thread và tài nguyên tạm được đóng hoặc giải phóng ra sao.
3. **Business recovery:** request, transaction, message, dữ liệu và trạng thái nghiệp vụ được hoàn tất, retry hoặc đối soát thế nào.

Một bài kiểm thử chỉ chứng minh process mới khởi động thành công mới xác minh được một phần của vòng đời.

## 2. Dừng mềm (graceful shutdown)

Dừng mềm là quy trình yêu cầu process kết thúc có trật tự trong một khoảng thời gian giới hạn. Ứng dụng nhận tín hiệu hoặc lệnh dừng, sau đó thực hiện các bước shutdown đã thiết kế trước khi thoát.

Một trình tự thường gặp:

1. **Ngừng nhận công việc mới:** đánh dấu instance không còn sẵn sàng, ngừng nhận request mới hoặc ngừng lấy message mới.
2. **Drain traffic:** cho load balancer, service discovery hoặc ingress thời gian ngừng định tuyến đến instance.
3. **Xử lý công việc đang chạy:** hoàn tất request trong giới hạn thời gian, hoặc hủy theo chính sách có kiểm soát.
4. **Hoàn tất trạng thái bền vững:** commit transaction hợp lệ, ghi checkpoint hoặc chuyển giao công việc.
5. **Ack message đúng thời điểm:** chỉ xác nhận message sau khi xử lý đã đạt điều kiện bền vững theo semantics của hệ thống.
6. **Đóng tài nguyên:** đóng connection pool, client, file, thread, timer và các resource do ứng dụng sở hữu.
7. **Flush dữ liệu quan sát:** ghi log, metric hoặc trace còn trong buffer nếu có thể.
8. **Thoát process:** trả exit code phù hợp để supervisor ghi nhận.

Thứ tự cụ thể phụ thuộc loại ứng dụng. Một HTTP API cần ngừng nhận request mới trước khi drain request đang chạy. Một queue worker cần ngừng poll message mới, sau đó hoàn tất hoặc trả lại message đang xử lý. Một scheduler cần ngăn job mới bắt đầu và bảo đảm job hiện tại không bị chạy trùng sau restart.

### 2.1. Readiness và liveness không giống nhau

- **Readiness** cho biết instance có nên nhận traffic hoặc công việc mới hay không. Khi bắt đầu shutdown, readiness thường cần chuyển sang false để routing loại instance khỏi luồng mới.
- **Liveness** cho biết process còn sống và có khả năng tiếp tục chạy hay không. Liveness thất bại có thể khiến orchestrator restart process.
- **Startup probe** hoặc cơ chế tương đương cho biết ứng dụng đã hoàn tất khởi tạo và sẵn sàng được kiểm tra readiness/liveness chưa.

Không nên dùng một health check duy nhất cho cả ba mục đích. Nếu dependency tạm thời chậm làm liveness fail trên mọi replica, orchestrator có thể restart hàng loạt và làm tình hình tệ hơn. Nếu readiness vẫn true trong lúc process đang shutdown, traffic mới có thể tiếp tục đến một instance sắp thoát.

### 2.2. Drain request và thời gian chờ

Dừng mềm cần một deadline. Nếu chờ vô hạn, deployment hoặc failover có thể bị treo. Nếu deadline quá ngắn, request hợp lệ có thể bị cắt giữa chừng.

Cần định nghĩa:

- Thời gian ngừng nhận request mới.
- Thời gian chờ routing/load balancer cập nhật.
- Thời gian tối đa cho request đang xử lý.
- Cách xử lý request vượt deadline.
- Có cho phép request tiếp tục trên connection hiện tại hay không.
- Cách xử lý streaming, websocket, long polling và tác vụ dài.
- Điều kiện để đánh dấu shutdown hoàn tất.

Một request bị client timeout không có nghĩa server chưa thực hiện side effect. Nếu client retry trong khi request cũ vẫn đang chạy, có thể tạo giao dịch trùng. Dùng idempotency key, deadline đầu cuối và trạng thái transaction rõ ràng để kiểm soát trường hợp này.

## 3. Dừng đột ngột (abrupt termination)

Dừng đột ngột là khi process kết thúc mà không hoàn tất hoặc không có bảo đảm chạy đủ quy trình shutdown của ứng dụng. Các nguyên nhân có thể gồm:

- Crash do lỗi chương trình hoặc runtime.
- Process bị kill cưỡng bức.
- OOM killer chấm dứt process.
- Container hoặc host bị mất đột ngột.
- Máy ảo bị thu hồi hoặc mất nguồn.
- Kernel panic hoặc lỗi nền tảng.
- Process bị force terminate sau khi hết grace period.
- Một thao tác quản trị kết thúc process ngay lập tức.

Trên hệ điều hành kiểu Unix, SIGTERM thường là tín hiệu yêu cầu process kết thúc và ứng dụng có thể xử lý để shutdown có trật tự. SIGINT thường phát sinh từ thao tác ngắt tương tác và ứng dụng cũng có thể xử lý. SIGKILL buộc kernel chấm dứt process và không thể bị process bắt, chặn hoặc bỏ qua. Crash hoặc OOM kill cũng có thể khiến handler cleanup của ứng dụng không chạy. Trên Windows, cơ chế điều khiển service hoặc console có quy tắc riêng; thao tác terminate cưỡng bức cũng không bảo đảm các callback cleanup của ứng dụng được thực thi.

Tên tín hiệu và chi tiết hành vi phụ thuộc nền tảng. Trong báo cáo, ghi rõ phương pháp dừng đã dùng: gửi yêu cầu shutdown, gửi SIGTERM, gửi SIGKILL, kill container, mô phỏng OOM hay tắt host. Không gọi tất cả các trường hợp đó là “restart” vì mức cleanup và failure scope khác nhau.

### 3.1. Điều gì có thể không được cleanup?

Khi process bị dừng đột ngột, những việc sau có thể chưa hoàn tất:

- Request đang xử lý chưa trả response.
- Transaction chưa commit hoặc kết quả commit chưa được client nhận.
- Message đã nhận nhưng chưa ack.
- Message đã ack quá sớm trước khi dữ liệu được ghi bền vững.
- File tạm, lock file hoặc artifact chưa được xóa.
- Buffer log hoặc dữ liệu telemetry chưa flush.
- Background job chưa lưu checkpoint.
- Lease hoặc distributed lock chưa được giải phóng theo giao thức.
- Cache hoặc local state chưa được cập nhật.
- Callback, webhook hoặc tác vụ bù trừ chưa được gửi.
- Một side effect ở hệ thống bên ngoài đã xảy ra nhưng process chưa ghi nhận kết quả.

Một số tài nguyên được hệ điều hành tự thu hồi, nhưng trạng thái ứng dụng hoặc trạng thái ở hệ thống khác có thể tồn tại. Ví dụ, socket đóng không có nghĩa transaction ở service bên ngoài đã rollback.

### 3.2. Crash không đồng nghĩa dữ liệu chắc chắn mất

Nếu database đã commit transaction bền vững trước khi process crash, dữ liệu có thể vẫn còn dù client chưa nhận response. Nếu process chết trước commit, database thường rollback transaction chưa commit theo cơ chế của nó, nhưng cần xác minh semantics và trạng thái thực tế. Nếu một hệ thống đã gửi payment request hoặc message đến broker trước khi crash, side effect đó có thể vẫn tồn tại.

Do đó, cần phân biệt:
- **Operation not started:** công việc chưa được thực hiện.
- **Operation in progress:** công việc đang xử lý và kết quả có thể chưa rõ.
- **Operation committed:** thay đổi đã được ghi bền vững.
- **Response lost:** kết quả đã commit nhưng caller không nhận được phản hồi.
- **Acknowledgement lost:** message hoặc client không biết thao tác đã hoàn tất.

Trạng thái “không rõ kết quả” cần được xử lý bằng idempotency, query trạng thái, reconciliation hoặc cơ chế deduplication; không được mặc định retry sẽ an toàn.

## 4. Khác biệt về cleanup giữa dừng mềm và dừng đột ngột

| Hoạt động | Dừng mềm | Dừng đột ngột |
|---|---|---|
| Ngừng nhận request mới | Có thể thực hiện chủ động | Có thể chỉ xảy ra sau khi process đã mất |
| Drain request đang chạy | Có thể chờ đến deadline | Request có thể bị cắt giữa chừng |
| Ngừng lấy message mới | Worker có thể ngừng poll | Broker/consumer có thể phát hiện mất kết nối sau đó |
| Hoàn tất transaction | Có thể hoàn tất theo chính sách | Transaction có thể rollback hoặc kết quả chưa rõ |
| Ack message | Có thể ack sau khi xử lý bền vững | Message chưa ack có thể được giao lại; ack sớm có thể làm mất công việc |
| Đóng connection | Ứng dụng có thể đóng theo thứ tự | Hệ điều hành thu hồi handle; peer có thể thấy reset/close |
| Flush log/buffer | Có cơ hội flush trong deadline | Buffer trong bộ nhớ có thể mất |
| Xóa file tạm | Có thể cleanup có chủ đích | File có thể còn lại |
| Giải phóng lock/lease | Có thể release chủ động | Lease/timeout hoặc cơ chế fencing cần xử lý |
| Gửi compensation/webhook | Có thể thực hiện nếu quy trình hỗ trợ | Có thể chưa gửi hoặc kết quả gửi chưa rõ |
| Xác minh dữ liệu | Có thể kiểm tra trước khi thoát | Thường cần reconciliation sau restart |
| Restart | Có thể được supervisor thực hiện sau exit bình thường | Supervisor thường phát hiện process chết và áp dụng restart policy |

Bảng này mô tả hành vi có thể xảy ra, không phải bảo đảm cho mọi runtime. Cần xác minh theo hệ điều hành, framework, broker, database và supervisor thực tế.

## 5. Tự khởi động lại (automatic restart)

Process supervisor hoặc orchestrator có thể giám sát tiến trình và khởi động lại khi process thoát, crash hoặc bị đánh dấu unhealthy. Ví dụ có thể là service manager của hệ điều hành, container runtime, orchestrator hoặc hệ thống quản lý worker.

Chính sách restart cần xác định:

- Trường hợp nào được restart: mọi exit, chỉ exit code lỗi, crash hoặc health check thất bại.
- Số lần restart và giới hạn trong một khoảng thời gian.
- Backoff giữa các lần restart.
- Thời gian startup tối đa.
- Điều kiện readiness trước khi nhận traffic.
- Cách xử lý khi cấu hình hoặc dependency vẫn lỗi.
- Cách cảnh báo khi restart lặp lại.
- Có cần circuit breaker ở cấp orchestration để tránh restart storm không.

### 5.1. Restart policy và backoff

Restart liên tục có thể làm hệ thống bất ổn hơn. Ví dụ, ứng dụng crash vì database chưa sẵn sàng; supervisor restart ngay lập tức, ứng dụng lại crash, log tăng nhanh và database bị nhiều connection attempt. Backoff theo cấp số nhân và giới hạn số lần thử có thể giảm vòng lặp này.

Cần theo dõi:
- Restart count.
- Exit code và termination reason.
- Thời gian từ process exit đến process mới start.
- Thời gian startup và readiness.
- Số lần crash liên tiếp.
- Thời gian ở trạng thái unhealthy.
- Tỷ lệ traffic được phục vụ bởi các replica còn lại.
- Alert khi restart vượt ngưỡng hoặc lặp lại theo chu kỳ.

Một process khởi động lại thành công nhưng crash lại sau vài giây vẫn là lỗi. Không nên chỉ kiểm tra sự kiện “container started”; phải xác minh process duy trì healthy và phục vụ hành trình nghiệp vụ trong cửa sổ ổn định.

### 5.2. Readiness trước khi nhận traffic

Sau restart, process có thể cần tải cấu hình, kết nối database, khôi phục cache, nạp model hoặc đồng bộ trạng thái. Nếu load balancer gửi traffic trước khi ứng dụng sẵn sàng, người dùng sẽ nhận lỗi startup.

Readiness nên phản ánh khả năng xử lý công việc quan trọng. Tuy nhiên, không nên làm readiness phụ thuộc vào mọi dịch vụ phụ nếu điều đó khiến một dependency không thiết yếu làm toàn bộ service bị loại khỏi routing. Cần xác định degraded mode và dependency nào thực sự bắt buộc.

## 6. Cleanup ở cấp ứng dụng, hệ điều hành và nghiệp vụ

### 6.1. Cleanup trong process

Đây là các thao tác do ứng dụng chủ động thực hiện:
- Ngừng nhận công việc mới.
- Đợi request hoặc task đang chạy.
- Đóng database pool và client.
- Dừng thread, timer và background loop.
- Flush buffer và ghi checkpoint.
- Xóa file tạm.
- Release lock/lease nếu giao thức cho phép.
- Ghi shutdown reason và kết quả.

Những thao tác này cần nằm trong đường shutdown có deadline. Cleanup nên idempotent vì có thể được gọi nhiều lần hoặc chạy một phần trước khi process bị buộc kết thúc.

### 6.2. Cleanup do hệ điều hành hoặc nền tảng

Khi process kết thúc, hệ điều hành thu hồi tài nguyên gắn với process như address space, handle và file descriptor. Container runtime hoặc orchestrator có thể thu hồi container và tài nguyên được quản lý theo lifecycle.

Nhưng hệ điều hành không biết ý nghĩa nghiệp vụ của file tạm, message, payment, order hoặc checkpoint. Nó không thể tự quyết định một giao dịch cần retry, một message nên ack hay một bản ghi cần reconciliation. Các trách nhiệm này thuộc ứng dụng và hệ thống lưu trữ/broker liên quan.

### 6.3. Cleanup nghiệp vụ và reconciliation

Sau crash, ứng dụng hoặc job phục hồi cần xác định trạng thái cuối cùng của công việc:
- Giao dịch đã commit chưa?
- Message đã xử lý bền vững chưa?
- Request đã tạo side effect ở dependency chưa?
- Có bản ghi pending quá thời hạn không?
- Có dữ liệu trùng hoặc thiếu không?
- Có lease cũ cần fencing hoặc chờ hết hạn không?
- Có file tạm cần đối chiếu trước khi xóa không?

Reconciliation là quá trình so sánh trạng thái giữa các hệ thống và sửa hoặc đưa các giao dịch không nhất quán về trạng thái hợp lệ. Không nên dùng cleanup đơn giản để xóa mọi trạng thái pending nếu chúng có thể đại diện cho giao dịch đã thực hiện ở hệ thống ngoài.

## 7. Xử lý request đang chạy khi process dừng

Đối với HTTP API, cần có chính sách rõ cho request đang chạy:

- Dừng nhận request mới bằng readiness hoặc deregistration.
- Cho request hiện tại một khoảng drain có giới hạn.
- Truyền deadline đến dependency để tránh request con chạy lâu hơn request cha.
- Nếu client hủy request, xử lý cancellation theo semantics nghiệp vụ.
- Dùng idempotency key cho thao tác có side effect.
- Ghi transaction state để request có thể được truy vấn sau khi kết nối bị mất.

Ví dụ, client gửi yêu cầu tạo đơn và process commit đơn thành công, nhưng process crash trước khi trả response. Client thấy timeout và gửi lại. Nếu endpoint không idempotent, hệ thống có thể tạo hai đơn. Nếu dùng idempotency key và lưu kết quả theo key, request lặp có thể trả lại cùng kết quả mà không tạo side effect thứ hai.

Với request streaming hoặc websocket, shutdown cần thông báo đóng kết nối, cho client cơ hội reconnect và hỗ trợ resume bằng cursor hoặc sequence number nếu giao thức yêu cầu. Không nên giữ kết nối vô hạn để chờ mọi client.

## 8. Xử lý message và background job

Worker cần đặc biệt chú ý thời điểm nhận, xử lý, commit và ack message.

Một trình tự an toàn phổ biến:
1. Nhận message và lưu thông tin delivery/lease.
2. Xử lý với idempotency key hoặc transaction boundary phù hợp.
3. Ghi kết quả bền vững.
4. Chỉ ack khi điều kiện hoàn tất đã được thỏa mãn.
5. Nếu process chết trước ack, broker có thể giao lại; handler phải chịu được duplicate.

Nếu ack trước khi ghi kết quả bền vững, crash có thể khiến message bị mất khỏi luồng xử lý trong khi công việc chưa hoàn tất. Nếu ghi kết quả xong nhưng crash trước ack, message có thể được giao lại và handler phải tránh thực hiện side effect lần hai.

Background job dài cần checkpoint hoặc chia nhỏ công việc. Khi shutdown mềm, worker có thể hoàn tất đơn vị công việc hiện tại hoặc lưu checkpoint. Khi bị kill đột ngột, job phải có khả năng resume hoặc chạy lại an toàn.

### 8.1. Lease, lock và fencing token

Một worker có thể giữ lease để độc quyền xử lý một tác vụ. Khi process crash, lease sẽ hết hạn sau thời gian quy định. Tuy nhiên, worker cũ có thể bị pause rồi tiếp tục chạy sau khi lease đã được cấp cho worker mới. Nếu không có fencing token hoặc kiểm tra ownership ở nơi ghi dữ liệu, hai worker có thể cùng cập nhật trạng thái.

Kiểm thử nên xác minh:
- Lease hết hạn sau thời gian mong đợi.
- Worker mới có thể tiếp quản.
- Worker cũ không thể ghi sau khi mất quyền sở hữu.
- Retry không tạo side effect trùng.
- Checkpoint và trạng thái công việc được lưu bền vững.

## 9. Process crash và tự restart trong môi trường container/orchestrator

Trong môi trường container, một chu kỳ dừng có trật tự thường gồm việc workload bị yêu cầu kết thúc, nền tảng ngừng định tuyến hoặc đánh dấu instance không sẵn sàng, gửi tín hiệu shutdown và chờ grace period. Nếu process không thoát trước deadline, runtime có thể buộc kết thúc.

Các điểm cần xác minh:
- Thời điểm workload bị đánh dấu terminating.
- Readiness và endpoint routing thay đổi đúng thứ tự.
- Hook trước khi dừng có hoàn tất trong thời gian giới hạn không.
- Process nhận tín hiệu shutdown và ghi log.
- Grace period đủ cho drain nhưng không kéo dài quá mức.
- Sau deadline, hành vi force termination được ghi nhận.
- Replica mới được tạo ở failure domain phù hợp.
- Readiness của replica mới chỉ thành công sau khi khởi tạo cần thiết.
- Restart không làm mất hoặc nhân đôi công việc.

Trong Kubernetes, chẳng hạn, việc xóa Pod thường tạo một khoảng grace period và container process nhận tín hiệu kết thúc; nếu chưa dừng khi hết thời gian, runtime có thể gửi tín hiệu kill cưỡng bức. Hook và readiness propagation cũng ảnh hưởng thời gian drain. Cần kiểm tra cấu hình thực tế của cluster thay vì giả định mọi nền tảng xử lý giống nhau.

## 10. Thiết kế kịch bản kiểm thử

Nên kiểm tra riêng từng cách kết thúc trước khi kết hợp với tải cao hoặc lỗi dependency.

| Kịch bản | Cách kích hoạt | Mục tiêu chính | Bằng chứng cần có |
|---|---|---|---|
| Graceful shutdown | Gửi lệnh dừng mềm hoặc tín hiệu có thể xử lý | Xác minh drain, cleanup và exit có trật tự | Shutdown timeline, request đang chạy, resource close |
| Abrupt kill | Buộc kết thúc process | Xác minh hành vi khi cleanup ứng dụng không chạy | Exit reason, request/message recovery, reconciliation |
| Application crash | Gây lỗi runtime trong môi trường thử | Xác minh supervisor phát hiện và restart | Stack trace, exit code, restart count, readiness |
| OOM termination | Đưa workload đến giới hạn memory có kiểm soát | Xác minh resource limit, termination và phục hồi | Memory metrics, OOM event, process replacement |
| Restart loop | Cấu hình/dependency khiến process liên tục lỗi | Xác minh backoff, alert và giới hạn restart | Restart history, backoff, alert, service availability |
| Kill during transaction | Dừng process ở giữa một thao tác có side effect | Xác minh idempotency và trạng thái giao dịch | Transaction audit, duplicate/missing record, reconciliation |
| Kill during message processing | Dừng worker sau khi nhận nhưng trước/sau commit hoặc ack | Xác minh redelivery và xử lý duplicate | Delivery count, ack time, job state, DLQ |
| Kill during cleanup | Buộc dừng khi đang đóng tài nguyên | Xác minh cleanup một phần và recovery | Temporary resource, lease, file, connection và state |

Fault injection phải nhắm đúng process/run trong môi trường được phép. Với kịch bản OOM hoặc kill, đặt giới hạn tác động và điều kiện dừng trước khi thực hiện; không để một thử nghiệm vô tình làm mất toàn bộ replica hoặc ảnh hưởng workload khác.

## 11. Ví dụ: so sánh graceful shutdown và abrupt kill của worker

Giả sử một worker xử lý message tạo đơn hàng. Mỗi message chứa order ID và idempotency key. Worker ghi trạng thái đơn vào database, sau đó ack message.

### 11.1. Giả thuyết cho graceful shutdown

Khi worker nhận yêu cầu dừng mềm:
- Worker ngừng poll message mới.
- Message đang xử lý được hoàn tất trong thời gian drain.
- Kết quả được commit trước khi ack.
- Connection pool được đóng.
- Process thoát trước shutdown deadline.
- Worker thay thế khởi động và tiếp tục xử lý queue mà không tạo đơn trùng.

### 11.2. Giả thuyết cho abrupt kill

Khi worker bị kill giữa lúc xử lý:
- Supervisor phát hiện process mất và khởi động worker thay thế.
- Message chưa ack được broker giao lại theo visibility timeout hoặc delivery policy.
- Handler sử dụng idempotency key để tránh side effect lặp.
- Trạng thái đơn được query hoặc reconciliation để xác định giao dịch đã commit hay chưa.
- Queue backlog được xử lý và không có message bị mất ngoài chính sách.

### 11.3. So sánh kết quả

| Quan sát | Graceful shutdown | Abrupt kill |
|---|---|---|
| Message mới | Ngừng nhận trước khi thoát | Có thể process mất khi đang nhận |
| Message đang xử lý | Có cơ hội hoàn tất hoặc chuyển giao | Có thể bị redeliver hoặc trạng thái chưa rõ |
| Cleanup ứng dụng | Có thể chạy trong deadline | Không được bảo đảm |
| Connection | Có thể đóng có trật tự | Được OS thu hồi; transaction cần xác minh |
| File/checkpoint | Có thể flush/lưu trước khi thoát | Có thể chưa ghi hoặc ghi một phần |
| Duplicate handling | Vẫn cần idempotency cho timeout/retry | Đặc biệt quan trọng khi message được giao lại |
| Recovery evidence | Shutdown event và completion state | Exit reason, redelivery, transaction audit |
| Điều kiện đạt | Drain và exit đúng deadline, dữ liệu đúng | Restart, redelivery an toàn, không mất/trùng nghiệp vụ |

Hai bài test kiểm tra hai hợp đồng vận hành khác nhau. Dừng mềm xác minh đường shutdown có trật tự; abrupt kill xác minh hệ thống chịu được việc cleanup không hoàn tất.

## 12. Metric và timestamp cần thu thập

Theo dõi các tín hiệu sau:

**Vòng đời process**
- Process start/exit timestamp.
- Exit code, signal hoặc termination reason.
- Restart count và restart backoff.
- Startup duration và readiness duration.
- Shutdown duration và grace-period usage.

**Traffic và công việc**
- Request in-flight tại thời điểm shutdown.
- Request bị hủy, timeout hoặc retry.
- Message received, processed, committed và acknowledged.
- Redelivery count, queue depth, consumer lag và oldest message age.
- Background job state và checkpoint.

**Tài nguyên**
- Connection pool active/idle/wait.
- Thread/worker count.
- Memory trước/sau restart và OOM event.
- File handle, temporary file và disk usage.
- Lease/lock age và trạng thái ownership.

**Nghiệp vụ và dữ liệu**
- Transaction success/failure/pending.
- Idempotency conflict hoặc duplicate suppression.
- Số bản ghi thiếu/trùng.
- Kết quả reconciliation.
- Thời điểm hành trình nghiệp vụ phục hồi ổn định.

Các mốc thời gian hữu ích:
- shutdown_requested_at
- readiness_false_at
- stop_accepting_work_at
- drain_completed_at
- cleanup_started_at
- process_exited_at
- process_restarted_at
- readiness_true_at
- first_successful_transaction_at
- reconciliation_completed_at

Ghi timestamp UTC, Run ID, process/container ID và transaction/message ID để nối các nguồn bằng chứng. Nếu cần đo duration bên trong process, dùng monotonic clock; timeline giữa các host cần timestamp wall-clock đã đồng bộ.

## 13. Tiêu chí đạt và điều kiện dừng

Tiêu chí đạt cần được định nghĩa theo loại shutdown và yêu cầu dịch vụ. Ví dụ:

### Graceful shutdown
- Instance ngừng nhận công việc mới trước khi process thoát.
- Request hoặc job đang chạy được hoàn tất, hủy hoặc chuyển giao theo chính sách.
- Message chỉ được ack sau khi kết quả đạt điều kiện bền vững.
- Cleanup hoàn tất trước deadline hoặc có kết quả timeout được ghi nhận.
- Không có transaction trùng hoặc mất dữ liệu.
- Replica thay thế sẵn sàng trong mục tiêu và hành trình người dùng không vi phạm SLO.

### Abrupt kill
- Supervisor phát hiện process mất và áp dụng restart policy.
- Message hoặc request có kết quả chưa rõ được retry/query/reconcile an toàn.
- Không có side effect trùng ngoài chính sách.
- Temporary resource, lease và connection được phục hồi hoặc hết hạn đúng cách.
- Queue/backlog trở về mục tiêu.
- Hành trình nghiệp vụ phục hồi trong RTO nếu kịch bản yêu cầu.

### Điều kiện dừng
- SLI quan trọng vượt ngưỡng an toàn đã định.
- Có bằng chứng dữ liệu mất, trùng hoặc sai invariant.
- Tất cả replica của dịch vụ cùng trở nên unhealthy.
- Fault injection tác động ngoài process/tenant được chỉ định.
- Restart loop tạo tải nguy hiểm lên dependency.
- Không còn khả năng quan sát hoặc không thể dừng fault theo quy trình.

Không dùng tiêu chí “process đã restart” làm tiêu chí đạt duy nhất. Hệ thống chỉ được coi là phục hồi khi chức năng và dữ liệu đạt điều kiện đã xác định.

## 14. Mẫu đặc tả thí nghiệm

Mẫu sau mô tả hai nhánh graceful shutdown và abrupt kill cho worker. Các giá trị thời gian chỉ minh họa, phải thay bằng cấu hình và mục tiêu đã phê duyệt.

~~~yaml
experiment_id: REL-PROCESS-RESTART-001
scenario: worker-shutdown-and-restart
objective: Verify cleanup and business recovery for graceful and abrupt termination

preconditions:
  - Two or more workers are healthy
  - Queue contains representative test messages
  - Every message has a unique idempotency key
  - Baseline queue depth and processing latency are recorded
  - Test tenant and worker targets are isolated

graceful_shutdown:
  trigger: termination-request
  expected:
    - Stop polling new messages
    - Drain in-flight work within the configured deadline
    - Commit durable result before acknowledging message
    - Close owned connections and flush required telemetry
    - Exit before shutdown grace period expires
  observations:
    - shutdown_requested_at
    - readiness_false_at
    - in_flight_count
    - drain_completed_at
    - process_exited_at

abrupt_kill:
  trigger: forced-process-termination
  expected:
    - Supervisor detects process exit
    - Replacement worker becomes ready
    - Unacknowledged message is redelivered according to broker policy
    - Idempotency prevents duplicate business side effects
    - Pending state is reconciled
  observations:
    - process_exit_reason
    - restart_count
    - process_restarted_at
    - redelivery_count
    - duplicate_order_count
    - reconciliation_result

acceptance:
  - No message is lost outside the defined delivery contract
  - No duplicate order is created
  - Queue returns to the target depth
  - Replacement worker remains healthy through the stability window
  - Critical business journey recovers within the approved target

stop_conditions:
  - Data invariant violation
  - Critical SLI exceeds the safety threshold
  - All workers become unhealthy
  - Fault escapes the isolated test scope

evidence:
  - Process and orchestrator events
  - Application logs and traces
  - Queue delivery and acknowledgement records
  - Database transaction audit
  - Reconciliation report
  - Timeline with UTC timestamps
~~~

Manifest cần gắn với phiên bản ứng dụng, cấu hình supervisor, grace period, broker semantics và topology thực tế. Không dùng cùng một kết luận cho mọi loại process nếu API server, worker và scheduler có hành vi shutdown khác nhau.

## 15. Những sai lầm thường gặp

- **Cho rằng SIGTERM luôn bảo đảm graceful shutdown:** ứng dụng có thể không xử lý tín hiệu, bị treo hoặc hết grace period.
- **Coi SIGKILL là một cleanup mode:** process không thể thực hiện handler shutdown sau khi bị cưỡng bức kết thúc.
- **Cho rằng OS thu hồi resource đồng nghĩa nghiệp vụ đã sạch:** message, transaction, file tạm và side effect bên ngoài có thể còn trạng thái dở dang.
- **Ack message trước khi commit:** crash có thể làm mất công việc.
- **Commit rồi ack nhưng không idempotent:** crash ở khoảng giữa có thể khiến message được giao lại và tạo side effect trùng.
- **Chỉ kiểm tra restart count:** process có thể restart liên tục nhưng không bao giờ ready hoặc phục vụ ổn định.
- **Dùng liveness để kiểm tra dependency bên ngoài:** một dependency chậm có thể kích hoạt restart hàng loạt không cần thiết.
- **Không drain traffic:** request mới tiếp tục đến trong khi process đang thoát.
- **Grace period quá ngắn hoặc quá dài:** quá ngắn cắt công việc; quá dài làm rollout và failover chậm.
- **Không kiểm tra trạng thái chưa rõ:** timeout ở client không chứng minh transaction chưa commit.
- **Bỏ qua lease và lock:** process cũ có thể tiếp tục ghi sau khi worker mới đã tiếp quản.
- **Không kiểm tra cleanup một phần:** file, buffer hoặc resource tạm có thể tồn tại sau crash.
- **Không xác minh sau restart:** process mới sống nhưng dữ liệu, queue hoặc hành trình người dùng chưa phục hồi.

## 16. Checklist kiểm thử process shutdown và restart

- [ ] Đã xác định process, supervisor/orchestrator và restart policy.
- [ ] Đã phân biệt graceful request, crash, OOM termination và forced kill.
- [ ] Readiness, liveness và startup checks có mục đích riêng.
- [ ] Có quy trình ngừng nhận công việc mới và drain request/message.
- [ ] Deadline shutdown và grace period được cấu hình rõ.
- [ ] Request, transaction, message và background job có chính sách xử lý khi bị ngắt.
- [ ] Commit/ack order và idempotency đã được xác minh.
- [ ] Cleanup ứng dụng được phân biệt với resource reclamation của OS.
- [ ] Có kiểm thử abrupt kill tại các điểm trước commit, sau commit và trước ack khi phù hợp.
- [ ] Restart/backoff không tạo crash loop hoặc retry storm.
- [ ] Readiness chỉ true khi process thực sự có thể phục vụ.
- [ ] Lease, lock, temporary file, connection và checkpoint được kiểm tra sau restart.
- [ ] Queue, dữ liệu và hành trình nghiệp vụ được đối soát.
- [ ] RTO/SLO và cửa sổ ổn định được đo bằng timestamp.
- [ ] Evidence lưu exit reason, restart event, log, trace, transaction và Run ID.

## 17. Ghi nhớ

Dừng mềm cho ứng dụng cơ hội ngừng nhận công việc, drain request, hoàn tất hoặc chuyển giao tác vụ, đóng resource và thoát có trật tự. Dừng đột ngột có thể bỏ qua cleanup ứng dụng; hệ điều hành thu hồi tài nguyên process nhưng không tự giải quyết trạng thái nghiệp vụ hoặc side effect ở hệ thống khác.

Tự khởi động lại chỉ khôi phục process. Độ tin cậy còn phụ thuộc readiness, restart policy, backoff, idempotency, message redelivery, transaction recovery và reconciliation. Hãy kiểm thử cả graceful shutdown lẫn abrupt kill, ghi timestamp và bằng chứng ở từng giai đoạn, rồi xác minh SLI/SLO, dữ liệu và hành trình người dùng sau khi process mới hoạt động ổn định.
