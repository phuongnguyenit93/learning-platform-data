# Từ yêu cầu nghiệp vụ đến kiểu dữ liệu và chữ ký hàm

Một thiết kế phần mềm tốt bắt đầu **trước khi viết vòng lặp, lambda hay Stream**. Bắt đầu bằng cách chuyển câu chuyện nghiệp vụ — thường chứa điều kiện, ngoại lệ, thời gian, dữ liệu thiếu và thao tác cập nhật — thành **những trạng thái có thể biểu diễn được bằng kiểu dữ liệu**, rồi thành **các hàm có chữ ký đủ rõ để suy luận và kiểm thử**.

Trong lập trình hàm (*Functional Programming, FP*), chữ ký hàm không chỉ là chỗ gõ tham số cho đúng kiểu. Nó là bản đồ của **đầu vào thực sự cần dùng**, **kết quả có thể nhận được** và **những tác dụng phụ được giữ bên ngoài**. Một chữ ký `calculate(int a, int b) → int` có thể hoạt động, nhưng không cho biết `a` là tiền, `b` là phần trăm, và kết quả khi hết hạn hoặc vượt hạn mức phải được diễn đạt thế nào. Thiết kế một `QuoteDecision decide(QuoteFacts facts)` tốt đòi hỏi nhiều lựa chọn có chủ đích hơn việc đổi mọi vòng lặp sang `map`.

Bài này thuộc chương **Đánh giá thiết kế** của module **FUNCTIONAL_PROGRAMMING**. Chúng ta sẽ đi từ một yêu cầu về **áp dụng mã ưu đãi vào đơn hàng** đến mô hình dữ liệu, quy tắc bất biến, kiểu kết quả và các chữ ký hàm. Qua ví dụ đó, ta thực hành cách phân biệt **quy tắc thuần khiết** với **đọc đồng hồ/database và ghi kết quả**, đồng thời dùng tư duy kiểu tích (*product types*), kiểu tổng (*sum types*), `Optional`, thiết kế theo hướng kết quả (*Result/Either*) và đánh đổi khi áp dụng FP trong Java.

**Quy ước:** Phần lớn ví dụ sử dụng **Java 8**. Một chương trình độc lập có thể biên dịch bằng Java 8 nằm ở phần 12. Các ví dụ `record`, `sealed` hoặc biểu thức gần với kiểu đại số ở phần sau được ghi rõ phiên bản hoặc chỉ mang tính mô hình. Trong bài, “pure” có nghĩa không quan sát dữ liệu mutable ngoài các giá trị đầu vào và không gây hiệu ứng bên ngoài, với hợp đồng tính toán đã xác định.

## Mục tiêu học tập

Sau khi hoàn thành, bạn có thể:

1. Phân tích một yêu cầu nghiệp vụ thành **dữ kiện, quy tắc, bất biến, trạng thái thất bại, quyết định và tác dụng phụ**.
2. Đánh giá vì sao `String`, `int`, `boolean` hoặc `Map<String,Object>` chưa chắc truyền đạt đầy đủ ý nghĩa miền nghiệp vụ.
3. Thiết kế **value object bất biến** có kiểm tra miền giá trị và mối quan hệ giữa các trường.
4. Phân biệt **kiểu tích** (*product*) với **kiểu tổng** (*sum*), lựa chọn `Optional`, `Decision`, `Result` phù hợp.
5. Thiết kế một chuỗi chữ ký từ **nguyên tắc nghiệp vụ → hàm thuần khiết → lệnh tác dụng phụ tại ranh giới**.
6. Biểu diễn thời gian, phiên bản cấu hình, quota và nguồn dữ liệu bằng **đầu vào tường minh**, không để lọt vào core dưới dạng global.
7. Phân biệt **dữ liệu không hợp lệ do lập trình viên** với **sự từ chối hợp lệ của nghiệp vụ** và **lỗi hạ tầng**.
8. Kiểm tra các luật về tổng tiền, chiết khấu, lỗi biên, bất biến đầu vào, thứ tự từ chối và nguy cơ cạnh tranh.
9. Nhận ra giới hạn của “type-driven design”: kiểu dữ liệu giúp tránh nhiều lỗi nhưng không tự bảo đảm transaction, quyền truy cập, hiệu năng hoặc exactly-once.
10. Thực hiện một bài đánh giá thiết kế có bảng tiêu chí, câu hỏi phản biện và lời giải.

## 1. Bắt đầu bằng câu chuyện nghiệp vụ, không bắt đầu bằng API

Giả sử nhóm sản phẩm đưa ra yêu cầu:

> Khi khách hàng áp dụng mã ưu đãi cho đơn hàng, chỉ chấp nhận khách hàng đang hoạt động, mã còn được bật và chưa hết hạn. Tổng tiền đơn hàng phải đạt mức tối thiểu, số lần sử dụng của khách chưa vượt hạn mức. Chiết khấu được tính theo tỷ lệ phần mười nghìn và bị giới hạn bởi mức trần. Mỗi báo giá phải giải thích được quy tắc và dữ liệu nào đã được sử dụng. Nếu không đủ điều kiện, hệ thống trả lý do thay vì âm thầm cho giá không giảm. Khi xác nhận, việc ghi nhận lượt dùng phải tránh vượt hạn mức do nhiều yêu cầu đồng thời.

Trong một câu có **ít nhất sáu nhóm thông tin**:

| Nhóm | Thông tin cần làm rõ |
|---|---|
| Đơn hàng | Mã đơn, khách, mã ưu đãi, tổng trước giảm |
| Khách hàng | Mã khách, trạng thái đang hoạt động |
| Chính sách | Mã ưu đãi, version, bật/tắt, ngưỡng, tỷ lệ, trần, hạn cuối |
| Lượt sử dụng | Khách và mã ưu đãi tương ứng, đã dùng bao nhiêu, giới hạn |
| Quy tắc tính | Đủ điều kiện khi nào, thứ tự kiểm tra, công thức làm tròn |
| Thực thi | Đọc dữ liệu nào, phát hành báo giá, kiểm tra lại và ghi lượt dùng ra sao |

Không nên vội viết:

```java
long calculateDiscount(String customer, String code, long total) {
    // đọc DB, gọi clock, tính tiền, cập nhật usage...
}
```

Chữ ký trên **không công bố** trạng thái khách, hạn mức, chính sách, mốc thời gian, nguyên nhân từ chối hoặc lỗi I/O. Nó khiến một loạt quyết định quan trọng phải dựa vào **đầu vào ẩn**.

### 1.1. Chia một câu thành các phát biểu có thể kiểm chứng

Từ yêu cầu, viết các quy tắc độc lập:

1. `customer.active == true`.
2. `coupon.enabled == true`.
3. `now <= coupon.expiresAt` — trong ví dụ này **đúng thời điểm hết hạn vẫn được dùng**, sau thời điểm đó thì bị từ chối.
4. `order.subtotalCents >= coupon.minimumSubtotalCents`.
5. `usage.usedCount < usage.allowedCount`.
6. `discount = min(floor(subtotal × basisPoints / 10_000), cap)`.
7. `payable = subtotal − discount` và không âm.
8. Một lần đánh giá trả **Approved(Quote)** hoặc **Rejected(Reason)**.
9. Báo giá mang `coupon.version` để có thể truy vết chính sách đã dùng.
10. “Đánh giá đủ điều kiện” **không đồng nghĩa** “đã ghi nhận sử dụng mã”.

Các dấu `>=` và `<` là một phần của **nghĩa vụ chính xác**. Đổi `>=` thành `>` không phải refactor vô hại.

### 1.2. Bốn loại câu hỏi cần hỏi trước khi đặt kiểu

**Giá trị:** “Mã ưu đãi là chuỗi tùy ý hay một giá trị đã được chuẩn hóa?”; “Tiền dùng `double` hay đơn vị nhỏ nhất nguyên?”.

**Trạng thái:** “Từ chối do hết hạn có khác mã không tồn tại?”; “Một báo giá có thể vừa được duyệt vừa bị từ chối không?”.

**Thời gian:** “Bao gồm đúng thời điểm `expiresAt` không?”; “Phiên bản chính sách có thể thay giữa kiểm tra và ghi?”.

**Tác dụng phụ:** “Tính báo giá có làm tăng số lần sử dụng không?”; “Nếu ghi thất bại hoặc hai request cùng đến thì hệ thống có làm gì?”.

Nếu thiếu thông tin, hãy **ghi giả định và giới hạn của thiết kế**, không bịa một hành vi rồi coi nó là yêu cầu đã được xác nhận.

## 2. Ma trận từ câu nghiệp vụ đến dữ liệu, hàm và kiểm thử

Một bảng chuyển đổi có ích hơn việc lập danh sách class theo cảm giác:

| Câu nghiệp vụ | Dữ kiện đầu vào | Hàm/quy tắc | Tình huống kiểm thử |
|---|---|---|---|
| Khách phải active | `CustomerSnapshot.active` | `isActive(customer)` | active và inactive |
| Mã phải bật | `CouponPolicy.enabled` | Kiểm tra `enabled` | enabled/disabled |
| Chưa hết hạn | `Instant now/expiresAt` | `!now.isAfter(expiresAt)` | trước/đúng/sau hạn |
| Đủ tổng tiền | `subtotal/minimum` | `subtotal >= minimum` | bằng ngưỡng, dưới một cent |
| Còn lượt | `usedCount/allowedCount` | `used < allowed` | 0, gần giới hạn, bằng giới hạn |
| Tính chiết khấu | `subtotal, bps, cap` | `calculateDiscount` | 0%, 100%, trần, làm tròn |
| Giải thích từ chối | `RejectReason` | `Rejected(reason)` | mỗi nhánh trả đúng lý do |
| Ghi lượt sử dụng an toàn | version/quota và storage | Adapter transaction | Hai request cạnh tranh |

Bảng phân biệt **logic có thể tính từ snapshot** với **hành động cần kiểm soát trạng thái sống**. Dù mọi phép tính thuần ở giữa đều đúng, hệ thống vẫn có thể sai nếu ghi nhận lượt sử dụng không nguyên tử.

### 2.1. Một quy tắc nghiệp vụ thường cần ba loại kiểm thử

Với “chưa hết hạn”:

- **Giá trị:** truyền `now` trước, bằng, sau `expiresAt`.
- **Ranh giới:** service có đọc Clock đúng lúc, dùng cùng `now` cho một lần quyết định không?
- **Tích hợp:** server và storage thống nhất định dạng/mốc thời gian; lưu và đọc không mất độ chính xác cần thiết.

Phần đầu có thể làm bằng pure function; hai phần sau phải kiểm soát **nguồn thời gian và hạ tầng**.

### 2.2. Không biến implementation thành đặc tả

Nếu đoạn mã cũ lỡ dùng `now.isBefore(expiresAt)`, đừng suy ra hợp đồng “hết hạn đúng thời điểm bằng”; hãy trở lại câu yêu cầu và **chốt chính sách**. Với bài này, ta chọn `now <= expiresAt` rõ ràng để tiện kiểm tra.

## 3. Phân loại danh từ, động từ và điều kiện

Một kỹ thuật đơn giản: đánh dấu **danh từ** có thể trở thành dữ liệu, **động từ** có thể trở thành hàm hoặc lệnh, **từ chỉ điều kiện** có thể trở thành predicate/nhánh kết quả.

```text
"Khách hàng [ACTIVE] áp dụng [mã ưu đãi] cho [đơn hàng],
 nếu [còn hạn], [đạt ngưỡng] và [còn lượt] thì
 [tính chiết khấu], sau đó [ghi nhận sử dụng] khi xác nhận."

Danh từ/value: Customer, CouponPolicy, OrderDraft, Usage, Instant
Điều kiện: active, enabled, notExpired, reachesMin, hasQuota
Tính toán: calculateDiscount, decideQuote
Hành động: readFacts, reserveOrRedeem, persist, publish
```

### 3.1. Không phải mọi danh từ đều cần một class riêng

`active` là boolean có thể đủ rõ **bên trong `CustomerSnapshot`** nếu nghiệp vụ chỉ cần trạng thái bật/tắt. Nếu trạng thái thực gồm `ACTIVE`, `SUSPENDED`, `CLOSED` cùng chuyển đổi riêng, một `enum` hoặc **sum type** có ý nghĩa hơn.

Tương tự, `version` có thể là `long` đã validate trong một policy; chưa nhất thiết cần `VersionRepositoryFactory` chỉ vì theo phong cách FP.

### 3.2. Không phải mọi động từ đều là pure function

`calculateDiscount` có thể thuần khiết. `redeemCoupon` ảnh hưởng hạn mức và hệ thống lưu trữ; nó là **command có tác dụng phụ**, cần hợp đồng riêng về transaction, lỗi và idempotency.

Thay đổi mục tiêu từ “mọi phương thức phải pure” sang “**phần tính toán thuần khiết, biên hiệu ứng tường minh**” thường đem lại thiết kế thực tế hơn.

## 4. Chọn kiểu để tránh nhầm ý nghĩa

Đoạn chữ ký sau có nhiều khả năng nhầm:

```java
long compute(long a, long b, int c, long d);
```

Không ai biết `a` là subtotal, `b` là cap, `c` là basis points hay `d` là ngưỡng. Có thể đặt tên:

```java
long discountCents(
        long subtotalCents,
        int basisPoints,
        long maximumDiscountCents
);
```

Tốt hơn nhưng vẫn có thể truyền ngược subtotal và cap, vì cả hai là `long`.

### 4.1. Primitive obsession là một tín hiệu, không phải tội lỗi tuyệt đối

Một `long` trong nội bộ hàm ngắn không nhất thiết có vấn đề. Nhưng ở ranh giới API quan trọng, nhiều tham số nguyên/cùng kiểu đại diện **đơn vị khác nhau** dễ tạo lỗi:

```java
// Lỗi biên dịch KHÔNG phát hiện khi đảo hai số long.
discountCents(capCents, 1_500, subtotalCents);
```

Có thể dùng value object:

```java
final class Cents {
    private final long value;

    Cents(long value) {
        if (value < 0L) {
            throw new IllegalArgumentException("Negative cents");
        }
        this.value = value;
    }

    long value() { return value; }
}
```

Nhưng cả subtotal và cap vẫn là `Cents`; để tránh đảo chúng cần **kiểu có vai trò riêng**, gói trong `CouponPolicy`, dùng builder có tên trường, hoặc chọn API nhận một **request value object**.

### 4.2. Chọn phép đo nhất quán

Bài này dùng **cent nguyên** để tránh việc lưu tiền trong `double` có sai số biểu diễn nhị phân. `basisPoints` nghĩa là **phần mười nghìn**:

\[
\operatorname{ratio}=\frac{\operatorname{basisPoints}}{10\,000}.
\]

Với `basisPoints=1_250` thì tỷ lệ là **12,5%**. Giới hạn hợp lệ `0..10_000` tương ứng 0% đến 100%. Đây là một **giả định nghiệp vụ** của ví dụ; chương trình khuyến mại thực có thể cho tỷ lệ cao hơn hoặc chính sách làm tròn khác.

### 4.3. Đơn vị nên xuất hiện trong tên hoặc kiểu

`discount` là tên mơ hồ; `discountCents` diễn đạt rõ đơn vị. `duration` cần có ngữ nghĩa giây, mili giây hay `Duration`. `expiresAt` nên là `Instant` nếu nói về một **mốc tuyệt đối**, thay vì `String` định dạng tùy ý.

### 4.4. Đừng dùng UUID nếu hợp đồng không cần UUID

ID có thể là `String` được validate theo định dạng miền dữ liệu; đổi mọi mã sang `UUID` không tự làm nghiệp vụ đúng hơn nếu mã thực chứa chữ cái, dấu gạch hoặc ID được phân bổ từ hệ thống ngoài. Chọn kiểu theo **hợp đồng thực tế**, không theo sở thích công nghệ.

## 5. Bất biến và “trạng thái không hợp lệ khó biểu diễn”

Một object chỉ là container dữ liệu nếu bất kỳ tổ hợp trường nào cũng có thể được tạo tùy ý:

```java
// Phản ví dụ:
class CouponPolicy {
    int basisPoints;
    long minimum;
    long cap;
    java.time.Instant expiresAt;
}
```

Nó cho phép `basisPoints = -500`, `minimum = -1`, `expiresAt = null`. Mọi hàm dùng nó phải tự đoán dữ liệu đã hợp lệ chưa.

### 5.1. Validate tại điểm tạo value object

```java
final class CouponPolicy {
    private final int basisPoints;
    private final long minimumSubtotalCents;
    private final long maximumDiscountCents;
    private final java.time.Instant expiresAt;

    CouponPolicy(
            int basisPoints, long minimum, long cap,
            java.time.Instant expiresAt
    ) {
        if (basisPoints < 0 || basisPoints > 10_000
                || minimum < 0L || cap < 0L) {
            throw new IllegalArgumentException("Invalid policy");
        }
        this.basisPoints = basisPoints;
        this.minimumSubtotalCents = minimum;
        this.maximumDiscountCents = cap;
        this.expiresAt = java.util.Objects.requireNonNull(
                expiresAt, "expiresAt");
    }
}
```

Constructor loại được nhiều trạng thái không hợp lệ **ngay khi dữ liệu đi vào miền nghiệp vụ**.

### 5.2. Phân biệt bất biến cục bộ với bất biến quan hệ

Một `UsageSnapshot` có `usedCount >= 0` và `allowedCount > 0`. Nhưng **hai giá trị riêng hợp lệ** chưa chứng minh chúng thuộc **đúng khách/mã ưu đãi đang đánh giá**.

Phải quyết định xem bất biến quan hệ được:

- Kiểm tra khi xây một `QuoteFacts` chứa tất cả các snapshot;
- Kiểm tra ở đầu hàm quyết định;
- Hay được bảo đảm bởi một bộ nạp dữ liệu có hợp đồng/truy vấn đủ chặt.

Không nên im lặng tính kết quả khi ghép quota của khách A với đơn của khách B.

### 5.3. Immutability phải đủ sâu cho dữ liệu được dùng

`final List<Line>` không bảo đảm các `Line` bất biến hoặc danh sách không bị thay đổi. Với một snapshot có collection, có thể cần **defensive copy** và các element value object. Trong ví dụ hoàn chỉnh, phần lớn dữ liệu là `String`, `Instant`, số nguyên và enum, không chứa mutable list, nên quy tắc bất biến dễ kiểm tra.

### 5.4. Validate một lần không có nghĩa bỏ kiểm tra nguồn ngoài

Dữ liệu chưa tin cậy ở HTTP/CSV/DB cần parse và validate trước khi tạo domain object. Nếu nguồn không hợp lệ, API nên báo lỗi đúng chỗ. Không nên bỏ một record sai bằng `filter` nếu hợp đồng yêu cầu phát hiện và giải thích.

## 6. Product type: các dữ kiện cần có cùng lúc

Một **product type** ghép nhiều dữ kiện mà tất cả đều tồn tại cùng lúc. Về mặt khái niệm:

\[
\mathrm{OrderDraft}
=\mathrm{OrderId}\times\mathrm{CustomerId}
\times\mathrm{CouponCode}\times\mathrm{Subtotal}.
\]

Trong Java, một class có các trường `final` là cách biểu diễn tự nhiên:

```java
final class OrderDraft {
    final String orderId;
    final String customerId;
    final String couponCode;
    final long subtotalCents;

    OrderDraft(
            String orderId, String customerId,
            String couponCode, long subtotalCents
    ) {
        // Validate theo hợp đồng tại đây.
        this.orderId = orderId;
        this.customerId = customerId;
        this.couponCode = couponCode;
        this.subtotalCents = subtotalCents;
    }
}
```

Đoạn rút gọn nêu **hình dạng dữ liệu**; chương trình ở phần 12 có constructor kiểm tra đầy đủ.

### 6.1. Vì sao đưa dữ kiện vào một value object?

So sánh hai chữ ký:

```java
Decision decide(
        String orderId, String customerId, String couponCode,
        long subtotalCents, boolean active, boolean enabled,
        int used, int allowed, int basisPoints, long min,
        long cap, Instant expiresAt, Instant now
);
```

và:

```java
QuoteDecision decide(
        OrderDraft order,
        CustomerSnapshot customer,
        CouponPolicy coupon,
        UsageSnapshot usage,
        Instant now
);
```

Chữ ký thứ hai thể hiện những **nhóm dữ kiện có ý nghĩa**, giúp kiểm tra bất biến của từng nhóm và tăng khả năng đọc. Số tham số giảm là hệ quả tốt, nhưng mục tiêu chính là **giữ đúng quan hệ miền dữ liệu**.

### 6.2. Phân biệt snapshot với entity sống

`CustomerSnapshot` là dữ kiện khách tại một lần đọc. `CustomerRepository` có thể đọc phiên bản mới hơn ở lần sau. Khi hàm `decide` nhận snapshot bất biến, kết quả được quyết định theo **snapshot ấy**, không tự đọc trạng thái sống.

### 6.3. Product type không đồng nghĩa lưu mọi thứ trong một context lớn

`Map<String,Object> context` có thể giảm số tham số nhưng mất kiểm tra kiểu và hợp đồng tên trường. Value object nên có **phạm vi và trách nhiệm rõ**, thay vì túi dữ liệu chứa clock, session, repository, HTTP client và hàng trăm trường tùy ý.

## 7. Sum type: mỗi lần đánh giá chỉ thuộc một nhánh kết quả

Yêu cầu nói **“duyệt hoặc từ chối với lý do”**. Đó không phải một đối tượng có ba trường tự do:

```java
// Phản ví dụ: cho phép các trạng thái vô nghĩa.
class WeakDecision {
    boolean approved;
    Quote quote;           // Có thể null.
    String rejectionReason; // Có thể null.
}
```

Object này có thể `approved=true` nhưng `quote=null` và `rejectionReason="expired"`. Người gọi phải kiểm tra nhiều tổ hợp vô nghĩa.

### 7.1. Kiểu tổng ở mức mô hình

\[
\mathrm{QuoteDecision}
=\mathrm{Approved}(\mathrm{Quote})
\;|\;
\mathrm{Rejected}(\mathrm{RejectReason}).
\]

Khi đó:

- `Approved` **luôn mang một Quote**.
- `Rejected` **luôn mang một lý do**.
- Không có đối tượng thuộc cả hai nhánh cùng lúc trong mô hình này.

Java 8 có thể dùng interface và hai lớp triển khai:

```java
interface QuoteDecision {}

final class Approved implements QuoteDecision {
    final Quote quote;
    Approved(Quote quote) {
        this.quote = java.util.Objects.requireNonNull(quote);
    }
}

final class Rejected implements QuoteDecision {
    final RejectReason reason;
    Rejected(RejectReason reason) {
        this.reason = java.util.Objects.requireNonNull(reason);
    }
}
```

`Quote` và `RejectReason` là các kiểu miền sẽ được định nghĩa ở phần 12.

### 7.2. Rủi ro Java 8 interface không sealed

Một `interface` Java 8 không ngăn các lớp khác triển khai, trừ khi giới hạn quyền truy cập và tổ chức module phù hợp. Do đó mẫu trên **diễn đạt ý tưởng sum type**, nhưng compiler Java 8 chưa bảo đảm kiểu chỉ có đúng hai nhánh một cách toàn diện như `sealed` của Java 17+.

Ở chương trình độc lập, ta dùng một `interface` có các lớp kết quả được định nghĩa rõ; caller vẫn phải xử lý một nhánh không mong đợi nếu ranh giới API cho phép kiểu con khác xuất hiện.

### 7.3. Khi từ chối nhiều lý do cùng lúc thì sao?

Một thiết kế chỉ có `Rejected(reason)` chọn **một lý do đầu tiên theo thứ tự kiểm tra**. Nếu UI muốn hiển thị **toàn bộ lý do**, thiết kế có thể đổi thành:

```text
Rejected(nonEmptyList<RejectReason>)
```

và hàm phải **thu thập tất cả vi phạm** (có thể dùng mô hình validation/applicative). Đây là quyết định về **hợp đồng đầu ra**, không chỉ là thay một List vào enum. Cần định nghĩa việc có nên tiếp tục kiểm tra các điều kiện có thể gây lỗi hoặc tiêu tốn I/O hay không.

## 8. `Optional`, `Result`, exception và quyết định nghiệp vụ

Bốn hình thức này thể hiện **những ý nghĩa khác nhau**:

| Tình huống | Biểu diễn thường phù hợp | Giải thích |
|---|---|---|
| Có thể không có khách trong repository | `Optional<CustomerSnapshot>` | Không tìm thấy là trạng thái bình thường nếu hợp đồng như vậy |
| Mã ưu đãi tồn tại nhưng hết hạn | `Rejected(EXPIRED)` | Một quyết định nghiệp vụ cần giải thích |
| Một bản ghi từ API có giá âm | Lỗi parse/validation hoặc `Result<Valid,Error>` | Đầu vào không hợp lệ, không phải “không đủ điều kiện” |
| Database timeout | Lỗi hạ tầng có nhãn/exception | Không phải `Optional.empty()` |
| Lỗi lập trình ghép customer/quota sai ID | `IllegalArgumentException`/violation rõ | Vi phạm tiền điều kiện của pure core |
| Giá trị đã duyệt | `Approved(Quote)` | Mang kết quả có ý nghĩa |

### 8.1. `Optional.empty()` không phải “mọi loại thất bại”

Nếu repository trả `Optional.empty()` khi **không tìm thấy**, điều đó rõ. Nhưng nếu adapter bắt tất cả timeout rồi trả empty, caller có thể hiểu nhầm **khách không tồn tại**. Từ đầu nên phân biệt **not found** với **service unavailable**.

### 8.2. `Result<T,E>` không phải kiểu chuẩn Java 8

Nhiều thư viện FP có `Either` hoặc `Result`. Java 8 chuẩn có `Optional`, exception và các interface hàm, nhưng **không có generic `Result<T,E>` chuẩn**. Nếu dùng Result, cần tự định nghĩa hoặc chọn thư viện có hợp đồng phù hợp.

### 8.3. Không dùng exception cho mọi nhánh thường lệ

“Khách đã dùng hết lượt” là một kết quả dự kiến, có thể trả `Rejected(USAGE_LIMIT_REACHED)`; không nhất thiết phải ném `IllegalStateException`. Trái lại, “subtotal âm” là **input vi phạm bất biến của OrderDraft**, nên constructor có thể từ chối ngay.

### 8.4. Một quy tắc phân loại lỗi

Tự hỏi:

1. **Người dùng có thể hợp lệ gặp trạng thái này?** Nếu có, xem nó là nhánh kết quả nghiệp vụ.
2. **Nguồn dữ liệu có sai hợp đồng không?** Báo validation/integration error có thông tin.
3. **Một hạ tầng có thất bại không?** Giữ lỗi hạ tầng và chính sách retry/timeout riêng.
4. **Lập trình viên vi phạm tiền điều kiện?** Fail fast, không che bằng kết quả “không đủ điều kiện”.

Một kiểu kết quả tốt giúp người gọi **không phải đoán**.

## 9. Từ động từ nghiệp vụ đến chữ ký hàm có thể suy luận

Một chuỗi chức năng hợp lý có thể là:

```text
request / external state
         |
         v
  [read + validate]
         |
         v
   QuoteFacts (snapshot)
         |
         v
   decideQuote(facts)
         |
         +--> Rejected(reason)
         |
         +--> Approved(quote)
                     |
                     v
             [commit/redeem]
             transaction + I/O
```

### 9.1. Những chữ ký cốt lõi

```java
static QuoteDecision decideQuote(
        OrderDraft order,
        CustomerSnapshot customer,
        CouponPolicy coupon,
        UsageSnapshot usage,
        Instant now
);

static long calculateDiscountCents(
        long subtotalCents,
        int basisPoints,
        long capCents
);
```

Hai hàm trên có thể là **pure** khi đầu vào bất biến, thuật toán xác định và không đọc I/O.

### 9.2. Chữ ký của shell khác core

```java
interface CustomerRepository {
    CustomerSnapshot load(String customerId);
}

interface CouponRepository {
    CouponPolicy load(String couponCode);
}

interface UsageRepository {
    UsageSnapshot load(String customerId, String couponCode);
}
```

Trong snippet này `load` là thao tác ngoài: cần hợp đồng về **not-found, lỗi hạ tầng và nhất quán**. Việc viết interface không tự làm những phép đọc này thuần khiết.

Một shell có thể:

```java
CustomerSnapshot customer = customerRepo.load(order.customerId());
CouponPolicy coupon = couponRepo.load(order.couponCode());
UsageSnapshot usage = usageRepo.load(
        order.customerId(), order.couponCode());
Instant now = clock.instant();

QuoteDecision decision = decideQuote(
        order, customer, coupon, usage, now);
```

Đây là **mã minh họa điều phối**, với repository và getter được ứng dụng cung cấp; không nằm trong chương trình độc lập của phần 12. Shell phải xử lý khi không tìm thấy dữ liệu hoặc gặp lỗi **trước khi** gọi core, theo hợp đồng rõ.

### 9.3. Đầu vào nào nên được truyền tường minh?

Nếu một quy tắc dùng:

- **Giờ hiện tại:** truyền `Instant now` vào core, tiêm `Clock` ở shell.
- **Chính sách:** truyền `CouponPolicy` có version, không đọc `static currentCoupon`.
- **Hạn mức:** truyền `UsageSnapshot` đã được lấy theo khóa phù hợp.
- **Tỷ giá:** nếu có chuyển đổi tiền, truyền snapshot tỷ giá, đơn vị và quy tắc làm tròn.
- **Locale để hiển thị:** truyền `Locale` vào hàm format (không nhầm với thuật toán tính tiền).

Đưa thông tin vào input làm **đường phụ thuộc được công bố**, nhưng không có nghĩa **tất cả dữ liệu trở thành mới nhất hoặc nhất quán đa nguồn**. Shell vẫn chịu trách nhiệm chọn snapshot phù hợp.

### 9.4. Hãy đặt tên theo quyết định, không theo kỹ thuật

`decideQuote`, `calculateDiscountCents` và `reserveCouponUsage` truyền đạt ý nghĩa rõ hơn `processData`, `handle` hoặc `executeFunction`. Tên nên nói đến **ngữ nghĩa nghiệp vụ** trong khi kiểu diễn đạt **cấu trúc thông tin**.

## 10. Thiết kế kết quả Approved và Rejected

Một quyết định được duyệt không chỉ là con số discount:

```text
Approved(
    Quote {
        orderId,
        customerId,
        couponCode,
        policyVersion,
        subtotalCents,
        discountCents,
        payableCents
    }
)
```

Kết quả mang đủ dữ liệu để caller biết **báo giá áp dụng cho ai, đơn nào, phiên bản nào**. Nếu cần đầy đủ bằng chứng audit, có thể bổ sung `evaluatedAt` hoặc `factsVersion` có ý nghĩa.

### 10.1. Các luật cơ bản của Quote

Trong miền số không âm của bài:

\[
0\leq discount\leq subtotal
\]

\[
payable=subtotal-discount
\]

\[
discount\leq coupon.maximumDiscountCents.
\]

Vì basis points bị giới hạn trong `0..10_000`, giảm theo tỷ lệ chưa vượt tổng tiền; sau áp cap cũng không vượt. Một constructor `Quote` có thể kiểm tra các luật ấy nếu đối tượng có thể được tạo từ nhiều nơi.

### 10.2. Chọn thứ tự từ chối một cách công khai

Một đơn hàng có thể đồng thời vi phạm **nhiều điều kiện**. Ví dụ khách inactive **và** mã hết hạn. Nếu output là **một `RejectReason`**, cần quy tắc ưu tiên.

Trong chương trình phần 12, ta chọn:

1. `CUSTOMER_INACTIVE`.
2. `COUPON_DISABLED`.
3. `COUPON_EXPIRED`.
4. `BELOW_MINIMUM`.
5. `USAGE_LIMIT_REACHED`.

Đó là một **quyết định minh họa cho tính deterministic**, không phải thứ tự chuẩn của mọi hệ thống. Nếu sản phẩm muốn ưu tiên lý do khác, phải sửa đặc tả và test, không chỉ đảo các câu `if` cho đẹp.

### 10.3. Lý do từ chối không phải thông điệp hiển thị

`enum RejectReason` nên mang **mã có nghĩa ổn định**; tầng UI chuyển nó thành thông điệp bằng ngôn ngữ phù hợp. Tránh đặt logic nghiệp vụ phụ thuộc nội dung tiếng Việt của một chuỗi thông báo sẽ được dịch hoặc chỉnh sửa.

### 10.4. Không trả “0 discount” khi phải từ chối

`discount=0` có thể là một báo giá được duyệt với **tỷ lệ khuyến mại 0%** hoặc một đơn hàng hợp lệ không giảm. Nó **không tương đương** với “mã hết hạn”, “hết lượt” hay “không đủ ngưỡng”. Chính vì vậy ta cần **sum type**.

## 11. Công thức chiết khấu: kiểu và làm tròn là một phần yêu cầu

Với giá trị cent nguyên và basis points:

\[
rawDiscount=
\left\lfloor
\frac{subtotalCents\times basisPoints}{10\,000}
\right\rfloor.
\]

Sau đó:

\[
discountCents=\min(rawDiscount,\ maximumDiscountCents).
\]

Trong ví dụ, ta **làm tròn xuống số cent** sau khi tính tỷ lệ, rồi áp mức trần. Đây là một chính sách cụ thể. Nếu hệ thống yêu cầu *half-up*, *banker's rounding*, nhiều dòng hàng hoặc phân bổ giảm giá từng mặt hàng, thuật toán và dữ liệu cần thay đổi.

### 11.1. Không nhân trực tiếp `long` khi có thể tràn

```java
// Phản ví dụ cho miền rất lớn:
long raw = subtotalCents * basisPoints / 10_000L;
```

`subtotalCents` có thể hợp lệ trong miền `long` nhưng tích với `basisPoints` (tối đa 10.000) bị tràn trước khi chia. Kết quả có thể sai mà không có exception.

### 11.2. Một cách tính an toàn theo miền của bài

```java
java.math.BigInteger raw =
        java.math.BigInteger.valueOf(subtotalCents)
                .multiply(java.math.BigInteger.valueOf(
                        basisPoints))
                .divide(java.math.BigInteger.valueOf(10_000L));

long discount = raw.min(
        java.math.BigInteger.valueOf(capCents))
        .longValueExact();
```

Với `subtotalCents >= 0`, `basisPoints ∈ [0,10_000]` và `capCents >= 0`, `rawDiscount <= subtotalCents`, nên kết quả cuối biểu diễn được bằng `long`. `BigInteger` ở đây giúp **tránh tràn tích trung gian**; không khẳng định đây là cách nhanh nhất trong mọi môi trường.

### 11.3. Vì sao `BigDecimal` không bắt buộc trong ví dụ?

Vì ta **đã chọn** biểu diễn cent nguyên và tỷ lệ theo basis points, phép tính trên `BigInteger` rồi chia nguyên có quy tắc làm tròn cụ thể. Trong bài toán có nhiều loại tiền tệ, giá với nhiều chữ số thập phân, thuế nhiều lớp hoặc chính sách làm tròn phức tạp, `BigDecimal` và kiểu `Money(currency,amount)` có thể phù hợp hơn.

**Không nên lấy sự tiện lợi của một ví dụ thay thế việc chốt quy tắc tiền tệ thật.**

## 12. Chương trình Java 8 hoàn chỉnh: từ snapshot đến quyết định

Đoạn sau minh họa **phần lõi đánh giá đã có dữ kiện đầy đủ**. Nó cố ý không chứa repository, gateway hoặc clock thật, vì nhiệm vụ là thiết kế **value objects và chữ ký hàm thuần khiết**.

Lưu mã thành một tệp **`CouponDesignDemo.java`**, có thể biên dịch bằng Java 8:

```java
import java.math.BigInteger;
import java.time.Instant;
import java.util.Objects;

public final class CouponDesignDemo {
    private CouponDesignDemo() {}

    static String requiredCode(String value, String field) {
        Objects.requireNonNull(value, field);
        if (value.trim().isEmpty()) {
            throw new IllegalArgumentException(
                    field + " must not be blank");
        }
        return value;
    }

    static final class OrderDraft {
        final String orderId;
        final String customerId;
        final String couponCode;
        final long subtotalCents;

        OrderDraft(
                String orderId, String customerId,
                String couponCode, long subtotalCents
        ) {
            this.orderId = requiredCode(orderId, "orderId");
            this.customerId = requiredCode(
                    customerId, "customerId");
            this.couponCode = requiredCode(
                    couponCode, "couponCode");
            if (subtotalCents < 0L) {
                throw new IllegalArgumentException(
                        "subtotalCents must be nonnegative");
            }
            this.subtotalCents = subtotalCents;
        }
    }

    static final class CustomerSnapshot {
        final String customerId;
        final boolean active;

        CustomerSnapshot(String customerId, boolean active) {
            this.customerId = requiredCode(
                    customerId, "customerId");
            this.active = active;
        }
    }

    static final class CouponPolicy {
        final String code;
        final long version;
        final boolean enabled;
        final long minimumSubtotalCents;
        final int discountBasisPoints;
        final long maximumDiscountCents;
        final Instant expiresAt;

        CouponPolicy(
                String code,
                long version,
                boolean enabled,
                long minimumSubtotalCents,
                int discountBasisPoints,
                long maximumDiscountCents,
                Instant expiresAt
        ) {
            this.code = requiredCode(code, "couponCode");
            if (version <= 0L
                    || minimumSubtotalCents < 0L
                    || discountBasisPoints < 0
                    || discountBasisPoints > 10_000
                    || maximumDiscountCents < 0L) {
                throw new IllegalArgumentException(
                        "Invalid coupon policy");
            }
            this.version = version;
            this.enabled = enabled;
            this.minimumSubtotalCents = minimumSubtotalCents;
            this.discountBasisPoints = discountBasisPoints;
            this.maximumDiscountCents = maximumDiscountCents;
            this.expiresAt = Objects.requireNonNull(
                    expiresAt, "expiresAt");
        }
    }

    static final class UsageSnapshot {
        final String customerId;
        final String couponCode;
        final int usedCount;
        final int allowedCount;

        UsageSnapshot(
                String customerId, String couponCode,
                int usedCount, int allowedCount
        ) {
            this.customerId = requiredCode(
                    customerId, "customerId");
            this.couponCode = requiredCode(
                    couponCode, "couponCode");
            if (usedCount < 0 || allowedCount <= 0) {
                throw new IllegalArgumentException(
                        "Invalid usage counters");
            }
            this.usedCount = usedCount;
            this.allowedCount = allowedCount;
        }
    }

    enum RejectReason {
        CUSTOMER_INACTIVE,
        COUPON_DISABLED,
        COUPON_EXPIRED,
        BELOW_MINIMUM,
        USAGE_LIMIT_REACHED
    }

    // Java 8: mô phỏng sum type qua interface và hai lớp.
    interface QuoteDecision {}

    static final class Quote {
        final String orderId;
        final String customerId;
        final String couponCode;
        final long policyVersion;
        final long subtotalCents;
        final long discountCents;
        final long payableCents;

        Quote(
                String orderId,
                String customerId,
                String couponCode,
                long policyVersion,
                long subtotalCents,
                long discountCents
        ) {
            this.orderId = requiredCode(orderId, "orderId");
            this.customerId = requiredCode(
                    customerId, "customerId");
            this.couponCode = requiredCode(
                    couponCode, "couponCode");
            if (policyVersion <= 0L
                    || subtotalCents < 0L
                    || discountCents < 0L
                    || discountCents > subtotalCents) {
                throw new IllegalArgumentException("Invalid quote");
            }
            this.policyVersion = policyVersion;
            this.subtotalCents = subtotalCents;
            this.discountCents = discountCents;
            this.payableCents = Math.subtractExact(
                    subtotalCents, discountCents);
        }
    }

    static final class Approved implements QuoteDecision {
        final Quote quote;

        Approved(Quote quote) {
            this.quote = Objects.requireNonNull(
                    quote, "quote");
        }
    }

    static final class Rejected implements QuoteDecision {
        final RejectReason reason;

        Rejected(RejectReason reason) {
            this.reason = Objects.requireNonNull(
                    reason, "reason");
        }
    }

    // Hàm thuần: dùng BigInteger để không tràn tích trung gian.
    static long calculateDiscountCents(
            long subtotalCents,
            int basisPoints,
            long capCents
    ) {
        if (subtotalCents < 0L || basisPoints < 0
                || basisPoints > 10_000 || capCents < 0L) {
            throw new IllegalArgumentException(
                    "Invalid discount parameters");
        }

        BigInteger raw = BigInteger.valueOf(subtotalCents)
                .multiply(BigInteger.valueOf(basisPoints))
                .divide(BigInteger.valueOf(10_000L));

        return raw.min(BigInteger.valueOf(capCents))
                .longValueExact();
    }

    // Pure core: không đọc clock, database hay random.
    static QuoteDecision decideQuote(
            OrderDraft order,
            CustomerSnapshot customer,
            CouponPolicy coupon,
            UsageSnapshot usage,
            Instant now
    ) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(customer, "customer");
        Objects.requireNonNull(coupon, "coupon");
        Objects.requireNonNull(usage, "usage");
        Objects.requireNonNull(now, "now");

        // Phát hiện ghép sai snapshot:
        // đây là lỗi dữ liệu/integration, KHÔNG phải từ chối ưu đãi.
        if (!order.customerId.equals(customer.customerId)
                || !order.customerId.equals(usage.customerId)
                || !order.couponCode.equals(coupon.code)
                || !order.couponCode.equals(usage.couponCode)) {
            throw new IllegalArgumentException(
                    "Mismatched snapshot identity");
        }

        // Thứ tự từ chối đã được xác định trong đặc tả.
        if (!customer.active) {
            return new Rejected(
                    RejectReason.CUSTOMER_INACTIVE);
        }
        if (!coupon.enabled) {
            return new Rejected(
                    RejectReason.COUPON_DISABLED);
        }
        if (now.isAfter(coupon.expiresAt)) {
            return new Rejected(
                    RejectReason.COUPON_EXPIRED);
        }
        if (order.subtotalCents
                < coupon.minimumSubtotalCents) {
            return new Rejected(
                    RejectReason.BELOW_MINIMUM);
        }
        if (usage.usedCount >= usage.allowedCount) {
            return new Rejected(
                    RejectReason.USAGE_LIMIT_REACHED);
        }

        long discount = calculateDiscountCents(
                order.subtotalCents,
                coupon.discountBasisPoints,
                coupon.maximumDiscountCents);

        return new Approved(new Quote(
                order.orderId,
                order.customerId,
                order.couponCode,
                coupon.version,
                order.subtotalCents,
                discount
        ));
    }

    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    static Quote expectApproved(
            QuoteDecision decision, String label
    ) {
        check(decision instanceof Approved,
                label + ": expected Approved");
        return ((Approved) decision).quote;
    }

    static void expectRejected(
            QuoteDecision decision,
            RejectReason expected,
            String label
    ) {
        check(decision instanceof Rejected,
                label + ": expected Rejected");
        check(((Rejected) decision).reason == expected,
                label + ": wrong rejection reason");
    }

    public static void main(String[] args) {
        Instant now = Instant.parse(
                "2026-12-01T09:00:00Z");
        Instant end = Instant.parse(
                "2026-12-31T23:59:59Z");

        OrderDraft order = new OrderDraft(
                "O-77", "C-01", "SALE25", 29_999L);
        CustomerSnapshot active = new CustomerSnapshot(
                "C-01", true);
        CouponPolicy coupon = new CouponPolicy(
                "SALE25", 3L, true,
                20_000L, 1_250, 3_000L, end);
        UsageSnapshot usage = new UsageSnapshot(
                "C-01", "SALE25", 1, 2);

        Quote quote = expectApproved(decideQuote(
                order, active, coupon, usage, now),
                "Happy path");

        // floor(29999 * 1250 / 10000) = 3749,
        // áp trần 3000 nên payable = 26999.
        check(quote.discountCents == 3_000L,
                "Capped discount");
        check(quote.payableCents == 26_999L,
                "Payable cents");
        check(quote.policyVersion == 3L,
                "Policy version must be recorded");
        check(quote.orderId.equals("O-77"),
                "Order identity");

        // Đúng expiresAt vẫn đủ điều kiện.
        expectApproved(decideQuote(
                order, active, coupon, usage, end),
                "Exactly at expiry");
        expectRejected(decideQuote(
                order, active, coupon, usage,
                end.plusNanos(1)),
                RejectReason.COUPON_EXPIRED,
                "After expiry");

        expectRejected(decideQuote(
                order, new CustomerSnapshot("C-01", false),
                coupon, usage, now),
                RejectReason.CUSTOMER_INACTIVE,
                "Inactive");

        expectRejected(decideQuote(
                order, active,
                new CouponPolicy("SALE25", 4L, false,
                        20_000L, 1_250, 3_000L, end),
                usage, now),
                RejectReason.COUPON_DISABLED,
                "Disabled");

        expectRejected(decideQuote(
                new OrderDraft("O-78", "C-01",
                        "SALE25", 19_999L),
                active, coupon, usage, now),
                RejectReason.BELOW_MINIMUM,
                "Below minimum");

        expectRejected(decideQuote(
                order, active, coupon,
                new UsageSnapshot("C-01", "SALE25", 2, 2),
                now),
                RejectReason.USAGE_LIMIT_REACHED,
                "Exhausted quota");

        // Khi vi phạm nhiều điều kiện, thứ tự từ chối
        // đã định nghĩa ưu tiên CUSTOMER_INACTIVE.
        expectRejected(decideQuote(
                order, new CustomerSnapshot("C-01", false),
                coupon, usage, end.plusNanos(1)),
                RejectReason.CUSTOMER_INACTIVE,
                "Rejection precedence");

        // Hai snapshot ghép sai ID phải bị từ chối ở mức
        // tiền điều kiện, không biến thành "hết lượt".
        boolean identityError = false;
        try {
            decideQuote(order, active, coupon,
                    new UsageSnapshot(
                            "C-99", "SALE25", 0, 2),
                    now);
        } catch (IllegalArgumentException expected) {
            identityError = true;
        }
        check(identityError, "Mismatched IDs must fail");

        // Kiểm tra việc tránh overflow trong tích trung gian.
        check(calculateDiscountCents(
                        Long.MAX_VALUE, 10_000,
                        Long.MAX_VALUE)
                        == Long.MAX_VALUE,
                "Large exact discount");
        check(calculateDiscountCents(
                        10_001L, 1_250,
                        Long.MAX_VALUE)
                        == 1_250L,
                "Floor to whole cents");

        // Cùng giá trị input cho cùng dữ liệu báo giá,
        // không đòi cùng tham chiếu object.
        Quote repeated = expectApproved(decideQuote(
                order, active, coupon, usage, now),
                "Repeat");
        check(repeated.discountCents == quote.discountCents
                && repeated.payableCents == quote.payableCents
                && repeated.policyVersion == quote.policyVersion,
                "Pure computation should repeat");

        System.out.println(
                "PASS: quote decision; discount="
                        + quote.discountCents
                        + ", due=" + quote.payableCents);
    }
}
```

### 12.1. Chạy ví dụ

```bash
javac -encoding UTF-8 CouponDesignDemo.java
java CouponDesignDemo
```

Đầu ra khi các kiểm tra trong `main` thành công:

```text
PASS: quote decision; discount=3000, due=26999
```

Chương trình không cần mạng, database, đồng hồ thật hoặc thư viện kiểm thử. Nó chỉ thực hiện **phép tính trên các snapshot truyền vào**, sau đó in một dòng từ `main` (không phải bên trong pure core).

### 12.2. Những giả thiết thực sự bảo đảm kết quả ổn định

- Các object đầu vào có **trường `final`** và chỉ chứa các giá trị có hợp đồng bất biến.
- `now` được truyền dưới dạng `Instant` thay vì đọc đồng hồ trong `decideQuote`.
- Tỷ lệ giảm, ngưỡng và trần được validate khi tạo `CouponPolicy`.
- `decideQuote` không ghi trạng thái ngoài, không dùng random hoặc I/O.
- `Quote` được tạo mới cho mỗi lần đánh giá; không có cache mutable dùng chung.
- Mối quan hệ ID giữa đơn hàng, khách và quota được kiểm tra tường minh.

**Lưu ý:** Hai lần gọi có thể trả **hai đối tượng `Quote` khác identity** nhưng bằng nhau về các trường nghiệp vụ. Purity không có nghĩa cache cùng tham chiếu object.

### 12.3. Một thiết kế “không có trạng thái bất hợp lệ” tuyệt đối?

Không. Java 8 `QuoteDecision` là interface và các class vẫn có thể có giới hạn về đóng kín hệ kiểu. Constructor của `Quote` validate các bất biến chính, nhưng chương trình không chứng minh tính hợp lệ của **mọi snapshot từ database** hay transaction ghi lượt dùng. Cách đánh giá đúng là “**giảm nhiều trạng thái sai và làm hợp đồng có thể kiểm tra**”, không phải “không thể có bug”.

### 12.4. Vì sao kiểm tra ID ghép sai lại ném exception?

Vì trong ví dụ, caller đã công bố rằng `customer`/`usage` là **những snapshot thuộc đúng đơn và mã ưu đãi đang được đánh giá**. Nếu một bộ nạp dữ liệu truyền quota của khách khác, đó là **lỗi ghép dữ liệu/vi phạm tiền điều kiện**, không phải khách dùng hết lượt.

Một API đối diện trực tiếp request chưa tin cậy có thể chọn **Result có lỗi validation** thay vì ném exception, nhưng phải giữ sự phân biệt giữa **input sai** và **từ chối hợp lệ**.

### 12.5. Thứ tự từ chối là một quyết định nhìn thấy được

`decideQuote` kiểm tra `CUSTOMER_INACTIVE` trước `COUPON_EXPIRED`. Điều này làm **lý do trả về có thể dự đoán** khi nhiều điều kiện cùng sai. Nếu sản phẩm đổi thứ tự ưu tiên hoặc đòi trả tất cả lý do, cần sửa cả kiểu kết quả, logic và test tương ứng.

### 12.6. Lưu version không có nghĩa đã lưu giao dịch

`Quote.policyVersion` cho biết chính sách được dùng **trong lần tính**. Nó chưa bảo đảm lúc áp dụng mã thực sự vào đơn hàng, dữ liệu hạn mức và policy vẫn còn hiệu lực. Điều đó thuộc bước thực thi tại ranh giới được phân tích sau.

## 13. Từ pure decision đến hành động an toàn

Sau khi `decideQuote` trả `Approved(Quote)`, hệ thống thực phải quyết định làm gì tiếp. Một quy trình nguy hiểm:

```text
Request A: đọc used=1, allowed=2
Request B: đọc used=1, allowed=2
Request A: decide -> Approved
Request B: decide -> Approved
Request A: ghi used=2
Request B: ghi used=2 / hoặc tăng lên 3
```

Tùy cách cập nhật, kết quả là **mất cập nhật** hoặc **vượt hạn mức**. Hai lần gọi pure function đều đúng với snapshot `used=1`, nhưng **hành động sử dụng mã** chưa an toàn.

### 13.1. Phân biệt “đề xuất” và “cam kết”

```text
decideQuote(facts) -> Approved(Quote)
                         |
                         v
              tryCommitQuote(Quote,...)
                         |
             +-----------+-----------+
             |                       |
        Committed(...)         Conflict / Rejected
```

`Approved` ở pure core là **quyết định tại một snapshot**, không phải bằng chứng không thể thay đổi rằng việc ghi đã thành công.

### 13.2. Chữ ký thao tác ghi cần diễn đạt trạng thái cạnh tranh

Ở mức thiết kế:

```java
interface CouponRedemptionPort {
    CommitResult tryCommit(
            Quote quote, long expectedUsageVersion,
            String idempotencyKey);
}
```

Đây là **chữ ký mô hình**, các kiểu `CommitResult` và version token do ứng dụng phải định nghĩa theo giao thức hạ tầng thực. Nó nhắc caller rằng bước ghi **có thể bị xung đột** và cần xử lý theo kết quả.

Trong cơ sở dữ liệu, có thể dùng transaction, conditional update/unique constraint, row locking hoặc kỹ thuật phù hợp. **Quan trọng:** kiểm tra version/usage và cập nhật phải được thực thi **nguyên tử tại storage**; chỉ dùng `if` trong Java rồi gửi một câu UPDATE riêng không giải quyết race.

### 13.3. Idempotency và retry

Nếu khách bấm xác nhận hai lần hoặc client retry vì timeout, cần biết hai yêu cầu có phải **cùng một thao tác logic** không. Một `idempotencyKey` ổn định có thể giúp xác định lại yêu cầu, nhưng **khóa ổn định tự nó không ngăn ghi trùng**; adapter/storage phải thực thi idempotency.

Khi timeout xảy ra, phía nhận **có thể đã commit** dù caller không nhận được phản hồi. Vì vậy không được diễn giải mọi lỗi I/O thành “chưa ghi gì”.

### 13.4. Phiên bản chính sách khi commit

Nếu policy đã đổi từ version 3 sang 4 sau khi tạo Quote, cần quyết định:

- **Giữ giá đã báo** trong một thời hạn có hợp đồng?
- **Từ chối và yêu cầu tính lại** khi version thay đổi?
- **Chấp nhận snapshot cũ** vì khách đã được “reserve” quyền dùng trước?

Đây là yêu cầu sản phẩm và tính nhất quán, không có lựa chọn tự động đúng cho mọi hệ thống.

### 13.5. Pure core giúp điều gì?

Nó khiến phần tính toán dễ:

- Lặp lại với input cố định.
- Kiểm tra tất cả ranh giới số học.
- Xác định chính sách nào đã được dùng.
- Tách lý do từ chối nghiệp vụ khỏi lỗi storage.
- Suy luận về những kết quả có thể xảy ra **trước khi tác dụng phụ**.

Nó **không** thay thế quyền truy cập, transaction, lock, version check hay giao thức xử lý lỗi.

## 14. Hàm thuần khiết không nhất thiết dùng Stream

Mẫu `decideQuote` ở phần 12 chủ yếu là những câu `if` trả kết quả. Nó vẫn là một **hàm thuần khiết** vì không dùng trạng thái ngoài và không gây hiệu ứng quan sát được.

```java
static boolean notExpired(
        Instant now, Instant expiresAt
) {
    return !now.isAfter(expiresAt);
}
```

Đây là pure function dù không có lambda. Ngược lại:

```java
orders.stream()
        .map(order -> externalApi.fetchCurrentPolicy(order))
        .collect(java.util.stream.Collectors.toList());
```

`externalApi` là phụ thuộc ngoài giả định; pipeline trên vẫn có I/O và kết quả phụ thuộc môi trường. **Cú pháp chức năng không tự tạo purity**.

### 14.1. Có thể hợp thành các predicate không?

Với `QuoteFacts` bất biến, có thể có:

```java
java.util.function.Predicate<QuoteFacts> active =
        facts -> facts.customer().active();

java.util.function.Predicate<QuoteFacts> withinTime =
        facts -> !facts.now().isAfter(
                facts.coupon().expiresAt());

java.util.function.Predicate<QuoteFacts> eligible =
        active.and(withinTime);
```

`QuoteFacts` ở đây là một **kiểu gợi ý** chưa có trong chương trình độc lập, với các accessor mô tả logic. Phép hợp thành phù hợp khi cần **một boolean duy nhất**. Nhưng `Predicate.and` chỉ cho `true/false`; nó **không giải thích được lý do từ chối**. Với yêu cầu nêu lý do cụ thể, một chuỗi `if` tường minh hoặc kiểu validation chứa lý do có thể phù hợp hơn.

### 14.2. Không lạm dụng `Optional` để che điều kiện

Viết hàng chục `map`/`flatMap` trên `Optional` có thể trông “functional” nhưng khiến thứ tự từ chối và lỗi hạ tầng khó đọc. Chọn `Optional` khi có **ý nghĩa thiếu giá trị**, `Decision` khi có **các nhánh kết quả nghiệp vụ**, và dùng hàm/nhánh điều kiện ngắn khi chúng diễn đạt quy tắc rõ hơn.

## 15. Đánh giá thiết kế bằng các phép thử biên

Với bài toán mã ưu đãi, hãy xây test từ **các dấu so sánh và bất biến**:

| Trường hợp | Kỳ vọng |
|---|---|
| `subtotal = minimum` | Có thể được duyệt nếu các điều kiện khác đúng |
| `subtotal = minimum − 1` | `BELOW_MINIMUM` |
| `now = expiresAt − 1ns` | Chưa hết hạn |
| `now = expiresAt` | Vẫn chưa hết hạn theo đặc tả |
| `now = expiresAt + 1ns` | `COUPON_EXPIRED` |
| `used = allowed − 1` | Còn lượt |
| `used = allowed` | `USAGE_LIMIT_REACHED` |
| `basisPoints = 0` | Discount 0 vẫn có thể Approved |
| `basisPoints = 10_000` | Discount thô bằng subtotal |
| `cap = 0` | Discount 0 dù tỷ lệ dương |
| `subtotal=Long.MAX_VALUE` và `bps=10_000` | Không bị tràn tích trung gian |
| Quota của khách khác | Lỗi ghép snapshot, không phải lý do từ chối nghiệp vụ |
| Khách inactive và mã hết hạn | Trả lý do theo **thứ tự ưu tiên** đã công bố |
| Gọi lại cùng giá trị snapshot | Cùng dữ liệu Quote/RejectReason |

### 15.1. Bảng test có thể tiết lộ thiếu kiểu

Nếu bài test liên tục phải tạo `null` cho những trạng thái “không áp dụng”, có thể thiết kế đang thiếu một nhánh `NotRequested`, `Unavailable` hoặc một `Optional` được dùng đúng nghĩa. Nhưng không cần tạo thêm nhánh chỉ để “cho đủ ADT”; phải hỏi **nghiệp vụ có thực sự phân biệt trạng thái ấy không**.

### 15.2. Không kiểm tra trùng lặp cùng một bug

Nếu tính expected bằng chính `calculateDiscountCents` rồi so sánh với `decideQuote` cũng gọi hàm ấy, hai đoạn có thể cùng sai. Cần ít nhất vài test có **kết quả tính tay độc lập**, như:

\[
\left\lfloor 29\,999\times 1250/10\,000\right\rfloor
=3749,
\quad
\min(3749,3000)=3000.
\]

### 15.3. Phân biệt tính thuần khiết với giữ nguyên tham chiếu

Hai lần tính có thể tạo hai `Quote` khác nhau nhưng cùng `orderId`, `policyVersion`, `discountCents` và `payableCents`. Kiểm thử nên so sánh **giá trị**. Với các đối tượng dùng làm key/cache, có thể bổ sung `equals/hashCode` theo hợp đồng và cân nhắc identity/version phù hợp.

### 15.4. Kiểm thử lỗi cũng là kiểm thử thiết kế

Trường hợp `usage.customerId` khác `order.customerId` trong ví dụ được phân loại **vi phạm tiền điều kiện**. Nếu test chỉ kiểm tra “có lỗi nào đó”, chưa chắc phát hiện việc hệ thống âm thầm trả `USAGE_LIMIT_REACHED` để che một bug ghép dữ liệu. Cần test **đúng loại hành vi và thông tin lỗi**.

## 16. Thiết kế API để điều không hợp lệ khó xảy ra hơn

Khi đánh giá một thiết kế, không chỉ hỏi “hàm có trả đúng số không?”, mà còn hỏi **caller có thể sử dụng API sai một cách dễ dàng không?**

### 16.1. Trạng thái không hợp lệ do nhiều cờ boolean

```java
class CouponState {
    boolean requested;
    boolean approved;
    boolean committed;
    boolean rejected;
}
```

Hình dạng này cho phép `approved=true` và `rejected=true` cùng lúc; hoặc `committed=true` nhưng `requested=false`. Nếu trạng thái thật loại trừ nhau, nên dùng một **mô hình nhánh**:

```text
CouponFlow =
    NotRequested
  | Requested(OrderDraft)
  | Approved(Quote)
  | Rejected(RejectReason)
  | Committed(Receipt)
```

Mỗi nhánh chứa thông tin phù hợp với **giai đoạn của nó**. Không cần một object khổng lồ có hàng chục trường nullable.

### 16.2. Nhưng không phải cứ có enum là bảo đảm chuyển trạng thái đúng

Một biến trạng thái có `enum` vẫn có thể bị cập nhật theo đường chuyển sai nếu logic không kiểm tra. Muốn tăng bảo đảm, có thể dùng **kiểu khác nhau cho từng giai đoạn** hoặc **hàm chuyển trạng thái có kiểm tra**:

```text
price:   Requested × PricingSnapshot -> Approved | Rejected
commit:  Approved × CommitContext    -> Committed | Conflict
```

Đây là mô hình *type-state* ở mức ý tưởng. `commit` không thuần khiết nếu nó phải ghi dữ liệu; loại kết quả `Committed/Conflict` là cách **công bố tác dụng phụ có thể thành công/thất bại**.

### 16.3. Khóa việc sửa các value object

Trong Java 8, dùng `private final`, constructor validate và không cho setter là hướng dễ hiểu. Nếu chứa collection mutable, cần defensive copy khi tạo/trả dữ liệu. Nếu caller có thể sửa một `List<OrderLine>` sau khi Quote được tạo, “đầu vào bất biến” chỉ là lời hứa trên giấy.

### 16.4. Đừng cố nhét toàn bộ trạng thái thế giới vào một kiểu

Một đối tượng kiểu `WorldState` chứa mọi account, quota, policy, clock và HTTP client có thể làm giảm tác dụng của type-driven design: chữ ký tuy ít tham số nhưng phụ thuộc không rõ. Chỉ gói những dữ kiện **cùng một ý nghĩa và vòng đời nhất quán**.

## 17. So sánh Java 8 với cách diễn đạt algebraic data type hiện đại

Java 17 hỗ trợ **`record`** và **`sealed`** giúp một số mô hình dữ liệu có thể diễn đạt ngắn hơn:

```java
// Ví dụ Java 17+ mang tính minh họa, không thuộc
// chương trình Java 8 CouponDesignDemo.

sealed interface Decision permits Approved, Rejected {}

record Approved(Quote quote) implements Decision {
    Approved {
        java.util.Objects.requireNonNull(quote, "quote");
    }
}

record Rejected(RejectReason reason) implements Decision {
    Rejected {
        java.util.Objects.requireNonNull(reason, "reason");
    }
}
```

`Quote` và `RejectReason` là những kiểu miền phải được định nghĩa riêng theo ứng dụng; đoạn trên chỉ minh họa **hình dạng nhánh kết quả**. Với `sealed`, compiler giới hạn các lớp con trực tiếp được phép khai báo. Với `record`, Java tự cung cấp cơ sở cho accessors, equality và một số phương thức giá trị.

### 17.1. `record` không tự tạo deep immutability

```java
record Batch(java.util.List<String> values) {}
```

`values` vẫn có thể là một `ArrayList` mutable và bị sửa bên ngoài; `record` chỉ giữ **tham chiếu cuối cùng** trong thành phần. Nếu cần snapshot, constructor phải copy/bảo vệ theo hợp đồng.

### 17.2. `sealed` không thay thế validation

Một sealed hierarchy ngăn nhánh không được phép trong phạm vi ngôn ngữ, nhưng `Approved(null)` vẫn có thể được tạo nếu constructor không validate. Vì vậy **giới hạn tập nhánh** và **kiểm tra dữ liệu bên trong mỗi nhánh** là hai lớp bảo đảm khác nhau.

### 17.3. Khi không nên thêm một kiểu mới?

Nếu một giá trị chỉ dùng bên trong một hàm ngắn và không thể bị nhầm tại API boundary, một biến local `long subtotalCents` rõ tên có thể đủ. Nhiều wrapper một trường có thể tăng lượng mã, chi phí chuyển đổi/serialization và độ khó đọc. Kiểu mới nên trả lời một câu hỏi cụ thể: **nó loại được lỗi nào, công bố được bất biến nào, hoặc làm rõ được trạng thái nào?**

## 18. Thay đổi yêu cầu: thiết kế có chịu được không?

Một cách đánh giá thiết kế là thử **thêm một yêu cầu mới** và xem thay đổi lan đến đâu.

### 18.1. “Mã giảm giá có thể hết hiệu lực theo múi giờ địa phương”

Trước đây dùng `expiresAt: Instant`, nghĩa là hạn cuối **một thời điểm tuyệt đối**. Nếu yêu cầu mới là “hết hạn cuối ngày 31/12 theo múi giờ của chiến dịch”, có thể cần:

```text
expiresOn: LocalDate
campaignZone: ZoneId
```

và một hàm chuyển:

```java
static boolean validOnDate(
        java.time.Instant now,
        java.time.LocalDate expiresOn,
        java.time.ZoneId campaignZone
) {
    return !now.atZone(campaignZone)
            .toLocalDate()
            .isAfter(expiresOn);
}
```

Mã này **không đơn giản tương đương** với kiểm tra `Instant` cũ; nó dùng một hợp đồng lịch khác. Một thiết kế có kiểu `Instant`/`LocalDate` rõ ngay từ đầu giúp phát hiện việc **đổi nghĩa thời gian**.

### 18.2. “Cho phép mã có trần giảm riêng theo từng khách”

Lúc này `maximumDiscountCents` không còn chỉ là thuộc tính policy. Có thể thêm `CustomerOfferTerms` vào input, hoặc xây một `EffectiveCouponTerms` trong shell từ policy và điều kiện cá nhân.

Điều quan trọng là **bộ quy tắc có hiệu lực thực sự** phải thành đầu vào của core, thay vì mapper tự gọi một dịch vụ “lấy cap hiện tại” mà chữ ký không cho thấy.

### 18.3. “Cần hiển thị toàn bộ lý do không hợp lệ”

`Rejected(RejectReason)` không còn đủ. Có thể chuyển sang `Rejected(NonEmptyList<RejectReason>)` rồi thu thập vi phạm.

Khi làm vậy phải xác định:

- Thứ tự các lý do trong danh sách.
- Có cần loại trùng hay không.
- Có điều kiện nào không thể kiểm tra khi thiếu dữ kiện hay không.
- Có vi phạm cần **che bớt thông tin** theo quyền người dùng hay không.
- Kiểu `NonEmptyList` được tạo/validate thế nào trong ngôn ngữ đang dùng.

Đây là lúc tư duy **validation/applicative** có thể hỗ trợ tổng hợp lỗi độc lập, nhưng không nên gọi `flatMap` tùy ý và hy vọng mọi lỗi cùng xuất hiện: nhiều dạng `Either/Result.flatMap` có ngữ nghĩa **dừng ở lỗi đầu**.

### 18.4. “Ưu đãi có nhiều loại: phần trăm hoặc số tiền cố định”

Một thiết kế vội vàng:

```java
class CouponPolicy {
    boolean percentage;
    int basisPoints;
    long fixedAmountCents;
}
```

cho phép tổ hợp `percentage=true` nhưng `fixedAmountCents` cũng được dùng, hoặc hai trường đều rỗng/không hợp lệ.

Mô hình rõ hơn:

```text
DiscountRule =
    Percentage(basisPoints, cap)
  | FixedAmount(amountCents)
```

Mỗi nhánh chứa **đúng dữ liệu cần thiết**. Hàm `calculateDiscount(subtotal, rule)` xử lý theo kiểu nhánh và giữ luật không vượt subtotal. Đây là lợi ích tiêu biểu của **sum type** khi yêu cầu phát triển.

### 18.5. “Có nhiều mã ưu đãi cộng dồn”

Nếu tính các mã theo thứ tự và trần trên tổng tiền sau giảm, bài toán có thể **không giao hoán**:

```text
apply(A, apply(B, subtotal))
có thể khác
apply(B, apply(A, subtotal))
```

Phải xác định **thứ tự, luật làm tròn từng bước và điều kiện áp dụng**. Đừng cho rằng có thể chuyển mọi phép tính sang `parallelStream().reduce(...)` nếu phép gộp không kết hợp/không phù hợp.

## 19. Đánh giá các lựa chọn thiết kế bằng đánh đổi cụ thể

| Lựa chọn | Khi phù hợp | Đổi lại cần chú ý |
|---|---|---|
| Primitive `long` đặt tên `subtotalCents` | Hàm nhỏ, ít nhầm | Compiler chưa phân biệt vai trò tiền |
| `Money/Cents` value object | API tiền xuất hiện nhiều nơi | Wrapper, conversion, serialization |
| `OrderDraft/QuoteFacts` nhiều trường | Các dữ kiện thuộc cùng nghiệp vụ | Cần validate bất biến và không tạo “god object” |
| `Approved/Rejected` sum type | Quyết định có hai nhánh rõ | Java 8 diễn đạt dài hơn; cần kết quả có kiểu |
| `Optional<T>` | Thiếu dữ liệu là bình thường | Không chứa nhiều lý do hoặc lỗi hạ tầng |
| `Result<T,E>` | Thao tác có lỗi có kiểu | Không phải type Java 8 chuẩn; chọn/định nghĩa semantics |
| Exception cho invalid input | Vi phạm tiền điều kiện cần fail fast | Không nên dùng thay mọi nhánh nghiệp vụ |
| `Clock` ở shell, `Instant` ở core | Kiểm thử thời gian deterministic | Shell phải chọn thời điểm snapshot phù hợp |
| Snapshot config có version | Dễ kiểm tra, tái lập, audit | Có thể stale; commit phải có chính sách |
| Validate ở constructor | Giảm trạng thái sai trong core | Parse dữ liệu lỗi cần đường báo lỗi rõ |
| Hàm pure + imperative shell | Logic dễ test, I/O rõ | Tăng số bước dữ liệu/port và cần tích hợp thực |
| Transaction/atomic commit | Bảo vệ quota/cập nhật cạnh tranh | Phụ thuộc hạ tầng và chi phí đồng bộ |

### 19.1. Tính đúng quan trọng hơn tính “functional”

Một câu `if` dễ đọc trả `Rejected` tốt hơn một chuỗi `flatMap` khó hiểu làm mất lý do lỗi. Một hàm có local mutation không thoát ra ngoài có thể dễ bảo trì hơn việc tạo quá nhiều object trung gian.

### 19.2. Tính hiệu năng không thể đo bằng số dòng

`BigInteger` giúp tránh overflow trong ví dụ nhưng có chi phí so với phép toán primitive. Có thể cân nhắc thuật toán số nguyên an toàn hơn nếu đo thấy nút thắt, nhưng không được bỏ chính sách làm tròn hoặc phát hiện tràn mà không có bằng chứng.

### 19.3. Những câu hỏi phản biện quan trọng

Trong một design review, hỏi:

- Nếu dữ liệu **không tồn tại**, lỗi nào được trả?
- Nếu dữ liệu **thay đổi giữa đọc và commit**, ai bảo vệ điều kiện?
- Nếu **hai thread** cùng xử lý một khách, version/quota có nhất quán không?
- Nếu **đúng biên** thời gian, giá hoặc quota, kết quả là gì?
- Nếu **hai lý do** cùng sai, giao diện trả một hay tất cả?
- Nếu giá trị **rất lớn**, số học làm tròn và overflow có đúng không?
- Nếu người gọi **truyền nhầm ID**, API phát hiện hay tính sai?
- Nếu cần **thêm loại ưu đãi**, những trường nullable/cờ boolean có xuất hiện?

Những câu hỏi ấy thường phát hiện rủi ro thiết kế hơn việc tranh luận code có dùng method reference hay không.

## 20. Checklist đánh giá từ yêu cầu đến chữ ký hàm

Sử dụng checklist này với một API vừa được đề xuất:

1. **Có đặc tả bằng lời:** mục tiêu, dữ kiện, kết quả thành công và thất bại được viết rõ.
2. **Đúng ranh giới:** mọi dấu `<`, `<=`, `>`, `>=` có ví dụ biên.
3. **Đơn vị rõ:** cent, basis points, số lần, version, `Instant` và các khoảng thời gian không bị trộn.
4. **Value objects validate:** các giá trị âm/null/chuỗi rỗng không thể lọt vào core trái hợp đồng.
5. **Bất biến quan hệ:** ID của order/customer/coupon/usage được kiểm tra hoặc ràng buộc bởi bộ nạp facts.
6. **Nhánh kết quả rõ:** approval, rejection, not-found, validation error, infrastructure error được phân biệt.
7. **Đầu vào đầy đủ:** core không bí mật đọc clock, random, config hay repository.
8. **Tác dụng phụ chỉ nằm ở boundary:** đọc dữ liệu, commit quota, ghi log, queue và HTTP có hợp đồng riêng.
9. **Quy tắc số học:** phép nhân, chia, làm tròn, cap, overflow được xác định.
10. **Null không đóng vai trò mã trạng thái chung:** dùng kiểu/nhánh rõ ý nghĩa.
11. **Không có trạng thái mâu thuẫn dễ tạo:** tránh nhiều boolean/field nullable độc lập nếu thực tế chỉ có các nhánh loại trừ.
12. **Snapshot/consistency:** xác định dữ kiện thuộc phiên bản nào và đơn vị nhất quán.
13. **Quyết định khác commit:** không coi một báo giá đủ điều kiện là thao tác đã được ghi thành công.
14. **Quản lý lỗi cạnh tranh:** conditional update, transaction, idempotency và retry theo hợp đồng.
15. **Test tự động:** happy path, từng rejection, invalid input, boundary, overflow, lặp lại với input giống nhau.
16. **Test ngoài core:** adapter/transaction/HTTP phải có integration hoặc contract test phù hợp.
17. **Thay đổi được:** thêm một loại ưu đãi hoặc chính sách không khiến những trạng thái sai trở nên khó phát hiện.
18. **Đọc được:** kiểu và chữ ký giúp người mới hiểu logic, không chỉ giúp người viết gõ ít.

### 20.1. Mẫu tóm tắt dùng khi review

```text
Business decision:
    Áp mã ưu đãi vào báo giá đơn hàng.

Pure inputs:
    OrderDraft, CustomerSnapshot, CouponPolicy,
    UsageSnapshot, Instant now.

Pure output:
    Approved(Quote) | Rejected(RejectReason).

Business invariants:
    active, enabled, now <= expiresAt,
    subtotal >= minimum, used < allowed.

Numeric policy:
    floor(subtotal * basisPoints / 10000), then min(cap).

Effect boundary:
    load snapshots; validate versions; commit/redeem atomically.

Unresolved external contracts:
    Not-found/timeout, concurrent quota update,
    idempotency, quote validity when policy changes.
```

Nó giúp một cuộc thảo luận thiết kế không quên các **phụ thuộc ngoài** hoặc nhầm quy tắc tính toán với việc ghi dữ liệu.

## 21. Bài thực hành đánh giá và cải tiến một chữ ký yếu

Cho phương thức giả định:

```java
boolean apply(
        String orderId, String customerId,
        String couponCode, long amount
);
```

Chưa thấy implementation, hãy **không lập tức viết Stream hay dựng interface**. Thực hiện bốn chặng:

### Chặng A — Viết các câu hỏi thiếu

`boolean` nghĩa là gì? “Đủ điều kiện”, “đã giảm giá”, “đã commit” hay “đã gửi email”? Nếu false, làm sao người dùng biết nguyên nhân? `amount` là cent hay đơn vị tiền cơ bản? Thời gian và quota lấy ở đâu? Nếu storage timeout thì sao?

**Kết quả cần nộp:** một đoạn đặc tả có đầu vào, đầu ra, lỗi và biên tác dụng phụ.

### Chặng B — Thiết kế kiểu dữ liệu

Đề xuất:

```text
OrderDraft(orderId, customerId, couponCode, subtotalCents)
CustomerSnapshot(customerId, active)
CouponPolicy(code, version, enabled, min, bps, cap, expiresAt)
UsageSnapshot(customerId, couponCode, usedCount, allowedCount)
Quote(orderId, customerId, code, version, subtotal, discount, due)
QuoteDecision = Approved(Quote) | Rejected(Reason)
```

**Kết quả cần nộp:** nêu những constructor nào cần validation và mối quan hệ ID nào cần bảo đảm.

### Chặng C — Thiết kế pure core

```java
QuoteDecision decideQuote(
        OrderDraft order,
        CustomerSnapshot customer,
        CouponPolicy coupon,
        UsageSnapshot usage,
        Instant now
);
```

**Kết quả cần nộp:** liệt kê thứ tự kiểm tra điều kiện, công thức chiết khấu, và những trường hợp trả Rejected/exception.

### Chặng D — Thiết kế shell

```text
read facts
    |
    v
decideQuote(facts)
    |
    +-- Rejected -> trả lý do
    |
    +-- Approved -> tryCommit(quote, expectedVersion, key)
                         |
                         +-- Committed
                         +-- Conflict/Failure
```

**Kết quả cần nộp:** giải thích cách tránh hai request cùng dùng lượt cuối, lúc nào cần đọc lại dữ liệu và cách không che timeout thành “mã không tồn tại”.

### Chặng E — Viết test theo trường hợp

Tạo ít nhất:

- Một happy path có số giảm **tính tay**.
- Một trường hợp bằng đúng `minimum`.
- Ba mốc trước/bằng/sau `expiresAt`.
- Một trường hợp `used == allowed`.
- Một trường hợp `basisPoints=0` hoặc `cap=0`.
- Một trường hợp subtotal rất lớn kiểm tra overflow.
- Một trường hợp ghép sai customer ID.
- Một tình huống transaction/conditional update cạnh tranh ở tầng tích hợp.

**Điều kiện đạt:** test của pure core không cần database/clock thật; test cạnh tranh không được tự tuyên bố pass chỉ vì một lần chạy không tạo race.

## 22. Bài tập tự kiểm tra

**Câu 1.** Trong yêu cầu áp dụng mã ưu đãi, hãy liệt kê ít nhất bốn **dữ kiện** và bốn **quy tắc**. Phân biệt một phép tính với một hành động I/O.

**Câu 2.** Vì sao `boolean apply(String customerId,String couponCode,long amount)` là chữ ký mơ hồ? Hãy nêu ít nhất ba câu hỏi người gọi không thể trả lời chỉ từ chữ ký.

**Câu 3.** Phân biệt **product type** và **sum type** bằng ví dụ `OrderDraft` và `QuoteDecision`.

**Câu 4.** `final List<OrderLine>` có đủ để bảo đảm các dòng hàng không đổi sau khi bắt đầu tính giá không? Những điều kiện nào còn thiếu?

**Câu 5.** Vì sao `long subtotalCents` và `long maximumDiscountCents` có nguy cơ bị đảo khi truyền? Gợi ý hai cách cải thiện API.

**Câu 6.** Với tỷ lệ `1_250 basis points`, subtotal `29_999 cent` và cap `3_000 cent`, hãy tính raw discount, discount cuối và payable.

**Câu 7.** Vì sao không dùng `double` để biểu diễn tiền chỉ vì tỷ lệ là 12,5%? Với cent nguyên, công thức làm tròn nào được bài sử dụng?

**Câu 8.** Một `CouponPolicy` có `basisPoints=-100` hoặc `expiresAt=null`. Nên phát hiện ở đâu và vì sao?

**Câu 9.** Hai object riêng đều hợp lệ: `CustomerSnapshot("C-1")` và `UsageSnapshot("C-2","SALE",0,1)`. Chúng có thể cùng được dùng trong `decideQuote` cho đơn của `C-1` không? Nếu không, đó là lỗi gì?

**Câu 10.** Vì sao `Approved(Quote) | Rejected(Reason)` tốt hơn bốn trường `approved,quote,rejected,reason` độc lập?

**Câu 11.** Một khách active, mã bật nhưng vừa hết lượt. Đây là **lỗi lập trình**, **từ chối nghiệp vụ** hay **lỗi hạ tầng**? Kiểu trả về phù hợp là gì?

**Câu 12.** Một khách không tồn tại trong repository và database bị timeout là hai tình huống giống nhau không? Vì sao không nên trả cùng `Optional.empty()` cho cả hai?

**Câu 13.** Với quy tắc dùng mã đến **đúng mốc `expiresAt`**, các biểu thức `!now.isAfter(expiresAt)` và `now.isBefore(expiresAt)` khác nhau ở đâu?

**Câu 14.** Một báo giá có cả khách inactive và mã hết hạn. Nếu API chỉ trả một `RejectReason`, hệ thống cần định nghĩa điều gì?

**Câu 15.** Nếu người dùng muốn xem **mọi lý do** không hợp lệ thay vì lý do đầu tiên, kiểu kết quả và chiến lược kiểm tra cần thay đổi ra sao?

**Câu 16.** `QuoteDecision decideQuote(..., Instant now)` có thuần khiết không nếu tất cả snapshot bất biến? Vì sao `Clock` nên được đọc ngoài core?

**Câu 17.** Tính `Long.MAX_VALUE * 10_000 / 10_000` bằng phép toán `long` trực tiếp có thể gặp vấn đề gì? Nêu một cách bảo toàn kết quả đúng.

**Câu 18.** Một implementation tính `payableCents=subtotalCents-discountCents`. Hãy phát biểu hai bất biến bảo đảm `payableCents >= 0` khi subtotal không âm.

**Câu 19.** Một báo giá ghi `policyVersion=3`. Điều đó có tự bảo đảm lần ghi nhận sử dụng mã sẽ dùng đúng version 3 không? Cần cơ chế gì ở bước commit?

**Câu 20.** Hai request cùng đọc `used=1, allowed=2` rồi đều được duyệt. Pure core có sai không? Hệ thống cần bảo vệ thao tác nào?

**Câu 21.** `idempotencyKey` ổn định có tự ngăn gửi hoặc ghi hai lần không? Nếu client timeout sau khi server commit, nên suy luận trạng thái ra sao?

**Câu 22.** Trong Java 8, một `interface QuoteDecision` có đủ giới hạn mọi implementation chỉ là `Approved` và `Rejected` không? Java 17 có cơ chế nào giúp giới hạn nhánh trực tiếp?

**Câu 23.** `record Batch(List<String> values)` trong Java 17 có tạo deep immutable list không? Nếu không, cần biện pháp gì?

**Câu 24.** Khuyến mại thay từ “hết hạn tại một `Instant`” sang “hết hạn cuối ngày theo múi giờ chiến dịch”. Cần thay kiểu dữ liệu đầu vào nào để tránh nhầm mốc thời gian với ngày lịch?

**Câu 25.** Có hai loại giảm giá: phần trăm và số tiền cố định. Vì sao mô hình `boolean isPercent` cùng hai trường mutable có thể kém hơn một sum type?

**Câu 26.** Nếu thêm nhiều mã giảm giá theo thứ tự, có thể mặc định dùng `parallelStream().reduce(...)` để áp dụng song song không? Vì sao?

**Câu 27.** Một thiết kế có `Map<String,Object> context` chứa order, customer, clock, repository và HTTP client. Nó có giảm phụ thuộc thật của core chỉ vì chữ ký có một tham số không?

**Câu 28.** Hãy nêu bốn trường hợp cần test **ở pure core** và ba trường hợp cần test **ở tầng tích hợp/adapter**.

**Câu 29.** Một người đề nghị thay tất cả `if` trong `decideQuote` bằng `Optional.flatMap` để chương trình “functional hơn”. Bạn sẽ đánh giá đề nghị bằng tiêu chí nào?

**Câu 30.** Hãy viết một chữ ký hàm và một mô hình kết quả cho thao tác “xác nhận sử dụng mã” có thể gặp **xung đột phiên bản**. Chỉ ra vì sao thao tác đó không pure nếu nó ghi vào database.

<details>
<summary>Đáp án và giải thích gợi ý</summary>

1. Dữ kiện: order/subtotal, customer/status, coupon/rules, quota, `now`. Quy tắc: active, enabled, notExpired, minimum, usage limit, discount cap. `calculateDiscount` là phép tính; ghi lượt dùng vào database là I/O.
2. Không biết `amount` theo đơn vị nào, `apply` trả “đủ điều kiện” hay “đã commit”, lý do false, chính sách/thời gian lấy đâu, trạng thái I/O ra sao. Chữ ký nên phân biệt `decideQuote` và `tryCommit`.
3. `OrderDraft` là product type vì ghép dữ kiện cùng tồn tại: ID, mã, subtotal. `QuoteDecision` là sum type vì kết quả thuộc **một trong hai nhánh** `Approved(Quote)` hoặc `Rejected(Reason)`.
4. Chưa đủ: final chỉ khóa tham chiếu. List có thể mutable; các `OrderLine` có thể có setter; việc copy khi bị ghi đồng thời chưa bảo đảm snapshot nguyên tử. Cần hợp đồng bất biến/ownership và snapshot thích hợp.
5. Hai tham số đều `long` nên compiler không phát hiện việc đảo. Có thể dùng value object cho policy/request, phân biệt kiểu theo vai trò, hoặc API nhận `CouponPolicy` với tên trường rõ.
6. `floor(29_999×1_250/10_000)=3_749` cent; áp cap còn `3_000`; payable `29_999−3_000=26_999`.
7. `double` có sai số biểu diễn với nhiều giá trị thập phân và không mang currency. Bài chọn cent nguyên, nhân tỷ lệ bằng số nguyên đủ rộng, **floor về cent** rồi áp cap.
8. Validate ở constructor/factory của `CouponPolicy` khi đưa dữ liệu vào domain; những giá trị này vi phạm bất biến, không nên để mọi consumer kiểm tra lặp lại.
9. Không. Quota thuộc khách C-2, không phải C-1. Đó là vi phạm bất biến **quan hệ/ghép snapshot sai**, cần báo lỗi integration/precondition; không nên âm thầm từ chối do hết lượt.
10. Weak object có thể vừa duyệt vừa từ chối, hoặc duyệt mà không có Quote. Sum type buộc caller phân biệt nhánh, mỗi nhánh chứa dữ liệu tương ứng và giảm trạng thái mâu thuẫn.
11. `Rejected(USAGE_LIMIT_REACHED)`. Đây là tình trạng nghiệp vụ hợp lệ mà khách có thể gặp; không phải lỗi lập trình hoặc timeout hạ tầng.
12. Không. “Không tìm thấy” có thể là output bình thường; timeout nói chưa có kết quả đáng tin cậy. Trộn cả hai thành empty làm caller hiểu sai và có thể đưa ra quyết định sai.
13. Khi `now == expiresAt`: `!now.isAfter(expiresAt)` là true, còn `now.isBefore(expiresAt)` là false. Bài chọn **bao gồm mốc bằng**.
14. Cần **thứ tự ưu tiên lý do** nếu chỉ trả một mã. Trong ví dụ, `CUSTOMER_INACTIVE` được kiểm tra trước `COUPON_EXPIRED`.
15. Đổi `Rejected` sang một danh sách lý do **không rỗng**, rồi định nghĩa cách tích lũy, thứ tự và khả năng kiểm tra các điều kiện độc lập. Không coi `flatMap` trên fail-fast Result tự động gom tất cả lỗi.
16. Có trong phạm vi hợp đồng khi input là các snapshot bất biến và không có I/O/nguồn mutable ẩn. `Clock` ở shell cho phép chốt thời điểm một lần và truyền `Instant` vào hàm thuần.
17. Phép nhân `long` bị tràn **trước khi chia**, nên output sai ngay cả khi kết quả toán học cuối vẫn trong miền. Dùng `BigInteger` hoặc thuật toán nhân-chia an toàn đã được chứng minh.
18. `0 ≤ discountCents ≤ subtotalCents` và `payableCents=subtotalCents−discountCents`. Khi cả hai là số nguyên không âm với giới hạn đó, payable không âm.
19. Không. Version trong Quote là dữ liệu truy vết; bước commit cần transaction/conditional update hoặc chính sách chấp nhận snapshot cũ được thực thi tại storage.
20. Pure core không sai trên snapshot đã đọc, nhưng cả hai cùng “chiếm lượt cuối”. Cần thao tác **kiểm tra quota và ghi lượt** nguyên tử, có xử lý conflict/retry.
21. Không. Storage/gateway phải thực thi idempotency. Timeout có thể đến **sau khi phía nhận đã commit**; caller không thể kết luận chắc chắn “chưa ghi”, cần retry/reconciliation theo giao thức.
22. Java 8 interface không có `sealed`. Java 17 hỗ trợ `sealed interface ... permits ...` để hạn chế các lớp con trực tiếp.
23. Không. `record` giữ tham chiếu cuối cùng nhưng phần tử `List` vẫn mutable. Dùng defensive copy, immutable elements, và đóng ranh giới ownership; Java 17 có thể dùng `List.copyOf` theo hợp đồng null/mutability tương ứng.
24. Có thể chuyển từ `Instant expiresAt` sang `LocalDate expiresOn` và `ZoneId campaignZone` rồi so sánh ngày địa phương. Phải định nghĩa rõ “cuối ngày” và các quy tắc timezone/DST.
25. Boolean + hai field cho phép các tổ hợp mâu thuẫn (cả hai có giá trị, hoặc không có loại phù hợp). Sum type `Percentage(bps,cap) | FixedAmount(cents)` buộc mỗi nhánh mang dữ liệu đúng nghĩa.
26. Không tự động. Thứ tự áp mã và làm tròn từng bước có thể đổi kết quả, phép gộp không nhất thiết kết hợp hoặc giao hoán. Cần định nghĩa luật và chứng minh reduction phù hợp trước khi song song hóa.
27. Không. Nó chỉ **giấu phụ thuộc** sau một Map và gây mất type checking. Core nên nhận các value object/tập facts cụ thể, còn clock/repository/HTTP client thuộc shell.
28. Pure core: ngưỡng bằng/dưới, thời điểm trước/đúng/sau hạn, hạn mức bằng giới hạn, phép tính làm tròn/tràn số, lý do từ chối. Tích hợp: timeout/not-found mapping, transaction quota cạnh tranh, idempotency và commit version.
29. Đánh giá khả năng đọc, tính rõ của từng lý do, thứ tự ưu tiên, xử lý lỗi và số lần đánh giá. `if` trả `Decision` vẫn là pure; đổi sang `Optional` mà mất reason là bước thụt lùi.
30. Ví dụ `CommitResult tryCommit(Quote quote, long expectedUsageVersion, String idempotencyKey)` với `CommitResult = Committed(Receipt) | Conflict(Reason) | Failed(Error)`. Nó ghi storage và quan sát trạng thái ngoài nên là hiệu ứng I/O; chỉ **tính command/định danh** có thể thuần khiết.

</details>

## 23. Ghi nhớ

- **Bắt đầu từ yêu cầu**, chia thành dữ kiện, luật, trạng thái, lỗi và hiệu ứng. Đừng bắt đầu bằng `stream` hoặc tạo hàng loạt interface.
- **Kiểu tích** biểu diễn các dữ kiện cần có cùng nhau; **kiểu tổng** biểu diễn những nhánh kết quả loại trừ nhau. Dùng mỗi kiểu khi nó làm trạng thái hợp lệ/không hợp lệ rõ hơn.
- **Value object bất biến và validation** giúp đưa ranh giới hợp đồng vào constructor/factory, nhưng quan hệ giữa nhiều snapshot vẫn cần được kiểm tra.
- **Chữ ký hàm là tài liệu về phụ thuộc**. Core nhận `OrderDraft`, `CustomerSnapshot`, `CouponPolicy`, `UsageSnapshot` và `Instant`; không bí mật đọc đồng hồ/database.
- **Từ chối hợp lệ, dữ liệu invalid và lỗi I/O khác nhau**. `Optional.empty()` không phải cách diễn đạt chung cho mọi thất bại.
- **Báo giá khác giao dịch đã commit**. Một `Approved(Quote)` tính từ snapshot không tự bảo đảm quota không bị dùng bởi request khác; cần transaction/version check/idempotency.
- **Quy tắc số học và thời gian là hợp đồng:** cent, basis points, floor, cap, `now <= expiresAt` và các trường hợp biên không được thay đổi khi refactor.
- **Pure function không đồng nghĩa cú pháp lambda**. Một chuỗi `if` thuần khiết rõ ràng thường tốt hơn một pipeline khó hiểu làm mất thông tin.
- **Đánh giá thiết kế bằng khả năng giải thích, kiểm thử và tiến hóa**: nếu yêu cầu thêm loại giảm giá hoặc nhiều lý do từ chối, các kiểu phải giúp thấy thay đổi nào là cần thiết.

Khi một yêu cầu có thể được diễn đạt thành **các kiểu dữ liệu có bất biến rõ** và **những hàm nhận đủ dữ kiện, trả kết quả phân biệt các nhánh**, phần lõi phần mềm trở nên dễ suy luận, dễ kiểm thử và an toàn hơn trước thay đổi. Phần còn lại — đọc dữ liệu thật, commit, cạnh tranh và lỗi mạng — vẫn tồn tại, nhưng được đặt **ở những ranh giới hiệu ứng có trách nhiệm rõ ràng**.
