# Gom lô, đọc trước và kích thước bộ đệm

Trong một pipeline dataflow, tốc độ tạo dữ liệu và tốc độ xử lý của downstream thường không giống nhau tại mọi thời điểm. Producer có thể phát một đợt lớn trong vài giây, trong khi consumer xử lý đều hơn. Một số hệ thống còn phải gọi database hoặc dịch vụ mạng nhiều lần; xử lý từng phần tử riêng lẻ khiến overhead gọi hàm, serialize, transaction và scheduling chiếm tỷ lệ đáng kể.

Ba kỹ thuật thường được dùng để điều tiết luồng là **gom lô (batching)**, **đọc trước (prefetch)** và **bộ đệm (buffer)**. Chúng có liên quan nhưng giải quyết các vấn đề khác nhau:

- **Batching** gom nhiều phần tử thành một đơn vị xử lý để giảm overhead hoặc tận dụng khả năng xử lý theo lô của downstream.
- **Prefetch** yêu cầu hoặc lấy trước một lượng phần tử để downstream có dữ liệu xử lý liên tục, giảm thời gian chờ giữa các lần lấy dữ liệu.
- **Buffer** giữ các phần tử đang chờ xử lý hoặc đang chờ được chuyển tiếp; kích thước buffer giới hạn lượng dữ liệu có thể tồn tại đồng thời trong hàng đợi đó.

Bài học thuộc chương **Điều tiết luồng** của module **DATAFLOW_PROGRAMMING**. Mục tiêu là chọn kích thước batch, lượng prefetch và dung lượng buffer dựa trên throughput, latency, bộ nhớ và hợp đồng xử lý; đồng thời bảo đảm backpressure không bị vô hiệu hóa bởi các hàng đợi không giới hạn.

## 1. Phân biệt batching, prefetch và buffering

Hãy xem một pipeline đọc sự kiện từ nguồn, biến đổi rồi ghi vào database:

```mermaid
flowchart LR
    S["Source"] --> P["Prefetch"]
    P --> Q1["Buffer đầu vào"]
    Q1 --> B["Batcher"]
    B --> Q2["Buffer batch"]
    Q2 --> W["Worker xử lý"]
    W --> D["Database / Sink"]
```

Mỗi thành phần có vai trò riêng:

| Kỹ thuật | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| Batching | Mỗi lần xử lý bao nhiêu phần tử? | Ghi 100 bản ghi trong một batch |
| Prefetch | Cần yêu cầu/lấy trước bao nhiêu phần tử? | Subscriber yêu cầu trước 64 phần tử |
| Buffering | Có thể giữ tối đa bao nhiêu phần tử đang chờ? | Queue chứa tối đa 500 sự kiện |

**Batch size không phải buffer capacity.** Batch size 100 nghĩa là một lần xử lý gom tối đa 100 phần tử. Buffer capacity 500 nghĩa là hàng đợi có thể giữ tối đa 500 phần tử đang chờ. Một hệ thống có thể xử lý batch 100 phần tử và có buffer chứa 5 batch; hoặc batch 20 phần tử nhưng buffer chỉ chứa 10 phần tử.

**Prefetch cũng không phải buffer.** Prefetch là chính sách yêu cầu hoặc lấy dữ liệu trước; những phần tử được prefetch thường cần nằm trong một buffer hoặc trạng thái in-flight nào đó, nhưng giới hạn prefetch và giới hạn buffer có thể khác nhau. Một thư viện có thể có prefetch ở từng operator, từng subscription hoặc từng partition.

## 2. Gom lô: vì sao xử lý nhiều phần tử cùng lúc?

Giả sử một worker ghi dữ liệu vào database. Mỗi lần gọi có chi phí cố định 4 ms, cộng thêm 0,2 ms cho mỗi bản ghi. Nếu ghi từng bản ghi:

\[
T_1 = 4 + 0.2 = 4.2\ \text{ms}
\]

Năng lực lý tưởng xấp xỉ 238 bản ghi/giây. Nếu ghi một batch 20 bản ghi trong một lần gọi:

\[
T_{20} = 4 + 20 \times 0.2 = 8\ \text{ms}
\]

Năng lực theo batch là 125 batch/giây, tương đương:

\[
125 \times 20 = 2500\ \text{records/s}
\]

Đây là mô hình minh họa khi chi phí cố định được chia sẻ cho cả batch và không có giới hạn khác. Lợi ích thực tế phụ thuộc database, giao thức, kích thước payload, transaction, lock và mức song song.

### Các loại batching

- **Size-based batching:** flush khi batch đạt số phần tử tối đa.
- **Time-based batching:** flush khi đã chờ đủ thời gian, dù batch chưa đầy.
- **Size-or-time batching:** flush khi đạt một trong hai điều kiện: đủ phần tử hoặc hết thời gian chờ.
- **Byte-based batching:** flush khi tổng kích thước payload đạt ngưỡng byte, phù hợp khi phần tử có kích thước biến động.
- **Windowed batching:** gom phần tử theo cửa sổ thời gian hoặc khóa, rồi phát batch theo trigger.

Trong hệ thống trực tuyến, size-or-time thường hữu ích: batch đủ lớn để giảm overhead khi tải cao, nhưng vẫn được gửi sau một khoảng chờ tối đa khi tải thấp.

### Vì sao cần giới hạn thời gian chờ?

Nếu chỉ flush khi đủ 100 phần tử, nhưng nguồn chỉ phát 5 phần tử mỗi giây, batch có thể mất gần 20 giây mới đầy. Điều đó làm tăng latency và giữ dữ liệu lâu trong bộ nhớ. Với ngưỡng thời gian 100 ms, hệ thống có thể gửi batch nhỏ hơn khi tải thấp.

### Công thức ước lượng thời gian gom batch

Giả sử phần tử đến đều với tốc độ trung bình \(\lambda\) phần tử/giây và batch cần \(B\) phần tử. Thời gian để gom đủ batch, tính từ phần tử đầu tiên, xấp xỉ:

\[
T_{\text{fill}} \approx \frac{B-1}{\lambda}
\]

Ví dụ, với \(B=50\) và \(\lambda=1000\) phần tử/giây:

\[
T_{\text{fill}} \approx \frac{49}{1000}=49\ \text{ms}
\]

Đây là ước lượng trong điều kiện tốc độ đến ổn định. Khi traffic bursty hoặc phân bố ngẫu nhiên, thời gian gom thực tế dao động. Nếu hệ thống có deadline, hãy đặt maxWait và flush khi đủ size **hoặc** hết thời gian.

### Chọn batch size

Batch lớn thường giảm overhead trên mỗi phần tử, nhưng cũng:

- Tăng thời gian chờ để gom đủ batch;
- Tăng bộ nhớ cho payload và metadata;
- Tăng thời gian xử lý một batch và thời gian giữ transaction/connection;
- Làm retry tốn kém hơn nếu cả batch thất bại;
- Có thể vượt giới hạn request size hoặc transaction của downstream.

Batch nhỏ giảm latency và giảm lượng dữ liệu phải retry, nhưng tăng số lần gọi, overhead scheduling và chi phí giao tiếp. Không có một batch size tối ưu cho mọi tải.

## 3. Prefetch: lấy dữ liệu trước để giảm thời gian nhàn rỗi

Một consumer có thể cần thời gian để xử lý mỗi phần tử. Nếu chỉ yêu cầu phần tử tiếp theo sau khi xử lý xong phần tử hiện tại, nguồn có thể mất thời gian round-trip để cung cấp dữ liệu mới. Prefetch cho phép yêu cầu trước một lượng phần tử để khi consumer sẵn sàng, dữ liệu đã có sẵn.

Ví dụ, subscriber xử lý một phần tử mất 10 ms; nguồn cần 5 ms để trả phần tử tiếp theo. Nếu chỉ yêu cầu từng phần tử sau khi xử lý xong, thời gian chu kỳ có thể gần 15 ms. Nếu yêu cầu trước nhiều phần tử và xử lý không phụ thuộc tuần tự, một phần thời gian chờ có thể được che lấp.

### Prefetch không tự làm tăng năng lực xử lý

Prefetch có thể giảm idle time khi nguồn có độ trễ hoặc khi cần gom batch, nhưng không làm consumer xử lý nhanh hơn. Nếu consumer chỉ xử lý được 1000 phần tử/giây mà nguồn liên tục cung cấp 5000 phần tử/giây, prefetch lớn chỉ làm tăng số phần tử chờ và latency.

### Prefetch và demand trong Reactive Streams

Reactive Streams dùng `Subscription.request(n)` để subscriber báo số phần tử mà nó sẵn sàng nhận thêm. Đây là demand theo **số phần tử**, không phải số byte hoặc số batch, trừ khi ứng dụng tự định nghĩa mỗi phần tử là một batch.

Một subscriber có thể yêu cầu trước 64 phần tử, sau đó bổ sung demand khi đã xử lý một phần số phần tử đó. Nếu xử lý bất đồng bộ, cần quyết định thời điểm bổ sung demand dựa trên số công việc đang thực sự in-flight, tránh nhận thêm quá nhiều khi worker đã đầy.

Ví dụ khái niệm:

```text
prefetch = 64
refillThreshold = 32

onSubscribe:
    request(64)

onNext(item):
    process(item)
    when 32 requested items have been processed:
        request(32)
```

Các thư viện Reactive Streams thường có tham số prefetch riêng trên operator như `flatMap`, `publishOn` hoặc `concatMap`. Ngữ nghĩa và vị trí áp dụng khác nhau theo thư viện; không nên giả định một giá trị prefetch duy nhất giới hạn toàn bộ pipeline.

### Khi nào prefetch hữu ích?

- Nguồn có round-trip latency đáng kể, ví dụ đọc mạng hoặc database.
- Consumer xử lý theo lô và muốn có đủ phần tử để tạo batch.
- Có nhiều công việc độc lập có thể thực hiện đồng thời.
- Nguồn hỗ trợ demand hoặc cursor/page để đọc trước có giới hạn.

Prefetch ít hữu ích hoặc có thể gây hại khi payload rất lớn, consumer chậm, bộ nhớ hạn chế, dữ liệu có state theo thứ tự hoặc upstream không thể bị điều tiết.

## 4. Buffer: giới hạn dữ liệu đang chờ

Buffer là vùng lưu tạm giữa producer và consumer. Nó hấp thụ chênh lệch tốc độ ngắn hạn, cho phép producer và consumer hoạt động độc lập trong một giới hạn. Buffer không thể sửa chênh lệch tốc độ kéo dài.

```mermaid
flowchart LR
    P["Producer<br/>800 items/s"] --> Q["Bounded buffer<br/>capacity = 200"]
    Q --> C["Consumer<br/>500 items/s"]
```

Trong ví dụ, producer nhanh hơn consumer 300 phần tử/giây. Buffer 200 phần tử sẽ đầy sau khoảng:

\[
T_{\text{full}} \approx \frac{200}{800-500}
 = 0.667\ \text{s}
\]

Nếu không giảm tốc producer hoặc tăng năng lực consumer, buffer cuối cùng vẫn đầy. Tăng capacity lên 2000 chỉ kéo dài thời gian trước khi đầy lên khoảng 6,67 giây.

### Bounded và unbounded buffer

| Loại | Đặc điểm | Khi dùng |
| --- | --- | --- |
| Unbounded buffer | Có thể tiếp tục nhận dữ liệu khi consumer chậm | Chỉ phù hợp khi lượng dữ liệu và thời gian chờ có giới hạn bên ngoài; nếu không có thể cạn bộ nhớ |
| Bounded buffer | Có capacity tối đa | Dùng trong pipeline cần kiểm soát bộ nhớ và áp dụng backpressure/overflow policy |
| Sliding/ring buffer | Giữ tối đa N phần tử gần nhất, phần tử cũ có thể bị ghi đè | Telemetry, cửa sổ quan sát, dữ liệu latest-value khi chấp nhận mất phần tử cũ |
| Disk-backed buffer | Ghi phần tử chờ ra đĩa | Hấp thụ burst lớn hơn RAM, chấp nhận độ trễ và chi phí I/O |

Với dữ liệu giao dịch hoặc sự kiện không được phép mất, ring buffer ghi đè thường không phù hợp nếu không có cơ chế lưu bền khác. Chính sách overflow phải phù hợp với ý nghĩa dữ liệu.

### Đơn vị capacity

Capacity có thể được đo bằng:

- Số phần tử;
- Số batch;
- Tổng byte payload;
- Số tác vụ đang chờ;
- Số request hoặc connection đang in-flight.

Giới hạn theo số phần tử dễ cấu hình nhưng có thể không bảo vệ được bộ nhớ khi payload có kích thước biến động. Ví dụ, 1000 thông điệp 1 KB khác rất xa 1000 thông điệp 5 MB. Với payload lớn hoặc không đồng đều, nên có giới hạn byte hoặc giới hạn cả số phần tử lẫn byte.

## 5. Ước lượng kích thước buffer

Một cách đơn giản là ước lượng lượng dữ liệu tích lũy trong thời gian consumer không theo kịp producer. Gọi:

- \(\lambda_{\text{in}}\): tốc độ phần tử đi vào;
- \(\lambda_{\text{out}}\): tốc độ phần tử đi ra;
- \(\Delta t\): thời gian burst hoặc thời gian dự kiến consumer bị chậm.

Nếu tốc độ đầu vào lớn hơn đầu ra trong khoảng đó, lượng buffer tăng thêm xấp xỉ:

\[
\Delta Q \approx
\max(0,\lambda_{\text{in}}-\lambda_{\text{out}})\times\Delta t
\]

Ví dụ, producer đạt 1200 phần tử/giây, consumer xử lý 900 phần tử/giây và burst kéo dài 2 giây:

\[
\Delta Q \approx (1200-900)\times2=600\ \text{items}
\]

Buffer cần thêm ít nhất 600 vị trí để hấp thụ burst theo mô hình này, chưa tính queue đã có sẵn, độ dao động và khoảng dự phòng an toàn. Đây là capacity hấp thụ burst, **không phải** bằng chứng rằng pipeline có thể duy trì 1200 phần tử/giây lâu dài.

### Mô hình hàng đợi theo thời gian

Nếu tốc độ thay đổi theo thời gian, có thể mô tả số phần tử chờ:

\[
Q(t)=Q(0)+\int_0^t
(\lambda_{\text{in}}(u)-\lambda_{\text{out}}(u))\,du
\]

Trong thực tế, queue không thể âm và có giới hạn capacity. Khi đạt giới hạn, hệ thống phải chặn, giảm demand, từ chối, drop hoặc spill ra storage theo chính sách. Nếu trung bình dài hạn \(\lambda_{\text{in}}>\mu_{\text{out}}\), mọi buffer hữu hạn cuối cùng đều đầy.

### Chuyển capacity sang bộ nhớ

Ước lượng bộ nhớ thô:

\[
M \approx N \times S_{\text{avg}} \times H
\]

Trong đó:

- \(N\) là số phần tử tối đa trong buffer;
- \(S_{\text{avg}}\) là kích thước payload trung bình;
- \(H\) là hệ số overhead cho object header, tham chiếu, metadata, queue node và cấu trúc runtime.

Ví dụ, 2000 phần tử, payload trung bình 4 KB và overhead giả định 1,5 lần:

\[
M \approx 2000\times4\ \text{KB}\times1.5
 = 12\ \text{MB}
\]

Đây chỉ là ước lượng sơ bộ. Object Java có thể giữ thêm chuỗi, mảng, buffer native và object được tham chiếu; payload có thể có phân bố kích thước lệch. Khi capacity quan trọng, hãy đo heap/native memory thực tế dưới tải đại diện và dành headroom cho các queue khác.

### Tổng bộ nhớ của nhiều stage

Không chỉ một buffer tồn tại trong pipeline. Nếu có nhiều queue:

\[
M_{\text{total}} \approx
\sum_{i=1}^{k} N_i \times S_i \times H_i
\]

Một queue 5000 phần tử ở stage đọc và queue 5000 phần tử ở stage ghi có thể cùng tồn tại. Ngoài ra còn có batch đang được worker xử lý, request in-flight, retry queue và state theo khóa. Hãy tính ngân sách toàn pipeline, không chỉ capacity của một queue.

## 6. Queueing latency và định luật Little

Trong hệ thống ổn định, định luật Little mô tả quan hệ giữa số phần tử trung bình trong hệ thống, throughput và thời gian trung bình một phần tử ở lại:

\[
L=\lambda W
\]

Trong đó:

- \(L\) là số phần tử trung bình đang ở trong hệ thống (đang chờ và/hoặc đang xử lý, tùy ranh giới đo);
- \(\lambda\) là throughput trung bình qua ranh giới đó;
- \(W\) là thời gian trung bình một phần tử ở trong hệ thống.

Nếu throughput là 500 phần tử/giây và trung bình có 1000 phần tử đang ở trong queue + worker, thời gian lưu trung bình là:

\[
W=\frac{L}{\lambda}=\frac{1000}{500}=2\ \text{s}
\]

Điều này cho thấy tăng buffer có thể làm hệ thống chịu được burst, nhưng nếu phần tử nằm chờ lâu thì latency cũng tăng. Buffer lớn không tự động làm hệ thống nhanh hơn; nó có thể chỉ cho phép nhiều công việc tồn tại cùng lúc.

Định luật Little áp dụng cho hệ thống ổn định với ranh giới đo nhất quán. Không dùng throughput tức thời trong giai đoạn queue tăng vô hạn để suy ra latency ổn định.

## 7. Kết hợp batch size, prefetch và buffer capacity

Ba tham số cần được chọn cùng nhau:

| Tham số | Quá nhỏ | Quá lớn |
| --- | --- | --- |
| Batch size | Nhiều lần gọi, overhead cao, batch khó tận dụng tối ưu downstream | Chờ lâu để đầy, tăng latency/bộ nhớ, retry tốn kém |
| Prefetch | Worker có thể thiếu dữ liệu, chờ nguồn | Quá nhiều phần tử in-flight, tăng memory và queueing latency |
| Buffer capacity | Dễ đầy khi burst ngắn, producer bị chặn thường xuyên | Che giấu bottleneck, tăng latency và nguy cơ cạn bộ nhớ |

### Một ví dụ phối hợp

Giả sử:

- Consumer xử lý được 1000 phần tử/giây;
- Nguồn có round-trip latency khoảng 20 ms;
- Batch size mục tiêu là 50 phần tử;
- Payload trung bình 2 KB;
- Hệ thống muốn chịu burst 200 phần tử trong khoảng 0,5 giây.

Một cấu hình ban đầu có thể thử:

- Prefetch khoảng 100 phần tử để có đủ dữ liệu trong lúc consumer xử lý batch;
- Batch size tối đa 50, kèm maxWait để không chờ đủ batch khi tải thấp;
- Buffer hữu hạn khoảng 200–300 phần tử tùy lượng dữ liệu đã in-flight và headroom bộ nhớ;
- Giới hạn số batch đang xử lý song song;
- Khi buffer gần đầy, giảm demand hoặc chặn producer.

Đây chỉ là **điểm khởi đầu để đo**, không phải cấu hình tối ưu. Nếu mỗi phần tử 2 KB, 300 phần tử tương đương khoảng 600 KB payload trước overhead; nếu payload tăng lên 200 KB, cùng capacity sẽ tiêu tốn khoảng 60 MB payload. Cần tính lại theo phân bố kích thước thực tế.

### Không cộng capacity một cách mù quáng

Nếu prefetch 100 phần tử, queue đầu vào capacity 300, batch đang giữ 50 phần tử và có 4 worker mỗi worker đang xử lý một batch 50, tổng số phần tử có thể nằm trong hệ thống đã lớn hơn 300. Các con số này thuộc những vùng lưu trữ khác nhau; muốn giới hạn memory toàn cục phải cộng cả:

- Prefetched/in-flight upstream elements;
- Queue đang chờ batcher;
- Batch hiện tại đang được gom;
- Batch đã gửi và đang chờ worker;
- Payload đang được xử lý hoặc retry.

## 8. Backpressure và chính sách khi buffer đầy

Khi buffer đạt capacity, producer cần nhận một phản ứng rõ ràng. Các chính sách phổ biến:

| Chính sách | Hành vi | Phù hợp khi |
| --- | --- | --- |
| Block / wait | Producer chờ đến khi có chỗ | Có thể điều tiết producer và chấp nhận tăng latency |
| Propagate demand | Giảm request lên upstream | Pipeline hỗ trợ backpressure end-to-end |
| Reject | Từ chối phần tử mới | Caller có thể retry hoặc xử lý overload |
| Drop newest | Bỏ phần tử mới đến | Dữ liệu mới ít quan trọng hơn hoặc có thể tái tạo |
| Drop oldest | Bỏ phần tử cũ nhất | Chỉ cần trạng thái mới nhất, chấp nhận mất lịch sử |
| Spill to disk | Ghi phần tử chờ ra storage | Cần hấp thụ burst lớn và chấp nhận I/O/latency |
| Fail stream | Kết thúc bằng lỗi | Quá tải là điều kiện không thể phục hồi theo hợp đồng |

Không có chính sách nào đúng cho mọi loại dữ liệu. Với giao dịch tài chính, drop thường không chấp nhận được. Với telemetry latest-value, drop-oldest có thể hợp lý. Với event log, có thể cần durable queue hoặc từ chối upstream để bảo toàn dữ liệu.

### Backpressure phải xuyên qua các lớp

Nếu source bị giới hạn demand nhưng một operator ở giữa lại đẩy toàn bộ phần tử vào một unbounded queue, hệ thống vẫn có thể cạn bộ nhớ. Tương tự, giới hạn số worker không có nghĩa số task đang chờ đã được giới hạn.

Hãy xác định điểm nào là:

- Admission control: có nhận yêu cầu mới hay không;
- Prefetch: yêu cầu trước bao nhiêu phần tử từ upstream;
- Buffer: giữ được tối đa bao nhiêu phần tử đang chờ;
- Concurrency: có bao nhiêu tác vụ được xử lý đồng thời;
- Batch: mỗi lần xử lý bao nhiêu phần tử;
- Overflow policy: hành vi khi capacity bị chạm.

Các giới hạn này cần phối hợp để tạo một ngân sách tài nguyên rõ ràng.

## 9. Ví dụ Java 17: bounded queue và xử lý theo batch

Ví dụ sau dùng `ArrayBlockingQueue` để giới hạn số phần tử đang chờ. Producer chỉ thêm phần tử khi có chỗ trong queue; consumer lấy một phần tử đầu tiên rồi gom thêm các phần tử có sẵn, tối đa theo batch size.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public class BoundedBatchDemo {
    record Event(long id, byte[] payload) {}

    private static final int BUFFER_CAPACITY = 200;
    private static final int MAX_BATCH_SIZE = 50;

    static void processBatch(List<Event> batch) {
        // Thay bằng một lần ghi batch vào database hoặc sink.
        System.out.println("Processing batch size = " + batch.size());
    }

    public static void main(String[] args) throws InterruptedException {
        ArrayBlockingQueue<Event> queue =
            new ArrayBlockingQueue<>(BUFFER_CAPACITY);
        AtomicBoolean producerDone = new AtomicBoolean(false);
        ExecutorService workers = Executors.newFixedThreadPool(2);

        try {
            Future<?> producer = workers.submit(() -> {
                try {
                    for (long id = 1; id <= 500; id++) {
                        // put blocks when the bounded queue is full.
                        queue.put(new Event(id, new byte[1024]));
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                } finally {
                    producerDone.set(true);
                }
            });

            Future<?> consumer = workers.submit(() -> {
                try {
                    while (!producerDone.get() || !queue.isEmpty()) {
                        Event first = queue.poll(100, TimeUnit.MILLISECONDS);
                        if (first == null) {
                            continue;
                        }

                        List<Event> batch = new ArrayList<>(MAX_BATCH_SIZE);
                        batch.add(first);
                        queue.drainTo(batch, MAX_BATCH_SIZE - 1);
                        processBatch(batch);
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            });

            try {
                producer.get();
                consumer.get();
            } catch (java.util.concurrent.ExecutionException e) {
                throw new IllegalStateException("Pipeline failed", e.getCause());
            }
        } finally {
            workers.shutdownNow();
        }
    }
}
```

Trong ví dụ:

1. `ArrayBlockingQueue` giới hạn buffer ở 200 phần tử.
2. Producer và consumer chạy đồng thời trên hai task riêng; `put` chặn producer khi queue đầy, tạo backpressure ở điểm nhận.
3. `drainTo` lấy các phần tử đang có sẵn, tối đa để batch đạt 50 phần tử.
4. Batch có thể nhỏ hơn 50 nếu queue chưa có đủ phần tử; đây là size-based opportunistic batching.

Ví dụ dùng cờ `producerDone` để consumer biết khi nào producer đã kết thúc và queue đã được drain hết. Trong hệ thống thực, cần bổ sung chính sách hủy, xử lý lỗi và đóng nguồn phù hợp; ví dụ tập trung vào cơ chế bounded queue và gom các phần tử đang sẵn có. Nếu cần flush theo maxWait để gom thêm phần tử, consumer có thể lấy phần tử đầu bằng poll(timeout), sau đó tiếp tục poll(remainingTime) cho đến khi đủ batch hoặc hết deadline.

**Lưu ý:** queue giới hạn số phần tử, không giới hạn tổng byte. Nếu payload có kích thước biến động, cần thêm byte budget hoặc giới hạn kích thước từng phần tử.

## 10. Ví dụ Reactive Streams: prefetch và bổ sung demand

Đoạn subscriber dưới đây minh họa cách yêu cầu trước một cửa sổ phần tử và bổ sung demand sau mỗi nhóm đã xử lý. Để giữ giới hạn công việc in-flight, ví dụ xử lý đồng bộ trong onNext; nếu xử lý bất đồng bộ, chỉ nên bổ sung demand khi công việc tương ứng đã hoàn thành hoặc đã có chỗ trong ngân sách in-flight.

```java
import java.util.concurrent.Flow;

public class PrefetchSubscriber implements Flow.Subscriber<String> {
    private static final int PREFETCH = 64;
    private static final int REFILL = 32;

    private Flow.Subscription subscription;
    private int processedSinceRefill;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(PREFETCH);
    }

    @Override
    public void onNext(String item) {
        process(item);
        processedSinceRefill++;

        if (processedSinceRefill == REFILL) {
            processedSinceRefill = 0;
            subscription.request(REFILL);
        }
    }

    private void process(String item) {
        // Xử lý đồng bộ để ví dụ có giới hạn công việc rõ ràng.
    }

    @Override
    public void onError(Throwable error) {
        System.err.println("Stream failed: " + error);
    }

    @Override
    public void onComplete() {
        System.out.println("Stream completed");
    }
}
```

Subscriber yêu cầu ban đầu 64 phần tử. Sau khi xử lý 32 phần tử, nó yêu cầu thêm 32, nhờ đó duy trì một lượng demand dự trữ. Đây là ví dụ về **demand window**, không phải cam kết rằng mọi thư viện sẽ giữ đúng 64 phần tử trong một buffer vật lý duy nhất.

Trong pipeline bất đồng bộ, không nên gọi request(REFILL) chỉ vì phần tử đã đến onNext nếu phần tử đó vẫn đang chờ xử lý. Làm như vậy có thể khiến số công việc in-flight tăng không giới hạn. Hãy gắn demand với số slot xử lý còn trống hoặc hoàn tất công việc, đồng thời giới hạn số inner task.

## 11. Batch failure, retry và tính đúng đắn

Gom lô làm thay đổi đơn vị retry. Nếu một batch gồm 100 bản ghi và lần ghi thất bại, hệ thống cần biết:

- Toàn bộ batch thất bại hay một phần đã được ghi?
- Sink có transaction nguyên tử cho batch hay không?
- Có thể retry toàn bộ batch mà không ghi trùng không?
- Làm thế nào xác định bản ghi lỗi (poison record)?
- Có cần tách batch để cô lập phần tử lỗi?

Với sink hỗ trợ transaction, có thể commit toàn batch hoặc rollback theo hợp đồng. Với sink không nguyên tử, một phần batch có thể đã thành công trước khi lỗi xảy ra. Khi retry, cần idempotency key hoặc upsert theo event ID để tránh side effect lặp.

### Batch poison và chiến lược cô lập

Nếu một phần tử sai schema khiến cả batch thất bại, retry nguyên batch nhiều lần không giải quyết được vấn đề. Một số chiến lược:

- Validate trước khi đưa vào batch;
- Ghi phần tử lỗi sang dead-letter stream;
- Chia đôi batch để tìm phần tử gây lỗi (khi sink và nghiệp vụ cho phép);
- Dùng batch nhỏ hơn cho loại dữ liệu rủi ro;
- Lưu trạng thái từng phần tử nếu sink chỉ hỗ trợ kết quả partial.

Không nên tự động bỏ cả batch chỉ vì một phần tử lỗi nếu hợp đồng yêu cầu bảo toàn các phần tử còn lại.

### Thứ tự khi batch được xử lý song song

Nếu nhiều batch được gửi đồng thời, batch sau có thể hoàn tất trước batch trước. Khi downstream yêu cầu thứ tự theo key hoặc sequence, cần:

- Partition batch theo khóa;
- Chỉ cho một batch đang in-flight trên cùng key nếu cần tuần tự;
- Gắn sequence/version và kiểm tra ở sink;
- Reorder kết quả nếu chỉ yêu cầu thứ tự phát, không yêu cầu side effect đã commit theo thứ tự.

Batching và prefetch không tự bảo đảm ordering.

## 12. Theo dõi và điều chỉnh tham số

Đừng chỉ đo throughput tổng. Hãy quan sát từng lớp:

| Chỉ số | Điều nó cho biết |
| --- | --- |
| Batch size trung bình / p95 | Batch thực tế có đạt kích thước mục tiêu không |
| Batch fill ratio | Tỷ lệ batch flush do đủ size so với flush do timeout |
| Batch wait time | Phần tử phải chờ bao lâu để batch được gửi |
| Prefetch / in-flight count | Số phần tử đã yêu cầu hoặc đang xử lý |
| Buffer occupancy | Queue đang dùng bao nhiêu phần trăm capacity |
| Queue wait time / oldest age | Dữ liệu nằm chờ lâu đến mức nào |
| Producer/consumer rate | Chênh lệch tốc độ có kéo dài không |
| Backpressure duration | Upstream bị điều tiết trong bao lâu |
| Rejection/drop/spill count | Chính sách overflow xảy ra thường xuyên không |
| Retry và partial failure | Batch có ổn định và an toàn khi phục hồi không |

Điều chỉnh theo thứ tự:

1. Đo throughput, latency p95/p99, queue occupancy và payload size dưới tải đại diện.
2. Xác định bottleneck thật sự: producer, batcher, worker, network hay sink.
3. Thử một batch size nhỏ, sau đó tăng dần và quan sát throughput cùng latency.
4. Đặt maxWait để kiểm soát latency khi tải thấp.
5. Chọn prefetch đủ che round-trip latency nhưng không làm tăng in-flight quá mức.
6. Đặt buffer capacity theo burst cần hấp thụ và ngân sách bộ nhớ toàn pipeline.
7. Kiểm tra overflow, retry, ordering và hành vi khi downstream chậm hoặc ngừng hoạt động.

Nếu throughput không tăng nhưng buffer và latency tăng, việc tăng prefetch/buffer có thể chỉ đang tích lũy công việc. Hãy tìm và xử lý bottleneck thay vì tiếp tục tăng capacity.

## 13. Lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Nhầm batch size với buffer capacity | Không kiểm soát được số phần tử chờ | Cấu hình riêng batch, prefetch và buffer |
| Chỉ flush khi đủ batch | Tải thấp làm phần tử chờ quá lâu | Thêm maxWait hoặc time window |
| Prefetch quá lớn | Nhiều phần tử in-flight, latency và memory tăng | Gắn prefetch với năng lực xử lý và byte budget |
| Dùng unbounded queue để tránh producer bị chặn | Heap tăng đến cạn bộ nhớ | Bounded queue và overflow/backpressure policy |
| Chỉ giới hạn số thread | Queue task vẫn có thể không giới hạn | Giới hạn admission và công việc đang chờ |
| Buffer theo số phần tử nhưng payload rất lớn | Memory vượt dự kiến | Giới hạn byte và kích thước payload |
| Tăng buffer để xử lý chênh lệch tốc độ kéo dài | Chỉ trì hoãn lúc queue đầy | Điều tiết đầu vào hoặc tăng năng lực consumer |
| Retry toàn bộ batch không idempotent | Ghi trùng side effect | Transaction, idempotency key và lưu kết quả partial |
| Nhiều batch cùng key chạy song song | Cập nhật sai thứ tự | Partition theo key hoặc tuần tự hóa theo key |
| Không đo queue age và batch wait | Throughput có vẻ tốt nhưng latency tăng | Theo dõi cả throughput lẫn thời gian chờ |

## 14. Bài tập tự kiểm tra

**Câu 1.** Batch size là 40, buffer capacity là 200. Hai con số này mô tả điều gì?

*Đáp án:* Một lần xử lý gom tối đa 40 phần tử; queue có thể giữ tối đa 200 phần tử đang chờ. Chúng là hai giới hạn khác nhau.

**Câu 2.** Producer tạo 1500 phần tử/s, consumer xử lý 1000 phần tử/s. Nếu burst kéo dài 3 giây, buffer cần hấp thụ thêm xấp xỉ bao nhiêu phần tử?

*Đáp án:* \((1500-1000)\times3=1500\) phần tử, chưa tính queue ban đầu và headroom. Nếu chênh lệch kéo dài vô hạn, mọi buffer hữu hạn cuối cùng đều đầy.

**Câu 3.** Một batch 100 phần tử chỉ flush khi đủ 100. Nguồn phát 2 phần tử/s. Thời gian gom đủ batch từ phần tử đầu tiên xấp xỉ bao lâu?

*Đáp án:* \((100-1)/2=49,5\) giây theo mô hình tốc độ đến đều. Nên cân nhắc maxWait để giảm latency.

**Câu 4.** Subscriber yêu cầu trước 500 phần tử nhưng consumer chỉ xử lý được 50 phần tử/s. Prefetch lớn có giải quyết bottleneck không?

*Đáp án:* Không. Nó có thể che một phần round-trip latency nhưng làm tăng lượng dữ liệu in-flight và thời gian chờ. Năng lực xử lý vẫn là 50 phần tử/s.

**Câu 5.** Queue chứa tối đa 1000 phần tử, payload trung bình 20 KB. Chỉ tính payload, cần khoảng bao nhiêu bộ nhớ?

*Đáp án:* Khoảng \(1000\times20\ \text{KB}=20\ \text{MB}\), chưa tính object/queue overhead và payload thực tế có thể lớn hơn trung bình.

**Câu 6.** Một batch ghi thất bại sau khi sink đã ghi thành công một phần. Có nên retry toàn bộ mà không có idempotency không?

*Đáp án:* Không. Có nguy cơ ghi trùng. Cần transaction nguyên tử, idempotency key, upsert hoặc cơ chế lưu/đối soát kết quả từng phần tử.

## Ghi nhớ

**Batching** quyết định số phần tử xử lý trong một lần; **prefetch** quyết định lượng dữ liệu yêu cầu/lấy trước; **buffer capacity** giới hạn lượng dữ liệu đang chờ. Batch lớn có thể giảm overhead nhưng tăng thời gian gom và chi phí retry. Prefetch có thể che round-trip latency nhưng không tăng năng lực consumer. Buffer hấp thụ burst ngắn hạn nhưng không giải quyết chênh lệch tốc độ kéo dài.

Hãy chọn ba tham số cùng nhau dựa trên throughput, latency, kích thước payload và ngân sách bộ nhớ toàn pipeline. Dùng bounded queue, demand/concurrency có giới hạn, maxWait và overflow policy rõ ràng; theo dõi queue age, batch fill, in-flight và backpressure. Một pipeline điều tiết tốt giữ được dữ liệu trong giới hạn tài nguyên mà vẫn đáp ứng hợp đồng xử lý và thời gian của hệ thống.
