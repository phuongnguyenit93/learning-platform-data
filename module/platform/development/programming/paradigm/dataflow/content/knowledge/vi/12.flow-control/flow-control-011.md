# Truyền điều tiết qua ranh giới bất đồng bộ hoặc mạng

Trong một pipeline dataflow chạy trong cùng tiến trình, một node có thể truyền tín hiệu backpressure trực tiếp tới node upstream. Ví dụ, subscriber yêu cầu thêm phần tử khi đã xử lý xong phần trước; hoặc producer chờ khi bounded queue đầy. Nhưng khi hai node được nối qua **hàng đợi bất đồng bộ, message broker, RPC hoặc mạng**, tín hiệu điều tiết không còn là một lời gọi hàm trực tiếp.

Một ranh giới bất đồng bộ có thể tiếp tục nhận dữ liệu sau khi producer ban đầu đã trả về. Một ranh giới mạng còn có độ trễ, mất kết nối, retry và buffer ở nhiều tầng. Vì vậy, muốn backpressure lan truyền xuyên suốt, hai phía cần một **giao thức điều tiết**: phía nhận công bố khả năng tiếp nhận; phía gửi chỉ chuyển dữ liệu trong giới hạn được cấp; quyền tiếp nhận được bổ sung khi dữ liệu đã được tiêu thụ hoặc xử lý theo hợp đồng.

Bài học thuộc chương **Điều tiết luồng** của module `DATAFLOW_PROGRAMMING`. Nội dung tập trung vào cách truyền demand/capacity qua ranh giới bất đồng bộ và mạng, phân biệt backpressure ứng dụng với flow control của TCP, và thiết kế giới hạn phần tử, byte, request đang in-flight cùng vòng đời ACK/cancellation.

## 1. Vì sao ranh giới bất đồng bộ làm backpressure khó hơn?

Xét pipeline gồm ba giai đoạn: nhận sự kiện, xử lý và ghi dữ liệu. Khi tất cả chạy trong cùng một luồng điều khiển, consumer có thể chặn producer hoặc chỉ yêu cầu thêm dữ liệu sau khi hoàn tất. Nhưng khi thêm một queue bất đồng bộ, producer có thể đẩy dữ liệu vào queue rồi tiếp tục chạy:

```mermaid
flowchart LR
    P["Producer"] --> Q["Async queue"]
    Q --> C["Consumer"]
    C --> D["Database"]
    D -.->|"Capacity / demand"| C
    C -.->|"Backpressure cần truyền tiếp"| Q
    Q -.->|"Điều tiết upstream"| P
```

Nếu queue không giới hạn, tín hiệu từ consumer có thể dừng ở queue. Consumer chậm nhưng producer vẫn đẩy thêm; queue trở thành nơi giữ backlog. Độ trễ và bộ nhớ tăng dù mỗi node riêng lẻ có vẻ hoạt động bình thường.

Một ranh giới mạng thường có nhiều buffer:

- Queue trong ứng dụng gửi.
- Buffer của serializer và client RPC.
- Buffer socket ở kernel của máy gửi.
- Buffer mạng và thiết bị trung gian.
- Buffer socket ở kernel máy nhận.
- Queue trong ứng dụng nhận.
- Queue của executor và state của consumer.

**Chặn một lần ghi socket không có nghĩa toàn bộ pipeline đã bị điều tiết.** Dữ liệu có thể đã được chấp nhận vào buffer ở tầng trước đó. Muốn bảo vệ bộ nhớ và downstream, cần giới hạn tổng dữ liệu chưa được xử lý ở cấp ứng dụng.

## 2. Ba khái niệm phải phân biệt

| Khái niệm | Điều được điều tiết | Phạm vi |
|---|---|---|
| **Backpressure ứng dụng** | Số phần tử/byte mà downstream sẵn sàng nhận và xử lý | Giữa các operator hoặc dịch vụ trong pipeline |
| **TCP flow control** | Số byte mà TCP receiver có thể nhận vào receive buffer | Một kết nối TCP giữa hai endpoint |
| **TCP congestion control** | Tốc độ gửi phù hợp tình trạng tắc nghẽn mạng | Đường truyền mạng, dựa trên tín hiệu congestion |

TCP flow control bảo vệ receive buffer của peer và TCP congestion control giảm tải khi mạng tắc nghẽn. Chúng **không biết** một message là thanh toán, một batch chứa bao nhiêu record, hay database phía sau còn bao nhiêu capacity.

Ví dụ, máy nhận vẫn có thể đọc byte rất nhanh từ socket và đưa message vào một queue ứng dụng không giới hạn. TCP thấy ứng dụng đã đọc dữ liệu nên có thể tiếp tục cho phép gửi; trong khi database phía sau đang quá tải. Backpressure ứng dụng phải truyền capacity từ database/consumer trở lại producer qua giao thức riêng.

Tương tự, việc `write()` trên socket trả về thành công thường chỉ cho biết dữ liệu đã được chấp nhận ở một tầng buffer cục bộ. Nó **không chứng minh** peer đã nhận, giải mã hoặc commit nghiệp vụ.

## 3. Demand và credit: cách biểu diễn khả năng tiếp nhận từ xa

Một giao thức đơn giản có thể dùng **credit** (quyền gửi). Consumer cấp một số credit ban đầu; producer phải tiêu thụ credit khi gửi dữ liệu. Khi consumer hoàn tất xử lý, nó cấp lại credit.

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    participant W as Worker / Sink
    R->>S: CREDIT(3)
    S->>R: DATA(seq=1)
    S->>R: DATA(seq=2)
    S->>R: DATA(seq=3)
    Note over S: Hết credit, tạm dừng gửi
    R->>W: Giao dữ liệu
    W-->>R: Xử lý xong seq=1
    R->>S: CREDIT(1)
    S->>R: DATA(seq=4)
```

Credit là một dạng demand được truyền qua giao thức. Có thể cấp credit theo:

- **Số phần tử:** tối đa N message/record chưa được xác nhận.
- **Số byte:** tối đa B byte chưa được giải phóng.
- **Số request:** tối đa K request đang thực hiện.
- **Số batch:** tối đa M batch, nếu kích thước batch cũng có giới hạn.

Nếu message có kích thước biến động, chỉ giới hạn số message có thể không đủ. Ví dụ, 100 message nhỏ có thể chiếm 100 KiB, nhưng 100 message lớn có thể chiếm 500 MiB. Hệ thống thường cần cả **max in-flight messages** và **max in-flight bytes**.

### 3.1. Khi nào trả lại credit?

Điều này phụ thuộc vào hợp đồng. Có ít nhất ba mốc khác nhau:

1. **Đã nhận vào buffer:** receiver đã đọc frame và giữ nó trong queue.
2. **Đã giao cho worker:** task đã được lấy khỏi queue nhưng có thể vẫn đang chạy.
3. **Đã xử lý/commit:** hiệu ứng được yêu cầu đã hoàn tất theo hợp đồng.

Nếu trả credit ngay khi đọc socket, receiver có thể tiếp tục nhận dù queue phía sau đã đầy. Nếu mục tiêu là giới hạn số công việc chưa xử lý, chỉ nên trả credit khi worker giải phóng capacity tương ứng.

Với một pipeline có nhiều queue, có thể có credit riêng cho từng tầng: network receiver cấp credit theo buffer nhận; worker cấp credit theo số task; sink cấp credit theo số request đang ghi. Các giới hạn cần phối hợp để không tạo một queue không giới hạn ở giữa.

## 4. Mô hình credit theo số phần tử và theo byte

Một cửa sổ credit có thể theo dõi hai ngân sách độc lập:

```text
availableMessages = messageWindow - inFlightMessages
availableBytes    = byteWindow - inFlightBytes

Send message only when:
  availableMessages >= 1
  AND availableBytes >= encodedMessageSize
```

Khi gửi một message có kích thước S byte:

- Trừ 1 khỏi số message credit.
- Trừ S khỏi byte credit.
- Tăng số message và byte đang in-flight.

Khi nhận xác nhận giải phóng tài nguyên:

- Giảm in-flight theo message/byte đã được xác nhận.
- Cấp lại lượng credit tương ứng.

**Không cấp byte credit theo kích thước ước lượng sai.** Nếu sender và receiver dùng hai cách tính khác nhau (payload bytes so với frame bytes, có/không header), cửa sổ có thể vượt ngân sách. Hợp đồng phải xác định đơn vị byte: payload đã encode, toàn bộ frame hay kích thước được tính tại một tầng cụ thể.

Cần kiểm tra overflow, credit âm, credit vượt giới hạn và message lớn hơn toàn bộ byte window. Nếu một message lớn hơn byte window, giao thức phải từ chối, chia nhỏ hoặc có cơ chế dành riêng; nếu chỉ chờ thêm credit thì nó sẽ chờ mãi.

## 5. Truyền demand qua Reactive Streams

Trong Java Reactive Streams, `Flow.Subscription.request(n)` cấp quyền cho publisher phát tối đa n phần tử. Nếu publisher và subscriber ở cùng JVM, demand có thể truyền qua lời gọi interface. Nếu chúng nằm ở hai máy, adapter cần chuyển demand thành thông điệp giao thức, ví dụ `CREDIT(n)`.

```mermaid
flowchart LR
    S["Flow.Subscriber"] -->|"request(n)"| A["Network adapter"]
    A -->|"CREDIT(n)"| P["Remote publisher"]
    P -->|"DATA messages"| A
    A -->|"onNext(item)"| S
```

Một adapter đúng cần duy trì quan hệ giữa:

- Demand được subscriber cấp.
- Credit đã gửi qua mạng.
- Message đang trên đường truyền.
- Message đã nhận nhưng đang chờ xử lý.
- Demand còn lại sau khi downstream tiêu thụ.

Nếu adapter nhận 10 message rồi đưa vào queue, nó không được tiếp tục yêu cầu remote publisher vô hạn chỉ vì callback `onNext` đã trả về. Callback trả về có thể chỉ có nghĩa “đã enqueue”, không phải “đã xử lý xong”. Cần quyết định rõ đơn vị tiêu thụ của demand là **đã nhận** hay **đã xử lý**.

### request(n) không phải ACK nghiệp vụ

`request(n)` là tín hiệu demand trong giao thức Reactive Streams. Nó không tự xác nhận rằng một record đã được ghi database hoặc transaction đã commit. Nếu cần bảo đảm xử lý trước khi cấp thêm capacity, adapter phải gắn việc trả credit với completion của công việc downstream, không chỉ với lời gọi `onNext`.

## 6. Broker: pull, prefetch, acknowledgement và consumer lag

Nhiều message broker cung cấp API consumer pull hoặc fetch theo batch. Consumer có thể kiểm soát số message lấy mỗi lần, nhưng sau khi fetch, message có thể nằm trong bộ nhớ consumer và chờ xử lý.

Các tham số thường cần quản lý:

- **Fetch/batch size:** số message hoặc byte lấy trong một lượt.
- **Prefetch:** số message broker được phép gửi trước khi consumer xác nhận.
- **In-flight/unacked limit:** số message đã giao nhưng chưa ACK.
- **Consumer concurrency:** số message được xử lý đồng thời.
- **Offset/commit:** vị trí đã xử lý được ghi nhận để tiếp tục sau restart.
- **Consumer lag:** khoảng cách giữa dữ liệu đã có và dữ liệu consumer đã xử lý/commit.

Nếu consumer ACK trước khi ghi database, crash sau ACK có thể làm mất hiệu ứng nghiệp vụ vì broker sẽ không phát lại message. Nếu commit database xong nhưng ACK bị mất, broker có thể phát lại và consumer phải xử lý trùng an toàn bằng idempotency.

**ACK phải có ngữ nghĩa rõ ràng.** Nó có thể có nghĩa “đã nhận”, “đã enqueue”, “đã xử lý”, hoặc “đã commit”. Không nên dùng một từ ACK chung mà không định nghĩa mốc hoàn tất.

Với broker có consumer pull, việc dừng fetch có thể là cách giảm nguồn vào. Với broker push hoặc prefetch lớn, cần giới hạn unacked/in-flight để không đẩy quá nhiều dữ liệu vào consumer.

## 7. Credit theo từng stream, partition và tenant

Một kết nối có thể mang nhiều stream logic. Nếu chỉ dùng một credit window chung, stream lớn có thể chiếm toàn bộ capacity. Cần cân nhắc phân bổ credit:

| Phạm vi credit | Lợi ích | Rủi ro |
|---|---|---|
| **Toàn kết nối** | Đơn giản, giới hạn tổng in-flight | Một stream có thể chiếm hết window |
| **Theo stream** | Cô lập từng luồng logic | Cần quản lý nhiều window |
| **Theo partition/key** | Phù hợp ordering và state ownership | Cardinality partition cao |
| **Theo tenant** | Công bằng giữa khách hàng | Cần quota và cơ chế chia sẻ capacity |
| **Theo loại message** | Ưu tiên dữ liệu quan trọng | Cần chính sách ưu tiên và chống starvation |

Có thể kết hợp một global byte cap với quota theo stream. Tổng credit con không được vượt global capacity. Khi một stream không dùng hết quota, phần capacity còn dư có thể được chia sẻ theo chính sách đã định nghĩa.

Với fan-in nhiều nguồn, nên cân nhắc fairness: một nguồn phát nhanh không được chiếm toàn bộ buffer khiến nguồn khác không thể gửi. Round-robin, weighted fair scheduling hoặc per-source credit là các lựa chọn.

## 8. Điều gì xảy ra khi network chậm hoặc bị ngắt?

Khi kết nối chậm, message có thể nằm trong socket buffer, retransmission queue hoặc ứng dụng. Khi kết nối mất, sender không biết chắc message cuối cùng đã tới receiver hay chưa.

Giao thức cần xác định:

1. **Timeout:** bao lâu không có ACK/credit thì xem kết nối hoặc stream bị đình trệ?
2. **Reconnect:** kết nối mới tiếp tục từ sequence/offset nào?
3. **Credit reset:** credit cũ còn hiệu lực không, hay phải thương lượng lại?
4. **In-flight recovery:** message đang chờ ACK sẽ được gửi lại, truy vấn trạng thái hay loại bỏ?
5. **Ordering:** message retry có thể đến sau message mới không?
6. **Idempotency:** nếu receiver đã commit nhưng ACK mất, retry có gây side effect lặp không?

Nên dùng stream/session ID và sequence number để phân biệt các phiên. Credit gắn với một session cũ không được cộng lại tùy tiện vào session mới; nếu không, sender có thể gửi vượt giới hạn do tính credit hai lần.

Một giao thức cần tránh **credit leak** (credit không được trả lại sau lỗi) và **credit inflation** (credit được cấp hai lần). Khi reconnect, hai phía phải có quy tắc đồng bộ trạng thái rõ ràng, ví dụ tạo epoch/session mới và bắt đầu lại cửa sổ sau khi xác định offset đã commit.

## 9. Cancellation và lỗi cũng phải truyền qua ranh giới

Backpressure chỉ là một phần của flow control. Khi downstream hủy subscription hoặc một node gặp lỗi, thông tin đó phải lan truyền tới upstream và các task đang chờ.

Một giao thức có thể có các thông điệp:

| Message/control | Mục đích |
|---|---|
| `OPEN(streamId, schema, limits)` | Mở stream và thương lượng capability/giới hạn |
| `CREDIT(streamId, messages, bytes)` | Cấp thêm quyền gửi |
| `DATA(streamId, sequence, payload)` | Gửi dữ liệu |
| `ACK(streamId, sequence, status)` | Xác nhận theo mốc đã định nghĩa |
| `CANCEL(streamId, reason)` | Hủy một stream |
| `ERROR(streamId, code, retryable)` | Báo lỗi |
| `COMPLETE(streamId, lastSequence)` | Báo nguồn đã phát xong |
| `RESET(streamId, epoch)` | Đồng bộ lại trạng thái sau lỗi/reconnect |

Đây là một thiết kế minh họa, không phải chuẩn giao thức bắt buộc. Hệ thống thực tế cần quy định xác thực, schema, framing, timeout, tương thích phiên bản và xử lý message trùng.

Khi nhận `CANCEL`, sender nên ngừng phát dữ liệu mới cho stream đó, giải phóng queue và hủy task có thể hủy. Tuy nhiên, một thao tác database hoặc HTTP đã được gửi có thể vẫn tiếp tục chạy; cancellation không tự đảo ngược side effect. Sink cần transaction hoặc idempotency khi retry.

## 10. Đặt giới hạn tổng in-flight xuyên nhiều tầng

Giả sử một event đi qua sender queue, network, receiver queue và worker. Nếu mỗi tầng có capacity riêng, tổng dữ liệu đang giữ có thể lớn hơn nhiều so với capacity của một queue.

Một ngân sách đơn giản:

```text
totalInFlight =
    senderQueued
  + transportBuffered
  + receiverQueued
  + processing
  + sinkPending
```

Với byte:

```text
totalInFlightBytes =
    senderQueueBytes
  + encodedFrames
  + receiverQueueBytes
  + activePayloadBytes
  + sinkRequestBytes
```

Các giá trị có thể không đo chính xác được ở mọi tầng, nhưng kiến trúc cần xác định **một giới hạn tổng** và các giới hạn con. Nếu sender cho phép 10.000 message, transport buffer 100 MB và receiver queue 10.000 message, tổng capacity có thể vượt xa ngân sách dự kiến.

Một cách thiết kế là cấp credit từ receiver dựa trên capacity còn lại của queue và worker; sender chỉ phát trong credit đó. Receiver không trả credit cho message đã nhận cho tới khi nó giải phóng tài nguyên theo mốc đã thỏa thuận.

## 11. Ví dụ Java 17: mô phỏng credit window qua ranh giới bất đồng bộ

Ví dụ dưới đây mô phỏng một sender và receiver nối qua queue như một kênh truyền. Sender phải lấy credit trước khi gửi. Receiver chỉ trả credit sau khi xử lý xong message. Nhờ đó, số message chưa hoàn tất bị giới hạn ngay cả khi sender phát nhanh.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.Semaphore;

public class CreditWindowDemo {
    record Message(int sequence, boolean end) {
        static Message data(int sequence) {
            return new Message(sequence, false);
        }

        static Message end() {
            return new Message(-1, true);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        int window = 3;

        // Mô phỏng transport/receiver queue có giới hạn.
        BlockingQueue<Message> wire = new ArrayBlockingQueue<>(2);

        // Mỗi permit đại diện một message được phép in-flight.
        Semaphore credits = new Semaphore(window);

        Thread receiver = new Thread(() -> {
            try {
                while (true) {
                    Message message = wire.take();

                    if (message.end()) {
                        return;
                    }

                    System.out.println("Received " + message.sequence());

                    // Giả lập xử lý downstream, không chỉ đọc socket.
                    Thread.sleep(180);
                    System.out.println("Committed " + message.sequence());

                    // Trả credit sau khi hoàn tất theo hợp đồng.
                    credits.release();
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }, "receiver");

        Thread sender = new Thread(() -> {
            try {
                for (int sequence = 1; sequence <= 10; sequence++) {
                    credits.acquire(); // Chờ nếu đã hết credit.
                    wire.put(Message.data(sequence));
                    System.out.println("Sent " + sequence);
                }

                // Chờ tất cả data message được receiver xử lý xong.
                credits.acquire(window);
                wire.put(Message.end());
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }, "sender");

        receiver.start();
        sender.start();

        sender.join();
        receiver.join();
    }
}
```

Lưu thành `CreditWindowDemo.java`, chạy `javac CreditWindowDemo.java` rồi `java CreditWindowDemo` (Java 17 trở lên). Thứ tự log `Sent`, `Received` và `Committed` có thể xen kẽ khác nhau, nhưng mỗi message được commit theo thứ tự FIFO của queue trong ví dụ.

**Cách đọc ví dụ:**

- Window bằng 3, vì vậy sender chỉ có thể gửi tối đa ba message chưa được receiver xác nhận hoàn tất.
- Queue `wire` chỉ chứa tối đa hai message đang chờ; message thứ ba có thể đã được receiver lấy ra và đang xử lý.
- Receiver trả permit sau khi mô phỏng commit. Đây là mốc trả credit được chọn cho ví dụ.
- Sender chờ lấy lại toàn bộ ba permit trước khi gửi tín hiệu kết thúc, bảo đảm không còn data message đang in-flight.
- `Semaphore` mô phỏng credit trong cùng JVM; hệ thống mạng thực sẽ truyền các thông điệp CREDIT/ACK và cần sequence number, session ID, timeout, reconnect và xử lý trùng.

Ví dụ không phải giao thức mạng hoàn chỉnh, không có xác thực, serialization, retry, phục hồi sau crash hoặc transaction thật. Nếu receiver chết sau khi commit nhưng trước khi trả credit, sender có thể chờ mãi; trong hệ thống thực, timeout và reconnect phải xác định message nào đã commit để phục hồi credit mà không gây xử lý trùng.

## 12. Batching và credit: giới hạn theo đơn vị nào?

Batching giảm overhead giao tiếp nhưng làm một credit có thể đại diện nhiều dữ liệu. Nếu một message chứa batch 500 record, cấp 20 message credit có thể cho phép 10.000 record in-flight.

Nên xác định đồng thời:

- Max records mỗi batch.
- Max bytes mỗi batch.
- Max batch wait time.
- Max batches in-flight.
- Max records/bytes in-flight trên toàn stream.
- Mốc trả credit: sau khi nhận batch, xử lý từng record hay commit toàn batch?

Nếu sink trả kết quả từng record, giao thức có thể ACK theo batch kèm bitmap hoặc danh sách record thành công/thất bại; nhưng cách này phức tạp hơn. Nếu chỉ ACK cả batch, cần biết retry toàn batch có thể gây ghi trùng hay không.

Một giới hạn theo byte thường cần thiết khi kích thước record biến động. Đừng cấp credit cho một batch chưa biết kích thước mà không có max bytes; nếu không, sender có thể gửi một payload lớn hơn ngân sách receiver.

## 13. Quan sát và chẩn đoán backpressure xuyên mạng

Cần đo theo stream và theo chiều truyền:

| Chỉ số | Ý nghĩa | Dấu hiệu bất thường |
|---|---|---|
| Available credits | Quyền gửi còn lại | Luôn bằng 0 trong thời gian dài |
| In-flight messages/bytes | Dữ liệu đã gửi nhưng chưa giải phóng | Chạm window liên tục |
| Sender queue depth/age | Dữ liệu đang chờ gửi | Tăng liên tục |
| Receiver queue depth/age | Dữ liệu đã nhận nhưng chưa xử lý | Tăng dù TCP đọc nhanh |
| ACK/commit latency | Thời gian từ gửi tới mốc xác nhận | P95/P99 tăng |
| Credit round-trip time | Thời gian cấp và tiêu thụ credit | Cao do network hoặc downstream |
| TCP send/receive buffer | Buffer tầng transport | Không phản ánh toàn bộ app backlog |
| Broker lag/unacked | Dữ liệu chưa được consumer xử lý/commit | Tăng theo thời gian |
| Retries/resets | Số lần gửi lại và reset session | Có thể gây duplicate hoặc credit leak |
| Rejections/timeouts | Công việc không được nhận đúng hạn | Quá tải hoặc quota quá thấp |

Không nên chỉ nhìn TCP throughput. Một kết nối có thể truyền đủ byte nhưng consumer ứng dụng chưa xử lý được message. Hãy tương quan sequence number, stream ID, queue age và commit latency để xác định dữ liệu đang dừng ở tầng nào.

## 14. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Coi TCP window là backpressure ứng dụng | Receiver đọc socket rồi queue vẫn tăng | Credit/demand ở cấp message hoặc byte |
| Trả credit ngay sau khi đọc socket | Downstream chưa xử lý nhưng sender tiếp tục phát | Trả theo mốc giải phóng capacity đã định nghĩa |
| Chỉ giới hạn số message | Payload lớn làm vượt memory budget | Giới hạn cả message count và byte |
| ACK trước khi commit | Crash có thể làm mất hiệu ứng nghiệp vụ | ACK sau commit hoặc dùng transaction phù hợp |
| Commit xong nhưng ACK mất | Broker/sender phát lại message | Idempotency key và dedup state |
| Credit được cộng hai lần khi reconnect | Sender vượt giới hạn in-flight | Session/epoch và sequence-based reconciliation |
| Không trả credit khi task bị hủy/lỗi | Credit leak, stream ngừng gửi | Quy tắc release/retry/reset cho mọi terminal path |
| Một stream chiếm global window | Các stream khác bị starvation | Per-stream quota và fair scheduling |
| Batch không có max bytes | Một batch lớn vượt capacity | Max records, max bytes và max wait |
| CANCEL chỉ dừng gửi mà không dọn task | Task/queue vẫn giữ tài nguyên | Truyền cancellation và drain/cleanup |
| Queue receiver không giới hạn | Backpressure dừng ở ranh giới mạng | Bounded queue và credit gắn với downstream capacity |

## 15. Quy trình thiết kế giao thức điều tiết

Khi nối hai node qua ranh giới bất đồng bộ hoặc mạng, hãy xác định:

1. **Đơn vị credit:** message, record, batch, request hay byte?
2. **Ngân sách ban đầu:** receiver có thể giữ bao nhiêu dữ liệu và bao nhiêu task?
3. **Mốc trả credit:** đã nhận, đã enqueue, đã xử lý hay đã commit?
4. **Giới hạn tổng:** tính cả sender queue, transport, receiver queue, in-flight task và sink.
5. **Fairness:** credit chia theo connection, stream, partition hay tenant?
6. **Ordering:** sequence nào phải được giữ; retry có thể đến lệch thứ tự không?
7. **Reconnect:** session/epoch, sequence và credit cũ được đồng bộ thế nào?
8. **Failure/cancel:** lỗi, timeout, hủy và shutdown giải phóng tài nguyên ra sao?
9. **Delivery semantics:** ACK có nghĩa gì; retry có thể tạo duplicate không; sink có idempotent không?
10. **Observability:** theo dõi credit, in-flight bytes, queue age, commit latency, lag và reset.

Một giao thức tốt truyền được **khả năng tiếp nhận thực tế** của downstream về upstream, thay vì chỉ truyền tín hiệu “socket đang mở”. Backpressure chỉ đáng tin khi mọi ranh giới trung gian có giới hạn và có quy tắc khi capacity cạn.

## 16. Bài tập vận dụng

Một producer gửi sự kiện qua TCP tới receiver. Receiver đưa event vào queue rồi xử lý và ghi database. Các thông số:

- Producer phát trung bình 2.000 event/giây.
- Database stage xử lý 1.200 event/giây.
- Receiver queue có capacity 4.000 event.
- Kích thước frame trung bình 1,5 KiB.
- Giao thức cấp credit tối đa 500 event chưa commit.

**Câu hỏi:**

1. Nếu không có backpressure và queue ban đầu rỗng, backlog tăng bao nhiêu event/giây?
2. Queue 4.000 event sẽ đầy sau khoảng bao lâu theo mô hình tốc độ ổn định?
3. Payload của queue lúc đầy chiếm khoảng bao nhiêu MiB, chưa tính overhead?
4. Credit window 500 event có giới hạn toàn bộ dữ liệu trong mọi buffer của hệ thống ở 500 event không?
5. Nếu receiver trả credit ngay sau khi đọc socket, điều gì có thể xảy ra?
6. TCP flow control có thay thế credit protocol ở cấp ứng dụng không?
7. Nếu database commit xong nhưng ACK mất, producer gửi lại event; receiver cần cơ chế gì?
8. Khi reconnect, tại sao không được cộng lại credit cũ một cách mù quáng?

**Đáp án gợi ý:**

1. Backlog tăng khoảng 2.000 - 1.200 = 800 event/giây.
2. Khoảng 4.000 / 800 = 5 giây.
3. 4.000 × 1,5 KiB = 6.000 KiB ≈ 5,86 MiB payload.
4. Không. Chỉ khi credit window bao phủ mọi message chưa commit trên stream theo đúng hợp đồng. Các buffer khác, queue upstream và batch có thể chứa thêm dữ liệu; cần ngân sách tổng.
5. Sender tiếp tục gửi trong khi receiver queue và database stage vẫn có thể quá tải; credit phải gắn với mốc giải phóng capacity thích hợp.
6. Không. TCP điều tiết byte giữa hai endpoint và congestion trên mạng; nó không hiểu capacity xử lý nghiệp vụ hoặc queue phía sau receiver.
7. Dùng event ID/idempotency key và sink có thao tác idempotent hoặc transaction để retry không lặp side effect.
8. Credit có thể đã được tiêu thụ trong session cũ; cộng lại mà không đối chiếu sequence/commit có thể tạo quyền gửi trùng và vượt window.

### Ghi nhớ

**Backpressure qua ranh giới bất đồng bộ hoặc mạng cần một giao thức demand/credit ở cấp ứng dụng.** TCP bảo vệ buffer và đường truyền ở cấp byte; nó không thay thế giới hạn message, queue, batch và công việc chưa commit. Hãy xác định đơn vị credit, mốc trả credit, ngân sách in-flight theo cả count/bytes, sequence/session khi reconnect, cùng quy tắc ACK, retry và cancellation để áp lực từ downstream thực sự truyền ngược về producer.
