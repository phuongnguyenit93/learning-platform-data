# Thứ tự đầu ra và yêu cầu xác định kết quả

Khi kết hợp nhiều luồng dữ liệu, câu hỏi quan trọng không chỉ là **những phần tử nào được phát ra**, mà còn là **chúng xuất hiện theo thứ tự nào**. Một pipeline có thể tạo đúng tập kết quả nhưng phát các phần tử theo thứ tự khác nhau giữa các lần chạy. Với giao dịch tài chính, cập nhật trạng thái, xử lý sự kiện theo thời gian hoặc xuất báo cáo, khác biệt đó có thể ảnh hưởng trực tiếp đến tính đúng đắn.

Trong dataflow, thứ tự đầu ra và tính xác định (*determinism*) chịu ảnh hưởng bởi thứ tự đầu vào, loại toán tử kết hợp, mức song song, lịch hoàn thành tác vụ, khóa phân vùng, timestamp và chính sách xử lý sự kiện đến muộn. Bài này thuộc chương **Kết hợp luồng** của module **DATAFLOW_PROGRAMMING**, tập trung vào cách xác định hợp đồng thứ tự, lựa chọn toán tử phù hợp và kiểm soát kết quả khi triển khai bằng Java hoặc Reactive Streams.

## 1. Thứ tự đầu ra là một phần của hợp đồng luồng

Một luồng không chỉ là tập các giá trị. Với luồng có thứ tự, ta còn quan tâm đến **vị trí tương đối** của từng phần tử:

```text
Input:  A, B, C
Output: A, B, C  -> giữ thứ tự
Output: B, A, C  -> cùng tập giá trị, thứ tự khác
```

Hai đầu ra có thể tương đương nếu nghiệp vụ chỉ quan tâm tập giá trị; nhưng chúng **không tương đương** nếu downstream diễn giải phần tử đầu là sự kiện xảy ra trước, phiên bản mới nhất hoặc giao dịch cần xử lý trước.

Nên phân biệt các khái niệm:

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Encounter order** | Thứ tự mà nguồn/collection định nghĩa cho các phần tử |
| **Emission order** | Thứ tự phần tử được phát qua đầu ra của toán tử |
| **Completion order** | Thứ tự các tác vụ bất đồng bộ hoàn tất |
| **Event time** | Thời điểm sự kiện thực sự xảy ra theo timestamp nghiệp vụ |
| **Processing time** | Thời điểm hệ thống nhận hoặc xử lý sự kiện |
| **Deterministic result** | Cùng đầu vào và điều kiện thực thi theo hợp đồng tạo kết quả tương đương ở các khía cạnh được yêu cầu như giá trị, thứ tự và trạng thái |

Các thứ tự này không tự động giống nhau. Ví dụ, ba yêu cầu được gửi theo thứ tự A, B, C nhưng thời gian phản hồi là B, C, A. Nếu phát ngay khi từng yêu cầu hoàn tất, đầu ra sẽ theo completion order. Nếu cần theo thứ tự đầu vào, pipeline phải lưu hoặc sắp xếp kết quả để phát A, B, C.

### Determinism có nhiều mức

- **Deterministic value:** giá trị kết quả cuối giống nhau, dù thứ tự phần tử trung gian có thể khác.
- **Deterministic sequence:** cả giá trị và thứ tự phát ra đều giống nhau.
- **Deterministic state transition:** cùng chuỗi sự kiện và trạng thái ban đầu dẫn đến cùng trạng thái cuối.
- **Reproducible execution:** có thể tái tạo hành vi cần thiết để kiểm tra/debug; thường phải kiểm soát thêm thời gian, randomness, external calls và side effect.

Không phải pipeline nào cũng cần giữ thứ tự toàn cục. Hợp đồng nên nói rõ cần bảo đảm **thứ tự trong từng nguồn**, **trong từng khóa**, **trong từng cửa sổ**, hay **trên toàn bộ kết quả**.

## 2. Vì sao kết hợp luồng có thể làm thay đổi thứ tự?

Giả sử hai nguồn A và B cùng phát dữ liệu. Nếu runtime chuyển phần tử ngay khi nhận được, kết quả có thể xen kẽ theo lịch thực thi:

```mermaid
sequenceDiagram
    participant A as Stream A
    participant B as Stream B
    participant M as Merge
    A->>M: A1
    B->>M: B1
    B->>M: B2
    A->>M: A2
    Note over M: Output: A1, B1, B2, A2
```

Một lần chạy khác có thể cho `A1, A2, B1, B2` nếu tốc độ phát hoặc lịch xử lý thay đổi. Nếu không có quy tắc ưu tiên giữa A và B, cả hai cách xen kẽ đều có thể hợp lệ.

Các nguyên nhân phổ biến:

1. **Nguồn độc lập:** mỗi nguồn có tốc độ và thời điểm phát khác nhau.
2. **Xử lý bất đồng bộ:** tác vụ cho phần tử sau có thể hoàn tất trước tác vụ cho phần tử trước.
3. **Song song hóa:** nhiều worker xử lý các phân vùng hoặc phần tử cùng lúc.
4. **Buffer và backpressure:** phần tử được giữ trong hàng đợi, chuyển tiếp khi downstream có demand.
5. **Mạng phân tán:** độ trễ, retry và định tuyến khiến thời điểm nhận khác nhau.
6. **Operator composition:** `merge`, `concat`, `zip`, `flatMap` hoặc toán tử tương đương có hợp đồng thứ tự khác nhau.

Thứ tự không xác định không đồng nghĩa dữ liệu sai. Nó chỉ có nghĩa pipeline **không cam kết một thứ tự cụ thể**. Nếu downstream cần thứ tự, hãy thể hiện nhu cầu đó bằng toán tử hoặc giao thức phù hợp.

## 3. Các toán tử kết hợp và hợp đồng thứ tự

### `concat`: hoàn tất luồng trước rồi mới chuyển sang luồng sau

`concat(A, B)` phát các phần tử của A theo thứ tự của A; sau khi A hoàn tất bình thường mới phát các phần tử của B theo thứ tự của B:

```text
A: A1 -> A2 -> COMPLETE
B:                 B1 -> B2 -> COMPLETE
concat: A1 -> A2 -> B1 -> B2 -> COMPLETE
```

Điểm quan trọng là **B có thể đã có dữ liệu sẵn nhưng chưa được phát** trong khi concat đang tiêu thụ A. Nếu A không bao giờ kết thúc, B có thể không được xử lý. `concat` phù hợp khi thứ tự giữa các nguồn là yêu cầu nghiệp vụ, nhưng có thể làm tăng độ trễ hoặc gây starvation cho nguồn sau.

### `merge`: xen kẽ theo thời điểm phát

`merge(A, B)` cho phép phần tử từ các nguồn được chuyển tiếp khi chúng đến và được xử lý. Thứ tự xen kẽ giữa các nguồn thường không được bảo đảm:

```text
A: A1 ------ A2 --------
B: --- B1 ------ B2 ----
merge có thể: A1, B1, A2, B2
hoặc:          A1, B1, B2, A2
```

Trong mỗi nguồn, thứ tự phát thường được giữ theo hợp đồng publisher/operator; nhưng không có thứ tự toàn cục giữa hai nguồn độc lập nếu không có thêm khóa hoặc timestamp và quy tắc sắp xếp.

### `zip`: ghép theo vị trí

`zip(A, B)` ghép phần tử thứ nhất của A với phần tử thứ nhất của B, phần tử thứ hai với phần tử thứ hai, v.v.:

```text
A: A1 -> A2 -> A3
B: B1 -> B2 -> B3
zip: (A1,B1) -> (A2,B2) -> (A3,B3)
```

`zip` bảo toàn quan hệ vị trí của các phần tử được ghép. Nó không tự ghép theo khóa nghiệp vụ. Nếu hai luồng đến lệch thời gian nhưng vẫn giữ thứ tự tương ứng, zip có thể chờ nhánh chậm hơn. Nếu chúng có phần tử bị thiếu hoặc khác thứ tự, ghép theo vị trí có thể tạo cặp sai về nghiệp vụ.

### `combineLatest`: kết hợp giá trị gần nhất

Sau khi mỗi nguồn đã phát ít nhất một giá trị, `combineLatest` có thể phát kết quả mới mỗi khi một nguồn cập nhật, dùng giá trị gần nhất của các nguồn còn lại:

```text
A: A1 -------- A2 --------
B: ---- B1 -------- B2 ---

Sau khi có A1 và B1: (A1, B1)
Khi A phát A2:         (A2, B1)
Khi B phát B2:         (A2, B2)
```

Toán tử này phù hợp với trạng thái giao diện hoặc phép tính kết hợp nhiều giá trị hiện tại. Nó **không bảo đảm các giá trị trong một tuple được tạo ra cùng thời điểm**, và không thay thế join theo khóa hay đồng bộ sự kiện theo timestamp.

### Bảng so sánh

| Toán tử | Cách kết hợp | Thứ tự được bảo đảm | Khi phù hợp |
| --- | --- | --- | --- |
| `concat` | Nối lần lượt các luồng | Theo từng luồng; luồng sau phát sau luồng trước | Các bước tuần tự hoặc ưu tiên nguồn |
| `merge` | Xen kẽ phần tử khi đến | Thường giữ thứ tự nội bộ từng nguồn, không cam kết thứ tự toàn cục | Hợp sự kiện độc lập, ưu tiên độ trễ thấp |
| `zip` | Ghép theo vị trí | Theo cặp chỉ số | Hai luồng có phần tử tương ứng theo vị trí |
| `combineLatest` | Dùng giá trị mới nhất của từng nguồn | Thứ tự cập nhật phụ thuộc thời điểm phát | Trạng thái tổng hợp từ nhiều nguồn |
| `sort` / `sorted` | Đệm rồi sắp xếp theo khóa | Theo comparator; cần quy tắc phá hòa | Kết quả yêu cầu thứ tự toàn cục |
| `groupBy` / `keyBy` | Tách theo khóa | Có thể giữ thứ tự trong từng nhóm theo hợp đồng; giữa nhóm thường không cố định | Xử lý độc lập theo khách hàng/tài khoản |

Tên toán tử và chi tiết về thứ tự có thể khác giữa các thư viện. Luôn đọc tài liệu của operator cụ thể, nhất là với các phiên bản hỗ trợ delay-error, prefetch hoặc concurrency limit.

## 4. Bất đồng bộ: completion order khác input order

Giả sử ba phần tử đầu vào A, B, C được xử lý bởi ba lời gọi dịch vụ. Thời gian phản hồi:

| Phần tử | Thứ tự gửi | Thời gian xử lý | Thứ tự hoàn tất |
| --- | ---: | ---: | ---: |
| A | 1 | 300 ms | 3 |
| B | 2 | 80 ms | 1 |
| C | 3 | 150 ms | 2 |

Nếu phát kết quả ngay khi từng future hoàn tất, output có thể là B, C, A. Đây là **completion order**. Nếu cần input order, phải giữ vị trí ban đầu và chỉ phát kết quả theo vị trí:

```mermaid
flowchart LR
    A["Input A (index 0)"] --> X["Xử lý bất đồng bộ"]
    B["Input B (index 1)"] --> X
    C["Input C (index 2)"] --> X
    X --> R["Kết quả hoàn tất: B, C, A"]
    R --> O["Buffer theo index"]
    O --> S["Output: A, B, C"]
```

Buffer theo thứ tự có chi phí: nếu phần tử đầu tiên rất chậm nhưng các phần tử sau hoàn tất nhanh, kết quả sau phải chờ và bộ đệm tăng. Đây thường được gọi là **head-of-line blocking**. Giới hạn concurrency và buffer là một phần của thiết kế, không chỉ là tối ưu hiệu năng.

### Java Streams: `forEach` và `forEachOrdered`

Java Stream có encounter order nếu nguồn có thứ tự, chẳng hạn `List`. Với parallel stream:

- `forEach` không bảo đảm thứ tự gặp ban đầu; hành động có thể chạy ở nhiều thread.
- `forEachOrdered` thực hiện hành động theo encounter order của stream, dù các bước trước có thể xử lý song song.
- `unordered()` chủ động bỏ ràng buộc encounter order để runtime có thêm tự do tối ưu.

Ví dụ:

```java
import java.util.List;

public class StreamOrdering {
    public static void main(String[] args) {
        List<Integer> values = List.of(1, 2, 3, 4, 5);

        System.out.println("forEachOrdered:");
        values.parallelStream()
            .map(x -> x * 10)
            .forEachOrdered(System.out::println);

        System.out.println("forEach:");
        values.parallelStream()
            .map(x -> x * 10)
            .forEach(System.out::println);
    }
}
```

Phần `forEachOrdered` in theo thứ tự 10, 20, 30, 40, 50. Phần `forEach` có thể in theo thứ tự khác tùy lịch thực thi; không nên viết test yêu cầu một thứ tự cố định cho nó. Việc `forEachOrdered` giữ thứ tự hành động cũng có thể làm giảm mức song song ở giai đoạn phát kết quả.

**Lưu ý:** encounter order của một collection không có nghĩa mọi nguồn đều có thứ tự. `HashSet` không cung cấp thứ tự gặp ổn định theo hợp đồng như `List`; nếu nguồn không định nghĩa order, `forEachOrdered` không thể tạo ra thứ tự nghiệp vụ mà nguồn chưa cung cấp.

### Giữ input order khi dùng `CompletableFuture`

Một cách đơn giản là giữ các future trong list theo đúng thứ tự đầu vào. Dù các future hoàn tất theo thứ tự bất kỳ, việc đọc kết quả theo list vẫn trả về input order:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.Executors;

public class FutureOrdering {
    static CompletableFuture<String> fetch(String id, Executor executor) {
        return CompletableFuture.supplyAsync(() -> {
            // Thay bằng lời gọi I/O bất đồng bộ thực tế.
            return "result-" + id;
        }, executor);
    }

    public static void main(String[] args) {
        var executor = Executors.newFixedThreadPool(3);
        try {
            List<String> ids = List.of("A", "B", "C");
            List<CompletableFuture<String>> futures = ids.stream()
                .map(id -> fetch(id, executor))
                .toList();

            CompletableFuture<Void> all = CompletableFuture.allOf(
                futures.toArray(new CompletableFuture<?>[0])
            );

            List<String> orderedResults = all.thenApply(ignored ->
                futures.stream()
                    .map(CompletableFuture::join)
                    .toList()
            ).join();

            System.out.println(orderedResults);
        } finally {
            executor.shutdown();
        }
    }
}
```

Kết quả là `[result-A, result-B, result-C]` vì thứ tự được quyết định bởi vị trí future trong list. `allOf` chỉ là barrier, không tự sắp xếp kết quả. Cách này đợi **tất cả** future trước khi tạo list; nếu cần phát dần theo input order, phải dùng cơ chế reorder buffer hoặc một operator giữ thứ tự.

## 5. Giữ thứ tự hay tối ưu throughput?

Thứ tự nghiêm ngặt thường có chi phí:

- Buffer phần tử hoàn tất sớm để chờ phần tử đứng trước;
- Giới hạn số tác vụ đồng thời hoặc lượng dữ liệu prefetch;
- Tăng độ trễ đầu ra khi một phần tử bị chậm;
- Tăng bộ nhớ và trạng thái cần checkpoint;
- Giảm tự do của scheduler trong việc chọn phần tử phát tiếp theo.

Ngược lại, cho phép kết quả phát theo completion order có thể cải thiện độ trễ và throughput khi các phần tử độc lập. Quyết định phụ thuộc nghiệp vụ:

| Tình huống | Nhu cầu thứ tự thường gặp |
| --- | --- |
| Cập nhật số dư của cùng tài khoản | Cần thứ tự theo phiên bản hoặc sequence number |
| Xử lý ảnh độc lập trong một batch | Có thể chấp nhận completion order; giữ index nếu cần hiển thị đúng vị trí |
| Ghi log sự kiện từ nhiều dịch vụ | Thường cần timestamp/trace context; không giả định có một thứ tự toàn cục |
| Tổng hợp số lượng giao dịch | Có thể không cần thứ tự nếu phép gộp phù hợp |
| Phát thông báo tuần tự cho một người dùng | Cần thứ tự theo khóa người dùng |
| Ghép giá và tỷ giá mới nhất cho màn hình | Có thể dùng latest-value semantics thay vì đồng bộ cùng thời điểm |

### Head-of-line blocking

```text
Input:      A       B       C       D
Thời gian:  lâu     nhanh   nhanh   nhanh
Hoàn tất:           B       C       D       A

Giữ thứ tự:
Output:     (chờ)   (chờ)   (chờ)   A -> B -> C -> D

Phát khi xong:
Output:             B -> C -> D -> A
```

Nếu cần thứ tự trong từng khóa nhưng không cần thứ tự toàn hệ thống, có thể **partition theo key**: các sự kiện của cùng một khóa được tuần tự hóa, còn các khóa khác nhau chạy song song. Đây thường là điểm cân bằng tốt hơn việc áp đặt một hàng đợi toàn cục.

## 6. Thứ tự theo khóa, timestamp và phân vùng

Trong hệ phân tán, “thứ tự” cần được định nghĩa theo một miền cụ thể:

1. **Thứ tự trong partition:** phần tử trong cùng phân vùng được xử lý theo offset/sequence theo hợp đồng của nguồn.
2. **Thứ tự theo key:** mọi sự kiện cùng `accountId` hoặc `customerId` đi qua cùng phân vùng logic hoặc luồng tuần tự.
3. **Thứ tự theo event time:** sắp xếp theo timestamp sự kiện; cần xử lý sự kiện đến muộn.
4. **Thứ tự toàn cục:** mọi phần tử từ mọi partition có một thứ tự duy nhất. Điều này đòi hỏi đồng bộ/coordination và thường tốn chi phí đáng kể.

Timestamp không tự tạo ra thứ tự toàn phần. Hai sự kiện có thể cùng timestamp; đồng hồ máy có thể lệch; sự kiện đến sau có thể mang event time nhỏ hơn. Nếu cần thứ tự ổn định, dùng thêm khóa phá hòa như `partitionId + offset`, sequence number hoặc event ID theo hợp đồng.

### Event time và processing time

```text
Sự kiện A: eventTime = 10:00:02, đến lúc 10:00:05
Sự kiện B: eventTime = 10:00:01, đến lúc 10:00:03

Processing order: B -> A
Event-time order: B -> A

Sự kiện C: eventTime = 10:00:00, đến lúc 10:00:07
Processing order: B -> A -> C
Event-time order: C -> B -> A
```

Nếu tổng hợp theo event time, hệ thống có thể chờ watermark để quyết định cửa sổ đã đủ dữ liệu theo ngưỡng lateness. Watermark là ước lượng tiến độ, không phải chứng minh tuyệt đối sẽ không có sự kiện cũ hơn nữa. Chính sách cho late event có thể là bỏ, side output hoặc cập nhật kết quả đã phát.

### Thứ tự và tính xác định của aggregate

Nếu phép tổng hợp dùng phép gộp **kết hợp và giao hoán** như cộng số nguyên trong miền không tràn, thứ tự xen kẽ có thể không ảnh hưởng đến giá trị cuối. Nhưng nếu phép tính lấy phần tử cuối cùng, nối chuỗi, cập nhật theo phiên bản, tính chênh lệch giữa sự kiện hiện tại và trước đó, hoặc áp dụng side effect theo thứ tự, thì thứ tự có thể quyết định kết quả.

Ngay cả cộng số dấu phẩy động cũng có thể có sai khác nhỏ do làm tròn khi đổi cách nhóm. **Không được dùng tính giao hoán của một phép cộng để kết luận toàn bộ pipeline không cần thứ tự.** Các bước validation, deduplication, chọn phiên bản hoặc side effect khác vẫn có thể phụ thuộc trình tự.

## 7. Tạo kết quả xác định và có thể tái lập

Để cùng một đầu vào tạo cùng kết quả, cần kiểm soát nhiều yếu tố hơn việc gọi một operator có chữ “ordered”:

| Yếu tố | Rủi ro gây nondeterminism | Cách kiểm soát |
| --- | --- | --- |
| Nguồn không có encounter order | Thứ tự đầu vào khác nhau giữa các lần đọc | Sắp xếp theo khóa ổn định hoặc xác định thứ tự nguồn |
| Xử lý song song | Completion order thay đổi | Chọn ordered operator hoặc reorder theo sequence |
| Nhiều nguồn độc lập | Interleaving thay đổi | Định nghĩa merge policy, key hoặc timestamp |
| Comparator không phá hòa | Phần tử bằng khóa có thể đổi vị trí | Thêm tie-breaker duy nhất |
| Thời gian hiện tại | Kết quả phụ thuộc thời điểm chạy | Truyền clock/timestamp làm input tường minh |
| Randomness | Kết quả thay đổi giữa lần chạy | Dùng seed cố định khi cần tái lập |
| External service thay đổi | Cùng event nhưng dữ liệu tra cứu khác | Lưu snapshot/version hoặc kết quả tra cứu |
| Side effect trong operator | Thứ tự gọi phụ thuộc scheduler | Tách side effect, dùng sink/partition có thứ tự |
| Retry và duplicate | Phần tử bị áp dụng nhiều lần | Idempotency key và deduplication |
| Late event | Kết quả cửa sổ thay đổi sau khi phát | Quy định watermark, lateness và update policy |

### Comparator phải tạo thứ tự rõ ràng

Giả sử sắp xếp đơn hàng theo `createdAt`. Hai đơn có cùng timestamp thì comparator chỉ dựa trên timestamp không quyết định được đơn nào trước. Nếu downstream cần thứ tự ổn định, dùng khóa phụ:

```java
import java.time.Instant;
import java.util.Comparator;

record OrderEvent(String orderId, Instant createdAt) {}

Comparator<OrderEvent> stableOrder =
    Comparator.comparing(OrderEvent::createdAt)
        .thenComparing(OrderEvent::orderId);
```

Nếu `orderId` là duy nhất và ổn định, comparator xác định được thứ tự cho sự kiện có timestamp bằng nhau. Tuy nhiên, sắp xếp chỉ tạo thứ tự **trong tập dữ liệu đã nhận**; nếu còn sự kiện đến muộn, đầu ra đã phát trước đó không tự được sắp xếp lại. Cần đệm đến watermark/điểm hoàn tất hoặc phát cơ chế cập nhật.

### Side effect không nên dựa vào thứ tự chạy ngẫu nhiên

Không nên gửi email, trừ tiền hoặc ghi trạng thái ngoài ngay bên trong hàm `map`/`forEach` chạy song song rồi giả định thứ tự side effect giống thứ tự input. Nên tách:

1. Tính kết quả thuần (pure transformation);
2. Gắn sequence/key và quyết định thứ tự;
3. Chuyển tới sink có bảo đảm cần thiết;
4. Dùng idempotency/transaction để xử lý retry.

Nếu cần tuần tự theo tài khoản, có thể tuần tự hóa tại partition của tài khoản; không nhất thiết khóa toàn bộ pipeline.

## 8. Kiểm thử hợp đồng thứ tự

Test không nên vô tình phụ thuộc thứ tự mà operator không cam kết. Có hai nhóm kiểm tra:

**Khi thứ tự là yêu cầu:**

- Assert đúng sequence, không chỉ assert tập phần tử;
- Tạo đầu vào hoàn tất lệch thứ tự có chủ ý để kiểm tra reorder;
- Kiểm tra trường hợp phần tử đầu chậm, phần tử sau nhanh;
- Kiểm tra phần tử trùng sequence, thiếu sequence và late event;
- Kiểm tra hủy/lỗi khi reorder buffer đang giữ dữ liệu.

**Khi thứ tự không phải yêu cầu:**

- So sánh theo tập hoặc chuẩn hóa/sắp xếp kết quả trong test;
- Kiểm tra mỗi phần tử xuất hiện đúng số lần;
- Kiểm tra aggregate không phụ thuộc thứ tự khi luật đại số cho phép;
- Không assert một interleaving cụ thể của `merge` hay `forEach`.

Một bài test minh họa cho parallel stream:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.List;
import org.junit.jupiter.api.Test;

class StreamOrderingTest {
    @Test
    void forEachOrderedKeepsEncounterOrder() {
        List<Integer> output = new java.util.ArrayList<>();
        List.of(1, 2, 3, 4).parallelStream()
            .map(x -> x * 10)
            .forEachOrdered(output::add);

        assertEquals(List.of(10, 20, 30, 40), output);
    }
}
```

Đoạn test minh họa cách kiểm tra hợp đồng `forEachOrdered`; trong code production, tránh ghi vào collection mutable dùng chung từ nhiều callback không có bảo đảm đồng bộ. `forEachOrdered` gọi hành động theo encounter order, nên ví dụ có thể dùng list cục bộ. Với toán tử unordered, hãy test các thuộc tính không phụ thuộc interleaving.

## 9. Chọn chính sách theo yêu cầu nghiệp vụ

Trước khi kết hợp hai hoặc nhiều luồng, trả lời các câu hỏi:

1. **Có cần thứ tự không?** Nếu có, thứ tự theo nguồn, khóa, timestamp, index hay toàn cục?
2. **Nếu nhiều nguồn phát cùng lúc thì ưu tiên thế nào?** Chấp nhận interleaving, nối tuần tự hay ghép theo khóa?
3. **Tác vụ bất đồng bộ hoàn tất lệch thứ tự có được phát ngay không?** Hay phải giữ input order?
4. **Nếu phần tử đầu chậm hoặc không bao giờ hoàn tất thì sao?** Có timeout, giới hạn buffer, skip hoặc dead-letter không?
5. **Sự kiện đến muộn xử lý thế nào?** Bỏ qua, cập nhật, phát phiên bản mới hay chờ watermark?
6. **Kết quả cần xác định đến mức nào?** Cùng tập giá trị, cùng thứ tự, hay có thể tái lập toàn bộ state transition?
7. **Có side effect không?** Nếu có, thứ tự và tính idempotent được bảo đảm ở đâu?

Một quy tắc thực tế là **giữ thứ tự ở phạm vi nhỏ nhất mà nghiệp vụ yêu cầu**. Nếu chỉ cần thứ tự theo `accountId`, hãy bảo đảm thứ tự trong từng tài khoản và cho phép tài khoản khác chạy song song. Nếu phép aggregate giao hoán và không phụ thuộc thứ tự, có thể bỏ ràng buộc order để tăng throughput.

## 10. Bài tập tự kiểm tra

**Câu 1.** Hai luồng A và B đều có thứ tự nội bộ. Dùng `merge(A,B)` có bảo đảm toàn bộ A xuất hiện trước toàn bộ B không?

*Đáp án:* Không. `merge` thường xen kẽ phần tử theo thời điểm phát/khả năng xử lý. Nếu cần A xong rồi mới tới B, dùng `concat` hoặc quy tắc tương đương.

**Câu 2.** Ba future được tạo theo thứ tự A, B, C nhưng hoàn tất B, C, A. Đặt chúng trong một `List` theo thứ tự tạo, gọi `allOf`, rồi `join` theo list. Thứ tự kết quả là gì?

*Đáp án:* A, B, C. `allOf` đợi tất cả hoàn tất; list vẫn giữ vị trí tạo ban đầu. Completion order không làm thay đổi thứ tự phần tử trong list.

**Câu 3.** `forEach` trên parallel stream có encounter order có bảo đảm hành động được gọi theo thứ tự nguồn không? API nào thể hiện yêu cầu đó?

*Đáp án:* `forEach` không bảo đảm thứ tự. Dùng `forEachOrdered` khi cần hành động theo encounter order.

**Câu 4.** Hai sự kiện có cùng timestamp. Sắp xếp chỉ theo timestamp có đủ để tái lập thứ tự không?

*Đáp án:* Không nếu comparator không quy định cách phá hòa. Thêm khóa phụ ổn định và duy nhất, ví dụ `eventId` hoặc `partitionId + offset`.

**Câu 5.** Tổng số nguyên được tính bằng merge từ nhiều partition. Có thể bỏ thứ tự xen kẽ không?

*Đáp án:* Có thể nếu phép cộng và kiểu số đáp ứng giả định kết hợp/giao hoán, không tràn số, không duplicate và không có bước phụ thuộc thứ tự. Không suy rộng điều đó cho toàn pipeline.

**Câu 6.** Pipeline giữ input order nhưng phần tử đầu bị treo, các phần tử sau đã xong. Rủi ro là gì?

*Đáp án:* Head-of-line blocking: đầu ra sau phải chờ, buffer tăng và độ trễ cao. Cần timeout, giới hạn concurrency/buffer hoặc thay đổi hợp đồng thứ tự nếu nghiệp vụ cho phép.

## Ghi nhớ

Thứ tự đầu ra là **một phần của hợp đồng dataflow**. `concat` ưu tiên thứ tự nối, `merge` cho phép xen kẽ, `zip` ghép theo vị trí và `combineLatest` dùng giá trị gần nhất. Xử lý bất đồng bộ còn tạo khác biệt giữa input order và completion order; giữ thứ tự thường cần buffer và có thể gây head-of-line blocking.

Muốn kết quả xác định, hãy định nghĩa rõ phạm vi thứ tự, khóa và timestamp, chính sách sự kiện muộn, tie-breaker, side effect và retry. Chỉ giữ thứ tự ở mức nghiệp vụ cần thiết; những phép biến đổi có luật gộp phù hợp có thể chạy song song mà vẫn tạo giá trị cuối đúng. Khi hợp đồng được nêu rõ và kiểm thử đúng mức, pipeline vừa có thể tối ưu throughput vừa giữ được tính đúng đắn mà người dùng cần.
