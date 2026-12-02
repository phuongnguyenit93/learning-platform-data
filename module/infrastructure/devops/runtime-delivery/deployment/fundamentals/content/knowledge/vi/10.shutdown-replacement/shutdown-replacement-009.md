# Kiểm chứng hành vi khi hết thời gian chờ hoặc máy chạy bị mất đột ngột

Một dịch vụ có thể hoạt động ổn định trong điều kiện bình thường nhưng xử lý sai khi một request hết thời gian chờ, tiến trình bị dừng giữa chừng hoặc máy chủ đột ngột mất điện. Ví dụ, client nhận timeout khi tạo đơn hàng rồi gửi lại yêu cầu; lần đầu đã ghi đơn vào database nhưng phản hồi chưa kịp về, khiến hệ thống tạo hai đơn. Một worker khác có thể bị mất máy sau khi nhận message nhưng trước khi xác nhận hoàn tất. Nếu không kiểm chứng các tình huống này, đội ngũ khó biết dữ liệu có được bảo toàn, công việc có được xử lý lại an toàn và dịch vụ có phục hồi đúng cách hay không.

Kiểm thử lỗi cần xác nhận cả **khả năng phục hồi** lẫn **tính đúng đắn sau phục hồi**. Việc một instance mới được tạo hoặc một process đã khởi động lại chỉ chứng minh cơ chế thay thế đã hoạt động ở một mức nhất định. Đội ngũ còn phải kiểm tra request, transaction, message, trạng thái lưu trữ và kết quả nghiệp vụ sau khi sự cố xảy ra.

## 1. Phân biệt timeout, process crash và host failure

Các lỗi này có thể tạo ra biểu hiện tương tự ở client, nhưng phạm vi và hậu quả khác nhau.

- **Timeout:** một thành phần không nhận được kết quả trong thời hạn quy định. Request có thể bị hủy ở client, proxy, ứng dụng hoặc dependency. Timeout không tự chứng minh thao tác phía server đã dừng.
- **Process crash:** tiến trình kết thúc bất thường do lỗi runtime, out-of-memory, signal hoặc lỗi ứng dụng. Máy chủ và các process khác vẫn có thể hoạt động.
- **Process bị dừng cưỡng bức:** process bị kết thúc mà shutdown handler không có cơ hội chạy, ví dụ SIGKILL. Công việc đang thực hiện có thể bị bỏ dở.
- **Host failure:** máy vật lý, VM hoặc node mất nguồn, kernel panic, hypervisor lỗi hoặc bị cô lập hoàn toàn. Nhiều process trên cùng host có thể đồng thời biến mất.
- **Network partition:** process và host vẫn chạy nhưng mất liên lạc với một số thành phần hoặc với control plane. Hệ thống có thể không phân biệt ngay được host đã chết hay chỉ bị mất kết nối.
- **Storage failure:** thiết bị, volume hoặc đường kết nối storage gặp lỗi. Process có thể vẫn sống nhưng không thể đọc/ghi dữ liệu bền vững.

| Tình huống | Điều có thể vẫn hoạt động | Rủi ro chính |
|---|---|---|
| Client timeout | Server hoặc database tiếp tục xử lý | Client gửi lại thao tác đã hoàn tất |
| Process crash | Host, database hoặc broker ở ngoài process | Công việc đang chạy bị gián đoạn |
| Host mất đột ngột | Các host và dịch vụ khác | Mất đồng thời nhiều replica, failover hoặc thiếu capacity |
| Network partition | Các phía của partition vẫn có thể chạy | Hai phía cùng nhận mình là chủ thể hợp lệ |
| Storage lỗi | Process và network có thể còn hoạt động | Ghi không bền vững, dữ liệu không nhất quán hoặc không truy cập được |

Không nên dùng một bài test duy nhất để đại diện cho mọi loại lỗi. Ví dụ, kết thúc một process bằng SIGKILL kiểm tra được việc ứng dụng mất đột ngột, nhưng không mô phỏng đầy đủ host failure, network partition hoặc mất kết nối storage.

## 2. Timeout không đồng nghĩa thao tác đã bị hủy

Timeout thường có nghĩa là bên gọi đã ngừng chờ kết quả. Nó không tự động hủy công việc ở mọi tầng.

Giả sử client gửi yêu cầu tạo đơn hàng:

1. API nhận request và bắt đầu transaction.
2. Database ghi đơn hàng và commit.
3. API chuẩn bị trả response.
4. Kết nối mạng bị đứt hoặc deadline của client hết hạn.
5. Client nhận timeout và không biết transaction đã commit hay chưa.

Ở thời điểm này, thao tác có thể đã hoàn tất dù client không nhận được xác nhận. Nếu client gửi lại như một thao tác mới, hệ thống có thể tạo bản ghi trùng.

Cần phân biệt:

- **Request timeout:** bên gọi không nhận kết quả trong thời hạn.
- **Execution timeout:** ứng dụng hoặc dependency chủ động giới hạn thời gian thực thi.
- **Cancellation:** một thành phần nhận tín hiệu hủy và cố gắng dừng công việc.
- **Deadline propagation:** thời hạn còn lại được truyền qua các dịch vụ để tránh một request tiếp tục chạy vô hạn ở phía sau.

Cancellation cũng có thể đến quá muộn. Nếu transaction đã commit hoặc lệnh đã được nhà cung cấp bên ngoài thực hiện, việc hủy kết nối không thể tự đảo ngược side effect đó. Vì vậy, cần thiết kế thao tác có thể truy vấn trạng thái sau timeout và xử lý việc gửi lại an toàn.

### Phân bổ deadline qua nhiều tầng

Một request có thể đi qua client, API gateway, service, database và dịch vụ ngoài. Mỗi tầng cần timeout phù hợp với deadline tổng thể. Nếu downstream tiếp tục xử lý lâu hơn thời gian còn lại của request, công việc có thể tiêu tốn tài nguyên dù caller đã bỏ cuộc.

Nên:

- Đặt deadline tổng thể cho hành trình.
- Truyền deadline hoặc cancellation context qua các lời gọi nội bộ.
- Dành thời gian hợp lý cho từng dependency trong phần deadline còn lại.
- Có timeout cho kết nối, đọc/ghi, query và công việc nền.
- Ghi rõ timeout xảy ra ở tầng nào và thao tác đã được commit hay chưa.
- Không retry vô hạn; áp dụng retry budget và backoff có jitter.

Timeout phải dựa trên đặc tính latency và mục tiêu dịch vụ. Timeout quá ngắn làm tăng lỗi giả; timeout quá dài giữ tài nguyên và làm chậm phát hiện sự cố. Cần đo p95/p99, thời gian xử lý bình thường và thời gian phục hồi của dependency để chọn ngưỡng.

## 3. Thiết kế retry an toàn với idempotency

Retry là cần thiết khi lỗi có tính tạm thời, nhưng retry một thao tác không idempotent có thể tạo side effect lặp.

Một thao tác **idempotent** có cùng kết quả quan sát được khi được thực hiện nhiều lần với cùng định danh hoặc cùng ý định. Ví dụ, yêu cầu “đặt trạng thái đơn hàng thành Đã hủy” có thể được thiết kế idempotent. Yêu cầu “tạo một giao dịch thanh toán mới” không tự idempotent nếu mỗi lần gọi đều tạo giao dịch khác.

Với thao tác tạo tài nguyên hoặc thanh toán, có thể dùng idempotency key:

1. Client tạo một key duy nhất cho một ý định nghiệp vụ.
2. Client gửi key cùng request.
3. Server lưu key và trạng thái xử lý trong kho dữ liệu có tính nhất quán.
4. Nếu nhận lại cùng key, server trả kết quả đã lưu hoặc trạng thái đang xử lý thay vì tạo side effect mới.
5. Nếu key được dùng lại với payload khác, server từ chối hoặc xử lý theo chính sách rõ ràng.

Ví dụ minh họa:

~~~http
POST /orders
Idempotency-Key: 9b8f2c1e-7a44-4d6b-a6c2-41f4f1c5a001
Content-Type: application/json
~~~

Key cần được giữ ổn định qua các lần retry của cùng một ý định, có thời hạn lưu phù hợp và được bảo vệ khỏi va chạm. Việc lưu key và kết quả cần được phối hợp với transaction nghiệp vụ; nếu ghi key thành công nhưng không ghi đơn hàng, hoặc ngược lại, hệ thống vẫn có thể rơi vào trạng thái không rõ ràng.

Với dịch vụ ngoài như cổng thanh toán, cần dùng cơ chế idempotency do nhà cung cấp hỗ trợ nếu có, đồng thời lưu mã tham chiếu giao dịch để đối soát. Không giả định client timeout có nghĩa là nhà cung cấp chưa nhận lệnh.

Retry chỉ nên áp dụng cho lỗi được phân loại là có thể thử lại. Lỗi validation, quyền truy cập hoặc request không hợp lệ thường không được giải quyết bằng retry. Dùng exponential backoff, jitter, giới hạn số lần và tổng thời gian retry để tránh tạo retry storm khi dependency đang suy giảm.

## 4. Kiểm chứng tính nhất quán của transaction và dữ liệu

Một process có thể mất kết nối đúng lúc transaction đang chạy. Kết quả phía client có thể không rõ ràng: transaction chưa bắt đầu, đã rollback, đã commit hoặc commit thành công nhưng response bị mất.

Bài kiểm thử cần xác định hệ thống xử lý từng trường hợp như thế nào:

- Lỗi xảy ra trước khi transaction bắt đầu.
- Process dừng trong khi transaction chưa commit.
- Database commit xong nhưng ứng dụng mất kết nối trước khi nhận xác nhận.
- Ứng dụng nhận xác nhận commit nhưng chết trước khi phát sự kiện tiếp theo.
- Một chuỗi thao tác qua nhiều dịch vụ hoàn tất một phần.

Database có transaction ACID có thể bảo đảm tính nguyên tử trong phạm vi transaction của nó. Điều đó không tự bảo đảm tính nguyên tử cho một quy trình trải qua nhiều dịch vụ, database hoặc nhà cung cấp bên ngoài.

Với thao tác nhiều bước, cần thiết kế cơ chế phục hồi phù hợp:

- **Transactional outbox:** ghi thay đổi nghiệp vụ và sự kiện cần phát trong cùng transaction; publisher gửi sự kiện sau đó và có thể gửi lại an toàn.
- **Inbox/deduplication:** consumer lưu định danh message đã xử lý để phát hiện giao lại.
- **Saga/compensating action:** xác định hành động bù trừ cho các bước đã hoàn tất khi một bước sau thất bại.
- **Reconciliation:** đối chiếu trạng thái giữa các hệ thống để tìm giao dịch thiếu, trùng hoặc chưa rõ kết quả.
- **Checkpoint:** lưu tiến độ bền vững cho job dài để có thể tiếp tục sau khi process hoặc host mất.

Kiểm thử phải kiểm tra dữ liệu cuối cùng bằng truy vấn hoặc đối soát có kiểm soát. Một API trả HTTP 500 sau sự cố không đủ chứng minh transaction đã rollback; tương tự, trả HTTP 200 không chứng minh mọi side effect phía sau đã hoàn tất.

## 5. Kiểm chứng worker và message khi process hoặc host biến mất

Message broker thường cung cấp các cơ chế giao nhận như acknowledgement, visibility timeout hoặc consumer lease. Khi worker mất đột ngột, broker có thể giao lại message sau khi nhận biết consumer không còn hoạt động.

Có hai thứ tự dễ tạo lỗi:

- **Ack trước khi ghi kết quả bền vững:** worker xác nhận message rồi chết trước khi lưu kết quả; message có thể không được giao lại và công việc bị mất.
- **Ghi kết quả trước khi ack:** worker lưu kết quả rồi chết trước khi xác nhận; message có thể được giao lại và tạo side effect trùng nếu handler không idempotent.

Mô hình phổ biến là xử lý theo hướng at-least-once kết hợp idempotent consumer hoặc deduplication. Đội ngũ cần xác minh semantics thực tế của broker, vì thời điểm ack, visibility timeout và redelivery khác nhau giữa các nền tảng.

Một bài test worker nên:

1. Gửi message có định danh kiểm thử vào queue hoặc topic cô lập.
2. Xác nhận worker đã nhận và bắt đầu xử lý.
3. Gây lỗi tại một checkpoint xác định, chẳng hạn sau khi đọc message hoặc sau khi ghi dữ liệu.
4. Để broker phát hiện consumer mất kết nối và thực hiện redelivery theo cấu hình.
5. Xác minh message cuối cùng được xử lý hoặc chuyển vào dead-letter queue theo chính sách.
6. Đối soát dữ liệu để bảo đảm không mất hoặc nhân đôi side effect.
7. Kiểm tra queue lag, số lần giao lại và thời gian phục hồi.

Không nên gửi message thử vào queue production nếu handler có thể tạo thanh toán, email, webhook hoặc hành động không thể đảo ngược. Dùng môi trường cô lập, dữ liệu giả lập và endpoint sandbox.

## 6. Phân biệt process loss với host loss và network partition

Ba tình huống này cần các bài kiểm thử khác nhau.

### Process loss

Chỉ process bị kết thúc; host vẫn hoạt động. Có thể dùng cơ chế fault injection trong môi trường thử nghiệm để kết thúc process đang xử lý request hoặc job. Kiểm tra process supervisor có restart đúng, log có ghi nhận exit và công việc dở dang có thể được xử lý lại hay không.

### Host loss

Một host hoặc node không còn hoạt động. Các process trên host có thể đồng thời biến mất. Bộ điều phối cần phát hiện node không còn khỏe, loại workload khỏi phân phối traffic và tạo instance thay thế ở host khác nếu đủ capacity.

Cần xác minh:

- Thời gian phát hiện host mất và thời gian tạo instance thay thế.
- Capacity còn lại trong khi chờ thay thế.
- Volume hoặc storage được gắn lại theo cơ chế an toàn.
- Không có hai writer cùng sử dụng một vùng dữ liệu nếu storage không hỗ trợ đồng thời.
- Dữ liệu đã xác nhận ghi bền vững có còn sau khi failover không.
- Replica và quorum vẫn đáp ứng chính sách nhất quán.

### Network partition

Một host có thể vẫn chạy nhưng không liên lạc được với control plane, database hoặc các node khác. Đây là tình huống nguy hiểm vì host cũ có thể tiếp tục ghi dữ liệu trong khi hệ thống đã bầu host mới làm leader.

Các hệ thống dùng lease hoặc leader election cần có cơ chế ngăn writer cũ tiếp tục thao tác sau khi mất quyền. **Fencing token** là một cách: mỗi lần cấp quyền mới có token tăng dần, storage hoặc thành phần nhận ghi từ chối thao tác mang token cũ. Lease cần có TTL và quy tắc gia hạn; chỉ dựa vào việc “không nhận được heartbeat” có thể dẫn đến split-brain.

## 7. Kiểm thử phục hồi của service manager và orchestrator

Cơ chế tự khởi động lại hoặc tạo instance thay thế cần được kiểm chứng bằng các tình huống có kiểm soát.

Với service manager trên một host, kiểm tra process thoát bất thường, restart policy, giới hạn restart và log. Với container orchestrator, kiểm tra container crash, Pod bị xóa, node mất liên lạc và workload được schedule lại.

Cần phân biệt:

- **Restart process/container:** tạo lại tiến trình trong cùng workload hoặc cùng môi trường thực thi.
- **Replace instance:** tạo instance mới để thay instance cũ.
- **Reschedule:** đưa workload sang node khác.
- **Failover:** chuyển vai trò phục vụ hoặc quyền ghi sang replica khác.
- **Restore:** phục hồi dữ liệu hoặc trạng thái từ backup/snapshot/log.

Các thao tác này không tương đương. Restart một process stateless có thể nhanh, trong khi failover database cần xác định replica đủ mới, chuyển quyền ghi và ngăn writer cũ. Khởi động lại service không tự khôi phục dữ liệu đã mất.

Khi test, ghi nhận thời gian từ lúc gây lỗi đến khi hệ thống phát hiện, chuyển traffic, tạo instance mới, đạt readiness và hoàn tất kiểm tra nghiệp vụ. Đó là cơ sở đo thời gian phục hồi thực tế.

## 8. Ma trận tình huống kiểm thử và kết quả mong đợi

Có thể dùng ma trận sau để thiết kế các bài test. Các ngưỡng cụ thể cần được chọn theo SLO, kiến trúc và mức rủi ro của dịch vụ.

| Tình huống gây lỗi | Hành vi cần kiểm chứng | Bằng chứng |
|---|---|---|
| Client timeout sau khi gửi request | Trạng thái thao tác có thể truy vấn; retry không tạo side effect trùng | Idempotency record, transaction state |
| Dependency phản hồi chậm | Deadline được áp dụng; tài nguyên được giải phóng; retry có giới hạn | Timeout log, connection pool, retry metric |
| Process bị kill khi xử lý request | Transaction ở trạng thái hợp lệ; instance mới phục vụ được | DB verification, restart event, smoke test |
| Worker mất sau khi nhận message | Message được giao lại hoặc xử lý theo chính sách; không mất kết quả | Broker delivery count, dedupe record |
| Host bị tắt đột ngột | Workload được thay thế; capacity và dữ liệu được bảo toàn theo mục tiêu | Node events, failover time, data reconciliation |
| Network partition giữa các node | Không có hai writer hợp lệ; quyền leader được chuyển an toàn | Lease, fencing token, write audit |
| Storage tạm thời không truy cập được | Ứng dụng fail/retry theo chính sách và không báo thành công giả | Storage errors, transaction log |
| Shutdown vượt grace period | Force stop được ghi nhận; công việc dở dang được phục hồi | Termination event, replay, duplicate check |
| Replica mới khởi động chậm | Traffic chỉ đến khi readiness đạt | Readiness transitions, load balancer logs |
| Failover database | Replica mới có dữ liệu theo RPO; ứng dụng kết nối lại | Replication lag, commit audit, query check |

Không chỉ xác minh rằng “instance mới đã Running”. Với mỗi tình huống, phải xác minh dữ liệu, message, request và kết quả nghiệp vụ có trạng thái đúng.

## 9. Thiết kế fault injection và chaos experiment an toàn

Fault injection là cách chủ động tạo một lỗi có kiểm soát để quan sát hành vi của hệ thống. Chaos engineering mở rộng cách tiếp cận này bằng các giả thuyết và thí nghiệm có giới hạn nhằm kiểm chứng khả năng chịu lỗi trong điều kiện gần thực tế.

Một thử nghiệm nên có:

1. **Giả thuyết:** mô tả hành vi mong đợi. Ví dụ: “Nếu một worker bị mất trong lúc xử lý, message sẽ được giao lại và kết quả nghiệp vụ chỉ được ghi một lần”.
2. **Phạm vi:** xác định service, instance, node, tenant hoặc traffic bị ảnh hưởng.
3. **Baseline:** ghi nhận health, latency, error rate, queue lag và trạng thái dữ liệu trước thử nghiệm.
4. **Guardrail:** đặt ngưỡng dừng nếu tác động vượt phạm vi cho phép.
5. **Fault injection:** tạo đúng một loại lỗi trong một khoảng thời gian xác định.
6. **Quan sát:** thu thập log, metric, trace, event và trạng thái dữ liệu.
7. **Khôi phục:** dừng thí nghiệm, phục hồi hạ tầng và xác nhận các thành phần trở lại bình thường.
8. **Đối soát:** kiểm tra dữ liệu, message, side effect và thời gian phục hồi.
9. **Kết luận:** ghi nhận giả thuyết được xác nhận hay bác bỏ, nguyên nhân và hành động cải thiện.

Nên bắt đầu trong môi trường cô lập hoặc staging với dữ liệu giả lập. Khi thực hiện trên production, cần phạm vi nhỏ, thời gian ngắn, người chịu trách nhiệm, điều kiện dừng tự động và kế hoạch phục hồi đã được phê duyệt. Tránh đồng thời gây nhiều lỗi vì sẽ khó xác định nguyên nhân và có thể vượt quá khả năng phục hồi dự kiến.

Một số dạng fault injection hữu ích:

- Thêm độ trễ hoặc packet loss trên một dependency.
- Ngắt kết nối database hoặc broker trong thời gian ngắn.
- Dừng một process worker giữa các checkpoint.
- Cô lập một node khỏi network.
- Tắt một VM hoặc node thử nghiệm.
- Làm đầy có kiểm soát một filesystem thử để kiểm tra hành vi khi hết dung lượng.
- Làm chậm storage hoặc giới hạn I/O để kiểm tra timeout và backpressure.

Mỗi thí nghiệm cần có phương pháp khôi phục và tiêu chí dừng trước khi bắt đầu.

## 10. Đo thời gian phục hồi và mức mất dữ liệu

Hai mục tiêu thường dùng để đánh giá khả năng phục hồi là:

- **RTO (Recovery Time Objective):** thời gian gián đoạn tối đa mà tổ chức chấp nhận cho một dịch vụ hoặc quy trình.
- **RPO (Recovery Point Objective):** lượng dữ liệu theo thời gian tối đa có thể chấp nhận mất khi phục hồi.

Ví dụ, RTO 10 phút nghĩa là mục tiêu đưa dịch vụ trở lại trạng thái phục vụ trong vòng 10 phút sau sự cố thuộc phạm vi đã định. RPO 1 phút nghĩa là tổ chức chấp nhận điểm dữ liệu phục hồi có thể lùi tối đa khoảng 1 phút so với thời điểm sự cố, theo cách đo đã thống nhất.

RTO/RPO là mục tiêu, không phải bằng chứng hệ thống tự đáp ứng. Cần đo bằng thử nghiệm:

- Thời điểm lỗi bắt đầu.
- Thời điểm hệ thống phát hiện lỗi.
- Thời điểm traffic được chuyển hoặc instance thay thế bắt đầu hoạt động.
- Thời điểm readiness đạt.
- Thời điểm hành trình nghiệp vụ hoạt động trở lại.
- Điểm dữ liệu cuối cùng đã được xác nhận bền vững.
- Số bản ghi, message hoặc giao dịch cần replay/đối soát.

Không nên chỉ đo thời gian Pod được tạo hoặc process khởi động. Dịch vụ chỉ được xem là phục hồi khi người dùng có thể hoàn thành tác vụ cần thiết và dữ liệu đạt điều kiện nhất quán.

## 11. Quan sát và thu thập bằng chứng trong thử nghiệm

Để giải thích đúng kết quả, cần liên kết thời gian gây lỗi với các sự kiện hệ thống. Tối thiểu nên lưu:

- Thời điểm bắt đầu và kết thúc fault injection.
- Service, version, artifact digest, instance và node liên quan.
- Request ID, correlation ID hoặc idempotency key đã được che thông tin nhạy cảm.
- Process exit code, restart count, node condition và orchestrator events.
- Timeout ở client, gateway, service và dependency.
- Database transaction, replication lag và trạng thái failover.
- Message delivery count, ack/requeue, dead-letter và queue lag.
- Health/readiness transitions, error rate, latency và saturation.
- Thời gian phục hồi và kết quả đối soát dữ liệu.

Kết hợp log, metric và trace để dựng timeline. Ví dụ, trace có thể cho thấy request đến database và chờ lâu; log database xác nhận commit; sau đó client timeout trước khi nhận response. Không có các mốc liên kết này, đội ngũ có thể nhầm timeout với rollback.

Tránh ghi payload nhạy cảm, access token, mật khẩu hoặc dữ liệu cá nhân vào báo cáo thử nghiệm. Dùng định danh giả lập và dữ liệu đã được kiểm soát.

## 12. Các lỗi thường gặp khi kiểm thử timeout và host failure

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Client retry tạo bản ghi trùng | Không có idempotency key hoặc key không được lưu nguyên tử | Kiểm tra key, transaction và deduplication |
| Client timeout nhưng server tiếp tục chạy lâu | Cancellation không được truyền hoặc dependency không hỗ trợ hủy | Kiểm tra deadline propagation và timeout từng tầng |
| Worker mất message sau khi crash | Ack trước khi kết quả được ghi bền vững | Kiểm tra thứ tự commit/ack và redelivery |
| Worker tạo side effect trùng | Commit thành công nhưng chết trước ack | Kiểm tra idempotent handler và inbox/dedup |
| Hai node cùng ghi dữ liệu | Network partition và thiếu fencing | Kiểm tra leader lease, fencing token và storage enforcement |
| Host thay thế nhưng dữ liệu cũ | Replica lag hoặc persistence chưa đáp ứng RPO | Kiểm tra replication, durable commit và failover policy |
| Failover quá lâu | Detection timeout, thiếu capacity hoặc readiness chậm | Đo từng giai đoạn phát hiện, schedule và startup |
| Test process kill nhưng host loss vẫn lỗi | Phạm vi test chưa mô phỏng node, network hoặc storage | Bổ sung thí nghiệm riêng theo failure domain |
| Dịch vụ Running nhưng nghiệp vụ chưa phục hồi | Chỉ kiểm tra process hoặc health endpoint đơn giản | Chạy synthetic journey và data reconciliation |
| Retry storm sau dependency recovery | Retry đồng loạt, không có jitter hoặc budget | Kiểm tra backoff, circuit breaker và giới hạn concurrency |

Khi một bài test thất bại, cần giữ lại bằng chứng và xác định lớp lỗi trước khi thay đổi cấu hình. Nếu chỉ tăng timeout hoặc số lần retry, hệ thống có thể che dấu nguyên nhân mà vẫn giữ nguyên nguy cơ mất dữ liệu hoặc tạo side effect trùng.

## 13. Checklist kiểm chứng timeout và mất máy đột ngột

Trước khi kết luận cơ chế phục hồi đã đáng tin cậy, hãy xác nhận:

- [ ] Đã phân biệt timeout, process crash, host failure, network partition và storage failure.
- [ ] Deadline được truyền qua các tầng và công việc không tiếp tục vô hạn sau khi caller bỏ cuộc.
- [ ] Kết quả thao tác có thể truy vấn khi client timeout và không rõ commit status.
- [ ] Retry có giới hạn, backoff, jitter và idempotency cho thao tác có side effect.
- [ ] Transaction và dữ liệu bền vững được kiểm tra sau khi process bị dừng giữa chừng.
- [ ] Worker có cơ chế ack/requeue, redelivery và deduplication phù hợp.
- [ ] Host failure được thử riêng với process crash; network partition được kiểm tra riêng.
- [ ] Lease, leader election và fencing ngăn writer cũ tiếp tục ghi sau failover.
- [ ] Service manager/orchestrator phát hiện lỗi, thay thế instance và duy trì đủ capacity.
- [ ] Storage, volume và replica phục hồi theo chính sách dữ liệu đã xác định.
- [ ] Synthetic test xác minh hành trình nghiệp vụ sau khi hệ thống báo Ready.
- [ ] RTO/RPO được đo từ kết quả thực tế và so sánh với mục tiêu.
- [ ] Fault injection có phạm vi, guardrail, điều kiện dừng và phương án khôi phục.
- [ ] Log, metric, trace và bằng chứng đối soát đủ để dựng lại timeline.

Kiểm chứng timeout và mất máy đột ngột giúp xác định hệ thống thực sự làm gì khi không thể kết thúc một thao tác theo đường bình thường. Một cơ chế phục hồi đáng tin cậy cần khôi phục khả năng phục vụ, giữ dữ liệu theo RPO, đạt RTO và xử lý lại công việc mà không tạo side effect sai hoặc trùng. Chỉ khi kiểm tra được cả trạng thái vận hành lẫn kết quả nghiệp vụ sau sự cố, đội ngũ mới có bằng chứng rằng quá trình dừng và thay thế chịu được lỗi ngoài dự kiến.

