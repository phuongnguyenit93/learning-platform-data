# Cạn tài nguyên, giảm tải và điều kiện từ chối công việc mới

Một runtime có thể hoạt động bình thường khi lượng công việc thấp nhưng trở nên chậm, mất ổn định hoặc ngừng nhận yêu cầu khi nhu cầu vượt quá khả năng phục vụ. Nguyên nhân không chỉ là CPU hoặc bộ nhớ đã đầy. Hệ thống còn có thể cạn thread, file handle, socket, connection pool, dung lượng đĩa, băng thông, quota của dịch vụ ngoài hoặc chỗ trống trong queue. Ngay cả khi một tài nguyên chưa đạt giới hạn tuyệt đối, hàng đợi dài và thời gian chờ tăng cũng có thể làm hệ thống không còn đáp ứng được deadline.

**Resource exhaustion (cạn tài nguyên)** xảy ra khi một thành phần không còn đủ một tài nguyên cần thiết để tiếp tục công việc. **Load shedding (giảm tải bằng cách chủ động loại bỏ công việc)** là việc từ chối, hủy, trì hoãn hoặc bỏ bớt một phần công việc khi hệ thống quá tải. **Admission control (kiểm soát tiếp nhận)** quyết định công việc nào được phép đi vào hệ thống dựa trên khả năng phục vụ và chính sách hiện tại.

Bài học thuộc chương **Tài nguyên và giới hạn** của module **RUNTIME_FUNDAMENTALS**. Runtime trong phạm vi này là runtime của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình riêng. Các ví dụ áp dụng cho ứng dụng, process, worker, service và hệ thống phân tán; tên metric, quota, API và cơ chế giới hạn cụ thể phụ thuộc nền tảng.

## 1. Tài nguyên runtime là gì?

Tài nguyên runtime là những năng lực hữu hạn mà chương trình cần sử dụng để thực thi công việc. Một số tài nguyên nằm trong process, một số do hệ điều hành quản lý, một số được chia sẻ trên máy hoặc cụm máy, và một số thuộc dịch vụ bên ngoài.

Ví dụ:

- CPU time và số core có thể sử dụng.
- Memory, heap, native memory và vùng nhớ chia sẻ.
- Thread, process và task đang hoạt động.
- File descriptor, handle, socket và connection.
- Dung lượng đĩa, số inode và tốc độ đọc/ghi.
- Network bandwidth, packet buffer và ephemeral port.
- Database connection, transaction slot và query capacity.
- Queue slot, worker slot và bộ nhớ giữ message.
- GPU memory, accelerator queue và device context.
- API quota, rate limit, license seat hoặc tài nguyên thuê từ dịch vụ ngoài.

Mỗi request có thể tiêu thụ nhiều tài nguyên cùng lúc. Một request tải tệp có thể dùng network, buffer memory, file handle, disk I/O, worker thread và một connection tới storage service. Vì vậy, giới hạn ở một tài nguyên có thể làm nghẽn toàn bộ đường xử lý.

## 2. Cạn tài nguyên, bão hòa và quá tải

Ba trạng thái thường liên quan nhưng không đồng nghĩa:

- **Resource exhaustion:** một tài nguyên cần thiết đã chạm giới hạn hoặc không thể cấp thêm. Ví dụ hết file handle hoặc hết dung lượng đĩa.
- **Saturation (bão hòa):** tài nguyên đang được sử dụng gần hết khả năng phục vụ. Ví dụ CPU liên tục bận, connection pool luôn kín hoặc worker không có thời gian rảnh.
- **Overload (quá tải):** lượng công việc đến vượt khả năng xử lý trong khoảng thời gian cần thiết, làm queue, latency hoặc lỗi tăng. Overload có thể xảy ra trước khi tài nguyên chạm giới hạn tuyệt đối.

Một service có thể chưa hết memory nhưng đã quá tải vì mọi request phải chờ worker. Một database có thể còn connection nhưng query latency tăng vì I/O bão hòa. Một API có thể còn CPU nhưng quota của nhà cung cấp đã hết.

| Trạng thái | Dấu hiệu | Tác động |
| --- | --- | --- |
| Bình thường | Queue ngắn, latency ổn định, còn headroom | Có thể nhận thêm công việc |
| Bão hòa | Tài nguyên gần mức tối đa, thời gian chờ tăng | Công việc mới khó được xử lý đúng hạn |
| Quá tải | Arrival rate cao hơn service capacity trong một khoảng thời gian | Queue tăng, timeout và retry xuất hiện |
| Cạn tài nguyên | Không thể cấp thêm tài nguyên cụ thể | Một số thao tác thất bại ngay |
| Phục hồi | Nhu cầu giảm, queue được drain, tài nguyên được giải phóng | Có thể mở lại tiếp nhận theo policy |

~~~mermaid
flowchart TD
    A["Nhu cầu tăng"] --> B["Headroom giảm"]
    B --> C["Tài nguyên bão hòa"]
    C --> D["Queue và latency tăng"]
    D --> E{"Có vượt giới hạn?"}
    E -- "Có" --> F["Cạn tài nguyên / thao tác thất bại"]
    E -- "Chưa" --> G["Quá tải nhưng còn tài nguyên"]
    F --> H["Giảm tải và phục hồi"]
    G --> H
~~~

Điều quan trọng là phát hiện quá tải trước khi hệ thống rơi vào trạng thái cạn tài nguyên dây chuyền.

## 3. Capacity, demand và headroom

**Capacity (năng lực phục vụ)** là lượng công việc một thành phần có thể xử lý trong một khoảng thời gian với các điều kiện nhất định. **Demand (nhu cầu)** là lượng công việc thực tế hoặc dự kiến cần xử lý. **Headroom (phần dự phòng)** là khoảng cách giữa giới hạn vận hành và mức sử dụng hiện tại.

Không có một capacity cố định cho mọi workload. Cùng một service có thể xử lý nhiều request nhỏ nhưng chỉ xử lý được ít request lớn. CPU capacity cũng phụ thuộc độ phức tạp tính toán; memory capacity phụ thuộc kích thước dữ liệu và thời gian dữ liệu được giữ.

Một mô hình khái niệm:

~~~text
available_headroom = safe_operating_limit - current_usage
incoming_demand = expected_resource_cost_of_new_work
admit_work only when required_headroom remains available
~~~

Safe operating limit thường thấp hơn hard limit. Nếu đợi tới hard limit mới từ chối, hệ thống có thể không còn đủ tài nguyên để log, cleanup, trả lỗi hoặc phục hồi.

### 3.1. Vì sao cần headroom?

Headroom giúp hệ thống hấp thụ:
 
- Burst traffic ngắn hạn.
- Biến động kích thước request.
- Công việc nền bất ngờ.
- GC, compaction, flush hoặc maintenance.
- Thời gian scale thêm worker hoặc máy.
- Sai số trong ước lượng tài nguyên.
- Một số request chậm hơn dự kiến.

Một hệ thống vận hành sát giới hạn liên tục thường dễ mất ổn định khi có một biến động nhỏ. Headroom không phải tài nguyên lãng phí; nó là phần dự phòng để duy trì khả năng phản hồi và phục hồi.

## 4. Mỗi request có một resource cost

Một request không chỉ là một đơn vị đếm. Hai request có thể có chi phí rất khác nhau.

Ví dụ:

- Request A đọc metadata nhỏ và trả kết quả ngay.
- Request B giải nén tệp lớn, cấp phát nhiều memory và ghi ra đĩa.
- Request C gọi nhiều dịch vụ ngoài và giữ connection trong thời gian dài.
- Request D chạy truy vấn cần CPU và I/O cao.

Nếu admission control chỉ giới hạn số request mà không xét resource cost, một vài request lớn có thể chiếm hết tài nguyên.

Có thể mô tả chi phí dự kiến theo vector:

~~~text
request_cost = {
    cpu_time,
    memory_bytes,
    worker_slots,
    connection_slots,
    disk_bytes,
    network_bytes,
    external_quota_units
}
~~~

Đây là mô hình khái niệm. Hệ thống không nhất thiết tính chính xác mọi thành phần trước khi nhận request, nhưng có thể dùng class, size estimate, tenant tier hoặc lịch sử để ước lượng.

### 4.1. Fan-out và khuếch đại công việc

Một request đầu vào có thể tạo ra nhiều công việc con:
 
- Gọi nhiều service.
- Chạy nhiều query.
- Tạo nhiều task song song.
- Đọc nhiều object.
- Phát nhiều event.
- Retry một số operation.

Nếu một request tạo ra N operation con, tải downstream có thể lớn hơn nhiều lần số request đầu vào. Đây là **work amplification (khuếch đại công việc)**.

Admission control nên xem xét cả chi phí downstream và fan-out, nếu không host có thể nhận lượng request tưởng như vừa phải nhưng làm cạn connection hoặc quota ở dịch vụ phía sau.

## 5. Giới hạn tài nguyên có nhiều phạm vi

Giới hạn có thể được áp dụng ở nhiều cấp:

| Phạm vi | Ví dụ giới hạn |
| --- | --- |
| Operation | Kích thước input, số bước hoặc thời gian xử lý |
| Request | Memory budget, deadline, số query |
| Session | Số request đồng thời, số subscription |
| Tenant/user | Rate, concurrency, storage quota |
| Component | Worker count, queue size, cache budget |
| Process | Memory, thread, handle, CPU quota |
| Host | CPU, RAM, disk, network |
| Cluster | Tổng worker, tổng connection, capacity theo vùng |
| External service | API quota, license, database limit |

Một request có thể còn quota ở cấp tenant nhưng bị từ chối vì process đã gần hết memory. Hoặc process còn tài nguyên nhưng tenant đã vượt quota riêng.

Admission control cần kiểm tra những giới hạn liên quan theo đúng thứ tự và phạm vi, tránh để một cấp vượt giới hạn làm hỏng cấp khác.

### 5.1. Hard limit và soft limit

- **Hard limit:** mức tối đa không được vượt hoặc hệ thống cưỡng chế cứng.
- **Soft limit:** ngưỡng cảnh báo hoặc ngưỡng vận hành mà tại đó hệ thống bắt đầu giảm tải.
- **Target:** mức sử dụng mong muốn để còn đủ headroom.
- **Burst allowance:** phần vượt tạm thời được cho phép theo policy.

Ví dụ, process có hard memory limit 2 GB nhưng service đặt soft threshold 1.5 GB để bắt đầu từ chối request nặng và dọn cache. Các giá trị thực tế phải dựa trên workload và hành vi nền tảng.

## 6. Resource budget

**Resource budget (ngân sách tài nguyên)** là lượng tài nguyên được phép sử dụng cho một request, tenant, component hoặc operation.

Budget có thể gồm:
 
- Deadline hoặc maximum execution time.
- Maximum memory hoặc payload size.
- Maximum number of records.
- Maximum concurrent sub-operations.
- Maximum database queries.
- Maximum retries.
- Maximum output size.
- Maximum disk usage.
- Maximum external API units.

Budget giúp giới hạn một request đơn lẻ trước khi nó tiêu thụ quá nhiều tài nguyên dùng chung.

### 6.1. Budget cần được truyền xuống

Nếu request có deadline 2 giây nhưng mỗi service con tự đặt timeout 2 giây, tổng thời gian có thể vượt xa deadline ban đầu. Nếu request có giới hạn 100 operation nhưng mỗi tầng lại cấp 100 operation mới, tổng fan-out có thể tăng theo cấp số nhân.

Nên truyền budget hoặc phần còn lại của budget xuống các thành phần con:
 
~~~text
request_budget = {
    deadline,
    remaining_work_units,
    remaining_external_calls,
    maximum_output_bytes
}

child_operation receives remaining_budget
child_operation must not exceed it
~~~

Các thành phần cần trừ phần đã tiêu thụ và tránh tạo budget mới độc lập với request gốc.

### 6.2. Budget không phải lúc nào cũng có thể đo chính xác

CPU time và memory peak có thể khó dự đoán trước. Có thể dùng:
 
- Ước lượng theo input size.
- Giới hạn kích thước cứng.
- Phân loại workload.
- Quota theo tenant.
- Runtime measurement và cancellation.
- Reservation trước khi thực hiện công việc.

Khi không thể ước lượng chính xác, cần kết hợp admission estimate với runtime enforcement.

## 7. Admission control là gì?

**Admission control (kiểm soát tiếp nhận)** quyết định có nhận một công việc mới vào hệ thống hay không. Nó kiểm tra khả năng phục vụ, resource budget, quota, priority và tình trạng các dependency.

Admission control có thể diễn ra:
 
- Tại API gateway trước khi request vào service.
- Tại host trước khi dispatch plugin hoặc worker.
- Tại queue producer trước khi enqueue.
- Tại service trước khi mở transaction hoặc cấp resource.
- Tại từng dependency trước khi tạo operation con.

Mục tiêu là tránh nhận nhiều công việc hơn hệ thống có thể xử lý đúng hạn.

~~~mermaid
flowchart TD
    A["Request mới"] --> B["Xác thực và phân loại"]
    B --> C["Kiểm tra quota / deadline / cost"]
    C --> D["Kiểm tra capacity và queue"]
    D --> E{"Có thể tiếp nhận?"}
    E -- "Có" --> F["Reserve capacity / enqueue"]
    F --> G["Thực thi"]
    E -- "Không" --> H["Reject / defer / shed"]
    H --> I["Trả trạng thái phù hợp"]
~~~

### 7.1. Admission trước khi cấp tài nguyên

Nếu có thể, hãy kiểm tra điều kiện trước khi:
 
- Cấp buffer lớn.
- Mở transaction.
- Lấy connection.
- Tạo hàng loạt task.
- Đọc toàn bộ payload vào memory.
- Mở file hoặc tạo temporary artifact.
- Gọi dịch vụ ngoài có quota.

Nếu chỉ từ chối sau khi đã cấp các tài nguyên đắt đỏ, hệ thống có thể đã tiêu tốn phần headroom cần giữ cho request khác.

### 7.2. Reservation và release

Một số hệ thống có thể reserve slot hoặc quota trước khi thực thi:
 
1. Kiểm tra capacity.
2. Atomically reserve một phần budget.
3. Thực hiện công việc.
4. Ghi nhận lượng đã dùng.
5. Release phần chưa dùng khi hoàn tất hoặc bị hủy.

Reservation phải có lifetime và cleanup rõ ràng. Nếu request crash mà reservation không được giải phóng hoặc hết hạn, quota có thể bị rò rỉ.

## 8. Từ chối sớm và từ chối muộn

**Early rejection (từ chối sớm)** xảy ra trước khi hệ thống đầu tư nhiều tài nguyên vào request. **Late rejection (từ chối muộn)** xảy ra sau khi đã thực hiện một phần công việc.

Từ chối sớm thường giảm lãng phí:
 
- Không phải parse toàn bộ payload.
- Không mở connection hoặc transaction không cần thiết.
- Không tạo task con rồi mới hủy.
- Không giữ memory cho request chắc chắn không được xử lý.

Tuy nhiên, một số thông tin cần để quyết định chỉ xuất hiện sau bước xác thực hoặc đọc metadata. Khi đó, cần đặt kiểm tra tại điểm sớm nhất có đủ thông tin.

### 8.1. Từ chối sau khi đã có side effect

Nếu request đã tạo side effect trước khi bị từ chối, chỉ trả lỗi là chưa đủ. Cần xác định:
 
- Side effect nào đã hoàn tất?
- Side effect nào đang chạy?
- Có thể rollback không?
- Có cần compensation không?
- Retry có tạo duplicate không?
- Kết quả cuối cùng là failed hay unknown?

Admission control tốt nên đặt trước side effect không thể đảo ngược.

## 9. Load shedding là gì?

**Load shedding** là chính sách chủ động loại bỏ hoặc giảm một phần công việc khi hệ thống quá tải để bảo vệ khả năng phục vụ tổng thể.

Các hành động có thể gồm:
 
- Từ chối request mới.
- Bỏ request đã quá deadline.
- Bỏ event lỗi thời hoặc trùng.
- Giảm chất lượng kết quả.
- Tắt chức năng phụ.
- Giới hạn fan-out.
- Giảm batch size hoặc concurrency.
- Ưu tiên request quan trọng.
- Chuyển sang generic/cheap path.
- Hủy công việc nền có thể chạy lại sau.

Load shedding không nhất thiết là trả lỗi cho mọi request. Nó có thể giữ các request quan trọng và loại bỏ phần tải có giá trị thấp hơn.

### 9.1. Mục tiêu của load shedding

Một chính sách tốt nhằm:
 
- Giữ hệ thống sống và có thể quan sát.
- Bảo vệ request đang thực hiện khỏi bị kéo dài vô hạn.
- Giữ đủ capacity cho công việc quan trọng.
- Tránh queue tăng không giới hạn.
- Ngăn retry và fan-out khuếch đại quá tải.
- Cho hệ thống cơ hội phục hồi khi demand giảm.

### 9.2. Shed load ở đâu?

Có thể giảm tải ở nhiều lớp:
 
- Edge/gateway: từ chối request trước khi vào backend.
- Admission layer: không nhận thêm request mới.
- Queue: bỏ job hết hạn hoặc ưu tiên thấp.
- Worker: giảm concurrency hoặc bỏ công việc phụ.
- Dependency client: ngừng gọi service đang lỗi.
- Background scheduler: tạm hoãn maintenance hoặc batch job.

Shed càng gần nguồn tạo tải càng tránh được công việc lãng phí ở các tầng phía sau. Tuy nhiên, mỗi tầng cần có policy để tránh bỏ nhầm công việc đã được cam kết xử lý.

## 10. Bounded queue: hàng đợi phải có giới hạn

Queue hấp thụ burst ngắn hạn, nhưng queue không làm tăng capacity xử lý. Nếu tốc độ công việc đến lâu dài cao hơn tốc độ worker hoàn thành, queue sẽ tiếp tục tăng.

Gọi:
 
- \(\lambda\): tốc độ công việc đến, tính theo request/giây.
- \(\mu\): tốc độ hoàn thành, cùng đơn vị.
- \(Q\): số công việc đang chờ.

Nếu \(\lambda > \mu\) trong thời gian đủ dài, queue có xu hướng tăng. Queue không giới hạn có thể tiêu thụ hết memory, tăng latency và giữ công việc đã không còn hữu ích.

~~~mermaid
flowchart TD
    P["Producer"] --> Q["Bounded queue"]
    Q --> W["Workers"]
    Q --> D{"Queue đầy?"}
    D -- "Không" --> A["Accept job"]
    D -- "Có" --> R["Reject / block / drop by policy"]
~~~

### 10.1. Vì sao queue dài nguy hiểm?

Queue dài có thể:
 
- Giữ payload và context trong memory.
- Giữ connection hoặc resource reservation.
- Làm request vượt deadline trước khi được chạy.
- Tăng latency của mọi request.
- Khiến retry gửi thêm công việc trùng.
- Làm hệ thống khó phục hồi vì phải drain lượng backlog lớn.

Một queue chỉ nên đủ lớn để hấp thụ burst hợp lý, không phải để che giấu tình trạng capacity thiếu kéo dài.

### 10.2. Little's Law

Trong một hệ thống ổn định, quan hệ trung bình giữa số công việc trong hệ thống, tốc độ đến và thời gian lưu lại được mô tả bằng Little's Law:

\[
L = \lambda W
\]

Trong đó:
 
- \(L\): số công việc trung bình đang ở trong hệ thống.
- \(\lambda\): throughput trung bình (công việc/giây).
- \(W\): thời gian trung bình một công việc ở trong hệ thống.

Ví dụ, nếu hệ thống hoàn thành trung bình 100 request mỗi giây và mỗi request ở trong hệ thống trung bình 0,5 giây, số request trung bình trong hệ thống xấp xỉ 50.

Đây là quan hệ trung bình cho hệ thống ổn định với cách đo nhất quán; nó không dự đoán chính xác tail latency hoặc burst. Khi queue tăng không kiểm soát, thời gian chờ tăng và số công việc trong hệ thống cũng tăng.

### 10.3. Chọn queue capacity theo deadline

Nếu request chỉ còn 200 ms deadline nhưng phải chờ 5 giây trong queue, nhận request đó không tạo ra kết quả hữu ích. Có thể:
 
- Từ chối khi estimated queue wait vượt deadline còn lại.
- Bỏ job đã hết hạn trước khi dispatch.
- Giới hạn queue theo thời gian chờ, không chỉ số lượng.
- Ưu tiên job có deadline gần nhưng vẫn khả thi.
 
Queue capacity cần gắn với thời gian chờ và service rate, không chỉ với số byte memory.

## 11. Backpressure

**Backpressure (áp lực ngược)** là cơ chế làm chậm hoặc giới hạn producer khi consumer không theo kịp. Thay vì tiếp tục tạo công việc không giới hạn, consumer báo rằng khả năng tiếp nhận đã giảm.

Các cách thực hiện:
 
- Producer chỉ gửi khi consumer có demand.
- Consumer cấp credit hoặc slot.
- Queue đầy khiến producer block hoặc nhận tín hiệu retry.
- API trả trạng thái busy/overloaded.
- Stream điều chỉnh tốc độ.
- Broker giảm tốc độ delivery.
- Worker pool giảm số request in-flight.

### 11.1. Backpressure khác load shedding

- Backpressure cố gắng điều chỉnh tốc độ tạo hoặc gửi công việc để consumer theo kịp.
- Load shedding chủ động bỏ hoặc từ chối một phần công việc đã được đề xuất hoặc tiếp nhận.

Hai cơ chế có thể kết hợp. Backpressure phù hợp khi producer có thể chậm lại; load shedding cần thiết khi không thể giữ toàn bộ công việc hoặc khi deadline đã mất.

### 11.2. Backpressure phải truyền qua toàn chuỗi

Nếu tầng A giảm tốc độ nhưng tầng B vẫn tạo task con không giới hạn, quá tải chỉ chuyển sang B. Backpressure cần được truyền qua các tầng:
 
~~~text
source
  -> ingress
  -> service queue
  -> worker pool
  -> downstream client
  -> external dependency
~~~

Mỗi tầng cần phản ánh capacity của tầng kế tiếp và giới hạn lượng công việc đang giữ.

## 12. Giới hạn concurrency

**Concurrency limit** giới hạn số công việc đang thực hiện đồng thời. Nó bảo vệ tài nguyên bị tiêu thụ trong thời gian xử lý, ví dụ worker, connection hoặc memory.

Ví dụ:
 
~~~text
if active_jobs < concurrency_limit:
    reserve_slot()
    start_job()
else:
    reject_or_queue()
~~~

Concurrency limit khác rate limit:
 
- Rate limit giới hạn số công việc trong một khoảng thời gian.
- Concurrency limit giới hạn số công việc đang hoạt động tại cùng thời điểm.

Một service có thể nhận 100 request/giây nhưng chỉ xử lý tối đa 20 request đồng thời. Nếu mỗi request mất 5 giây, queue và admission policy vẫn rất quan trọng.

### 12.1. Giới hạn theo resource cost

Nếu mỗi request có chi phí khác nhau, có thể dùng weighted concurrency:
 
- Request nhỏ tiêu thụ 1 unit.
- Request trung bình tiêu thụ 3 units.
- Request lớn tiêu thụ 8 units.

Tổng units đang hoạt động không được vượt budget. Cách này phản ánh resource cost tốt hơn đếm request thuần túy, nhưng cần ước lượng và tránh để request lớn bị đói vô hạn.

### 12.2. Per-tenant concurrency

Một tenant có thể tạo nhiều request và chiếm toàn bộ worker. Giới hạn riêng theo tenant giúp ngăn một khách hàng làm giảm chất lượng dịch vụ của khách hàng khác.

Cần kết hợp:
 
- Global concurrency limit.
- Per-tenant limit.
- Per-operation limit.
- Reserved capacity cho tác vụ quan trọng.
 
Chỉ có per-tenant limit không bảo vệ được tổng capacity nếu có quá nhiều tenant hoạt động cùng lúc.

## 13. Rate limiting

**Rate limiting** giới hạn số lượng operation được chấp nhận trong một đơn vị thời gian. Nó thường dùng để bảo vệ API, tenant, database hoặc dịch vụ bên ngoài.

Các thuật toán phổ biến:

### 13.1. Fixed window

Đếm số request trong một cửa sổ thời gian cố định. Cách này đơn giản nhưng có thể cho phép burst lớn ở ranh giới hai cửa sổ liên tiếp.

### 13.2. Sliding window

Tính lượng request trong cửa sổ trượt để giảm hiệu ứng biên. Có thể cần lưu timestamp hoặc counter theo bucket.

### 13.3. Token bucket

Token được bổ sung theo tốc độ xác định tới một mức tối đa. Mỗi request tiêu thụ token; nếu không đủ token thì bị từ chối hoặc chờ.

~~~mermaid
flowchart TD
    A["Request"] --> B["Token bucket"]
    T["Refill theo rate"] --> B
    B --> C{"Đủ token?"}
    C -- "Có" --> D["Trừ token và admit"]
    C -- "Không" --> E["Reject / wait / defer"]
~~~

Token bucket cho phép burst ngắn trong giới hạn bucket nhưng kiểm soát tốc độ trung bình lâu dài.

### 13.4. Leaky bucket

Công việc được đưa vào một hàng đợi và phát ra với tốc độ tương đối đều. Nếu queue đầy, hệ thống phải từ chối hoặc loại bỏ theo policy. Leaky bucket giúp làm mượt burst nhưng có thể tăng queueing delay.

### 13.5. Rate limit không thay thế concurrency limit

Nếu request có thời gian xử lý dài, rate thấp vẫn có thể tạo nhiều request đồng thời. Ngược lại, concurrency limit không ngăn một client gửi nhiều request nhỏ liên tục. Hai giới hạn bảo vệ các khía cạnh khác nhau và thường cần kết hợp.

## 14. Deadline và thời gian chờ tối đa

**Deadline** là thời điểm cuối cùng mà công việc còn có giá trị hoặc được phép tiếp tục. **Timeout** là khoảng thời gian chờ tối đa cho một thao tác cụ thể.

Một request có deadline tổng thể nên truyền phần thời gian còn lại cho các bước con. Nếu request đã hết deadline, tiếp tục xử lý có thể tiêu thụ tài nguyên nhưng kết quả không còn được caller sử dụng.

### 14.1. Deadline propagation

~~~text
request_deadline = ingress_time + allowed_duration

before each operation:
    remaining = request_deadline - now

    if remaining <= 0:
        cancel_or_reject()

    pass remaining to downstream operation
~~~

Mỗi tầng không nên tự cộng thêm một timeout mới vượt deadline của request gốc.

### 14.2. Queue deadline

Job có thể hết hạn trước khi worker bắt đầu xử lý. Worker nên kiểm tra deadline khi dequeue và bỏ job đã stale, đồng thời ghi nhận lý do. Không nên để job hết hạn chiếm worker chỉ để cuối cùng trả kết quả vô ích.

### 14.3. Timeout không có nghĩa operation đã dừng

Caller timeout có thể chỉ ngừng chờ. Operation phía dưới vẫn chạy và tiêu thụ resource. Cần cancellation protocol hoặc kiểm tra trạng thái completion để giải phóng tài nguyên đúng lúc.

## 15. Priority và fairness

Khi capacity không đủ cho mọi request, hệ thống cần quy tắc chọn công việc nào được phục vụ.

Có thể phân loại:
 
- Critical: hoạt động thiết yếu hoặc phục hồi.
- High: request tương tác quan trọng.
- Normal: công việc thông thường.
- Low: batch, analytics hoặc tác vụ có thể trì hoãn.
- Best-effort: công việc có thể bỏ khi quá tải.

### 15.1. Priority scheduling

Priority scheduling phục vụ công việc có mức ưu tiên cao trước. Tuy nhiên, nếu high-priority luôn đến liên tục, low-priority có thể bị starvation.

Có thể giảm starvation bằng:
 
- Aging: tăng priority khi job chờ lâu.
- Reserved capacity: dành một phần capacity cho từng nhóm.
- Weighted fair queueing.
- Per-tenant fairness.
- Giới hạn burst theo priority.
 
### 15.2. Fairness không đồng nghĩa chia đều

Một tenant trả mức dịch vụ cao hơn có thể có quota lớn hơn; một tác vụ phục hồi có thể cần ưu tiên cao hơn request thông thường. Fairness cần được định nghĩa theo contract: mỗi tenant, mỗi người dùng, mỗi class hoặc mỗi operation.

Nếu chỉ dùng global FIFO, một tenant gửi nhiều job có thể chiếm chỗ queue của tất cả tenant khác.

### 15.3. Tránh priority inversion

Một request ưu tiên cao có thể phụ thuộc vào tài nguyên đang bị request ưu tiên thấp giữ. Nếu không có policy phù hợp, high-priority vẫn phải chờ. Cần giới hạn thời gian giữ resource, tránh lock dài và cân nhắc priority inheritance hoặc tách resource pool khi phù hợp.

## 16. Circuit breaker

**Circuit breaker** ngăn một thành phần tiếp tục gọi dependency đang thất bại hoặc quá chậm. Nó bảo vệ caller khỏi lặp lại những lời gọi có khả năng thất bại và giảm tải cho dependency.

Các trạng thái khái quát:
 
- **Closed:** cho phép lời gọi bình thường và theo dõi lỗi.
- **Open:** tạm thời từ chối lời gọi tới dependency.
- **Half-open:** cho phép một số probe để kiểm tra dependency đã phục hồi chưa.

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: lỗi / timeout vượt ngưỡng
    Open --> HalfOpen: hết thời gian chờ
    HalfOpen --> Closed: probe thành công
    HalfOpen --> Open: probe thất bại
~~~

Circuit breaker khác admission control tổng quát. Admission control quyết định có nhận công việc dựa trên capacity của hệ thống; circuit breaker tập trung vào trạng thái một dependency. Hai cơ chế có thể phối hợp.

## 17. Retry và retry storm

Khi request thất bại do quá tải, caller có thể retry. Nếu mọi caller retry ngay lập tức, tải tăng thêm đúng lúc hệ thống yếu nhất. Đây là **retry storm**.

Retry cần:
 
- Exponential backoff.
- Jitter để phân tán thời điểm retry.
- Maximum attempt.
- Deadline tổng thể.
- Retry budget theo tenant hoặc dependency.
- Phân loại lỗi retryable và non-retryable.
- Idempotency key cho operation có side effect.
 
### 17.1. Không retry mọi lỗi

Ví dụ:
 
- Input không hợp lệ: không retry.
- Authentication/authorization failure: không retry cho tới khi credential/policy đổi.
- Rate limit: chỉ retry sau thời gian phù hợp.
- Temporary network failure: có thể retry theo policy.
- Operation timeout với kết quả unknown: cần tra cứu hoặc idempotency trước khi retry.
 
### 17.2. Retry budget

Có thể giới hạn tỷ lệ request retry so với request gốc. Khi retry budget cạn, caller trả lỗi hoặc để request được xử lý theo cơ chế khác thay vì tiếp tục tăng tải.

Retry là một phần của demand. Admission control cần tính cả công việc retry, không chỉ request đầu tiên.

## 18. Graceful degradation

**Graceful degradation (suy giảm có kiểm soát)** là giảm một phần chức năng hoặc chất lượng để giữ các chức năng thiết yếu hoạt động khi tài nguyên thiếu.

Ví dụ:
 
- Trả kết quả cache thay vì truy vấn tươi.
- Tắt recommendation hoặc analytics không thiết yếu.
- Giảm độ phân giải ảnh.
- Giảm số kết quả hoặc độ sâu tìm kiếm.
- Dùng thuật toán rẻ hơn.
- Hoãn báo cáo hoặc batch job.
- Trả dữ liệu cốt lõi trước, phần bổ sung sau.

### 18.1. Phân loại chức năng

Trước khi quá tải, hệ thống nên xác định:
 
- Chức năng bắt buộc.
- Chức năng quan trọng nhưng có thể giảm chất lượng.
- Chức năng phụ có thể tắt.
- Công việc nền có thể trì hoãn.
- Công việc có thể bỏ hoàn toàn khi quá tải.

Nếu không có phân loại trước, quyết định degrade trong lúc incident có thể không nhất quán.

### 18.2. Degradation phải rõ với caller

Nếu hệ thống trả dữ liệu cache cũ hoặc kết quả một phần, response nên thể hiện trạng thái và giới hạn nếu contract cho phép. Không nên âm thầm trả dữ liệu không còn đáp ứng semantics mà caller mong đợi.

## 19. Bulkhead và resource pool isolation

**Bulkhead (ngăn khoang)** là kỹ thuật chia tài nguyên thành các pool hoặc giới hạn riêng để lỗi/quá tải ở một nhóm không chiếm hết capacity của nhóm khác.

Ví dụ:
 
- Pool riêng cho request tương tác và batch.
- Connection pool riêng cho read và write.
- Worker riêng cho tenant lớn.
- Giới hạn riêng cho plugin hoặc loại workload.
- Tách queue theo priority.
 
~~~mermaid
flowchart TD
    A["Incoming work"] --> B["Admission / classification"]
    B --> C["Interactive pool"]
    B --> D["Batch pool"]
    B --> E["Background pool"]
    C --> W1["Interactive workers"]
    D --> W2["Batch workers"]
    E --> W3["Background workers"]
~~~

Bulkhead giảm khả năng một workload chiếm hết tài nguyên chung. Nhưng chia quá nhiều pool có thể làm capacity nhàn rỗi ở pool này trong khi pool khác quá tải. Cần chọn ranh giới theo workload và khả năng chia sẻ an toàn.

## 20. Xử lý theo từng loại tài nguyên

Mỗi tài nguyên có dấu hiệu và biện pháp khác nhau. Một chính sách load shedding chỉ dựa vào CPU sẽ bỏ sót nhiều dạng cạn tài nguyên.

### 20.1. CPU saturation

Dấu hiệu:
 
- CPU utilization cao kéo dài.
- Run queue tăng.
- Request latency tăng.
- Worker không có thời gian rảnh.
- Thời gian xử lý mỗi request tăng theo tải.

Biện pháp:
 
- Giới hạn concurrency.
- Giảm fan-out và công việc nền.
- Ưu tiên request quan trọng.
- Giới hạn CPU budget cho request.
- Dùng cache hoặc thuật toán rẻ hơn.
- Scale thêm capacity nếu workload có thể phân tán.

CPU utilization cao ngắn hạn không nhất thiết là sự cố. Cần nhìn cùng latency, throughput, queue và CPU throttling.

### 20.2. Memory pressure

Dấu hiệu:
 
- Memory usage gần limit.
- Allocation failure.
- GC hoặc memory reclaim hoạt động nhiều.
- Page fault hoặc swap tăng.
- OOM event hoặc process bị terminate.

Biện pháp:
 
- Giới hạn payload và object size.
- Giới hạn request concurrency.
- Bounded queue.
- Stream dữ liệu thay vì buffer toàn bộ.
- Evict cache có policy.
- Từ chối request nặng trước khi allocate.
- Giữ memory reserve cho cleanup và response.

Không nên chỉ tăng heap nếu native memory, shared memory hoặc memory của process khác mới là phần gây áp lực.

### 20.3. Thread và process exhaustion

Dấu hiệu:
 
- Không tạo được thread/process mới.
- Scheduler overhead tăng.
- Context switch cao.
- Thread pool có quá nhiều thread chờ.
- Process/thread limit bị chạm.

Biện pháp:
 
- Dùng bounded worker pool.
- Tránh tạo một thread cho mỗi request không giới hạn.
- Dùng asynchronous I/O hoặc task scheduler phù hợp.
- Giới hạn task in-flight.
- Thu hồi worker không hoạt động theo policy.
 
Tăng thread count có thể làm tình hình xấu hơn nếu CPU hoặc memory đã bão hòa.

### 20.4. File descriptor, handle và socket exhaustion

Dấu hiệu:
 
- Mở file/socket thất bại.
- Connection pool không tạo thêm connection.
- Số handle tăng dần.
- Resource leak theo thời gian.

Biện pháp:
 
- Giới hạn connection và handle.
- Đặt timeout cho connection.
- Đóng resource trong mọi đường thoát.
- Dùng pool có max size.
- Theo dõi số handle theo owner.
- Giữ headroom cho log, health check và cleanup.

Một process có thể hết file descriptor dù CPU và memory còn dư.

### 20.5. Disk space và inode exhaustion

Dấu hiệu:
 
- Ghi file thất bại.
- Log không ghi được.
- Temporary file tăng.
- Inode cạn dù dung lượng byte còn.
- Compaction hoặc checkpoint không hoàn tất.

Biện pháp:
 
- Quota theo tenant hoặc thư mục.
- Rotation và retention policy.
- Giới hạn kích thước upload/output.
- Dọn temporary artifact theo ownership.
- Giữ dung lượng reserve cho recovery.
- Theo dõi cả free bytes và free inodes.

Không nên xóa tùy tiện file chưa xác định owner hoặc file có thể đang được process sử dụng.

### 20.6. Network bandwidth, socket và port

Dấu hiệu:
 
- Network throughput chạm giới hạn.
- Socket queue tăng.
- Connection timeout.
- Packet loss hoặc retransmission tăng.
- Hết ephemeral port hoặc connection tracking capacity.

Biện pháp:
 
- Giới hạn outbound concurrency.
- Reuse connection đúng cách.
- Batch request.
- Giới hạn payload.
- Backpressure stream.
- Timeout và retry có jitter.
- Giảm fan-out và tránh retry storm.

### 20.7. Database connection và query capacity

Dấu hiệu:
 
- Connection pool luôn kín.
- Query wait time tăng.
- Lock contention.
- Transaction sống lâu.
- Database CPU/I/O saturation.

Biện pháp:
 
- Giới hạn query concurrency.
- Dùng pool size phù hợp với capacity database.
- Đặt query timeout.
- Giảm transaction duration.
- Cache hoặc batch khi hợp lý.
- Shed query không thiết yếu.
- Tránh tăng pool size vô hạn.

Connection pool lớn hơn không đồng nghĩa database xử lý được nhiều query hơn.

### 20.8. GPU và accelerator

Dấu hiệu:
 
- Device memory gần đầy.
- Command queue tăng.
- Context hoặc buffer allocation thất bại.
- Device reset hoặc kernel timeout.

Biện pháp:
 
- Giới hạn job in-flight.
- Reuse buffer có kiểm soát.
- Giới hạn input dimensions.
- Dùng CPU fallback khi semantics cho phép.
- Hủy công việc stale.
- Theo dõi device memory và queue riêng.

### 20.9. External quota

Dịch vụ ngoài có thể giới hạn request/giây, số operation, storage, license hoặc chi phí.

Biện pháp:
 
- Theo dõi quota còn lại.
- Rate limit trước khi gọi.
- Cache và batch.
- Ưu tiên operation quan trọng.
- Dùng circuit breaker khi quota hết.
- Lên lịch lại công việc có thể trì hoãn.
- Không retry liên tục khi provider trả quota exceeded.

## 21. Admission control khi nhiều resource cùng bị giới hạn

Một request có thể cần đồng thời memory, worker slot và database connection. Nếu chỉ reserve một resource rồi chờ resource khác, hệ thống có thể giữ tài nguyên nhàn rỗi hoặc tạo deadlock ở mức ứng dụng.

Một số chiến lược:
 
- Ước lượng và kiểm tra mọi resource trước khi admit.
- Acquire theo thứ tự toàn cục nhất quán.
- Giới hạn thời gian giữ reservation.
- Release phần đã reserve nếu bước tiếp theo thất bại.
- Tránh giữ resource đắt đỏ trong lúc chờ resource khác.
- Dùng queue riêng cho loại workload có resource profile khác nhau.

### 21.1. Partial reservation

Nếu không thể reserve tất cả cùng lúc, cần quy tắc khi chỉ một phần thành công. Có thể rollback reservation, retry sau hoặc chuyển request sang queue khác. Không nên để request giữ memory slot vô thời hạn trong khi chờ connection slot.

## 22. Adaptive concurrency control

Một concurrency limit cố định dễ triển khai nhưng có thể không phù hợp khi latency hoặc capacity thay đổi.

**Adaptive concurrency control** điều chỉnh số request đồng thời dựa trên tín hiệu hệ thống:
 
- Queue wait.
- Request latency.
- Dependency latency.
- Error/timeout rate.
- CPU hoặc memory pressure.
- Số request đang in-flight.

Nếu latency tăng nhanh khi concurrency tăng, controller có thể giảm giới hạn. Khi hệ thống ổn định và còn headroom, nó có thể tăng dần.

### 22.1. Điều chỉnh có kiểm soát

Một controller cần:
 
- Có giới hạn min/max.
- Tăng chậm hơn giảm khi phát hiện quá tải.
- Dùng cửa sổ đo đủ ổn định.
- Tránh phản ứng với một spike đơn lẻ.
- Không để nhiều controller tranh nhau điều chỉnh cùng capacity.
- Ghi lại quyết định và tín hiệu đầu vào.

Adaptive control không thay thế hard limit. Nó hoạt động bên trong các giới hạn cứng để tìm operating point phù hợp.

## 23. Autoscaling không thay thế admission control

Autoscaling thêm worker hoặc instance khi demand tăng. Nhưng scale có độ trễ:
 
- Phát hiện tải.
- Khởi tạo máy/container/process.
- Nạp runtime và dependency.
- Warm cache.
- Đăng ký vào service discovery.
- Đạt readiness.

Trong khoảng thời gian đó, hệ thống vẫn phải xử lý tải hiện tại. Admission control, bounded queue và load shedding bảo vệ service trong lúc capacity chưa tăng.

Autoscaling cũng không giúp nếu bottleneck nằm ở quota database, external API hoặc một tài nguyên không thể scale cùng tốc độ.

## 24. Resource leak và quota leak

Resource exhaustion có thể do workload cao hoặc do tài nguyên không được giải phóng.

Ví dụ:
 
- File handle không đóng.
- Connection bị giữ sau timeout.
- Queue reservation không được release.
- Subscription giữ object lâu hơn cần thiết.
- Temporary file không được dọn.
- Retry giữ lại context và buffer cũ.
- Worker chết nhưng lease chưa hết hạn.

Cần phân biệt:
 
- **Capacity exhaustion:** demand thật sự vượt capacity.
- **Leak-driven exhaustion:** tài nguyên tích lũy vì lifecycle hoặc cleanup sai.
- **Quota exhaustion:** giới hạn policy đã bị tiêu thụ, dù tài nguyên vật lý còn.
 
Tăng capacity có thể tạm che leak nhưng không sửa nguyên nhân.

## 25. Error response và contract khi từ chối

Khi admission control từ chối request, caller cần biết đó là:
 
- Quá tải tạm thời.
- Rate limit.
- Quota tenant đã hết.
- Input vượt giới hạn.
- Deadline không còn đủ.
- Dependency không sẵn sàng.
- Operation không được hỗ trợ.

Response nên có:
 
- Error/status class rõ ràng.
- Có thể retry hay không.
- Thời gian chờ gợi ý nếu có.
- Request ID để tra cứu.
- Không tiết lộ thông tin nội bộ nhạy cảm.
- Không khuyến khích retry tức thì khi hệ thống đang quá tải.

Trong HTTP API, một số hệ thống dùng 429 cho rate limiting và 503 cho service unavailable/overload. Đây là quy ước theo giao thức và API contract; hệ thống khác có thể dùng status hoặc error type riêng.

## 26. Logging, metrics và observability

Để phát hiện quá tải, không nên chỉ theo dõi CPU hoặc memory. Cần quan sát cả demand, queue, latency và rejection.

Các chỉ số hữu ích:
 
- **Resource utilization:** CPU, memory, disk, network, GPU.
- **Resource saturation:** thời gian chờ, queue depth, pool occupancy.
- **Resource errors:** allocation failure, handle exhaustion, quota rejection.
- **Arrival rate:** request/job đến mỗi giây.
- **Completion rate:** request/job hoàn tất mỗi giây.
- **In-flight count:** công việc đang hoạt động.
- **Queue wait:** thời gian chờ trước khi thực thi.
- **End-to-end latency:** thời gian từ ingress tới completion.
- **Rejection rate:** tỷ lệ request bị từ chối.
- **Shedding rate:** số lượng và loại công việc bị bỏ.
- **Retry rate:** số request retry và attempt.
- **Deadline miss:** số công việc hết hạn.
- **Resource per request:** memory, CPU time hoặc query count theo operation class.

### 26.1. Utilization không đủ

CPU 90% có thể bình thường nếu throughput tốt và latency ổn định. CPU 50% vẫn có thể đi cùng overload nếu một dependency chậm hoặc queue bị giới hạn ở connection pool.

Cần xem kết hợp:
 
- Demand.
- Capacity.
- Queue wait.
- Saturation.
- Latency.
- Error/rejection.
- Headroom.

### 26.2. Phân biệt lỗi do từ chối và lỗi do crash

Metric rejection tăng có thể cho thấy admission control đang bảo vệ service. Crash hoặc allocation failure tăng có thể cho thấy policy không đủ sớm hoặc resource limit bị chạm trước khi từ chối.

Nên phân loại nguyên nhân:
 
- Rejected by policy.
- Rate limited.
- Queue full.
- Resource allocation failed.
- Dependency unavailable.
- Request expired.
- Worker crashed.
 
Không gộp tất cả vào một error counter.

## 27. Kiểm thử overload và exhaustion

Một hệ thống chỉ được kiểm thử ở tải bình thường chưa chứng minh có khả năng chịu overload.

Các loại test:
 
- **Load test:** tăng tải tới mức dự kiến.
- **Stress test:** vượt capacity để tìm điểm gãy.
- **Spike test:** tạo burst đột ngột.
- **Soak test:** duy trì tải lâu để phát hiện leak và degradation.
- **Recovery test:** giảm tải sau overload và đo thời gian phục hồi.
- **Fault injection:** giả lập cạn memory, full disk, mất dependency hoặc queue full.

### 27.1. Kiểm tra hành vi mong đợi

Trong test cần xác minh:
 
- Queue không tăng vô hạn.
- Memory và handle vẫn trong budget.
- Request quan trọng còn được phục vụ.
- Request bị từ chối nhận lý do phù hợp.
- Retry không khuếch đại quá tải.
- Worker và connection được release.
- Hệ thống phục hồi sau khi demand giảm.
- Không mất hoặc xử lý trùng công việc đã được chấp nhận theo contract.

### 27.2. Kiểm tra recovery, không chỉ điểm quá tải

Sau khi giảm tải, service có thể vẫn chậm vì backlog, cache miss, connection pool chưa hồi phục hoặc retry còn dồn. Đo:
 
- Thời gian queue drain.
- Thời gian latency trở lại bình thường.
- Thời gian worker/connection pool phục hồi.
- Số request stale bị loại bỏ.
- Số retry còn tồn tại.
- Tài nguyên có được release về baseline không.

## 28. Quy trình phản ứng khi hệ thống quá tải

Một quy trình vận hành khái quát:

1. Xác định tài nguyên hoặc dependency đang bão hòa.
2. So sánh arrival rate với completion rate.
3. Kiểm tra queue depth, queue wait và deadline miss.
4. Bật hoặc siết admission control tại ingress.
5. Shed công việc stale, low-priority hoặc có cost cao theo policy.
6. Giảm retry và fan-out.
7. Giữ capacity cho health check, cleanup và tác vụ phục hồi.
8. Scale nếu bottleneck có thể scale và có capacity thật.
9. Theo dõi queue drain và latency.
10. Nới giới hạn dần khi headroom được phục hồi.
11. Phân tích nguyên nhân gốc: capacity thiếu, leak, workload shift hay dependency failure.

Không nên đồng thời tăng mọi giới hạn trong incident. Tăng queue, thread và connection cùng lúc có thể chuyển overload từ một tầng sang nhiều tầng khác.

## 29. Thiết kế chính sách từ chối công việc mới

Một policy admission/load shedding có thể xét:
 
~~~text
admit(request):
    validate request and identity

    if request exceeds hard input limit:
        reject permanently

    if request deadline already expired:
        reject as expired

    if tenant quota is exhausted:
        reject or defer by tenant policy

    estimate resource cost

    if critical resource headroom is insufficient:
        shed or defer by priority

    if queue is full or estimated wait exceeds deadline:
        reject or shed stale work

    reserve bounded capacity
    accept request
~~~

Đây là pseudocode khái niệm. Trong hệ thống thật, các bước reserve và kiểm tra capacity cần đồng bộ hoặc có cơ chế atomic phù hợp để nhiều request đồng thời không cùng nhìn thấy một slot còn trống rồi cùng nhận vượt giới hạn.

### 29.1. Quyết định phải có tính nhất quán

Nếu nhiều instance cùng kiểm tra quota dùng chung nhưng không phối hợp, tổng số request có thể vượt quota. Có thể cần centralized limiter, partitioned quota, lease hoặc reservation có tính nhất quán phù hợp.

Không nhất thiết mọi giới hạn phải dùng một coordinator trung tâm. Chọn mô hình theo mức chính xác cần thiết, chi phí coordination và khả năng chấp nhận overshoot.

### 29.2. Giữ capacity cho chính việc phục hồi

Khi quá tải, hệ thống vẫn cần tài nguyên để:
 
- Trả response từ chối.
- Ghi log và metric.
- Chạy health check.
- Dọn tài nguyên.
- Xử lý cancellation.
- Drain queue.
- Restart worker.
 
Nếu mọi tài nguyên bị request thường chiếm hết, hệ thống có thể không còn khả năng tự phục hồi. Có thể reserve một phần capacity hoặc dùng control path riêng cho operation thiết yếu.

## 30. Những ngộ nhận thường gặp

**“Chỉ khi CPU hoặc RAM đầy mới gọi là quá tải.”** Không. Queue, connection pool, file handle, disk, quota hoặc dependency có thể là bottleneck.

**“Queue càng lớn càng tốt vì không phải từ chối request.”** Không. Queue lớn có thể giữ công việc quá hạn, tiêu thụ memory và làm latency tăng.

**“Tăng thread luôn tăng throughput.”** Không. Khi CPU, memory hoặc dependency đã bão hòa, thêm thread có thể tăng contention và context switching.

**“Rate limit và concurrency limit giống nhau.”** Không. Một giới hạn tốc độ theo thời gian; giới hạn kia số công việc đang hoạt động.

**“Timeout nghĩa request đã dừng.”** Không. Caller có thể ngừng chờ trong khi operation vẫn chạy.

**“Retry giúp hệ thống tự phục hồi.”** Không. Retry không kiểm soát có thể tạo retry storm và làm dependency quá tải hơn.

**“Autoscaling giải quyết được mọi overload.”** Không. Scale có độ trễ và không giải quyết quota hoặc bottleneck không thể mở rộng.

**“Process còn memory nghĩa là còn capacity.”** Không. Một resource khác có thể đã hết, hoặc latency đã vượt deadline.

**“Từ chối request là dấu hiệu hệ thống thất bại.”** Không nhất thiết. Từ chối có kiểm soát có thể bảo vệ các request đã nhận và giữ service hoạt động.

**“Load shedding chỉ là drop request ngẫu nhiên.”** Không. Policy nên xét priority, deadline, tenant, cost và giá trị công việc.

**“Circuit breaker thay thế admission control.”** Không. Circuit breaker bảo vệ trước dependency lỗi; admission control quản lý khả năng tiếp nhận tổng thể.

**“Tài nguyên tăng dần luôn là do tải tăng.”** Không. Có thể là leak hoặc cleanup không hoàn tất.

**“Shared capacity có thể chia đều mà không cần fairness policy.”** Không. Tenant hoặc workload lớn có thể chiếm queue và worker của nhóm khác.

## 31. Câu hỏi tự kiểm tra

**Tình huống 1.** CPU còn 40% nhưng request vẫn timeout vì database connection pool luôn kín. Hệ thống có đang quá tải không?

Có. Bottleneck nằm ở connection pool hoặc database path. CPU utilization không phản ánh đầy đủ capacity end-to-end.

**Tình huống 2.** Arrival rate là 150 job/giây nhưng worker chỉ hoàn thành 100 job/giây trong thời gian dài. Điều gì xảy ra nếu queue không có giới hạn?

Backlog có xu hướng tăng, giữ thêm memory và làm thời gian chờ tăng. Cuối cùng queue hoặc tài nguyên liên quan có thể cạn.

**Tình huống 3.** Một request đã hết deadline nhưng vẫn nằm trong queue. Worker nên làm gì?

Kiểm tra deadline trước khi thực thi và bỏ job stale theo contract. Tiếp tục xử lý có thể lãng phí capacity cho kết quả caller không còn sử dụng.

**Tình huống 4.** Vì sao rate limit không thay thế concurrency limit?

Rate limit giới hạn số request trong một khoảng thời gian, nhưng request có thể chạy lâu và tích lũy thành nhiều operation đồng thời. Concurrency limit bảo vệ số công việc đang hoạt động.

**Tình huống 5.** Một service trả overload response và caller retry ngay lập tức. Rủi ro là gì?

Retry đồng loạt có thể làm arrival rate tăng thêm, tạo retry storm. Caller cần backoff, jitter, retry budget và deadline.

**Tình huống 6.** Một tenant gửi nhiều job batch làm request tương tác chậm. Có thể áp dụng kỹ thuật nào?

Per-tenant limit, priority queue, bulkhead hoặc pool riêng để batch không chiếm hết capacity tương tác.

**Tình huống 7.** Worker process bị timeout ở host. Host có thể giải phóng shared buffer ngay không?

Không nếu worker có thể vẫn đang sử dụng buffer. Cần cancellation/completion acknowledgment hoặc cơ chế lifetime an toàn trước khi release.

**Tình huống 8.** Queue full nhưng một job phục hồi quan trọng cần được nhận. Policy nên làm gì?

Dùng priority/reserved capacity hoặc loại bỏ job thấp ưu tiên/stale theo contract để giữ chỗ cho công việc phục hồi thiết yếu.

## Tổng kết

Cạn tài nguyên là một dạng failure cụ thể; bão hòa và quá tải có thể xuất hiện trước khi chạm hard limit. Runtime cần hiểu demand, capacity, headroom và resource cost của từng loại công việc. Admission control quyết định nhận việc mới; bounded queue và concurrency/rate limit giới hạn lượng công việc đang chờ hoặc đang chạy; backpressure điều chỉnh producer; load shedding loại bỏ công việc không còn phù hợp; priority, fairness, deadline và graceful degradation giúp giữ các chức năng quan trọng.

Khi quá tải, retry không kiểm soát, queue vô hạn và tăng concurrency mù quáng thường làm vấn đề nặng hơn. Hệ thống cần quan sát utilization cùng saturation, queue wait, arrival/completion rate, rejection và resource-specific errors. **Từ chối đúng lúc là một phần của quản lý capacity: nó bảo vệ công việc đã được nhận, giữ headroom cho cleanup và phục hồi, đồng thời giúp runtime tiếp tục hoạt động khi nhu cầu vượt khả năng phục vụ.**
