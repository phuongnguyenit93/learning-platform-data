# Semaphore và quy tắc trả permit trên mọi đường thực thi

## 1. Permit là một phần của vòng đời tài nguyên

Semaphore thường được dùng để giới hạn số tác vụ cùng đi vào một vùng xử lý hoặc cùng sử dụng một tài nguyên có capacity hữu hạn. Mỗi permit đại diện cho một đơn vị capacity. Tác vụ phải lấy permit trước khi bắt đầu phần được bảo vệ và trả permit sau khi phần đó kết thúc.

Điểm dễ sai nhất không nằm ở lời gọi acquire() mà ở mọi đường thoát sau đó. Một tác vụ có thể kết thúc bình thường, ném exception, bị interrupt, timeout, bị hủy, bị từ chối trước khi chạy hoặc hoàn tất qua callback bất đồng bộ. Nếu đã lấy permit, mỗi đường kết thúc phải bảo đảm permit được trả đúng một lần.

Trong module RUNTIME_RESOURCE_MANAGEMENT, quy tắc này liên quan tới quản lý CPU, heap, off-heap, thread, file, socket, connection pool và buffer. Một permit bị quên trả có thể làm capacity giảm dần dù tài nguyên đã được giải phóng. Một permit trả thừa có thể cho phép nhiều tác vụ đi vào hơn giới hạn đã thiết kế, gây quá tải tài nguyên.

Bài này tập trung vào đề bài Semaphore và quy tắc trả permit trên mọi đường thực thi, gồm:

- Invariant giữa số permit được cấp, được lấy và được trả.
- Cách dùng acquire(), tryAcquire() và timeout an toàn.
- Vai trò của finally và try-with-resources.
- Xử lý nhiều permit, exception, interruption và cancellation.
- Chuyển giao permit trong tác vụ bất đồng bộ.
- Trả permit đúng thời điểm so với việc đóng connection, buffer hoặc native handle.
- Kiểm thử và quan sát permit leak, over-release và starvation.

## 2. Semaphore khác Lock như thế nào?

Lock thường bảo đảm một thời điểm chỉ có một thread sở hữu vùng critical section. Semaphore quản lý một số permit và có thể cho phép nhiều tác vụ cùng vào vùng được bảo vệ.

Ví dụ:

    Semaphore databaseSlots = new Semaphore(20);

Tối đa 20 tác vụ có thể giữ permit cùng lúc. Tác vụ tiếp theo phải chờ hoặc bị từ chối tùy API được gọi.

Semaphore phù hợp để giới hạn concurrency hoặc số lượng tài nguyên có thể mượn. Nó không tự bảo vệ tính nhất quán của dữ liệu dùng chung. Nếu nhiều thread cùng sửa một HashMap, semaphore 20 permit không ngăn race condition; cần lock, cấu trúc dữ liệu concurrent hoặc một giao thức đồng bộ khác.

Một khác biệt quan trọng là Semaphore không gắn permit với thread đã acquire. Thread A có thể acquire và thread B có thể release. Điều này hữu ích cho async completion, nhưng cũng có nghĩa JVM không tự phát hiện ai đang trả permit sai.

## 3. Invariant: mỗi permit đã lấy phải được trả đúng một lần

Giả sử semaphore được khởi tạo với N permit. Trong một thời điểm, có thể diễn đạt số permit còn lại theo công thức:

    Permits available
      = Initial permits
      + Successful releases
      - Successful acquires

Nếu không có thao tác drainPermits hoặc thay đổi đặc biệt, số permit khả dụng phải phù hợp với số thao tác đang giữ permit.

Hai loại lỗi đối nghịch:

- **Permit leak / under-release:** tác vụ acquire thành công nhưng không release trên một đường thoát. Capacity khả dụng giảm dần và hệ thống có thể ngừng nhận việc dù tài nguyên thật đã rảnh.
- **Over-release:** tác vụ release khi chưa acquire hoặc release nhiều lần. Số permit có thể vượt mức khởi tạo và admission control mất tác dụng.

Semaphore không xác thực quan hệ acquire/release theo owner. Vì vậy, phải thiết kế code sao cho việc trả permit gắn với một trạng thái ownership rõ ràng.

### 3.1. Quy tắc cần giữ

1. Chỉ release sau khi acquire thành công.
2. Mỗi lần acquire thành công có đúng một lần release.
3. Nếu acquire thất bại do timeout hoặc interruption, không release.
4. Nếu công việc ném exception sau acquire, vẫn release.
5. Nếu operation bất đồng bộ, chỉ release khi operation thực sự kết thúc hoặc đã nhả tài nguyên được bảo vệ.
6. Không để hai nhánh completion cùng release một permit.
7. Không release trước khi resource lifecycle tương ứng hoàn tất.

Quy tắc thứ 5 và thứ 7 đặc biệt quan trọng: caller timeout không nhất thiết có nghĩa operation nền đã dừng.

## 4. Mẫu cơ bản: acquire và finally

Cách đơn giản, dễ kiểm tra nhất là đặt acquire trước try/finally và release trong finally:

    slots.acquire();
    try {
        performWork();
    } finally {
        slots.release();
    }

Nếu acquire() trả về bình thường, permit đã được lấy và finally sẽ chạy khi performWork() kết thúc bình thường hoặc ném exception.

Nếu acquire() ném InterruptedException trước khi lấy được permit, chương trình chưa đi vào try block nên không gọi release. Đây là lý do không nên đặt release vô điều kiện trong một finally bao quanh cả acquire.

Mẫu này là lựa chọn mặc định cho tác vụ đồng bộ có một permit và một owner rõ ràng.

### 4.1. Không đặt acquire bên trong try rồi release vô điều kiện

Mẫu dễ gây over-release:

    try {
        slots.acquire();
        performWork();
    } finally {
        slots.release();
    }

Nếu acquire() bị interrupt trước khi lấy permit, finally vẫn chạy và trả một permit chưa từng được lấy. Semaphore có thể tăng capacity vượt thiết kế.

Nếu cần đặt acquire bên trong try vì cấu trúc hàm, phải theo dõi trạng thái acquired:

    boolean acquired = false;
    try {
        slots.acquire();
        acquired = true;
        performWork();
    } finally {
        if (acquired) {
            slots.release();
        }
    }

Không cần cờ acquired nếu có thể dùng mẫu acquire trước try/finally. Cờ chỉ hữu ích khi cấu trúc xử lý có nhiều nhánh cần trạng thái rõ ràng.

## 5. tryAcquire và timeout: chỉ trả khi lấy thành công

tryAcquire() có thể trả false khi không có permit. tryAcquire(timeout, unit) trả false nếu hết thời gian chờ mà không lấy được permit.

Ví dụ:

    if (!slots.tryAcquire(100, TimeUnit.MILLISECONDS)) {
        throw new ServiceBusyException();
    }

    try {
        performWork();
    } finally {
        slots.release();
    }

Trong ví dụ, nếu tryAcquire trả false, flow kết thúc trước khối try/finally nên không release. Nếu trả true, permit đã được lấy và finally bảo đảm trả permit.

Nếu cần một cấu trúc chung hơn:

    boolean acquired = false;
    try {
        acquired = slots.tryAcquire(100, TimeUnit.MILLISECONDS);
        if (!acquired) {
            return fallbackResult();
        }

        return performWork();
    } finally {
        if (acquired) {
            slots.release();
        }
    }

Không dùng availablePermits() để quyết định có thể chạy hay không rồi mới acquire. Giá trị đó chỉ là snapshot; một thread khác có thể lấy permit ngay sau khi đọc. tryAcquire là thao tác kiểm tra và lấy permit nguyên tử.

## 6. Interruption trước và sau khi acquire

Semaphore.acquire() và tryAcquire(timeout, unit) có thể ném InterruptedException. Nếu exception xảy ra trong lúc đang chờ và lời gọi không trả về thành công, tác vụ chưa sở hữu permit.

Ví dụ:

    try {
        slots.acquire();
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        return;
    }

    try {
        performWork();
    } finally {
        slots.release();
    }

Sau khi acquire thành công, công việc có thể tiếp tục và sau đó bị interrupt. Khi đó finally vẫn phải release permit.

Nếu performWork() ném InterruptedException, finally chạy trước khi exception truyền ra ngoài:

    slots.acquire();
    try {
        performInterruptibleWork();
    } finally {
        slots.release();
    }

Không bắt InterruptedException rồi bỏ qua. Nếu không thể ném tiếp, khôi phục interrupt flag bằng Thread.currentThread().interrupt() và thoát hoặc chuyển sang trạng thái cancellation phù hợp.

Với virtual threads, chờ semaphore thường có thể park virtual thread thay vì giữ carrier thread trong toàn bộ thời gian chờ. Tuy vậy, waiter vẫn giữ context và dữ liệu trên heap; giới hạn thời gian chờ và lượng request đang tồn tại vẫn cần thiết.

## 7. try-with-resources và PermitLease

Với nhiều nhánh xử lý hoặc khi permit cần được chuyển qua các hàm, có thể bọc permit thành một lease triển khai AutoCloseable. Lease chỉ được tạo sau khi acquire thành công và close() trả permit.

Ví dụ minh họa:

    final class PermitLease implements AutoCloseable {
        private final Semaphore semaphore;
        private final AtomicBoolean closed = new AtomicBoolean();

        private PermitLease(Semaphore semaphore) {
            this.semaphore = semaphore;
        }

        static PermitLease acquire(Semaphore semaphore)
                throws InterruptedException {
            semaphore.acquire();
            return new PermitLease(semaphore);
        }

        static PermitLease tryAcquire(
                Semaphore semaphore,
                long timeout,
                TimeUnit unit
        ) throws InterruptedException {
            if (!semaphore.tryAcquire(timeout, unit)) {
                return null;
            }
            return new PermitLease(semaphore);
        }

        @Override
        public void close() {
            if (closed.compareAndSet(false, true)) {
                semaphore.release();
            }
        }
    }

Caller có thể dùng:

    try (PermitLease ignored = PermitLease.acquire(slots)) {
        performWork();
    }

try-with-resources gọi close() khi block kết thúc, kể cả khi body ném exception. AtomicBoolean giúp close() của cùng lease idempotent, tức gọi nhiều lần cũng chỉ release một lần.

Đây là abstraction do ứng dụng tự xây, không phải class có sẵn của JDK. Cần review kỹ nếu lease đại diện nhiều permit, có thể được chuyển giữa thread hoặc cần cleanup thêm resource. Idempotent close không sửa được trường hợp code tạo hai lease cho cùng một lần acquire hoặc release trực tiếp semaphore bên ngoài lease.

### 7.1. PermitLease cho nhiều permit

Nếu một operation lấy k permit bằng acquire(k), lease phải nhớ chính xác k và release(k) đúng một lần. Không suy ra số lượng lúc close từ availablePermits() vì đó là trạng thái toàn semaphore, không phải số permit lease này sở hữu.

## 8. Tích hợp permit với connection, buffer và native handle

Permit thường được dùng để bảo vệ một tài nguyên khác. Thời điểm release phải khớp với ý nghĩa của permit.

### 8.1. Permit đại diện số operation đang chạy

Nếu semaphore giới hạn số query đang thực thi, giữ permit trong toàn bộ thời gian query dùng connection. Khi query kết thúc và connection đã được trả về pool, release permit.

    querySlots.acquire();
    try {
        try (Connection connection = dataSource.getConnection()) {
            executeQuery(connection);
        }
    } finally {
        querySlots.release();
    }

Cấu trúc này bảo đảm connection được đóng/trả trước khi permit được release.

### 8.2. Permit đại diện một slot resource trong pool

Nếu permit đại diện số buffer hoặc native context tồn tại, chỉ release khi resource đã được trả về pool hoặc đã bị hủy an toàn. Nếu close thất bại và resource vẫn bị giữ, phải đánh dấu/quarantine hoặc destroy resource theo hợp đồng trước khi trả slot.

Cần phân biệt hai ý nghĩa:

- Concurrency permit: operation không còn chạy thì permit có thể được trả.
- Resource-slot permit: slot chỉ được trả khi resource thực sự quay lại pool hoặc được loại bỏ.

Một semaphore không tự biết resource đã được trả hay chưa. Owner phải định nghĩa semantics rõ.

### 8.3. Không giữ permit lâu hơn vùng được bảo vệ

Nếu query đã đóng connection nhưng code tiếp tục serialize response hoặc gọi dependency khác trước khi release, permit bị giữ lâu hơn cần thiết. Điều này làm giảm throughput.

Đặt phạm vi try/finally sát với tài nguyên hoặc operation mà permit đại diện. Không bao trùm các bước không liên quan.

## 9. Nhiều permit và tránh cấp phát từng phần

Semaphore hỗ trợ acquire(n) để lấy nhiều permit cùng lúc:

    int units = estimateBufferSlots(payload);
    slots.acquire(units);
    try {
        processBatch(payload);
    } finally {
        slots.release(units);
    }

Nếu acquire(units) thành công, toàn bộ số permit đã được lấy. Nếu bị interrupt trước khi thành công, lời gọi không để lại một phần permit đã acquire cho caller.

Không nên tự viết vòng lặp acquire từng permit rồi giữ các permit đã lấy trong lúc chờ permit tiếp theo:

    for (int i = 0; i < units; i++) {
        slots.acquire();
    }

Cách lấy từng phần có thể làm một tác vụ giữ một phần capacity vô thời hạn trong khi chờ phần còn lại. Nhiều tác vụ cùng làm như vậy có thể tạo deadlock hoặc giảm capacity nghiêm trọng.

Nếu một operation cần nhiều loại permit khác nhau, xác định thứ tự acquire thống nhất cho mọi đường code và dùng timeout/deadline. Khi có thể, gom chính sách vào một admission controller để tránh nhiều tầng chờ khó phân tích.

## 10. Async operation: chuyển giao permit cho completion owner

Trong tác vụ bất đồng bộ, thread gọi API có thể kết thúc trước khi operation thực sự hoàn tất. Nếu permit bảo vệ operation nền, không được release chỉ vì phương thức submit đã trả về.

Ví dụ không an toàn:

    slots.acquire();
    try {
        client.sendAsync(request);
    } finally {
        slots.release();
    }

Permit được trả ngay sau khi gửi request, trong khi remote operation vẫn đang chạy. Nhiều request tiếp theo có thể được nhận vào và vượt concurrency budget.

Cần gắn lease với completion:

    PermitLease lease = PermitLease.acquire(slots);

    try {
        client.sendAsync(request)
            .whenComplete((result, error) -> {
                try {
                    recordCompletion(result, error);
                } finally {
                    lease.close();
                }
            });
    } catch (RuntimeException submitFailure) {
        lease.close();
        throw submitFailure;
    }

Ví dụ này giả định sendAsync ném exception đồng bộ nếu không thể đăng ký operation và khi trả CompletionStage thì completion callback sẽ được gọi đúng một lần theo hợp đồng. Nếu API có thể không hoàn tất hoặc callback bị bỏ qua khi cancel, cần một cơ chế timeout/reaper và trạng thái kết thúc riêng.

### 10.1. Lease cần một owner duy nhất

Khi chuyển lease sang callback, owner của permit chuyển từ thread submit sang lifecycle của operation. Thread submit không được close lease ngay sau khi đăng ký thành công.

Đường kết thúc có thể gồm:

- Completion thành công.
- Completion với lỗi.
- Submit thất bại đồng bộ.
- Timeout.
- Cancellation được xác nhận.
- Shutdown ứng dụng.

Tất cả đường này phải phối hợp để chỉ một đường kết thúc lease. Có thể dùng AtomicBoolean hoặc state machine để đảm bảo exactly-once close.

### 10.2. Callback và timeout có thể chạy đua

Giả sử timeout handler và completion callback cùng chạy gần như đồng thời. Nếu cả hai gọi semaphore.release() trực tiếp, permit có thể bị trả hai lần.

Một PermitLease có close() idempotent giúp bảo vệ việc release. Tuy nhiên, cần xác định operation đã thật sự dừng hay chưa. Timeout của caller chỉ có thể dừng việc chờ kết quả; nó không nhất thiết dừng HTTP request, native call hoặc database operation ở tầng dưới.

Nếu operation vẫn đang dùng tài nguyên, giữ permit cho tới khi có xác nhận operation đã kết thúc hoặc resource đã được thu hồi an toàn. Không dùng timeout của Future làm bằng chứng mặc định rằng công việc nền đã dừng.

## 11. Cancellation trước khi chạy và sau khi chạy

Có hai tình huống khác nhau:

- **Task chưa bắt đầu:** nếu permit được acquire trước khi submit, task có thể bị hủy khỏi queue và không bao giờ chạy tới finally. Permit cần được trả bởi đường cancel/cleanup của task.
- **Task đang chạy:** task cần phản hồi interrupt/cancellation. Permit chỉ được trả khi operation dừng và resource được giải phóng theo hợp đồng.

Một cách giảm rủi ro là acquire permit bên trong task, ngay trước khi dùng resource, thay vì acquire ở thread submit rồi đưa task vào queue. Khi đó task bị hủy trước khi bắt đầu chưa sở hữu permit.

Nếu cần reserve capacity trước khi submit, dùng một lease gắn với task object. Executor rejection, task cancellation trước start và task completion phải cùng tham chiếu lease đó, với close idempotent.

Không giả định Future.cancel(true) luôn dừng native operation hoặc I/O. Cancellation là tín hiệu; code và dependency phải hỗ trợ dừng thực tế.

## 12. Cleanup có thể ném exception

Khi dùng try-with-resources, Java bảo đảm close() được gọi khi block thoát. Nếu body đã ném exception và close() cũng ném exception, exception từ close thường được ghi nhận là suppressed exception trên exception chính.

Nếu release permit nằm trong finally bên ngoài try-with-resources, finally vẫn chạy khi close ném exception:

    slots.acquire();
    try {
        try (Connection connection = dataSource.getConnection()) {
            executeQuery(connection);
        }
    } finally {
        slots.release();
    }

Điều này phù hợp khi permit đại diện concurrency của operation. Nếu permit đại diện slot của resource pool, cần xử lý close failure để resource bị lỗi không quay lại pool như thể còn tốt.

Không nuốt cleanup exception một cách im lặng. Ghi log/metric, đánh dấu resource hỏng và loại bỏ nó khỏi pool theo đúng API. Nhưng vẫn phải bảo đảm permit của concurrency gate được trả khi operation không còn sử dụng slot đó.

## 13. Nhiều semaphore và thứ tự acquire/release

Một operation có thể cần permit từ nhiều giới hạn: database, tenant, native worker và outbound HTTP. Nếu các đường code acquire theo thứ tự khác nhau, có thể tạo deadlock hoặc giữ permit không cần thiết.

Ví dụ:

- Flow A lấy permit database rồi chờ permit native.
- Flow B lấy permit native rồi chờ permit database.

Nếu mỗi loại chỉ còn một permit, A và B có thể chờ nhau.

Các nguyên tắc:

1. Quy định thứ tự acquire toàn cục và áp dụng nhất quán.
2. Dùng timeout/deadline khi lấy permit thứ hai.
3. Nếu acquire bước sau thất bại, release các permit đã lấy trước đó.
4. Giữ từng permit chỉ trong phạm vi resource mà nó bảo vệ.
5. Tránh gọi dependency hoặc chờ callback khi đang giữ permit không cần thiết.

Ví dụ lấy nhiều loại permit với rollback:

    boolean tenantAcquired = false;
    boolean databaseAcquired = false;

    try {
        tenantSlots.acquire();
        tenantAcquired = true;

        databaseSlots.acquire();
        databaseAcquired = true;

        executeQuery();
    } finally {
        if (databaseAcquired) {
            databaseSlots.release();
        }
        if (tenantAcquired) {
            tenantSlots.release();
        }
    }

Thứ tự release ngược với thứ tự acquire giúp thể hiện nesting rõ ràng. Nếu acquire thứ hai bị interrupt, finally vẫn release permit tenant đã lấy trước đó.

## 14. Permit leak và over-release: dấu hiệu vận hành

### 14.1. Permit leak

Dấu hiệu có thể gồm:

- availablePermits giảm dần và không phục hồi sau khi tải kết thúc.
- Số operation đang chạy thấp nhưng request mới vẫn timeout khi acquire.
- Semaphore utilization luôn 100% sau một lỗi hoặc deploy.
- Một số nhánh exception/cancel có số lần acquire cao hơn release.
- Throughput giảm dù dependency vẫn còn capacity.

Nguyên nhân thường gặp là release không nằm trong finally, task bị cancel trước khi chạy, callback không hoàn tất, hoặc code chuyển permit sang async owner nhưng quên cleanup.

### 14.2. Over-release

Dấu hiệu:

- availablePermits lớn hơn giá trị cấu hình ban đầu trong một semaphore không có chủ đích thay đổi capacity.
- Số operation vào vùng protected vượt giới hạn thiết kế.
- Dependency quá tải dù semaphore được cho là đang bảo vệ nó.
- Hai đường completion cùng release một lease.
- finally release dù tryAcquire trả false hoặc acquire bị interrupt.

Semaphore cho phép release vượt số acquire; đây là lỗi logic ứng dụng chứ không nhất thiết ném exception.

### 14.3. availablePermits không đủ để chẩn đoán

availablePermits chỉ là snapshot. Nó không cho biết ai đang giữ permit, giữ bao lâu hoặc có bao nhiêu waiter. Cần instrument tại wrapper:

- Số lần acquire thành công.
- Số lần acquire timeout/reject.
- Số lần release.
- Thời gian chờ permit.
- Thời gian giữ permit.
- Số operation đang chạy.
- Số lease chưa đóng.
- Số lease đóng nhiều lần hoặc đường kết thúc bị trùng.

Không expose tên user hoặc dữ liệu nhạy cảm làm metric label có cardinality cao.

## 15. Kiểm thử mọi đường thực thi

Một bài test chỉ kiểm tra happy path không đủ để chứng minh permit được trả đúng. Cần kiểm tra từng loại kết thúc.

| Tình huống | Kết quả mong đợi |
|---|---|
| Operation thành công | Permit được trả một lần |
| Operation ném RuntimeException | Permit được trả một lần |
| Operation ném checked exception | Permit được trả một lần |
| acquire bị interrupt khi đang chờ | Không có permit nào bị trả |
| tryAcquire timeout trả false | Không có permit nào bị trả |
| Operation bị interrupt sau acquire | Permit được trả sau khi operation thoát |
| Resource close ném exception | Concurrency permit vẫn được trả trong finally |
| Submit async ném lỗi đồng bộ | Lease được đóng |
| Async completion thành công/lỗi | Lease được đóng đúng một lần |
| Timeout và completion chạy đua | Chỉ một lần release; resource không bị đóng khi còn dùng |
| Task bị cancel trước khi bắt đầu | Permit đã reserve được cleanup |
| Task bị cancel khi đang chạy | Chỉ trả permit sau khi operation dừng |
| Acquire nhiều permit bị interrupt | Không để lại permit lấy một phần |
| Acquire semaphore thứ hai thất bại | Permit đầu tiên được trả |

### 15.1. Kiểm tra conservation trong test

Với semaphore khởi tạo N permit và test đã bảo đảm mọi tác vụ kết thúc, có thể xác minh số permit cuối cùng bằng N. Kiểm tra thêm bộ đếm acquire thành công và release:

    successfulAcquires == successfulReleases

Phép kiểm tra này cần chạy trong điều kiện test không còn operation đang thực thi hoặc lease đang mở. Nếu test còn tác vụ đang chạy, số permit thấp hơn N có thể là trạng thái hợp lệ tạm thời.

### 15.2. Stress test và fault injection

Chạy đồng thời nhiều task, cố ý tạo exception, timeout, interrupt, rejection và cancellation. Sau khi workload dừng và mọi operation đã kết thúc, kiểm tra:

- Permit count trở về baseline.
- Không có lease còn mở.
- Không có operation sử dụng resource sau khi permit đã được release.
- Không có operation vượt concurrency limit.
- Không có task bị treo giữ permit vô thời hạn.

Không dùng chỉ availablePermits() trong khi tải đang chạy để kết luận leak; hãy đối chiếu số operation active và lease đang mở.

## 16. Những lỗi thường gặp

1. Đặt acquire bên trong try rồi release vô điều kiện trong finally.
2. Release dù tryAcquire trả false.
3. Không release khi operation ném exception.
4. Bắt InterruptedException rồi tiếp tục mà không khôi phục interrupt hoặc thoát.
5. Release permit ngay khi caller timeout dù operation nền vẫn chạy.
6. Acquire trước khi submit task nhưng không cleanup nếu executor reject hoặc task bị cancel trước khi chạy.
7. Cả callback và timeout handler cùng release trực tiếp semaphore.
8. Release trước khi connection, buffer hoặc native handle được trả.
9. Dùng availablePermits() để kiểm tra capacity rồi mới acquire.
10. Lấy nhiều permit từng cái một và giữ một phần trong lúc chờ phần còn lại.
11. Acquire nhiều semaphore theo thứ tự không nhất quán.
12. Dùng semaphore như lock bảo vệ dữ liệu dù còn nhiều permit.
13. Cho rằng Semaphore tự phát hiện release thừa hoặc permit leak.
14. Chỉ kiểm thử đường chạy thành công, bỏ qua exception, timeout và cancellation.
15. Dùng một lease cho nhiều lần acquire hoặc tạo nhiều lease cho cùng permit.
16. Không đo thời gian giữ permit nên không phát hiện operation giữ capacity quá lâu.

## 17. Checklist review

Trước khi đưa code dùng semaphore vào production, hãy xác nhận:

- Permit đại diện rõ một operation, một connection slot, buffer slot hay resource cụ thể.
- Vị trí acquire nằm trước vùng cần giới hạn.
- Chỉ release sau khi acquire thành công.
- Mọi đường thoát sau acquire đều đi qua finally hoặc lease close.
- tryAcquire false và InterruptedException trước acquire không gây release.
- Mỗi acquire thành công tương ứng đúng một release.
- Resource được đóng/trả trước khi release nếu permit bảo vệ resource slot.
- Operation async giữ lease cho tới completion thực sự.
- Timeout/cancellation không release khi native/I/O operation vẫn còn chạy.
- Submit rejection và cancel-before-start có cleanup.
- Lease idempotent được dùng khi nhiều completion path có thể chạy đua.
- acquire nhiều permit dùng API atomic phù hợp và release đúng số lượng.
- Nhiều semaphore có thứ tự acquire nhất quán.
- Không giữ permit trong lúc chờ công việc không thuộc vùng được bảo vệ.
- Có metric acquire, release, wait time, hold time, rejection và lease đang mở.
- Có test success, exception, interruption, timeout, cancellation, rejection và race.
- Có stress test để xác minh capacity không vượt giới hạn.

Semaphore chỉ có thể bảo vệ capacity nếu vòng đời permit khớp với vòng đời operation hoặc resource được giới hạn. Hãy acquire một lần, xác định owner, và release đúng một lần trên mọi đường kết thúc. Với code đồng bộ, finally là hàng rào đơn giản và đáng tin cậy; với code bất đồng bộ, một lease có lifecycle và completion owner rõ ràng giúp tránh permit leak lẫn over-release.
