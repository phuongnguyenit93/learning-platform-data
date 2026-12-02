# Hàng đợi có giới hạn và chính sách khi đầy

Trong một pipeline **DATA_PROCESSING**, nguồn dữ liệu có thể tạo ra bản ghi nhanh hơn khả năng chuẩn hóa, lọc, biến đổi, join, gom nhóm, tổng hợp hoặc ghi kết quả. Nếu cứ tiếp nhận mọi bản ghi vào bộ nhớ, hàng đợi sẽ lớn dần, độ trễ tăng, JVM phải dành nhiều thời gian cho GC, rồi có thể gặp `OutOfMemoryError`. Khi đó một vấn đề tốc độ ban đầu có thể biến thành **mất dữ liệu, xử lý trùng hoặc checkpoint sai** sau khi hệ thống khởi động lại.

**Hàng đợi có giới hạn** (*bounded queue*) đặt một mức chứa tối đa cho các phần việc đang chờ. Nhưng bản thân dung lượng không quyết định điều gì xảy ra khi hàng đợi **đã đầy**. Một hệ thống có thể chặn producer, chờ có giới hạn, từ chối nhận, giảm tốc upstream, đẩy sang kho bền vững, gộp thay thế những bản cập nhật cũ hoặc bỏ bớt dữ liệu không bắt buộc — mỗi lựa chọn có **hệ quả nghiệp vụ khác nhau**.

Bài thuộc chương **Điều tiết tải** này giải thích cách thiết kế hàng đợi, lựa chọn chính sách khi đầy, kiểm soát dòng vào và bảo toàn kết quả xử lý bằng **Java Collections, Java 17, Stream API**, trong **batch, micro-batch, streaming và môi trường phân tán**. Trọng tâm là giữ đúng các hợp đồng về bản ghi, thứ tự, trạng thái, cửa sổ thời gian, lỗi, replay, backpressure và checkpoint — không chỉ ngăn ứng dụng hết RAM.

## 1. Hàng đợi là ranh giới giữa hai tốc độ

Một pipeline có thể được nhìn như sau:

~~~mermaid
flowchart LR
    A[Nguồn / producer] --> B[Validate và admission]
    B --> C[Bounded queue]
    C --> D[Workers: transform / join / aggregate]
    D --> E[Sink / database]
    C -- đầy --> F{Chính sách}
    F --> G[Chờ / giảm tốc nguồn]
    F --> H[Từ chối có tín hiệu]
    F --> I[Spill / durable backlog]
    F --> J[Coalesce / drop theo hợp đồng]
~~~

Hàng đợi là vùng đệm giữa **tốc độ vào** và **tốc độ phục vụ**. Giả sử:

- Producer đưa vào trung bình `1.200 bản ghi/giây`.
- Các worker và sink cùng nhau hoàn thành bền vững tối đa `1.000 bản ghi/giây`.
- Hàng đợi chứa tối đa `5.000 bản ghi`.

Nếu tốc độ duy trì ổn định và hàng đợi ban đầu rỗng, mức tăng xấp xỉ:

~~~text
backlogGrowth = arrivalRate - sustainableServiceRate
              = 1.200 - 1.000
              = 200 bản ghi/giây

timeUntilFull ≈ queueCapacity / backlogGrowth
              = 5.000 / 200
              = 25 giây
~~~

Đây là **ước lượng khi tốc độ không đổi**, không phải SLA. Trong thực tế bản ghi có kích thước khác nhau, xử lý có độ trễ biến thiên, sink có thể tắc từng đợt và nhiều worker tranh chấp tài nguyên. Nếu nguồn cứ chạy nhanh hơn năng lực đầu-cuối trong thời gian dài, **không có kích thước hàng đợi hữu hạn nào tự khắc phục được sự mất cân bằng**.

**Mục tiêu đúng:** cho pipeline chịu được các **đỉnh tải ngắn hạn** trong ngân sách tài nguyên, đồng thời đưa ra phản ứng minh bạch nếu quá tải kéo dài.

## 2. Phân biệt bounded queue, backpressure và load shedding

Ba khái niệm liên quan nhưng không đồng nhất.

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| **Bounded queue** | Được giữ bao nhiêu phần việc đang chờ? | Chứa nhiều nhất 2.000 event |
| **Backpressure** | Làm sao báo phía tạo dữ liệu giảm/dừng tốc độ? | Không cấp thêm demand; tạm dừng poll; blocking offer |
| **Load shedding** | Dữ liệu nào được phép **không xử lý** khi không đủ năng lực? | Bỏ mẫu telemetry không bắt buộc theo chính sách |
| **Admission control** | Có chấp nhận phần việc ngay từ đầu không? | Từ chối yêu cầu mới với tín hiệu retry |
| **Rate limiting** | Giới hạn tốc độ đầu vào bằng cách nào? | Token bucket 800 request/giây |
| **Bulkhead/concurrency limit** | Có bao nhiêu tác vụ chạy đồng thời? | Tối đa 16 lookup cùng lúc |
| **Durable buffering** | Phần việc đã nhận có sống qua crash không? | Log/queue bền vững với retention |

Một queue có capacity = 2.000 giúp tránh giữ 10 triệu phần tử **trong queue đó**, nhưng không tạo backpressure nếu producer tiếp tục nhân hàng nghìn `CompletableFuture` ở nơi khác. Tương tự, một queue bounded ở consumer **không giới hạn** buffer của HTTP client, broker fetch cache, retry queue, staging results hay output buffers.

### Bounded ở đâu?

Một pipeline có thể có nhiều điểm phát sinh backlog:

~~~text
Broker/log
  -> network fetch buffer
  -> decode/parse queue
  -> transform executor queue
  -> async lookup in-flight
  -> join/window state
  -> sink write queue
  -> retry/DLQ backlog
~~~

Giới hạn một queue nhưng để các tầng còn lại tăng không giới hạn chỉ **dời vấn đề bộ nhớ** sang vị trí khác. Cần xác định toàn bộ số bản ghi/byte đang **chờ**, **đang chạy**, **đang retry** và **đã commit**.

## 3. Hàng đợi đầy là điều kiện dự kiến, không phải ngoại lệ hiếm

Ngay cả khi năng lực trung bình của consumer lớn hơn tốc độ producer, một spike ngắn vẫn có thể làm đầy queue.

Ví dụ worker bình thường xử lý 1.000 events/s, nhưng sink dừng 10 giây vì failover; trong khoảng đó producer vẫn đưa tới 800 events/s. Nếu không còn output nào hoàn tất thì backlog tăng khoảng 8.000 events. Một queue 5.000 không chứa đủ toàn bộ spike.

Đưa ra **chính sách khi đầy** trước khi triển khai:

1. Producer có thể **chờ** bao lâu?
2. Có phải trả kết quả ngay cho upstream không?
3. Nguồn có thể **replay** dữ liệu chưa nhận không?
4. Bản ghi có được **bỏ/gộp** mà không vi phạm hợp đồng?
5. Khi từ chối, upstream có nhận được tín hiệu **rõ ràng và đủ thông tin để retry** không?
6. Khi xử lý lỗi, có làm nghẽn những bản ghi/khóa khác không?
7. Khi queue có chỗ trống lại, consumer có an toàn để tiếp tục từ checkpoint không?

Một chính sách là **thành phần của tính đúng dữ liệu**, không đơn thuần là tuning JVM.

## 4. Kích thước queue theo số phần tử không phải giới hạn bộ nhớ theo byte

Java `ArrayBlockingQueue<>(1000)` cho biết số **tham chiếu phần tử** tối đa trong queue. Nó **không** cam kết mỗi phần tử chiếm cùng lượng RAM.

Ví dụ:

- 1.000 message nhỏ, mỗi payload khoảng 200 byte: dữ liệu thô khoảng 200 KB.
- 1.000 message lớn, mỗi payload khoảng 1 MiB: dữ liệu thô khoảng 1 GiB.
- DTO chứa String, List, JSON tree, tham chiếu tới object gốc và metadata có thể làm heap thực tế lớn hơn payload thô.
- Một phần tử duy nhất có thể giữ một Map chứa hàng triệu entry; `size()==1` không có nghĩa dùng ít bộ nhớ.

Mô hình ước lượng:

~~~text
queueMemory ≈ sum(retainedBytes(element_i))
              + queueStructureOverhead

processMemory ≈ queueMemory
                + inFlightWorkingSet
                + keyedState
                + readWriteBuffers
                + runtimeAndGCMargin
~~~

Nếu nghiệp vụ có payload biến thiên mạnh, nên có **giới hạn số bản ghi lẫn số byte**. Ví dụ dùng budget theo byte với semaphore/weighted permits hoặc một bộ điều phối có khả năng quản lý memory footprint; phải định nghĩa quy tắc khi kích thước một record **lớn hơn toàn bộ budget**.

### Không giữ raw payload khi không cần

Sau khi validate/normalize, có thể lưu một DTO nhỏ trong queue thay vì cả JSON tree, file attachment hoặc reference tới buffer mạng. Nhưng đừng xóa trường gốc cần cho audit hoặc correction trước khi đã lưu an toàn ở nơi khác.

Một bounded queue giúp giảm áp lực bộ nhớ chỉ khi dữ liệu giữ trong queue và **mọi biến liên quan** đều có vòng đời rõ ràng.

## 5. Tính queue capacity: đỉnh tải, độ trễ và độ bền

Gọi:

- `λ`: tốc độ đến được **chấp nhận** vào hệ thống (records/s).
- `μ`: tốc độ xử lý **thành công tới điểm hoàn tất theo hợp đồng** (records/s).
- `B`: độ dài queue, không tính in-flight nếu báo riêng.
- `C`: dung lượng tối đa.
- `T`: thời gian một đỉnh tải hoặc một sự cố sink kéo dài.

Với tốc độ gần hằng số và `λ > μ`, backlog tăng xấp xỉ `(λ-μ)T`, tới khi đạt capacity. Để chịu một spike dài `T`, cần xét:

~~~text
requiredFreeSlots ≳ max(0, λ - μ) × T + safetyMargin
~~~

Đây là **ước lượng sơ bộ**. Cần tính peak/burst, phân phối kích thước, retry, latency và throughput thực. Nếu queue ban đầu đã chứa nhiều record, dùng **capacity còn trống**, không dùng toàn bộ `C`.

### Little's Law

Ở **trạng thái ổn định**, nếu xác định rõ phạm vi hệ thống và các giả định tương ứng:

~~~text
L = λ × W
~~~

Trong đó `L` là số công việc trung bình **trong phạm vi đo**, `λ` là throughput hoàn tất ổn định và `W` là thời gian trung bình một công việc ở trong phạm vi đó.

Ví dụ throughput ổn định 800 records/s và thời gian một record **chờ trong queue** trung bình 0,2 giây thì queue length trung bình xấp xỉ 160 records. Nếu `W` bao gồm cả xử lý in-flight thì `L` phải bao gồm in-flight, không chỉ queue.

**Không áp dụng máy móc Little's Law cho hàng đợi đang tăng mãi vì quá tải.** Khi nguồn nhiều hơn năng lực xử lý kéo dài, hệ thống không ở trạng thái ổn định thích hợp để suy queue size từ thời gian chờ trung bình.

### Capacity không bảo đảm latency

Một queue rất lớn có thể làm request **không bị từ chối ngay**, nhưng phải chờ hàng phút hoặc hàng giờ. Nếu nghiệp vụ yêu cầu phản hồi trong 2 giây, để message chờ 10 phút rồi xử lý vẫn vi phạm SLA. Cần giới hạn **queue wait time / deadline** bên cạnh capacity.

## 6. Các chính sách khi queue đầy

| Chính sách | Cách hoạt động | Phù hợp khi | Rủi ro/cảnh báo |
|---|---|---|---|
| **Block vô hạn** | Producer chờ đến khi có chỗ | Nguồn có thể bị chặn an toàn | Deadlock, giữ connection/thread vô hạn |
| **Block có timeout** | Chờ tối đa khoảng đã định | Cho phép hấp thu burst ngắn | Khi hết giờ vẫn phải quyết định reject/retry |
| **Reject/fail fast** | Từ chối ngay và trả tín hiệu | Upstream retry/durable log, deadline ngắn | Nếu upstream coi là ACK thì mất dữ liệu |
| **Retry later / pause** | Không lấy thêm hoặc không ACK nguồn | Broker/stream có thể replay | Backlog ngoài hệ tăng, retention cần đủ |
| **Caller-runs** | Thread submit tự thực hiện task | Có thể làm chậm upstream | Không phù hợp mọi thread; khi executor shutdown có thể bỏ task |
| **Drop newest** | Loại phần việc mới đến | Telemetry best effort có thỏa thuận | Mất event, sai count/window nếu nghiệp vụ cần đủ |
| **Drop oldest** | Đuổi phần tử cũ để nhận mới | Trạng thái hiển thị chỉ cần mới nhất | Phá thứ tự, mất delta hoặc tác vụ chưa ACK |
| **Coalesce by key** | Gộp/cập nhật phần việc cùng key | Full-state snapshot latest-value | Không hợp lệ với delta/events cần giữ đủ |
| **Sampling** | Chọn một phần dữ liệu theo chính sách | Observability/analytics chấp nhận sai số | Kết quả không còn exact, cần metadata sampling |
| **Spill/durable queue** | Ghi phần việc chờ vào disk/log | Muốn không mất và có đủ storage | I/O, retention, commit và replay phức tạp |
| **Shed theo ưu tiên** | Bảo vệ dòng critical, giảm dòng ít quan trọng | Nhiều lớp SLA rõ ràng | Starvation, fairness và audit phần bị bỏ |

**Không có chính sách “tốt nhất” tuyệt đối.** Với event kế toán, thanh toán hoặc DELETE làm thay đổi trạng thái hiện tại, **bỏ message im lặng thường không được chấp nhận**. Với telemetry mẫu chỉ phục vụ biểu đồ gần đúng, sampling hoặc drop có thể đúng nếu được ghi rõ tỷ lệ và cách diễn giải.

### Bảng quyết định theo hợp đồng dữ liệu

| Loại dữ liệu | Chính sách thường ưu tiên | Điều kiện |
|---|---|---|
| Thanh toán/audit append-only | Không ACK trước commit; pause/retry/durable backlog | Event ID ổn định, retention và idempotent sink |
| UPSERT trạng thái thiết bị | Coalesce latest theo key **nếu** không cần mọi chuyển trạng thái | Version/sequence đáng tin, không có delta ẩn |
| Hệ thống cảnh báo critical | Reject upstream có retry hoặc durable handoff | Deadline, thứ tự ưu tiên và trách nhiệm xử lý rõ |
| Log debug không quan trọng | Drop/sample có metrics | Không dùng để kiểm toán tính đầy đủ |
| API synchronous có SLA | Timeout admission/fail fast | Client có cách retry/circuit breaker, không ACK giả |
| Job batch có thể chạy lại | Pause scheduler, giới hạn chunk/in-flight | Input snapshot bất biến, retry idempotent |

## 7. Chặn vô hạn, chờ có hạn và từ chối ngay trong Java

Java `BlockingQueue` có những API với ngữ nghĩa khác nhau:

| Phương thức | Khi queue đầy | Khi có chỗ | Lưu ý |
|---|---|---|---|
| `add(e)` | Ném `IllegalStateException` | Thêm phần tử | Không dùng như cơ chế backpressure |
| `offer(e)` | Trả `false` ngay | Thêm, trả `true` | Thích hợp fail-fast |
| `put(e)` | Chờ cho đến khi có chỗ hoặc bị interrupt | Thêm phần tử | Có thể block vô hạn |
| `offer(e, timeout, unit)` | Chờ tối đa deadline, rồi trả `false` | Thêm, trả `true` | Có thể ném `InterruptedException` |
| `take()` | Nếu rỗng thì chờ | Lấy phần tử | Cần shutdown/cancellation policy |
| `poll()` | Trả `null` khi rỗng | Lấy phần tử | Không phân biệt rỗng tạm thời với EOF |
| `poll(timeout, unit)` | Chờ có hạn, quá hạn trả `null` | Lấy phần tử | Hữu ích cho vòng consumer có tín hiệu kết thúc |

Trên `ArrayBlockingQueue`, kích thước được đặt lúc tạo queue và không tự tăng. Một `put` bị block có thể giữ thread, HTTP request hoặc transaction của producer quá lâu. Một `offer(timeout)` cho phép đặt giới hạn thời gian chờ, nhưng **cần xử lý `false`** thay vì làm như sự kiện đã được tiếp nhận.

### Ví dụ ngữ nghĩa ngắn

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

BlockingQueue<String> queue = new ArrayBlockingQueue<>(1);

System.out.println(queue.offer("E1"));                  // true
System.out.println(queue.offer("E2"));                  // false
System.out.println(queue.offer("E2", 10, TimeUnit.MILLISECONDS));
                                                       // false nếu E1 chưa được lấy
System.out.println(queue.take());                       // E1
System.out.println(queue.offer("E2"));                  // true
~~~

Đây là đoạn mã **đặt trong method có `throws InterruptedException` hoặc bắt exception**; thời gian 10 ms là minh họa, không phải con số cấu hình khuyến nghị. Trong thử nghiệm thực, một thread consumer khác có thể lấy phần tử giữa hai lần `offer` nên kết quả phải hiểu theo trạng thái đồng thời.

## 8. Block không phải lúc nào cũng tạo backpressure hữu ích

Nếu một producer chạy trong thread riêng chỉ có nhiệm vụ đọc dữ liệu và có thể tạm dừng, `put` có thể là cơ chế đơn giản. Nhưng block có thể nguy hiểm khi producer đang giữ tài nguyên mà consumer cần:

~~~text
Thread A giữ lock L
  -> gọi queue.put(...) trên queue đầy
  -> đợi consumer giải phóng slot

Thread B (consumer)
  -> muốn xử lý record phải lấy lock L
  -> đợi A nhả L

Kết quả: deadlock
~~~

Tương tự, nếu producer là callback trên event loop chỉ có một thread, `put` có thể chặn chính event loop dùng để hoàn tất I/O/tiến độ downstream. Nếu producer là worker trong thread pool đã bão hòa, những consumer/task cần chạy để giải phóng queue có thể không có thread.

**Quy tắc:** không dùng `put` trên một thread/lock mà consumer, broker heartbeat, checkpoint hoặc completion callback phụ thuộc để tiếp tục.

### Deadline và interrupt

Nếu dùng `offer(timeout)`:

- chọn timeout phù hợp **deadline còn lại** của request, không chỉ timeout cố định từng lần;
- phân biệt `false` vì full timeout với `InterruptedException` do hủy/shutdown;
- khi bắt interrupt, thường phải **trả lại cờ interrupt** bằng `Thread.currentThread().interrupt()` trước khi thoát hoặc chuyển lỗi, nếu không rethrow;
- khi timeout, không cố enqueue lần nữa vô hạn mà không có backoff/budget;
- trả tín hiệu rõ cho upstream: `RETRY_LATER`, `THROTTLED` hoặc response status tương ứng.

Không biến trường hợp `false` thành “xử lý thành công” chỉ để giảm error rate.

## 9. Reject: không nhận phải có dấu vết và hợp đồng ACK

Một policy **fail fast** có thể phù hợp khi phía trước đã có **durable source**:

~~~text
Broker record E100
     |
     v
Consumer thử enqueue -> FULL
     |
     +--> KHÔNG ACK / KHÔNG commit vị trí vượt E100
                |
                v
          Pause / retry later
~~~

Nếu queue không nhận E100 nhưng consumer **đã commit next offset** qua E100, bản ghi có thể bị **mất khỏi luồng xử lý** sau restart.

### Những trường hợp từ chối khác nhau

- **Trước khi nhận trách nhiệm:** API trả tín hiệu quá tải; client retry hoặc xử lý theo hợp đồng.
- **Đã ghi vào broker nhưng chưa enqueue worker:** broker giữ dữ liệu tới khi consumer đọc lại; chưa commit position.
- **Đã ACK nguồn, đưa vào RAM queue:** nếu crash làm mất RAM, dữ liệu có thể mất trừ khi có cơ chế durable ownership khác.
- **Đã ghi vào staging bền vững:** ACK có thể an toàn theo hợp đồng nếu staging đã commit và có quy trình tiếp tục xử lý.
- **Đã xử lý/ghi sink nhưng checkpoint chưa tiến:** replay có thể lặp; sink phải idempotent.

Vì vậy **admitted-to-memory không đồng nghĩa durable-accepted**. Phải xác định chính xác thời điểm hệ thống nhận trách nhiệm không làm mất bản ghi.

### Retry storm

Khi hàng đợi đầy, tất cả client retry ngay lập tức có thể làm tốc độ yêu cầu tăng thêm và khiến queue càng không thoát nghẽn. Cần:

- retry có backoff và jitter;
- hạn mức số lần và deadline;
- tín hiệu `Retry-After` nếu giao thức hỗ trợ;
- circuit breaker hoặc rate limit upstream;
- retry queue có giới hạn và giám sát;
- idempotency key để retry không tạo cùng công việc nghiệp vụ nhiều lần.

**Không tạo một retry queue không giới hạn chỉ để “giải quyết” queue chính có giới hạn.**

## 10. Khi nào được phép drop hoặc coalesce?

### Drop newest

Một event mới bị bỏ nếu queue đầy. Policy này phù hợp với dữ liệu **không bắt buộc đầy đủ**, ví dụ một số mẫu debug đã có quy tắc lấy mẫu. Với doanh thu theo event, drop newest làm sum/count thấp đi, và chưa chắc có thể biết record nào mất nếu không có audit.

### Drop oldest

Khi queue đầy, lấy/bỏ phần tử chờ cũ nhất để tạo chỗ cho phần tử mới. Việc này có thể hợp lý khi queue chứa **ảnh trạng thái hiển thị mới nhất** và các ảnh trước đã lỗi thời. Nhưng nếu các phần tử là delta `+10`, `-3`, `+7` hoặc event vòng đời `CREATED→PAID→REFUNDED`, xóa bản cũ có thể khiến state mất tính hợp lệ.

### Coalesce theo entity key

Ví dụ message:

~~~text
key=D-7, version=10, temperature=20
key=D-7, version=11, temperature=21
key=D-7, version=12, temperature=22
~~~

Nếu downstream **chỉ cần trạng thái đo mới nhất** và version=12 mang **full snapshot**, có thể thay các bản chờ v10/v11 bằng v12, với điều kiện policy chấp nhận mất lịch sử trung gian. Nếu downstream tính số lần vượt ngưỡng hoặc tổng mức biến động, **không** được gộp như vậy.

Cần bảo đảm:

1. Update mới có **thứ tự/version đáng tin**.
2. Gộp **trong phạm vi khóa** đúng tenant/entity.
3. Phần tử đang xử lý và phần tử chờ được phối hợp để không ghi lùi version.
4. Bản ghi bị gộp được tính vào metric/lineage.
5. Việc coalesce không xóa mất DELETE, tombstone hay sự kiện điều khiển cần thiết.
6. Nếu là delta, chỉ gộp khi phép gộp có tính kết hợp và giao hoán được chứng minh.

### Sampling khác với “đếm đủ nhưng xử lý nhanh hơn”

Nếu sampling 10% dữ liệu telemetry, báo cáo phải ghi tỷ lệ/weight và giới hạn thống kê; một count của mẫu **không tự bằng** count tổng. Với cửa sổ cần exact count hay kiểm toán đầy đủ, không dùng sampling/ dropping như một tối ưu không ảnh hưởng correctness.

## 11. Spill xuống đĩa và durable buffering

Khi upstream không thể tạm dừng và event không được phép mất, có thể dùng **bộ đệm bền vững** hoặc hàng đợi trên đĩa/log:

~~~text
Ingress
   |
   v
Durable log / staging  -- ack sau durable commit
   |
   v
Bounded in-memory read buffer
   |
   v
Workers -> transactional/idempotent sink
   |
   v
Commit consumer position
~~~

Giới hạn bộ nhớ nhưng chuyển backlog sang storage bền vững **không xóa rủi ro quá tải**:

- Disk có quota và có thể đầy.
- Append/flush/fsync có giới hạn throughput.
- Log retention có thể hết trước khi consumer theo kịp.
- Replay có thể phát lại bản đã ghi sink.
- Một bản ghi lớn hoặc schema lỗi có thể chặn partition lâu.
- Cần quyết định thao tác ACK khi staging đã commit và khi sink commit.

Nếu hệ dùng broker bền vững sẵn có, thường nên **giữ backlog ở broker và giới hạn poll/in-flight của consumer** hơn là đọc tất cả rồi tự tạo một disk spool không cần thiết.

### Chia mức ưu tiên

Có thể tách hàng đợi `critical` và `best-effort` với quota riêng. Điều này giúp log debug không chiếm hết slot của lệnh thanh toán. Tuy nhiên, ưu tiên tuyệt đối cho dòng critical có thể khiến best-effort **bị đói**; cần fairness, deadline và cảnh báo theo lớp.

Một cách khác là admission token per tenant để một tenant quá tải không làm cả hệ mất khả năng xử lý các tenant còn lại. Khi áp chính sách cho multi-tenant, cần bảo đảm không vô tình cho phép một tenant truy cập dữ liệu/khóa xử lý của tenant khác.

## 12. Chọn cấu trúc Java phù hợp

| Cấu trúc | Có bounded sẵn không? | Đặc điểm |
|---|---|---|
| `ArrayBlockingQueue<>(capacity)` | **Có**, số phần tử cố định | Mảng, FIFO, API block/timeout, tùy chọn fairness |
| `LinkedBlockingQueue<>(capacity)` | **Có** khi truyền capacity | Node-linked; nếu không cấu hình, capacity mặc định rất lớn |
| `LinkedBlockingDeque<>(capacity)` | **Có** khi truyền capacity | Hỗ trợ hai đầu, chú ý chính sách thứ tự |
| `SynchronousQueue<>` | Không lưu phần tử chờ | Handoff trực tiếp producer↔consumer, không phải buffer N>0 |
| `PriorityBlockingQueue<>` | **Không** có bounded capacity thông thường | Có thể tăng bộ nhớ; ưu tiên có thể gây starvation |
| `DelayQueue<>` | **Không** bounded thông thường | Phù hợp delayed scheduling, không thay giới hạn backlog |
| `ConcurrentLinkedQueue<>` | **Không** | Không block, có thể tăng vô hạn |
| `ArrayDeque<>` | Không bounded và không thread-safe | Dùng local sequential, không làm queue concurrent mặc định |
| `Executors.newFixedThreadPool(n)` | Worker count cố định, queue **thực tế không bounded nhỏ** | `LinkedBlockingQueue` mặc định capacity rất lớn |
| `ThreadPoolExecutor` với bounded queue | **Có** theo cấu hình | Kiểm soát pool size, queue, rejection policy |

`ArrayBlockingQueue` có chế độ fairness nếu dùng constructor thích hợp. Fairness có thể cải thiện tính công bằng giữa các thread chờ nhưng có thể giảm throughput; nó **không** tự bảo đảm fairness theo tenant, entity key hoặc event time.

**Tránh nhầm “số worker cố định” với “số công việc đang chờ có giới hạn”.** Một fixed thread pool có 8 thread vẫn có thể xếp hàng hàng triệu `Runnable` nếu queue của executor không được cấu hình bounded.

## 13. Java 17: pipeline một producer, một consumer và queue bounded

Ví dụ dưới đây chạy độc lập bằng **Java 17**, minh họa **`offer(timeout)`**, giới hạn bộ nhớ của queue, phản ứng khi không thể admission, consumer xử lý chậm và tín hiệu nguồn đã kết thúc.

Đặt trong file `BoundedQueueDemo.java`:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public final class BoundedQueueDemo {

    record Event(String eventId, long amountCents) {
        Event {
            if (eventId == null || eventId.isBlank()
                    || amountCents < 0) {
                throw new IllegalArgumentException("Invalid event");
            }
        }
    }

    public static void main(String[] args) throws Exception {
        final int capacity = 3;
        BlockingQueue<Event> queue =
                new ArrayBlockingQueue<>(capacity);

        AtomicBoolean producerFinished = new AtomicBoolean(false);
        AtomicInteger processed = new AtomicInteger();
        ExecutorService consumerPool =
                Executors.newSingleThreadExecutor();

        Future<?> consumer = consumerPool.submit(() -> {
            try {
                while (!producerFinished.get() || !queue.isEmpty()) {
                    Event event = queue.poll(
                            100, TimeUnit.MILLISECONDS);
                    if (event == null) {
                        continue; // Queue rỗng tạm thời.
                    }

                    // Mô phỏng sink chậm; chưa có commit bền vững.
                    Thread.sleep(60);
                    System.out.println("PROCESSED " + event.eventId());
                    processed.incrementAndGet();
                }
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(
                        "Consumer interrupted", interrupted);
            }
        });

        int admitted = 0;
        int rejected = 0;

        try {
            try {
                for (int i = 0; i < 12; i++) {
                    Event event = new Event("E-" + i, 100L + i);

                    // Không chờ mãi khi consumer chậm.
                    boolean accepted = queue.offer(
                            event, 25, TimeUnit.MILLISECONDS);

                    if (accepted) {
                        admitted++;
                    } else {
                        rejected++;
                        // Ví dụ chỉ log REJECTED. Hệ thật phải
                        // giữ record ở nguồn bền vững để retry,
                        // hoặc trả NACK trước khi ACK nguồn.
                        System.out.println(
                                "REJECTED " + event.eventId());
                    }
                }
            } finally {
                producerFinished.set(true);
            }

            // Chỉ đợi consumer sau khi đã báo producer hết đầu vào.
            consumer.get();

            System.out.printf(
                    "ADMITTED=%d PROCESSED=%d REJECTED=%d%n",
                    admitted, processed.get(), rejected);
            if (admitted != processed.get()) {
                throw new IllegalStateException(
                        "Not all admitted events processed");
            }
        } finally {
            producerFinished.set(true);
            consumerPool.shutdownNow();
        }
    }
}
~~~

Mã minh họa **không** có một output cố định vì scheduler có thể cho consumer tiến nhanh hoặc chậm khác nhau. Nhưng trong một lượt chạy kết thúc thành công, các bất biến dưới đây cần đúng:

~~~text
ADMITTED + REJECTED = 12
PROCESSED = ADMITTED
queue.size() <= 3
~~~

**Lưu ý:** bất biến `PROCESSED=ADMITTED` chỉ mô tả ví dụ xử lý trong RAM khi consumer hoàn tất thành công, **không phải chứng minh event đã commit bền vững**. Nếu tiến trình crash, các event admitted nhưng còn trong queue có thể mất. Nếu nguồn đã ACK khi `offer` trả true, hệ thống thật vẫn có nguy cơ mất dữ liệu.

### Những điểm đáng học từ ví dụ

1. `offer` trả `false` rõ ràng khi đầy quá timeout; producer không được coi là thành công.
2. Consumer dùng `poll(timeout)` để quan sát cờ kết thúc; **poll trả null không có nghĩa EOF**.
3. `AtomicBoolean` cung cấp tín hiệu cross-thread; `BlockingQueue` cung cấp đồng bộ cho phần tử được trao.
4. Consumer chậm giả lập bằng `Thread.sleep` **chỉ trong ví dụ kiểm thử**, không phải giải pháp điều tiết tải production.
5. Queue có capacity ba **không giới hạn toàn bộ bộ nhớ**: mọi event khác có thể nằm trong producer, network buffer hoặc nguồn.
6. Ví dụ sử dụng một consumer, nên không có tranh chấp thứ tự commit giữa nhiều worker.
7. `shutdownNow()` chỉ gọi sau khi `consumer.get()` thành công; nếu có lỗi/cancel, cần thiết kế drain/requeue và trách nhiệm với event còn tồn, không chỉ tắt thread.
8. Bộ đếm `admitted` và `rejected` là số event của **một lần chạy mẫu**; trong hệ thật cần metric và trạng thái nguồn/ACK bền vững.
9. Nếu event `E-5` bị từ chối, kết quả cuối của những event **đã nhận** vẫn có thể đúng, nhưng không được gọi là “đã xử lý đủ 12 event” nếu nguồn chưa retry nó.

### Ranh giới ACK là điểm quan trọng nhất

Với dữ liệu từ broker, giả sử consumer đọc được event nhưng chưa enqueue, phải **không commit** vị trí vượt qua nó khi queue đầy. Nếu queue nhận record vào RAM nhưng chưa ghi sink, vẫn phải bảo đảm replay khi crash hoặc dùng staging bền vững. Mã demo không triển khai giao thức này, nên không thể dùng nó nguyên trạng để tiêu thụ dữ liệu tài chính.

## 14. ThreadPoolExecutor: queue đầy và chính sách từ chối tác vụ

Bên cạnh `BlockingQueue` tự quản lý, nhiều ứng dụng dùng executor để chạy song song các công việc parse, transform, HTTP lookup hoặc ghi sink. Cấu hình minh họa:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        2,                      // corePoolSize
        4,                      // maximumPoolSize
        30, TimeUnit.SECONDS,   // keepAliveTime
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.AbortPolicy());
~~~

Khi có task mới, `ThreadPoolExecutor` thường:

1. Tạo worker nếu số thread hiện có chưa đạt `corePoolSize`.
2. Nếu đã đủ core workers, thử **đưa task vào queue**.
3. Nếu queue đầy, tạo thêm worker đến `maximumPoolSize`.
4. Nếu vẫn không thể nhận, áp dụng `RejectedExecutionHandler`.

**Không mặc định executor tạo đủ max workers rồi mới dùng queue.** Trong ví dụ, sau khi có 2 core workers, queue 100 phần tử có thể được sử dụng trước khi pool tăng lên 4 worker.

### Các rejection policy dựng sẵn

| Policy | Khi executor bão hòa | Rủi ro và lưu ý |
|---|---|---|
| `AbortPolicy` | Ném `RejectedExecutionException` | Rõ ràng để NACK/retry; caller phải xử lý |
| `CallerRunsPolicy` | Thread submit tự chạy task nếu executor chưa shutdown | Giảm tốc upstream nhưng có thể block thread quan trọng; shutdown có thể bỏ task |
| `DiscardPolicy` | Bỏ task âm thầm | Rất rủi ro với event nghiệp vụ |
| `DiscardOldestPolicy` | Loại task đầu queue rồi thử đưa task mới | Có thể phá ordering và mất task |

Không chọn `DiscardPolicy` hoặc `DiscardOldestPolicy` chỉ để “hết lỗi” nếu pipeline phải xử lý đủ bản ghi. Mọi chính sách loại bỏ dữ liệu cần hợp đồng nghiệp vụ và metric/audit riêng.

### Java 17: tạo saturation có kiểm soát

Đặt trong file `BoundedExecutorDemo.java`:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Future;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class BoundedExecutorDemo {
    public static void main(String[] args) throws Exception {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                1, 1, 0, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(1),
                new ThreadPoolExecutor.AbortPolicy());

        CountDownLatch firstStarted = new CountDownLatch(1);
        CountDownLatch releaseFirst = new CountDownLatch(1);

        try {
            // Task 1 giữ worker duy nhất.
            Future<?> first = executor.submit(() -> {
                firstStarted.countDown();
                try {
                    releaseFirst.await();
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(e);
                }
                System.out.println("FIRST_DONE");
            });

            firstStarted.await();

            // Task 2 chiếm slot queue duy nhất.
            Future<?> second = executor.submit(
                    () -> System.out.println("SECOND_DONE"));

            // Task 3 bị từ chối vì worker và queue đều đầy.
            try {
                executor.execute(
                        () -> System.out.println("THIRD_DONE"));
                throw new AssertionError("Unexpected acceptance");
            } catch (RejectedExecutionException full) {
                System.out.println("THIRD_REJECTED");
            }

            releaseFirst.countDown();
            first.get();
            second.get();
        } finally {
            releaseFirst.countDown();
            executor.shutdownNow();
        }
    }
}
~~~

Output dự kiến:

~~~text
THIRD_REJECTED
FIRST_DONE
SECOND_DONE
~~~

Bằng `CountDownLatch`, ví dụ chắc chắn task 1 đang giữ worker trước khi submit task 2 và 3. Đây là cách thử saturation có thể tái lập, thay vì hy vọng scheduler ngẫu nhiên gây quá tải bằng `Thread.sleep`.

Mã chỉ minh họa rejection. Trong production, caller phải **NACK, giữ tại nguồn bền vững hoặc đăng ký retry** cho task thứ ba nếu hệ thống đã nhận trách nhiệm xử lý nó.

## 15. CallerRunsPolicy: feedback hữu ích nhưng phải xét thread gọi

Khi pool đầy và chưa shutdown, `CallerRunsPolicy` có thể bắt thread đang gọi `execute` tự thực hiện task. Vì phải xử lý trước khi submit tiếp, producer tạm chậm lại — một hình thức backpressure trực tiếp.

Nhưng caller có thể là:

- **Ingest worker** được phép chạy business work: caller-runs có thể hợp lý.
- **HTTP event loop:** không nên block lâu vì nhiều kết nối khác phụ thuộc thread này.
- **Broker heartbeat/coordinator:** block có thể gây timeout, mất quyền sở hữu partition hoặc rebalance.
- **Thread giữ lock/transaction:** chạy task inline có thể giữ lock quá lâu hoặc tạo deadlock.
- **Thread pool khác đang bão hòa:** caller-runs có thể làm lan truyền starvation.

Với executor đã **shutdown**, `CallerRunsPolicy` không mặc nhiên ném lỗi và có thể bỏ task. Không được coi nó là bằng chứng “mọi task chắc chắn được chạy khi reject”.

Khi cần phản hồi admission rõ ràng, `AbortPolicy` cộng hợp đồng retry/backpressure thường dễ kiểm soát hơn.

## 16. Thứ tự xử lý và checkpoint khi nhiều consumer

Queue FIFO chỉ bảo đảm **thứ tự lấy ra**, không bảo đảm **thứ tự xử lý xong** với nhiều worker:

~~~text
Queue: offset 10 -> 11 -> 12

Worker A lấy 10: ghi sink xong.
Worker B lấy 11: còn đợi reference.
Worker C lấy 12: ghi sink xong trước 11.
~~~

Nếu commit `nextOffset=13` trong khi 11 còn dở dang, restart có thể bỏ qua offset 11.

### Contiguous committed frontier

Giả sử trong một partition các vị trí trước 10 đã an toàn:

~~~text
offset 10: SAFE
offset 11: PENDING
offset 12: SAFE

Checkpoint nextOffset an toàn: 11
Không phải 13.
~~~

Chỉ sau khi 11 an toàn mới được tiến qua 12 nếu không có lỗ khác. Cần bộ theo dõi **frontier không có lỗ** hoặc framework checkpoint có bảo đảm tương ứng.

| Mốc tiến độ | Ý nghĩa |
|---|---|
| Fetched | Broker đã gửi record tới client |
| Admitted | Đã nhận vào queue/worker |
| Processed | Logic đã chạy trong JVM |
| Sink committed | Kết quả bắt buộc đã ghi an toàn |
| Source checkpointed | Vị trí đọc đã commit để phục hồi |

**Admitted-to-RAM không phải durable-accepted.** Nếu đã ACK broker sau enqueue rồi crash trước sink commit, phần tử vẫn có thể mất.

Với event cùng entity có delta state, nhiều worker còn có thể áp dụng version 3 trước version 2. Cần per-key sequencer/state owner hoặc kiểm tra version, không chỉ dựa vào queue FIFO.

## 17. Shutdown, cancellation và phần tử chưa hoàn tất

Không nên gọi `shutdownNow()` rồi coi mọi record đã được xử lý. Chúng có thể ở source fetch buffer, queue, worker in-flight, write buffer, retry queue hoặc đang commit checkpoint.

Một graceful shutdown có thể:

1. **Ngừng admission mới**, pause nguồn.
2. Đợi producer ngừng enqueue theo shutdown deadline.
3. Cho consumer drain queue và in-flight trong thời hạn.
4. Flush/commit sink và quarantine/side output bắt buộc.
5. Commit source position **chỉ đến frontier an toàn**.
6. Với việc chưa xong, xác minh nguồn có thể replay hoặc staging bền vững.
7. Đóng resource và báo rõ nếu deadline hết trước khi drain xong.

### Poison pill cần thiết kế cẩn thận

Một marker `STOP` có thể không enqueue được khi queue đầy. Nếu có 4 consumer mà chỉ gửi 1 marker, 3 consumer có thể chờ mãi. Nếu dùng drop-oldest để nhét marker, có thể mất record thật.

Cần định nghĩa marker không trùng event nghiệp vụ, số consumer cần tín hiệu, cách xử lý khi queue đầy và điều kiện producer đã dừng. Với một consumer, cờ producer-finished kết hợp `poll(timeout)` (như ví dụ trước) là một lựa chọn; nó không thay durable checkpoint/rebalance của hệ streaming.

## 18. Batch: giới hạn chunk đang chạy và đang chờ

Một batch 1 triệu record chia thành 100 chunk 10.000 record. Nếu scheduler submit tất cả rồi preload dữ liệu vào mỗi task, hàng trăm chunk có thể cùng chiếm heap.

~~~text
Manifest: 100 chunk theo source snapshot
                 |
                 v
Admission: tối đa 8 chunk (4 running + 4 waiting)
                 |
                 v
Worker -> commit partial result
                 |
                 v
Release slot -> nhận chunk tiếp theo
~~~

Hợp đồng:

- **Manifest:** danh sách chunk/snapshot có thể tái lập.
- **In-flight limit:** giới hạn chunk đọc nguồn và giữ DTO.
- **Output commit:** stable chunk key, attempt ID và idempotency.
- **Retry:** chunk lỗi không tạo vô hạn task chờ.
- **Global merge:** chỉ khi mọi chunk bắt buộc đã commit.
- **Per-stage limits:** parse, join, tổng hợp và sink có thể có năng lực khác nhau.

Nếu scheduler queue đầy, **không cần bỏ chunk**: giữ ở trạng thái PENDING trong manifest bền vững rồi cấp khi còn slot. Nếu nguồn không replay được, cần staging snapshot trước khi thả quyền sở hữu.

Một record có thể `flatMap` thành 10.000 dòng con; bounded queue tính theo record **trước flatMap** không bảo đảm output còn bounded. Cần giới hạn output/in-flight theo số dòng hoặc byte sau fanout.

## 19. Streaming và micro-batch: giữ backlog tại nguồn có thể replay

Với broker/log bền vững, thường nên giới hạn fetch/admission ở consumer và cho backlog nằm tại nguồn:

~~~text
Durable broker log
   |
   | poll/request có giới hạn
   v
Bounded queue -> stateful processing / window / join
   |
   v
Idempotent/transactional sink
   |
   v
Checkpoint per partition
~~~

Luồng liên tục **không có EOF tổng quát**. Queue tạm rỗng không có nghĩa nguồn đã kết thúc.

### Flow/reactive demand

Java 17 có `java.util.concurrent.Flow`; `Subscription.request(n)` cho phép subscriber báo mức demand. Backpressure thật cần cấp demand phù hợp năng lực xử lý và giải phóng slot, không gọi `request(Long.MAX_VALUE)` rồi giữ mọi event trong buffer không giới hạn.

Demand chỉ có tác dụng nếu publisher tuân thủ protocol. Nó cũng không cung cấp transaction hoặc khôi phục offset nguồn khi JVM crash.

### Micro-batch không phải event-time window

Một micro-batch offsets `[1000,1500)` có thể chứa fact thuộc nhiều event-time windows; một window cũng có thể nhận dữ liệu từ nhiều micro-batch. Khi consumer pause vì queue đầy, **event time không thay đổi**. Watermark/allowed lateness vẫn phải theo source và policy, không tự chuyển event sang window mới do nhận muộn.

**Watermark không phải cách dọn queue**: nếu watermark vượt event chưa đọc rồi loại event đó, kết quả window có thể sai. Cần giám sát source lag, event-time progress và retention của log/state.

## 20. Phân tán: hot partition, fairness và rebalance

Ví dụ minh họa:

~~~text
P0 -> worker A -> 600 events/s
P1 -> worker B -> 500 events/s
P2 -> worker C -> 50.000 events/s  (hot key)
P3 -> worker D -> 400 events/s
~~~

Tăng worker toàn cluster không nhất thiết giải quyết P2 nếu một hot key cần xử lý tuần tự theo version.

Các hướng:

1. Theo dõi queue depth/oldest age **theo partition và worker**.
2. Giới hạn in-flight và checkpoint per partition.
3. Dùng keyed state/repartition đúng ngữ nghĩa; không băm ngẫu nhiên delta cần thứ tự.
4. Local pre-aggregation cho phép toán kết hợp được.
5. Quota/fairness giữa tenant, priority class và partition.
6. Giám sát retention để backlog không vượt khả năng replay.
7. Dự phòng fanout correction từ thay đổi reference của hot key.

### Tổng capacity là tổng các queue

Nếu có 500 partition và mỗi partition queue 10.000 phần tử, lý thuyết có **5 triệu slot**. Cần giới hạn ngân sách toàn cục cùng giới hạn per partition, không chỉ đặt mỗi queue “nhỏ” rồi kết luận cluster đủ RAM.

### Rebalance và zombie worker

Worker A có thể còn phần tử đã fetch khi partition chuyển sang B. B đọc lại từ checkpoint hợp lệ; sink cần chống replay trùng. Nếu A vẫn ghi sau khi mất quyền, cần **fencing/epoch/lease hoặc conditional commit** để hai owner không cùng sửa state. Bounded queue tại mỗi JVM không quản lý ownership giữa các máy.

## 21. Tình huống nghiệp vụ: thanh toán và telemetry cần hai chính sách khác nhau

Hai luồng cùng gặp queue đầy nhưng lựa chọn hợp lý có thể trái ngược nhau.

### A. Thanh toán — không được mất sự kiện

~~~text
payment-events log -> bounded consumer queue
                   -> validate / dedup
                   -> ledger and aggregate sink
                   -> safe partition checkpoint
~~~

Hợp đồng:

- Mỗi `eventId` duy nhất phải tạo **đúng một hiệu quả nghiệp vụ** tại ledger sink, trong phạm vi bảo đảm được xác định.
- Khi hàng đợi đầy, **không ACK/commit** các event chưa hoàn tất. Tạm dừng admission hoặc trả tín hiệu retry.
- Nguồn bền vững giữ sự kiện cho tới khi xử lý; giám sát retention và lag.
- Sink phải chống replay sau crash bằng event ID/transaction hoặc conditional upsert.
- Không drop, sample hoặc coalesce các **delta tài chính** chỉ để giảm queue length.
- Nếu retry/poison message gây nghẽn, có fail/quarantine có kiểm soát, không âm thầm bỏ record.
- Mọi báo cáo doanh thu cần đối soát với source và trạng thái đã commit, không chỉ so số task chạy.

Đẩy toàn bộ backlog từ broker vào `LinkedBlockingQueue` mặc định không có capacity nhỏ làm giảm giá trị của broker: nguy cơ mất dữ liệu từ log bền vững chuyển thành nguy cơ heap overflow ở consumer.

### B. Telemetry chỉ cần snapshot hiện hành

~~~text
device-state events -> bounded latest-by-device state
                    -> dashboard snapshot
~~~

Nếu hợp đồng chỉ muốn **nhiệt độ mới nhất** của mỗi thiết bị:

~~~text
D7 v10 temp=20
D7 v11 temp=21
D7 v12 temp=22

Kết quả hiện hành của D7: v12 temp=22
~~~

Có thể **coalesce** những bản đang chờ nếu chúng là **full-state snapshots**, có version/sequence đáng tin và không cần quan sát mọi trạng thái trung gian.

Nhưng nếu downstream cần tính **số lần vượt ngưỡng nhiệt độ** hoặc quãng thời gian thiết bị quá nóng, việc gộp v10/v11/v12 có thể làm mất event quan trọng. Khi đó phải giữ lịch sử hoặc dùng một phép gộp **đã chứng minh bảo toàn thống kê cần thiết**.

Cả hai trường hợp đều nên ghi metric của record bị drop/coalesce, tuổi state cuối và mức lag. Chỉ khác là ở luồng A mọi sự kiện cần được bảo toàn, còn ở luồng B hợp đồng có thể chấp nhận bỏ các snapshot đã lỗi thời.

### Vì sao không thể chỉ đặt một policy chung?

Giả sử có 100.000 event/giây:

- 99.000 event là telemetry chỉ cần latest.
- 1.000 event là payment cần đủ mọi event.

Nếu cùng dùng queue với `DiscardOldestPolicy`, khi telemetry tràn queue nó có thể đuổi những payment task đang chờ. Nên **tách workload classes**, đặt quota/dedicated queues và định nghĩa mức ưu tiên hoặc admission để một dòng ít quan trọng không chiếm hết dung lượng dòng critical.

## 22. Lỗi, retry và poison messages cũng có thể làm queue đầy

Không phải queue nào đầy cũng do nguồn phát nhanh. Một phần tử xử lý thất bại liên tục có thể chặn một partition hoặc khiến retry backlog tăng.

~~~text
Offset 100: valid
Offset 101: JSON malformed -> retry vô hạn
Offset 102: valid
Offset 103: valid
...
~~~

Nếu cần giữ thứ tự trong partition, 101 có thể chặn 102/103. Nếu skip 101 nhưng không ghi reason/audit, có thể mất dữ liệu bắt buộc.

| Lỗi | Chính sách khuyến nghị theo hợp đồng |
|---|---|
| DB/network tạm lỗi | Retry có backoff, jitter, deadline, giới hạn số lần |
| Schema/parse luôn sai | Quarantine/DLQ có reason hoặc fail partition/run |
| Reference chưa sẵn | PENDING/buffer trong giới hạn hoặc retry, không mặc định giá 0 |
| Sink timeout, không rõ đã commit | Idempotency key và kiểm tra trạng thái ghi |
| Memory pressure | Giảm admission/nguồn, không chỉ tăng heap mãi |
| Poison message lặp | Có policy fail-stop/quarantine và cảnh báo |
| Source checkpoint hết retention | Báo lỗi/resnapshot/backfill; không tự reset latest |

### DLQ cũng có thể đầy

Dead-letter queue hoặc quarantine sink **không phải nơi chứa vô hạn**. Nếu việc ghi nhánh lỗi là kết quả bắt buộc theo hợp đồng, không được ACK record khi DLQ đang lỗi hoặc đầy mà chưa ghi bền vững.

Có thể dùng giới hạn và retry riêng cho DLQ, nhưng phải tính toán nguy cơ **retry storms thứ cấp**: sink chính lỗi làm nhiều record bị gửi vào DLQ, DLQ nghẽn, rồi các task chờ/quarantine tăng thêm.

### Retry phải có thứ tự khi stateful

Nếu một event cập nhật entity version 11 lỗi tạm thời nhưng version 12 được xử lý và commit trước, việc retry 11 sau đó có thể làm lùi trạng thái hoặc mất delta. Cần kiểm soát version gap, per-key order và checkpoint frontier; bounded retry queue không tự giữ đúng semantics.

## 23. Bất biến dữ liệu và giới hạn tài nguyên

Một thiết kế tốt cần khẳng định được các bất biến, không chỉ đo “ứng dụng vẫn còn chạy”.

### Bất biến admission

Với một tập các lần chào nhận vào queue (*offer attempts*) hữu hạn, được phân loại đúng một lần:

~~~text
offeredAttempts
    = admittedAttempts
    + rejectedBeforeAdmission
~~~

Nếu policy cho phép drop sau khi đã nhận:

~~~text
admittedLogicalItems
    = committedLogicalItems
    + explicitlyDroppedAfterAdmission
    + stillPendingOrInFlight
    + failedAwaitingRecovery
~~~

Các nhóm trạng thái phải **loại trừ lẫn nhau tại cùng một mốc quan sát**. Khi retry, một sự kiện logic có thể có nhiều attempts; vì vậy nên theo dõi cả **event key** và **attempt count**, không cộng đơn giản các lần submit thành số sự kiện nghiệp vụ.

### Bất biến capacity

~~~text
0 <= queueSize <= configuredQueueSlots
0 <= inFlightTasks <= configuredInFlightLimit
retainedBytes <= configuredByteBudget
~~~

Bất biến thứ ba chỉ đúng khi thực sự có **byte-aware admission/accounting**. Một `ArrayBlockingQueue` đếm số phần tử, không thể tự chứng minh giới hạn bộ nhớ tính bằng byte.

### Bất biến checkpoint

~~~text
checkpoint(nextOffset)
    <= highestContiguousSafelyCommittedPosition
~~~

Áp dụng theo **từng partition** và theo ngữ nghĩa `nextOffset` của connector. Không được gộp offset khác partition thành một số lớn nhất và checkpoint chung.

### Bất biến kết quả

~~~text
finalAggregate
    = aggregate(uniqueEventsAppliedAccordingToBusinessPolicy)
~~~

Với nguồn có thể replay, cần chứng minh **mỗi event duy nhất chỉ đóng góp một lần về mặt logic**. Với latest-state UPSERT cần sửa/thu hồi đóng góp cũ. Với sampling hoặc shedding có chủ đích, kết quả chỉ là kết quả **theo dữ liệu được giữ và chính sách công bố**, không phải tổng exact của toàn nguồn.

## 24. Ma trận kiểm thử chính sách khi đầy

| Ca thử | Tạo tình huống | Kỳ vọng |
|---|---|---|
| Capacity không hợp lệ | `new ArrayBlockingQueue<>(0)` | Ném lỗi cấu hình |
| Queue rỗng tạm thời | `poll(timeout)` khi chưa có record | Trả null, không coi là EOF |
| Queue vừa đủ | Capacity=2, offer 2 item | Cả hai được nhận |
| Queue đầy fail-fast | Capacity=1, có 1 item | `offer` trả false |
| Queue đầy có timeout | Consumer chưa lấy | `offer(timeout)` đợi tối đa deadline rồi false |
| Consumer giải phóng trước timeout | Đang chờ rồi có `take` | `offer(timeout)` có thể thành công |
| Producer bị interrupt | Block trong `put` hoặc timed offer | Thoát đúng, không ACK giả, phản ánh interrupt |
| Executor saturation | 1 worker, queue 1, task 3 | `AbortPolicy` reject xác định |
| Caller-runs | Worker+queue đầy | Submitter chạy task, đo tác động latency |
| Caller-runs sau shutdown | Pool đã shutdown | Không mặc định task đã chạy |
| Discard policy | Event critical khi queue đầy | Cấu hình bị từ chối hoặc cảnh báo theo policy |
| Drop newest | Best-effort telemetry | Drop được đếm, không báo đủ dữ liệu |
| Drop oldest | State snapshot có version | Không làm lùi latest state hoặc xóa control event |
| Coalesce full-state | D7 v10, v11, v12 | State cuối v12, đúng contract |
| Coalesce delta | Các phép +10, -3, +7 | Không tự bỏ delta cần thiết |
| Payload quá lớn | Một event nhiều MB | Byte budget/oversize policy hoạt động |
| Fanout | Một record tạo 10.000 child | Queue downstream/in-flight vẫn bounded |
| Burst ngắn | Spike gấp 5 trong vài giây | Bounded, latency/rejection đúng policy |
| Quá tải kéo dài | `λ>μ` nhiều phút | Không OOM, upstream bị giảm tốc/từ chối |
| Sink dừng 10 giây | Không có output commit | Checkpoint không tiến vượt dữ liệu |
| Retry storm | Nhiều client retry ngay | Backoff/jitter/rate limit có hiệu quả |
| Hot partition | P2 tải gấp 100 lần P1 | Theo dõi riêng, không nghẽn mọi partition |
| Commit lệch thứ tự | Offset 10/12 done, 11 pending | Next offset không vượt 11 |
| Crash sau sink trước checkpoint | Event được replay | Không double count |
| Crash sau ACK trước sink | Cố tình mô phỏng thiết kế sai | Test phát hiện mất output |
| DLQ đầy | Record lỗi cần quarantine | Không ACK sai, fail/pause có báo cáo |
| Queue đầy lúc shutdown | Marker dừng không enqueue được | Không treo hoặc mất record im lặng |
| Restart | RAM queue mất | Replay/staging đúng phạm vi |
| Retention hết | Nguồn không còn vị trí cần đọc | Cảnh báo, resnapshot/backfill |
| Event time đến muộn | Event cũ nhận sau window | Watermark/lateness/retraction theo policy |
| Reference chậm | Fact vào nhanh, lookup nghẽn | Pending/backpressure bounded |
| Rebalance | Partition chuyển owner khi còn in-flight | Fencing/restore checkpoint đúng |
| Multi-tenant fairness | Tenant A chiếm 99% lưu lượng | Tenant B vẫn phục vụ theo quota/SLA |
| Empty input chưa xác nhận EOF | Source tạm idle | Không công bố nguồn đã hoàn tất |

### Kiểm thử có thể tái lập, không phụ thuộc race ngẫu nhiên

Dùng `CountDownLatch` để giữ một worker, lấp đầy queue rồi submit task kế tiếp và assert rejection. Dùng fake broker/sink/checkpoint để gây lỗi ở cả hai phía commit. Với backpressure, đo queue size, in-flight, rejected count và thời gian chờ ở tải duy trì, không chỉ nhìn log console.

Nên so sánh output với một **reference implementation chạy tuần tự, có dedup và cùng input snapshot**, thay vì chỉ xác nhận không ném exception.

## 25. Metric, cảnh báo và SLO

Các metric cần tách số bản ghi **đã nhận vào RAM** khỏi số bản ghi **đã commit an toàn**.

| Metric | Mục đích |
|---|---|
| `queue_capacity` | Dung lượng queue cấu hình |
| `queue_depth` | Số phần tử chờ hiện tại |
| `queue_utilization_ratio` | Tỷ lệ sử dụng capacity |
| `queue_oldest_item_age_seconds` | Record chờ lâu nhất |
| `queue_wait_duration_seconds` | p50/p95/p99 thời gian đợi |
| `queue_offer_attempts_total` | Số lần xin admission |
| `queue_offer_timeouts_total` | Hết thời gian chờ admission |
| `queue_rejected_total{reason}` | Số reject theo nguyên nhân |
| `queue_dropped_total{policy}` | Số item bị drop theo chính sách |
| `queue_coalesced_total` | Số update được gộp |
| `processing_in_flight` | Task đang chạy ngoài queue |
| `processing_committed_total` | Số kết quả logic đã commit |
| `processing_failure_total{reason}` | Lỗi xử lý |
| `source_input_rate` | Tốc độ nguồn vào |
| `sink_committed_rate` | Throughput ghi an toàn |
| `source_consumer_lag_records` | Backlog ở nguồn |
| `checkpoint_age_seconds` | Thời gian từ checkpoint thành công |
| `checkpoint_frontier_gap_records` | Vị trí hoàn tất lệch đang chờ lấp lỗ |
| `retry_backlog_records` | Queue retry có tăng không |
| `durable_spool_bytes` | Dữ liệu chờ trên đĩa/log |
| `worker_heap_used_bytes` | Bộ nhớ JVM |
| `gc_pause_seconds` | GC ảnh hưởng throughput |
| `backpressure_seconds_total` | Thời gian upstream bị giảm tốc |

**Không chỉ đo queue depth.** Depth thấp có thể do hệ thống bỏ record hoặc producer ngừng vì lỗi. Depth cao có thể chấp nhận trong spike ngắn nếu oldest age và latency vẫn trong SLA. Cần xem đồng thời **age, offered, rejected, dropped, committed, lag và heap/GC**.

### Cảnh báo đáng ưu tiên

- Queue trên 80% capacity kéo dài **kèm** tốc độ xử lý thấp hơn tốc độ vào.
- Oldest queued age vượt ngân sách chờ.
- Rejection/timeout tăng ở dòng critical.
- Sink committed rate gần 0 trong khi input rate vẫn lớn.
- Retry/DLQ backlog tăng hoặc poison event chặn partition.
- Checkpoint không tiến, hoặc source lag tăng tới gần log retention.
- Một tenant/hot key chiếm đa số capacity của toàn cluster.
- GC pause tăng cùng heap pressure.
- Run batch công bố COMPLETED khi còn chunk PENDING/FAILED.

Tránh đưa `eventId`, `orderId` hoặc mã khách hàng cụ thể làm metric labels vì cardinality lớn. Dùng log/trace có kiểm soát để tra một record, offset, attempt và reason cụ thể.

## 26. Các sai lầm phổ biến

1. **Dùng queue không giới hạn** để tránh rejection: chỉ hoãn lỗi tới lúc hết RAM.
2. **Cho rằng fixed thread pool có backlog bounded nhỏ:** `newFixedThreadPool` không có giới hạn chờ nhỏ mặc định.
3. **Bound một queue nhưng để in-flight/future/retry unbounded:** tắc nghẽn chuyển sang nơi khác.
4. **Chỉ đo capacity theo record count:** một payload khổng lồ vẫn gây OOM.
5. **Tăng queue size để chữa quá tải kéo dài:** khi `λ>μ` lâu dài, queue nào cũng sẽ đầy.
6. **Chỉ nhìn queue depth mà bỏ qua oldest age và deadline:** xử lý quá muộn vẫn sai SLA.
7. **Dùng `put` trên event loop hoặc dưới lock consumer cần:** gây deadlock/thread starvation.
8. **Bỏ qua `false` từ `offer`:** bản ghi mất nhưng code báo thành công.
9. **Nuốt `InterruptedException` rồi tiếp tục:** shutdown/rebalance sai.
10. **Dùng `DiscardPolicy` cho event thanh toán:** mất record âm thầm.
11. **Dùng drop-oldest với delta/event history:** phá tính đúng của state.
12. **CallerRunsPolicy không kiểm tra thread submit và shutdown:** block thread quan trọng hoặc bỏ task.
13. **ACK source sau khi enqueue RAM:** crash trước sink commit có thể mất dữ liệu.
14. **Checkpoint fetched position thay vì committed frontier:** bỏ record xử lý chậm.
15. **Retry liên tục không backoff:** tạo retry storm.
16. **Tạo retry queue không giới hạn:** mất bounded end-to-end.
17. **Coi queue rỗng tức nguồn kết thúc:** sai với stream không có EOF.
18. **Dùng watermark để loại backlog:** làm mất event time cần xử lý.
19. **Gộp mọi event cùng key:** sai nếu đó là delta hoặc cần toàn bộ lịch sử.
20. **Drop/sample mà không công bố policy:** không thể giải thích sai số.
21. **Tăng worker khi sink mới là nút thắt:** chỉ tăng tranh chấp và backlog.
22. **Quên hot partition, tenant fairness:** một dòng tải cao làm nghẽn cả cluster.
23. **Tắt executor khi queue còn record không thể replay:** dữ liệu đã nhận có thể mất.
24. **Coi DLQ luôn ghi được:** side output cũng có thể đầy hoặc lỗi.
25. **Gọi exactly-once chỉ vì dùng BlockingQueue:** không có transaction xuyên source/state/sink.
26. **Quên retention broker khi consumer pause lâu:** có thể không còn dữ liệu để replay.
27. **Không thử saturation xác định:** chạy tải nhỏ mãi không bộc lộ lỗi.

## 27. Checklist thiết kế bounded queue và chính sách khi đầy

- [ ] Đã xác định nguồn, tốc độ vào, năng lực xử lý bền vững, SLA và burst.
- [ ] Đã xác định **đơn vị công việc**, queue và in-flight ở mọi stage.
- [ ] Có giới hạn theo slot, đánh giá payload size/byte budget.
- [ ] Đã chọn policy khi đầy: timed block, reject/pause, caller-runs, spill, coalesce hoặc drop có hợp đồng.
- [ ] Event bắt buộc không bị **drop im lặng**; reject có tín hiệu và lộ trình retry.
- [ ] `offer` trả false/exception được xử lý; không ACK nguồn giả.
- [ ] Không dùng blocking calls trên event loop, heartbeat hoặc trong lock gây deadlock.
- [ ] Có timeout, deadline, retry backoff/jitter và giới hạn retry.
- [ ] Có giao thức ACK/commit source theo mức bền vững đã nhận trách nhiệm.
- [ ] Khi xử lý bất đồng bộ, checkpoint không vượt **contiguous committed frontier** của từng partition.
- [ ] Nếu coalesce, input là full-state hoặc phép gộp được chứng minh đúng nghiệp vụ.
- [ ] Nếu drop/sample, đã công bố tác động tới count/sum/window/audit và metric.
- [ ] Nếu durable buffering, đã tính quota, retention, I/O, restore và backfill.
- [ ] Có kiểm soát trạng thái join/window, output fanout và mọi queue downstream.
- [ ] Batch có manifest bền vững, giới hạn chunk chờ/chạy và retry idempotent.
- [ ] Streaming có backpressure về publisher/broker; pause không bị hiểu là EOF.
- [ ] Phân tán có xử lý hot key, fairness, rebalance/fencing và state restore.
- [ ] Có graceful shutdown, drain, replay cho record đang chờ/đang chạy.
- [ ] Có kiểm thử queue đầy, timeout, interrupt, retry, crash, DLQ full, oversized payload và source lag.
- [ ] Theo dõi queue depth, oldest age, wait latency, rejection/drop/coalesce, in-flight, source và sink throughput.
- [ ] Không gắn nhãn `COMPLETED` hay “xử lý đầy đủ” khi còn event critical chưa ghi an toàn.

**Ghi nhớ:** **Bounded queue** trả lời *“giữ tối đa bao nhiêu công việc đang chờ?”*, còn **chính sách khi đầy** trả lời *“điều gì xảy ra với công việc tiếp theo?”*. Một pipeline đáng tin cậy phải kết hợp cả hai với khả năng giảm tốc upstream, ACK/checkpoint an toàn, idempotency, giới hạn tài nguyên và quan sát tính đầy đủ. Trong **DATA_PROCESSING**, từ Java Collections và Stream API tới batch, streaming và phân tán, mục tiêu là **biến quá tải thành một trạng thái có giới hạn, có thể quan sát, có thể phục hồi và đúng hợp đồng dữ liệu**.


