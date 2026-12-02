# Ngừng nhận yêu cầu mới trước khi kết thúc tiến trình

Khi một instance cần được thay thế, cập nhật hoặc dừng, việc kết thúc process ngay lập tức có thể làm mất request đang xử lý, ngắt kết nối của người dùng hoặc khiến một công việc trong hàng đợi bị thực hiện dở dang. Một quy trình dừng an toàn cần báo cho hệ thống điều phối biết instance không còn nhận lưu lượng mới, cho các thao tác đang diễn ra thời gian hoàn tất và chỉ đóng tài nguyên sau khi không còn công việc cần chúng.

Quy trình này thường được gọi là **graceful shutdown**. Nó là phần quan trọng của deployment vì rolling update, scale-in, di chuyển node và thay thế instance đều có thể yêu cầu một tiến trình dừng trong khi dịch vụ vẫn phải tiếp tục phục vụ. Mục tiêu là rút instance khỏi phục vụ một cách có kiểm soát, giữ tính toàn vẹn của request và dữ liệu, sau đó kết thúc process trong giới hạn thời gian nền tảng cho phép.

## 1. Vì sao không nên dừng process ngay lập tức?

Một process đang chạy có thể đồng thời giữ nhiều loại công việc:

- Request HTTP đang đọc hoặc ghi dữ liệu.
- Kết nối lâu như WebSocket, streaming response hoặc HTTP/2 session.
- Job đã được lấy khỏi queue nhưng chưa hoàn tất.
- Tác vụ nền đang ghi file, cập nhật trạng thái hoặc gọi dịch vụ bên ngoài.
- Buffer log, metric hoặc dữ liệu cần flush trước khi thoát.
- Connection pool và transaction đang được sử dụng.

Nếu process bị kết thúc đột ngột, client có thể chỉ nhận được lỗi kết nối mà không biết thao tác đã được commit hay chưa. Worker có thể đã thực hiện một phần tác vụ nhưng chưa xác nhận message; khi queue phát lại message, công việc có thể chạy lần nữa. Một transaction có thể bị rollback, trong khi một lời gọi đến hệ thống bên ngoài đã tạo tác dụng phụ và không thể tự động hoàn tác.

Graceful shutdown tạo ra một khoảng chuyển tiếp giữa trạng thái đang phục vụ và trạng thái đã kết thúc. Trong khoảng này, instance ngừng nhận công việc mới, hoàn tất hoặc bàn giao công việc đang làm và giải phóng tài nguyên theo thứ tự.

## 2. Phân biệt readiness, liveness và trạng thái draining

Để điều phối lưu lượng đúng, cần phân biệt các tín hiệu sức khỏe:

| Trạng thái hoặc probe | Câu hỏi được trả lời | Ý nghĩa khi shutdown |
|---|---|---|
| Liveness | Process có còn hoạt động theo điều kiện kiểm tra không? | Không nên đánh dấu lỗi chỉ vì instance đang chủ động drain |
| Readiness | Instance có thể nhận request mới không? | Chuyển sang not ready để ngừng đưa lưu lượng mới đến instance |
| Draining | Instance đang hoàn tất công việc đã nhận và rút khỏi phục vụ | Không nhận công việc mới; tiếp tục xử lý hoặc bàn giao công việc đang chạy |
| Terminated | Process đã kết thúc | Instance không còn xử lý request hoặc job |

Readiness và liveness phục vụ hai mục đích khác nhau. Khi shutdown có kiểm soát, instance thường cần trở thành not ready nhưng vẫn còn sống để hoàn tất request đang chạy. Nếu liveness bị đánh dấu thất bại trong lúc drain, nền tảng có thể restart hoặc kill process trước khi nó hoàn tất công việc.

Draining là trạng thái chuyển tiếp do ứng dụng hoặc nền tảng điều phối thực hiện. Nó có thể được biểu diễn bằng một cờ nội bộ, endpoint trạng thái hoặc trạng thái đăng ký endpoint. Dù dùng cơ chế nào, ứng dụng cần có hành vi nhất quán: sau khi bắt đầu drain, không nhận thêm request hoặc job mới.

## 3. Trình tự graceful shutdown

Một trình tự tổng quát cho service nhận request có thể mô tả như sau:

```mermaid
flowchart TD
    A[Receive shutdown signal] --> B[Enter draining state]
    B --> C[Mark readiness false]
    C --> D[Wait for routing and endpoint propagation]
    D --> E[Stop accepting new requests]
    E --> F[Finish in-flight requests]
    F --> G[Stop background work and flush state]
    G --> H[Close connections and dependencies]
    H --> I[Exit process before deadline]
```

Các bước có thể được sắp xếp khác nhau tùy nền tảng và server framework. Điều quan trọng là có một điểm rõ ràng đánh dấu instance bắt đầu drain, có thời gian để bộ cân bằng tải hoặc hệ thống discovery ngừng định tuyến request mới, và có cơ chế ngăn request mới lọt vào trong khoảng cập nhật trạng thái.

### Nhận tín hiệu kết thúc

Nền tảng thường gửi tín hiệu kết thúc như `SIGTERM` hoặc gọi lifecycle hook. Ứng dụng cần đăng ký shutdown handler để bắt đầu quy trình dừng. Handler nên an toàn khi được gọi nhiều lần: lần gọi đầu khởi tạo drain, lần gọi tiếp theo không được tạo thêm tác dụng phụ hoặc mở lại listener.

Không nên coi việc nhận tín hiệu là thời điểm process phải thoát ngay. Nó là yêu cầu bắt đầu kết thúc có kiểm soát. Nếu ứng dụng bỏ qua tín hiệu, nền tảng có thể buộc kết thúc process khi hết termination grace period.

### Chuyển readiness sang not ready

Ngay khi bắt đầu drain, ứng dụng cập nhật readiness để bộ cân bằng tải, service discovery hoặc orchestrator biết instance không còn là đích nhận lưu lượng mới. Tín hiệu này cần được công bố nhanh và nhất quán.

Việc cập nhật readiness không có nghĩa mọi bộ định tuyến đã lập tức ngừng gửi request. Endpoint list, DNS cache, connection pool và proxy có thể cần thời gian để nhận thay đổi. Vì vậy, ứng dụng cần thêm một khoảng propagation/drain phù hợp và tự từ chối request mới nếu chúng vẫn đến sau khi trạng thái drain đã bật.

### Ngừng nhận request mới và drain kết nối

Sau khi có tín hiệu not ready, server ngừng nhận kết nối mới hoặc ngừng dispatch request mới đến handler. Với HTTP keep-alive và HTTP/2, một kết nối đã được thiết lập có thể tiếp tục mang request mới. Server cần có cơ chế đóng hoặc đánh dấu connection draining, gửi tín hiệu phù hợp cho client và tránh nhận thêm stream không cần thiết.

Các kết nối WebSocket, streaming hoặc long polling cần chính sách riêng. Có thể thông báo client kết nối lại, kết thúc stream theo ranh giới an toàn hoặc giới hạn thời gian drain. Không nên chờ vô hạn chỉ vì còn một kết nối lâu không kết thúc.

### Hoàn tất request đang xử lý

Request đã được nhận cần có cơ hội hoàn tất trong deadline cho phép. Server theo dõi số request đang chạy và chỉ đóng listener hoặc thoát khi số lượng này về 0 hoặc khi hết thời gian drain.

Với request có tác dụng phụ, cần bảo đảm transaction được commit hoặc rollback rõ ràng. Nếu request không thể hoàn tất trước deadline, ứng dụng nên trả kết quả lỗi có thể hiểu được nếu giao thức còn cho phép, hoặc để client retry theo cơ chế idempotency. Không nên giả định client biết chắc thao tác đã thành công khi kết nối bị ngắt.

## 4. Dừng worker và xử lý message đang chạy

Service xử lý hàng đợi cần thêm bước ngừng lấy công việc mới. Khi nhận shutdown signal, worker nên:

1. Dừng polling hoặc nhận message mới từ queue.
2. Hoàn tất các job đang xử lý trong giới hạn thời gian cho phép.
3. Chỉ acknowledge message sau khi công việc và tác dụng phụ cần thiết đã được xác nhận thành công.
4. Nếu không thể hoàn tất, để message được phát lại hoặc chủ động trả message về queue theo semantics của hệ thống.
5. Đóng consumer và connection đến broker sau khi không còn job đang chạy.

Không nên acknowledge message ngay khi nhận nếu công việc chưa hoàn tất. Nếu process bị kill sau khi ack nhưng trước khi ghi dữ liệu, queue có thể không phát lại message và tác vụ bị mất. Ngược lại, nếu công việc đã hoàn tất nhưng ack chưa thành công, message có thể được giao lại; handler cần idempotent hoặc có cơ chế deduplication để tránh tạo tác dụng phụ trùng.

Với job dài, nên hỗ trợ checkpoint hoặc chia nhỏ thành các bước có thể tiếp tục. Nếu thời gian còn lại không đủ, worker có thể dừng tại ranh giới an toàn, lưu tiến độ và để job được tiếp tục bởi instance khác. Cần chú ý visibility timeout hoặc lease của queue phải phù hợp với thời gian xử lý và quy trình bàn giao.

## 5. Đóng tài nguyên theo đúng thứ tự

Sau khi ngừng nhận công việc mới và hoàn tất công việc đang chạy, ứng dụng mới nên đóng các tài nguyên phụ thuộc. Thứ tự đóng thường đi ngược với thứ tự khởi tạo, nhưng cần tính đến quan hệ thực tế giữa các thành phần.

Ví dụ, một service có thể:

- Dừng scheduler để không phát sinh job mới.
- Dừng consumer và chờ job đang xử lý kết thúc.
- Flush buffer log, metric hoặc event cần gửi.
- Hoàn tất transaction và giải phóng connection đang dùng.
- Đóng connection pool database, client broker và HTTP client.
- Xóa tệp tạm hoặc giải phóng lock theo quy trình.
- Kết thúc process.

Không đóng database connection pool trước khi request đang chạy hoàn tất, vì handler có thể cần ghi transaction ở bước cuối. Tương tự, không đóng message broker connection khi worker vẫn cần ack hoặc nack message. Tài nguyên dùng để ghi log chẩn đoán cũng cần còn hoạt động đủ lâu để ghi lại nguyên nhân shutdown hoặc timeout.

## 6. Deadline và termination grace period

Nền tảng thường cấp một khoảng thời gian tối đa để process dừng sau khi nhận tín hiệu. Khoảng này có thể được gọi là termination grace period, shutdown timeout hoặc drain timeout. Khi hết thời gian, nền tảng có thể gửi tín hiệu mạnh hơn hoặc buộc kết thúc process.

Ứng dụng cần chia ngân sách thời gian cho từng giai đoạn:

- Thời gian để readiness thay đổi và endpoint được cập nhật.
- Thời gian drain request hoặc connection đang hoạt động.
- Thời gian hoàn tất hoặc bàn giao job nền.
- Thời gian flush log, metric và đóng connection.
- Một khoảng dự phòng để process thoát sạch trước deadline của nền tảng.

Ví dụ minh họa: nếu termination grace period là 60 giây, nhóm có thể dành một phần thời gian ngắn cho propagation, phần lớn cho request/job đang chạy và phần cuối cho flush/close. Các con số cụ thể phải dựa trên phân bố thời gian xử lý thực tế, đặc biệt là request/job dài nhất được phép chạy.

Không nên đặt timeout của ứng dụng bằng đúng timeout của orchestrator. Ứng dụng cần hoàn tất trước một khoảng đệm để có thời gian đóng tài nguyên và thoát process. Cũng không nên tăng grace period vô hạn; request bị treo hoặc job không có giới hạn sẽ làm rollout chậm và giữ tài nguyên cũ quá lâu.

Khi hết deadline, cần có chính sách rõ: hủy request còn lại, dừng job tại checkpoint, trả message về queue hoặc để nền tảng buộc kết thúc. Hành vi này phải được kiểm thử vì đây là tình huống có thể gây lỗi hoặc xử lý lặp.

## 7. Kết hợp shutdown với thay thế instance trong rollout

Trong rolling deployment, hệ thống thường tạo hoặc xác nhận instance mới sẵn sàng trước khi giảm số instance cũ. Instance mới cần vượt qua readiness trước khi nhận traffic; instance cũ chuyển sang not ready và drain request đang chạy. Việc này giúp duy trì capacity trong suốt quá trình thay thế.

```mermaid
sequenceDiagram
    participant Orchestrator
    participant New as New instance
    participant LB as Load balancer
    participant Old as Old instance
    Orchestrator->>New: Start new version
    New->>New: Initialize and pass readiness
    Orchestrator->>LB: Add new endpoint
    Orchestrator->>Old: Begin shutdown
    Old->>Old: Mark not ready
    Orchestrator->>LB: Remove old endpoint
    LB->>New: Route new requests
    Old->>Old: Drain in-flight work
    Old->>Old: Close dependencies and exit
```

Trình tự thực tế phụ thuộc chiến lược rollout, bộ điều phối và cách load balancer cập nhật endpoint. Cần bảo đảm số instance còn sẵn sàng không thấp hơn ngưỡng phục vụ tối thiểu, đồng thời không vượt quá capacity khi phiên bản cũ và mới chạy song song.

Với rolling update, các tham số như `maxUnavailable` và `maxSurge` ảnh hưởng đến khả năng duy trì dịch vụ. Nếu dừng instance cũ trước khi instance mới ready, số bản phục vụ có thể giảm. Nếu tạo quá nhiều instance mới cùng lúc, cụm có thể thiếu CPU, bộ nhớ hoặc kết nối database. Graceful shutdown cần được phối hợp với capacity planning và rollout policy.

## 8. Các lỗi thường gặp khi shutdown

**Chỉ đánh dấu not ready nhưng vẫn nhận request:** endpoint removal có độ trễ hoặc kết nối đã mở vẫn gửi request. Ứng dụng cần có draining flag và từ chối công việc mới ở tầng handler.

**Đóng listener nhưng không drain kết nối hiện tại:** request đang chạy hoặc HTTP/2 stream bị ngắt. Cần theo dõi in-flight work và có giới hạn thời gian hợp lý.

**Đóng dependency quá sớm:** request cuối cùng không thể ghi database hoặc worker không thể ack message. Chỉ đóng dependency sau khi các công việc cần nó đã hoàn tất.

**Chờ vô hạn:** WebSocket, request hoặc job không kết thúc khiến process không thoát. Cần deadline, cancellation và cơ chế checkpoint hoặc bàn giao.

**Retry tạo tác dụng phụ trùng:** client gửi lại request sau khi kết nối bị ngắt nhưng không biết request trước đã commit hay chưa. API ghi dữ liệu cần idempotency key hoặc cơ chế tra cứu trạng thái thao tác.

**Readiness và liveness dùng chung một điều kiện:** khi bắt đầu drain, liveness thất bại làm nền tảng kill process ngay. Cần tách tín hiệu sẵn sàng nhận traffic khỏi tín hiệu process còn sống.

**Shutdown hook thực hiện quá nhiều việc:** hook chạy migration, gọi dịch vụ ngoài không giới hạn hoặc thực hiện thao tác không idempotent. Shutdown handler nên điều phối các bước dừng có deadline, không trở thành một pipeline triển khai thứ hai.

## 9. Ví dụ: dừng một Orders API đang xử lý request

Giả sử `orders-api` có ba instance và một instance cần được thay bằng phiên bản mới. Instance cũ đang xử lý một request tạo đơn hàng, hai request đọc dữ liệu và một kết nối HTTP/2 đang mở.

Orchestrator yêu cầu instance cũ dừng. Ứng dụng bật trạng thái draining và readiness chuyển sang not ready. Trong khi bộ cân bằng tải cập nhật endpoint, handler kiểm tra draining flag và không nhận request mới. Các request đã được nhận tiếp tục chạy; transaction tạo đơn hàng được commit và các request đọc hoàn tất. Server gửi tín hiệu đóng kết nối phù hợp để client thiết lập kết nối mới đến instance còn lại.

Nếu instance có worker nền, worker dừng polling queue nhưng hoàn tất job đang chạy và ack sau khi kết quả được ghi nhận. Sau khi in-flight work về 0, ứng dụng flush log, đóng connection pool database và broker, rồi thoát trước shutdown deadline.

Nếu request tạo đơn hàng vượt quá deadline, ứng dụng cần xử lý theo chính sách đã thiết kế. Client có thể retry với cùng idempotency key để không tạo hai đơn hàng. Nếu process bị buộc kết thúc trước khi trả response, client có thể tra cứu trạng thái thao tác bằng key đó thay vì gửi một yêu cầu mới không có định danh.

## 10. Quan sát và kiểm thử graceful shutdown

Shutdown cần được kiểm thử như một phần của release, không chỉ chờ đến khi có sự cố mới quan sát. Các metric và log hữu ích gồm:

- Số lần shutdown theo nguyên nhân: rollout, scale-in, node drain hoặc lỗi.
- Thời điểm nhận tín hiệu, chuyển not ready, ngừng nhận request và process exit.
- Số request đang chạy và thời gian drain đến khi hoàn tất.
- Số kết nối còn mở theo loại giao thức.
- Số job đang xử lý, job được hoàn tất, trả về queue hoặc bị hủy.
- Thời gian flush log/metric và đóng các dependency.
- Số lần shutdown vượt deadline hoặc bị buộc kết thúc.
- Tỷ lệ lỗi client, request retry và tác vụ trùng sau khi instance bị thay thế.

Các kịch bản kiểm thử nên bao gồm request ngắn, request dài, kết nối keep-alive, HTTP/2, WebSocket hoặc stream nếu có, job queue đang chạy, dependency chậm và process nhận tín hiệu lặp. Cần xác minh instance mới đã ready trước khi instance cũ rút khỏi phục vụ theo chính sách rollout.

Một bài kiểm thử quan trọng là gửi request có tác dụng phụ, bắt đầu shutdown đúng lúc transaction đang chạy và xác minh kết quả cuối cùng: thao tác hoàn tất đúng một lần, được rollback rõ ràng hoặc có thể retry an toàn. Với queue, xác minh message không bị mất và xử lý lặp không tạo tác dụng phụ ngoài ý muốn.

## 11. Checklist trước khi bật rollout có graceful shutdown

Trước khi dùng cơ chế thay thế instance, cần xác nhận:

- Ứng dụng nhận và xử lý shutdown signal hoặc lifecycle hook.
- Shutdown handler có thể chạy lặp an toàn và bắt đầu drain rõ ràng.
- Readiness chuyển sang not ready trong khi liveness vẫn phản ánh tình trạng process.
- Có thời gian propagation để load balancer/service discovery loại endpoint cũ.
- Handler và server từ chối request mới sau khi drain bắt đầu.
- Request đang chạy có deadline và cơ chế hoàn tất hoặc hủy rõ ràng.
- Worker ngừng nhận job mới, xử lý ack/nack đúng thời điểm và có checkpoint khi cần.
- Dependency chỉ đóng sau khi request/job cần chúng đã hoàn tất.
- Tổng thời gian shutdown ngắn hơn termination grace period và có khoảng đệm.
- Request ghi dữ liệu và job có cơ chế idempotency hoặc khôi phục khi client/queue retry.
- Metric và log đủ để phát hiện drain chậm, timeout hoặc process bị kill cưỡng bức.
- Rollout duy trì đủ capacity và instance mới vượt readiness trước khi giảm instance cũ.

Ngừng nhận yêu cầu mới trước khi kết thúc tiến trình giúp việc thay thế instance diễn ra có kiểm soát. Khi readiness, traffic draining, xử lý request/job đang chạy và thời hạn shutdown được phối hợp, hệ thống có thể cập nhật hoặc thu hẹp tài nguyên mà giảm nguy cơ mất request, xử lý trùng và gián đoạn dịch vụ.
