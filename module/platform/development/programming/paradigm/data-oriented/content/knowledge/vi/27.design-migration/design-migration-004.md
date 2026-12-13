# Đưa phép xử lý về hàm thuần theo từng bước

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **hàm thuần** (*pure function*), **phần lõi thuần** (*functional core*), **lớp điều phối có tác động phụ** (*imperative shell*) và một hàm chỉ “có vẻ thuần” vì thiếu tham số ngầm.
2. Liệt kê các **tác động phụ** (*side effects*) của mã cũ: database, HTTP, file, log, thời gian, ngẫu nhiên, cache, shared mutable state, concurrency, exception và thứ tự gọi.
3. Chọn **một lát cắt nhỏ, ít rủi ro** để tách phép xử lý khỏi I/O, thay vì viết lại toàn bộ ứng dụng một lần.
4. Thiết kế **đầu vào và đầu ra typed, immutable**, với đơn vị, schema, precondition, lỗi và version được xác định tường minh.
5. Chuyển dần quy trình “đọc dữ liệu → ra quyết định → ghi tác động” sang **“thu thập snapshot → tính hàm thuần → kiểm tra/commit”** mà không làm sai hợp đồng giao dịch.
6. Biết cách truyền **clock, random seed, policy và cấu hình** qua ranh giới xử lý; tránh biến chúng thành dependency ẩn.
7. Duy trì tính đúng khi đổi cách bố trí dữ liệu, batch, SoA/ECS hoặc SIMD: **hàm thuần không tự bảo đảm locality hoặc hiệu năng**, nhưng giúp xác định phép biến đổi và test độc lập.
8. Dùng **golden tests, characterization tests, differential tests, feature flag, shadow mode và canary** để bảo vệ hành vi trong quá trình chuyển đổi.
9. Xác định giới hạn của hàm thuần: **atomicity, authorization, idempotency, duplicate messages, concurrency và quyền sở hữu dữ liệu** vẫn cần giải quyết tại ranh giới tác động phụ.
10. Xây một kế hoạch migration có checkpoint, tiêu chí thành công, quan trắc, rollback và phép đo trước/sau, kể cả khi mã cũ có nhiều hành vi ngoài ý muốn.

---

## 1. Vì sao phải chuyển dần thay vì “viết lại cho thuần”?

Một dịch vụ tính giá đơn hàng đã phát triển qua nhiều năm. Phương thức `checkout` hiện vừa đọc giỏ hàng, kiểm tra tồn kho, gọi dịch vụ khuyến mại, tính tiền, ghi database, gửi thông báo và ghi log:

```text
CheckoutService.checkout(orderId)
    |
    +--> load order + lines from database
    +--> read promotion / current time
    +--> calculate subtotal, discount, shipping
    +--> update order status and amount
    +--> reserve inventory
    +--> charge or create payment request
    +--> publish event / send email
    +--> write log / metrics
```

Muốn tăng tốc phép tính tiền, một lập trình viên có thể chuyển vòng xử lý từ các object `OrderLine` sang mảng `long[]`. Nhưng **trước khi tối ưu layout**, có những câu hỏi khó hơn:

- Nếu promotion thay đổi giữa hai lời gọi, kết quả nào là hợp lệ?
- Nếu phép cộng tiền bị overflow sau khi inventory đã được trừ, điều gì xảy ra?
- Nếu gửi event trước khi DB commit và transaction rollback, người nhận sẽ thấy gì?
- Nếu retry cùng một request, có được thanh toán hai lần không?
- Nếu một phép tính dùng `System.currentTimeMillis()`, tại sao test lúc được lúc không?
- Nếu migration đổi quy tắc làm tròn, có được gọi là “refactor” không?

**Mục tiêu của bài không phải biến mọi dòng thành hàm thuần ngay lập tức.** Mục tiêu là tạo các ranh giới rõ, tách dần phần **ra quyết định dựa trên dữ liệu** khỏi phần **tương tác với thế giới bên ngoài**, rồi giữ nguyên hành vi quan sát được.

Bài học thuộc chương **Chuyển đổi thiết kế** của module **DATA_ORIENTED_PROGRAMMING**. Tư duy module nhấn mạnh: hợp đồng dữ liệu rõ, ít mutable state, xử lý tách representation; đồng thời cân nhắc memory layout, locality, ECS, batch và SIMD khi có dữ liệu đo. Trong quá trình migration, tính thuần giúp **thử nghiệm và chứng minh tính đúng**; locality và hiệu năng vẫn phải **được đo**, không được suy từ nhãn “functional”.

## 2. Định nghĩa chính xác: thế nào là một hàm thuần?

Một hàm được gọi là *thuần* khi, với cùng đầu vào theo cùng hợp đồng:

1. **Kết quả phụ thuộc chỉ vào đầu vào** (referential transparency/determinism theo semantics đã chọn).
2. **Không thay đổi trạng thái quan sát được ở bên ngoài**: không ghi DB, file, network, global mutable state, input mutable hay gửi thông báo.
3. Không có tác động bên ngoài cần được tái tạo để hiểu kết quả.

Ví dụ:

```java
static long grossAmount(long unitCents, int quantity) {
    if (unitCents < 0 || quantity <= 0) {
        throw new IllegalArgumentException("Input không hợp lệ");
    }
    return Math.multiplyExact(unitCents, quantity);
}
```

Với `unitCents=12_500` và `quantity=2`, hàm luôn trả `25_000` trong cùng miền số. Hàm không hỏi database, không đọc clock và không sửa input.

**Exception có phải side effect không?** Có nhiều cách phân loại trong lý thuyết. Trong bài này, một hàm có thể được xem là **lõi xác định và không làm thay đổi thế giới** dù nó ném một exception được quy định rõ theo input. Tuy nhiên, tính “total”/“pure” theo nghĩa nghiêm ngặt còn có thể yêu cầu mô tả lỗi như giá trị `Result` thay vì exception. Khi thiết kế contract, phải nói rõ chính sách lỗi; không lấy từ “thuần” để che exception không kiểm soát.

### 2.1. Hàm tưởng thuần nhưng có dependency ngầm

```java
// Phản ví dụ: phụ thuộc clock.
static boolean expired(Instant expiresAt) {
    return Instant.now().isAfter(expiresAt);
}
```

Gọi cùng `expiresAt` ở hai thời điểm khác nhau có thể trả khác nhau. Tách clock thành input:

```java
static boolean expired(
    Instant expiresAt,
    Instant observedAt
) {
    return observedAt.isAfter(expiresAt);
}
```

Hàm thứ hai chỉ dùng hai giá trị đầu vào. Việc lấy `observedAt` vẫn là tác động ở **shell**:

```java
Instant observedAt = clock.instant();
boolean isExpired = expired(expiresAt, observedAt);
```

### 2.2. Side effect không chỉ là ghi dữ liệu

```java
static int normalize(String raw) {
    auditLogger.info("raw={}", raw);
    return Integer.parseInt(raw);
}
```

Hàm phụ thuộc logger, thực hiện I/O/quan sát bên ngoài, có thể làm lộ dữ liệu. Ghi log là một effect ngay cả khi logic trả về xác định.

Một số effect khác dễ bỏ sót:

- Sinh UUID/ngẫu nhiên từ nguồn không đưa vào input.
- Đọc environment variable/config động.
- Đọc mutable singleton/cache.
- Cập nhật metrics counters.
- Gọi callback hoặc publish event.
- Điều khiển luồng async/thread/scheduler.
- Sửa collection được truyền vào.
- Truy cập giá trị từ request context/thread-local.
- Giữ reference tới mutable array rồi sửa sau khi trả.

### 2.3. Hàm thuần không đồng nghĩa hàm ngắn, nhanh hoặc thread-safe trong mọi bối cảnh

Một hàm tính quá phức tạp vẫn có thể thuần. Một hàm tạo bản sao mảng rất lớn có thể thuần nhưng chậm và tốn bộ nhớ. Một “hàm xử lý dữ liệu” có thể không thread-safe nếu nhận mutable array do thread khác đồng thời sửa.

**Điều kiện quan trọng:** đầu vào phải là **snapshot ổn định**, hoặc hợp đồng ownership phải bảo đảm không bị thay đổi trong lúc tính toán.

## 3. Functional core — imperative shell

Một ranh giới hữu ích:

```mermaid
flowchart LR
    A["HTTP / queue / scheduler"] --> B["Imperative shell<br/>authenticate, read, snapshot"]
    B --> C["Typed immutable input"]
    C --> D["Functional core<br/>validate + transform + decide"]
    D --> E["Typed result / commands"]
    E --> F["Imperative shell<br/>transaction, I/O, publish"]
    F --> G["DB / external systems"]
```

**Core** nhận dữ liệu, thực hiện chuyển đổi và trả quyết định. **Shell** thu thập input, kiểm soát quyền, giao dịch, thời gian, idempotency và commit.

### 3.1. Ví dụ các lớp trách nhiệm

| Công việc | Thường thuộc | Lý do |
|---|---|---|
| Tính `unitPrice × quantity` với kiểm tra overflow | Core | Phép toán trên giá trị |
| Áp chính sách giảm giá đã truyền vào | Core | Quy tắc xác định |
| Sắp xếp một bản sao dữ liệu | Core nếu không đổi input | Biến đổi xác định |
| Chuẩn hóa typed DTO theo schema cố định | Core hoặc boundary decoder | Không cần I/O nếu input đã có |
| Lấy giỏ hàng từ database | Shell/adapter | I/O và transaction |
| Đọc thời điểm hiện tại | Shell | Clock bên ngoài |
| Gọi service promotion | Shell | Network/timeout/retry |
| Ghi đơn hàng, giữ inventory | Shell/transaction | Thay đổi trạng thái bền vững |
| Gửi email hoặc event | Shell/outbox | Tác động bên ngoài |
| Tạo `Command` mô tả việc cần làm | Core | Dữ liệu kết quả, chưa thực thi |
| Kiểm tra permission với claims đã xác minh | Core có thể quyết định | Nhưng xác thực claims/nguồn quyền thuộc boundary |
| Phát metric | Shell/observability layer | Tác động quan sát được |

### 3.2. “Core trả command” vẫn chưa thực hiện command

Một hàm có thể trả:

```text
Decision:
  newOrderTotalCents = 29350
  status = READY_TO_PAY
  eventsToPublish = [OrderPriced(orderId,...)]
```

Đó mới là **mô tả ý định**, chưa có ghi DB/event. Shell quyết định cách commit/dispatch với bảo đảm consistency phù hợp.

Không gọi một lời gọi network “thuần” chỉ vì nó được bọc trong interface tên `Command`. Side effect xảy ra tại nơi command được thực thi.

### 3.3. Các ranh giới có thể lồng nhau

Không phải toàn ứng dụng chỉ có một core lớn và một shell mỏng duy nhất. Một service có thể có nhiều chu trình:

```text
Shell → core validate → Shell load snapshot
      → core calculate → Shell commit
      → core format event → Shell publish
```

Điều quan trọng là **mỗi effect rõ nguồn, thứ tự và hợp đồng**, không ép mọi quy tắc vào một lớp khổng lồ tên `PureCore`.

## 4. Kiểm kê side effects trước khi chạm vào code

Bước đầu trong migration là vẽ lại *effect map* của một use case. Đọc đường đi thực của request, không suy chỉ từ tên hàm.

### 4.1. Bảng kiểm kê mẫu

| Vị trí | Input/Output hoặc effect | Có thể làm gì ngoài ý muốn? | Chiến lược |
|---|---|---|---|
| `orderRepository.load` | DB read | Dữ liệu thay đổi, timeout | Load snapshot ở shell |
| `promotionClient.get` | HTTP read | Retry, thay policy, partial failure | Chụp policy/version ở shell |
| `Instant.now` | Clock read | Test nondeterministic | Truyền `observedAt` |
| `Random.nextInt` | Random read | Kết quả không lặp | Seed/giá trị pre-generated |
| `mutableCart.add` | Input mutation | Caller nhìn thấy thay đổi | Tạo giá trị output mới |
| `Math.round`/ép kiểu | Logic/rounding | Kết quả khác qua refactor | Đặc tả fixed-point/rounding |
| `inventory.reserve` | DB/remote write | Partial commit | Transaction/saga/compensation |
| `payment.charge` | External write | Charge trùng do retry | Idempotency và state machine |
| `eventBus.publish` | External write | Event gửi trước commit | Outbox và retry |
| `logger.info` | Observability write | Chi phí I/O, rò dữ liệu | Shell và structured logging |
| `cache.put` | Shared mutation | Stale/hidden dependency | Ownership/version/cache policy |

### 4.2. Một hiệu ứng có thể ẩn trong helper

```java
Money total = pricingHelper.calculate(order);
```

Tên `calculate` không chứng minh helper thuần. Nó có thể:

- Gọi database để lấy tỷ giá.
- Kiểm tra feature flag từ singleton.
- Lấy ngày hiện tại để xác định campaign.
- Gọi audit logger.
- Cập nhật `order.total` ngay trên object đầu vào.

Trước khi tách, cần biết helper có **đọc gì**, **ghi gì**, **có thể ném lỗi gì**, **gọi theo thứ tự nào**.

### 4.3. Ghi thêm thứ tự của effects

Hai phiên bản sau không nhất thiết tương đương:

```text
A: validate → reserve inventory → charge → commit DB → publish
B: validate → commit DB → publish → charge → reserve inventory
```

Khi một bước thất bại, state còn lại khác nhau. **Migration giữ hành vi** không thể tùy tiện đổi thứ tự effect rồi xem là refactor thuần túy. Nếu muốn cải thiện quy trình giao dịch, đó là thay đổi thiết kế có riêng invariant, migration plan và kiểm thử lỗi.

## 5. Chọn lát cắt nhỏ để giảm rủi ro

Không bắt đầu bằng “di chuyển toàn bộ `CheckoutService`”. Chọn một phép xử lý có:

- Đầu vào tương đối rõ.
- Đầu ra có thể xác minh độc lập.
- Ít phụ thuộc temporal coupling (phải gọi hàm theo thứ tự bí mật).
- Không cần commit giữa chừng.
- Giá trị nghiệp vụ dễ kiểm thử với golden examples.
- Có khả năng được gọi qua interface cũ trong giai đoạn chuyển tiếp.

Ví dụ phù hợp đầu tiên: **tính subtotal từ các dòng có đơn giá và số lượng đã được chốt**.

### 5.1. Lộ trình có thể chia làm nhiều PR nhỏ


```text
PR 0: đo và characterization tests cho legacy behavior
PR 1: inventory các effects, khoanh vùng phép tính subtotal
PR 2: trích xuất một hàm pure subtotal(lines)
PR 3: tạo typed immutable PricingInput/PricingQuote
PR 4: chuyển discount/rounding sang core, với golden tests
PR 5: chụp clock/policy/price version tại boundary
PR 6: shell gọi pure core và giữ commit path cũ
PR 7: shadow compare trên cùng snapshot, không chạy side effect đôi
PR 8: canary/flag chuyển output, theo dõi mismatch/SLO
PR 9: dọn dead code sau khi đã ổn định/rollback đủ điều kiện
```

Thứ tự cụ thể phụ thuộc hệ thống. Không nhất thiết mỗi PR có đúng một bước; nhưng **mỗi PR nên đủ nhỏ để review và rollback**.

### 5.2. Đặt tiêu chí “không đổi hành vi” tường minh

Ví dụ:

- Cùng order snapshot và policy version phải trả cùng tổng cent.
- Không thay đổi validation, rounding, currency và overflow semantics ngoài phạm vi được phê duyệt.
- Không thêm/bớt tác động bên ngoài (charge, reserve, notification) trong cùng use case.
- Khi failure, state và idempotency behavior được giữ theo hợp đồng.
- Không tăng p99 của transaction vượt ngân sách.
- Có thể tắt đường mới bằng feature flag mà không cần migrate ngược dữ liệu bất khả thi.

**Không được coi behavior cũ là “đúng” chỉ vì nó đang chạy.** Characterization test ghi nhận behavior để phát hiện thay đổi; khi gặp behavior cũ là bug hoặc thiếu bảo mật, cần xác định thay đổi chủ đích và golden mới, không sao chép bug vô hạn.

## 6. Tầng đầu tiên cần bảo vệ: characterization và golden tests

### 6.1. Characterization test là gì?

Nó ghi lại hệ thống hiện tại trả gì cho input đại diện:

```text
Input:
  lines = [2 × 12500, 3 × 2000]
  discount = 1500 basis points
  shipping = 3000 cents

Observed legacy output:
  subtotal = 31000
  discount = 4650
  total = 29350
```

Lưu cả:

- Thời điểm/version/currency.
- Thứ tự xử lý các dòng khi có nghĩa.
- Input invalid/missing/duplicate.
- Exception/error code.
- Các calls ra ngoài theo thứ tự nếu là hợp đồng cần giữ.
- Số lần một effect được thực hiện khi retry.

### 6.2. Golden expected phải độc lập

Với bài toán trên, tính tay:

\[
subtotal=2(12500)+3(2000)=31000.
\]

\[
discount=\left\lfloor\frac{31000\times1500}{10000}\right\rfloor=4650.
\]

\[
total=31000-4650+3000=29350\text{ cents}.
\]

Giá trị `29350` phải được ghi như expected độc lập trong test, không được sinh từ chính `newCalculator.calculate(input)` rồi dùng để kiểm chứng nó.

### 6.3. Test chống common-mode failure

Nếu legacy và new cùng gọi helper `calculateDiscount` có lỗi làm tròn, chúng có thể cho ra cùng giá trị sai. Bộ kiểm thử cần thêm:

- Golden examples tính tay.
- Property tests về miền kết quả.
- Boundary cases cho phép chia/làm tròn.
- Independent reference implementation khi cần.
- Review hợp đồng số học và currency.

### 6.4. Một số khác biệt có thể là intentional fix

Giả sử legacy dùng double nên tính tiền lệch 1 cent ở một trường hợp. Nếu mục tiêu migration cho phép sửa rounding policy:

1. Ghi behavior cũ và xác định lỗi.
2. Phê duyệt behavior mới qua domain owner.
3. Version hóa contract/rollout khi consumer bị ảnh hưởng.
4. Viết expected mới độc lập.
5. Phân loại mismatch có chủ đích khác với regression.

**Không dùng shadow comparison để buộc tái tạo mọi bug không được phép tồn tại.** Nhưng cũng không thay behavior âm thầm rồi gọi là refactor an toàn.

## 7. Chụp snapshot input: điều kiện để hàm thuần thật sự lặp lại được

Một hàm nhận `List<OrderLine>` có thể tính đúng trong một lần, nhưng nếu thread khác sửa list trong lúc chạy, đầu vào không ổn định.

### 7.1. Tránh nhận live mutable entity

Phản ví dụ:

```java
static long subtotal(List<MutableOrderLine> lines) {
    long sum = 0L;
    for (MutableOrderLine line : lines) {
        sum += line.getPrice() * line.getQuantity();
    }
    return sum;
}
```

Các vấn đề:

- `line.getPrice()` có thể thay đổi giữa hai lần đọc.
- `sum` và `*` wrap overflow.
- Nếu caller dùng một collection live, loop có thể thấy trạng thái nửa update.
- Giá được đọc ở những version khác nhau.

Một phép biến đổi có bề ngoài không gọi I/O vẫn **không có đầu vào xác định** nếu nhận alias mutable.

### 7.2. Chuyển thành input bất biến

```java
record Line(String sku, long unitCents, int quantity) {}

record PricingSnapshot(
    long revision,
    List<Line> lines,
    int discountBasisPoints,
    long shippingCents
) {
    public PricingSnapshot {
        lines = List.copyOf(lines);
    }
}
```

Đây là phác thảo; ví dụ đầy đủ phía sau sẽ thêm validation. `List.copyOf` bảo vệ membership của list, còn `Line` chỉ chứa immutable `String` và primitive. Nếu record chứa `byte[]` hoặc mutable object, cần defensive copy/ownership riêng; `record` không tự khiến mọi field deep immutable.

### 7.3. Snapshot phải nhất quán ở nguồn

Copy một list không giải quyết vấn đề nếu bạn lấy:

```text
order lines tại DB revision 14
promotion tại policy revision 16
currency rate tại revision 12
shipping tại revision 18
```

trong khi nghiệp vụ yêu cầu cùng một thời điểm/snapshot nhất quán.

Shell phải xác định quy tắc:

- Read transaction snapshot isolation khi dùng DB hỗ trợ.
- Version/ETag và optimistic concurrency.
- Chụp một `effectiveAt` và các policy đã áp dụng.
- Retry đọc khi revision thay đổi.
- Quy tắc cho dữ liệu bên ngoài không có transaction chung.

**Một DTO bất biến không tự chứng minh các dữ liệu trong DTO thuộc cùng một phiên bản nghiệp vụ hợp lệ.**

## 8. Dữ liệu, schema và đơn vị là một phần của hợp đồng

Trước khi tách phép tính, phải định nghĩa:

- `unitCents`: tiền theo **cent** của một currency xác định; không nhầm VND với cents của USD.
- `quantity`: số nguyên dương.
- `discountBasisPoints`: từ 0 đến 10.000, trong đó 10.000 = 100%.
- `shippingCents`: không âm, cùng currency.
- `subtotal`: tổng từng `unitPrice × quantity`, báo overflow.
- Discount: **làm tròn xuống trên subtotal toàn đơn** (không làm tròn riêng từng dòng).
- `total`: `subtotal − discount + shipping`, có kiểm tra overflow.
- Chính sách giỏ hàng rỗng, duplicate SKU, giá âm và số lượng quá lớn.
- Thời điểm snapshot, version và các constraint về khả năng tính lại.

### 8.1. Hai quy tắc discount khác nhau

Nếu có hai dòng, mỗi dòng giá 1 cent, giảm 50%:

- **Làm tròn discount cho từng dòng:** floor(0,5)+floor(0,5)=0 cent.
- **Làm tròn discount trên subtotal:** floor(2×0,5)=1 cent.

Hai kết quả khác nhau dù dùng cùng tỷ lệ. Migration không được chuyển từ cách này sang cách kia mà không xác định contract.

### 8.2. Đừng đổi từ integer cents sang double chỉ để viết code ngắn hơn

```java
// Dễ sinh sai số số thực và rounding không rõ:
double discount = subtotal * (rate / 100.0);
```

Một core tốt nên xác định miền số, scale và rounding, ví dụ `BigInteger`/`BigDecimal` hoặc `long` với phép kiểm tra exact. `BigInteger` là kiểu bất biến; nó không phải I/O và có thể sử dụng trong pure calculation.

### 8.3. Dữ liệu không hợp lệ phải đi qua boundary rõ

Không cho core âm thầm sửa input:

```java
// Phản ví dụ: che lỗi upstream bằng clamping ngầm.
long normalizedPrice = Math.max(0, rawPrice);
```

Nếu giá âm là input sai, cần **trả lỗi rõ**; nếu hệ thống có business rule cho refund/credit, mô hình kiểu dữ liệu và phép tính cần mô tả nó, không phủ nhận bằng clamp.

## 9. Bước tách đầu tiên: subtotal thuần, shell giữ nguyên

Một cách migration nhỏ có thể là:

**Trước** (minh họa mã cũ, không đầy đủ để biên dịch độc lập):

```java
void priceOrder(String orderId) {
    MutableOrder order = repository.load(orderId);
    long sum = 0L;

    for (MutableLine line : order.getLines()) {
        sum += line.getUnitCents() * line.getQuantity();
    }

    order.setSubtotalCents(sum);
    repository.save(order);
}
```

**Sau — bước nhỏ:**

```java
static long subtotal(List<Line> lines) {
    long result = 0L;
    for (Line line : lines) {
        long itemTotal = Math.multiplyExact(
            line.unitCents(), line.quantity()
        );
        result = Math.addExact(result, itemTotal);
    }
    return result;
}
```

Shell vẫn làm `repository.load(...)` và `repository.save(...)`, nhưng phép tính đã được đặt trong hàm trả giá trị, dễ test bằng input do test tạo.

**Cảnh báo về behavior preservation:** bản mới dùng `Math.multiplyExact`/`addExact` còn bản cũ wrap overflow. Nếu legacy contract thực sự cho phép wrap, đây **không chỉ là extraction**. Cần quyết định rõ có chấp nhận sửa overflow không, thêm golden tests và trình bày là thay đổi hợp đồng. Tốt nhất:

1. Ban đầu tạo phép tính thuần **tương đương với hành vi hợp lệ** đang yêu cầu.
2. Phân định riêng các trường hợp legacy bug/undefined behavior.
3. Thay đổi numeric policy bằng một bước có kiểm thử/phê duyệt cụ thể.
4. Không trộn thay đổi số học với thay đổi lưu trữ/transaction nếu khó xác định nguyên nhân khác biệt.

### 9.1. Đầu vào nên là giá trị, không phải repository object

Không cho hàm thuần nhận `OrderEntity` còn gắn lazy-loading ORM:

```java
static long subtotal(OrderEntity entity) {
    // getLines() có thể phát SQL, tùy ORM/session.
    return entity.getLines().stream()
        .mapToLong(x -> x.getUnitCents() * x.getQty())
        .sum();
}
```

Phép xử lý có thể **truy cập DB ẩn** qua lazy collection; không thật sự kiểm soát được chi phí hay snapshot. Hãy materialize giá và số lượng cần thiết tại boundary thành DTO bất biến trước khi gọi hàm thuần.

### 9.2. Thứ tự tách

Một chuỗi an toàn:

```mermaid
flowchart TD
    A["Legacy method có I/O và tính toán"] --> B["Characterization/golden tests"]
    B --> C["Trích xuất một hàm toán học"]
    C --> D["Input typed và validation"]
    D --> E["Lấy clock/policy/rate ở shell"]
    E --> F["Functional core: quote(input)"]
    F --> G["Shell commit dùng version/idempotency"]
    G --> H["Shadow diff / feature flag"]
    H --> I["Canary, đo correctness và performance"]
```

Đừng chuyển tất cả các bước cùng một PR nếu review không còn biết mismatch do ở đâu.

## 10. Ví dụ Java 17 hoàn chỉnh: hợp đồng giá bất biến

Chúng ta thiết kế một ví dụ tự chứa tên `PurePricingMigrationDemo.java` để minh họa:

- **Functional core**: `calculate(PricingInput)`.
- **Imperative shell**: `PricingService`.
- **Port**: `PricingGateway` với load/read, kiểm tra version và lưu receipt.
- **Adapter in-memory**: `MemoryGateway` phục vụ demo và kiểm thử, **không phải database hay payment service thật**.
- **Golden tests**: kết quả tiền đã tính bằng tay.
- **Thử idempotent retry** và optimistic-concurrency conflict.

Các khối Java ở mục 10–13 được **ghép theo thứ tự vào cùng một file**, chỉ có một `public class` mở ở mục này và đóng ở mục 13.

### 10.1. Import và kiểu dữ liệu đầu vào

```java
import java.math.BigInteger;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public final class PurePricingMigrationDemo {
    private PurePricingMigrationDemo() {}

    private static String nonBlank(
        String value, String field
    ) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                field + " không được rỗng"
            );
        }
        return value;
    }

    public record Line(
        String sku,
        long unitCents,
        int quantity
    ) {
        public Line {
            nonBlank(sku, "sku");
            if (unitCents < 0 || quantity <= 0) {
                throw new IllegalArgumentException(
                    "Price phải không âm, quantity > 0"
                );
            }
        }
    }

    public record PricingInput(
        List<Line> lines,
        int discountBasisPoints,
        long shippingCents,
        String currency
    ) {
        public PricingInput {
            lines = List.copyOf(
                Objects.requireNonNull(lines, "lines")
            );

            if (lines.isEmpty()) {
                throw new IllegalArgumentException(
                    "Giỏ hàng không được rỗng"
                );
            }
            if (discountBasisPoints < 0
                    || discountBasisPoints > 10_000) {
                throw new IllegalArgumentException(
                    "Discount phải ở [0,10000] bps"
                );
            }
            if (shippingCents < 0) {
                throw new IllegalArgumentException(
                    "Shipping không được âm"
                );
            }

            // Giới hạn USD trong demo để không lẫn
            // cent với đơn vị nhỏ nhất của currency khác.
            if (!"USD".equals(currency)) {
                throw new IllegalArgumentException(
                    "Demo chỉ hỗ trợ USD"
                );
            }
        }
    }

    public record Quote(
        String currency,
        long subtotalCents,
        long discountCents,
        long shippingCents,
        long totalCents
    ) {}
```

**Chủ đích của hợp đồng:**

- `PricingInput.lines` không cho phép null list, null element hay empty basket.
- Cùng SKU được phép có nhiều dòng (không dedupe âm thầm); nếu nghiệp vụ yêu cầu unique SKU phải thêm rule riêng.
- `Line` chỉ có `String` và primitive, nên `List.copyOf` đủ để giữ các giá trị dòng bất biến theo cách dùng trong demo.
- Bps là số **basis points**, 10.000 bps = 100%; không phải phần trăm 10.000%.
- Currency chỉ là **USD** trong ví dụ; production cần mô hình currency/scale và conversion riêng.
- Lỗi dữ liệu được báo ở construction, trước khi shell commit.
- `Quote` là **giá trị đầu ra**, không có phương thức ghi DB hoặc gửi notification.

### 10.2. Đơn vị và overflow phải nằm trong đặc tả

```text
unitCents:          12500 USD cents
quantity:              2 units
line subtotal:      25000 USD cents
discount:           1500 basis points (=15%)
shipping:            3000 USD cents
```

Không được ghi `amount=12500` rồi để mọi caller tự suy currency và scale. Nếu dùng `BigDecimal`, cần quy tắc scale/rounding tương đương. Nếu dùng `long`, cần exact overflow policy.

## 11. Functional core: một đầu vào, một kết quả, không effect

### 11.1. Tính discount an toàn với BigInteger

Việc làm:

```java
long discount = subtotal * basisPoints / 10_000;
```

có nguy cơ **overflow ở phép nhân trung gian**, ngay cả khi discount cuối vẫn nằm trong miền `long`. `Math.multiplyExact` bảo vệ overflow nhưng có thể từ chối một kết quả cuối vốn biểu diễn được.

Trong ví dụ, dùng `BigInteger` ở phép nhân/chiết khấu, rồi chuyển kết quả về `long` bằng `longValueExact()`:

```java
    private static long discountFloor(
        long subtotalCents,
        int basisPoints
    ) {
        BigInteger numerator =
            BigInteger.valueOf(subtotalCents)
                .multiply(BigInteger.valueOf(basisPoints));

        // Subtotal và bps đều không âm, divide
        // tính đúng floor(numerator / 10000).
        return numerator
            .divide(BigInteger.valueOf(10_000))
            .longValueExact();
    }
```

`BigInteger` cấp phát object, nên lựa chọn này không mặc nhiên tối ưu CPU. Nó được dùng để **diễn đạt numeric semantics đúng**, dễ kiểm tra trước khi thử chiến lược nhanh hơn mà phải giữ cùng kết quả.

### 11.2. Phép xử lý thuần

```java
    public static Quote calculate(PricingInput input) {
        Objects.requireNonNull(input, "input");

        long subtotal = 0L;

        for (Line line : input.lines()) {
            long lineSubtotal = Math.multiplyExact(
                line.unitCents(),
                line.quantity()
            );

            subtotal = Math.addExact(
                subtotal, lineSubtotal
            );
        }

        long discount = discountFloor(
            subtotal,
            input.discountBasisPoints()
        );

        long afterDiscount = Math.subtractExact(
            subtotal, discount
        );

        long total = Math.addExact(
            afterDiscount,
            input.shippingCents()
        );

        return new Quote(
            input.currency(),
            subtotal,
            discount,
            input.shippingCents(),
            total
        );
    }
```

**Hàm này không:**

- Gọi `Instant.now` hoặc `Random`.
- Truy cập database/HTTP/client.
- Ghi `input.lines()` hay một global cache.
- Gửi log, event hoặc email.
- Biết order ID, transaction, request ID hay thread pool.
- Đòi caller khởi tạo một ORM session.

Cùng `PricingInput` và cùng semantics Java `long/BigInteger` → cùng `Quote` hoặc cùng lỗi được định nghĩa. Nếu không có phép tính hợp lệ vì overflow, không có state ngoài nào bị sửa.

### 11.3. Phân tích phạm vi tính đúng

Giá `Line.unitCents` và `quantity` đã được **chốt tại snapshot boundary**. Nếu production cho phép giá thay đổi từng phút, không được truyền `sku` rồi để core gọi catalog ngầm; shell phải lấy giá và version với quy tắc nhất quán.

Nếu discount phụ thuộc thời điểm, core có thể nhận **`effectiveAt`** và `PromotionPolicy` bất biến. Nhưng việc lấy “thời điểm hiện tại” vẫn phải xảy ra ở shell.

### 11.4. Cộng tiền có thứ tự hay không?

Trong demo, `subtotal` dùng `long` exact. Về số nguyên toán học, phép cộng kết hợp; nếu mọi giá trị không âm và tổng cuối không overflow, các thứ tự cộng hợp lệ đều cho cùng tổng. Tuy nhiên:

- Nếu phép cộng hoặc nhân trung gian overflow, phải bảo toàn chính sách lỗi.
- Với số âm/refund, thứ tự cộng có thể làm **một nhánh overflow trung gian** dù tổng cuối nằm trong miền; muốn hỗ trợ cần đặc tả lại và có thể dùng `BigInteger` cho toàn aggregation.
- Với `double`, đảo thứ tự có thể đổi kết quả vì không có tính kết hợp bitwise.
- Với các effect per-line, đổi thứ tự có thể đổi thứ tự log/charge/notification.

**Không gộp/sắp xếp dòng chỉ vì muốn SIMD** khi hợp đồng có order, rounding hay lỗi theo dòng.

## 12. Shell: thu thập snapshot, tính, rồi commit có điều kiện

Core tính Quote nhưng chưa ghi gì. Shell phải quản lý:

- Lookup snapshot đã chốt và revision.
- Idempotency key cho cùng một tác vụ.
- Đồng hồ cho timestamp/audit.
- Commit atomically theo revision nếu hạ tầng hỗ trợ.
- Handling retry/conflict và chính sách lỗi.
- Các tác động tiếp theo như publish, payment, inventory, ngoài phạm vi demo.

### 12.1. Snapshot, Receipt và Gateway port

```java
    public record Snapshot(
        long revision,
        PricingInput input
    ) {
        public Snapshot {
            if (revision < 0) {
                throw new IllegalArgumentException(
                    "Revision không được âm"
                );
            }
            Objects.requireNonNull(input, "input");
        }
    }

    public record Receipt(
        String orderId,
        String requestKey,
        long sourceRevision,
        Quote quote,
        Instant recordedAt
    ) {
        public Receipt {
            nonBlank(orderId, "orderId");
            nonBlank(requestKey, "requestKey");
            Objects.requireNonNull(quote, "quote");
            Objects.requireNonNull(recordedAt, "recordedAt");
        }
    }

    public interface PricingGateway {
        Snapshot load(String orderId);

        Optional<Receipt> findCommitted(
            String orderId,
            String requestKey
        );

        Receipt commitIfRevision(Receipt candidate);
    }
```

**Lưu ý:** `PricingGateway` là **interface mô tả effect**. Dù tên `load`/`findCommitted` nghe như query thuần, kết quả có thể phụ thuộc DB state; chúng chỉ được gọi từ shell.

### 12.2. Service điều phối không giấu I/O trong Calculator

```java
    public static final class PricingService {
        private final PricingGateway gateway;
        private final Clock clock;

        public PricingService(
            PricingGateway gateway,
            Clock clock
        ) {
            this.gateway = Objects.requireNonNull(gateway);
            this.clock = Objects.requireNonNull(clock);
        }

        public Receipt price(
            String orderId,
            String requestKey
        ) {
            nonBlank(orderId, "orderId");
            nonBlank(requestKey, "requestKey");

            // Early retry path: nếu đã commit, trả lại
            // kết quả cũ, không đọc tính lại từ giá mới.
            Optional<Receipt> existing =
                gateway.findCommitted(orderId, requestKey);

            if (existing.isPresent()) {
                return existing.get();
            }

            Snapshot snapshot = gateway.load(orderId);

            Quote quote = calculate(snapshot.input());

            // Clock ở shell, không ở functional core.
            Receipt candidate = new Receipt(
                orderId,
                requestKey,
                snapshot.revision(),
                quote,
                clock.instant()
            );

            // Adapter phải recheck idempotency và
            // source revision atomically khi commit.
            return gateway.commitIfRevision(candidate);
        }
    }
```

**Một race cần hiểu:** giữa `findCommitted` và `commitIfRevision`, một request khác có thể commit. Do đó early check chỉ là tối ưu; **gateway/DB bắt buộc kiểm tra idempotency và revision trong bước commit nguyên tử**. Không dùng “đã check trước đó” làm bảo đảm exactly-once.

### 12.3. Adapter in-memory cho bài học

```java
    public static final class MemoryGateway
        implements PricingGateway {

        private record RequestId(
            String orderId,
            String requestKey
        ) {}

        private final Map<String, Snapshot> snapshots =
            new HashMap<>();

        private final Map<RequestId, Receipt> committed =
            new HashMap<>();

        public synchronized void putSnapshot(
            String orderId,
            Snapshot snapshot
        ) {
            nonBlank(orderId, "orderId");
            snapshots.put(
                orderId,
                Objects.requireNonNull(snapshot)
            );
        }

        @Override
        public synchronized Snapshot load(String orderId) {
            Snapshot snapshot = snapshots.get(orderId);
            if (snapshot == null) {
                throw new IllegalArgumentException(
                    "Order không tồn tại"
                );
            }
            return snapshot;
        }

        @Override
        public synchronized Optional<Receipt> findCommitted(
            String orderId,
            String requestKey
        ) {
            return Optional.ofNullable(
                committed.get(new RequestId(
                    orderId, requestKey
                ))
            );
        }

        @Override
        public synchronized Receipt commitIfRevision(
            Receipt candidate
        ) {
            RequestId key = new RequestId(
                candidate.orderId(),
                candidate.requestKey()
            );

            // Kiểm tra idempotency LẠI trong vùng lock.
            Receipt existing = committed.get(key);
            if (existing != null) {
                return existing;
            }

            Snapshot current = snapshots.get(
                candidate.orderId()
            );

            if (current == null
                    || current.revision()
                        != candidate.sourceRevision()) {
                throw new ConcurrentModificationException(
                    "Snapshot đổi trước commit"
                );
            }

            committed.put(key, candidate);
            return candidate;
        }

        public synchronized int committedCount() {
            return committed.size();
        }
    }
```

**Giới hạn quan trọng của demo:**

- `MemoryGateway` chỉ lưu vào `HashMap` trong RAM; restart là mất dữ liệu. Nó không có DB transaction, crash recovery, unique constraints bền vững hoặc charge thật.
- `putSnapshot` chỉ phục vụ test sự đổi revision; không phải cơ chế cập nhật order production.
- Một `requestKey` được hiểu là **cùng một yêu cầu nghiệp vụ**. Adapter trả receipt đầu tiên cho mọi retry cùng `(orderId,requestKey)`; production nên lưu/kiểm tra **request fingerprint** và từ chối việc tái sử dụng key cho payload khác theo policy.
- Một `Receipt` được lưu **không tự đồng nghĩa payment đã được charge exactly once**. External payment API cần idempotency key, transaction/outbox/saga tùy kiến trúc.
- `Clock` không bảo đảm thứ tự timestamp toàn hệ thống; thời điểm ghi bền vững/commit ordering có thể cần timestamp/version do database cấp.
- Exception `ConcurrentModificationException` thể hiện optimistic conflict; production cần retry với limit, cancellation và idempotency policy rõ, không retry vô hạn.

### 12.4. Vì sao cần snapshot revision?

Nếu input được đọc ở revision 7, nhưng order thay đổi thành revision 8 trước lúc commit, một Quote tính từ dữ liệu cũ có thể không được phép ghi vào trạng thái mới.

```text
T1: load order revision 7
T2: update line quantity, commit revision 8
T1: calculate quote for revision 7
T1: commit IF revision=7
    -> conflict, phải xử lý theo policy
```

Không có check này, hàm thuần vẫn **đúng với input cũ** nhưng hệ thống có thể ghi kết quả sai lên data mới. Điều đó minh họa: **purity bảo vệ phần tính toán, không tự bảo vệ transaction boundary**.

## 13. Golden tests và chạy ví dụ Java 17

Đoạn cuối của `PurePricingMigrationDemo.java` dùng một bộ expected **viết độc lập** với `calculate`.

### 13.1. Hàm kiểm tra và input mẫu

```java
    private static void require(
        boolean condition,
        String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void equal(
        Object expected,
        Object actual,
        String message
    ) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(
                message
                + "\nExpected: " + expected
                + "\nActual: " + actual
            );
        }
    }

    private static void expectThrows(
        Class<? extends RuntimeException> expected,
        Runnable task
    ) {
        try {
            task.run();
        } catch (RuntimeException actual) {
            if (expected.isInstance(actual)) {
                return;
            }
            throw new AssertionError(
                "Sai lỗi: " + actual, actual
            );
        }
        throw new AssertionError(
            "Thiếu lỗi " + expected.getSimpleName()
        );
    }

    private static PricingInput sampleInput() {
        return new PricingInput(
            List.of(
                new Line("BOOK", 12_500L, 2),
                new Line("PEN",   2_000L, 3)
            ),
            1_500,
            3_000L,
            "USD"
        );
    }
```

### 13.2. Kiểm tra core, làm tròn và lỗi số học

```java
    private static void testPureCore() {
        PricingInput input = sampleInput();

        Quote golden = new Quote(
            "USD",
            31_000L, // 2*12500 + 3*2000
            4_650L,  // floor(31000*1500/10000)
            3_000L,
            29_350L
        );

        equal(golden, calculate(input),
            "Golden quote khác expected");
        equal(calculate(input), calculate(input),
            "Cùng input phải cùng Quote");

        // Thử defensive copy ở constructor.
        List<Line> mutable = new ArrayList<>(
            input.lines()
        );
        PricingInput immutable = new PricingInput(
            mutable, 1_500, 3_000, "USD"
        );
        mutable.clear();
        equal(golden, calculate(immutable),
            "Caller thay list sau construction");

        // 2 dòng mỗi dòng 1 cent, discount 50%.
        // Làm tròn ở CẤP ĐƠN: floor(2*0.5)=1.
        PricingInput rounding = new PricingInput(
            List.of(
                new Line("A", 1, 1),
                new Line("B", 1, 1)
            ),
            5_000, 0, "USD"
        );
        equal(
            new Quote("USD", 2, 1, 0, 1),
            calculate(rounding),
            "Discount làm tròn sai cấp"
        );

        expectThrows(
            IllegalArgumentException.class,
            () -> new Line("X", -1, 2)
        );
        expectThrows(
            IllegalArgumentException.class,
            () -> new Line("X", 10, 0)
        );
        expectThrows(
            IllegalArgumentException.class,
            () -> new PricingInput(
                List.of(), 0, 0, "USD"
            )
        );
        expectThrows(
            IllegalArgumentException.class,
            () -> new PricingInput(
                input.lines(), 10_001, 0, "USD"
            )
        );

        // Lỗi ở phép nhân long phải được bắt.
        PricingInput overflow = new PricingInput(
            List.of(
                new Line("BIG", Long.MAX_VALUE, 2)
            ),
            0, 0, "USD"
        );
        expectThrows(
            ArithmeticException.class,
            () -> calculate(overflow)
        );
    }
```

Một bộ golden tốt còn kiểm tra discount 0, 100%, shipping không âm, boundary `Long.MAX_VALUE`, trùng SKU và thứ tự dòng. Việc hai lần gọi `calculate(input)` bằng nhau chỉ là smoke property; expected `golden` tính độc lập mới phát hiện được lỗi chung.

### 13.3. Kiểm tra shell và retry

```java
    private static void testShell() {
        MemoryGateway gateway = new MemoryGateway();
        gateway.putSnapshot(
            "order-7",
            new Snapshot(7, sampleInput())
        );

        Clock fixedClock = Clock.fixed(
            Instant.parse("2026-01-01T00:00:00Z"),
            ZoneOffset.UTC
        );
        PricingService service =
            new PricingService(gateway, fixedClock);

        Receipt first = service.price(
            "order-7", "req-01"
        );
        Receipt retry = service.price(
            "order-7", "req-01"
        );

        // Cùng requestKey chỉ có một receipt trong
        // gateway demo và cùng timestamp lúc commit.
        equal(first, retry, "Retry khác receipt đầu");
        require(gateway.committedCount() == 1,
            "Retry bị commit hai lần");

        equal(7L, first.sourceRevision(),
            "Revision của receipt sai");
        equal(29_350L, first.quote().totalCents(),
            "Tổng receipt sai");

        // Emulate dữ liệu thay đổi (revision mới).
        gateway.putSnapshot(
            "order-7",
            new Snapshot(8, sampleInput())
        );

        // Retry key cũ phải trả lại receipt cũ,
        // không tự tính lại theo revision mới.
        equal(first, service.price(
            "order-7", "req-01"
        ), "Idempotency không ổn định");

        Receipt second = service.price(
            "order-7", "req-02"
        );
        equal(8L, second.sourceRevision(),
            "Request mới cần version mới");
        require(gateway.committedCount() == 2,
            "Phải có đúng hai receipt theo requestKey");

        // Candidate tính từ revision 7 nhưng source
        // hiện đã ở revision 8 => optimistic conflict.
        Receipt stale = new Receipt(
            "order-7",
            "req-stale",
            7,
            calculate(sampleInput()),
            fixedClock.instant()
        );

        expectThrows(
            ConcurrentModificationException.class,
            () -> gateway.commitIfRevision(stale)
        );
        require(gateway.committedCount() == 2,
            "Conflict đã ghi receipt ngoài ý muốn");
    }

    public static void main(String[] args) {
        testPureCore();
        testShell();
        System.out.println(
            "Pure core and shell contract: PASS"
        );
    }
}
```

Ghép các đoạn **10.1, 11.1, 11.2, 12.1, 12.2, 12.3, 13.1, 13.2, 13.3** theo thứ tự vào file `PurePricingMigrationDemo.java` rồi chạy trên JDK 17+:

```bash
javac --release 17 PurePricingMigrationDemo.java
java PurePricingMigrationDemo
```

Kết quả **dự kiến**:

```text
Pure core and shell contract: PASS
```

Đây là ví dụ học tập và lời gọi minh họa; bài này **không khẳng định đã biên dịch/chạy JDK trên môi trường người học**.

### 13.4. Những gì test đang chứng minh

- `calculate` chỉ phụ thuộc dữ liệu đầu vào và làm tròn theo cấp toàn đơn.
- Với input mẫu, subtotal/discount/shipping/total khớp expected độc lập.
- Một input list bị sửa sau construction không làm thay `PricingInput`.
- Input không hợp lệ bị từ chối.
- Overflow trong phép tính không tạo receipt vì xảy ra trước commit.
- Cùng request key trong `MemoryGateway` không tạo thêm receipt.
- Một candidate stale revision bị từ chối mà không ghi record.

### 13.5. Những gì test **chưa** chứng minh

- Không chứng minh giao dịch DB production atomic hoặc bền vững qua crash.
- Không chứng minh thanh toán external service exactly-once.
- Không chứng minh hai API gọi HTTP giống nhau trong lỗi timeout.
- Không kiểm tra chạy đồng thời hai service instances chia sẻ database.
- Không kiểm tra schema evolution hay multi-currency production.
- Không kiểm tra thời gian CPU, heap hoặc GC của thuật toán trên dữ liệu lớn.
- Không chứng minh permission/tenant isolation hay chống gian lận.
- Không chạy full JUnit/property-based/concurrency test suite.

**Purity cho phép test một phần dễ hơn, nhưng không thay phép kiểm thử hệ thống và hạ tầng.**

## 14. Tách theo chiều “thời gian”, “quy tắc” và “tác động”

Cách phổ biến để đưa xử lý về hàm thuần là chuyển những dependency ngầm thành **giá trị input**.

### 14.1. Thời gian

**Trước:**

```java
boolean isEligible(Promotion p) {
    return Instant.now().isBefore(p.endsAt());
}
```

**Sau:**

```java
boolean isEligible(
    Promotion p, Instant evaluatedAt
) {
    return evaluatedAt.isBefore(p.endsAt());
}
```

Shell dùng `Clock` do dependency injection cung cấp, chụp một `evaluatedAt` cho request/batch. Trong test, cố định timestamp. Nếu legacy gọi clock **nhiều lần**, chụp một thời điểm có thể đổi behavior quanh midnight hoặc promotion boundary; phải xác định contract và thực hiện migration có kiểm thử.

### 14.2. Ngẫu nhiên

**Trước:**

```java
int bucket(int buckets) {
    return new java.util.Random()
        .nextInt(buckets);
}
```

**Sau (quyết định từ giá trị đã chốt):**

```java
int bucketFromTicket(
    int ticket, int buckets
) {
    if (buckets <= 0 || ticket < 0) {
        throw new IllegalArgumentException();
    }
    return ticket % buckets;
}
```

Shell chịu trách nhiệm tạo `ticket` theo chính sách ngẫu nhiên phù hợp. **Không dùng `ticket % buckets` cho lựa chọn yêu cầu phân phối uniform hoặc chống dự đoán nếu nguồn ticket/miền số không bảo đảm**. Khi cần cryptographic randomness, hãy dùng generator bảo mật ở boundary, sau đó truyền giá trị đã tạo vào pure decision; idempotent retry có thể cần giữ kết quả bốc thăm lần đầu.

### 14.3. Chính sách cấu hình

**Trước:**

```java
int discountBps() {
    return GlobalConfig.getCurrentDiscountBps();
}
```

**Sau:**

```java
Quote quote = calculate(
    new PricingInput(
        pricedLines,
        policy.discountBasisPoints(),
        shippingCents,
        "USD"
    )
);
```

Policy/version được lấy ở shell, có thể được log dưới dạng metadata không nhạy cảm. Không để core đọc feature flag trực tiếp; nếu muốn thử hai thuật toán, shell chọn version hoặc truyền policy tường minh.

### 14.4. External lookup

**Trước:**

```java
long totalForSku(String sku) {
    return catalogClient.priceFor(sku) * 2;
}
```

**Sau (lõi chỉ dùng số):**

```java
long totalForPrice(
    long unitCents, int quantity
) {
    return Math.multiplyExact(
        unitCents, quantity
    );
}
```

Shell lấy giá và currency theo snapshot, xử lý network timeout/retry, rồi chuyển typed price vào core. Đừng gắn cache HTTP hay JDBC vào helper tính toán chỉ để “tránh phải viết nhiều tham số”.

## 15. Dùng kiểu kết quả để biểu diễn lỗi nghiệp vụ

Exception từ `Math.addExact` có thể phù hợp trong core nhỏ, nhưng với lỗi nghiệp vụ dự kiến (coupon hết hạn, số lượng không hợp lệ, không đủ điểm), việc trả **giá trị lỗi typed** giúp định nghĩa output đầy đủ hơn.

### 15.1. Mô hình Result minh họa

```java
sealed interface Decision<T>
    permits Accepted, Rejected {}

record Accepted<T>(T value)
    implements Decision<T> {}

record Rejected<T>(
    String code,
    String safeMessage
) implements Decision<T> {}
```

Ví dụ pure decision có thể trả:

```text
Accepted(Quote{totalCents=29350})
Rejected("PROMOTION_EXPIRED", "Khuyến mại hết hạn")
Rejected("INVALID_QUANTITY", "Số lượng không hợp lệ")
```

Đây là **API minh họa độc lập**, không nằm trong file Java demo mục 10–13. Nếu dùng sealed types/records trong project, đảm bảo generics/visibility và compatibility theo JDK.

### 15.2. Không trộn lỗi nghiệp vụ với lỗi infrastructure

- **Input validation/domain rejection:** thường có thể biểu diễn bằng `Rejected`.
- **DB timeout:** không phải “coupon invalid”; shell phải retry/fail theo policy.
- **Stale revision:** optimistic concurrency conflict cần retry/re-evaluate hoặc trả conflict.
- **Network failure:** quyết định nghiệp vụ có thể vẫn chưa biết, không được biến thành 0 discount.
- **Unexpected bug:** cần báo/ghi nhận an toàn, không nuốt exception để tạo Quote giả.

Bất kể dùng Result hay exceptions, migration phải giữ **error contract công khai**: mã lỗi, HTTP status, retryability, idempotency và side effects đã commit.

### 15.3. Dùng kiểu dữ liệu làm bất biến hiển thị

Một `AmountCents` hoặc `Money` có thể mang currency, scale và invariants; một `OrderId` typed ngăn nhầm với `CustomerId`. Trong Java có thể dùng records cho value objects, nhưng cần đánh đổi allocation/heap và API complexity khi hot path triệu record/s.

**Kiểu rõ nghĩa là công cụ tính đúng; chưa tự là tối ưu hiệu năng.**

## 16. Side effects với transaction: functional core chưa đủ

Một flow “tính xong rồi ghi” vẫn có thể sai nếu quá trình ghi trải qua nhiều hệ.

### 16.1. Không thể rollback một HTTP charge bằng rollback DB tự động

```text
1. DB transaction BEGIN
2. External payment charge SUCCESS
3. DB write FAILED
4. DB ROLLBACK

Thế giới bên ngoài đã charge; DB chưa ghi.
```

Hàm `calculate` hoàn toàn thuần không giải quyết được mất nhất quán này. Cần kiến trúc phù hợp:

- Idempotency keys ở payment provider.
- Trạng thái thanh toán rõ ràng.
- Outbox/inbox, process manager hoặc saga/compensation khi hợp đồng yêu cầu.
- Correlation IDs và reconciliation.
- Retry/backoff có giới hạn và phân biệt lỗi an toàn retry.
- Ghi nhận trạng thái “unknown outcome” khi timeout mà không biết provider đã thực hiện effect chưa.

### 16.2. Transactional outbox

Một chiến lược phổ biến với DB và event bus:

```mermaid
flowchart LR
    A["Core tạo Decision + EventData"] --> B["DB transaction"]
    B --> C["Ghi business state"]
    B --> D["Ghi outbox event"]
    D --> E["Outbox relay"]
    E --> F["Message broker"]
    F --> G["Consumer idempotent"]
```

Tất cả business-state write và outbox write phải nằm trong **cùng transaction DB** nếu muốn bảo đảm chúng cùng commit. Relay có thể publish lại sau crash; consumer cần idempotency theo event ID/sequence.

**Outbox không tự cho exactly-once xử lý end-to-end.** Nó giúp tránh “DB commit nhưng event mất” theo những giả định nhất định, song duplicate delivery vẫn là tình huống thực.

### 16.3. Two-phase validation và commit trong RAM

Với mảng SoA/ECS, một batch update thuần có thể tính candidate:

```text
read immutable snapshot
    ↓
pure transform -> candidate columns/commands
    ↓
validate invariants / overflow
    ↓
commit under owner / barrier
    ↓
publish version
```

Nếu một phép nhân overflow ở entity cuối, chưa được sửa entity đầu trước commit nếu hợp đồng đòi all-or-nothing.

Trong engine hiệu năng cao, có thể dùng **validate pass rồi apply pass** để tránh copy nhiều mảng, nhưng phải bảo đảm input không thay đổi giữa hai pass, hoặc có lock/version protocol.

### 16.4. Thứ tự effects có thể thuộc hợp đồng

Gửi email sau commit có thể an toàn hơn gửi trước commit, nhưng nếu hệ thống cũ có consumer phụ thuộc thứ tự event, thay đổi đó cần communication/migration plan. Đừng ngụy trang cải tiến giao dịch thành “đưa hàm về pure” rồi bỏ qua backward compatibility.

## 17. Bất biến dữ liệu và quyền sở hữu khi tách core

### 17.1. Aliasing làm hỏng tính thuần trên thực tế

Giả sử:

```java
static long sum(long[] amounts) {
    long total = 0;
    for (long value : amounts) {
        total += value;
    }
    return total;
}
```

Hàm không ghi mảng, nhưng nếu một thread khác sửa `amounts` trong khi nó đọc, kết quả có thể phụ thuộc interleaving. Để dùng nó như phép tính thuần, cần **snapshot/ownership contract**: mảng không thay đổi trong suốt lời gọi hoặc reader/writer được đồng bộ.

### 17.2. Java `record` không bảo đảm deep immutability

```java
record Values(long[] amounts) {}
```

Record này vẫn lộ mảng qua accessor; caller có thể:

```java
Values v = new Values(new long[] {10, 20});
v.amounts()[0] = 999;
```

Muốn immutable thực sự:

- Dùng defensive clone trong constructor và accessor.
- Dùng immutable collection của immutable elements.
- Hoặc giữ mảng private và áp dụng ownership/no-escape rõ.
- Khi cần zero-copy, dùng read-only view **có ràng buộc lifetime** hoặc thiết kế immutable snapshot; lưu ý một view như `Collections.unmodifiableList(...)` ngăn sửa qua chính view đó nhưng **không ngăn người giữ alias tới collection gốc tiếp tục sửa dữ liệu**.

### 17.3. Ownership rõ hơn “không dùng setter”

Một class không có setter vẫn có thể giữ reference tới mutable `Map`. Những câu hỏi cần trả lời:

- Ai tạo buffer?
- Ai được sửa?
- Có được chia sẻ qua threads không?
- Khi nào snapshot còn hiệu lực?
- Buffer được tái sử dụng ở frame/batch sau không?
- Khi exception xảy ra, ai cleanup/rollback?
- Khi cache giữ lại result, dữ liệu có thể đổi không?

Nếu không trả lời được, chỉ thay `void process(...)` thành `Result process(...)` chưa đủ để gọi migration thành công.

## 18. Đồng thời: input ổn định, transaction boundary và kết quả có thứ tự

### 18.1. Hàm thuần thường dễ chạy song song — khi dữ liệu độc lập

Nếu mỗi entity có input riêng, có thể:

```text
chunk 0 ── pure update ── result 0
chunk 1 ── pure update ── result 1
chunk 2 ── pure update ── result 2
                       ↓
               deterministic merge
                       ↓
               single commit/barrier
```

Mỗi worker không ghi shared state, nên dễ phân tách hơn. Nhưng:

- Chunk boundaries phải bảo toàn row/entity identity.
- Merge order có thể ảnh hưởng floating-point.
- Result buffers cần ownership rõ.
- Khi một worker fail, không được commit một phần nếu contract all-or-nothing.
- Giai đoạn commit vẫn có thể bị lock contention/DB conflicts.

### 18.2. Không nhầm “pure compute” với “lock-free service”

Shell vẫn có shared state: queue, cache, repository, transaction, event dispatcher. Ngay cả core cũng có thể truy cập immutable data được nhiều reader chia sẻ, nhưng process còn cần cơ chế safe publication và lifetime.

### 18.3. Snapshot cùng version

Đừng để:

```text
thread A: read positions at version 100
thread B: update and publish version 101
thread A: read velocities at version 101
thread A: calculate positions from mixed version
```

Một hàm tính toán tường minh có thể vẫn trả **kết quả sai nghiệp vụ** nếu shell truyền input không đồng bộ. Cần snapshot/lock/versioned batch để các cột thuộc cùng state.

### 18.4. Thay đổi thứ tự side effect khi parallelize

Một quy trình cũ có thể gửi event theo thứ tự ID. Khi chuyển sang chunk workers, thứ tự hoàn thành khác nhau. Nếu order là contract, shell phải sort/merge theo sequence hoặc dùng partitioned ordering phù hợp; không được phát event theo thread completion order một cách vô thức.

## 19. Đưa core về pure không bắt buộc thay physical layout

### 19.1. Tách trách nhiệm trước, tối ưu locality sau

Bước migration đầu tiên có thể vẫn nhận:

```java
List<Line> lines
```

vì code dễ review, output dễ test. Khi profile chứng minh cần tăng throughput, có thể chuyển internal representation:

```text
AoS:
  Line{sku, price, qty}
  Line{sku, price, qty}
  ...

SoA:
  skuIds[]
  unitCents[]
  quantities[]
```

Và giữ API/domain contract ổn định:

```text
Legacy adapter -> immutable PricingInput
              -> pure calculate / specialized batch kernel
              -> Quote
              -> shell commit
```

### 19.2. Không để API lộ slot vật lý

Một hệ thống ECS hoặc SoA có thể đổi thứ tự bằng swap-remove, compaction hoặc sorting. Nếu caller biết `slot=42` như identity bền vững, migration sẽ rất khó. Nên dùng domain ID hoặc generation handle kèm mapping, với policy rõ.

### 19.3. Pure core là điểm tựa cho differential testing

Ta có thể có:

- `calculateReference(PricingInput)`: rõ nghĩa, dễ kiểm tra.
- `calculateRows(PricingInput)`: duyệt object records.
- `calculateColumns(EncodedBatch)`: thao tác mảng theo cột.
- `calculateSimd(EncodedBatch)`: kernel vectorized khi phù hợp.

Tất cả dùng cùng expected/rounding/overflow/validation semantics. Một layout nhanh hơn nhưng làm sai tổng một cent, mất một tail lane hoặc xử lý sai duplicate lines là **FAILED**, không phải cải tiến.

### 19.4. Cấp phát để đạt purity cũng có giá

Mỗi lần tạo immutable snapshot hoàn chỉnh cho 10 triệu entity có thể gây allocation/GC lớn. Có thể thay bằng:

- Snapshot theo chunk.
- Bounded batch.
- Structural sharing/copy-on-write.
- Kiến trúc một owner, đọc buffer không sửa trong pha compute.
- Hai buffers ping-pong, publish ở barrier.
- Long-lived immutable representation đã nạp sẵn.

**Tối ưu không phải lúc nào cũng clone mọi object**. Điều kiện cần là **lifetime/ownership/mutation contract rõ**, rồi đo chi phí.

## 20. Chuyển từ một hàm legacy sang hai đường tính có thể đối chiếu

Một giai đoạn quan trọng là để **đường cũ và đường mới nhận cùng snapshot**, cùng policy và cùng version, nhưng không chạy tác động bên ngoài hai lần.

### 20.1. Shadow mode là gì?

Trong shadow mode:

- Đường chính tạo output được sử dụng/commit.
- Đường phụ chỉ tính result để đối chiếu.
- Đường phụ **không ghi DB, charge, reserve, publish hay gửi email**.
- Mismatch được ghi bằng dữ liệu đã làm sạch, có giới hạn và sampling.
- Hiệu năng của shadow path được đo để biết overhead thêm vào.

```mermaid
flowchart TD
    A["Read & validate one immutable snapshot"] --> B["Legacy pricing function"]
    A --> C["New pure pricing function"]
    B --> D["Legacy result"]
    C --> E["New result"]
    D --> F["Canonical contract comparison"]
    E --> F
    D --> G["Only selected path may commit"]
    F --> H["Mismatch metrics / sampled diagnostics"]
    G --> I["Existing effects once"]
```

**Nguy cơ:** nếu gọi hai service đầy đủ `legacyCheckout()` và `newCheckout()`, cả hai có thể charge/gửi event. Đó **không phải shadow an toàn**. Cần tách phần tính ra từ cả hai phía trước, hoặc dùng bản fake/stub effect tách biệt.

### 20.2. Cùng snapshot mới là so sánh công bằng

Không làm:

```text
Legacy read at 10:00:00.000  -> promotion 10% 
New read at 10:00:00.500     -> promotion 15%
Result mismatch
```

Hai kết quả có thể đều đúng với đầu vào riêng. Hãy so:

```text
captured snapshot:
  orderRevision=7
  promotionVersion=42
  effectiveAt=...
  currency=USD
  lines=...

legacyDecision(snapshot) == pureDecision(snapshot)
```

Nếu legacy implementation không chấp nhận snapshot và tự đọc DB ngầm, cần tạo **seam/adapter** để nó có thể chạy theo input đã chụp, hoặc giới hạn so sánh ở một phép xử lý con đã được tách. Không giả định hai lần đọc sẽ nhất quán chỉ vì diễn ra gần nhau.

### 20.3. Cái gì phải so?

| Thuộc tính | Cách đối chiếu |
|---|---|
| Tổng cent, subtotal, discount, shipping | Exact |
| Currency và đơn vị | Exact, không convert ngầm |
| Các line và ID nghiệp vụ | Theo ID và multiplicity policy |
| Thứ tự output | So list nếu hợp đồng có order |
| Các command đề xuất | So effect **intents**, không thực hiện |
| Domain rejection/error code | So theo error contract |
| Source revision và policy version | Exact |
| Timestamp | So theo input `effectiveAt`; không lấy now hai lần |
| Log trace/metric runtime | Thường không cần bitwise giống, nhưng không bỏ audit bắt buộc |
| Side effects committed | **Chỉ đường được chọn** được thực thi |

Không dùng một `Set<OrderLine>` để so nếu duplicate lines hợp lệ: nó có thể che mất dữ liệu. Không bỏ qua lỗi đầu vào chỉ vì hai đường đều trả một tổng.

### 20.4. Mismatch cần phân nhóm

Ví dụ:

- `NUMERIC_ROUNDING`: sai 1 cent.
- `MISSING_LINE`: thiếu một dòng.
- `POLICY_VERSION`: hai đường dùng policy khác.
- `ERROR_CONTRACT`: một bên chấp nhận input mà bên khác từ chối.
- `SORT_ORDER`: output khác thứ tự khi có nghĩa.
- `STALE_SNAPSHOT`: đầu vào không cùng revision.
- `HIDDEN_EFFECT`: đường mới vô tình gọi I/O.
- `RESOURCE_LIMIT`: chỉ một đường vượt memory/time budget.

Không log raw giỏ hàng/thông tin khách hàng chỉ để debug. Ghi request fingerprint (an toàn), IDs đã rút gọn hoặc synthetic reproducer, số tiền và version nếu chính sách cho phép.

## 21. Feature flag và canary: chuyển quyền quyết định dần dần

### 21.1. Một tiến trình rollout giả định

| Giai đoạn | Ai trả kết quả/commit? | Vai trò đường mới | Gate |
|---|---|---|---|
| 0. Baseline | Legacy | Chưa chạy | Đo đúng hiện trạng |
| 1. Offline tests | Không có production effect | Golden/differential | Correctness pass |
| 2. Shadow | Legacy | Tính, compare, không commit | Mismatch trong ngưỡng |
| 3. Canary rất nhỏ | Theo flag per request/tenant | Selected path được commit | Errors/latency/concurrency |
| 4. Tăng tỷ lệ | Theo flag ổn định | Ngày càng nhiều request | p95/p99 và correctness |
| 5. Default new | New | Legacy còn rollback | Tương thích dữ liệu |
| 6. Retire legacy | New | Chỉ còn new | Kết thúc thời gian giữ rollback |

Các tỷ lệ, ngày và ngưỡng phải theo tổ chức/workload thực; bảng chỉ là mẫu, không phải bảo đảm triển khai production an toàn trong mọi môi trường.

### 21.2. Flag cần ổn định theo idempotency identity

Nếu một retry cùng request ID đi vào legacy ở lần 1 nhưng vào new ở lần 2 và hai đường có khác biệt tạm thời, có thể sinh hành vi không nhất quán.

Nên:

- Quyết định variant dựa trên key ổn định cho logical operation khi cần.
- Đọc receipt/idempotency record trước khi chạy đường tính mới.
- Gắn version/variant vào audit/metrics.
- Không trả Quote khác cho cùng request key đã commit chỉ vì flag đổi.
- Kiểm soát feature flag snapshot, tránh thay giữa bước compute và commit nếu semantics phụ thuộc.

### 21.3. Rollback code khác rollback dữ liệu

Nếu đường mới ghi một schema/format mới mà legacy không đọc được, tắt feature flag **không đủ**. Cần:

- Phân biệt code path rollback và schema/data rollback.
- Dùng expand–migrate–contract cho schema thay đổi.
- Dual-read/dual-write chỉ khi có conflict resolution và atomicity rõ.
- Backfill/checksum, version markers.
- Có thể giữ legacy readable format trong một thời gian.
- Reconciliation cho những effect đã thực hiện, không giả định “undo” payment bằng rollback app version.

### 21.4. Khi nào dừng canary?

Có thể đặt gate:

- Mismatch tính toán bằng **0 trên các case contract bắt buộc**; chỉ chấp nhận khác biệt có policy phê duyệt.
- Tỷ lệ domain rejection và infrastructure failures không tăng ngoài ngưỡng.
- p95/p99 và CPU/allocation/GC không vượt ngân sách.
- Không có unexpected duplicate charges/events.
- Idempotent retry và recovery qua restart giữ nguyên.
- Dữ liệu được ghi có thể đọc bởi consumers cần hỗ trợ.
- Có đủ sample để kết luận; p99 của 10 request không đáng tin.

**Không để “làm việc tốt trên happy path” thay thế kiểm thử lỗi và phục hồi.**

## 22. Migration khi mã cũ có nhiều tác động phụ lồng nhau

Không phải lúc nào có thể trích một `calculate` đơn giản. Một số code có dạng:

```java
// Mã minh họa, phụ thuộc hệ thống cụ thể:
for (OrderLine line : order.lines()) {
    if (inventoryClient.isAvailable(line.sku())) {
        reserveInventory(line);
        price += promoClient.currentDiscount(line);
        paymentClient.chargePartial(line);
    }
}
sendReceipt(order);
```

Ở đây quyết định phụ thuộc **giữa chừng** vào các effects.

### 22.1. Tách bằng ba pha

Một hướng thiết kế:

**Pha 1 — Gather:** lấy thông tin cần thiết và snapshot/định nghĩa policy.

```text
product price/version
stock availability/reservation policy
promotion snapshot
currency, effective time
request idempotency key
```

**Pha 2 — Decide:** dùng hàm thuần tạo typed `Decision/Plan`.

```text
selected lines
expected total
reservation intents
payment intent
events to publish
validation results
```

**Pha 3 — Execute:** kiểm tra lại preconditions rồi commit/dispatch theo transaction/saga.

```text
verify stock/version
reserve / commit transactional state
send payment with idempotency key
publish via outbox
```

### 22.2. Plan thuần không bảo đảm effect sẽ thành công

Nếu inventory còn 10 đơn vị lúc gather, nhưng đã bị khách khác mua hết lúc execute, command `Reserve(10)` có thể fail.

Khi đó shell phải chọn:

- Trả conflict và yêu cầu thử lại.
- Retry với snapshot mới và tính lại plan.
- Chờ/hàng đợi theo policy.
- Áp reservation/transaction mechanism trước hoặc trong quá trình quyết định nếu contract đòi.

Không được xem decision pure là “đã giữ tồn kho”.

### 22.3. Khi nào không nên gom mọi external read trước?

Một workflow có effect phụ thuộc kết quả từ bước trước và không thể dự đoán trước hoàn toàn (ví dụ authorization handshake, partial failure của provider, multi-step human approval) có thể cần **nhiều vòng shell→core→shell** với state machine typed.

Hàm thuần không đòi “toàn bộ dữ liệu thế giới phải được đọc một lần duy nhất”. Nó đòi **mỗi bước quyết định nhận đủ input của chính bước đó**.

### 22.4. Chuyển đổi state machine thay vì xâu chuỗi callback ẩn

Ví dụ mô tả trạng thái:

```text
PENDING
  |
  | command ReserveInventory
  v
RESERVED
  |
  | command RequestPayment
  v
PAYMENT_REQUESTED
  |
  | external payment confirmed
  v
PAID
```

Hàm thuần có thể:

```text
decide(currentState, event) -> nextState + commands
```

Shell mới thực thi command, nhận event thực tế, rồi gọi `decide` tiếp. Chú ý:

- Duplicate event.
- Event out of order.
- Lost/replayed messages.
- Timeout với unknown outcome.
- Versioned transitions và concurrency.
- State persistence trước khi phát effect.

Đây là cách chuyển dần **workflow effectful** thành các bước quyết định rõ, không phải làm biến mất thực tế phân tán.

## 23. Tổ chức code: chia module theo ranh giới dữ liệu, không chia theo “thuần/không thuần” máy móc

Một cấu trúc giả định:

```text
pricing/
  domain/
    PricingInput
    Line
    Quote
    PricingPolicy
    PricingCalculator
  application/
    PricingService
    PricingGateway (port)
    PriceReceipt
  adapters/
    DbPricingGateway
    PromotionHttpClient
    EventOutboxAdapter
  tests/
    GoldenPricingContract
    PricingCalculatorPropertyTests
    PricingServiceFaultTests
    LegacyNewDifferentialTests
```

Các tên là ví dụ **kiến trúc**, không bắt tạo các thư mục/tệp này trong nhiệm vụ soạn bài.

### 23.1. Boundary adapters dịch kiểu dữ liệu ngoài vào core

Ví dụ:

```text
Legacy OrderEntity with lazy collections
             |
             v
Adapter validates + snapshots + maps
             |
             v
PricingInput immutable, typed USD cents
             |
             v
calculate(...)
             |
             v
Quote
             |
             v
Adapter maps to DB columns / API DTO
```

**Không để ORM entity hoặc raw Map JSON lan sâu** vào core chỉ vì viết adapter ngắn hơn. Boundary translation giúp cô lập schema thay đổi và tránh hidden I/O.

### 23.2. Nhóm hàm thuần theo use case, không tạo “Utils” khổng lồ

Một file `PureUtils` chứa mọi phép tính của hệ thống có thể nhanh chóng thành dependency hub. Nên đặt core gần domain/use case để validation, policy và version được review đồng thời.

### 23.3. Dependency injection không tự tạo purity

Inject `Clock`, `Repository`, `HttpClient` vào một class `Calculator` chỉ giúp test dùng fake dependencies; nếu `calculate()` vẫn gọi những dependency đó thì bản chất vẫn effectful.

Một **pure core** nhận **giá trị** đã chụp, không nhận service I/O. Interface/port phù hợp với shell; data records phù hợp với core.

### 23.4. Không biến mọi rule thành chiến lược động phức tạp

Nếu policy có ba biến thể đơn giản và thay đổi ít, một typed enum/record và một hàm tường minh có thể dễ đọc hơn hàng chục callback/strategy objects. DOP ưu tiên **dữ liệu và hợp đồng rõ**, không phụ thuộc pattern OOP chỉ vì muốn “tách logic”.

## 24. Điều gì cần đo khi migration sang pure core?

### 24.1. Correctness trước

Tối thiểu:

- Cùng golden results và error codes.
- Thứ tự/ID và multiplicity theo contract.
- Cùng currency, scale, rounding và overflow policy.
- Cùng authorization/tenant isolation.
- Same effective time/policy version.
- Cùng idempotency và transaction behavior.
- Không xuất hiện double side effects trong shadow mode.
- Retry/recovery không làm state sai.

### 24.2. Performance sau

| Chỉ số | Có thể thay đổi thế nào? | Điều cần đo |
|---|---|---|
| CPU time/op | Giảm do code rõ/lược bớt việc, hoặc tăng do copy | CPU profiler, JMH |
| Allocation bytes/op | Tăng do immutable snapshots hoặc giảm do projection | Allocation profiler |
| GC pauses | Có thể giảm/tăng tùy live set và rate | GC logs/JFR |
| Heap/RSS | Có thể tăng do giữ cả legacy/new paths trong shadow | Peak memory |
| Latency p95/p99 | Tương tác I/O/queue/copy/GC | End-to-end traces |
| DB calls | Có thể giảm hidden lazy loads hoặc tăng do thêm snapshot fetch | Query metrics |
| Lock/queue wait | Có thể đổi khi commit/worker model thay đổi | Wait spans/JFR |
| Throughput | Có thể bị giới hạn bởi compute hay memory bandwidth | Load test |
| Source-to-event lag | Tăng nếu thêm outbox/replication | Lag metrics |
| Error rate | Có thể tăng nếu thêm strict validation | Phân loại bug fix vs regression |

### 24.3. Ví dụ chi phí chuyển đổi

Giả sử bản cũ chạy phép tính trong 2 ms, bản mới:

- 1 ms chụp immutable DTO.
- 1,2 ms pure calculate.
- 0,6 ms chuyển result sang entity cũ.
- I/O giữ nguyên.

Phần CPU/elapsed của phép xử lý có thể tăng từ 2 lên khoảng 2,8 ms theo mô hình tuần tự giả định. Nhưng đổi lại:

- Tránh lỗi hidden mutation.
- Test được độc lập.
- Dễ thay layout hoặc chạy batch lần sau.
- Có thể giảm DB calls nếu adapter loại lazy loads.

**Đừng mặc định purity tăng tốc ngay.** Quyết định migration dựa trên tổng lợi ích: tính đúng, dễ bảo trì, khả năng tiến hóa và performance thực.

### 24.4. Shadow mode có thể làm chi phí gấp đôi

Chạy legacy và new calculation cùng lúc tăng CPU và allocation. Dùng sampling và giới hạn concurrency; đừng giữ shadow mode trên 100% traffic không giới hạn khi service gần capacity.

Khi đo p99 trước/sau, tách:
- Baseline legacy.
- Legacy + shadow overhead.
- New selected path.
- End-to-end sau khi tắt shadow.

Nếu không, có thể kết luận sai rằng pure core làm hệ thống chậm, trong khi chỉ đang trả chi phí chạy hai đường.

## 25. Phương pháp kiểm thử migration theo nhiều tầng

### 25.1. Golden/characterization suite

Những case cần:

- Empty/one/many lines.
- Boundary giá, lượng, bps và shipping.
- Rounding theo cấp đơn.
- Currency không hỗ trợ.
- Duplicate SKU nếu hợp đồng cho phép.
- Cấu hình/policy change.
- Overflow ở phép nhân, phép cộng subtotal và tổng sau shipping.
- Missing/null field.
- Timestamp quanh expiration boundary.

### 25.2. Differential testing

Với cùng `PricingInput`:

```text
golden(input) ≟ legacyDecision(input)
golden(input) ≟ newCalculate(input)
legacyDecision(input) ≟ newCalculate(input)
```

Chỉ so output ở mức hợp đồng. Nếu một version trả thứ tự không hứa, canonicalize theo ID **sau khi kiểm tra trùng/mất ID**. Không biến list thành set nếu multiplicity có nghĩa.

### 25.3. Property-based/metamorphic tests

Một số properties đúng **trong miền không overflow và chính sách nêu rõ**:

- `discountBps=0` → discount=0.
- `discountBps=10_000` → discount=subtotal.
- Shipping tăng thêm `d>=0` → total tăng `d` nếu không overflow.
- Khi chỉ tăng quantity của một dòng và giữ discount=0, total tăng theo đúng unit price.
- Input không đổi sau gọi core.
- Cùng immutable input → cùng output/lỗi.
- Permutation lines không đổi tổng khi discount được tính trên toàn subtotal và tất cả giá không âm.
- Tính giá ở clock khác không đổi `calculate` vì clock không là input của nó.

**Không viết property sai:** nếu discount làm tròn từng dòng, hoán vị vẫn không đổi tổng nhưng **gộp hai dòng thành một** có thể đổi rounding. Nếu có coupon theo vị trí/thứ tự dòng, permutation không còn là invariant.

### 25.4. Fault-injection tests cho shell

Mô phỏng:

1. `load` thất bại.
2. Policy service timeout trước khi core tính.
3. Core ném overflow.
4. Source revision đổi giữa load/commit.
5. DB commit timeout với outcome không rõ.
6. Retry cùng idempotency key.
7. Outbox relay publish lại sau crash.
8. Consumer nhận event trùng/lệch thứ tự.
9. Process restart giữa các bước.
10. Feature flag đổi giữa retry.

Mỗi case phải xác minh **cả output và side-effect count/state**, không chỉ exception type.

### 25.5. Concurrency tests

- Hai request khác key cùng revision cạnh tranh commit.
- Hai request cùng key chạy đồng thời.
- Một request đọc snapshot trong lúc update.
- Timer/feature flag/clock biến đổi trong lúc thực hiện.
- Race giữa cache và database.
- Các writer trên SoA/ECS cùng slot hoặc khác slot có shared metadata.

Gateway demo khóa trên một instance trong một process; **không dùng nó làm bằng chứng database distributed concurrency an toàn**.

## 26. Anti-pattern khi “đưa logic về hàm thuần”

| Anti-pattern | Vì sao nguy hiểm | Hướng khắc phục |
|---|---|---|
| Đổi tên `calculate` rồi giữ JDBC bên trong | Dependency ngầm không mất | Truyền typed snapshot |
| Inject Clock vào Calculator nhưng vẫn gọi `clock.instant()` | Kết quả phụ thuộc trạng thái ngoài | Truyền `observedAt` |
| Hàm chỉ đọc mutable global Map | Input không thể xác định | Snapshot immutable/version |
| Dùng `List.copyOf` với phần tử chứa mutable array | Alias vẫn có thể sửa data | Deep copy/ownership |
| “Pure” nhưng ghi metric/log nội bộ | Có effect/overhead | Ghi ở shell |
| Đưa `Repository` vào kiểu input | Core vẫn có I/O gián tiếp | Input chỉ chứa giá trị |
| Trả List mutable rồi để caller sửa | Output bị biến đổi sau khi cache | Immutable result/defensive copy |
| Bỏ validation để tăng tốc | Thay đổi hợp đồng | Cùng rules và tests |
| Đổi từ cents sang double | Rounding/precision khác | Fixed-point/decimal policy |
| Thay lỗi thành giá trị mặc định 0 | Che mất input/DB failure | Typed error và boundary |
| Dùng `Math.abs` để chuẩn hóa giá âm | Có thể che refund/bug | Schema theo nghiệp vụ |
| Đổi thứ tự external effects | Recovery và event order đổi | Plan/transaction test |
| Chạy shadow bằng cách gọi service hai lần | Double charge/inventory | Shadow chỉ tính toán |
| Đo two paths từ hai snapshot khác nhau | Mismatch giả | Cùng revision/policy/clock |
| Ghi output trước khi core validate hết | Partial commit sau overflow | Compute/validate trước commit |
| Coi `putIfAbsent` in-memory là exactly-once | Restart/multi-node có duplicate | DB constraints/idempotency |
| Retry vô hạn khi optimistic conflict | Starvation/thundering herd | Bounded retry/backoff |
| Bỏ qua unknown commit outcome | Charge trùng sau timeout | Query status/idempotency |
| Đổi layout và logic cùng một PR | Khó chẩn đoán regression | Tách lát cắt |
| Auto-update golden khi mismatch | Hợp thức hóa bug | Review spec/version |
| Copy cả dataset mỗi request | GC/RAM tăng mạnh | Bounded batches/ownership |
| Chuyển mọi rule sang callback/strategies | Rối hơn code cũ | Dữ liệu/policy rõ, hàm nhỏ |
| Bật new path 100% ngay | Không có đường rollback | Shadow/canary/gates |
| Tối ưu CPU mà p99 chờ DB | Không tác động critical path | Profile và chọn bottleneck |
| Xóa legacy path khi data chưa backward compatible | Rollback bất khả thi | Expand–migrate–contract |
| Tin rằng function purity giải quyết bảo mật | Tenant/authorization vẫn có thể sai | Validate quyền ở boundary |

### 26.1. Cách nhận biết một migration chưa thực sự tiến bộ

Nếu sau một PR:

- Test vẫn phải khởi tạo DB/HTTP client để kiểm tra subtotal.
- Core vẫn đọc `System.currentTimeMillis()` hoặc global config.
- Result được ghi trực tiếp lên `OrderEntity` đầu vào.
- Retry không được xác định.
- Cần gọi functions theo một thứ tự ngầm mà type system không thể biểu diễn.
- Trạng thái sau exception không rõ.
- Không có golden expected hay quan sát mismatch.

thì cần đánh giá lại ranh giới, ngay cả khi các file đã được đổi tên thành `domain`, `core` hay `functional`.

## 27. Một kế hoạch migration có thể áp dụng trên hệ thống thực

Một mẫu kế hoạch theo giai đoạn:

### Giai đoạn A — Quan sát và khóa hợp đồng

- Lấy sơ đồ use case/effects.
- Ghi output, error semantics, log/audit contract, retry/transaction.
- Thu thập traces/CPU/allocation nếu có mục tiêu hiệu năng.
- Viết characterization/golden tests và manual expected.
- Xác định bugs cũ không nên giữ, thống nhất policy sửa.

**Gate:** biết rõ điều gì được phép và không được phép thay đổi.

### Giai đoạn B — Tách phép tính nhỏ

- Extract subtotal/discount hoặc validation thuần.
- Test trực tiếp không khởi động database.
- Đưa clock/config/remote result ra ngoài core.
- Tạo typed immutable input/output.
- Giữ call site/commit behavior như cũ.

**Gate:** đường cũ tiếp tục phục vụ, unit tests cho core PASS.

### Giai đoạn C — Chuẩn hóa dữ liệu ở boundary

- Tách ORM/JSON/Map khỏi core.
- Bảo vệ currency/scale/version.
- Chụp snapshot không bị mutation.
- Kiểm tra ownership, null/duplicate/schema.
- Tách side-effect intents khỏi execution.

**Gate:** core chạy lại được từ saved synthetic input.

### Giai đoạn D — Đối chiếu song song an toàn

- Đường cũ commit; đường mới chỉ tính.
- Dùng **cùng snapshot** cho cả hai.
- So exact result/errors/identity.
- Ghi mismatch có giới hạn, bảo mật.
- Giám sát shadow CPU/GC/latency overhead.

**Gate:** sai khác được hiểu hết, không có double effects.

### Giai đoạn E — Chuyển quyền qua feature flag

- Chọn variant ổn định theo logical operation.
- Canary nhỏ với replay/idempotency protection.
- Monitor correctness, errors, p99, CPU, GC và dependency metrics.
- Chuẩn bị rollback code và data.
- Tăng traffic khi có đủ evidence.

**Gate:** new path đạt acceptance criteria ở tải thực.

### Giai đoạn F — Cleanup và tối ưu layout nếu cần

- Sau khi hết rollback window, loại code chết có review.
- Đánh giá AoS→SoA, batching, ECS chunks, SIMD bằng profiler.
- Giữ reference/golden suites để chứng minh tương đương.
- Đo conversion, memory bandwidth, cache và p99.
- Không thêm phức tạp nếu hiệu quả không đáng kể.

**Gate:** maintainability cải thiện, correctness được bảo vệ, SLO không xấu.

## 28. Case study: chuyển một hệ thống duyệt sự kiện sang core thuần từng bước

Xét một service nhận các event sử dụng tài nguyên:

```text
Event:
  eventId
  tenantId
  resourceId
  timestamp
  eventType
  units
  metadata
```

Nó hiện thực hiện tất cả trong một vòng:

```java
// Legacy pseudocode — không phải chương trình độc lập.
for (EventEntity event : repository.fetchNew()) {
    if (tenantService.allowed(event.tenantId())) {
        double price = priceClient.currentRate();
        MutableUsage usage = cache.get(event.resourceId());
        usage.total += event.units() * price;
        repository.save(usage);
        broker.publish(event);
        logger.info("processed {}", event.eventId());
    }
}
```

Những vấn đề đang xảy ra:

- Price/rate bị lấy lại ở mỗi event, có thể khác nhau trong một batch.
- Cache giữ mutable `MutableUsage` không có owner tường minh.
- Phép tính dùng `double` chưa định nghĩa rounding.
- DB save và publish có thể tách rời, duplicate event sau crash.
- Tenant check gọi dịch vụ ngoài trong hot loop.
- ORM `fetchNew()` có thể materialize quá nhiều records.
- Benchmark không phân biệt CPU của phép tính với chờ network.

### 28.1. Giai đoạn 1 — Chỉ quan sát và đặt hợp đồng

Đội xác định:

- Event ID duy nhất theo namespace tenant/producer.
- Units không âm; tối đa theo quota đã định.
- Price có currency, đơn vị và version.
- Bản ghi chỉ được tính nếu tenant được phép theo policy tại `effectiveAt`.
- Duplicate event không làm tăng tổng hai lần.
- DB state và event “đã xử lý” phải đạt consistency contract.
- Nếu thiếu policy/rate, không tính mặc định bằng 0.
- Hệ thống có thể xử lý event theo thứ tự nào? Nếu phụ thuộc thời gian, quy tắc watermark và tie-break phải rõ.

Ghi các golden cases nhỏ:

| Event | Units | Unit price | Expected usage charge | Vì sao |
|---|---:|---:|---:|---|
| A | 2 | 125 cent | 250 cent | Hợp lệ |
| B | 0 | 125 cent | 0 cent | Hợp lệ nếu cho units=0 |
| C | 3 | 200 cent | 600 cent | Hợp lệ |
| D | 1 | 125 cent | Rejected | Tenant không có quyền |

Thêm duplicate A để kiểm tra **kết quả tích lũy không cộng lại 250 cent** khi event được retry. Đây là tính đúng của **workflow**, không chỉ của hàm nhân.

### 28.2. Giai đoạn 2 — Extract charge calculation

Tạo một phép tính thuần:

```java
static long chargeCents(
    long unitPriceCents,
    long units
) {
    if (unitPriceCents < 0 || units < 0) {
        throw new IllegalArgumentException();
    }
    return Math.multiplyExact(
        unitPriceCents, units
    );
}
```

Trong vòng legacy hiện tại, vẫn lấy rate/tenant/DB như cũ nhưng **gọi `chargeCents` thay phép tính trộn với I/O**. Golden test chạy không cần DB và xác nhận overflow policy.

### 28.3. Giai đoạn 3 — Đưa I/O ra đầu ranh giới xử lý

Một boundary adapter tạo:

```text
UsageBatchInput:
  sourceOffset
  policyRevision
  rateRevision
  effectiveAt
  authorizedTenantIds
  events: [TypedEvent...]
```

Core nhận input, tính:

```text
UsageBatchDecision:
  accepted: [EventId, ChargeCents]
  rejected: [EventId, ErrorCode]
  updatedTotals: [ResourceId, AmountCents]
  effectIntents: [PersistUsage, PublishProcessed]
```

Những kiểu này là sơ đồ domain, **không yêu cầu dùng list/Map nguyên trạng cho hot path**. Khi cần, có thể chuyển thành primitive arrays/chunks với cùng ID mapping.

### 28.4. Giai đoạn 4 — Dedupe và commit

Đường effect thực hiện:

1. Kiểm tra batch/source revision.
2. Dedupe event IDs bằng cơ chế bền vững phù hợp.
3. Ghi usage/totals và trạng thái đã xử lý cùng transaction nếu có thể.
4. Ghi outbox messages.
5. Chỉ ACK nguồn theo checkpoint/idempotency contract.
6. Relay publish với consumer dedupe nếu có duplicate delivery.

Không đẩy `seenEventIds` toàn bộ vào một Set vô hạn trong core rồi tuyên bố toàn pipeline bounded memory. Dedupe state cần retention/index/partition policy và đo footprint.

### 28.5. Giai đoạn 5 — Tối ưu theo access pattern

Sau khi core đã có golden tests và dữ liệu typed:

- Nếu CPU profile cho thấy AoS object traversal chiếm nhiều CPU, thử SoA/typed batches.
- Nếu memory pressure đến từ `metadata` không dùng, thử selective decoding.
- Nếu DB wait chiếm phần lớn, thử batch writes và transaction/index strategy.
- Nếu queue backlog tăng, thêm backpressure và bounded in-flight jobs.
- Nếu event processing độc lập theo tenant/resource partition, xem parallel partitions với ownership rõ.

**Không mặc định SIMD hữu ích** nếu 80% elapsed là chờ DB. Dữ liệu ở dạng cột có thể giúp scan hẹp, nhưng một hot lookup qua index có thể vẫn phù hợp hơn.

### 28.6. Gate kiểm tra trước khi bật đường mới

- Golden charge/overflow/tenant checks PASS.
- Differential result theo event ID và resource ID PASS.
- Duplicate event sau retry không tăng tổng.
- Missing policy/rate không bị hiểu thành zero.
- Không có publish-before-commit sai contract.
- Snapshot/source offsets nhất quán.
- Memory queue và dedupe state được giới hạn.
- p99, throughput, CPU, allocation, GC và DB load trong ngân sách.
- Có cách rollback code/data và xử lý event đã commit.

Đây là ví dụ cho thấy **“đưa xử lý về hàm thuần” không phải một cú refactor duy nhất**, mà là dãy bước giảm phụ thuộc ẩn và tăng khả năng kiểm chứng.

## 29. Bài tập thực hành

### Bài 1 — xác định hàm thuần

Cho các hàm sau:

```java
long a(long x, long y) { return x + y; }
Instant b() { return Instant.now(); }
long c(long[] values) {
    long sum = 0;
    for (long value : values) sum += value;
    return sum;
}
void d(String message) { logger.info(message); }
```

**Yêu cầu:** phân loại theo contract purity, xét overflow và alias mutable array.

**Gợi ý:** `a` xác định với semantics wrap của Java; `b/d` có effect; `c` chỉ có đầu vào ổn định khi ownership/immutability được bảo đảm.

### Bài 2 — tìm dependency ngầm

Một hàm `calculateDiscount(OrderEntity)` gọi lazy-loaded `order.getLines()`, global config và `Instant.now()`.

**Yêu cầu:** liệt kê effects và thiết kế typed input để core không cần chúng.

**Gợi ý:** chụp lines, policy và effectiveAt tại shell.

### Bài 3 — vẽ functional core/imperative shell

Một service nhận request HTTP, đọc dữ liệu SQL, áp khuyến mại, tạo email và lưu DB.

**Yêu cầu:** vẽ sơ đồ ranh giới core/shell; chỉ ra nơi thực hiện authorization.

**Gợi ý:** shell xác thực nguồn/claims, core có thể quyết định trên quyền đã xác minh; shell commit và dispatch.

### Bài 4 — bước migration nhỏ nhất

Legacy method dài 800 dòng vừa parse CSV vừa tính tổng vừa gửi HTTP.

**Yêu cầu:** chọn một hàm nhỏ để extract đầu tiên; viết preconditions và golden test tối thiểu.

**Gợi ý:** tổng số từ typed lines sau parsing/validation có thể có ranh giới rõ.

### Bài 5 — kết quả golden bằng tay

Hai dòng: 2×12.500 cent và 3×2.000 cent, discount 1.500 bps, shipping 3.000 cent.

**Yêu cầu:** tính subtotal, discount và total theo làm tròn xuống trên subtotal.

**Gợi ý:** 31.000; 4.650; 29.350 cent.

### Bài 6 — rounding theo cấp

Có hai dòng, mỗi dòng 1 cent, discount 50%.

**Yêu cầu:** so làm tròn discount từng dòng với làm tròn trên tổng đơn.

**Gợi ý:** tổng discount lần lượt 0 và 1 cent. Đây là khác biệt nghiệp vụ.

### Bài 7 — intermediate overflow

Subtotal = `Long.MAX_VALUE`, discount = 10.000 bps.

**Yêu cầu:** có nên tính `subtotal*10000/10000` bằng long trực tiếp không? Cách nào bảo toàn kết quả?

**Gợi ý:** `BigInteger` hoặc công thức exact khác được chứng minh.

### Bài 8 — lỗi ở giữa batch

Một batch có 20 entity, phần tử thứ 19 overflow, 18 phần tử đầu đã được ghi vào mảng gốc.

**Yêu cầu:** chỉ ra bug; đề xuất phương án validate/compute/commit.

**Gợi ý:** dùng candidate buffers hoặc validate-all rồi apply dưới owner.

### Bài 9 — clock boundary

Promotion hết hạn đúng 12:00:00Z. Legacy gọi `Instant.now()` riêng cho từng dòng.

**Yêu cầu:** khi chuyển sang một `effectiveAt` cho toàn request, behavior nào có thể đổi?

**Gợi ý:** các dòng được tính ở hai phía của mốc hết hạn; cần policy phê duyệt.

### Bài 10 — random và idempotency

Một request chọn quà ngẫu nhiên, timeout sau khi DB đã commit. Retry chạy lại `Random`.

**Yêu cầu:** làm sao tránh trả hai món quà khác nhau cho cùng request?

**Gợi ý:** lưu quyết định lần đầu theo idempotency key; random ở boundary, decision thuần.

### Bài 11 — tính bất biến của record

```java
record Input(long[] values) {}
```

**Yêu cầu:** chứng minh vì sao constructor/accessor không làm mảng immutable; đề xuất hai cách khắc phục.

**Gợi ý:** clone defensive hoặc ownership/no-escape với lifetime rõ.

### Bài 12 — cùng snapshot

Legacy tính từ order revision 7, đường mới revision 8 và chúng trả giá khác nhau.

**Yêu cầu:** đó có phải bug ở pure core không? Thiết kế comparison đúng.

**Gợi ý:** cùng lines/policy/effectiveAt/version trước khi so.

### Bài 13 — optimistic concurrency

Request A đọc order revision 7; B cập nhật lên revision 8; A tính giá từ revision 7.

**Yêu cầu:** lúc commit cần kiểm tra gì và nên trả lỗi/retry ra sao?

**Gợi ý:** compare-and-set theo expected revision; bounded retry hoặc conflict response.

### Bài 14 — early idempotency check

Hai request cùng `(orderId,requestKey)` đều thấy chưa có receipt trước khi commit.

**Yêu cầu:** early `findCommitted` có đủ bảo đảm một lần ghi không?

**Gợi ý:** không; kiểm tra nguyên tử tại database/gateway commit.

### Bài 15 — retry payload thay đổi

Client dùng lại idempotency key cho một giỏ hàng đã được chỉnh sửa.

**Yêu cầu:** thiết kế policy so request fingerprint/contract và response phù hợp.

**Gợi ý:** first result wins hoặc reject key reuse với payload khác, nhưng phải được định nghĩa rõ.

### Bài 16 — ngoại lệ sau charge

Payment API báo success, sau đó DB commit thất bại.

**Yêu cầu:** giải thích vì sao rollback DB không tự hoàn tiền, đề xuất kiến trúc an toàn hơn.

**Gợi ý:** idempotency ở provider, durable state machine, reconciliation/outbox/saga.

### Bài 17 — outbox và duplicate delivery

Outbox relay publish event xong rồi crash trước khi đánh dấu đã publish.

**Yêu cầu:** consumer nên làm gì khi nhận event hai lần?

**Gợi ý:** dedupe/idempotent effect theo event ID/sequence; đừng giả định exactly-once.

### Bài 18 — phân loại lỗi

Hàm tính gặp giá âm, DB timeout và optimistic conflict ở ba thời điểm khác nhau.

**Yêu cầu:** phân loại domain validation, infrastructure error và concurrency conflict, nêu retryability.

**Gợi ý:** không biến cả ba thành `Rejected("INVALID_PRICE")`.

### Bài 19 — shadow mode an toàn

Đội định gọi `legacyCheckout()` và `newCheckout()` trong cùng request để so kết quả.

**Yêu cầu:** vì sao nguy hiểm? Thiết kế shadow không có duplicate effects.

**Gợi ý:** chỉ chạy decision của đường phụ trên cùng snapshot; một đường commit.

### Bài 20 — so kết quả có thứ tự

Hai backend trả dòng đơn hàng theo hai thứ tự khác nhau; API quy định giữ thứ tự nhập.

**Yêu cầu:** có được sort hai list rồi so không?

**Gợi ý:** không; phải so order, ID, multiplicity và values.

### Bài 21 — canary với retry

Flag rollout dùng phân phối ngẫu nhiên mỗi lần request đến, nên một retry đổi đường xử lý.

**Yêu cầu:** thiết kế cách quyết định variant ổn định theo logical request.

**Gợi ý:** persist variant/idempotency record hoặc hash key ổn định theo policy.

### Bài 22 — rollback và schema

Đường mới ghi `currency` + `amountMinorUnits`, đường cũ chỉ đọc `totalDouble`.

**Yêu cầu:** tại sao tắt flag chưa chắc rollback an toàn? Đề xuất expand–migrate–contract.

**Gợi ý:** khả năng đọc dữ liệu mới của legacy là một ràng buộc riêng.

### Bài 23 — benchmark conversion

Pure core chạy nhanh hơn 1 ms nhưng adapter tạo/copy snapshot tốn thêm 4 ms mỗi request.

**Yêu cầu:** nhận định về p99 và CPU tổng dựa trên dữ liệu nào, không dựa chỉ vào microbenchmark?

**Gợi ý:** đo end-to-end, allocation/GC, cache, queue và I/O.

### Bài 24 — chuyển sang SoA

Một hệ thống dùng `Line[]`, muốn chuyển sang `long[] unitCents` và `int[] quantities`.

**Yêu cầu:** nêu invariants và test bảo đảm mapping khi reorder hoặc chunk.

**Gợi ý:** cùng slot/ID, cùng length, cùng validation và tổng cents.

### Bài 25 — property test

Một `PricingInput` có discount=0, shipping=0; tăng quantity một dòng thêm 1.

**Yêu cầu:** expected total tăng bao nhiêu, điều kiện nào cần giới hạn?

**Gợi ý:** tăng đúng `unitCents` nếu không overflow và không có rule theo quantity/policy.

### Bài 26 — phân biệt hai loại tốc độ

Sau migration, CPU time giảm 25% nhưng p99 tăng 8%.

**Yêu cầu:** đề xuất ba nguyên nhân và cách đo.

**Gợi ý:** copy/allocation, lock/queue wait, DB interactions, GC hoặc load skew.

### Bài 27 — mốc “đủ để dừng migration”

Một service nhỏ có đường tính đơn giản, đã có golden tests và abstraction nhẹ; thêm hàng chục strategy objects sẽ làm code khó đọc hơn.

**Yêu cầu:** khi nào nên dừng thay đổi? Nêu tiêu chí hiệu quả quản trị rủi ro.

**Gợi ý:** khi ranh giới đủ rõ, test được, performance và maintainability đạt mục tiêu; không chạy theo “100% pure”.

### Bài 28 — thiết kế kế hoạch triển khai

Từ một service vừa đọc DB, tính và publish event, hãy soạn kế hoạch sáu giai đoạn: characterization, pure extraction, snapshot, shadow, canary, cleanup.

**Yêu cầu:** cho mỗi giai đoạn ghi deliverables, correctness gate, metric và rollback.

**Gợi ý:** dùng bảng ở mục 27, bổ sung owner/version cho từng effect.

## 30. Checklist chuyển đổi sang hàm thuần theo từng bước

### 30.1. Trước khi thay code

- [ ] Đã chọn **một use case** và một lát cắt nhỏ, không giao cả chương trình cho một lần refactor.
- [ ] Đã biết input/output, lỗi và các side effects của đường cũ.
- [ ] Đã nhận diện clock, randomness, global mutable state, lazy loading và hidden network.
- [ ] Đã ghi rõ thứ tự effects và transaction/commit policy.
- [ ] Đã xác định behavior nào cần giữ, bug cũ nào sẽ sửa theo quyết định có chủ đích.
- [ ] Đã có characterization/golden fixtures đủ biên.
- [ ] Đã ghi metric baseline CPU/GC/latency nếu migration có mục tiêu hiệu năng.

### 30.2. Thiết kế core

- [ ] Core nhận typed **giá trị đã được chụp**, không nhận repository/client.
- [ ] Input/Output có đơn vị, schema, currency, nullable/duplicate policy.
- [ ] Đã định nghĩa numeric overflow, rounding, order và lỗi.
- [ ] Clock, random, config/policy từ bên ngoài được truyền như dữ liệu.
- [ ] Không log, ghi DB, gửi HTTP/event hoặc sửa global state trong core.
- [ ] Không sửa input; alias mutable và snapshot lifetime đã được giải quyết.
- [ ] Có golden expected độc lập, không sinh expected bằng optimized code.
- [ ] Có property/differential tests và input invalid/boundary.
- [ ] Cùng input + version cho kết quả có thể lặp lại.

### 30.3. Thiết kế shell

- [ ] Boundary adapter chuyển ORM/JSON/legacy state sang typed input.
- [ ] Snapshot từ nhiều nguồn phù hợp version/effectiveAt contract.
- [ ] Authorization/tenant policy không bị bỏ trong projection.
- [ ] Commit kiểm tra revision/concurrency tại điểm atomically phù hợp.
- [ ] Idempotency key và request fingerprint được định nghĩa.
- [ ] Retry có giới hạn và xử lý unknown outcome.
- [ ] Outbox/transaction/saga cần thiết được xem xét cho external effects.
- [ ] Nếu batch all-or-nothing, không có partial writes trước khi validate xong.
- [ ] Khi thay SoA/ECS/chunk, owner, mapping và publication barrier rõ.

### 30.4. Triển khai và vận hành

- [ ] Shadow chỉ tính toán, không double-charge/double-publish.
- [ ] Hai đường so trên **cùng snapshot/policy/clock**, không hai lần đọc độc lập.
- [ ] Mismatch được phân loại, lưu an toàn, không log raw dữ liệu nhạy cảm.
- [ ] Canary/flag ổn định với retry theo logical operation.
- [ ] Có rollback cả **code lẫn data/schema** khi cần.
- [ ] Đã kiểm tra failure injection, concurrency và restart recovery.
- [ ] Đo conversion/build overhead, CPU, allocation, GC, latency p95/p99, throughput và I/O.
- [ ] Chỉ dọn mã cũ sau khi hết rollback window và tương thích consumer được bảo đảm.
- [ ] Mọi thay đổi hợp đồng được version hóa/review.

## 31. Ghi nhớ

- **Hàm thuần nhận dữ liệu và tạo dữ liệu; shell tương tác với thế giới.** Tách hai trách nhiệm giúp test và suy luận dễ hơn, nhưng không loại bỏ I/O hay concurrency của toàn hệ thống.
- **Chuyển từng bước, không viết lại toàn bộ.** Bắt đầu từ một phép tính rõ ràng, có golden expected, rồi mở rộng sang policy, validation và flow.
- **Dữ liệu phải là snapshot thật sự ổn định.** `record` và `List.copyOf` không tự bảo vệ mọi alias hay sự không nhất quán giữa database revisions.
- **Clock, randomness, config và API response** nên được chụp ở boundary và truyền vào core như giá trị khi chúng ảnh hưởng quyết định.
- **Kết quả thuần không phải side effect đã commit.** Version, authorization, idempotency, transaction, outbox và unknown outcomes thuộc trách nhiệm shell/infrastructure.
- **Tính đúng gồm cả lỗi và trạng thái sau lỗi.** Không tạo partial update khi overflow nếu hợp đồng yêu cầu all-or-nothing.
- **Cùng behavior phải được định nghĩa**: tiền, currency, rounding, ID, order, null, lỗi và timestamp. Một thay đổi contract cần phê duyệt, không núp sau nhãn refactor.
- **Shadow mode chỉ chạy phép tính của đường phụ**, không gọi hai workflow có effect. Đường đang phục vụ vẫn commit một lần.
- **Canary và rollback cần xét dữ liệu đã ghi**, không chỉ chuyển cờ code. Retry cùng idempotency key cần kết quả và variant ổn định.
- **Tính thuần không tự làm code nhanh hơn.** Có thể tốn chi phí copy/snapshot; tối ưu AoS/SoA/ECS/batch/SIMD chỉ sau khi profiler và correctness suite cho thấy cần thiết.
- **Bộ golden/reference là tài sản lâu dài**: nó bảo vệ khả năng thay cách lưu và cách thực thi mà không thay đổi kết quả người dùng có quyền quan sát.

Trong Data-Oriented Programming, quá trình **đưa phép xử lý về hàm thuần theo từng bước** là quá trình chuyển từ những phụ thuộc ngầm sang **hợp đồng dữ liệu, đầu vào ổn định và kết quả xác định**. Khi tách được phần ra quyết định khỏi phần thực thi tác động, mỗi thay đổi nhỏ có thể được kiểm thử, đối chiếu, triển khai dần và rollback có kiểm soát. Sau đó, những tối ưu như layout theo cột, xử lý theo lô hoặc SIMD mới có một nền tảng đáng tin cậy: **cùng ý nghĩa nghiệp vụ, ít trạng thái ngoài ý muốn và hiệu năng được xác minh bằng số liệu**.
