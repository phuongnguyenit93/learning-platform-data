# Nguy cơ nhân số lượng bản ghi sau phép ghép

Khi làm giàu dữ liệu, ta thường ghép bảng giao dịch với bảng khách hàng, sản phẩm, chính sách giá hoặc danh mục. Câu lệnh `JOIN` có thể chạy thành công và trả đủ trường cần dùng, nhưng **số hàng sau phép ghép lớn hơn số bản ghi nghiệp vụ ban đầu**. Nếu mỗi giao dịch bị lặp theo nhiều dòng tham chiếu rồi mới tính `SUM(amount)` hoặc `COUNT(*)`, báo cáo có thể ghi nhận doanh thu, đơn hàng hoặc số lượt xử lý cao hơn thực tế.

Trong chương **Ghép và làm giàu** của module **DATA_PROCESSING**, người học cần hiểu **độ hạt của dữ liệu (grain)**, **bội số khớp (match multiplicity)** và **cardinality của join** trước khi nối các stage chuẩn hóa, lọc, biến đổi, gom nhóm và tổng hợp. Bài sử dụng Java Collections và Stream API, SQL minh họa và các tình huống batch, streaming, xử lý phân tán để thiết kế, kiểm chứng và vận hành phép ghép không làm thay đổi ý nghĩa số liệu.

## 1. Vấn đề cốt lõi: một dòng đầu vào có thể khớp nhiều dòng

Giả sử ba giao dịch đã được chuẩn hóa, khử gửi lại và đều tính bằng **cent USD**:

| sourceId | eventId | customerId | amountCents |
|---|---|---|---:|
| GW | P01 | KH01 | 10000 |
| GW | P02 | KH01 | 20000 |
| GW | P03 | KH02 | 30000 |

**Trước join:** 3 giao dịch riêng biệt; tổng tiền đúng là `10000 + 20000 + 30000 = 60000 cent`.

Bảng tham chiếu nhãn khách hàng:

| customerId | label |
|---|---|
| KH01 | VIP |
| KH01 | PARTNER |
| KH02 | BASIC |

Nếu yêu cầu chỉ bổ sung **một nhãn duy nhất** cho mỗi giao dịch, bảng trên **không thỏa giả định** đó: khách KH01 có hai nhãn. Thử join:

```sql
SELECT p.source_id, p.event_id, p.customer_id,
       p.amount_cents, c.label
FROM payments AS p
JOIN customer_labels AS c
  ON p.customer_id = c.customer_id;
```

Kết quả:

| eventId | customerId | amountCents | label |
|---|---|---:|---|
| P01 | KH01 | 10000 | VIP |
| P01 | KH01 | 10000 | PARTNER |
| P02 | KH01 | 20000 | VIP |
| P02 | KH01 | 20000 | PARTNER |
| P03 | KH02 | 30000 | BASIC |

**Sau join: 5 dòng, nhưng vẫn chỉ có 3 sự kiện thanh toán.** Nếu thực hiện `SUM(amount_cents)` trên kết quả join, số tiền là **90000 cent**, bị tăng **30000 cent** vì mỗi giao dịch của KH01 bị đếm hai lần. Không có bản ghi nguồn mới nào được tạo; **bội số của quan hệ join** đã nhân dữ liệu.

```text
                    customer_labels
                        KH01 -> VIP
P01 (KH01, 10000) ---+--> P01-VIP      (10000)
                    +--> P01-PARTNER  (10000)

                        KH01 -> PARTNER
P02 (KH01, 20000) ---+--> P02-VIP      (20000)
                    +--> P02-PARTNER  (20000)

P03 (KH02, 30000) --------> P03-BASIC (30000)

Nguồn: 3 payment / 60000 cent
Join : 5 dòng    / 90000 cent (nếu SUM trên dòng sau join)
```

Sơ đồ trên chỉ minh họa hai nhãn của KH01; ở thực tế một khóa có thể khớp hàng trăm hoặc hàng nghìn dòng. Lỗi thường không hiện ra trong log dưới dạng exception: đây là lỗi **ngữ nghĩa của cardinality**, không nhất thiết là lỗi cú pháp hay lỗi dữ liệu kiểu.

## 2. Cardinality: 1:1, N:1, 1:N và N:M

Khi thiết kế join, trước tiên hỏi: **một bản ghi bên trái được phép khớp bao nhiêu bản ghi bên phải?**

| Quan hệ giữa hai tập | Ý nghĩa điển hình | Tác động khi join |
|---|---|---|
| **1:1** | Một order khớp một chi tiết chuẩn đã chọn | Không nhân bản khi khóa và ràng buộc thực sự duy nhất |
| **N:1** | N giao dịch khớp cùng một dòng khách hàng chuẩn | Mỗi giao dịch được làm giàu tối đa một lần |
| **1:N** | Một khách có nhiều địa chỉ/nhãn | Một dòng bên trái có thể tạo nhiều dòng đầu ra |
| **N:M** | N đơn vị bên trái và M dòng bên phải chia sẻ cùng một khóa | Số hàng có thể phình mạnh theo tích các bội số |

**Chú ý:** `N:1` là quan hệ của hai bảng theo khóa; điều kiện bảo vệ quan trọng trong một *enrichment* thường là **bảng tham chiếu phải duy nhất theo khóa join**. Chỉ dựa vào tên cột `customerId` hoặc tuyên bố “bảng dimension” không chứng minh được duy nhất.

### Công thức bội số cho inner join

Với mỗi khóa khớp `k`, đặt:

- `L(k)` là số dòng bên trái có khóa `k`.
- `R(k)` là số dòng bên phải có khóa `k`.

Với `INNER JOIN` dùng điều kiện bằng khóa, không xét các điều kiện bổ sung và không coi `NULL = NULL` là đúng theo SQL:

\[
\text{joinRows}=\sum_{k\text{ khớp}} L(k)\times R(k).
\]

Ở ví dụ trên: `L(KH01)=2`, `R(KH01)=2`; `L(KH02)=1`, `R(KH02)=1`. Vậy `2×2 + 1×1 = 5` dòng.

Với `LEFT JOIN`, mỗi dòng bên trái không tìm thấy bản ghi bên phải được giữ một lần với các trường phải mang `NULL`; nếu không có điều kiện lọc sau join làm thay đổi kết quả, một khóa bên trái không `NULL` đóng góp `L(k)×max(R(k),1)` dòng. Với `INNER JOIN`, một dòng không có match bị mất khỏi kết quả, nên số dòng **có thể nhỏ hơn, bằng hoặc lớn hơn** phía trái.

Một trường hợp nguy hiểm nữa là **join tuần tự**:

```text
1 payment
  × 2 nhãn khách hàng
  × 3 khuyến mãi cùng thỏa điều kiện
  = 6 dòng sau hai phép ghép
```

Thấy đầu ra có 6 dòng không có nghĩa có sáu payment; đó là tích các quan hệ 1:N. Nếu các bảng không có điều kiện nối hợp lệ (hoặc điều kiện chỉ quá rộng), hệ quả có thể tiến gần **Cartesian product**.

## 3. Phân biệt grain trước và sau join

**Grain** là đơn vị mà **mỗi hàng** trong dữ liệu đại diện. Ví dụ:

| Tập dữ liệu | Grain được khai báo | Khóa định danh thích hợp |
|---|---|---|
| `payments` | Một sự kiện thanh toán hợp lệ | `(sourceId,eventId)` |
| `customer_labels` | Một nhãn thuộc một khách | `(customerId,label)` nếu quy tắc cho phép |
| `enriched_payment_labels` | Một cặp giao dịch–nhãn | `(sourceId,eventId,label)` |
| `customer_revenue` | Một khách trong kỳ báo cáo | `(customerId,period,currency)` |

Sau khi payment được join với **nhiều nhãn**, grain mới là **payment–label**, không còn là **payment**. Dùng `COUNT(*)` trong tập kết quả đó để nói “số payment” là đổi đơn vị đếm mà không công bố. Tương tự, `SUM(amountCents)` trên grain payment–label đang **cộng mỗi tiền giao dịch một lần cho mỗi nhãn**.

Một phép join 1:N có thể **hoàn toàn hợp lệ** nếu mục đích là liệt kê tất cả nhãn của mỗi payment. Lỗi xảy ra khi downstream **coi kết quả là 1:1** hoặc tính KPI trên grain không phù hợp.

### “Giao dịch duy nhất” không đồng nghĩa “dòng duy nhất”

Với ví dụ:

- `COUNT(*)` trên bảng nguồn: **3**.
- `COUNT(*)` sau join: **5**.
- `COUNT(DISTINCT event_id)` sau join: **3** **chỉ vì** mọi ID đều nằm trong một source duy nhất trong ví dụ.
- `SUM(amount_cents)` sau join: **90000**, không phải doanh thu gốc **60000**.

Trong hệ thống có nhiều nguồn, cần distinct theo **cặp `(sourceId,eventId)`** nếu `eventId` chỉ duy nhất trong từng source. Hơn nữa, **distinct sự kiện không tự sửa được SUM bị nhân bản**: các bản sao vẫn còn trong tập được tổng hợp. Không dùng `SUM(DISTINCT amount_cents)` để “chữa” join: hai payment độc lập có thể có cùng số tiền nên loại những giá trị tiền bằng nhau sẽ **đếm thiếu**.

## 4. Nguyên nhân làm số dòng tăng ngoài dự kiến

| Nguyên nhân | Ví dụ | Cách phát hiện |
|---|---|---|
| Khóa tham chiếu không duy nhất | Hai nhãn hoặc hai profile cho một khách | `GROUP BY key HAVING COUNT(*) > 1` |
| Ghép nhầm khóa có phạm vi hẹp | `customerId` trùng giữa hai tenant | Kiểm tra có thiếu `tenantId`/`sourceId` trong điều kiện join |
| SCD Type 2 có nhiều phiên bản | Một khách có nhiều dòng lịch sử | Join thêm khoảng hiệu lực tại `eventTime` và kiểm tra không chồng lấn |
| Khoảng thời gian hiệu lực chồng lấn | Hai bản giá cùng đúng tại một thời điểm | Truy vấn chẩn đoán nhiều match theo một sự kiện |
| Join theo text chưa chuẩn hóa | ID khác case/space; sau khi sửa join lại vô tình mở rộng match | Định nghĩa quy tắc chuẩn hóa thống nhất và ràng buộc uniqueness |
| Ghép thiếu điều kiện | Chỉ ghép `productId` mà bỏ `region`/`currency` | So số dòng trước/sau, kiểm khóa ghép đầy đủ |
| Join qua hai bảng 1:N liên tiếp | Một đơn có 2 tags, 3 promotions | Quan sát fan-out tại **mỗi** ranh giới |
| Nguồn chứa replay/duplicate | Một payment bị gửi lại với cùng eventId | Deduplicate theo danh tính sự kiện trước join khi hợp đồng yêu cầu |
| Điều kiện join không chọn đúng dòng | Bảng giá có cả active và inactive | Chọn theo trạng thái/phiên bản/thời điểm hiệu lực đã công bố |
| Sai giả định về entity | Một khách có nhiều tài khoản hợp lệ | Không ép 1:1; sửa grain hoặc dùng quan hệ danh sách |

Phải phân biệt **trùng dữ liệu sai** và **quan hệ nhiều giá trị hợp lệ**. Hai dòng profile trùng khóa có thể là lỗi đồng bộ, còn hai nhãn KH01 là quan hệ 1:N hợp lệ. Không được xóa bớt dòng chỉ để làm `COUNT(*)` sau join khớp kỳ vọng.

## 5. SQL: đo bội số trước khi cộng tiền

Trước khi ghép, kiểm tra cardinality bảng tham chiếu:

```sql
SELECT customer_id, COUNT(*) AS reference_rows
FROM customer_labels
GROUP BY customer_id
HAVING COUNT(*) > 1;
```

Với bộ dữ liệu ví dụ, truy vấn sẽ trả `KH01, 2`. Điều này **không mặc nhiên là dữ liệu lỗi**, nhưng chứng minh rằng `customer_labels` chưa phù hợp cho enrichment 1:N→1 nếu không có quy tắc chọn một nhãn.

Để tìm payment bị nhân dòng:

```sql
SELECT p.source_id, p.event_id,
       COUNT(*) AS joined_rows
FROM payments AS p
JOIN customer_labels AS c
  ON p.customer_id = c.customer_id
GROUP BY p.source_id, p.event_id
HAVING COUNT(*) > 1;
```

Truy vấn trả `P01` và `P02`, mỗi payment khớp hai dòng tham chiếu. Nếu dùng `LEFT JOIN`, hãy phân biệt **số dòng đầu ra** (`COUNT(*)` tính cả dòng không match) với **số match có thật** (`COUNT(c.customer_id)` nếu cột bên phải không null khi có match).

Đối soát tổng theo đúng grain nguồn:

```sql
SELECT COUNT(*) AS source_rows,
       SUM(amount_cents) AS source_cents
FROM payments;

SELECT COUNT(*) AS joined_rows,
       SUM(p.amount_cents) AS joined_cents
FROM payments AS p
JOIN customer_labels AS c
  ON p.customer_id = c.customer_id;
```

Hai truy vấn lần lượt cho **(3, 60000)** và **(5, 90000)** với dữ liệu mẫu. Đọc kết quả và gọi đúng tên: `joined_rows` là số **cặp khớp**, không phải số payment.

Một phép kiểm ở cấp job có thể ghi:

```text
source_rows                = 3
source_unique_event_keys   = 3
joined_rows                = 5
matched_source_events      = 3
join_extra_rows            = joined_rows - matched_source_events = 2
source_amount_cents        = 60000
joined_amount_cents        = 90000
```

**Lưu ý:** `join_extra_rows` ở đây đo số hàng vượt trên **số sự kiện nguồn có match**. Nếu join có unmatched, duplicate input hoặc trường hợp một sự kiện khớp zero bản ghi, cần định nghĩa lại các phép đối soát theo từng trạng thái; không dùng một chênh lệch đơn lẻ để kết luận đúng/sai.

## 6. Java 17: minh họa fan-out và chặn join N:1 bị phá vỡ

Java Collections/Stream API không có operator `join` chung như SQL, nhưng có thể xây dựng lookup rồi `map` hoặc `flatMap`. **Sự lựa chọn giữa `map` và `flatMap` thường biểu lộ hợp đồng cardinality**:

- Nếu đúng **một** bản ghi tham chiếu cho mỗi khóa, `Map<Key, Value>` và `map` là phù hợp.
- Nếu một khóa có **nhiều** dòng tham chiếu, `Map<Key, List<Value>>` với `flatMap` có thể phát nhiều bản ghi cho một payment.

### 6.1. Dữ liệu và phép join có khả năng nhân dòng

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Payment(
    String sourceId, String eventId,
    String customerId, long amountCents
) {}

record CustomerLabel(String customerId, String label) {}
record PaymentLabel(Payment payment, String label) {}

class JoinExamples {
    static List<Payment> payments() {
        return List.of(
            new Payment("GW", "P01", "KH01", 10000L),
            new Payment("GW", "P02", "KH01", 20000L),
            new Payment("GW", "P03", "KH02", 30000L)
        );
    }

    static List<CustomerLabel> labels() {
        return List.of(
            new CustomerLabel("KH01", "VIP"),
            new CustomerLabel("KH01", "PARTNER"),
            new CustomerLabel("KH02", "BASIC")
        );
    }

    static List<PaymentLabel> innerJoinMany(
            List<Payment> payments,
            List<CustomerLabel> labels) {
        Map<String, List<CustomerLabel>> byCustomer =
            labels.stream().collect(Collectors.groupingBy(
                CustomerLabel::customerId
            ));

        return payments.stream().flatMap(payment ->
            byCustomer.getOrDefault(
                payment.customerId(), List.of()
            ).stream().map(ref ->
                new PaymentLabel(payment, ref.label())
            )
        ).toList();
    }
}
```

Gọi:

```java
List<Payment> payments = JoinExamples.payments();
List<PaymentLabel> joined =
    JoinExamples.innerJoinMany(payments, JoinExamples.labels());

long sourceTotal = payments.stream()
    .mapToLong(Payment::amountCents)
    .reduce(0L, Math::addExact); // 60000

long joinedTotal = joined.stream()
    .mapToLong(row -> row.payment().amountCents())
    .reduce(0L, Math::addExact); // 90000

// payments.size() == 3
// joined.size()   == 5
```

`flatMap` phát một `PaymentLabel` cho **mỗi match**. Số bản ghi tăng là hậu quả tự nhiên của quan hệ 1:N; `Stream API` không biết downstream có được phép cộng tiền trên các dòng mới hay không. Phần tử không tìm được nhãn bị bỏ trong hàm `innerJoinMany`, tương ứng gần với `INNER JOIN`; với left join cần phát một kết quả có nhãn thiếu theo hợp đồng.

### 6.2. Yêu cầu N:1 thì phải chặn khóa tham chiếu trùng

Nếu mục đích là bổ sung **một** profile đã chọn cho mỗi payment, kiểu tham chiếu phải biểu diễn đúng grain. **Không được** dùng merge function `(first, second) -> first` để “cho qua” dữ liệu trùng khóa mà không có quy tắc.

```java
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

record CustomerProfile(String customerId, String tier) {}
record EnrichedPayment(Payment payment, String tier) {}

class SafeEnrichment {
    static Map<String, CustomerProfile> uniqueProfiles(
            List<CustomerProfile> references) {
        return references.stream().collect(Collectors.toMap(
            CustomerProfile::customerId,
            Function.identity(),
            (first, second) -> {
                throw new IllegalStateException(
                    "Reference key is not unique: "
                        + first.customerId());
            }
        ));
    }

    static List<EnrichedPayment> enrich(
            List<Payment> source,
            Map<String, CustomerProfile> profiles) {
        return source.stream().map(payment -> {
            CustomerProfile ref = profiles.get(
                payment.customerId());
            if (ref == null) {
                throw new IllegalStateException(
                    "Missing customer profile: "
                        + payment.customerId());
            }
            return new EnrichedPayment(payment, ref.tier());
        }).toList();
    }
}
```

**Tiền điều kiện:** `CustomerProfile.customerId` khác `null`, được chuẩn hóa giống `Payment.customerId` và duy nhất trong phiên bản tham chiếu. `Payment` đã qua validation, có định danh sự kiện ổn định và không bị replay ngoài ý muốn. **Hậu điều kiện:** với mỗi payment hợp lệ và có profile, phát **đúng một** `EnrichedPayment`.

Nếu đầu vào tham chiếu có hai dòng cùng customerId, `uniqueProfiles` **ném lỗi** thay vì chọn tùy ý; nếu payment không có profile, `enrich` **ném lỗi** theo chính sách yêu cầu match. Với nghiệp vụ cho phép thiếu tham chiếu, có thể trả kiểu `Matched/Missing` hoặc `Optional` theo một hợp đồng rõ ràng, không gán tier giả mà không công bố.

Để bảo vệ số giao dịch ở batch đã kiểm chứng, có thể so `out.size() == source.size()` sau một stage **cam kết 1:1**; nhưng đó chỉ là **bất biến số lượng**, không chứng minh từng ID được giữ đúng hay dữ liệu enrichment có nghĩa. Cần test cả khóa, nội dung, sự vắng mặt, trùng profile và thứ tự.

## 7. Các cách xử lý fan-out theo ý định nghiệp vụ

Không phải lúc nào giải pháp cũng là “xóa duplicate”. Chọn cách dựa trên **grain mong muốn của đầu ra**.

### 7.1. Muốn một profile duy nhất: ràng buộc uniqueness

Nếu mỗi khách có đúng một profile hiện hành, dữ liệu tham chiếu cần có một khóa **duy nhất** cho phiên bản/snapshot hiện hành. Một cách thiết kế là tạo bảng hoặc view `current_customer_profile` đã được kiểm tra, rồi áp dụng:

```sql
SELECT p.source_id, p.event_id, p.amount_cents, c.tier
FROM payments AS p
JOIN current_customer_profile AS c
  ON p.customer_id = c.customer_id;
```

Hợp đồng `current_customer_profile`: **tối đa một dòng cho mỗi customerId**, các profile sai/xung đột phải được giải quyết trước khi đưa vào view. Khi đó payment khớp tối đa một profile, không bị nhân dòng. Nếu cần đúng một match cho mọi payment, còn phải kiểm tra **tính đầy đủ** của tham chiếu.

### 7.2. Muốn giữ nhiều nhãn: biểu diễn thành danh sách

Nếu nhiều nhãn của KH01 là dữ liệu thật, có thể giữ grain **một payment** và gắn nhãn như danh sách, thay vì nở thành nhiều dòng:

```text
Payment P01, amount=10000, labels=[VIP, PARTNER]
Payment P02, amount=20000, labels=[VIP, PARTNER]
Payment P03, amount=30000, labels=[BASIC]
```

Với Java, sau khi group nhãn thành `Map<String,List<String>>` có thể dùng `map` tạo một record enriched chứa `List<String>` được sao chép bất biến. Khi đó các phép `SUM` ở grain payment không tăng do số nhãn; các báo cáo **theo nhãn** vẫn phải quyết định cách phân bổ tiền.

Nếu báo cáo tiền **theo nhãn**, mỗi payment có hai nhãn sẽ xuất hiện trong hai nhóm. Tổng tiền cộng giữa các nhóm nhãn có thể **lớn hơn** tổng tiền thanh toán. Đó có thể là cách đo “đóng góp gắn với từng nhãn”, nhưng phải ghi rõ **không có tính cộng gộp giữa nhóm**. Nếu tổng giữa các nhãn bắt buộc bằng tổng nguồn, cần quy tắc **phân bổ tỷ trọng** (ví dụ chia đều hoặc theo trọng số đã được nghiệp vụ xác nhận), và kiểm tổng trọng số mỗi payment bằng 1 trong giới hạn độ chính xác đã thống nhất.

### 7.3. Chỉ cần biết có match: dùng semi-join/EXISTS

Nếu câu hỏi chỉ là “giao dịch có khách hàng thuộc nhóm VIP hay không?”, không cần nhân các dòng tham chiếu:

```sql
SELECT p.source_id, p.event_id, p.amount_cents
FROM payments AS p
WHERE EXISTS (
    SELECT 1
    FROM customer_labels AS c
    WHERE c.customer_id = p.customer_id
      AND c.label = 'VIP'
);
```

`EXISTS` kiểm **tồn tại ít nhất một match**, nên mỗi dòng payment ở ngoài được xét một lần và không nở số hàng do số match bên trong. Kỹ thuật này đúng khi chỉ cần lọc theo tồn tại; nếu cần lấy nhiều thuộc tính từ bảng tham chiếu, phải thiết kế enrichment tương ứng.

### 7.4. Cần chọn một dòng trong nhiều dòng: quy tắc phá hòa

Một số bảng tham chiếu có các candidate trùng khóa nhưng chỉ một dòng **được phép dùng**. Khi đó chọn theo **quy tắc có ý nghĩa nghiệp vụ**, ví dụ hiệu lực tại thời điểm giao dịch, mức ưu tiên chính sách và revision ổn định. Dùng `ROW_NUMBER()` mà chỉ `ORDER BY updated_at DESC` có thể không đủ nếu hai dòng cùng thời điểm hoặc có dữ liệu chồng lấn; thêm tie-breaker ổn định và kiểm tra xung đột, không lặng lẽ che lỗi.

**`SELECT DISTINCT` trên toàn bộ kết quả join không phải bản sửa lỗi chung.** Nếu các dòng khác nhau ở `label`, `DISTINCT` vẫn giữ cả hai. Nếu chỉ chọn lại các cột payment rồi DISTINCT để khử kết quả fan-out, thông tin enrichment bị mất và có nguy cơ che giấu lỗi khác ở input. Phải giải quyết hợp đồng cardinality ngay tại ranh giới join.

## 8. Join theo thời gian hiệu lực: rủi ro từ lịch sử nhiều phiên bản

Bảng tra cứu thường có phiên bản theo thời gian (*slowly changing dimension type 2*, SCD2). Ví dụ:

| customerId | tier | validFrom | validTo |
|---|---|---|---|
| KH01 | SILVER | 2026-01-01 | 2026-07-01 |
| KH01 | GOLD | 2026-07-01 | *null* |

Một payment xảy ra tháng 5 phải dùng **SILVER**; payment tháng 9 dùng **GOLD**. Nếu chỉ ghép theo `customerId`, **mỗi payment KH01 khớp cả hai phiên bản** và bị nhân số dòng. Điều kiện đúng cần dùng thời gian sự kiện và khoảng hiệu lực:

```sql
SELECT p.source_id, p.event_id,
       p.amount_cents, p.event_time, c.tier
FROM payments AS p
JOIN customer_tier_history AS c
  ON p.customer_id = c.customer_id
 AND p.event_time >= c.valid_from
 AND (c.valid_to IS NULL OR p.event_time < c.valid_to);
```

Ở đây dùng khoảng **nửa mở `[validFrom, validTo)`**, tránh một payment đúng tại ranh giới `2026-07-01` khớp cả dòng cũ và dòng mới. Dù vậy, nếu dữ liệu nguồn có **hai khoảng hiệu lực chồng lấn**, một payment vẫn có thể match hai dòng. Cần ràng buộc tính không chồng lấn của các phiên bản theo `customerId` và kiểm tra số match cho từng payment.

Các câu hỏi cần trả lời trước as-of join:

- Dùng `eventTime` hay `processingTime`? Hai lựa chọn có thể ra tier khác nhau khi sự kiện đến muộn.
- Thời gian được lưu dưới dạng `Instant`/timestamp with time zone hay ngày nghiệp vụ? Có cùng mốc UTC/timezone không?
- Một key có được có khoảng hiệu lực trống, chồng lấn hoặc ngày kết thúc mở không?
- Nếu không có phiên bản tại `eventTime`, fail, quarantine hay dùng giá trị mặc định?
- Nếu bảng tham chiếu sửa lịch sử sau khi báo cáo đã chạy, cần tái tính từ snapshot/version nào?

**Nhất quán của snapshot tham chiếu** cũng quan trọng: nếu hai trang đọc sử dụng hai phiên bản profile khác nhau trong cùng một lần batch, đầu ra có thể không tái lập, dù mỗi câu join riêng lẻ đúng.

## 9. Null, thiếu match và lọc sau outer join

Một phép `LEFT JOIN` giữ dòng bên trái khi không có match; nó không bảo đảm bên trái chỉ xuất hiện một lần nếu có **nhiều match**. Ví dụ KH03 không có profile được giữ với `tier=NULL`, còn KH01 vẫn bị nhân hai dòng nếu có hai profile.

Một sai lầm phổ biến:

```sql
-- LEFT JOIN nhưng WHERE bên phải loại các dòng không khớp.
SELECT p.event_id, c.tier
FROM payments AS p
LEFT JOIN customer_profiles AS c
  ON p.customer_id = c.customer_id
WHERE c.tier = 'GOLD';
```

Điều kiện `WHERE c.tier = 'GOLD'` loại dòng có `c.tier=NULL`, nên kết quả **không còn giữ** các payment không có match; về hiệu ứng lọc, nó giống một inner join có điều kiện tier ở ví dụ này. Nếu ý định là giữ mọi payment nhưng chỉ ghép profile GOLD khi có, đặt điều kiện vào `ON`:

```sql
SELECT p.event_id, c.tier
FROM payments AS p
LEFT JOIN customer_profiles AS c
  ON p.customer_id = c.customer_id
 AND c.tier = 'GOLD';
```

Tuy nhiên, chuyển điều kiện vào `ON` **không giải quyết fan-out** nếu một khách có nhiều profile GOLD. Vẫn cần ràng buộc uniqueness phù hợp.

Trong SQL, `NULL = NULL` không đánh giá là TRUE theo quan hệ so sánh thông thường; các hệ quản trị có thể hỗ trợ phép so sánh null-safe chuyên biệt, nhưng **không nên tự coi hai khóa thiếu là cùng một thực thể**. Trong Java, `HashMap` có thể hỗ trợ một khóa `null` tùy cấu trúc, còn `Collectors.groupingBy` không chấp nhận classifier trả null; phải validate khóa trước khi group/join. Khóa rỗng và thiếu metadata cần có đường rejected hoặc chính sách riêng.

## 10. Sai số KPI khi join đặt sai vị trí

Trong một pipeline, thứ tự thực hiện các phép lọc, tổng hợp và join có thể thay đổi cả chi phí lẫn ý nghĩa:

```text
Nguồn giao dịch (grain: một sự kiện)
       |
       v
[validate -> normalize -> deduplicate]
       |
       +----> [đối soát COUNT/SUM ở grain nguồn]
       |
       v
[JOIN N:1 đã xác nhận] ----> [group/aggregate] ----> báo cáo
       |
       +----> [kiểm input/match/output + cảnh báo fan-out]
```

Nếu dùng `LEFT JOIN` và thiếu match nhưng vẫn có một hàng đầu ra, `outRows == inRows` có thể đúng dù enrichment thiếu. Do đó hai điều kiện riêng phải được kiểm:

1. **Không fan-out:** mỗi event có **tối đa một** match tham chiếu (hoặc cố ý cho phép nhiều match với grain mới).
2. **Đủ match:** mỗi event có **đúng một** match nếu nghiệp vụ yêu cầu.

Ngược lại, nếu `INNER JOIN` vừa loại vài sự kiện không match, vừa nhân một số sự kiện có nhiều match, **tổng số dòng đầu ra có thể tình cờ bằng số dòng đầu vào**. Kiểm mỗi tổng `COUNT(*)` là không đủ. Cần đo theo **event key** hoặc bội số match trên từng khóa.

### Cách tính tổng an toàn hơn

Đối với báo cáo tổng doanh thu theo ngày không cần thuộc tính tham chiếu, tính tổng **trước join** trên các payment duy nhất. Nếu cần doanh thu theo thuộc tính khách, trước tiên phải tạo một bảng tham chiếu thỏa grain **một thuộc tính tại một thời điểm cho một payment**; sau đó mới nhóm theo thuộc tính. Đừng trông cậy vào `SUM(DISTINCT amount)` hoặc một `DISTINCT` chung chung.

Nếu một payment có nhiều tag, việc thống kê “doanh thu có tag VIP” và “doanh thu có tag PARTNER” có thể **đếm cùng payment ở cả hai nhóm**. Đó là tập nhóm chồng lấn; tổng theo nhóm không nhất thiết cộng ra tổng nguồn. Hợp đồng KPI phải công bố việc chồng lấn hoặc chiến lược phân bổ.

### Phân biệt fan-out với duplicate/replay

Một sự kiện gửi lại hai lần và một sự kiện khớp hai nhãn đều khiến hai dòng xuất hiện, nhưng nguyên nhân khác nhau:

- **Replay**: cùng định danh sự kiện xuất hiện nhiều lần ở đầu vào; cần xử lý chính sách idempotency/dedup.
- **Join fan-out**: một event duy nhất ở input tạo nhiều dòng ở output vì nhiều match; cần xử lý cardinality/quan hệ tham chiếu.
- **Update/revision**: cùng entity có nhiều phiên bản sự kiện hợp lệ; phải dùng version và cách cập nhật state, không drop theo entityId.

Đếm `unique event key` trước và sau join giúp xác định vấn đề; chỉ nhìn số dòng thì không phân biệt được ba trường hợp này.

## 11. Batch, streaming và xử lý phân tán

### 11.1. Batch

Với batch đã chốt snapshot, có thể kiểm tra uniqueness trên bảng tham chiếu **trước khi chạy toàn bộ phép join**, sau đó đối soát số match trên mỗi event. Với bảng rất lớn, dùng query thống kê, index trên khóa join và kiểm tra mẫu khóa nóng; tránh tải hết dữ liệu vào RAM khi chỉ cần tra cứu trên engine nguồn.

Nếu join qua nhiều file, cần đảm bảo các file tham chiếu thuộc **một phiên bản manifest/snapshot**; việc nguồn cập nhật giữa các trang đọc có thể làm một phần payment dùng tier cũ, phần còn lại dùng tier mới. Khi chạy lại, ghi `runId`, snapshot ID, reference version và các điều kiện join để giải thích sai lệch.

### 11.2. Streaming

Trong streaming, phép join thường cần **giữ trạng thái** của một hoặc cả hai luồng. Bội số khớp có thể đến từ:

- Nhiều sự kiện tham chiếu cùng key còn nằm trong state.
- Hai phiên bản cập nhật của dimension cùng được giữ mà không xác định bản hiện hành.
- Join theo thời gian/cửa sổ nhưng ranh giới quá rộng hoặc không có chính sách giải quyết multiple matches.
- Sự kiện đến muộn hoặc được replay khiến match trước đây được phát lại.

Ví dụ một stream payment join với stream profile theo `customerId`: nếu có ba bản profile trong state và operator join phát **mọi cặp match**, một payment mới có thể tạo ba kết quả. Nếu ý định là lookup profile **mới nhất có hiệu lực**, cần một phép **temporal/as-of join** hoặc trạng thái cập nhật theo key/version, chứ không phải join mọi phiên bản đang được giữ.

Hợp đồng cần quy định:

| Thuộc tính streaming | Điều phải xác định |
|---|---|
| Khóa và kiểu join | Equality/temporal/window join; trường nào là khóa đầy đủ |
| Event-time | Dùng timestamp nào; timezone và phạm vi trễ |
| Phiên bản tham chiếu | Snapshot, update ordering, as-of và chính sách conflict |
| Cardinality | Tối đa bao nhiêu match của một event; phải phát 1 hay N kết quả |
| Late events | Khi sự kiện muộn làm xuất hiện match mới, output cũ có được cập nhật không |
| Changelog | Có `INSERT`, `UPDATE`, `DELETE` hoặc retraction cho kết quả đã phát không |
| State retention | Giữ match/key trong bao lâu, eviction có thể làm bỏ match hay không |
| Recovery | Checkpoint state và offset, retry/idempotency của sink |

Watermark giúp quản lý tiến độ event-time, **không tự đảm bảo** mỗi key tham chiếu chỉ có một dòng. State TTL và allowed lateness cần thống nhất với phạm vi join; nếu xóa state quá sớm có thể mất match, nếu giữ quá rộng có thể gây bùng nổ kết quả.

### 11.3. Phân tán

Với nhiều worker, join phân tán cần phân phối dữ liệu để những bản ghi cần match có thể gặp nhau. Một số cách:

- **Hash partition hai phía theo cùng khóa join chuẩn**: các hàng cùng khóa về cùng vùng xử lý; chú ý skew/hot key.
- **Broadcast dimension nhỏ**: phát bảng tham chiếu đã chốt phiên bản đến các worker; phải đảm bảo mỗi worker dùng **cùng phiên bản** và uniqueness theo hợp đồng.
- **Shuffle join**: chuyển dữ liệu giữa worker theo khóa; cần theo dõi bội số và chi phí mạng.

Khóa nóng đặc biệt nguy hiểm. Nếu một key có `L(k)=100000` payment và `R(k)=20` profile, riêng khóa ấy có thể tạo **2 triệu dòng** trong phép inner join thông thường. Hệ thống tốn CPU, RAM, mạng và dung lượng sink dù số dòng nguồn không lớn tương ứng. Chia đều các dòng sang partition không tự sửa semantics fan-out; cần xem **vì sao 20 match được phép tồn tại**.

Nếu nhiều worker dùng normalization/locale/timezone khác nhau, cùng ID có thể khớp sai hoặc khác số lượng match. Cần đồng nhất schema version, key canonicalization, snapshot tham chiếu và comparator/logic chọn phiên bản trên mọi worker. `parallelStream()` của Java không tự cấp distributed join, checkpoint hay backpressure của một hệ thống streaming.

## 12. Quan sát, cảnh báo và đối soát

Nên ghi **chỉ số tại từng ranh giới** của pipeline join, thay vì chỉ quan sát tổng số dòng ở cuối:

| Metric | Cách dùng |
|---|---|
| `left_input_rows` / `right_reference_rows` | Biết quy mô hai phía và phạm vi snapshot |
| `left_unique_event_keys` | Xác định số event thật đã đưa vào join |
| `reference_distinct_join_keys` | Đánh giá độ nhiều phiên bản/nhãn theo khóa |
| `matched_left_events` | Số event có ít nhất một match |
| `unmatched_left_events` | Số event thiếu tham chiếu |
| `multi_matched_left_events` | Số event có hơn một match |
| `max_matches_per_event` | Phát hiện key gây fan-out nặng nhất |
| `join_output_rows` | Tổng số dòng phát từ join |
| `join_fanout_ratio` | `join_output_rows / left_input_rows`, cần diễn giải theo kiểu join và tỷ lệ unmatched |
| `pre_join_amount_cents` / `post_join_amount_cents` | Đối chiếu tổng, chỉ so trực tiếp nếu grain/cam kết không đổi |
| `late_reference_updates` / `join_state_size` | Giám sát streaming, cập nhật muộn và áp lực trạng thái |

**Không dùng `fanout_ratio = 1` làm chứng cứ duy nhất “join đúng”**: inner join có thể làm mất một số payment và nhân một số payment khác để hai tác động bù trừ số hàng. Cảnh báo nên dựa thêm vào phân phối số match theo **từng event**, khóa nguồn, phiên bản reference và nghiệp vụ.

Một ví dụ hợp đồng N:1 có thể đặt:

```text
Input grain:          1 row / (sourceId, eventId)
Reference grain:      <= 1 row / customerId / selected version
Join type:            LEFT hoặc INNER, quy định rõ trường hợp thiếu match
Join key:             customerId đã chuẩn hóa, có tenantId nếu namespace yêu cầu
Success postcondition:
  mỗi source event có đúng 1 bản ghi enriched khi match bắt buộc;
  không có event fan-out;
  (sourceId,eventId) được giữ nguyên;
  amountCents và currency không đổi;
Failure:
  missing reference -> rejected/unknown theo chính sách;
  multiple reference matches -> conflict/quarantine, không chọn tùy ý
```

Hợp đồng **một dòng sau join cho mỗi event** chỉ phù hợp khi nghiệp vụ thật sự là N:1. Với join 1:N phục vụ danh sách nhãn, cần thay bằng hợp đồng “mỗi event tạo một dòng trên mỗi nhãn đã được xác minh”; không chặn fan-out hợp lệ rồi gọi đó là làm sạch.

## 13. Bảng kiểm thử ngăn nhân bản sau join

| Ca kiểm thử | Tình huống | Kỳ vọng |
|---|---|---|
| Một profile | Một payment, một reference khớp | Một dòng enriched, amount không đổi |
| Nhiều profile cùng key | Một payment, hai reference | Phát hiện fan-out hoặc lỗi uniqueness nếu yêu cầu N:1 |
| Không có match | Payment không tồn tại ở reference | Inner bỏ dòng, left giữ một dòng với null; theo hợp đồng |
| Trùng ID giữa tenant | Hai tenant cùng customerId | Không ghép chéo nếu khóa phải có tenantId |
| Hai nhãn hợp lệ | Một khách có VIP + PARTNER | Giữ hai nhãn theo grain payment–label hoặc tạo danh sách; không tự nhân doanh thu |
| Hai join 1:N liên tiếp | 2 tags, 3 promotions | Biết có thể tạo 6 kết quả mỗi event, không hiểu nhầm là 6 event |
| SCD2 đúng biên | Payment đúng tại `validTo` của dòng cũ | Chỉ khớp phiên bản mới theo `[from,to)` |
| SCD2 chồng khoảng | Hai phiên bản có hiệu lực đồng thời | Báo xung đột; không mặc định chọn bản cuối |
| Thiếu khóa | `customerId=null` | Reject hoặc xử lý thiếu rõ, không tự ghép null với null |
| Replay | Cùng event được giao hai lần | Dedup theo ID nguồn trước join nếu hợp đồng yêu cầu |
| Join sau filter | Chỉ thanh toán thành công | Không tính giá trị từ giao dịch bị loại |
| Fan-out và unmatched bù nhau | Một event mất, một event nhân hai | Kiểm match per event; không chỉ so tổng số dòng |
| Batch khác kích thước | Cùng snapshot, nhiều chunk size | Kết quả theo event không đổi |
| Streaming late update | Reference đến sau payment | Kết quả được cập nhật/từ chối theo chính sách rõ |
| Phân tán hot key | Một customer có nhiều profile | Quan sát cardinality, state, backlog; không mất/tự tạo event |

### Kiểm tra trực tiếp bằng Java 17

Sử dụng các kiểu ở mục 6:

```java
List<Payment> source = JoinExamples.payments();
List<PaymentLabel> joined =
    JoinExamples.innerJoinMany(source, JoinExamples.labels());

long baseCents = source.stream()
    .mapToLong(Payment::amountCents)
    .reduce(0L, Math::addExact);

long fanoutCents = joined.stream()
    .mapToLong(row -> row.payment().amountCents())
    .reduce(0L, Math::addExact);

if (source.size() != 3 || joined.size() != 5
        || baseCents != 60000L || fanoutCents != 90000L) {
    throw new AssertionError("Join fan-out example changed");
}

boolean rejectedDuplicateProfile = false;
try {
    SafeEnrichment.uniqueProfiles(List.of(
        new CustomerProfile("KH01", "SILVER"),
        new CustomerProfile("KH01", "GOLD")
    ));
} catch (IllegalStateException expected) {
    rejectedDuplicateProfile = true;
}
if (!rejectedDuplicateProfile) {
    throw new AssertionError("Multiple profiles must be rejected");
}
```

Đoạn test đầu **chứng minh fan-out xảy ra** trong bài toán nhiều nhãn, không khẳng định `innerJoinMany` có lỗi. Đoạn thứ hai kiểm tra một hợp đồng **khác**: khi yêu cầu profile duy nhất, trùng khóa tham chiếu phải bị chặn. Sự phân biệt ấy rất quan trọng để không biến các bài kiểm thử thành quy tắc “mọi join phải giữ nguyên số dòng”.

## 14. Câu hỏi tự kiểm tra

1. Vì sao ba payment có tổng `60000 cent` lại tạo năm dòng với tổng `90000 cent` sau khi join nhãn?
2. Công thức `L(k)×R(k)` giải thích fan-out như thế nào? Inner join có thể làm số dòng giảm khi nào?
3. `COUNT(DISTINCT eventId)` sau join có đảm bảo `SUM(amount)` chính xác không? Vì sao?
4. Khi nào hai nhãn trên một khách là dữ liệu hợp lệ, và khi nào nhiều profile cùng khóa là lỗi?
5. Vì sao `SUM(DISTINCT amount)` hoặc `SELECT DISTINCT *` không sửa được mọi lỗi fan-out?
6. Muốn biết payment có thuộc nhóm VIP, tại sao `EXISTS` có thể phù hợp hơn join lấy tất cả nhãn?
7. Tại sao join SCD2 theo `customerId` mà không có khoảng hiệu lực có thể nhân dòng? Ranh giới `[from,to)` giúp gì?
8. Nếu inner join bỏ một event và nhân một event khác, tại sao tổng số dòng trước/sau vẫn có thể bằng nhau?
9. Khi một payment join với bảng nhiều nhãn, KPI doanh thu **theo từng nhãn** có thể cộng thành doanh thu toàn hệ thống không?
10. Với streaming/phân tán, điều gì xảy ra khi nhiều bản tham chiếu cùng key nằm trong state hoặc các worker dùng snapshot khác nhau?
11. Cần ghi metric và kiểm thử gì để phát hiện những thay đổi cardinality âm thầm khi bảng tham chiếu được cập nhật?

**Kết luận:** mỗi phép ghép là một quyết định về **grain và cardinality**. Đừng chỉ kiểm các cột đầu ra; hãy kiểm **một sự kiện nguồn khớp bao nhiêu dòng**, khóa có đủ namespace và thời gian hiệu lực không, và phép tổng hợp phía sau có còn dùng đúng đơn vị nghiệp vụ hay không. Khi thiết kế rõ join N:1, 1:N hoặc N:M, kiểm tra uniqueness/match coverage và đối soát từng event, pipeline sẽ tránh nhân doanh thu, đơn hàng và các chỉ số khác khi dữ liệu được làm giàu qua nhiều công đoạn.
