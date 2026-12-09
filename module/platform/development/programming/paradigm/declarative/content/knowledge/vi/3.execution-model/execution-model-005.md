# Cơ chế đẩy dữ liệu, kéo dữ liệu và truyền yêu cầu giữa các bước

Một chương trình khai báo mô tả kết quả, phép biến đổi hoặc trạng thái mong muốn. Khi chạy, engine phải biến mô tả đó thành một chuỗi hoạt động cụ thể giữa các thành phần: nguồn dữ liệu tạo phần tử, các bước trung gian lọc hoặc biến đổi, rồi bước cuối tiêu thụ kết quả. Một câu hỏi quan trọng của mô hình thực thi là **bên nào quyết định khi nào bước tiếp theo chạy và khi nào dữ liệu được chuyển đi**.

Có ba cách tổ chức thường gặp:

- **Đẩy dữ liệu (push):** bước tạo dữ liệu chủ động gửi phần tử cho bước nhận.
- **Kéo dữ liệu (pull):** bước tiêu thụ yêu cầu bước trước cung cấp phần tử khi cần.
- **Kết hợp (hybrid):** dữ liệu đi theo hướng downstream, còn tín hiệu nhu cầu hoặc quyền xử lý có thể đi ngược upstream; hệ thống phối hợp hai chiều để điều tiết tốc độ.

Các cách này xuất hiện trong SQL engine, Java Stream, hệ thống xử lý sự kiện, Reactive Streams, pipeline dữ liệu và các DSL mô tả luồng công việc. Chúng không làm thay đổi ý nghĩa khai báo của chương trình, nhưng ảnh hưởng đến độ trễ, thông lượng, bộ nhớ, khả năng kiểm soát tải, thứ tự xử lý và cách xử lý lỗi.

## 1. Phân biệt luồng dữ liệu và luồng điều khiển

Trong một pipeline, dữ liệu thường đi từ nguồn qua các bước biến đổi đến nơi tiêu thụ. Ta gọi hướng này là **upstream đến downstream**:

```text
Nguồn dữ liệu -> Lọc -> Biến đổi -> Gom nhóm -> Nơi tiêu thụ
```

Luồng điều khiển trả lời câu hỏi bước nào được phép hoặc được yêu cầu chạy. Với mô hình pull, tín hiệu yêu cầu thường đi từ downstream ngược lên upstream. Với mô hình push đơn giản, nguồn có thể tự phát dữ liệu mà không chờ một yêu cầu cho từng phần tử. Trong mô hình hybrid, tín hiệu demand, credit hoặc khả năng nhận dữ liệu được truyền ngược để điều tiết nguồn.

Vì vậy, không nên đồng nhất “hướng dữ liệu” với “hướng điều khiển”. Dữ liệu có thể đi xuôi trong khi yêu cầu đi ngược. Đây là cơ sở của backpressure trong các hệ thống xử lý luồng.

## 2. Mô hình đẩy dữ liệu (push)

Trong mô hình push, producer chủ động phát dữ liệu khi có dữ liệu mới hoặc khi đến lượt xử lý. Consumer đăng ký nhận dữ liệu và cung cấp một hàm xử lý, callback hoặc handler. Khi producer phát một phần tử, nó gọi consumer hoặc đưa phần tử vào hàng đợi để consumer xử lý sau.

```text
Producer --item--> Stage A --item--> Stage B --item--> Consumer
```

Ví dụ, một dịch vụ nhận sự kiện đơn hàng có thể phát thông báo mỗi khi đơn hàng được thanh toán. Các subscriber đăng ký nhận sự kiện và cập nhật chỉ số, gửi thông báo hoặc ghi lịch sử. Producer không cần biết từng subscriber thực hiện logic gì.

### Đặc điểm

- Producer quyết định thời điểm phát dữ liệu.
- Consumer phản ứng khi dữ liệu đến, thường qua callback, listener hoặc handler.
- Các thành phần có thể hoạt động độc lập về thời gian nếu có hàng đợi hoặc broker ở giữa.
- Dữ liệu có thể được phát liên tục mà không cần consumer gọi lấy từng phần tử.

Push phù hợp với sự kiện phát sinh tự nhiên, chẳng hạn thay đổi trạng thái, thông báo thiết bị, message từ broker hoặc dữ liệu cảm biến. Consumer có thể nhận thông tin ngay khi có sự kiện, giúp giảm độ trễ phát hiện.

### Rủi ro khi producer nhanh hơn consumer

Giả sử nguồn phát 10.000 sự kiện mỗi giây trong khi consumer chỉ xử lý được 2.000 sự kiện mỗi giây. Nếu hệ thống cứ nhận mọi sự kiện vào một hàng đợi không giới hạn, lượng dữ liệu chờ sẽ tăng dần. Bộ nhớ có thể cạn, độ trễ tăng và các sự kiện cũ bị xử lý quá muộn để còn giá trị.

Các cách xử lý thường gặp gồm:

- Dùng hàng đợi có giới hạn và quy định hành vi khi hàng đợi đầy.
- Giảm tốc hoặc tạm dừng producer nếu giao thức cho phép.
- Loại bỏ sự kiện theo chính sách rõ ràng, ví dụ chỉ giữ giá trị mới nhất cho một khóa.
- Gộp nhiều sự kiện thành một lô để giảm chi phí xử lý.
- Mở rộng consumer hoặc phân vùng dữ liệu khi công việc có thể chạy song song.

Mỗi cách có ý nghĩa khác nhau. Bỏ sự kiện có thể chấp nhận với số đo trạng thái liên tục, nhưng thường không phù hợp với giao dịch tài chính hoặc lệnh nghiệp vụ cần xử lý đầy đủ. Mở rộng consumer cũng không giải quyết được mọi trường hợp nếu bước sau cùng vẫn là nút thắt cổ chai.

## 3. Mô hình kéo dữ liệu (pull)

Trong mô hình pull, consumer chủ động yêu cầu phần tử tiếp theo khi sẵn sàng xử lý. Producer chỉ tạo hoặc trả dữ liệu để đáp ứng yêu cầu đó. Một yêu cầu có thể là lấy một phần tử, một lô hoặc một trang dữ liệu.

```text
Consumer --next()--> Stage B --next()--> Stage A --next()--> Source
Consumer <--item----- Stage B <--item----- Stage A <--item----- Source
```

Ở đây, yêu cầu đi ngược từ consumer về nguồn; phần tử được trả về theo hướng xuôi. Consumer có thể ngừng yêu cầu khi đã có đủ dữ liệu, gặp lỗi hoặc bị hủy.

### Đặc điểm

- Consumer quyết định tốc độ yêu cầu dữ liệu.
- Producer thường chỉ tạo phần tử khi có yêu cầu, nên có thể tránh tính toán hoặc tải dữ liệu chưa cần dùng.
- Áp lực từ consumer được truyền ngược qua các bước trước.
- Cách triển khai tuần tự thường dễ kiểm soát số phần tử đang được xử lý.

Pull phù hợp khi người tiêu thụ biết mình cần bao nhiêu dữ liệu, chẳng hạn đọc từng dòng từ file, duyệt iterator, phân trang truy vấn hoặc chỉ lấy một phần kết quả.

### Ví dụ với iterator

Một iterator thường cung cấp hai thao tác cơ bản: kiểm tra còn phần tử hay không và lấy phần tử kế tiếp. Consumer điều khiển vòng lặp:

```java
Iterator<Order> iterator = orders.iterator();

while (iterator.hasNext()) {
    Order order = iterator.next();
    process(order);
}
```

Consumer gọi `hasNext()` và `next()` khi nó sẵn sàng. Nếu `process` chậm, vòng lặp không yêu cầu phần tử tiếp theo cho đến khi xử lý xong phần tử hiện tại. Đây là dạng pull đơn giản, dễ hình dung và có lượng dữ liệu đang hoạt động nhỏ.

Tuy nhiên, pull không tự động bảo đảm hiệu năng tốt. Một nguồn dữ liệu từ xa có thể phải thực hiện nhiều lần gọi mạng cho từng phần tử; việc kiểm tra liên tục một nguồn không có dữ liệu có thể gây polling; và một consumer chậm có thể làm toàn pipeline chậm theo. Cần chọn kích thước lô, cơ chế chờ và cách truy cập nguồn phù hợp.

## 4. Truyền yêu cầu qua nhiều bước

Một pipeline thường gồm nhiều bước nối tiếp. Khi bước cuối yêu cầu dữ liệu, yêu cầu có thể lan ngược qua các bước trung gian cho đến nguồn. Mỗi bước chỉ cần yêu cầu đủ dữ liệu để tạo đầu ra tiếp theo.

Ví dụ pipeline:

```text
Orders -> Filter(PAID) -> Map(to summary) -> Take(20) -> Client
```

Client cần tối đa 20 bản tóm tắt. `Take(20)` có thể yêu cầu các bước trước cung cấp phần tử cho đến khi đủ 20 phần tử thỏa điều kiện. `Filter` có thể cần đọc nhiều hơn 20 đơn hàng đầu vào vì một số đơn không có trạng thái `PAID`. Khi đủ kết quả, bước cuối có thể dừng yêu cầu và hủy hoặc đóng nguồn.

Điều này cho thấy số phần tử đầu vào được đọc không nhất thiết bằng số phần tử đầu ra. Một bước lọc có thể loại bỏ nhiều phần tử; một bước flat-map có thể tạo nhiều đầu ra từ một đầu vào; một bước gom nhóm có thể phải đọc toàn bộ nguồn trước khi phát kết quả đầu tiên.

### Pipeline pull và push

```mermaid
flowchart TD
    C[Consumer] -->|next / demand| B[Take 20]
    B -->|next| M[Map]
    M -->|next| F[Filter PAID]
    F -->|next| S[Source]
    S -->|item| F
    F -->|accepted item| M
    M -->|mapped item| B
    B -->|result| C
```

Sơ đồ minh họa một pipeline pull: consumer khởi phát yêu cầu; mỗi operator yêu cầu dữ liệu upstream; kết quả được trả xuôi. Một engine push có thể thực hiện cùng phép biến đổi bằng cách nguồn phát phần tử rồi lần lượt gọi các operator downstream. Hai cách có thể cho cùng kết quả logic, nhưng đặc tính tải và điều phối khác nhau.

## 5. Ví dụ trong SQL engine

SQL là ngôn ngữ khai báo: truy vấn mô tả tập kết quả, còn database engine chọn kế hoạch vật lý. Một trong những cách tổ chức thực thi truyền thống là mô hình iterator, thường được gọi là Volcano-style execution.

Trong mô hình iterator, mỗi toán tử vật lý cung cấp giao diện tương tự `open()`, `next()` và `close()`:

- `open()` chuẩn bị toán tử và các nguồn con.
- `next()` trả về dòng tiếp theo hoặc thông báo đã hết dữ liệu.
- `close()` giải phóng tài nguyên.

Toán tử cha gọi `next()` trên toán tử con khi cần dòng tiếp theo. Chẳng hạn, `Limit` yêu cầu dòng từ `Sort`, `Sort` yêu cầu dòng từ `Scan`, rồi các dòng được trả ngược lên cây toán tử. Nếu có `LIMIT 10` và kế hoạch không cần sắp xếp toàn bộ dữ liệu, engine có thể dừng đọc nguồn sau khi đã lấy đủ số dòng cần thiết.

Ví dụ truy vấn:

```sql
SELECT order_id, amount
FROM orders
WHERE status = 'PAID'
LIMIT 10;
```

Planner có thể chọn một kế hoạch mà toán tử giới hạn yêu cầu dữ liệu từ toán tử lọc và truy cập bảng. Nếu không có yêu cầu sắp xếp, engine không cần bảo đảm 10 dòng cụ thể nào được chọn trong số các dòng phù hợp. `LIMIT` giới hạn số dòng trả về, còn cách truy cập vật lý do engine quyết định.

### Khi một toán tử cần toàn bộ dữ liệu

Không phải mọi toán tử đều có thể trả kết quả ngay sau khi nhận một dòng. `Sort` thường cần thu thập các dòng đầu vào rồi sắp xếp trước khi biết dòng đầu tiên cần trả. `Hash Aggregate` có thể cần đọc toàn bộ đầu vào để hoàn tất các nhóm. Các toán tử này thường được gọi là blocking operator.

Ngược lại, filter, projection hoặc một số phép join có thể xử lý từng dòng và phát đầu ra dần, tùy thuật toán và kế hoạch. Sự khác nhau giữa pipeline operator và blocking operator ảnh hưởng trực tiếp đến thời gian có kết quả đầu tiên, bộ nhớ và khả năng dừng sớm.

### Push-based và vectorized execution

Một số engine dùng mô hình push, trong đó toán tử con gửi dòng hoặc lô dữ liệu đến toán tử cha. Một số engine dùng xử lý vectorized: thay vì gọi `next()` cho từng dòng, operator xử lý một batch gồm nhiều dòng. Xử lý theo lô giúp giảm chi phí gọi hàm và tận dụng CPU tốt hơn.

Thực tế, engine có thể kết hợp nhiều chiến lược. Vì vậy, không thể suy ra mô hình vật lý chỉ từ cú pháp SQL. Cần xem tài liệu engine, kế hoạch thực thi và số liệu runtime để hiểu truy vấn cụ thể được chạy ra sao.

## 6. Java Stream: pipeline lazy và thời điểm traversal

Java Stream cho phép viết các phép biến đổi theo phong cách khai báo:

```java
List<String> names = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .map(Order::customerName)
    .distinct()
    .limit(20)
    .toList();
```

Các thao tác trung gian như `filter`, `map`, `distinct` và `limit` tạo thành pipeline. Chúng thường không duyệt dữ liệu ngay khi được gọi. Thao tác kết thúc như `toList()` kích hoạt quá trình traversal.

Trong stream tuần tự, nguồn thường được duyệt qua `Spliterator`; các phần tử được đưa qua chuỗi xử lý của pipeline khi terminal operation yêu cầu chúng. Có thể hiểu consumer cuối cùng khởi động việc lấy dữ liệu từ nguồn, còn các stage áp dụng phép biến đổi cho từng phần tử. Đây là mô hình lazy, tránh tạo các collection trung gian cho từng bước.

`limit(20)` có thể khiến traversal dừng khi đủ 20 phần tử đầu ra, dù nguồn có thể chứa nhiều phần tử hơn. Nếu `filter` loại bỏ nhiều phần tử, nguồn phải được duyệt tiếp cho đến khi đủ 20 phần tử phù hợp hoặc hết nguồn.

### Stream song song

Với `parallelStream()`, runtime có thể chia nguồn thành các phần và xử lý trên nhiều task. Việc phân chia thường dựa vào khả năng tách của `Spliterator`; các phần có thể được xử lý đồng thời rồi kết hợp. Đây là một mô hình phối hợp khác với vòng lặp pull tuần tự.

Các thao tác có yêu cầu thứ tự như `findFirst`, `forEachOrdered` hoặc một số phép kết hợp có thể làm giảm khả năng song song. Các thao tác không cần giữ encounter order có thể cho runtime nhiều tự do hơn. Khi dùng stream song song, cần bảo đảm các phép biến đổi không phụ thuộc vào tác dụng phụ trên trạng thái dùng chung và đáp ứng yêu cầu kết hợp của collector hoặc reduction.

## 7. Reactive Streams: dữ liệu đi xuôi, demand đi ngược

Trong xử lý bất đồng bộ, consumer không thể chỉ gọi `next()` đồng bộ và chờ kết quả. Reactive Streams định nghĩa giao thức để subscriber báo cho publisher biết nó có thể nhận bao nhiêu phần tử.

Các vai trò chính gồm:

- `Publisher`: phát dữ liệu.
- `Subscriber`: nhận dữ liệu.
- `Subscription`: kết nối hai bên, cho phép yêu cầu số phần tử và hủy đăng ký.
- `Processor`: vừa nhận dữ liệu vừa phát dữ liệu, thường tương ứng với một bước trung gian.

Một subscriber gọi `request(n)` để báo rằng nó sẵn sàng nhận tối đa `n` phần tử theo subscription. Publisher phát dữ liệu qua `onNext`; khi hoàn tất, nó gọi `onComplete`; khi có lỗi, nó gọi `onError`. Subscriber có thể gọi `cancel()` để hủy việc nhận tiếp.

```java
public void onSubscribe(Subscription subscription) {
    this.subscription = subscription;
    subscription.request(32);
}

public void onNext(Order order) {
    process(order);
    subscription.request(1);
}
```

Đây là mã minh họa ý tưởng demand: subscriber yêu cầu một lượng ban đầu rồi tiếp tục yêu cầu khi xử lý xong phần tử. Một triển khai thực tế cần xử lý đồng bộ hóa, giới hạn request, lỗi và trạng thái subscription theo đúng hợp đồng Reactive Streams.

### Backpressure

Backpressure là cơ chế để tốc độ phát dữ liệu không vượt quá khả năng tiếp nhận đã được downstream báo trước. Trong giao thức demand, subscriber có thể yêu cầu từng phần hoặc theo lô. Publisher chỉ phát trong giới hạn nhu cầu còn lại. Tín hiệu điều tiết lan ngược qua các processor để nguồn biết cần giảm hoặc tạm dừng phát.

Backpressure giúp giới hạn lượng dữ liệu đang chờ trong pipeline, nhưng không tự giải quyết mọi vấn đề:

- Nếu nguồn không thể tạm dừng, hệ thống vẫn cần buffer, ghi bền vững hoặc chính sách bỏ dữ liệu.
- Nếu một operator cần toàn bộ dữ liệu như sort hoặc aggregate, nó vẫn có thể cần nhiều bộ nhớ.
- Nếu consumer xử lý quá chậm trong thời gian dài, độ trễ đầu cuối vẫn tăng dù bộ nhớ được giới hạn.
- Nếu nhiều subscriber chia sẻ cùng một nguồn, chính sách phân phối và điều tiết cần được xác định rõ.

Backpressure là hợp đồng về lượng dữ liệu có thể được chuyển tiếp, không phải cam kết rằng hệ thống luôn đáp ứng được một độ trễ cụ thể.

## 8. Mô hình kết hợp: batch, buffer và credit

Push và pull là hai đầu của một phổ thiết kế. Hệ thống thực tế thường dùng kết hợp:

- Consumer phát tín hiệu demand hoặc cấp một số credit.
- Producer đẩy dữ liệu khi có dữ liệu và còn credit.
- Các bước trung gian gom dữ liệu thành batch để xử lý hiệu quả.
- Buffer có giới hạn hấp thụ chênh lệch tốc độ ngắn hạn.
- Khi buffer gần đầy, tín hiệu điều tiết được truyền ngược để giảm tốc upstream.

Ví dụ, một pipeline phân tích log có thể nhận sự kiện từ broker theo batch 500 bản ghi. Worker xử lý batch, ghi kết quả và chỉ xác nhận offset sau khi lưu thành công. Nếu hệ thống đích chậm, worker giảm số batch đang xử lý đồng thời hoặc tạm ngừng lấy batch mới. Đây là cách phối hợp giữa push từ broker, pull theo batch và cơ chế xác nhận/credit để kiểm soát tải.

### Bounded buffer và lựa chọn khi đầy

Buffer có giới hạn làm cho giới hạn tài nguyên trở nên rõ ràng. Khi đầy, hệ thống phải có chính sách:

| Chính sách | Hành vi | Phù hợp khi |
|---|---|---|
| Block hoặc giảm demand | Ngừng nhận thêm cho đến khi có chỗ | Producer có thể bị điều tiết và không được mất dữ liệu |
| Reject | Từ chối phần tử hoặc batch mới | Caller có thể retry hoặc xử lý lỗi |
| Drop newest | Bỏ dữ liệu mới đến | Dữ liệu mới ít quan trọng hơn dữ liệu đang chờ |
| Drop oldest | Bỏ dữ liệu cũ để giữ dữ liệu mới | Chỉ cần trạng thái gần nhất, như telemetry |
| Spill to disk | Ghi phần chờ ra lưu trữ bền vững | Cần giữ dữ liệu nhưng chấp nhận thêm I/O và độ trễ |

Chính sách phải phù hợp với ý nghĩa dữ liệu. Không có một lựa chọn chung cho mọi pipeline.

## 9. Hủy, lỗi và tác dụng phụ giữa các bước

Khi consumer không còn cần dữ liệu, việc dừng pipeline cần được truyền tới upstream. Trong pull, consumer ngừng gọi `next()` và đóng iterator hoặc tài nguyên nguồn nếu API hỗ trợ. Trong push, subscriber hủy subscription hoặc tháo listener. Trong pipeline hybrid, tín hiệu cancel có thể đi ngược qua các bước, dừng producer, giải phóng buffer và hủy công việc đang chờ.

Lỗi cũng cần có hợp đồng rõ:

- Lỗi nguồn: không đọc được file, mất kết nối hoặc broker không khả dụng.
- Lỗi biến đổi: dữ liệu sai định dạng hoặc phép biến đổi ném exception.
- Lỗi tiêu thụ: không ghi được kết quả hoặc dịch vụ đích từ chối.
- Lỗi hủy hoặc timeout: công việc bị dừng trước khi hoàn tất.

Một pipeline có thể dừng toàn bộ khi một phần tử lỗi, bỏ qua phần tử lỗi theo chính sách, hoặc chuyển lỗi sang nhánh xử lý riêng. Cần phân biệt lỗi có thể retry với lỗi dữ liệu không thể khắc phục bằng retry. Nếu bước đã tạo tác dụng phụ trước khi lỗi, retry có thể lặp lại tác dụng phụ; do đó cần idempotency key, giao dịch hoặc cơ chế bù trừ phù hợp.

Không nên giả định callback, operator hoặc subscriber sẽ luôn được gọi trên cùng một thread hay theo thứ tự thời gian như lúc đăng ký. Runtime có thể dùng thread pool, event loop hoặc scheduler khác nhau. Nếu tác dụng phụ phụ thuộc thứ tự, hãy biểu đạt thứ tự đó trong hợp đồng và kiểm thử dưới tải đồng thời.

## 10. Chọn mô hình theo đặc tính bài toán

| Nhu cầu | Mô hình thường phù hợp | Điểm cần đánh giá |
|---|---|---|
| Đọc dữ liệu theo từng phần khi người dùng yêu cầu | Pull | Kích thước trang, độ trễ truy cập và cách đóng tài nguyên |
| Phản ứng ngay khi có sự kiện mới | Push | Tốc độ phát, hàng đợi và hành vi khi consumer chậm |
| Xử lý luồng bất đồng bộ với nhiều stage | Hybrid có backpressure | Demand, buffer, cancellation và lỗi |
| Truy vấn dữ liệu có thể dừng sớm | Pull hoặc pipeline iterator | Toán tử blocking, `LIMIT` và kế hoạch vật lý |
| Xử lý batch khối lượng lớn | Push/pull theo batch | Kích thước batch, bộ nhớ, throughput và retry |
| Duy trì trạng thái mong muốn | Controller/reconcile kết hợp event hoặc polling | Tần suất reconcile, độ trễ hội tụ, retry và idempotence |

Khi chọn mô hình, nên trả lời các câu hỏi sau:

1. Ai biết rõ nhất khi nào cần dữ liệu: producer hay consumer?
2. Producer có thể tạm dừng hoặc giảm tốc khi downstream quá tải không?
3. Số phần tử đang chờ tối đa là bao nhiêu và buffer nằm ở đâu?
4. Pipeline có bước nào cần đọc toàn bộ dữ liệu trước khi phát kết quả không?
5. Khi kết quả đầu tiên đã đủ, có thể dừng nguồn sớm không?
6. Hủy và lỗi được truyền qua các bước theo cách nào?
7. Thứ tự xử lý có phải một phần của yêu cầu nghiệp vụ không?
8. Retry có thể lặp tác dụng phụ hay làm mất dữ liệu không?

## 11. Kiểm thử và quan sát mô hình thực thi

Kiểm thử một pipeline khai báo cần xác nhận cả kết quả lẫn hành vi trao đổi dữ liệu. Một số phép kiểm tra hữu ích:

- Đo thời gian từ khi có dữ liệu đầu vào đến khi có kết quả đầu tiên (time to first result).
- Đo thông lượng, độ trễ phân vị và số phần tử đang chờ trong từng buffer.
- Tạo tình huống producer nhanh hơn consumer để xác nhận backpressure hoặc chính sách buffer hoạt động.
- Hủy pipeline giữa chừng và xác nhận nguồn, kết nối, thread hoặc tài nguyên được giải phóng.
- Làm một stage phát sinh lỗi để kiểm tra lan truyền lỗi, retry và tác dụng phụ lặp lại.
- Kiểm tra giới hạn bộ nhớ với nguồn lớn và operator blocking.
- Chạy dưới mức đồng thời khác nhau để phát hiện race condition hoặc phụ thuộc thứ tự.

Các metric nên gắn với từng stage để xác định nút thắt. Nếu chỉ đo tổng thời gian, ta khó biết nguồn đọc chậm, bước biến đổi tốn CPU, buffer bị nghẽn hay consumer ghi kết quả không theo kịp. Trace có thể liên kết một phần tử hoặc batch qua nhiều stage; log nên có mã tương quan để truy vết một lần xử lý.

## Kết luận

Push để producer chủ động phát dữ liệu; pull để consumer chủ động yêu cầu dữ liệu; hybrid kết hợp luồng dữ liệu xuôi với demand, credit hoặc tín hiệu điều tiết ngược. Cơ chế phù hợp phụ thuộc vào ai kiểm soát tốc độ, khả năng dừng nguồn, giới hạn bộ nhớ, yêu cầu độ trễ và ngữ nghĩa của tác dụng phụ. Khi hiểu rõ cách các bước trao đổi dữ liệu và yêu cầu, ta có thể thiết kế pipeline khai báo dễ vận hành, kiểm thử được và sử dụng tài nguyên có kiểm soát.
