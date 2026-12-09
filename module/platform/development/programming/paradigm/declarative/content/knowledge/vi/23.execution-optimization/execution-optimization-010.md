# Song song hóa và các yêu cầu về thứ tự, tính kết hợp, tác dụng phụ

Trong **Declarative Programming (lập trình khai báo)**, chương trình mô tả kết quả hoặc điều kiện cần thỏa mãn, còn engine quyết định cách thực thi. Engine có thể chia dữ liệu thành nhiều phần, chạy các phần trên nhiều luồng hoặc máy khác nhau, rồi kết hợp kết quả. Khả năng này giúp tận dụng CPU và tăng thông lượng, nhưng chỉ an toàn khi cách thực thi song song bảo toàn ý nghĩa của đặc tả.

Một phép tính chạy tuần tự có thể dựa vào thứ tự phần tử, trạng thái dùng chung hoặc tác dụng phụ. Khi chuyển sang song song, thứ tự thực hiện có thể thay đổi, nhiều phần tử được xử lý đồng thời và kết quả trung gian được kết hợp theo một cấu trúc khác. Nếu phép tính không thỏa các yêu cầu đại số hoặc có side effect không được kiểm soát, kết quả có thể sai, không ổn định hoặc khó tái hiện.

Bài này tập trung vào điều kiện để song song hóa an toàn: phân biệt thứ tự quan sát với thứ tự thực thi, hiểu tính kết hợp và giao hoán, nhận diện phép tính thuần, tổ chức reduction, quản lý tác dụng phụ và kiểm chứng kết quả giữa cách chạy tuần tự với cách chạy song song.

## 1. Vì sao engine muốn song song hóa?

Một pipeline khai báo thường mô tả các bước biến đổi hoặc điều kiện trên tập dữ liệu:

~~~java
long total = orders.stream()
    .filter(order -> order.isPaid())
    .mapToLong(Order::amountInCents)
    .sum();
~~~

Đặc tả ở đây là: chọn các đơn đã thanh toán, lấy số tiền và tính tổng. Nếu dữ liệu đủ lớn, engine có thể chia tập đơn thành nhiều partition, tính tổng từng phần rồi cộng các tổng con.

~~~mermaid
flowchart TD
    A[Input collection] --> B[Partition data]
    B --> C1[Worker 1]
    B --> C2[Worker 2]
    B --> C3[Worker 3]
    C1 --> D[Partial result]
    C2 --> E[Partial result]
    C3 --> F[Partial result]
    D --> G[Combine]
    E --> G
    F --> G
    G --> H[Final result]
~~~

Song song hóa có thể:

- Giảm thời gian hoàn thành một tác vụ khi có đủ CPU và công việc có thể chia nhỏ.
- Tăng thông lượng khi nhiều partition được xử lý cùng lúc.
- Khai thác dữ liệu phân tán mà không cần đưa toàn bộ dữ liệu về một máy.
- Cho phép optimizer chọn cách thực thi phù hợp với kích thước dữ liệu và tài nguyên.

Tuy nhiên, song song hóa cũng tạo chi phí:

- Chia partition và lập lịch worker.
- Trao đổi dữ liệu giữa worker.
- Kết hợp kết quả trung gian.
- Đồng bộ hoặc khóa khi có trạng thái dùng chung.
- Chuyển dữ liệu qua mạng trong hệ thống phân tán.
- Xử lý retry, timeout và worker thất bại.

Với tập nhỏ hoặc tác vụ rất nhẹ, chi phí này có thể lớn hơn lợi ích. Một query khai báo không đồng nghĩa engine bắt buộc phải chạy song song.

## 2. Thứ tự thực thi và thứ tự kết quả là hai khái niệm khác nhau

Khi nói một pipeline có thứ tự, cần xác định thứ tự nào đang được bảo đảm:

1. **Encounter order:** thứ tự phần tử trong nguồn đầu vào hoặc thứ tự logic mà API công bố.
2. **Execution order:** thứ tự worker thực sự bắt đầu và hoàn thành phép tính.
3. **Result order:** thứ tự phần tử hoặc kết quả được trả về cho caller.
4. **Side-effect order:** thứ tự các hành động bên ngoài như ghi log, gửi message hoặc cập nhật database.

Một pipeline có thể giữ result order nhưng thực hiện từng phần tử theo execution order khác. Ngược lại, một pipeline có thể không bảo đảm result order dù nguồn ban đầu có thứ tự.

### Ví dụ

~~~java
List<Integer> result = List.of(1, 2, 3, 4)
    .parallelStream()
    .map(value -> value * 10)
    .toList();
~~~

Với stream có encounter order và terminal operation giữ thứ tự, danh sách kết quả vẫn theo thứ tự logic của nguồn. Điều đó không có nghĩa worker đã xử lý 1 rồi đến 2 rồi đến 3 rồi đến 4. Các phép map có thể chạy đồng thời và hoàn tất theo thứ tự khác.

Nếu hành động quan sát được thứ tự thực thi, chẳng hạn in ra console trong map, output log có thể xen kẽ hoặc khác nhau giữa các lần chạy.

### Không dựa vào thứ tự worker

Nếu yêu cầu nghiệp vụ cần xử lý A trước B, phải mô tả dependency hoặc dùng cơ chế tuần tự phù hợp. Không nên giả định việc đặt A trước B trong source code sẽ ép các worker thực hiện theo thứ tự đó.

## 3. Thứ tự trong SQL và query engine

Quan hệ trong mô hình quan hệ được xem như một tập hoặc đa tập hàng; SQL không bảo đảm thứ tự trả về nếu query không có ORDER BY.

~~~sql
SELECT id, total_amount
FROM orders
WHERE status = 'PAID';
~~~

Database có thể chọn index scan, table scan, parallel scan hoặc plan khác. Thứ tự hàng trả về có thể thay đổi theo plan, thống kê, dữ liệu và tải hệ thống.

Nếu giao diện cần sắp xếp theo thời gian:

~~~sql
SELECT id, total_amount
FROM orders
WHERE status = 'PAID'
ORDER BY created_at, id;
~~~

Thêm khóa phụ như id tạo thứ tự ổn định khi nhiều hàng có cùng created_at. Nếu chỉ ORDER BY created_at mà nhiều hàng trùng timestamp, thứ tự giữa các hàng đồng hạng vẫn chưa được xác định đầy đủ.

### LIMIT, OFFSET và thứ tự ổn định

LIMIT/OFFSET mà không có ORDER BY không xác định một trang kết quả ổn định. Ngay cả khi có ORDER BY, nếu khóa sắp xếp không duy nhất, các hàng đồng hạng có thể chuyển vị trí giữa các lần truy vấn.

Với pagination, hãy chọn một thứ tự tổng (total order), thường bằng cách thêm khóa duy nhất:

~~~sql
SELECT id, created_at
FROM orders
ORDER BY created_at, id
LIMIT 50 OFFSET 100;
~~~

Với dữ liệu thay đổi liên tục, keyset pagination có thể ổn định và hiệu quả hơn OFFSET, nhưng vẫn cần định nghĩa khóa sắp xếp và điều kiện tiếp trang rõ ràng.

### Optimizer có thể đổi thứ tự xử lý

Database optimizer có thể:

- Đẩy predicate xuống gần nơi đọc dữ liệu.
- Đổi thứ tự join.
- Chọn index khác.
- Chia aggregate hoặc scan thành nhiều phần.
- Thực hiện các phần query trên nhiều worker.

Các biến đổi này được phép khi bảo toàn semantics SQL. Không viết query dựa vào giả định rằng database sẽ đánh giá vế trái của AND trước vế phải hoặc sẽ chạy predicate theo thứ tự văn bản.

## 4. Tính kết hợp là điều kiện cốt lõi của reduction song song

Một phép toán hai ngôi ⊗ có tính kết hợp nếu:

\[
(a \otimes b) \otimes c = a \otimes (b \otimes c)
\]

Nghĩa là thay đổi cách nhóm các phần tử không làm thay đổi kết quả.

Ví dụ phép cộng số nguyên không tràn:

\[
(a+b)+c = a+(b+c)
\]

Vì vậy engine có thể tính:

- Worker 1: a + b.
- Worker 2: c + d.
- Combiner: (a + b) + (c + d).

Thay vì phải cộng từng phần tử theo một chuỗi duy nhất.

### Phân biệt kết hợp và giao hoán

Tính kết hợp cho phép đổi cách đặt ngoặc. Tính giao hoán cho phép đổi thứ tự toán hạng:

\[
a \otimes b = b \otimes a
\]

| Tính chất | Cho phép thay đổi điều gì? | Ví dụ |
|---|---|---|
| Kết hợp (associative) | Cách nhóm toán hạng | (a+b)+c = a+(b+c) |
| Giao hoán (commutative) | Thứ tự toán hạng | a+b = b+a |
| Có phần tử đơn vị | Ghép với giá trị trung tính | a+0 = a |
| Có tính đóng | Kết quả vẫn thuộc miền kiểu | Integer + Integer → Integer theo kiểu đã chọn |

Một reduction song song thường cần phép toán kết hợp và một identity đúng. Giao hoán giúp engine tự do đổi cả thứ tự partition; nếu không giao hoán, engine vẫn có thể song song hóa khi bảo toàn encounter order và kết hợp các đoạn theo thứ tự thích hợp.

### Ví dụ không giao hoán nhưng vẫn có thể kết hợp

Nối chuỗi có tính kết hợp:

\[
(a+b)+c = a+(b+c)
\]

nhưng không giao hoán:

\[
a+b \ne b+a
\]

Nếu nguồn có thứ tự và hệ thống giữ thứ tự đoạn khi combine, phép nối chuỗi vẫn có thể được chia thành nhiều đoạn rồi ghép lại đúng thứ tự. Nếu engine tự do đảo thứ tự các đoạn, kết quả sẽ khác.

## 5. Identity và cấu trúc monoid

Một tập hợp cùng phép toán kết hợp và phần tử đơn vị tạo thành một monoid. Mô hình này hữu ích khi thiết kế reduction:

- Các phần tử thuộc cùng một miền giá trị.
- Phép combine đóng trên miền đó.
- Phép combine có tính kết hợp.
- Có identity e sao cho e ⊗ a = a và a ⊗ e = a.

Ví dụ:

| Phép toán | Identity | Điều kiện cần chú ý |
|---|---|---|
| Cộng số nguyên | 0 | Tràn số và miền giá trị |
| Nhân số | 1 | Tràn số và độ chính xác |
| Min trên số | Giá trị lớn nhất theo miền | Cần biểu diễn empty input |
| Max trên số | Giá trị nhỏ nhất theo miền | Cần biểu diễn empty input |
| Hợp tập hợp | Tập rỗng | Equality và semantics phần tử |
| Nối chuỗi | Chuỗi rỗng | Thứ tự phần tử |
| AND Boolean | TRUE | Semantics Boolean hai giá trị |
| OR Boolean | FALSE | Semantics Boolean hai giá trị |

Với min/max, identity phải được chọn theo miền và kiểu dữ liệu. Một lựa chọn khác là dùng Optional hoặc một accumulator có trạng thái empty, thay vì dùng sentinel có thể là dữ liệu hợp lệ.

### Vì sao identity quan trọng?

Engine có thể tạo partition rỗng, khởi tạo accumulator cho từng worker hoặc kết hợp kết quả theo nhiều cây khác nhau. Nếu identity sai, kết quả của input rỗng hoặc partition rỗng sẽ sai.

Không dùng một identity tùy tiện chỉ để API compile được. Hãy định nghĩa rõ empty input mang nghĩa gì theo nghiệp vụ.

## 6. Những phép tính không an toàn khi thay đổi cách nhóm

Không phải phép toán quen thuộc nào cũng kết hợp chính xác trong kiểu máy:

### Số thực dấu phẩy động

~~~java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;
double right = a + (b + c);
~~~

Theo IEEE 754, phép cộng floating point có thể mất độ chính xác do làm tròn sau mỗi phép tính. Hai cách nhóm có thể cho kết quả khác nhau. Vì thế, sum trên double có thể thay đổi chút ít khi chạy song song hoặc khi thứ tự reduction thay đổi.

Nếu nghiệp vụ yêu cầu tổng tiền chính xác, dùng kiểu decimal phù hợp như BigDecimal với precision và rounding policy được xác định. Tuy vậy, phép tính BigDecimal có MathContext giới hạn precision hoặc rounding ở từng bước cũng có thể phụ thuộc cách nhóm; phải kiểm tra contract cụ thể.

### Tràn số nguyên

Java int/long có phép cộng wrap-around khi tràn, nên kết quả máy có thể có tính kết hợp theo modulo của kiểu. Nhưng nếu yêu cầu nghiệp vụ là số nguyên toán học không tràn, việc wrap-around là sai dù kết quả giữa hai cách nhóm có thể giống nhau.

Có thể dùng Math.addExact để phát hiện overflow. Khi tính song song, exception có thể được phát hiện ở partition khác nhau và thứ tự báo lỗi không cố định. Cần định nghĩa chính sách lỗi và miền giá trị trước khi parallelize.

### Phép trừ và phép chia

Phép trừ không kết hợp:

\[
(a-b)-c \ne a-(b-c)
\]

Phép chia cũng không kết hợp. Không dùng chúng trực tiếp làm combiner reduction trừ khi đã biến đổi bài toán thành accumulator có phép combine đúng.

Ví dụ, tính trung bình không nên lấy trung bình của các trung bình con nếu partition có kích thước khác nhau. Hãy giữ tổng và số lượng:

~~~java
record AverageState(long sum, long count) {
    AverageState combine(AverageState other) {
        return new AverageState(
            Math.addExact(sum, other.sum),
            Math.addExact(count, other.count)
        );
    }

    double average() {
        return count == 0 ? 0.0 : (double) sum / count;
    }
}
~~~

Ví dụ này giả định tổng không overflow và chính sách empty input trả 0. Trong nghiệp vụ thật, có thể trả Optional hoặc từ chối dữ liệu rỗng thay vì dùng 0.

## 7. Thiết kế accumulator thay vì chỉ nghĩ đến kết quả cuối

Để song song hóa một phép tổng hợp, hãy xác định:

1. Kiểu accumulator.
2. Cách tạo accumulator rỗng.
3. Cách thêm một phần tử vào accumulator.
4. Cách kết hợp hai accumulator.
5. Cách lấy kết quả cuối cùng.

Ví dụ đếm số đơn đã thanh toán:

~~~java
long count = orders.parallelStream()
    .filter(Order::isPaid)
    .count();
~~~

Engine có thể đếm từng partition rồi cộng số đếm. Phép cộng count có identity 0 và kết hợp.

Với trung bình, accumulator cần ít nhất sum và count. Với variance, có thể dùng accumulator ổn định số học như Welford và công thức kết hợp các state thống kê. Không lấy trung bình các partition rồi trung bình tiếp nếu kích thước partition không bằng nhau.

### Collector trong Java Stream

Collector mô tả quá trình tích lũy có thể hỗ trợ song song thông qua supplier, accumulator, combiner và finisher:

~~~java
Map<String, Long> paidCountByCountry = orders.parallelStream()
    .filter(Order::isPaid)
    .collect(Collectors.groupingByConcurrent(
        Order::countryCode,
        Collectors.counting()
    ));
~~~

Collector phù hợp giúp thư viện quản lý accumulator và combine. Cần chọn collector theo yêu cầu thứ tự và tính an toàn luồng. Collector concurrent có thể cập nhật map dùng chung và không giữ encounter order của kết quả theo cách groupingBy thông thường có thể giữ.

## 8. Reduce trong Java Stream

Stream API có các dạng reduce khác nhau. Khi dùng parallel stream, identity, accumulator và combiner phải tuân theo contract để kết quả không phụ thuộc cách chia partition.

### Reduce một identity và một accumulator

~~~java
int total = values.parallelStream()
    .reduce(0, Integer::sum);
~~~

Identity 0 phải là identity của phép cộng; phép cộng phải kết hợp trên miền giá trị được dùng.

### Reduce có combiner riêng

~~~java
int total = values.parallelStream()
    .reduce(
        0,
        (left, right) -> left + right,
        Integer::sum
    );
~~~

Accumulator và combiner phải tương thích. Với cùng dữ liệu, kết quả phải phù hợp dù engine chia partition khác nhau.

### Không dùng mutable identity sai cách

Ví dụ dễ sai:

~~~java
List<String> result = values.parallelStream()
    .reduce(
        new ArrayList<>(),
        (list, value) -> {
            list.add(value);
            return list;
        },
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
~~~

Identity mutable có thể bị dùng trong nhiều partition và bị sửa đồng thời hoặc chia sẻ không đúng cách. Dùng collect với supplier tạo container riêng cho từng accumulation:

~~~java
List<String> result = values.parallelStream()
    .map(Object::toString)
    .collect(Collectors.toList());
~~~

Hãy dùng reduce cho phép gộp giá trị bất biến; dùng collect cho quá trình tích lũy vào container mutable theo contract của Collector.

## 9. Encounter order trong Java Stream

Stream có nguồn ordered như List thường có encounter order. Một số thao tác bảo toàn thứ tự logic; một số terminal operation hoặc intermediate operation cho phép bỏ yêu cầu đó.

| API/operation | Ý nghĩa về thứ tự |
|---|---|
| map/filter trên ordered stream | Bảo toàn encounter order của các phần tử còn lại |
| sorted | Tạo thứ tự theo comparator |
| forEach | Không cam kết thứ tự xử lý trên parallel stream |
| forEachOrdered | Gửi hành động theo encounter order |
| findFirst | Chọn phần tử đầu theo encounter order nếu có |
| findAny | Cho phép chọn phần tử bất kỳ |
| unordered | Bỏ ràng buộc encounter order cho các bước sau |

### forEach và forEachOrdered

~~~java
items.parallelStream().forEach(this::process);
~~~

Các lời gọi process có thể chạy đồng thời và theo thứ tự không xác định.

~~~java
items.parallelStream().forEachOrdered(this::writeInOrder);
~~~

forEachOrdered bảo đảm hành động được thực hiện theo encounter order, nhưng có thể giảm lợi ích song song ở phần tiêu thụ kết quả. Các phép biến đổi trước đó vẫn có thể được tính song song nếu pipeline và nguồn cho phép.

Nếu hành động writeInOrder cập nhật một tài nguyên ngoài, cần xử lý lỗi và tính idempotent riêng. Giữ thứ tự không tự động tạo transaction hoặc rollback.

### unordered không có nghĩa là dữ liệu bị xáo trộn bắt buộc

Gọi unordered cho phép engine bỏ bảo đảm encounter order. Engine có thể vẫn trả về cùng thứ tự trong một lần chạy, nhưng ứng dụng không được dựa vào điều đó.

## 10. Phép biến đổi thuần và stateless

Phép biến đổi thuần (pure function) có hai đặc điểm:

- Cùng input trong cùng môi trường cho cùng output.
- Không tạo side effect quan sát được ngoài giá trị trả về.

Ví dụ:

~~~java
int normalizedPrice(int cents) {
    return Math.max(0, cents);
}
~~~

Hàm này dễ chạy song song vì mỗi lần gọi độc lập và không sửa trạng thái dùng chung.

Ví dụ phụ thuộc trạng thái:

~~~java
int nextNumber() {
    return sharedCounter++;
}
~~~

Kết quả phụ thuộc thứ tự gọi và trạng thái chung. Nếu nhiều worker gọi đồng thời mà không đồng bộ, có thể xảy ra race condition hoặc mất cập nhật.

Stream API yêu cầu behavioral parameter thường là non-interfering và stateless. Điều đó giúp engine chia pipeline thành nhiều phần mà không làm thay đổi dữ liệu nguồn hoặc phụ thuộc vào trạng thái tích lũy bên ngoài.

### Stateless không đồng nghĩa với thread-safe

Một lambda có thể không giữ state riêng nhưng vẫn gọi một service không thread-safe. Cần xét toàn bộ dependency mà hàm sử dụng, không chỉ biến local trong lambda.

## 11. Side effect và race condition

Side effect là thay đổi có thể quan sát bên ngoài giá trị trả về: sửa biến, ghi file, cập nhật database, gửi message, gọi API hoặc thay đổi object dùng chung.

Ví dụ:

~~~java
List<Order> paid = new ArrayList<>();

orders.parallelStream()
    .filter(Order::isPaid)
    .forEach(paid::add);
~~~

ArrayList không an toàn khi nhiều worker cùng add. Kết quả có thể mất phần tử, hỏng cấu trúc hoặc gây lỗi.

Một cách sửa là dùng collector:

~~~java
List<Order> paid = orders.parallelStream()
    .filter(Order::isPaid)
    .toList();
~~~

Collector để Stream quản lý quá trình gom kết quả theo contract. Nhưng nếu từng phần tử phải cập nhật một hệ thống bên ngoài, collector không giải quyết side effect đó.

### Atomic không có nghĩa là đúng nghiệp vụ

~~~java
AtomicLong total = new AtomicLong();

orders.parallelStream()
    .filter(Order::isPaid)
    .forEach(order -> total.addAndGet(order.amountInCents()));
~~~

AtomicLong tránh mất cập nhật khi nhiều thread cùng tăng tổng. Tuy nhiên:

- Mỗi lần cập nhật vẫn tranh chấp một điểm ghi chung.
- Kết quả có thể không tái hiện thứ tự cập nhật.
- Overflow vẫn có thể xảy ra.
- Nếu callback còn làm thêm hành động khác, các hành động không trở thành một transaction.

Với phép tổng hợp, reduce thường biểu đạt đúng ý định hơn việc sửa biến atomic từ mỗi phần tử.

## 12. Side effect bên ngoài và giới hạn của song song hóa

Các hành động sau có thể không an toàn khi được gọi đồng thời:

- Gửi email hoặc SMS.
- Thu tiền hoặc hoàn tiền.
- Cập nhật trạng thái đơn hàng.
- Ghi vào file chung.
- Gọi API có rate limit.
- Phát message mà consumer yêu cầu thứ tự.
- Ghi log có yêu cầu trình tự audit.

Không nên đặt các hành động này vào map/filter/reduce như thể chúng chỉ là phép tính. Hãy tách giai đoạn xác định công việc khỏi giai đoạn thực hiện tác động bên ngoài.

Một mô hình an toàn hơn:

1. Dùng pipeline thuần để xác định danh sách command cần thực hiện.
2. Gắn idempotency key và dữ liệu cần thiết cho mỗi command.
3. Đưa command vào hàng đợi hoặc worker có giới hạn concurrency.
4. Ghi nhận trạng thái, retry và lỗi theo contract.
5. Đối soát các command chưa rõ kết quả.

Tách hai giai đoạn giúp có thể kiểm thử phần quyết định độc lập với hệ thống bên ngoài. Tuy nhiên, việc gửi command vẫn cần cơ chế transaction/outbox hoặc idempotency phù hợp nếu có yêu cầu tin cậy cao.

## 13. Thứ tự, side effect và short-circuit

Một pipeline tuần tự có thể dừng ngay khi gặp điều kiện đủ:

~~~java
boolean allowed = checks.stream().allMatch(Check::passes);
~~~

allMatch là short-circuiting: có thể dừng khi gặp phần tử false. Với parallel stream, nhiều phần tử có thể đã được gửi cho worker trước khi kết quả false được phát hiện. Engine có thể hủy hoặc bỏ qua công việc còn lại khi có thể, nhưng không bảo đảm rằng mọi callback đang chạy sẽ dừng tức thì.

Vì vậy, không dùng short-circuit để kiểm soát số lần side effect. Nếu callback gửi email, ghi log audit hoặc tăng bộ đếm bên ngoài, có thể có nhiều callback chạy dù kết quả cuối đã xác định.

### findFirst và findAny

~~~java
Optional<Order> first = orders.parallelStream()
    .filter(Order::isPaid)
    .findFirst();
~~~

findFirst cần tôn trọng encounter order và có thể yêu cầu phối hợp giữa partition.

~~~java
Optional<Order> any = orders.parallelStream()
    .filter(Order::isPaid)
    .findAny();
~~~

findAny cho phép trả về kết quả bất kỳ, có thể thuận lợi hơn cho thực thi song song. Chỉ dùng khi mọi phần tử phù hợp đều có thể thay thế nhau theo nghiệp vụ.

## 14. Tính kết hợp của các phép tổng hợp phổ biến

| Phép tổng hợp | Có thể chia và combine? | Điều kiện/giới hạn |
|---|---|---|
| Count | Có | Count và combine bằng cộng |
| Sum số nguyên | Có | Miền overflow và chính sách lỗi rõ |
| Sum số thực | Có, nhưng kết quả có thể sai khác do làm tròn | Chấp nhận sai số hoặc dùng phương pháp số học phù hợp |
| Min/Max | Có | Identity hoặc trạng thái empty được định nghĩa |
| Average | Có | Giữ sum và count, không trung bình các trung bình không trọng số |
| Set union | Có | Phần tử và equality ổn định |
| String concatenation | Có nếu giữ thứ tự khi cần | Không giao hoán |
| List concatenation | Có nếu combine đúng thứ tự | Không giao hoán |
| Trừ tuần tự | Không dùng trực tiếp | Không kết hợp |
| Chọn phần tử đầu | Cần giữ thứ tự | Không thể tùy ý combine |
| Gọi API bên ngoài | Không phải reduction thuần | Cần kiểm soát concurrency và retry |

Một phép toán có thể kết hợp về mặt toán học nhưng vẫn không phù hợp với backend nếu chi phí bộ nhớ hoặc trao đổi dữ liệu quá lớn.

## 15. Associativity không đủ nếu accumulator sai

Giả sử muốn tính trung bình:

~~~text
partition 1: 10, 20
partition 2: 100
~~~

Trung bình từng partition lần lượt là 15 và 100. Trung bình của hai kết quả là 57.5, trong khi trung bình của cả tập là khoảng 43.33.

Nguyên nhân là trung bình không thể combine bằng phép trung bình không trọng số của các trung bình con. Accumulator đúng cần giữ đủ thông tin:

~~~java
record AverageState(long sum, long count) {
    AverageState add(long value) {
        return new AverageState(
            Math.addExact(sum, value),
            Math.addExact(count, 1)
        );
    }

    AverageState combine(AverageState other) {
        return new AverageState(
            Math.addExact(sum, other.sum),
            Math.addExact(count, other.count)
        );
    }
}
~~~

Sau khi combine mọi partition, tính sum/count đúng một lần. Với dữ liệu có thể overflow, cần dùng kiểu rộng hơn, BigInteger hoặc chính sách từ chối. Với decimal, phải cố định precision và rounding policy.

## 16. Song song hóa trong hệ thống phân tán

Trong database phân tán hoặc engine xử lý dữ liệu, partition có thể nằm trên nhiều node. Mô hình thường gồm:

1. Đọc dữ liệu theo partition.
2. Thực hiện filter/map cục bộ.
3. Shuffle hoặc trao đổi dữ liệu nếu cần group/join.
4. Aggregate cục bộ.
5. Combine kết quả cuối.

Các phép toán kết hợp và giao hoán đặc biệt có ích vì engine có thể gom kết quả theo nhiều topology khác nhau.

### Shuffle có chi phí

Một query group by hoặc join có thể phải chuyển dữ liệu qua mạng. Nếu key phân phối lệch, một partition nhận quá nhiều dữ liệu và trở thành bottleneck (data skew).

Tối ưu cần xem:

- Kích thước dữ liệu đầu vào và dữ liệu sau filter.
- Số partition và kích thước mỗi partition.
- Chi phí serialize/deserialize.
- Dung lượng shuffle.
- Network throughput.
- Data skew và partition hot.
- Khả năng spill dữ liệu ra disk.
- Chi phí combine và materialization.

Không nên tăng số worker một cách máy móc. Nhiều worker hơn có thể làm tăng overhead, contention và shuffle.

### Associative combine và partial aggregation

Nếu aggregate có identity và combine associative, engine có thể tổng hợp cục bộ trước khi gửi kết quả qua mạng. Ví dụ count theo country có thể đếm từng country trên mỗi partition rồi combine các count cùng key.

Với phép nối chuỗi hoặc danh sách có thứ tự, engine cần mang thêm thông tin thứ tự partition hoặc sequence key nếu output phải giữ thứ tự ban đầu.

## 17. SQL optimizer và các điều kiện làm giới hạn biến đổi

Relational algebra cho phép nhiều phép biến đổi để optimizer tìm plan tốt hơn. Nhưng có những đặc điểm khiến phép biến đổi bị giới hạn:

- Outer join và NULL có thể làm việc đẩy predicate qua join thay đổi kết quả.
- LIMIT/OFFSET và window function phụ thuộc thứ tự.
- Hàm volatile như thời gian hiện tại hoặc random có thể cho kết quả khác nếu số lần gọi hoặc thời điểm gọi thay đổi.
- UDF có side effect làm mất giả định thuần.
- Transaction isolation và dữ liệu thay đổi ảnh hưởng những gì một query nhìn thấy.
- Locking query và sequence generator có thể có semantics riêng.

Ví dụ, predicate lọc bảng bên phải của LEFT JOIN nếu chuyển từ ON sang WHERE có thể loại các hàng được null-extend, biến hiệu ứng thành gần giống INNER JOIN.

~~~sql
-- Giữ lại mọi customer; chỉ join order PAID.
SELECT c.id, o.id
FROM customer c
LEFT JOIN orders o
  ON o.customer_id = c.id
 AND o.status = 'PAID';
~~~

~~~sql
-- WHERE loại các hàng không có order PAID.
SELECT c.id, o.id
FROM customer c
LEFT JOIN orders o
  ON o.customer_id = c.id
WHERE o.status = 'PAID';
~~~

Hai query không tương đương. Optimizer chỉ được đẩy predicate khi điều kiện logic cho phép.

## 18. Hàm volatile, nondeterministic và user-defined function

Engine có thể cần biết hàm có thể được tính trước, cache hoặc gọi lại hay không:

| Nhóm hàm | Đặc điểm | Hệ quả với tối ưu |
|---|---|---|
| Pure/deterministic | Cùng input cho cùng output, không side effect | Có thể fold, reorder hoặc cache nếu kiểu và context giống nhau |
| Stable trong một statement | Ổn định trong phạm vi statement nhưng thay đổi giữa statement | Chỉ tối ưu trong phạm vi bảo đảm |
| Volatile/nondeterministic | Có thể đổi mỗi lần gọi | Không tự ý fold hoặc deduplicate |
| Side-effecting | Thay đổi trạng thái bên ngoài | Cần kiểm soát thứ tự, số lần gọi và lỗi |

Ví dụ random() hoặc current timestamp không nên bị tính trước khi tạo plan rồi tái sử dụng vô hạn. Một UDF ghi audit log không nên được gọi như predicate thông thường vì optimizer có thể đổi số lần hoặc thứ tự đánh giá.

DSL có user-defined function nên khai báo metadata về determinism, null behavior, cost và side effects. Backend phải từ chối hoặc hạ theo cách an toàn nếu không thể bảo toàn contract.

## 19. Exception, cancellation và retry

Trong pipeline song song, nhiều partition có thể chạy cùng lúc. Nếu một worker ném exception:

- Các worker khác có thể đã hoàn thành hoặc vẫn đang chạy.
- Exception được quan sát có thể không phải lỗi đầu tiên theo thứ tự nguồn.
- Cancellation không nhất thiết dừng tức thì công việc đang thực hiện.
- Một số tác vụ có side effect có thể đã xảy ra trước khi lỗi được báo.

Retry có thể chạy lại partition hoặc toàn bộ task tùy engine. Vì thế, phép tính thuần là lựa chọn tốt: có thể chạy lại mà không tạo tác động bên ngoài. Nếu phải thực hiện side effect, cần idempotency key, deduplication, checkpoint hoặc transaction phù hợp.

Không giả định parallel execution có exactly-once side effect. Exactly-once là thuộc tính của toàn bộ giao thức và hệ thống lưu trữ, không tự phát sinh từ việc dùng một API parallel.

### Cancellation không phải rollback

Hủy task chỉ yêu cầu engine ngừng công việc còn lại khi có thể. Nó không tự hoàn tác:

- Một HTTP request đã được server nhận.
- Một message đã publish.
- Một file đã ghi.
- Một transaction database đã commit.

Nếu có side effect, phải thiết kế compensation hoặc trạng thái workflow riêng.

## 20. Concurrency trong Java: ForkJoin và parallel stream

Parallel stream thường dùng ForkJoinPool chung của JVM. Framework chia task thành các phần nhỏ, worker lấy task để xử lý và kết hợp kết quả.

Điều cần cân nhắc:

- Parallel stream phù hợp hơn với công việc CPU-bound, đủ lớn và có thể chia nhỏ.
- Blocking I/O có thể chiếm worker và làm giảm khả năng xử lý các task khác.
- Common pool là tài nguyên dùng chung; workload khác trong process có thể cạnh tranh.
- Không nên tạo parallel stream lồng nhau mà không hiểu mức độ song song và chi phí.
- Parallelism phụ thuộc cấu hình và môi trường chạy; không hard-code giả định số worker.

Nếu cần kiểm soát executor, timeout, backpressure hoặc workload blocking, dùng cơ chế concurrency phù hợp với ứng dụng thay vì mặc định parallel stream là giải pháp cho mọi tác vụ.

### Chi phí chia nhỏ

Một phép map rất nhẹ trên vài trăm phần tử thường không đáng chạy song song. Lợi ích xuất hiện khi công việc đủ lớn để vượt qua chi phí fork/join, phối hợp và combine.

Hãy benchmark trên dữ liệu đại diện, phần cứng và tải thực tế. Không suy ra hiệu năng chỉ từ số core CPU.

## 21. Thứ tự trong xử lý sự kiện và message

Một số nghiệp vụ yêu cầu các event cùng aggregate được xử lý theo thứ tự:

~~~text
OrderCreated
PaymentAuthorized
OrderShipped
OrderCompleted
~~~

Nếu xử lý event thứ ba trước event thứ hai, trạng thái có thể không hợp lệ. Có thể song song hóa giữa các aggregate độc lập, nhưng giữ thứ tự trong cùng một partition key.

Thiết kế thường dùng:

- Partition key theo aggregate ID.
- Sequence number hoặc version để phát hiện event đến sai thứ tự.
- Consumer idempotent.
- Retry và dead-letter policy.
- Optimistic concurrency hoặc transaction khi cập nhật state.

Đây là song song có giới hạn theo dependency: những công việc độc lập chạy cùng lúc, còn công việc có quan hệ trước-sau được tuần tự hóa.

## 22. Kiểm thử tính đúng đắn của song song hóa

Không chỉ kiểm thử một lần chạy và so sánh output. Cần kiểm tra các tính chất và các tình huống concurrency:

### So sánh tuần tự và song song

Với dữ liệu thuần, chạy cùng đặc tả qua hai execution mode và so sánh kết quả theo semantics:

~~~java
List<Result> sequential = input.stream()
    .map(this::pureTransform)
    .toList();

List<Result> parallel = input.parallelStream()
    .map(this::pureTransform)
    .toList();

assertEquals(sequential, parallel);
~~~

Chỉ so sánh thứ tự nếu contract yêu cầu ordered result. Nếu kết quả là tập hoặc multiset, so sánh theo representation tương ứng.

### Kiểm tra nhiều cách chia partition

Thay đổi kích thước dữ liệu, thứ tự đầu vào, số partition và cách combine. Nếu phép toán được công bố là associative, kết quả phải không phụ thuộc cách nhóm trong miền giá trị đã định nghĩa.

### Kiểm tra race condition

- Chạy lặp nhiều lần với concurrency cao.
- Dùng dữ liệu có key trùng nhau để gây contention.
- Kiểm tra không mất hoặc nhân đôi cập nhật.
- Dùng stress test và concurrency testing tool khi cần.
- Đo deadlock, starvation và thời gian chờ.

### Kiểm tra side effect và retry

- Xác nhận một command có idempotency key ổn định.
- Giả lập timeout sau khi hệ thống ngoài đã nhận request.
- Giả lập worker chết sau side effect nhưng trước checkpoint.
- Xác nhận retry không tạo hành động trùng.
- Đối soát trạng thái không rõ kết quả.

## 23. Benchmark và đo hiệu quả

Benchmark phải so sánh cùng một semantics và dữ liệu:

| Chỉ số | Câu hỏi |
|---|---|
| Wall-clock latency | Một request hoàn thành trong bao lâu? |
| Throughput | Hệ thống xử lý được bao nhiêu request/record mỗi giây? |
| CPU utilization | Worker có tận dụng CPU hay bị chờ? |
| Allocation/GC | Chia task và materialize kết quả tạo bao nhiêu object? |
| Lock contention | Có điểm đồng bộ nào làm mất song song? |
| Network/shuffle | Dữ liệu trao đổi giữa node tốn bao nhiêu? |
| Tail latency | Các request chậm nhất bị ảnh hưởng ra sao? |
| Result correctness | Kết quả có giống contract tuần tự không? |

Với Java microbenchmark, dùng JMH thay vì đo bằng một vòng lặp đơn giản có thể bị JIT, warm-up và dead-code elimination làm sai lệch. Đo cả trường hợp dữ liệu nhỏ và lớn để xác định ngưỡng có lợi.

Một phép song song nhanh hơn nhưng trả kết quả khác, mất thứ tự bắt buộc hoặc tạo side effect trùng là một tối ưu không hợp lệ.

## 24. Các mẫu thiết kế an toàn

### Map rồi reduce bằng phép toán associative

~~~java
long totalPaid = orders.parallelStream()
    .filter(Order::isPaid)
    .mapToLong(Order::amountInCents)
    .sum();
~~~

Điều kiện: phép lọc và map thuần; sum có miền số học và overflow policy rõ; không cần side effect theo từng order.

### Tính state trung gian bất biến

~~~java
record Stats(long count, long total) {
    Stats combine(Stats other) {
        return new Stats(
            Math.addExact(count, other.count),
            Math.addExact(total, other.total)
        );
    }
}
~~~

Accumulator bất biến giúp combine dễ reasoning và tránh sửa chung một object. Vẫn cần xác định overflow và empty identity.

### Song song giữa các aggregate, tuần tự trong aggregate

~~~text
Partition events by aggregate ID
    -> process each aggregate in sequence order
    -> run independent aggregate partitions concurrently
    -> persist versioned state
~~~

Mẫu này giữ dependency trong một aggregate, đồng thời khai thác song song giữa các aggregate độc lập.

### Tách quyết định khỏi tác động bên ngoài

~~~text
Pure rule evaluation
    -> immutable commands
    -> bounded concurrent dispatcher
    -> idempotent external operation
    -> durable outcome
~~~

Pipeline đầu tiên có thể parallelize mạnh hơn vì chỉ tính toán. Dispatcher quản lý concurrency và lỗi theo giới hạn của hệ thống ngoài.

## 25. Checklist trước khi bật parallel execution

Trước khi cho engine thực thi song song, hãy trả lời:

1. Kết quả có phải giữ encounter order không?
2. Thứ tự side effect có phải là một phần của nghiệp vụ không?
3. Phép combine có tính kết hợp không?
4. Có identity đúng cho input hoặc partition rỗng không?
5. Có cần tính giao hoán để đổi thứ tự partition không?
6. Phép tính có thuần, stateless và deterministic không?
7. Có mutable state hoặc dependency không thread-safe không?
8. Kiểu số có thể overflow hoặc mất độ chính xác không?
9. Hàm có volatile, random, I/O hoặc side effect không?
10. Retry/cancellation có thể chạy lại hoặc để lại tác động dở dang không?
11. Có đủ dữ liệu và CPU để bù chi phí chia task không?
12. Đã so sánh kết quả tuần tự/song song và benchmark trên tải thực chưa?

Nếu không trả lời được các câu hỏi về semantics, hãy giữ execution mode đơn giản cho đến khi contract được làm rõ.

## 26. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Parallel nghĩa là nhanh hơn | Có overhead; tác vụ nhỏ hoặc blocking có thể chậm hơn |
| Ordered stream xử lý tuần tự | Encounter order có thể được giữ trong kết quả dù worker chạy đồng thời |
| forEach giữ thứ tự nguồn | Parallel forEach không bảo đảm encounter order |
| Associative đồng nghĩa với commutative | Kết hợp chỉ cho đổi cách nhóm; giao hoán mới cho đổi thứ tự |
| Có atomic là side effect an toàn | Atomic bảo vệ một cập nhật cụ thể, không tạo transaction nghiệp vụ |
| Average các average luôn đúng | Phải giữ sum và count hoặc trọng số |
| Floating point sum luôn giống nhau | Đổi cách nhóm có thể đổi kết quả do rounding |
| Short-circuit bảo đảm không gọi phần tử còn lại | Parallel worker có thể đã bắt đầu xử lý thêm phần tử |
| Cancellation hoàn tác side effect | Cancellation không phải rollback |
| Parallel stream bảo đảm exactly-once | Exactly-once cần giao thức idempotency và lưu trạng thái |
| SQL trả hàng theo thứ tự viết trong query | Chỉ ORDER BY mới định nghĩa thứ tự kết quả |
| Optimizer phải giữ thứ tự predicate | Optimizer được đổi plan khi semantics được bảo toàn |
| Có thể parallelize event cùng aggregate | Phải giữ dependency và thứ tự event trong aggregate |
| Tăng worker luôn tăng throughput | Contention, skew và shuffle có thể làm throughput giảm |

## 27. Liên hệ với lập trình khai báo

Đặc tả khai báo tách điều cần đạt khỏi từng bước thực thi. Engine có thể chọn cách chia partition, sắp xếp công việc, dùng index, chạy song song hoặc kết hợp kết quả. Quyền tự do này chỉ tồn tại trong giới hạn semantics của chương trình.

| Khía cạnh | Câu hỏi về semantics | Hệ quả cho engine |
|---|---|---|
| Thứ tự | Kết quả hoặc side effect có cần đúng thứ tự không? | Giữ encounter order hoặc thêm dependency |
| Associativity | Có thể đổi cách nhóm phép combine không? | Chia reduction thành partial results |
| Commutativity | Có thể đổi thứ tự partition không? | Tự do hơn khi combine |
| Identity | Input rỗng và partition rỗng cho kết quả gì? | Khởi tạo accumulator đúng |
| Purity | Hàm có thay đổi trạng thái bên ngoài không? | Có thể reorder/retry an toàn hơn |
| Determinism | Cùng input có luôn cho cùng output không? | Quyết định cache và constant folding |
| Side effects | Hành động ngoài có thể lặp hoặc đảo thứ tự không? | Cần idempotency, ordering và transaction |

Một chương trình khai báo tốt không chỉ nói rõ kết quả mong muốn. Nó còn xác định đủ các thuộc tính ngữ nghĩa để engine biết phép biến đổi nào được phép. Khi thứ tự, tính kết hợp và side effect được làm rõ, song song hóa trở thành một lựa chọn thực thi có thể kiểm chứng thay vì một giả định về tốc độ.

## 28. Câu hỏi tự kiểm tra

Một hệ thống tính tổng tiền các đơn đã thanh toán và phát sự kiện OrderSummaryReady sau khi tổng hợp. Dữ liệu được chia thành nhiều partition và xử lý bằng nhiều worker.

Hãy xác định:

- Những bước nào là phép tính thuần có thể chạy song song?
- Accumulator nào cần dùng để tính tổng và trung bình?
- Identity của từng phép tổng hợp là gì?
- Vì sao phép trừ không thể dùng trực tiếp làm combiner?
- Khi nào phép nối chuỗi có thể parallelize mà vẫn giữ thứ tự?
- Vì sao double sum có thể sai khác khi đổi cách nhóm?
- Nếu một partition lỗi sau khi đã gửi message, retry phải được thiết kế thế nào?
- Làm thế nào giữ thứ tự event trong cùng một order nhưng chạy song song giữa các order?
- Query SQL cần ORDER BY nào để pagination ổn định?
- Những test và benchmark nào chứng minh parallel mode bảo toàn semantics?

Sau đó giải thích:

- Phân biệt encounter order, execution order, result order và side-effect order.
- Phân biệt associativity với commutativity.
- Vì sao reduction song song cần accumulator và combiner đúng?
- Vì sao atomic counter chưa chắc là cách tổng hợp tốt?
- Vì sao short-circuit không phải cơ chế kiểm soát side effect?
- Vì sao cancellation không hoàn tác một request bên ngoài?
- Khi nào optimizer được đổi thứ tự join hoặc predicate?
- Vì sao parallel execution không tự bảo đảm exactly-once?

Song song hóa an toàn bắt đầu từ việc hiểu phép tính và hợp đồng của nó. Khi engine có thể chia nhỏ, kết hợp và đổi thứ tự mà vẫn giữ đúng kết quả quan sát được, nó mới có không gian để tối ưu hiệu năng một cách đáng tin cậy.
