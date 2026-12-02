# Giải phóng tài nguyên và lưu trạng thái cần thiết

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, một lần triển khai có thể tạo mới, thay thế hoặc dừng nhiều thành phần như container, tiến trình, worker, kết nối, volume, địa chỉ mạng và tài nguyên cloud. Khi phiên bản cũ được thay thế, hệ thống cần giải phóng các tài nguyên không còn sử dụng nhưng vẫn bảo toàn trạng thái cần thiết để phiên bản mới tiếp tục công việc chính xác.

Dừng một tiến trình không đồng nghĩa với việc trạng thái của nó đã được lưu. Dữ liệu còn trong bộ nhớ, request đang xử lý, message chưa xác nhận, vị trí đọc queue, file tạm và lease đang nắm giữ có thể biến mất khi instance bị terminate. Nếu không xác định rõ dữ liệu nào cần giữ và lưu nó trước khi giải phóng tài nguyên, thay thế instance có thể làm mất công việc, xử lý trùng hoặc để lại tài nguyên bị khóa.

Bài học này giải thích cách phân loại trạng thái, lưu checkpoint, dừng workload có kiểm soát và giải phóng tài nguyên theo đúng thứ tự. Nội dung áp dụng cho cả dịch vụ nhận request liên tục, worker xử lý hàng đợi, batch job và workload có trạng thái lưu trữ.

Sau bài học này, người học có thể:

- Phân biệt tài nguyên tạm thời với trạng thái cần tồn tại qua lần thay thế.
- Xác định dữ liệu nào phải commit, checkpoint, flush hoặc lưu vào kho bền vững trước khi dừng.
- Thiết kế quy trình graceful shutdown cho ứng dụng và worker.
- Giải phóng connection, lock, lease, volume và tài nguyên mạng theo thứ tự an toàn.
- Phối hợp việc dừng instance cũ với readiness, traffic draining và khởi chạy instance thay thế.
- Tránh mất dữ liệu, xử lý trùng, split-brain và tài nguyên mồ côi khi replacement.

## 1. Dừng, thay thế và giải phóng tài nguyên là ba việc liên quan

**Shutdown** là quá trình yêu cầu một tiến trình hoặc workload ngừng hoạt động. **Replacement** là quá trình đưa một instance hoặc phiên bản khác vào thay thế instance hiện tại. **Resource release** là việc trả lại hoặc xóa những tài nguyên mà workload cũ đang nắm giữ.

Ba hoạt động này cần phối hợp nhưng không nhất thiết diễn ra cùng một thời điểm. Một hệ thống có thể tạo instance mới trước, chờ instance mới Ready, chuyển traffic, sau đó mới dừng instance cũ. Với batch worker, hệ thống có thể dừng cấp job mới, chờ job hiện tại hoàn tất, lưu checkpoint rồi mới giải phóng compute.

| Hoạt động | Mục tiêu | Điều kiện hoàn tất |
|---|---|---|
| Shutdown | Ngừng nhận công việc và kết thúc hoạt động hiện tại | Tiến trình dừng có kiểm soát hoặc được xác nhận đã kết thúc |
| State preservation | Bảo toàn dữ liệu và tiến độ cần dùng tiếp | Trạng thái đã được commit hoặc lưu bền vững, có thể đọc lại |
| Replacement | Đưa phiên bản hoặc instance mới vào phục vụ | Instance mới đạt điều kiện sức khỏe và nhận được công việc phù hợp |
| Resource release | Trả lại tài nguyên không còn cần thiết | Connection, lease, volume tạm, IP và tài nguyên liên quan được giải phóng hoặc bàn giao |

Nếu chỉ tập trung vào shutdown, đội ngũ có thể dừng được tiến trình nhưng mất trạng thái. Nếu chỉ tập trung vào replacement, phiên bản mới có thể chạy trong khi instance cũ vẫn giữ lock hoặc tiếp tục xử lý cùng một công việc. Nếu chỉ xóa tài nguyên, hệ thống có thể để lại dữ liệu chưa commit hoặc quyền truy cập chưa thu hồi.

## 2. Phân loại tài nguyên và trạng thái trước khi dừng

Trước khi thiết kế shutdown, cần lập danh sách tài nguyên workload sử dụng và xác định chúng có cần tồn tại qua lần thay thế hay không.

| Loại | Ví dụ | Cách xử lý khi thay thế |
|---|---|---|
| Trạng thái tạm trong bộ nhớ | Cache cục bộ, object tạm, buffer chưa flush | Có thể bỏ nếu tái tạo được; nếu chứa tiến độ công việc thì phải lưu trước |
| Trạng thái nghiệp vụ bền vững | Order, payment, account, transaction | Commit vào hệ thống lưu trữ chuẩn và xác minh kết quả |
| Tiến độ xử lý | Queue offset, cursor, batch checkpoint, sequence number | Lưu checkpoint nhất quán trước khi nhả quyền xử lý |
| Tài nguyên kết nối | Database pool, HTTP client, socket, message broker session | Ngừng tạo kết nối mới, hoàn tất hoặc đóng kết nối hiện tại |
| Quyền sở hữu tạm thời | Distributed lock, lease, leader token | Release hoặc để lease hết hạn theo cơ chế an toàn; ngăn chủ cũ tiếp tục ghi |
| Tài nguyên compute | Process, container, VM, worker thread | Dừng sau khi hoàn tất bước bảo toàn trạng thái |
| Tài nguyên lưu trữ tạm | Ephemeral volume, scratch directory, temporary object | Xóa sau khi xác nhận không còn dữ liệu cần giữ |
| Tài nguyên mạng | IP, route, load balancer target, DNS record | Gỡ hoặc chuyển sang instance mới theo thứ tự traffic |
| Tài nguyên dùng chung | Database, shared volume, queue, cache cluster | Không xóa cùng instance; chỉ giải phóng kết nối hoặc quyền của workload cũ |

Một nguyên tắc quan trọng là **không đồng nhất vòng đời của tiến trình với vòng đời dữ liệu**. Container có thể bị thay thế nhiều lần trong ngày, trong khi dữ liệu nghiệp vụ phải tồn tại nhiều năm. Dữ liệu cần tồn tại nên được lưu trong database, object storage, durable queue hoặc hệ thống trạng thái có chính sách backup phù hợp, thay vì chỉ nằm trong filesystem tạm của container.

## 3. Xác định trạng thái nào phải được lưu

Không phải mọi dữ liệu trong bộ nhớ đều cần checkpoint. Cần xác định trạng thái nào có thể tạo lại, trạng thái nào phải bảo toàn và trạng thái nào phải được xử lý xong trước khi dừng.

Có thể phân thành bốn nhóm:

- **Dữ liệu đã commit:** đã được ghi vào kho dữ liệu bền vững và xác nhận thành công. Shutdown chỉ cần bảo đảm không còn transaction chưa hoàn tất.
- **Dữ liệu đang xử lý:** request hoặc job đã bắt đầu nhưng chưa hoàn tất. Cần hoàn thành, rollback transaction hoặc đưa công việc trở lại hàng đợi.
- **Tiến độ có thể tiếp tục:** cursor, offset, checkpoint hoặc trạng thái workflow. Cần lưu ở vị trí bền vững để instance mới tiếp tục từ điểm an toàn.
- **Dữ liệu có thể tái tạo:** cache, index dẫn xuất hoặc file tạm. Có thể xóa nếu nguồn chuẩn vẫn còn và quá trình tái tạo đã được tính đến.

| Câu hỏi | Ý nghĩa đối với shutdown |
|---|---|
| Dữ liệu đã commit chưa? | Nếu chưa, cần commit hoặc rollback transaction trước khi thoát |
| Công việc có thể chạy lại không? | Nếu có, cần idempotency hoặc cơ chế retry an toàn |
| Tiến độ hiện tại nằm ở đâu? | Nếu chỉ ở memory, cần checkpoint trước khi terminate |
| Có thể tái tạo dữ liệu không? | Nếu có, xác định nguồn chuẩn và chi phí tái tạo |
| Instance mới có hiểu định dạng trạng thái cũ không? | Cần versioning và tương thích khi replacement |
| Có chủ sở hữu khác đang dùng trạng thái này không? | Cần lock, lease hoặc fencing để tránh hai instance cùng ghi |

Một bản checkpoint chỉ có giá trị khi instance mới biết cách đọc và tiếp tục từ đó. Vì vậy, checkpoint cần chứa định danh công việc, vị trí tiến độ, phiên bản schema hoặc định dạng, thời điểm tạo và thông tin cần để xác minh tính toàn vẹn.

## 4. Lưu trạng thái bền vững và checkpoint

Checkpoint là bản ghi trạng thái đủ để tiếp tục một công việc từ một điểm đã xác định. Nó đặc biệt hữu ích với batch job dài, stream processor, worker xử lý queue và tác vụ có thể chạy lâu hơn vòng đời của một instance.

Một checkpoint tốt cần:

- Được ghi vào storage bền vững, không chỉ nằm trong memory hoặc filesystem tạm.
- Có định danh job, partition hoặc task để tránh ghi nhầm tiến độ.
- Có sequence, offset hoặc version để xác định thứ tự.
- Được ghi nguyên tử hoặc có cơ chế phát hiện bản ghi chưa hoàn chỉnh.
- Được commit sau khi các kết quả tương ứng đã được lưu an toàn.
- Có định dạng tương thích với phiên bản workload thay thế.
- Có thể kiểm tra lại khi instance mới tiếp nhận công việc.

Ví dụ, một worker đọc message theo offset. Worker xử lý message số 120, ghi kết quả vào database rồi cập nhật checkpoint. Nếu checkpoint được ghi trước khi kết quả commit, instance mới có thể bắt đầu từ message 121 dù message 120 chưa được lưu, dẫn đến mất công việc. Nếu kết quả đã commit nhưng checkpoint chưa cập nhật, message 120 có thể được xử lý lại. Trường hợp thứ hai thường có thể xử lý bằng idempotency key hoặc transaction kết hợp nếu nền tảng hỗ trợ.

~~~text
An toàn:
1. Nhận message 120.
2. Xử lý và ghi kết quả với idempotency key.
3. Commit transaction hoặc xác nhận kết quả đã bền vững.
4. Cập nhật checkpoint/offset.
5. ACK message theo semantics của broker.

Rủi ro:
1. Nhận message 120.
2. Cập nhật offset thành 120.
3. Tiến trình bị terminate trước khi ghi kết quả.
4. Instance mới bắt đầu từ 121.
5. Công việc của message 120 bị bỏ qua.
~~~

Thứ tự chính xác giữa commit, checkpoint và ACK phụ thuộc broker, database và mô hình xử lý. Nếu có thể, dùng transaction hoặc transactional outbox/inbox để gắn kết việc ghi kết quả với việc đánh dấu message. Nếu không, thiết kế xử lý lặp an toàn và có cơ chế đối soát.

## 5. Transaction, ACK và tính idempotent

Khi workload bị dừng giữa lúc xử lý, hệ thống cần biết công việc đó đã hoàn tất hay phải thử lại. Đây là lý do cần xác định rõ ranh giới transaction và semantics của message acknowledgement.

**ACK sau khi kết quả bền vững:** broker chỉ nhận xác nhận hoàn tất sau khi kết quả đã được commit. Nếu tiến trình chết trước ACK, message có thể được gửi lại; handler cần xử lý lặp an toàn.

**NACK hoặc requeue:** nếu công việc chưa hoàn tất và không thể tiếp tục trong thời gian shutdown, worker có thể trả message về queue hoặc để visibility timeout hết hạn, tùy cơ chế broker.

**Idempotency:** cùng một công việc có thể được thực hiện nhiều lần nhưng chỉ tạo một kết quả nghiệp vụ có hiệu lực. Có thể dùng idempotency key, unique constraint, deduplication record hoặc thao tác upsert có kiểm soát.

Không nên ACK trước khi kết quả được lưu bền vững. Cũng không nên giả định broker bảo đảm exactly-once cho toàn bộ chuỗi gồm message, database và API bên ngoài. Semantics thường phụ thuộc phạm vi transaction mà nền tảng hỗ trợ.

Với công việc gọi dịch vụ thanh toán, worker có thể gửi yêu cầu đến nhà cung cấp rồi bị terminate trước khi nhận response. Khi khởi động lại, worker không nên gửi lại một giao dịch mới mà không kiểm tra trạng thái lần gọi trước. Idempotency key hoặc API truy vấn trạng thái giao dịch giúp tránh charge trùng.

## 6. Quy trình graceful shutdown

Graceful shutdown cho workload là chuỗi thao tác giúp ngừng nhận công việc mới, hoàn tất hoặc lưu tiến độ hiện tại, đóng các tài nguyên đang sử dụng và thoát trong thời gian cho phép.

Một trình tự tổng quát:

1. **Nhận tín hiệu dừng:** runtime hoặc nền tảng gửi yêu cầu terminate, thường qua signal hoặc lifecycle hook.
2. **Chuyển sang trạng thái draining:** đánh dấu instance không còn nhận công việc mới; readiness chuyển về false.
3. **Ngừng admission:** đóng listener hoặc ngừng nhận job mới; cập nhật subscription hoặc consumer state.
4. **Chờ công việc đang chạy:** cho request/job hiện tại hoàn tất trong thời hạn được cấp.
5. **Checkpoint hoặc hoàn tất transaction:** lưu tiến độ và trạng thái cần tiếp tục; rollback phần chưa commit nếu cần.
6. **Giải phóng quyền sở hữu:** ACK/requeue message đúng thời điểm, release lease hoặc lock và ngăn instance cũ tiếp tục ghi.
7. **Flush và đóng dependency:** flush buffer, log, trace; đóng database pool, HTTP client và broker session.
8. **Giải phóng tài nguyên tạm:** xóa file tạm, unmount volume tạm hoặc trả tài nguyên compute/network được quản lý riêng.
9. **Thoát tiến trình:** kết thúc trước deadline; nếu quá hạn, nền tảng có thể buộc terminate.

~~~mermaid
flowchart TD
    A["Nhận yêu cầu shutdown"] --> B["Readiness=false và chuyển sang draining"]
    B --> C["Ngừng nhận request/job mới"]
    C --> D["Chờ công việc đang chạy"]
    D --> E{"Có thể hoàn tất trước deadline?"}
    E -->|Có| F["Commit kết quả và checkpoint"]
    E -->|Không| G["Lưu checkpoint an toàn hoặc requeue"]
    F --> H["ACK/release lease/lock"]
    G --> H
    H --> I["Flush log, trace và buffer"]
    I --> J["Đóng connection và dependency"]
    J --> K["Giải phóng tài nguyên tạm"]
    K --> L["Thoát tiến trình"]
~~~

Không phải workload nào cũng cần mọi bước. Một API stateless có thể không cần checkpoint; một worker queue cần xử lý ACK/requeue; một stream processor cần checkpoint offset và trạng thái operator; một database cần cơ chế shutdown riêng để bảo toàn transaction và storage consistency.

## 7. Ngân sách thời gian shutdown

Nền tảng thường cấp một khoảng thời gian giới hạn để workload dừng có kiểm soát. Nếu tiến trình không thoát trước deadline, nó có thể bị terminate cưỡng bức. Vì vậy, tổng thời gian các bước cần nằm trong shutdown budget.

Có thể phân bổ ngân sách như sau:

| Giai đoạn | Ví dụ thời gian | Mục tiêu |
|---|---:|---|
| Ngừng nhận công việc mới và cập nhật readiness | 2 giây | Hạn chế admission mới |
| Chờ request hoặc job đang chạy | 20 giây | Cho phép hoàn tất công việc trong giới hạn |
| Commit và checkpoint | 8 giây | Lưu trạng thái bền vững |
| Đóng dependency và flush telemetry | 5 giây | Tránh rò rỉ connection và mất log |
| Dự phòng | 5 giây | Hấp thụ biến động và scheduler delay |

Các con số chỉ là ví dụ. Cần đo thời gian thực tế ở tải cao, không dùng thời gian trung bình làm giới hạn duy nhất. Với job dài hơn shutdown budget, nên chia job thành các đơn vị nhỏ, hỗ trợ checkpoint hoặc có cơ chế requeue an toàn.

Cần phân biệt thời gian drain traffic với thời gian tiến trình cleanup. Việc endpoint bị rút khỏi load balancer có thể mất một khoảng thời gian lan truyền; connection hiện tại có thể còn hoạt động. Shutdown budget phải tính đến độ trễ này và thời gian xử lý in-flight work.

Nếu buộc phải terminate, hệ thống cần có hành vi phục hồi khi process chết đột ngột: transaction rollback, lease expiry, message visibility timeout, checkpoint gần nhất và retry idempotent. Graceful shutdown giảm rủi ro nhưng không thay thế khả năng phục hồi khi crash.

## 8. Giải phóng connection, lock và lease

Một instance có thể giữ nhiều tài nguyên được cấp phát từ hệ thống bên ngoài. Chỉ đóng process không phải lúc nào cũng giải phóng chúng ngay lập tức hoặc theo cách đúng nghiệp vụ.

### 8.1. Connection và session

Khi ngừng nhận công việc mới, workload cần hoàn tất hoặc hủy request đang sử dụng connection, sau đó đóng pool và session. Đóng connection quá sớm có thể cắt transaction; đóng quá muộn có thể làm replacement chờ hoặc cạn giới hạn connection của database.

Với HTTP client, cần ngừng tạo request mới, chờ request đang chạy hoặc hủy theo timeout, rồi đóng connection pool. Với WebSocket hoặc stream dài, cần gửi tín hiệu đóng theo giao thức và thông báo client kết nối lại nếu cần.

### 8.2. Distributed lock

Lock giúp một instance độc quyền thao tác trên tài nguyên. Trước khi dừng, instance cần hoàn tất critical section rồi release lock. Nếu process chết trước khi release, lock cần có TTL hoặc lease để tự hết hạn.

Không nên chỉ dựa vào lock TTL nếu instance cũ có thể tiếp tục hoạt động sau khi mất quyền sở hữu. Fencing token hoặc generation number giúp hệ thống từ chối thao tác ghi từ chủ sở hữu cũ sau khi một owner mới được cấp quyền.

### 8.3. Lease và leader ownership

Với leader election hoặc lease-based worker, instance cần ngừng nhận nhiệm vụ khi lease hết hạn hoặc bị thu hồi. Nó phải kiểm tra quyền sở hữu trước thao tác ghi quan trọng. Instance mới chỉ nên tiếp quản sau khi có bằng chứng lease đã chuyển hoặc fencing token mới đã được cấp.

Một quy trình an toàn cần ngăn hai instance cùng nghĩ rằng chúng là leader. Việc chỉ chờ process cũ thoát mà không kiểm tra lease có thể tạo split-brain nếu network partition làm instance cũ mất kết nối với control plane nhưng vẫn truy cập được storage.

## 9. Thứ tự giải phóng tài nguyên theo dependency

Tài nguyên có quan hệ phụ thuộc. Ví dụ, worker cần database để commit checkpoint; service cần network route để drain; container cần volume để flush dữ liệu. Nếu xóa dependency quá sớm, shutdown không thể hoàn tất.

Một thứ tự khái quát:

1. Dừng admission và chuyển workload sang draining.
2. Hoàn tất hoặc checkpoint công việc đang chạy.
3. Commit dữ liệu và lưu trạng thái cần thiết.
4. Release lock, lease, consumer ownership và subscription.
5. Flush log, trace, metric buffer và file cần giữ.
6. Đóng connection đến database, broker, cache và API bên ngoài.
7. Dừng worker thread, child process và scheduler nội bộ.
8. Unmount hoặc xóa storage tạm sau khi xác minh dữ liệu.
9. Gỡ network attachment, route hoặc load balancer target theo lifecycle của nền tảng.
10. Giải phóng compute và ghi nhận trạng thái kết thúc.

Thứ tự cụ thể phụ thuộc workload. Ví dụ, route có thể được gỡ trước khi dừng process để ngăn traffic mới; volume bền vững có thể được detach sau khi filesystem flush và workload đã unmount; IP có thể được giữ lại để gắn sang instance mới thay vì xóa.

Không xóa tài nguyên dùng chung chỉ vì một instance kết thúc. Database, shared queue, shared volume hoặc network gateway có thể còn được instance khác sử dụng. Cleanup phải dựa trên ownership và inventory của resource.

## 10. Lưu trạng thái cho từng loại workload

Các workload khác nhau cần cách bảo toàn trạng thái khác nhau.

| Workload | Trạng thái cần quan tâm | Cách xử lý trước khi dừng |
|---|---|---|
| HTTP API stateless | Request đang xử lý, transaction, session nếu có | Ngừng admission, drain request, commit transaction, chuyển session ra kho dùng chung |
| Queue consumer | Message đang xử lý, ACK state, offset | Ngừng poll, hoàn tất hoặc requeue, ACK sau commit, lưu offset đúng semantics |
| Batch job | Cursor, partition, progress, output file | Ghi checkpoint nguyên tử, flush output, đánh dấu task hoàn tất |
| Stream processor | Offset, window state, watermark, state store | Tạo checkpoint nhất quán giữa input offset và operator state |
| Stateful service | Database state, local volume, replication position | Flush, snapshot/checkpoint theo hệ thống lưu trữ, kiểm tra replication và fencing |
| Scheduled worker | Lịch chạy, task đang sở hữu, lease | Ngừng claim task mới, release lease hoặc chuyển ownership an toàn |
| Cache node | Cache data và membership | Có thể warm lại nếu cache tái tạo được; giữ dữ liệu nếu cache là nguồn trạng thái được thiết kế riêng |

Một số hệ thống giữ trạng thái trên persistent volume. Khi replacement, cần bảo đảm volume được detach khỏi instance cũ trước khi attach vào instance mới nếu storage không hỗ trợ multi-attach an toàn. Với storage hỗ trợ nhiều writer, ứng dụng vẫn cần cơ chế đồng bộ và fencing phù hợp.

## 11. Phối hợp shutdown với replacement rollout

Replacement không chỉ là dừng instance cũ rồi bật instance mới. Hệ thống cần quyết định thời điểm tạo mới, chuyển traffic, bàn giao state và giải phóng tài nguyên.

| Chiến lược | Cách thay thế | Điều cần bảo toàn |
|---|---|---|
| Rolling replacement | Tạo instance mới theo từng nhóm rồi dừng instance cũ | Đủ capacity trong giai đoạn overlap, schema tương thích, không xử lý trùng |
| Blue-green | Khởi chạy môi trường mới, chuyển traffic, sau đó giải phóng môi trường cũ | State dùng chung, session, route và khả năng failback |
| Canary | Cho phiên bản mới nhận một phần traffic hoặc task | Phân tách state/metric theo phiên bản và kiểm soát ghi |
| Recreate | Dừng phiên bản cũ rồi tạo phiên bản mới | Downtime được chấp nhận và trạng thái được lưu trước khi dừng |
| Worker handoff | Worker mới nhận partition/task sau khi worker cũ checkpoint và nhả lease | Offset, lease generation, idempotency và quyền ghi |

Trong rolling replacement, capacity cần đủ để instance mới khởi động trong khi instance cũ vẫn phục vụ hoặc đang draining. Nếu tài nguyên không đủ, nền tảng có thể phải dừng instance cũ trước; điều đó cần được tính vào availability và shutdown budget.

Với worker xử lý queue, không nên để worker mới claim cùng partition trước khi ownership cũ được giải phóng hoặc fencing token mới có hiệu lực. Nếu hai worker cùng xử lý một task, idempotency giúp hạn chế tác động nhưng không thay thế cơ chế ownership.

## 12. Ví dụ Kubernetes: dừng Pod có lưu trạng thái

Trong Kubernetes, khi Pod bị terminate, kubelet thực hiện quy trình kết thúc container. Lifecycle hook như preStop có thể được dùng để yêu cầu ứng dụng chuyển sang draining; sau đó container nhận tín hiệu dừng theo cấu hình runtime. Pod có thời gian termination grace period để kết thúc trước khi bị buộc dừng.

Ví dụ manifest rút gọn:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-worker
spec:
  replicas: 3
  selector:
    matchLabels:
      app: report-worker
  template:
    metadata:
      labels:
        app: report-worker
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: worker
          image: registry.example/report-worker:2.1.0
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain
                port: 8080
          env:
            - name: CHECKPOINT_STORE
              value: "postgres"
~~~

Ứng dụng có thể xử lý endpoint /internal/drain bằng cách ngừng claim task mới, chờ task hiện tại trong thời hạn, commit output và checkpoint, rồi đóng kết nối. Khi nhận tín hiệu terminate, handler tiếp tục hoàn tất cleanup còn lại và thoát.

Một số điểm cần nhớ:

- Readiness và endpoint removal được điều phối bởi nhiều thành phần; propagation không phải lúc nào cũng tức thời.
- preStop hook tiêu thụ thời gian trong termination grace period.
- Ứng dụng phải xử lý signal đúng cách; nếu process chính không nhận hoặc không chuyển tiếp signal cho child process, cleanup có thể không chạy.
- Nếu worker không thể hoàn tất task trước deadline, cần checkpoint hoặc để task được retry theo semantics của queue.
- Persistent volume không nên bị xóa cùng Pod nếu dữ liệu cần tồn tại qua replacement.
- Cần kiểm tra hành vi thực tế của storage class, controller và runtime trong cluster đang dùng.

Ví dụ chỉ minh họa cách phối hợp lifecycle. Endpoint drain, cách checkpoint và cơ chế queue phải được triển khai trong ứng dụng.

## 13. Ví dụ: thay thế worker xử lý báo cáo

Một hệ thống có ba worker đọc task từ queue để tạo báo cáo hàng ngày. Mỗi task xử lý nhiều phân đoạn dữ liệu và có thể mất vài phút.

Khi cần triển khai phiên bản 2.1.0:

1. Orchestrator tạo worker mới và xác minh cấu hình, kết nối storage và queue.
2. Worker cũ chuyển sang draining và ngừng claim task mới.
3. Worker cũ hoàn tất phân đoạn hiện tại nếu còn đủ thời gian; nếu không, nó ghi checkpoint gồm task ID, partition và cursor đã commit.
4. Kết quả đầu ra được ghi vào object storage bằng key có version hoặc idempotency key.
5. Worker cập nhật checkpoint sau khi output đã bền vững rồi ACK task hoặc release lease theo semantics của queue.
6. Worker mới claim task chưa hoàn tất hoặc tiếp tục từ checkpoint đã xác minh.
7. Hệ thống kiểm tra không có task bị bỏ sót, output trùng hoặc hai worker cùng sở hữu một partition.
8. Sau khi xác nhận worker cũ không còn giữ lease, connection hoặc file tạm, nền tảng giải phóng compute cũ.

Nếu worker cũ chết trước khi checkpoint, queue có thể gửi lại task. Handler cần idempotent để lần xử lý lại không tạo báo cáo trùng hoặc ghi đè kết quả đã hoàn tất. Nếu checkpoint được ghi trước output, task có thể bị bỏ qua; vì vậy output và checkpoint cần có thứ tự commit rõ ràng.

## 14. Xử lý khi shutdown không hoàn tất

Graceful shutdown có thể thất bại do task quá dài, dependency mất kết nối, storage chậm, lock không release được hoặc tiến trình bị kill trước khi cleanup hoàn tất.

Cần chuẩn bị các cơ chế phục hồi:

- **Deadline:** mọi bước chờ có giới hạn, không để shutdown treo vô hạn.
- **Checkpoint gần nhất:** workload có thể tiếp tục từ điểm đã lưu khi process bị dừng cưỡng bức.
- **Lease expiry:** lock/ownership tạm thời có TTL để không bị giữ vĩnh viễn.
- **Fencing token:** ngăn instance cũ tiếp tục ghi sau khi instance mới đã tiếp quản.
- **Idempotency:** cho phép retry các công việc có thể được thực hiện lặp.
- **Reconciliation:** controller đối chiếu tài nguyên thực tế với trạng thái mong muốn và tiếp tục cleanup.
- **Orphan detection:** tìm connection, volume, IP, route hoặc tài nguyên không còn owner hợp lệ.
- **Audit:** lưu bước cuối thành công và nguyên nhân cleanup thất bại.

Nếu shutdown hết thời gian, không nên giả định mọi tài nguyên đã được giải phóng. Hệ thống cần kiểm tra trạng thái thực tế và thực hiện cleanup bổ sung theo ownership. Với dữ liệu không chắc đã commit, cần đối soát trước khi replay hoặc đánh dấu task hoàn tất.

## 15. Quan sát quá trình lưu trạng thái và giải phóng tài nguyên

Các chỉ số giúp biết shutdown có hoàn tất an toàn hay không:

| Tín hiệu | Điều cần quan sát | Cảnh báo có thể chỉ ra |
|---|---|---|
| Shutdown duration | Thời gian từ signal đến process exit | Shutdown vượt grace period |
| In-flight work | Request hoặc task còn đang chạy | Admission chưa dừng hoặc task quá dài |
| Checkpoint age | Thời điểm checkpoint gần nhất | Có nguy cơ mất nhiều tiến độ khi crash |
| Queue unacked/in-flight | Message chưa ACK hoặc đang được xử lý | Requeue chậm hoặc worker không nhả task |
| Lease/lock age | Thời gian resource ownership còn giữ | Lock bị kẹt hoặc owner cũ chưa release |
| Open connections | Connection còn mở khi process kết thúc | Pool hoặc session không đóng đúng |
| Forced termination count | Số lần bị kill sau deadline | Grace period quá ngắn hoặc cleanup lỗi |
| Orphaned resources | Resource không còn gắn với workload | Cleanup thiếu bước hoặc controller lỗi |
| Replacement readiness | Thời gian instance mới đạt Ready | State restore hoặc startup quá chậm |

Log nên có workload ID, deployment ID, task ID, checkpoint version và shutdown phase để truy vết. Không ghi payload nhạy cảm hoặc secret trong checkpoint log.

Một dashboard có thể hiển thị số instance đang active, draining, terminated; số task đã hoàn tất, requeue hoặc checkpoint; số lease còn giữ; và tài nguyên chưa được giải phóng. Điều này giúp phân biệt lỗi shutdown với lỗi replacement hoặc lỗi dependency.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ gửi SIGTERM rồi giả định đã lưu trạng thái | Memory và tiến độ chưa commit có thể mất | Có shutdown handler và checkpoint rõ ràng |
| ACK message trước khi lưu kết quả | Công việc có thể biến mất nếu process chết | Commit output trước ACK |
| Lưu checkpoint trước khi output bền vững | Instance mới bỏ qua phần việc chưa hoàn tất | Đồng bộ thứ tự commit hoặc dùng transaction |
| Dùng filesystem tạm cho dữ liệu cần giữ | Dữ liệu mất khi container hoặc VM bị xóa | Dùng durable storage |
| Không release lease/lock | Instance mới không thể tiếp quản hoặc hai instance cùng ghi | Lease TTL, release và fencing token |
| Xóa volume trước khi flush/unmount | Mất hoặc hỏng dữ liệu | Đóng ứng dụng, flush, unmount rồi mới detach/delete |
| Dừng instance cũ trước khi instance mới Ready | Giảm capacity hoặc gián đoạn dịch vụ | Điều phối readiness, surge và replacement |
| Đóng database connection khi transaction còn chạy | Transaction thất bại hoặc trạng thái không rõ | Chờ commit/rollback trước khi đóng pool |
| Không giới hạn shutdown time | Workload treo và replacement bị chậm | Deadline và checkpoint/requeue |
| Không kiểm tra tài nguyên mồ côi | Tăng chi phí và rủi ro truy cập | Inventory và reconciliation |
| Cho worker mới nhận cùng task quá sớm | Xử lý trùng hoặc split-brain | Handoff lease và fencing trước khi claim |
| Giả định mọi workload đều stateless | Mất state hoặc khó phục hồi | Phân loại state theo từng loại workload |

## 17. Checklist trước khi thay thế workload

### Trạng thái và dữ liệu

- [ ] Đã xác định trạng thái tạm, trạng thái bền vững và tiến độ cần checkpoint.
- [ ] Kết quả nghiệp vụ đã commit trước khi ACK hoặc đánh dấu task hoàn tất.
- [ ] Checkpoint có version, sequence và định danh công việc.
- [ ] Instance mới có thể đọc định dạng checkpoint hiện tại.
- [ ] Có idempotency hoặc deduplication cho công việc có thể retry.
- [ ] Backup hoặc snapshot có sẵn khi thay đổi ảnh hưởng dữ liệu bền vững.

### Shutdown và handoff

- [ ] Workload có handler cho tín hiệu shutdown hoặc lifecycle hook.
- [ ] Readiness chuyển false và admission mới được dừng.
- [ ] Request/job đang chạy có chính sách complete, cancel hoặc requeue.
- [ ] Lease, lock, leader ownership và consumer subscription được xử lý.
- [ ] Shutdown budget đủ cho drain, checkpoint và close dependency.
- [ ] Có hành vi an toàn khi process bị terminate cưỡng bức.

### Resource release

- [ ] Transaction và buffer đã flush hoặc rollback.
- [ ] Connection pool, broker session và client được đóng.
- [ ] File tạm và volume được xử lý đúng retention.
- [ ] Network route, load balancer target và IP được chuyển hoặc gỡ đúng lúc.
- [ ] Tài nguyên dùng chung không bị xóa nhầm.
- [ ] Inventory được đối chiếu để phát hiện tài nguyên mồ côi.

### Replacement và xác minh

- [ ] Instance mới đạt readiness trước khi giải phóng capacity cũ nếu chiến lược yêu cầu.
- [ ] Ownership hoặc fencing token đã chuyển an toàn.
- [ ] Không có task bị bỏ sót hoặc hai worker cùng xử lý ngoài ý muốn.
- [ ] Checkpoint có thể đọc lại và tiến độ tiếp tục đúng.
- [ ] Shutdown duration, forced termination và orphan metrics nằm trong ngưỡng.
- [ ] Kết quả cleanup và replacement được ghi vào deployment record.

## 18. Kết luận

Giải phóng tài nguyên an toàn đòi hỏi workload ngừng nhận công việc mới, hoàn tất hoặc checkpoint công việc đang chạy, commit dữ liệu, nhả quyền sở hữu và đóng dependency trước khi compute hoặc storage tạm bị thu hồi. Trạng thái cần tồn tại qua replacement phải được lưu ở nơi bền vững với định dạng có version, thứ tự commit rõ ràng và cơ chế xử lý retry.

Khi shutdown được phối hợp với readiness, traffic draining, queue semantics, lease, checkpoint và replacement strategy, instance mới có thể tiếp tục công việc mà không làm mất dữ liệu hoặc tạo xử lý trùng. Việc xác minh tài nguyên đã được giải phóng và trạng thái đã được bảo toàn giúp quy trình triển khai hoàn tất đáng tin cậy hơn.
