# Pipeline có tác dụng phụ và giới hạn quyền tối ưu hóa

## 1. Pipeline mô tả phép biến đổi, không phải chuỗi lệnh được chạy ngay

Java Stream cho phép mô tả một phép xử lý dữ liệu bằng cách kết hợp các thao tác như `filter`, `map`, `flatMap`, `sorted`, `distinct` và các thao tác kết thúc như `toList`, `reduce`, `collect`, `count` hoặc `forEach`.

Ví dụ:

```java
List<String> names = orders.stream()
    .filter(Order::isPaid)
    .map(Order::customerName)
    .toList();
```

Pipeline diễn đạt rằng ta muốn giữ đơn hàng đã thanh toán, chuyển mỗi đơn hàng thành tên khách hàng và thu kết quả thành danh sách. Các thao tác trung gian như `filter` và `map` thường không duyệt dữ liệu ngay. Chúng xây dựng pipeline; thao tác kết thúc mới kích hoạt việc xử lý.

Điều này tạo ra một phong cách khai báo ở mức phép biến đổi: người viết nêu điều kiện và phép ánh xạ, còn Stream API điều phối việc duyệt nguồn và chuyển dữ liệu qua các stage. Tuy nhiên, Stream không phải một bộ tối ưu truy vấn tổng quát như hệ quản trị cơ sở dữ liệu. Nó có một tập quy tắc thực thi cụ thể, và người viết vẫn phải tuân thủ hợp đồng của từng operation.

## 2. Tác dụng phụ là gì?

Tác dụng phụ (side effect) là hành vi của một phép tính làm thay đổi hoặc quan sát trạng thái bên ngoài giá trị mà phép tính trả về. Những ví dụ thường gặp:

- Ghi vào biến, danh sách hoặc đối tượng có thể thay đổi ở bên ngoài lambda.
- Ghi cơ sở dữ liệu, tệp hoặc cache.
- Gửi email, thông báo hoặc gọi API.
- Ghi log, tăng bộ đếm hoặc phát metric.
- Đọc đồng hồ hệ thống, số ngẫu nhiên hoặc trạng thái có thể thay đổi trong lúc pipeline chạy.

Hãy so sánh hai cách viết:

```java
// Phép biến đổi tạo ra kết quả mới
List<String> names = orders.stream()
    .filter(Order::isPaid)
    .map(Order::customerName)
    .toList();

// Lambda thay đổi trạng thái bên ngoài
List<String> collectedNames = new ArrayList<>();
orders.stream()
    .filter(Order::isPaid)
    .forEach(order -> collectedNames.add(order.customerName()));
```

Cách thứ nhất mô tả phép biến đổi và để terminal operation tạo danh sách kết quả. Cách thứ hai ghi từng phần tử vào một danh sách đã tồn tại. Cả hai có thể cho cùng dữ liệu trong trường hợp tuần tự, nhưng cách thứ hai tạo tác dụng phụ và phụ thuộc vào cách thực thi của pipeline.

Lưu ý phiên bản: `Stream.toList()` có từ Java 16. Với Java 8 đến Java 15, có thể dùng `.collect(Collectors.toList())` để thu kết quả.

Tác dụng phụ không phải lúc nào cũng sai. Ghi dữ liệu hoặc gửi thông báo là yêu cầu thật của nhiều ứng dụng. Vấn đề là đặt chúng ở đâu, kiểm soát thứ tự và lỗi ra sao, và có để chúng ảnh hưởng đến tính đúng đắn của phép tính hay không.

## 3. Stateless và non-interfering: hợp đồng của behavioral parameter

Các hàm được truyền vào Stream operation được gọi là behavioral parameters. Chúng thường cần đáp ứng hai yêu cầu quan trọng:

- **Stateless:** kết quả của hàm không phụ thuộc vào trạng thái có thể thay đổi trong quá trình pipeline chạy.
- **Non-interfering:** hàm không làm thay đổi nguồn dữ liệu đang được Stream duyệt, trừ trường hợp nguồn được thiết kế để hỗ trợ cập nhật đồng thời theo hợp đồng riêng.

Ví dụ hàm thuần, không phụ thuộc trạng thái ngoài:

```java
Predicate<Order> paid = order -> order.status() == Status.PAID;
Function<Order, String> customerName = Order::customerName;
```

Ví dụ lambda phụ thuộc trạng thái có thể thay đổi:

```java
Set<String> seen = new HashSet<>();

List<Order> firstOrders = orders.stream()
    .filter(order -> seen.add(order.customerId()))
    .toList();
```

Lambda `filter` vừa kiểm tra điều kiện vừa thay đổi `seen`. Kết quả phụ thuộc thứ tự phần tử được xử lý và trạng thái của tập hợp. Khi chuyển sang `parallelStream()`, nhiều luồng có thể truy cập `seen` cùng lúc, gây race condition hoặc kết quả không xác định theo ý định.

Nếu mục tiêu là loại các phần tử trùng theo `equals`, hãy dùng `distinct()`:

```java
List<String> customerIds = orders.stream()
    .map(Order::customerId)
    .distinct()
    .toList();
```

Nếu cần quy tắc duy nhất theo khóa nghiệp vụ phức tạp hơn, hãy mô hình hóa rõ phép gom nhóm hoặc dùng một cấu trúc dữ liệu có kiểm soát thay vì giấu việc cập nhật trạng thái trong `filter`.

## 4. Vì sao side effect trong intermediate operation nguy hiểm?

Các thao tác trung gian được thiết kế để mô tả phép biến đổi. Đưa tác dụng phụ vào `map`, `filter` hoặc `peek` có thể khiến chương trình dựa vào chi tiết mà Stream không cam kết.

### `peek` không phải nơi thực hiện nghiệp vụ

`peek` chủ yếu hữu ích cho việc quan sát hoặc gỡ lỗi pipeline:

```java
long count = orders.stream()
    .peek(order -> System.out.println(order.id()))
    .count();
```

Không được dựa vào việc `println` chắc chắn chạy cho mọi phần tử. Nếu nguồn có kích thước đã biết và terminal operation có thể tính kết quả trực tiếp từ thông tin đó, implementation có thể bỏ qua việc duyệt pipeline và không gọi `peek`. Ví dụ trên có thể trả đúng số lượng mà không in từng mã đơn hàng.

Quy tắc này áp dụng rộng hơn `peek`: implementation có thể loại bỏ việc thực hiện một stage hoặc behavioral parameter nếu việc đó không ảnh hưởng kết quả được quy định. Vì vậy, không dùng intermediate operation để ghi dữ liệu, tăng bộ đếm nghiệp vụ, gửi thông báo hoặc thực hiện hành động mà ứng dụng bắt buộc phải hoàn thành.

### Tác dụng phụ có thể không xảy ra vì short-circuiting

Các terminal operation như `findFirst`, `findAny`, `anyMatch`, `allMatch` và `noneMatch` có thể kết thúc sớm khi đã đủ thông tin để trả kết quả. Khi đó, không phải mọi phần tử của nguồn đều được xử lý.

```java
boolean hasOverdue = orders.stream()
    .peek(order -> audit(order.id()))
    .anyMatch(Order::isOverdue);
```

Khi gặp đơn hàng quá hạn đầu tiên, `anyMatch` có thể dừng. Các đơn hàng sau đó không nhất thiết được duyệt, vì vậy `audit` không thể được xem là bước ghi nhận đầy đủ mọi đơn hàng.

### Thứ tự stage và tác dụng phụ

Thay đổi thứ tự `map`, `filter` hoặc `peek` có thể làm thay đổi tác dụng phụ, ngoại lệ và số lần hàm được gọi. Ví dụ:

```java
orders.stream()
    .map(order -> enrichAndLog(order))
    .filter(OrderView::isPaid)
    .toList();
```

Ở đây `enrichAndLog` được gọi trước khi lọc. Nếu chuyển bộ lọc lên trước, số lần gọi và log sẽ khác. Một optimizer chỉ có thể thay đổi phép tính khi vẫn bảo toàn ngữ nghĩa được cam kết; side effect khiến nhiều phép biến đổi tưởng như vô hại trở nên không hợp lệ.

## 5. `forEach` và `forEachOrdered`: hành động kết thúc vẫn cần quy tắc rõ

Khi thực sự cần thực hiện một hành động cho từng phần tử, `forEach` là terminal operation rõ ràng:

```java
orders.stream()
    .filter(Order::isPaid)
    .forEach(order -> notificationService.notifyPaid(order));
```

Với stream tuần tự có encounter order, hành động thường diễn ra theo thứ tự duyệt. Nhưng nếu pipeline chạy song song, `forEach` không bảo đảm thứ tự hành động. Các phần tử có thể được xử lý trên nhiều luồng.

`forEachOrdered` bảo đảm hành động được thực hiện theo encounter order nếu nguồn có thứ tự:

```java
orders.parallelStream()
    .filter(Order::isPaid)
    .forEachOrdered(order -> writeAuditRecord(order));
```

`forEachOrdered` có thể làm giảm khả năng song song hóa vì phải giữ thứ tự quan sát. Hành động cho từng phần tử có quan hệ happens-before theo thứ tự encounter, nhưng không có nghĩa toàn bộ thao tác là một giao dịch nguyên tử. Nếu hành động thứ năm thất bại, các hành động trước đó có thể đã hoàn tất; phần còn lại không được bảo đảm sẽ chạy.

Hãy chọn theo yêu cầu nghiệp vụ:

- Không cần thứ tự và hành động độc lập: có thể xem xét `forEach` với stream song song.
- Cần thứ tự theo nguồn: xem xét `forEachOrdered` hoặc stream tuần tự.
- Cần tạo kết quả tổng hợp: ưu tiên `collect` hoặc `reduce` thay vì sửa trạng thái ngoài.
- Cần bảo đảm tất cả hành động cùng thành công hoặc cùng thất bại: cần transaction hoặc workflow phù hợp; Stream không cung cấp cơ chế rollback cho tác dụng phụ.

## 6. Parallel Stream và trạng thái dùng chung

Parallel Stream chia nguồn thành các phần để xử lý trên nhiều luồng, sau đó kết hợp kết quả. Cách này có thể tăng thông lượng khi phép tính đủ lớn, độc lập và có thể chia nhỏ hiệu quả. Nó cũng làm lộ các lỗi do chia sẻ trạng thái.

Ví dụ không an toàn:

```java
List<String> names = new ArrayList<>();

orders.parallelStream()
    .map(Order::customerName)
    .forEach(names::add);
```

`ArrayList` không hỗ trợ nhiều luồng ghi đồng thời. Chương trình có thể mất phần tử, làm hỏng trạng thái nội bộ hoặc cho kết quả không ổn định.

Có thể thay bằng phép thu thập kết quả:

```java
List<String> names = orders.parallelStream()
    .map(Order::customerName)
    .toList();
```

Stream runtime quản lý việc tạo và kết hợp kết quả theo hợp đồng của terminal operation. Nếu cần collector tùy chỉnh, hãy dùng `collect` với supplier tạo container mới, accumulator cập nhật container của phần xử lý và combiner kết hợp các container. Không dùng một container mutable duy nhất làm trạng thái dùng chung cho mọi nhánh song song.

### Đồng bộ hóa không tự giải quyết mọi vấn đề

Có thể bọc danh sách bằng `Collections.synchronizedList` hoặc dùng `AtomicInteger`, nhưng việc này chỉ giải quyết một phần vấn đề truy cập đồng thời. Nó không tự bảo đảm:

- Thứ tự phần tử giống encounter order.
- Tác dụng phụ chỉ xảy ra đúng một lần trong mọi tình huống retry.
- Pipeline hoàn tất nguyên tử.
- Không có tranh chấp hiệu năng do khóa.
- Kết quả phù hợp với ngữ nghĩa nghiệp vụ.

Nếu mỗi phần tử cần cập nhật một dịch vụ ngoài, việc khóa một biến trong JVM cũng không tạo transaction phân tán với dịch vụ đó.

## 7. Dùng reduce đúng cách: phép kết hợp phải phù hợp

`reduce` kết hợp các phần tử thành một giá trị. Để kết quả nhất quán khi xử lý song song, phép kết hợp phải có tính kết hợp (associative), và identity phải phù hợp với accumulator.

Ví dụ cộng số nguyên:

```java
int total = numbers.parallelStream()
    .reduce(0, Integer::sum);
```

Phép cộng số nguyên theo ngữ nghĩa số nguyên có tràn của Java vẫn kết hợp được theo modulo của kiểu số, dù có thể không phản ánh ý định nếu nghiệp vụ mong muốn phát hiện tràn.

Ví dụ phép trừ không phù hợp để kết hợp tùy ý:

```java
int result = numbers.parallelStream()
    .reduce(0, (left, right) -> left - right);
```

Phép trừ không có tính kết hợp: `(a - b) - c` khác `a - (b - c)`. Khi runtime chia dữ liệu thành các nhánh và kết hợp theo thứ tự khác, kết quả có thể thay đổi.

Với số dấu phẩy động, phép cộng cũng có thể cho sai khác nhỏ do làm tròn khi thứ tự nhóm phép tính thay đổi. Nếu yêu cầu độ chính xác tài chính, nên chọn kiểu số và chiến lược tính toán phù hợp thay vì giả định mọi reduction song song cho kết quả bit-for-bit giống tuần tự.

### Không dùng reduce để thay đổi một đối tượng mutable

Không nên viết reduction dùng chung một `StringBuilder` hoặc collection mutable làm identity. `reduce` được thiết kế cho phép kết hợp giá trị theo hợp đồng của nó; mutable reduction nên dùng `collect`:

```java
String joined = words.stream()
    .collect(Collectors.joining(", "));
```

Collector quản lý container tích lũy và cách kết hợp các container. Với collector tùy chỉnh, supplier phải tạo container thích hợp cho mỗi phần xử lý; combiner phải kết hợp chúng đúng cách; accumulator cần tuân thủ hợp đồng và không dựa vào trạng thái dùng chung không an toàn.

## 8. Stateful intermediate operations và chi phí bộ nhớ

Không phải mọi intermediate operation đều có thể xử lý từng phần tử độc lập. Một số thao tác cần giữ trạng thái hoặc chờ nhiều dữ liệu trước khi tạo đầu ra.

| Operation | Đặc điểm | Tác động có thể có |
| --- | --- | --- |
| `filter`, `map` | Thường stateless | Có thể xử lý theo pipeline từng phần tử |
| `distinct` | Stateful | Cần theo dõi phần tử đã gặp; có thể dùng bộ nhớ tăng theo số giá trị phân biệt |
| `sorted` | Stateful | Thường cần thu thập dữ liệu trước khi phát theo thứ tự |
| `limit`, `skip` | Stateful/short-circuit tùy ngữ cảnh | Có thể tốn thêm phối hợp khi chạy song song có thứ tự |
| `flatMap` | Mở rộng một phần tử thành nhiều phần tử | Kích thước đầu ra có thể lớn hơn nhiều so với nguồn |

Các thao tác stateful không sai; chúng chỉ có chi phí và yêu cầu thực thi khác. Với dữ liệu lớn, `sorted` có thể cần nhiều bộ nhớ; `distinct` cần lưu thông tin đã thấy; `limit` trên stream song song có encounter order có thể cần phối hợp để xác định đúng các phần tử đầu tiên.

Nếu thứ tự không mang ý nghĩa, `unordered()` có thể cho runtime thêm tự do để thực hiện một số thao tác song song hiệu quả hơn. Nhưng gọi `unordered()` làm mất cam kết encounter order cho phần tiếp theo. Chỉ dùng khi nghiệp vụ thật sự không phụ thuộc thứ tự.

## 9. Stream không có optimizer truy vấn toàn cục như SQL

Một hệ quản trị cơ sở dữ liệu có thể phân tích toàn bộ truy vấn thành logical plan, ước lượng chi phí và chọn physical plan dựa trên thống kê, chỉ mục và phân phối dữ liệu. Java Stream cung cấp một mô hình pipeline với các quy tắc đánh giá và tối ưu ở mức thư viện/runtime, nhưng không hứa hẹn một bộ tối ưu truy vấn toàn cục tương đương.

Điều này có một số hệ quả:

- Đừng giả định runtime tự đổi mọi thứ tự `filter` và `map` để giảm chi phí.
- Đừng giả định một predicate được đẩy xuống nguồn dữ liệu bên ngoài. Điều đó chỉ xảy ra nếu thư viện hoặc provider có cơ chế riêng.
- Đừng giả định Stream sẽ tự chọn thuật toán tốt nhất dựa trên thống kê nghiệp vụ.
- Đừng đặt side effect trong biểu thức rồi kỳ vọng optimizer luôn gọi chúng theo đúng thứ tự viết.

Pipeline có thể được triển khai bằng cách kết hợp các stage để tránh tạo collection trung gian cho từng bước. JVM JIT cũng có thể inline hoặc tối ưu mã đã nóng. Những tối ưu này phụ thuộc implementation và runtime; chúng không biến Stream thành một query planner có thể tùy ý thay đổi ngữ nghĩa.

### Thứ tự operation vẫn có ý nghĩa

Giả sử chỉ cần tên của đơn hàng đã thanh toán. Nếu `isPaid` rẻ và `customerName` tốn chi phí, cách viết sau tránh gọi `customerName` cho các đơn không phù hợp:

```java
List<String> names = orders.stream()
    .filter(Order::isPaid)
    .map(Order::customerName)
    .toList();
```

Đổi thành `map` trước `filter` có thể yêu cầu tạo tên cho mọi đơn hàng và thay đổi hành vi nếu hàm ánh xạ ném lỗi hoặc có tác dụng phụ. Hãy viết thứ tự theo ý nghĩa và chi phí của phép biến đổi, đồng thời chỉ dựa vào các bảo đảm mà API đưa ra.

## 10. Short-circuiting và số phần tử thực sự được xử lý

Các operation như `findFirst`, `findAny`, `anyMatch`, `allMatch`, `noneMatch` và `limit` có thể kết thúc khi đã đủ dữ liệu để trả kết quả. Điều này rất hữu ích với stream lớn hoặc vô hạn, nhưng khiến side effect trong pipeline không thể được xem là hành động áp dụng lên toàn bộ nguồn.

Ví dụ:

```java
Optional<Order> firstOverdue = orders.stream()
    .filter(Order::isOverdue)
    .findFirst();
```

Stream có encounter order có thể dừng sau khi tìm thấy phần tử đầu tiên phù hợp. Với `findAny`, runtime có thể trả về bất kỳ phần tử phù hợp nào, đặc biệt trong parallel stream.

Với nguồn vô hạn, operation short-circuit có thể cho kết quả hữu hạn:

```java
List<Integer> firstTen = Stream.iterate(0, n -> n + 1)
    .limit(10)
    .toList();
```

Ngược lại, thao tác cần toàn bộ dữ liệu như `sorted` không thể hoàn tất trên một nguồn vô hạn không có giới hạn. Khi thiết kế pipeline, hãy xác định operation nào có thể dừng sớm và operation nào phải quan sát toàn bộ nguồn.

## 11. Encounter order và kết quả song song

Một số nguồn có encounter order, ví dụ danh sách. Một số nguồn không có thứ tự xác định, hoặc pipeline có thể bỏ yêu cầu thứ tự bằng `unordered()`.

- `forEach` trên parallel stream không bảo đảm thứ tự gọi action.
- `forEachOrdered` giữ encounter order nếu có, nhưng có thể giảm song song.
- `findFirst` yêu cầu phần tử đầu theo encounter order khi nguồn có thứ tự.
- `findAny` cho phép chọn bất kỳ phần tử phù hợp và thường thuận lợi hơn cho song song.
- `unordered()` có thể cho phép runtime tự do hơn, nhưng thay đổi những gì chương trình được phép giả định về thứ tự.

Thứ tự không chỉ là cách hiển thị. Nó có thể ảnh hưởng kết quả nếu pipeline dùng `limit`, `skip`, `findFirst`, `distinct` hoặc logic nghiệp vụ phụ thuộc “phần tử đầu tiên”. Đừng bỏ order constraint chỉ để tăng tốc nếu thứ tự có ý nghĩa.

## 12. Exception và tác dụng phụ một phần

Lambda có thể ném exception khi được đánh giá. Exception thường truyền ra khỏi terminal operation và làm pipeline kết thúc bất thường. Nhưng các hành động đã xảy ra trước khi lỗi xuất hiện không tự động được hoàn tác.

Ví dụ:

```java
orders.stream()
    .filter(Order::isPaid)
    .forEach(order -> paymentGateway.capture(order));
```

Nếu việc capture thành công cho một số đơn rồi một lần gọi tiếp theo thất bại, Stream không rollback những giao dịch đã capture. Nếu ứng dụng thử lại toàn bộ pipeline, các đơn đã xử lý có thể bị capture lần nữa nếu dịch vụ không hỗ trợ idempotency.

Với hành động bên ngoài, cần thiết kế:

1. **Idempotency:** cùng một yêu cầu lặp lại không tạo tác dụng phụ trùng lặp.
2. **Ghi nhận tiến độ:** biết phần tử nào đã xử lý thành công.
3. **Chính sách lỗi:** dừng toàn bộ, tiếp tục với phần tử khác hay đưa lỗi vào kết quả riêng.
4. **Transaction hoặc workflow:** xác định phạm vi có thể commit/rollback và cách bù trừ khi dịch vụ ngoài không hỗ trợ transaction chung.
5. **Retry có kiểm soát:** phân biệt lỗi tạm thời với lỗi nghiệp vụ không thể khắc phục bằng thử lại.

Stream chỉ điều phối phép duyệt và gọi lambda. Nó không phải transaction manager, message broker hay workflow engine.

## 13. Tách tính toán thuần khỏi bước tạo tác dụng phụ

Một thiết kế dễ kiểm thử là chia công việc thành hai phần:

1. Dùng pipeline để lọc, ánh xạ và tạo danh sách hành động cần thực hiện.
2. Dùng một bước riêng để thực hiện hành động, ghi nhận kết quả và xử lý lỗi.

Ví dụ:

```java
List<PaymentCommand> commands = orders.stream()
    .filter(Order::isPaid)
    .filter(Order::needsCapture)
    .map(order -> new PaymentCommand(order.id(), order.amount()))
    .toList();

for (PaymentCommand command : commands) {
    paymentGateway.capture(command);
}
```

Phần Stream tạo ra các command từ dữ liệu. Phần vòng lặp thể hiện rõ hành động có tác dụng phụ và có thể được bổ sung logging, retry, transaction hoặc xử lý lỗi theo từng command.

Với khối lượng lớn, có thể dùng batch hoặc một workflow chuyên dụng thay vì giữ toàn bộ command trong bộ nhớ. Điểm quan trọng là ranh giới tác dụng phụ được thể hiện rõ và có cơ chế theo dõi.

## 14. Tài nguyên và vòng đời của Stream

Một Stream chỉ được tiêu thụ một lần. Sau terminal operation, không thể tái sử dụng cùng pipeline như một collection. Nếu cần chạy nhiều phép tính độc lập, hãy tạo Stream mới từ nguồn hoặc lưu kết quả trung gian có chủ ý.

Một số nguồn là tài nguyên cần đóng, ví dụ `Files.lines`:

```java
try (Stream<String> lines = Files.lines(path)) {
    long errorCount = lines
        .filter(line -> line.contains("ERROR"))
        .count();
}
```

Khối `try` đảm bảo Stream được đóng để giải phóng tài nguyên nguồn. Không phải mọi Stream đều cần đóng, nhưng khi API tạo Stream gắn với file, socket hoặc tài nguyên khác, phải đọc hợp đồng và quản lý vòng đời tương ứng.

## 15. Khi nào parallel stream có lợi?

Parallel stream có thể hữu ích khi:

- Nguồn dữ liệu chia nhỏ hiệu quả.
- Số phần tử đủ lớn để bù chi phí chia task và kết hợp kết quả.
- Phép tính trên mỗi phần tử tương đối độc lập và đủ tốn CPU.
- Các hàm stateless, non-interfering và không tranh chấp trạng thái dùng chung.
- Không cần giữ thứ tự ở những nơi có thể bỏ yêu cầu thứ tự.

Nó có thể kém hiệu quả hoặc gây rủi ro khi:

- Dữ liệu nhỏ, phép tính quá nhẹ.
- Pipeline chứa `sorted`, `distinct`, `limit` có thứ tự hoặc các thao tác cần phối hợp nhiều.
- Mỗi phần tử gọi dịch vụ mạng, đĩa hoặc thao tác blocking.
- Có trạng thái dùng chung, khóa hoặc ghi vào một tài nguyên tuần tự.
- Cần thứ tự hành động chặt chẽ hoặc transaction cho toàn bộ công việc.
- Chương trình chạy trong môi trường có giới hạn luồng hoặc dùng chung common ForkJoinPool với công việc khác.

Không nên chuyển sang parallel chỉ vì cú pháp đơn giản. Hãy đo bằng dữ liệu đại diện và tải gần với môi trường triển khai.

## 16. Đo lường và kiểm thử pipeline

Để đánh giá pipeline, cần đo cả kết quả lẫn hành vi thực thi:

- **Độ đúng:** kết quả có đáp ứng điều kiện nghiệp vụ không?
- **Số lần đánh giá:** lambda được gọi bao nhiêu lần trong các trường hợp short-circuit hoặc tối ưu?
- **Thứ tự:** kết quả và tác dụng phụ có tuân theo encounter order cần thiết không?
- **Đồng thời:** có race condition, mất cập nhật hoặc tranh chấp khóa không?
- **Bộ nhớ:** thao tác stateful có giữ quá nhiều phần tử hoặc tạo kết quả trung gian lớn không?
- **Hiệu năng:** đo thời gian, CPU, allocation và throughput với stream tuần tự và song song.
- **Khả năng phục hồi:** nếu lambda ném exception sau một số hành động, trạng thái bên ngoài có thể được xác định và xử lý tiếp không?

Không nên viết kiểm thử phụ thuộc vào số lần gọi `peek` hoặc một intermediate operation nếu API cho phép elide stage. Hãy kiểm thử kết quả được quy định và đặt instrumentation ở vị trí có hợp đồng rõ ràng. Với hiệu năng JVM, dùng benchmark phù hợp như JMH, tránh kết luận từ một lần chạy thủ công vì JIT warm-up, garbage collection và cache có thể làm số đo sai lệch.

## 17. Checklist trước khi đưa pipeline vào sản xuất

Trước khi hoàn thiện một pipeline, hãy kiểm tra:

1. Lambda có stateless và non-interfering không?
2. Có side effect nào đang nằm trong `map`, `filter` hoặc `peek` không?
3. Có terminal operation short-circuit khiến chỉ một phần nguồn được xử lý không?
4. Pipeline có chạy song song không; nếu có, shared state có an toàn và kết quả có còn đúng không?
5. Có cần encounter order không; có operation nào làm mất hoặc tốn chi phí giữ order không?
6. Nếu dùng `reduce`, identity và accumulator/combiner có thỏa hợp đồng kết hợp không?
7. Nếu dùng `collect`, supplier, accumulator và combiner có phối hợp đúng khi song song không?
8. Có operation stateful như `distinct`, `sorted`, `skip` hoặc `limit` trên dữ liệu lớn không?
9. Nếu có exception, tác dụng phụ nào đã hoàn tất và retry có an toàn không?
10. Stream có gắn với tài nguyên cần đóng không?
11. Hiệu năng đã được đo trên dữ liệu đại diện chưa?

## Kết luận

Java Stream giúp diễn đạt phép biến đổi dữ liệu bằng pipeline và trì hoãn việc thực thi cho đến terminal operation. Tính linh hoạt này cho phép runtime kết hợp các stage, dừng sớm hoặc chạy song song, nhưng cũng giới hạn những gì người viết có thể giả định về số lần gọi hàm, thứ tự và việc thực hiện từng stage.

Các behavioral parameter nên stateless và non-interfering. Hãy tránh side effect trong intermediate operation, dùng `collect`/`reduce` đúng hợp đồng để tạo kết quả, và đặt hành động ghi dữ liệu hoặc gọi dịch vụ ở bước có thể theo dõi, thử lại và xử lý lỗi. Stream không tự cung cấp transaction hay optimizer truy vấn toàn cục; hiểu rõ giới hạn đó giúp pipeline vừa đúng vừa có hiệu năng phù hợp.
