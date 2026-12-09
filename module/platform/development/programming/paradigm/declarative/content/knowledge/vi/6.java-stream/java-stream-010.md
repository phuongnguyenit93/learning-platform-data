# Thực thi tuần tự hoặc song song và điều kiện kết quả tương đương

Java Stream cho phép mô tả một pipeline xử lý dữ liệu bằng các thao tác như `filter`, `map`, `flatMap`, `sorted`, `reduce` và `collect`. Cùng một pipeline có thể chạy tuần tự hoặc song song. Việc chuyển từ `stream()` sang `parallelStream()` thường chỉ cần thay đổi cách tạo Stream, nhưng không có nghĩa mọi chương trình sẽ tự động cho cùng kết quả, cùng thứ tự hoặc cùng tác dụng phụ.

Muốn dùng song song đúng, cần hiểu **kết quả tương đương** là gì, phép biến đổi nào có thể thực hiện độc lập, phép gộp nào có thể đổi thứ tự, và những tác dụng phụ nào khiến thứ tự thực thi trở nên quan trọng. Engine có thể chia dữ liệu thành nhiều phần, xử lý trên nhiều luồng rồi kết hợp kết quả. Cách làm đó chỉ an toàn khi các thao tác trong pipeline tuân theo hợp đồng của Stream và bài toán cho phép cách chia/gộp ấy.

## 1. Stream mô tả phép biến đổi, không chỉ cách duyệt collection

### Pipeline tuần tự

Ví dụ lấy tổng giá trị của các đơn đã thanh toán:

```java
int total = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .mapToInt(Order::amountInCents)
    .sum();
```

Pipeline mô tả ba ý định: giữ đơn đã thanh toán, ánh xạ mỗi đơn thành số tiền theo xu, rồi tính tổng. Ta không phải viết rõ vòng lặp, biến tích lũy và nhánh điều khiển. Với `stream()`, các phần tử được xử lý theo chế độ tuần tự.

Các thao tác trung gian như `filter` và `mapToInt` thường là lazy: chúng chưa duyệt dữ liệu cho đến khi có terminal operation như `sum`, `toList`, `count` hoặc `forEach`. Vì vậy, pipeline là một mô tả công việc mà thư viện có thể thực thi khi cần kết quả.

### Pipeline song song

Cùng phép biến đổi có thể được yêu cầu chạy song song:

```java
int total = orders.parallelStream()
    .filter(order -> order.status() == Status.PAID)
    .mapToInt(Order::amountInCents)
    .sum();
```

Hoặc chuyển một Stream đã tạo sang chế độ song song:

```java
int total = orders.stream()
    .parallel()
    .filter(order -> order.status() == Status.PAID)
    .mapToInt(Order::amountInCents)
    .sum();
```

Trong trường hợp này, thư viện có thể chia nguồn dữ liệu thành các phần, xử lý từng phần trên các worker và kết hợp các tổng cục bộ. Câu lệnh vẫn mô tả cùng phép lọc, ánh xạ và tổng hợp. Tuy nhiên, lịch chạy cụ thể, luồng xử lý từng phần và thứ tự hoàn tất có thể khác giữa các lần chạy.

### Tuần tự và song song là hai chế độ thực thi

| Khía cạnh | Tuần tự | Song song |
|---|---|---|
| Xử lý phần tử | Thường một luồng xử lý từng phần tử theo pipeline | Có thể chia phần tử thành nhiều phần để xử lý đồng thời |
| Thứ tự hoàn tất | Thường theo encounter order với các thao tác có thứ tự | Có thể hoàn tất theo thứ tự khác encounter order |
| Chia và gộp | Ít chi phí điều phối | Có chi phí chia nguồn, điều phối và gộp kết quả |
| Tác dụng phụ | Vẫn có thể sai nếu thao tác gây nhiễu hoặc phụ thuộc trạng thái | Rủi ro race condition và phụ thuộc thứ tự cao hơn |
| Hiệu năng | Thường phù hợp dữ liệu nhỏ hoặc thao tác rẻ | Có thể tốt với dữ liệu lớn và công việc đủ độc lập |

Chế độ song song là một lựa chọn thực thi. Nó không tự làm cho pipeline đúng hơn hoặc nhanh hơn.

## 2. Kết quả tương đương có nghĩa là gì?

Trước khi so sánh hai chế độ, cần định nghĩa phần nào của kết quả phải giống nhau. Có thể xem xét ít nhất bốn khía cạnh:

1. **Giá trị:** các giá trị kết quả có giống nhau không?
2. **Số lần xuất hiện:** tập kết quả có giữ nguyên số lượng phần tử trùng lặp không?
3. **Thứ tự:** nếu nghiệp vụ yêu cầu thứ tự, kết quả có giữ đúng thứ tự đó không?
4. **Tác dụng quan sát được:** trạng thái bên ngoài, ngoại lệ hoặc thông điệp được phát ra có đúng theo hợp đồng không?

Hai pipeline có thể tương đương về tập giá trị nhưng khác thứ tự. Chúng có thể trả cùng một tổng nhưng ghi log theo thứ tự khác. Hoặc chúng có thể tạo cùng danh sách trong điều kiện bình thường nhưng thất bại khi chạy song song vì cùng sửa một `ArrayList`.

Do đó, “kết quả tương đương” không nhất thiết có nghĩa mọi chi tiết thực thi đều giống nhau. Nó có nghĩa các quan sát mà hợp đồng chương trình cam kết phải giữ nguyên. Nếu thứ tự không phải một phần của hợp đồng, việc thay đổi thứ tự có thể chấp nhận được. Nếu gửi thông báo, cập nhật tài khoản hoặc ghi dữ liệu là một phần của hợp đồng, phải bảo đảm tác dụng phụ không bị lặp hoặc đảo thứ tự ngoài ý muốn.

### Encounter order

Encounter order là thứ tự mà Stream nhận các phần tử từ nguồn, nếu nguồn có thứ tự. Ví dụ, `List` có thứ tự phần tử; `HashSet` không cam kết thứ tự duyệt ổn định. Stream có thể mang đặc tính `ORDERED` hoặc không, tùy nguồn và các thao tác.

Với một Stream có encounter order, nhiều thao tác trung gian và terminal operation được định nghĩa để tôn trọng thứ tự này. Tuy vậy, không phải mọi thao tác đều bảo toàn thứ tự, và một số thao tác có thể được thực hiện song song trong khi vẫn tạo kết quả cuối theo encounter order.

Ví dụ:

```java
List<String> names = List.of("An", "Bình", "Chi", "Dũng");

List<String> result = names.parallelStream()
    .map(name -> name.toUpperCase(Locale.ROOT))
    .toList();
```

`toList()` trên Stream có encounter order giữ thứ tự gặp của các phần tử trong danh sách. Công việc ánh xạ có thể chạy song song, nhưng danh sách kết quả vẫn được sắp xếp theo thứ tự nguồn.

Ngược lại:

```java
names.parallelStream()
    .map(name -> name.toUpperCase(Locale.ROOT))
    .forEach(System.out::println);
```

`forEach` không cam kết hành động được gọi theo encounter order trong trường hợp song song. Nếu cần hành động theo thứ tự gặp, có thể dùng `forEachOrdered`, nhưng việc giữ thứ tự có thể giảm khả năng thực thi song song và ảnh hưởng hiệu năng.

### findFirst và findAny

`findFirst()` yêu cầu phần tử đầu tiên theo encounter order nếu Stream có thứ tự. `findAny()` cho phép trả về phần tử bất kỳ và đặc biệt hữu ích khi xử lý song song nếu không cần chọn phần tử đầu tiên.

```java
Optional<Order> firstPaid = orders.parallelStream()
    .filter(order -> order.status() == Status.PAID)
    .findFirst();

Optional<Order> anyPaid = orders.parallelStream()
    .filter(order -> order.status() == Status.PAID)
    .findAny();
```

Hai biểu thức có thể trả về cùng một đơn trong một lần chạy, nhưng `findAny()` không cam kết chọn đơn đầu tiên. Nếu nghiệp vụ yêu cầu “đơn thanh toán đầu tiên theo thời gian”, phải sắp xếp hoặc chọn theo khóa thời gian và tiêu chí phụ phù hợp; không dùng `findAny()`.

### Bỏ ràng buộc thứ tự khi thật sự không cần

`unordered()` cho phép Stream bỏ yêu cầu encounter order ở những bước tiếp theo. Điều này có thể giúp một số thao tác song song như `distinct`, `limit` hoặc xử lý tập hợp thực hiện hiệu quả hơn, nhưng chỉ dùng khi thứ tự không có ý nghĩa với nghiệp vụ.

```java
Set<String> uniqueRegions = orders.parallelStream()
    .unordered()
    .map(Order::region)
    .collect(Collectors.toSet());
```

Kết quả là tập vùng duy nhất; thứ tự không được yêu cầu. Nếu đầu ra là danh sách dùng cho giao diện hoặc phân trang, cần giữ hoặc thiết lập thứ tự tường minh.

## 3. Điều kiện quan trọng: hàm không gây nhiễu và không phụ thuộc trạng thái

Java Stream yêu cầu các behavioral parameter như predicate, mapper và accumulator thường phải **non-interfering** và **stateless**.

- **Non-interfering:** thao tác không sửa nguồn dữ liệu đang được Stream xử lý trong khi pipeline chạy.
- **Stateless:** kết quả của thao tác không phụ thuộc vào trạng thái thay đổi từ lần gọi trước hoặc trạng thái chia sẻ không được kiểm soát.

Các điều kiện này giúp engine có thể chia công việc và thay đổi lịch chạy mà không làm thay đổi ý nghĩa phép biến đổi.

### Không sửa collection nguồn trong pipeline

Ví dụ không nên làm:

```java
List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));

names.stream()
    .filter(name -> {
        names.remove(name); // sửa nguồn khi đang duyệt
        return true;
    })
    .toList();
```

Việc sửa collection nguồn trong lúc Stream xử lý vi phạm nguyên tắc non-interference và có thể gây `ConcurrentModificationException` hoặc hành vi không xác định theo hợp đồng thao tác. Hãy tạo kết quả mới rồi cập nhật nguồn ở một bước riêng nếu thật sự cần.

### Không dùng biến chia sẻ làm bộ tích lũy

Ví dụ nguy hiểm:

```java
List<Integer> results = new ArrayList<>();

numbers.parallelStream()
    .filter(this::isValid)
    .forEach(results::add); // nhiều luồng cùng ghi ArrayList
```

`ArrayList` không an toàn khi nhiều luồng cùng sửa. Kết quả có thể mất phần tử, sai cấu trúc hoặc phát sinh lỗi. Cách khai báo phù hợp là để Stream thu thập kết quả:

```java
List<Integer> results = numbers.parallelStream()
    .filter(this::isValid)
    .toList();
```

Hoặc:

```java
List<Integer> results = numbers.parallelStream()
    .filter(this::isValid)
    .collect(Collectors.toList());
```

Collector quản lý các vùng tích lũy riêng và kết hợp chúng theo hợp đồng. Với `Stream.toList()` (Java 16 trở lên), danh sách kết quả là không sửa đổi được; `Collectors.toList()` không cam kết kiểu danh sách hoặc khả năng sửa đổi cụ thể trong hợp đồng API.

### Side effect trong map/filter/peek gây khó dự đoán

Không nên dùng các thao tác biến đổi để thực hiện tác dụng phụ:

```java
AtomicInteger counter = new AtomicInteger();

long count = orders.parallelStream()
    .map(order -> {
        counter.incrementAndGet();
        return order;
    })
    .count();
```

`AtomicInteger` bảo vệ phép tăng khỏi race condition, nhưng không khiến side effect trở thành một phần đáng tin cậy của ngữ nghĩa pipeline. Ở ví dụ này, `map` không làm thay đổi số lượng phần tử; nếu nguồn đã biết kích thước và terminal operation chỉ cần `count`, engine có thể tính số lượng mà không gọi mapper. Vì vậy, bộ đếm có thể không tăng như người viết mong đợi. Đây là lý do không dùng behavioral parameter để thực hiện audit hoặc cập nhật trạng thái.

`peek` chủ yếu hữu ích để quan sát/debug pipeline trong quá trình phát triển; không nên dựa vào nó để ghi audit, gửi thông báo hoặc cập nhật trạng thái nghiệp vụ. Nếu cần side effect, hãy đặt nó ở ranh giới rõ ràng sau khi kết quả đã được xác định và thiết kế xử lý lỗi, retry, idempotency riêng.

## 4. Reduction: điều kiện toán học để chia và gộp kết quả

Một trong những điều kiện quan trọng nhất để một phép tổng hợp chạy đúng song song là **tính kết hợp (associativity)** của phép gộp.

Một phép toán `⊕` có tính kết hợp nếu:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

Khi đó, engine có thể chia dữ liệu thành nhiều phần, tính kết quả cục bộ rồi gộp theo nhiều cách mà vẫn giữ kết quả theo ngữ nghĩa phép toán.

### Phép cộng số nguyên

```java
int total = numbers.parallelStream()
    .reduce(0, Integer::sum);
```

Phép cộng số nguyên Java có hành vi tràn theo biểu diễn số nguyên cố định; phép cộng modulo theo số bit là kết hợp, vì vậy cách gộp song song vẫn cho cùng kết quả bit với cách gộp tuần tự. Nếu nghiệp vụ không chấp nhận tràn số, cần dùng kiểu đủ rộng, kiểm tra tràn hoặc một biểu diễn số chính xác phù hợp.

### Phép cộng số thực dấu phẩy động

Phép cộng `double` không có tính kết hợp chính xác do làm tròn ở mỗi bước:

\[
(a+b)+c \ne a+(b+c)
\]

trong một số trường hợp. Vì thế, tổng `double` có thể sai khác nhỏ giữa chế độ tuần tự và song song do thứ tự cộng khác nhau.

```java
double sequential = values.stream()
    .mapToDouble(Double::doubleValue)
    .sum();

double parallel = values.parallelStream()
    .mapToDouble(Double::doubleValue)
    .sum();
```

Hai kết quả thường gần nhau nhưng không nhất thiết bằng tuyệt đối từng bit. Nếu cần so sánh, dùng sai số chấp nhận được hoặc một thuật toán tổng hợp số học ổn định. Với tiền tệ, thường nên dùng `BigDecimal` hoặc đơn vị nhỏ nhất dạng số nguyên thay vì `double`.

### Identity và combiner phải tương thích

`reduce(identity, accumulator, combiner)` cần thỏa các điều kiện hợp đồng: identity phải là phần tử trung hòa phù hợp; accumulator và combiner phải kết hợp tương thích; phép gộp phải giữ ngữ nghĩa khi chia dữ liệu thành các phần.

Ví dụ tổng chuỗi số nguyên:

```java
int total = numbers.parallelStream()
    .reduce(0,
            (subtotal, value) -> subtotal + value,
            Integer::sum);
```

Với một phép tổng hợp khác, không thể tùy tiện chọn identity. Ví dụ phép nhân cần identity là 1, phép nối chuỗi cần chuỗi rỗng. Nếu identity không phải phần tử trung hòa, kết quả có thể bị cộng thêm hoặc biến đổi sai khi engine tạo nhiều nhánh xử lý.

### Không dùng reduce để sửa một đối tượng mutable

Ví dụ sai:

```java
List<String> allNames = names.parallelStream()
    .reduce(
        new ArrayList<>(),
        (list, name) -> {
            list.add(name);
            return list;
        },
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
```

`reduce` được thiết kế cho phép gộp theo giá trị, không phải để dùng một identity mutable làm vùng chứa được sửa. Trong thực thi song song, identity có thể được dùng ở nhiều nhánh; việc sửa chung đối tượng đó vi phạm giả định của phép reduce.

Để tích lũy vào cấu trúc mutable, dùng `collect`:

```java
List<String> allNames = names.parallelStream()
    .collect(ArrayList::new, List::add, List::addAll);
```

`collect` dùng supplier tạo vùng chứa mới cho các phần xử lý, accumulator thêm phần tử vào vùng chứa cục bộ, combiner gộp các vùng chứa. Đây là mô hình phù hợp cho mutable reduction khi các hàm tuân thủ hợp đồng.

### Collector và đặc tính CONCURRENT/UNORDERED

Collector có các thành phần supplier, accumulator, combiner và finisher, cùng các đặc tính như `CONCURRENT`, `UNORDERED` và `IDENTITY_FINISH`. Không phải collector nào cũng được phép chia sẻ một vùng chứa giữa nhiều luồng. Collector đồng thời chỉ phù hợp khi có đặc tính `CONCURRENT` và điều kiện nguồn/đặc tính thứ tự cho phép.

Ví dụ:

```java
Map<String, Long> counts = orders.parallelStream()
    .collect(Collectors.groupingBy(
        Order::region,
        Collectors.counting()
    ));
```

`groupingBy` có thể cần kết hợp nhiều map trung gian trong chế độ song song. Với dữ liệu phù hợp và khi không cần giữ encounter order, có thể cân nhắc `groupingByConcurrent`:

```java
ConcurrentMap<String, Long> counts = orders.parallelStream()
    .collect(Collectors.groupingByConcurrent(
        Order::region,
        Collectors.counting()
    ));
```

`groupingByConcurrent` không bảo đảm thứ tự gặp của các phần tử trong từng nhóm. Việc chọn collector cần dựa trên yêu cầu thứ tự, số lượng nhóm, phân bố khóa và mức tranh chấp khi nhiều luồng cùng cập nhật một nhóm.

## 5. Các thao tác có trạng thái và giới hạn song song

Không phải mọi thao tác Stream đều xử lý từng phần tử hoàn toàn độc lập.

| Thao tác | Đặc điểm | Hệ quả khi song song |
|---|---|---|
| `filter`, `map` | Thường stateless nếu hàm truyền vào stateless | Dễ chia phần tử nếu không có chia sẻ trạng thái |
| `distinct` | Stateful; cần nhận diện phần tử trùng | Có thể cần phối hợp giữa các phần và tốn bộ nhớ |
| `sorted` | Stateful; cần sắp xếp toàn bộ phần tử liên quan | Thường cần giai đoạn phối hợp/gộp, có thể làm giảm lợi ích song song |
| `limit`, `skip` | Phụ thuộc vị trí với Stream có thứ tự | Có thể tốn chi phí để giữ đúng encounter order |
| `reduce`, `collect` | Tổng hợp kết quả | Cần identity, accumulator, combiner hoặc collector đúng hợp đồng |

Một pipeline có thể chứa cả thao tác stateless và stateful. Ví dụ `filter` và `map` có thể xử lý độc lập theo phần tử, nhưng `sorted` cần phối hợp dữ liệu trước khi trả kết quả đúng thứ tự. Chi phí của thao tác stateful có thể chi phối toàn bộ pipeline.

### Short-circuit và hủy công việc

Các thao tác như `findFirst`, `findAny`, `anyMatch`, `allMatch`, `noneMatch` có thể kết thúc sớm khi đã đủ thông tin. Trong song song, nhiều nhánh có thể đang xử lý khi một nhánh tìm được kết quả thỏa điều kiện. Việc dừng các nhánh khác có thể không xảy ra ngay tức thì; một số tác vụ đã bắt đầu vẫn có thể hoàn thành một phần.

Vì vậy, không đặt side effect không thể đảo ngược vào predicate của `anyMatch` rồi giả định đúng một số lần gọi nhất định. Nếu cần xử lý từng phần tử một cách chính xác, hãy tách bước tìm kiếm thuần khỏi bước thực hiện tác dụng phụ.

### Stream có thứ tự và thao tác giới hạn

`limit(n)` trên Stream có encounter order phải trả về đúng n phần tử đầu tiên (hoặc ít hơn nếu nguồn ngắn hơn). Với song song, điều này có thể yêu cầu phối hợp để xác định phần tử nào thuộc n phần tử đầu. Nếu thứ tự không quan trọng, `unordered()` có thể giúp engine linh hoạt hơn, nhưng làm thay đổi hợp đồng kết quả.

## 6. Thread safety, memory visibility và tác dụng phụ

### Dùng chung trạng thái mutable tạo race condition

Nếu nhiều worker đọc và ghi cùng một đối tượng mutable mà không có đồng bộ phù hợp, kết quả có thể phụ thuộc lịch chạy. Các collection như `ArrayList`, `HashMap` và `HashSet` không an toàn cho việc sửa đồng thời tùy tiện.

Sử dụng `synchronized`, lock hoặc atomic có thể ngăn một số race condition, nhưng không tự làm pipeline dễ hiểu hoặc hiệu quả. Khóa có thể biến phần song song thành tuần tự; thứ tự side effect vẫn có thể khác; ngoại lệ hoặc retry vẫn cần xử lý.

Ưu tiên thiết kế các phép biến đổi thuần, kết quả cục bộ và collector đúng hợp đồng. Khi cần cập nhật trạng thái ngoài, hãy thực hiện ở một ranh giới rõ ràng, có tính idempotent hoặc transaction phù hợp.

### Không dựa vào thứ tự thread

Parallel Stream thường sử dụng Fork/Join framework và common ForkJoinPool trong triển khai Java phổ biến. Không nên giả định một phần tử gắn cố định với một thread, rằng một thread xử lý toàn bộ pipeline, hoặc rằng thread ID phản ánh thứ tự nghiệp vụ. Engine có quyền chia và kết hợp công việc.

Nếu phải gọi API bên ngoài, ghi database hoặc gửi email, cần cân nhắc giới hạn đồng thời, timeout, retry và backpressure. Parallel Stream không phải bộ điều phối tác vụ I/O tổng quát; công việc blocking có thể chiếm worker và ảnh hưởng các tác vụ khác dùng chung pool.

### Ngoại lệ trong xử lý song song

Ngoại lệ phát sinh trong một nhánh có thể được truyền về terminal operation; các nhánh khác có thể đã bắt đầu hoặc hoàn tất một phần. Không nên giả định mọi side effect đều được hoàn tác khi một nhánh lỗi. Stream không cung cấp transaction tự động cho các tác dụng phụ.

Nếu cần tính nguyên tử, hãy tính kết quả thuần trước rồi mới commit thay đổi bằng một transaction hoặc cơ chế nghiệp vụ phù hợp. Với tác dụng phụ bên ngoài, thiết kế idempotency và bù trừ riêng.

## 7. Vì sao parallel không phải lúc nào cũng nhanh hơn?

### Chi phí chia, lập lịch và gộp

Song song có thể giảm thời gian tính toán khi có đủ công việc độc lập. Nhưng nó tạo thêm chi phí:

- Chia nguồn dữ liệu thành các phần.
- Tạo và lập lịch tác vụ.
- Đồng bộ hoặc truyền kết quả giữa các worker.
- Kết hợp các kết quả trung gian.
- Cạnh tranh CPU, bộ nhớ, cache và băng thông.

Với danh sách vài chục phần tử hoặc mapper chỉ làm một phép tính rất nhỏ, chi phí điều phối có thể lớn hơn phần thời gian tiết kiệm được.

### Khả năng chia nguồn

Nguồn như mảng hoặc `ArrayList` thường có thể chia theo chỉ số khá hiệu quả. Một cấu trúc liên kết hoặc nguồn dữ liệu khó chia có thể tạo các phần không cân bằng hoặc tốn công phân tách. `Spliterator` cung cấp cơ chế duyệt và chia nguồn; các đặc tính như `SIZED`, `SUBSIZED`, `ORDERED` ảnh hưởng khả năng lập lịch.

Nếu một phần dữ liệu mất thời gian xử lý dài hơn nhiều phần còn lại, một worker có thể trở thành nút thắt dù các worker khác đã xong. Chia dữ liệu cân bằng và chi phí xử lý mỗi phần tương đối đồng đều giúp cải thiện hiệu quả.

### Định luật Amdahl và phần việc không thể song song

Nếu chỉ một phần của chương trình có thể chạy song song, phần tuần tự vẫn giới hạn tốc độ tăng tổng thể. Ngoài ra, đồng bộ, truy cập trạng thái chung và thao tác stateful có thể làm giảm mức song song thực tế.

Một pipeline có nhiều `map` độc lập nhưng cuối cùng phải sắp xếp toàn bộ dữ liệu hoặc cập nhật một tài nguyên tuần tự có thể không đạt tốc độ mong đợi. Cần đo toàn bộ pipeline, không chỉ đo mapper.

### I/O blocking và common pool

Parallel Stream thường phù hợp hơn với công việc CPU-bound có thời gian xử lý đủ lớn. Với thao tác chờ mạng, đĩa hoặc dịch vụ bên ngoài, worker có thể bị chặn lâu. Việc dùng common pool cũng có thể cạnh tranh với các thành phần khác trong cùng JVM. Khi cần điều phối I/O, giới hạn concurrency, retry và timeout, một executor hoặc thư viện concurrency chuyên dụng thường dễ kiểm soát hơn.

## 8. Ví dụ so sánh: tổng hợp doanh thu theo khu vực

Giả sử `orders` là danh sách đơn hàng bất biến trong suốt quá trình tính toán. Mục tiêu là tính tổng số tiền theo khu vực cho các đơn đã thanh toán.

### Phiên bản tuần tự

```java
Map<String, Long> revenueByRegion = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .collect(Collectors.groupingBy(
        Order::region,
        Collectors.summingLong(Order::amountInCents)
    ));
```

### Phiên bản song song

```java
Map<String, Long> revenueByRegion = orders.parallelStream()
    .filter(order -> order.status() == Status.PAID)
    .collect(Collectors.groupingBy(
        Order::region,
        Collectors.summingLong(Order::amountInCents)
    ));
```

Hai cách có thể cho cùng ánh xạ khu vực sang tổng tiền vì:

- Predicate và mapper không sửa trạng thái dùng chung.
- `amountInCents` là giá trị số nguyên theo đơn vị xu.
- Phép cộng có tính kết hợp trong miền số nguyên Java.
- Collector quản lý việc tích lũy và kết hợp các nhóm.
- Không yêu cầu thứ tự các phần tử trong kết quả map.

Nếu cần danh sách các đơn trong từng nhóm theo thời gian, cần thêm thao tác sắp xếp tường minh cho từng nhóm hoặc xử lý sau khi gom nhóm. Không dựa vào thứ tự tình cờ của map hoặc thứ tự worker hoàn tất.

Nếu một vùng có quá nhiều đơn so với các vùng khác, nhiều worker có thể tranh chấp cùng một nhóm trong `groupingByConcurrent`; collector concurrent không đảm bảo luôn nhanh hơn `groupingBy`. Phân bố dữ liệu và số nhóm ảnh hưởng đáng kể đến hiệu năng.

## 9. Kiểm tra tính tương đương giữa tuần tự và song song

### Xác định hợp đồng trước khi đo

Trước hết hãy viết rõ kết quả cần tương đương ở mức nào:

- So sánh tập phần tử hay danh sách có thứ tự?
- Có giữ phần tử trùng không?
- Sai số số học được chấp nhận là bao nhiêu?
- Ngoại lệ phải xảy ra trong trường hợp nào?
- Side effect nào được phép và có cần đúng thứ tự không?
- Dữ liệu nguồn có bất biến trong suốt pipeline không?

Nếu không xác định những điểm này, một bài test `assertEquals` đơn giản có thể bỏ qua khác biệt nghiệp vụ hoặc tạo ra thất bại giả do thứ tự không phải yêu cầu.

### Kiểm thử theo nhiều kích thước và phân bố dữ liệu

Nên so sánh kết quả tuần tự và song song với:

- Danh sách rỗng, một phần tử và số lượng lớn.
- Dữ liệu có phần tử trùng hoặc khóa phân nhóm bị lệch.
- Giá trị null nếu mô hình cho phép.
- Giá trị sát giới hạn số học và trường hợp làm tròn.
- Nguồn có thứ tự và nguồn không cam kết thứ tự.
- Mapper nhanh, mapper tốn CPU và mapper có trạng thái lỗi.

Với kết quả không quan tâm thứ tự, hãy chuẩn hóa hoặc chuyển về cấu trúc so sánh thích hợp trước khi assert. Với kết quả cần thứ tự, so sánh chính xác danh sách và kiểm tra tie-breaker.

### Kiểm thử phép reduce và collector riêng

Nếu tự viết collector hoặc reduction, cần kiểm tra các tính chất của chúng:

1. Identity không làm thay đổi kết quả khi kết hợp.
2. Combiner cho kết quả tương đương với accumulator xử lý toàn bộ dữ liệu.
3. Chia dữ liệu thành nhiều phân hoạch và gộp theo nhiều nhóm vẫn cho kết quả đúng.
4. Collector không chia sẻ mutable container ngoài hợp đồng.
5. Kết quả không phụ thuộc thứ tự phân hoạch nếu thứ tự không được yêu cầu.

Một cách kiểm thử hữu ích là tạo nhiều cách chia dữ liệu và so sánh kết quả gộp với kết quả tham chiếu tuần tự. Property-based testing có thể sinh nhiều tập dữ liệu để kiểm tra tính chất tổng quát thay vì chỉ một ví dụ cố định.

### Đo hiệu năng đúng cách

Không đo bằng một lần gọi `System.currentTimeMillis()` quanh một pipeline nhỏ rồi kết luận. JVM có JIT compilation, warm-up, garbage collection và biến động tải. Dùng JMH cho benchmark Java, với dữ liệu đại diện, nhiều lần chạy, warm-up, fork phù hợp và tránh dead-code elimination.

Đo các kích thước đầu vào khác nhau và theo dõi cả throughput, latency, allocation, CPU utilization và mức tranh chấp. Một pipeline có thể nhanh hơn trên dữ liệu lớn nhưng chậm hơn trên dữ liệu nhỏ. Chọn chế độ dựa trên số đo trong môi trường gần thực tế.

## 10. Checklist lựa chọn sequential hay parallel

| Câu hỏi | Nếu câu trả lời là “có” | Hướng cân nhắc |
|---|---|---|
| Mỗi phần tử có thể xử lý độc lập? | Không có phụ thuộc dữ liệu giữa các phần tử | Thuận lợi cho song song |
| Hàm xử lý có stateless và non-interfering? | Không sửa nguồn hoặc trạng thái chia sẻ | Thuận lợi cho song song |
| Phép tổng hợp có associative và identity đúng? | Có thể chia và gộp mà giữ kết quả | Thuận lợi cho song song |
| Kết quả cần giữ encounter order? | Có, và việc giữ thứ tự rất quan trọng | Có thể chọn tuần tự hoặc dùng thao tác bảo toàn thứ tự; đo chi phí |
| Dữ liệu đủ lớn và nguồn dễ chia? | Có | Có tiềm năng thu lợi từ song song |
| Pipeline chủ yếu chờ I/O hoặc gọi dịch vụ? | Có | Cân nhắc cơ chế concurrency chuyên dụng |
| Có side effect không idempotent? | Có | Tách khỏi pipeline hoặc thiết kế điều phối rõ ràng |
| Common pool đang chịu tải? | Có | Đánh giá cạnh tranh tài nguyên trước khi dùng parallel Stream |

Không có ngưỡng số phần tử cố định áp dụng cho mọi chương trình. Chi phí mỗi phần tử, khả năng chia nguồn, số lõi, bộ nhớ và các pipeline khác đang chạy đều ảnh hưởng đến quyết định.

## 11. Những hiểu lầm thường gặp

**“Thay `stream()` bằng `parallelStream()` luôn cho kết quả giống hệt.”** Không đúng nếu pipeline có side effect, reduction không hợp lệ, trạng thái chia sẻ hoặc yêu cầu thứ tự chưa được giữ.

**“Parallel Stream luôn nhanh hơn.”** Không đúng. Chia tác vụ, lập lịch, đồng bộ và gộp kết quả có chi phí. Dữ liệu nhỏ hoặc công việc rẻ thường không có lợi.

**“`forEach` chạy song song vẫn giữ thứ tự List.”** Không đúng. `forEach` không bảo đảm encounter order trong parallel Stream. Dùng `forEachOrdered` khi thứ tự là yêu cầu và đo chi phí.

**“Dùng AtomicInteger là mọi side effect đều an toàn.”** Atomic chỉ bảo vệ thao tác nguyên tử cụ thể; nó không làm cho logic tổng thể độc lập với thứ tự, không ngăn side effect bị lược bỏ do tối ưu và không cung cấp transaction.

**“Có thể dùng `reduce` để sửa một ArrayList.”** Không nên. Mutable reduction phù hợp với `collect`, nơi supplier tạo vùng chứa cục bộ và combiner gộp chúng.

**“Cùng một tổng `double` phải bằng tuyệt đối ở mọi chế độ.”** Không nhất thiết. Phép cộng số thực dấu phẩy động không kết hợp chính xác; thứ tự gộp có thể làm sai khác nhỏ.

**“Parallel Stream tự quản lý mọi lỗi và rollback side effect.”** Không đúng. Stream không phải transaction engine; nhánh khác có thể đã chạy khi một nhánh ném ngoại lệ.

## 12. Tự kiểm tra mức độ hiểu

1. Encounter order là gì? Vì sao `parallelStream().forEach(...)` có thể in phần tử theo thứ tự khác danh sách nguồn?
2. Khi nào `findFirst()` và `findAny()` có thể cho kết quả khác nhau?
3. Vì sao `filter` và `map` thường dễ chạy song song hơn `sorted` hoặc `distinct`?
4. Một phép reduce cần những điều kiện nào về identity, accumulator, combiner và tính kết hợp?
5. Vì sao `double` có thể cho tổng khác nhau giữa tuần tự và song song?
6. Vì sao `parallelStream().forEach(list::add)` không an toàn với `ArrayList`? Có cách khai báo nào phù hợp hơn?
7. Khi nào `groupingByConcurrent` có thể hữu ích và vì sao nó không luôn nhanh hơn `groupingBy`?
8. Vì sao một pipeline CPU-bound có thể phù hợp với parallel Stream hơn pipeline chờ nhiều lời gọi HTTP?
9. Cần kiểm tra những gì trước khi khẳng định hai chế độ thực thi tương đương?

Hãy bắt đầu bằng hợp đồng kết quả và tính chất của các phép biến đổi. Khi dữ liệu nguồn không bị can thiệp, các hàm không phụ thuộc trạng thái chia sẻ, phép gộp thỏa hợp đồng và thứ tự được xử lý đúng yêu cầu, engine có thể thay đổi lịch thực thi từ tuần tự sang song song mà vẫn giữ các kết quả mà chương trình cam kết.
