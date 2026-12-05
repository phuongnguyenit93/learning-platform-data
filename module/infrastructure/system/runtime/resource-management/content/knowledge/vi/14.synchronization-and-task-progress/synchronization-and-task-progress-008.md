# Atomic operation, concurrent collection và chi phí contention

Khi nhiều thread cùng đọc và cập nhật dữ liệu, vấn đề không chỉ là tránh hai thread ghi đè lên nhau. Ứng dụng còn phải bảo đảm trạng thái nhất quán, xác định thao tác nào được xem là xảy ra trước, chọn cấu trúc dữ liệu phù hợp và kiểm soát chi phí đồng bộ. Một biến atomic có thể giải quyết phép cập nhật đơn lẻ, nhưng không tự biến nhiều bước nghiệp vụ thành một giao dịch. Một concurrent collection bảo vệ các thao tác của collection, nhưng cũng không tự bảo vệ mọi invariant nằm ngoài collection đó.

Trong module **RUNTIME_RESOURCE_MANAGEMENT**, đồng bộ hóa ảnh hưởng trực tiếp đến CPU, thread, heap và tiến độ task. Lock hoặc CAS contention có thể làm worker chờ, tăng CPU do retry, giảm throughput và kéo dài latency. Bài này giải thích atomic operation, concurrent collection và cách nhận diện chi phí contention để chọn mức đồng bộ vừa đủ.

## 1. Race condition và invariant dữ liệu

Race condition xảy ra khi kết quả phụ thuộc vào thứ tự xen kẽ của các thao tác đồng thời mà chương trình không kiểm soát. Ví dụ, hai thread cùng tăng một biến:

~~~java
counter++;
~~~

Câu lệnh trên thường gồm ba bước logic: đọc giá trị, cộng một và ghi lại. Nếu hai thread cùng đọc giá trị 10, cả hai có thể tính ra 11 rồi ghi 11. Kết quả cuối là 11 dù đã có hai lần tăng; một lần cập nhật bị mất.

Vấn đề sâu hơn là **invariant**: điều kiện phải luôn đúng với trạng thái ứng dụng. Ví dụ:

- Số lượng vé còn lại không được âm.
- Số tiền debit và credit phải được cập nhật theo cùng một nghiệp vụ.
- Mỗi task chỉ được chuyển từ PENDING sang RUNNING một lần.
- Một key chỉ được gắn với một giá trị khởi tạo hợp lệ.
- Tổng số connection đang mượn không vượt giới hạn.

Chọn công cụ đồng bộ bắt đầu từ invariant cần bảo vệ, không bắt đầu từ câu hỏi "nên dùng AtomicLong hay synchronized?". Một phép tăng counter có thể dùng atomic; kiểm tra rồi trừ tồn kho cần một thao tác có tính nguyên tử cho cả điều kiện và cập nhật; cập nhật nhiều cấu trúc cùng lúc có thể cần lock hoặc transaction ở tầng dữ liệu.

## 2. Atomic operation và linearizability

Một atomic operation được quan sát như thể nó xảy ra tại một thời điểm duy nhất giữa lúc bắt đầu và kết thúc. Những thread khác không nhìn thấy trạng thái dở dang của thao tác đó. Điểm logic tại đó thao tác có hiệu lực thường được gọi là *linearization point*.

Ví dụ, AtomicInteger.incrementAndGet() thực hiện tăng và trả về giá trị mới theo cách nguyên tử:

~~~java
AtomicInteger counter = new AtomicInteger();

int value = counter.incrementAndGet();
~~~

Nếu nhiều thread gọi đồng thời, mỗi lần tăng được tính đúng một lần. Các giá trị trả về không bị trùng do hai lần tăng cùng đọc và ghi một kết quả.

Atomicity ở đây chỉ áp dụng cho một thao tác trên biến atomic. Nó không tự bảo vệ một chuỗi lệnh:

~~~java
if (counter.get() < limit) {
    counter.incrementAndGet();
}
~~~

Hai thread vẫn có thể cùng thấy giá trị nhỏ hơn limit rồi cùng tăng, khiến giới hạn bị vượt. Đây là lỗi check-then-act: bước kiểm tra và bước cập nhật không nằm trong cùng một atomic operation.

Cần phân biệt:

- **Atomicity:** thao tác được quan sát như một đơn vị không bị xen giữa.
- **Visibility:** thay đổi của một thread có thể được thread khác nhìn thấy theo memory model.
- **Ordering:** ràng buộc thứ tự quan sát giữa các thao tác bộ nhớ.
- **Linearizability:** mỗi thao tác đồng thời có thể được sắp xếp như một thứ tự tuần tự hợp lệ, phù hợp với thời điểm gọi và trả về.

Các API atomic của Java cung cấp những bảo đảm memory semantics được quy định trong Java Memory Model. Không nên thay chúng bằng giả định rằng đọc/ghi một biến thông thường "đủ nhanh" nên chắc chắn an toàn.

## 3. Dùng AtomicLong/AtomicInteger cho cập nhật đơn giản

Các lớp trong java.util.concurrent.atomic phù hợp với trạng thái đơn lẻ được cập nhật đồng thời:

- AtomicInteger, AtomicLong: số nguyên và số dài.
- AtomicBoolean: cờ trạng thái.
- AtomicReference<T>: tham chiếu tới một object.
- AtomicStampedReference<T>: tham chiếu kèm stamp để hỗ trợ phát hiện một số trường hợp ABA.
- LongAdder, LongAccumulator: tích lũy số liệu dưới cập nhật cạnh tranh cao.

Ví dụ đếm số tác vụ hoàn tất:

~~~java
private final AtomicLong completed = new AtomicLong();

void onTaskCompleted() {
    completed.incrementAndGet();
}

long completedCount() {
    return completed.get();
}
~~~

Nếu counter là một giá trị cần đọc chính xác tại một thời điểm theo semantics atomic, AtomicLong là lựa chọn rõ ràng. Nếu nhiều thread cập nhật một metric thống kê với tần suất rất cao và snapshot không cần tuyến tính hóa tuyệt đối, LongAdder có thể giảm contention; phần sau sẽ trình bày trade-off này.

Không cần bọc mọi field bằng atomic. Nếu trạng thái chỉ được truy cập bởi một thread, hoặc đã được bảo vệ bằng cùng một lock, atomic wrapper có thể thêm độ phức tạp mà không đem lại lợi ích.

## 4. CAS và vòng lặp cập nhật

Nhiều thao tác atomic được xây dựng trên compare-and-set (CAS). CAS chỉ cập nhật giá trị nếu giá trị hiện tại vẫn bằng giá trị mà caller kỳ vọng:

~~~java
boolean updated = atomic.compareAndSet(expected, newValue);
~~~

Nếu thread khác đã thay đổi giá trị, CAS trả về false. Caller có thể đọc lại trạng thái và thử lại.

Ví dụ tăng có điều kiện:

~~~java
AtomicInteger counter = new AtomicInteger();

boolean tryIncrementWithinLimit(int limit) {
    while (true) {
        int current = counter.get();

        if (current >= limit) {
            return false;
        }

        int next = current + 1;
        if (counter.compareAndSet(current, next)) {
            return true;
        }
    }
}
~~~

CAS bảo đảm mỗi lần tăng thành công dựa trên giá trị đã kiểm tra. Hàm trả về true khi đã lấy được một vị trí và false khi giới hạn đã đạt. Nếu nhiều thread tranh cập nhật, một số lần CAS sẽ thất bại và phải retry. Khi contention cao, vòng lặp có thể tiêu thụ CPU dù thread không chờ lock theo cách truyền thống.

Cần xác định hành vi khi đạt limit: ví dụ trả về trạng thái từ chối, ném exception nghiệp vụ hoặc chờ theo deadline. Không nên chỉ trả số hiện tại nếu caller cần biết rõ thao tác có được chấp nhận hay không.

### CAS không có nghĩa là luôn nhanh hơn lock

CAS thường hữu ích khi thao tác ngắn và contention thấp hoặc vừa. Khi rất nhiều thread liên tục cập nhật cùng một biến, cache line chứa biến đó phải được đồng bộ giữa các core; CAS thất bại lặp lại có thể tốn CPU. Một lock có thể hoạt động tốt hơn nếu vùng critical section dài hoặc contention cao vì thread chờ được park thay vì liên tục retry.

Lựa chọn cần dựa trên workload và phép đo. "Lock-free" mô tả một thuộc tính tiến triển của thuật toán, không có nghĩa là không có chi phí hoặc mọi thread đều hoàn tất trong thời gian cố định.

## 5. Cập nhật nhiều field bằng AtomicReference

Khi nhiều field phải thay đổi như một đơn vị, có thể gom chúng vào một object bất biến và dùng AtomicReference để thay thế toàn bộ trạng thái.

Ví dụ một cấu hình có giới hạn và số lượng đang dùng:

~~~java
record CapacityState(int limit, int inUse) {}

private final AtomicReference<CapacityState> state =
        new AtomicReference<>(new CapacityState(100, 0));

boolean acquireOne() {
    while (true) {
        CapacityState current = state.get();

        if (current.inUse() >= current.limit()) {
            return false;
        }

        CapacityState next =
                new CapacityState(current.limit(), current.inUse() + 1);

        if (state.compareAndSet(current, next)) {
            return true;
        }
    }
}
~~~

Thay đổi tham chiếu là điểm tuyến tính hóa; caller quan sát một cặp limit/inUse nhất quán thay vì đọc hai field riêng lẻ ở hai thời điểm khác nhau.

Ví dụ dùng Java record, có từ Java 16. Cần bổ sung phương thức release và cập nhật limit bằng cùng quy tắc CAS; không được giảm inUse dưới 0. Cấu trúc bất biến giúp tránh sửa object state tại chỗ sau khi đã công bố tham chiếu.

Với object state lớn hoặc cập nhật rất thường xuyên, tạo object mới cho mỗi lần CAS có thể tăng allocation. Khi đó hãy cân nhắc lock bảo vệ state, chia nhỏ trạng thái độc lập hoặc cấu trúc dữ liệu phù hợp. Đừng tối ưu allocation trước khi đo contention và GC.

## 6. Side effect trong hàm update có thể chạy nhiều lần

Các phương thức như updateAndGet, getAndUpdate hoặc accumulateAndGet có thể gọi hàm cập nhật nhiều lần khi CAS thất bại và phải retry.

Ví dụ an toàn:

~~~java
AtomicInteger value = new AtomicInteger(10);

int updated = value.updateAndGet(current -> current + 5);
~~~

Hàm chỉ tính giá trị mới từ input, không tạo side effect bên ngoài.

Ví dụ nguy hiểm:

~~~java
value.updateAndGet(current -> {
    sendEmail(); // Có thể được gọi nhiều lần khi CAS retry.
    return current + 1;
});
~~~

Nếu lambda chạy lại, email có thể được gửi nhiều lần dù chỉ một lần cập nhật atomic thành công. Hàm update nên thuần (pure) và không thực hiện I/O, ghi database, tăng counter khác hoặc thay đổi trạng thái bên ngoài.

Nếu cần side effect gắn với một lần chuyển trạng thái, hãy tách bước: thực hiện CAS thành công trước, sau đó phát sự kiện theo một cơ chế có semantics phù hợp; với nghiệp vụ quan trọng, cân nhắc transactional outbox hoặc cơ chế idempotency.

## 7. ABA problem và cách hiểu đúng

ABA xảy ra khi một thread đọc giá trị A, bị tạm dừng; thread khác thay đổi A thành B rồi lại thành A. Khi thread đầu tiếp tục CAS với expected A, phép so sánh có thể thành công dù trạng thái đã thay đổi qua một chu kỳ.

Với counter đơn giản, ABA có thể không ảnh hưởng nếu chỉ quan tâm giá trị hiện tại. Với cấu trúc tham chiếu hoặc thuật toán dựa vào lịch sử thay đổi, ABA có thể làm mất thông tin về việc trạng thái đã đi qua B.

AtomicStampedReference gắn thêm stamp/version:

~~~java
AtomicStampedReference<String> reference =
        new AtomicStampedReference<>("A", 0);

int[] stampHolder = new int[1];
String current = reference.get(stampHolder);
int stamp = stampHolder[0];

reference.compareAndSet(
        current,
        "B",
        stamp,
        stamp + 1
);
~~~

Khi cập nhật, cả tham chiếu và stamp đều được so sánh. Stamp cần được tăng theo quy ước nhất quán. Đây không phải giải pháp tự động cho mọi vấn đề concurrency; phải xác định liệu lịch sử thay đổi có quan trọng với invariant hay không.

## 8. LongAdder khi nhiều thread cùng cập nhật metric

AtomicLong có một điểm cập nhật chung. Với counter được cập nhật cực kỳ thường xuyên bởi nhiều thread, các core có thể tranh cùng cache line. LongAdder giảm tranh chấp bằng cách phân tán cập nhật vào nhiều cell và tổng hợp khi đọc.

~~~java
private final LongAdder requestCount = new LongAdder();

void onRequest() {
    requestCount.increment();
}

long requestCountSnapshot() {
    return requestCount.sum();
}
~~~

LongAdder thường phù hợp cho metric thống kê như request count, task completed hoặc số lần lỗi, nơi cần throughput cập nhật cao. sum() trả về tổng quan sát tại thời điểm đọc nhưng không phải snapshot tuyến tính hóa với mọi update đang diễn ra; kết quả có thể không phản ánh một điểm thời gian duy nhất trong lúc các thread đang cập nhật.

Không dùng LongAdder để bảo vệ invariant như "không bao giờ cấp quá 100 permit" hoặc số dư tài chính cần cập nhật chính xác theo giao dịch. Với các quyết định cần một giá trị atomic chính xác, dùng primitive phù hợp như CAS, lock hoặc transaction.

### So sánh nhanh

| Tiêu chí | AtomicLong | LongAdder |
|---|---|---|
| Cập nhật | Một biến atomic | Phân tán qua nhiều cell khi cần |
| Đọc tổng | get() với semantics atomic | sum() không phải snapshot tuyến tính hóa |
| Contention cao | Có thể tranh chấp trên một điểm cập nhật | Thường tăng throughput cập nhật |
| Bảo vệ giới hạn/invariant | Phù hợp khi dùng đúng thao tác atomic | Không phù hợp để quyết định dựa trên tổng chính xác |
| Trường hợp điển hình | Sequence, trạng thái, quota counter | Metric thống kê, tần suất sự kiện |

sumThenReset() cũng cần được dùng theo semantics của nó: nó lấy tổng và reset các cell, nhưng không nên xem đây là một thao tác giao dịch chính xác với mọi update đồng thời nếu ứng dụng cần accounting không mất sự kiện. Với thống kê có yêu cầu không mất dữ liệu, cần thiết kế snapshot/aggregation có kiểm soát.

## 9. Concurrent collection giải quyết vấn đề gì?

Concurrent collection cung cấp thao tác an toàn khi nhiều thread truy cập cùng một cấu trúc dữ liệu. Chúng giúp giảm nhu cầu tự viết lock cho các thao tác cơ bản.

Một số lựa chọn trong java.util.concurrent:

- ConcurrentHashMap: map cho truy cập đồng thời, phù hợp lookup/update theo key.
- ConcurrentLinkedQueue: queue không blocking dựa trên liên kết, phù hợp nhiều producer/consumer không cần chờ.
- ConcurrentLinkedDeque: deque không blocking.
- ConcurrentSkipListMap và ConcurrentSkipListSet: cấu trúc có thứ tự hỗ trợ truy cập đồng thời.
- CopyOnWriteArrayList: phù hợp khi đọc rất nhiều và cập nhật rất ít.
- BlockingQueue như ArrayBlockingQueue, LinkedBlockingQueue: phối hợp producer/consumer với thao tác chờ và capacity tùy implementation.

Không có một concurrent collection tốt nhất cho mọi workload. Hãy chọn theo thứ tự dữ liệu, tần suất đọc/ghi, yêu cầu blocking, giới hạn capacity và semantics iterator.

## 10. ConcurrentHashMap: thao tác nguyên tử theo key

ConcurrentHashMap cho phép nhiều thread đọc và cập nhật map đồng thời. Các thao tác đơn lẻ như get, putIfAbsent, remove(key, value) và computeIfAbsent có semantics đồng bộ theo API.

Ví dụ tạo giá trị nếu key chưa có:

~~~java
ConcurrentHashMap<String, Config> configs =
        new ConcurrentHashMap<>();

Config config = configs.computeIfAbsent(
        tenantId,
        id -> loadConfigFromStore(id)
);
~~~

computeIfAbsent giúp gộp bước kiểm tra và cài đặt giá trị theo key thành một thao tác map. Tuy nhiên, mapping function nên ngắn và không thực hiện thao tác cập nhật map đệ quy có thể xung đột. Hàm có thể làm các thread khác chờ trên một vùng cập nhật liên quan đến key/bin; nếu tải tạo nhiều key cùng vùng hoặc hàm khởi tạo chậm, throughput có thể bị ảnh hưởng.

Nếu loadConfigFromStore thực hiện network hoặc database I/O chậm, cân nhắc tách bước tải khỏi thao tác map: dùng một future/promise làm giá trị, hoặc một cơ chế cache có loading semantics và timeout rõ ràng. Cần xử lý exceptional completion để entry lỗi không bị giữ mãi.

### ConcurrentHashMap không bảo vệ invariant ngoài map

Ví dụ sau không nguyên tử:

~~~java
if (!map.containsKey(key)) {
    map.put(key, createValue());
}
~~~

Hai thread có thể cùng thấy key chưa tồn tại và cùng tạo value. Nếu việc tạo value có side effect, side effect có thể chạy hai lần. Dùng putIfAbsent hoặc computeIfAbsent nếu semantics phù hợp.

Tương tự, thao tác cập nhật map và tăng một counter bên ngoài map không tự tạo thành một giao dịch. Nếu hai thay đổi phải thành công hoặc thất bại cùng nhau, cần một cơ chế đồng bộ bao trùm cả invariant hoặc lưu trạng thái trong một value nguyên tử.

## 11. Iterator của concurrent collection không phải snapshot toàn bộ

Nhiều concurrent collection cung cấp iterator *weakly consistent*. Iterator có thể quan sát một số cập nhật xảy ra sau khi iterator được tạo, nhưng không bảo đảm phản ánh toàn bộ collection tại một thời điểm duy nhất.

Điều này thường phù hợp với dashboard, background scan hoặc tác vụ thống kê không yêu cầu snapshot tuyệt đối. Nhưng nếu nghiệp vụ cần duyệt chính xác một tập phần tử tại một thời điểm, phải dùng cơ chế snapshot hoặc đồng bộ phù hợp.

CopyOnWriteArrayList có semantics khác: iterator duyệt snapshot của mảng tại thời điểm iterator được tạo. Điều này hữu ích cho danh sách listener đọc thường xuyên, cập nhật hiếm; mỗi lần ghi tạo bản sao mảng mới nên chi phí ghi và memory allocation cao.

Không giả định mọi concurrent collection đều dùng cùng một mô hình iterator. Hãy đọc hợp đồng API cụ thể trước khi xây logic dựa trên thời điểm nhìn thấy phần tử.

## 12. Chọn queue theo backpressure và vòng đời task

Trong module quản lý runtime, queue là một phần của ngân sách bộ nhớ và tiến độ task. Chọn queue không chỉ dựa trên tốc độ enqueue/dequeue.

| Queue | Đặc điểm | Khi cân nhắc |
|---|---|---|
| ArrayBlockingQueue | Bounded, mảng cố định, có thể dùng fair lock | Muốn capacity rõ và kiểm soát backlog |
| LinkedBlockingQueue | Linked nodes, có thể bounded hoặc gần như không giới hạn tùy constructor | Cần queue liên kết; phải đặt capacity rõ nếu muốn giới hạn |
| SynchronousQueue | Không giữ phần tử; cần handoff trực tiếp | Muốn producer giao task cho consumer đang sẵn sàng |
| ConcurrentLinkedQueue | Non-blocking, không có capacity hữu hạn tích hợp | Queue chia sẻ khi caller tự quản lý giới hạn tải |
| PriorityBlockingQueue | Ưu tiên phần tử, không có capacity hữu hạn mặc định | Cần thứ tự ưu tiên; phải tự kiểm soát backlog |

Queue unbounded có thể giữ task, payload và context lâu hơn dự kiến, làm heap tăng. Queue bounded tạo điểm giới hạn rõ, nhưng khi đầy phải có chính sách chờ, từ chối, caller-runs hoặc loại bỏ. Backpressure phải được thiết kế cùng với deadline và tính chất nghiệp vụ của task.

ConcurrentLinkedQueue là thread-safe nhưng không tự giới hạn số phần tử. Thêm semaphore để giới hạn số task cần được thiết kế cẩn thận để permit được release cả khi dequeue, cancel hoặc task bị bỏ; nếu không, bộ đếm permit có thể lệch với số phần tử thật.

## 13. Chi phí contention là gì?

Contention xảy ra khi nhiều thread cùng tranh quyền truy cập một tài nguyên hoặc điểm đồng bộ. Nó có thể xuất hiện với:

- Một lock bảo vệ cấu trúc dữ liệu dùng chung.
- Một biến atomic được cập nhật liên tục.
- Một key nóng trong ConcurrentHashMap.
- Một queue có producer/consumer quá đông.
- Một semaphore giới hạn resource mà quá nhiều task cùng chờ.
- Một cache line bị nhiều core ghi luân phiên.

Chi phí có thể bao gồm:

- Thread bị block, park và unpark.
- Context switch và scheduler overhead.
- CAS thất bại và retry.
- Cache coherence traffic giữa CPU core.
- Lock convoying khi thread giữ lock lâu.
- Throughput giảm và tail latency tăng.
- Task giữ object/resource lâu hơn do phải chờ.

Thread-safe không có nghĩa là contention-free. Một cấu trúc dữ liệu đúng về concurrency vẫn có thể trở thành điểm nghẽn khi tất cả request tập trung vào cùng key hoặc cùng counter.

## 14. Lock contention và CAS contention

### Lock contention

Nếu nhiều thread cùng cần một lock, chỉ một thread vào critical section tại một thời điểm. Các thread khác phải chờ. Nếu critical section chứa I/O, logging chậm hoặc xử lý dài, thời gian chờ tăng nhanh.

Giữ critical section ngắn:

~~~java
synchronized (lock) {
    localState = sharedState;
}

// Tính toán ngoài lock nếu không cần bảo vệ shared state.
Result result = calculate(localState);

synchronized (lock) {
    sharedState = merge(sharedState, result);
}
~~~

Ví dụ chỉ hợp lệ nếu việc tách đọc/tính/merge vẫn bảo toàn invariant. Không thể chuyển công việc ra ngoài lock một cách máy móc nếu trạng thái có thể thay đổi khiến kết quả tính toán không còn hợp lệ.

### CAS contention

Với CAS, nhiều thread có thể cùng thử cập nhật một giá trị. Chỉ một thread thắng; các thread còn lại đọc lại và thử lại. Khi contention tăng, số lần retry có thể tăng và CPU bị tiêu hao cho công việc không tạo ra tiến triển nghiệp vụ.

CAS phù hợp với cập nhật ngắn và trạng thái đơn giản. Với trạng thái phức tạp hoặc contention cao, lock có thể dễ hiểu và hiệu quả hơn. Phải đo thay vì mặc định CAS luôn tốt hơn synchronized.

## 15. False sharing và cache line

False sharing xảy ra khi các biến độc lập về logic nằm gần nhau trong cùng cache line và được các core khác nhau ghi thường xuyên. Các core phải liên tục đồng bộ cache line dù chúng không cập nhật cùng một biến logic.

Ví dụ có nhiều counter theo worker được đặt sát nhau trong một cấu trúc dữ liệu. Mỗi worker cập nhật counter riêng nhưng các counter có thể chia sẻ cache line, làm giảm hiệu năng.

Một số thư viện hoặc cấu trúc hiệu năng cao dùng padding hoặc layout đặc biệt để giảm false sharing. Không nên tự thêm padding vào mọi object: kích thước heap có thể tăng và JVM có thể thay đổi layout. Trước tiên cần xác nhận bằng benchmark/profiler phù hợp; LongAdder cũng được thiết kế để giảm contention cho bộ tích lũy bằng cách phân tán cập nhật.

## 16. Giảm contention bằng cách chia nhỏ điểm cập nhật

Một số cách thường hữu ích:

- **Striping:** chia một counter hoặc lock thành nhiều stripe; cập nhật theo stripe rồi tổng hợp khi đọc.
- **Per-thread/per-task aggregation:** tích lũy cục bộ rồi gộp theo lô thay vì cập nhật shared state mỗi phần tử.
- **Sharding theo key:** phân phối dữ liệu để tránh mọi request cùng truy cập một vùng.
- **Batching:** gộp nhiều cập nhật thành một lần ghi.
- **Immutable snapshot:** tạo trạng thái bất biến mới rồi công bố một tham chiếu khi cập nhật không quá thường xuyên.
- **Giảm vùng critical section:** không thực hiện I/O, logging hoặc callback bên trong lock.
- **Giới hạn concurrency:** không để số thread tranh cùng một resource vượt năng lực của resource đó.

Các kỹ thuật này có trade-off. Striping làm việc đọc tổng phức tạp hơn; batching tăng độ trễ cập nhật; sharding làm việc truy vấn nhiều shard khó hơn; immutable snapshot có thể tăng allocation. Cần xác định metric nào đang xấu và tối ưu đúng điểm đó.

## 17. Đo contention và kiểm chứng hiệu năng

Không kết luận contention chỉ từ CPU cao hoặc latency tăng. Hãy ghép các nguồn dữ liệu:

- JFR events liên quan đến Java monitor contention, thread park và lock.
- Thread dump để tìm nhiều thread cùng chờ một monitor hoặc ở cùng stack.
- CPU profile để phát hiện CAS loop hoặc retry nóng.
- Allocation profile nếu cấu trúc immutable hoặc wrapper tạo quá nhiều object.
- Throughput và p95/p99 latency theo concurrency.
- Queue depth, task age và active worker.
- Số lần retry/CAS fail nếu ứng dụng tự instrument.
- Tỷ lệ lock wait và thời gian giữ lock nếu thư viện hỗ trợ.

Với microbenchmark, dùng JMH và thay đổi số thread để quan sát điểm bão hòa. Đo cả 1, 2, 4, 8... thread và giữ cùng workload. Nếu throughput ngừng tăng trong khi CPU hoặc lock wait tăng, có thể đã chạm điểm contention hoặc giới hạn tài nguyên khác.

Không bật profiler nặng ở production mà chưa đánh giá overhead. Có thể bắt đầu bằng JFR cấu hình phù hợp và kiểm tra trên staging trước.

## 18. Ví dụ chọn công cụ theo invariant

| Nhu cầu | Lựa chọn ban đầu | Lý do và lưu ý |
|---|---|---|
| Đếm số task hoàn tất chính xác | AtomicLong | Một cập nhật atomic trên counter |
| Đếm request rất nóng để thống kê | LongAdder | Tăng throughput update; sum không phải snapshot tuyến tính hóa |
| Giới hạn số operation đang chạy | Semaphore hoặc CAS state | Bảo vệ check-and-acquire; phải release đúng một lần |
| Lưu trạng thái immutable gồm nhiều field | AtomicReference | Thay toàn bộ snapshot qua CAS |
| Map cache truy cập đồng thời | ConcurrentHashMap | Dùng computeIfAbsent/putIfAbsent đúng semantics |
| Danh sách listener đọc nhiều, sửa ít | CopyOnWriteArrayList | Iterator snapshot; ghi tạo bản sao |
| Producer/consumer có giới hạn backlog | ArrayBlockingQueue hoặc bounded LinkedBlockingQueue | Capacity hữu hạn và hành vi khi đầy rõ |
| Cập nhật nhiều field hoặc nhiều cấu trúc theo invariant chung | synchronized/Lock hoặc transaction | Cần một vùng đồng bộ bao trùm cả invariant |

Đây là điểm khởi đầu, không phải quy tắc cứng. Cấu trúc đúng còn phụ thuộc tỷ lệ đọc/ghi, số key nóng, yêu cầu snapshot, fairness, timeout và mức contention thực tế.

## 19. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng atomic cho từng field nhưng invariant trải trên nhiều field | Trạng thái kết hợp có thể sai | Gom state trong AtomicReference hoặc bảo vệ bằng lock |
| Check-then-act với get() rồi incrementAndGet() | Vượt giới hạn hoặc cập nhật trùng | CAS loop, semaphore hoặc lock |
| Dùng LongAdder để kiểm soát quota | Quyết định dựa trên tổng không có semantics atomic cần thiết | Dùng AtomicLong/CAS hoặc Semaphore |
| Gọi I/O trong computeIfAbsent | Giữ đường cập nhật lâu, làm tăng chờ | Dùng future/loading cache và timeout |
| Coi concurrent iterator là snapshot | Bỏ sót hoặc thấy phần tử theo thời điểm không đồng nhất | Chọn snapshot hoặc đồng bộ nếu nghiệp vụ yêu cầu |
| Dùng queue unbounded | Backlog và heap tăng | Đặt capacity và backpressure |
| Cho rằng CAS luôn nhanh hơn lock | Retry có thể tiêu thụ CPU khi contention cao | Benchmark lock và CAS trên workload thật |
| Giữ lock khi gọi callback ngoài | Deadlock hoặc lock wait kéo dài | Tách callback khỏi critical section nếu invariant cho phép |
| Dùng metric label theo key/task ID | Cardinality tăng và tốn bộ nhớ metrics | Dùng nhãn tổng quát, chi tiết đưa vào log/trace |

## 20. Quy trình chọn và triển khai đồng bộ

1. **Viết invariant:** xác định điều kiện nào phải luôn đúng khi có nhiều thread.
2. **Xác định phạm vi trạng thái:** một biến, một object state, một collection hay nhiều cấu trúc cùng lúc.
3. **Chọn semantics:** cần atomic update, snapshot, ordering, blocking hay backpressure?
4. **Chọn cấu trúc tối thiểu:** atomic primitive, AtomicReference, concurrent collection, queue, semaphore hoặc lock.
5. **Xác định failure path:** exception, cancellation, timeout và shutdown có giữ invariant không?
6. **Instrument:** đo lock wait, CAS retry, queue depth, task age và latency.
7. **Benchmark:** thử mức concurrency tương đương production, so sánh throughput và tail latency.
8. **Kiểm thử race:** chạy nhiều thread với interleaving khác nhau, xác minh invariant và kết quả cuối.
9. **Theo dõi production:** so sánh contention với CPU, GC, heap và dependency metrics.

Không nên chọn cấu trúc chỉ vì tên có chữ Atomic hoặc Concurrent. Hãy chọn theo semantics cần bảo đảm rồi kiểm tra chi phí dưới tải thật.

## 21. Checklist review

- [ ] Invariant được mô tả rõ trước khi chọn primitive đồng bộ.
- [ ] Không có check-then-act trên shared state mà thiếu atomicity.
- [ ] Atomic operation chỉ được dùng cho phạm vi state mà nó bảo vệ.
- [ ] Hàm truyền vào updateAndGet không có side effect.
- [ ] CAS loop có điều kiện dừng và xử lý contention phù hợp.
- [ ] ABA được xem xét nếu thuật toán phụ thuộc lịch sử trạng thái.
- [ ] LongAdder chỉ dùng cho thống kê phù hợp, không dùng để bảo vệ quota.
- [ ] Concurrent collection được dùng theo đúng semantics iterator và update.
- [ ] Queue có capacity và backpressure rõ ràng khi backlog cần giới hạn.
- [ ] Không gọi I/O chậm trong critical section hoặc mapping function.
- [ ] Đã xem xét lock contention, CAS retry và false sharing khi hiệu năng giảm.
- [ ] Đã benchmark ở nhiều mức concurrency và đo p95/p99.
- [ ] Có kiểm thử đồng thời để xác minh invariant.

Atomic operation giúp cập nhật một trạng thái đơn lẻ theo cách có thể tuyến tính hóa; concurrent collection bảo vệ các thao tác trên cấu trúc dữ liệu; contention cho biết chi phí khi nhiều thread tranh cùng điểm cập nhật. Khi bắt đầu từ invariant, chọn đúng semantics và đo dưới tải đại diện, ứng dụng có thể giữ trạng thái nhất quán mà không tạo thêm điểm nghẽn đồng bộ không cần thiết.

