# Thiết kế hóa đơn bằng đối tượng giá trị bất biến và quy tắc tính tiền

Một lỗi tính tiền không chỉ đến từ phép cộng sai. Hóa đơn có thể sai khi chương trình dùng `double` rồi làm tròn không nhất quán, trộn VND với USD, phân bổ giảm giá không khớp tổng, hoặc giữ một `List` mutable mà nơi khác có thể sửa sau khi đã phát hành. Những lỗi này đặc biệt khó phát hiện nếu phương thức vừa tính tiền, vừa sửa giỏ hàng, vừa đọc bảng giá hiện hành, vừa ghi database.

Trong bài thực hành này, chúng ta sẽ xây một **bộ tính hóa đơn Java 17** theo tư duy của module **FUNCTIONAL_PROGRAMMING**: dữ liệu nghiệp vụ là **giá trị bất biến**, các bước tính toán là **phép biến đổi thuần**, dữ liệu có kiểu và invariant rõ ràng, còn đọc/ghi I/O nằm bên ngoài.

~~~text
Đơn hàng + chính sách giá
        |
        v
    validate
        |
        v
Tổng trước giảm giá
        |
        v
Tính giảm giá toàn hóa đơn
        |
        v
Phân bổ giảm giá về các dòng
        |
        v
Tổng sau giảm giá
        |
        v
Tính thuế trên tổng sau giảm giá
        |
        v
HÓA ĐƠN BẤT BIẾN (có thể kiểm tra đối soát)
~~~

**Mục tiêu sau bài:**

- Biết chuyển yêu cầu tính tiền thành các **bất biến (invariant) có thể kiểm thử** thay vì viết một chuỗi biểu thức không giải thích được.
- Xây `CurrencyCode`, `Money`, `Rate`, `OrderLine`, `InvoiceLine`, `Invoice` bằng `record` và defensive copy.
- Không dùng số thực nhị phân cho tổng tiền; dùng **đơn vị tiền nhỏ nhất** cùng `BigInteger` để tính chính xác.
- Phân biệt **làm tròn ở cấp dòng** và **làm tròn ở cấp hóa đơn**, chọn một chính sách có tên.
- Biết phân bổ một tổng giảm giá đã làm tròn vào từng dòng bằng **phương pháp phần dư lớn nhất** với quy tắc giải hòa xác định.
- Viết **pure function** `createInvoice(draft, policy)`, không gọi clock, random, network, file hoặc repository.
- Kiểm thử tính đúng đắn, bất biến, số tiền cực lớn, lỗi tiền tệ, độ ổn định khi hoán vị dòng, và **đẳng thức đối soát**.
- Nhận ra những thứ cần thiết trong production nhưng thuộc ranh giới khác: thuế theo khu vực, persistence, idempotency, refund, versioning, concurrency và audit.

Ví dụ sử dụng **Java 17**, không đòi thư viện runtime bên ngoài. Phần test minh họa bằng **JUnit Jupiter 5** (cần khai báo dependency trong dự án). Quy tắc giảm giá/thuế trong bài là **quy tắc mô phỏng được xác định rõ**, không phải quy định pháp luật hoặc hướng dẫn thuế cho một quốc gia cụ thể.

## 1. Từ bài toán thực tế đến hợp đồng dữ liệu

Giả sử giỏ hàng gồm:

| Mã dòng | SKU | Số lượng | Đơn giá | Thành tiền trước giảm |
| --- | --- | ---: | ---: | ---: |
| `L02` | `JAVA` | 2 | 125.000 VND | 250.000 VND |
| `L01` | `FP` | 1 | 79.000 VND | 79.000 VND |
| `L03` | `NOTE` | 3 | 19.500 VND | 58.500 VND |
| **Tổng** | | | | **387.500 VND** |

Chính sách mô phỏng: **giảm giá 10% trên tổng trước giảm**, rồi **tính thuế 8% trên tổng sau giảm**. Cả hai phần trăm đều tính ở **cấp hóa đơn**, không áp dụng lần lượt từng dòng rồi làm tròn độc lập.

~~~text
Subtotal                   387.500 VND
Giảm giá 10%                38.750 VND
Net sau giảm               348.750 VND
Thuế 8% trên Net            27.900 VND
Tổng thanh toán            376.650 VND
~~~

### 1.1. Hợp đồng nghiệp vụ phải trả lời điều gì?

Trước khi viết code, xác định:

1. **Tiền tệ:** tất cả dòng trong một hóa đơn dùng cùng một currency.
2. **Đơn vị:** tiền lưu bằng **đơn vị nhỏ nhất của đồng tiền**, không lưu số thực nhị phân.
3. **Số lượng:** số nguyên dương; giá đơn vị có thể bằng 0 cho hàng miễn phí.
4. **Giảm giá:** giá trị trong khoảng 0–100% và tính trên subtotal.
5. **Thuế:** trong bài tính trên net sau giảm giá; không có nhiều loại thuế hoặc miễn trừ.
6. **Làm tròn:** HALF_UP đến đúng một đơn vị tiền nhỏ nhất, tại các điểm được chỉ định.
7. **Phân bổ:** tổng discount từng dòng **phải đúng bằng** discount của toàn hóa đơn.
8. **Đối soát:** subtotal − discount = net; net + tax = total.
9. **Bất biến:** output không thể bị thay đổi qua reference đến list đầu vào, dòng hàng hoặc bảng giá.
10. **Thứ tự:** các dòng xuất ra được sắp theo `lineId`; hòa điểm khi phân bổ được giải bằng `lineId`.

Nếu một công ty chọn chính sách khác, ví dụ **làm tròn từng dòng trước khi cộng** hoặc thuế có nhiều mức theo SKU, cần tạo **một hợp đồng và bộ kiểm thử khác**. Không nên im lặng sửa thứ tự các phép tính vì điều đó làm đổi số tiền.

### 1.2. Thành phần Functional Programming

| Tư duy FP | Áp dụng trong bài |
| --- | --- |
| Pure function | `createInvoice(draft, policy)` chỉ tính từ input bất biến |
| Immutable data | `record`, `List.copyOf`, `BigInteger` |
| Higher-order functions | `map`, `sorted`, `reduce`, comparator, factory |
| Function composition | Dòng → gross → phân bổ → net → tax → Invoice |
| Algebraic properties | Tổng `BigInteger` kết hợp, đơn vị 0, các phương trình đối soát |
| Explicit effects | Database, clock, gửi email nằm ngoài core |
| Testability | Cùng input luôn cho cùng giá trị; kiểm law/property |

## 2. Giá trị tiền không chỉ là một con số

Sai lầm đơn giản:

~~~java
double total = 0.1 + 0.2;
System.out.println(total); // 0.30000000000000004
~~~

`double` là số thực dấu phẩy động nhị phân, không biểu diễn chính xác mọi phân số thập phân. Trong hệ thống hóa đơn, kết hợp số tiền với chính sách làm tròn ngầm sẽ làm kiểm thử và đối soát khó hơn.

### 2.1. Chọn đơn vị nhỏ nhất

Ta biểu diễn:

~~~text
Money(minorUnits = 125000, currency = VND)
Money(minorUnits = 1234, currency = USD)
~~~

Với **VND**, ví dụ dùng đơn vị nhỏ nhất là **1 đồng**; `125000` nghĩa là 125.000 VND. Với **USD**, nếu ứng dụng làm việc theo cent, `1234` nghĩa là 12,34 USD. `Money` không tự suy ra dấu thập phân để in; việc hiển thị thuộc adapter tùy currency/locale và chính sách tiền tệ.

**Không bao giờ** cộng `Money(VND, 1000)` với `Money(USD, 1000)` rồi cho kết quả là 2000 mà không có tỷ giá và quy tắc chuyển đổi.

### 2.2. Vì sao dùng `BigInteger`?

`long` hiệu quả cho nhiều hệ thống, nhưng có giới hạn khoảng \(\pm 9,22\times10^{18}\). Số lượng rất lớn, phép cộng nhiều dòng hoặc kết quả nhập liệu bất thường có thể gây overflow. Với `BigInteger`:

- Các phép cộng/nhân **chính xác trên số nguyên**.
- Không có overflow hữu hạn theo kiểu primitive; vẫn **bị giới hạn CPU và bộ nhớ**.
- Phép tính dễ biểu diễn bằng các luật đại số.
- Có thể bổ sung giới hạn nghiệp vụ nếu hệ thống chỉ chấp nhận một mức tiền tối đa.

Đánh đổi: `BigInteger` cấp phát object và chậm hơn arithmetic primitive trong nhiều workload. Ở bài thực hành, ta ưu tiên **đúng về số học**, rồi bàn tối ưu ở phần sau.

### 2.3. Tiền không âm có phải lựa chọn duy nhất?

Bài mô hình hóa **dòng mua hàng và hóa đơn thu tiền**, nên `Money` từ chối số âm. Một hệ thống kế toán có **hoàn tiền, điều chỉnh âm, bút toán ghi nợ/ghi có** sẽ cần mô hình khác: có thể là `SignedMoney`, `Adjustment`, `CreditNote`, hoặc các loại nghiệp vụ phân biệt rõ. Không nên bỏ điều kiện non-negative chỉ để “cho phép mọi thứ” mà không có quy tắc điều chỉnh.

## 3. CurrencyCode và Money như các value object

Value object mô tả **giá trị và các luật của nó**; hai giá trị bằng nhau không cần là cùng một reference.

~~~java
record CurrencyCode(String code) {
    CurrencyCode {
        code = java.util.Objects.requireNonNull(code, "code")
            .strip()
            .toUpperCase(java.util.Locale.ROOT);
        if (!code.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Invalid currency syntax");
        }
    }
}
~~~

Validator minh họa chỉ kiểm **cú pháp ba chữ cái**, **chưa xác nhận mã được ISO 4217 công nhận**. Một ứng dụng thực nên tích hợp danh sách currency được hỗ trợ và chính sách fraction digits riêng.

~~~java
record Money(java.math.BigInteger minorUnits, CurrencyCode currency) {
    Money {
        java.util.Objects.requireNonNull(minorUnits, "minorUnits");
        java.util.Objects.requireNonNull(currency, "currency");
        if (minorUnits.signum() < 0) {
            throw new IllegalArgumentException("Money must be non-negative");
        }
    }

    static Money of(long amount, CurrencyCode currency) {
        return new Money(
            java.math.BigInteger.valueOf(amount), currency
        );
    }

    static Money zero(CurrencyCode currency) {
        return new Money(java.math.BigInteger.ZERO, currency);
    }

    private void requireSameCurrency(Money other) {
        java.util.Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Currency mismatch");
        }
    }

    Money plus(Money other) {
        requireSameCurrency(other);
        return new Money(minorUnits.add(other.minorUnits), currency);
    }

    Money minus(Money other) {
        requireSameCurrency(other);
        return new Money(minorUnits.subtract(other.minorUnits), currency);
    }

    Money times(long quantity) {
        if (quantity < 0) {
            throw new IllegalArgumentException("Negative quantity");
        }
        return new Money(
            minorUnits.multiply(java.math.BigInteger.valueOf(quantity)),
            currency
        );
    }
}
~~~

Trong chương trình đầy đủ ở phần sau, các kiểu này được khai báo bên trong một class chính; đoạn trên giúp nhìn rõ trách nhiệm của mỗi value object.

### 3.1. Các bất biến của Money

~~~text
minorUnits >= 0
currency != null
Money(a, VND) + Money(b, VND) = Money(a+b, VND)
Money(a, VND) + Money(b, USD) -> IllegalArgumentException
Money(a, VND) - Money(b, VND) chỉ hợp lệ khi a >= b
Money(a, VND) × quantity >= 0 khi quantity >= 0
~~~

Constructor tạo `Money` mới sẽ kiểm số âm, nên `minus` tự từ chối việc trừ quá số tiền có. **Không dùng null để diễn đạt “không có giá”**; không có giá là một lỗi validation/lookup hoặc một trạng thái miền rõ.

### 3.2. Không sử dụng identity để so tiền

~~~java
Money a = Money.of(100, new CurrencyCode("VND"));
Money b = Money.of(100, new CurrencyCode("vnd"));

System.out.println(a.equals(b)); // true
// a == b thường false và không phải cách so giá trị.
~~~

Hai record có giá trị bằng nhau; việc tạo object mới không làm ý nghĩa số tiền thay đổi. Đây là nền tảng để tạo snapshot, test kết quả và cache giá trị nếu cần.

## 4. Rate: biểu diễn tỷ lệ bằng basis points

Để tránh đọc `10%` thành `0.1` kiểu `double`, ta biểu diễn tỷ lệ bằng **basis point**:

~~~text
1 bp     = 0,01%
800 bps  = 8%
1000 bps = 10%
10000 bps= 100%
~~~

Trong bài, rate được giới hạn **0–10000 bps** cho cả discount và VAT vì đây là mô hình minh họa.

### 4.1. Quy tắc làm tròn có tên

Với số tiền không âm \(A\) tính bằng đơn vị nhỏ nhất và tỷ lệ \(r\) bps:

\[
\operatorname{roundHalfUp}\left(\frac{A\times r}{10000}\right).
\]

**HALF_UP** trên số không âm nghĩa là phần lẻ **từ 0,5 trở lên** làm tròn lên; dưới 0,5 làm tròn xuống. Trong Java `BigInteger`, có thể tính bằng `divideAndRemainder` mà không dùng `double`.

~~~java
static java.math.BigInteger halfUpNonNegative(
        java.math.BigInteger numerator,
        java.math.BigInteger denominator) {
    if (numerator.signum() < 0 || denominator.signum() <= 0) {
        throw new IllegalArgumentException("Invalid rounding inputs");
    }
    java.math.BigInteger[] qr = numerator.divideAndRemainder(denominator);
    return qr[1].shiftLeft(1).compareTo(denominator) >= 0
        ? qr[0].add(java.math.BigInteger.ONE)
        : qr[0];
}
~~~

Ví dụ:

~~~text
Amount 11 đơn vị, rate 3333 bps
11 × 3333 / 10000 = 3,6663 -> 4 đơn vị.

Amount 1 đơn vị, rate 5000 bps
1 × 5000 / 10000 = 0,5 -> 1 đơn vị.

Amount 8 đơn vị, rate 800 bps
8 × 800 / 10000 = 0,64 -> 1 đơn vị.
~~~

Quy tắc này không khẳng định là cách làm tròn pháp lý cho mọi quốc gia hay loại thuế. Một ứng dụng cần **tên policy**, version và kiểm thử theo yêu cầu nghiệp vụ cụ thể.

### 4.2. Vì sao tránh `double` rồi `Math.round`?

Số nhị phân có thể biểu diễn gần đúng tỷ lệ thập phân; áp dụng nhiều phép nhân/chia có thể làm sai phân số gần ranh giới làm tròn. `BigInteger` giữ tử số/mẫu số nguyên chính xác đến thời điểm rounding. Nếu dùng `BigDecimal`, phải thiết lập `scale`, `RoundingMode` và điểm làm tròn rõ ràng; **chọn kiểu số chưa đủ nếu không định nghĩa policy**.

## 5. Định nghĩa dữ liệu đầu vào và đầu ra bất biến

Một hóa đơn không nên giữ tham chiếu tới `ArrayList` giỏ hàng do caller có thể `clear`, `sort` hoặc thay dòng sau khi tính xong.

Ta sẽ dùng:

~~~text
InvoiceDraft(invoiceId, currency, List<OrderLine>)
  - OrderLine(lineId, sku, quantity, unitPrice)

PricingPolicy(discountRate, vatRate)

createInvoice(InvoiceDraft, PricingPolicy) -> Invoice

Invoice(invoiceId, currency, List<InvoiceLine>,
        subtotal, discount, net, vat, total)
  - InvoiceLine(lineId, sku, quantity, unitPrice,
                gross, discount, net)
~~~

`InvoiceDraft` là **snapshot của dữ liệu cần tính**, khác với một giỏ hàng mutable trong UI hoặc ORM. `Invoice` là **kết quả giá trị** đã được kiểm tra tính nhất quán, không phải một entity mutable có setter.

### 5.1. Các invariant quan trọng

| Value object | Invariant |
| --- | --- |
| `CurrencyCode` | Mã đã chuẩn hóa, đúng cú pháp, không null |
| `Money` | Không âm, currency có mặt |
| `Rate` | 0–10000 bps |
| `OrderLine` | ID/SKU không rỗng, quantity dương, unit price có mặt |
| `InvoiceDraft` | Có ít nhất một dòng; ID dòng duy nhất; tiền tệ trùng |
| `InvoiceLine` | gross = unitPrice × quantity; net = gross − discount |
| `Invoice` | Sum(gross lines) = subtotal; sum(discount lines) = discount; sum(net lines) = net; net + VAT = total |

Các invariant được kiểm ngay ở **constructor** hoặc **hàm factory**. Điều này giảm khả năng một giá trị sai được lan qua nhiều bước xử lý.

### 5.2. Tại sao `record` vẫn cần defensive copy?

~~~java
record Draft(List<String> skus) {}

List<String> mutable = new java.util.ArrayList<>(List.of("JAVA"));
Draft bad = new Draft(mutable);
mutable.add("FP");

System.out.println(bad.skus()); // [JAVA, FP]
~~~

`record` sinh field final, nhưng không deep-copy object được tham chiếu. Dùng compact constructor:

~~~java
record SafeDraft(List<String> skus) {
    SafeDraft {
        skus = List.copyOf(skus);
    }
}
~~~

Trong bài đầy đủ, mỗi phần tử của List là **record chỉ chứa các kiểu bất biến**, nên `List.copyOf` đủ để cắt alias tới mutable List ngoài. Nếu trong tương lai thêm `List<MutableTag>` vào mỗi dòng, lại phải bảo vệ từng phần tử.

## 6. Định nghĩa thứ tự phép tính trước khi code

Ta đặt:

- \(g_i\): gross của dòng \(i\) = đơn giá × số lượng.
- \(S\): subtotal = tổng mọi \(g_i\).
- \(r_d\): discount rate bps.
- \(D\): tổng giảm giá = `roundHalfUp(S × r_d / 10000)`.
- \(N\): net sau giảm = \(S - D\).
- \(r_t\): tax rate bps.
- \(T\): thuế = `roundHalfUp(N × r_t / 10000)`.
- \(P\): tổng thanh toán = \(N + T\).

\[
\begin{aligned}
S &= \sum_i g_i\\
D &= \operatorname{HALF\_UP}(S\cdot r_d/10000)\\
N &= S-D\\
T &= \operatorname{HALF\_UP}(N\cdot r_t/10000)\\
P &= N+T.
\end{aligned}
\]

Các giá trị được tính bằng **đơn vị nhỏ nhất, kiểu số nguyên chính xác**; `HALF_UP` áp dụng tại **hai điểm**: tổng discount và tổng tax.

### 6.1. Các phương trình đối soát

~~~text
subtotal = sum(line.gross)
discount = sum(line.discount)
net      = sum(line.net)
subtotal = discount + net
total    = net + tax
all money fields have same currency
0 <= line.discount <= line.gross
0 <= discount <= subtotal
~~~

Với invariant này, một hóa đơn không thể hợp lệ nếu tổng giảm trên các dòng khác tổng giảm của hóa đơn, dù số tiền thanh toán cuối tình cờ đúng.

### 6.2. Vì sao không đổi thứ tự thuế và giảm giá?

Giả sử \(S=100\), discount 10%, tax 8%:

~~~text
Chính sách của bài:
  discount = 10
  net = 90
  tax = 7 (HALF_UP của 7,2 đơn vị)
  total = 97

Nếu đánh tax trên subtotal trước:
  tax = 8
  discount = 10
  total = 98
~~~

Ở ví dụ này, `90 × 8% = 7,2`, làm tròn theo HALF_UP thành **7** đơn vị; hai phương pháp cho số tiền khác nhau. **Không có một thứ tự mặc định cho mọi nghiệp vụ**; phải quyết định theo đặc tả, hợp đồng và quy tắc thuế áp dụng.

## 7. Phân bổ giảm giá: tổng dòng phải đúng bằng tổng hóa đơn

Tổng discount \(D\) được làm tròn ở **cấp hóa đơn**. Nếu tính và làm tròn chiết khấu **độc lập trên từng dòng**, tổng của chúng có thể không bằng \(D\).

### 7.1. Phản ví dụ ba dòng giá 1 đơn vị

~~~text
Dòng A: 1 đơn vị
Dòng B: 1 đơn vị
Dòng C: 1 đơn vị
Subtotal = 3
Giảm giá = 3333 bps ≈ 33,33%

Discount cấp hóa đơn:
  HALF_UP(3 × 3333 / 10000) = 1

Nếu làm tròn từng dòng:
  HALF_UP(1 × 3333 / 10000) = 0
  HALF_UP(1 × 3333 / 10000) = 0
  HALF_UP(1 × 3333 / 10000) = 0
  Tổng discount dòng = 0 != 1
~~~

Không nên **ép tổng hóa đơn** bằng cách âm thầm thay rate hoặc cộng một khoản chênh lệch “không rõ nguồn gốc”. Ta cần một quy tắc phân bổ tất định.

### 7.2. Phương pháp phần dư lớn nhất (largest remainder)

Sau khi tính tổng giảm \(D\) và subtotal \(S>0\), mỗi dòng có **phần giảm lý tưởng**:

\[
q_i = D \cdot g_i/S.
\]

Thuật toán:

1. Tính `base_i = floor(D × gross_i / subtotal)` bằng phép chia nguyên.
2. Ghi lại `remainder_i = (D × gross_i) mod subtotal`.
3. Tính `leftover = D − sum(base_i)`.
4. Cấp thêm **1 đơn vị nhỏ nhất** cho các dòng có remainder lớn nhất, cho đến khi hết leftover.
5. Nếu remainder bằng nhau, ưu tiên `lineId` **tăng dần**, không phụ thuộc lịch chạy hoặc thứ tự đầu vào.

~~~text
D = 1, S = 3

      gross   quota     floor   remainder
A       1      1/3       0         1
B       1      1/3       0         1
C       1      1/3       0         1

leftover = 1 - 0 = 1
Tất cả remainder bằng nhau -> lineId A nhận 1.

Discount lines: A=1, B=0, C=0
Tổng           1    = D
~~~

Với gross không âm và \(0\le D\le S\), thuật toán bảo đảm:

~~~text
sum(discount_i) = D
0 <= discount_i <= gross_i
net_i = gross_i - discount_i >= 0
sum(net_i) = S - D
~~~

### 7.3. Trường hợp subtotal bằng 0

Nếu tất cả dòng là hàng miễn phí, subtotal `0`, nên discount phải `0`. **Không được chia cho `S=0`** trong thuật toán phân bổ. Khi ấy mỗi dòng nhận discount `0`, net `0`, tax `0`, total `0`.

### 7.4. Lựa chọn thuật toán không phải sự thật pháp lý

Một hệ thống thực có thể dùng **giảm theo dòng**, giảm theo nhóm hàng, ưu tiên dòng được khuyến mại, hoặc một phương pháp allocation khác. Largest remainder ở đây được chọn vì nó:

- Đối soát chính xác theo đơn vị nhỏ nhất.
- Công bằng tương đối theo trọng số gross.
- Có tie-breaker ổn định và kiểm thử được.
- Không phụ thuộc `double`.

**Quy tắc đã phát hành phải được version hóa** nếu sau này đổi thuật toán, vì kết quả từng dòng và refund có thể thay đổi dù grand total giống nhau.

## 8. Case study hoàn chỉnh Java 17: ImmutableInvoicePractice

Đây là chương trình độc lập minh họa toàn bộ luồng. Các `record` là **kiểu lồng trong một class** để có thể đặt mã trong cùng một tệp `ImmutableInvoicePractice.java`. Trong ứng dụng thật, mỗi value object có thể được tách thành một file riêng tùy cách đóng gói.

### 8.1. Mã nguồn đầy đủ

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;

public final class ImmutableInvoicePractice {

    private static final BigInteger BPS =
        BigInteger.valueOf(10_000);

    record CurrencyCode(String code) {
        CurrencyCode {
            code = Objects.requireNonNull(code, "code")
                .strip().toUpperCase(Locale.ROOT);
            if (!code.matches("[A-Z]{3}")) {
                throw new IllegalArgumentException(
                    "Invalid currency syntax"
                );
            }
        }
    }

    record Money(BigInteger minorUnits, CurrencyCode currency) {
        Money {
            Objects.requireNonNull(minorUnits, "minorUnits");
            Objects.requireNonNull(currency, "currency");
            if (minorUnits.signum() < 0) {
                throw new IllegalArgumentException(
                    "Money must be non-negative"
                );
            }
        }

        static Money of(long units, CurrencyCode currency) {
            return new Money(BigInteger.valueOf(units), currency);
        }

        static Money zero(CurrencyCode currency) {
            return new Money(BigInteger.ZERO, currency);
        }

        private void checkCurrency(Money other) {
            Objects.requireNonNull(other, "other");
            if (!currency.equals(other.currency)) {
                throw new IllegalArgumentException("Currency mismatch");
            }
        }

        Money plus(Money other) {
            checkCurrency(other);
            return new Money(minorUnits.add(other.minorUnits), currency);
        }

        Money minus(Money other) {
            checkCurrency(other);
            return new Money(minorUnits.subtract(other.minorUnits), currency);
        }

        Money times(long quantity) {
            if (quantity < 0) {
                throw new IllegalArgumentException("Negative quantity");
            }
            return new Money(
                minorUnits.multiply(BigInteger.valueOf(quantity)),
                currency
            );
        }
    }

    record Rate(int basisPoints) {
        Rate {
            if (basisPoints < 0 || basisPoints > 10_000) {
                throw new IllegalArgumentException(
                    "Rate must be in [0,10000]"
                );
            }
        }

        Money apply(Money amount) {
            Objects.requireNonNull(amount, "amount");
            BigInteger numerator = amount.minorUnits()
                .multiply(BigInteger.valueOf(basisPoints));
            return new Money(
                roundHalfUpNonNegative(numerator, BPS),
                amount.currency()
            );
        }
    }

    record PricingPolicy(Rate discountRate, Rate taxRate) {
        PricingPolicy {
            Objects.requireNonNull(discountRate, "discountRate");
            Objects.requireNonNull(taxRate, "taxRate");
        }
    }

    record OrderLine(
        String lineId, String sku, long quantity, Money unitPrice
    ) {
        OrderLine {
            lineId = Objects.requireNonNull(lineId, "lineId").strip();
            sku = Objects.requireNonNull(sku, "sku")
                .strip().toUpperCase(Locale.ROOT);
            Objects.requireNonNull(unitPrice, "unitPrice");
            if (lineId.isEmpty() || sku.isEmpty() || quantity <= 0) {
                throw new IllegalArgumentException("Invalid order line");
            }
        }
    }

    record InvoiceDraft(
        String invoiceId,
        CurrencyCode currency,
        List<OrderLine> lines
    ) {
        InvoiceDraft {
            invoiceId = Objects.requireNonNull(
                invoiceId, "invoiceId"
            ).strip();
            Objects.requireNonNull(currency, "currency");
            lines = List.copyOf(
                Objects.requireNonNull(lines, "lines")
            );
            if (invoiceId.isEmpty() || lines.isEmpty()) {
                throw new IllegalArgumentException(
                    "Invoice ID and lines are required"
                );
            }

            Set<String> ids = new HashSet<>();
            for (OrderLine line : lines) {
                if (!line.unitPrice().currency().equals(currency)) {
                    throw new IllegalArgumentException(
                        "Mixed currencies"
                    );
                }
                if (!ids.add(line.lineId())) {
                    throw new IllegalArgumentException(
                        "Duplicate line ID: " + line.lineId()
                    );
                }
            }
        }
    }

    record InvoiceLine(
        String lineId, String sku, long quantity,
        Money unitPrice, Money gross, Money discount, Money net
    ) {
        InvoiceLine {
            Objects.requireNonNull(lineId, "lineId");
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(unitPrice, "unitPrice");
            Objects.requireNonNull(gross, "gross");
            Objects.requireNonNull(discount, "discount");
            Objects.requireNonNull(net, "net");

            if (lineId.isBlank() || sku.isBlank() || quantity <= 0) {
                throw new IllegalArgumentException(
                    "Invalid invoice line"
                );
            }
            if (!gross.equals(unitPrice.times(quantity))
                    || !net.equals(gross.minus(discount))) {
                throw new IllegalArgumentException(
                    "Invoice line does not reconcile"
                );
            }
        }
    }

    record Invoice(
        String invoiceId,
        CurrencyCode currency,
        List<InvoiceLine> lines,
        Money subtotal,
        Money discount,
        Money net,
        Money tax,
        Money total
    ) {
        Invoice {
            Objects.requireNonNull(invoiceId, "invoiceId");
            Objects.requireNonNull(currency, "currency");
            lines = List.copyOf(
                Objects.requireNonNull(lines, "lines")
            );
            Objects.requireNonNull(subtotal, "subtotal");
            Objects.requireNonNull(discount, "discount");
            Objects.requireNonNull(net, "net");
            Objects.requireNonNull(tax, "tax");
            Objects.requireNonNull(total, "total");

            if (invoiceId.isBlank() || lines.isEmpty()) {
                throw new IllegalArgumentException("Empty invoice");
            }

            Money sumGross = Money.zero(currency);
            Money sumDiscount = Money.zero(currency);
            Money sumNet = Money.zero(currency);
            String lastId = null;

            for (InvoiceLine line : lines) {
                if (lastId != null
                        && lastId.compareTo(line.lineId()) >= 0) {
                    throw new IllegalArgumentException(
                        "Lines must be sorted and have unique IDs"
                    );
                }
                lastId = line.lineId();

                sumGross = sumGross.plus(line.gross());
                sumDiscount = sumDiscount.plus(line.discount());
                sumNet = sumNet.plus(line.net());
            }

            if (!subtotal.equals(sumGross)
                    || !discount.equals(sumDiscount)
                    || !net.equals(sumNet)
                    || !subtotal.equals(discount.plus(net))
                    || !total.equals(net.plus(tax))) {
                throw new IllegalArgumentException(
                    "Invoice totals do not reconcile"
                );
            }
        }
    }

    private record GrossLine(OrderLine input, Money gross) {}

    private record RemainderShare(
        int index, BigInteger remainder
    ) {}

    // HALF_UP cho tử số không âm và mẫu số dương.
    private static BigInteger roundHalfUpNonNegative(
            BigInteger numerator, BigInteger denominator) {
        if (numerator.signum() < 0 || denominator.signum() <= 0) {
            throw new IllegalArgumentException("Invalid division inputs");
        }
        BigInteger[] qr = numerator.divideAndRemainder(denominator);
        return qr[1].shiftLeft(1).compareTo(denominator) >= 0
            ? qr[0].add(BigInteger.ONE)
            : qr[0];
    }

    // Chia D theo gross; tie-break bằng ID sau khi sắp xếp.
    private static BigInteger[] allocateDiscount(
            List<GrossLine> rows, Money subtotal, Money discount) {
        BigInteger[] allocated = new BigInteger[rows.size()];
        Arrays.fill(allocated, BigInteger.ZERO);

        if (subtotal.minorUnits().signum() == 0) {
            // Với chính sách của bài, discount khi S=0 cũng bằng 0.
            return allocated;
        }

        BigInteger used = BigInteger.ZERO;
        List<RemainderShare> shares = new ArrayList<>();
        BigInteger denominator = subtotal.minorUnits();
        BigInteger d = discount.minorUnits();

        for (int i = 0; i < rows.size(); i++) {
            BigInteger numerator = d.multiply(
                rows.get(i).gross().minorUnits()
            );
            BigInteger[] qr =
                numerator.divideAndRemainder(denominator);

            allocated[i] = qr[0];
            used = used.add(qr[0]);
            shares.add(new RemainderShare(i, qr[1]));
        }

        // Xếp remainder giảm, hòa thì lineId tăng.
        shares.sort(
            Comparator.comparing(RemainderShare::remainder)
                .reversed()
                .thenComparing(
                    share -> rows.get(share.index()).input().lineId()
                )
        );

        int leftover = d.subtract(used).intValueExact();
        for (int j = 0; j < leftover; j++) {
            int index = shares.get(j).index();
            allocated[index] = allocated[index].add(BigInteger.ONE);
        }
        return allocated;
    }

    // Functional core: chỉ đọc hai giá trị bất biến.
    static Invoice createInvoice(
            InvoiceDraft draft, PricingPolicy policy) {
        Objects.requireNonNull(draft, "draft");
        Objects.requireNonNull(policy, "policy");

        List<GrossLine> rows = draft.lines().stream()
            .sorted(Comparator.comparing(OrderLine::lineId))
            .map(line -> new GrossLine(
                line,
                line.unitPrice().times(line.quantity())
            ))
            .toList();

        Money subtotal = rows.stream()
            .map(GrossLine::gross)
            .reduce(Money.zero(draft.currency()), Money::plus);

        Money discount = policy.discountRate().apply(subtotal);
        BigInteger[] shares =
            allocateDiscount(rows, subtotal, discount);

        // Mutable List cục bộ không được trao cho caller.
        List<InvoiceLine> computed = new ArrayList<>();
        for (int i = 0; i < rows.size(); i++) {
            GrossLine row = rows.get(i);
            Money lineDiscount = new Money(
                shares[i], draft.currency()
            );
            Money lineNet = row.gross().minus(lineDiscount);

            computed.add(new InvoiceLine(
                row.input().lineId(),
                row.input().sku(),
                row.input().quantity(),
                row.input().unitPrice(),
                row.gross(),
                lineDiscount,
                lineNet
            ));
        }

        Money net = subtotal.minus(discount);
        Money tax = policy.taxRate().apply(net);
        Money total = net.plus(tax);

        // Constructor Invoice kiểm lại toàn bộ phương trình.
        return new Invoice(
            draft.invoiceId(),
            draft.currency(),
            computed,
            subtotal,
            discount,
            net,
            tax,
            total
        );
    }

    public static void main(String[] args) {
        CurrencyCode vnd = new CurrencyCode("vnd");
        List<OrderLine> mutableCart = new ArrayList<>(List.of(
            new OrderLine("L02", " java ", 2, Money.of(125_000, vnd)),
            new OrderLine("L01", "FP", 1, Money.of(79_000, vnd)),
            new OrderLine("L03", "NOTE", 3, Money.of(19_500, vnd))
        ));

        InvoiceDraft draft = new InvoiceDraft(
            "INV-001", vnd, mutableCart
        );
        PricingPolicy policy = new PricingPolicy(
            new Rate(1_000), new Rate(800)
        );

        Invoice invoice = createInvoice(draft, policy);
        System.out.println(
            invoice.lines().stream()
                .map(InvoiceLine::lineId).toList()
        ); // [L01, L02, L03]

        System.out.println(invoice.subtotal().minorUnits()); // 387500
        System.out.println(invoice.discount().minorUnits()); // 38750
        System.out.println(invoice.net().minorUnits());      // 348750
        System.out.println(invoice.tax().minorUnits());      // 27900
        System.out.println(invoice.total().minorUnits());    // 376650

        // Thay đổi List gốc không được làm đổi InvoiceDraft.
        mutableCart.clear();
        System.out.println(draft.lines().size()); // 3
        System.out.println(
            createInvoice(draft, policy).equals(invoice)
        ); // true
    }
}
~~~

### 8.2. Thiết kế ưu tiên *invariant-first*

Mã cố tình kiểm đối soát trong constructor `Invoice`, thay vì chỉ tin rằng `createInvoice` luôn đúng. Điều này giúp:

- Một đoạn code khác không thể dễ dàng tạo `Invoice` có dòng tổng 100 nhưng subtotal 99.
- Test có thể tạo một hóa đơn sai có chủ ý và xác minh bị từ chối.
- Nếu sau này đổi thuật toán phân bổ, lỗi làm lệch dòng/tổng được phát hiện ở **điểm tạo giá trị**.
- Khi serialize/deserialize hoặc thay factory, invariant còn là tài liệu sống về dạng hóa đơn hợp lệ.

Tuy nhiên, `Invoice` không tự lưu chính sách `Rate` đã dùng để kiểm lại discount/tax theo rate ban đầu; constructor chỉ xác minh **đối soát**. Nếu hóa đơn đã phát hành cần replay/audit đầy đủ, hãy lưu **pricing policy version, nguồn bảng giá và các input pháp lý cần thiết** trong snapshot/hồ sơ phát hành.

### 8.3. Vì sao có mutation cục bộ nhưng vẫn là pure function?

`allocateDiscount` dùng `BigInteger[] allocated`, `ArrayList` để sort phần dư; `createInvoice` dùng `ArrayList<InvoiceLine> computed`. Những cấu trúc này:

- Được tạo mới trong một lời gọi.
- Không sửa input do caller sở hữu.
- Không bị đưa ra ngoài như một mutable reference.
- Chỉ giữ/biến đổi các record và `BigInteger` bất biến.
- Được bảo vệ bằng `List.copyOf` khi tạo `Invoice`.

Vì vậy, **hành vi quan sát của `createInvoice` là hàm thuần** theo dữ liệu đầu vào, dù cách triển khai dùng mutation private để tính toán. Tính thuần nằm ở **hợp đồng đầu vào–đầu ra và tác dụng phụ**, không phải việc cấm mọi biến có thể gán lại.

## 9. Tự đối soát case study bằng tay

Các dòng sau khi sắp theo ID:

| ID | Gross | Discount được phân bổ | Net |
| --- | ---: | ---: | ---: |
| `L01` | 79.000 | 7.900 | 71.100 |
| `L02` | 250.000 | 25.000 | 225.000 |
| `L03` | 58.500 | 5.850 | 52.650 |
| **Tổng** | **387.500** | **38.750** | **348.750** |

Vì giảm 10% nên từng dòng tình cờ có giá trị nguyên; không cần cấp phần dư. Nhưng thuật toán ở mục 7 còn xử lý được trường hợp có phân số đơn vị tiền.

~~~text
Invariant 1:
  79.000 + 250.000 + 58.500 = 387.500

Invariant 2:
  7.900 + 25.000 + 5.850 = 38.750

Invariant 3:
  71.100 + 225.000 + 52.650 = 348.750

Invariant 4:
  387.500 - 38.750 = 348.750

Invariant 5:
  348.750 × 8% = 27.900

Invariant 6:
  348.750 + 27.900 = 376.650
~~~

**Quan sát quan trọng:** `createInvoice` cho kết quả được kiểm tra dựa trên các giá trị đầu vào **đã chụp**. Thứ tự gọi lambda, object identity của `BigInteger`, số lần bộ gom rác chạy hay việc compiler có inline phương thức không phải thành phần của mô hình hóa đơn.

## 10. Trace trường hợp phải làm tròn và phân bổ phần dư

Chọn ba dòng giá đúng **1 VND mỗi dòng** với `discountRate=3333 bps`, `taxRate=5000 bps`.

~~~text
Input (trước sắp):
  L-C: 1 VND
  L-A: 1 VND
  L-B: 1 VND

Sau sắp theo ID:
  L-A: 1
  L-B: 1
  L-C: 1

Subtotal  S = 3
Discount  D = HALF_UP(3 × 3333 / 10000) = 1

Quota mỗi dòng = 1/3.
Base mỗi dòng  = 0.
Leftover       = 1.

Tie theo lineId -> L-A nhận 1.

L-A: gross=1, discount=1, net=0
L-B: gross=1, discount=0, net=1
L-C: gross=1, discount=0, net=1

Net tổng = 2.
VAT 50% = HALF_UP(2 × 5000 / 10000) = 1.
Total   = 3.
~~~

Nếu lập trình viên làm tròn riêng mỗi dòng trước rồi cộng, cả ba discount đều thành 0 và invoice discount không bằng 1. Test cần phân biệt hai phương pháp thay vì chỉ kiểm số tiền trên dữ liệu “đẹp” vốn không làm lộ vấn đề làm tròn.

### 10.1. Nếu chỉ có một dòng giá 1 VND và discount 50%

~~~text
S = 1
D = HALF_UP(1 × 5000 / 10000) = 1
N = 0
T = 0
P = 0
~~~

Quy tắc HALF_UP tạo discount bằng một đơn vị, **không phải 0**. Nếu nghiệp vụ quy định HALF_EVEN, kết quả ở biên 0,5 có thể khác; bởi vậy test biên là bắt buộc.

### 10.2. Thuế cấp hóa đơn chưa được phân bổ cho dòng

Case study lưu `Invoice.tax()` **ở cấp hóa đơn**, không thêm `tax` vào mỗi `InvoiceLine`. Điều này là **có chủ ý** để tránh ngụ ý một chính sách phân bổ VAT theo dòng chưa được định nghĩa.

Nếu cần xuất thuế từng dòng, phải đặc tả một thuật toán phân bổ thứ hai (chẳng hạn trọng số **net sau discount**) với rounding/tie-breaker, miễn trừ và mức thuế đúng theo miền nghiệp vụ. **Không được tự áp dụng 8% cho từng dòng rồi kỳ vọng tổng khớp** với thuế cấp hóa đơn.

## 11. Lược đồ trạng thái và sự khác biệt giữa Draft, Invoice và Payment

~~~text
Mutable cart (UI/ORM)
      |
      v
InvoiceDraft: snapshot của các dòng định giá
      |
      | createInvoice(draft, policy) — pure
      v
Invoice: số tiền, thuế, phân bổ đã cố định
      |
      | hiệu ứng do shell quản lý
      v
Persisted invoice / Payment / Audit event
~~~

Không nên xem `Invoice` giống một `ShoppingCart` mutable. Giỏ hàng có thể tiếp tục thay đổi, nhưng **hóa đơn đã phát hành** nên thể hiện sự kiện và quy tắc tính tại một thời điểm đã định. Nếu đổi chính sách, có thể phát hành **hóa đơn điều chỉnh** hoặc **phiên bản dự thảo mới**, tùy quy tắc pháp lý/nghiệp vụ; không nên sửa âm thầm số tiền trong một object được dùng làm chứng từ lịch sử.

### 11.1. Functional core và imperative shell

~~~java
// Core không biết database:
Invoice invoice = ImmutableInvoicePractice.createInvoice(
    draftSnapshot, pricingPolicy
);

// Những lời gọi dưới là pseudocode lớp biên, không thuộc file runnable:
// repository.save(invoice);
// audit.recordInvoiceIssued(invoice.invoiceId(), invoice.total());
// paymentGateway.requestPayment(invoice.total());
~~~

Các lệnh lưu, audit, thanh toán đều có **side effect** và yêu cầu riêng về transaction, retry, idempotency và lỗi hệ thống. Chúng không nên xảy ra ngầm trong constructor của `Money` hoặc trong callback `map` dùng tính tổng.

### 11.2. Đơn giá phải là snapshot chứ không đọc live catalog

Trong case study, `OrderLine` chứa **đơn giá đã chụp**. Không có `repository.currentPrice(sku)` trong `createInvoice`. Nếu hệ thống thực nhận SKU và tự lấy giá:

~~~text
Imperative shell:
  OrderRequest + CatalogSnapshot
    -> validate + tạo InvoiceDraft với unitPrice rõ

Functional core:
  InvoiceDraft + PricingPolicy -> Invoice
~~~

Khi giá thay đổi, một yêu cầu mới sẽ tạo `InvoiceDraft` mới với đơn giá mới; hóa đơn cũ vẫn giữ giá được áp dụng lúc nó được tính. Điều này ngăn một lần truy cập catalog khác thời điểm làm sai tính tái lập.

## 12. Kiểm thử có cấu trúc: từ ví dụ sang bất biến

Trước khi viết test, nên chia mục tiêu thành các nhóm:

| Nhóm test | Điều cần chứng minh |
| --- | --- |
| Ví dụ chuẩn | 387.500 → giảm 38.750 → VAT 27.900 → tổng 376.650 |
| Decimal/rounding | 0,5 HALF_UP; phần dư phân bổ về đúng dòng |
| Invariant | Tổng dòng = tổng hóa đơn; net + tax = total |
| Input validation | Không chấp nhận quantity 0, duplicate ID, currency mismatch |
| Immutable/alias | Sửa list giỏ hàng sau chụp không đổi InvoiceDraft/Invoice |
| Equivalence | Cùng input theo giá trị tạo `Invoice.equals` tương đương |
| Canonical order | Hoán vị input không đổi output khi ID và policy giống nhau |
| Số lớn | `BigInteger` không overflow kiểu `long` khi nhân/tổng |
| Free goods | Giá 0 hợp lệ, subtotal và total 0 khi toàn bộ hàng miễn phí |
| Lỗi hợp đồng | Constructor Invoice từ chối dữ liệu không đối soát |

Với FP, kiểm thử không chỉ hỏi “output bằng bao nhiêu?” mà còn hỏi “**đầu vào có bị sửa không?**”, “**hàm có phụ thuộc trạng thái ẩn không?**”, và “**các luật tổng hợp có đúng với mọi dữ liệu hợp lệ không?**”.

## 13. Bộ kiểm thử JUnit Jupiter cho chương trình

Đặt lớp `ImmutableInvoicePracticeTest` **cùng package** với class chính và khai báo JUnit Jupiter trong dự án. Các kiểu lồng có quyền truy cập mặc định ở ví dụ, nên test trong cùng package có thể sử dụng chúng.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import org.junit.jupiter.api.Test;

class ImmutableInvoicePracticeTest {

    private static ImmutableInvoicePractice.CurrencyCode vnd() {
        return new ImmutableInvoicePractice.CurrencyCode("VND");
    }

    private static ImmutableInvoicePractice.PricingPolicy policy() {
        return new ImmutableInvoicePractice.PricingPolicy(
            new ImmutableInvoicePractice.Rate(1_000),
            new ImmutableInvoicePractice.Rate(800)
        );
    }

    private static ImmutableInvoicePractice.InvoiceDraft sample() {
        var currency = vnd();
        return new ImmutableInvoicePractice.InvoiceDraft(
            "INV-001",
            currency,
            List.of(
                new ImmutableInvoicePractice.OrderLine(
                    "L02", "JAVA", 2,
                    ImmutableInvoicePractice.Money.of(125_000, currency)
                ),
                new ImmutableInvoicePractice.OrderLine(
                    "L01", "FP", 1,
                    ImmutableInvoicePractice.Money.of(79_000, currency)
                ),
                new ImmutableInvoicePractice.OrderLine(
                    "L03", "NOTE", 3,
                    ImmutableInvoicePractice.Money.of(19_500, currency)
                )
            )
        );
    }

    private static void hasUnits(
            long expected, ImmutableInvoicePractice.Money actual) {
        assertEquals(BigInteger.valueOf(expected), actual.minorUnits());
        assertEquals(vnd(), actual.currency());
    }

    @Test
    void sampleInvoiceHasCorrectTotals() {
        var result = ImmutableInvoicePractice.createInvoice(
            sample(), policy()
        );

        hasUnits(387_500, result.subtotal());
        hasUnits(38_750, result.discount());
        hasUnits(348_750, result.net());
        hasUnits(27_900, result.tax());
        hasUnits(376_650, result.total());
    }

    @Test
    void lineDiscountsReconcileWithInvoiceDiscount() {
        var invoice = ImmutableInvoicePractice.createInvoice(
            sample(), policy()
        );

        assertEquals(List.of("L01", "L02", "L03"),
            invoice.lines().stream()
                .map(ImmutableInvoicePractice.InvoiceLine::lineId)
                .toList());

        hasUnits(7_900, invoice.lines().get(0).discount());
        hasUnits(25_000, invoice.lines().get(1).discount());
        hasUnits(5_850, invoice.lines().get(2).discount());

        var sumDiscount = invoice.lines().stream()
            .map(ImmutableInvoicePractice.InvoiceLine::discount)
            .reduce(
                ImmutableInvoicePractice.Money.zero(vnd()),
                ImmutableInvoicePractice.Money::plus
            );
        assertEquals(invoice.discount(), sumDiscount);
    }

    @Test
    void tieOnRemainderUsesLineId() {
        var c = vnd();
        var draft = new ImmutableInvoicePractice.InvoiceDraft(
            "TINY",
            c,
            List.of(
                new ImmutableInvoicePractice.OrderLine(
                    "L-C", "C", 1,
                    ImmutableInvoicePractice.Money.of(1, c)
                ),
                new ImmutableInvoicePractice.OrderLine(
                    "L-A", "A", 1,
                    ImmutableInvoicePractice.Money.of(1, c)
                ),
                new ImmutableInvoicePractice.OrderLine(
                    "L-B", "B", 1,
                    ImmutableInvoicePractice.Money.of(1, c)
                )
            )
        );
        var p = new ImmutableInvoicePractice.PricingPolicy(
            new ImmutableInvoicePractice.Rate(3_333),
            new ImmutableInvoicePractice.Rate(5_000)
        );

        var invoice = ImmutableInvoicePractice.createInvoice(draft, p);

        hasUnits(3, invoice.subtotal());
        hasUnits(1, invoice.discount());
        hasUnits(2, invoice.net());
        hasUnits(1, invoice.tax());
        hasUnits(3, invoice.total());

        assertEquals(List.of("L-A", "L-B", "L-C"),
            invoice.lines().stream()
                .map(ImmutableInvoicePractice.InvoiceLine::lineId)
                .toList());

        hasUnits(1, invoice.lines().get(0).discount());
        hasUnits(0, invoice.lines().get(1).discount());
        hasUnits(0, invoice.lines().get(2).discount());
    }

    @Test
    void halfUpRoundsExactlyOneHalfUp() {
        var c = vnd();
        var one = ImmutableInvoicePractice.Money.of(1, c);
        var half = new ImmutableInvoicePractice.Rate(5_000);

        hasUnits(1, half.apply(one));
        hasUnits(0, new ImmutableInvoicePractice.Rate(4_999)
            .apply(one));
    }

    @Test
    void freeGoodsRemainValidWithZeroSubtotal() {
        var c = vnd();
        var draft = new ImmutableInvoicePractice.InvoiceDraft(
            "FREE", c,
            List.of(new ImmutableInvoicePractice.OrderLine(
                "F1", "GIFT", 50,
                ImmutableInvoicePractice.Money.zero(c)
            ))
        );
        var invoice = ImmutableInvoicePractice.createInvoice(
            draft,
            new ImmutableInvoicePractice.PricingPolicy(
                new ImmutableInvoicePractice.Rate(3_333),
                new ImmutableInvoicePractice.Rate(800)
            )
        );

        hasUnits(0, invoice.subtotal());
        hasUnits(0, invoice.discount());
        hasUnits(0, invoice.net());
        hasUnits(0, invoice.tax());
        hasUnits(0, invoice.total());
    }

    @Test
    void valueSnapshotsIgnoreLaterSourceListChanges() {
        var c = vnd();
        var source = new ArrayList<>(List.of(
            new ImmutableInvoicePractice.OrderLine(
                "L1", "JAVA", 2,
                ImmutableInvoicePractice.Money.of(100, c)
            )
        ));
        var draft = new ImmutableInvoicePractice.InvoiceDraft(
            "SNAPSHOT", c, source
        );
        var p = new ImmutableInvoicePractice.PricingPolicy(
            new ImmutableInvoicePractice.Rate(0),
            new ImmutableInvoicePractice.Rate(0)
        );
        var before = ImmutableInvoicePractice.createInvoice(draft, p);

        source.clear();
        source.add(new ImmutableInvoicePractice.OrderLine(
            "L2", "DIFFERENT", 1,
            ImmutableInvoicePractice.Money.of(999, c)
        ));

        assertEquals(1, draft.lines().size());
        assertEquals(before,
            ImmutableInvoicePractice.createInvoice(draft, p));
        hasUnits(200, before.total());
    }

    @Test
    void invoiceAndDraftCollectionsCannotBeChanged() {
        var draft = sample();
        var invoice = ImmutableInvoicePractice.createInvoice(
            draft, policy()
        );

        assertThrows(UnsupportedOperationException.class,
            () -> draft.lines().clear());
        assertThrows(UnsupportedOperationException.class,
            () -> invoice.lines().clear());
    }

    @Test
    void permutingInputDoesNotChangeCanonicalInvoice() {
        var original = sample();
        List<ImmutableInvoicePractice.OrderLine> reversed =
            new ArrayList<>(original.lines());
        Collections.reverse(reversed);
        var shuffled = new ImmutableInvoicePractice.InvoiceDraft(
            original.invoiceId(), original.currency(), reversed
        );

        assertEquals(
            ImmutableInvoicePractice.createInvoice(original, policy()),
            ImmutableInvoicePractice.createInvoice(shuffled, policy())
        );
    }

    @Test
    void invalidDataAndCurrencyMixingAreRejected() {
        var c = vnd();
        var usd = new ImmutableInvoicePractice.CurrencyCode("USD");

        assertThrows(IllegalArgumentException.class,
            () -> new ImmutableInvoicePractice.Rate(10_001));
        assertThrows(IllegalArgumentException.class,
            () -> new ImmutableInvoicePractice.OrderLine(
                "L", "SKU", 0,
                ImmutableInvoicePractice.Money.of(1, c)
            ));
        assertThrows(IllegalArgumentException.class,
            () -> ImmutableInvoicePractice.Money.of(-1, c));
        assertThrows(IllegalArgumentException.class,
            () -> ImmutableInvoicePractice.Money.of(1, c).plus(
                ImmutableInvoicePractice.Money.of(1, usd)
            ));
        assertThrows(IllegalArgumentException.class,
            () -> new ImmutableInvoicePractice.InvoiceDraft(
                "MIXED", c,
                List.of(new ImmutableInvoicePractice.OrderLine(
                    "L", "SKU", 1,
                    ImmutableInvoicePractice.Money.of(1, usd)
                ))
            ));
    }

    @Test
    void duplicateLineIdsAreRejectedWithoutChangingInput() {
        var c = vnd();
        var sameId = new ArrayList<>(List.of(
            new ImmutableInvoicePractice.OrderLine(
                "A", "SKU1", 1,
                ImmutableInvoicePractice.Money.of(10, c)
            ),
            new ImmutableInvoicePractice.OrderLine(
                "A", "SKU2", 1,
                ImmutableInvoicePractice.Money.of(20, c)
            )
        ));
        var before = List.copyOf(sameId);

        assertThrows(IllegalArgumentException.class,
            () -> new ImmutableInvoicePractice.InvoiceDraft(
                "DUP", c, sameId
            ));
        assertEquals(before, sameId);
    }

    @Test
    void forgedInvoiceTotalsAreRejected() {
        var valid = ImmutableInvoicePractice.createInvoice(
            sample(), policy()
        );

        assertThrows(IllegalArgumentException.class,
            () -> new ImmutableInvoicePractice.Invoice(
                valid.invoiceId(),
                valid.currency(),
                valid.lines(),
                valid.subtotal(),
                valid.discount(),
                valid.net(),
                valid.tax(),
                ImmutableInvoicePractice.Money.of(1, vnd())
            ));
    }

    @Test
    void veryLargeAmountDoesNotOverflowLong() {
        var c = vnd();
        BigInteger huge = BigInteger.TEN.pow(35);
        var draft = new ImmutableInvoicePractice.InvoiceDraft(
            "HUGE", c,
            List.of(new ImmutableInvoicePractice.OrderLine(
                "H1", "BIG", Long.MAX_VALUE,
                new ImmutableInvoicePractice.Money(huge, c)
            ))
        );
        var zero = new ImmutableInvoicePractice.PricingPolicy(
            new ImmutableInvoicePractice.Rate(0),
            new ImmutableInvoicePractice.Rate(0)
        );

        var invoice =
            ImmutableInvoicePractice.createInvoice(draft, zero);
        assertEquals(
            huge.multiply(BigInteger.valueOf(Long.MAX_VALUE)),
            invoice.total().minorUnits()
        );
    }

    @Test
    void repeatablePureCalculationUsesValueEquality() {
        var draft = sample();
        var p = policy();

        var first = ImmutableInvoicePractice.createInvoice(draft, p);
        var second = ImmutableInvoicePractice.createInvoice(draft, p);

        assertEquals(first, second);
        // Không yêu cầu first == second: đó là reference identity.
    }
}
~~~

### 13.1. Kiểm thử nào bắt được bug nào?

| Test | Ví dụ bug sẽ bị phát hiện |
| --- | --- |
| `sampleInvoiceHasCorrectTotals` | Tính VAT trước discount, sai 10% hoặc sai phép cộng |
| `lineDiscountsReconcileWithInvoiceDiscount` | Tổng giảm các dòng khác tổng discount |
| `tieOnRemainderUsesLineId` | Làm tròn từng dòng, tie-break không ổn định |
| `halfUpRoundsExactlyOneHalfUp` | Dùng HALF_EVEN hoặc cắt phần thập phân không đúng |
| `freeGoodsRemainValidWithZeroSubtotal` | Chia cho 0 khi phân bổ |
| `valueSnapshotsIgnoreLaterSourceListChanges` | Không defensive-copy list vào draft |
| `invoiceAndDraftCollectionsCannotBeChanged` | Đưa `ArrayList` mutable ra ngoài |
| `permutingInputDoesNotChangeCanonicalInvoice` | Chọn phần dư theo thứ tự duyệt nguồn |
| `invalidDataAndCurrencyMixingAreRejected` | Trộn currency hoặc quantity không hợp lệ |
| `duplicateLineIdsAreRejectedWithoutChangingInput` | Cho ID trùng hoặc sửa source khi validate |
| `forgedInvoiceTotalsAreRejected` | Constructor cho phép hóa đơn không đối soát |
| `veryLargeAmountDoesNotOverflowLong` | Tính bằng `long` rồi overflow |
| `repeatablePureCalculationUsesValueEquality` | Thực thi phụ thuộc lần gọi hay trạng thái ẩn |

**Lưu ý:** Bộ test là **minh họa mã kiểm thử**, chưa thay một lần chạy thực tế hay QA chuyên môn. Theo phạm vi STEP 4, tài liệu này được viết và đọc lại; việc biên dịch, chạy JUnit, kiểm tra độ bao phủ và performance thuộc vòng kiểm thử được điều phối riêng.

## 14. Property-based testing: kiểm luật thay vì chỉ một hóa đơn

Một hóa đơn 387.500 VND có thể “đẹp” đến mức không làm lộ bug làm tròn. Property-based testing (PBT) tạo nhiều đầu vào với tiền không âm, số lượng dương, currency đồng nhất và rate hợp lệ để kiểm những luật **phải đúng cho mọi hóa đơn hợp lệ**.

### 14.1. Luật đối soát

Với mọi hóa đơn từ `createInvoice`, kiểm:

\[
\sum gross_i=S,\quad
\sum discount_i=D,\quad
\sum net_i=N,\quad
S-D=N,\quad N+T=P.
\]

Ngoài ra:

~~~text
each discount_i >= 0
each discount_i <= gross_i
each net_i >= 0
each money has invoice currency
lines sorted by unique lineId
0 <= discount rate <= 10000
0 <= tax rate <= 10000
~~~

Những bất biến này kiểm được ngay cả khi expected total khó tính bằng tay. Nhưng **không nên chỉ dựa vào invariant constructor của chính implementation** để tự chứng minh nó đúng: cần một **oracle độc lập** và test ví dụ cụ thể để phát hiện hai lỗi có thể “bù trừ” nhau.

### 14.2. Luật hoán vị

Vì output được **sắp theo `lineId`** và thuật toán phân bổ giải hòa theo `lineId`, nên với bất kỳ **hoán vị** nào của tập `OrderLine` có ID duy nhất:

~~~text
createInvoice(draft(lines), policy)
  ==
createInvoice(draft(permutation(lines)), policy)
~~~

trong phạm vi cùng invoice ID, currency, đơn giá và policy. Đây là một *metamorphic property*. Nếu sau này nghiệp vụ yêu cầu **giữ encounter order của giỏ hàng**, luật này phải được sửa; không nên ép một sản phẩm cần thứ tự nhập hàng thành canonical order chỉ để test dễ hơn.

### 14.3. Luật identity cho rate 0

Với rate discount bằng 0:

~~~text
D = 0
N = S
lineDiscount_i = 0
lineNet_i = gross_i
~~~

Với cả discount rate và tax rate bằng 0:

~~~text
P = S
~~~

Đây là test rất hiệu quả để phát hiện việc lỡ áp thuế hoặc phí ẩn.

### 14.4. Luật discount 100%

Với discount rate `10000 bps`:

~~~text
D = S
N = 0
T = 0 với thuế trên net
P = 0
lineDiscount_i = gross_i
lineNet_i = 0
~~~

Property này chỉ đúng trong **chính sách VAT trên net sau giảm** của bài. Nếu có phí giao hàng, mức thuế tối thiểu, hoặc quy tắc thuế khác, phải cập nhật hợp đồng.

### 14.5. Luật không tăng? Cần chỉ rõ biến được giữ cố định

Với subtotal cố định và các khoản không âm, **discount rate tăng** thì discount không giảm; net không tăng. Nhưng **total** có thể chịu rounding thuế theo net, nên phải kiểm quan hệ đúng dưới policy, thay vì giả định mức chênh sẽ đúng tỷ lệ số thực.

Nếu thay giá sản phẩm hoặc tỷ lệ thuế, không thể đơn giản khẳng định tổng vẫn giữ nguyên. Một property phải nêu **biến nào được thay và biến nào được giữ cố định**.

### 14.6. Sinh dữ liệu và thu nhỏ phản ví dụ

Một generator tốt sinh:

- 1–100 dòng, ID duy nhất, có thể được hoán vị.
- Số lượng 1, 2, 3, giá trị biên rất lớn.
- Đơn giá 0, 1, 2, 3 và các số có nhiều dư khi nhân rate.
- Discount/tax 0, 1, 3333, 5000, 9999, 10000 bps.
- Một currency cho mỗi invoice, hoặc input mixed để kiểm rejection riêng.

Khi test thất bại, framework PBT có thể **shrink** thành phản ví dụ như **ba dòng 1 đơn vị với discount 3333 bps**. Đây là lý do cần chọn những giá trị nhỏ “xấu” ngoài bộ dữ liệu báo giá thông thường.

## 15. Metamorphic testing và các giới hạn của tính kết hợp

Phép cộng `BigInteger` kết hợp và có phần tử đơn vị `ZERO`:

\[
(a+b)+c=a+(b+c),\qquad a+0=a.
\]

Nhờ đó, subtotal có thể được tính bằng `reduce` tuần tự hoặc song song trên **dữ liệu bất biến**, với cùng kết quả số nguyên:

~~~java
BigInteger subtotalUnits = lines.parallelStream()
    .map(line -> line.unitPrice().minorUnits()
        .multiply(BigInteger.valueOf(line.quantity())))
    .reduce(BigInteger.ZERO, BigInteger::add);
~~~

Trong snippet, `lines` là `List<OrderLine>` đã được validate cùng currency. `BigInteger::add` là phép cộng số nguyên chính xác; parallel reduction không có shared mutable accumulator.

### 15.1. Nhưng làm tròn không phân phối qua phép cộng

Phải tránh khẳng định:

\[
\operatorname{round}(a r)+\operatorname{round}(b r)
=\operatorname{round}((a+b)r)
\]

cho mọi \(a,b,r\). Phản ví dụ:

~~~text
3 dòng × 1 đơn vị, r = 3333 bps:

sum(round(1 × r)) = 0 + 0 + 0 = 0
round(sum(1+1+1) × r) = 1
~~~

Do đó **chiết khấu và VAT ở cấp hóa đơn** không thể được refactor tùy ý thành **chiết khấu/VAT theo dòng** chỉ vì các thao tác trung gian đều viết bằng `map`.

### 15.2. Pure function không bảo đảm mọi phép tái sắp xếp hợp lệ

Pure function giúp giảm tác dụng phụ khi hợp thành; tuy nhiên, **thứ tự các phép tính có ý nghĩa**: discount rồi tax khác tax rồi discount trong nhiều trường hợp. Các phép toán không giao hoán và rounding cũng không có luật phân phối tự do.

Khi refactor theo FP, phải chứng minh **luật đại số cho đúng kiểu số và đúng điểm làm tròn** thay vì chỉ chứng minh “không sửa dữ liệu đầu vào”.

## 16. Phân biệt rounding HALF_UP, HALF_EVEN và cắt phần lẻ

| Giá trị chưa làm tròn | Cắt phần lẻ xuống (không âm) | HALF_UP | HALF_EVEN |
| --- | ---: | ---: | ---: |
| 0,49 | 0 | 0 | 0 |
| 0,50 | 0 | 1 | 0 |
| 1,50 | 1 | 2 | 2 |
| 2,50 | 2 | 3 | 2 |
| 2,51 | 2 | 3 | 3 |

Case study **chọn HALF_UP**, không phải khẳng định HALF_UP là mặc định pháp lý cho mọi hóa đơn. Một hệ thống có thể cần:

- Rounding theo currency fraction digits.
- Rounding theo dòng hay theo hóa đơn.
- Quy tắc VAT, khấu trừ và miễn thuế khác nhau.
- Chênh lệch do nhiều thuế suất, coupon, phí giao hàng.
- Chính sách xử lý tổng âm hoặc điều chỉnh hoàn tiền.

**Bài thực hành quan trọng nhất:** chuyển các quyết định này thành **value object/policy có tên và version**, không để chúng ẩn trong vài lệnh `Math.round`.

### 16.1. Vì sao dùng `BigDecimal` cũng cần kỷ luật?

~~~java
var amount = new java.math.BigDecimal("1.00");
var rate = new java.math.BigDecimal("0.075");
var tax = amount.multiply(rate)
    .setScale(2, java.math.RoundingMode.HALF_UP);
~~~

`BigDecimal` biểu diễn giá trị thập phân chính xác từ **chuỗi** trong ví dụ. Nhưng cách làm tròn (`scale=2`), điểm làm tròn, kết quả khi trừ/nhân hoặc dùng `new BigDecimal(double)` vẫn cần chính sách rõ. Với mô hình chỉ dùng số nguyên bps và đơn vị nhỏ nhất, `BigInteger` giúp các phép đối soát trực tiếp hơn.

### 16.2. Có nên làm tròn từng dòng rồi cộng?

Có thể, **nếu hợp đồng yêu cầu như vậy**. Tuy nhiên, khi đổi từ rounding cấp invoice sang cấp line, cần:

1. Thay thuật toán và version chính sách.
2. Tính lại expected examples.
3. Thay invariant về phân bổ và VAT.
4. Xem lại cách xử lý refund/credit note.
5. Cập nhật API/schema và audit trail nếu hóa đơn đã phát hành.

Không được chỉ thay một hàm `round` rồi giả định mọi invoice cũ sẽ giữ nguyên.

## 17. Nhiều ưu đãi: thứ tự và cơ sở tính phải được mô hình hóa

Một hệ thống có thể có:

- Giảm giá theo từng SKU.
- Coupon 10% trên toàn hóa đơn.
- Giảm số tiền cố định.
- Miễn giảm cho một số nhóm khách hàng.
- Ưu đãi chỉ áp dụng khi đạt ngưỡng subtotal.

Những quy tắc này **không thể được áp dụng theo thứ tự tùy ý**.

### 17.1. Ví dụ hai coupon

Giả sử subtotal 1.000 đơn vị, hai quy tắc:

~~~text
Coupon A: giảm cố định 100 đơn vị
Coupon B: giảm 10% số tiền đủ điều kiện ở thời điểm áp dụng
~~~

Nếu A rồi B:

~~~text
1000 - 100 = 900
900 - 10% × 900 = 810
~~~

Nếu B rồi A:

~~~text
1000 - 10% × 1000 = 900
900 - 100 = 800
~~~

Tổng cuối **khác nhau 10 đơn vị**. Mỗi phép biến đổi riêng có thể thuần, nhưng **hợp thành theo thứ tự khác** tạo kết quả khác. Purity không làm các phép tính trở thành giao hoán.

### 17.2. Dùng policy có thứ tự rõ

Thay vì cài ngầm trong `if`:

~~~text
PricingPolicy(version="2026-1"):
  1. Áp item-specific discount
  2. Áp coupon theo tổng sau item discount
  3. Phân bổ khoản giảm cấp hóa đơn
  4. Xác định tax basis
  5. Tính các loại thuế
  6. Tính tổng thanh toán
~~~

Mỗi bước là **phép biến đổi trên giá trị**, có input, output và invariant. Một kiểu `sealed interface DiscountRule` có thể đại diện cho `FixedAmount`, `Percent`, `Threshold`, `CategoryLimited`; sau đó pipeline áp các rule theo **thứ tự được version hóa**.

### 17.3. Giảm giá cố định lớn hơn số tiền

Một coupon giảm 200.000 VND trên hóa đơn 100.000 VND cần quy tắc rõ:

1. Giảm tối đa về **0**, không tạo net âm.
2. Hoặc từ chối coupon vì không hợp lệ.
3. Hoặc tạo **số dư tín dụng/credit** trong một mô hình riêng.

Không nên để `Money.minus` âm rồi cố “chữa” bằng cách cho phép Money âm ở mọi nơi. Trong case study chỉ có rate 0–100% nên discount luôn không lớn hơn subtotal.

### 17.4. Hợp thành hàm nên giữ chính sách ở mức dữ liệu

~~~java
// Pseudocode:
// PriceState afterItemRules = itemRules.apply(initial);
// PriceState afterOrderCoupon = orderCoupon.apply(afterItemRules);
// Invoice result = finalizeInvoice(afterOrderCoupon, taxPolicy);
~~~

Khi input là immutable value và mỗi hàm trả **một state mới**, việc xem lại từng bước hoặc tái hiện lỗi trở nên dễ hơn cập nhật nhiều field `subtotal`, `discount`, `tax` trên một object dùng chung.

## 18. Không trộn tiền tệ và tỷ giá hối đoái

Trong mô hình `Money`, hai con số có giá trị bằng nhau nhưng currency khác nhau **không cùng đơn vị**:

~~~text
Money(1000, VND) != Money(1000, USD)
~~~

Lưu ý: `1000` với VND là **1.000 VND** trong ví dụ; `1000` đơn vị nhỏ nhất của USD là **10,00 USD** nếu dùng cent. Chỉ so hai số nguyên mà bỏ currency là một lỗi **đơn vị đo** giống cộng mét với kilogram.

### 18.1. Nếu phải chuyển đổi currency

Một hàm chuyển đổi đúng cần ít nhất:

~~~text
convert(
  sourceMoney,
  targetCurrency,
  exchangeRateSnapshot,
  conversionRoundingPolicy
) -> ConvertedMoney
~~~

`exchangeRateSnapshot` cần có thời điểm, nguồn, cặp tỷ giá và độ chính xác có thể truy vết. Hàm `convert` **có thể thuần** nếu tất cả phụ thuộc được truyền vào dưới dạng giá trị bất biến; việc **lấy tỷ giá hiện tại** từ ngân hàng/API là side effect của shell.

### 18.2. Phát hành hóa đơn phải chốt đơn vị tiền

Nếu một hóa đơn đã phát hành bằng VND, không nên đổi giá trị `Money` của nó sang USD tại chỗ rồi vẫn xem là cùng chứng từ. Có thể tạo một **bản hiển thị quy đổi** riêng, đi kèm tỷ giá/thời điểm, hoặc tạo nghiệp vụ kế toán phù hợp. Tiền gốc của hóa đơn vẫn phải có khả năng kiểm toán.

### 18.3. Fraction digits theo đồng tiền

Không tự giả định mọi currency đều dùng **hai chữ số lẻ**: USD thường dùng cent, VND trong ví dụ dùng đồng nguyên. Khi serialize cho API, lưu **mã currency, đơn vị/scale, minor units** hoặc một định dạng Money đã được chuẩn hóa theo hợp đồng. Tránh gửi một số `1234` không kèm cách giải thích là 1.234 VND hay 12,34 USD.

## 19. Thuế và rounding trong môi trường sản xuất

Case study dùng **một VAT rate cho toàn hóa đơn**, tính trên net sau discount. Hệ thống thật có thể phức tạp hơn:

| Tình huống | Cần bổ sung vào model |
| --- | --- |
| Thuế suất theo loại hàng | `TaxCategory`/rate theo từng dòng |
| Hàng miễn thuế | `TaxExemption` có lý do/quy tắc |
| Giá đã bao gồm thuế | Chính sách tách thuế từ giá gross |
| Nhiều thuế cùng áp dụng | Quy tắc thứ tự và tax-on-tax |
| Coupon chỉ giảm một số dòng | Eligibility/allocated discount theo dòng |
| Phí vận chuyển | `ShippingCharge` và tax basis riêng |
| Refund từng dòng | Phân bổ tax/discount theo dòng có thể đảo ngược |
| Làm tròn theo văn bản quy định | `RoundingPolicy` và version |
| Nhiều lãnh thổ | Jurisdiction, địa điểm bán, hiệu lực theo thời gian |

**Không lấy công thức bài tập làm chuẩn thuế pháp lý**. Trước khi triển khai thật phải căn cứ yêu cầu kế toán, pháp luật hiện hành và tích hợp phần mềm phát hành hóa đơn của thị trường áp dụng.

### 19.1. Điểm làm tròn là dữ liệu nghiệp vụ

Hai quy tắc:

~~~text
Rule A:
  round(sum(lineTaxUnrounded))

Rule B:
  sum(round(lineTaxUnrounded))
~~~

không luôn tương đương. Nếu có nhiều rate, tổng tax phải được tính theo **từng tax bucket hoặc dòng** tùy hợp đồng rồi mới phân bổ. Cần lưu **policy version** để tái hiện kết quả khi quy tắc thay đổi.

### 19.2. Đừng dùng phép chia và cộng dấu phẩy động vô kiểm soát

Giá trị `BigDecimal` có thể là lựa chọn tốt cho công thức thuế phức tạp, nhưng cần chỉ định:

~~~text
input scale
calculation precision
RoundingMode
rounding stage
currency minor unit
policy effective date/version
~~~

Một kiểu số chính xác **không tự mang theo luật thuế**; code phải mô hình hóa và kiểm thử luật ấy.

## 20. Chụp đơn hàng nhất quán trong môi trường đa luồng

`InvoiceDraft` có List bất biến **sau khi được tạo**, nhưng nguồn trước đó có thể là một object giỏ hàng mutable.

~~~text
Thread A: đọc quantity = 2
Thread B: cập nhật SKU và quantity
Thread A: đọc SKU mới

Kết quả chụp có thể là:
  SKU mới + quantity cũ
~~~

Một record mới được tạo từ tổ hợp này **bất biến**, nhưng không chắc biểu diễn **trạng thái nghiệp vụ tồn tại đồng thời**. Đây là khác biệt giữa:

- **Immutable result:** trạng thái đã tạo không đổi sau đó.
- **Consistent snapshot:** các trường được đọc từ một phiên bản/trạng thái hợp lệ theo hợp đồng.

### 20.1. Các cách chụp dữ liệu

| Nguồn | Cơ chế phù hợp |
| --- | --- |
| Giỏ hàng chỉ một thread sở hữu | Chuyển trực tiếp sang immutable draft |
| Mutable cart có nhiều writer | Lock chung cho mọi thao tác update/snapshot |
| Cấu hình/bảng giá thay đổi theo phiên bản | `AtomicReference<ImmutableSnapshot>` |
| ORM/database | Transaction isolation hoặc version check phù hợp |
| API phân tán | Phiên bản dữ liệu và hợp đồng consistency/end-to-end |

Không dùng `List.copyOf` như một “transaction” trên object graph mutable. Nó bảo vệ **cấu trúc list đã đọc**, nhưng không đồng bộ hóa các thay đổi trước/trong lúc sao chép.

### 20.2. Một mẫu boundary có đồng bộ hóa

~~~java
// Mẫu phương thức ở shell; không phải một phần của class runnable.
//
// synchronized InvoiceDraft snapshotDraft() {
//     List<OrderLine> lines = mutableCart.stream()
//         .map(x -> new OrderLine(
//             x.lineId, x.sku, x.quantity, x.unitPriceSnapshot))
//         .toList();
//     return new InvoiceDraft(invoiceId, currency, lines);
// }
//
// Mọi writer của mutableCart phải dùng đúng cùng lock.
~~~

Nếu một thành phần khác vẫn giữ reference tới mutable `CartLine` và sửa field **không lấy lock**, snapshot không còn được bảo đảm nhất quán. Thread-safety của giao thức phụ thuộc **tất cả** writer tuân thủ quyền sở hữu.

## 21. Phát hành, lưu và gửi hóa đơn: tách side effect khỏi phép tính

`createInvoice` **không tự làm** các việc:

- Tạo số hóa đơn từ sequence database.
- Lấy ngày phát hành từ `Clock`.
- Kiểm tra tồn kho live.
- Gửi email hoặc PDF.
- Ghi hóa đơn và các bút toán vào database.
- Yêu cầu cổng thanh toán thu tiền.

Những việc đó thuộc **imperative shell**, phải có chính sách lỗi và transaction riêng.

### 21.1. Mô hình luồng có thể kiểm thử

~~~text
1. Receive request
2. Authenticate/authorize
3. Validate input + capture catalog/cart snapshot
4. Determine invoice ID / policy version
5. createInvoice(draft, policy)           <-- pure
6. Persist invoice + related records     <-- effect
7. Commit transaction                    <-- effect
8. Publish audit/payment/email command   <-- effect
9. Return response                       <-- effect
~~~

Thứ tự thực tế có thể cần **transactional outbox** hoặc idempotency key để bước 8 không bị mất hoặc gửi lặp sau retry. Việc chọn cơ chế thuộc kiến trúc hệ thống; một hàm thuần không cung cấp tự động exactly-once delivery.

### 21.2. Đừng sinh ID/clock ngay trong pure core

~~~java
// Không nên nếu yêu cầu hàm thuần:
// String id = UUID.randomUUID().toString();
// Instant createdAt = Instant.now();
// return new Invoice(id, ...);
~~~

Hãy cho shell tạo `invoiceId` và `issuedAt` theo giao thức, rồi truyền vào **value snapshot** của yêu cầu. Đó là lý do case study nhận `InvoiceDraft.invoiceId` từ đầu, không tự gọi random hoặc đồng hồ.

### 21.3. Idempotency của phát hành hóa đơn

Giả sử client timeout sau khi server đã lưu hóa đơn; client retry cùng request. Nếu mỗi lần tạo ID mới và lưu mới, hệ thống có thể phát hành **hai hóa đơn** cho một giao dịch.

Cần hợp đồng:

~~~text
(tenant, idempotencyKey, requestFingerprint)
  -> một kết quả phát hành được ghi nhận ổn định
~~~

Phần này cần xử lý **transaction và uniqueness** trên storage, không thể giải quyết chỉ bằng `Invoice.equals()` hoặc `Map` in-memory. Functional core có lợi vì nó dễ **tính lại và kiểm tra giá trị**, nhưng shell phải bảo đảm hành động phát hành đúng theo giao thức.

### 21.4. Retry không được tính lại bằng giá live mà không kiểm policy

Nếu retry cùng request ID nhưng hệ thống đọc bảng giá **mới** ở lần thứ hai, kết quả tính có thể khác dù idempotency key giống nhau. Phải chốt **snapshot/policy gắn với giao dịch**, hoặc phát hiện conflict khi fingerprint khác. Đây là trường hợp rõ ràng mà input tường minh và immutable snapshot làm cho nghiệp vụ dễ kiểm toán hơn.

## 22. Hóa đơn điều chỉnh, hoàn tiền và quản lý phiên bản

Khi một hóa đơn đã được phát hành, việc thay đổi số tiền không nên chỉ là:

~~~java
// Không nên coi đây là cách sửa chứng từ:
// invoice.setTotal(newAmount);
~~~

Thay vào đó, domain có thể mô hình:

~~~text
IssuedInvoice(original immutable snapshot)
      |
      +--> CreditNote(refund/adjustment)
      |
      +--> CancellationEvent(reason)
      |
      +--> ReplacementInvoice(new snapshot, version)
~~~

**Vì sao?** Một hóa đơn đã dùng để thanh toán, hạch toán hay đối soát phải có khả năng xác định **bản gốc**. Sửa một object mutable đang được nhiều nơi tham chiếu có thể làm thay đổi lịch sử mà không có record sự kiện.

### 22.1. Một khoản refund không phải Money âm ngầm

Case study dùng `Money` **không âm** cho thu tiền. Khi hoàn tiền:

~~~text
CreditNote(
  originalInvoiceId,
  refundedAmount: Money(positive),
  reason,
  effectiveDate
)
~~~

hoặc một kiểu `LedgerEntry` có sign/debit/credit tường minh sẽ rõ hơn việc truyền `Money(-1000)` vào mọi hàm và hi vọng các phép trừ xử lý đúng.

### 22.2. Phân bổ discount có thể ảnh hưởng refund

Nếu khách hàng trả lại một dòng, hệ thống cần biết **discount đã áp cho dòng đó**. Đây là lý do `InvoiceLine` giữ `discount` và `net` thay vì chỉ lưu grand total.

Với rule phần dư lớn nhất, một dòng có thể được cộng thêm **1 đơn vị** vì tie-break; refund theo dòng phải dựa vào **số tiền đã phát hành cho chính dòng đó**, không tự tính discount lại trên tập dòng còn lại, nếu không có thể gây sai khác do làm tròn.

### 22.3. Giữ version của policy và mã luật

`PricingPolicy` trong demo chỉ có discount/tax rates. Một chứng từ thực có thể cần:

~~~text
policyId, policyVersion
catalogSnapshotId
roundingPolicyVersion
taxRuleVersion, jurisdiction
currencyScalePolicy
issuedAt
calculationAlgorithmVersion
~~~

Đây là **metadata nghiệp vụ có nghĩa**, không chỉ log kỹ thuật; nó giúp tái tính và giải thích con số nhiều năm sau khi phần mềm đã đổi thuật toán.

## 23. Biên API/JSON/ORM và lỗi ánh xạ

`record Invoice` là model Java, không phải tự động là một hợp đồng JSON hoặc schema database hoàn chỉnh.

### 23.1. Số tiền đi qua JSON

Nếu dùng `BigInteger` rất lớn, nhiều client JavaScript có thể mất chính xác khi đọc số JSON thành `Number` vượt **2^53 − 1**. Có thể cân nhắc serializing minor units thành **chuỗi thập phân** trong một DTO có schema rõ:

~~~json
{
  "currency": "VND",
  "minorUnits": "376650"
}
~~~

Đây là **mẫu hợp đồng gợi ý**, không phải kết quả tự động của mọi serializer Java. Một API cần document `minorUnits`, currency, scale và version, rồi kiểm round-trip serialize/deserialize.

### 23.2. Deserialize phải đi qua validation

Một JSON payload có thể gửi:

~~~json
{
  "invoiceId": "INV-001",
  "quantity": -3,
  "currency": "VND",
  "unitPriceMinorUnits": "12000"
}
~~~

`quantity=-3` không được phép thành một `OrderLine` hợp lệ. Adapter phải báo validation error theo API contract, không bỏ qua constructor hoặc sửa âm thầm thành 3.

### 23.3. ORM entity mutable không phải Invoice value

Một ORM có thể yêu cầu constructor rỗng, lazy proxies và mutation để dirty-checking. Không nên vì vậy biến toàn bộ domain invoice thành mutable. Có thể tách:

~~~text
PersistenceEntity (ORM mapping / I/O)
      |
      | toImmutableValue()
      v
Invoice (domain value)
      |
      | toPersistenceModel()
      v
PersistenceEntity / commands
~~~

Chọn transaction boundary rõ ràng để tránh một bản chụp nhiều trường lấy từ các phiên bản dữ liệu khác nhau.

### 23.4. Định dạng tiền để hiển thị

Không dùng `Money.toString()` của record làm format hóa đơn cho khách hàng; nó chỉ là representation mặc định để debug. Adapter trình bày cần định nghĩa:

- Currency, locale và quy tắc định dạng.
- Dấu phân cách và đơn vị hiển thị.
- Số lẻ theo currency.
- Xử lý lỗi hoặc số tiền rất lớn.
- Làm tròn khi **hiển thị**, nếu có, không được âm thầm đổi giá trị dữ liệu đã chốt.

Trong sản phẩm thực, số tiền nội bộ và chuỗi hiển thị nên tách biệt, giúp tránh tính toán lại bằng cách parse chuỗi định dạng.

## 24. Hiệu năng và bộ nhớ của mô hình bất biến

Một băn khoăn thường gặp: “Mỗi phép tính tạo object mới có quá tốn kém không?”

### 24.1. Chi phí có thật

- `BigInteger.add`/`multiply` tạo giá trị mới, có chi phí CPU và allocation.
- `List.copyOf` hoặc `stream().toList()` cần tạo cấu trúc kết quả thích hợp.
- `sorted` cần làm việc với nhiều dòng, thường có chi phí cỡ \(O(n\log n)\).
- Phân bổ largest remainder sort các dòng theo remainder: thêm chi phí cỡ \(O(n\log n)\).
- Kiểm invariant khi tạo `Invoice` duyệt lại các dòng: thêm chi phí tuyến tính.

Đổi lại, việc **không sửa input** giúp test dễ, replay được kết quả và giảm lỗi chia sẻ state giữa các request.

### 24.2. Khi nào tối ưu?

| Tín hiệu | Hành động |
| --- | --- |
| Ít dòng, số tiền vừa | Ưu tiên code rõ và invariant đúng |
| Rất nhiều dòng | Benchmark sort/allocation và giới hạn input |
| `BigInteger` cấp phát nhiều | Đo bằng profiler/JMH trước khi đổi sang `long` |
| Thuế/discount policy phức tạp | Tách các bước và đo từng phép |
| Các request tính lại cùng snapshot | Memoization với key/value bất biến, nếu tỷ lệ hit đủ cao |
| Ghi database/chờ API thống trị latency | Tối ưu I/O và batching, không chỉ pure core |

`Money` không được phép overflow âm thầm. Nếu chọn `long` để tối ưu, cần dùng `Math.addExact`/`Math.multiplyExact`, giới hạn nghiệp vụ và kiểm thử đầy đủ; **không đổi kiểu số chỉ vì một benchmark nhỏ nhanh hơn**.

### 24.3. Thực thi song song không chắc nhanh hơn

Subtotal là phép cộng `BigInteger` kết hợp, có thể tính song song về mặt toán học. Nhưng toàn bộ hóa đơn còn cần:

1. Sắp xếp theo `lineId`.
2. Tính tổng để biết discount toàn hóa đơn.
3. Phân bổ phần dư.
4. Tính các net dòng và tax.
5. Kiểm lại invariant.

Những bước phụ thuộc nhau và có overhead. Với hóa đơn vài chục dòng, `parallelStream()` thường không đáng để tăng độ phức tạp. **Không chia sẻ một mutable `ArrayList` accumulator** giữa các worker rồi coi đó là tối ưu functional.

### 24.4. Nguồn bất biến thuận tiện cho memoization

Một `InvoiceDraft` chứa `List<OrderLine>` với các value bất biến có thể dùng làm key theo giá trị, cùng `PricingPolicy` và các snapshot phụ thuộc nếu chúng thực sự đầy đủ. Nhưng:

- Hashing key có thể đắt với nhiều dòng.
- Cache phải có giới hạn kích thước/TTL/version.
- Không dùng một key thiếu policy version hoặc catalog version cho kết quả có thể thay đổi.
- Cache `Invoice` không được làm biến mất side effect **phát hành**, ghi audit hay thanh toán ở shell.

Memoization là lựa chọn hiệu năng, **không phải thay thế giao thức transaction hoặc idempotency**.

## 25. Những lỗi thiết kế hóa đơn thường gặp

| Sai lầm | Điều dễ xảy ra | Cách tiếp cận đúng |
| --- | --- | --- |
| Lưu tiền bằng `double` | Sai số nhị phân, rounding khó tái lập | Minor units + số nguyên hoặc `BigDecimal` với policy rõ |
| Cộng tiền không kiểm currency | Trộn USD và VND thành một số vô nghĩa | `Money` bắt buộc currency trùng |
| `record` chứa `ArrayList` từ caller | Source sửa làm invoice thay đổi | `List.copyOf` và phần tử immutable |
| Dùng `Long::sum` cho số tiền rất lớn | Overflow âm thầm | Kiểu số phù hợp, `addExact` hoặc `BigInteger` |
| Làm tròn từng dòng khi đặc tả làm tròn cấp invoice | Tổng dòng không khớp tổng hóa đơn | Xác định rounding stage, phân bổ phần dư |
| Phân bổ leftover theo thứ tự chạy thread | Invoice không tái lập được | Tie-break theo khóa nghiệp vụ ổn định |
| Phân bổ phần dư theo thứ tự input ngẫu nhiên | Hoán vị list làm đổi giá trị từng dòng | Sắp theo `lineId`/khóa tường minh |
| Chỉ tính grand total | Khó giải thích/hoàn tiền theo dòng | Lưu gross/discount/net từng dòng |
| Ghi đè `invoice.total` khi sửa giỏ | Làm mất dấu vết lịch sử | Tạo snapshot/điều chỉnh có version |
| Đọc catalog live trong `map` | Mỗi dòng có thể lấy phiên bản giá khác | Chụp catalog/đơn giá trước khi tính |
| Sinh UUID và clock trong `createInvoice` | Cùng input cho output khác | Sinh trong shell, truyền snapshot vào core |
| Gửi email trong `map` hoặc constructor | Retry lặp side effect, khó rollback | Tách I/O thành command/workflow |
| `invoice.lines().add(...)` được | Hóa đơn đã phát hành bị sửa | Output unmodifiable, value objects |
| Trả `null` cho Missing price | NPE hoặc số tiền 0 giả | Lỗi validation/`Result` có kiểu |
| Dùng `Math.round` mà không ghi policy | Người đọc không biết luật làm tròn | `RoundingPolicy`/rate/version rõ |
| Thuế luôn tính trên subtotal theo suy đoán | Sai khi policy yêu cầu net sau giảm | Ghi tax basis cụ thể |
| Xác định discount theo % bằng số thực | Khó khớp 1 đơn vị tiền | Bps + integer rounding |
| Hóa đơn cho phép duplicate line ID | Phân bổ/tie-break không xác định | Validation tính duy nhất |
| Test chỉ kiểm total | Không phát hiện giảm dòng sai nhưng tổng đúng | Kiểm từng dòng và invariant |
| Test `before = source` | Expected cũng thay đổi qua alias | Immutable value snapshot độc lập |
| Cache không chứa pricing policy | Giá/thời điểm thay đổi nhưng key cũ | Key đầy đủ dependency/version |
| Retry tạo invoice ID mới | Có thể phát hành/trừ tiền hai lần | Idempotency ở persistent boundary |
| Đổi thuật toán allocation không ghi version | Refund và audit lệch theo thời gian | Lưu policy/algorithm version |
| So equality của `Money` chỉ theo units | Hai currency khác nhau bị coi bằng | Value equality gồm currency |
| Format `record.toString()` cho khách hàng | Không có locale và schema ổn định | Formatting adapter theo currency |

### 25.1. Debug bằng một trace có giá trị, không bằng log side effect trong core

Khi invoice sai 1 đơn vị, cần phân biệt:

~~~text
gross của từng dòng
subtotal
discountRate và discount tổng sau rounding
quota/base/remainder của từng dòng
leftover và tie-break
net theo dòng và toàn hóa đơn
tax base, taxRate, tax sau rounding
total và phương trình đối soát
policy/algorithm version
~~~

Một cách làm mang phong cách FP là để core trả **giá trị trung gian có kiểu** hoặc một `PricingTrace` bất biến trong chế độ chẩn đoán. Shell mới quyết định ghi trace vào log. Không nên cài `System.out.println` khắp các hàm tính rồi dùng log để suy đoán thứ tự thực thi, đặc biệt khi xử lý song song.

### 25.2. Khi hai hệ thống cùng tính ra kết quả khác nhau

Hãy so theo thứ tự:

1. Currency/minor-unit scale.
2. Đơn giá và số lượng của từng dòng.
3. Eligibility/discount policy version.
4. Thứ tự áp discount và tax.
5. Điểm làm tròn, loại rounding.
6. Thuật toán phân bổ leftover.
7. Tie-breaker và thứ tự canonical.
8. Quy tắc miễn thuế, shipping, fees.
9. Data snapshot/revision và thuật toán đã deploy.

Chỉ so grand total không giúp xác định khác biệt xuất phát từ **input**, **policy**, **rounding** hay **việc đọc dữ liệu bị thay đổi**.

## 26. Bài tập thực hành có lời giải

Các bài sau tăng dần từ nhận diện invariant đến thiết kế một biến thể hóa đơn. Với câu hỏi về thuế/discount, dùng **quy tắc của case study**, không suy từ luật bên ngoài.

### Bài 1 — Biến giá thành Money

Một sản phẩm có giá 42.000 VND. Biểu diễn bằng value object của bài.

**Lời giải:**

~~~java
var vnd = new ImmutableInvoicePractice.CurrencyCode("VND");
var price = ImmutableInvoicePractice.Money.of(42_000, vnd);
~~~

Giá trị lưu là **42.000 đơn vị nhỏ nhất VND**, không phải số thực `42000.0` không có currency.

### Bài 2 — So giá trị, không so identity

Hai `Money` có `minorUnits=5000`, cùng currency VND nhưng là hai instance khác nhau. Có bằng nhau không?

**Lời giải:** Bằng nhau theo `record.equals`. Không dùng `==` để so ý nghĩa tiền vì `==` so identity của reference.

### Bài 3 — Trộn currency

`Money(VND,1000).plus(Money(USD,1000))` phải trả `Money(2000,...)` hay lỗi?

**Lời giải:** Ném `IllegalArgumentException` vì mismatch currency. Muốn chuyển đổi, cần **exchange rate snapshot và conversion policy**, không được tự cộng hai đơn vị.

### Bài 4 — Số lượng không hợp lệ

Vì sao `OrderLine("L1","JAVA",0,price)` bị từ chối?

**Lời giải:** Hợp đồng dòng mua yêu cầu `quantity > 0`. Dòng số lượng 0 có thể cần được loại ở lớp adapter hoặc biểu diễn như một nghiệp vụ khác; không nên để dòng số lượng 0 xen vào pipeline mà không có mục đích.

### Bài 5 — Tổng trước giảm

Hai dòng: 3 × 20.000 VND và 2 × 15.000 VND. Subtotal?

**Lời giải:**

~~~text
3 × 20.000 = 60.000
2 × 15.000 = 30.000
Subtotal   = 90.000 VND
~~~

### Bài 6 — Áp discount và tax

Subtotal = 100.000 VND; discount = 10%; VAT = 8% **trên net sau discount**. Tính grand total.

**Lời giải:** Discount = 10.000; net = 90.000; VAT = 7.200; total = **97.200 VND**.

### Bài 7 — Nửa đơn vị làm tròn

Amount = 1 đơn vị, rate = 5000 bps. Theo HALF_UP, kết quả?

**Lời giải:** \(1\times5000/10000=0,5\); HALF_UP cho **1 đơn vị**. Nếu dùng phép chia nguyên cắt phần lẻ sẽ sai.

### Bài 8 — Làm tròn dưới một nửa

Amount = 1 đơn vị, rate = 4999 bps.

**Lời giải:** 0,4999 → **0** đơn vị theo HALF_UP. Đây là cặp test biên với bài 7.

### Bài 9 — Tổng giảm và tổng giảm dòng không khớp

Ba dòng giá 1 đơn vị, rate 3333 bps. Tính discount ở **cấp hóa đơn** và so với làm tròn từng dòng.

**Lời giải:** Cấp hóa đơn discount **1**; từng dòng riêng lẻ **0+0+0=0**. Bắt buộc có quy tắc phân bổ 1 đơn vị thừa để giữ invariant.

### Bài 10 — Tie-break khi phân bổ

Ba dòng ID `B`, `C`, `A`, cùng gross 1 đơn vị. Discount tổng 1 đơn vị, tất cả remainders bằng nhau. Dòng nào nhận 1?

**Lời giải:** Dòng `A`, vì tie-break **`lineId` tăng dần**. Kết quả không phụ thuộc thứ tự `B,C,A` ở input.

### Bài 11 — Đối soát dòng

Một dòng gross 1000, discount 250, net 760. Có hợp lệ không?

**Lời giải:** Không. `1000 - 250 = 750`, không phải 760. Constructor `InvoiceLine` phải từ chối theo invariant `net = gross − discount`.

### Bài 12 — Đối soát tổng

Subtotal 5000, discount 1000, net 4000, VAT 320, total 4319. Hợp lệ không?

**Lời giải:** Không. `net+VAT=4320`, nên total 4319 sai. Constructor `Invoice` phải từ chối, dù các dòng đã đúng.

### Bài 13 — Bất biến khi caller sửa list

Một `ArrayList<OrderLine>` được truyền vào `InvoiceDraft`. Sau đó caller `clear()` list. Điều gì phải xảy ra?

**Lời giải:** `InvoiceDraft.lines()` vẫn giữ snapshot các dòng ban đầu nhờ `List.copyOf`, vì `OrderLine` chứa component bất biến. Hóa đơn đã tính cũng không đổi.

### Bài 14 — `record` chứa List có bất biến sâu tự động không?

~~~java
record PriceBook(List<MutablePrice> prices) {}
~~~

**Lời giải:** Không. Record giữ reference; List và `MutablePrice` có thể đổi. Cần chụp từng giá trị thành một immutable record rồi copy cấu trúc List, hoặc thiết kế ownership riêng.

### Bài 15 — Giá trị lớn hơn long

Đơn giá là \(10^{30}\) đơn vị và quantity là `Long.MAX_VALUE`. Có nên dùng `long` để nhân?

**Lời giải:** Không, kết quả vượt miền `long`. Dùng `BigInteger.valueOf(quantity).multiply(unitPriceMinorUnits)` và giới hạn bộ nhớ/giá trị nghiệp vụ nếu cần.

### Bài 16 — VAT với hàng miễn phí

Hai dòng có unit price 0; discount 25%, VAT 8%. Tổng?

**Lời giải:** Subtotal 0, discount 0, net 0, VAT 0, total 0. Thuật toán phân bổ **không được chia cho subtotal 0**.

### Bài 17 — Thứ tự coupon

Subtotal 1000; giảm cố định 100 rồi giảm 10% so với làm 10% trước rồi giảm 100.

**Lời giải:**

~~~text
Fixed then percent: (1000 - 100) × 0,9 = 810
Percent then fixed: (1000 × 0,9) - 100 = 800
~~~

Hợp thành hai rule thuần không đồng nghĩa chúng giao hoán.

### Bài 18 — Tax basis khác nhau

Subtotal 100, discount 10%, VAT 8%; so tính VAT trên subtotal và trên net.

**Lời giải:** Theo HALF_UP đơn vị nguyên:

~~~text
VAT trên subtotal: tax=8, total sau discount + tax = 98
VAT trên net:      tax=7, total=97
~~~

Trong case study chọn **VAT trên net**. Thay tax basis sẽ đổi hợp đồng.

### Bài 19 — Chọn cách kiểm property

Hãy nêu bốn property không phụ thuộc số tiền của một hóa đơn cụ thể.

**Lời giải:** `sum(gross)=subtotal`; `sum(discount)=discount`; `sum(net)=net`; `net+tax=total`. Có thể thêm currency đồng nhất, line discount nằm trong 0..gross, ID duy nhất và output sorted theo ID.

### Bài 20 — Hoán vị thứ tự giỏ

Đảo các dòng input nhưng giữ cùng line IDs, giá, quantity và policy. `createInvoice` có đổi kết quả trong bài không?

**Lời giải:** Không: output được sort theo `lineId`, tie-break allocation cũng theo `lineId` và phép tổng dùng `BigInteger` kết hợp. Nếu business yêu cầu preserve input order, đặc tả sẽ khác.

### Bài 21 — Hàm thuần có thể có ArrayList cục bộ không?

`allocateDiscount` dùng một List mutable để sort remainders. Có làm `createInvoice` không thuần không?

**Lời giải:** Không tự động. List và array đều **cục bộ**, không rò reference, không sửa input và kết quả không phụ thuộc lịch sử gọi. Quan trọng là **observable behavior**, không phải cấm mọi assignment.

### Bài 22 — Vì sao không gọi database trong `map`?

Một phiên bản khác tính `line.unitPrice = repository.currentPrice(sku)` ngay khi `map` từng dòng. Vấn đề gì?

**Lời giải:** Giá có thể thay đổi giữa các dòng, kết quả phụ thuộc trạng thái ngoài và thời gian. Cần shell chụp **catalog snapshot/price quote** trước, sau đó core tính trên giá trị nhất quán.

### Bài 23 — Retry và idempotency

Client gửi lại cùng yêu cầu vì timeout. Nếu server sinh invoice ID mới rồi lưu lần nữa, nguy cơ gì?

**Lời giải:** Hai hóa đơn/thanh toán có thể được tạo cho một yêu cầu. Cần idempotency key, uniqueness/transaction ở storage và cố định request/snapshot/policy theo giao dịch. Pure core không tự bảo đảm exactly-once.

### Bài 24 — Hoàn tiền theo dòng

Một dòng được phân thêm 1 đơn vị discount bởi largest remainder. Khi refund dòng đó, có nên tính lại discount toàn hóa đơn **sau khi xóa dòng**?

**Lời giải:** Không mặc nhiên. Refund phải theo **giá trị đã ghi trên hóa đơn được phát hành** và chính sách điều chỉnh, nếu không rounding mới có thể đổi số tiền hoàn. Cần kiểu nghiệp vụ `CreditNote` hoặc bản ghi điều chỉnh.

### Bài 25 — Serialize BigInteger

Một invoice có `minorUnits = 99999999999999999999999`. Vì sao không nên mặc định mọi JavaScript client đọc số JSON này chính xác?

**Lời giải:** JavaScript `Number` chỉ biểu diễn chính xác tất cả số nguyên tới `2^53-1`; số lớn hơn có thể mất chính xác. Dùng schema rõ, có thể serialize minor units dưới dạng **chuỗi thập phân** và validate ở client.

### Bài 26 — Tính thuế từng dòng

Tại sao `InvoiceLine` của case study không có `tax`?

**Lời giải:** Chính sách bài chỉ tính VAT ở **cấp hóa đơn trên net sau discount**. Để thêm thuế từng dòng, phải đặc tả **tax category, rate, rounding và phân bổ tax** riêng sao cho tổng dòng khớp invoice. Không tự tính per-line rồi giả định luôn tương đương với invoice-level.

### Bài 27 — Version hóa policy

Năm sau công ty đổi discount allocation từ largest remainder sang rounding theo dòng. Có thể tái tính các invoice cũ bằng policy mới mà xem kết quả là nguyên gốc không?

**Lời giải:** Không. Thuật toán mới có thể đổi phần giảm từng dòng hoặc tổng. Phải lưu **policy/algorithm version của invoice phát hành**, và khi cần điều chỉnh tạo nghiệp vụ có trace/version mới.

### Bài 28 — Kiểm thử constructor giả mạo

Vì sao cần thử tạo trực tiếp `Invoice` với `total=1` dù các trường còn lại hợp lệ?

**Lời giải:** Để chứng minh invariant được bảo vệ ngay tại **constructor**, không chỉ do `createInvoice` tình cờ xây đúng. Đây là cách ngăn một adapter hoặc test khác tạo dữ liệu domain không đối soát.

### Bài 29 — Biến thể yêu cầu

Hãy thiết kế một `ShippingCharge` 15.000 VND được cộng **sau khi tính discount** nhưng **trước khi tính VAT**, và giả sử shipping cũng chịu VAT.

**Gợi ý lời giải:**

~~~text
subtotalOfGoods = S
goodsDiscount   = D
goodsNet        = S - D
shipping        = 15.000
taxBasis        = goodsNet + shipping
VAT             = roundHalfUp(taxBasis × taxRate)
total           = taxBasis + VAT
~~~

Tạo `ShippingCharge` là một value object khác thay vì nhét nó thành `OrderLine` SKU giả. Cần cập nhật `Invoice` invariant và test tổng, nhất là nếu shipping có thuế suất riêng hoặc không được discount.

### Bài 30 — Biến thể kiến trúc

Một service cần xuất PDF hóa đơn và gửi email. Bước nào thuộc core, bước nào thuộc shell?

**Lời giải:** Core tạo `Invoice` immutable và các giá trị cần trình bày; shell lấy dữ liệu/policy hiện tại, phát hành ID, lưu transaction, render PDF, gửi email hoặc outbox, quản lý retry/idempotency. **Không thực hiện I/O trong `createInvoice`**. Bộ phận render có thể dùng pure formatting functions, nhưng đọc font/file, ghi PDF, email vẫn là effect.

## 27. Checklist hoàn thiện bài thực hành

Trước khi đưa mô hình vào một hệ thống thực, tự kiểm:

1. **Tất cả số tiền có currency và minor units rõ không?**
2. **Có tránh `double` cho quyết định số tiền không?**
3. **CurrencyCode đã được xác thực theo các đồng tiền được hỗ trợ chưa?**
4. **Số lượng, SKU, line ID và đơn giá có được validate ngay khi tạo không?**
5. **Có chặn mixed currency trong một invoice không?**
6. **Dữ liệu đầu vào có bị sửa trong `createInvoice` không?**
7. **`InvoiceDraft` và `Invoice` có defensive copy List không?**
8. **Từng phần tử List có immutable thật không, kể cả nested components?**
9. **Có xử lý zero-price/zero-subtotal mà không chia cho 0 không?**
10. **Có quy định rounding mode, rate basis, rounding stage không?**
11. **Discount có được tính cấp invoice hay theo dòng theo đúng policy không?**
12. **Nếu phân bổ discount, `sum(lineDiscount)` có đúng tổng D không?**
13. **Tie-break khi remainder bằng nhau có xác định và kiểm thử được không?**
14. **`lineNet = lineGross − lineDiscount` cho mọi dòng không?**
15. **`sum(lineGross) = subtotal` không?**
16. **`sum(lineNet) = net` không?**
17. **`subtotal − discount = net` không?**
18. **`net + tax = total` không?**
19. **Có kiểm VAT tính trên cơ sở nào và theo rate nào không?**
20. **Có test các số 0, 1, 2, 3 đơn vị và mốc nửa đơn vị không?**
21. **Có test BigInteger rất lớn, ngăn overflow `long` không?**
22. **Có test lỗi ID trùng, quantity=0, rate vượt giới hạn không?**
23. **Hoán vị dòng có giữ kết quả khi đặc tả yêu cầu canonical order không?**
24. **Có kiểm input source vẫn nguyên và output không cho sửa không?**
25. **Nguồn mutable có được chụp nhất quán nếu có nhiều writer không?**
26. **Tỷ giá/giá bán/policy version có được chụp trước khi tính không?**
27. **Core có đọc clock, database, random hoặc gửi I/O ngoài không?**
28. **Phát hành ID, persistence, payment và audit có nằm ở shell không?**
29. **Có idempotency/transaction và cơ chế retry khi phát hành không?**
30. **Có lưu policy version/algorithm version để audit và refund không?**
31. **Có schema JSON chính xác cho BigInteger và currency/scale không?**
32. **Có kiểm per-line refund từ giá đã phát hành thay vì tính lại tùy tiện không?**
33. **Có benchmark, giới hạn kích thước input và theo dõi tài nguyên không?**
34. **Có test ví dụ với expected độc lập implementation không?**
35. **Có property-based và metamorphic tests cho các luật đối soát không?**

## 28. Tổng kết: hóa đơn là một giá trị được chứng minh bằng các bất biến

Một hóa đơn không nên chỉ là object chứa những field có thể sửa tùy ý. Nó là **kết quả của một chuỗi quy tắc**, với **đơn vị tiền tệ**, **điểm làm tròn**, **cách phân bổ**, **thứ tự áp dụng chính sách** và **phương trình đối soát** có thể giải thích.

~~~text
           INPUT ĐƯỢC CHỤP NHẤT QUÁN
            +--------------------+
            | InvoiceDraft       |
            | Currency + Lines   |
            | PricingPolicy      |
            +--------------------+
                       |
                       v
              PURE FUNCTIONAL CORE
           +-------------------------+
           | Money / Rate            |
           | gross -> subtotal       |
           | discount -> allocation  |
           | net -> tax -> total     |
           | invariant verification  |
           +-------------------------+
                       |
                       v
              IMMUTABLE INVOICE
           +-------------------------+
           | sum(gross) = subtotal   |
           | sum(discount) = D       |
           | sum(net) = net          |
           | subtotal - D = net      |
           | net + tax = total       |
           +-------------------------+
                       |
                       v
                IMPERATIVE SHELL
           Persist / Audit / Payment
~~~

Khi thiết kế theo Functional Programming, ta **không cần xóa bỏ mọi biến mutable**: mảng và danh sách tích lũy cục bộ trong thuật toán phân bổ vẫn có thể sử dụng, miễn chúng **không sửa dữ liệu nguồn và không rò tham chiếu mutable**. Điều quan trọng là mỗi lần gọi `createInvoice(draft, policy)` với **cùng các giá trị đầu vào** tạo **cùng kết quả giá trị**, dễ test và dễ replay.

Đồng thời, tính thuần không tự giải quyết kế toán, pháp luật, concurrency hoặc giao dịch. Các tác dụng phụ như đọc giá, phát hành mã hóa đơn, lưu database, thanh toán, gửi PDF và email phải có **boundary và giao thức riêng**, với phiên bản dữ liệu và idempotency khi cần.

**Kết luận thực hành:** hãy mô hình hóa **tiền như một value object có currency**, mô hình hóa **quy tắc giảm giá/thuế như policy**, làm tròn tại **điểm được định nghĩa**, phân bổ để **mọi dòng đối soát đúng với tổng**, rồi đóng gói một **Invoice bất biến**. Đây là cách biến tư duy hàm thuần, bất biến và hợp thành thành mã nghiệp vụ đáng tin cậy, có thể kiểm thử, giải thích và phát triển lâu dài.
