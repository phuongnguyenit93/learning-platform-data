# Phân biệt backpressure với giới hạn tốc độ

## 1. Cùng làm chậm dữ liệu, nhưng giải quyết hai vấn đề khác nhau

Trong module **DATA_PROCESSING**, pipeline đọc dữ liệu rồi kiểm tra, chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp bằng Java Collections, Stream API hoặc các nền tảng batch, streaming, phân tán. Khi tốc độ đầu vào tăng, các bước trong pipeline không nhất thiết có cùng khả năng xử lý.

Giả sử một hệ thống có ba chặng:

- Reader lấy tối đa **1.000 sự kiện/giây** từ một nguồn.
- Bước chuẩn hóa và nhóm xử lý được **800 sự kiện/giây**.
- Sink ghi database chỉ xử lý bền vững **500 sự kiện/giây**.

Nếu reader tiếp tục đẩy 1.000 sự kiện/giây vào một queue vô hạn trước sink, số phần tử chờ sẽ tăng. Queue không tự làm sink nhanh hơn. Khi bộ nhớ đầy, dữ liệu có thể mất hoặc job có thể thất bại.

Hai khái niệm thường bị dùng lẫn nhau:

1. **Backpressure (áp lực ngược/phản hồi tải)**: downstream cho upstream biết **mình có thể nhận/xử lý thêm bao nhiêu**, để upstream điều chỉnh nhịp dựa trên khả năng và lượng tồn đọng thực tế.
2. **Rate limiting (giới hạn tốc độ)**: áp dụng **một chính sách lưu lượng** như tối đa 200 request/giây, 10 MiB/giây hoặc 1.000 thao tác/phút; chính sách có thể tồn tại dù downstream đang rất rảnh.

**Backpressure trả lời: “Bên nhận hiện còn khả năng nhận thêm không?”**

**Rate limiting trả lời: “Lượng hoạt động này có nằm trong hạn mức cho phép không?”**

Cả hai có thể khiến producer chờ, nhưng **nguyên nhân, tín hiệu điều khiển và cách kiểm chứng khác nhau**. Một pipeline vận hành tốt thường cần cả hai, cùng giới hạn bộ nhớ, concurrency, retry, checkpoint và tiêu chí dữ liệu được chấp nhận.

## 2. Bảng so sánh trọng tâm

| Tiêu chí | Backpressure | Rate limiting |
| --- | --- | --- |
| Mục đích trực tiếp | Không để upstream vượt khả năng tiêu thụ downstream/buffer | Không vượt quota, ngân sách lưu lượng hoặc chính sách sử dụng |
| Tín hiệu chính | Demand, credits, queue capacity, số request đang xử lý, tín hiệu quá tải | Số token, số request/byte đã dùng trong khoảng đo, quota cấu hình |
| Có thích ứng với downstream? | Có khi được triển khai **đúng chuỗi phản hồi** | Không nhất thiết; có thể là ngưỡng cố định |
| Downstream đang rảnh | Có thể cho nhận nhiều hơn trong giới hạn tài nguyên | Vẫn chặn nếu đã hết quota |
| Downstream bất ngờ chậm | Có thể giảm/ngừng cấp demand, chặn producer hoặc tạm dừng lấy nguồn | Vẫn có thể cho gửi ở tốc độ cấu hình, dù downstream không theo kịp |
| Đơn vị đo | Slot trống, request demand, byte buffer, in-flight work | Request/giây, event/giây, byte/giây, token/phút |
| Ví dụ Java | `BlockingQueue.put`, `Flow.Subscription.request(n)` | Token bucket, fixed/sliding-window limiter |
| Nếu không thể làm chậm nguồn | Cần backlog bền vững, spill, giới hạn đầu vào hoặc chính sách overload | Có thể delay hoặc reject theo quota |
| Phạm vi thường gặp | Giữa các stage/source–consumer | API, tenant, downstream dependency, job, toàn cụm |
| Bảo đảm dữ liệu đúng một lần? | **Không tự bảo đảm** | **Không tự bảo đảm** |

**Điều cốt lõi:** backpressure không đồng nghĩa “đặt một tốc độ thấp cố định”; rate limiting không đồng nghĩa “downstream đã hết chỗ”. Ví dụ một API bị quota 100 RPS dù server có thể xử lý 1.000 RPS: đó là rate limiting, không phải chứng cứ server đang quá tải.

## 3. Mô hình hàng đợi: vì sao cần điều tiết?

Đặt:

- `λ` (*lambda*): tốc độ **đến** mà một stage thực sự được yêu cầu nhận, tính bằng bản ghi/giây.
- `μ` (*mu*): tốc độ **xử lý và hoàn tất bền vững** của downstream, tính bằng bản ghi/giây.
- `Q`: số phần tử đang đợi trong queue.
- `C`: dung lượng queue tối đa.

Trong mô hình gần đúng với tốc độ không đổi và chưa có cơ chế chặn:

\[
\frac{dQ}{dt}\approx\lambda-\mu\quad\text{khi }Q>0.
\]

Nếu `λ=800` và `μ=500`, backlog tăng gần **300 bản ghi/giây**. Với queue dung lượng 3.000 phần tử ban đầu rỗng, thời gian lấp đầy ước lượng:

\[
T_{\mathrm{full}}\approx\frac{3000}{800-500}
=10\ \text{giây}.
\]

Đây là **mô hình đơn giản**, không phải SLA: thực tế throughput dao động, có batch, burst, nhiều worker, thời gian xử lý không đều, GC pause và nhiều queue khác nhau.

Nếu thêm rate limit `r=650` bản ghi/giây mà sink vẫn chỉ xử lý 500, backlog **vẫn có thể tăng 150 bản ghi/giây**. Quota thấp hơn nguồn ban đầu nhưng **vẫn cao hơn khả năng downstream**.

Nếu đặt `r=450` và sink thực sự duy trì được 500, queue có thể ổn định trong điều kiện trung bình; tuy nhiên burst và jitter vẫn có thể làm queue tăng tạm thời. Rate limiter **không thay thế** cơ chế hạn chế số phần tử tồn đọng.

### 3.1. Cách đọc đồ thị backlog

~~~mermaid
flowchart LR
    S["Nguồn: tốc độ có thể biến đổi"] --> R["Rate limiter: ngưỡng chính sách"]
    R --> Q["Queue có capacity C"]
    Q --> W["Worker / transform"]
    W --> T["Sink / I/O / commit"]
    Q -- "Đầy: chặn hoặc ngừng cấp credit" --> S
    T -- "Năng lực thực tế quyết định tốc độ drain" --> Q
~~~

Mũi tên ngược là **ý niệm phản hồi tải**, không phải một message được tự động tạo bởi mọi implementation. Backpressure chỉ thực sự lan ngược tới producer nếu các tầng trung gian **truyền trạng thái demand/capacity** hoặc chặn luồng phát hợp lệ. Một queue **vô hạn** giữa hai stage có thể che giấu nghẽn và làm đứt cơ chế phản hồi.

### 3.2. Định luật Little và thời gian chờ

Trong một hệ thống **ổn định** với tốc độ hoàn tất dài hạn và đại lượng được đo nhất quán, định luật Little mô tả:

\[
L=\lambda_{\mathrm{throughput}}\cdot W
\]

với `L` là số việc trung bình trong **phạm vi hệ thống đã định**, `W` là thời gian lưu trung bình trong phạm vi đó, và `λ_throughput` là tốc độ hoàn tất dài hạn.

Không dùng công thức này để chứng minh một pipeline đang tăng backlog vô hạn là “ổn định”. Hãy đo `queue_depth`, `in_flight`, `arrival_rate`, `completion_rate` và latency tương ứng với cùng ranh giới. Queue càng dài thường làm thời gian chờ tăng, không phải bằng chứng rằng hệ thống xử lý tốt hơn.

## 4. Backpressure: cơ chế phản hồi theo khả năng tiêu thụ

Backpressure có thể được triển khai theo nhiều cách; không bắt buộc mọi trường hợp phải dùng một API cụ thể.

### 4.1. Chặn producer khi queue đầy

Với `ArrayBlockingQueue<Event>(capacity)`:

~~~java
BlockingQueue<Event> queue = new ArrayBlockingQueue<>(100);

// Khi queue đủ 100 phần tử, put() chờ đến khi có slot.
queue.put(event);

// Worker lấy và xử lý một phần tử.
Event next = queue.take();
process(next);
~~~

`put` chặn producer **tại ranh giới queue** nếu đã đầy. Tốc độ producer có thể giảm theo tốc độ worker lấy phần tử. Đây là một cơ chế **bounded producer–consumer**.

Nhưng cần phân biệt **lấy khỏi queue** với **hoàn tất sink**: khi worker gọi `take`, slot được giải phóng dù công việc đó có thể còn đang xử lý. Với `W` worker đồng thời, tổng số công việc đang trong pipeline có thể đạt gần `capacity+W`, chưa tính buffer khác. Nếu cần giới hạn cả việc đang xử lý, phải kết hợp **in-flight limit/semaphore** hoặc giao thức demand phù hợp.

### 4.2. Demand/credits: bên nhận cấp quyền gửi

Trong mô hình demand-driven, consumer yêu cầu `n` phần tử tiếp theo. Upstream không được phát quá số quyền đó theo hợp đồng giao thức. Java `Flow` thể hiện ý tưởng này bằng:

~~~java
class OneAtATimeSubscriber
        implements java.util.concurrent.Flow.Subscriber<Event> {

    private java.util.concurrent.Flow.Subscription subscription;

    @Override
    public void onSubscribe(
            java.util.concurrent.Flow.Subscription s) {
        subscription = s;
        s.request(1);
    }

    @Override
    public void onNext(Event event) {
        // Ví dụ giả định xử lý đồng bộ và hoàn tất ở đây.
        process(event);
        subscription.request(1);
    }

    @Override
    public void onError(Throwable error) {
        reportFailure(error);
    }

    @Override
    public void onComplete() {
        reportCompletion();
    }
}
~~~

Ở đây `Event` và các hàm `process/reportFailure/reportCompletion` là **ký hiệu phụ thuộc ứng dụng**, nhằm minh họa subscriber, không phải chương trình độc lập. Phần Java đầy đủ ở mục 9 dùng queue bounded và không cần thư viện Reactive Streams.

**Điểm dễ sai:** nếu `onNext` chỉ **đẩy event vào một task bất đồng bộ rồi trả về**, gọi `request(1)` ngay lúc đó sẽ cấp credit dù sink chưa hoàn tất. Muốn giới hạn số tác vụ đang xử lý bền vững, cần yêu cầu credit **sau khi công việc đạt ranh giới hoàn tất đã chốt** và quản lý lỗi/cancel đúng giao thức.

`request(n)` quy định **số phần tử được cấp quyền**, không phải “n request mỗi giây”. Consumer có thể yêu cầu 1.000 phần tử gần như ngay lập tức nếu đủ năng lực; đó không phải rate limiting.

### 4.3. Pull/pause–resume ở nguồn log

Một consumer có thể giảm nhịp `poll` hoặc **pause** những partition khi queue nội bộ gần đầy, sau đó **resume** khi backlog giảm. Đây là cách đưa phản hồi tải từ downstream tới **reader**.

Nếu nguồn là Kafka hoặc một broker bền vững, pause consumer **không nhất thiết khiến producer bên ngoài dừng ghi vào broker**. Backlog có thể chuyển từ RAM ứng dụng sang log của broker. Cần giám sát **consumer lag**, retention, thời gian khôi phục và giới hạn công suất nguồn.

### 4.4. Tín hiệu phản hồi cần đi qua toàn đường

Backpressure end-to-end có thể bị đứt tại:

- Một queue không giới hạn.
- Một lớp RPC tự gom request mà không tôn trọng demand.
- Một operator đọc trước quá xa rồi chỉ dừng **sau** khi đã chiếm hết heap.
- Một publisher không hỗ trợ chậm lại.
- Một task được thả vào executor unbounded queue và lập tức báo “đã nhận”.

Khi đầu nguồn **không thể bị chậm lại**, cần bộ đệm bền vững có capacity/retention, lưu trữ phụ trợ, shedding theo chính sách có chủ đích hoặc từ chối nhận; không thể “truyền backpressure” cho một producer không hỗ trợ cơ chế đó.

## 5. Giới hạn tốc độ: chính sách, không phải tín hiệu bão hòa

Giới hạn tốc độ thường được dùng để bảo vệ:

- **API quota:** không quá 100 request/giây tới nhà cung cấp.
- **Database capacity budget:** giới hạn 20 batch write/giây dù máy hiện đang rảnh.
- **Multi-tenancy:** tenant A tối đa 500 events/phút, tenant B tối đa 2.000.
- **Chi phí:** không vượt ngân sách byte/giây hoặc token/phút.
- **Công bằng:** tránh một nhóm client chiếm toàn bộ hạn mức chung.
- **Ổn định:** làm phẳng burst đầu vào trước một dịch vụ rất nhạy với đột biến.

Có các cơ chế như token bucket, leaky bucket, fixed-window counter, sliding-window counter hoặc quota theo cụm. Mỗi cơ chế có quy tắc riêng về **burst**, cách tính khoảng đo và tính nhất quán khi chạy nhiều instance.

### 5.1. Token bucket

Một *token bucket* có:

- `B`: dung lượng tối đa của bucket, tính bằng token.
- `r`: tốc độ nạp lại token, ví dụ 50 token/giây.
- Mỗi yêu cầu cần một số token tương ứng với **chi phí** của nó.

Trong ví dụ một event tốn 1 token:

1. Bucket bắt đầu có tối đa `B` token.
2. Khi thời gian trôi qua, token được nạp với tốc độ `r`, nhưng không vượt B.
3. Yêu cầu có đủ token thì tiêu thụ token và tiếp tục.
4. Khi thiếu token, yêu cầu **chờ** hoặc **bị từ chối**, tùy hợp đồng.

Ví dụ `B=20,r=5/s`: sau giai đoạn nghỉ đủ dài, có thể cho một **burst tới 20 event gần như tức thì**. Sau đó, tốc độ dài hạn được định hướng gần 5 event/giây. Đừng gọi token bucket là “tối đa 5 event trong **mọi** khoảng 1 giây”, vì burst hợp lệ có thể vượt 5 trong một giây.

Một cận trên lý tưởng cho lượng token đã tiêu thụ trong khoảng độ dài `t` khi bucket có đủ B ban đầu là:

\[
N(t)\ \lesssim\ B+r\,t.
\]

Đây là cận theo mô hình token bucket liên tục; tốc độ/tính chính xác thực tế chịu ảnh hưởng timestamp, làm tròn, lịch thread và phối hợp giữa các instance.

### 5.2. Sliding-window và fixed-window limits

| Thuật toán | Tính chất | Khi cần chú ý |
| --- | --- | --- |
| **Token bucket** | Cho burst tối đa B, duy trì tốc độ nạp r | Burst có thể vượt mức trong một giây ngắn |
| **Leaky bucket/shaper** | Làm mượt tốc độ phát theo quy tắc drain | Đổi độ trễ lấy nhịp đều; cần queue hữu hạn |
| **Fixed-window counter** | Đếm số request trong từng khoảng lịch | Burst ở **biên hai cửa sổ** |
| **Sliding-window log/counter** | Tính số request trong cửa sổ trượt | Chính xác/chi phí tùy cấu trúc và thuật toán |
| **Concurrency cap** | Giới hạn tác vụ đang chạy | **Không tự** giới hạn request/giây |
| **Adaptive limiter** | Thay giới hạn theo tín hiệu hệ thống | Cần đo latency, lỗi và tránh vòng điều khiển dao động |

Nếu quota của đối tác là **100 request trong mọi khoảng 60 giây trượt**, không được mặc nhiên dùng token bucket `B=100,r=100/60` rồi hứa đáp ứng quota đó trong **mọi** cửa sổ trượt. Bucket cho phép burst sau thời gian nghỉ; cần triển khai đúng ngữ nghĩa quota đã ký kết.

### 5.3. Đơn vị giới hạn phải khớp chi phí

Giới hạn **100 event/giây** khác **10 MiB/giây**. Một event nhỏ và một event chứa 5 MiB payload không gây cùng tải cho network và parser. Nếu quota dựa trên byte, cần tính **token theo kích thước**; nếu quota dựa trên request, một request lớn vẫn có thể cần thêm concurrency/memory limit.

Nếu gọi một API có một request chứa 1.000 bản ghi, limiter theo **request/giây** và theo **record/giây** cho kết quả rất khác. Cần xác định **đơn vị tính toán** trong hợp đồng và vị trí áp hạn mức trong pipeline.

## 6. Backpressure, rate limit và giới hạn đồng thời không thể thay thế nhau

Ba cơ chế thường được phối hợp:

| Cơ chế | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Rate limit** | Được phép bắt đầu bao nhiêu việc trong một khoảng? | Tối đa 200 API calls/giây |
| **Concurrency limit** | Được phép có bao nhiêu việc **đang xử lý** cùng lúc? | Tối đa 20 HTTP requests in-flight |
| **Backpressure** | Downstream/buffer còn nhận được bao nhiêu việc? | Queue đầy thì reader đợi |
| **Queue capacity** | Có thể lưu bao nhiêu việc chưa xử lý tại một ranh giới? | 500 phần tử đang chờ |
| **Retry budget** | Thử lại lỗi bao nhiêu lần để tránh tự khuếch đại tải? | Tối đa 2 retry, exponential backoff |

### 6.1. Concurrency limit không phải RPS

Ví dụ dùng semaphore:

~~~java
Semaphore inFlight = new Semaphore(10);

inFlight.acquire();
try {
    callDownstreamAndWaitUntilFinished();
} finally {
    inFlight.release();
}
~~~

Đoạn mã giả định hàm gọi đồng bộ. Với latency bình quân 100 ms và 10 tác vụ đồng thời, **trần throughput gần đúng** trong mô hình lý tưởng có thể đạt `10 / 0.1 = 100` request/giây. Khi latency giảm còn 10 ms, cùng semaphore có thể cho throughput lớn hơn nhiều. Vì thế semaphore không thực thi quota 100 RPS cố định.

Ngược lại, rate limit 100 RPS với request mất 2 giây có thể dẫn đến gần **200 request in-flight** nếu không có giới hạn concurrency và không có điểm chặn khác.

### 6.2. Một rate limiter “đủ thấp” cũng không giải quyết mọi burst

Ngay cả khi giới hạn trung bình thấp hơn năng lực sink, token bucket vẫn có thể cho burst B lớn, làm queue tăng đột biến. Bounded queue và concurrency cap giúp tránh dùng quá nhiều RAM/connection trong burst; rate limiter bảo vệ quota dài hạn.

### 6.3. Phân biệt chờ với từ chối

Khi quota hết, ứng dụng có thể:

- **Delay:** giữ request trong một hàng chờ có giới hạn, với deadline rõ.
- **Reject:** trả lỗi/thông báo throttling, ví dụ HTTP 429 nếu phù hợp API.
- **Drop theo policy:** chỉ khi nguồn/dữ liệu được phép mất và có số liệu theo dõi.
- **Persist:** lưu vào broker/log bền vững để xử lý sau.

**Reject vì quota** và **chờ vì downstream hết capacity** có thể cùng xuất hiện trong một hệ thống; việc quan sát “request bị chậm” không đủ xác định nguyên nhân.

## 7. Đặt cơ chế đúng vị trí trong pipeline

Cùng một hệ thống có thể có nhiều chặng:

~~~mermaid
flowchart TD
    A["Nguồn sự kiện hoặc database snapshot"] --> B["Reader: kiểm soát read-ahead"]
    B --> C["Validate / normalize"]
    C --> D["Queue bounded"]
    D --> E["Workers: transform / join / aggregate"]
    E --> F["In-flight semaphore"]
    F --> G["Rate limiter theo quota API"]
    G --> H["Sink / dependency"]
    D -- "Hết slot -> chặn / pause reader" --> B
    H -- "Chậm -> worker giữ slot -> queue khó drain" --> D
~~~

**Vị trí quyết định ngữ nghĩa:**

- Nếu quota áp cho **API calls**, đặt limiter ở **ngay trước lệnh gọi API**, tránh tiêu token cho event bị lọc trước đó.
- Nếu mục tiêu là giới hạn **lượng đọc từ database**, cần hạn mức ở reader, không chỉ ở sink.
- Nếu muốn bảo vệ RAM trong lúc xử lý, đặt **buffer bounded** tại những ranh giới queue thực sự tích lũy dữ liệu.
- Nếu một worker có thể đẩy hàng nghìn request bất đồng bộ vào client library, cần giới hạn **in-flight**, không chỉ giới hạn độ lớn hàng đợi đầu vào.
- Nếu có nhiều tenant, quota theo tenant cần được áp dụng tại phạm vi **tenant**, không ngầm lấy quota worker làm quota toàn tenant.

**Backpressure lan qua đâu?** Nếu sink chậm, worker hoàn tất chậm, queue giữa reader và worker đầy, reader đợi; nếu reader dùng pull/pause chính xác, tốc độ lấy nguồn giảm. Nếu reader đã commit offset trước khi worker/sink hoàn tất, việc giảm tốc **không sửa được nguy cơ mất dữ liệu**: cần checkpoint/commit tương thích.

## 8. Ví dụ định lượng: hai cơ chế vận hành độc lập

Một pipeline có:

- Nhu cầu từ upstream: `λ_s=1.000` event/giây.
- Rate limit: `r=600` event/giây.
- Khả năng downstream hiện tại: `μ=400` event/giây.
- Queue bounded: `C=2.000` event.

Trong trạng thái bền vững nếu producer vẫn phát tới hạn mức:

\[
\lambda_{\text{vào queue}}\approx600,\quad
\mu\approx400.
\]

Backlog lý tưởng tăng `200` event/giây, nên queue có thể đầy sau khoảng **10 giây**. **Rate limiting đang hoạt động đúng quota nhưng không đủ ngăn quá tải.**

Khi queue đầy, backpressure buộc producer giảm về tốc độ được drain (xấp xỉ 400 event/giây), **nếu phản hồi đi trọn đường và không có đường tắt/buffer không giới hạn**. Rate limiter `600` không cần tự đổi cấu hình; lượng phát thực tế thấp hơn quota vì hết capacity.

Một trường hợp khác:

- Sink xử lý được `μ=2.000/s`.
- Quota bên thứ ba chỉ cho `r=100/s`.
- Queue trống và worker rảnh.

Pipeline vẫn phải phát không vượt **chính sách 100/s** theo thuật toán quota; **backpressure không có lý do gì để chặn** nếu downstream chưa bão hòa.

### 8.1. Tổng quát hóa tốc độ thực tế

Trong một hệ thống ổn định, không mất dữ liệu, có backpressure xuyên suốt và không có cơ chế giới hạn khác, throughput dài hạn thường bị chặn bởi:

\[
throughput \lesssim
\min(\lambda_{nguồn},\ r_{quota},\ \mu_{downstream}).
\]

Đây là **mô hình tư duy**, không phải số đo bảo đảm. Nếu có burst, nhiều stage, lỗi/retry, thay đổi kích thước message hoặc cần điều phối partition, năng lực hữu hiệu có thể thấp hơn nhiều.

## 9. Ví dụ Java 17 hoàn chỉnh: token bucket và bounded queue

Ví dụ sau mô phỏng một **producer** phát 12 event và một **consumer** xử lý chậm hơn. Có hai cơ chế khác nhau:

- `TokenBucket.acquire()` áp **hạn mức phát theo chính sách** (có burst).
- `ArrayBlockingQueue.offer(timeout)` chờ khi **buffer không còn slot**, tạo backpressure ở ranh giới producer–consumer.

Chương trình chạy hai kịch bản: chỉ backpressure và kết hợp **rate limit + backpressure**. Bộ xử lý tính `sum/count` theo vùng bằng `HashMap` riêng trong consumer, tránh tranh chấp trên shared aggregation state.

Đây là mô phỏng **trong một JVM**, không sử dụng broker bền vững, không bảo đảm checkpoint hoặc exactly-once. Thời lượng chờ và độ sâu queue được quan sát **phụ thuộc lịch thread/JVM**; chỉ các tổng số tiền và số event được chốt là kết quả nghiệp vụ kỳ vọng.

~~~java
import java.util.*;
import java.util.concurrent.*;

public final class BackpressureRateLimitExample {
    private BackpressureRateLimitExample() {}

    public record Event(int id, String region, long amountCents) {}

    public record Totals(long sumCents, long count) {
        Totals plus(Totals other) {
            return new Totals(
                    Math.addExact(sumCents, other.sumCents()),
                    Math.addExact(count, other.count()));
        }
    }

    private static final Event STOP = new Event(-1, "", 0L);

    // Token bucket cục bộ: 1 event tốn 1 token.
    // Không cố đạt hạn mức chính xác đến nano-giây.
    public static final class TokenBucket {
        private final double capacity;
        private final double refillPerSecond;

        private double tokens;
        private long lastRefillNanos;

        public TokenBucket(
                double capacity, double refillPerSecond) {
            if (!Double.isFinite(capacity)
                    || !Double.isFinite(refillPerSecond)
                    || capacity < 1.0 || refillPerSecond <= 0.0) {
                throw new IllegalArgumentException(
                        "Invalid token bucket parameters");
            }

            this.capacity = capacity;
            this.refillPerSecond = refillPerSecond;
            this.tokens = capacity;
            this.lastRefillNanos = System.nanoTime();
        }

        public void acquire() throws InterruptedException {
            while (true) {
                long waitNanos;

                synchronized (this) {
                    long now = System.nanoTime();
                    long elapsed = Math.max(
                            0L, now - lastRefillNanos);

                    // nanoTime là đồng hồ đo khoảng thời gian,
                    // không phụ thuộc timezone hay giờ lịch.
                    double replenished =
                            elapsed / 1_000_000_000.0
                                    * refillPerSecond;

                    tokens = Math.min(
                            capacity, tokens + replenished);
                    lastRefillNanos = now;

                    if (tokens >= 1.0) {
                        tokens -= 1.0;
                        return;
                    }

                    double missing = 1.0 - tokens;
                    waitNanos = Math.max(
                            1L,
                            (long) Math.ceil(
                                    missing * 1_000_000_000.0
                                            / refillPerSecond));
                }

                // KHÔNG ngủ bên trong synchronized: luồng khác
                // vẫn có thể kiểm tra/nhận token khi đến lượt.
                TimeUnit.NANOSECONDS.sleep(waitNanos);
            }
        }
    }

    private static Map<String, Totals> consume(
            BlockingQueue<Event> queue,
            long serviceTimeMillis) throws InterruptedException {

        Map<String, Totals> local = new HashMap<>();

        while (true) {
            Event event = queue.take();

            if (event.id() == STOP.id()) {
                break;
            }

            // Chỉ mô phỏng downstream chậm, không phải I/O thật.
            Thread.sleep(serviceTimeMillis);

            local.merge(
                    event.region(),
                    new Totals(event.amountCents(), 1L),
                    Totals::plus);
        }

        // Chỉ bàn giao sau khi worker hoàn tất; map không còn
        // được cập nhật trong tương lai.
        return Collections.unmodifiableMap(
                new TreeMap<>(local));
    }

    private static void runScenario(
            String name, boolean enableRateLimit)
            throws Exception {

        final int eventCount = 12;
        final int queueCapacity = 2;
        final long serviceTimeMillis = 120L;

        BlockingQueue<Event> queue =
                new ArrayBlockingQueue<>(queueCapacity);
        TokenBucket limiter = new TokenBucket(
                3.0, 15.0); // burst 3, refill 15 token/s.

        ExecutorService worker =
                Executors.newSingleThreadExecutor();
        Future<Map<String, Totals>> result =
                worker.submit(
                        () -> consume(queue, serviceTimeMillis));

        long enqueueElapsedNanos = 0L;
        int maxObservedDepth = 0;

        try {
            for (int i = 1; i <= eventCount; i++) {
                if (enableRateLimit) {
                    limiter.acquire();
                }

                String region = (i % 2 == 0) ? "HCM" : "HN";
                Event event = new Event(
                        i, region, 100L * i);

                long start = System.nanoTime();

                // Hết capacity: chờ slot, tối đa 3 giây.
                // Nếu không chấp nhận được, báo lỗi thay vì
                // âm thầm bỏ event hợp lệ.
                boolean accepted = queue.offer(
                        event, 3L, TimeUnit.SECONDS);
                enqueueElapsedNanos +=
                        System.nanoTime() - start;

                if (!accepted) {
                    throw new IllegalStateException(
                            "Backpressure timeout: " + i);
                }

                // Độ sâu này chỉ là snapshot gần đúng
                // vì consumer đang chạy song song.
                maxObservedDepth = Math.max(
                        maxObservedDepth, queue.size());
            }

            if (!queue.offer(
                    STOP, 3L, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Cannot signal consumer completion");
            }

            // Chỉ sau khi worker xử lý xong mới lấy output.
            Map<String, Totals> totals =
                    result.get(10L, TimeUnit.SECONDS);

            Totals all = totals.values().stream()
                    .reduce(new Totals(0L, 0L), Totals::plus);

            if (all.sumCents() != 7_800L
                    || all.count() != eventCount) {
                throw new AssertionError(
                        "Lost or duplicate events");
            }

            System.out.printf(
                    "%s: result=%s, total=%s, "
                            + "observedQueuePeak=%d, "
                            + "enqueueElapsedMs=%.1f%n",
                    name,
                    totals,
                    all,
                    maxObservedDepth,
                    enqueueElapsedNanos / 1_000_000.0);

        } finally {
            // Dùng interrupt để không giữ worker khi lỗi/timeout.
            result.cancel(true);
            worker.shutdownNow();
        }
    }

    public static void main(String[] args) throws Exception {
        runScenario("bounded queue only", false);
        runScenario("rate limit + bounded queue", true);
    }
}
~~~

### 9.1. Đọc đúng kết quả

Cả hai kịch bản phải tính cùng **12 event**, vì chương trình không chủ động drop và chỉ công bố sau khi consumer hoàn tất:

~~~text
HCM -> Totals[sumCents=4200, count=6]
HN  -> Totals[sumCents=3600, count=6]
ALL -> Totals[sumCents=7800, count=12]
~~~

Thứ tự hiển thị của `TreeMap` là theo tên vùng, không theo thứ tự event. Các giá trị `observedQueuePeak` và `enqueueElapsedMs` **không cố định**: chúng phụ thuộc scheduler, tốc độ thực và thời điểm đo. `enqueueElapsedMs` là **tổng thời gian đo quanh thao tác offer**, bao gồm overhead/lịch chạy; không phải thước đo tuyệt đối chính xác riêng thời gian blocking.

Ở ví dụ, limiter có burst 3 event, sau đó nạp 15 token/giây. Consumer mô phỏng cần 120 ms/event, tương đương gần **8,33 event/giây** nếu chỉ xét thời gian sleep. Vì vậy, **dù rate limit bật**, producer có thể vẫn nhanh hơn worker và bị queue bounded làm chậm.

### 9.2. TokenBucket khác backpressure ở điểm nào trong code?

- `TokenBucket.acquire` **không kiểm tra queue**, không biết consumer đã xử lý xong chưa, cũng không biết sink lỗi. Nó chỉ quản lý **token theo thời gian**.
- `queue.offer(timeout)` **không đếm số request trong một giây**. Nó chỉ đợi chỗ trống trong queue, rồi cho event vào.
- Producer có thể bị chặn bởi **cả hai** khi limiter hết token và queue đầy.
- Nếu sink nhanh, queue thường trống nhưng token bucket vẫn có thể giới hạn tốc độ.
- Nếu sink chậm bất ngờ, queue sẽ tăng, `offer` sẽ chờ dù bucket vẫn còn token.

### 9.3. Giới hạn quan trọng của mã

Mã không có yêu cầu SLA thật, log bền vững, retry nguồn, nhiều partition, dead-letter queue hay storage transaction. Một event đã được `take` ra khỏi queue **không tồn tại trong queue nữa**; nếu process chết trước khi ghi kết quả, RAM của chương trình sẽ mất event đó.

`TokenBucket` chỉ tồn tại trong một JVM. Nếu triển khai 5 replica và **mỗi replica** có rate limit 15/s, quota **toàn cụm có thể tới gần 75/s dài hạn** khi mỗi replica phát hết hạn mức. Một quota toàn cụm cần coordinator, shared state hoặc phân bổ quota có kiểm soát.

Đây là ví dụ điều tiết tải và tính tổng cục bộ; nó **không** thay thế cơ chế cam kết offset, idempotent sink hoặc pipeline phân tán hoàn chỉnh.

## 10. Khi source hoặc sink sử dụng API có trạng thái

Rate limiting và backpressure có thể gặp nhau tại cùng một dịch vụ nhưng cần được thiết kế theo hợp đồng API.

### 10.1. API trả HTTP 429

Khi gọi đối tác và nhận **429 Too Many Requests**, đó có thể là tín hiệu **quota/rate limiting**. Client cần:

1. Đọc header `Retry-After` **nếu có và hợp lệ**; hiểu kiểu seconds hoặc thời gian HTTP theo chuẩn áp dụng.
2. Không retry ngay lập tức bằng hàng nghìn worker.
3. Sử dụng exponential backoff có jitter, giới hạn số lần thử và deadline.
4. Giảm tốc các request tiếp theo theo chính sách chung, nếu hợp lý.
5. Gắn request với **idempotency key** khi side effect có thể đã xảy ra.
6. Theo dõi `429_rate` và lượng việc vẫn chưa được commit.

Không coi mọi HTTP 429 là bằng chứng server đang hết CPU/RAM. Hạn mức có thể do subscription hoặc chính sách chống lạm dụng.

### 10.2. API lỗi 503 hoặc tăng latency

Lỗi 503 hoặc latency cao **có thể** là dấu hiệu quá tải downstream, nhưng còn có các nguyên nhân khác. Client có thể:

- Giới hạn **in-flight** để không tạo thêm hàng nghìn request chờ.
- Áp retry budget/backoff/circuit breaker theo hợp đồng.
- Giảm tốc thích ứng nếu có tín hiệu đo đáng tin.
- Truyền phản hồi tải về reader bằng bounded queue/credits.
- Cho timeout có deadline và kiểm soát dữ liệu chưa commit.

Backpressure là phản hồi theo **năng lực**, không đồng nghĩa “hễ 503 thì chờ vô hạn”. Việc điều khiển thích ứng nên xét lỗi, latency, queue depth và tài nguyên theo cửa sổ quan sát để tránh thay đổi ngưỡng quá nhanh.

### 10.3. Retry làm tăng tải đầu vào hiệu dụng

Giả sử 500 yêu cầu nghiệp vụ/giây, mỗi yêu cầu lỗi được retry hai lần không kiểm soát. Trong tình huống cực đoan, downstream có thể phải nhận tới **1.500 attempt/giây**, cao hơn nhu cầu nghiệp vụ.

Nếu limiter áp theo **attempt API**, mỗi retry cũng phải tiêu token; nếu chỉ đếm request nghiệp vụ gốc mà retry đi đường riêng, quota có thể bị vượt. Nếu client retry ngay sau timeout, hai lần gọi có thể **cùng tạo side effect** trừ khi sink có idempotency phù hợp.

Phải theo dõi riêng:

- `logical_operations`: thao tác nghiệp vụ duy nhất.
- `request_attempts`: số lần gửi thật.
- `retries`: số attempt bổ sung.
- `committed_operations`: số thao tác được xác nhận bền vững.
- `rate_limit_rejections` và `overload_rejections`: nguyên nhân khác nhau.

## 11. Không làm mất dữ liệu chỉ vì muốn giảm backlog

Một lỗi nghiêm trọng là dùng backpressure như lý do để **bỏ bản ghi mà không có chính sách**.

### 11.1. Phân biệt bốn mức tiến độ

| Mốc | Ý nghĩa | Có được commit source offset tại đây không? |
| --- | --- | --- |
| **READ** | Reader nhận message từ nguồn | Chưa |
| **ENQUEUED** | Message đã vào queue trong RAM | Chưa, nếu queue không bền vững |
| **PROCESSED** | Worker đã tính xong trong RAM | Chưa đủ nếu state/sink chưa bền |
| **COMMITTED** | State/output và tiến độ nguồn được cam kết theo giao thức | Có, trong phạm vi bảo đảm đã thiết kế |

Với Kafka/log bền vững, pause đọc có thể bảo vệ heap, nhưng offset chỉ nên tiến khi phần tương ứng đã **xử lý và commit an toàn**. Nếu đọc offset 200 rồi enqueue, sau đó commit offset 201 trong khi worker chưa ghi sink, process crash có thể bỏ lỡ event offset 200 sau restart.

### 11.2. Queue timeout không đồng nghĩa được drop

Trong Java ví dụ, `offer(event, timeout)` trả `false` khi hết hạn chờ. Điều này là **một kết quả thất bại khi nạp queue**, không phải chỉ dẫn “bỏ event rồi ghi nhận thành công”. Hệ thống thật phải quyết định:

- Không commit nguồn, chờ rồi retry.
- Ghi message vào broker/đĩa bền vững.
- Trả lỗi quá tải cho caller để phía gửi retry đúng hợp đồng.
- Bỏ có chủ đích chỉ khi dữ liệu **được phép mất** và có metric/lineage.

Ví dụ metric telemetry có thể cho phép sampling theo xác suất được định nghĩa; dữ liệu thanh toán/tổng hợp tài chính thường **không** được bỏ như vậy. Nếu sampling làm thay số phần tử hợp lệ, count/window grain trong pipeline phải phản ánh rõ mẫu nào đã được nhận.

### 11.3. Cập nhật có phiên bản và sự kiện đến muộn

Với một changelog của đơn hàng, rate limit không quyết định bản cập nhật nào đúng. Cần dùng `revision/sourceSequence` có thẩm quyền, state theo `OrderKey` và chính sách tombstone/dedup phù hợp. Khi throttling khiến event đến trễ, timestamp nghiệp vụ không đổi; window theo event time và watermark phải xử lý theo hợp đồng late data.

Đặc biệt, tăng queue delay có thể làm **watermark lag** tăng, khiến cửa sổ đóng chậm. Không nên “nâng watermark để đuổi kịp” chỉ vì backlog dài, bởi có thể loại nhầm các event chưa được xử lý.

## 12. Áp dụng trong batch, streaming và phân tán

### 12.1. Batch processing

Batch thường có **tập input đã chốt**. Reader có thể chia file thành chunk 5.000 bản ghi, tạo queue bounded và giới hạn số worker để bảo vệ RAM. Nếu sink có quota 50 request/giây, rate limiter ở bước ghi sink là hợp lý.

Cần phân biệt:

- **Chunk size:** số bản ghi mỗi lần đọc/ghi.
- **Queue capacity:** số chunk đang chờ.
- **Concurrency:** số chunk đang được xử lý.
- **Rate limit:** số request/byte/giây cho sink.
- **Job run boundary:** tập input nào thuộc lần chạy; không đổi khi tăng/giảm tốc.

Nếu queue đầy, reader chờ. Nếu job timeout, không được ghi “đã xử lý hết input” khi một phần chunk vẫn đang trong RAM. Checkpoint/part commit phải theo những phần đã công bố bền vững.

### 12.2. Streaming processing

Một luồng liên tục cần quản lý **backpressure xuyên operator**. Có thể dùng demand/credits, pause/resume consumer, bounded internal buffers, hoặc cơ chế state backend cụ thể.

Một rate limiter đầu ra có thể khiến upstream queue tăng dù không có lỗi; nếu được liên kết với backpressure, độ chậm truyền ngược giúp bảo vệ heap. Nhưng backlog có thể chuyển sang broker và phụ thuộc **retention**; nếu backlog vượt thời gian giữ của nguồn, dữ liệu có thể bị mất khỏi khả năng replay.

Cửa sổ event-time, watermark và keyed state không tự thay đổi vì rate limit, nhưng **độ trễ xử lý** tăng. Phải đo `event_time_lag`, `processing_lag` và `checkpoint_age` riêng, không đánh đồng.

### 12.3. Distributed processing

Nếu mỗi worker có limiter **100 request/giây** và có 12 worker, tổng hạn mức cục bộ có thể đạt **1.200 request/giây**, không phải quota toàn cụm 100/giây.

Để áp quota **toàn tenant/toàn cụm**, có thể:

- Dùng shared rate-limit store với phép cập nhật nguyên tử/thuê token.
- Chia quota theo worker rồi tái phân bổ khi scale/rebalance.
- Dùng gateway/scheduler trung tâm ở điểm có thể kiểm soát toàn bộ yêu cầu.
- Dùng token leasing theo khoảng, kèm xử lý phần token chưa dùng hoặc hết hạn.

Mỗi cách đánh đổi tính nhất quán, độ trễ, khả năng chịu lỗi và fairness. Đồng hồ `System.nanoTime()` của các JVM khác nhau không tạo đồng hồ toàn cụm; token bucket cục bộ **không** tự phối hợp quota phân tán.

Backpressure cũng có tính **theo ranh giới**: một partition nóng có thể quá tải dù CPU trung bình cụm còn rảnh. Cần quản lý queue/lag **theo partition hoặc khóa nóng**, không chỉ nhìn trung bình toàn cụm. Khi worker rebalance, phải khôi phục source position/state nhất quán; tăng số worker không tự giải quyết một key không thể chia tách.

### 12.4. Nhiều loại quota khác nhau

Một hệ thống có thể đồng thời áp:

~~~yaml
limits:
  global_api_requests_per_second: 500
  tenant_A_requests_per_second: 100
  tenant_B_requests_per_second: 250
  max_in_flight_requests: 40
  max_queued_requests: 1000
  max_bytes_per_second: 10485760
~~~

Đây là **cấu hình minh họa**, không phải một chuẩn cấu hình. Một request của tenant A có thể phải đáp ứng **đồng thời** quota toàn cụm, quota tenant, byte budget và in-flight capacity. Khi xin nhiều tài nguyên, cần thứ tự acquire/release và timeout rõ để tránh **giữ token/concurrency slot trong lúc chờ một tài nguyên khác quá lâu**.

## 13. Fairness: bảo vệ cả hệ thống nhưng không bỏ đói tenant

Nếu một queue FIFO toàn cục chứa 10.000 event của tenant A và 1 event khẩn cấp của tenant B, B có thể phải chờ lâu dù quota riêng chưa hết. Tổng công suất đủ không đảm bảo **công bằng**.

Có thể thiết kế:

- **Quota riêng per tenant** và quota chung toàn hệ thống.
- **Hàng đợi có phân lớp ưu tiên** và chính sách starvation prevention.
- **Weighted fair queuing** hoặc weighted round-robin theo workload.
- **Bulkhead** tách nhóm worker/connection cho dependency quan trọng.
- **Deadlines/SLA** và admission control trước khi nhận công việc không thể xử lý kịp.

Nhưng mỗi cơ chế phải giữ đúng định nghĩa nghiệp vụ. Ví dụ dữ liệu cần xử lý **theo thứ tự của từng orderId** không được tùy ý đưa qua các queue ưu tiên khác nhau rồi áp revision cũ sau revision mới mà không có version guard. Fairness không đồng nghĩa được đảo thứ tự nghiệp vụ một cách tùy tiện.

### 13.1. Bản thân queue có thể che giấu quá tải

Nếu chỉ đo “số request thành công/giây”, một dịch vụ có thể vẫn đạt quota nhưng latency người dùng tăng từ 200 ms lên 20 giây do chờ queue. Cần đo **waiting time, queue age, deadline miss**, không chỉ throughput.

Với SLA 2 giây, một queue đang chờ trung bình 10 giây không có ý nghĩa bảo vệ trải nghiệm. Hệ thống có thể cần từ chối sớm hoặc chuyển tác vụ sang chế độ xử lý bất đồng bộ có thông báo rõ.

## 14. Retry, timeout và hủy tác vụ

Để điều tiết tải an toàn, thiết kế retry/timeout phải thống nhất với backpressure.

### 14.1. Khi worker bị ngắt

Trong Java:

~~~java
try {
    queue.put(event);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    // Không được coi event là đã gửi thành công.
    throw new IllegalStateException(
            "Producer interrupted before enqueue", e);
}
~~~

Không nên `catch (InterruptedException e) {}` rồi tiếp tục như bình thường. Với một pipeline đọc nguồn bền vững, event chưa enqueue/commit cần được xử lý lại từ source checkpoint hợp lệ.

### 14.2. Timeout ở nhiều tầng

Có thể có:

- `enqueueTimeout`: chờ chỗ queue bao lâu?
- `acquireTimeout`: chờ token/quota bao lâu?
- `requestTimeout`: một RPC được phép chạy tối đa bao lâu?
- `endToEndDeadline`: thao tác nghiệp vụ phải hoàn tất trước khi nào?
- `retryBudget`: còn bao nhiêu attempt được phép thực hiện?

Không đặt mỗi timeout độc lập 10 giây rồi retry ba lần mà không kiểm tra deadline tổng thể; có thể tạo **độ trễ xếp hàng và tài nguyên giữ lại** lớn hơn dự kiến. Khi trả lỗi/hủy, cần biết side effect ở downstream đã commit hay chưa để dùng idempotency key hoặc đối soát, không giả định timeout luôn có nghĩa là thất bại hoàn toàn.

### 14.3. Tránh vòng tự khuếch đại tải

~~~text
Sink chậm
  -> consumer lag tăng
  -> client timeout
  -> nhiều retry ngay
  -> sink nhận nhiều attempt hơn
  -> sink càng chậm
~~~

Cách giảm nguy cơ gồm retry budget, exponential backoff+jitter, hạn chế concurrent attempts, tôn trọng `Retry-After`, bounded queue và không commit source trước khi hoàn tất. Nếu lỗi không thể phục hồi bằng retry (schema mismatch, business conflict), cần quarantine/đường lỗi thay vì retry vô hạn.

## 15. Quan sát vận hành: đo đúng nguyên nhân chậm

Để phân biệt cơ chế điều tiết tải, cần metric theo từng stage, partition, tenant và dependency nếu có:

| Metric | Phản ánh điều gì? |
| --- | --- |
| `source_events_per_second` | Nhu cầu/tốc độ đến từ nguồn |
| `accepted_events_per_second` | Tốc độ vào stage sau admission |
| `completed_events_per_second` | Throughput thực sự được xử lý/commit |
| `queue_depth` / `queue_capacity` | Queue đầy bao nhiêu phần |
| `queue_wait_ms` / `oldest_item_age` | Thời gian chờ và phần tử lâu nhất |
| `backpressure_block_seconds` | Producer/reader đã bị chặn bao lâu |
| `requested_demand` / `outstanding_credits` | Reactive consumer còn cho nhận bao nhiêu |
| `rate_limiter_wait_seconds` | Thời gian chờ token/quota |
| `throttle_rejection_count` | Số yêu cầu bị từ chối do quota |
| `overload_rejection_count` | Số yêu cầu bị từ chối do capacity |
| `in_flight_requests` / `permit_utilization` | Tác vụ đang chạy, mức dùng semaphore |
| `downstream_latency_p50_p95_p99` | Sink có đang chậm hoặc biến động không? |
| `downstream_error_rate` / `http_429_count` | Lỗi và quota response |
| `retry_attempt_rate` / `retry_amplification` | Có bão retry không? |
| `source_lag_by_partition` | Backlog còn trong broker/log |
| `checkpoint_age` / `commit_latency` | Phần việc đã được bảo vệ bền vững đến đâu |
| `heap_used` / `gc_pause_time` | Queue/buffer có làm tăng áp lực bộ nhớ? |
| `late_event_count` / `watermark_lag` | Độ trễ ảnh hưởng xử lý event time thế nào? |

**Không gộp mọi “wait” vào một metric duy nhất.** Hãy phân biệt **chờ quota**, **chờ slot queue**, **chờ permit in-flight**, **chờ network**, **chờ commit sink**. Mỗi điểm chờ có cách giải quyết khác nhau.

### 15.1. Ví dụ chẩn đoán nhanh

**Tình huống A:** `queue_depth≈0`, `limiter_wait` cao, sink latency thấp. Có thể limiter là nút thắt **theo chính sách**; tăng worker thường không giúp vượt quota.

**Tình huống B:** `queue_depth` chạm capacity, `backpressure_block` cao, sink latency tăng. Downstream có thể không theo kịp; cần điều tra sink, concurrency, batch size, retry amplification và nguồn chậm lại.

**Tình huống C:** `queue_depth` thấp nhưng `in_flight≈max`, request latency cao. Việc nghẽn nằm ở **các task đang thực thi**, không nhất thiết ở queue. Cần đo cả hai tầng.

**Tình huống D:** heap ổn định nhưng `source_lag` tăng. Reader có thể đang pause và đẩy backlog sang broker, không có nghĩa pipeline đã bắt kịp dữ liệu.

**Tình huống E:** throughput tăng nhưng `duplicate_count` và tổng tiền tăng sai. Có thể retry đang làm tính trùng; rate/backpressure không giải quyết logic dedup/revision.

## 16. Chọn chiến lược theo tình huống

| Nhu cầu | Cơ chế phù hợp | Lưu ý |
| --- | --- | --- |
| Reader nhanh hơn transform/sink và queue đầy | **Backpressure + bounded queue** | Phải lan phản hồi ngược thật; checkpoint đúng |
| API bên ngoài giới hạn 100 RPS | **Rate limiter theo RPS** | Kiểm tra burst và phạm vi quota |
| Mỗi worker chỉ được có 10 RPC đang chạy | **Semaphore/in-flight limit** | Không thay RPS quota |
| Sink lúc nhanh lúc chậm | **Backpressure**, có thể adaptive control | Đừng giữ fixed upstream rate cao |
| Truyền dữ liệu theo byte, payload không đồng đều | **Byte-based rate limiter** | Quy đổi chi phí token |
| Hệ thống nhiều tenant cần fairness | Per-tenant + global quota, scheduling hợp lý | Tránh starvation và trộn khóa |
| Kafka consumer không theo kịp | Pause/pull/backpressure reader, tăng năng lực nếu đúng | Theo dõi lag, retention |
| Stream cần event-time windows | Backpressure cho năng lực; watermark cho thời gian | Không nhầm checkpoint với watermark |
| Queue đầy trong batch | Giới hạn read-ahead/concurrency | Không tự bỏ chunk hoặc commit sớm |
| Burst đột biến nhưng throughput trung bình hợp lệ | Token bucket + bounded buffer | B đủ nhỏ để không vượt bộ nhớ |
| 429 tăng mạnh | Đọc quota, retry-after, backoff, shared limiter | Không retry tức thời |
| 503/latency cao | Concurrency/bulkhead và feedback theo tải | Phân biệt quá tải với lỗi logic |

**Nguyên tắc:** không chọn một cơ chế duy nhất vì cả hai đều có thể khiến request chờ. Hãy xác định **tài nguyên hoặc hợp đồng nào đang cần bảo vệ**, rồi đặt đúng tín hiệu điều khiển tại đúng ranh giới.

## 17. Kiểm thử rate limit và backpressure độc lập

### 17.1. Ma trận tình huống

| Kiểm thử | Kỳ vọng |
| --- | --- |
| Queue chưa đầy, downstream rất nhanh | Backpressure không tự chặn; quota vẫn có thể chặn |
| Queue đầy, limiter còn token | Producer chờ slot hoặc nhận lỗi rõ ràng |
| Token bucket hết token, queue rỗng | Producer vẫn chờ theo quota |
| Burst ban đầu B token | Cho phép tối đa burst theo bucket, không hứa strict RPS mọi 1s |
| Không có consumer | Queue bounded đầy; không tăng heap vô hạn |
| Consumer chậm hơn producer | Queue tăng đến giới hạn rồi truyền chậm ngược |
| Consumer nhanh hơn limiter | Queue thường rỗng nhưng rate vẫn bị giới hạn |
| Semaphore hết permit | Không tăng số in-flight vượt mức |
| Nhiều replica có limiter riêng | Không giả định tổng quota bằng một instance |
| Hai tenant chia chung một limiter | Kiểm tra fairness và isolation theo hợp đồng |
| Message lớn hơn bình thường | Byte budget không bị vượt vì chỉ đếm event |
| `offer` timeout hoặc producer interrupted | Không commit nguồn hoặc báo event đã xử lý |
| Retry sau HTTP 429 | Backoff/Retry-After và retry budget được tôn trọng |
| Retry sau timeout không rõ side effect | Không tạo duplicate khi sink hỗ trợ idempotency |
| Sink ghi xong, checkpoint chưa commit | Replay an toàn, không nhân đôi kết quả |
| Pause consumer quá lâu | Giám sát source lag và retention |
| Event-time window gặp lag | Watermark theo policy; không tự bỏ event |
| Shutdown khi queue còn việc | Có quy tắc drain/commit/cancel và khôi phục |
| Đổi số worker/partition | Không phá global quota, ordering và state ownership |
| Throttle làm chậm báo cáo | Deadline/lag được phản ánh bằng metric |
| Queue capacity bằng 0 hoặc invalid | Validate cấu hình, không âm thầm fallback |
| Đầu vào gồm bản cập nhật revision | Điều tiết tải không làm lùi state nghiệp vụ |

### 17.2. Kiểm thử ngữ nghĩa với số liệu định trước

Giả sử nguồn có 10 event hợp lệ, mỗi event mang `amountCents=100`. Một cơ chế điều tiết tải đúng nhưng **không được phép làm mất hoặc nhân đôi dữ liệu** phải giữ:

\[
acceptedCount=10,\quad outputSum=1000
\]

với điều kiện toàn bộ event đã được commit theo hợp đồng.

Sau khi bật limiter hoặc giảm capacity queue, **thời điểm hoàn tất** có thể khác, nhưng **kết quả nghiệp vụ** phải tương đương. Nếu kết quả đổi khi worker chậm, thường có lỗi ở retry/ack, dedup, state/chunk boundary hoặc thời gian/cửa sổ — không phải “hiệu ứng bình thường” của backpressure.

### 17.3. Test Java minh họa cho TokenBucket

Có thể kiểm tra **điều kiện tham số** và tính tổng output độc lập với thời gian:

~~~java
// Đặt trong phương thức test phù hợp.
boolean rejected = false;
try {
    new BackpressureRateLimitExample.TokenBucket(0.0, 10.0);
} catch (IllegalArgumentException expected) {
    rejected = true;
}
if (!rejected) {
    throw new AssertionError("Zero token capacity was accepted");
}

// Một bucket với capacity 2 có thể cấp ngay hai token;
// token thứ ba phải đợi refill theo chính sách.
// Không assert chính xác một số mili-giây trên máy chạy CI.
var limiter = new BackpressureRateLimitExample.TokenBucket(
        2.0, 10.0);
limiter.acquire();
limiter.acquire();
// limiter.acquire() lần nữa sẽ chờ theo đồng hồ đơn điệu.
~~~

Đoạn test không chứng minh quota **toàn cụm** hoặc bất biến RPS trong mọi cửa sổ thời gian. Muốn kiểm thử deterministic thời gian, nên thiết kế limiter cho phép tiêm **monotonic clock giả** và bộ lập lịch giả, kiểm tra lượng token sau các bước thời gian được điều khiển, sau đó test tích hợp riêng với scheduler thật.

### 17.4. Kiểm thử tải và fault injection

Một bộ thử nghiệm thực tế cần:

1. Chạy với `λ<μ`, `λ≈μ` và `λ>μ`.
2. Chèn burst có cùng tổng lưu lượng trung bình.
3. Làm sink chậm đột ngột trong 30 giây.
4. Tăng latency từ 10 ms lên 500 ms và đo in-flight.
5. Ngắt producer/consumer giữa lúc queue đầy.
6. Giả lập retry storm sau 429/503.
7. Tăng/giảm replica và kiểm tra quota toàn tenant/cụm.
8. Chèn crash trước và sau sink commit/checkpoint.
9. Đo queue age, latency p95/p99, throughput và bộ nhớ.
10. So sánh đầu ra với một cách tính tham chiếu từ source snapshot có thể tái lập.

Không benchmark bằng vài event rồi suy ra production; throughput, burst, heap, GC và thời gian phục hồi cần được đo dưới phân bố tải và kích thước payload thực tế.

## 18. Bài tập thực hành có đáp án

**Bài toán.** Một dịch vụ nhận 900 event/giây, phân tích được 700 event/giây, nhưng đối tác chỉ cho gọi tối đa 550 API request/giây. Có một queue bounded dung lượng 2.200 request, một số event được gộp chung thành một request.

**Câu hỏi 1.** Quota 550 request/giây là backpressure hay rate limiting?

**Đáp án:** Là **rate limiting** theo **request**. Nếu nhiều event gộp thành một request, không được đồng nhất 550 request với 550 event. Cần đếm đúng đơn vị quota.

**Câu hỏi 2.** Nếu mỗi event tạo một API request và upstream đã normalize 700 event/giây, limiter cho 550 request/giây, queue có thể tăng bao nhiêu?

**Đáp án:** Trong mô hình đơn giản nếu queue đặt **trước limiter** và không có phản hồi ngược, backlog có thể tăng khoảng `700−550=150 request/giây`. Queue 2.200 bắt đầu rỗng có thể đầy sau khoảng **14,7 giây**. Nếu queue đặt sau limiter hoặc có stage khác, phải vẽ lại ranh giới trước khi tính.

**Câu hỏi 3.** Queue đầy và producer `put` bị chặn. Điều này có tự động làm đối tác nâng quota không?

**Đáp án:** **Không**. Backpressure chỉ truyền áp lực để upstream giảm nhịp. Quota là một hợp đồng độc lập.

**Câu hỏi 4.** Nếu queue rỗng nhưng limiter không còn token, có nên cho phát thêm vì sink đang rảnh không?

**Đáp án:** **Không**, trừ khi chính sách cấp thêm quota. Rate limiter phải bảo vệ hạn mức dù downstream còn năng lực.

**Câu hỏi 5.** Nếu dùng 5 instance và mỗi instance có limiter 550 RPS, có giữ quota toàn cụm 550 không?

**Đáp án:** **Không**. Có thể lên đến gần 2.750 RPS theo lý thuyết dài hạn. Cần shared quota hoặc chia hạn mức giữa instance.

**Câu hỏi 6.** Nếu mỗi request mất 2 giây, quota 550 RPS có nghĩa số request đang xử lý không quá 550 không?

**Đáp án:** **Không**. Nếu không giới hạn concurrency, ở trạng thái ổn định số in-flight có thể gần `550×2=1100` theo mô hình đơn giản. Phải đặt thêm in-flight cap và xử lý timeout/backpressure tương ứng.

**Câu hỏi 7.** Khi consumer chậm, có được commit source offset ngay sau khi đưa vào queue RAM không?

**Đáp án:** **Không** nếu không có cơ chế bảo vệ bền vững tương đương. Queue RAM mất khi process crash; offset cần được liên kết với output/state đã commit.

**Câu hỏi 8.** HTTP 429 tăng sau khi retry đồng loạt. Nên tăng số worker để giải quyết không?

**Đáp án:** Thường **không**. Phải xét quota thực, `Retry-After`, backoff+jitter, retry budget và idempotency. Tăng worker có thể làm đối tác từ chối nhiều hơn.

**Câu hỏi 9.** Vì sao rate limiter không đủ bảo vệ RAM?

**Đáp án:** Nó thường giới hạn tốc độ **phát/nhận trong khoảng thời gian**, không trực tiếp giới hạn **số công việc đang chờ hoặc đang chạy**. Khi sink chậm hơn quota hoặc gặp burst, backlog vẫn có thể tăng. Cần bounded queue, concurrency cap và backpressure.

**Câu hỏi 10.** Nếu sau khi bật backpressure, latency tăng nhưng `sum/count` cuối cùng đúng, hệ thống chắc chắn đạt yêu cầu không?

**Đáp án:** Chưa. Phải kiểm tra **deadline, p95/p99 latency, source retention, queue age, fairness và thời gian phục hồi**. Tính đúng dữ liệu là cần thiết nhưng chưa đủ cho một dịch vụ có SLA.

## 19. Checklist thiết kế điều tiết tải

Trước khi đưa pipeline vào vận hành, hãy xác nhận:

- **Capacity:** nguồn, transform, join/aggregate và sink có tốc độ xử lý thực tế bao nhiêu?
- **Rate policy:** hạn mức theo request/event/byte, per tenant/per instance hay toàn cụm?
- **Burst:** thuật toán quota cho phép burst thế nào? Có tương thích memory và SLA?
- **Feedback:** downstream làm chậm upstream qua queue/credits/pause ở những ranh giới nào?
- **Boundedness:** mọi queue/buffer/in-flight task có giới hạn đo được không?
- **Timeout/retry:** khi hết slot/token, ứng dụng chờ, reject, persist hay drop theo hợp đồng nào?
- **Data safety:** source offset, state và sink được commit nhất quán ra sao?
- **Concurrency:** worker đang xử lý có bị giới hạn riêng với RPS không?
- **Multi-tenant:** quota/fairness có tránh một tenant làm nghẽn tenant khác?
- **Distributed:** scale thêm instance có khiến quota toàn cụm bị nhân lên không?
- **Windows:** event-time window và watermark có bị hiểu sai khi processing lag tăng?
- **Resources:** heap, queue depth, source lag, network, disk và retention đã được tính?
- **Verification:** có test overload, burst, retry, crash, rebalance, hàng đợi đầy và đối soát kết quả?

**Kết luận:** **Backpressure** là cơ chế phản hồi tải để upstream không đẩy nhanh hơn khả năng downstream tại ranh giới được bảo vệ; **giới hạn tốc độ** là chính sách khống chế lượng hoạt động trên một đơn vị thời gian, có thể áp dụng ngay cả khi hệ thống còn rảnh. Chúng bổ sung chứ không thay thế nhau. Trong DATA_PROCESSING, muốn pipeline Java Collections/Stream API, batch, streaming và phân tán vừa ổn định vừa chính xác, cần kết hợp **quota đúng đơn vị, queue/in-flight bounded, phản hồi tải, retry có kiểm soát và checkpoint/sink idempotent** — đồng thời luôn đo backlog, latency và kết quả nghiệp vụ thay vì chỉ nhìn throughput.
