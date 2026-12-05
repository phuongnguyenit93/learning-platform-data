# Ưu tiên và phân bổ công bằng khi nhiều tác vụ tranh tài nguyên

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, thu hồi, timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Khi nhiều tenant, request hoặc workload cùng sử dụng một service, chúng tranh các tài nguyên hữu hạn như worker slots, CPU, heap, direct memory, connection pool, file descriptors và downstream quota.

Nếu chỉ dùng một queue chung và để tác vụ đến trước chiếm capacity, một tenant có thể lấp đầy queue hoặc giữ phần lớn connection. Nếu chỉ dùng priority, tác vụ ưu tiên cao có thể làm workload thấp bị starvation. Bài toán cần cân bằng ba mục tiêu: **cô lập để một workload không gây ảnh hưởng dây chuyền, công bằng để các nhóm được chia sẻ capacity theo policy, và work conservation để tài nguyên nhàn rỗi vẫn có thể được sử dụng**.

## 1. Fairness trong quản lý tài nguyên là gì?

Fairness là cách phân bổ tài nguyên theo một quy tắc công khai giữa các nhóm cùng tranh capacity. Nhóm có thể là tenant, customer tier, API route, workload class, service hoặc destination.

Fairness không nhất thiết có nghĩa mọi nhóm nhận số lượng bằng nhau. Một tenant trả gói cao hơn có thể được weight lớn hơn; request critical có thể có reserved share; workload bulk có thể bị giới hạn concurrency thấp. Điều quan trọng là quy tắc được xác định trước, có thể quan sát và không để một nhóm chiếm tài nguyên ngoài quota.

Các mục tiêu thường gặp:

- **Isolation:** giới hạn blast radius khi một tenant hoặc dependency tăng tải.
- **Fair share:** phân bổ capacity theo weight/quota đã cam kết.
- **Starvation avoidance:** workload có quyền phục vụ tối thiểu không bị chờ vô hạn.
- **Work conservation:** khi một nhóm không dùng phần được cấp, nhóm khác có thể tận dụng capacity nếu policy cho phép.
- **Predictability:** latency và throughput không biến động quá mức theo traffic của tenant khác.
- **Bounded resource use:** tổng allocation vẫn nằm trong hard limits của process và dependency.

## 2. Fairness khác với equality

Chia đều capacity cho mọi tenant có thể không phù hợp với cost và hợp đồng dịch vụ:

| Chính sách | Cách chia | Khi phù hợp |
|---|---|---|
| Equal share | Mỗi tenant có quota bằng nhau | Tenant có nhu cầu và hợp đồng tương tự |
| Weighted share | Quota theo trọng số | Các tier có mức dịch vụ khác nhau |
| Reserved share | Giữ capacity tối thiểu cho nhóm | Workload critical cần headroom |
| Max-min fair | Tăng phần chia cho nhóm ít tài nguyên trước, không vượt demand hoặc cap | Muốn giới hạn noisy neighbor mà vẫn tận dụng phần dư |
| Priority scheduling | Chọn class ưu tiên trước | Có criticality/SLA rõ ràng |
| Work-conserving weighted fair | Chia theo weight khi có tranh chấp, cho nhóm khác mượn capacity nhàn rỗi | Tải biến động, cần tận dụng capacity |

Không chọn thuật toán chỉ vì tên gọi. Phải xác định fairness áp dụng trên resource nào, theo khoảng thời gian nào và cost của một operation được đo ra sao.

## 3. Một request có thể tiêu thụ nhiều loại tài nguyên

Fairness theo request count dễ sai khi mỗi request có cost khác nhau. Một GET nhỏ có thể dùng vài KiB và một worker ngắn; một report export có thể giữ hàng trăm MiB, worker trong nhiều giây và connection database lâu hơn.

Cost có thể biểu diễn thành vector:

\[
cost(op) = (cpu, heapBytes, directBytes, workerTime, connectionTime, fdTime, diskBytes)
\]

Ví dụ:

| Workload | CPU | Memory | Connection | Thời gian giữ worker |
|---|---|---|---|---|
| GET metadata | Thấp | Nhỏ | Ngắn | Ngắn |
| Image decode | Cao | Raster lớn | Ít | Trung bình/dài |
| Report export | Cao | Buffer lớn | DB lease dài nếu thiết kế kém | Dài |
| WebSocket session | Thấp theo thời điểm | State/buffer tích lũy | Socket giữ lâu | Thread có thể không giữ liên tục |
| Background refresh | Thấp/trung bình | Nhỏ | Có thể tạo burst | Có thể defer |

Đếm một request bằng một permit duy nhất không phản ánh công bằng nếu chi phí khác nhau nhiều. Có thể tính weighted cost units hoặc áp nhiều budget riêng cho từng resource.

## 4. Cô lập theo tenant và workload class

Các chiều phân nhóm hữu ích:

- Tenant/account: bảo vệ khách hàng khác nhau khỏi noisy neighbor.
- Service tier: free, standard, premium hoặc internal workload.
- Route/operation: read, write, upload, export, search.
- Workload class: interactive, batch, background, best-effort.
- Destination: database, Redis, HTTP service, broker hoặc object storage.
- Resource type: CPU, heap, direct memory, connection, FD và disk.

Không tạo một executor hoặc queue riêng cho mọi user nếu số user lớn. Số queue, scheduler, limiter và metric label cũng tiêu thụ memory và tạo cardinality. Thường dùng một scheduler/queue chung có accounting theo tenant hoặc partition theo nhóm có số lượng hữu hạn.

### Tenant identity phải đáng tin cậy

Quota nên gắn với tenant identity đã được xác thực và authorization, không chỉ dựa vào header tự khai báo. Với request chưa xác thực, áp ingress limit nhẹ theo IP/network identity để bảo vệ endpoint xác thực; sau authentication mới áp tenant fairness. Không cho caller chọn tenant key tùy ý để vượt quota.

## 5. Hierarchical quotas

Quota có thể được phân cấp:

```text
Service hard capacity
  |
  +-- Interactive workload budget
  |      +-- Tenant A share
  |      +-- Tenant B share
  |      +-- Tenant C share
  |
  +-- Background workload budget
  |      +-- Tenant A share
  |      +-- Tenant B share
  |
  +-- Control-plane reserved budget
```

Operation phải qua các giới hạn liên quan: global service cap, workload class cap, tenant cap và destination cap. Tổng quota con không được cộng vượt quota cha nếu chúng là hard reservation độc lập.

Hierarchical quota giúp một tenant không vượt share trong workload của mình và giúp background không chiếm capacity interactive. Cần định nghĩa rõ phần quota nào là reserved, phần nào là borrowable.

## 6. Hard quota, soft share và borrowable capacity

Ba khái niệm nên tách biệt:

- **Hard quota:** giới hạn tối đa không được vượt, ngay cả khi capacity khác nhàn rỗi.
- **Reserved/minimum share:** phần capacity được bảo đảm cho nhóm khi có tranh chấp.
- **Soft share/weight:** tỷ lệ mục tiêu khi nhiều nhóm cùng có demand; có thể dùng capacity nhàn rỗi của nhóm khác.

Ví dụ service có 100 worker permits: critical giữ reserved 20; interactive có weight 3; batch có weight 1. Khi cả hai nhóm có backlog, phần chia có thể theo 3:1 trong capacity còn lại. Nếu batch không có việc, interactive có thể dùng phần trống, miễn không vượt hard cap và không chiếm reserved critical.

Borrowing không được biến thành quyền giữ resource vô hạn. Khi nhóm owner cần capacity trở lại, tác vụ đang chạy có thể phải hoàn tất, giảm tốc admission mới hoặc bị preempt nếu semantics hỗ trợ an toàn.

## 7. Weighted fair sharing

Với các nhóm luôn có demand, weighted share phân bổ capacity tỷ lệ theo weight. Nếu capacity chia sẻ là `C` và các nhóm có weight `w_i`, share mục tiêu gần đúng:

\[
share_i = C \times \frac{w_i}{\sum_j w_j}
\]

Ví dụ capacity 80 permits, ba tenant có weight 5, 3 và 2:

| Tenant | Weight | Share mục tiêu |
|---|---:|---:|
| A | 5 | 40 permits |
| B | 3 | 24 permits |
| C | 2 | 16 permits |

Đây là mục tiêu khi các nhóm đều có đủ demand. Nếu tenant C chỉ cần 4 permits, 12 permits còn lại có thể được nhóm khác mượn theo work-conserving policy. Không nên giữ cứng quota nhàn rỗi nếu hợp đồng không yêu cầu reserved isolation.

### Weight không phải phần trăm CPU tuyệt đối

Weight trong application scheduler thường áp dụng cho lượt chọn task hoặc cost units, không trực tiếp bảo đảm CPU share của OS. CPU scheduling còn phụ thuộc container quota, runnable threads, native work, GC và các process khác. Muốn bảo đảm CPU isolation cần phối hợp với cgroup/container CPU controls hoặc worker pools riêng.

## 8. Weighted Fair Queuing và Deficit Round Robin

Với task có cost biến thiên, round-robin theo số task có thể không công bằng. Một tenant gửi 100 task nhỏ và tenant khác gửi 100 task lớn vẫn nhận số lượt bằng nhau dù resource time khác xa.

**Weighted Fair Queuing (WFQ)** gán virtual finish time dựa trên cost và weight, rồi ưu tiên task có finish time nhỏ hơn. Đây là mô hình hữu ích để hiểu fair scheduling; implementation thực tế cần xử lý arrival time, active flow và cost estimate.

**Deficit Round Robin (DRR)** duy trì deficit counter cho mỗi flow:

1. Mỗi vòng, cộng quantum theo weight cho flow đang hoạt động.
2. Nếu head task có cost không vượt deficit, chọn task và trừ cost khỏi deficit.
3. Nếu deficit chưa đủ, chuyển sang flow tiếp theo; deficit được giữ cho vòng sau.
4. Lặp lại khi còn capacity worker.

DRR hiệu quả với nhiều flow và cost không đồng đều vì không cần sắp xếp toàn bộ task theo virtual finish time. Cost estimate cần nhất quán; với task streaming, có thể cập nhật theo byte/CPU thực tế nhưng phải có max bound.

### Ví dụ quantum

Giả sử flow A có weight 2, flow B có weight 1, base quantum 10 cost units:

| Vòng | A được cộng | B được cộng |
|---|---:|---:|
| 1 | 20 | 10 |
| 2 | 20 | 10 |
| 3 | 20 | 10 |

Nếu task A có cost 15, A có thể chạy một task ở vòng đầu và còn 5 deficit. Nếu task B cost 15, B tích lũy deficit qua các vòng trước khi chạy. Kết quả dài hạn tiến gần tỷ lệ weight, nhưng không bảo đảm từng cửa sổ ngắn bằng nhau.

## 9. Round-robin không đủ khi cost khác nhau

Round-robin thuần luân phiên từng task:

```text
A1 -> B1 -> C1 -> A2 -> B2 -> C2 -> ...
```

Nó công bằng theo số lượt, không theo bytes, CPU time hoặc connection hold time. Nếu A1 tốn 1 ms và B1 tốn 2 giây, số lượt bằng nhau không phải resource share bằng nhau.

Có thể dùng weighted round-robin khi cost tương đối đồng đều, hoặc DRR/WFQ khi cost khác nhau. Với CPU-bound tasks, đo/ước lượng CPU units; với memory, dùng retained-byte budget riêng thay vì cố gắng chuyển mọi thứ thành một cost scalar.

## 10. Max-min fairness

Max-min fairness tăng share của nhóm ít được cấp tài nguyên trước, cho đến khi nhóm đó đạt demand hoặc cap; phần còn lại tiếp tục chia cho nhóm khác. Nó giúp nhóm có nhu cầu nhỏ không bị nhóm lớn chiếm toàn bộ capacity.

Ví dụ capacity 100 units, ba tenant có demand tối đa 10, 30 và 100:

1. Tăng share đồng đều; khi mỗi tenant đạt 10, A đã chạm demand nên dừng ở 10.
2. Còn 70 units cho B và C; tăng đều thêm 20 mỗi tenant, B đạt demand 30.
3. Còn 30 units được cấp cho C, kết quả là A=10, B=30, C=60.

Max-min fairness hữu ích cho quota theo bytes hoặc concurrency khi muốn bảo đảm nhóm nhỏ được phục vụ. Với priority/weight, có thể dùng weighted max-min; phải xác định policy cụ thể để không tạo kỳ vọng sai về equal share.

## 11. Priority scheduling và starvation

Priority chọn workload quan trọng trước, nhưng strict priority có thể làm nhóm thấp không bao giờ chạy nếu nhóm cao luôn có task mới.

Ví dụ:

```text
P0: P0 P0 P0 P0 P0 P0 ...
P1: P1 P1 P1 ...
P2: P2 P2 ...

Strict priority may keep selecting P0 indefinitely.
```

Giải pháp:

- Priority aging: tăng effective priority theo thời gian chờ.
- Weighted service: dành tỷ lệ worker/time tối thiểu cho class thấp.
- Reserved slots: critical có phần bảo đảm nhưng không chiếm toàn bộ pool.
- Admission cap: giới hạn tốc độ P0/P1 để các class khác còn cơ hội.
- Deadline-aware selection: bỏ task stale thay vì giữ nó vô hạn.

Không aging task đã hết deadline hoặc không còn giá trị. Fairness không yêu cầu chạy mọi task; nó yêu cầu policy rõ ràng cho task đủ điều kiện.

## 12. Aging cần bounded và có thể kiểm soát

Aging tăng ưu tiên theo thời gian chờ có thể giảm starvation, nhưng nếu tăng vô hạn thì task bulk cũ có thể vượt critical request mới.

Policy cần:

- Maximum effective priority hoặc cap aging.
- Chỉ aging task còn deadline và chưa bị cancel.
- Giữ hard priority class cho safety-critical operation nếu hợp đồng yêu cầu.
- Dùng enqueue timestamp monotonic trong process.
- Đo oldest age theo class và số lần priority promotion.

Không sửa comparator field của phần tử khi nó đang nằm trong priority heap nếu cấu trúc không tự reheapify; có thể tính effective priority lúc dequeue hoặc dùng scheduler hỗ trợ aging.

## 13. Fairness theo concurrency

Concurrency limit bảo vệ số operation đang hoạt động. Có thể đặt:

- Global max active operations.
- Per-tenant max active operations.
- Per-class max active operations.
- Per-destination max active calls.
- Per-resource max simultaneous allocations.

Ví dụ global 100 active permits, tenant A tối đa 30, tenant B tối đa 30, tenant C tối đa 20; 20 permits còn lại là shared capacity. Nếu tenant A đang dùng 30, nó không thể chiếm phần shared vượt policy. Khi B/C không dùng hết quota, A có thể mượn phần dư nếu cho phép.

Concurrency fairness không đảm bảo CPU fairness. Một tenant có 10 operation CPU-heavy có thể dùng nhiều CPU hơn tenant có 30 operation I/O-bound. Cần giới hạn worker/CPU-intensive class riêng và theo dõi service time.

## 14. Semaphore fairness trong Java

`Semaphore` có constructor hỗ trợ chế độ fair:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

Semaphore permits = new Semaphore(20, true);
try {
    if (permits.tryAcquire(0, TimeUnit.NANOSECONDS)) {
        try {
            callDownstream();
        } finally {
            permits.release();
        }
    } else {
        rejectOrDefer();
    }
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    rejectOrCancel();
}
```

Fair semaphore ưu tiên các thread đang chờ lâu hơn khi cấp permit theo cơ chế của semaphore, nhưng fairness có overhead và không đồng nghĩa fair share theo tenant. Overload `tryAcquire()` không tham số có thể lấy permit ngay cả khi có thread đang chờ và không tuân theo fairness; overload có timeout như `tryAcquire(0, TimeUnit.NANOSECONDS)` kiểm tra fairness nhưng có thể ném `InterruptedException`.

Permit phải được release đúng một lần sau khi operation thực sự dừng. Không release ngay khi caller timeout nếu I/O nền vẫn còn sử dụng capacity.

## 15. Fairness theo CPU và worker pools

CPU-bound và blocking I/O có hành vi khác nhau:

- CPU-bound work cần giới hạn số runnable workers gần với CPU quota thực tế.
- Blocking I/O có thể cần nhiều concurrent tasks hơn core count nhưng phải giới hạn downstream connections và memory.
- GC, TLS, decompression và serialization cũng tiêu thụ CPU dù không thuộc business worker.
- Container CPU quota/throttling có thể làm service time tăng dù host CPU utilization thấp.

Có thể tách executor cho CPU-intensive, blocking I/O và background work. Mỗi executor có worker count và bounded queue riêng; tổng thread/queue memory vẫn nằm trong process budget.

Không dùng một cached thread pool không giới hạn để cách ly blocking work. Nó có thể tạo hàng nghìn platform threads khi downstream chậm.

## 16. Fairness theo memory và byte budgets

Memory không được chia công bằng chỉ bằng số task. Một tenant có thể giữ ít task nhưng mỗi task hàng trăm MiB.

Đặt:

- Per-request max retained bytes.
- Per-tenant in-flight byte quota.
- Per-workload-class byte budget.
- Global heap/direct memory budget cho operation.
- Queue byte budget và active byte budget.
- Expanded/decoded bytes limit ở từng pipeline stage.

Byte reservation nên được acquire trước khi materialize payload lớn và release khi ownership kết thúc. Nếu payload tăng trong streaming, reserve phần tăng thêm trước khi đọc/cấp phát chunk tiếp theo.

### Không dùng estimate làm hard guarantee

Estimate retained bytes có thể sai do object graph, duplicate buffers, parser overhead và allocator. Kết hợp conservative estimate, hard per-stage byte caps và telemetry. Khi actual usage vượt estimate, reserve thêm hoặc dừng operation; không tiếp tục allocate vô hạn.

## 17. Fairness cho connection pools

Một connection pool chung có thể bị một tenant chiếm toàn bộ connection trong thời gian dài. Các lựa chọn:

- Per-tenant concurrent lease cap.
- Per-destination bulkhead.
- Weighted semaphore trước pool acquire.
- Separate pool/client cho workload có isolation requirement mạnh.
- Max lease duration hoặc query/request deadline.
- Admission theo pool pending wait và active/idle state.

Separate pool tăng isolation nhưng có thể làm fragmentation: pool A hết connection trong khi pool B idle, tổng connection server lại tăng. Dùng pool riêng chỉ khi có nhu cầu isolation rõ và tổng max connections đã được tính.

Với HTTP/2/gRPC, connection có thể multiplex stream; fair share thường cần giới hạn concurrent streams hoặc request permits, không chỉ socket count.

## 18. Không giữ resource trong lúc chờ scheduler

Task đang chờ nên giữ metadata nhỏ và payload bounded, không giữ connection lease hoặc file handle nếu chưa cần:

- Enqueue operation trước, lấy connection khi worker thực sự bắt đầu.
- Không mở file/temp file trước khi có disk quota và worker slot.
- Không giữ semaphore permit trong backoff hoặc delayed retry.
- Không giữ direct buffer sau khi consumer đã xong.
- Khi task bị drop/reject/expire, release byte reservation và payload ownership.

Đây là điểm quan trọng để fairness có hiệu quả: một tenant không thể giữ tài nguyên bằng cách enqueue nhiều task rồi chờ lâu.

## 19. Fairness theo disk, file descriptors và sockets

Resource hệ điều hành cũng cần quota:

| Resource | Fairness/isolation policy |
|---|---|
| File descriptors | Per-workload open-file cap, global FD headroom, close idle handles |
| Temp disk | Per-tenant bytes/files quota, TTL cleanup, global disk reserve |
| Sockets | Per-destination connection cap, per-tenant stream/concurrency cap |
| Ephemeral ports | Reuse persistent client, rate-limit connection creation, avoid churn |
| Native memory | Per-class direct buffer budget, allocator metrics, bounded in-flight buffers |

Không phải mọi FD đều có thể gắn tenant trực tiếp; một shared client socket có thể phục vụ nhiều tenant. Quota cần đặt ở layer có ownership thực tế, ví dụ concurrent streams hoặc request permits.

## 20. Fairness giữa interactive và background work

Background tasks thường có thể defer, interactive request thì có deadline ngắn. Dùng workload class riêng:

- Interactive: latency-sensitive, bounded queue ngắn, reject nhanh khi hết capacity.
- Background: queue durable/bounded, concurrency thấp, pause khi interactive saturation tăng.
- Bulk: batch size và worker count giới hạn, có thể chia nhỏ.
- Best effort: drop/coalesce khi capacity thiếu.

Background không nên dùng chung unbounded executor với request thread. Nếu share pool, interactive traffic có thể bị queue bulk chắn phía trước; dùng bulkhead hoặc scheduler theo class.

## 21. Work-conserving scheduling

Work-conserving scheduler không để worker idle nếu có task đủ điều kiện chờ, kể cả khi quota mềm của một nhóm đã dùng hết nhưng nhóm khác không có demand. Tuy nhiên, hard quota và reserved share vẫn phải giữ.

Ví dụ tenant A có soft share 40 permits nhưng chỉ dùng 10; tenant B có soft share 30 và đang cần 40. Scheduler có thể cho B mượn 10 phần dư của A, nhưng nếu A có demand mới thì phải ngừng admission mới của B hoặc drain theo policy.

Borrowing cần xác định:

- Capacity nào được mượn và capacity nào reserved cứng.
- Có preemption không hay chỉ áp dụng khi permit được release.
- Thời gian tối đa được giữ borrowed permit.
- Cách xử lý khi owner quota quay lại.
- Cách bảo đảm tổng global cap không bị vượt.

Không preempt connection hoặc transaction đang chạy nếu không có semantics an toàn; thường ngừng admission mới và chờ lease hiện tại hoàn tất.

## 22. Isolation bằng bulkhead

Bulkhead chia tài nguyên thành vùng để failure hoặc traffic spike ở một nhóm không chiếm hết capacity:

- Executor riêng cho blocking I/O và CPU-heavy work.
- Semaphore riêng theo downstream.
- Queue/byte budget riêng cho background/bulk.
- Connection pool riêng cho dependency có isolation requirement.
- Per-tenant concurrency cap.

Bulkhead giảm blast radius nhưng làm tăng overhead và có thể để capacity nhàn rỗi trong một partition. Kết hợp reserved share và borrowable capacity khi phù hợp.

## 23. Fairness khi có nhiều replica

Per-process quota nhân theo số replica. Nếu mỗi replica cho tenant A 20 permits và service có 10 replica, aggregate cap có thể thành 200 permits. Khi autoscaling, share cũng thay đổi.

Chiến lược:

- Chia quota global theo replica count và cập nhật khi scale.
- Dùng gateway hoặc distributed quota coordinator.
- Áp destination-side limit nếu downstream hỗ trợ.
- Có local emergency cap khi coordinator lỗi.
- Dùng consistent hashing/partitioning khi tenant affinity phù hợp.
- Tính rollout surge và old/new replica overlap.

Distributed limiter là dependency và cần timeout, failure policy, metrics, clock/consistency assumptions. Fail-open có thể gây overload; fail-closed có thể làm service ngừng nhận traffic. Local fallback phải có hard cap.

## 24. Distributed fairness và approximate accounting

Đảm bảo fairness chính xác trên toàn fleet thường tốn coordination và latency. Nhiều hệ thống dùng approximate quota:

- Mỗi replica nhận một lease quota ngắn hạn từ coordinator.
- Replica dùng quota local không cần round-trip mỗi request.
- Quota được refresh định kỳ và có expiry.
- Khi replica mất liên lạc, nó dừng cấp quota mới hoặc chuyển sang local conservative cap.

Approximate quota có thể tạm vượt nhẹ trong lúc lease overlap hoặc replica membership thay đổi. Nếu downstream hard limit tuyệt đối, cần enforcement cuối cùng ở gateway/dependency hoặc quota phân chia có safety margin.

## 25. Fairness và deadline

Fairness không có nghĩa giữ task vô thời hạn để chờ lượt. Task phải có deadline/TTL:

- Loại task đã hết deadline trước khi schedule.
- Ưu tiên task còn đủ thời gian hữu ích, không chỉ task cũ nhất.
- Không giữ worker/connection permit trong lúc chờ lượt.
- Nếu quota không đủ trước deadline, reject/defer theo contract.
- Aging chỉ áp dụng cho task còn hợp lệ.

Với task có SLA khác nhau, weighted fair scheduling có thể dùng deadline class làm một input nhưng không thay thế deadline enforcement. Một task P0 đã hết deadline vẫn có thể cần fail fast thay vì chạy.

## 26. Priority inversion và lock contention

Priority inversion xảy ra khi tác vụ ưu tiên cao phải chờ resource/lock do tác vụ ưu tiên thấp giữ. Ví dụ low-priority background task giữ mutex lâu; request interactive không thể tiếp tục dù CPU còn trống.

Giảm rủi ro:

- Giữ critical section ngắn và không gọi network/database khi đang giữ lock.
- Tránh lock dùng chung giữa workload classes nếu có thể.
- Dùng immutable snapshot hoặc message passing khi phù hợp.
- Không giữ lock trong khi chờ queue, semaphore hoặc future.
- Đo lock wait time và contention.
- Với platform/runtime hỗ trợ priority inheritance, hiểu rõ giới hạn và không giả định JVM tự giải quyết mọi priority inversion.

Java thread priority không phải cơ chế đảm bảo business-level priority hoặc fair scheduling. Không dựa vào `Thread.setPriority()` để cách ly tenant.

## 27. Fairness và lock/semaphore ordering

Fair lock có thể giảm starvation nhưng thường giảm throughput và không bảo đảm fairness xuyên nhiều lock/resource. `ReentrantLock(true)` ưu tiên thread chờ lâu hơn khi lock được cấp, nhưng scheduler OS và các lần reentrant acquisition vẫn ảnh hưởng behavior.

Không giữ một fair lock trong lúc thực hiện I/O. Nếu cần multi-resource reservation, giữ lock trong đoạn check-and-reserve ngắn, sau đó release trước khi thực thi task. Thứ tự lock nhất quán để giảm deadlock risk.

## 28. Adaptive weights và quota changes

Weight/quota có thể thay đổi theo service tier, hợp đồng hoặc vận hành, nhưng không nên dao động theo từng request.

Quy tắc:

- Weight thay đổi qua control plane có version/audit.
- Giới hạn min/max weight và tổng reserved share.
- Thay đổi dần để tránh làm queue reordering đột ngột.
- Khi giảm quota, không revoke permit đang dùng nếu resource không thể preempt an toàn.
- Không để một tenant tự nâng weight qua request metadata.
- Có fallback policy khi config refresh thất bại.

Adaptive controller có thể giảm background weight khi interactive latency tăng, nhưng phải có hysteresis và hard safety limits. Không dùng metric nhiễu làm weight thay đổi liên tục.

## 29. Observability cho fairness và isolation

Đo theo workload class, tenant tier và resource dimension. Tránh label raw user ID hoặc tenant ID có cardinality vô hạn; có thể aggregate top-N, tier hoặc bucket.

| Metric | Ý nghĩa |
|---|---|
| Resource usage by tenant/class | Bytes, permits, connections hoặc worker time mỗi nhóm |
| Granted vs requested share | Mức đáp ứng quota/weight |
| Queue wait by class | Nhóm nào chờ lâu |
| Oldest task age | Starvation/stale backlog |
| Rejection by quota reason | Hard cap, tenant cap, deadline, destination cap |
| Active concurrency | Operation đang giữ permits |
| CPU/worker time by class | Cost thực tế của từng nhóm |
| In-flight bytes by tenant/class | Memory fairness |
| Connection lease duration | Nhóm nào giữ pool lâu |
| Borrowed capacity | Capacity mềm đang được nhóm khác mượn |
| Priority promotion/aging | Số task được nâng mức ưu tiên |
| Starvation duration | Thời gian nhóm có demand nhưng không được phục vụ |
| p95/p99 by workload class | Chất lượng dịch vụ tương đối |

### Fairness index

Jain's fairness index có thể dùng để quan sát mức cân bằng giữa các nhóm có cùng điều kiện được phục vụ:

\[
J(x) = \frac{(\sum_i x_i)^2}{n \times \sum_i x_i^2}
\]

Giá trị gần 1 biểu thị phân bổ gần đều theo metric đã chọn. Tuy nhiên, chỉ số này không nói equal share có đúng policy hay không; nếu tenant có weight khác nhau, cần chuẩn hóa `x_i` theo share mục tiêu trước khi so sánh. Không dùng một fairness index tổng hợp để che giấu saturation ở resource cụ thể.

## 30. Quy trình điều tra noisy neighbor hoặc starvation

1. Xác định tenant/workload class đang bị ảnh hưởng và resource dimension liên quan.
2. So sánh requested, granted, active, queued và rejected theo nhóm.
3. Xem cost distribution: bytes, CPU time, connection hold time và task duration.
4. Kiểm tra global cap, per-tenant quota, weight và reserved share.
5. Xác định có strict priority hoặc queue ordering gây starvation không.
6. Kiểm tra task stale, deadline, cancellation và retry backlog.
7. Xem resource đang bị giữ trong lúc queue/backoff hay không.
8. Kiểm tra fairness của semaphore/lock và contention time.
9. Đối chiếu per-process với fleet-wide usage khi autoscaling.
10. Thử điều chỉnh weight/quota hoặc tách bulkhead trong load test trước khi rollout.

Không tăng quota của một tenant nếu global capacity hoặc downstream không đủ. Nếu tenant dùng vượt hợp đồng, áp policy/quota; nếu workload quan trọng bị starvation do scheduler, sửa scheduling semantics.

## 31. Kiểm thử fairness và isolation

Test nên bao gồm:

1. Hai tenant cùng tải với equal weight.
2. Tenant có weight 5:3:2 và demand luôn đủ.
3. Một tenant idle để xác minh work-conserving borrowing.
4. Tenant burst lớn cạnh tranh với tenant tải nhỏ.
5. Task cost biến thiên lớn để so sánh round-robin và DRR/WFQ.
6. P0 liên tục đến để kiểm tra P1/P2 starvation.
7. Aging với task hết deadline và task còn deadline.
8. Byte budget khi một tenant gửi payload lớn.
9. Connection pool lease dài và per-destination caps.
10. CPU-bound và blocking I/O workload chạy đồng thời.
11. Multi-resource reservation rollback khi một permit thất bại.
12. Cancellation/rejection/shutdown để xác minh release đúng một lần.
13. Autoscaling thay đổi replica count và fleet quota.
14. Distributed limiter unavailable và local fallback.
15. Lock contention/priority inversion trong workload hỗn hợp.

Đo throughput hữu ích, p95/p99 theo tenant/class, granted share so với target, oldest wait, starvation duration, heap/direct memory, CPU time, connection hold time và rejection reason. Kiểm tra tổng resource usage vẫn dưới global hard cap.

## 32. Ví dụ tổng hợp: API interactive và report batch

Một service có 80 worker slots và 60 database connections. Nó phục vụ interactive API cho nhiều tenant và report export chạy nền. Report có thể giữ worker và DB connection lâu hơn request interactive.

Thiết kế:

1. Giữ global hard cap 80 workers và không cho mọi class dùng toàn bộ cap cùng lúc.
2. Reserve 20 worker slots cho interactive; phần còn lại được chia weighted giữa interactive và batch theo demand.
3. Giới hạn batch tối đa 12 active jobs và 8 DB leases; interactive có destination permits riêng trong tổng 60 connection.
4. Áp per-tenant active cap và in-flight byte budget để một tenant không chiếm hết report workers.
5. Scheduler dùng weighted fair/DRR cho tenant có report cost khác nhau.
6. Background queue bounded theo count và bytes; không giữ DB lease khi task còn chờ.
7. Nếu interactive latency tăng, giảm batch admission trước; không revoke transaction đang chạy.
8. Nếu batch không có demand, interactive có thể mượn phần shared capacity còn trống trong global cap.
9. Task batch có deadline/TTL; task hết hạn được bỏ và reservation release.
10. Theo dõi queue wait, DB lease duration, worker time, in-flight bytes và share theo tenant.

Giới hạn database connection phải tính cả connection khác trong service và replica khác. Nếu mỗi replica có pool 60 và có 10 replica, database có thể thấy tới 600 connections; local fairness không tự tạo fleet-wide protection.

## 33. Checklist review

Khi review fairness/isolation, hãy kiểm tra:

1. Nhóm fairness là tenant, workload class, route hay destination?
2. Resource được chia là CPU, bytes, worker time, connection time, FD hay disk?
3. Cost estimate có phản ánh task size và hold duration không?
4. Có global hard cap, per-class quota và per-tenant quota không?
5. Reserved share và borrowable capacity được phân biệt rõ không?
6. Borrowing có preemption không; nếu không, policy drain/stop admission thế nào?
7. Scheduler có work-conserving khi một nhóm idle không?
8. Priority/aging có thể gây starvation hoặc vượt hard cap không?
9. Có fairness theo bytes/cost thay vì chỉ request count không?
10. CPU-bound, blocking I/O và background work có isolation phù hợp không?
11. Connection/file/socket/buffer ownership có bị giữ trong lúc chờ không?
12. Per-process quota có nhân theo replica count không?
13. Distributed quota có fallback và hard local cap không?
14. Có metric granted share, queue wait, starvation, borrowed capacity và resource hold time không?
15. Load test có noisy neighbor, unequal cost, idle borrowing và autoscaling scenarios không?
16. Rejection/cancellation/shutdown có release reservation đúng một lần không?

## 34. Những điểm cần ghi nhớ

- Fairness phân bổ capacity theo policy; không nhất thiết chia đều số request.
- Isolation giới hạn blast radius; fairness giúp các nhóm có demand được chia sẻ theo weight/quota.
- Một request có thể tiêu thụ nhiều loại resource; count-based fairness không đủ khi cost khác nhau.
- Dùng hierarchical quotas, hard caps, reserved share và borrowable soft share với semantics rõ.
- Weighted fair scheduling, DRR hoặc max-min fairness phù hợp hơn round-robin thuần khi cost biến thiên.
- Strict priority có thể gây starvation; dùng reserved share, weighted service hoặc aging có cap.
- Fair semaphore/lock chỉ tác động ordering ở phạm vi primitive, không bảo đảm business-level tenant fairness.
- Tách CPU-bound, blocking I/O và background workload; tổng threads/queues vẫn phải bounded.
- Áp byte budget và per-tenant concurrency cho heap/direct memory/connection pools.
- Không giữ connection lease, file handle hoặc permit trong lúc task chỉ đang chờ/backoff.
- Work-conserving borrowing tận dụng capacity nhàn rỗi nhưng không được vượt global hard cap.
- Per-process quota nhân theo replica count; dependency quan trọng có thể cần fleet-wide quota.
- Theo dõi granted share, resource cost/hold time, queue wait, starvation và p95/p99 theo workload class.

Ưu tiên và phân bổ công bằng giúp nhiều tác vụ chia sẻ CPU, memory, threads, sockets và connection pools mà không để một workload lấn át toàn service. Khi quota phân cấp, scheduler xét cost thực, starvation được kiểm soát và capacity nhàn rỗi được mượn theo policy, hệ thống vừa giữ được isolation vừa tận dụng tài nguyên hiệu quả.
