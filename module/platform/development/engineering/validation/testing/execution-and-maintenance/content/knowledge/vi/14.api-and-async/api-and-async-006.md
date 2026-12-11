# Kiểm soát eventual consistency và thời điểm có thể quan sát kết quả

Trong hệ thống phân tán, một thao tác ghi thành công không đồng nghĩa mọi nơi đọc dữ liệu đều thấy kết quả ngay lập tức. API có thể đã nhận lệnh, database chính đã commit, nhưng message chưa được consumer xử lý, read replica chưa bắt kịp, cache chưa bị vô hiệu hóa hoặc search index chưa cập nhật. Khoảng thời gian giữa lúc thay đổi được chấp nhận và lúc kết quả xuất hiện ở các thành phần đọc được gọi là độ trễ hội tụ của eventual consistency.

Kiểm thử các luồng bất đồng bộ vì vậy cần xác định rõ **khi nào một kết quả được xem là có thể quan sát**, kiểm tra đúng nguồn dữ liệu và chờ theo một điều kiện có giới hạn thời gian. Một test chỉ sleep một khoảng cố định rồi đọc lại thường không ổn định: nó có thể chờ quá lâu trên môi trường nhanh nhưng vẫn quá ngắn khi CI hoặc dependency bị tải cao.

Bài viết trình bày cách mô hình hóa eventual consistency, xác định điểm quan sát, thiết kế polling và timeout, kiểm tra queue/consumer/replica/cache/search index, bảo đảm idempotency và truy vết, đồng thời xây dựng test có thể phân biệt độ trễ bình thường với lỗi thực sự.

## 1. Eventual consistency là gì?

Eventual consistency là mô hình trong đó các bản sao hoặc các read model của cùng một dữ liệu có thể tạm thời khác nhau sau một lần cập nhật, nhưng sẽ hội tụ nếu không có cập nhật mới và các thao tác truyền/áp dụng thay đổi tiếp tục thành công.

Ví dụ, một khách hàng đặt hàng:

1. API nhận yêu cầu và ghi order vào database chính.
2. Transaction commit thành công.
3. Một event OrderCreated được phát vào message broker.
4. Consumer nhận event và cập nhật read model cho trang lịch sử đơn hàng.
5. Search index nhận bản ghi mới.
6. Cache của danh sách đơn hàng được làm mới hoặc hết hạn.

Ngay sau bước 2, truy vấn database chính có thể thấy order, nhưng trang lịch sử hoặc kết quả tìm kiếm chưa chắc đã thấy. Đây có thể là hành vi bình thường nếu contract cho phép độ trễ hội tụ.

### 1.1. Eventual consistency không có nghĩa chờ vô hạn

Một hệ thống có eventual consistency cần có kỳ vọng về hội tụ. Kỳ vọng đó có thể được diễn đạt bằng:

- Một điều kiện nghiệp vụ phải đạt.
- Một deadline tối đa cho luồng xử lý.
- Một watermark hoặc version cần được read model vượt qua.
- Một trạng thái cuối như COMPLETED, REJECTED hoặc FAILED.
- Một SLO về độ trễ hội tụ, thường đo bằng phân vị.

Nếu kết quả không xuất hiện trước deadline, test cần báo timeout hoặc trạng thái bất thường kèm bằng chứng. Không được coi “cuối cùng có thể sẽ xuất hiện” là lý do để chờ vô hạn.

### 1.2. Phân biệt các mức nhất quán

| Mô hình | Ý nghĩa | Hệ quả khi test |
|---|---|---|
| Strong consistency | Sau khi ghi thành công, các lần đọc theo contract thấy giá trị mới. | Có thể assert ngay trên read path được cam kết. |
| Read-after-write consistency | Client thấy thay đổi mà chính nó vừa ghi. | Cần giữ cùng session/token hoặc đọc từ nguồn bảo đảm read-your-writes. |
| Monotonic reads | Một client không quay lại phiên bản cũ hơn sau khi đã thấy phiên bản mới. | Kiểm tra cùng session và cùng routing context. |
| Causal consistency | Thay đổi có quan hệ nhân quả được quan sát theo thứ tự hợp lý. | Dùng causal token, version hoặc sequence để kiểm tra thứ tự. |
| Eventual consistency | Các bản sao hội tụ sau một khoảng trễ không cố định. | Chờ điều kiện hội tụ có deadline. |

Không nên gọi mọi hệ thống bất đồng bộ là eventual consistency. Một số luồng có strong consistency ở database chính nhưng eventual consistency ở search index; một số khác bảo đảm read-after-write nhưng không bảo đảm mọi client cùng thấy ngay.

### 1.3. Xác định contract trước khi viết test

Trước khi kiểm tra, trả lời:

- Lệnh ghi được xem là thành công ở thời điểm nào?
- Response xác nhận đã commit hay chỉ nhận yêu cầu?
- Read path nào được bảo đảm thấy thay đổi?
- Thành phần nào được phép cập nhật trễ?
- Có trạng thái trung gian nào cần theo dõi?
- Deadline hội tụ được định nghĩa ở đâu?
- Khi hết deadline, hệ thống trả trạng thái hoặc phát tín hiệu nào?

Nếu contract không rõ, test dễ tự tạo ra kỳ vọng mạnh hơn hệ thống cam kết và báo false failure.

## 2. Phân biệt accepted, committed, processed và observable

Một luồng bất đồng bộ thường có nhiều mốc thành công. Cần phân biệt các mốc đó thay vì dùng một trạng thái chung như “done”.

### 2.1. Các mốc của một thao tác

| Mốc | Ý nghĩa | Bằng chứng thường dùng |
|---|---|---|
| Accepted | API hoặc command handler đã nhận yêu cầu. | HTTP response, request ID hoặc operation ID. |
| Committed | Thay đổi trong nguồn dữ liệu chính đã commit. | Commit result, transaction ID hoặc record version. |
| Published | Event đã được broker chấp nhận. | Broker acknowledgement, message ID. |
| Consumed | Consumer đã nhận message. | Consumer log, delivery metadata, offset. |
| Processed | Consumer đã xử lý và commit kết quả. | Consumer result, aggregate version, database commit. |
| Projected | Read model hoặc search index đã cập nhật. | Projection version, document version, watermark. |
| Observable | Client đọc qua read path được chỉ định thấy kết quả theo contract. | Query/API response hoặc trạng thái nghiệp vụ. |

Các mốc có thể diễn ra rất gần nhau nhưng không đồng nghĩa. Broker acknowledgement không chứng minh consumer đã xử lý. Consumer nhận message không chứng minh database projection đã commit. Database commit không chứng minh cache đã bị vô hiệu hóa.

### 2.2. HTTP 202 và 201 cần được hiểu đúng

HTTP 202 Accepted thường có nghĩa yêu cầu đã được chấp nhận để xử lý, nhưng xử lý chưa hoàn tất. API có thể trả operation ID và URL để theo dõi trạng thái.

HTTP 201 Created cho biết một resource đã được tạo theo contract của endpoint, nhưng không tự bảo đảm mọi projection, replica hoặc search index đã cập nhật.

Test cần assert đúng ý nghĩa response. Nếu API trả 202, không nên ngay lập tức kỳ vọng search endpoint đã trả kết quả mới trừ khi contract quy định rõ.

### 2.3. Dùng operation ID và resource version

Một response tốt cho luồng bất đồng bộ thường cung cấp một hoặc nhiều định danh:

- Operation ID để theo dõi yêu cầu.
- Resource ID để đọc đối tượng nghiệp vụ.
- Correlation ID để nối các bước trong cùng luồng.
- Version/sequence để xác định thay đổi nào đã được áp dụng.
- Status URL hoặc event reference để truy vấn tiến độ.

Test nên giữ các định danh này từ response ban đầu. Tránh tìm record bằng tên hoặc dữ liệu không duy nhất vì có thể đọc nhầm kết quả của run khác.

## 3. Xác định điểm quan sát đúng

Một test chỉ có ý nghĩa nếu đọc từ đúng nguồn mà contract yêu cầu. Cùng một resource có thể có nhiều read path với độ trễ khác nhau.

### 3.1. Phân biệt nguồn dữ liệu và read model

Ví dụ:

~~~text
Command/API
    |
    v
Primary database
    |
    v
Outbox / event publisher
    |
    v
Message broker
    |
    v
Consumer
    |
    v
Read model / search index / cache
    |
    v
Query API / user interface
~~~

- Primary database thường là nguồn dữ liệu chuẩn cho thao tác ghi.
- Read model là cấu trúc tối ưu cho truy vấn, có thể được cập nhật bất đồng bộ.
- Search index là bản sao phục vụ tìm kiếm, có thể cập nhật sau consumer.
- Cache có thể giữ giá trị cũ cho đến khi invalidation hoặc TTL hoàn tất.
- UI có thể có thêm state cục bộ hoặc polling riêng.

Không dùng primary database để kết luận search endpoint đã hội tụ. Cũng không dùng search endpoint để xác nhận transaction ghi đã commit nếu search index có độ trễ.

### 3.2. Xác định observable condition

Điều kiện quan sát nên mô tả trạng thái nghiệp vụ cần đạt, ví dụ:

- Order có trạng thái CONFIRMED và version ít nhất bằng version vừa ghi.
- Projection chứa resource ID và aggregate version mới.
- Search document trả về cùng revision với command.
- Balance read model đã phản ánh transaction ID cụ thể.
- Operation status chuyển sang COMPLETED hoặc REJECTED.
- Consumer offset đã vượt qua message cần xử lý và side effect đã commit.

Tránh điều kiện quá yếu như “HTTP status là 200” nếu response chỉ xác nhận request được nhận. Tránh điều kiện quá rộng như “record count tăng một” vì record khác có thể làm count tăng.

### 3.3. Quan sát theo version thay vì chỉ theo giá trị

Nếu cùng một giá trị có thể tồn tại từ trước, chỉ kiểm tra giá trị không chứng minh lần ghi mới đã được áp dụng. Version, sequence, event ID hoặc update token giúp phân biệt.

Ví dụ, một account có trạng thái ACTIVE trước và sau một thao tác. Assert status ACTIVE không chứng minh event vừa xử lý. Có thể kiểm tra aggregate version, lastUpdated operation ID hoặc audit event liên quan.

## 4. Đo độ trễ hội tụ

Độ trễ hội tụ là khoảng thời gian từ mốc bắt đầu được chọn đến lúc điều kiện quan sát đạt. Mốc bắt đầu phải được định nghĩa nhất quán.

### 4.1. Chọn mốc bắt đầu

Có thể đo từ:

- Thời điểm API nhận command.
- Thời điểm transaction commit.
- Thời điểm broker xác nhận publish.
- Thời điểm consumer nhận message.
- Thời điểm projection bắt đầu xử lý.

Các số đo trả lời câu hỏi khác nhau. Ví dụ, từ publish acknowledgement đến projection commit đo độ trễ xử lý event; từ HTTP response đến kết quả UI đo trải nghiệm người dùng.

### 4.2. Dùng đồng hồ đơn điệu để đo duration

Để đo thời gian trôi qua trong một process, dùng monotonic clock như System.nanoTime hoặc monotonic clock của runtime, thay vì trừ hai wall-clock timestamp có thể bị điều chỉnh.

Wall clock vẫn hữu ích để đối chiếu log giữa nhiều service, nhưng cần đồng bộ thời gian và hiểu sai số clock skew. Khi cần truy vết xuyên service, ưu tiên trace timestamps cùng correlation ID và ghi rõ độ tin cậy của đồng hồ.

### 4.3. Đo phân bố, không chỉ một lần chạy

Độ trễ bất đồng bộ thay đổi theo tải, kích thước message, batch, retry và thời điểm deploy. Theo dõi:

- Median/p50.
- p90 và p95.
- p99 hoặc tail latency khi phù hợp.
- Maximum trong cửa sổ quan sát.
- Timeout rate.
- Số lần retry và dead-letter.
- Thời gian từng stage của pipeline.

Một test đơn lẻ không đủ để thiết lập SLO. Dùng lịch sử nhiều lần chạy và tải đại diện để xác định deadline.

## 5. Polling theo điều kiện với deadline

Polling là việc kiểm tra một điều kiện nhiều lần cho tới khi đạt hoặc hết deadline. Đây là kỹ thuật phổ biến để test eventual consistency.

### 5.1. Vì sao fixed sleep không ổn định?

Ví dụ:

~~~java
Thread.sleep(5000);
assertEquals("CONFIRMED", orderClient.get(orderId).status());
~~~

Cách này có hai vấn đề:

- Nếu hệ thống hội tụ trong 100 ms, test vẫn mất thêm gần 5 giây.
- Nếu hệ thống cần 8 giây do tải, test vẫn thất bại dù xử lý cuối cùng đúng.

Fixed sleep cũng không cho biết điều gì đã xảy ra trong khoảng chờ. Nếu cần chờ, hãy poll điều kiện có ý nghĩa và đặt deadline.

### 5.2. Poll với interval và timeout

Một vòng polling cần:

1. Xác định deadline tổng.
2. Đọc đúng nguồn quan sát.
3. Kiểm tra điều kiện nghiệp vụ.
4. Phân loại lỗi tạm thời và lỗi không thể retry.
5. Chờ một khoảng phù hợp trước lần đọc tiếp theo.
6. Khi hết deadline, trả lỗi có context và snapshot cuối.

Ví dụ Java tổng quát:

~~~java
long timeoutNanos = Duration.ofSeconds(20).toNanos();
long deadline = System.nanoTime() + timeoutNanos;
Duration interval = Duration.ofMillis(200);

OrderView lastSeen = null;

while (System.nanoTime() < deadline) {
    lastSeen = orderClient.get(orderId);

    if (lastSeen != null
            && lastSeen.version() >= expectedVersion
            && lastSeen.status() == OrderStatus.CONFIRMED) {
        return lastSeen;
    }

    long remaining = deadline - System.nanoTime();
    if (remaining <= 0) {
        break;
    }

    long sleepNanos = Math.min(interval.toNanos(), remaining);
    TimeUnit.NANOSECONDS.sleep(sleepNanos);
}

throw new AssertionError(
    "Order did not become observable before deadline. Last state: " + lastSeen
);
~~~

Đây là ví dụ minh họa. Trong code thực tế, cần xử lý interruption, transient network errors, response timeout và log metadata. Không bắt mọi exception rồi bỏ qua vì lỗi authentication hoặc contract có thể bị che thành timeout chung.

### 5.3. Exponential backoff và jitter

Khi nhiều test cùng polling, interval cố định có thể tạo đợt request đồng loạt. Exponential backoff tăng dần khoảng chờ:

- Lần đầu: khoảng ngắn.
- Những lần tiếp theo: tăng dần.
- Giới hạn bằng maximum interval.
- Thêm jitter ngẫu nhiên có giới hạn để phân tán request.

Ví dụ, khoảng chờ có thể tăng 100 ms, 200 ms, 400 ms, 800 ms rồi dừng ở 1 giây. Đây chỉ là ví dụ; chọn thông số theo latency và capacity thực tế.

Không dùng backoff để vượt deadline. Luôn cắt khoảng chờ theo thời gian còn lại.

### 5.4. Polling phải an toàn và không tạo side effect

Operation được poll nên là read-only. Không gửi lại command tạo order ở mỗi vòng lặp. Nếu phải retry command do response bị mất, dùng idempotency key và xác minh server xử lý lặp đúng contract.

Poll không nên tạo ra tải lớn hơn khả năng hệ thống. Dùng endpoint status nhẹ, query theo resource ID hoặc một observable condition được thiết kế riêng.

### 5.5. Phân loại lỗi trong poll

Có thể retry các lỗi tạm thời như một số network timeout hoặc response chưa có dữ liệu, nếu contract cho phép. Không retry mù quáng các lỗi:

- 401/403 do credential hoặc quyền.
- 400 do request không hợp lệ.
- 404 khi resource ID sai hoặc endpoint sai.
- Schema/contract mismatch.
- Serialization error.
- Terminal status FAILED hoặc REJECTED.

Một số API trả 404 trong giai đoạn resource chưa được tạo; chỉ retry nếu contract xác định đó là trạng thái tạm thời. Nếu không, 404 nên được xem là lỗi.

## 6. Dùng deadline xuyên suốt thay vì timeout cộng dồn

Một luồng có thể gồm nhiều bước: chờ broker, consumer, database projection và search index. Nếu mỗi bước tự đặt timeout 30 giây, tổng thời gian có thể vượt xa deadline mà người dùng hoặc CI mong đợi.

### 6.1. Truyền deadline còn lại

Đặt một deadline tổng cho scenario. Mỗi bước nhận thời gian còn lại thay vì khởi tạo timeout mới không liên quan.

~~~text
Scenario deadline: 30 seconds
  |
  +-- Wait for operation accepted: 2 seconds
  |
  +-- Wait for consumer projection: remaining budget
  |
  +-- Wait for search visibility: remaining budget
  |
  +-- Capture final evidence and cleanup
~~~

Khi một bước đã dùng phần lớn ngân sách, bước tiếp theo cần biết thời gian còn lại. Nếu hết deadline, dừng polling và thu bằng chứng.

### 6.2. Timeout của request và timeout của condition

Request timeout là giới hạn cho một lần gọi API. Condition timeout là giới hạn tổng cho tới khi điều kiện đạt. Request timeout phải ngắn hơn hoặc phù hợp với deadline tổng để một request bị treo không làm vượt quá toàn bộ ngân sách.

### 6.3. Cleanup vẫn cần thời gian

Không dùng toàn bộ job deadline cho polling. Dành một phần ngân sách để thu log, trace, trạng thái cuối và cleanup. Nếu test hết thời gian rồi process bị kill, nguyên nhân có thể bị mất và resource có thể tồn dư.

## 7. Kiểm soát luồng message broker và consumer

Message broker thường đảm nhận truyền event bất đồng bộ. Publish, delivery, processing và acknowledgement là các mốc khác nhau.

### 7.1. Publish acknowledgement không phải processing completion

Broker có thể xác nhận message đã được nhận và lưu theo durability policy. Điều đó không chứng minh consumer đã xử lý thành công.

Test cần xác định mục tiêu:

- Kiểm tra publisher gửi đúng event: xác minh broker nhận event hoặc dùng test consumer.
- Kiểm tra consumer xử lý event: xác minh side effect đã commit.
- Kiểm tra toàn bộ luồng: xác minh trạng thái cuối qua read API hoặc read model.
- Kiểm tra delivery guarantee: xác minh behavior khi redelivery, retry hoặc consumer restart.

### 7.2. Offset và acknowledgement

Với broker có offset, offset cho biết vị trí xử lý trong partition, nhưng consumer commit offset trước hay sau side effect ảnh hưởng tới khả năng mất hoặc lặp message.

Với queue acknowledgement, ack chỉ nên được gửi theo chính sách sau khi xử lý đạt yêu cầu. Nếu ack quá sớm rồi consumer crash, message có thể không được xử lý lại.

Integration test nên kiểm tra ranh giới transaction giữa việc cập nhật database và acknowledgement. Không giả định broker và database cùng một distributed transaction nếu hệ thống không triển khai cơ chế đó.

### 7.3. Consumer lag và watermark

Consumer lag cho biết consumer còn cách vị trí mới nhất của partition bao xa. Lag bằng 0 không luôn chứng minh read model đã đúng, vì message có thể được xử lý nhưng projection commit thất bại hoặc một luồng khác chưa hoàn tất.

Nếu hệ thống phát hành watermark hoặc processed offset, dùng nó cùng điều kiện dữ liệu cuối. Test nên biết partition, offset và event ID của message cần quan sát.

### 7.4. Duplicate delivery và ordering

Nhiều broker bảo đảm at-least-once delivery trong một số cấu hình, do đó consumer có thể nhận message nhiều lần. Ordering thường chỉ được bảo đảm trong một phạm vi như partition hoặc session, không nhất thiết toàn hệ thống.

Test cần xác minh:

- Consumer xử lý duplicate an toàn.
- Idempotency key hoặc event ID được dùng đúng.
- Event cũ không ghi đè version mới.
- Thứ tự event được kiểm soát theo aggregate key nếu cần.
- Poison message được retry hoặc chuyển DLQ theo policy.
- Một partition không bị test khác làm nhiễu.

## 8. Transactional outbox, inbox và idempotency

Một nguồn phổ biến của lỗi eventual consistency là transaction giữa database và broker không nguyên tử. Ứng dụng có thể commit database nhưng publish event thất bại, hoặc publish thành công nhưng transaction database rollback.

### 8.1. Transactional outbox

Transactional outbox ghi business change và event record trong cùng transaction database. Một publisher riêng đọc outbox và gửi message tới broker, sau đó đánh dấu đã publish.

~~~text
Application command
       |
       v
Database transaction
   |              |
   v              v
Business row    Outbox row
   |              |
   +---- COMMIT --+
                  |
                  v
             Outbox relay
                  |
                  v
             Message broker
                  |
                  v
               Consumer
~~~

Cách này giảm nguy cơ database commit nhưng event bị mất. Tuy nhiên relay có thể publish lặp nếu crash sau publish nhưng trước khi đánh dấu sent. Consumer vẫn cần idempotency.

### 8.2. Inbox hoặc deduplication

Consumer có thể lưu event ID đã xử lý trong cùng transaction với side effect. Nếu nhận lại event ID đó, consumer nhận diện duplicate và không áp dụng side effect lần nữa.

Test nên mô phỏng:

- Gửi cùng event hai lần.
- Consumer crash sau side effect nhưng trước ack.
- Publisher retry sau timeout không biết message đã được nhận chưa.
- Hai worker xử lý cùng event gần như đồng thời.
- Event cũ tới sau event mới.

Assert cả trạng thái cuối và số side effect. Chỉ kiểm tra response thành công có thể bỏ sót duplicate charge hoặc duplicate notification.

### 8.3. Idempotency key cho command

Nếu API hỗ trợ idempotency key, dùng key duy nhất theo scenario. Gửi lại cùng request với cùng key phải trả kết quả nhất quán theo contract, không tạo thêm resource.

Không tái sử dụng key giữa test run. Nếu key dùng chung, test có thể đọc kết quả cũ và tạo false pass.

## 9. Read replica và read-after-write consistency

Database có thể ghi vào primary và đọc từ replica. Replica thường cập nhật trễ so với primary, tùy replication mode và tải.

### 9.1. Đọc từ primary hay replica?

Nếu API cam kết read-after-write, nó có thể định tuyến lần đọc tiếp theo tới primary hoặc dùng session token để chờ replica bắt kịp. Nếu API không có cam kết này, client có thể tạm thời đọc dữ liệu cũ.

Test phải biết read endpoint nào được sử dụng. Không kiểm tra primary rồi kết luận trải nghiệm đọc qua replica cũng đã nhất quán.

### 9.2. Dùng replication position hoặc version token

Một số database cung cấp replication position, log sequence number hoặc token tương đương. Sau khi ghi, hệ thống có thể trả token; lần đọc từ replica có thể chờ tới khi replica vượt qua token đó.

Khi có cơ chế này, test nên xác minh:

- Token được tạo sau commit.
- Replica đã áp dụng ít nhất tới token.
- Read query dùng đúng replica/session.
- Timeout khi replica không bắt kịp được báo rõ.

Không tự so sánh các token của engine khác nhau như thể chúng có cùng semantics.

### 9.3. Test eventual consistency và session consistency riêng

Có thể có hai test khác nhau:

- Test read-your-writes: cùng client/session phải thấy thay đổi theo contract.
- Test eventual convergence: một read path eventual phải thấy thay đổi trước deadline.

Tách hai kỳ vọng này giúp xác định lỗi thuộc routing/session hay tốc độ hội tụ.

## 10. Cache invalidation và TTL

Cache là một read path khác có thể giữ giá trị cũ sau khi database đã cập nhật.

### 10.1. Các chiến lược cache thường gặp

- Cache-aside: ứng dụng đọc cache, cache miss thì đọc database.
- Write-through: ghi database và cache theo một cơ chế đồng bộ.
- Write-behind: cache nhận ghi trước, database cập nhật sau.
- TTL: cache entry hết hạn theo thời gian.
- Event-based invalidation: event thông báo cache xóa hoặc cập nhật key.

Mỗi chiến lược tạo một contract khác nhau về thời điểm dữ liệu mới xuất hiện.

### 10.2. Không dùng TTL dài làm lý do cho test mơ hồ

Nếu test cần kiểm tra cache invalidation, phải xác định điều kiện invalidation, key, version và deadline. Không đợi TTL dài rồi kết luận event invalidation hoạt động.

Có thể dùng cache namespace riêng hoặc key prefix theo test. Tránh flush toàn bộ cache dùng chung vì có thể ảnh hưởng test hoặc dịch vụ khác.

### 10.3. Versioned cache key

Một số hệ thống gắn version vào cache key hoặc payload. Khi resource version thay đổi, lần đọc mới sẽ không dùng entry cũ. Test có thể xác minh key/version đã đổi và response trả đúng resource version.

Nếu cache invalidation bất đồng bộ, theo dõi event ID hoặc invalidation watermark để phân biệt cache chưa được cập nhật với database chưa commit.

## 11. Search index và read model bất đồng bộ

Search engine và projection thường được cập nhật từ event stream. Chúng có thể trễ hơn database và có cách biểu diễn dữ liệu khác.

### 11.1. Kiểm tra document visibility

Sau khi tạo resource, search index có thể cần thời gian để nhận, transform và refresh segment. Test nên poll theo document ID và kiểm tra version hoặc source event ID.

Một số search engine có refresh interval hoặc refresh policy riêng. Không mặc định thao tác index đã được search ngay lập tức.

### 11.2. Phân biệt indexing với query semantics

Document đã có trong index nhưng query vẫn không tìm thấy có thể do analyzer, tokenization, stemming, filter hoặc permission. Khi điều tra, tách hai bước:

1. Xác minh document đã được index và có version đúng.
2. Xác minh query semantics trả kết quả như contract.

Nếu test chỉ kiểm tra full-text query, cần dữ liệu và analyzer configuration giống mục tiêu.

### 11.3. Projection rebuild và replay

Khi rebuild read model, consumer có thể xử lý lại toàn bộ event history. Test cần xác minh projection cuối cùng khớp nguồn dữ liệu chuẩn, xử lý duplicate và giữ đúng version. Lưu snapshot/replay offset và projection revision để có thể tái lập.

## 12. Event ordering, causality và thời gian

Hệ thống bất đồng bộ có nhiều đồng hồ và thứ tự xử lý. Timestamp không phải lúc nào cũng đủ để xác định event nào mới hơn.

### 12.1. Phân biệt các loại thời gian

- Event time: thời điểm sự kiện xảy ra theo nguồn.
- Ingestion time: thời điểm broker hoặc pipeline nhận event.
- Processing time: thời điểm consumer xử lý.
- Commit time: thời điểm thay đổi được commit.
- Observation time: thời điểm read path thấy kết quả.

Các thời điểm có thể lệch nhau do network, queueing và clock skew. Ghi rõ timestamp nào được dùng để đo latency.

### 12.2. Dùng sequence/version cho thứ tự

Nếu hai event cùng aggregate có thứ tự quan trọng, dùng aggregate version, sequence hoặc broker partition ordering. Không chỉ so sánh wall-clock timestamp vì clock skew hoặc timestamp độ chính xác thấp có thể đảo thứ tự.

Consumer nên có chính sách cho event cũ, event trùng và event đến sai thứ tự. Test nên tạo các trường hợp đó có chủ đích.

### 12.3. Causal chain

Một command có thể tạo event A, event A kích hoạt service B tạo event B, rồi projection C cập nhật. Dùng correlation ID, causation ID, trace ID và event ID để liên kết chuỗi. Test có thể chờ điều kiện cuối, nhưng khi timeout phải biết bước nào chưa hoàn tất.

## 13. Kiểm thử negative condition và trạng thái không xuất hiện

Kiểm tra “không có kết quả” khó hơn kiểm tra “đã có kết quả”. Một truy vấn rỗng ngay lúc này không chứng minh event sẽ không xuất hiện sau đó.

### 13.1. Không assert absence quá sớm

Ví dụ, test gửi yêu cầu hủy order và ngay lập tức kiểm tra notification chưa được gửi. Notification có thể được gửi sau vài trăm mili giây. Một lần đọc không thấy không chứng minh hệ thống không gửi.

Nếu contract có deadline hoặc terminal state, chờ đến khi luồng đạt trạng thái cuối rồi xác minh side effect không xảy ra. Nếu không có tín hiệu kết thúc, cần xác định một observation window có ý nghĩa.

### 13.2. Phân biệt absence với delayed visibility

Có thể kiểm tra:

- Operation đã chuyển sang trạng thái terminal.
- Consumer đã xử lý tới watermark liên quan.
- Event đã bị từ chối hoặc đưa vào DLQ.
- Projection version đã vượt qua version của command.
- Không có record trong nguồn authoritative sau khi xử lý hoàn tất.

Không dùng thời gian chờ tùy tiện như bằng chứng tuyệt đối cho sự vắng mặt.

### 13.3. Negative test cần quan sát cả side effect

Một command bị từ chối có thể không tạo order nhưng vẫn tạo audit event. Xác định side effect nào bị cấm và side effect nào được phép. Test cần kiểm tra đúng contract thay vì assert toàn bộ hệ thống không phát sinh event.

## 14. Xây dựng test bất đồng bộ ổn định

Test ổn định cần cô lập dữ liệu, dùng condition polling, quản lý deadline và thu thập trạng thái trung gian.

### 14.1. Tạo dữ liệu riêng theo test run

Mỗi scenario nên có:

- Run ID và test ID.
- Resource ID hoặc aggregate ID riêng.
- Correlation ID.
- Idempotency key riêng.
- Event ID hoặc operation ID.
- Namespace/topic/partition khi cần.

Không dùng email, order number hoặc key cố định dùng chung giữa nhiều pipeline nếu test có thể chạy song song.

### 14.2. Chờ đúng điều kiện và đúng nguồn

Ví dụ test tạo order rồi chờ projection:

~~~text
1. Generate unique order ID and correlation ID.
2. Submit command once with an idempotency key.
3. Capture operation ID and expected aggregate version.
4. Poll order status endpoint until terminal/expected state.
5. Poll read model until the expected version is visible.
6. Assert business fields and event linkage.
7. On timeout, capture trace, consumer state and last observed version.
8. Cleanup resources owned by this test.
~~~

Từng bước cần có timeout con trong deadline tổng. Không gửi lại command trong vòng polling.

### 14.3. Dùng fake clock và scheduler trong unit test

Unit test cho retry/backoff hoặc timeout logic không nên chờ thời gian thực nếu không cần. Inject clock và scheduler để test có thể điều khiển thời gian và xác minh số lần retry.

Tuy nhiên, fake clock không xác minh được broker, replica hoặc cache thật. Cần integration test riêng cho những behavior phụ thuộc hệ thống ngoài.

### 14.4. Phân tầng test

| Tầng | Dependency | Điều cần xác minh |
|---|---|---|
| Unit | Fake broker, fake clock, in-memory projection. | Logic retry, state machine, timeout, deduplication. |
| Component | Một service và database/broker test. | Transaction, outbox, consumer, schema. |
| Integration | Nhiều service và dependency thật hoặc container. | Luồng event, read model, cache/index convergence. |
| End-to-end | Hệ thống gần mục tiêu. | Trải nghiệm người dùng và deadline hội tụ. |
| Resilience | Fault injection có kiểm soát. | Redelivery, restart, lag, timeout, recovery. |

Không cần dùng toàn bộ stack cho mọi test. Chọn tầng phù hợp với contract và rủi ro.

## 15. Xử lý flaky test và failure classification

Flaky test thường xuất hiện khi test phụ thuộc vào timing, shared state, tải hoặc thứ tự xử lý không được kiểm soát.

### 15.1. Nguyên nhân phổ biến

- Fixed sleep quá ngắn hoặc quá dài.
- Poll endpoint sai read path.
- Polling quá dày làm tăng tải.
- Consumer hoặc replica chưa sẵn sàng.
- Test dùng chung resource ID hoặc idempotency key.
- Event duplicate hoặc out-of-order không được xử lý.
- Deadline của từng bước cộng dồn vượt deadline job.
- Cleanup xóa dữ liệu khi consumer vẫn đang xử lý.
- Retry che lỗi thực hoặc tạo duplicate side effect.
- Clock skew khiến test so sánh timestamp sai.

### 15.2. Phân loại timeout

Khi hết deadline, không chỉ ghi “expected state not found”. Ghi:

- Operation ID và correlation ID.
- Expected state/version.
- Last observed state/version.
- Read endpoint hoặc source được poll.
- Elapsed time và số lần poll.
- Consumer lag/offset hoặc projection watermark nếu có.
- Error gần nhất và retry history.
- Trace/log liên quan.
- Trạng thái cleanup.

### 15.3. Phân biệt chậm bình thường và lỗi xử lý

Có thể phân loại:

- **Transient delay:** điều kiện cuối đạt sau khoảng trễ trong giới hạn.
- **Backlog:** queue lag tăng, consumer vẫn xử lý nhưng chậm.
- **Stuck processing:** offset/watermark không tiến triển.
- **Poison message:** một message liên tục thất bại hoặc vào DLQ.
- **Routing mismatch:** dữ liệu đã có ở nguồn chính nhưng read path vẫn đọc replica/cache cũ.
- **Permanent failure:** operation ở terminal state thất bại hoặc contract violation.
- **Test setup failure:** dependency, fixture hoặc cấu hình chưa sẵn sàng.

Không tự động tăng timeout cho mọi trường hợp. Backlog có thể là vấn đề capacity; stuck consumer cần điều tra; routing mismatch cần xem consistency contract.

### 15.4. Retry chỉ là dữ liệu chẩn đoán

Nếu test pass sau retry, vẫn ghi nhận lần thử trước thất bại. Tỷ lệ pass cuối cùng không phản ánh đầy đủ flakiness. Theo dõi first-attempt failure rate, số retry và độ trễ từng attempt.

## 16. Observability và bằng chứng cho luồng eventual consistency

Để biết một thay đổi đang ở đâu trong pipeline, cần liên kết dữ liệu qua các service.

### 16.1. Metadata nên thu thập

- Run ID, test ID và attempt ID.
- Operation ID, resource ID và aggregate version.
- Correlation ID, causation ID, trace ID và span ID.
- Event ID, event type và schema version.
- Broker topic/partition/offset hoặc queue delivery ID.
- Consumer group, retry count và DLQ reference.
- Database transaction/commit metadata phù hợp.
- Projection version hoặc watermark.
- Cache key version hoặc invalidation event ID.
- Read endpoint và last observed value.
- Start/commit/processed/observed timestamps.

Không thu thập token, password hoặc payload nhạy cảm vào log. Redaction và retention phải áp dụng cả với trace và event capture.

### 16.2. Trace xuyên service

Trace giúp nối command, publish, consume và projection. Nếu mỗi service tạo trace mới mà không truyền context, cần correlation ID hoặc link giữa trace để điều tra.

Khi timeout, lưu trace link và các span còn thiếu. Một trace dừng sau publish có thể chỉ ra consumer chưa nhận event; trace có consumer span nhưng thiếu projection commit có thể chỉ ra lỗi ở bước xử lý.

### 16.3. Metrics về độ trễ và backlog

Theo dõi:

- Publish-to-consume latency.
- Consume-to-commit latency.
- Command-to-observable latency.
- Queue depth và consumer lag.
- Retry và DLQ rate.
- Projection freshness.
- Cache invalidation delay.
- Replica lag.
- Timeout và stale-read rate.

Định nghĩa metric với mốc bắt đầu/kết thúc rõ ràng. Không so sánh hai latency được đo từ hai mốc khác nhau.

## 17. Ví dụ thực tế: tạo order và chờ lịch sử đơn hàng cập nhật

Giả sử API tạo order trả HTTP 202 cùng operation ID. Database chính lưu order, outbox relay publish OrderCreated, consumer cập nhật order history projection và search index.

Test nên làm như sau:

1. Sinh customer ID, order ID, correlation ID và idempotency key riêng.
2. Gửi command tạo order đúng một lần.
3. Xác minh response là Accepted và lưu operation ID.
4. Poll operation endpoint tới trạng thái terminal hoặc trạng thái xử lý đã cam kết.
5. Poll order history endpoint tới khi order ID và aggregate version mong đợi xuất hiện.
6. Kiểm tra các trường nghiệp vụ như amount, currency và customer ID.
7. Nếu test search, chờ riêng search document xuất hiện và kiểm tra query semantics.
8. Nếu hết deadline, thu trace, event ID, consumer lag, projection version và last observed response.
9. Cleanup namespace sau khi lưu bằng chứng cần thiết.

Không giả định operation status COMPLETED đồng nghĩa search index đã refresh nếu contract không cam kết điều đó. Có thể cần hai observable condition và hai deadline con trong một deadline scenario chung.

## 18. Quy trình vận hành và checklist

### Trước khi chạy

- [ ] Contract xác định rõ accepted, committed, processed và observable.
- [ ] Read path cần kiểm tra đã được chỉ định.
- [ ] Observable condition dựa trên resource ID/version/event ID cụ thể.
- [ ] Deadline tổng và timeout request được xác định.
- [ ] Polling có interval/backoff và giới hạn tải.
- [ ] Run ID, correlation ID và idempotency key riêng được tạo.
- [ ] Broker, consumer, replica, cache và projection readiness đã được kiểm tra.
- [ ] Dữ liệu test được cô lập theo run/worker.

### Trong khi chạy

- [ ] Command chỉ được gửi theo chính sách idempotency.
- [ ] Poll chỉ đọc và không tạo side effect.
- [ ] Polling dùng monotonic deadline.
- [ ] Lỗi retryable và non-retryable được phân biệt.
- [ ] Read path và version cuối cùng được ghi.
- [ ] Trace, event ID, offset/watermark và attempt được liên kết.
- [ ] Deadline còn lại được truyền qua các bước.

### Sau khi chạy

- [ ] Test report phân biệt timeout, terminal failure và setup failure.
- [ ] Last observed state và bằng chứng trung gian được lưu.
- [ ] First-attempt failure và retry count được ghi.
- [ ] Cleanup chỉ xóa resource thuộc test.
- [ ] Artifact đã redaction và tuân thủ retention.
- [ ] Độ trễ hội tụ được đo theo đúng mốc.
- [ ] Khác biệt giữa primary, replica, cache và projection được ghi rõ.

## Kết luận

Kiểm soát eventual consistency bắt đầu bằng việc xác định contract: thao tác được chấp nhận, commit, xử lý và quan sát ở những thời điểm nào; read path nào có thể trễ; và điều kiện nào chứng minh thay đổi đã hội tụ. Test cần poll điều kiện nghiệp vụ có deadline, dùng đúng nguồn quan sát, không dựa vào fixed sleep và không gửi lặp command trong lúc chờ.

Với message broker, replica, cache và search index, cần theo dõi version, offset, watermark và event lineage để biết thay đổi đang ở đâu. Idempotency, namespace riêng, correlation ID và trace giúp xử lý duplicate, retry và lỗi bất đồng bộ. Khi report giữ được trạng thái cuối, thời gian hội tụ và bằng chứng của từng stage, nhóm có thể phân biệt độ trễ bình thường với lỗi xử lý, giảm flaky test và duy trì kết quả có thể tái lập trong CI/CD.
