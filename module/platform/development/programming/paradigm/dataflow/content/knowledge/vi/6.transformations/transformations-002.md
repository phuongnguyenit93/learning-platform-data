# Lọc dữ liệu bằng `filter`

Trong **dataflow programming**, dữ liệu đi qua các nút của đồ thị theo quan hệ phụ thuộc. Không phải phần tử nào từ nguồn cũng cần đi hết pipeline: một số đơn hàng chưa thanh toán, sự kiện không hợp lệ hoặc bản ghi nằm ngoài phạm vi phân tích phải được loại khỏi nhánh xử lý chính. **`filter`** là phép biến đổi dùng một **điều kiện (predicate)** để quyết định phần tử nào được đi tiếp.

Đây là toán tử cơ bản khi thiết kế pipeline, nhưng nó liên quan trực tiếp đến ngữ nghĩa luồng, thứ tự sự kiện, tối ưu đồ thị, lập lịch, backpressure và xử lý phân tán. Bài học trình bày cả cách dùng `filter` trên dữ liệu hữu hạn bằng Java Stream và cách áp dụng cùng quy tắc trong luồng sự kiện qua `Flow`/Reactive Streams. `CompletableFuture` được dùng để minh họa cách đặt bộ lọc thành một nút phụ thuộc bất đồng bộ.

## 1. Mục tiêu của phép lọc

Cho một phần tử đầu vào `x` và hàm điều kiện `P(x)`, toán tử `filter(P)` có quy tắc:

```text
P(x) = true   -> chuyển x đến nút downstream
P(x) = false  -> không chuyển x đến downstream của nhánh filter
```

**Một phần tử đầu vào tạo ra 0 hoặc 1 phần tử đầu ra**. Nếu được giữ lại, phần tử đó thường được chuyển tiếp nguyên vẹn; `filter` không tự chuyển đổi cấu trúc hoặc nội dung của nó.

```mermaid
flowchart LR
    S["Nguồn giao dịch"] --> V["Parse / Validate"]
    V --> F{"filter: đủ điều kiện?"}
    F -->|"true"| E["Enrich"]
    E --> K["Lưu kết quả"]
    F -->|"false"| D["Không chuyển xuống nhánh chính"]
```

Sơ đồ trên minh họa kết quả logic. Trong nhiều API, phần tử bị loại **không tự động được gửi** đến một "nhánh false" riêng: `D` chỉ là ký hiệu cho hành vi bỏ qua. Muốn giữ lại để kiểm toán hoặc tìm lỗi, phải thiết kế thêm **nhánh phân loại/rejected events**.

Nếu tập đầu vào có `N` phần tử và `M` phần tử thỏa điều kiện, tính chất cơ bản là:

\[
0 \le M \le N,\qquad
\text{selectivity} = \frac{M}{N}\quad(N>0).
\]

`Selectivity` là tỷ lệ bản ghi được giữ lại; nó phụ thuộc dữ liệu thực tế. Với luồng streaming không kết thúc, tỷ lệ này thường được đo trên khoảng thời gian hoặc cửa sổ quan sát, không phải tổng số phần tử của toàn bộ luồng.

## 2. Ví dụ: chọn giao dịch đã thanh toán và đạt ngưỡng

Giả sử pipeline nhận dữ liệu giao dịch:

| ID | Trạng thái | Số tiền (VND) | Giữ lại? |
| --- | --- | ---: | --- |
| `T01` | `PAID` | 120.000 | Có |
| `T02` | `PAID` | 50.000 | Không: dưới ngưỡng |
| `T03` | `FAILED` | 250.000 | Không: chưa thanh toán thành công |
| `T04` | `PAID` | 100.000 | Có: bằng ngưỡng |
| `T05` | `PAID` | 300.000 | Có |
| `T06` | `PAID` | Thiếu | Không: thiếu giá trị bắt buộc |

Yêu cầu nghiệp vụ: **chỉ giữ những giao dịch có `status == PAID` và `amount >= 100000`**. Hai điều kiện kết hợp bằng phép **AND**:

```text
eligible(transaction) =
    transaction != null
    AND transaction.status == "PAID"
    AND transaction.amount != null
    AND transaction.amount >= 100000
```

Kết quả là `T01`, `T04`, `T05`, theo thứ tự đầu vào nếu sử dụng một nguồn có thứ tự và toán tử giữ thứ tự. Với 6 bản ghi, số phần tử giữ lại là 3, tức selectivity = **50%**.

Quy tắc `>=` khác `>`: giao dịch `T04` có số tiền **bằng** ngưỡng nên phải đi tiếp. Việc xác định ranh giới này là một phần của yêu cầu nghiệp vụ, không phải quyết định tự động của runtime.

**Lưu ý về dữ liệu thiếu:** ví dụ chọn cách bỏ qua `amount == null`, nhưng hệ thống thật có thể yêu cầu gửi bản ghi thiếu số tiền đến luồng lỗi để điều tra. Không nên mặc định mọi dữ liệu thiếu đều được phép bỏ qua.

## 3. `filter` khác những phép biến đổi nào?

| Toán tử | Tác động lên một phần tử đầu vào | Ví dụ |
| --- | --- | --- |
| `filter(P)` | Giữ nguyên phần tử hoặc loại bỏ; **0 hoặc 1** đầu ra | Chỉ lấy đơn đã thanh toán |
| `map(f)` | Thường tạo đúng **1** phần tử sau khi biến đổi | Quy đổi số tiền VND sang cấu trúc báo cáo |
| `flatMap(f)` | Có thể tạo **0, 1 hoặc nhiều** phần tử | Tách một đơn thành nhiều dòng hàng |
| `distinct` | Chỉ phát phần tử chưa trùng theo tiêu chí | Khử ID trùng; thường cần state |
| `limit(n)` / `take(n)` | Giới hạn số đầu ra và có thể ảnh hưởng vòng đời upstream | Chỉ lấy một số phần tử đầu |
| `partition` / `route` | Chuyển phần tử đến nhánh hoặc phân vùng phù hợp | Giao dịch hợp lệ/không hợp lệ |

`filter` là **phép biến đổi lựa chọn**. Với predicate thuần túy (không state, không tác dụng phụ), mỗi phần tử có thể được kiểm tra độc lập; điều này rất thuận tiện cho xử lý song song và phân tán.

`filter` **không phải** là `map` trả về `null`. Nếu viết `map(x -> condition ? x : null)`, downstream vẫn có thể phải nhận và xử lý `null`, hoặc gặp lỗi do không hỗ trợ `null`. Dùng `filter` giúp biểu đạt trực tiếp quan hệ **chỉ truyền bản ghi thỏa điều kiện**.

## 4. Hiện thực `filter` với Java Stream

Ví dụ đầy đủ sau chạy trên **JDK 17 trở lên**. `record` biểu diễn giao dịch; `Predicate<Transaction>` biểu diễn quy tắc được áp dụng cho từng phần tử. Số tiền dùng `BigDecimal` thay vì `double` để tránh sai số nhị phân trong ví dụ tài chính.

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.function.Predicate;

public class FilterDataflowDemo {
    record Transaction(String id, String status, BigDecimal amount) {}

    private static final BigDecimal MIN_AMOUNT =
            new BigDecimal("100000");

    private static final Predicate<Transaction> ELIGIBLE =
            tx -> tx != null
                    && "PAID".equals(tx.status())
                    && tx.amount() != null
                    && tx.amount().compareTo(MIN_AMOUNT) >= 0;

    public static void main(String[] args) {
        List<Transaction> input = List.of(
                new Transaction("T01", "PAID",
                        new BigDecimal("120000")),
                new Transaction("T02", "PAID",
                        new BigDecimal("50000")),
                new Transaction("T03", "FAILED",
                        new BigDecimal("250000")),
                new Transaction("T04", "PAID",
                        new BigDecimal("100000")),
                new Transaction("T05", "PAID",
                        new BigDecimal("300000")),
                new Transaction("T06", "PAID", null)
        );

        List<Transaction> passed = input.stream()
                .filter(ELIGIBLE)
                .toList();

        passed.forEach(tx -> System.out.println(
                tx.id() + "=" + tx.amount().toPlainString()));

        System.out.printf("input=%d, passed=%d, dropped=%d%n",
                input.size(), passed.size(),
                input.size() - passed.size());
    }
}
```

Lưu vào `FilterDataflowDemo.java`, sau đó biên dịch và chạy:

```text
javac FilterDataflowDemo.java
java FilterDataflowDemo
```

Kết quả dự kiến:

```text
T01=120000
T04=100000
T05=300000
input=6, passed=3, dropped=3
```

### Giải thích từng quyết định trong đoạn mã

- `input.stream()` tạo luồng xử lý **hữu hạn** từ danh sách. Trong ví dụ này, thứ tự duyệt là thứ tự các phần tử của `List`.
- `.filter(ELIGIBLE)` khai báo toán tử trung gian. Java Stream dùng **đánh giá lười (lazy evaluation)**: các phần tử chưa bị kiểm tra cho đến khi một terminal operation tiêu thụ stream.
- `.toList()` là terminal operation tạo danh sách kết quả và kết thúc lần xử lý. Trên JDK 17, danh sách trả về không cho sửa đổi qua các phương thức như `add`/`remove`.
- `"PAID".equals(tx.status())` an toàn nếu `status` là `null`; `tx != null` bảo vệ truy cập trường khi chính phần tử là `null`.
- `tx.amount().compareTo(MIN_AMOUNT) >= 0` so sánh giá trị `BigDecimal` đúng theo ngưỡng bao gồm cận.
- Các toán hạng `&&` được đánh giá ngắn mạch: khi điều kiện trước đã sai, điều kiện sau không được gọi. Nhờ vậy, ví dụ không dereference số tiền bị thiếu.

`List.of(...)` không cho phép **phần tử trong danh sách** là `null`; trường `amount` trong một đối tượng `Transaction` có thể là `null`, như ở `T06`. Nếu cần kiểm thử một phần tử `Transaction` bằng `null`, hãy sử dụng một nguồn đầu vào khác có hỗ trợ phần tử `null`.

### Ghép và tái sử dụng predicate

Java cho phép kết hợp `Predicate` bằng `and`, `or` và `negate`:

```java
Predicate<Transaction> paid =
        tx -> tx != null && "PAID".equals(tx.status());

Predicate<Transaction> enoughAmount =
        tx -> tx != null && tx.amount() != null
                && tx.amount().compareTo(MIN_AMOUNT) >= 0;

Predicate<Transaction> eligible = paid.and(enoughAmount);
List<Transaction> passed = input.stream().filter(eligible).toList();
```

Đoạn này sử dụng `Transaction`, `MIN_AMOUNT` và `input` đã khai báo trong ví dụ đầy đủ bên trên. `paid.and(enoughAmount)` giữ lại phần tử **thỏa cả hai điều kiện**. Nếu nghiệp vụ yêu cầu "PAID **hoặc** giao dịch VIP", có thể dùng `or`, nhưng phải định nghĩa chính xác thuộc tính VIP và các quy tắc `null` liên quan.

## 5. `filter` nằm ở đâu trong đồ thị dataflow?

Trong một đồ thị, `filter` thường được đặt **sớm khi đủ thông tin** để giảm dữ liệu đi qua các bước tốn kém phía sau:

```mermaid
flowchart LR
    S["Source"] --> P["Parse"]
    P --> V["Validate"]
    V --> F["filter: PAID & amount >= ngưỡng"]
    F --> E["Enrich qua API"]
    E --> G["Group / Aggregate"]
    G --> W["Write"]
```

Nếu điều kiện chỉ dựa vào những trường đã đọc/chuẩn hóa, `filter` đặt trước `Enrich` giúp tránh gọi API cho bản ghi chắc chắn bị loại. Nhưng **không thể chuyển bộ lọc lên trước `Parse`** nếu chưa có trường cần kiểm tra, hoặc chuyển qua một phép tính làm thay đổi điều kiện lọc.

Đối với pipeline batch, bộ tối ưu có thể áp dụng **predicate pushdown**: đưa điều kiện lọc xuống gần nguồn, thậm chí đến cơ sở dữ liệu hay bộ đọc file, nhằm giảm lượng dữ liệu được tải hoặc truyền qua mạng. Khả năng pushdown phụ thuộc loại nguồn, khả năng biểu diễn predicate và việc giữ nguyên ngữ nghĩa.

### Khi nào không được tùy tiện thay đổi vị trí?

1. **Trường dữ liệu thay đổi qua `map`:** lọc `amount >= 100000` trước khi đổi đơn vị tiền tệ có thể khác lọc sau khi đổi; cần đổi điều kiện tương ứng.
2. **Join có ngữ nghĩa đặc biệt:** đẩy điều kiện qua `left outer join` có thể làm mất các bản ghi không có bên đối ứng, khác với điều kiện áp dụng trước join.
3. **Cửa sổ và aggregate:** lọc từng giao dịch trước khi đếm làm thay đổi **số lượng giao dịch được đếm**; lọc nhóm tổng hợp sau khi đếm lại quyết định **nhóm nào được giữ**.
4. **Tác dụng phụ:** nếu một nút trước filter có nhiệm vụ ghi audit bắt buộc, chuyển filter lên trước nút đó sẽ khiến một số bản ghi không còn được audit.
5. **Điều kiện không thuần túy:** predicate phụ thuộc đồng hồ, số ngẫu nhiên hoặc state thay đổi có thể tạo kết quả khác khi thực thi lại, song song hoặc đổi thứ tự.

**Thực hành tốt:** thiết kế predicate **thuần túy, xác định và không có tác dụng phụ** khi có thể. Với nghiệp vụ phụ thuộc thời gian hoặc cấu hình động, phải định nghĩa rõ phiên bản quy tắc áp dụng cho từng phần tử.

## 6. Ảnh hưởng đến số phần tử, thứ tự và tính song song

Với phép lọc độc lập từng phần tử, `filter` không tự đổi thứ tự tương đối giữa các phần tử **được giữ lại**, nếu môi trường thực thi giữ thứ tự đầu vào. Trong Java `List.stream().filter(...).toList()` của ví dụ, thứ tự `T01 → T04 → T05` được bảo toàn.

Khi dùng `parallelStream()`, công việc kiểm tra có thể diễn ra trên nhiều luồng. Với nguồn có encounter order như `List`, kết quả được thu về bằng `toList()` vẫn theo thứ tự encounter order; tuy nhiên thời điểm từng predicate chạy và thứ tự các tác dụng phụ trong `forEach` song song **không nhất thiết xác định**.

```java
List<Transaction> passed = input.parallelStream()
        .filter(ELIGIBLE)
        .toList();
```

Đây là đoạn thay thế có thể dùng trong `main` của ví dụ. Không nên mặc định chạy song song sẽ nhanh hơn: tạo/chia công việc, đồng bộ và ghép kết quả có overhead. Với danh sách chỉ vài phần tử, xử lý tuần tự thường đơn giản hơn.

Trong một hệ thống streaming phân tán, thứ tự có thể chỉ được bảo đảm **trong từng partition** hoặc **theo từng khóa**, thậm chí không có bảo đảm thứ tự đầu ra toàn cục. Một toán tử `filter` không thể khôi phục thứ tự mà upstream chưa từng bảo đảm.

### Một phần tử được lọc là gì khi có retry?

Tính chất `0 hoặc 1` đầu ra nói về **một lần áp dụng logic filter** cho một phần tử. Nếu nguồn phát lại sự kiện sau crash, hoặc hệ thống retry không chống trùng, downstream có thể nhìn thấy **bản sao của cùng một sự kiện nghiệp vụ**. `filter` tự nó không giải quyết deduplication hay exactly-once delivery.

## 7. `filter` trong `CompletableFuture`: một bước phụ thuộc hữu hạn

`CompletableFuture` biểu diễn một kết quả bất đồng bộ hoặc một lỗi của một công việc hữu hạn. Ta có thể đặt filter thành bước tiếp theo sau khi tải về **một danh sách**, rồi chuyển danh sách đã lọc sang các bước khác:

```mermaid
flowchart LR
    A["fetchTransactions()"] --> B["CompletableFuture<List<Transaction>>"]
    B --> F["thenApply: filter"]
    F --> E["Aggregate / Save"]
```

Trong cùng lớp ví dụ Java ở mục 4, có thể viết:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<List<Transaction>> fetched =
        CompletableFuture.completedFuture(input);

CompletableFuture<List<Transaction>> filtered =
        fetched.thenApply(items -> items.stream()
                .filter(ELIGIBLE)
                .toList());

List<Transaction> result = filtered.join();
```

Đây là **đoạn minh họa** dùng `input`, `ELIGIBLE` và `Transaction` của lớp `FilterDataflowDemo`; không phải file Java độc lập. Trong ứng dụng thực, `fetched` có thể đến từ `supplyAsync` hoặc một API bất đồng bộ. `thenApply` tạo quan hệ phụ thuộc: phép lọc chỉ nhận danh sách sau khi future trước hoàn tất thành công. `thenApplyAsync(..., executor)` là một lựa chọn để gửi phép lọc tới executor được chọn.

**Phân biệt:** đoạn code trên lọc **nội dung một danh sách** khi future đã hoàn tất; nó không cung cấp giao thức lọc từng sự kiện dài hạn, điều tiết `request(n)` hay backpressure cho luồng vô hạn. Nếu việc tải danh sách đã chiếm nhiều bộ nhớ, áp dụng filter sau đó không khắc phục được chi phí tải ban đầu; khi hợp lý, hãy lọc ngay tại nguồn.

Nếu predicate ném exception, future của bước lọc hoàn tất **bất thường**; `join()` sẽ báo lỗi thông qua `CompletionException`. Exception không được tự hiểu là `false`.

## 8. `filter` trong luồng Reactive Streams

Trong mô hình **Publisher → Subscriber**, một phần tử có thể được phát từ nguồn bất kỳ lúc nào theo hợp đồng demand. Nếu toán tử filter ở giữa loại một phần tử, downstream sẽ **không nhận** phần tử đó. Điều này tạo ra khác biệt quan trọng với lọc một danh sách hữu hạn: số phần tử upstream cần đọc có thể **nhiều hơn số phần tử downstream đã yêu cầu**.

Giả sử downstream yêu cầu **3 phần tử được giữ lại**, nhưng 7 phần tử upstream tiếp theo chỉ có 2 phần tử thỏa điều kiện. Một toán tử filter tuân thủ backpressure phải phối hợp demand và yêu cầu thêm phần tử upstream khi cần, trong giới hạn bộ đệm và chính sách của runtime. Không được gửi cho downstream quá lượng demand còn lại; cũng không nên coi phần tử bị loại là đã đáp ứng một phần tử đầu ra.

```mermaid
flowchart LR
    S["Publisher"] -->|"A, B, C, D, E"| F["filter(P)"]
    F -->|"B, E"| D["Subscriber"]
    D -->|"request(n) cho đầu ra"| F
    F -->|"điều phối demand đầu vào"| S
```

Reactive Streams yêu cầu cơ chế `request(n)` và các tín hiệu `onNext`, `onError`, `onComplete`; nhưng cách cài toán tử filter, bộ đệm và executor là quyết định của **thư viện triển khai**. `java.util.concurrent.Flow` chứa các giao diện theo giao thức này, chứ không có sẵn một phương thức `.filter(...)` của `Publisher` như Java Stream hoặc một số thư viện reactive cấp cao.

### Ví dụ Java `Flow`: kiểm tra điều kiện trong subscriber

Ví dụ sau minh họa rõ nhu cầu và hành vi lọc tại **consumer**. Chương trình chạy trên JDK 17 trở lên:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class FlowFilterDemo {
    record Event(String id, String level, int severity) {}

    public static void main(String[] args) throws InterruptedException {
        CountDownLatch done = new CountDownLatch(1);

        try (SubmissionPublisher<Event> source = new SubmissionPublisher<>()) {
            source.subscribe(new Flow.Subscriber<Event>() {
                private Flow.Subscription subscription;
                private int accepted;

                @Override
                public void onSubscribe(Flow.Subscription s) {
                    subscription = s;
                    subscription.request(1);
                }

                @Override
                public void onNext(Event event) {
                    if ("ERROR".equals(event.level())
                            && event.severity() >= 3) {
                        System.out.println("accepted=" + event.id());
                        accepted++;
                    }

                    // Đã tiêu thụ một phần tử upstream, kể cả khi bị loại.
                    subscription.request(1);
                }

                @Override
                public void onError(Throwable error) {
                    System.err.println("error=" + error);
                    done.countDown();
                }

                @Override
                public void onComplete() {
                    System.out.println("accepted_count=" + accepted);
                    done.countDown();
                }
            });

            source.submit(new Event("E01", "ERROR", 4));
            source.submit(new Event("E02", "INFO", 2));
            source.submit(new Event("E03", "ERROR", 2));
            source.submit(new Event("E04", "ERROR", 5));
            source.close();

            if (!done.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Timeout");
            }
        }
    }
}
```

Lưu vào `FlowFilterDemo.java`; chạy `javac FlowFilterDemo.java` và `java FlowFilterDemo`. Trong điều kiện bình thường:

```text
accepted=E01
accepted=E04
accepted_count=2
```

Điểm quan trọng:

- Subscriber gọi `request(1)` khi bắt đầu và sau **mỗi** sự kiện đã nhận, kể cả sự kiện không thỏa predicate. Nhờ đó nó tiếp tục nhận đủ phần tử để tìm sự kiện hợp lệ.
- `source.close()` kết thúc publisher bình thường; `onComplete()` đến sau các `onNext` còn hợp lệ theo hợp đồng phát dữ liệu.
- `SubmissionPublisher` có cơ chế buffer và thực thi bất đồng bộ. Ví dụ chỉ gửi bốn phần tử nên không đo được năng lực chịu tải dài hạn.
- Đây là **cách lọc ngay trong subscriber trước khi thực hiện hành động**, chưa phải một `Flow.Processor` đóng vai trò toán tử `filter` có downstream subscriber riêng. Viết processor tổng quát đòi hỏi theo dõi chính xác demand, hủy, lỗi, đồng thời và phần tử bị loại; nên dùng thư viện reactive đã triển khai đúng giao thức cho hệ thống thực tế.

Trong một luồng không kết thúc, việc tất cả phần tử mới đều bị lọc bỏ **không** có nghĩa luồng đã hoàn tất. Chỉ tín hiệu kết thúc hoặc chính sách hủy/dừng hợp lệ mới quyết định vòng đời subscription.

## 9. Tác động của `filter` đến thông lượng và backpressure

Nếu nguồn đưa vào filter trung bình `1.000 sự kiện/giây` và 20% sự kiện vượt qua, đầu ra trung bình của filter là:

\[
\lambda_{\mathrm{out}} = \lambda_{\mathrm{in}} \times s
                       = 1.000 \times 0{,}20
                       = 200\ \text{sự kiện/giây},
\]

trong đó `s` là selectivity quan sát được. Nếu downstream chịu được 250 sự kiện/giây, sau bước lọc này nó có thể theo kịp **trong điều kiện tải ổn định**, miễn là bản thân filter và các khâu trước đáp ứng tốc độ 1.000 sự kiện/giây.

Đặt filter trước một bước gọi dịch vụ bên ngoài có thể giảm số lời gọi phải thực hiện. Nhưng **filter vẫn phải đánh giá từng phần tử đến từ upstream**, trừ khi nguồn có khả năng lọc trước (predicate pushdown). Predicate tốn CPU, thực hiện I/O hoặc thao tác state có thể tự trở thành nút thắt.

Nếu kênh giữa các nút là bounded:

```text
Source (1000/s) -> [buffer] -> Filter (tối đa 800/s)
                                   |
                                   v
                             Sink (250/s)
```

dù downstream chỉ nhận khoảng 20% đầu ra, filter không xử lý kịp 1.000 sự kiện/giây và **hàng đợi phía trước filter vẫn tăng**. Backpressure phải truyền ngược dòng hoặc nguồn cần chính sách điều tiết; không thể chỉ dựa vào tỷ lệ lọc để kết luận hệ thống sẽ ổn định.

Đối với pipeline phân tán, việc lọc **trước** shuffle/exchange thường có thể giảm byte truyền mạng nếu hợp đồng logic cho phép. Ví dụ dữ liệu đơn hàng chỉ 10% đạt điều kiện thì lọc trên từng partition nguồn trước phép trao đổi có thể tiết kiệm đáng kể. Tuy nhiên, phải đảm bảo predicate không phụ thuộc dữ liệu chỉ có sau join hoặc aggregate.

## 10. Lọc dữ liệu khi cần giữ lại phần bị loại

Trong hệ thống thật, "không đủ điều kiện xử lý chính" và "dữ liệu hỏng" là hai tình huống khác nhau:

- **Không đủ điều kiện:** giao dịch `PAID` nhưng dưới ngưỡng; có thể bỏ qua theo hợp đồng.
- **Dữ liệu hỏng:** không parse được số tiền, thiếu ID hoặc sai schema; thường cần ghi nhận hoặc đưa vào kênh xử lý lỗi.
- **Lỗi hệ thống:** predicate gọi API bị timeout hoặc xuất hiện exception; cần báo lỗi, retry hoặc xử lý theo chính sách, không tự động coi là `false`.

Muốn giữ cả hai nhóm, hãy dùng **branch/route** với lý do rõ ràng:

```mermaid
flowchart TD
    I["Transaction"] --> V{"Dữ liệu hợp lệ?"}
    V -->|"Không"| R["Invalid events / DLQ"]
    V -->|"Có"| F{"Đạt điều kiện kinh doanh?"}
    F -->|"Có"| K["Luồng chính"]
    F -->|"Không"| S["Bỏ qua hoặc ghi lý do"]
```

Không nên viết predicate có tác dụng phụ kiểu `filter(tx -> { sendEmail(tx); return eligible(tx); })`. Scheduler có thể thực thi lại sau lỗi, stream có thể chạy song song và optimizer có thể thay đổi thời điểm đánh giá, khiến email được gửi sai số lần.

Nếu có nhánh `accepted` và `rejected`, hãy xét chi phí và tính nhất quán khi **đánh giá predicate hai lần**. Predicate thuần túy cho cùng kết quả nếu dữ liệu không đổi; predicate phụ thuộc state, đồng hồ hoặc dịch vụ ngoài có thể trả kết quả khác giữa hai lần. Một phép phân loại thành các loại kết quả minh bạch thường phù hợp hơn trong trường hợp đó.

## 11. Kiểm thử và quan sát phép lọc

Một bộ kiểm tra nên bao phủ **giá trị biên**, **dữ liệu thiếu**, **nhánh OR/AND**, **thứ tự**, **lỗi** và **khả năng chạy lại**:

| Ca kiểm tra | Đầu vào | Kết quả mong đợi |
| --- | --- | --- |
| Đúng trạng thái, trên ngưỡng | `PAID`, 120.000 | Giữ |
| Đúng trạng thái, bằng ngưỡng | `PAID`, 100.000 | Giữ với `>=` |
| Đúng trạng thái, dưới ngưỡng | `PAID`, 99.999 | Loại |
| Sai trạng thái | `FAILED`, 300.000 | Loại |
| Trạng thái `null` | `null`, 300.000 | Loại theo predicate ví dụ |
| Số tiền `null` | `PAID`, `null` | Loại theo predicate ví dụ hoặc đưa vào luồng dữ liệu hỏng |
| Nguồn rỗng | Danh sách rỗng | Danh sách kết quả rỗng, không lỗi |
| Sự kiện lặp sau retry | Hai bản ghi cùng `id` | Cả hai đều qua filter nếu cùng hợp lệ; dedup là trách nhiệm khác |

Với streaming cần quan sát ít nhất:

- **`filter_input_total`**, **`filter_output_total`** và **`filter_rejected_total`** theo thời gian/cửa sổ.
- Tỷ lệ giữ lại, thời gian đánh giá predicate và độ trễ pipeline sau lọc.
- Lỗi parse, lỗi predicate, số sự kiện chuyển đến luồng invalid và số bản ghi retry.
- Độ sâu buffer, mức backpressure và số task đang chạy nếu filter nằm giữa các kênh bất đồng bộ.
- Phân bố theo partition hoặc khóa để tìm điểm nóng khi chạy phân tán.

Chú ý cách đếm: nếu một sự kiện được xử lý lại, `input_total` có thể tăng theo **lượt xử lý** chứ không phải theo số ID nghiệp vụ duy nhất. Cần định nghĩa rõ metric đang đếm sự kiện logic, lần phát, lần xử lý hay kết quả cuối để tránh diễn giải sai.

## 12. Bài tập tình huống

### Bài 1 — Điều kiện phức hợp

Nguồn giao dịch có các trường `status`, `amount`, `country`. Hãy giữ giao dịch **đã thanh toán**, **từ 100.000 VND trở lên** và **đến từ VN hoặc SG**.

Gợi ý predicate:

```java
tx -> tx != null
        && "PAID".equals(tx.status())
        && tx.amount() != null
        && tx.amount().compareTo(new BigDecimal("100000")) >= 0
        && ("VN".equals(tx.country()) || "SG".equals(tx.country()))
```

Đây là ví dụ **pseudocode kiểu Java**: dữ liệu cần có record `Transaction` với thêm trường `country` và khai báo/import `BigDecimal`. Hãy thêm ca `amount=100000`, `country=null`, trạng thái sai và quốc gia khác để kiểm chứng cả `AND` lẫn `OR`.

### Bài 2 — Đặt filter trước hay sau?

Pipeline: `ReadOrders → EnrichCustomerFromAPI → FilterPaidOrders → Write`. Điều kiện lọc chỉ đọc `status` của đơn hàng đã có sẵn.

**Gợi ý:** chuyển `FilterPaidOrders` lên **trước** `EnrichCustomerFromAPI` nếu quy tắc cho phép và không có bước audit bắt buộc đối với mọi đơn. Cách này tránh gọi API cho đơn bị loại.

### Bài 3 — Điều tiết nhu cầu sau lọc

Downstream yêu cầu 5 phần tử hợp lệ nhưng 10 phần tử upstream đầu tiên chỉ có 3 phần tử qua filter.

**Gợi ý:** toán tử filter phải giữ đúng demand downstream, tiếp tục yêu cầu các phần tử upstream thích hợp và chỉ phát tối đa 5 phần tử đã giữ lại. Không được tính 7 phần tử bị loại là 7 đầu ra.

### Bài 4 — Lọc và tổng hợp

Hệ thống cần báo cáo **số giao dịch PAID mỗi khách hàng** và **số giao dịch tổng cộng mỗi khách hàng**. Nếu chỉ đặt một filter `PAID` trước `groupBy(customerId)`, có đáp ứng được cả hai thống kê không?

**Gợi ý:** Không. Tất cả giao dịch không PAID đã bị loại khỏi nhánh đếm; cần giữ nhánh đếm tổng riêng hoặc dùng phép tổng hợp có nhiều bộ đếm điều kiện trên dữ liệu đầu vào đầy đủ.

### Bài 5 — Sự kiện lặp trong hệ phân tán

Một giao dịch `T01` hợp lệ được nguồn phát lại sau mất kết nối, và cả hai lần đều qua filter.

**Gợi ý:** Filter hoạt động đúng quy tắc nhưng có thể làm sink nhận bản ghi trùng. Thiết kế thêm deduplication theo khóa nghiệp vụ hoặc idempotent sink theo bảo đảm delivery cần đạt.

## 13. Những điều cần ghi nhớ

1. **`filter` trả lời "phần tử này có đi tiếp hay không?"**; predicate phải diễn đạt rõ quy tắc nghiệp vụ.
2. **Đầu ra của một lần lọc có 0 hoặc 1 phần tử**, và phần tử được giữ thông thường không bị biến đổi nội dung.
3. **Quy tắc `null`, giá trị biên và exception phải được xác định**; lỗi xử lý khác với điều kiện hợp lệ trả `false`.
4. **Đặt filter sớm khi an toàn** giúp giảm dữ liệu đi qua các bước tốn kém, nhưng tối ưu phải bảo toàn ngữ nghĩa của join, aggregate, state và side effect.
5. **Thứ tự và song song phụ thuộc runtime**; filter không tự tạo thứ tự toàn cục hoặc bảo đảm deduplication.
6. **Trong Reactive Streams, lọc phần tử không xóa nhu cầu điều tiết luồng.** Toán tử lọc cần phối hợp demand, buffering, hủy và tín hiệu terminal.
7. **Trong `CompletableFuture`, filter trên một danh sách là một bước xử lý hữu hạn.** Nó không tự trở thành toán tử streaming với backpressure.

`filter` là một trong những phép biến đổi đơn giản nhất về mặt ý tưởng, nhưng triển khai đúng cần xét toàn bộ đồ thị dataflow: nguồn cung cấp dữ liệu, nơi đặt predicate, cách quản lý dữ liệu bị loại, tài nguyên thực thi và hợp đồng kết quả. Nắm rõ những yếu tố này giúp xây dựng pipeline rõ ràng, tiết kiệm tài nguyên và duy trì tính đúng đắn khi chạy bất đồng bộ hoặc phân tán.
