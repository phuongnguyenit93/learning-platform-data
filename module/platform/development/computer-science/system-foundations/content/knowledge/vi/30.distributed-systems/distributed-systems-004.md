# Giao tiếp đồng bộ, bất đồng bộ và các giả định về thời gian

## 1. Vì sao cách giao tiếp quan trọng trong hệ phân tán?

Một hệ thống phân tán gồm nhiều tiến trình hoặc dịch vụ chạy trên các máy khác nhau. Chúng phối hợp bằng cách gửi dữ liệu qua mạng, hàng đợi hoặc các kênh truyền thông điệp. Khác với lời gọi hàm trong cùng một tiến trình, giao tiếp qua mạng chịu ảnh hưởng của độ trễ, mất gói, kết nối bị ngắt, máy chủ quá tải và sự cố xảy ra ở một phía trong khi phía còn lại chưa biết.

Hai kiểu giao tiếp phổ biến là:

- **Đồng bộ (synchronous communication)**: bên gọi chờ một phản hồi hoặc chờ một điều kiện hoàn tất trước khi tiếp tục luồng xử lý hiện tại.
- **Bất đồng bộ (asynchronous communication)**: bên gửi có thể tiếp tục sau khi gửi hoặc bàn giao thông điệp; việc xử lý và phản hồi diễn ra sau đó, có thể trong một tiến trình khác.

Lựa chọn này ảnh hưởng đến độ trễ mà người dùng nhìn thấy, mức độ phụ thuộc giữa dịch vụ, cách xử lý lỗi, khả năng chịu tải và độ phức tạp vận hành. Giao tiếp đồng bộ thường đơn giản khi cần kết quả ngay, còn giao tiếp bất đồng bộ giúp tách rời các thành phần và hấp thụ tải theo thời gian.

Chủ đề này thuộc chương Nền tảng phân tán của Computer Science System Foundations. Nó kết nối mạng máy tính, tiến trình, hàng đợi, đồng bộ hóa, độ tin cậy và khả năng quan sát để giải thích cách các thành phần phối hợp khi không có một đồng hồ hay trạng thái toàn cục hoàn hảo.

## 2. Phân biệt đồng bộ, bất đồng bộ, blocking và non-blocking

Các thuật ngữ này thường bị dùng lẫn nhau. Cần tách hai câu hỏi:

1. **Kiểu phối hợp giữa các thành phần**: bên gửi có chờ bên nhận xử lý hoặc trả kết quả không?
2. **Hành vi của lời gọi trong một luồng**: luồng hiện tại có bị chặn cho đến khi thao tác hoàn tất không?

**Blocking** mô tả lời gọi giữ luồng hiện tại chờ một điều kiện, chẳng hạn dữ liệu sẵn sàng hoặc thao tác I/O hoàn tất. **Non-blocking** mô tả lời gọi trả quyền điều khiển sớm nếu chưa thể hoàn tất, để luồng tiếp tục làm việc khác hoặc kiểm tra lại sau.

Một API non-blocking có thể vẫn thực hiện một giao thức request-response đồng bộ ở cấp ứng dụng: client gửi yêu cầu, tiếp tục xử lý công việc khác, rồi chờ future/promise trước khi dùng kết quả. Ngược lại, một thao tác giao tiếp bất đồng bộ có thể được gọi bằng API blocking nếu luồng gọi chờ đến khi message được đưa vào hàng đợi.

| Khái niệm | Câu hỏi chính | Ví dụ |
|---|---|---|
| Giao tiếp đồng bộ | Bên gọi có cần kết quả trước khi hoàn tất thao tác nghiệp vụ không? | HTTP request-response, RPC |
| Giao tiếp bất đồng bộ | Bên gửi có thể tiếp tục trước khi công việc ở bên nhận hoàn tất không? | Gửi job vào queue, publish event |
| Blocking I/O | Luồng có ngủ/chờ trong lời gọi I/O không? | Đọc socket blocking |
| Non-blocking I/O | Lời gọi trả về nếu dữ liệu chưa sẵn sàng không? | Socket non-blocking, event loop |

Vì vậy, không nên kết luận rằng “đồng bộ luôn blocking” hoặc “bất đồng bộ luôn non-blocking”. Cần nói rõ đang mô tả giao thức phối hợp hay cách API sử dụng luồng.

## 3. Giao tiếp đồng bộ: request-response

Mô hình đồng bộ phổ biến là **request-response**. Client gửi yêu cầu đến server và chờ phản hồi để quyết định bước tiếp theo.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Request
    Note over C: Chờ kết quả
    S->>S: Xử lý yêu cầu
    S-->>C: Response
    Note over C: Tiếp tục xử lý
~~~

Ví dụ: một ứng dụng đặt vé gọi dịch vụ kiểm tra chỗ trống. Client cần biết kết quả trước khi hiển thị bước xác nhận. Giao tiếp request-response phù hợp vì phản hồi là một phần của luồng tương tác.

### 3.1. RPC và lời gọi hàm từ xa

**Remote Procedure Call (RPC)** cho phép một tiến trình gọi thao tác ở tiến trình khác bằng giao diện giống lời gọi hàm. Framework RPC thường xử lý serialization, truyền thông điệp, định tuyến, timeout và chuyển kết quả hoặc lỗi về client.

~~~text
Client code
    |
    v
RPC stub / client library
    |
    v
Serialize request
    |
    v
Network transport
    |
    v
Server stub -> application handler
    |
    v
Serialize response -> network -> client
~~~

RPC giúp che bớt chi tiết mạng nhưng không làm lời gọi từ xa giống hệt lời gọi hàm cục bộ. Lời gọi từ xa có thể chậm hàng nghìn lần, timeout, trả kết quả không rõ trạng thái hoặc thất bại do một thành phần trung gian. Mã client cần xem RPC là một thao tác có lỗi và độ trễ.

### 3.2. Ưu điểm của request-response

- Dễ diễn đạt luồng nghiệp vụ cần kết quả ngay.
- Client nhận kết quả hoặc lỗi trong cùng một tương tác.
- Luồng điều khiển dễ theo dõi và debug trong trường hợp đơn giản.
- Có thể dùng status code và response body để diễn đạt kết quả.

### 3.3. Chi phí và giới hạn

- Client bị phụ thuộc vào thời gian phản hồi của server và các dịch vụ phía sau.
- Một chuỗi lời gọi tuần tự làm tổng độ trễ tăng theo từng bước.
- Nếu server chậm, client có thể giữ connection, worker hoặc tài nguyên trong lúc chờ.
- Khi nhiều request cùng chờ, số lượng request đồng thời có thể tăng và làm cạn connection pool hoặc thread pool.
- Sự cố của dependency có thể lan ngược thành lỗi ở nhiều dịch vụ gọi nó.

Ví dụ, một request gọi lần lượt ba dịch vụ với độ trễ 80 ms, 120 ms và 100 ms. Chưa tính xử lý nội bộ và mạng, thời gian tuần tự đã khoảng 300 ms. Nếu các lời gọi độc lập và được thực hiện song song, phần chờ có thể gần với lời gọi chậm nhất, nhưng việc song song hóa chỉ hợp lệ khi nghiệp vụ và dữ liệu không phụ thuộc kết quả của bước trước.

## 4. Giao tiếp bất đồng bộ: gửi và xử lý sau

Trong giao tiếp bất đồng bộ, bên gửi chuyển thông điệp hoặc công việc cho một thành phần trung gian hay bên nhận rồi tiếp tục mà không cần chờ công việc hoàn tất.

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant Q as Message Queue
    participant W as Worker
    P->>Q: Publish message
    Q-->>P: Acknowledge accepted
    Note over P: Tiếp tục công việc
    Q->>W: Deliver message
    W->>W: Process message
    W->>Q: Ack processed
~~~

Ví dụ: sau khi khách hàng tạo đơn hàng, dịch vụ đơn hàng phát sự kiện `OrderCreated`. Các worker khác xử lý gửi email, cập nhật chỉ số, đồng bộ kho hoặc tạo hóa đơn. Dịch vụ đơn hàng có thể xác nhận yêu cầu tạo đơn sau khi trạng thái đơn hàng đã được lưu bền vững và sự kiện được ghi nhận theo hợp đồng của hệ thống.

### 4.1. Message queue

**Message queue** là hàng đợi trung gian lưu thông điệp để producer và consumer làm việc độc lập về thời gian. Producer gửi message; broker hoặc queue nhận và giữ message; consumer lấy message để xử lý.

Queue có thể hỗ trợ:

- Buffering: hấp thụ các đợt tải tăng đột biến.
- Delivery retry: giao lại message khi consumer lỗi hoặc không ack.
- Consumer group: phân chia công việc cho nhiều worker.
- Persistence: lưu message bền vững tùy cấu hình.
- Backpressure: giới hạn hoặc điều tiết tốc độ gửi khi consumer xử lý không kịp.

Không phải mọi queue đều bảo đảm cùng một mức độ bền vững, thứ tự hoặc giao nhận. Cần đọc rõ hợp đồng của broker về replication, acknowledgment, visibility timeout, retention và delivery semantics.

### 4.2. Publish-subscribe và event-driven architecture

Trong mô hình **publish-subscribe (pub/sub)**, publisher phát sự kiện đến một topic hoặc kênh; nhiều subscriber có thể nhận cùng sự kiện theo subscription của họ.

~~~mermaid
flowchart LR
    A["Order Service"] --> T["Topic: OrderCreated"]
    T --> B["Email Consumer"]
    T --> C["Inventory Consumer"]
    T --> D["Analytics Consumer"]
~~~

Publisher không cần biết danh sách subscriber cụ thể. Điều này giảm phụ thuộc trực tiếp giữa các dịch vụ và giúp thêm consumer mới mà ít phải sửa publisher.

Sự kiện nên mô tả một điều đã xảy ra, ví dụ `OrderCreated` hoặc `PaymentSettled`. Command thường mô tả yêu cầu thực hiện điều gì, ví dụ `ReserveInventory`. Phân biệt event và command giúp xác định ai sở hữu quyết định nghiệp vụ và ai chịu trách nhiệm xử lý.

### 4.3. Ưu điểm và chi phí

Ưu điểm:

- Producer không cần chờ toàn bộ consumer xử lý.
- Queue hấp thụ tải và giúp điều tiết tốc độ.
- Các thành phần có thể mở rộng hoặc triển khai độc lập.
- Một sự kiện có thể được nhiều consumer xử lý cho các mục đích khác nhau.

Chi phí:

- Kết quả không có ngay trong luồng gửi; người dùng có thể phải xem trạng thái đang xử lý.
- Cần quản lý retry, message trùng lặp, thứ tự và dead-letter queue.
- Debug xuyên nhiều dịch vụ khó hơn; cần correlation ID và distributed tracing.
- Hệ thống phải xử lý trạng thái trung gian, eventual consistency và quy trình bù trừ khi nhiều bước không cùng một giao dịch.

## 5. Các kiểu giao tiếp thường gặp

| Kiểu | Mô tả | Tình huống phù hợp |
|---|---|---|
| Request-response | Gửi yêu cầu và chờ phản hồi tương ứng | Tra cứu, xác nhận một thao tác cần kết quả ngay |
| One-way message | Gửi thông điệp mà không chờ kết quả nghiệp vụ | Ghi log, phát sự kiện, yêu cầu xử lý nền |
| Queue / work queue | Một message được giao cho một worker trong nhóm | Xử lý tác vụ nền, tạo thumbnail, gửi email |
| Pub/sub | Một sự kiện có thể được nhiều subscriber nhận | Tích hợp dịch vụ, analytics, thông báo |
| Streaming | Dòng dữ liệu liên tục hoặc nhiều message theo thời gian | Telemetry, log, dữ liệu cảm biến, sự kiện thời gian thực |
| Callback / webhook | Bên nhận gọi ngược URL khi có kết quả hoặc sự kiện | Thanh toán, thông báo trạng thái, tích hợp bên ngoài |

Một hệ thống thực tế thường kết hợp nhiều kiểu. Ví dụ, API đồng bộ nhận lệnh tạo báo cáo, lưu job và trả về `job_id`; worker xử lý bất đồng bộ; client truy vấn trạng thái hoặc nhận webhook khi hoàn tất.

## 6. Gửi đồng bộ và gửi bất đồng bộ ở mức thông điệp

Trong một số tài liệu về truyền thông điệp, “synchronous send” còn mang nghĩa hẹp hơn: thao tác gửi chỉ hoàn tất khi message đã được phía nhận tiếp nhận hoặc khi một điều kiện bắt tay (rendezvous) xảy ra. “Asynchronous send” có thể trả về ngay sau khi message được chép vào buffer cục bộ hoặc được bàn giao cho runtime.

Các API message passing có thể phân biệt:

- **Synchronous send**: sender có thể phải chờ receiver sẵn sàng hoặc chờ xác nhận tiếp nhận.
- **Asynchronous/buffered send**: sender đặt message vào buffer và tiếp tục; receiver lấy message sau.
- **Blocking receive**: receiver chờ đến khi message có mặt.
- **Non-blocking receive**: receiver kiểm tra và trả về ngay nếu chưa có message.

Đây là ngữ nghĩa của thao tác gửi/nhận. Nó khác với câu hỏi nghiệp vụ liệu client có chờ kết quả xử lý cuối cùng hay không. Một message có thể được gửi bằng buffered asynchronous send nhưng hệ thống vẫn cung cấp một response riêng sau khi công việc hoàn tất.

### 6.1. Buffering và rendezvous

Nếu có buffer, sender có thể gửi trước khi receiver gọi nhận, miễn buffer còn chỗ. Nếu buffer đầy, sender có thể bị block hoặc nhận lỗi tùy API. Trong rendezvous, sender và receiver cần gặp nhau tại cùng thời điểm; thao tác gửi có thể chờ receiver tham gia.

~~~text
Buffered:
Sender ---- message ----> [Buffer] ---- later ----> Receiver

Rendezvous:
Sender ---- send waits ---- Receiver
             gặp nhau
~~~

Buffer làm giảm phụ thuộc thời điểm giữa hai tiến trình nhưng tiêu tốn bộ nhớ và cần chính sách khi đầy. Rendezvous cung cấp đồng bộ trực tiếp giữa hai phía nhưng làm sender phụ thuộc thời gian sẵn sàng của receiver.

## 7. Độ trễ trong giao tiếp phân tán

Một lần giao tiếp qua mạng không chỉ gồm thời gian xử lý ở server. Độ trễ end-to-end có thể bao gồm:

~~~text
Tổng thời gian =
    thời gian xếp hàng
  + thời gian serialize/deserialize
  + thời gian truyền mạng
  + thời gian xử lý ở server
  + thời gian chờ dịch vụ phụ thuộc
  + thời gian tạo và truyền response
~~~

Thời gian truyền mạng chịu ảnh hưởng bởi khoảng cách địa lý, định tuyến, số hop, tắc nghẽn, retransmission và chất lượng kết nối. Server cũng có thể phải chờ CPU, disk, database, lock hoặc worker pool.

### 7.1. Latency và round-trip time

**Latency** là thời gian để một thao tác hoặc thông điệp đi qua một đường xử lý. **Round-trip time (RTT)** là thời gian để một thông điệp đi từ nguồn đến đích và phản hồi quay lại nguồn.

Với request-response, client thường quan sát gần với RTT cộng thời gian xử lý server và các tầng trung gian. Với one-way message, sender có thể chỉ quan sát thời gian bàn giao message, còn thời gian xử lý cuối cùng phải đo ở consumer hoặc qua trạng thái công việc.

Không nên đồng nhất RTT với thời gian xử lý nghiệp vụ. Một server có thể xử lý rất nhanh nhưng RTT vẫn lớn do mạng; ngược lại, RTT thấp không đảm bảo database hoặc tác vụ nền hoàn tất nhanh.

### 7.2. Độ trễ biến thiên và tail latency

Độ trễ không cố định. Hai request giống nhau có thể mất thời gian khác nhau do queueing, cache miss, garbage collection, lịch CPU, tắc nghẽn mạng hoặc tải ở dependency.

Khi đo hiệu năng, cần xem các phân vị:

- **p50**: một nửa yêu cầu hoàn tất trong thời gian này hoặc nhanh hơn.
- **p95**: 95% yêu cầu hoàn tất trong thời gian này hoặc nhanh hơn.
- **p99**: 99% yêu cầu hoàn tất trong thời gian này hoặc nhanh hơn.

Một dịch vụ có p50 là 40 ms nhưng p99 là 2 giây vẫn có thể tạo trải nghiệm kém cho một phần người dùng. Đây là **tail latency**: phần đuôi chậm của phân phối độ trễ.

Nếu một request đồng bộ gọi nhiều dependency song song và phải chờ tất cả, xác suất ít nhất một dependency chậm sẽ tăng theo số dependency. Chẳng hạn, nếu mỗi dependency có xác suất 1% vượt một ngưỡng thời gian, việc chờ 20 dependency độc lập có thể làm xác suất có ít nhất một dependency vượt ngưỡng lớn hơn nhiều 1%. Vì vậy, fan-out request có thể làm p99 của request tổng thể xấu đi.

### 7.3. Queueing và tải

Khi tốc độ message đến cao hơn tốc độ consumer xử lý trong một khoảng thời gian, độ dài hàng đợi tăng. Queue giúp hấp thụ đợt tải ngắn, nhưng không thể giải quyết tình trạng quá tải kéo dài nếu năng lực xử lý luôn thấp hơn tốc độ đến.

Độ dài queue và tuổi của message cũ nhất là chỉ báo quan trọng. Nếu queue tăng liên tục, cần tăng consumer capacity, giảm tốc producer, tối ưu xử lý hoặc từ chối tải có kiểm soát. Chỉ tăng kích thước queue có thể trì hoãn sự cố và làm thời gian chờ ngày càng dài.

## 8. Vì sao không thể giả định thời gian toàn cục hoàn hảo?

Trong một máy tính, các luồng có thể dùng đồng hồ hoặc primitive đồng bộ trong cùng hệ điều hành. Trong hệ phân tán, mỗi máy có bộ dao động và đồng hồ riêng. Đồng hồ có thể chạy nhanh hoặc chậm khác nhau, được đồng bộ lại theo mạng, và không có bảo đảm mọi máy nhìn thấy cùng một thời điểm chính xác.

Các giả định nguy hiểm thường gặp:

- Đồng hồ của hai máy luôn giống nhau.
- Message gửi trước chắc chắn được nhận trước.
- Nếu không nhận phản hồi trong một giây thì server đã chết.
- Một thao tác có thời gian thực thi cố định.
- Timestamp lớn hơn luôn có nghĩa sự kiện xảy ra sau.

Hệ phân tán phải thiết kế để chịu được sai lệch đồng hồ, độ trễ biến thiên, message đến muộn và sự cố một phần.

## 9. Đồng hồ vật lý: wall clock, monotonic clock, skew và drift

### 9.1. Wall clock

**Wall clock** (đồng hồ lịch) biểu diễn ngày giờ theo một mốc thời gian như UTC. Nó hữu ích cho log, lịch, timestamp nghiệp vụ và hiển thị thời điểm cho con người.

Wall clock có thể được điều chỉnh bởi dịch vụ đồng bộ thời gian, quản trị viên hoặc hệ thống ảo hóa. Thời gian có thể nhảy tiến hoặc lùi khi đồng hồ được sửa mạnh. Vì vậy, không nên dùng wall clock để đo khoảng thời gian ngắn hoặc tính timeout trong tiến trình nếu đồng hồ có thể thay đổi.

### 9.2. Monotonic clock

**Monotonic clock** là đồng hồ dùng để đo thời lượng, với giá trị không đi lùi trong phạm vi hợp đồng của nền tảng. Nó phù hợp để đo timeout, deadline và thời gian thực thi:

~~~text
start = monotonic_now()
perform_operation()
elapsed = monotonic_now() - start
~~~

Monotonic clock của hai máy khác nhau không nhất thiết cùng mốc và không thể so sánh trực tiếp timestamp của chúng. Hãy dùng monotonic clock trong từng tiến trình để tính thời gian đã trôi qua; dùng UTC/wall clock cho timestamp cần trao đổi hoặc hiển thị.

### 9.3. Clock skew và clock drift

**Clock skew** là độ lệch giữa giá trị đồng hồ của hai máy tại cùng một thời điểm thực. Nếu máy A hiển thị 10:00:00.100 còn máy B hiển thị 10:00:00.350, skew tại thời điểm đó là khoảng 250 ms.

**Clock drift** mô tả tốc độ đồng hồ chạy nhanh hoặc chậm so với thời gian tham chiếu. Hai đồng hồ có thể ban đầu gần nhau nhưng dần lệch vì dao động, nhiệt độ, phần cứng hoặc môi trường ảo hóa.

Skew là độ lệch tức thời; drift là sự khác biệt về tốc độ tích lũy theo thời gian. Đồng bộ thời gian định kỳ giúp giảm sai lệch nhưng không loại bỏ hoàn toàn nó.

### 9.4. NTP và PTP

**Network Time Protocol (NTP)** đồng bộ đồng hồ qua mạng và được dùng rộng rãi trong máy chủ, máy trạm và hạ tầng Internet. Độ chính xác phụ thuộc cấu hình, chất lượng đường mạng, nguồn thời gian và tải hệ thống.

**Precision Time Protocol (PTP, IEEE 1588)** có thể đạt độ chính xác cao hơn trong môi trường mạng và phần cứng được hỗ trợ, thường dùng trong công nghiệp, viễn thông hoặc hệ thống đo lường. PTP cần hạ tầng tương thích và cấu hình phù hợp.

NTP/PTP giúp các máy gần nhau hơn về thời gian vật lý, nhưng không tạo ra một đồng hồ toàn cục hoàn hảo. Hệ thống vẫn cần dung sai (uncertainty), xử lý timestamp đến muộn và không dựa vào timestamp đơn lẻ để chứng minh thứ tự nhân quả.

## 10. Các mô hình giả định về thời gian

Một hệ phân tán có thể được phân tích theo mức giả định về thời gian:

### 10.1. Mô hình đồng bộ (synchronous system model)

Trong mô hình đồng bộ lý thuyết, hệ thống có các giới hạn đã biết:

- Thời gian xử lý của mỗi bước có giới hạn trên.
- Thời gian truyền message có giới hạn trên.
- Tốc độ trôi đồng hồ có giới hạn đã biết.

Nếu vượt quá giới hạn, thuật toán có thể kết luận một điều kiện cụ thể đã xảy ra theo mô hình. Đây là giả định hữu ích để chứng minh thuật toán, nhưng Internet và hạ tầng cloud thực tế thường không bảo đảm một giới hạn độ trễ mạng cứng cho mọi tình huống.

### 10.2. Mô hình bất đồng bộ (asynchronous system model)

Trong mô hình bất đồng bộ thuần túy, không có giới hạn trên đã biết cho thời gian xử lý hoặc truyền message. Một tiến trình có thể bị lập lịch chậm; message có thể bị trì hoãn tùy ý. Nếu kênh truyền không bảo đảm giao nhận tin cậy, message cũng có thể bị mất.

Khi một tiến trình không phản hồi, các tiến trình khác không thể chỉ dựa vào thời gian chờ để phân biệt chắc chắn:

- Tiến trình đã hỏng.
- Tiến trình còn sống nhưng bị tạm dừng.
- Mạng bị phân vùng hoặc message đang bị trì hoãn.

Đây là vấn đề quan trọng của hệ phân tán: **im lặng không đủ để chứng minh một tiến trình đã chết**.

### 10.3. Mô hình đồng bộ từng phần (partially synchronous)

Nhiều hệ thống thực tế được mô tả gần với mô hình **đồng bộ từng phần**. Trong thời gian bình thường, độ trễ và tốc độ xử lý thường nằm trong khoảng có thể dự đoán; khi có sự cố, độ trễ có thể tăng rất lớn. Sau một khoảng thời gian hoặc khi mạng ổn định lại, hệ thống có thể trở về trạng thái gần đồng bộ.

Thuật toán thực tế thường dùng timeout để phát hiện nghi ngờ, retry và cơ chế phục hồi, nhưng phải chấp nhận có thể nghi ngờ nhầm một tiến trình chậm là tiến trình hỏng.

## 11. Timeout và phát hiện lỗi

**Timeout** là giới hạn thời gian chờ cho một thao tác. Nếu hết thời gian mà chưa có kết quả, phía gọi ngừng chờ hoặc hủy phần công việc mà nó còn kiểm soát được.

Timeout rất cần thiết vì nếu không có giới hạn, một luồng có thể chờ vô hạn và giữ connection, worker hoặc tài nguyên. Tuy nhiên, timeout chỉ cho biết kết quả chưa đến trong khoảng thời gian đã định; nó không chứng minh server đã chết hay thao tác chưa được thực hiện.

### 11.1. Timeout tạo ra nghi ngờ, không phải sự thật tuyệt đối

Giả sử client gửi request và đặt timeout 1 giây. Sau 1 giây, không có response. Có nhiều khả năng:

- Request chưa đến server.
- Request đã đến nhưng đang nằm trong hàng đợi.
- Server đang xử lý lâu.
- Server đã xử lý xong nhưng response bị mất.
- Server đã dừng hoặc mạng đang bị phân vùng.

Client không thể phân biệt chắc chắn các trường hợp này chỉ bằng timeout. Trong hệ phân tán, một **failure detector** (bộ phát hiện lỗi) thường cung cấp kết quả nghi ngờ rằng một tiến trình hoặc node không còn phản hồi. Kết quả đó có thể sai khi hệ thống chậm bất thường.

### 11.2. Chọn timeout

Timeout nên dựa trên phân phối độ trễ quan sát được, mục tiêu trải nghiệm và thời gian xử lý còn lại ở các tầng phía sau. Có thể chọn một phân vị như p99 của latency làm điểm bắt đầu rồi cộng biên an toàn, nhưng phải kiểm tra trong tải thực tế và điều kiện lỗi.

Timeout quá ngắn:

- Tạo nhiều timeout giả khi hệ thống chỉ chậm nhẹ.
- Làm retry tăng và khuếch đại tải.
- Hủy công việc đã gần hoàn tất.

Timeout quá dài:

- Giữ worker và connection lâu.
- Làm người dùng chờ lâu mới nhận lỗi.
- Khiến hàng đợi yêu cầu bị dồn lại.

Nên phân biệt timeout kết nối, timeout đọc/ghi, timeout mỗi attempt và deadline tổng. Các timeout ở từng tầng phải phù hợp với deadline end-to-end.

### 11.3. Timeout và hủy công việc

Khi client timeout, client có thể ngừng chờ nhưng server vẫn tiếp tục xử lý. Hủy một future ở client không tự động hủy transaction hoặc công việc ở server trừ khi giao thức hỗ trợ cancellation và server thực thi yêu cầu đó.

Với tác vụ dài, API có thể cung cấp job ID và thao tác hủy riêng. Server cần kiểm tra trạng thái hủy ở các điểm an toàn; một số công việc đã commit không thể đảo ngược và cần quy trình bù trừ thay vì hủy cưỡng bức.

## 12. Deadline và truyền thời gian còn lại

**Deadline** là thời điểm cuối cùng mà một thao tác còn có giá trị tiếp tục. Khác với timeout riêng lẻ, deadline áp dụng cho toàn bộ luồng công việc, kể cả các lần gọi dependency, thời gian xếp hàng và backoff.

Ví dụ, request có ngân sách 1,5 giây. Gateway đã dùng 200 ms, service A dùng 300 ms và service B cần gọi C. Service B chỉ còn khoảng 1 giây cho phần còn lại, thay vì bắt đầu một timeout 1,5 giây mới.

~~~text
Deadline tổng: 1.500 ms

Gateway       200 ms
Service A     300 ms
Service B     200 ms
Dependency C  còn tối đa 800 ms
~~~

Khi truyền qua mạng, thường nên truyền deadline hoặc thời gian còn lại (remaining timeout) theo giao thức, thay vì truyền trực tiếp một timestamp monotonic của máy gửi. Monotonic clock của máy khác không có cùng mốc để so sánh. Nếu dùng wall-clock deadline UTC, cần tính đến clock skew và dành biên an toàn.

Một cách triển khai là:

1. Tại ingress, tạo deadline nội bộ bằng monotonic clock.
2. Trước khi gọi dependency, tính thời gian còn lại.
3. Gửi thời gian còn lại qua metadata hoặc context của request.
4. Bên nhận giới hạn thời gian xử lý theo giá trị nhận được và chính sách cục bộ.
5. Khi không còn đủ thời gian, từ chối sớm thay vì tạo thêm công việc chắc chắn không kịp deadline.

Thời gian còn lại gửi qua mạng cũng có thể bị trễ trước khi đến bên nhận. Bên nhận nên trừ thêm thời gian đã trôi qua theo giao thức hoặc dùng deadline UTC với biên sai lệch; không nên coi con số truyền đến vẫn còn nguyên vẹn.

## 13. Đồng hồ vật lý không đủ để xác định thứ tự sự kiện

Một timestamp lớn hơn không luôn chứng minh sự kiện xảy ra sau một sự kiện khác. Nếu hai máy lệch đồng hồ, máy có đồng hồ chạy nhanh có thể ghi timestamp lớn cho một sự kiện xảy ra trước về mặt nhân quả.

Ví dụ:

- Máy A gửi message M lúc đồng hồ A ghi 10:00:00.200.
- Máy B nhận M, sau đó xử lý sự kiện N lúc đồng hồ B ghi 10:00:00.150.

Timestamp của N nhỏ hơn M dù N xảy ra sau khi B nhận M. Sai lệch đồng hồ khiến thứ tự timestamp không phản ánh đúng quan hệ nhân quả.

### 13.1. Quan hệ happens-before

Trong hệ phân tán, quan hệ **happens-before** (xảy ra trước về mặt nhân quả), thường ký hiệu mũi tên A đến B, biểu diễn thứ tự có thể suy ra từ quan hệ chương trình và truyền thông điệp:

- Nếu hai sự kiện A và B xảy ra trong cùng tiến trình và A đứng trước B, thì A xảy ra trước B.
- Nếu A là gửi message và B là nhận chính message đó, thì A xảy ra trước B.
- Nếu A xảy ra trước B và B xảy ra trước C, thì A xảy ra trước C (tính bắc cầu).
- Nếu không thể suy ra A xảy ra trước B hoặc B xảy ra trước A, hai sự kiện có thể đồng thời (concurrent) theo quan hệ nhân quả.

Happens-before không yêu cầu đồng hồ vật lý của mọi máy phải đồng bộ hoàn hảo.

### 13.2. Lamport logical clock

**Đồng hồ logic Lamport** gán một bộ đếm cho sự kiện để bảo toàn thứ tự happens-before:

1. Mỗi tiến trình giữ bộ đếm logic riêng.
2. Trước mỗi sự kiện cục bộ, tăng bộ đếm.
3. Khi gửi message, đính kèm giá trị bộ đếm hiện tại.
4. Khi nhận message có timestamp T, cập nhật bộ đếm thành giá trị lớn hơn giữa bộ đếm cục bộ và T, rồi cộng 1.

Nếu A xảy ra trước B, timestamp Lamport của A nhỏ hơn timestamp của B. Chiều ngược lại không luôn đúng: timestamp nhỏ hơn không chứng minh hai sự kiện có quan hệ nhân quả. Muốn tạo thứ tự toàn phần, có thể kết hợp timestamp Lamport với định danh tiến trình, nhưng thứ tự đó chỉ là quy tắc sắp xếp và không biến các sự kiện đồng thời thành quan hệ nhân quả thực.

### 13.3. Vector clock

**Vector clock** dùng một vector bộ đếm theo tiến trình để theo dõi quan hệ nhân quả chi tiết hơn. Khi tiến trình cục bộ có sự kiện, nó tăng phần tử của mình; khi gửi message, nó gửi kèm vector; khi nhận, nó hợp nhất từng phần tử theo giá trị lớn nhất rồi tăng phần tử cục bộ.

So sánh hai vector:

- Nếu mọi thành phần của V đều nhỏ hơn hoặc bằng thành phần tương ứng của W và có ít nhất một thành phần nhỏ hơn, V xảy ra trước W.
- Nếu mỗi vector có ít nhất một thành phần lớn hơn vector kia, hai sự kiện có thể đồng thời.

Vector clock có thể phát hiện một số xung đột nhân quả trong hệ thống phân tán, nhưng kích thước metadata tăng theo số tiến trình hoặc cách nhóm tiến trình. Các hệ thống lớn thường dùng biến thể hoặc cơ chế versioning phù hợp với phạm vi cần theo dõi.

## 14. Timestamp, thứ tự message và đồng bộ dữ liệu

Mạng không bảo đảm mọi message đến theo thứ tự gửi nếu có nhiều kết nối, retry hoặc đường truyền khác nhau. Một message gửi sau có thể đến trước message gửi trước. Giao thức cần xác định rõ thứ tự có ý nghĩa ở phạm vi nào.

Các cách xử lý thường gặp:

- **Sequence number**: gắn số thứ tự theo producer, partition hoặc stream.
- **Partition ordering**: bảo đảm thứ tự trong một partition hoặc một khóa, nhưng không nhất thiết giữa các partition.
- **Version number**: chỉ chấp nhận cập nhật có phiên bản phù hợp.
- **Causal metadata**: lưu quan hệ nhân quả khi cần phát hiện cập nhật đồng thời.
- **Reordering buffer**: giữ message đến sớm cho đến khi nhận được số thứ tự còn thiếu hoặc hết timeout.

Không nên sắp xếp mọi sự kiện chỉ theo timestamp wall clock nếu yêu cầu nghiệp vụ cần đúng thứ tự nhân quả. Với các cập nhật cùng một thực thể, sequence number do nơi sở hữu dữ liệu cấp thường đáng tin cậy hơn timestamp từ nhiều máy.

## 15. Lease và các giới hạn khi dựa vào thời gian

**Lease** là quyền sử dụng tài nguyên trong một khoảng thời gian có hạn. Ví dụ, một node được cấp lease để tạm thời làm leader hoặc giữ quyền ghi. Khi lease hết hạn, quyền đó không còn hiệu lực theo quy tắc của hệ thống.

Lease hữu ích vì quyền sở hữu có thể tự hết hạn nếu node giữ quyền bị mất kết nối. Tuy nhiên, lease phụ thuộc giả định về đồng hồ, độ trễ mạng và thời điểm gia hạn. Nếu node A nghĩ lease vẫn còn trong khi các node khác đã xem lease hết hạn và cấp quyền cho node B, cả hai có thể cùng hành động nếu không có cơ chế bảo vệ bổ sung.

### 15.1. Fencing token

Một cách bảo vệ tài nguyên là dùng **fencing token**: mỗi lần cấp quyền mới, hệ thống tăng một số phiên bản đơn điệu. Tài nguyên đích ghi nhớ token lớn nhất đã chấp nhận và từ chối thao tác có token cũ hơn.

Ví dụ:

| Chủ thể | Token | Kết quả tại storage |
|---|---:|---|
| Node A giữ lease cũ | 41 | Được chấp nhận ban đầu |
| Node B nhận lease mới | 42 | Được chấp nhận và thay thế token 41 |
| Node A hoạt động trở lại | 41 | Bị từ chối vì token đã cũ |

Fencing token giúp ngăn một node cũ tiếp tục ghi sau khi quyền đã được chuyển giao. Token phải được cấp theo thứ tự đơn điệu bởi một cơ chế đáng tin cậy và được kiểm tra tại chính tài nguyên cần bảo vệ. Chỉ kiểm tra thời gian lease ở client là chưa đủ.

## 16. Giao nhận message và kết quả xử lý

Giao tiếp bất đồng bộ cần phân biệt việc broker nhận message với việc consumer xử lý xong nghiệp vụ. Một acknowledgment có thể chỉ xác nhận broker đã nhận hoặc consumer đã xử lý, tùy giao thức.

Các ngữ nghĩa giao nhận phổ biến:

| Ngữ nghĩa | Ý nghĩa | Hệ quả |
|---|---|---|
| At-most-once | Message được giao không quá một lần | Có thể mất message nếu lỗi xảy ra ở thời điểm không thuận lợi |
| At-least-once | Message được giao ít nhất một lần cho đến khi ack hoặc hết chính sách | Có thể nhận trùng; consumer cần idempotency/deduplication |
| Exactly-once effect | Hiệu ứng nghiệp vụ được bảo đảm không lặp trong một phạm vi xác định | Cần phối hợp transaction, idempotency, broker và storage; không nên hiểu là mạng tự giao đúng một lần |

Một consumer có thể commit thay đổi cơ sở dữ liệu rồi bị dừng trước khi ack. Broker giao lại message và consumer thấy cùng message lần nữa. Nếu không có deduplication, hiệu ứng có thể bị áp dụng hai lần.

Để giảm rủi ro, hệ thống có thể lưu message ID đã xử lý cùng thay đổi nghiệp vụ trong một transaction, hoặc dùng idempotency key ở thao tác đích. Khi dùng **transactional outbox**, dịch vụ ghi trạng thái nghiệp vụ và bản ghi sự kiện vào cùng transaction; tiến trình relay phát sự kiện từ outbox sau đó. Cơ chế này giảm nguy cơ dữ liệu đã commit nhưng sự kiện bị mất giữa hai hệ thống.

## 17. Chọn giao tiếp theo yêu cầu nghiệp vụ

Không có một kiểu giao tiếp phù hợp cho mọi trường hợp. Hãy bắt đầu từ yêu cầu về kết quả, độ trễ, độ bền và quan hệ phụ thuộc:

| Yêu cầu | Hướng lựa chọn | Điều cần thiết kế |
|---|---|---|
| Người dùng cần câu trả lời ngay | Request-response / RPC | Timeout, deadline, lỗi và tải đồng thời |
| Công việc có thể hoàn tất sau | Queue hoặc job bất đồng bộ | Job ID, trạng thái, retry, DLQ |
| Nhiều hệ thống cần biết một sự kiện | Pub/sub | Schema, version, subscription, duplicate handling |
| Dữ liệu liên tục theo thời gian | Streaming | Partition, offset, ordering, retention, backpressure |
| Tài nguyên chỉ được một node giữ trong thời gian nhất định | Lease có fencing token | Clock uncertainty, gia hạn và kiểm tra token |
| Các cập nhật cần thứ tự nhân quả | Sequence/version hoặc causal metadata | Phạm vi thứ tự và cách giải quyết conflict |

Một thiết kế thường dùng request-response ở biên để nhận lệnh và trả mã công việc, sau đó dùng queue để xử lý dài. Client có thể truy vấn trạng thái theo job ID hoặc đăng ký webhook. Cách này giúp API trả lời nhanh mà không giả định toàn bộ công việc nền đã hoàn tất.

## 18. Ví dụ tổng hợp: tạo và xử lý đơn hàng

Giả sử một cửa hàng trực tuyến nhận yêu cầu đặt hàng. Quy trình có thể kết hợp giao tiếp đồng bộ và bất đồng bộ:

1. Client gửi request tạo đơn hàng đến Order API.
2. Order API xác thực dữ liệu, kiểm tra các điều kiện cần thiết và ghi đơn hàng ở trạng thái Pending.
3. Trong cùng transaction, dịch vụ ghi một bản ghi sự kiện vào transactional outbox.
4. API trả về mã đơn hàng và trạng thái đang xử lý.
5. Outbox relay phát sự kiện OrderCreated lên broker.
6. Inventory consumer xử lý giữ hàng; Payment consumer xử lý thanh toán; Notification consumer gửi thông báo.
7. Các consumer cập nhật trạng thái theo kết quả và phát các sự kiện tiếp theo.
8. Client truy vấn trạng thái đơn hàng hoặc nhận webhook khi quy trình hoàn tất.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant O as Order API
    participant DB as Order DB + Outbox
    participant B as Broker
    participant I as Inventory
    participant P as Payment
    U->>O: Create order
    O->>DB: Save Pending order + outbox event
    DB-->>O: Commit
    O-->>U: order_id, Pending
    DB->>B: Publish OrderCreated
    B->>I: Deliver event
    B->>P: Deliver event
    I->>B: InventoryReserved / Rejected
    P->>B: PaymentSettled / Failed
    Note over O,I,P: Order service cập nhật trạng thái theo các sự kiện
    U->>O: Query order status
    O-->>U: Current status
~~~

Trong thiết kế này, request-response ở biên giúp client nhận mã đơn hàng nhanh. Các công việc nền được xử lý bất đồng bộ để không buộc API phải chờ mọi dependency. Đổi lại, đơn hàng có trạng thái trung gian và dữ liệu giữa các dịch vụ có thể nhất quán sau một khoảng thời gian.

### 18.1. Các giả định phải làm rõ

- API chỉ trả thành công sau khi đơn hàng và outbox event được commit theo cùng transaction.
- Broker có chính sách durability và acknowledgment phù hợp với yêu cầu nghiệp vụ.
- Consumer có thể nhận sự kiện trùng và phải idempotent.
- Thứ tự sự kiện của cùng một đơn hàng được kiểm soát bằng key, version hoặc sequence.
- Client không giả định trạng thái Pending đã có nghĩa thanh toán và giữ hàng hoàn tất.
- Deadline của request tạo đơn không nhất thiết là deadline của toàn bộ quy trình nền; hai khoảng thời gian có hợp đồng riêng.

### 18.2. Xử lý kết quả một phần

Nếu giữ hàng thành công nhưng thanh toán thất bại, hệ thống không thể chỉ retry mãi. Nó cần quy trình nghiệp vụ như hủy giữ hàng, đánh dấu đơn thất bại hoặc yêu cầu xử lý thủ công. Đây là **saga/compensation** ở mức khái niệm: mỗi bước có hiệu ứng riêng và có hành động bù trừ khi quy trình không thể hoàn tất.

Giao tiếp bất đồng bộ khiến các trạng thái trung gian trở nên rõ ràng. API và giao diện cần diễn đạt các trạng thái này thay vì chỉ có thành công/thất bại tức thời.

## 19. Quan sát giao tiếp và thời gian

Để vận hành hệ phân tán, cần quan sát cả thời gian chờ lẫn thời điểm công việc hoàn tất.

Metric hữu ích cho request-response:

- Request rate, error rate và latency p50/p95/p99.
- Timeout theo dependency và loại timeout.
- Số request đang chờ, số connection đang dùng và độ dài thread/worker pool.
- Số lần retry, circuit breaker open và request bị từ chối sớm.

Metric hữu ích cho giao tiếp bất đồng bộ:

- Số message được publish, delivered, ack và redelivered.
- Queue depth, tuổi message cũ nhất và consumer lag.
- Thời gian từ lúc publish đến lần xử lý đầu tiên.
- Thời gian xử lý consumer và thời gian từ lúc nhận đến lúc hoàn tất nghiệp vụ.
- Số message vào dead-letter queue, số lần retry và tỷ lệ xử lý trùng.

Metric về thời gian:

- Clock offset và trạng thái đồng bộ NTP/PTP.
- Sự kiện clock step hoặc thay đổi thời gian hệ thống.
- Sai lệch timestamp giữa các thành phần nếu có thể đo đáng tin cậy.
- Thời lượng request end-to-end so với thời gian từng span.

Log nên có request ID, correlation ID, message ID, producer/consumer, attempt và timestamp kèm múi giờ hoặc chuẩn UTC. Trace nên nối các span qua dịch vụ và truyền trace context trong metadata message. Không dùng timestamp log đơn lẻ để kết luận quan hệ nhân quả nếu các máy có thể lệch đồng hồ.

## 20. Những lỗi thiết kế thường gặp

| Cách làm sai | Hệ quả | Cách cải thiện |
|---|---|---|
| Xem RPC như lời gọi hàm cục bộ | Bỏ qua timeout, lỗi mạng và kết quả không rõ trạng thái | Thiết kế lỗi và deadline như một phần của API |
| Đồng nhất synchronous với blocking | Chọn sai mô hình luồng và giao tiếp | Phân biệt ngữ nghĩa giao thức với hành vi API |
| Dùng request-response cho chuỗi công việc rất dài | Giữ kết nối và worker trong thời gian dài | Trả job ID rồi xử lý nền khi phù hợp |
| Gửi message và coi broker ack là nghiệp vụ đã hoàn tất | Client hiểu nhầm message đã được xử lý | Phân biệt accepted, delivered và processed |
| Giả định message chỉ đến một lần | Hiệu ứng bị áp dụng trùng khi redelivery | Idempotency, deduplication và transaction phù hợp |
| Tăng queue vô hạn khi consumer chậm | Độ trễ và bộ nhớ tăng liên tục | Backpressure, giới hạn queue và điều tiết tải |
| Dùng wall clock để đo timeout | Đồng hồ nhảy có thể làm thời gian đo sai | Dùng monotonic clock trong tiến trình |
| Dựa vào timestamp để chứng minh thứ tự nhân quả | Clock skew làm đảo thứ tự | Sequence number, Lamport/vector clock hoặc causal metadata |
| Coi timeout là bằng chứng server đã chết | Có thể loại bỏ nhầm node chỉ đang chậm | Xem timeout là suspicion và dùng cơ chế membership/failure detection phù hợp |
| Dùng lease mà không có fencing | Node giữ quyền cũ có thể tiếp tục ghi | Kiểm tra fencing token tại tài nguyên đích |
| Đặt timeout độc lập ở mọi tầng | Tổng thời gian vượt deadline gốc | Truyền deadline hoặc remaining timeout |
| Không quan sát queue age và tail latency | Không thấy backlog hoặc phần đuôi chậm | Theo dõi p95/p99, consumer lag và tuổi message |

## 21. Quy trình thiết kế giao tiếp

Khi thiết kế một luồng giữa các dịch vụ, hãy trả lời:

1. Bên gửi cần kết quả nghiệp vụ ngay hay chỉ cần xác nhận đã nhận yêu cầu?
2. Giao tiếp là request-response, one-way, queue, pub/sub hay streaming?
3. API gửi/nhận có blocking hay non-blocking? Luồng nào sẽ chờ?
4. Message được lưu bền vững ở đâu và acknowledgment xác nhận giai đoạn nào?
5. Hệ thống xử lý message trùng, mất, đến muộn và sai thứ tự ra sao?
6. Deadline end-to-end là bao nhiêu và được truyền qua các tầng thế nào?
7. Timeout chỉ dừng chờ ở client hay có cơ chế cancellation ở server?
8. Thời gian nào cần wall clock, thời gian nào cần monotonic clock?
9. Yêu cầu thứ tự là thứ tự nhận, thứ tự theo khóa hay thứ tự nhân quả?
10. Metric, log và trace nào cho biết hệ thống đang chậm ở mạng, queue hay xử lý?

Các câu trả lời cần phù hợp với hợp đồng nghiệp vụ. Một API có thể đồng bộ ở bước tiếp nhận nhưng bất đồng bộ ở bước hoàn tất; một hệ thống có thể cần thứ tự theo từng đơn hàng nhưng không cần thứ tự toàn cục giữa mọi đơn hàng.

## 22. Tự kiểm tra

1. Giao tiếp đồng bộ và bất đồng bộ khác nhau thế nào về thời điểm bên gửi nhận kết quả?
2. Blocking/non-blocking khác synchronous/asynchronous ở điểm nào?
3. Vì sao RPC không có các bảo đảm giống lời gọi hàm cục bộ?
4. Queue giúp hấp thụ tải như thế nào và vì sao queue không giải quyết quá tải kéo dài?
5. Broker nhận message khác gì consumer xử lý xong message?
6. Vì sao timeout không chứng minh server đã hỏng?
7. Wall clock và monotonic clock nên được dùng cho mục đích nào?
8. Clock skew khác clock drift như thế nào?
9. Vì sao timestamp vật lý không đủ để chứng minh thứ tự nhân quả?
10. Lamport clock bảo toàn thuộc tính nào và không cho biết điều gì?
11. Lease có thể gặp vấn đề gì khi đồng hồ hoặc mạng chậm?
12. Fencing token giúp ngăn node cũ ghi dữ liệu như thế nào?
13. At-least-once delivery yêu cầu consumer thiết kế ra sao?
14. Vì sao deadline end-to-end cần được truyền qua các tầng?

**Gợi ý trả lời:** Đồng bộ thường chờ kết quả còn bất đồng bộ cho phép tiếp tục sau khi bàn giao; blocking/non-blocking nói về việc luồng có bị chặn trong lời gọi hay không; RPC chịu lỗi và độ trễ mạng; queue hấp thụ tải ngắn nhưng backlog vẫn tăng nếu tốc độ đến lâu dài vượt năng lực xử lý; broker ack có thể chỉ xác nhận đã nhận; timeout chỉ tạo nghi ngờ; wall clock dùng cho thời điểm lịch còn monotonic dùng đo thời lượng; skew là độ lệch còn drift là khác biệt tốc độ đồng hồ; timestamp không bảo toàn nhân quả; Lamport bảo toàn happens-before nhưng không chứng minh chiều ngược lại; lease có thể tạo hai node cùng nghĩ mình còn quyền; fencing token tăng đơn điệu và được kiểm tra tại storage; at-least-once cần idempotency/deduplication; deadline truyền qua các tầng ngăn mỗi tầng đặt lại ngân sách thời gian.

## 23. Kết luận

Giao tiếp đồng bộ phù hợp khi bên gọi cần kết quả trong cùng luồng nghiệp vụ; giao tiếp bất đồng bộ phù hợp khi công việc có thể được bàn giao và xử lý sau. Blocking và non-blocking mô tả hành vi của lời gọi, không đồng nghĩa hoàn toàn với hai kiểu giao tiếp trên. Trong hệ phân tán, độ trễ biến thiên, timeout và sự cố một phần khiến các giả định về thời gian phải được nêu rõ. Wall clock hữu ích cho timestamp, monotonic clock phù hợp để đo thời lượng, còn Lamport clock và vector clock giúp mô tả quan hệ nhân quả mà timestamp vật lý không thể bảo đảm. Thiết kế tốt cần xác định hợp đồng giao tiếp, deadline, thứ tự, acknowledgment, xử lý trùng lặp và telemetry để các thành phần phối hợp đáng tin cậy ngay cả khi mạng và máy chủ không phản hồi đúng thời điểm dự kiến.
