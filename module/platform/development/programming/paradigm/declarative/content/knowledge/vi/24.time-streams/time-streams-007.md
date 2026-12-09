# Áp lực ngược (backpressure) và giới hạn khả năng tiếp nhận

Một stream có thể phát dữ liệu nhanh hơn tốc độ consumer xử lý. Nếu producer tiếp tục gửi mà downstream không thể theo kịp, dữ liệu sẽ tích tụ trong queue, buffer hoặc bộ nhớ của các operator trung gian. Hệ thống có thể tăng độ trễ, cạn bộ nhớ, spill ra đĩa, từ chối kết nối hoặc sụp đổ dây chuyền.

**Backpressure** là cách truyền tín hiệu về khả năng tiếp nhận từ downstream về upstream để điều tiết lượng dữ liệu được phát hoặc được yêu cầu. Mục tiêu là giữ cho luồng xử lý nằm trong giới hạn tài nguyên và duy trì hành vi có thể dự đoán khi tải tăng.

Backpressure đặc biệt quan trọng trong hệ thống xử lý stream, nơi producer và consumer chạy độc lập, có tốc độ khác nhau và có thể thay đổi theo thời gian. Thiết kế tốt cần trả lời: consumer có thể nhận bao nhiêu phần tử, queue tối đa bao nhiêu, khi quá tải thì giữ, bỏ, làm chậm hay từ chối dữ liệu, và khi hủy subscription thì tài nguyên được giải phóng thế nào.

## 1. Vấn đề: producer nhanh hơn consumer

Giả sử một dịch vụ nhận sự kiện thanh toán:

- Producer phát 8.000 event mỗi giây.
- Consumer chỉ xử lý được 5.000 event mỗi giây.
- Phần chênh lệch là 3.000 event mỗi giây.

Nếu producer cứ tiếp tục gửi, queue tăng khoảng 3.000 event mỗi giây. Sau 60 giây, queue có thể tích lũy thêm khoảng 180.000 event, chưa tính burst, retry hoặc nhiều consumer khác.

~~~text
Producer: 8,000 event/s
        |
        v
   [ Queue tăng ]
        |
        v
Consumer: 5,000 event/s

Chênh lệch: +3,000 event/s
~~~

Nếu mỗi event chiếm trung bình 2 KB trong bộ nhớ, 180.000 event tương đương khoảng 360 MB payload thô. Object overhead, reference, queue node và metadata có thể làm lượng heap thực tế lớn hơn nhiều.

Tăng buffer chỉ trì hoãn thời điểm đầy. Nếu tốc độ đến trung bình tiếp tục cao hơn tốc độ xử lý, mọi buffer hữu hạn cuối cùng đều đầy.

## 2. Backpressure là gì?

Backpressure là tín hiệu hoặc cơ chế điều khiển cho biết downstream có thể tiếp nhận thêm bao nhiêu dữ liệu. Upstream dùng tín hiệu đó để giảm tốc độ phát, chỉ phát khi có demand, hoặc áp dụng chính sách quá tải đã định nghĩa.

Trong Reactive Streams, subscriber gửi yêu cầu demand bằng `request(n)` thông qua subscription. Publisher chỉ được phát tối đa số phần tử đã được yêu cầu, theo giao thức. Đây là backpressure dựa trên demand.

Trong hệ thống khác, backpressure có thể được biểu hiện bằng:

- Tạm dừng đọc từ socket hoặc message broker.
- Giảm số request đang in-flight.
- Giảm tốc độ producer.
- Chỉ poll thêm dữ liệu khi downstream còn capacity.
- Từ chối request mới hoặc trả tín hiệu retry.
- Giảm mức parallelism hoặc batch size.

Không phải mọi hệ thống đều dùng cùng một giao thức. Điểm chung là khả năng tiếp nhận của downstream ảnh hưởng đến lượng công việc upstream được phép đẩy tiếp.

## 3. Phân biệt backpressure, buffering và load shedding

Ba cơ chế thường bị nhầm lẫn:

| Cơ chế | Vai trò | Khi nào hữu ích |
|---|---|---|
| Backpressure | Điều tiết upstream theo demand/capacity downstream | Khi upstream có thể giảm tốc hoặc chờ |
| Buffering | Giữ dữ liệu tạm thời để hấp thụ burst hoặc lệch nhịp ngắn hạn | Khi tải tăng trong thời gian ngắn và queue có giới hạn |
| Load shedding | Chủ động bỏ hoặc từ chối một phần tải khi không thể xử lý hết | Khi bảo vệ hệ thống quan trọng hơn xử lý mọi request |

Buffering không tự tạo backpressure. Một queue không giới hạn chỉ che giấu việc producer đang vượt consumer. Load shedding cũng không giống backpressure: nó loại bỏ công việc thay vì yêu cầu upstream chậm lại.

Một hệ thống có thể kết hợp cả ba: dùng backpressure để điều tiết bình thường, buffer nhỏ để hấp thụ burst, và load shedding khi queue chạm giới hạn.

## 4. Mô hình producer, operator và consumer

Một pipeline stream thường có nhiều giai đoạn:

~~~text
Source
  |
  v
Decode
  |
  v
Filter
  |
  v
Enrich
  |
  v
Aggregate
  |
  v
Sink
~~~

Mỗi operator có thể làm thay đổi tốc độ hoặc số lượng phần tử:

- Filter có thể loại bỏ nhiều phần tử.
- FlatMap có thể biến một phần tử thành nhiều phần tử.
- Buffer gom phần tử trước khi chuyển tiếp.
- Async boundary có thể tạo queue riêng.
- Join/window có thể giữ state và chờ dữ liệu từ nhiều nguồn.
- Sink có thể chậm do database, network hoặc downstream service.

Backpressure phải truyền qua toàn pipeline. Nếu một async boundary có queue không giới hạn, tín hiệu điều tiết có thể bị ngắt tại đó và dữ liệu tiếp tục tích tụ.

## 5. Push và pull

Hai cách truyền dữ liệu cơ bản:

**Push:** producer chủ động gọi consumer để gửi phần tử khi có dữ liệu.

~~~java
for (Event event : events) {
    subscriber.onNext(event);
}
~~~

Nếu consumer chậm, producer vẫn có thể tiếp tục gọi onNext, trừ khi có cơ chế bổ sung để điều tiết. Push thuần túy dễ tạo quá tải.

**Pull:** consumer chủ động lấy phần tử tiếp theo:

~~~java
while (hasNext()) {
    Event event = iterator.next();
    process(event);
}
~~~

Consumer quyết định thời điểm lấy phần tử. Đây là cách tự nhiên để điều tiết tốc độ, nhưng không phải nguồn nào cũng có thể chờ consumer pull, ví dụ event từ thiết bị hoặc broker đang liên tục nhận dữ liệu.

Reactive Streams kết hợp hai ý tưởng: dữ liệu được push qua callback, nhưng subscriber điều khiển số phần tử publisher được phép phát bằng demand. Có thể xem đây là push có flow control.

## 6. Reactive Streams protocol

Reactive Streams định nghĩa bốn interface cốt lõi:

- `Publisher<T>`: phát các phần tử.
- `Subscriber<T>`: nhận phần tử và tín hiệu kết thúc/lỗi.
- `Subscription`: kết nối publisher-subscriber, cho phép request và cancel.
- `Processor<T, R>`: vừa là subscriber của upstream vừa là publisher của downstream.

Luồng tín hiệu cơ bản:

~~~text
Subscriber                 Publisher
    |                          |
    |<------ onSubscribe ------|
    |                          |
    |------ request(10) ------>|
    |                          |
    |<-------- onNext ---------|
    |<-------- onNext ---------|
    |<-------- ... ------------|
    |                          |
    |------ request(5) ------->|
    |                          |
    |<-------- onNext ---------|
    |                          |
    |<------ onComplete -------|
~~~

Quy tắc quan trọng:

- onSubscribe được gửi trước các tín hiệu khác.
- Subscriber gọi `request(n)` với n dương để cấp thêm demand.
- Publisher không được phát nhiều onNext hơn demand đã cấp.
- Publisher gửi tối đa một tín hiệu kết thúc: onComplete hoặc onError.
- Sau tín hiệu kết thúc, không được phát thêm onNext.
- Subscriber có thể gọi cancel() để hủy subscription.
- Các callback của một subscription được tuần tự hóa theo giao thức; không được gọi đồng thời tùy tiện trên cùng subscriber.

Chỉ onNext tiêu thụ demand; tín hiệu kết thúc không cần một request riêng. Nhiều implementation cộng dồn demand và bão hòa ở Long.MAX_VALUE để tránh tràn số khi cộng nhiều request.

Đây là mô tả khái quát của Reactive Streams protocol. Khi triển khai thư viện hoặc bridge giữa API, cần tuân thủ đầy đủ specification về tín hiệu, demand và concurrency.

## 7. Demand và request(n)

Demand là số phần tử subscriber sẵn sàng nhận thêm. Khi subscriber gọi:

~~~java
subscription.request(10);
~~~

nó cho phép publisher phát tối đa 10 phần tử bổ sung cho subscription đó. Sau khi nhận các phần tử, subscriber có thể yêu cầu thêm.

Demand được tích lũy. Nếu subscriber request 10 rồi request thêm 5 trước khi nhận đủ, tổng demand tăng thêm 15 phần tử, trừ khi đã có phần tử được phát trong khoảng đó.

`request(Long.MAX_VALUE)` thường được dùng để biểu thị demand gần như không giới hạn. Điều này làm mất lợi ích điều tiết theo số lượng ở subscription đó; publisher có thể phát liên tục theo tốc độ của chính nó. Không nên dùng mặc định nếu consumer có giới hạn rõ ràng.

Giá trị request không hợp lệ (n <= 0) vi phạm protocol và phải được xử lý theo quy tắc của Reactive Streams implementation, thường dẫn đến tín hiệu lỗi.

## 8. Một Subscriber yêu cầu dữ liệu theo từng phần tử

Ví dụ Java dùng `java.util.concurrent.Flow`, có từ Java 9:

~~~java
final class OneByOneSubscriber<T> implements Flow.Subscriber<T> {
    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(T item) {
        try {
            process(item);
            subscription.request(1);
        } catch (RuntimeException error) {
            subscription.cancel();
            report(error);
        }
    }

    @Override
    public void onError(Throwable error) {
        report(error);
    }

    @Override
    public void onComplete() {
        finish();
    }
}
~~~

Subscriber yêu cầu một phần tử khi đăng ký. Sau khi xử lý xong phần tử đó, nó yêu cầu thêm một phần tử. Vì vậy, lượng dữ liệu đang được phép chuyển đến subscriber luôn nhỏ.

Ví dụ chỉ request phần tử tiếp theo sau khi xử lý thành công. Nếu process thất bại, subscriber hủy subscription và chuyển lỗi sang xử lý riêng. Ứng dụng thật cần xác định lỗi này là lỗi cục bộ của consumer hay phải kết thúc toàn pipeline, đồng thời bảo đảm report không ném lỗi ngược vào callback.

Nếu xử lý bất đồng bộ, không nên request phần tử mới ngay khi bắt đầu xử lý phần tử hiện tại. Hãy request khi công việc đã hoàn tất hoặc khi có capacity, nếu không subscriber có thể tích lũy nhiều tác vụ đang chạy.

## 9. Flow API của Java và Reactive Streams

Java 9 giới thiệu `java.util.concurrent.Flow` với các interface Publisher, Subscriber, Subscription và Processor. Các interface này được thiết kế tương ứng với Reactive Streams để hỗ trợ flow control trong thư viện chuẩn Java.

Các thư viện như Project Reactor và RxJava có API riêng và có thể cung cấp adapter giữa interface của chúng với Reactive Streams hoặc Flow. Tuy nhiên, không nên giả định mọi API stream trong Java đều có backpressure.

Ví dụ:

- `java.util.stream.Stream` là abstraction xử lý tập dữ liệu đồng bộ; nó không có protocol request(n) của Reactive Streams.
- `Flow.Publisher` có protocol demand.
- Reactor `Flux` hỗ trợ backpressure theo Reactive Streams.
- Một Observable-style API có thể dùng semantics push không có demand; hành vi phụ thuộc thư viện và loại stream.

Khi tích hợp hai mô hình, cần kiểm tra adapter đang buffer, drop, block hay chuyển đổi demand ra sao.

### SubmissionPublisher

Java cung cấp `SubmissionPublisher<T>` như một publisher bất đồng bộ triển khai `Flow.Publisher<T>`. Nó duy trì buffer riêng cho subscriber và cho phép đặt capacity tối đa:

~~~java
SubmissionPublisher<Event> publisher =
    new SubmissionPublisher<>(executor, 256);

publisher.subscribe(subscriber);
publisher.submit(event);
~~~

submit có thể chờ khi subscriber bị chậm và buffer tương ứng đã đầy. Các overload của offer cho phép thử gửi mà không chờ vô hạn và cung cấp handler để quyết định cách xử lý subscriber bị lag, chẳng hạn drop hoặc thử lại. Vì vậy, cần chọn API gửi phù hợp với yêu cầu latency và durability; không coi SubmissionPublisher là broker bền vững.

Do submit có thể block, không gọi nó trên event-loop thread hoặc thread phải phục vụ callback quan trọng nếu việc chờ có thể ngăn consumer tiến triển. Nếu cần non-blocking ingress, xem xét offer và định nghĩa rõ hành vi khi một subscriber bị drop.

Khi không còn phát dữ liệu, đóng publisher để subscriber nhận tín hiệu hoàn tất:

~~~java
publisher.close();
~~~

Trong ứng dụng thật, cần quản lý executor và vòng đời publisher, đồng thời kiểm tra subscriber lag và overflow theo API/version đang dùng.

## 10. Backpressure trong Reactor

Project Reactor cung cấp Flux và Mono với demand propagation. Ví dụ:

~~~java
Flux<Event> pipeline =
    eventSource()
        .filter(Event::isValid)
        .map(this::enrich)
        .publishOn(Schedulers.boundedElastic())
        .flatMap(this::persistAsync, 8);
~~~

Trong ví dụ:

- filter và map biến đổi phần tử.
- publishOn tạo ranh giới scheduler và có thể có prefetch/buffer.
- flatMap(..., 8) giới hạn mức concurrency của inner publisher theo tham số được cấu hình.
- Demand được truyền qua các operator, nhưng mỗi operator có thể có chiến lược prefetch và queue riêng.

Backpressure end-to-end không có nghĩa mọi operator đều giữ đúng một phần tử. Một operator có thể yêu cầu trước một batch để tăng throughput, miễn là tôn trọng protocol downstream và giới hạn đã cấu hình.

Khi tune pipeline, cần đọc tài liệu operator đúng phiên bản Reactor vì prefetch, queue và overload semantics có thể khác nhau theo operator.

Một số operator thường gặp:

~~~java
source.onBackpressureBuffer(10_000);
source.onBackpressureDrop(dropped -> droppedCounter.increment());
source.onBackpressureLatest();
source.limitRate(256);
~~~

- `onBackpressureBuffer(10_000)` giữ phần tử khi downstream chưa có demand và giới hạn buffer; khi vượt capacity, overload được báo lỗi trừ khi dùng overload/strategy khác.
- `onBackpressureDrop(...)` bỏ phần tử không thể chuyển tiếp do thiếu demand và có thể gọi callback để quan sát phần tử bị bỏ.
- `onBackpressureLatest()` giữ giá trị mới nhất trong lúc downstream chưa thể nhận tiếp.
- `limitRate(256)` chia request upstream thành các batch nhỏ hơn thay vì để một request lớn truyền nguyên vẹn lên source; đây là điều tiết demand, không phải chính sách drop.

Các operator onBackpressureBuffer, onBackpressureDrop và onBackpressureLatest thường yêu cầu upstream với demand không giới hạn rồi áp dụng buffer/drop/latest ở phía operator khi downstream chưa có demand. Chúng vì vậy xử lý nguồn không thể hoặc không được điều tiết theo demand bằng một policy cục bộ; chúng không làm cho source tự chậm lại. limitRate có vai trò khác: nó chia nhỏ demand được truyền lên upstream. Ví dụ onBackpressureBuffer có thể hấp thụ chênh lệch trong buffer; nếu buffer đầy thì vẫn cần overflow policy. Không nên đặt buffer không giới hạn chỉ để tránh lỗi, vì backlog vẫn có thể tăng tới khi cạn bộ nhớ.

## 11. Prefetch và queue giữa các operator

Prefetch là lượng phần tử một operator yêu cầu trước từ upstream để có sẵn dữ liệu khi downstream cần. Prefetch giúp giảm latency chờ và tăng throughput, nhưng cũng sử dụng bộ nhớ.

Ví dụ:

~~~text
Source
  |
  v
publishOn(queue capacity / prefetch)
  |
  v
Slow consumer
~~~

Nếu prefetch quá nhỏ, consumer có thể thường xuyên chờ dữ liệu. Nếu quá lớn, nhiều phần tử có thể nằm trong queue, tăng memory footprint và độ trễ.

Tổng bộ nhớ pipeline phụ thuộc vào:

- Số async boundary.
- Số subscriber.
- Prefetch của từng operator.
- Kích thước trung bình mỗi phần tử.
- Số phần tử đang xử lý đồng thời.
- Các queue nội bộ của client, driver và broker.

Chỉ nhìn queue ở một operator không đủ để biết tổng backlog.

## 12. Các chính sách khi downstream không theo kịp

Khi không thể truyền backpressure đến source, hoặc queue đã đạt giới hạn, hệ thống phải chọn chính sách:

| Chính sách | Hành vi | Phù hợp khi |
|---|---|---|
| Buffer | Giữ dữ liệu chờ consumer | Burst ngắn, có giới hạn bộ nhớ |
| Drop latest | Bỏ phần tử mới đến khi đầy | Dữ liệu mới ít quan trọng hơn dữ liệu đã xếp hàng |
| Drop oldest | Bỏ phần tử cũ để giữ dữ liệu mới | Ưu tiên trạng thái gần hiện tại |
| Latest | Chỉ giữ giá trị mới nhất | Telemetry hoặc UI chỉ cần trạng thái gần nhất |
| Error | Báo lỗi khi vượt capacity | Không được phép mất dữ liệu âm thầm |
| Block | Chặn producer cho đến khi có chỗ | Producer có thể chờ và việc block an toàn |
| Reject/load shed | Từ chối công việc mới | Bảo vệ hệ thống khỏi quá tải |

Không có chính sách tốt cho mọi loại dữ liệu. Event thanh toán không thể bị drop tùy tiện; telemetry nhiệt độ có thể chỉ cần giá trị mới nhất; log debug có thể chấp nhận drop trong tình huống quá tải nếu có cảnh báo.

Chính sách cần được ghi rõ trong hợp đồng của stream, bao gồm số lượng tối đa, thời gian chờ, tín hiệu overflow và cách quan sát số phần tử bị bỏ.

## 13. Bounded queue và unbounded queue

Unbounded queue có thể tiếp nhận dữ liệu cho tới khi hệ thống cạn tài nguyên. Nó biến overload thành memory growth.

Bounded queue có capacity xác định:

~~~java
BlockingQueue<Event> queue = new ArrayBlockingQueue<>(10_000);
~~~

Khi queue đầy, offer có thể trả false; put chờ cho tới khi có chỗ; add có thể ném exception. Cách gọi quyết định overload semantics.

Ví dụ producer không chờ:

~~~java
if (!queue.offer(event)) {
    rejectedCounter.increment();
    reject(event);
}
~~~

Ví dụ producer chờ:

~~~java
queue.put(event);
~~~

put tạo backpressure cục bộ bằng cách chặn producer thread. Tuy nhiên, nếu thread đó giữ lock, event loop hoặc tài nguyên cần thiết để consumer tiến triển, hệ thống có thể deadlock hoặc giảm throughput nghiêm trọng.

Bounded queue bảo vệ bộ nhớ nhưng buộc ứng dụng quyết định rõ khi đầy: block, reject, drop, persist hoặc retry.

## 14. Ước lượng capacity cho queue

Capacity không nên chọn tùy ý. Có thể ước lượng từ tốc độ đến, thời gian burst và kích thước phần tử.

Nếu producer tạo thêm backlog với tốc độ r (phần tử/giây) trong thời gian burst t:

\[
Backlog \approx r \times t
\]

Ví dụ producer tăng lên 12.000 event/s trong 10 giây, consumer vẫn xử lý 8.000 event/s:

\[
(12.000 - 8.000) \times 10 = 40.000
\]

Queue cần chứa thêm khoảng 40.000 event để hấp thụ burst này, nếu giả định tốc độ ổn định trong 10 giây và consumer không bị gián đoạn.

Nếu event trung bình 1,5 KB, payload thô tương đương khoảng 60 MB. Bộ nhớ thực tế cần cộng overhead của object, reference, queue, metadata và các bản sao.

Capacity lớn giúp hấp thụ burst dài hơn nhưng tăng memory use và queueing latency. Capacity nhỏ giảm memory nhưng có thể reject sớm. Hãy chọn dựa trên SLO, burst profile và ngân sách tài nguyên.

## 15. Queueing theory và Little's Law

Little's Law mô tả quan hệ giữa số phần tử trung bình trong hệ thống, tốc độ đến và thời gian lưu lại:

\[
L = \lambda W
\]

Trong đó:

- L: số phần tử trung bình trong hệ thống hoặc queue, tùy ranh giới đo.
- λ: throughput/arrival rate trung bình (phần tử mỗi giây).
- W: thời gian trung bình một phần tử ở trong hệ thống (giây).

Ví dụ, hệ thống xử lý 2.000 event/s và mỗi event nằm trong pipeline trung bình 0,25 giây:

\[
L = 2.000 \times 0,25 = 500
\]

Trung bình có khoảng 500 event đang nằm trong phạm vi hệ thống được đo.

Little's Law áp dụng cho hệ thống ổn định với cách đo nhất quán. Nó không tự cho biết capacity an toàn hoặc tail latency. Khi arrival rate vượt service rate trong thời gian dài, hệ thống không còn trạng thái ổn định và backlog tiếp tục tăng.

## 16. Arrival rate, service rate và utilization

Gọi:

- λ là arrival rate: tốc độ phần tử đi vào.
- μ là service rate: tốc độ consumer xử lý.
- ρ là utilization: tỷ lệ tải so với năng lực phục vụ, trong mô hình đơn giản là λ/μ.

~~~text
Nếu λ < μ: backlog có thể giảm sau burst.
Nếu λ = μ: không còn dư năng lực để dọn backlog.
Nếu λ > μ: backlog tăng nếu không có điều tiết hoặc loại bỏ tải.
~~~

Ví dụ:

| Arrival λ | Service μ | Nhận xét |
|---:|---:|---|
| 600/s | 1.000/s | Còn dư năng lực |
| 900/s | 1.000/s | Gần giới hạn, dễ nhạy với burst |
| 1.000/s | 1.000/s | Không có dư địa ổn định để dọn backlog |
| 1.200/s | 1.000/s | Backlog tăng trung bình 200/s |

Trong hệ thống nhiều worker, μ phụ thuộc parallelism, phân bố công việc, lock, I/O và skew. Tăng worker không đảm bảo throughput tăng tuyến tính.

## 17. Backpressure và rate limiting

Rate limiting giới hạn số request hoặc event được phép đi qua trong một khoảng thời gian, ví dụ 500 request/giây. Backpressure phản ánh khả năng tiếp nhận hiện tại và có thể thay đổi theo backlog hoặc demand.

| Backpressure | Rate limiting |
|---|---|
| Phản hồi theo demand/capacity downstream | Áp dụng quota hoặc tốc độ tối đa |
| Có thể thay đổi theo tình trạng consumer | Thường dựa trên policy, token hoặc cửa sổ thời gian |
| Có thể truyền ngược qua pipeline | Thường đặt ở ingress hoặc API boundary |
| Mục tiêu là tránh downstream bị quá tải | Mục tiêu là kiểm soát tốc độ hoặc công bằng sử dụng |

Hai cơ chế bổ trợ nhau. Rate limiter có thể giới hạn traffic tối đa; backpressure tiếp tục điều tiết theo năng lực thực tế của từng stage.

## 18. Batching và backpressure

Batching gom nhiều phần tử thành một đơn vị xử lý:

~~~text
Events: e1 e2 e3 e4 e5 e6 ...
          |
          v
       Batch(100)
          |
          v
       Database
~~~

Batching có thể tăng throughput nhờ giảm overhead mỗi request hoặc mỗi transaction. Nhưng batch lớn hơn làm:

- Tăng bộ nhớ cho batch đang tích lũy.
- Tăng thời gian chờ để batch đủ phần tử.
- Tăng kích thước retry khi batch lỗi.
- Tăng latency của phần tử đầu tiên trong batch.

Nên giới hạn cả số phần tử và thời gian chờ:

- Flush khi batch đạt N phần tử.
- Hoặc flush khi timer đạt T.
- Giữ tối đa K batch đang in-flight.
- Khi downstream chậm, giảm số batch in-flight hoặc ngừng lấy batch mới.

Batching không thay thế backpressure. Một hệ thống có batch lớn và không giới hạn số batch đang xử lý vẫn có thể cạn bộ nhớ.

## 19. Fan-out: một producer, nhiều subscriber

Khi một stream phát tới nhiều subscriber, mỗi subscriber có tốc độ khác nhau:

~~~text
                 +--> Fast consumer
Producer --> Fan-out
                 +--> Slow consumer
                 +--> Analytics sink
~~~

Một subscriber chậm có thể ảnh hưởng tới subscriber khác nếu tất cả dùng chung queue hoặc publisher chỉ phát theo demand nhỏ nhất. Một số hệ thống duy trì buffer riêng cho từng subscriber; điều này cách ly tốc độ nhưng tăng tổng memory.

Các lựa chọn:

- Backpressure toàn fan-out: producer bị giới hạn bởi consumer chậm nhất.
- Buffer riêng: mỗi consumer có queue và overflow policy riêng.
- Drop cho subscriber không quan trọng: giữ producer chạy cho các subscriber khác.
- Tách topic/consumer group hoặc pipeline độc lập.
- Persist vào broker để consumer đọc theo offset riêng.

Chính sách phải phù hợp với semantics dữ liệu. Nếu một consumer là audit ledger thì không được drop âm thầm. Nếu một consumer chỉ cập nhật dashboard, có thể dùng latest-value hoặc sampling.

## 20. Cancellation và giải phóng tài nguyên

Subscriber có thể gọi cancel() khi không còn quan tâm đến stream. Cancellation nên truyền ngược để upstream dừng phát hoặc giảm công việc có thể hủy.

Một pipeline cần xác định:

- Khi cancel, queue đang giữ dữ liệu được xử lý hay bỏ?
- Công việc async đang chạy có thể cancel không?
- Connection, cursor và file handle được đóng khi nào?
- Retry đang chờ có bị dừng không?
- Các subscriber khác có tiếp tục nhận dữ liệu không?
- Tín hiệu cancel có idempotent không?

Không phải mọi tác vụ đang chạy đều có thể dừng tức thì. Một database query hoặc remote call có thể cần timeout/cancel API riêng. Cancellation nên giải phóng tài nguyên trong thời gian hữu hạn và không để task mồ côi tiếp tục tạo tải.

## 21. Timeout, deadline và retry

Backpressure có thể làm một phần tử chờ lâu trong queue. Nếu không có giới hạn thời gian, dữ liệu cũ có thể được xử lý khi không còn giá trị.

Phân biệt:

- **Timeout:** giới hạn thời gian cho một thao tác hoặc giai đoạn.
- **Deadline:** thời điểm tuyệt đối mà công việc phải hoàn tất.
- **Queue wait limit:** thời gian tối đa một phần tử được chờ trước khi xử lý.
- **Retry policy:** cách thử lại khi thất bại.

Retry có thể làm quá tải nặng hơn nếu lỗi xảy ra do downstream đang bận. Cần exponential backoff, jitter, retry budget và giới hạn số lần thử. Không nên retry vô hạn ngay lập tức vì mỗi lần retry tạo thêm tải.

Khi một message đã quá deadline, hệ thống có thể drop, dead-letter, persist để xử lý sau hoặc báo lỗi tùy yêu cầu nghiệp vụ. Với thanh toán và giao dịch, cần bảo đảm idempotency và không làm mất trạng thái xử lý.

## 22. Backpressure ở message broker

Với broker như Kafka hoặc hệ thống queue tương tự, consumer thường kiểm soát lượng dữ liệu đọc bằng poll, fetch size, số record đang xử lý và offset commit.

Một consumer chậm có thể:

- Giảm tần suất poll hoặc tạm dừng partition.
- Giới hạn số record in-flight.
- Chỉ commit offset sau khi xử lý hoàn tất theo semantics mong muốn.
- Scale consumer group nếu partition và workload cho phép.
- Để backlog tồn tại trên broker thay vì kéo toàn bộ vào heap consumer.

Broker là buffer bền vững hơn memory queue nhưng vẫn có giới hạn về retention, disk, throughput và partition. Backpressure trong consumer không xóa bỏ giới hạn dung lượng broker.

Nếu commit offset trước khi xử lý hoàn tất, lỗi có thể làm mất khả năng phát lại message. Nếu commit sau khi xử lý, cần xử lý duplicate khi retry. Backpressure và delivery semantics (at-most-once, at-least-once, exactly-once trong phạm vi hỗ trợ) là các vấn đề liên quan nhưng khác nhau.

## 23. Backpressure ở network và TCP

TCP có flow control ở tầng transport. Receiver quảng bá receive window để sender không gửi vượt quá lượng dữ liệu receiver có thể tiếp nhận ở buffer TCP. Congestion control lại điều chỉnh tốc độ gửi theo tình trạng mạng.

Đây là các cơ chế gần với ý tưởng backpressure nhưng không thay thế flow control ở tầng ứng dụng:

- TCP bảo vệ buffer và luồng byte giữa hai endpoint.
- Ứng dụng có thể đọc socket nhanh rồi xếp message vào queue nội bộ không giới hạn.
- Consumer nghiệp vụ có thể chậm dù TCP receiver vẫn nhận byte bình thường.
- Một message lớn có thể bị decode và chiếm bộ nhớ sau khi đã qua TCP flow control.

Vì vậy, cần giới hạn queue ở tầng application, số request in-flight và số tác vụ async, ngay cả khi TCP đã có flow control.

## 24. Quan sát backpressure trong production

Backpressure cần metrics để phân biệt tải cao bình thường với overload:

| Metric | Ý nghĩa |
|---|---|
| Arrival rate | Số phần tử đi vào mỗi giây |
| Processing rate | Số phần tử xử lý xong mỗi giây |
| Queue depth | Số phần tử đang chờ |
| Queue capacity usage | Tỷ lệ capacity đã sử dụng |
| Queue wait time | Thời gian phần tử chờ trước xử lý |
| In-flight count | Số tác vụ đang xử lý |
| Demand/request count | Demand còn lại theo subscription nếu runtime cung cấp |
| Dropped/rejected count | Số phần tử bị bỏ hoặc từ chối |
| Overflow/error count | Số lần queue đầy hoặc stream lỗi |
| Cancellation count | Số subscription/tác vụ bị hủy |
| Retry count | Số lần thử lại |

Nên cảnh báo theo cả queue depth và queue wait time. Queue có thể chưa đầy nhưng thời gian chờ đã vượt SLO. Ngược lại, queue tăng trong burst ngắn chưa chắc là sự cố nếu có thể tự giảm sau đó.

Metrics nên được gắn với stage, tenant hoặc consumer group phù hợp. Tránh cardinality quá cao khi gắn nhãn theo từng event hoặc ID tùy ý.

## 25. Ví dụ thiết kế pipeline có giới hạn

Giả sử dịch vụ nhận telemetry và ghi vào database:

~~~text
HTTP ingest
   |
   v
Rate limiter: tối đa 5,000/s
   |
   v
Bounded queue: 20,000 events
   |
   v
Batcher: tối đa 500 events hoặc 100 ms
   |
   v
DB workers: concurrency 8
   |
   v
Database
~~~

Hợp đồng của pipeline:

- Rate limiter bảo vệ ingress.
- Queue hấp thụ burst ngắn và có capacity cố định.
- Khi queue đầy, request bị từ chối hoặc retry theo giao thức HTTP đã định nghĩa.
- Batcher giới hạn kích thước và thời gian chờ.
- DB worker có concurrency cố định để không mở quá nhiều transaction.
- Timeout và retry có budget.
- Queue depth, wait time, rejected events và processing rate được theo dõi.

Đây là cấu hình minh họa, không phải con số khuyến nghị cho mọi hệ thống. Capacity cần được tính từ traffic profile, kích thước event, SLO và năng lực database.

## 26. Các anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách cải thiện |
|---|---|---|
| Unbounded queue | Heap tăng cho tới khi cạn tài nguyên | Dùng bounded queue và overflow policy |
| Request(Long.MAX_VALUE) ở mọi subscriber | Mất điều tiết demand | Request theo capacity hoặc batch |
| Thêm buffer lớn để che overload | Tăng latency và memory | Điều tiết upstream, load shed hoặc scale |
| Async boundary không giới hạn | Backlog ẩn giữa operator | Đặt prefetch/queue bound |
| Block event-loop thread | Các request khác không tiến triển | Dùng non-blocking flow control hoặc scheduler phù hợp |
| Retry ngay lập tức | Khuếch đại overload | Backoff, jitter và retry budget |
| Không giới hạn in-flight | Quá nhiều tác vụ đồng thời | Semaphore/concurrency cap |
| Drop dữ liệu mà không metric | Mất dữ liệu khó phát hiện | Định nghĩa semantics và quan sát drop count |
| Fan-out dùng chung queue không rõ policy | Consumer chậm làm nghẽn toàn bộ | Cách ly buffer hoặc pipeline |
| Cancel nhưng không cleanup | Task mồ côi, leak connection | Truyền cancellation và đóng tài nguyên |

## 27. Quy trình thiết kế backpressure

1. **Đo tốc độ đến và xử lý:** xác định arrival rate, service rate và burst.
2. **Xác định SLO:** latency, throughput, durability và mức mất dữ liệu cho phép.
3. **Đặt ranh giới queue:** tìm tất cả queue trong operator, client, broker và worker pool.
4. **Giới hạn capacity:** chọn queue size, prefetch, batch size và concurrency.
5. **Chọn overflow policy:** block, reject, drop, latest, error hoặc persist.
6. **Truyền demand:** dùng request/poll/pause hoặc cơ chế flow control phù hợp.
7. **Xử lý cancellation:** giải phóng queue, task, cursor và connection.
8. **Giới hạn thời gian:** timeout, deadline và retry budget.
9. **Quan sát:** arrival/processing rate, queue depth, wait time, drop và reject.
10. **Kiểm thử overload:** tạo burst, consumer chậm, downstream mất kết nối và nhiều subscriber lệch tốc độ.
11. **Đo phục hồi:** xác minh queue giảm sau burst và hệ thống không còn backlog ẩn.
12. **Rà soát semantics dữ liệu:** xác định event nào được drop, persist, retry hoặc phải xử lý đúng một lần trong phạm vi hệ thống hỗ trợ.

## Ghi nhớ

Backpressure điều tiết lượng dữ liệu upstream gửi dựa trên demand hoặc capacity downstream. Reactive Streams biểu diễn demand bằng `request(n)`; Java Flow cung cấp các interface tương ứng từ Java 9; Reactor truyền demand qua operator nhưng vẫn có prefetch và queue nội bộ. Buffer chỉ hấp thụ burst hữu hạn, còn queue không giới hạn biến overload thành memory growth. Khi đầy, hệ thống phải có chính sách rõ như block, reject, drop, latest, error hoặc persist. Hãy kết hợp capacity hữu hạn, giới hạn concurrency, batching, timeout, cancellation và metrics. Dùng Little's Law cùng arrival/service rate để hiểu backlog và latency, rồi kiểm thử với burst và consumer chậm. Một pipeline ổn định phải kiểm soát được cả dữ liệu đang chờ, dữ liệu đang xử lý và công việc mới được phép đi vào.
