# Tái cấu trúc dịch vụ có tác dụng phụ theo lõi hàm, lớp ngoài mệnh lệnh

## Mục tiêu học tập

Một dịch vụ nghiệp vụ điển hình thường phải **đọc trạng thái từ database, kiểm tra quy tắc, lấy thời gian hiện tại, cập nhật dữ liệu, ghi log và gửi thông báo**. Nếu tất cả nằm trong một phương thức, một lỗi tính toán có thể phải tái hiện bằng cả database, đồng hồ, network và nhiều mock. Việc thay đổi một quy tắc nhỏ cũng dễ vô tình thay đổi thứ tự hiệu ứng.

Trong **Functional Programming**, cách tiếp cận *functional core – imperative shell* (lõi hàm – lớp ngoài mệnh lệnh) không yêu cầu xóa bỏ I/O. Thay vào đó, ta đặt **quyết định nghiệp vụ** trong các hàm chỉ nhận giá trị và trả giá trị mới; phần mã đọc, ghi, gọi hệ thống khác và điều phối retry được giữ tại **ranh giới hiệu ứng**.

Đây là bài **thực hành có hướng dẫn** của chương **Thực hành** trong module `FUNCTIONAL_PROGRAMMING`. Bạn sẽ biến một dịch vụ “gia hạn thuê bao” đang trộn lẫn trạng thái và tác dụng phụ thành một thiết kế có thể kiểm thử theo từng phần, đồng thời liên hệ với các kiến thức đã học: **pure function, immutable data, higher-order functions, composition, xử lý lỗi có kiểu, State/Result, đồng thời và các đánh đổi khi áp dụng phong cách hàm**.

Sau bài, bạn có thể:

1. Liệt kê nguồn tác dụng phụ và trạng thái ẩn trong một application service.
2. Xác định ranh giới giữa **đọc dữ liệu hiện tại**, **quyết định thuần** và **ghi kết quả**.
3. Chuyển phụ thuộc đồng hồ, giá chính sách và snapshot trạng thái thành input tường minh.
4. Thiết kế dữ liệu bất biến biểu diễn **quyết định được chấp nhận / bị từ chối**, thay vì thực hiện I/O trong phép tính.
5. Trả về **kế hoạch cập nhật và sự kiện thông báo dưới dạng dữ liệu**, không gửi mail trong lõi.
6. Viết một shell điều phối `load → decide → commit` và phản hồi đúng khi dữ liệu đã bị thay đổi đồng thời.
7. Hiểu vì sao cần **ghi outbox cùng transaction**, kiểm tra version và xử lý yêu cầu lặp bằng idempotency key.
8. Kiểm thử lõi bằng input/output, rồi kiểm thử shell bằng adapter giả có kiểm soát.
9. Refactor từng bước mà không vô tình đổi hợp đồng, lỗi hay thứ tự hiệu ứng.
10. Đánh giá khi nào kiến trúc này đáng dùng và khi nào nên giữ giải pháp đơn giản hơn.

> **Môi trường:** Mã minh họa sử dụng **Java 17+** với `record`, `sealed interface`, `Optional` và pattern matching cho `instanceof` đã ổn định ở Java 17. Chương trình hoàn chỉnh ở mục 19 không cần thư viện ngoài. Các ví dụ JUnit dùng **JUnit Jupiter 5** trong tệp kiểm thử riêng; phần này chỉ mô tả cách viết test, không tự chạy JUnit. Dịch vụ lưu trữ in-memory chỉ phục vụ học tập, **không phải transaction database hay hệ thống gửi mail production**.

## 1. Bối cảnh bài toán và hợp đồng nghiệp vụ

Giả sử hệ thống có tài khoản thuê bao với ngày hết hạn. Người dùng có thể gửi yêu cầu gia hạn thêm một số ngày và phải trả một khoản phí.

Một yêu cầu gồm:

```text
requestId  : mã duy nhất để chống xử lý lặp
accountId  : tài khoản cần gia hạn
extraDays  : số ngày gia hạn
```

Trạng thái thuê bao có:

```text
accountId  : mã tài khoản
expiresAt  : thời điểm hết hạn (Instant)
active     : trạng thái kích hoạt
version    : phiên bản trạng thái để phát hiện ghi cạnh tranh
```

Chính sách có `maxDays` và `feePerDayCents`. Trong ví dụ:

- Tài khoản phải tồn tại và đang hoạt động.
- Yêu cầu phải có hai mã không rỗng và `1 ≤ extraDays ≤ maxDays`.
- Không cho gia hạn khi `expiresAt` **đã trước** thời điểm `now`; nếu đúng bằng `now` thì vẫn được chấp nhận theo hợp đồng bài học.
- Ngày hết hạn mới bằng `expiresAt` hiện tại cộng `extraDays × 24 giờ` trên trục thời gian `Instant`.
- Phí bằng `extraDays × feePerDayCents`, đơn vị **cent**, không làm tròn số thực.
- Nếu phép tính ngày, phí hoặc tăng version vượt giới hạn kiểu, trả lỗi miền `OVERFLOW`.
- Cập nhật chỉ được ghi khi version trong kho vẫn bằng version đã dùng để ra quyết định.
- Một `requestId` chỉ được áp dụng một lần; gửi lại cùng yêu cầu được nhận lại **biên nhận cũ**, không tăng hạn lần thứ hai.
- Việc ghi thay đổi và ghi một sự kiện vào **outbox** phải cùng transaction; gửi thông báo thật diễn ra sau đó.

### 1.1. Định nghĩa thế nào là thành công

Ví dụ tại thời điểm cố định `2026-12-07T00:00:00Z`:

```text
Tài khoản : acc-1
Hết hạn cũ: 2026-12-20T00:00:00Z
Active     : true
Version    : 0

Yêu cầu   : req-1, acc-1, gia hạn 5 ngày
Chính sách: tối đa 30 ngày, 1.500 cent / ngày

Hết hạn mới = 2026-12-25T00:00:00Z
Phí          = 5 × 1.500 = 7.500 cent
Version mới  = 1
```

Đây là **oracle nghiệp vụ** cho các kiểm thử về sau. Đừng lấy kết quả từ implementation rồi tự tuyên bố đó là đáp án.

### 1.2. Những điều ví dụ không tự giải quyết

Chưa mô hình hóa thu tiền thật, quy tắc ngày làm việc theo timezone, luật thuế, quyền truy cập tài khoản hay xác thực yêu cầu từ HTTP. Những vấn đề này quan trọng trong sản phẩm, nhưng không được “ngụy trang” thành một phần của hàm thuần tính gia hạn.

## 2. Mã ban đầu: một phương thức làm mọi thứ

Xét phác thảo service mang phong cách dễ gặp trong hệ thống hiện có:

```java
// Mã trước refactor: minh họa anti-pattern,
// không phải chương trình Java độc lập.
public RenewalReceipt renew(RenewalRequest req) {
    log.info("Renewal {}", req.requestId());

    SubscriptionEntity entity =
        subscriptionRepository.findByAccountId(req.accountId());

    if (entity == null || !entity.isActive()) {
        throw new BusinessException("Không thể gia hạn");
    }

    if (Instant.now().isAfter(entity.getExpiresAt())) {
        throw new BusinessException("Đã hết hạn");
    }

    int maxDays = config.getMaxRenewalDays();
    long dailyFee = priceClient.getDailyFee(req.accountId());

    if (req.extraDays() <= 0 || req.extraDays() > maxDays) {
        throw new BusinessException("Số ngày không hợp lệ");
    }

    entity.setExpiresAt(
        entity.getExpiresAt().plus(req.extraDays(), ChronoUnit.DAYS)
    );
    entity.setVersion(entity.getVersion() + 1);

    subscriptionRepository.save(entity);

    long fee = req.extraDays() * dailyFee;
    emailClient.sendRenewed(req.accountId(), entity.getExpiresAt());

    return new RenewalReceipt(req.requestId(), fee);
}
```

Đây là ví dụ để **phân tích**, không giả định từng lỗi của nó đều xảy ra trong một framework cụ thể.

### 2.1. Vì sao khó kiểm thử?

Để kiểm tra “gia hạn 5 ngày cho ra đúng hạn mới”, test có thể phải dựng:

- Repository trả đúng `SubscriptionEntity`.
- Config chứa số ngày tối đa.
- Price client trả phí một ngày.
- Đồng hồ ở thời điểm không bị hết hạn.
- Thao tác save.
- Email client không gửi mail thật.
- Logger/các dependency khác.

Một lỗi ở `ChronoUnit.DAYS`, phép nhân hoặc kiểm tra thời điểm có thể bị che bởi việc dàn dựng I/O.

### 2.2. Các rủi ro khác

- `Instant.now()` làm thời gian thành phụ thuộc ngầm.
- `entity.set...` sửa object mà repository hoặc cache khác có thể giữ.
- `getVersion() + 1` có thể overflow hoặc không phải cập nhật đồng thời có điều kiện.
- `extraDays * dailyFee` có thể overflow im lặng nếu dùng phép nhân thường.
- `save` rồi gửi email có thể gửi trùng khi client retry; email lỗi sau save tạo trạng thái “đã lưu nhưng chưa thông báo”.
- Hai request khác nhau có thể cùng đọc version cũ và ghi đè nếu thiếu optimistic concurrency.
- Một yêu cầu gửi lại với cùng `requestId` có thể gia hạn **hai lần**.

**Điểm mấu chốt:** refactor không chỉ là thay `for` bằng `map`. Ta phải **cô lập các quyết định và biểu diễn thứ tự hiệu ứng bằng hợp đồng rõ ràng**.

## 3. Bước 1 — Lập bản đồ hiệu ứng của dịch vụ

Trước khi sửa code, hãy đánh dấu từng hành động:

| Hành động | Pure? | Phần nên sở hữu |
| --- | --- | --- |
| Đọc `request.accountId` từ value object ổn định | Có, theo hợp đồng value | Core hoặc boundary |
| Truy vấn subscription từ DB | Không | Shell |
| Đọc policy/config có thể đổi | Không nếu đọc trực tiếp | Shell chụp snapshot |
| Lấy `Instant.now()` | Không | Shell |
| Kiểm tra `extraDays ≤ maxDays` | Có | Core |
| Tính hạn mới từ `expiresAt`, `days` | Có với input hợp lệ | Core |
| Tính tiền và kiểm soát overflow | Có | Core |
| Tạo record trạng thái mới | Có trong mô hình giá trị | Core |
| Tạo dữ liệu sự kiện “cần thông báo” | Có | Core |
| Ghi DB có kiểm tra version | Không | Shell/adapter |
| Ghi outbox trong DB transaction | Không | Shell/adapter |
| Thực sự gửi mail | Không | Dispatcher/adapter |
| Ghi log, metric, trace | Không | Shell/observability |

### 3.1. Đọc dữ liệu khác với quyết định trên dữ liệu

`repo.load(accountId)` là thao tác phụ thuộc hệ thống. Nhưng **xác định thuê bao có còn hiệu lực tại thời điểm đã cho** là một phép tính trên giá trị:

```java
static boolean isExpired(Instant expiresAt, Instant now) {
    return expiresAt.isBefore(now);
}
```

Việc truyền `now` vào hàm giúp test được ba mốc **trước, bằng, sau** mà không phải đợi đồng hồ.

### 3.2. Không chỉ liệt kê “có I/O”

Cần ghi thêm:

- **Đầu vào của hiệu ứng:** accountId, idempotency key, version dự kiến.
- **Đầu ra và lỗi:** không tìm thấy, conflict, timeout, duplicate.
- **Thời điểm:** hiệu ứng xảy ra trước/sau bước nào.
- **Tính nguyên tử:** những thay đổi nào phải commit cùng nhau.
- **Khả năng lặp:** retry có tạo hiệu ứng trùng không?

Đây là những thông tin shell cần bảo vệ sau refactor.

## 4. Bước 2 — Vẽ ranh giới functional core – imperative shell

Đặt một ranh giới rõ ràng:

```mermaid
flowchart TD
    A["HTTP / Job: RenewalRequest"] --> B["Shell: kiểm tra boundary & idempotency"]
    B --> C["Shell: load Subscription snapshot / Clock / Policy"]
    C --> D["Core: decide(request, snapshot, now, policy)"]
    D --> E{"Decision"}
    E -->|Rejected| R["Shell: trả lỗi miền"]
    E -->|Accepted| P["Plan: next state + receipt + outbox event"]
    P --> T["Shell: atomic commit if version matches"]
    T -->|Conflict| X["Shell: xử lý xung đột"]
    T -->|Committed / Duplicate| S["Shell: trả biên nhận"]
    T --> O["DB outbox"]
    O --> M["Worker: gửi thông báo và đánh dấu đã gửi"]
```

Nhìn theo dữ liệu:

```text
Core:
  (Request, Optional<Subscription>, Instant, Policy)
      -> Decision

Decision:
  Rejected(ErrorCode)
  Accepted(Plan)

Plan:
  expectedVersion
  updatedSubscription
  renewalReceipt
  notificationEvent
```

**Core chỉ tạo các giá trị.** Core không gọi repository, không có field `Clock`, không gửi email và không tự commit.

### 4.1. Không biến “Command data” thành tác dụng phụ

Một `NotificationEvent` như `("renewal:req-1", "acc-1", newExpiry)` là một giá trị mô tả ý định; việc **tạo** nó thuần trong mô hình giá trị.

Ngược lại, gọi `emailClient.send(event)` là hiệu ứng I/O. Cách tách này giúp quyết định nghiệp vụ có thể được kiểm tra mà không cần gửi email.

### 4.2. Shell không cần phải là một phương thức khổng lồ

Shell vẫn có thể chia thành adapter, transaction boundary, dispatcher, retry coordinator và logging middleware. “Imperative shell” là **vai trò quản lý hiệu ứng**, không bắt buộc là một class duy nhất.

## 5. Bước 3 — Thiết kế các kiểu giá trị bất biến

Dùng Java 17 `record`:

```java
record RenewalRequest(
    String requestId,
    String accountId,
    int extraDays
) {}

record Subscription(
    String accountId,
    Instant expiresAt,
    boolean active,
    long version
) {}

record Policy(
    int maxDays,
    long feePerDayCents
) {}

record Receipt(
    String requestId,
    String accountId,
    int extraDays,
    Instant newExpiry,
    long feeCents
) {}
```

Một `record` có các component được giữ dưới dạng field final, có `equals`/`hashCode` dựa trên giá trị và accessor rõ. Tuy nhiên, **record không tự làm các object lồng bất biến sâu**: nếu component là `List` mutable, cần defensive copy.

Ví dụ bài này chỉ có `String`, `Instant`, `int`, `long` và boolean; các giá trị trên phù hợp để dùng làm snapshot.

### 5.1. Record khác entity ORM

Một entity JPA/Hibernate có thể có lifecycle, proxy, lazy loading và mutable collection. **Không tự dùng entity ORM làm dữ liệu thuần** nếu accessor có I/O hoặc object tiếp tục bị thay đổi bởi persistence context.

Tại ranh giới shell, chuyển entity thành `Subscription` snapshot với các giá trị cần thiết. Khi commit, adapter chuyển `Plan` thành câu lệnh cập nhật có điều kiện.

### 5.2. Thực thi kiểm tra invariant ở đâu?

- Dữ liệu thô từ HTTP/JSON phải được parse và validate shape ở boundary.
- Các record nội bộ có thể dùng compact constructor từ chối null, version âm hoặc policy cấu hình sai.
- Core kiểm tra quy tắc nghiệp vụ như số ngày, active/expired và overflow.
- Adapter kiểm tra invariant persistence và điều kiện version ở điểm commit.

Không cần ép mọi lỗi về một nguồn duy nhất, nhưng phải **nêu rõ loại lỗi nào do tầng nào chịu trách nhiệm**.

## 6. Bước 4 — Thiết kế lỗi dưới dạng giá trị

Một lựa chọn của Java 17:

```java
enum ErrorCode {
    INVALID_REQUEST,
    NOT_FOUND,
    INACTIVE,
    EXPIRED,
    OVERFLOW,
    CONCURRENT_MODIFICATION,
    IDEMPOTENCY_CONFLICT
}

sealed interface Decision permits Accepted, Rejected {}

record Rejected(ErrorCode code) implements Decision {}

record Accepted(Plan plan) implements Decision {}
```

Trong ví dụ `Plan` là một record chứa dữ liệu trạng thái mới, biên nhận và thông báo dự kiến.

### 6.1. Tại sao không trả `null`?

`null` không phân biệt:

- Không tìm thấy thuê bao.
- Thuê bao ngừng hoạt động.
- Yêu cầu vượt số ngày tối đa.
- Không thể tính phí do overflow.

`Rejected(ErrorCode.EXPIRED)` là một đầu ra có ý nghĩa rõ. Test có thể so `equals` với expected và caller biết chính xác cần phản hồi gì.

### 6.2. Exception vẫn có vai trò

Ném exception có thể phù hợp cho **programmer error**, vi phạm contract bất ngờ hoặc lỗi infrastructure. Nhưng không nên dùng `catch (Exception e) { return REJECTED; }` để nuốt timeout DB như một lỗi nghiệp vụ “không đủ điều kiện”.

Trong bài, các nhánh lỗi **dự kiến** được mô hình hóa bằng kiểu; những lỗi adapter không thể xử lý trong phạm vi demo vẫn cần được xem là lỗi của shell.

## 7. Bước 5 — Viết chữ ký của pure core trước khi viết thân hàm

Chữ ký chủ chốt:

```java
static Decision decide(
    RenewalRequest request,
    Optional<Subscription> snapshot,
    Instant now,
    Policy policy
) {
    // Pure domain decision.
}
```

Chú ý **không có**:

```text
Repository
EmailClient
Clock
Logger
HTTP client
@Transactional
mutable global cache
```

Thay vì tự đọc tài nguyên, core nhận **giá trị đã đọc**. Vì thế:

```text
request + snapshot + now + policy
          ↓
       decide
          ↓
Rejected hoặc Accepted(Plan)
```

Đây là một phép biến đổi mà test có thể kiểm tra trên input được tạo trong bộ nhớ.

### 7.1. Tiền điều kiện và hợp đồng

Đầu vào là các record/Optional hợp lệ về cấu trúc, không null. Với request có mã rỗng hoặc ngày không hợp lệ, core trả `INVALID_REQUEST`.

Nếu `snapshot` rỗng, trả `NOT_FOUND`. Nếu snapshot có accountId khác yêu cầu, đây là dữ liệu mâu thuẫn với hợp đồng lookup; trong ví dụ ta trả `INVALID_REQUEST` theo chính sách từ chối an toàn, thay vì vô tình gia hạn nhầm tài khoản.

### 7.2. Điều kiện thời gian

```java
if (subscription.expiresAt().isBefore(now)) {
    return new Rejected(ErrorCode.EXPIRED);
}
```

Đúng bằng `now` vẫn được chấp nhận. Đừng đổi thành `!expiresAt.isAfter(now)` mà không cập nhật hợp đồng, bởi biểu thức sau cũng từ chối đúng mốc.

### 7.3. Kiểm soát tràn số

```java
long fee = Math.multiplyExact(
    policy.feePerDayCents(),
    (long) request.extraDays()
);

long nextVersion = Math.addExact(
    subscription.version(), 1L
);

Instant nextExpiry = subscription.expiresAt().plus(
    request.extraDays(),
    ChronoUnit.DAYS
);
```

Nếu phép tính số hoặc ngày không biểu diễn được, core trả `OVERFLOW`. Không âm thầm chấp nhận giá âm do `long` overflow. Với sản phẩm dùng ngày lịch thay vì 24 giờ UTC, cần quy tắc timezone riêng; **Instant cộng DAYS trong demo mang nghĩa khoảng thời gian**, không xử lý lịch địa phương.

## 8. Bước 6 — Core trả kế hoạch thay đổi, không thực thi thay đổi

Khi chấp nhận, core xây:

```java
record NotificationEvent(
    String eventId,
    String accountId,
    Instant newExpiry,
    long feeCents
) {}

record Plan(
    long expectedVersion,
    Subscription nextSubscription,
    Receipt receipt,
    NotificationEvent notification
) {}
```

Ví dụ quyết định:

```text
Accepted(
  expectedVersion = 0,
  nextSubscription = Subscription(acc-1, 2026-12-25, true, 1),
  receipt          = Receipt(req-1, acc-1, 5, ..., 7500),
  notification     = NotificationEvent(renewal:req-1, ...)
)
```

Thực thể `Plan` không có method `save()`, `chargeCard()` hoặc `sendEmail()`. Nó là **dữ liệu mô tả trạng thái mong muốn**.

### 8.1. Vì sao cần `expectedVersion`?

Snapshot có `version = 0` tại lúc quyết định. Nếu request khác đã ghi version 1 trước, kế hoạch này **không còn an toàn để áp dụng**. Adapter phải kiểm tra điều kiện:

```text
UPDATE subscription
SET expires_at = :newExpiry, version = 1
WHERE account_id = :id AND version = 0
```

Nếu số dòng cập nhật bằng 0, phải coi là **xung đột** hoặc dữ liệu đã đổi; không ghi đè bằng last-write-wins.

### 8.2. Vì sao cần biên nhận và event trong cùng Plan?

Biên nhận mô tả **kết quả của yêu cầu đã được chấp nhận**; event mô tả **thông báo cần gửi** sau khi commit. Cả hai phải phù hợp với cùng snapshot và chính sách đã dùng.

Khi core tạo chúng cùng lúc, test dễ kiểm tra tính nhất quán:

```text
receipt.newExpiry == nextSubscription.expiresAt
event.newExpiry   == receipt.newExpiry
receipt.feeCents  == event.feeCents
```

## 9. Bước 7 — Shell lấy nguồn dữ liệu thật và gọi core

Vai trò shell:

1. Kiểm tra input boundary hợp lệ.
2. Kiểm tra biên nhận cũ theo `requestId` để hỗ trợ retry.
3. Load subscription snapshot.
4. Lấy thời điểm từ `Clock` đã inject.
5. Gọi `decide`.
6. Nếu từ chối, trả mã lỗi mà **không commit**.
7. Nếu chấp nhận, gửi `Plan` cho kho lưu trữ thực thi **commit có kiểm tra version**.
8. Trả kết quả `Committed`, `Duplicate` hoặc `Conflict`.
9. Không gửi mail trực tiếp trong lời gọi đang thay đổi DB.

Các dependency được biểu diễn thành cổng (*ports*):

```java
interface RenewalStore {
    Optional<Subscription> load(String accountId);
    Optional<Receipt> findReceipt(String requestId);
    CommitOutcome commit(Plan plan);
}
```

`Clock` là dependency của shell, **không** của core.

### 9.1. Ports khác với mock-heavy architecture

Một interface chỉ có giá trị khi nó **chuyển một hiệu ứng thực** ra ngoài hoặc giúp định nghĩa contract. Không nhất thiết tạo interface cho phép nhân, phép so sánh ngày hay mỗi helper pure.

### 9.2. Injection phải làm phụ thuộc rõ hơn

```java
RenewalService service =
    new RenewalService(store, clock, policy);
```

Từ constructor, người đọc biết service cần kho, đồng hồ và policy. Nếu policy thay đổi giữa các request, shell có thể **lấy snapshot policy tại đầu mỗi request**; ví dụ demo cố định policy trong constructor để tập trung vào tính thuần.

## 10. Bước 8 — Idempotency: retry cùng yêu cầu không áp dụng hai lần

Khi client không nhận được response, họ có thể gửi lại request dù lần trước đã commit thành công. Nếu service gia hạn mỗi lần gọi, hệ thống có thể kéo dài hạn và tính phí hai lần.

Quy tắc đề xuất:

```text
requestId=req-1 + accountId=acc-1 + days=5
  lần đầu   → commit một lần, trả Receipt R
  gửi lại   → không commit lại, trả cùng Receipt R

requestId=req-1 nhưng accountId/days khác
  → IDEMPOTENCY_CONFLICT
```

### 10.1. Kiểm tra trước khi quyết định

Shell có thể gọi:

```java
Optional<Receipt> prior =
    store.findReceipt(request.requestId());
```

Nếu tìm thấy và payload khớp, trả prior. Nếu không khớp, từ chối sử dụng lại id.

**Nhưng kiểm tra trước không đủ**: hai request song song có thể cùng thấy “chưa có receipt”. Vì vậy, **commit cũng phải kiểm tra duy nhất `requestId` một cách nguyên tử**.

### 10.2. Key cần phạm vi duy nhất rõ

Ví dụ dùng `requestId` duy nhất toàn hệ thống. Hệ thống thật có thể dùng khóa ghép `(tenantId, requestId)`, thời hạn lưu idempotency record và fingerprint/hash canonical payload.

Nếu có các field khác ảnh hưởng tới quyết định như currency, product hoặc fee policy được cung cấp bởi client, phép so khớp idempotency phải xem xét chúng theo hợp đồng. Không chỉ so requestId mà bỏ qua payload khác.

### 10.3. Khác biệt giữa retry và yêu cầu mới

Hai request có `requestId` khác nhau nhưng cùng accountId và extraDays là **hai lệnh độc lập** theo mô hình hiện tại. Nếu nghiệp vụ muốn không cho gia hạn liên tiếp, phải thêm quy tắc riêng. **Idempotency** không mặc định là cơ chế chống mọi thao tác trùng về ý nghĩa.

## 11. Bước 9 — Optimistic concurrency: không ghi dựa trên snapshot cũ

Đây là tình huống cạnh tranh:

```text
Thời điểm t0: Account A, expiresAt=20/12, version=0

Request X: đọc version=0
Request Y: đọc version=0

X tính nextExpiry=25/12, expectedVersion=0
Y tính nextExpiry=27/12, expectedVersion=0

X commit: version 0 → 1, thành công
Y commit: expected 0 nhưng current 1, CONFLICT
```

Nếu kho chỉ dùng `save(entity)` mà không có điều kiện version, Y có thể ghi đè thay đổi của X.

### 11.1. Core không tự khóa dữ liệu

`decide` chỉ biết snapshot. Nó không thể bảo đảm snapshot còn mới ở lúc commit; đây là việc của **transaction/adapter**.

### 11.2. Không retry vô hạn bên trong pure core

Khi version conflict, shell có thể:

- Trả lỗi yêu cầu client thử lại.
- Hoặc load snapshot mới và gọi `decide` lại theo chính sách retry giới hạn.

Nếu retry, phải tính lại theo **snapshot mới và thời điểm/policy đã định nghĩa**, không “commit cưỡng bức” Plan cũ. Với thanh toán thật hoặc hiệu ứng khác, cần cân nhắc thứ tự retry kỹ hơn.

### 11.3. Một phép cập nhật version không bảo vệ mọi invariant hệ thống

Nếu invariant liên quan **nhiều bảng hoặc nhiều tài khoản**, chỉ kiểm tra version của một bản ghi có thể chưa đủ. Cần transaction, unique constraint, check constraint, isolation hoặc thiết kế dữ liệu phù hợp.

## 12. Bước 10 — Outbox: commit rồi thông báo theo cơ chế tách rời

Lỗi hay gặp:

```text
1. UPDATE subscription thành công
2. Gửi email thất bại
3. Client retry toàn bộ yêu cầu
4. Subscription bị gia hạn một lần nữa
```

Một cách tránh lỗi này là **transactional outbox**:

```text
Trong MỘT transaction DB:
  - Cập nhật subscription nếu version khớp
  - Ghi Receipt theo requestId duy nhất
  - Ghi NotificationEvent vào bảng outbox

Sau khi COMMIT:
  - Worker lấy event chưa gửi
  - Gọi Mail API
  - Đánh dấu đã gửi
```

### 12.1. Đúng giới hạn bảo đảm

Outbox làm cho **trạng thái nghiệp vụ** và **ý định phát thông báo** có thể commit cùng nhau. Nó **không tự tạo “exactly once delivery”**: nếu worker gửi mail thành công rồi crash trước khi đánh dấu đã gửi, nó có thể gửi lại.

Với tích hợp quan trọng, cần:

- Event ID ổn định.
- Consumer/provider hỗ trợ idempotency hoặc deduplication nếu có.
- Retry có backoff, số lần thử và dead-letter handling.
- Quan sát backlog, lỗi vận chuyển và tình trạng event.
- Cơ chế claim/lock để nhiều dispatcher không xử lý bừa cùng event.

### 12.2. Vì sao tạo event trong core vẫn thuần?

Core trả:

```java
new NotificationEvent(
    "renewal:" + request.requestId(),
    request.accountId(),
    newExpiry,
    feeCents
)
```

Không có mail nào được gửi khi dòng code đó chạy. Chỉ khi dispatcher gọi `mail.send(event)` thì **hiệu ứng thật** xuất hiện.

### 12.3. Adapter in-memory là mô hình minh họa

Chương trình cuối bài dùng `synchronized` trên một kho in-memory để minh họa commit nguyên tử **trong cùng một tiến trình**. Nó không thể thay thế database transaction khi nhiều instance service chạy trên nhiều máy, và không bền vững qua restart.

## 13. Bước 11 — Đưa thời gian, cấu hình và tính ngẫu nhiên ra ranh giới

Trong mã trước refactor:

```java
if (Instant.now().isAfter(entity.getExpiresAt())) {
    ...
}
```

Test ở thời điểm ranh giới dễ không ổn định. Sau refactor:

```java
Instant now = clock.instant();       // Shell
Decision d = decide(req, snapshot, now, policy); // Core
```

Trong test:

```java
Instant fixed = Instant.parse("2026-12-07T00:00:00Z");
Clock clock = Clock.fixed(fixed, ZoneOffset.UTC);
```

Kết quả của core được xác định từ `now` được truyền vào, không phụ thuộc vào máy test chạy lúc nào.

### 13.1. Thời gian ở đâu cũng phải có đơn vị nghĩa

`Instant` là điểm thời gian UTC. Cộng `ChronoUnit.DAYS` trong demo tương ứng các khoảng 24 giờ. Nếu nghiệp vụ nói “ngày lịch tại múi giờ Việt Nam” hay “hết hạn lúc 23:59 địa phương”, cần mô hình với `LocalDate`/`ZonedDateTime` và `ZoneId` tường minh, kiểm tra daylight saving ở vùng liên quan.

### 13.2. Chính sách là input, không phải singleton ngầm

`Policy(30, 1_500)` được inject vào shell. Đổi giá theo người dùng/khuyến mại phải chọn snapshot policy tại boundary rồi truyền vào core. Không để core tự gọi một service giá có thể đổi trong lúc tính.

### 13.3. Mã yêu cầu ngẫu nhiên có thể sinh ở lớp ngoài

Demo nhận `requestId` từ client. Nếu backend tạo ID, việc gọi generator/UUID nên diễn ra ở boundary. Trong core, dùng **ID đã biết** để tạo event key ổn định, không gọi `UUID.randomUUID()` bên trong.

## 14. Bước 12 — Kiểm thử pure core trước khi kiểm thử hạ tầng

Một test pure core có dạng:

```java
var request = new RenewalRequest("req-1", "acc-1", 5);

var snapshot = Optional.of(
    new Subscription(
        "acc-1",
        Instant.parse("2026-12-20T00:00:00Z"),
        true,
        0L
    )
);

var now = Instant.parse("2026-12-07T00:00:00Z");
var policy = new Policy(30, 1_500L);

Decision actual = decide(request, snapshot, now, policy);
```

Expected phải được tính theo hợp đồng:

```text
Accepted:
  expectedVersion = 0
  nextSubscription.version = 1
  nextSubscription.expiresAt = 2026-12-25T00:00:00Z
  receipt.feeCents = 7500
  notification.eventId = renewal:req-1
```

**Không cần tạo database, Clock hay email client để kiểm tra những giá trị này.**

### 14.1. Bảng test quan trọng

| Input / Trạng thái | Expected |
| --- | --- |
| Yêu cầu 5 ngày, tài khoản active và chưa hết hạn | `Accepted(Plan)` |
| `extraDays = 0` | `Rejected(INVALID_REQUEST)` |
| `extraDays > maxDays` | `Rejected(INVALID_REQUEST)` |
| `accountId` rỗng | `Rejected(INVALID_REQUEST)` |
| Snapshot không có | `Rejected(NOT_FOUND)` |
| Subscription `active=false` | `Rejected(INACTIVE)` |
| `expiresAt < now` | `Rejected(EXPIRED)` |
| `expiresAt == now` | Chấp nhận nếu các điều kiện còn lại hợp lệ |
| `feePerDay × days` vượt `long` | `Rejected(OVERFLOW)` |
| `version == Long.MAX_VALUE` | `Rejected(OVERFLOW)` |

### 14.2. Test non-interference

Với input là record bất biến:

```java
Subscription before = snapshot.orElseThrow();
Decision decision = decide(request, snapshot, now, policy);

if (!snapshot.orElseThrow().equals(before)) {
    throw new AssertionError("Core đã thay đổi snapshot");
}
```

Test này minh họa cách bảo đảm **core trả record mới**, không sửa entity đã load. Với mutable nested collection, cần kiểm tra defensive copy ở tầng tương ứng.

### 14.3. Tính xác định và ngoại lệ

Có thể gọi `decide` hai lần với **cùng các giá trị** và so quyết định theo `equals`. Nhưng một lần test như vậy không tự chứng minh pure tuyệt đối; cần kiểm tra implementation không đọc trạng thái ngoài hoặc gọi callbacks có hiệu ứng.

## 15. Bước 13 — Kiểm thử shell với adapter giả

Shell cần test các câu hỏi khác với core:

- Nó có load dữ liệu đúng accountId không?
- Nó có lấy `Clock` một lần và truyền đúng thời điểm không?
- Nó có **không commit** nếu core từ chối không?
- Nó xử lý duplicate requestId mà **không thay đổi version** chứ?
- Khi commit báo version conflict, nó có trả `CONCURRENT_MODIFICATION` không?
- Khi commit thành công, **receipt và outbox** có được ghi đúng không?
- Event có chỉ được dispatch sau commit không?

Một fake store đơn giản bằng Map là đủ để kiểm tra orchestration ở mức unit/contract. Tuy nhiên, fake **không chứng minh database thật transaction đúng**.

### 15.1. Đừng mock phép toán thuần

Không cần:

```java
when(calculator.multiply(5, 1500)).thenReturn(7500L);
```

nếu `Math.multiplyExact` và luật phí đã nằm trong core. Mock chúng làm test phụ thuộc implementation và không bảo vệ được phép tính thật.

### 15.2. Tách test orchestration và test storage

- **Unit core:** kiểm tra `decide`.
- **Unit shell:** dùng fake store, fixed clock và fake mail/outbox.
- **Integration storage:** dùng database thực/testcontainer phù hợp để kiểm tra unique key, transaction, CAS và rollback.
- **Integration delivery:** kiểm tra provider, retry, timeout và idempotency ở boundary.
- **Load/concurrency:** chạy nhiều request tranh chấp để xác nhận invariant.

Mỗi loại test trả lời một câu hỏi khác nhau; đừng gọi tất cả là “unit test”.

## 16. Bước 14 — Tái cấu trúc từng phần, không đổi cả hành vi và cấu trúc một lần

Một lộ trình PR phù hợp:

| PR | Thay đổi | Bằng chứng an toàn |
| --- | --- | --- |
| 0 | Viết characterization tests cho service cũ | Hợp đồng được ghi lại |
| 1 | Tạo `RenewalRequest`/`Subscription` snapshot bất biến | Mapping và null/alias tests |
| 2 | Tách `Policy`, `now` khỏi việc đọc config/clock | Tests trên mốc thời gian |
| 3 | Tách `decide` trả `Decision`/`Plan` | Unit tests pure core |
| 4 | Giữ shell cũ, dùng Plan để thực hiện save | Integration tests không hồi quy |
| 5 | Thêm commit có version và idempotency | Concurrency/duplicate tests |
| 6 | Ghi outbox cùng transaction, dispatcher gửi sau | Failure/retry tests |
| 7 | Thêm metric/trace và loại bỏ nhánh cũ | So sánh hành vi trước/sau |

### 16.1. Tránh một lỗi khi refactor

Nếu code cũ cho phép gia hạn tài khoản đã hết hạn nhưng code mới cấm, bạn đang **đổi nghiệp vụ** chứ không chỉ refactor. Điều này có thể là thay đổi cần thiết, nhưng nên có yêu cầu và test riêng; không lén gộp vào PR thay cấu trúc.

### 16.2. Baseline phải ghi cả hành vi không mong muốn

Characterization tests có thể mô tả hành vi cũ để biết đã thay gì, kể cả bug. Sau đó cần phân biệt:

- **Hành vi phải bảo toàn** vì là hợp đồng.
- **Hành vi sai cần sửa** theo ticket và test mới.
- **Hành vi chưa xác định** cần xác nhận với người phụ trách miền.

Không cố giữ mọi bug chỉ vì test đã ghi nhận chúng.

### 16.3. Nếu có I/O, cần kế hoạch rollback

Thêm constraint, bảng outbox hoặc thay transaction boundary có thể cần migration, feature flag và khả năng rollback dữ liệu/triển khai. Một refactor pure core có thể đơn giản; **refactor tác dụng phụ thật thường có rủi ro vận hành**.

## 17. Bước 15 — Ranh giới transaction là vấn đề nghiệp vụ, không chỉ kỹ thuật

Bài học dễ bị hiểu sai nếu nghĩ rằng “đã có pure core nên hệ thống an toàn”. Không phải vậy.

### 17.1. Core có thể ra quyết định đúng trên snapshot cũ

Hai request cùng load version 0, mỗi core trả một Plan đúng theo input. Chỉ khi shell commit, hệ thống mới biết Plan nào **còn hợp lệ**.

### 17.2. Outbox có thể bảo đảm ý định, không bảo đảm gửi một lần

Nếu transaction đã ghi outbox, sau đó dispatcher crash, thông báo vẫn còn để gửi lại. Nếu crash **sau gửi nhưng trước ack**, thông báo có thể gửi hai lần. Consumer có thể cần dedup theo event ID; không gắn nhãn “exactly once” cho cơ chế này.

### 17.3. Thanh toán tiền thật cần thiết kế khác sâu hơn

Trong bài, `feeCents` là **kết quả tính phí**, không phải giao dịch thu tiền. Nếu nghiệp vụ cần charge card:

- Không charge trực tiếp từ pure core.
- Cần idempotency ở payment provider.
- Cần mô hình transaction/saga hoặc trạng thái chờ rõ.
- Phải phân biệt “đã chấp nhận yêu cầu” và “đã thu tiền”.
- Cần xử lý lỗi chuyển trạng thái và refund/compensation nếu phù hợp.

Không nên sao chép demo rồi gọi `payment.charge()` giữa `load` và `commit` như thể một giao dịch DB duy nhất có thể rollback network.

## 18. Bước 16 — Các yêu cầu chất lượng trước khi chạy demo

Trước khi đọc mã đầy đủ ở mục 19, tự kiểm tra các quyết định:

- **Sự kiện phát đi có mã xác định** từ requestId, không sinh UUID mới cho mỗi retry.
- **Duplicate** không thay đổi ngày hết hạn/version và không ghi thêm event.
- **Yêu cầu dùng lại cùng ID nhưng payload khác** bị từ chối.
- **Conflict** được phát hiện ở commit, không bị che bằng last-write-wins.
- **Core không đọc clock, DB hoặc mail**.
- **Policy** được cung cấp thành giá trị, với giới hạn hợp lệ.
- **Ghi outbox nằm trong commit**; dispatch là bước khác.
- **Lỗi ngoài miền** được thể hiện thành `Rejected`; lỗi infra không bị gọi nhầm lỗi miền.
- **Các record snapshot** không chứa list mutable bên trong.
- **Test** bao gồm ca trước/bằng/sau hạn, overflow, tính xác định và không sửa input.

Nếu một điểm trong danh sách chưa đúng, ưu tiên sửa **hợp đồng và test** trước khi đánh giá hiệu năng hay độ “functional” của cú pháp.

## 19. Chương trình Java 17+ hoàn chỉnh: từ quyết định thuần đến shell có hiệu ứng

Lưu toàn bộ mã dưới đây vào tệp `RenewalRefactorDemo.java`. Chương trình chỉ dùng JDK 17+, mô phỏng storage, đồng hồ cố định và mail dispatcher trong một tiến trình. Các kiểm tra trong `main` ném `AssertionError` khi phát hiện sai và **không tự gửi email thật**.

```java
import java.time.Clock;
import java.time.DateTimeException;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public class RenewalRefactorDemo {

    enum ErrorCode {
        INVALID_REQUEST,
        NOT_FOUND,
        INACTIVE,
        EXPIRED,
        OVERFLOW,
        CONCURRENT_MODIFICATION,
        IDEMPOTENCY_CONFLICT
    }

    record RenewalRequest(
        String requestId,
        String accountId,
        int extraDays
    ) {
        RenewalRequest {
            Objects.requireNonNull(requestId, "requestId");
            Objects.requireNonNull(accountId, "accountId");
        }
    }

    record Subscription(
        String accountId,
        Instant expiresAt,
        boolean active,
        long version
    ) {
        Subscription {
            Objects.requireNonNull(accountId, "accountId");
            Objects.requireNonNull(expiresAt, "expiresAt");

            if (accountId.isBlank() || version < 0) {
                throw new IllegalArgumentException(
                    "Snapshot không hợp lệ"
                );
            }
        }
    }

    record Policy(
        int maxDays,
        long feePerDayCents
    ) {
        Policy {
            if (maxDays <= 0 || feePerDayCents < 0) {
                throw new IllegalArgumentException(
                    "Cấu hình chính sách không hợp lệ"
                );
            }
        }
    }

    record Receipt(
        String requestId,
        String accountId,
        int extraDays,
        Instant newExpiry,
        long feeCents
    ) {}

    record NotificationEvent(
        String eventId,
        String accountId,
        Instant newExpiry,
        long feeCents
    ) {}

    record Plan(
        long expectedVersion,
        Subscription nextSubscription,
        Receipt receipt,
        NotificationEvent notification
    ) {}

    sealed interface Decision permits Rejected, Accepted {}

    record Rejected(ErrorCode code) implements Decision {}

    record Accepted(Plan plan) implements Decision {}

    // Pure validation: không đọc I/O, thời gian hoặc state ngoài.
    static Optional<ErrorCode> validateRequest(
        RenewalRequest request,
        Policy policy
    ) {
        Objects.requireNonNull(request, "request");
        Objects.requireNonNull(policy, "policy");

        if (request.requestId().isBlank()
            || request.accountId().isBlank()
            || request.extraDays() <= 0
            || request.extraDays() > policy.maxDays()) {
            return Optional.of(ErrorCode.INVALID_REQUEST);
        }

        return Optional.empty();
    }

    // Functional core: từ các giá trị đã biết
    // ra quyết định và kế hoạch; không thực hiện hiệu ứng.
    static Decision decide(
        RenewalRequest request,
        Optional<Subscription> snapshot,
        Instant now,
        Policy policy
    ) {
        Objects.requireNonNull(snapshot, "snapshot");
        Objects.requireNonNull(now, "now");

        if (validateRequest(request, policy).isPresent()) {
            return new Rejected(ErrorCode.INVALID_REQUEST);
        }

        if (snapshot.isEmpty()) {
            return new Rejected(ErrorCode.NOT_FOUND);
        }

        Subscription before = snapshot.orElseThrow();

        if (!before.accountId().equals(request.accountId())) {
            return new Rejected(ErrorCode.INVALID_REQUEST);
        }

        if (!before.active()) {
            return new Rejected(ErrorCode.INACTIVE);
        }

        if (before.expiresAt().isBefore(now)) {
            return new Rejected(ErrorCode.EXPIRED);
        }

        final Instant nextExpiry;
        final long fee;
        final long nextVersion;

        try {
            nextExpiry = before.expiresAt().plus(
                request.extraDays(),
                ChronoUnit.DAYS
            );

            fee = Math.multiplyExact(
                policy.feePerDayCents(),
                (long) request.extraDays()
            );

            nextVersion = Math.addExact(
                before.version(), 1L
            );
        } catch (ArithmeticException | DateTimeException error) {
            return new Rejected(ErrorCode.OVERFLOW);
        }

        Subscription after = new Subscription(
            before.accountId(),
            nextExpiry,
            before.active(),
            nextVersion
        );

        Receipt receipt = new Receipt(
            request.requestId(),
            request.accountId(),
            request.extraDays(),
            nextExpiry,
            fee
        );

        NotificationEvent event = new NotificationEvent(
            "renewal:" + request.requestId(),
            request.accountId(),
            nextExpiry,
            fee
        );

        return new Accepted(
            new Plan(
                before.version(),
                after,
                receipt,
                event
            )
        );
    }

    static boolean sameRequest(
        Receipt prior,
        RenewalRequest request
    ) {
        return prior.requestId().equals(request.requestId())
            && prior.accountId().equals(request.accountId())
            && prior.extraDays() == request.extraDays();
    }

    // Lưu trạng thái và outbox là thao tác có hiệu ứng.
    sealed interface CommitOutcome
        permits Committed, Duplicate, Stale {}

    record Committed(Receipt receipt) implements CommitOutcome {}

    record Duplicate(Receipt receipt) implements CommitOutcome {}

    record Stale() implements CommitOutcome {}

    interface RenewalStore {
        Optional<Subscription> load(String accountId);
        Optional<Receipt> findReceipt(String requestId);
        CommitOutcome commit(Plan plan);
    }

    interface OutboxPort {
        List<NotificationEvent> pending();
        void markDelivered(String eventId);
    }

    interface MailPort {
        void send(NotificationEvent event);
    }

    // Chỉ minh họa tính nguyên tử TRONG MỘT TIẾN TRÌNH.
    // Không phải DB transaction bền vững, nhiều instance.
    static final class InMemoryStore
        implements RenewalStore, OutboxPort {

        private final Map<String, Subscription> subscriptions =
            new HashMap<>();

        private final Map<String, Receipt> receipts =
            new HashMap<>();

        private final Map<String, NotificationEvent> outbox =
            new LinkedHashMap<>();

        synchronized void seed(Subscription state) {
            subscriptions.put(state.accountId(), state);
        }

        @Override
        public synchronized Optional<Subscription> load(
            String accountId
        ) {
            return Optional.ofNullable(subscriptions.get(accountId));
        }

        @Override
        public synchronized Optional<Receipt> findReceipt(
            String requestId
        ) {
            return Optional.ofNullable(receipts.get(requestId));
        }

        @Override
        public synchronized CommitOutcome commit(Plan plan) {
            // Kiểm tra duplicate trong cùng vùng nguyên tử.
            Receipt oldReceipt =
                receipts.get(plan.receipt().requestId());

            if (oldReceipt != null) {
                return new Duplicate(oldReceipt);
            }

            Subscription current =
                subscriptions.get(plan.nextSubscription().accountId());

            // Optimistic CAS theo phiên bản.
            if (current == null
                || current.version() != plan.expectedVersion()) {
                return new Stale();
            }

            // Mô phỏng một transaction duy nhất:
            // trong hệ thống thật dùng DB transaction,
            // unique constraint và update có điều kiện.
            subscriptions.put(
                plan.nextSubscription().accountId(),
                plan.nextSubscription()
            );

            receipts.put(
                plan.receipt().requestId(),
                plan.receipt()
            );

            outbox.put(
                plan.notification().eventId(),
                plan.notification()
            );

            return new Committed(plan.receipt());
        }

        @Override
        public synchronized List<NotificationEvent> pending() {
            return List.copyOf(outbox.values());
        }

        @Override
        public synchronized void markDelivered(
            String eventId
        ) {
            outbox.remove(eventId);
        }
    }

    // Kết quả shell cũng được biểu diễn bằng dữ liệu.
    sealed interface ServiceOutcome
        permits Completed, Failed {}

    record Completed(
        Receipt receipt,
        boolean replayed
    ) implements ServiceOutcome {}

    record Failed(ErrorCode code) implements ServiceOutcome {}

    static final class RenewalService {
        private final RenewalStore store;
        private final Clock clock;
        private final Policy policy;

        RenewalService(
            RenewalStore store,
            Clock clock,
            Policy policy
        ) {
            this.store = Objects.requireNonNull(store);
            this.clock = Objects.requireNonNull(clock);
            this.policy = Objects.requireNonNull(policy);
        }

        ServiceOutcome handle(RenewalRequest request) {
            Optional<ErrorCode> invalid =
                validateRequest(request, policy);

            if (invalid.isPresent()) {
                return new Failed(invalid.orElseThrow());
            }

            // Fast path cho retry; vẫn phải kiểm tra
            // idempotency bên trong commit nguyên tử.
            Optional<Receipt> prior =
                store.findReceipt(request.requestId());

            if (prior.isPresent()) {
                Receipt receipt = prior.orElseThrow();

                return sameRequest(receipt, request)
                    ? new Completed(receipt, true)
                    : new Failed(ErrorCode.IDEMPOTENCY_CONFLICT);
            }

            Optional<Subscription> snapshot =
                store.load(request.accountId());

            Instant now = clock.instant(); // Hiệu ứng thời gian.

            Decision decision = decide(
                request, snapshot, now, policy
            );

            if (decision instanceof Rejected rejected) {
                return new Failed(rejected.code());
            }

            Plan plan = ((Accepted) decision).plan();
            CommitOutcome saved = store.commit(plan);

            if (saved instanceof Committed applied) {
                return new Completed(applied.receipt(), false);
            }

            if (saved instanceof Duplicate duplicate) {
                return sameRequest(duplicate.receipt(), request)
                    ? new Completed(duplicate.receipt(), true)
                    : new Failed(ErrorCode.IDEMPOTENCY_CONFLICT);
            }

            // Không ghi đè Plan cũ và không tự retry vô hạn.
            return new Failed(ErrorCode.CONCURRENT_MODIFICATION);
        }
    }

    // Dispatcher ở lớp ngoài; gửi thành công mới ack.
    // Nếu crash sau gửi nhưng trước ack: có thể gửi lại.
    static void dispatchPending(
        OutboxPort outbox,
        MailPort mail
    ) {
        for (NotificationEvent event : outbox.pending()) {
            mail.send(event);                   // I/O.
            outbox.markDelivered(event.eventId()); // I/O.
        }
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        Instant now =
            Instant.parse("2026-12-07T00:00:00Z");

        Instant oldExpiry =
            Instant.parse("2026-12-20T00:00:00Z");

        Instant newExpiry =
            Instant.parse("2026-12-25T00:00:00Z");

        Policy policy = new Policy(30, 1_500L);

        RenewalRequest request =
            new RenewalRequest("req-1", "acc-1", 5);

        Subscription original =
            new Subscription("acc-1", oldExpiry, true, 0L);

        // 1) Core không cần kho, clock hay email.
        Decision decision = decide(
            request, Optional.of(original), now, policy
        );

        check(decision instanceof Accepted,
            "Phải chấp nhận yêu cầu hợp lệ");

        Plan plan = ((Accepted) decision).plan();

        check(plan.expectedVersion() == 0L,
            "Sai expectedVersion");
        check(plan.nextSubscription().version() == 1L,
            "Sai version mới");
        check(plan.nextSubscription().expiresAt().equals(newExpiry),
            "Sai hạn mới");
        check(plan.receipt().feeCents() == 7_500L,
            "Sai phí");
        check(plan.notification().eventId().equals("renewal:req-1"),
            "Sai eventId");

        // Input là record bất biến, không đổi.
        check(original.version() == 0L,
            "Core đã thay đổi snapshot");

        // 2) Pure core có các nhánh lỗi dự kiến.
        check(decide(
            new RenewalRequest("bad", "acc-1", 0),
            Optional.of(original), now, policy
        ).equals(new Rejected(ErrorCode.INVALID_REQUEST)),
            "Không từ chối số ngày 0");

        check(decide(
            request, Optional.empty(), now, policy
        ).equals(new Rejected(ErrorCode.NOT_FOUND)),
            "Không trả NOT_FOUND");

        check(decide(
            request,
            Optional.of(new Subscription(
                "acc-1", oldExpiry, false, 0L
            )),
            now, policy
        ).equals(new Rejected(ErrorCode.INACTIVE)),
            "Không trả INACTIVE");

        check(decide(
            request,
            Optional.of(new Subscription(
                "acc-1",
                Instant.parse("2026-12-01T00:00:00Z"),
                true,
                0L
            )),
            now, policy
        ).equals(new Rejected(ErrorCode.EXPIRED)),
            "Không trả EXPIRED");

        check(decide(
            new RenewalRequest("large", "acc-1", 2),
            Optional.of(original),
            now,
            new Policy(30, Long.MAX_VALUE)
        ).equals(new Rejected(ErrorCode.OVERFLOW)),
            "Không phát hiện fee overflow");

        // 3) Shell với clock cố định và store giả.
        InMemoryStore store = new InMemoryStore();
        store.seed(original);

        RenewalService service = new RenewalService(
            store,
            Clock.fixed(now, ZoneOffset.UTC),
            policy
        );

        ServiceOutcome first = service.handle(request);

        check(first instanceof Completed,
            "Yêu cầu đầu tiên phải commit");

        Completed completed = (Completed) first;

        check(!completed.replayed(),
            "Lần đầu không phải replay");
        check(completed.receipt().newExpiry().equals(newExpiry),
            "Biên nhận không đúng hạn mới");
        check(store.load("acc-1").orElseThrow().version() == 1L,
            "Không tăng version");
        check(store.pending().size() == 1,
            "Phải có một event outbox");

        // 4) Retry cùng requestId không gia hạn lần nữa.
        ServiceOutcome replay = service.handle(request);

        check(replay instanceof Completed,
            "Retry phải trả kết quả đã lưu");

        check(((Completed) replay).replayed(),
            "Retry phải được đánh dấu replay");
        check(store.load("acc-1").orElseThrow().version() == 1L,
            "Retry đã tăng version lần nữa");
        check(store.pending().size() == 1,
            "Retry đã ghi thêm event");

        // 5) Dùng lại ID nhưng thay số ngày: xung đột.
        ServiceOutcome changed = service.handle(
            new RenewalRequest("req-1", "acc-1", 6)
        );

        check(changed.equals(
            new Failed(ErrorCode.IDEMPOTENCY_CONFLICT)
        ), "Không phát hiện payload khác trên cùng requestId");

        // 6) Hai kế hoạch khác nhau dựa trên cùng snapshot.
        InMemoryStore conflictStore = new InMemoryStore();
        conflictStore.seed(original);

        Plan a = ((Accepted) decide(
            new RenewalRequest("req-a", "acc-1", 5),
            Optional.of(original), now, policy
        )).plan();

        Plan b = ((Accepted) decide(
            new RenewalRequest("req-b", "acc-1", 6),
            Optional.of(original), now, policy
        )).plan();

        check(conflictStore.commit(a) instanceof Committed,
            "Kế hoạch A phải commit");
        check(conflictStore.commit(b) instanceof Stale,
            "Kế hoạch B phải xung đột version");
        check(conflictStore.pending().size() == 1,
            "Conflict không được ghi event thứ hai");

        // 7) Mail là hiệu ứng ngoài lõi.
        List<NotificationEvent> sent = new ArrayList<>();
        dispatchPending(store, sent::add);

        check(sent.size() == 1,
            "Dispatcher phải gửi đúng một event trong demo");
        check(store.pending().isEmpty(),
            "Event đã gửi phải được ack trong demo");

        System.out.println(
            "PASS: pure core, shell, idempotency, conflict and outbox"
        );
        System.out.println(completed.receipt());
        System.out.println(
            "Pending outbox after dispatch: "
            + store.pending().size()
        );
    }
}
```

Đầu ra kỳ vọng theo JDK 17+ (record `toString` và số tiền từ ca mẫu):

```text
PASS: pure core, shell, idempotency, conflict and outbox
Receipt[requestId=req-1, accountId=acc-1, extraDays=5, newExpiry=2026-12-25T00:00:00Z, feeCents=7500]
Pending outbox after dispatch: 0
```

### 19.1. Chạy chương trình

Có thể chạy với JDK 17+:

```bash
javac RenewalRefactorDemo.java
java RenewalRefactorDemo
```

Code không cần database, HTTP client hay mail server. Bộ dữ liệu và đồng hồ được cung cấp tường minh.

### 19.2. Những kiểm tra đã có

- Kết quả core cho ca tính tay: hạn, version, fee, eventId.
- Không sửa snapshot cũ.
- Từ chối số ngày bằng 0, không tìm thấy, inactive, expired, overflow phí.
- Shell ghi một trạng thái và một event.
- Retry cùng requestId trả lại biên nhận, không tăng version.
- Payload khác dùng lại requestId bị từ chối.
- Hai Plan trên cùng version cho một commit thành công và một conflict.
- Dispatcher gửi theo outbox và đánh dấu đã xử lý trong demo.

### 19.3. Những gì chương trình **không chứng minh**

- Không thử database thật, unique index, isolation hoặc transaction rollback.
- Không mô phỏng crash giữa các câu lệnh ghi, hoặc giữa gửi mail và ack.
- Không thử nhiều process cùng cập nhật.
- Không bảo đảm mail thật được gửi đúng một lần.
- Không thực hiện charge tiền, dù có tính ra `feeCents`.
- Không chứng minh every possible edge case của core; STEP 6 và test sản xuất cần vòng QA bổ sung.

## 20. Chuyển demo thành mã sản phẩm: những phần cần thay

### 20.1. Adapter database

Cần một transaction thật làm ít nhất:

1. Kiểm tra unique `requestId` (hoặc tenant-scoped key).
2. Đảm bảo key trùng có payload hợp lệ theo idempotency contract.
3. Thực hiện optimistic update chỉ khi version bằng expected.
4. Ghi receipt và outbox trong **cùng transaction**.
5. Commit hoặc rollback **nguyên khối**.

Một phác thảo SQL mang tính ý tưởng:

```sql
-- Pseudocode: không phải migration SQL đầy đủ.
BEGIN;

-- Kiểm tra/claim idempotency key duy nhất,
-- có chính sách bảo vệ duplicate khi race.

UPDATE subscription
SET expires_at = :newExpiry,
    version = version + 1
WHERE account_id = :accountId
  AND version = :expectedVersion;

-- Phải xác nhận đúng 1 row, nếu không rollback/CONFLICT.

INSERT INTO renewal_receipt(...);
INSERT INTO outbox_event(...);

COMMIT;
```

Tùy database, nên thiết kế thứ tự claim key và lock/unique constraint phù hợp để tránh deadlock, dùng isolation/constraint thật, và chuyển lỗi duplicate-key thành outcome nhất quán. **Không tự lấy pseudocode này làm giải pháp transaction hoàn chỉnh**.

### 20.2. Idempotency sau một kết quả bị từ chối

Demo chỉ lưu biên nhận **thành công**. Trong hệ thống thật, có thể cần lưu outcome lỗi ổn định cho cùng idempotency key hoặc chính sách thời hạn replay khác nhau, tùy hợp đồng API. Nếu không, một lần bị từ chối vì trạng thái tạm thời có thể thành công ở lần retry sau — điều đó phải **được định nghĩa**, không để ngẫu nhiên.

### 20.3. Observability tại lớp ngoài

Với request bị từ chối:

```text
event=renewal_rejected
request_id=req-1
account_id=<redacted-or-authorized-id>
error_code=EXPIRED
policy_version=v3
```

Không log token, thông tin thanh toán hoặc nội dung email nhạy cảm. Correlation ID, trace span, metric và lỗi adapter nên nằm ở shell hoặc middleware, không thêm `Logger` vào pure core chỉ để “dễ debug”.

### 20.4. Dispatcher bền vững

Với outbox thực, cần quản lý:

- Claim event giữa nhiều worker.
- Retry có giới hạn, backoff và quan sát.
- Ack sau khi provider nhận.
- Idempotency/deduplication khi gửi lại.
- Dead-letter hoặc trạng thái cần can thiệp thủ công.
- Không làm thất lạc event sau restart.

### 20.5. Khi có thanh toán

Đừng đưa API charge vào database transaction rồi tưởng có thể rollback ở cả hai hệ thống. Cần mô hình trạng thái `PENDING_PAYMENT` / `PAID` / `FAILED`, correlation ID, idempotency provider, có thể dùng saga/compensation và chính sách chấp nhận đơn rõ ràng.

## 21. Những nhầm lẫn và anti-pattern thường gặp

1. **“Functional core nghĩa là service không được có I/O.”** Sai: I/O vẫn cần ở shell.
2. **“Chỉ cần thay `for` bằng `map` là xong refactor.”** Sai: vấn đề là ranh giới hiệu ứng và trạng thái.
3. **“Hàm nhận repository qua parameter thì đã thuần.”** Không: nếu nó gọi `repository.find` thì vẫn có hiệu ứng/phụ thuộc môi trường.
4. **“Inject Clock khiến core thuần ngay cả khi gọi `clock.instant()`.”** Không: core nên nhận `Instant now` có giá trị xác định.
5. **“Một record luôn bất biến sâu.”** Sai nếu chứa collection mutable.
6. **“Trả `Plan` cũng là ghi DB.”** Sai: tạo kế hoạch là tạo dữ liệu, không phải thực thi.
7. **“Pure quyết định đúng nên commit sẽ thành công.”** Không: snapshot có thể cũ.
8. **“Chỉ check version trong core là đủ.”** Sai: adapter phải kiểm tra nguyên tử khi ghi.
9. **“Nếu database báo conflict thì cứ save lại Plan cũ.”** Sai: cần đọc lại snapshot và tính lại theo chính sách retry.
10. **“Idempotency là kiểm tra requestId trước khi load.”** Chưa đủ khi có race; commit cần bảo vệ key nguyên tử.
11. **“Cùng requestId nhưng payload khác vẫn có thể trả receipt cũ.”** Sai: cần phát hiện mismatch theo hợp đồng.
12. **“Cùng tài khoản và cùng ngày nghĩa là request trùng.”** Không nếu requestId khác; điều đó là quy tắc nghiệp vụ riêng.
13. **“Gửi email trong transaction DB là atomic với DB.”** Sai: DB không rollback được một mail đã gửi.
14. **“Outbox bảo đảm email gửi đúng một lần.”** Không: gửi xong trước ack có thể gây gửi lại.
15. **“Event ID có thể sinh ngẫu nhiên lại khi retry.”** Dễ làm hỏng dedup; cần ID ổn định.
16. **“InMemoryStore có synchronized thì an toàn như DB.”** Sai: không bền vững, không đa tiến trình.
17. **“Fee trong Receipt nghĩa là đã thu tiền.”** Sai: tính phí và charge là hai trạng thái khác nhau.
18. **“Core phải catch mọi Exception và trả INVALID_REQUEST.”** Sai: che lỗi hạ tầng/lập trình thành lỗi người dùng.
19. **“Gọi Clock trong service làm unit test bất khả thi.”** Không: inject `Clock.fixed` cho shell, truyền `Instant` vào core.
20. **“Test pure core cần mock JDBC.”** Không: input/output đủ để test quyết định.
21. **“Test fake store chứng minh transaction thật đúng.”** Không: cần integration test database.
22. **“Có Result thì mọi lỗi đã có kiểu.”** Không: contract còn phải mô hình adapter exceptions, timeout và cancellation.
23. **“Nhánh lỗi không cần test vì không commit.”** Sai: cần xác nhận **thật sự không commit**.
24. **“Retry an toàn nếu mọi HTTP request giống nhau.”** Chưa chắc: phải có idempotency semantics phía server và provider.
25. **“Pure function không cần validation.”** Sai: vẫn cần tiền điều kiện, miền số và các biến thể lỗi.
26. **“Clock UTC tự giải quyết mọi luật ngày địa phương.”** Không: thời gian lịch cần `ZoneId` và chính sách rõ.
27. **“Optimistic locking giải quyết mọi vấn đề concurrency.”** Không: invariant nhiều bản ghi hoặc cross-system cần cơ chế khác.
28. **“Để dễ debug nên log toàn bộ request bên trong core.”** Sai: làm lộ hiệu ứng và dữ liệu nhạy cảm.
29. **“Một lần chạy main PASS nghĩa là service production sẵn sàng.”** Không: chỉ kiểm tra trường hợp minh họa.
30. **“Refactor và đổi quy tắc nghiệp vụ cùng lúc sẽ tiết kiệm effort.”** Dễ làm khó xác định nguyên nhân hồi quy; nên tách khi có thể.

## 22. Bài tập thực hành

**Bài 1 — Khoanh vùng hiệu ứng.** Trong service trước refactor ở mục 2, tìm ít nhất sáu thao tác có hiệu ứng hoặc phụ thuộc trạng thái ẩn. Phân loại vào shell/core.

**Bài 2 — Viết chữ ký.** Viết chữ ký pure function nhận `RenewalRequest`, `Optional<Subscription>`, `Instant`, `Policy` và trả `Decision`. Nêu vì sao không đưa `Repository` vào tham số.

**Bài 3 — Time boundary.** Tạo ba tình huống `expiresAt < now`, `expiresAt == now` và `expiresAt > now`. Expected là gì theo hợp đồng bài?

**Bài 4 — Tính tay.** Với hạn cũ 20/12/2026 UTC, gia hạn 5 ngày, phí 1.500 cent/ngày, version 0, tính toàn bộ biên nhận và trạng thái mới.

**Bài 5 — Lỗi miền.** Đề xuất kết quả cho các trường hợp tài khoản không tồn tại, inactive, đã hết hạn, số ngày 0, và phép nhân phí bị overflow.

**Bài 6 — Record bất biến.** Nếu `Subscription` có `List<String> benefits`, thay đổi nào cần thiết trong compact constructor để hạn chế aliasing?

**Bài 7 — ID ổn định.** Vì sao eventId `"renewal:" + requestId` có lợi cho retry hơn gọi `UUID.randomUUID()` mỗi lần core chạy? Có đủ để bảo đảm gửi một lần không?

**Bài 8 — Plan là dữ liệu.** Hãy nêu các trường của `Plan` và giải thích tại sao không nên thêm `sendMail()` vào đó.

**Bài 9 — Idempotency.** Một request `req-1, acc-1, 5 ngày` đã thành công. Dự đoán kết quả gửi lại cùng payload và kết quả dùng `req-1` với 6 ngày.

**Bài 10 — Version race.** Hai request khác `requestId` cùng đọc `version=0` và tính hai Plan. Nếu một Plan đã commit version 1, Plan kia phải nhận gì?

**Bài 11 — Outbox.** Hãy vẽ thứ tự cập nhật state, ghi receipt, ghi event và dispatch. Thành phần nào bắt buộc nằm trong cùng transaction DB?

**Bài 12 — Delivery failure.** Dispatcher gửi email thành công rồi crash trước ack. Điều gì xảy ra khi khởi động lại? Làm thế nào hạn chế gửi trùng?

**Bài 13 — Kiểm thử core.** Viết test với expected hạn mới và phí tính tay, dùng `Clock.fixed` hay `Instant` tường minh ở phần nào?

**Bài 14 — Không sửa snapshot.** Tạo test gọi `decide` và xác nhận Subscription gốc giữ version, expiresAt như cũ.

**Bài 15 — Unit shell.** Dùng fake store, hãy test rằng `Rejected(INVALID_REQUEST)` không gọi `commit`. Vì sao không cần database thật cho test này?

**Bài 16 — Integration test.** Chỉ ra ba hành vi không thể chứng minh bằng `InMemoryStore` và cần test trên database thật.

**Bài 17 — Xử lý lỗi hạ tầng.** Repository timeout khi load. Có nên trả `Rejected(NOT_FOUND)` không? Hãy nêu cách phân biệt infrastructure failure với domain failure.

**Bài 18 — Thiết kế policy.** Nếu phí gia hạn phụ thuộc khu vực và thay đổi theo thời gian, làm sao giữ core thuần và xác định được policy version khi replay?

**Bài 19 — Chuyển đổi từng bước.** Lập 4–6 PR nhỏ để chuyển service cũ sang core/shell mà mỗi PR vẫn có khả năng kiểm tra hồi quy.

**Bài 20 — Thanh toán.** Nếu cần charge card, vì sao không đặt `paymentProvider.charge` bên trong `decide` hoặc transaction DB thông thường? Đề xuất phân tách trạng thái và cổng.

**Bài 21 — Giới hạn của demo.** Giải thích vì sao `synchronized` trong in-memory adapter không giải quyết race khi hệ thống chạy 3 instance trên 3 máy.

**Bài 22 — Tình huống tổng hợp.** Thiết kế sơ đồ chức năng cho một service duyệt yêu cầu hoàn tiền: input snapshot/clock/policy → pure decision → command data → transaction → outbox → external provider. Chỉ ra test nào ở core, shell và integration.

### Gợi ý đáp án

- **Bài 1:** `repository.find`, `Instant.now`, `config.get`, `priceClient.getDailyFee`, `entity.set`, `repository.save`, `email.send`, `log.info` đều thuộc hiệu ứng/state bên ngoài; phép kiểm tra ngày, ngày mới và fee vào core.
- **Bài 2:** `static Decision decide(RenewalRequest r, Optional<Subscription> snapshot, Instant now, Policy policy)`. Tham số là giá trị; gọi repository sẽ làm kết quả phụ thuộc I/O.
- **Bài 3:** Trước mốc → `EXPIRED`; đúng mốc → được chấp nhận nếu điều kiện khác hợp lệ; sau mốc (expiresAt lớn hơn now) → được chấp nhận.
- **Bài 4:** Hạn mới `2026-12-25T00:00:00Z`, phí `7500` cent, version mới `1`; receipt chứa `req-1,acc-1,5,newExpiry,7500`.
- **Bài 5:** `NOT_FOUND`, `INACTIVE`, `EXPIRED`, `INVALID_REQUEST` và `OVERFLOW` theo thứ tự.
- **Bài 6:** `benefits = List.copyOf(benefits);` và không cho phép element mutable rò rỉ; nếu element mutable, copy đúng tầng hoặc dùng value object bất biến.
- **Bài 7:** ID cố định giúp dedup event và tái hiện khi retry; không bảo đảm provider nhận một lần nếu crash sau gửi trước ack.
- **Bài 8:** `expectedVersion`, `nextSubscription`, `receipt`, `notification`. Phương thức send tạo I/O, khiến Plan không còn chỉ là dữ liệu.
- **Bài 9:** Gửi lại cùng payload trả cùng Receipt và `replayed=true`, không tăng version; 6 ngày với cùng key trả `IDEMPOTENCY_CONFLICT`.
- **Bài 10:** `CONCURRENT_MODIFICATION` ở shell khi commit báo version conflict; phải tính lại với snapshot mới nếu có chính sách retry.
- **Bài 11:** State, receipt, event vào **cùng DB transaction**; dispatch mail sau commit và ack theo hợp đồng riêng.
- **Bài 12:** Event có thể được gửi lại; dùng event ID ổn định, consumer dedup/idempotent delivery khi có thể.
- **Bài 13:** Dùng `Instant` cố định trực tiếp khi test `decide`, `Clock.fixed` khi test shell gọi `clock.instant()`; expected tính tay.
- **Bài 14:** Dùng record snapshot, lưu bản gốc rồi `assertEquals(original, snapshot)`, kiểm tra Plan có Subscription mới.
- **Bài 15:** Fake store đếm `commit` hoặc lưu Plan; từ chối phải giữ bộ đếm 0. Không cần DB vì test chỉ kiểm tra orchestration.
- **Bài 16:** Transaction rollback giữa nhiều insert/update; unique key khi hai process đua; isolation/optimistic update và dữ liệu tồn tại sau restart.
- **Bài 17:** Không trả `NOT_FOUND`; timeout là infrastructure failure, nên bộc lộ hoặc map sang lỗi tầng application/transport có kiểu riêng.
- **Bài 18:** Shell lấy snapshot `Policy(region, version, rate, effectiveTime)` rồi truyền vào core; lưu policy version trong receipt nếu hợp đồng replay cần.
- **Bài 19:** Tests hành vi cũ → immutable snapshot → pure decide → shell ports → commit/version/idempotency → outbox/dispatcher và integration tests.
- **Bài 20:** Provider bên ngoài DB transaction nên không rollback đồng bộ; dùng payment idempotency key, trạng thái pending/confirmed, outbox/saga và adapter.
- **Bài 21:** Monitor chỉ khóa object trong một JVM; instance khác có lock khác. Cần database constraint/transaction hoặc cơ chế chia sẻ thật.
- **Bài 22:** Refund core quyết định từ snapshot + policy, trả result/commands; shell commit trạng thái & outbox, worker gọi provider; unit tests cho luật, adapter tests và integration tests cho transaction/retry.

## Kết luận

**Tái cấu trúc dịch vụ có tác dụng phụ theo functional core – imperative shell** không phải việc phủ nhận thế giới trạng thái và I/O, mà là **đặt quyết định nghiệp vụ vào một vùng có thể suy luận bằng giá trị**, rồi làm cho tác dụng phụ nằm ở những ranh giới được đặt tên và kiểm soát.

Trong bài thực hành, core nhận **yêu cầu, snapshot, thời điểm và chính sách**, trả **quyết định hoặc kế hoạch dữ liệu**. Shell chịu trách nhiệm **đọc storage, xử lý idempotency, commit có kiểm tra version, ghi outbox và điều phối thông báo**. Nhờ đó, một lỗi tính hạn hay phí có thể được tái hiện mà không cần database, trong khi những lỗi transaction và delivery được kiểm thử ở đúng tầng của chúng.

Thực hành hiệu quả là **bảo toàn hợp đồng khi refactor, chia nhỏ các thay đổi, kiểm thử core và shell riêng, kiểm tra concurrency/idempotency ở điểm commit và không nhầm outbox với giao hàng đúng một lần**. Đây là cách sử dụng các ý tưởng Functional Programming để giảm rủi ro bảo trì trong hệ thống thực, thay vì chỉ thay đổi cú pháp.
