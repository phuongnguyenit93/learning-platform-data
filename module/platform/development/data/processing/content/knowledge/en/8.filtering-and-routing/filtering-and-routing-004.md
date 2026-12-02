# Đẩy phép lọc sớm khi không làm thay đổi kết quả

> **Chương:** Lọc và định tuyến  
> **Module:** `DATA_PROCESSING` — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; phân biệt batch, streaming và xử lý phân tán, đồng thời quan tâm trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **đẩy phép lọc sớm** (*predicate pushdown / filter pushdown*) và lợi ích về khối lượng dữ liệu, CPU, I/O, bộ nhớ và thông lượng.
2. Phân biệt việc **lọc đúng** với việc **đặt phép lọc đúng vị trí**: cùng một điều kiện có thể làm thay đổi kết quả nếu chuyển qua các phép biến đổi có trạng thái hoặc phụ thuộc thứ tự.
3. Nêu điều kiện bảo toàn kết quả khi chuyển `filter` qua `map`, phép làm giàu, `join`, `groupBy`, `distinct`, `limit` và cửa sổ thời gian.
4. Cài đặt một tối ưu hợp lệ bằng Java Collections và Stream API, đối chiếu đầu ra trước và sau khi đổi thứ tự stage.
5. Phân biệt lọc nghiệp vụ, loại dữ liệu lỗi và định tuyến; giữ được hợp đồng đối soát, lỗi và hành vi sink.
6. Đánh giá việc đẩy điều kiện xuống SQL, file scan, message stream và môi trường xử lý phân tán mà vẫn tôn trọng ngữ nghĩa dữ liệu.

## 2. Vì sao muốn lọc càng sớm càng tốt?

Giả sử một pipeline nhận một triệu sự kiện đơn hàng. Chỉ 15% sự kiện có trạng thái `PAID`; mỗi bản ghi sau đó phải tra cứu thông tin khách hàng từ nguồn dữ liệu ngoài trước khi tính doanh thu đã thanh toán.

Nếu xử lý theo thứ tự:

```text
Đọc 1.000.000 → Làm giàu 1.000.000 → Lọc PAID 150.000 → Tổng hợp
```

thì phần lớn lời gọi làm giàu là không cần thiết cho kết quả doanh thu. Nếu trạng thái đã được chuẩn hóa và điều kiện không phụ thuộc thông tin làm giàu, có thể đổi thành:

```text
Đọc 1.000.000 → Lọc PAID 150.000 → Làm giàu 150.000 → Tổng hợp
```

Ta đã giảm số bản ghi đi qua công đoạn tốn kém, nhưng vẫn tính doanh thu từ chính các sự kiện `PAID` như trước.

```mermaid
flowchart TB
    subgraph Before["Trước khi tối ưu"]
      A[(Source)] --> B["Enrich tất cả"]
      B --> C["Filter PAID"]
      C --> D["Aggregate"]
      D --> E[(Sink)]
    end
    subgraph After["Sau khi đẩy filter lên sớm"]
      F[(Source)] --> G["Filter PAID"]
      G --> H["Enrich những bản ghi cần thiết"]
      H --> I["Aggregate"]
      I --> J[(Sink)]
    end
```

Kỹ thuật đặt phép lọc ở vị trí sớm hơn trong kế hoạch xử lý, **miễn là vẫn bảo toàn kết quả theo hợp đồng**, được gọi là *filter pushdown*. Khi điều kiện được thực thi trực tiếp bởi nơi lưu trữ hoặc bộ đọc nguồn, người ta thường gọi cụ thể là *predicate pushdown* vào source.

**Không có quy tắc “mọi filter đều phải chạy đầu tiên”.** Trước khi chuyển vị trí, phải xem điều kiện lọc phụ thuộc dữ liệu nào, các công đoạn bị đi qua tạo ra điều gì và người sử dụng có cần các bản ghi bị lọc để kiểm toán, báo lỗi hay cập nhật trạng thái không.

## 3. Định nghĩa “không thay đổi kết quả”

Với một pipeline `P` và phiên bản được tối ưu `P'`, ta cần xác định đầu ra quan sát được là gì. Một định nghĩa tối thiểu:

> Với cùng tập đầu vào, cùng hợp đồng dữ liệu và cùng ngữ cảnh thực thi, kết quả nghiệp vụ từ `P` và `P'` phải tương đương theo đúng quy tắc so sánh đã định.

Với kết quả là tập bản ghi, thường cần kiểm tra đầy đủ **giá trị, số lượng và khóa**. Nếu đầu ra có thứ tự thì thứ tự cũng là một phần của hợp đồng; nếu là bảng tổng theo khóa thì thứ tự các hàng có thể không quan trọng nhưng mỗi tổng phải bằng nhau.

Trong hệ thống thật, hợp đồng có thể còn yêu cầu **bản ghi lỗi/quarantine, số lượng ghi sink, dấu vết kiểm toán, thứ tự sự kiện và thời điểm phát ra kết quả**. Hai cách có thể tạo cùng tổng doanh thu cuối cùng nhưng khác số bản ghi lỗi; khi đó chưa thể nói toàn bộ hành vi nghiệp vụ tương đương nếu người vận hành cần xử lý mọi bản ghi lỗi nguồn.

Đặc biệt, phép đẩy lọc chỉ được coi là an toàn khi các thay đổi ngoài ý muốn sau đã được loại trừ hoặc được hợp đồng cho phép:

- **Tác dụng phụ:** một stage gửi email, ghi log kiểm toán, gọi API có hiệu ứng ghi hoặc thay đổi trạng thái ngoài.
- **Ngoại lệ:** một stage có thể thất bại với bản ghi sau đó sẽ bị lọc; đẩy filter lên trước sẽ làm biến mất lỗi ấy.
- **Không xác định:** dùng `now()`, số ngẫu nhiên, state biến đổi hoặc dữ liệu tham chiếu có thể thay đổi giữa các lần gọi.
- **Thứ tự:** `limit`, chọn bản ghi đầu tiên, sắp xếp hoặc loại trùng theo thứ tự có thể tạo kết quả khác.
- **Cửa sổ và trạng thái:** bản ghi bị lọc có thể đã ảnh hưởng watermark, bộ đếm, phép join, nhóm hoặc trạng thái của bản ghi khác.

Để dễ phân tích, các ví dụ đầu tiên giả định hàm biến đổi **thuần túy, xác định, không ném lỗi đối với miền đầu vào hợp lệ**; sau đó sẽ xem các phản ví dụ.

## 4. Luật cơ bản: filter và map có thể đổi chỗ khi nào?

Gọi `R` là nguồn bản ghi, `f` là hàm biến đổi một bản ghi thành một bản ghi và `p` là điều kiện lọc. Nếu `f` thuần túy, xác định và định nghĩa được với mọi bản ghi cần xử lý, thì:

\[
\operatorname{filter}_{p}(\operatorname{map}_{f}(R))
=\operatorname{map}_{f}\bigl(\operatorname{filter}_{p\circ f}(R)\bigr)
\]

Nghĩa là điều kiện áp dụng **sau** `map` có thể được viết lại thành `p(f(x))` để áp dụng **trước** `map`. Nhưng nếu chỉ chuyển nguyên điều kiện `p` sang dữ liệu đầu vào mà không xét `f`, rất dễ sai vì các trường hoặc ý nghĩa đã thay đổi.

### Trường hợp đơn giản: chỉ lọc theo thuộc tính được giữ nguyên

Nguồn có `order.status`, công đoạn `enrich(order)` chỉ bổ sung `customerTier` nhưng **giữ nguyên trạng thái**. Khi điều kiện chỉ là `status == PAID`, hai kế hoạch sau tương đương về danh sách kết quả:

```java
// Kế hoạch cũ: enrich rồi lọc.
var oldResult = orders.stream()
    .map(order -> enrich(order, customerTiers))
    .filter(row -> row.status() == Status.PAID)
    .toList();

// Kế hoạch mới: lọc ngay trên trường status gốc.
var newResult = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .map(order -> enrich(order, customerTiers))
    .toList();
```

Điều kiện đủ thường dễ nhận diện: `filter` chỉ phụ thuộc các trường còn nguyên sau phép biến đổi, phép biến đổi là **một-vào-một**, không làm thay đổi trạng thái, không có tác dụng phụ hoặc lỗi cần giữ lại cho các bản ghi bị lọc.

### Khi điều kiện phụ thuộc kết quả của map

Giả sử `map` chuẩn hóa `" paid "` thành `"PAID"`:

```java
String normalizeStatus(String value) {
    return value.strip().toUpperCase(Locale.ROOT);
}
```

Kế hoạch `map(normalizeStatus) → filter(status == "PAID")` **không** tương đương với việc chuyển nguyên `filter(rawStatus == "PAID")` lên trước. Chuỗi `" paid "` sẽ bị loại sai. Muốn đẩy lọc sớm phải **viết lại predicate** thành `normalizeStatus(rawStatus).equals("PAID")` hoặc giữ nguyên công đoạn chuẩn hóa rồi mới lọc.

Nếu `map` tạo một giá trị mới từ nhiều trường, như `total = unitPrice * quantity`, điều kiện `total > 100` cũng cần được diễn đạt chính xác trên các trường nguồn; không thể tự ý thay bằng `unitPrice > 100`.

### Nếu map có thể ném lỗi

Giả sử trước đây mọi dòng đều phải parse và báo lỗi:

```text
source → parse & validate → filter(PAID) → sink
```

Nếu chuyển filter dùng trực tiếp chuỗi trạng thái thô lên trước parse, bản ghi `PENDING` có số tiền sai có thể biến mất khỏi báo cáo lỗi. Tổng tiền `PAID` có thể vẫn đúng, nhưng hợp đồng kiểm soát chất lượng nguồn đã thay đổi. Thường nên **giữ validate ở trước**, hoặc tách rõ phép kiểm tra cấu trúc tối thiểu và các phép kiểm tra chỉ áp dụng cho bản ghi thuộc phạm vi nghiệp vụ.

## 5. Ví dụ Java 17 hoàn chỉnh: đẩy lọc trước công đoạn làm giàu

Ví dụ sau minh họa một trường hợp an toàn. `Order` đã được kiểm tra và chuẩn hóa khi vào công đoạn này, `status` là enum nên không phụ thuộc cách viết hoa/thường của nguồn. `enrich` là hàm xác định, một-vào-một, tra cứu từ một `Map` bất biến về mặt logic và luôn trả về kết quả. Kết quả cần giữ nguyên thứ tự theo nguồn.

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;

public class EarlyFilterExample {
    enum Status { PAID, PENDING, FAILED }

    record Order(
        String orderId,
        String customerId,
        Status status,
        BigDecimal amountVnd
    ) {}

    record EnrichedOrder(
        String orderId,
        String customerId,
        Status status,
        BigDecimal amountVnd,
        String tier
    ) {}

    static EnrichedOrder enrich(
            Order order, Map<String, String> customerTiers) {
        // Không ghi dữ liệu bên ngoài, không thay đổi order.status().
        return new EnrichedOrder(
            order.orderId(),
            order.customerId(),
            order.status(),
            order.amountVnd(),
            customerTiers.getOrDefault(order.customerId(), "UNKNOWN")
        );
    }

    static BigDecimal paidTotal(List<EnrichedOrder> rows) {
        return rows.stream()
            .map(EnrichedOrder::amountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order("o-01", "c-01", Status.PAID,
                new BigDecimal("120000")),
            new Order("o-02", "c-02", Status.PENDING,
                new BigDecimal("50000")),
            new Order("o-03", "c-01", Status.PAID,
                new BigDecimal("30000"))
        );
        Map<String, String> tiers = Map.of(
            "c-01", "GOLD", "c-02", "SILVER"
        );

        List<EnrichedOrder> before = orders.stream()
            .map(order -> enrich(order, tiers))
            .filter(row -> row.status() == Status.PAID)
            .toList();

        List<EnrichedOrder> after = orders.stream()
            .filter(order -> order.status() == Status.PAID)
            .map(order -> enrich(order, tiers))
            .toList();

        if (!before.equals(after)) {
            throw new AssertionError("PUSHDOWN_CHANGED_RESULT");
        }
        System.out.println("Equal results: " + before.equals(after));
        System.out.println("Accepted rows: " + after.size());
        System.out.println("Paid total VND: " + paidTotal(after));
    }
}
```

Đầu ra:

```text
Equal results: true
Accepted rows: 2
Paid total VND: 150000
```

Trong ví dụ, kế hoạch cũ gọi `enrich` ba lần và kế hoạch mới chỉ hai lần. Nếu `enrich` là phép tính đắt đỏ hoặc tra cứu dữ liệu ngoài, lợi ích có thể đáng kể. Tuy nhiên ví dụ **không** chứng minh rằng mọi phép enrich ngoài thực tế đều an toàn để di chuyển: một cuộc gọi HTTP có thể thất bại, không xác định theo thời gian hoặc gây tác dụng phụ, vì vậy phải xác minh hợp đồng riêng.

### Tách predicate được phép đẩy khỏi predicate cần để sau

Một điều kiện có thể gồm hai phần:

```text
status == PAID && customerTier == GOLD
```

Nếu `status` có ngay ở source còn `customerTier` chỉ xuất hiện sau enrich, có thể thực hiện:

```java
var goldPaid = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .map(order -> enrich(order, tiers))
    .filter(row -> row.tier().equals("GOLD"))
    .toList();
```

Khi dùng logic boolean thông thường và các hàm đều thuần túy, đây là cách đẩy **một phần điều kiện** lên trước. Không đẩy điều kiện `tier == GOLD` vào source khi source chưa có `tier` hoặc dữ liệu tier còn phụ thuộc thời điểm join.

## 6. Những phép biến đổi nào cho phép đẩy filter?

| Công đoạn cần đi qua | Có thể đẩy điều kiện khi nào? | Trường hợp phải thận trọng |
|---|---|---|
| `map` một-vào-một | Predicate chỉ dùng thuộc tính giữ nguyên hoặc được viết lại chính xác qua `map`; hàm thuần túy | Đổi kiểu, đổi đơn vị, làm tròn, chuẩn hóa trạng thái; exception và side effect |
| `flatMap` | Có một điều kiện trên bản ghi đầu vào **tương đương** với việc giữ/bỏ mọi đầu ra được sinh từ bản ghi đó | Predicate sau `flatMap` chọn từng phần tử đầu ra; một bản ghi có cả phần tử được giữ và bị loại |
| `filter` khác | Hai điều kiện thuần túy độc lập có thể đổi thứ tự để giảm chi phí | Điều kiện có exception, mutation, clock, random hoặc cần quan sát thứ tự |
| `sorted` | Lọc phần tử độc lập với vị trí; vẫn giữ cùng comparator và encounter order khi có ý nghĩa | Sắp xếp dựa trên rank phụ thuộc toàn bộ tập; `limit` hoặc top-N đi kèm |
| `distinct` theo toàn bộ giá trị | Predicate thuần túy dựa trên giá trị bản ghi, cùng phép so bằng | “Giữ event đầu tiên theo key”, dedup theo thời gian, hoặc cần số lần lặp |
| `inner join` | Predicate chỉ phụ thuộc trường của một phía và được đẩy đúng về phía đó | Join phụ thuộc trạng thái/tính đúng của bộ lọc, logic null, join có side effect |
| `left/right/full outer join` | Có luật riêng tùy phía bảo toàn hàng và vị trí `ON`/`WHERE` | Lọc phía không được bảo toàn có thể thay đổi hàng chứa `NULL` |
| `groupBy` và aggregate | Predicate chỉ phụ thuộc **khóa nhóm** giữ nguyên và không có phần tử ngoài nhóm ảnh hưởng | Lọc theo `SUM`, `COUNT`, `AVG`, `HAVING` hay chi tiết từng bản ghi |
| `limit`, `skip`, top-N | Chỉ khi có điều kiện bổ sung chứng minh không ảnh hưởng tập được chọn | Hầu hết việc lọc trước/sau giới hạn số hàng cho kết quả khác nhau |
| Window/stateful stage | Chỉ khi việc bỏ đầu vào không ảnh hưởng state, watermark hoặc phép tính của bản ghi được giữ | `COUNT`, `ROW_NUMBER`, rolling average, event-time window và late data |

Bảng nêu quy tắc thực dụng; không thay thế việc chứng minh tương đương theo hợp đồng cụ thể. Đặc biệt, “`distinct` được phép” là đối với phép khử phần tử trùng **theo toàn bộ giá trị**, không tự áp dụng cho dedup chọn một đại diện theo khóa nghiệp vụ.

## 7. Đẩy lọc qua join: inner join khác outer join

Với một phép **inner join**, nếu predicate `p(R)` chỉ phụ thuộc cột phía trái, một luật cơ bản là:

\[
\sigma_{p(R)}(R \bowtie S)
= (\sigma_{p(R)}R) \bowtie S
\]

Tương tự với điều kiện chỉ phụ thuộc phía phải, ta có thể đẩy lọc vào phía phải. Đây là một trong các tối ưu phổ biến vì làm giảm số hàng tham gia join và dữ liệu phải shuffle trong hệ phân tán.

Ví dụ:

```sql
-- Logic cũ: join rồi chỉ giữ đơn hàng PAID.
SELECT o.order_id, c.segment
FROM orders AS o
INNER JOIN customers AS c ON c.id = o.customer_id
WHERE o.status = 'PAID';

-- Đẩy điều kiện chỉ dùng cột orders vào tập orders trước khi join.
SELECT o.order_id, c.segment
FROM (
    SELECT order_id, customer_id
    FROM orders
    WHERE status = 'PAID'
) AS o
INNER JOIN customers AS c ON c.id = o.customer_id;
```

Hai câu lệnh tương đương về hàng kết quả khi cùng snapshot dữ liệu và cùng ngữ nghĩa điều kiện; optimizer SQL có thể đã tự thực hiện pushdown mà không cần viết subquery. Để biết kế hoạch chạy thực tế, xem `EXPLAIN`/query plan của database.

### Bẫy `LEFT JOIN`: `WHERE` và `ON` khác nhau

Giả sử `orders` có đơn `o-1` với `customer_id = c-404` không tìm thấy trong `customers`.

```sql
-- A: lọc ở WHERE; loại hàng không khớp vì region là NULL.
SELECT o.order_id, c.region
FROM orders AS o
LEFT JOIN customers AS c ON c.id = o.customer_id
WHERE c.region = 'HN';

-- B: lọc bảng customers trước/ở ON;
-- vẫn giữ o-1 với c.region = NULL.
SELECT o.order_id, c.region
FROM orders AS o
LEFT JOIN customers AS c
  ON c.id = o.customer_id AND c.region = 'HN';
```

Với đơn không có khách hàng khớp, **A không xuất `o-1`**, còn **B xuất `o-1` với `NULL`**. Vì vậy đưa `c.region = 'HN'` từ `WHERE` xuống phía phải của `LEFT JOIN` rồi bỏ điều kiện `WHERE` **thay đổi kết quả**.

Ngược lại, khi `p` chỉ phụ thuộc các cột của **bên trái được bảo toàn** và không có yếu tố khác ảnh hưởng, có thể lọc các đơn hàng đó trước `LEFT JOIN`. Đối với `RIGHT JOIN`, vai trò hai phía đảo lại; `FULL OUTER JOIN` cần phân tích riêng cả hai phía.

### `NULL` và phép so sánh

Trong SQL, `NULL` tham gia logic ba giá trị; `NULL = 'HN'` là `UNKNOWN`, và hàng không vượt qua `WHERE`. Trong Java, `row.region().equals("HN")` sẽ ném ngoại lệ nếu region là `null`; dùng `"HN".equals(row.region())` nếu muốn quy tắc giữ lại khi bằng chính xác. Không đồng nhất ngữ nghĩa null của Java và SQL mà không diễn đạt rõ.

## 8. Không đưa điều kiện aggregate xuống từng bản ghi tùy ý

Giả sử hai sự kiện cùng khách hàng:

| customerId | amount |
|---|---:|
| c-01 | 120 |
| c-01 | 90 |

Yêu cầu là **giữ khách hàng có tổng doanh thu ít nhất 200**. Nhóm trước rồi lọc theo tổng sẽ giữ `c-01` vì `120 + 90 = 210`.

```text
groupBy(customer) → sum(amount) → filter(total >= 200)
```

Nếu đưa điều kiện `amount >= 200` xuống trước `groupBy`, cả hai dòng đều bị loại, khách hàng `c-01` biến mất. Đó là **một điều kiện khác**, không phải bản tương đương của `total >= 200`.

Trong SQL, `WHERE` lọc hàng trước aggregate; `HAVING` lọc các nhóm sau aggregate:

```sql
-- Giữ khách hàng có tổng >= 200.
SELECT customer_id, SUM(amount) AS total
FROM payments
GROUP BY customer_id
HAVING SUM(amount) >= 200;

-- KHÔNG tương đương: chỉ cộng những giao dịch >= 200.
SELECT customer_id, SUM(amount) AS total
FROM payments
WHERE amount >= 200
GROUP BY customer_id;
```

**Ngoại lệ an toàn có quy tắc:** nếu sau `groupBy(customerId)` chỉ giữ nhóm có `customerId = 'c-01'`, ta có thể lọc theo chính khóa nhóm **trước** `groupBy`, vì các bản ghi khách hàng khác không tham gia tổng của `c-01`. Điều kiện phải thuộc **khóa nhóm giữ nguyên**; cần xét kỹ aggregate nào dùng dữ liệu ngoài nhóm hoặc có hiệu ứng khác.

Trong Java:

```java
// Lọc theo khóa nhóm trước khi tổng hợp.
Map<String, BigDecimal> totals = payments.stream()
    .filter(p -> p.customerId().equals("c-01"))
    .collect(Collectors.groupingBy(
        Payment::customerId,
        Collectors.reducing(
            BigDecimal.ZERO, Payment::amount, BigDecimal::add
        )
    ));
```

Đoạn mã đặt trong ngữ cảnh có `record Payment(String customerId, BigDecimal amount)`, cùng `import java.util.stream.Collectors;` và `import java.util.Map;`. Nó minh họa **chọn nhóm theo khóa**, không minh họa lọc theo tổng.

## 9. Limit, chọn phần tử đầu tiên và dedup theo khóa

### `limit` làm việc đẩy lọc không còn hiển nhiên

Với danh sách sự kiện theo thứ tự `[PENDING, PAID]`:

```java
List<Status> input = List.of(Status.PENDING, Status.PAID);

var a = input.stream()
    .limit(1)
    .filter(s -> s == Status.PAID)
    .toList(); // []

var b = input.stream()
    .filter(s -> s == Status.PAID)
    .limit(1)
    .toList(); // [PAID]
```

`limit(1)` lấy **một bản ghi đầu nguồn**, còn `filter(PAID).limit(1)` lấy **bản ghi PAID đầu tiên**. Ý nghĩa khác nhau. `skip`, tìm phần tử đầu tiên, top-N và một số phép phân trang cũng nhạy với thứ tự như vậy.

### `distinct` khác “giữ sự kiện đầu tiên theo key”

`Stream.distinct()` dùng khái niệm bằng nhau của **toàn bộ phần tử**. Nếu chỉ loại các bản ghi hoàn toàn giống nhau, lọc theo giá trị phần tử có thể chuyển trước/sau `distinct` với các giả định thuần túy. Nhưng nghiệp vụ thường yêu cầu “chỉ giữ event đầu tiên của mỗi `orderId`”:

```text
Nguồn theo thứ tự:
orderId=o-1, status=PENDING
orderId=o-1, status=PAID
```

Nếu **dedup theo `orderId` trước**, hệ thống giữ `PENDING` rồi `filter(PAID)` loại nó; không còn bản ghi nào. Nếu **filter(PAID) trước**, bản ghi `PENDING` bị bỏ và dedup giữ bản ghi `PAID`. Kết quả thay đổi hoàn toàn.

Trong streaming, “bản ghi đầu tiên” còn phụ thuộc ngữ nghĩa thứ tự theo partition, event time, thời điểm nhận và chính sách TTL. Khi có cập nhật trạng thái đơn hàng, giữ phiên bản mới nhất theo version/event-time lại là một bài toán khác. Không đẩy lọc qua dedup có trạng thái khi chưa xác định rõ **đại diện của khóa** được chọn thế nào.

## 10. Cửa sổ thời gian và state trong streaming

Với luồng sự kiện liên tục, lọc sớm có thể giúp giảm kích thước state, lưu lượng mạng, chi phí join hoặc tổng hợp; nhưng nó có thể làm thay đổi kết quả của phép tính phụ thuộc các sự kiện bị loại.

Ví dụ: cần cảnh báo khi **tỷ lệ sự kiện lỗi trong cửa sổ 5 phút** vượt 10%. Nếu lọc bỏ các sự kiện không lỗi trước công đoạn tính tỷ lệ, mẫu số sẽ sai. Tương tự, tính rolling average, rank theo cửa sổ hoặc `ROW_NUMBER()` rồi mới lọc khác việc lọc trước khi tạo window.

```mermaid
flowchart LR
    S[(Event stream)] --> V[Validate]
    V --> W["Window 5 phút: đếm tổng & lỗi"]
    W --> T["Tính errorRate"]
    T --> A{"errorRate > 10%?"}
    A -->|Có| O[(Sink cảnh báo)]
    A -->|Không| N[Không phát cảnh báo]
    V -->|Không hợp lệ| E[(Sink lỗi dữ liệu)]
```

Không được thay biểu đồ này bằng `filter(event.isError) → window → errorRate` nếu `window` không còn biết tổng số sự kiện.

### Khi nào đẩy lọc qua window được?

Nếu cửa sổ được tính **độc lập theo `customerId`** và ta chỉ quan tâm một nhóm khách hàng có khóa xác định từ nguồn, lọc toàn bộ các partition key không cần thiết **có thể** an toàn: các sự kiện của khách hàng bị loại không ảnh hưởng phép tổng hợp của khách hàng được giữ. Điều kiện tiên quyết là không có phép tính toàn cục, join xuyên khóa, ngưỡng phát hiện lệch hoặc watermark/phân phối trạng thái bị ảnh hưởng.

### Event time, watermark và late events

Trong hệ streaming, một số cơ chế tính **watermark** hoặc điều phối thời gian dựa trên luồng đầu vào đang xử lý. Nếu chuyển filter lên trước một công đoạn phát hiện tiến độ thời gian, các sự kiện bị bỏ có thể không còn đóng góp thông tin thời gian, khiến thời điểm đóng cửa sổ, số lượng sự kiện trễ hoặc thời gian phát kết quả thay đổi. Cơ chế cụ thể tùy engine.

Ngoài kết quả cuối, hãy kiểm chứng:

- Cửa sổ được gán theo **event time** hay processing time; timezone áp dụng khi xác định ngày.
- Chính sách nhận dữ liệu đến muộn và cách sửa kết quả của cửa sổ đã phát.
- TTL/checkpoint của state và hành vi khi replay sau lỗi.
- Việc lọc có bỏ event dùng để điều chỉnh, xóa hoặc rút lại kết quả đã tính không.

Trong streaming, chỉ dựa vào việc `p(event)` “đúng” là chưa đủ; phải xem tác động đến state và thời gian.

## 11. Đẩy filter xuống tận nguồn (source pushdown)

Khi đã chứng minh có thể lọc theo trường nguồn, bước tiếp theo là xem hệ thống lưu trữ có thể làm hộ hay không.

| Source | Cách đẩy điều kiện | Điều phải kiểm chứng |
|---|---|---|
| Database quan hệ | `WHERE` tại SQL, index/partition pruning | Collation, `NULL`, kiểu dữ liệu, snapshot, query plan |
| File Parquet/ORC | Predicate pushdown và row-group/column statistics | Thống kê, kiểu cột, partition layout, khả năng lọc thật của reader |
| Thư mục phân vùng theo ngày | Chỉ liệt kê/đọc partition cần thiết | Quy tắc timezone, partition trễ, metadata thiếu |
| API hỗ trợ query | Query param/remote filter | So sánh, phân trang, snapshot, điều kiện mà API thực thi |
| Message broker | Một số hệ thống có lọc phía server; thường phải lọc sau khi poll | Semantics nhận message/offset, thứ tự và checkpoint |

Ví dụ JDBC:

```java
String sql = """
    SELECT order_id, customer_id, amount_vnd
    FROM orders
    WHERE status = ?
    """;
try (var stmt = connection.prepareStatement(sql)) {
    stmt.setString(1, "PAID");
    try (var rs = stmt.executeQuery()) {
        while (rs.next()) {
            // Chỉ xử lý bản ghi trả về từ truy vấn.
        }
    }
}
```

Câu SQL giúp database **có cơ hội** giảm số hàng truyền qua mạng. Việc database thực sự quét ít dữ liệu hơn phụ thuộc index, partition và kế hoạch thực thi; xem `EXPLAIN`/execution plan thay vì khẳng định cứ có `WHERE` là nhanh.

### Điều kiện ở source phải cùng ý nghĩa với điều kiện của pipeline

Ví dụ trong Java pipeline cũ:

```java
rawStatus.strip().toUpperCase(Locale.ROOT).equals("PAID")
```

thì `WHERE status = 'PAID'` có thể **không** giữ `" paid "` hoặc `"Paid"`, phụ thuộc cách database lưu trữ và collation. Nếu có thể chuẩn hóa ở source bằng hàm SQL tương đương, phải kiểm tra xử lý Unicode, locale, `NULL` và ảnh hưởng index. Tốt hơn là lưu một cột trạng thái đã chuẩn hóa ngay từ đầu nếu hợp đồng hệ thống cho phép.

Đối với thời gian, điều kiện `occurred_at >= '2026-11-28'` cần xác định kiểu cột, timezone và khoảng đóng/mở chính xác. Lọc partition theo ngày **UTC** có thể bỏ sót sự kiện thuộc ngày **Việt Nam** nếu không mở rộng phạm vi đọc hợp lý.

## 12. Lợi ích và chi phí: đo bằng selectivity, không dựa vào cảm giác

Đặt:

- `N`: số bản ghi nguồn.
- `s`: tỷ lệ bản ghi vượt qua điều kiện lọc, với `0 ≤ s ≤ 1`.
- `C`: chi phí xử lý trung bình của stage nặng mà filter có thể đi qua.
- `F`: chi phí trung bình đánh giá predicate trên mỗi bản ghi.

Trong mô hình đơn giản, phần chi phí của stage nặng thay đổi từ khoảng `N × C` thành `s × N × C`; phần tiết kiệm tiềm năng khoảng:

\[
\Delta \approx (1-s)\,N\,C
\]

nhưng cần tính thêm chi phí đánh giá điều kiện, truy cập bộ nhớ, thay đổi index và các overhead khác. Nếu `s` gần 1 hoặc `C` rất nhỏ, di chuyển filter có thể không cải thiện đáng kể; nếu `s` thấp và `C` lớn, lợi ích thường rõ hơn.

**Ví dụ:** với `N = 1.000.000`, `s = 0,15`, một phép enrich tốn 2 ms *được thực hiện tuần tự* cho mỗi bản ghi, lượng thời gian tính riêng cho enrich từ khoảng 2.000 giây xuống 300 giây — tiết kiệm xấp xỉ 1.700 giây trong mô hình lý tưởng. Đây chỉ là phép minh họa phép nhân chi phí trung bình, không phải dự báo thời gian chạy thực tế: hệ thống có cache, song song, network throttling và nhiều điểm nghẽn.

Khi chạy thật, nên đo:

| Metric | Điều muốn biết |
|---|---|
| `records_in` và `records_out` của filter | Selectivity thực tế và biến động theo thời gian |
| Số lượt enrich/join/lookup | Stage tốn chi phí có nhận ít dữ liệu hơn không |
| Bytes scan/read/network | Predicate source pushdown có giảm I/O thật không |
| CPU time, allocation, GC | Giảm biến đổi và object trung gian |
| Stage latency, throughput, queue lag | Luồng có giảm nghẽn hay chỉ chuyển điểm nghẽn |
| Số bản ghi lỗi, retry, DLQ | Chất lượng dữ liệu và vận hành có vô tình đổi không |
| Output count, checksum/totals | Kết quả nghiệp vụ có khớp bản chuẩn không |

Trong xử lý phân tán, lọc trước một `shuffle` hoặc join lớn có thể giảm đáng kể lưu lượng mạng. Tuy vậy, phân vùng không đều theo khóa có thể vẫn gây `skew`, và filter có thể thay đổi phân bố tải giữa các worker; cần đo theo partition.

## 13. Lọc nghiệp vụ, validation và routing phải rõ ranh giới

Một pipeline thường phải gửi bản ghi tới nhiều đích:

```mermaid
flowchart TD
    S[(Source)] --> V{"Đúng schema và hợp đồng?"}
    V -->|Không| Q[(Quarantine / sink lỗi)]
    V -->|Có| N[Chuẩn hóa]
    N --> B{"Phân loại nghiệp vụ"}
    B -->|PAID| P["Tổng hợp doanh thu"]
    B -->|PENDING| W[(Sink theo dõi chờ)]
    B -->|FAILED| F[(Sink giao dịch thất bại)]
    P --> R[(Sink báo cáo)]
```

Trong trường hợp này, đẩy `filter(PAID)` lên ngay trước validation có thể khiến `PENDING` hoặc `FAILED` sai định dạng không bao giờ được phát hiện, đồng thời làm mất những sink nghiệp vụ còn lại. Nếu chỉ tối ưu **nhánh doanh thu** sau khi nguồn đã được kiểm tra và định tuyến, có thể lọc sớm trong nhánh đó mà không đổi các nhánh khác.

Phân biệt:

- **Validation:** bản ghi có đúng hợp đồng nguồn không? Bản ghi sai cần đi vào đường lỗi/điều tra.
- **Filtering:** bản ghi hợp lệ có thuộc tập cần thiết cho kết quả cụ thể không?
- **Routing:** bản ghi hợp lệ sẽ được gửi đến nhánh nào, một hay nhiều sink, theo quy tắc nào?

Nếu một event vừa cần đi vào audit sink vừa cần tính doanh thu, phải bảo toàn việc gửi đến audit sink; tối ưu trong nhánh doanh thu không được cắt mất nhánh audit. Khi pipeline có phép nhân bản đến nhiều đích, điều kiện tương đương phải được kiểm tra trên **tất cả đầu ra được hợp đồng yêu cầu**.

## 14. Batch, streaming, phân tán và tính nhất quán khi replay

| Môi trường | Lợi ích thường gặp | Điều kiện cần giữ |
|---|---|---|
| **Batch** | Giảm số hàng qua parse nặng/enrich/join; đọc ít partition hơn | Snapshot, lỗi dữ liệu, phạm vi chạy lại, khả năng đối soát |
| **Streaming** | Giảm lưu lượng qua stateful operators và sink | Thứ tự, window, watermark, replay, bản ghi điều chỉnh, checkpoint |
| **Phân tán** | Giảm shuffle và số hàng tới các task | Semantics khóa, skew, dữ liệu ở mỗi partition và kết quả gộp |

Với batch, có thể so sánh kết quả chạy kế hoạch cũ và mới trên cùng snapshot dữ liệu trước khi thay thế. Với streaming, cần thêm các kịch bản sự kiện đến muộn, sai thứ tự, tái xử lý cùng offset và trạng thái đã checkpoint. Một tối ưu chạy được trên tập hữu hạn không chứng minh tự động an toàn với luồng vô hạn.

**Idempotency:** đẩy filter không thay thế khóa chống ghi trùng hoặc chiến lược transaction. Nếu sink đã ghi nhưng chưa checkpoint rồi job phải đọc lại, kết quả vẫn có thể bị cộng hai lần. Đánh giá bản chất “ghi append”, “upsert”, “update cộng dồn” và thời điểm xác nhận tiến độ theo hợp đồng source–sink.

**Backpressure:** nếu filter thực sự đặt trước stage nặng và có selectivity thấp, tốc độ xử lý hiệu dụng có thể tăng. Nhưng nếu filter sau một bộ đệm không giới hạn hoặc sink lỗi đang nghẽn, hệ thống vẫn có thể tích lũy dữ liệu. Cần giới hạn queue, batch, số task và theo dõi tốc độ vào/ra ở từng ranh giới.

## 15. Quy trình chứng minh một phép đẩy lọc là an toàn

Khi muốn đổi thứ tự stage, có thể dùng một quy trình ngắn nhưng có bằng chứng:

1. **Viết rõ predicate hiện tại.** Nó đọc những trường nào? Các trường là giá trị thô hay đã chuẩn hóa? Nó dùng clock, state hoặc dữ liệu tham chiếu không?
2. **Xác định stage định vượt qua.** Stage đó là `map` một-vào-một, inner join, aggregate, window, dedup hay top-N? Nó có lỗi, tác dụng phụ hoặc làm thay đổi thứ tự không?
3. **Chứng minh tương đương hoặc viết lại predicate.** Nếu chỉ phụ thuộc trường được giữ nguyên, chuyển thẳng có thể hợp lệ. Nếu trường được biến đổi, viết lại chính xác theo ngữ nghĩa cũ. Nếu không chứng minh được, giữ filter ở vị trí cũ.
4. **Xác định ranh giới quan sát.** So cả kết quả nghiệp vụ, hàng lỗi, các nhánh routing và các sink bắt buộc.
5. **Kiểm chứng trên ca biên.** Có `NULL`, chuỗi chưa chuẩn hóa, khóa join không khớp, trùng sự kiện, sự kiện đến muộn, `limit`/top-N, cửa sổ và bản ghi sai.
6. **Đo trước và sau.** Selectivity, số lookup, bytes scan/shuffle, latency, heap, lỗi và tổng kết quả. Nếu không cải thiện đáng kể thì không cần giữ thêm độ phức tạp.
7. **Ghi lại giả định.** Ví dụ: `enrich` thuần túy, không thay đổi `status`, reference snapshot bất biến và kết quả giữ encounter order.

Các giả định nên nằm trong tài liệu thiết kế hoặc kiểm thử để lần sau người khác thay code có thể biết vì sao tối ưu vẫn đúng hay đã trở nên nguy hiểm.

## 16. Tình huống kiểm chứng và phản ví dụ

| Trường hợp | Đổi thứ tự thế nào? | Kết quả dự kiến |
|---|---|---|
| `filter(PAID)` qua enrich thuần túy giữ `status` | Enrich → filter thành filter → enrich | **Tương đương** về dữ liệu nghiệp vụ |
| Filter `PAID` qua bước chuẩn hóa `" paid "` → `PAID` | Giữ nguyên so sánh raw `"PAID"` | **Không tương đương** |
| Lọc theo `customerId` qua `groupBy(customerId)` | Chọn nhóm trước khi aggregate | **Tương đương** khi chỉ nhóm độc lập |
| `HAVING SUM(amount) >= 200` thành `WHERE amount >= 200` | Chuyển lọc nhóm thành lọc từng hàng | **Không tương đương** |
| `LEFT JOIN` rồi `WHERE right.region='HN'` thành lọc ở `ON` | Giữ hàng trái không khớp | **Không tương đương** |
| `limit(1) → filter(PAID)` thành `filter(PAID) → limit(1)` | Đổi lựa chọn phần tử | **Không tương đương** |
| Dedup “giữ event đầu tiên theo orderId” | Filter trước/sau dedup | **Có thể khác** nếu trạng thái thay đổi theo event |
| Tính tỷ lệ lỗi cửa sổ rồi lọc cảnh báo | Lọc chỉ sự kiện lỗi trước khi tính tỷ lệ | **Không tương đương** vì mẫu số bị giảm |
| Lọc nguyên partition key độc lập | Chỉ xử lý các khóa cần thiết | **Có thể tương đương** nếu không có phụ thuộc xuyên khóa/time |
| Lọc sớm trước validation | Bỏ bản ghi lỗi không thuộc báo cáo | **Thay đổi hành vi lỗi** nếu hợp đồng yêu cầu kiểm tra mọi record |

Để kiểm chứng có hệ thống, tạo hai phiên bản pipeline cho cùng bộ dữ liệu cố định; so theo **giá trị và số lượng** (và thứ tự nếu cần), rồi so cả sink lỗi/routing. Với kết quả tổng hợp, so theo khóa và kiểu số chính xác như `BigDecimal`, không chỉ so một vài dòng in ra console. Dùng những phản ví dụ nhỏ như trên để chứng minh trường hợp không được đẩy.

## 17. Bài tập vận dụng

**Bài 1 — Phân tích phép map.** Nguồn có `rawStatus = " paid "`, `amountText = "1.234,50"`. Hãy thiết kế hai công đoạn chuẩn hóa `status`, parse `amount` và một filter chỉ nhận `PAID`. Bạn có thể đưa lọc lên trước parse `amount` trong điều kiện nào? Nếu mọi bản ghi đều phải được kiểm tra số tiền, việc đó có làm thay đổi báo cáo lỗi không?

**Bài 2 — Chọn phía pushdown cho join.** Xét `orders INNER JOIN customers` theo `customerId`, cần giữ đơn `PAID` và khách hàng `GOLD`. Hãy chỉ ra điều kiện nào có thể lọc ở `orders`, điều kiện nào có thể lọc ở `customers`. Sau đó thay `INNER JOIN` bằng `LEFT JOIN` và giải thích vì sao cách chuyển `WHERE customers.tier='GOLD'` sang `ON` có thể tạo thêm hàng.

**Bài 3 — Tổng hợp theo ngày.** Mỗi ngày một khách có các khoản thanh toán 120 và 90. Kế hoạch cũ lọc những nhóm có tổng tiền ít nhất 200. Hãy chứng minh bằng số cụ thể vì sao không thể lọc bản ghi có số tiền ≥ 200 trước aggregate. Có thể lọc theo ngày đã chuẩn hóa trước aggregate không, và cần giả định gì về timezone?

**Bài 4 — Streaming.** Một luồng có cả sự kiện thanh toán, hoàn tiền và trạng thái cập nhật. Job giữ trạng thái doanh thu theo cửa sổ 1 giờ, đồng thời có watermark và báo cáo số bản ghi lỗi. Hãy phân tích việc chỉ giữ sự kiện thanh toán thành công trước stateful operator: số liệu nào có thể thay đổi, cần dữ liệu nào cho điều chỉnh, và cần thử ca đến muộn/replay nào?

**Bài 5 — Đo tác động.** Lấy Java `EarlyFilterExample`, mở rộng nguồn thành 10.000 bản ghi với 10% `PAID`. Đếm số lượt gọi `enrich` ở hai kế hoạch (đếm là mã đo đạc, không đưa tác dụng phụ này vào hàm production), kiểm tra hai danh sách kết quả bằng nhau và ghi số lượng bản ghi qua từng stage. Hãy giải thích vì sao kết quả kiểm chứng về tính đúng phải đi trước kết luận tối ưu nhanh hơn.

### Ghi nhớ

Đẩy filter lên sớm có thể tiết kiệm CPU, I/O, bộ nhớ, network và state khi giảm số bản ghi trước các công đoạn tốn kém. **Chỉ đẩy khi predicate có thể áp dụng trước mà không làm thay đổi ý nghĩa đã cam kết**: xét phụ thuộc dữ liệu, phép biến đổi, thứ tự, join, aggregate, window, lỗi và các nhánh routing. Nếu thiếu bằng chứng bảo toàn kết quả, giữ nguyên kế hoạch và bổ sung kiểm thử trước khi tối ưu.
