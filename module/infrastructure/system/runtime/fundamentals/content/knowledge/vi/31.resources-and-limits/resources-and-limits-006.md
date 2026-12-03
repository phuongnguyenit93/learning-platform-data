# Nhóm tài nguyên dùng lại và giới hạn số tài nguyên hoạt động

Một chương trình thường phải sử dụng những tài nguyên có chi phí tạo, khởi tạo hoặc hủy đáng kể: kết nối database, socket, thread, worker, buffer, session, handle, GPU context hoặc đối tượng giữ trạng thái bên ngoài. Nếu mỗi lần cần dùng đều tạo mới rồi hủy ngay, hệ thống có thể tốn CPU, bộ nhớ, thời gian thiết lập và tài nguyên kernel. Nếu tạo quá nhiều rồi giữ lại vô hạn, hệ thống có thể cạn tài nguyên hoặc làm dịch vụ phía sau quá tải.

**Resource pool** là cơ chế quản lý một nhóm tài nguyên có thể được tái sử dụng. Thành phần cần tài nguyên sẽ mượn một phần tử từ pool, sử dụng theo contract rồi trả lại để caller khác dùng. Pool thường có giới hạn số lượng tài nguyên được tạo, số tài nguyên đang được mượn, số phần tử idle và số caller đang chờ.

Pool cần được phân biệt với **concurrency limit** và **quota**. Pool quản lý vòng đời và tái sử dụng instance tài nguyên; concurrency limit giới hạn số operation đồng thời; quota giới hạn mức tiêu thụ của một principal, tenant hoặc workload. Các cơ chế có thể kết hợp nhưng không thay thế nhau.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc một language cụ thể. Các nguyên tắc áp dụng cho process, service, worker, hệ điều hành, database client, network stack, thiết bị và hệ thống phân tán; cách triển khai cụ thể phụ thuộc OS, runtime và loại tài nguyên.

## 1. Tài nguyên nào phù hợp để đưa vào pool?

Một tài nguyên phù hợp với pooling thường có một hoặc nhiều đặc điểm:

- Tạo mới hoặc khởi tạo tốn thời gian.
- Có giới hạn số lượng từ OS hoặc dịch vụ bên ngoài.
- Có thể reset về trạng thái sạch sau mỗi lần sử dụng.
- Có thể được nhiều caller sử dụng lần lượt.
- Chi phí giữ idle thấp hơn chi phí tạo mới liên tục.
- Có thể kiểm tra tình trạng hợp lệ trước khi cấp lại.

Ví dụ:

| Tài nguyên | Lý do pooling | Điều cần chú ý |
| --- | --- | --- |
| Database connection | Handshake, authentication và session setup tốn chi phí | Reset transaction/session, loại connection hỏng |
| HTTP/TCP connection | Giảm handshake và connection churn | Idle timeout, stale connection, protocol state |
| Worker thread | Tránh tạo/hủy thread liên tục | Giới hạn queue, shutdown và task isolation |
| Buffer | Giảm allocation và garbage collection | Kích thước, ownership, dữ liệu cũ còn sót |
| GPU context/resource | Khởi tạo và cấp phát có thể đắt | Device limits, synchronization và ownership |
| File handle/session | Có thể tốn chi phí mở hoặc xác thực | Quyền truy cập, trạng thái và lifetime |
| Object có cấu trúc lớn | Tái sử dụng allocation và cấu trúc đã khởi tạo | Reset đầy đủ và không rò rỉ state |

Không phải mọi object đều cần pool. Nếu tạo object rẻ, vòng đời ngắn và allocator/runtime quản lý hiệu quả, pool có thể thêm lock, bookkeeping và retention mà không đem lại lợi ích. Chỉ pooling khi chi phí đo được hoặc giới hạn tài nguyên chứng minh nhu cầu.

## 2. Pool, concurrency limit và quota khác nhau

Ba cơ chế thường được dùng cùng nhau:

- **Pool:** quản lý các instance tài nguyên có thể mượn và trả lại.
- **Concurrency limit:** giới hạn số operation đang thực hiện đồng thời.
- **Quota:** giới hạn lượng tài nguyên hoặc công việc một principal được sử dụng trong một phạm vi và thời gian xác định.

Ví dụ một service có pool 40 database connections. Pool cho phép tối đa 40 connection được tạo; một semaphore riêng có thể giới hạn 20 query đang chạy đồng thời; quota tenant có thể giới hạn tenant A chỉ được chiếm tối đa 5 slot cùng lúc.

~~~mermaid
flowchart TD
    R["Request đến"]
    Q["Tenant quota"]
    C["Concurrency limit"]
    P["Resource pool"]
    U["Acquire resource"]
    R --> Q --> C --> P --> U
    P --> W["Wait / reject nếu hết slot"]
~~~

Pool max không nhất thiết bằng concurrency max. Một pool có thể giữ 40 connection nhưng chỉ cho 20 operation chạy cùng lúc; 20 connection còn lại có thể idle hoặc dành cho loại operation khác. Ngược lại, semaphore 20 chỉ giới hạn operation; nó không tạo hay tái sử dụng connection.

## 3. Những trạng thái của tài nguyên trong pool

Một pool thường quản lý nhiều trạng thái:

- **Creating:** đang khởi tạo tài nguyên mới.
- **Idle/available:** hợp lệ và chưa được caller mượn.
- **In-use/leased:** đang được caller sử dụng.
- **Returning/resetting:** caller đã trả nhưng pool đang kiểm tra hoặc reset.
- **Invalid/broken:** không còn đủ điều kiện tái sử dụng.
- **Closing/destroying:** đang giải phóng.
- **Pending acquisition:** caller đang chờ một tài nguyên.

~~~mermaid
stateDiagram-v2
    [*] --> Creating
    Creating --> Idle: Khởi tạo thành công
    Creating --> Closing: Khởi tạo thất bại
    Idle --> InUse: Acquire
    InUse --> Returning: Release
    Returning --> Idle: Reset và validate thành công
    Returning --> Closing: Không hợp lệ
    Idle --> Closing: Evict / shutdown
    Closing --> [*]
~~~

Các trạng thái giúp phân biệt tài nguyên đang được dùng, có thể cấp ngay, đang tạo hay đang bị loại bỏ. Nếu chỉ có một counter “pool size”, khó xác định pool đang bận, đang thiếu tài nguyên hay đang giữ quá nhiều phần tử idle.

## 4. Vòng đời acquire–use–reset–release

Một lần sử dụng tài nguyên thường có bốn bước:

1. **Acquire:** xin mượn tài nguyên từ pool. Có thể nhận ngay, phải chờ hoặc bị từ chối.
2. **Use:** sử dụng tài nguyên trong phạm vi quyền và lifetime được cấp.
3. **Reset/validate:** xóa trạng thái riêng của caller, kiểm tra tài nguyên còn hợp lệ.
4. **Release:** trả tài nguyên về pool hoặc loại bỏ nếu không thể tái sử dụng.

~~~mermaid
flowchart LR
    A["Acquire"] --> U["Use"]
    U --> R["Reset / validate"]
    R --> P["Return to pool"]
    R --> X["Destroy if invalid"]
    P --> A
~~~

Caller cần trả tài nguyên trên mọi đường đi: thành công, lỗi, timeout hoặc cancellation. Nếu chỉ release ở nhánh thành công, lỗi giữa chừng có thể làm pool cạn dần.

Một API lease/handle có cơ chế tự động release khi scope kết thúc có thể giảm rủi ro, nhưng vẫn phải hiểu semantics nếu operation bất đồng bộ hoặc ownership được chuyển sang task khác.

## 5. Lease và quyền sử dụng tài nguyên

Khi acquire thành công, caller thường nhận một **lease** hoặc handle biểu thị quyền sử dụng tài nguyên trong một khoảng thời gian.

Lease không nhất thiết chuyển quyền sở hữu vật lý của tài nguyên. Pool vẫn quản lý instance và caller chỉ được sử dụng theo contract.

Hợp đồng lease nên quy định:

- Caller có được giữ tài nguyên bao lâu?
- Có thể sử dụng đồng thời từ nhiều thread không?
- Có thể chuyển lease sang task/thread khác không?
- Ai chịu trách nhiệm release?
- Lease hết hạn có bị thu hồi không?
- Tài nguyên có được dùng sau release không?
- API có phát hiện double release hoặc use-after-release không?

Sau release, caller không còn quyền dùng resource. Nếu giữ reference rồi tiếp tục truy cập trong khi pool đã cấp cùng instance cho caller khác, dữ liệu có thể bị trộn lẫn hoặc hỏng.

## 6. Reset tài nguyên trước khi tái sử dụng

Tài nguyên trả về pool có thể mang state của lần dùng trước. Reset nhằm đưa nó về trạng thái an toàn cho caller kế tiếp.

Ví dụ:

- Database connection: kết thúc/rollback transaction, xóa session state tạm, reset isolation/config nếu contract yêu cầu.
- HTTP connection: hoàn tất response body, xử lý protocol state và xác nhận connection còn dùng được.
- Buffer: đặt lại position/length và xóa dữ liệu nhạy cảm nếu cần.
- Worker: xóa request context, cancellation token và thread-local state thuộc task trước.
- Object pool: reset field mutable, reference và resource handle.

Reset không phải lúc nào cũng rẻ. Nếu reset quá phức tạp hoặc không thể bảo đảm đầy đủ, hủy và tạo mới có thể an toàn hơn.

Đặc biệt, dữ liệu nhạy cảm như token, credential, request payload hoặc tenant state không được để lại trong resource cấp cho caller tiếp theo.

## 7. Validate và loại bỏ tài nguyên stale

Một resource idle có thể không còn hợp lệ khi được mượn lại:

- Database server đã đóng connection.
- Proxy/firewall đã hết idle timeout.
- File handle bị đóng hoặc object bên dưới đã bị thay thế.
- Device context mất do reset thiết bị.
- Worker thread đã dừng hoặc runtime đang shutdown.
- Credential hoặc certificate đã hết hạn.

Pool có thể kiểm tra khi trả, khi acquire hoặc định kỳ. Kiểm tra trước mỗi lần sử dụng tăng độ tin cậy nhưng cũng tăng latency và traffic phụ. Kiểm tra quá thưa có thể khiến caller nhận stale resource.

Một chiến lược thường dùng là kiểm tra nhẹ khi release, kiểm tra tuổi/idle timeout, và xử lý lỗi nếu stale resource vẫn lọt qua. Khi operation thất bại vì resource hỏng, pool phải loại resource đó và quyết định retry có an toàn hay không.

## 8. Giới hạn min, max và số lượng idle

Pool thường có các giới hạn:

- **Minimum size:** số tài nguyên duy trì hoặc khởi tạo sẵn.
- **Maximum size:** số instance tối đa pool được phép tạo.
- **Minimum idle:** mục tiêu giữ ít nhất một số resource sẵn sàng.
- **Maximum idle:** giới hạn số resource rảnh được giữ lại.
- **Maximum lifetime:** tuổi tối đa của resource.
- **Idle timeout:** thời gian không sử dụng trước khi evict.
- **Acquire timeout:** thời gian caller được phép chờ resource.

Các giới hạn này có ý nghĩa khác nhau. Min size có thể làm tăng chi phí idle nhưng giảm latency lúc burst. Max size bảo vệ backend và process. Max idle/idle timeout giúp thu hồi tài nguyên khi tải giảm.

Một pool không nhất thiết phải duy trì min size liên tục. Có implementation tạo theo nhu cầu (lazy) và chỉ warm up một phần khi khởi động.

## 9. Vì sao phải giới hạn tài nguyên hoạt động?

Nếu tài nguyên được tạo không giới hạn, một burst có thể tạo ra quá nhiều connection, thread, buffer hoặc request in-flight. Hậu quả có thể gồm:

- Hết file descriptor/handle hoặc socket.
- Hết memory hoặc native memory.
- Database chạm session limit.
- Thread quá nhiều gây context switching và stack memory.
- Queue tăng không giới hạn và latency phình to.
- CPU bị bão hòa bởi handshake, allocation hoặc scheduling.
- Remote service bị quá tải.
- Hệ thống không còn headroom cho health check, admin hoặc recovery.

Giới hạn hoạt động tạo một rào chắn để giữ hệ thống trong vùng có thể xử lý. Khi hết slot, hệ thống cần chờ có giới hạn, từ chối hoặc giảm tải thay vì âm thầm tạo thêm tài nguyên.

## 10. Resource pool exhaustion

Pool exhaustion xảy ra khi không còn resource khả dụng và mọi slot đã được tạo hoặc đang được giữ bởi caller khác.

Nguyên nhân thường gặp:

- Pool max quá thấp so với concurrency hợp lệ.
- Caller giữ resource quá lâu.
- Resource không được release trên một error path.
- Operation bị treo hoặc chờ downstream vô hạn.
- Transaction hoặc session không được đóng.
- Một số caller giữ resource trong khi làm công việc không cần resource.
- Pool chứa nhiều resource stale/broken chưa bị loại.
- Tải tăng đột biến hoặc backend xử lý chậm.

Pool exhaustion thường biểu hiện thành acquire wait tăng, acquire timeout, queue depth tăng và throughput giảm. Tăng max pool có thể che triệu chứng nhưng cũng có thể làm backend quá tải hơn. Cần tìm lý do resource bị giữ lâu hoặc không được trả.

## 11. Bounded wait queue và acquire timeout

Khi pool hết resource, caller có thể chờ trong hàng đợi. Queue nên có giới hạn cả về số lượng lẫn thời gian chờ.

Nếu queue không giới hạn, hệ thống có thể nhận nhiều request hơn khả năng xử lý, giữ memory cho request đang chờ và làm latency tăng tới mức không còn hữu ích.

Các policy phổ biến:

- Chờ tối đa một thời gian.
- Queue tối đa N caller.
- Reject ngay nếu pool đã bão hòa.
- Ưu tiên caller theo class hoặc deadline.
- Cancel waiter khi request hết deadline.
- Giới hạn số waiter theo tenant.

Acquire timeout cần nằm trong deadline tổng của request. Nếu request còn 100 ms nhưng pool acquisition có timeout 5 giây, hệ thống sẽ giữ công việc vô ích sau khi caller không còn cần kết quả.

## 12. Backpressure thay vì tạo thêm tài nguyên vô hạn

**Backpressure** là cách truyền tín hiệu ngược về producer khi consumer hoặc tài nguyên phía sau không thể nhận thêm công việc với tốc độ hiện tại.

Khi pool đầy, hệ thống có thể:

- Làm producer chờ trong giới hạn.
- Giảm tốc độ nhận request.
- Từ chối sớm với lỗi quá tải.
- Giảm concurrency ở upstream.
- Gộp hoặc bỏ công việc không thiết yếu theo policy.
- Đưa công việc vào durable queue nếu semantics cho phép.

~~~mermaid
flowchart TD
    P["Producer / incoming requests"]
    A["Admission control"]
    Q["Bounded wait queue"]
    R["Resource pool"]
    W["Workers / downstream"]
    P --> A --> Q --> R --> W
    R -->|"Hết capacity"| B["Backpressure / reject / shed"]
    B --> P
~~~

Backpressure giúp tải không lan thành memory pressure, thread exhaustion hoặc cascade failure. Nó phải được truyền xuyên các tầng; chỉ giới hạn pool ở một service nhưng upstream vẫn retry liên tục có thể tạo overload ở nơi khác.

## 13. Sizing pool theo workload

Pool size không nên chọn chỉ dựa trên số CPU hoặc một con số mặc định. Cần xem:

- Thời gian một caller giữ resource.
- Số caller đồng thời thực sự cần resource.
- Throughput mục tiêu.
- Khả năng xử lý của resource owner/backend.
- Chi phí mỗi resource ở client và server.
- Số instance của ứng dụng.
- Burst, retry và failover.
- Tài nguyên dành cho admin/monitoring.
- Thời gian chờ và tail latency chấp nhận được.

Một ước lượng theo Little's Law:

\[
L = \lambda W
\]

Trong đó \(L\) là số operation trung bình đang giữ resource, \(\lambda\) là throughput và \(W\) là thời gian giữ resource trung bình. Ví dụ, nếu một service cần hoàn tất 100 operation mỗi giây và mỗi operation giữ connection trung bình 0,2 giây, số connection in-use trung bình xấp xỉ 20. Peak concurrency và tail latency có thể cao hơn đáng kể, vì vậy đây chỉ là điểm bắt đầu để đo và kiểm thử.

Không nên đặt pool max đúng bằng giá trị trung bình. Cần headroom phù hợp với burst nhưng vẫn nằm trong capacity backend.

## 14. Tính tổng pool trên toàn fleet

Pool max thường được cấu hình theo process hoặc instance, nhưng backend phải chịu tổng số connection từ tất cả instance.

~~~text
fleet_max_connections =
    instance_count * pool_max_per_instance
~~~

Ví dụ: 15 instance, mỗi instance pool max 30, tạo khả năng có 450 connection. Nếu rolling deployment tạm thời chạy thêm 5 instance, tổng có thể lên 600. Con số này chưa tính migration, monitoring, admin, batch job hoặc client khác.

Khi scale out, pool tổng cũng tăng. Khi failover, connection có thể dồn sang backend còn sống. Vì vậy, sizing cần tính peak replica, deployment surge và failure scenario, không chỉ steady state.

Có thể dùng global quota hoặc admission control phân phối capacity giữa instance/tenant nếu backend có giới hạn tổng.

## 15. Per-tenant và per-workload isolation

Một pool chung có thể giúp tận dụng tài nguyên, nhưng một tenant hoặc workload có thể chiếm hết slot và làm các caller khác bị starvation.

Các cách kiểm soát:

- Quota theo tenant/user.
- Giới hạn concurrency theo request class.
- Reserved capacity cho tác vụ quan trọng.
- Weighted fair queue.
- Pool riêng cho workload có profile khác nhau.
- Bulkhead tách nhóm downstream hoặc chức năng.
- Rate limit ở ingress trước khi request chiếm resource.

Pool riêng tăng isolation nhưng có thể làm tài nguyên idle bị phân mảnh. Pool chung tăng utilization nhưng cần scheduler/fairness policy. Chọn theo mức độ cần cô lập và khả năng chia sẻ an toàn.

## 16. Fairness, starvation và priority inversion

Khi nhiều caller tranh tài nguyên, thứ tự cấp resource ảnh hưởng tới tính công bằng.

- **FIFO:** cấp theo thứ tự vào hàng đợi, đơn giản nhưng caller chậm có thể giữ các caller sau.
- **Priority queue:** caller ưu tiên cao được phục vụ trước, nhưng caller ưu tiên thấp có thể starvation.
- **Weighted fairness:** chia capacity theo trọng số hoặc quota.
- **Per-tenant scheduling:** ngăn một tenant chiếm toàn bộ queue.
- **Deadline-aware:** ưu tiên operation có deadline phù hợp.

Priority inversion có thể xảy ra khi công việc ưu tiên cao cần tài nguyên đang bị caller ưu tiên thấp giữ. Cách giải quyết phụ thuộc resource và scheduler; đôi khi cần giới hạn thời gian lease, ưu tiên release hoặc tách pool.

Không có policy công bằng duy nhất. Cần xác định fairness theo caller, tenant, request class hay deadline.

## 17. Pool riêng, pool chung và bulkhead

**Shared pool** gom caller vào một nhóm tài nguyên. Nó dễ tận dụng capacity nhưng lỗi hoặc workload của một nhóm có thể ảnh hưởng tất cả.

**Dedicated pool** dành riêng resource cho một chức năng hoặc downstream. Nó tăng isolation nhưng dễ lãng phí idle capacity và tăng tổng resource count.

**Bulkhead** chia hệ thống thành các vùng độc lập để một vùng quá tải không làm sụp các vùng khác. Pool riêng là một cách triển khai bulkhead; semaphore, queue riêng hoặc worker limit cũng có thể làm vai trò tương tự.

Ví dụ, một service có thể dùng pool riêng cho truy vấn đọc và ghi, hoặc tách connection tới database chính và database báo cáo. Nếu database báo cáo chậm, pool riêng giúp hạn chế việc nó chiếm toàn bộ connection dành cho giao dịch chính.

## 18. Pooling có thể tạo lock contention

Pool thường cần đồng bộ để quản lý danh sách idle, active count, waiter queue và resource creation. Nếu mọi acquire/release phải lấy cùng một lock, pool có thể trở thành bottleneck khi throughput cao.

Một số cách giảm contention:

- Dùng queue hoặc data structure phù hợp với concurrency.
- Batch acquire/release nếu semantics cho phép.
- Giảm công việc trong critical section.
- Tạo resource ngoài lock rồi publish kết quả có kiểm soát.
- Dùng pool theo shard/thread khi có lợi.
- Tránh validation hoặc network call khi đang giữ pool lock.
- Đo wait time của chính pool lock.

Sharded/thread-local pool có thể giảm contention nhưng làm phân mảnh capacity: một shard có resource idle trong khi shard khác hết resource. Cần cân bằng giữa locality và khả năng chia sẻ.

## 19. Object pool không phải lúc nào cũng tối ưu

Object pool có thể hữu ích với object khởi tạo đắt hoặc gắn tài nguyên native. Nhưng với object nhỏ, tạo/hủy nhanh, garbage collector hoặc allocator hiện đại có thể xử lý tốt hơn.

Object pool có thể làm:

- Giữ object sống lâu hơn, tăng retained memory.
- Tạo lock hoặc bookkeeping.
- Phức tạp hóa reset state.
- Giữ reference không cần thiết.
- Làm tăng nguy cơ use-after-release hoặc aliasing.
- Che giấu allocation hotspot thật sự.

Trước khi xây object pool, hãy đo allocation rate, GC pressure, CPU và retained heap. Có thể tối ưu bằng buffer reuse, batching hoặc giảm allocation ở nguồn thay vì pool mọi object.

## 20. Resource leak và lease bị giữ quá lâu

Resource leak xảy ra khi tài nguyên không được trả hoặc giải phóng đúng lúc. Với pool, leak thường làm số resource in-use tăng dần và số slot khả dụng giảm.

Nguyên nhân:

- Exception hoặc cancellation bỏ qua release.
- Callback bất đồng bộ không hoàn tất.
- Caller lưu lease vào object sống lâu.
- Transaction không commit/rollback.
- Một code path giữ connection trong khi chờ thao tác không liên quan.
- Ownership chuyển giữa thread/task không rõ.
- Double release hoặc release sai resource làm pool state hỏng.

Các biện pháp:

- Dùng scope/finally/cleanup pattern phù hợp với runtime.
- Theo dõi lease age và caller identity.
- Cảnh báo resource giữ lâu hơn threshold.
- Ghi stack/operation metadata khi acquire ở chế độ chẩn đoán.
- Có timeout hoặc cancellation nếu contract cho phép.
- Không giữ resource trong lúc xử lý CPU hoặc chờ user input.

Leak detector có thể có overhead và cần giới hạn dữ liệu nhạy cảm trong stack/context logs.

## 21. Idle resource và eviction

Giữ resource idle giúp đáp ứng request nhanh, nhưng cũng chiếm memory, file descriptor, session hoặc quota backend.

Pool có thể evict idle resource theo:

- Idle timeout.
- Maximum idle count.
- Maximum lifetime.
- Backend health.
- Credential/certificate expiry.
- Shutdown hoặc configuration reload.
- Resource pressure trên host.

Eviction quá thường xuyên làm tăng churn và handshake. Eviction quá ít giữ nhiều tài nguyên không cần thiết và có thể tạo stale connection. Nên đo idle utilization, create/destroy rate và acquire latency để điều chỉnh.

Một số pool dùng minimum idle để giữ capacity warm. Điều này cần cân đối với số instance và tổng capacity của backend.

## 22. Pool warm-up và cold start

Khi service khởi động, pool rỗng có thể làm request đầu tiên chờ tạo connection/thread/buffer. **Warm-up** tạo sẵn một phần resource để giảm cold-start latency.

Đánh đổi:

- Khởi tạo quá nhiều cùng lúc tạo connection storm.
- Warm-up đồng bộ có thể kéo dài readiness/startup.
- Nếu tất cả instance restart cùng lúc, backend nhận burst lớn.
- Resource tạo sẵn có thể không được sử dụng.
- Warm-up thất bại cần policy retry hoặc readiness fail.

Có thể warm-up theo batch, jitter giữa instance và chỉ tạo min idle cần thiết. Readiness nên phản ánh pool đã sẵn sàng ở mức yêu cầu, không nhất thiết phải đợi max pool được tạo đầy đủ.

## 23. Resource creation failure và circuit breaker

Nếu backend không sẵn sàng, pool có thể liên tục thử tạo resource mới, gây thêm tải và log noise.

Một policy tốt có thể gồm:

- Giới hạn số lần tạo đồng thời.
- Exponential backoff và jitter.
- Giới hạn thời gian connect/initialize.
- Circuit breaker khi backend lỗi liên tục.
- Giữ một số resource hợp lệ nếu còn.
- Fail fast khi đã biết backend không sẵn sàng.
- Phân biệt lỗi tạm thời với lỗi cấu hình/credential.

Không nên retry vô hạn ngay lập tức. Khi backend phục hồi, pool cần mở lại từ từ để tránh thundering herd.

## 24. Shutdown và drain pool

Khi service shutdown hoặc reload cấu hình, pool cần ngừng cấp resource mới và xử lý lease đang hoạt động.

Một trình tự thường gặp:

1. Đánh dấu pool không nhận acquire mới.
2. Từ chối hoặc cancel waiter theo policy.
3. Chờ lease đang hoạt động hoàn tất trong deadline.
4. Đóng resource idle.
5. Khi deadline hết, áp dụng policy cho lease còn lại.
6. Giải phóng worker/timer/monitor liên quan.
7. Ghi metric và log số resource đã drain hoặc force-close.

Không đóng resource ngay khi caller vẫn đang sử dụng. Ngược lại, không chờ vô hạn nếu một lease bị leak hoặc operation treo; shutdown cần deadline và policy force-close rõ ràng.

## 25. Metrics để vận hành pool

Một pool cần quan sát ít nhất:

| Metric | Ý nghĩa |
| --- | --- |
| Total resources | Tổng số resource do pool quản lý |
| Active/in-use | Số resource đang được lease |
| Idle/available | Số resource có thể cấp ngay |
| Creating/destroying | Số resource đang khởi tạo hoặc giải phóng |
| Pending waiters | Số caller đang chờ acquire |
| Acquire wait duration | Thời gian chờ trước khi nhận resource |
| Acquire timeout/reject | Số lần không lấy được resource |
| Lease duration | Thời gian caller giữ resource |
| Create/destroy rate | Tốc độ tạo và hủy |
| Validation failure | Resource bị loại do stale/broken |
| Leak suspicion | Lease quá lâu hoặc không được trả |
| Pool lock wait | Tranh chấp đồng bộ nội bộ |

Cần theo dõi cả average lẫn percentile của acquire wait/lease duration. Một pool có utilization trung bình 50% vẫn có thể bão hòa ngắn hạn và tạo p99 wait cao.

Không nên gắn ID duy nhất của từng request làm label metric không giới hạn; dùng trace/log cho chi tiết từng lease.

## 26. Chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cần kiểm tra |
| --- | --- | --- |
| Acquire timeout tăng | Pool bão hòa, resource giữ lâu | Active, waiter count, lease duration |
| Pool max luôn chạm | Capacity thấp hoặc leak | Caller stack, request concurrency, release path |
| Backend từ chối connection | Tổng pool fleet vượt quota | Instance count, pool max, backend sessions |
| CPU tăng sau khi dùng pool | Lock contention hoặc reset/validation tốn kém | Pool lock wait, create rate, profile |
| Memory tăng khi tải giảm | Max idle quá cao hoặc resource retention | Idle count, idle age, eviction |
| Lỗi ngẫu nhiên sau idle | Stale resource | Idle timeout, validation, peer timeout |
| Request class quan trọng bị chậm | Starvation hoặc shared pool contention | Per-class wait, fairness, tenant quota |
| Shutdown treo | Lease chưa release hoặc drain vô hạn | Active lease age, shutdown deadline |
| Connection churn cao | Eviction quá sớm hoặc pool reuse kém | Create/destroy rate, lifetime, idle timeout |
| Một tenant chiếm pool | Thiếu quota/isolation | Per-tenant active/waiter metrics |

Bảng này đưa ra giả thuyết cần kiểm tra. Không nên tăng pool max hoặc giảm timeout trước khi xác định bottleneck và capacity của resource owner.

## 27. Ví dụ thiết kế pool có giới hạn

Pseudocode tổng quát:

~~~text
pool.acquire(deadline):
    lock(pool_state)

    if available_resource_exists():
        resource = take_available()
        mark_in_use(resource)
        unlock(pool_state)
        return lease(resource)

    if total_count < max_size:
        reserve_creation_slot()
        unlock(pool_state)

        resource = create_resource_with_timeout()

        lock(pool_state)
        if creation_succeeded_and_pool_open():
            mark_in_use(resource)
            unlock(pool_state)
            return lease(resource)

        release_creation_slot()
        unlock(pool_state)
        destroy_if_created(resource)
        fail()

    if waiter_count >= max_waiters:
        unlock(pool_state)
        reject_over_capacity()

    waiter = enqueue_waiter(deadline)
    unlock(pool_state)
    return wait_for_resource_or_timeout(waiter)
~~~

Khi release:

~~~text
pool.release(resource):
    validate_and_reset(resource)

    lock(pool_state)

    if pool_is_closing() or resource_is_invalid():
        mark_destroying(resource)
        unlock(pool_state)
        destroy(resource)
        return

    if waiter_exists():
        transfer_resource_to_waiter(resource)
    else:
        mark_idle(resource)

    unlock(pool_state)
~~~

Đây là mô hình khái niệm, không phải implementation hoàn chỉnh. Code thật cần xử lý race giữa timeout/cancel và resource handoff, double release, creation failure, shutdown, waiter fairness và exception trong reset/destroy. Không nên thực hiện network I/O hoặc callback tùy ý khi giữ lock nội bộ.

## 28. Quy trình thiết kế và sizing pool

1. Liệt kê resource cần tái sử dụng và chi phí tạo/hủy.
2. Xác định resource có reset được an toàn không.
3. Xác định ownership, lease lifetime và điều kiện invalidation.
4. Đo concurrency thực tế và thời gian giữ resource.
5. Tính tổng capacity trên tất cả instance và failure scenario.
6. Chọn min/max/idle/lifetime/acquire timeout.
7. Đặt bounded waiter queue và backpressure/reject policy.
8. Chọn fairness, per-tenant quota và bulkhead khi cần.
9. Thiết kế validation, reset, eviction và leak detection.
10. Xử lý creation failure, retry/backoff và circuit breaker.
11. Thiết kế warm-up và graceful shutdown/drain.
12. Theo dõi utilization, wait, lease age, churn và backend quota.
13. Load test steady state, burst, slow downstream, scale-out và failover.
14. Điều chỉnh theo bằng chứng, sau đó xác minh backend vẫn còn headroom.

## 29. Những nhầm lẫn cần tránh

**“Pool càng lớn càng tốt.”** Không. Nhiều resource hơn có thể làm backend quá tải, tăng memory và lock contention.

**“Pool max chính là concurrency limit.”** Không nhất thiết. Pool quản lý instance; concurrency limit quản lý operation đồng thời.

**“Release là trả lại object ngay lập tức.”** Không. Resource có thể cần reset, validation hoặc destroy trước khi sẵn sàng cấp lại.

**“Unregister/close caller nghĩa pool đã thu hồi mọi lease.”** Không. Caller khác có thể vẫn đang giữ resource; cần drain hoặc force-close theo contract.

**“Idle resource không tốn tài nguyên.”** Không. Nó vẫn có thể chiếm socket, descriptor, memory, session và quota.

**“Tăng wait queue giải quyết pool exhaustion.”** Không. Queue lớn chỉ giữ nhiều caller chờ hơn và tăng latency/memory nếu capacity không đổi.

**“Tạo resource mới luôn tốt hơn chờ.”** Không. Tạo thêm có thể vượt giới hạn backend và tạo cascade failure.

**“Object pool luôn giảm allocation cost.”** Không. Pool có thể tăng retention, reset cost và contention; cần đo trước.

**“Một pool chung luôn tận dụng tài nguyên tốt nhất.”** Không. Nó có thể gây starvation; pool riêng có thể cần thiết cho isolation.

**“Lease không release là lỗi nhỏ.”** Không. Một số lease bị giữ lâu có thể làm pool cạn và chặn toàn bộ request.

**“Shutdown có thể chờ mọi resource vô hạn.”** Không. Cần deadline drain và policy cho lease còn lại.

## 30. Ghi nhớ

Resource pool giúp tái sử dụng những tài nguyên có chi phí tạo đáng kể và giới hạn số instance hoạt động. Nhưng pool chỉ hiệu quả khi có contract rõ về ownership, lease, reset, validation, wait queue và shutdown.

Hãy nhớ:

1. **Phân biệt cơ chế:** pooling, concurrency limit và quota giải quyết những vấn đề khác nhau.
2. **Quản lý vòng đời:** acquire, use, reset/validate, release hoặc destroy.
3. **Giới hạn tổng capacity:** tính trên toàn fleet, kể cả scale-out, rolling deployment và failover.
4. **Giữ queue hữu hạn:** acquire timeout, backpressure và reject giúp ngăn overload lan rộng.
5. **Bảo vệ fairness:** per-tenant quota, priority và bulkhead ngăn một workload chiếm hết tài nguyên.
6. **Phát hiện leak/stale resource:** theo dõi lease age, validation failure và create/destroy rate.
7. **Đóng pool có trật tự:** ngừng cấp mới, drain lease, rồi release resource theo deadline.
8. **Đo trước khi tăng size:** pool lớn hơn không đảm bảo throughput cao hơn nếu backend đã bão hòa.

Mục tiêu là tái sử dụng tài nguyên đủ lâu để giảm chi phí thiết lập, nhưng vẫn giới hạn số lượng và thời gian chiếm giữ để hệ thống có thể dự đoán, cô lập và phục hồi khi tải tăng. Đây là nguyên tắc quản lý tài nguyên của runtime và phần mềm nói chung, không phụ thuộc ngôn ngữ lập trình.
