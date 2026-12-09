# Toán tử luồng, trạng thái trung gian và khả năng hợp thành

Một luồng dữ liệu (stream) là chuỗi phần tử được xử lý khi chúng xuất hiện hoặc khi hệ thống đọc chúng từ một nguồn. Ta thường mô tả luồng bằng cách nối các toán tử như map, filter, flatMap, group, window và aggregate. Mỗi toán tử nhận một luồng hoặc một giá trị, áp dụng quy tắc lên dữ liệu rồi tạo đầu ra cho bước kế tiếp. Cách mô tả này giúp tập trung vào phép biến đổi mong muốn thay vì viết vòng lặp và quản lý từng bước lấy phần tử.

Tuy nhiên, không phải toán tử nào cũng chỉ nhìn phần tử hiện tại. map và filter thường xử lý từng phần tử độc lập; distinct cần nhớ những giá trị đã gặp; aggregate cần giữ bộ tích lũy; window cần giữ các phần tử thuộc cửa sổ đang mở. Trạng thái trung gian của những toán tử này ảnh hưởng tới bộ nhớ, độ trễ, khả năng chạy song song, khôi phục sau lỗi và cách kết hợp các bước.

Muốn hợp thành pipeline đúng, cần hiểu mỗi toán tử nhận kiểu dữ liệu nào, tạo kiểu nào, giữ trạng thái gì, có bảo toàn thứ tự không và cần bao nhiêu dữ liệu trước khi phát kết quả. Bài viết trình bày các nhóm toán tử, mô hình trạng thái, các quy tắc hợp thành có điều kiện, khác biệt giữa stream hữu hạn và vô hạn, cùng cách kiểm thử và tối ưu pipeline mà không làm thay đổi semantics.

## 1. Mô hình một luồng và một toán tử

Có thể xem stream là một dãy phần tử:

\[
S = (x_1, x_2, x_3, \ldots)
\]

Một toán tử biến đổi luồng có dạng khái niệm:

\[
T : Stream<A> \rightarrow Stream<B>
\]

Ví dụ, toán tử map nhận một hàm từ A sang B và áp dụng hàm đó cho từng phần tử:

\[
map(f)(S) = (f(x_1), f(x_2), f(x_3), \ldots)
\]

Toán tử filter nhận predicate và giữ lại phần tử thỏa điều kiện:

\[
filter(p)(S) = (x_i \mid p(x_i) = true)
\]

Đây là mô hình logic. Một engine thực tế có thể xử lý theo batch, theo từng event, theo partition hoặc song song; nó có thể trì hoãn việc chạy cho đến khi có terminal operation hoặc có đủ dữ liệu trong cửa sổ.

### 1.1. Stream hữu hạn và vô hạn

- **Stream hữu hạn:** có điểm kết thúc xác định, ví dụ danh sách trong bộ nhớ hoặc file đã đọc hết.
- **Stream vô hạn:** tiếp tục phát dữ liệu, ví dụ sensor, log, sự kiện giao dịch hoặc message queue.

Một phép toán như sort toàn bộ luồng cần biết tất cả phần tử, nên phù hợp với stream hữu hạn hoặc một cửa sổ hữu hạn. Một phép toán map có thể xử lý từng phần tử ngay khi nó đến và thường phù hợp với stream vô hạn.

### 1.2. Toán tử không nhất thiết phát một phần tử cho mỗi đầu vào

map thường tạo một đầu ra cho mỗi đầu vào. filter có thể tạo ít đầu ra hơn. flatMap có thể tạo không, một hoặc nhiều đầu ra cho mỗi phần tử. aggregate có thể giữ nhiều đầu vào rồi chỉ phát một kết quả.

Vì vậy, khi kết hợp toán tử, đừng giả định số lượng phần tử được bảo toàn.

## 2. Phân loại toán tử theo vai trò

Một pipeline có thể chia thành các nhóm:

| Nhóm | Toán tử thường gặp | Tác dụng |
|---|---|---|
| Nguồn (source) | from, read, subscribe | Tạo luồng từ collection, file, broker hoặc API |
| Biến đổi (transform) | map, flatMap, cast | Thay đổi hình dạng hoặc số lượng phần tử |
| Lọc (selection) | filter, takeWhile, dropWhile | Chọn phần tử theo điều kiện |
| Kết hợp (combination) | concat, merge, zip, join | Kết hợp nhiều luồng |
| Sắp xếp và loại trùng | sorted, distinct | Thiết lập thứ tự hoặc loại phần tử lặp |
| Tổng hợp (aggregation) | count, sum, reduce, collect | Gom nhiều phần tử thành kết quả |
| Theo thời gian | window, debounce, timeout | Nhóm hoặc điều khiển event theo thời gian |
| Đầu ra (sink) | collect, write, publish, subscribe | Quan sát hoặc ghi kết quả |

Tên và semantics chính xác phụ thuộc API. Ví dụ Java Stream có sorted và distinct, còn một engine stream phân tán có thể cung cấp window, watermark, checkpoint và state store.

## 3. Stateless và stateful operators

Một khác biệt quan trọng là toán tử có cần nhớ dữ liệu từ lần xử lý trước hay không.

### 3.1. Stateless operator

Toán tử stateless xử lý mỗi phần tử dựa trên phần tử đó và context cố định. Nó không cần giữ lịch sử các phần tử trước.

Ví dụ:

~~~java
events.stream()
        .map(Event::amount)
        .filter(amount -> amount.signum() > 0)
        .toList();
~~~

Mỗi event được ánh xạ thành amount; mỗi amount được kiểm tra độc lập. Nếu hàm map và predicate thuần, engine có thể xử lý từng phần tử riêng, chia batch hoặc chạy song song trong giới hạn của API.

### 3.2. Stateful operator

Toán tử stateful cần giữ thông tin qua nhiều phần tử hoặc qua một khoảng thời gian.

Ví dụ:

- distinct lưu tập giá trị đã gặp;
- running sum lưu tổng hiện tại;
- count lưu số phần tử đã nhận;
- groupBy lưu trạng thái cho từng key;
- window lưu phần tử hoặc aggregate của các cửa sổ chưa đóng;
- join giữa hai stream lưu dữ liệu đang chờ phía còn lại.

Stateful operator làm tăng chi phí bộ nhớ và có thể cần cơ chế hết hạn, checkpoint hoặc phục hồi.

### 3.3. Một toán tử có thể vừa nhận dữ liệu vừa cập nhật state

Một phép đếm theo khách hàng có thể nhận event, cập nhật counter của khách hàng đó và phát count mới:

~~~text
keyBy(customerId)
  -> update count for customer
  -> emit customerId and count
~~~

Kết quả của event hiện tại phụ thuộc vào các event trước có cùng key. Đó là state trung gian của operator.

## 4. Trạng thái trung gian của toán tử

Ta có thể mô tả một toán tử stateful bằng:

\[
(input, state) \rightarrow (output, newState)
\]

Ví dụ running sum:

\[
(x, s) \rightarrow (s+x, s+x)
\]

Trong đó s là tổng trước khi nhận phần tử x. Toán tử phát tổng mới và lưu tổng mới làm state cho lần tiếp theo.

### 4.1. State phải có ý nghĩa rõ ràng

Với mỗi state, hãy ghi:

- state đại diện cho điều gì;
- được tạo khi nào;
- được cập nhật bởi event nào;
- được xóa khi nào;
- có thể khôi phục từ đâu;
- có giới hạn kích thước không.

Nếu không biết lúc nào state kết thúc, pipeline có thể tăng bộ nhớ không giới hạn.

### 4.2. State theo key

Một aggregate toàn cục giữ một state cho toàn stream. Một aggregate theo key giữ nhiều state:

~~~text
customer-A -> count = 12
customer-B -> count = 4
customer-C -> count = 27
~~~

Số lượng key có thể tăng theo thời gian. Cần cân nhắc TTL, eviction hoặc quy tắc đóng key khi không còn dữ liệu liên quan.

### 4.3. State không nhất thiết là bản sao của mọi event

Một cửa sổ có thể giữ toàn bộ event hoặc chỉ giữ accumulator như count, sum, min và max. Nếu phép tổng hợp có thể cập nhật tăng dần, lưu accumulator thường tiết kiệm bộ nhớ hơn. Nếu cần truy vấn lại từng event hoặc xử lý event đến muộn, có thể phải giữ thêm dữ liệu gốc.

## 5. map: biến đổi từng phần tử

map áp dụng một hàm lên từng phần tử:

~~~java
List<BigDecimal> amounts = events.stream()
        .map(Event::amount)
        .toList();
~~~

### 5.1. Điều kiện hợp thành map

Nếu f biến đổi A thành B và g biến đổi B thành C, ta có thể nối:

\[
map(g)(map(f)(S))
\]

và tương đương với:

\[
map(g \circ f)(S)
\]

Cụ thể, với pipeline:

~~~java
stream.map(f).map(g)
~~~

có thể thay bằng:

~~~java
stream.map(x -> g.apply(f.apply(x)))
~~~

Kết quả theo từng phần tử tương đương nếu f và g đều xác định trên miền dữ liệu, không có side effect quan sát được và không thay đổi thứ tự hoặc cách xử lý exception.

### 5.2. map có thể đổi kiểu dữ liệu

~~~java
Stream<Event> events = ...;
Stream<Money> totals = events.map(Event::amount);
~~~

Kiểu đầu ra của bước trước phải khớp kiểu đầu vào của bước sau. Kiểu tường minh giúp phát hiện sai lệch ở compile time.

### 5.3. Không giấu I/O trong map

Nếu map gọi dịch vụ từ xa để tra cứu từng phần tử, nó không còn là phép biến đổi thuần. Khi đó cần cân nhắc concurrency limit, timeout, retry, cache và cách xử lý lỗi. Nên biểu diễn I/O thành bước effect riêng để semantics của pipeline dễ hiểu.

## 6. filter: chọn phần tử theo predicate

filter giữ lại phần tử thỏa predicate:

~~~java
events.stream()
        .filter(event -> event.amount().signum() > 0)
        .filter(event -> event.status() == Status.CONFIRMED)
        .toList();
~~~

### 6.1. Hai filter thuần có thể kết hợp

Với predicate thuần p và q:

\[
filter(q)(filter(p)(S)) = filter(x \rightarrow p(x) \land q(x))(S)
\]

Tập phần tử cuối cùng giống nhau nếu cả hai predicate đánh giá cùng một snapshot và không có side effect. Thứ tự p và q có thể ảnh hưởng chi phí vì predicate rẻ hơn hoặc chọn lọc hơn có thể loại nhiều phần tử sớm hơn.

### 6.2. Short-circuit và lỗi

Khi kết hợp predicate bằng AND, vế phải có thể không được gọi nếu vế trái false. Nếu predicate có side effect hoặc ném exception, đổi thứ tự có thể thay đổi hành vi quan sát được.

### 6.3. filter không phải validation toàn bộ

filter loại phần tử không đạt điều kiện. Nếu cần báo lý do từng phần tử bị từ chối, hãy dùng một bước phân loại trả về kết quả gồm accepted và rejected, hoặc thu thập diagnostic riêng.

## 7. flatMap: mở rộng một phần tử thành nhiều phần tử

flatMap ánh xạ mỗi phần tử thành một stream con rồi nối các stream con lại:

~~~java
orders.stream()
        .flatMap(order -> order.items().stream())
        .toList();
~~~

Một đơn hàng có nhiều item; flatMap tạo một luồng phẳng chứa toàn bộ item của các đơn hàng.

### 7.1. map và flatMap khác nhau

map có thể tạo Stream<List<Item>> nếu hàm trả về danh sách. flatMap làm phẳng thành Stream<Item>.

### 7.2. Hợp thành flatMap

Với các hàm trả về stream, flatMap có thể nối pipeline lồng nhau mà không tạo stream lồng nhiều tầng. Các luật hợp thành chỉ giữ nguyên khi hàm ánh xạ có semantics xác định và việc mở/đóng stream con được quản lý đúng.

### 7.3. Thứ tự của stream con

Với stream tuần tự có encounter order, flatMap thường nối các phần tử theo thứ tự nguồn và thứ tự từng stream con. Với nguồn không có encounter order hoặc xử lý song song, không nên giả định thứ tự hoàn tất tác vụ.

## 8. distinct và sorted: các phép toán cần trạng thái hoặc nhìn trước

### 8.1. distinct

distinct loại phần tử trùng nhau. Để biết một phần tử đã xuất hiện hay chưa, operator cần nhớ các giá trị trước đó.

~~~java
events.stream()
        .map(Event::customerId)
        .distinct()
        .toList();
~~~

Với stream hữu hạn, tập giá trị có thể giữ đến hết pipeline. Với stream vô hạn có vô số customer id khác nhau, state có thể tăng mãi nếu không có phạm vi hoặc chính sách hết hạn.

### 8.2. sorted

sorted thường cần nhìn toàn bộ dữ liệu đầu vào trước khi phát phần tử đầu tiên theo thứ tự toàn cục. Vì vậy, nó cần buffering và không phù hợp để sắp xếp toàn bộ stream vô hạn.

Nếu chỉ cần top N, có thể dùng thuật toán hoặc operator top-N chuyên dụng giữ cấu trúc dữ liệu giới hạn thay vì sort toàn bộ. Kết quả vẫn cần định nghĩa tie-breaker ổn định.

### 8.3. Đổi vị trí có thể đổi kết quả

~~~java
stream.distinct().limit(10)
~~~

khác với:

~~~java
stream.limit(10).distinct()
~~~

Trường hợp đầu lấy tối đa 10 giá trị khác nhau đầu tiên; trường hợp sau chỉ xét 10 phần tử đầu rồi mới loại trùng. Đây là khác biệt về semantics, không chỉ hiệu năng.

## 9. reduce và aggregate

reduce kết hợp nhiều phần tử thành một giá trị:

\[
reduce : (S, A) \rightarrow S
\]

Ví dụ tính tổng:

~~~java
BigDecimal total = events.stream()
        .map(Event::amount)
        .reduce(BigDecimal.ZERO, BigDecimal::add);
~~~

### 9.1. Identity và associativity

Với phép kết hợp ⊕ và giá trị identity e:

\[
e \oplus x = x,\quad x \oplus e = x
\]

Nếu phép kết hợp có tính kết hợp:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

engine có thể chia dữ liệu thành partition, tính từng phần rồi kết hợp kết quả mà không làm thay đổi semantics.

### 9.2. Parallel reduction

Parallel reduction chỉ an toàn khi accumulator/combiner tuân theo hợp đồng của API. Một phép trừ không có tính kết hợp, nên chia nhóm có thể cho kết quả khác:

~~~text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
~~~

Không dùng phép reduce song song với combiner tùy tiện chỉ vì code compile.

### 9.3. Mutable reduction và collector

Khi gom vào collection mutable, Java Stream thường dùng collect với Collector thay vì reduce. Collector mô tả supplier, accumulator, combiner và finisher; các thành phần này phải thỏa quy tắc để parallel collect an toàn.

## 10. Window: tạo phạm vi hữu hạn trên stream vô hạn

Window chia stream thành các nhóm phần tử theo thời gian hoặc số lượng. Đây là cách biến một luồng vô hạn thành các đơn vị tổng hợp hữu hạn.

### 10.1. Tumbling window

Tumbling window có độ dài cố định và không chồng lấn:

~~~text
|------ W1 ------|------ W2 ------|------ W3 ------|
0               5               10              15 minutes
~~~

Ví dụ tính doanh thu mỗi 5 phút. Mỗi event thuộc một cửa sổ theo timestamp đã chọn.

### 10.2. Sliding window

Sliding window có kích thước và bước trượt riêng, nên các cửa sổ có thể chồng lấn:

~~~text
|------ W1 ------|
       |------ W2 ------|
              |------ W3 ------|
~~~

Ví dụ tổng doanh thu của 10 phút gần nhất, cập nhật mỗi phút. Một event có thể thuộc nhiều cửa sổ.

### 10.3. Session window

Session window nhóm hoạt động liên tiếp của một key. Một khoảng im lặng đủ dài sẽ kết thúc session. Nếu event mới đến trong khoảng cho phép, cửa sổ có thể được mở rộng hoặc gộp với session trước.

### 10.4. Window là stateful

Engine phải giữ state của cửa sổ đang mở, xác định khi nào đóng, phát kết quả và dọn state. Với cửa sổ chồng lấn, một event có thể được đưa vào nhiều state.

## 11. Event time và processing time trong toán tử theo thời gian

Một event thường có ít nhất hai mốc thời gian:

- **Event time:** thời điểm sự kiện thực sự xảy ra theo timestamp của dữ liệu.
- **Processing time:** thời điểm hệ thống xử lý event.

Hai mốc có thể khác nhau do mạng chậm, queue backlog, retry hoặc thiết bị gửi dữ liệu trễ.

### 11.1. Chọn clock ảnh hưởng semantics của window

Nếu window theo processing time, event được nhóm theo lúc hệ thống nhận/xử lý. Nếu window theo event time, event được nhóm theo lúc sự kiện xảy ra. Cùng một event có thể thuộc cửa sổ khác nhau tùy clock.

### 11.2. Watermark

Watermark là tín hiệu tiến độ cho biết engine tin rằng phần lớn event time trước một mốc đã đến. Nó cho phép engine quyết định khi nào có thể đóng cửa sổ event-time, dù vẫn có khả năng event rất trễ xuất hiện sau đó.

Watermark là một ước lượng tiến độ, không phải bằng chứng tuyệt đối rằng không còn event cũ.

### 11.3. Late events

Event đến sau khi cửa sổ đã được phát kết quả có thể được:

- bỏ qua;
- đưa vào side output;
- cập nhật kết quả đã phát nếu hệ thống cho phép correction;
- xử lý trong một khoảng allowed lateness.

Chính sách này là một phần semantics của pipeline và cần được ghi rõ.

## 12. Keyed stream và partition

keyBy hoặc groupByKey phân chia stream theo khóa:

~~~text
Event(customer=A) -> partition A
Event(customer=B) -> partition B
Event(customer=A) -> partition A
~~~

Các event cùng key thường được xử lý với cùng state để cập nhật count, balance hoặc trạng thái nghiệp vụ.

### 12.1. Key quyết định phạm vi state

Nếu aggregate theo customer, state phải được tách theo customer. Nếu key không ổn định hoặc có quá nhiều giá trị, hệ thống có thể tạo lượng state lớn.

### 12.2. Partitioning và thứ tự

Một hệ thống có thể bảo đảm thứ tự trong một partition hoặc theo key, nhưng không nhất thiết bảo đảm thứ tự toàn cục giữa mọi partition. Nếu nghiệp vụ cần thứ tự theo account, hãy partition theo account và kiểm tra semantics của broker/engine.

### 12.3. Key thay đổi

Nếu một event thay đổi key của entity, state cũ và state mới cần được di chuyển hoặc cập nhật theo quy tắc rõ ràng. Nếu không, các event cùng entity có thể bị phân tán sang hai state khác nhau.

## 13. Join giữa các luồng

Join kết hợp dữ liệu từ hai stream theo key hoặc điều kiện. Với stream vô hạn, engine không thể giữ mọi event mãi mãi mà không có giới hạn.

Ví dụ:

~~~text
OrderCreated(customerId, orderId)
PaymentReceived(customerId, orderId, amount)
  -> join by orderId
  -> OrderWithPayment
~~~

### 13.1. Join cần state hai phía

Engine giữ event đang chờ phía còn lại. Khi event tương ứng đến, nó tạo kết quả và có thể xóa phần state đã dùng.

### 13.2. Temporal join

Một temporal join có thể yêu cầu hai event xảy ra trong khoảng thời gian cho phép. Điều kiện thời gian giúp giới hạn state và loại kết quả không còn liên quan.

### 13.3. Xử lý event thiếu phía đối ứng

Nếu payment không đến, order có thể vẫn nằm trong state chờ. Cần timeout hoặc expiry để tạo kết quả unmatched, cảnh báo hoặc dọn state.

## 14. Hợp thành toán tử theo kiểu dữ liệu

Mỗi operator có input và output type. Ta có thể xem pipeline như một chuỗi hàm:

\[
Stream<A> \xrightarrow{T_1} Stream<B>
\xrightarrow{T_2} Stream<C>
\]

Việc ghép hợp lệ cần output type của T1 tương thích input type của T2.

Ví dụ:

~~~java
Function<Event, Money> toAmount = Event::amount;
Predicate<Money> positive = amount -> amount.signum() > 0;
Function<Money, BigDecimal> toDecimal = Money::value;
~~~

Luồng có thể được mô tả:

~~~java
events.stream()
        .map(toAmount)
        .filter(positive)
        .map(toDecimal)
        .toList();
~~~

### 14.1. Kiểu làm rõ hợp đồng

Nếu một bước trả Result, Optional, Either hoặc CompletionStage, bước sau cần hiểu wrapper đó. Không thể coi Result<Order, Error> là Order mà không xử lý nhánh lỗi.

### 14.2. Không làm mất thông tin lỗi khi compose

Một phép map có thể biến đổi giá trị thành công nhưng giữ nguyên lỗi. Một flatMap có thể nối bước tiếp theo có khả năng thất bại. Chọn combinator đúng để lỗi đi theo pipeline có chủ đích.

## 15. Luật hợp thành và điều kiện áp dụng

Không phải mọi phép biến đổi đều có thể hoán đổi hoặc gộp tùy ý. Một số luật hữu ích:

| Luật | Điều kiện | Ý nghĩa |
|---|---|---|
| map(g) sau map(f) = map(g ∘ f) | Hàm thuần, cùng semantics lỗi | Có thể gộp hai phép map |
| filter(p) sau filter(q) = filter(p AND q) | Predicate thuần trên cùng snapshot | Có thể gộp điều kiện |
| flatMap có tính kết hợp | Hàm tạo stream có semantics ổn định | Có thể thay đổi cách nhóm pipeline lồng |
| reduce song song | Identity và combiner đúng luật | Có thể chia partition |
| đổi filter trước/sau map | Chỉ khi predicate được chuyển đổi tương đương | Không thể đổi tùy tiện |
| đổi limit và sorted | Không tương đương nói chung | Thay đổi tập phần tử được giữ |
| đổi window và aggregate | Phụ thuộc semantics window | Có thể thay đổi phạm vi tổng hợp |

### 15.1. Gộp map

~~~java
stream.map(f).map(g)
~~~

có thể gộp thành:

~~~java
stream.map(x -> g.apply(f.apply(x)))
~~~

Điều này có thể giảm số lớp trung gian hoặc giúp compiler tối ưu. Nhưng nếu f hoặc g có side effect, việc gộp có thể thay đổi thời điểm hoặc số lần gọi.

### 15.2. Gộp filter

~~~java
stream.filter(p).filter(q)
~~~

có thể biểu diễn thành:

~~~java
stream.filter(x -> p.test(x) && q.test(x))
~~~

Kết quả logic tương đương với predicate thuần. Short-circuit vẫn tồn tại: q chỉ được gọi khi p đúng.

### 15.3. map và filter không tự giao hoán

~~~java
stream.map(f).filter(q)
~~~

lọc trên giá trị sau khi biến đổi. Đổi thành filter trước map cần predicate p trên kiểu đầu vào sao cho:

\[
p(x) = q(f(x))
\]

Nếu không có predicate tương đương, đổi thứ tự sẽ thay đổi kết quả.

## 16. Composition có thể thay đổi buffering và độ trễ

Hai pipeline tương đương về kết quả cuối nhưng có thể khác lượng dữ liệu phải giữ trước khi phát kết quả.

Ví dụ:

~~~java
stream.filter(p).map(f)
~~~

thường có thể xử lý từng phần tử và phát sớm. Nhưng:

~~~java
stream.sorted().filter(p)
~~~

thường phải buffer để sort trước khi phát kết quả.

### 16.1. Streaming operator và blocking operator

- **Streaming operator:** có thể phát output khi nhận đủ input cục bộ, ví dụ map hoặc filter.
- **Blocking operator:** cần chờ thêm dữ liệu, ví dụ sort toàn bộ hoặc một số aggregate chờ đóng cửa sổ.

### 16.2. Pipeline latency

Độ trễ đầu ra phụ thuộc vào toán tử chậm nhất, buffering, window duration, watermark, backpressure và hệ thống phụ thuộc. Khi cần kết quả sớm, hãy xem operator nào đang buộc pipeline chờ.

### 16.3. Materialization boundary

Một số engine tạo state hoặc tài nguyên runtime khi subscribe/execute. Việc đặt boundary giữa các pipeline có thể ảnh hưởng cách chia sẻ subscription, cache và backpressure. Cần hiểu semantics của thư viện thay vì giả định mọi operator đều là phép biến đổi thuần trên collection.

## 17. Backpressure và tốc độ tiêu thụ

Trong hệ thống reactive, producer có thể phát nhanh hơn consumer xử lý. Backpressure là cơ chế điều tiết lượng dữ liệu đang được yêu cầu hoặc gửi xuống.

Các chiến lược có thể gồm:

- consumer yêu cầu một số lượng phần tử;
- buffer có giới hạn;
- drop phần tử theo chính sách;
- giữ phần tử mới nhất;
- làm chậm producer nếu nguồn hỗ trợ;
- ghi overflow sang hệ thống lưu trữ.

### 17.1. Buffer không giới hạn là rủi ro

Nếu producer liên tục phát nhanh hơn consumer, queue tăng dần và có thể làm cạn bộ nhớ. Một pipeline đúng về logic vẫn có thể thất bại vì không kiểm soát tốc độ.

### 17.2. Drop cũng thay đổi semantics

Nếu bỏ event, aggregate hoặc kết quả downstream có thể sai. Drop chỉ phù hợp khi nghiệp vụ cho phép mất dữ liệu, ví dụ một số telemetry cập nhật trạng thái mới nhất.

### 17.3. Backpressure không phải retry

Backpressure điều chỉnh tốc độ. Retry xử lý một lần thực thi thất bại. Hai cơ chế giải quyết hai vấn đề khác nhau và có thể cùng cần thiết.

## 18. State lifecycle: TTL, checkpoint và recovery

Stateful operator cần quản lý vòng đời state.

### 18.1. TTL và eviction

TTL quy định state hết hạn sau một khoảng thời gian hoặc khi không được cập nhật. Eviction loại state theo chính sách khi cần giới hạn bộ nhớ. Nếu xóa quá sớm, event đến muộn có thể không còn đủ state để xử lý chính xác.

### 18.2. Checkpoint

Checkpoint lưu snapshot state và vị trí tiến độ nguồn. Khi worker gặp sự cố, engine có thể khôi phục từ checkpoint và tiếp tục.

### 18.3. Replay

Một số nguồn cho phép đọc lại event từ offset đã lưu. Replay giúp phục hồi nhưng có thể khiến event được xử lý lại. Operator và sink cần semantics phù hợp để tránh ghi kết quả trùng ngoài ý muốn.

### 18.4. Exactly-once là thuộc tính toàn pipeline

Chỉ checkpoint state không đủ bảo đảm exactly-once cho tác dụng phụ bên ngoài. Cần phối hợp nguồn, engine, state store và sink bằng transaction, idempotency key, two-phase commit hoặc cơ chế tương đương. Tên gọi và mức bảo đảm phụ thuộc nền tảng cụ thể.

## 19. Side effects và terminal operations

Một pipeline khai báo thường chỉ mô tả các phép biến đổi cho đến khi có terminal operation hoặc subscription bắt đầu thực thi.

Ví dụ Java Stream:

~~~java
Stream<Event> pipeline = events.stream()
        .filter(Event::isValid)
        .map(Event::normalize);

List<Event> result = pipeline.toList();
~~~

Intermediate operations như filter và map thường lazy. Terminal operation như toList kích hoạt quá trình duyệt.

### 19.1. Không dùng peek làm cơ chế nghiệp vụ

peek chủ yếu hữu ích cho quan sát/debug. Không nên đặt ghi database, gửi email hoặc cập nhật trạng thái nghiệp vụ trong peek vì số lần gọi có thể phụ thuộc terminal operation, short-circuit hoặc tối ưu.

### 19.2. Terminal operation kết thúc stream Java

Sau khi terminal operation đã tiêu thụ stream, không tái sử dụng cùng stream object. Nếu cần chạy lại, tạo stream mới từ nguồn hoặc materialize dữ liệu theo cách phù hợp.

### 19.3. Effect cần được đặt ở vị trí rõ

Ghi kết quả, publish message hoặc gọi API nên là bước effect có chính sách retry, timeout, idempotency và error handling. Đừng để side effect ẩn trong map/filter.

## 20. Ví dụ tổng hợp: tính doanh thu theo khách hàng

Giả sử nguồn phát OrderPaid:

~~~java
record OrderPaid(
        String orderId,
        String customerId,
        BigDecimal amount,
        Instant occurredAt) {
}
~~~

Mục tiêu: tính tổng doanh thu của mỗi khách hàng trong từng cửa sổ 5 phút theo event time.

Pipeline khái niệm:

~~~text
OrderPaid events
  -> validate required fields
  -> key by customerId
  -> assign event-time timestamp
  -> tumbling window of 5 minutes
  -> sum amount per customer and window
  -> emit RevenueSummary
~~~

### 20.1. Các phép biến đổi stateless

Validate cấu trúc, chuẩn hóa customer id và chuyển amount sang kiểu Money có thể xử lý từng event độc lập nếu context được cố định.

### 20.2. Các phép toán stateful

Window và sum giữ state theo customer và window. Khi watermark đi qua mốc kết thúc cửa sổ, engine có thể phát RevenueSummary và dọn state theo allowed lateness.

### 20.3. Event đến muộn

Nếu một OrderPaid có occurredAt thuộc cửa sổ 10:00-10:05 nhưng đến sau khi cửa sổ đã phát, pipeline cần chính sách late event. Ví dụ cập nhật summary trong 2 phút allowed lateness rồi phát correction, hoặc đưa event vào side output.

### 20.4. Output contract

~~~json
{
  "customer_id": "C-1024",
  "window_start": "2026-12-09T10:00:00Z",
  "window_end": "2026-12-09T10:05:00Z",
  "revenue": "450000.00",
  "currency": "VND"
}
~~~

Output nên có định danh cửa sổ và semantics thời gian rõ để consumer biết summary đại diện cho khoảng nào.

## 21. Kiểm thử toán tử và pipeline

Kiểm thử từng operator và các tính chất hợp thành giúp phát hiện lỗi sớm.

### 21.1. Unit test cho operator

- map tạo đúng giá trị;
- filter giữ đúng phần tử;
- flatMap làm phẳng đúng thứ tự;
- distinct loại trùng theo equality được định nghĩa;
- aggregate dùng đúng identity và combiner;
- window gán event vào đúng cửa sổ.

### 21.2. Property test cho composition

Với hàm thuần:

- map(f).map(g) tương đương map(g compose f);
- filter(p).filter(q) tương đương filter(p AND q);
- reduce tuần tự và song song cho cùng kết quả nếu combiner đúng luật.

Không áp dụng các luật này cho hàm có side effect hoặc dữ liệu mutable mà không phân tích thêm.

### 21.3. Test theo thời gian

Không dùng sleep thật nếu có thể tiêm clock hoặc dùng test scheduler. Kiểm thử:

- event nằm ngay trước/sau ranh giới window;
- watermark tiến lên;
- event đến muộn;
- allowed lateness;
- session gap;
- timeout và cleanup state.

### 21.4. Test phục hồi

Mô phỏng restart sau checkpoint, replay event và lỗi khi ghi sink. Xác nhận state và output không bị mất hoặc lặp ngoài semantics đã công bố.

### 21.5. Test backpressure

Tạo producer nhanh hơn consumer, xác nhận buffer có giới hạn và chính sách overflow đúng như thiết kế.

## 22. Tối ưu pipeline mà không đổi kết quả

Một engine có thể tối ưu pipeline bằng cách:

- gộp map liên tiếp;
- kết hợp predicate filter;
- đẩy filter gần nguồn (predicate pushdown);
- chiếu chỉ những field cần thiết (projection pushdown);
- chia aggregate theo partition rồi merge;
- chạy song song nhánh độc lập;
- chọn state representation nhỏ hơn.

### 22.1. Predicate pushdown

Nếu nguồn hỗ trợ truy vấn, filter có thể được đẩy xuống database hoặc broker để giảm dữ liệu truyền qua mạng. Chỉ làm vậy khi semantics của nguồn tương thích với predicate DSL, đặc biệt là NULL, kiểu số, collation và timezone.

### 22.2. Projection pushdown

Nếu pipeline chỉ cần amount và customerId, không cần đọc payload lớn chứa nhiều field khác. Projection giúp giảm I/O và bộ nhớ.

### 22.3. Reordering có điều kiện

Hai filter thuần có thể đổi thứ tự để predicate rẻ hoặc chọn lọc hơn chạy trước. Nhưng không đổi qua một operator stateful hoặc effect nếu chưa chứng minh tương đương.

### 22.4. Fusion

Một engine có thể gộp nhiều phép biến đổi thành một vòng duyệt để giảm object trung gian. Fusion chỉ an toàn khi giữ nguyên thứ tự, lỗi, short-circuit và side effects theo semantics của pipeline.

## 23. Những lỗi thiết kế thường gặp

- **Coi mọi operator là stateless:** distinct, aggregate, window và join cần state.
- **Không giới hạn state theo key:** số key tăng khiến bộ nhớ tăng liên tục.
- **Sort toàn bộ stream vô hạn:** operator không thể hoàn tất.
- **Đổi limit và distinct:** làm thay đổi tập phần tử đầu ra.
- **Đổi filter qua map tùy tiện:** predicate có thể đọc giá trị khác kiểu hoặc khác semantics.
- **Reduce với phép không kết hợp:** parallel execution cho kết quả khác.
- **Dùng side effect trong map/filter/peek:** số lần và thời điểm gọi không ổn định.
- **Nhầm event time với processing time:** event bị xếp vào sai cửa sổ nghiệp vụ.
- **Xem watermark là bảo đảm tuyệt đối:** event cũ vẫn có thể đến sau watermark.
- **Không đặt TTL hoặc cleanup:** state không được giải phóng.
- **Không giới hạn buffer:** producer nhanh làm cạn bộ nhớ.
- **Drop event mà không đánh giá nghiệp vụ:** aggregate bị thiếu dữ liệu.
- **Giả định thứ tự toàn cục:** partition có thể chỉ bảo đảm thứ tự theo key.
- **Cho rằng checkpoint tự bảo đảm exactly-once:** sink và side effect ngoài cũng cần phối hợp.
- **Dùng sleep trong test thời gian:** test chậm và dễ flaky.

## 24. Quy trình thiết kế pipeline

Khi xây dựng một pipeline, hãy thực hiện:

1. Xác định source, kiểu event và stream hữu hạn hay vô hạn.
2. Ghi input/output type của từng operator.
3. Phân loại operator stateless hay stateful.
4. Với stateful operator, xác định key, state schema, TTL và cleanup.
5. Chọn event time hay processing time cho phép toán thời gian.
6. Quy định window, watermark và late-event policy.
7. Xác định operator nào cần buffering hoặc blocking.
8. Đặt side effect tại sink hoặc effect boundary rõ ràng.
9. Kiểm tra luật composition trước khi gộp hoặc đổi thứ tự.
10. Thiết kế backpressure, checkpoint, replay và idempotency.
11. Kiểm thử operator, tính chất hợp thành, thời gian và phục hồi.
12. Chỉ tối ưu khi chứng minh được semantics đầu ra không đổi.

~~~mermaid
flowchart TD
    A["Stream source and event schema"] --> B["Stateless transforms"]
    B --> C["Key / partition"]
    C --> D["Stateful operator"]
    D --> E["Window and time policy"]
    E --> F["Aggregate / join"]
    F --> G["Validated output"]
    G --> H["Effectful sink"]
    D -. "checkpoint / TTL" .-> I["State lifecycle"]
    E -. "watermark / lateness" .-> J["Time semantics"]
    H -. "retry / idempotency" .-> K["Delivery semantics"]
~~~

## 25. Bài tập tự kiểm tra

### Bài 1: Phân loại operator

Phân loại map, filter, distinct, sorted, reduce và window thành stateless/stateful. Giải thích state mà mỗi operator cần giữ.

### Bài 2: Luật map

Với stream.map(f).map(g), nêu điều kiện để gộp thành một map. Điều gì thay đổi nếu f ghi log nghiệp vụ?

### Bài 3: Filter và map

Cho pipeline map rồi filter. Hãy xác định predicate tương đương trên input để đổi thứ tự mà không thay đổi tập phần tử.

### Bài 4: Reduce song song

Vì sao phép cộng có thể dùng parallel reduction còn phép trừ không thể dùng tùy tiện? Nêu vai trò của identity và associativity.

### Bài 5: Window

So sánh tumbling, sliding và session window. Chọn loại phù hợp để tính doanh thu mỗi 5 phút và hoạt động theo phiên người dùng.

### Bài 6: Event time

Một event xảy ra lúc 10:02 nhưng đến hệ thống lúc 10:09. Phân tích kết quả khi dùng event time và processing time; nêu chính sách late event.

### Bài 7: State lifecycle

Thiết kế TTL và cleanup cho state đếm số đơn hàng theo customer. Điều gì xảy ra nếu TTL ngắn hơn thời gian event có thể đến muộn?

### Bài 8: Backpressure và recovery

Producer nhanh hơn consumer gấp năm lần. Hãy đề xuất buffer/backpressure policy và cách bảo đảm sink không ghi trùng khi replay sau checkpoint.

## 26. Ghi nhớ

Toán tử luồng mô tả các phép biến đổi, lọc, kết hợp và tổng hợp trên dữ liệu đến theo thời gian. map, filter và nhiều phép biến đổi theo từng phần tử có thể stateless; distinct, reduce, group, window và join thường cần trạng thái trung gian. State phải có phạm vi, key, vòng đời và chính sách khôi phục rõ ràng.

Các toán tử chỉ có thể hợp thành hoặc đổi thứ tự khi kiểu dữ liệu và semantics tương thích. Những luật như gộp map, kết hợp filter và parallel reduce cần điều kiện về tính thuần, identity, associativity và side effects. Với stream vô hạn, window, event time, watermark, late events, backpressure, TTL và checkpoint là một phần của semantics pipeline. Tối ưu chỉ an toàn khi giữ nguyên kết quả, lỗi và tác dụng phụ mà consumer có thể quan sát.
