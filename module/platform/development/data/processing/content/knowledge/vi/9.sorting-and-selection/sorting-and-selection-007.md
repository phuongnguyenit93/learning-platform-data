# Chọn top K mà không sắp xếp toàn bộ khi phù hợp

> **Chương:** Sắp xếp và lựa chọn  
> **Module:** `DATA_PROCESSING` — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; phân biệt batch, streaming, xử lý phân tán và giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi, kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **sắp xếp toàn bộ** với **chỉ lựa chọn K phần tử tốt nhất (top K)**; xác định khi nào hai cách cho cùng kết quả nghiệp vụ.
2. So sánh thời gian và bộ nhớ của `sort + limit`, heap kích thước K và quickselect theo kích thước đầu vào `N`, giá trị `K` và yêu cầu thứ tự đầu ra.
3. Cài đặt thuật toán top K bằng `PriorityQueue` trong Java 17, định nghĩa comparator có tiêu chí phụ để giải quyết trường hợp bằng điểm.
4. Xử lý đúng các trường hợp `K = 0`, `K > N`, giá trị bằng nhau, dữ liệu trùng, dữ liệu không hợp lệ và kết quả cần thứ tự xác định.
5. Phân tích vị trí của top K trong pipeline có lọc, biến đổi, join, nhóm, tổng hợp và cửa sổ thời gian.
6. Giải thích cách mở rộng sang xử lý theo dòng/lô, streaming liên tục hoặc phân tán, đồng thời kiểm chứng tính đúng và đo lợi ích thực tế.

## 2. Bài toán top K: cần chọn K phần tử, không phải luôn cần xếp hạng cả N

Giả sử một hệ thống có 10 triệu giao dịch đã được chuẩn hóa và cần hiển thị **100 đơn hàng giá trị cao nhất**. Cách trực tiếp là sắp xếp mọi giao dịch theo số tiền giảm dần rồi lấy 100 hàng đầu:

```java
List<Order> largest = orders.stream()
    .sorted(Comparator.comparing(Order::amount).reversed())
    .limit(100)
    .toList();
```

Cách này rõ ràng và đúng trong nhiều trường hợp. Nhưng nếu số bản ghi rất lớn, việc sắp xếp toàn bộ có thể tiêu tốn nhiều bộ nhớ và CPU dù chỉ sử dụng một phần rất nhỏ ở đầu danh sách.

**Top K** là bài toán lựa chọn K phần tử đứng đầu theo một thứ tự đã xác định. Một thuật toán thích hợp chỉ cần giữ những ứng viên hiện đang lọt top K; các phần tử chắc chắn không thể thắng sẽ bị loại khỏi bộ nhớ. Để thực hiện chính xác, phải biết **“tốt hơn” được định nghĩa ra sao**, chứ không chỉ có giá trị `K`.

Ví dụ, với dữ liệu đã chuẩn hóa:

| Mã đơn | Điểm ưu tiên |
|---|---:|
| `o-01` | 91 |
| `o-02` | 98 |
| `o-03` | 86 |
| `o-04` | 98 |
| `o-05` | 90 |
| `o-06` | 72 |

Nếu chọn **K = 3** theo điểm giảm dần, khi bằng điểm chọn mã đơn **tăng dần**, kết quả là:

| Hạng | Mã đơn | Điểm |
|---|---|---:|
| 1 | `o-02` | 98 |
| 2 | `o-04` | 98 |
| 3 | `o-01` | 91 |

Chỉ yêu cầu ba bản ghi tốt nhất thì không cần xây dựng toàn bộ bảng xếp hạng sáu bản ghi; với hàng triệu bản ghi và K nhỏ, khác biệt về chi phí có thể lớn.

## 3. Chốt hợp đồng trước khi chọn thuật toán

Một yêu cầu “lấy top 10” thường chưa đủ để code chính xác:

| Câu hỏi | Ví dụ quy tắc cần xác định |
|---|---|
| Xếp hạng theo trường nào? | `score` giảm dần, hoặc `amount` giảm dần |
| Điểm được tạo lúc nào? | Điểm gốc ở source hay điểm sau enrich/join/tổng hợp? |
| Khi bằng điểm thì sao? | Chọn `orderId` tăng dần; cần thứ tự toàn phần |
| Top K bản ghi hay K **đối tượng duy nhất**? | Một giao dịch có nhiều lần cập nhật; dedup theo `orderId` trước khi xếp hạng? |
| Kết quả cần xếp thứ tự không? | Danh sách từ tốt nhất đến kém nhất; hoặc chỉ cần tập K phần tử |
| Có tính cả người đồng hạng tại ngưỡng K? | Chính xác K hàng hay “top K with ties” có thể hơn K hàng |
| Điều kiện lọc hợp lệ là gì? | Chỉ đơn `PAID`, số tiền dương, trong một ngày nghiệp vụ |
| Phạm vi tính top K? | Toàn bộ dữ liệu, theo vùng, theo khách hàng, theo cửa sổ một giờ |
| Cập nhật và đến trễ? | Giao dịch đổi trạng thái; điểm thay đổi; event time khác ingestion time |

**Ví dụ trên chọn đúng K bản ghi**, thứ tự tổng được tạo bằng `score DESC, orderId ASC`, và giả định mỗi `orderId` là duy nhất trong tập ứng viên. Nếu yêu cầu giữ tất cả hàng đồng hạng theo điểm, giải pháp heap K phần tử sẽ cần điều chỉnh vì số hàng đầu ra có thể lớn hơn K.

Hợp đồng này còn là cơ sở kiểm chứng. “Đúng K phần tử” và “mọi phần tử có điểm tối thiểu ngang phần tử thứ K” là hai đầu ra khác nhau.

## 4. Chi phí của ba hướng giải quyết

Gọi `N` là số bản ghi cần xét, `K` là số phần tử muốn lấy (giả sử `0 < K \le N`). Các độ phức tạp dưới đây mô tả trường hợp phổ biến khi phép so sánh có chi phí gần hằng số:

| Phương án | Ý tưởng | Thời gian | Bộ nhớ phụ điển hình | Đầu ra |
|---|---|---|---|---|
| **Full sort rồi lấy K** | Sắp xếp tất cả N phần tử | `O(N log N)` | Có thể tới `O(N)` với `Stream.sorted`/copy | K phần tử đã có thứ tự |
| **Heap kích thước K** | Chỉ giữ K ứng viên tốt nhất | `O(N log K)`, thêm `O(K log K)` nếu sắp K kết quả | `O(K)` | Có thể trả ra K phần tử đã sắp |
| **Quickselect / partition** | Đưa phần tử thứ K về vị trí phân chia | Trung bình `O(N)`, trường hợp xấu `O(N²)` với chọn pivot đơn giản; thêm `O(K log K)` nếu sắp phần đã chọn | Thường thao tác trên mảng chứa N phần tử; thuật toán in-place có thể dùng ít bộ nhớ phụ | K phần tử chưa chắc có thứ tự |

Trong Java, `stream().sorted(comparator).limit(k)` vẫn phải thực hiện thao tác sắp xếp của `sorted` trên luồng hữu hạn trước khi chọn giới hạn; `limit` ở cuối không biến `sorted` thành một heap top K. Hệ quản trị CSDL hoặc engine dữ liệu có optimizer riêng có thể dùng thuật toán top K cho `ORDER BY ... LIMIT`, nhưng cần xem kế hoạch thực thi thực tế.

**Heap là lựa chọn tự nhiên khi K nhỏ so với N, dữ liệu đến tuần tự và chỉ cần ứng viên tốt nhất.** Khi K xấp xỉ N hoặc toàn bộ kết quả phải có thứ tự, full sort có thể đơn giản và hiệu quả hơn trong thực tế. Quickselect thích hợp nếu dữ liệu đã nằm trong một mảng có thể sửa, chỉ cần chọn nhanh một ngưỡng và chấp nhận cách quản lý pivot/partition; nó không tiết kiệm bộ nhớ chứa nguồn nếu toàn bộ đầu vào vẫn phải nằm trong RAM.

### Không nhầm bộ nhớ đọc với bộ nhớ thuật toán

Nếu sử dụng `List<Order> orders` chứa sẵn N phần tử, heap thêm `O(K)` bộ nhớ nhưng **List nguồn vẫn dùng `O(N)`**. Để toàn bộ luồng thật sự không giữ N bản ghi cùng lúc, phải đọc từ file, cursor hay stream theo từng phần tử và cập nhật heap ngay khi có bản ghi.

## 5. Tại sao dùng min-heap để lấy top K lớn nhất?

Đối với top K **điểm cao nhất**, ta cần nhận biết thật nhanh **ứng viên kém nhất trong top K hiện tại**. Khi có bản ghi mới:

- Nếu heap có ít hơn K phần tử: thêm ngay.
- Nếu heap đủ K và bản ghi mới **không tốt hơn** phần tử kém nhất: bỏ bản ghi mới.
- Nếu bản ghi mới **tốt hơn** phần tử kém nhất: loại phần tử kém nhất rồi thêm bản ghi mới.

`PriorityQueue` của Java là heap ưu tiên và `peek()` trả phần tử **nhỏ nhất theo comparator của hàng đợi**. Do đó ta định nghĩa comparator của heap sao cho **ứng viên kém nhất** đứng đầu.

```mermaid
flowchart TD
    A["Nhận một ứng viên đã chuẩn hóa"] --> B{"K = 0?"}
    B -->|Có| Z["Kết quả rỗng"]
    B -->|Không| C{"Heap có dưới K phần tử?"}
    C -->|Có| D["offer(ứng viên)"]
    C -->|Không| E{"Ứng viên tốt hơn peek()?"}
    E -->|Không| F["Bỏ ứng viên"]
    E -->|Có| G["poll() ứng viên kém nhất"]
    G --> H["offer(ứng viên mới)"]
    D --> I["Đọc ứng viên tiếp theo"]
    F --> I
    H --> I
    I -->|Hết nguồn| J["Sắp xếp tối đa K phần tử để trả kết quả"]
```

Bất biến cốt lõi sau khi đã đọc `i` bản ghi: **heap chứa `min(K, i)` phần tử tốt nhất trong `i` bản ghi đó**, theo comparator đã thống nhất. Nếu heap chưa đủ K, thêm phần tử mới. Nếu đã đủ K, thay phần tử kém nhất chỉ khi ứng viên mới tốt hơn. Bằng quy nạp, bất biến đúng sau mọi lần đọc và sau cùng heap giữ top K chính xác.

Phép `peek()` là `O(1)`; `offer()` và `poll()` là `O(log K)`. Khi K = 1, thuật toán về thực chất chỉ giữ một giá trị tốt nhất, nên có thể chạy tuyến tính theo N.

## 6. Ví dụ Java 17 đầy đủ: chọn top K theo điểm và mã định danh

Chương trình dưới đây định nghĩa **thứ tự tốt nhất trước**:

1. Điểm `score` **giảm dần**.
2. Nếu bằng điểm, `orderId` **tăng dần**.

Nhờ hai tiêu chí, mỗi bản ghi có ID duy nhất có vị trí xác định, bất kể thứ tự đọc nguồn. Để heap giữ phần tử kém nhất ở `peek()`, ta đảo ngược comparator xếp hạng.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.PriorityQueue;

public class TopKHeapExample {
    record Candidate(String orderId, long score) {}

    // Số âm nghĩa là a đứng TRƯỚC b trong bảng xếp hạng.
    private static final Comparator<Candidate> BEST_FIRST =
        Comparator.comparingLong(Candidate::score)
            .reversed()
            .thenComparing(Candidate::orderId);

    static List<Candidate> topK(Iterable<Candidate> source, int k) {
        Objects.requireNonNull(source, "source");
        if (k < 0) {
            throw new IllegalArgumentException("k phải >= 0");
        }
        if (k == 0) {
            return List.of();
        }

        // peek() là ứng viên KÉM NHẤT trong top K hiện tại.
        PriorityQueue<Candidate> worstFirst =
            new PriorityQueue<>(BEST_FIRST.reversed());

        for (Candidate candidate : source) {
            Objects.requireNonNull(candidate, "candidate");
            Objects.requireNonNull(candidate.orderId(), "orderId");

            if (worstFirst.size() < k) {
                worstFirst.offer(candidate);
            } else if (BEST_FIRST.compare(
                    candidate, worstFirst.peek()) < 0) {
                worstFirst.poll();
                worstFirst.offer(candidate);
            }
        }

        // Heap không tự xuất ra danh sách có thứ tự bảng xếp hạng.
        List<Candidate> result = new ArrayList<>(worstFirst);
        result.sort(BEST_FIRST);
        return List.copyOf(result);
    }

    public static void main(String[] args) {
        List<Candidate> source = List.of(
            new Candidate("o-01", 91),
            new Candidate("o-02", 98),
            new Candidate("o-03", 86),
            new Candidate("o-04", 98),
            new Candidate("o-05", 90),
            new Candidate("o-06", 72)
        );

        List<Candidate> result = topK(source, 3);
        result.forEach(c ->
            System.out.println(c.orderId() + ": " + c.score()));

        // Full sort làm mốc kiểm chứng trên một tập dữ liệu nhỏ.
        List<Candidate> reference = source.stream()
            .sorted(BEST_FIRST)
            .limit(3)
            .toList();
        if (!result.equals(reference)) {
            throw new AssertionError("TOP_K_MISMATCH");
        }
        System.out.println("Matches full sort: " + result.equals(reference));
    }
}
```

Đầu ra kỳ vọng:

```text
o-02: 98
o-04: 98
o-01: 91
Matches full sort: true
```

### Vì sao comparator phải thống nhất?

Nếu heap chỉ so sánh `score` và bỏ qua `orderId`, hai đơn cùng điểm có thể được giữ hoặc loại tùy thứ tự dữ liệu đến. Khi dữ liệu chạy phân tán hoặc replay, thứ tự đến có thể khác. Comparator tốt nhất trước tạo kết quả ổn định khi các ID duy nhất, và comparator của heap là **`BEST_FIRST.reversed()`** để `peek()` chính là phần tử kém nhất.

Không nên so số nguyên bằng phép trừ `(int)(b.score() - a.score())` vì có thể tràn số, đặc biệt khi giá trị là `long`. Dùng `Comparator.comparingLong` hoặc `Long.compare`. Với tiền tệ dạng `BigDecimal`, hãy so bằng `BigDecimal.compareTo` và thêm khóa phụ; xác định cùng đơn vị tiền, precision và chính sách làm tròn trước khi xếp.

### Ý nghĩa của các trường hợp biên

- `k < 0`: từ chối yêu cầu không hợp lệ.
- `k = 0`: trả danh sách rỗng.
- `0 < N < k`: trả toàn bộ N phần tử đã sắp; không bịa thêm bản ghi.
- `k = 1`: giữ một ứng viên tốt nhất, bộ nhớ gần hằng số.
- `k > N`: heap sẽ có N phần tử, bộ nhớ thực tế `O(min(K,N))`.
- `k` rất lớn: ví dụ dùng `new PriorityQueue<>()` không yêu cầu cấp phát trước một mảng kích thước `k`; dù vậy, nếu K lớn, bộ nhớ vẫn tăng theo số phần tử được giữ.
- Hai bản ghi có cùng `orderId`: **hợp đồng ví dụ giả định ID duy nhất**; nếu không, cần dedup/version hóa hoặc thêm một trường định danh bất biến để tạo thứ tự toàn phần.

## 7. Kích thước bộ nhớ khi đọc tuần tự và dùng Stream API

Hàm `topK(Iterable<Candidate>, k)` ở trên xử lý từng phần tử của `Iterable`; không nhất thiết phải có sẵn `List`. Nếu nguồn là một file lớn, có thể đọc từng dòng, parse thành `Candidate` và cập nhật heap mà không tích lũy toàn bộ dữ liệu. Với Java Stream, `Files.lines` cũng đọc dần nhưng phải đóng bằng `try-with-resources`:

```java
// Phác thảo tích hợp; parseCandidate phải thực thi hợp đồng nguồn.
try (var lines = Files.lines(path, StandardCharsets.UTF_8)) {
    List<Candidate> result = TopKHeapExample.topK(
        () -> lines.map(MyParser::parseCandidate).iterator(),
        k
    );
}
```

Đoạn trên minh họa chuyển `Stream` thành `Iterable` trong một lần duyệt; `path`, `k` và `MyParser.parseCandidate` là các thành phần do ứng dụng cung cấp. Trong thực tế, ưu tiên tổ chức riêng lớp đọc nguồn/parse để quản lý ngoại lệ, đóng tài nguyên và số dòng lỗi. Chỉ dùng `Iterable` **một lần** đối với một luồng đọc hữu hạn; không tái sử dụng `Stream` đã tiêu thụ.

Nếu muốn code ít lớp hơn, có thể duyệt `BufferedReader.readLine()` trong vòng lặp và thực hiện trực tiếp ba bước `peek/poll/offer`. Điều quan trọng là **không gọi `collect(toList())` trên toàn bộ nguồn trước khi đưa vào heap** nếu mục tiêu là giới hạn bộ nhớ.

`Stream.sorted` là một *stateful intermediate operation*, vì phải biết các phần tử cần sắp. `Stream.limit` đặt **sau** `sorted` không bảo đảm giới hạn lượng dữ liệu đang được giữ. Với Java Stream song song, việc dùng một `PriorityQueue` mutable chung trong `forEach` sẽ không an toàn; ví dụ heap ở mục trước giả định **duyệt tuần tự**.

**Bộ nhớ của pipeline vẫn có thể tăng ở công đoạn khác.** Nếu trước top K có `groupingBy(customerId)`, bản đồ tổng hợp có thể giữ hàng triệu nhóm. Heap chỉ giới hạn kích thước **bộ chọn**, không tự xử lý mọi trạng thái của pipeline.

## 8. Top K so với lọc, chuẩn hóa và biến đổi

Một top K chỉ chính xác khi **được tính trên đúng tập ứng viên và đúng giá trị xếp hạng**. Thứ tự stage quan trọng:

```mermaid
flowchart LR
    A[(Source)] --> B["Parse / Validate"]
    B --> C["Chuẩn hóa & loại trùng theo hợp đồng"]
    C --> D["Lọc tập ứng viên"]
    D --> E["Tính điểm / enrich nếu cần"]
    E --> F["Top K"]
    F --> G[(Sink kết quả)]
    B -->|Sai| X[(Sink lỗi)]
```

### Phải lọc trước top K nếu định nghĩa là “top K trong tập hợp lệ”

Xét dữ liệu có hai đơn:

| Đơn | Trạng thái | Điểm |
|---|---|---:|
| `o-01` | CANCELLED | 100 |
| `o-02` | PAID | 90 |

Nếu yêu cầu **top 1 đơn PAID**, thì `filter(PAID) → topK(1)` cho `o-02`. Trái lại, `topK(1) → filter(PAID)` cho danh sách rỗng. Đây là hai bài toán khác nhau.

Lưu ý tách biệt **validation** và **filter nghiệp vụ**: một đơn `CANCELLED` có dữ liệu sai định dạng vẫn có thể cần được ghi nhận vào sink lỗi theo hợp đồng. Tối ưu lọc sớm phải bảo toàn các nhánh lỗi/audit đã được yêu cầu.

### Phải tính xong điểm trước khi top K theo điểm đó

Nếu điểm `finalScore` phụ thuộc vào `baseScore`, số lần mua hoặc cấp khách hàng nhận sau join, top K theo `baseScore` **không tương đương** top K theo `finalScore`. Chỉ được chọn sớm theo điểm nguồn nếu có chứng minh rằng phép biến đổi **giữ nguyên thứ tự xếp hạng** (order preserving) và ràng buộc tie-break vẫn được giữ.

Ví dụ, nhân tất cả điểm không âm với cùng một hằng số dương giữ thứ tự; cộng một phần thưởng khác nhau theo khách hàng thì không. Nếu chuyển từ `double` sang `BigDecimal` hoặc làm tròn ở các mốc khác nhau, hai điểm trước đây khác nhau có thể trở thành bằng nhau, nên cần xét cả điều kiện đồng hạng.

### Khi cần top K đơn duy nhất

Nếu nguồn có nhiều phiên bản của cùng `orderId`, không thể chỉ giữ K event có điểm cao nhất rồi lọc trùng ở cuối: một đơn có thể chiếm nhiều vị trí trong heap và làm mất các đơn khác. Quy tắc đúng có thể là:

```text
Source → chọn bản ghi hiệu lực mới nhất theo orderId → top K đơn duy nhất
```

Để giữ **phiên bản mới nhất**, cần version hoặc timestamp có thứ tự và chính sách dữ liệu trễ. Với nguồn rất lớn, bước dedup có thể phải dùng state store/disk thay vì giữ tất cả ID trong RAM.

## 9. Top K sau groupBy/aggregate: chọn sau khi biết tổng

Giả sử yêu cầu “10 khách hàng có **tổng doanh thu** cao nhất trong tháng”. Nếu lọc top 10 giao dịch lớn nhất trước khi nhóm theo khách hàng, rất có thể bỏ qua nhiều giao dịch nhỏ nhưng cộng lại tạo tổng cao nhất.

Ví dụ:

| Khách hàng | Các giao dịch | Tổng |
|---|---|---:|
| A | 60, 60 | 120 |
| B | 100 | 100 |

Top 1 **giao dịch** là giao dịch 100 của B; top 1 **khách hàng theo tổng** lại là A với 120.

Pipeline đúng:

```text
Source → validate → filter PAID → groupBy(customerId)
       → sum(amount) → topK(customerTotal, K) → sink
```

Trong Java, bản đơn giản có thể tổng hợp trước bằng `Map` rồi đưa các entry vào top K:

```java
record CustomerTotal(String customerId, BigDecimal amount) {}

Comparator<CustomerTotal> bestFirst =
    Comparator.comparing(CustomerTotal::amount)
        .reversed()
        .thenComparing(CustomerTotal::customerId);

Map<String, BigDecimal> totals = paidOrders.stream()
    .collect(Collectors.groupingBy(
        Order::customerId,
        Collectors.reducing(
            BigDecimal.ZERO, Order::amount, BigDecimal::add
        )
    ));

// Từ totals.entrySet() có thể dùng một heap kích thước K
// với comparator bestFirst để chọn K nhóm có tổng cao nhất.
```

Đoạn minh họa giả định `Order` có `customerId()` và `amount()`, sử dụng `import java.math.BigDecimal;`, `import java.util.Map;`, `import java.util.Comparator;` và `import java.util.stream.Collectors;`. Bộ nhớ của `totals` phụ thuộc số khách hàng phân biệt, cho dù heap kết quả chỉ cần K phần tử. Nếu số nhóm rất lớn, có thể cần partial aggregation, spill-to-disk hoặc engine phân tán.

Khi top K tính theo từng **nhóm** (ví dụ top 3 sản phẩm của mỗi vùng), mỗi nhóm cần bộ chọn riêng. Bộ nhớ tối đa cho các heap có thể xấp xỉ `O(G × K)` với G nhóm, chưa kể bản đồ khóa/trạng thái. Nếu G lớn hoặc cửa sổ nhiều, giới hạn state, TTL và chiến lược lưu trữ trở nên quan trọng.

## 10. Đồng hạng: “đúng K” và “top K with ties” khác nhau

Với điểm `[100, 90, 90, 80]` và `K = 2`:

- **Đúng K:** trả 2 bản ghi; cần tie-break để quyết định một trong hai bản ghi có điểm 90.
- **Giữ mọi đồng hạng tại điểm thứ K:** trả 3 bản ghi gồm 100 và cả hai bản ghi 90.

Heap giữ tối đa K phần tử là giải pháp trực tiếp cho yêu cầu đầu tiên. Nếu cần `with ties`, phải biết **ngưỡng điểm ở vị trí K** rồi chọn toàn bộ bản ghi có điểm bằng hoặc tốt hơn ngưỡng đó; có thể cần lần quét thứ hai, hoặc thêm bộ nhớ/trạng thái để giữ các phần tử đồng hạng.

Với nguồn stream không thể đọc lại, số bản ghi đồng hạng có thể rất lớn, thậm chí gần N. Khi đó yêu cầu “giữ tất cả đồng hạng” không còn có bảo đảm bộ nhớ `O(K)`. Phải chốt định nghĩa với bên tiêu thụ trước khi chọn cách triển khai.

Nếu dữ liệu sử dụng `double`, cần định nghĩa thứ tự cho `NaN`, `Infinity`, `-0.0` và giá trị thiếu. Các giá trị này có thể khiến thứ tự gây bất ngờ. Với các điểm/tiền không chấp nhận đặc biệt, nên từ chối hoặc chuẩn hóa trước top K; với tiền, `BigDecimal` cùng tiền tệ là lựa chọn thường phù hợp hơn.

## 11. Top K trên dữ liệu phân tán: local top K và global top K

Nếu N bản ghi nằm ở nhiều partition, một chiến lược có thể là:

1. Mỗi worker chọn **local top K** theo **cùng một thứ tự toàn phần**.
2. Chuyển tối đa K ứng viên từ mỗi worker tới bước hợp nhất.
3. Từ hợp của các ứng viên local, chọn **global top K** theo cùng comparator.

```mermaid
flowchart LR
    P1[(Partition 1)] --> L1["Local top K"]
    P2[(Partition 2)] --> L2["Local top K"]
    P3[(Partition 3)] --> L3["Local top K"]
    L1 --> M["Merge candidates"]
    L2 --> M
    L3 --> M
    M --> G["Global top K"]
    G --> S[(Sink)]
```

**Vì sao đúng trong trường hợp này?** Nếu một bản ghi X nằm ngoài top K của partition chứa nó, tại chính partition ấy đã có ít nhất K bản ghi đứng trước X theo thứ tự toàn phần. Vì vậy X không thể lọt top K của toàn bộ nguồn. Chỉ các ứng viên local top K mới cần được xem ở bước toàn cục.

Chứng minh này giả định mỗi phần tử được xếp hạng **độc lập và đã có điểm cuối cùng**, không có yêu cầu dedup toàn cục, không có cập nhật hay phép tổng hợp cần ghép nhiều partition trước khi xếp hạng. Với top K **khách hàng theo tổng doanh thu**, phải tính/ghép tổng doanh thu cho mỗi khách hàng trên tất cả partition trước khi chọn global top K; local top K các giao dịch hoặc local top K theo tổng chưa hợp nhất không nhất thiết đủ.

Tie-break nhất quán đặc biệt quan trọng: nếu các worker tự chọn theo “phần tử đến trước”, kết quả có thể khác nhau theo thứ tự phân vùng và retry. Chọn khóa thứ cấp bất biến giúp kết quả tái lập được.

Về bộ nhớ, mỗi worker chỉ cần `O(K)` cho heap chọn top K trên tập đã xử lý của mình. Bước hợp nhất có thể duy trì thêm một heap kích thước K, thay vì nhất thiết lưu `P × K` ứng viên cùng lúc, nếu đọc các ứng viên tuần tự. Tuy nhiên, đọc/serialize dữ liệu và shuffle vẫn có chi phí.

## 12. Streaming: cửa sổ thời gian, cập nhật và rút lại kết quả

Với một **stream liên tục không có điểm kết thúc**, câu hỏi “top 10 của mọi sự kiện từ trước đến nay” khác với “top 10 trong 5 phút gần nhất”:

| Dạng yêu cầu | Cần lưu trạng thái gì? | Lưu ý |
|---|---|---|
| Top K trên toàn bộ các event đã thấy, event bất biến | Heap K ứng viên | Có thể cập nhật khi event tốt hơn tới, nhưng kết quả thay đổi theo thời gian |
| Top K trong **tumbling window** 5 phút | Heap/ứng viên theo từng cửa sổ | Watermark, event time và late data quyết định lúc chốt cửa sổ |
| Top K trong **sliding window** 5 phút gần nhất | Cần biết cả ứng viên có thể quay lại top khi bản ghi cũ hết hạn | Heap chỉ giữ K ứng viên thường không đủ khi phần tử hết hiệu lực |
| Top K theo điểm có thể **cập nhật/xóa** | Duy trì phiên bản hiệu lực và các ứng viên thay thế | Cần retraction, keyed state hoặc cấu trúc chỉ mục hỗ trợ cập nhật |
| Top K theo tổng nhóm trong một window | State tổng theo khóa và bộ chọn top K cập nhật | Không thể chỉ tính top K từ từng event |

### Tại sao heap K chưa đủ cho sliding window có hết hạn?

Giả sử top 1 của 5 phút gần nhất đang là A điểm 100; trước đó còn B điểm 90, nhưng B đã bị loại khỏi heap K = 1. Khi A hết hạn, **B phải trở thành top 1** nếu B vẫn nằm trong cửa sổ. Heap chỉ giữ A không biết B nữa. Phải lưu hoặc có cách truy xuất những ứng viên đủ điều kiện còn hiệu lực, đồng thời quản lý thời gian hết hạn.

### Event time và late events

Nếu cửa sổ dựa trên `eventTime`, dữ liệu có thể đến **trễ** hoặc **sai thứ tự**. Cần quy định timezone của cửa sổ ngày/giờ, watermark, mức trễ chấp nhận và liệu sink có cho phép **cập nhật kết quả top K đã phát** hay không. Khi một giao dịch đến trễ nhưng vẫn trong thời hạn chấp nhận, bảng xếp hạng của cửa sổ trước có thể thay đổi.

Đối với sink chỉ hỗ trợ append, việc phát lại toàn bộ top K theo mỗi event có thể tạo nhiều hàng trùng. Nên định nghĩa output là snapshot theo `windowId + rank`, upsert theo `windowId + entityId`, hay changelog có retraction; mỗi phương án có ngữ nghĩa và khóa ghi riêng. Exactly-once từ nguồn đến sink cần checkpoint/transaction hoặc idempotency phù hợp, không tự có nhờ heap.

### Backpressure và giới hạn trạng thái

Top K thường giảm lượng dữ liệu gửi **sau** bộ chọn, nhưng bộ chọn vẫn phải đọc và so sánh mọi ứng viên. Nếu nguồn tăng tốc nhanh hơn khả năng parse/filter hoặc nếu một stage trước top K bị nghẽn, hàng đợi có thể tăng. Thiết kế queue/batch có giới hạn và giám sát `input_rate`, `processing_latency`, `queue_depth`, `state_size`, `watermark_lag`, `late_event_count`.

## 13. Chọn giải pháp trong các tình huống thực tế

| Tình huống | Phương án khởi đầu | Lý do |
|---|---|---|
| 100 phần tử, cần hiển thị toàn bộ theo thứ tự | Full sort | Đơn giản; chi phí nhỏ |
| 10 triệu phần tử, chỉ cần top 50, đọc tuần tự | Heap K | Bộ nhớ bộ chọn theo K, mỗi bản ghi xét một lần |
| Mảng trong RAM, chỉ cần phân biệt K phần tử lớn nhất, chưa cần thứ tự | Quickselect/partition | Trung bình tuyến tính, nhưng chỉnh sửa mảng và có rủi ro pivot |
| SQL có index phù hợp với `ORDER BY score DESC LIMIT 50` | Để optimizer lựa chọn và xem `EXPLAIN` | Có thể tận dụng index/top-N sort mà ứng dụng không cần tự sort |
| Top 10 khách hàng theo tổng doanh thu | Aggregate theo khách trước rồi top K | Phải biết tổng của mỗi khách |
| Top 5 đơn theo từng vùng | Heap riêng theo vùng | Tách state theo group; xét số nhóm và giới hạn memory |
| Top 10 sự kiện trong sliding window | Cấu trúc state hỗ trợ hết hạn/cập nhật | Heap K đơn giản không đủ khi winner hết hạn |
| Top K từ nhiều partition độc lập, điểm đã hoàn chỉnh | Local top K → global top K | Giảm ứng viên truyền qua mạng |

Trong hệ dữ liệu có thể spill ra đĩa, phép sort ngoài bộ nhớ vẫn có thể đúng và vận hành ổn định với N lớn; quyết định giữa sort và heap cần xét cả chi phí I/O, độ phức tạp triển khai và yêu cầu thứ tự/tái xử lý.

## 14. Kiểm chứng kết quả và đo hiệu năng

Trước khi triển khai tối ưu trên nguồn lớn, dùng **full sort trên dữ liệu nhỏ** làm oracle để so sánh thuật toán heap. Với comparator đã xác định, kiểm tra danh sách bằng nhau theo thứ tự và số phần tử:

```java
static List<Candidate> referenceTopK(
        List<Candidate> source, int k,
        Comparator<Candidate> bestFirst) {
    if (k < 0) {
        throw new IllegalArgumentException("k phải >= 0");
    }
    return source.stream().sorted(bestFirst).limit(k).toList();
}
```

Tạo dữ liệu có điểm bằng nhau, ID khác nhau và thay đổi thứ tự đọc; kết quả top K vẫn phải giống nhau nếu ID duy nhất và comparator là một thứ tự toàn phần. Một ma trận kiểm chứng:

| Ca thử | Điều phải chứng minh |
|---|---|
| N = 0, K = 0 hoặc K > 0 | Kết quả rỗng, không lỗi |
| K = 0, N bất kỳ | Kết quả rỗng |
| K = 1 | Chọn đúng giá trị tốt nhất và tie-break |
| K = N và K > N | Trả đúng tất cả bản ghi, theo thứ tự |
| K nhỏ với N lớn | Heap không giữ hơn K phần tử |
| Nhiều bản ghi bằng điểm | Chọn theo khóa phụ, không phụ thuộc thứ tự đọc |
| Bản ghi thiếu khóa phụ / điểm sai định dạng | Theo hợp đồng: reject/quarantine trước top K |
| ID trùng hoặc event cập nhật | Dedup/version chính xác trước top K nếu chọn theo thực thể |
| Filter trước/sau top K | Xác nhận chỉ kế hoạch theo đúng tập ứng viên được phép |
| Top K theo tổng nhóm | Tính aggregate trước, so với full sort trên kết quả nhóm |
| Partition khác nhau | Global top K khớp full sort khi các giả định local/global đúng |
| Stream đến trễ hoặc cửa sổ hết hạn | Kết quả cập nhật và state theo chính sách thời gian |

**Không chỉ so tổng điểm của K phần tử.** Hai danh sách khác nhau có thể cùng tổng nhưng chứa sai bản ghi. So cả ID, điểm, số hàng, thứ tự và các thông tin phụ thuộc hợp đồng. Nếu đầu ra phải bảo toàn các sink lỗi/audit, hãy kiểm tra những đầu ra đó riêng.

Đo hiệu năng trên cùng dữ liệu và cùng comparator với ít nhất:

- `N`, `K`, tỷ lệ `K/N` và thời gian từ lúc bắt đầu đến khi có kết quả hoàn chỉnh.
- Số phép so sánh, thời gian CPU, peak heap, GC, số byte đọc và mức tiêu thụ state.
- Số bản ghi qua validate/filter/aggregate/top K và số bản ghi được gửi sink.
- Với phân tán: dữ liệu shuffle, độ lệch partition và thời gian hợp nhất.
- Với streaming: tần suất cập nhật bảng xếp hạng, trạng thái theo window, độ trễ event-time và số kết quả bị rút lại.

Đo ở các mức `K = 1`, `K = 10`, `K = 100` và `K` gần `N` để thấy thời điểm heap mất lợi thế trước full sort. Không kết luận chỉ từ ví dụ dữ liệu vài phần tử hoặc chỉ dựa vào phân tích độ phức tạp.

## 15. Quy trình thiết kế top K trong pipeline

1. **Xác định đối tượng cần xếp:** event, đơn hàng duy nhất, khách hàng đã tổng hợp hay nhóm theo ngày/vùng.
2. **Chốt thứ tự đầy đủ:** tiêu chí chính, chiều tăng/giảm, tie-break, xử lý thiếu dữ liệu, đơn vị đo và chính sách đồng hạng.
3. **Đặt đúng vị trí:** parse/normalize → validate → lọc tập ứng viên → dedup/join/aggregate khi cần → top K → sink; chỉ đảo stage sau khi đã chứng minh tương đương.
4. **Chọn thuật toán:** sort cho tập nhỏ/kết quả đầy đủ, heap khi K nhỏ và có thể duyệt tuần tự, partition/quickselect khi có mảng sửa được và chỉ cần K ứng viên.
5. **Xác định trạng thái:** có nhiều nhóm/window không, có update/delete/late data không, có cần đọc lại ứng viên đã bỏ không.
6. **Thiết kế output:** K bản ghi có thứ tự, snapshot/changelog, khóa upsert, checkpoint và quy tắc replay/idempotency.
7. **Kiểm chứng với oracle:** full sort trên dữ liệu nhỏ, các ca biên K, tie, duplicate, phân vùng, lỗi và sự kiện đến muộn.
8. **Đo hiệu năng:** peak heap, CPU, shuffle, độ trễ, thông lượng và sức chịu tải sink trước khi triển khai rộng.

Đầu ra của bước thiết kế nên có sơ đồ luồng, hợp đồng comparator, quy tắc đồng hạng, lựa chọn thuật toán, ranh giới trạng thái và bộ test đối chứng.

## 16. Bài tập vận dụng

**Bài 1 — Phân tích K và comparator.** Cho dữ liệu `[(A, 80), (B, 95), (C, 95), (D, 90)]`, chọn K = 2 theo điểm giảm dần rồi mã tăng dần. Hãy mô phỏng nội dung heap sau từng phần tử, xác định phần tử `peek()` và đối chiếu với full sort. Điều gì xảy ra nếu chỉ so điểm mà không có tie-break?

**Bài 2 — So sánh ba thuật toán.** N = 5.000.000 và K = 100; ước lượng mức tăng bộ nhớ dành cho dữ liệu chọn của full sort, heap K và quickselect trên mảng. Đưa ra các giả định về nơi chứa nguồn, rồi giải thích khi nào so sánh chỉ bằng `O(N log K)` có thể gây hiểu sai hiệu năng thực tế.

**Bài 3 — Top K theo doanh thu khách hàng.** Khách A có 100 giao dịch 10.000 VND; khách B có 1 giao dịch 500.000 VND. Hãy chỉ ra vì sao chọn top 1 giao dịch trước aggregate sai với yêu cầu top 1 khách hàng theo tổng doanh thu, rồi thiết kế pipeline đúng bằng Java Collections và Stream API.

**Bài 4 — Top K có cập nhật.** Một nguồn sự kiện gửi các phiên bản trạng thái và số tiền cho cùng đơn hàng. Hãy mô tả cách dedup theo `orderId` và phiên bản, chọn top 10 đơn đang `PAID`, đồng thời xử lý event trễ và trường hợp một đơn rời top 10 sau hoàn tiền. Heap K đơn giản cần bổ sung những gì?

**Bài 5 — Top K phân tán.** Có ba partition độc lập, mỗi partition có 1 triệu đơn hàng với điểm xếp hạng đã biết. Hãy chứng minh local top 20 rồi global top 20 là đủ nếu chỉ xếp hạng các đơn độc lập theo comparator toàn phần. Nêu phản ví dụ khi đối tượng xếp hạng chuyển thành **khách hàng theo tổng doanh thu** trên nhiều partition.

**Bài 6 — Đo và kiểm chứng Java.** Mở rộng `TopKHeapExample` để sinh dữ liệu cố định có nhiều điểm trùng, thử nhiều giá trị K từ 0 đến N+1, đảo thứ tự nguồn và so mọi kết quả với `sorted(BEST_FIRST).limit(k)`. Ghi thời gian và peak heap ở các kích thước N/K khác nhau; giải thích tại sao bài đo phải thực hiện cùng dữ liệu và điều kiện hệ thống.

### Ghi nhớ

**Khi chỉ cần K phần tử tốt nhất và K nhỏ so với N, heap kích thước K thường giúp tránh sắp xếp toàn bộ** với thời gian khoảng `O(N log K)` và bộ nhớ bộ chọn `O(K)`. Tính đúng phụ thuộc vào thứ tự xếp hạng có tiêu chí phụ, tập ứng viên hợp lệ và vị trí của top K trong pipeline. Phải tính xong điểm và tổng hợp theo đúng đối tượng trước khi chọn; với streaming hoặc dữ liệu cập nhật, cần thêm quản lý cửa sổ, hết hạn, state và khôi phục.
