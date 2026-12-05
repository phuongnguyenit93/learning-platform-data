# Giữ quyết định giao dịch quan trọng tại nguồn có thẩm quyền

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **nguồn có thẩm quyền** (*authoritative source/source of truth*), **hệ thống sở hữu lệnh ghi**, **bản sao đọc** và **cache Caffeine/Redis**; xác định nơi được phép đưa ra quyết định nghiệp vụ cuối cùng.
- Viết các **bất biến giao dịch** cụ thể như không bán vượt tồn, không trừ tiền hai lần, không chốt giá hết hiệu lực và không cấp quyền đã thu hồi.
- Nhận diện tại sao cache hit, TTL, invalidation, Redis distributed lock hoặc một lần đọc replica **không thay thế** transaction/điều kiện cập nhật nguyên tử ở nguồn.
- Thiết kế đường đọc hiển thị nhanh và **đường lệnh xác nhận lại** dữ liệu, version và quyền, xử lý request đồng thời cũng như kết quả timeout chưa rõ.
- Minh họa với SQL conditional update, unique constraint, idempotency key, optimistic locking và Spring `@Transactional`; biết khi nào phải gọi dịch vụ sở hữu thay vì ghi trực tiếp Redis.
- Phân biệt tính nhất quán trong một database với workflow nhiều dịch vụ dùng outbox, inbox, saga/compensation và đối soát.
- Quy định freshness contract cho giá, tồn kho, số dư, entitlement và dữ liệu công khai; kiểm thử race, failover, replica lag, retry và crash trước production.

## 1. Cache làm đường đọc nhanh, không tự biến thành nơi quyết định

Trong module **DATA_CACHING**, cache giúp giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Caffeine, Redis, Spring Cache, TTL, eviction và invalidation đều là những công cụ quan trọng. Nhưng tối ưu tốc độ đọc **không được làm thay đổi nơi nắm bất biến của nghiệp vụ**.

Ví dụ một trang sản phẩm có thể hiển thị:

```text
Tên: Bàn làm việc
Giá tham khảo: 1.490.000 VND
Tình trạng: Còn hàng

[Mua ngay]
```

Các trường hiển thị có thể được cache trong Caffeine/Redis với độ trễ nhất định. Tuy nhiên, khi người dùng bấm **Mua ngay**, hệ thống phải hỏi những nguồn có thẩm quyền về **giá áp dụng, chương trình khuyến mãi, quyền mua và tồn kho có thể giữ**, rồi thực hiện thao tác có điều kiện. **Một cache hit “còn hàng” không cho phép trừ hàng hoặc xác nhận đơn thành công.**

### Quy tắc nền tảng

> Cache có thể trả lời “Theo bản sao hiện có, điều gì có vẻ đúng?”. Nguồn có thẩm quyền phải quyết định “Tại thời điểm chấp nhận lệnh này, thao tác nào được phép commit?”.

Đó không có nghĩa mọi request phải đọc database trực tiếp. Hệ thống vẫn có thể dùng read models, local cache, Redis, HTTP caching và precomputation cho **đường đọc không mang cam kết mạnh**. Điểm ranh giới nằm ở thao tác **tạo nghĩa vụ, chuyển tiền, đặt chỗ, thay đổi quyền hoặc ghi trạng thái nghiệp vụ**.

## 2. Bốn vai trò dữ liệu cần được đặt tên rõ

| Vai trò | Ví dụ | Được phép làm gì? | Không tự bảo đảm |
| --- | --- | --- | --- |
| **Authoritative source** | Inventory DB, Ledger DB, Pricing service sở hữu quy tắc | Chấp nhận/từ chối thay đổi theo invariant và lưu trạng thái cuối | Không tự đồng bộ mọi cache cùng thời điểm |
| **Command owner** | Inventory/Checkout/Payment service | Xác thực lệnh, áp transaction/idempotency và trả kết quả | Không nhất thiết là nơi hiển thị phản hồi nhanh nhất |
| **Read replica/read model** | PostgreSQL replica, search index, CQRS projection | Phục vụ tìm kiếm, dashboard, trang danh sách | Có thể chậm commit, thiếu field hoặc snapshot |
| **Application/HTTP cache** | Caffeine, Redis, CDN | Trả value/representation đã tính theo key và TTL | Không tự có transaction isolation và quyền theo thời gian thực |

Một service có thể đồng thời đóng nhiều vai trò. Ví dụ Catalog sở hữu mô tả sản phẩm và cung cấp một public read model. Nhưng Pricing có thể là **nguồn có thẩm quyền về giá chốt đơn**, Inventory về đặt hàng và Payment/Ledger về thanh toán. **Không có nghĩa tồn tại một database duy nhất là nguồn chuẩn cho tất cả nghiệp vụ**.

### Phân biệt “nguồn chuẩn” với “máy primary”

**Nguồn có thẩm quyền** là một ranh giới nghiệp vụ, giao diện lệnh và bất biến được thực thi, không nhất thiết chỉ là một máy chủ:

- Database primary có thể thực hiện commit và constraint.
- Service command owner có thể điều phối transaction và xác minh chính sách.
- Một hệ thống ledger có thể sử dụng event log/sổ cái bất biến làm nguồn chuẩn.
- Trong topology distributed consensus, nguồn có thẩm quyền có thể là một tập node với một giao thức đồng thuận.

Việc đọc **một Redis primary** không làm Redis tự trở thành authoritative source cho tồn kho nếu Inventory service/database mới sở hữu thao tác giữ hàng.

## 3. Tách đường đọc thông tin khỏi đường lệnh có tác dụng

```mermaid
flowchart TD
    U[Khách hàng] --> P[GET trang sản phẩm]
    P --> C[Caffeine / Redis / CDN]
    C --> V[Hiển thị giá và số lượng tham khảo]
    U --> B[POST xác nhận mua]
    B --> G[Authentication + authorization]
    G --> Q[Pricing owner xác nhận giá/quote]
    Q --> I[Inventory owner reserve atomically]
    I --> O[Order owner ghi trạng thái đơn]
    O --> M[Payment owner ghi nhận kết quả]
    M --> R[Trả trạng thái giao dịch / operation ID]
    O -.sự kiện sau commit.-> E[Outbox / event]
    E -.reconcile/invalidate.-> C
```

Luồng trên minh họa các **ranh giới sở hữu**, không ngụ ý một transaction SQL đơn bao phủ Pricing, Inventory, Order và Payment. Khi nhiều dịch vụ tham gia phải định nghĩa workflow, trạng thái trung gian, retry/idempotency, timeout và compensation. Một trang sản phẩm trả từ CDN trước lệnh mua hoàn toàn có thể hiển thị số lượng cũ; lệnh mua phải dựa vào quyết định mới của Inventory.

### Hai câu hỏi cho mỗi endpoint

1. **Đây là view/advice hay một cam kết?** “Hiển thị còn 3 chiếc” khác “Giữ 1 chiếc trong 10 phút”.
2. **Ai chịu trách nhiệm nếu hai request đồng thời xung đột?** Nếu đáp án là “Redis TTL sẽ hết” hoặc “frontend ẩn nút mua”, bất biến chưa được bảo vệ.

## 4. Định nghĩa bất biến trước khi chọn công nghệ cache

Một **bất biến** là điều kiện luôn phải đúng sau mỗi trạng thái đã được chấp nhận của hệ thống, theo phạm vi giao dịch định nghĩa.

| Domain | Bất biến ví dụ | Nơi kiểm tra/ghi nguyên tử |
| --- | --- | --- |
| Tồn kho | `available >= 0`; số lượng đã giữ không vượt nguồn có thể bán | Inventory command + transactional store |
| Số dư | Không ghi nợ vượt hạn mức, không áp cùng debit operation hai lần | Ledger/Account source |
| Đơn hàng | Một operation ID chỉ tạo một đơn theo hợp đồng; trạng thái chuyển đúng thứ tự | Order DB, unique key và state transition |
| Thanh toán | Không ghi nhận thành công hai lần cho cùng payment attempt | Payment owner/PSP reconciliation + ledger idempotency |
| Giá chốt | Giá/khuyến mãi áp dụng phải còn hiệu lực và được Pricing xác nhận | Pricing quote hoặc pricing source với version/validity |
| Quyền truy cập | Chỉ chủ thể có quyền **tại điểm quyết định** được thao tác | AuthZ/policy source phù hợp với độ mới yêu cầu |
| Voucher | Tổng redemption không vượt quota, mỗi user không vượt giới hạn | Promotion/Redemption transactional store |
| Booking | Không cấp hai reservation độc quyền cho cùng resource/time range | Booking DB, unique/exclusion constraint hoặc owner serialization |

**Đừng viết invariant mơ hồ** như “cache gần như đúng” hay “không sao nếu cập nhật nhanh”. Hãy chuyển thành điều kiện kiểm tra được: `available - requestedQty >= 0`, `state = PENDING`, `expectedVersion = currentVersion`, `validUntil > decisionTime`, `requestId unique`.

## 5. Phân loại dữ liệu theo mức độ sai khi cũ

| Dữ liệu | Cache có ích? | Khi nào phải hỏi lại nguồn? |
| --- | --- | --- |
| Tên/mô tả sản phẩm public | Có; TTL và invalidation thường đủ | Khi publish/unpublish và hợp đồng độ mới chặt |
| Tổng số lượt xem, xếp hạng tham khảo | Có thể dùng eventual consistency | Không dùng như điều kiện thanh toán |
| “Chỉ còn vài sản phẩm” | Có thể là tín hiệu UI | Khi reserve/chốt đơn phải hỏi Inventory |
| Giá catalog tham khảo | Có thể cache với version/TTL | Khi quote hoặc commit giá chốt theo Pricing owner |
| Số dư hiển thị | Cache nếu có contract và chỉ rõ độ mới | Khi ghi nợ/chuyển tiền phải dùng Ledger/Account owner |
| Entitlement/role để render UI | Cache theo policy | Khi thực hiện hành động nhạy cảm, phải xác nhận quyền hiện hành theo hợp đồng |
| Mã giảm giá hợp lệ | Cache danh sách/quy tắc công khai | Khi redeem phải kiểm tra hạn/quota/eligibility nguyên tử |
| Phiên đăng nhập/revocation | Có thể cache theo kiến trúc được thẩm định | Khi có thu hồi bắt buộc tức thì, không thể dựa vào TTL dài |

Một dữ liệu có thể vừa có đường đọc cho phép stale, vừa có đường lệnh **không chấp nhận stale**. Vì vậy không nhất thiết xóa bỏ tất cả cache chỉ vì một endpoint có yêu cầu nhất quán mạnh. Hãy thiết kế theo **use case và hậu quả sai**, không chỉ theo tên bảng.

## 6. Lỗi kinh điển: kiểm tra tồn kho trên cache rồi ghi lệnh

Giả sử cache báo `available=1`:

```text
T0  Redis: stock:sku42 = 1
T1  Buyer A: GET Redis => 1; cho phép mua 1
T2  Buyer B: GET Redis => 1; cho phép mua 1
T3  A: gửi lệnh tạo order
T4  B: gửi lệnh tạo order
T5  Nếu cả hai được xác nhận chỉ vì cache == 1:
    hệ thống đã bán 2 khi nguồn chỉ có 1
```

Thêm TTL 100 ms, single-flight, Lua release lock hay gọi Redis nhanh hơn **không tự sửa bất biến** nếu thao tác cuối cùng ở database không có điều kiện atomically enforced.

### “Đã kiểm tra nguồn trước” cũng chưa chắc đủ

```java
int available = inventoryRepository.getAvailable(sku);
if (available >= qty) {
    inventoryRepository.setAvailable(sku, available - qty);
}
```

Nếu hai transaction đọc cùng available=1 rồi đều ghi `0`, có thể tạo hai reservation hợp lệ ở tầng ứng dụng dù số stock lưu cuối là 0. Đây là dạng **check-then-act race/lost update** khi source update không ràng buộc điều kiện đúng.

Thay vì tách read và write không bảo vệ, để nguồn **kiểm tra điều kiện trong cùng bước ghi**.

## 7. Conditional update tại Inventory database

Ví dụ PostgreSQL cho một SKU/tenant:

```sql
CREATE TABLE inventory (
    tenant_id       text NOT NULL,
    sku_id          text NOT NULL,
    available       bigint NOT NULL,
    source_version  bigint NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, sku_id),
    CONSTRAINT inventory_nonnegative CHECK (available >= 0)
);
```

Một lệnh reserve 1 đơn vị có thể bắt đầu bằng:

```sql
UPDATE inventory
SET available = available - :qty,
    source_version = source_version + 1
WHERE tenant_id = :tenantId
  AND sku_id = :skuId
  AND :qty > 0
  AND available >= :qty
RETURNING available, source_version;
```

Ở PostgreSQL với transaction semantics phù hợp, UPDATE tác động row có lock/concurrency control; các transaction cạnh tranh không được đồng thời vượt qua điều kiện trên cùng row để trừ quá số lượng. Nếu không có row trả về, phải phân biệt không tồn tại SKU, không đủ tồn, qty không hợp lệ hoặc vấn đề policy khác.

**Điều kiện `available >= :qty` nằm trong SQL UPDATE**, không nằm trước đó trong một Redis GET. Constraint `CHECK available >= 0` là lớp bảo vệ nguồn bổ sung nhưng chưa thay thế hết mọi yêu cầu như idempotency hay toàn vẹn reservation.

### Bất biến phải bao trùm cả mô hình reservation

Nếu hệ thống còn có `reserved`, `on_hand`, `damaged` và `allocated`, việc chốt hàng có thể cần định nghĩa:

\[
\mathrm{available}=
\mathrm{onHand}-\mathrm{reserved}-\mathrm{allocated}-\mathrm{unavailable}.
\]

Đây là mô hình **giả định**, không phải schema bắt buộc. Tất cả lệnh có thể thay đổi các thành phần phải tuân thủ invariant tương ứng tại source. Không chỉ update một cột `available` nếu một service khác có quyền sửa `reserved` độc lập và gây âm hàng.

## 8. Transaction phải bao gồm bản ghi thể hiện cam kết

Chỉ giảm available mà không tạo reservation/order line trong cùng transaction có thể để lại số tồn bị giảm nhưng **không có chứng cứ ai đã giữ** nếu process chết ngay sau lệnh.

Một thiết kế một-database có thể ghi:

```sql
-- Schema minh họa, cần bổ sung index/thời điểm/constraints theo domain.
CREATE TABLE inventory_reservation (
    reservation_id  uuid PRIMARY KEY,
    tenant_id       text NOT NULL,
    request_id      text NOT NULL,
    sku_id          text NOT NULL,
    quantity        bigint NOT NULL CHECK (quantity > 0),
    state           text NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, request_id)
);
```

```text
BEGIN transaction in Inventory owner
  Validate identity, permission, qty, product policy
  Claim request idempotency key (tenant + requestId)
  Conditional UPDATE inventory WHERE available >= qty
  INSERT/UPDATE reservation outcome and state
  INSERT outbox event for downstream consumers
COMMIT
```

Đây là **thứ tự ý tưởng**, không phải lời hứa rằng chỉ thực thi các câu SQL rời rạc là chống được mọi race. Phải xử lý unique constraint conflict, transaction retry, trạng thái lệnh cũ và rollback nhất quán. Cần tính toán giao diện idempotency sao cho **hai request trùng key không cùng trừ stock** dù chúng đến đồng thời.

Nếu Inventory và Order nằm ở **hai database/service khác nhau**, không được tự ý giả định chúng cùng một `@Transactional`. Khi đó cần một workflow có trạng thái trung gian, outbox, idempotent commands, timeout và compensation/expiry.

## 9. Idempotency: chống double-apply khi client retry

Client có thể gửi lệnh `POST /reserve`, server commit thành công nhưng response bị mất. Client retry vì timeout. Nếu handler chỉ chạy lại `UPDATE available = available - qty`, hàng có thể bị trừ **hai lần**.

Vì vậy thao tác có tác dụng cần định nghĩa **idempotency key**:

```http
POST /api/v1/inventory/reservations HTTP/1.1
Idempotency-Key: req-2026-12-05-00042
Content-Type: application/json

{"sku":"desk42","quantity":1}
```

Nguồn có thẩm quyền lưu ràng buộc unique theo namespace thích hợp (tenant + operation ID) và trạng thái kết quả:

| Trường hợp | Xử lý |
| --- | --- |
| Lệnh mới, key chưa tồn tại | Thực thi theo transaction, lưu outcome gắn key |
| Retry cùng key, payload tương đương | Trả outcome cũ hoặc trạng thái đang xử lý theo hợp đồng |
| Cùng key nhưng khác SKU/quantity | Từ chối key reuse không hợp lệ; không gộp hai lệnh khác nhau |
| Hai request đến đồng thời cùng key | Ràng buộc unique/locking/transaction owner quyết định một lệnh; caller khác không debit lần hai |
| Timeout sau commit | Tra cứu status bằng operation ID; không suy ra “chưa commit” |
| Retry event tới downstream | Consumer có inbox/dedup hoặc hành vi idempotent tại sink |

Idempotency không có nghĩa mọi HTTP request chỉ chạy đúng một lần hoặc toàn hệ thống đã có “exactly once delivery”. Nó đảm bảo **tác dụng được áp một lần theo khóa và phạm vi đã thiết kế**, dù transport có thể retry/duplicate. Thời hạn giữ key phải phù hợp kỳ vọng retry và khả năng đối soát.

## 10. Optimistic locking và @Version

Khi ghi một aggregate ít cạnh tranh, optimistic locking có thể bảo vệ update dựa trên version:

```sql
UPDATE customer_profile
SET display_name = :displayName,
    version = version + 1
WHERE tenant_id = :tenantId
  AND customer_id = :customerId
  AND version = :expectedVersion;
```

Nếu số row cập nhật là 0, caller phải biết version đã đổi, record không tồn tại hoặc điều kiện bị bác. Đối với JPA, `@Version` hỗ trợ optimistic locking theo provider/transaction nhưng không tự quản lý mọi thay đổi ngoài ORM, bulk SQL hoặc quan hệ khác nếu chúng không được đưa vào aggregate version semantics.

### Optimistic locking giải bài toán khác với idempotency

- **Version check** ngăn một writer dùng phiên bản cũ ghi đè trạng thái mới.
- **Idempotency key** ngăn cùng một lệnh gây tác dụng lặp khi retry.
- **Business constraint** như `available >= qty` bảo vệ bất biến số lượng.
- **Authorization** bảo vệ ai được thực hiện lệnh.

Không thay bốn cơ chế đó bằng một Redis lock. Chúng bổ sung nhau theo use case.

## 11. Redis distributed lock không phải transaction ở nguồn

Một số thiết kế đặt:

```redis
SET lock:inventory:{tenant9:sku42} "random-owner-token" NX PX 5000
```

Sau đó worker đọc tồn và cập nhật database. Lệnh `SET ... NX PX` chỉ cấp một **lease có TTL** trên Redis hiện tại; nó không:

- Ngăn worker cũ tiếp tục chạy khi lease hết hạn.
- Dừng HTTP/JDBC operation đã gửi ra ngoài.
- Bảo đảm Redis primary failover không mất khóa nếu replication bất đồng bộ.
- Commit database và Redis trong một transaction.
- Chống client gửi lại cùng payment/reservation command.
- Tự chặn source record bị cập nhật trái invariant.

### Timeline lỗi

```mermaid
sequenceDiagram
    participant A as Worker A
    participant R as Redis lock
    participant B as Worker B
    participant D as Inventory source
    A->>R: Acquire lease token A, TTL 5s
    R-->>A: OK
    A->>A: GC pause 8s
    Note over R: Lease A hết hạn
    B->>R: Acquire token B
    R-->>B: OK
    B->>D: Conditional reserve/commit
    D-->>B: Accepted
    A->>D: Trễ, cố reserve theo dữ liệu cũ
    D-->>A: Reject nếu source guard/constraint không còn hợp lệ
```

**Sự an toàn đến từ điều kiện tại Inventory source**, không phải từ niềm tin A tự dừng khi Redis hết TTL. Nếu workload chỉ là refresh product description, Redis lease có thể giảm các lần load trùng nhưng vẫn cần sourceVersion/generation guard khi cập nhật cache.

### Fencing token khi tài nguyên cần nó

Trong workflow có nhiều worker giữ lease dài, nơi ghi có thể yêu cầu **fencing token tăng đơn điệu** và từ chối lệnh dùng token thấp hơn mốc đã chấp nhận. Owner token UUID ngẫu nhiên dùng để compare-and-delete khóa **không phải fencing token có thứ tự**.

Sequencer dùng `INCR` ở một Redis primary với replication bất đồng bộ không tự bảo đảm token không lùi qua failover. Nếu correctness phụ thuộc fencing, token issuer và sink cần guarantee phù hợp (ví dụ nguồn transaction có thẩm quyền hoặc coordinator consensus), và **sink phải kiểm tra token trong thao tác ghi nguyên tử**.

## 12. Replica lag và “tôi vừa thấy dữ liệu mới” là hai chuyện

Một PostgreSQL read replica hoặc Redis cache có thể chưa phản ánh commit trên primary/source. Ví dụ:

```text
T0 Inventory primary: stock=1, version=20
T1 Buyer A reserve thành công, commit stock=0, version=21
T2 Replica chưa replay, vẫn báo stock=1/v20
T3 Buyer B đọc replica và UI hiển thị "còn hàng"
T4 Buyer B submit lệnh reserve
T5 Inventory primary conditional UPDATE từ chối
```

Đây có thể là hành vi đúng nếu UI được phép stale và command xác nhận tại nguồn. **Sai** nếu hệ thống chấp nhận lệnh B chỉ vì lần đọc replica ở T3 báo đủ hàng.

Các yêu cầu mạnh hơn có thể cần:

- `minimumVersion` hoặc commit position/fence theo session để tránh đọc lùi sau write.
- Route đường quyết định sang primary/source có guarantee phù hợp.
- Chờ replica catch up có timeout hoặc trả trạng thái “đang đồng bộ”, không âm thầm hạ version floor.
- So version/generation ở nơi nhận ghi và trong read path khi contract yêu cầu read-your-writes.

Đọc từ Redis primary cũng có thể stale vì **Redis chỉ là bản sao** chưa được invalidation/refill sau commit; chữ “primary” của Redis không làm value trở thành giá trị giao dịch chuẩn.

## 13. Giá hiển thị và giá chốt đơn

Catalog có thể cache một `ListPrice` public trong Redis, nhưng đơn hàng có thể chịu nhiều điều kiện:

- Thị trường/đơn vị tiền tệ, VAT/tax rules.
- Khuyến mãi theo quota và thời gian.
- Giá theo nhóm khách, hợp đồng B2B hoặc coupon.
- Phí vận chuyển, làm tròn và điều kiện thanh toán.
- Price version và thời hạn giá có hiệu lực.

Nếu UI hiển thị 1.490.000 VND từ cache nhưng chương trình khuyến mãi vừa hết, **không chốt 1.490.000 chỉ vì cache còn TTL**.

### Mẫu price quote

```text
Quote issued by Pricing owner:
  quoteId
  tenantId / customerScope
  sku + quantity + currency
  amount + tax/discount breakdown
  pricingPolicyVersion
  issuedAt + validUntil
  signature/reference to authoritative persisted state
```

Khi Checkout dùng quote, Pricing hoặc hệ thống sở hữu phải xác minh **scope, signature/reference, validity, replay/quota rules** theo hợp đồng. Một quote được ký không tự giải quyết quota khuyến mãi đã bị người khác dùng hết; reservation/redemption vẫn có thể cần transaction tại Promotion owner.

Quote có TTL khác với Redis cache TTL. Cache entry còn tồn tại không chứng minh quote còn hiệu lực; application phải kiểm tra `validUntil` và những điều kiện nghiệp vụ khác.

## 14. Quyền truy cập: UX cache khác security decision

Hệ thống có thể cache display name, avatar, menu hoặc một số thông tin entitlement cho UI. Nhưng một quyền bị thu hồi ở source có thể chưa đến Redis/Caffeine. Nếu endpoint xóa báo cáo hoặc chuyển tiền chỉ dựa vào cached role còn hạn TTL, caller có thể thực hiện thao tác **sau khi quyền bị thu hồi**.

```text
GET /ui/menu:
  Có thể dùng cached entitlement theo policy UI.

POST /admin/delete-report:
  Authenticate caller.
  Authorize action theo nguồn/policy và độ mới bắt buộc.
  Execute có điều kiện trong domain owner.
  Audit result.
```

### Cache một kết quả phân quyền cần đặc biệt thận trọng

- Cache key phải chứa **principal, tenant, resource, action và policy scope/version** khi ảnh hưởng quyết định.
- Permission revocation có contract thời gian hiệu lực rõ; TTL không được vượt ngân sách stale cho hành động nhạy cảm.
- Cache hit không được bỏ qua một kiểm tra bắt buộc **chỉ nằm trong body của method `@Cacheable`**, vì Spring Cache có thể không gọi method khi hit.
- Nếu authorization source unavailable và nghiệp vụ yêu cầu current permission, nên **fail closed** hoặc từ chối tạm thời; không mặc định dùng vai trò cũ.
- Với OAuth/JWT, expiry/claims/version/revocation semantics của hệ xác thực cần được xét riêng; một token hợp lệ về chữ ký không tự chứng minh mọi permission của resource còn hiện hành.

**Không biến tất cả API thành synchronous authorization lookup nếu policy không đòi**, nhưng các quyết định bảo mật quan trọng phải có guarantee được mô tả và kiểm thử rõ.

## 15. Số dư, ledger và thanh toán: cache chỉ dùng để hiển thị

Một dashboard có thể hiển thị `availableBalance=2.000.000` từ read model. Trong lúc đó, hai lệnh chuyển 1.500.000 cùng đến. Nếu cả hai đều đọc balance cached rồi gửi debit độc lập mà nguồn không kiểm tra ràng buộc, hệ thống có thể ghi nợ quá hạn mức.

```text
GET /accounts/{id}/balance
    -> cache/read model có độ mới được công bố
    -> phục vụ hiển thị, không phải giấy phép trừ tiền.

POST /transfers
    -> authenticate + authorize + validate amount/currency
    -> Ledger/Account owner nhận operation ID
    -> transaction/constraint kiểm tra available funds
    -> ghi debit/credit hoặc trạng thái workflow có đối soát
    -> commit và trả transferId/status
```

Trong hệ sổ cái kép, cân bằng debit/credit, định danh posting và trạng thái settlement phải theo mô hình ledger. Không thể đơn giản `SET cachedBalance = cachedBalance - amount` rồi gọi đó là chuyển tiền hoàn tất.

### Không dùng cùng một transaction DB cho các hệ thống không cùng sở hữu

Nếu Ledger, Payment Service Provider và Bank Transfer API là những nguồn khác nhau, ngay cả khi code Checkout gắn `@Transactional`, không có nghĩa bước capture qua HTTP và SQL commit tham gia một giao dịch nguyên tử.

Thiết kế cần:

- Idempotency key và unique operation/entry references.
- Trạng thái `PENDING`, `SUCCEEDED`, `FAILED`, `UNKNOWN` theo contract.
- Webhook/callback verification, event dedup và đối soát với provider.
- Retry có deadline/backoff; không lặp payment capture mù sau timeout.
- Compensation hoặc quy trình hoàn tiền nếu bước sau thất bại, tùy business policy.
- Audit trail/ledger không bị thay thế bởi một Redis key.

Khi HTTP call tới PSP timeout, client **không biết chắc** giao dịch chưa xảy ra. Hỏi trạng thái theo operation ID trước khi quyết định retry/cancel; câu trả lời “unknown” phải được mô hình hóa rõ.

## 16. Spring Boot: phân tách query service và command service

Một cấu trúc code làm rõ hai hợp đồng:

```text
ProductQueryService:
    browseProducts()
    getStockHint()           // stale được phép
    getPublicPriceHint()     // không phải giá chốt

InventoryCommandService:
    reserveStock()           // nguồn quyết định
    releaseReservation()
    confirmReservation()

PricingCommandService:
    issueQuote()
    verifyQuoteForCheckout()
```

**Không đặt lệnh reserve bên trong một method `@Cacheable`**. Request mất quyền hoặc cache hit có thể bỏ qua body chứa validation/side effect, gây bug nghiêm trọng.

### Ví dụ application query cache

```java
public record StockHint(
    String sku,
    long estimatedAvailable,
    long sourceVersion,
    Instant loadedAt,
    Instant hardExpiresAt
) {}

@Service
public class InventoryQueryService {
    private final InventoryReadRepository readRepository;

    public InventoryQueryService(InventoryReadRepository readRepository) {
        this.readRepository = readRepository;
    }

    @Cacheable(
        cacheNames = "stockHints",
        key = "#tenantId + ':' + #sku",
        unless = "#result == null"
    )
    public StockHint getStockHint(String tenantId, String sku) {
        return readRepository.loadStockHint(tenantId, sku);
    }
}
```

`StockHint` nói rõ đây chỉ là **ước lượng hiển thị**. Cache manager Caffeine/Redis phải giới hạn TTL, key cardinality, value size và chặn bản quá `hardExpiresAt` khi nghiệp vụ yêu cầu; `@Cacheable` tự nó không kiểm tra hard deadline trên mọi hit.

### Ví dụ command luôn đi qua source owner

```java
@Service
public class InventoryCommandService {
    private final InventoryReservationRepository reservations;
    private final InventoryChangePublisher outbox;

    public InventoryCommandService(
            InventoryReservationRepository reservations,
            InventoryChangePublisher outbox) {
        this.reservations = reservations;
        this.outbox = outbox;
    }

    @Transactional
    public ReservationResult reserve(ReservationRequest command) {
        // Atomic idempotency claim / payload hash check nằm tại nguồn.
        ReservationClaim claim = reservations.claimRequest(command);
        if (claim.isDuplicate()) {
            return reservations.replayExistingResult(claim, command);
        }

        // DB conditional UPDATE available >= qty; 0 row => reject.
        ReservationResult result =
            reservations.tryReserveAtomically(command, claim.id());

        // INSERT event vào cùng database transaction nếu có outbox.
        outbox.recordInventoryDecision(result);
        return result;
    }
}
```

Đây là **mẫu cấu trúc**, không phải mã production hoàn chỉnh: `ReservationRequest`, `ReservationClaim`, `ReservationResult`, hai repositories và `outbox` là abstraction cần được triển khai với **cùng transaction manager và datasource có thẩm quyền**. Đặc biệt:

- `claimRequest` phải xử lý concurrent duplicate bằng DB unique constraint/atomic claim; không chỉ `findByRequestId` rồi `insert` với race.
- `replayExistingResult` phải xử lý request đang chạy/chưa final và đối chiếu payload hash; không trả bừa kết quả của một lệnh khác.
- `tryReserveAtomically` phải ghi cả inventory/reservation outcome trong transaction; không được trừ kho ngoài transaction.
- Nếu `result` có trạng thái từ chối hợp lệ, event phải biểu diễn đúng outcome; nếu ném exception và rollback, không publish một event “reserved” sai.
- Lời gọi `reserve` phải đi qua Spring proxy phù hợp để `@Transactional` thực sự có tác dụng; self-invocation có thể bypass advice.
- Transaction trong Inventory **không bao phủ** một HTTP call sang Pricing/Payment.

## 17. Minh họa PostgreSQL claim idempotency và update có điều kiện

Một transaction minh họa cách dùng unique key và UPDATE guarded. Ví dụ bên dưới **không phải nguyên khối SQL copy-paste production**; tên cột và việc xử lý conflict/payload/state cần khớp schema:

```sql
-- Trong transaction nguồn, claim request lần đầu.
-- Nếu conflict, không thực hiện lệnh trừ kho nữa; đọc kết quả
-- existing operation và xác minh payload hash ở code/transaction.
INSERT INTO inventory_reservation (
    reservation_id, tenant_id, request_id, sku_id, quantity, state
)
VALUES (
    :reservationId, :tenantId, :requestId, :skuId, :qty, 'PENDING'
)
ON CONFLICT (tenant_id, request_id) DO NOTHING
RETURNING reservation_id;
```

Nếu câu INSERT trả **không có row**, transaction phải đi qua đường duplicate-key và **không được tiếp tục trừ tồn**. Nếu INSERT thành công:

```sql
UPDATE inventory
SET available = available - :qty,
    source_version = source_version + 1
WHERE tenant_id = :tenantId
  AND sku_id = :skuId
  AND available >= :qty
  AND :qty > 0
RETURNING available, source_version;
```

Nếu không có row, reservation được chuyển `REJECTED_INSUFFICIENT_STOCK` (hoặc trạng thái domain khác) trong transaction và **không có stock debit**. Nếu có row, đặt reservation `RESERVED` và ghi outbox:

```sql
UPDATE inventory_reservation
SET state = :finalState
WHERE reservation_id = :reservationId
  AND state = 'PENDING';

INSERT INTO inventory_outbox (
    event_id, tenant_id, reservation_id,
    event_type, created_at
)
VALUES (
    :eventId, :tenantId, :reservationId,
    :eventType, now()
);
```

Các bảng/outbox schema ngoài `inventory` và `inventory_reservation` trong bài là **minh họa mô hình**, không được ngầm coi đã khai báo đầy đủ DDL. Cần unique indexes, payload fingerprint, status transitions, quyền, accounting constraints, retry/deadlock handling, thời gian giữ reservation và expiration/release chính xác.

### Chú ý conflict race

Với hai transaction cùng `requestId`, unique index có thể khiến một transaction **chờ** transaction kia kết thúc. Không được coi việc `ON CONFLICT DO NOTHING` trả 0 row là bằng chứng existing reservation đã ở trạng thái cuối. Khi cần replay result, đọc lại trong transaction/snapshot thích hợp hoặc dùng một API truy vấn trạng thái sau commit. Nếu duplicate request có payload khác, trả conflict chứ không âm thầm gộp.

### Khi có nhiều SKU

Một order giữ 3 SKU không thể chỉ gọi ba endpoint độc lập rồi tự tuyên bố tất cả thành công nếu SKU thứ ba thất bại. Nếu tất cả SKU cùng Inventory database và cần atomic all-or-nothing, dùng **một transaction và thứ tự lock nhất quán**. Nếu khác owner, cần reservation workflow, expiry/compensation và idempotent release.

## 18. Transaction propagation, commit và cache invalidation

Một writer trong Spring:

```java
@Transactional
public ReservationResult reserve(ReservationRequest command) {
    // Repository thực thi update có điều kiện và ghi kết quả
    // trong cùng transaction của nguồn có thẩm quyền.
    return reservationRepository.reserveAtomically(command);
}
```

Nghĩa vụ của đường cache:

- Không put một version **chưa commit** lên Redis/Caffeine như đã được công nhận.
- Sau commit, invalidate hoặc publish phiên bản/generation cho read models.
- Nếu commit thành công nhưng Redis timeout, **không giả vờ database rollback**.
- Khi nhiều instance Caffeine L1, Redis DEL từ A không tự xóa L1 ở B/C.
- Nếu reader nạp snapshot trước commit rồi put sau invalidation, phải có version/generation guard.

### Ví dụ event hậu commit

```java
public record InventoryChanged(
    String tenantId,
    String sku,
    long sourceVersion
) {}

@Component
public class StockHintInvalidator {
    private final StockHintCache cache;

    public StockHintInvalidator(StockHintCache cache) {
        this.cache = cache;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(InventoryChanged event) {
        cache.invalidate(event.tenantId(), event.sku(),
            event.sourceVersion());
    }
}
```

Nếu event được publish trong cùng Spring transaction phù hợp, listener `AFTER_COMMIT` chạy sau khi commit thành công. Nhưng event nằm trong RAM có thể mất khi process chết **sau commit trước callback**, Redis có thể unavailable và Caffeine của JVM khác có thể vẫn giữ dữ liệu cũ.

Với consistency cần phục hồi sau crash, **transactional outbox** lưu ý định phát event trong cùng transaction source. Publisher/consumer được phép replay, phải idempotent và xử lý event đảo thứ tự. **Không gọi outbox là atomic commit xuyên Redis/DB**.

### Lưu ý thứ tự advice

`@Transactional` và `@CacheEvict`/`@CachePut` trong Spring thường đi qua proxy advice; việc evict sau khi method return **không tự có nghĩa DB đã commit** dưới mọi thứ tự interceptors. Dùng transaction-aware cache manager hoặc cơ chế hậu commit được kiểm thử, không dựa vào vị trí annotation trong source code.

## 19. Eventual consistency hợp lệ phải có giới hạn

Một hệ thống đọc tại Caffeine/Redis sau commit có thể tạm thấy version cũ. **Eventual consistency** là một hợp đồng cần định nghĩa, không phải cách bỏ qua sai lệch:

```text
Stock hint:
  UI có thể hiển thị dữ liệu chậm tối đa 30 giây.
  Checkout reserve luôn xác nhận từ Inventory source.

Published product description:
  Stale tối đa 5 phút nếu chưa bị unpublish/banned.

Price quote:
  Quote validUntil theo Pricing owner.
  Không tự gia hạn chỉ vì Redis entry còn cache.

Permission revoke:
  Sensitive commands không được dùng cached grant đã thu hồi.
```

Các giá trị trên **chỉ là ví dụ định nghĩa policy**, không phải khuyến nghị TTL mặc định cho mọi doanh nghiệp. Với dữ liệu pháp lý, tài chính, quyền và khuyến mãi, cần chủ sở hữu nghiệp vụ phê duyệt ranh giới.

### Soft TTL và hard TTL

- **Soft TTL**: mốc nên bắt đầu refresh; có thể phục vụ stale **nếu business cho phép**.
- **Hard TTL/deadline**: mốc không được phục vụ bản cũ nữa.
- **Business validity**: điều kiện domain như `quote.validUntil` hoặc entitlement revoked; có thể mạnh hơn mọi cache TTL.

Nếu Redis L2 đã giữ snapshot 110 giây với hard deadline 120 giây từ lần load nguồn, khi Caffeine L1 lấy snapshot từ Redis, L1 chỉ còn tối đa **10 giây validity**, không được reset thêm 60 giây. Tương tự CDN `s-maxage` không được vô tình vượt business deadline cho endpoint cần hạn chính xác.

## 20. Stale refill sau commit: invalidate đúng lúc vẫn chưa đủ

Một race phổ biến:

```mermaid
sequenceDiagram
    participant R as Reader R
    participant D as Inventory source
    participant W as Writer W
    participant C as Redis cache
    R->>C: GET stock hint
    C-->>R: MISS
    R->>D: SELECT stock version 20
    D-->>R: stock=1, v20
    Note over R: Pause trước PUT
    W->>D: COMMIT reserve, stock=0, v21
    W->>C: Invalidate stock hint
    R->>C: PUT stock=1, v20
    Note over C: v20 sống lại nếu không có guard
```

**Commit rồi Redis DEL không tự chặn reader cũ.** Nếu R đọc v20 trước commit, evict ở v21 có thể xảy ra trước khi R put; khi key đã bị DEL, cache không còn mốc v21 để từ chối v20.

### Các lựa chọn

| Cơ chế | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| SourceVersion trong value | Có thể so version khi cả hai value hiện hữu | Sau DEL không còn v21 để so |
| Version floor/tombstone | Giữ minimum acceptable version độc lập payload | Floor phải không mất/lùi trước contract |
| Namespace generation | Reader mới dùng key thế hệ mới; loader cũ không put vào thế hệ mới | Pointer generation phải đáng tin và có cleanup |
| CAS tại cache sink | Check version + put trong một thao tác atomic | Redis failover/Cluster hash slot cần xét |
| Bypass cache cho quyết định | Luôn hỏi owner tại điểm action | Tăng latency nhưng giữ invariant |

Trong Redis Cluster, Lua multi-key check-and-put phải thao tác trên các key ở cùng hash slot nếu muốn atomic trong một script. Redis replication bất đồng bộ có thể làm metadata bị mất sau failover; với correctness mạnh, fallback về authoritative owner hoặc fail closed nếu mốc version không đáng tin.

**Quan trọng:** dù R ghi v20 vào cache do race, lệnh reserve của Buyer B vẫn phải bị source từ chối. Version guard giúp **đúng cả đường đọc**, còn nguồn giao dịch bảo vệ **bất biến**.

## 21. CQRS và read model: không biến projection thành command authority

Kiến trúc CQRS tách:

- **Write/command model** có các quy tắc và invariant.
- **Read model/projection** được cập nhật bất đồng bộ để query nhanh, thường dễ cache/search.

```text
Inventory owner COMMIT reservation (source v21)
          |
        outbox
          |
          v
Events / CDC / consumer (at-least-once)
          |
          v
Redis stock hint / Search index / Analytics projection
          |
          v
UI GET nhanh
```

Read model có thể trễ, tái dựng, mất event hoặc nhận event trùng. Consumer cần idempotency, version monotonic, replay/reconciliation. Nếu lệnh cần tính bất biến trong Inventory, **không chuyển việc quyết định sang Search index/Redis chỉ vì nó gần client hơn**.

Một ngoại lệ hợp lệ chỉ xuất hiện khi kiến trúc **chủ động chuyển quyền sở hữu**: ví dụ Redis được dùng như primary state machine với durability/replication/failover/fencing và transaction model đáp ứng invariant đã được chứng minh. Khi đó nó không còn là “cache tiện lợi” nữa mà là authoritative datastore theo thiết kế. Không thể đạt việc chuyển vai trò chỉ bằng một cấu hình TTL.

## 22. Workflow nhiều dịch vụ: commit cục bộ và saga

Checkout thường liên quan:

1. Order owner tạo `PENDING`.
2. Inventory owner reserve hàng.
3. Pricing owner xác nhận quote.
4. Payment owner authorize/capture.
5. Order owner chuyển `CONFIRMED`; thất bại thì release/compensate.

Không nên giữ một database transaction hoặc Redis lock xuyên nhiều HTTP calls dài trong khi chờ PSP, vì:

- Transaction/connection/row locks bị chiếm lâu.
- Process có thể chết ở giữa.
- Remote call có kết quả **unknown**.
- Retry có thể tạo side effect trùng.
- Không có atomic commit chung giữa các service.

### Mẫu state machine rõ ràng

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> PENDING: Tạo order request idempotent
    PENDING --> STOCK_RESERVED: Inventory owner accepted
    PENDING --> REJECTED: Hết hàng / không đủ điều kiện
    STOCK_RESERVED --> PAYMENT_PENDING: Bắt đầu payment operation
    PAYMENT_PENDING --> CONFIRMED: Provider xác nhận + source ghi nhận
    PAYMENT_PENDING --> REVIEW_REQUIRED: Kết quả chưa rõ / quá deadline
    PAYMENT_PENDING --> REJECTED: Payment chắc chắn thất bại
    REVIEW_REQUIRED --> CONFIRMED: Đối soát thành công
    REVIEW_REQUIRED --> REJECTED: Đối soát thất bại; release theo policy
    REJECTED --> [*]
    CONFIRMED --> [*]
```

Đây là **một mô hình minh họa**, không phải mọi saga đều có những trạng thái/transition y hệt. Mỗi event hoặc command có operation ID, issuer, version, deadline, retry/dedup policy và audit trail.

### Compensation không phải rollback tức thì

Nếu Inventory đã reserve nhưng Payment thất bại, một lệnh `releaseReservation` là **tác vụ bù trừ** với transaction riêng, có thể thất bại/retry và phải idempotent. Nó không làm cho toàn bộ chuỗi trở thành một SQL transaction ACID.

Sự cố chậm bù trừ phải được theo dõi; đừng cho Redis TTL của stock hint được coi là bằng chứng reservation đã tự được release trong nguồn.

## 23. Đối soát trạng thái thay vì tin tín hiệu cache

Một hệ thống đã commit Inventory nhưng outbox publisher chết có thể khiến:

- Inventory source có reservation `RESERVED`.
- Redis stock hint chưa được invalidation.
- Order service còn `PENDING` do chưa nhận event.
- Client timeout và không nhận response.

Một **reconciliation job** có thể đọc trạng thái theo operation ID/sourceVersion ở các owner, tìm:

1. Reservation có nhưng order thiếu kết quả.
2. Order `CONFIRMED` nhưng payment chưa có chứng từ hoặc outcome chưa rõ.
3. Outbox event chưa publish sau ngưỡng.
4. Consumer lag hoặc version lùi.
5. Reservation quá hạn nhưng chưa release.

Đối soát cần chính sách hành động rõ (retry, bù trừ, review thủ công, cảnh báo); không “tự chữa” bằng cách xóa tùy ý số dư hoặc sửa cache thành giá trị mong muốn.

Redis/cache có thể là **tín hiệu quan sát**, nhưng bằng chứng cuối về transaction phải lấy từ **nguồn và log nghiệp vụ có thẩm quyền**.

## 24. Cách xử lý lỗi nguồn: fail closed, fail open hay degraded?

Khi Redis unavailable nhưng Inventory vẫn khỏe, một đường command có thể tiếp tục gọi Inventory trực tiếp. Ngược lại, khi Inventory source unavailable, không được lấy `stockHint=5` đã cache để tự xác nhận reservation.

| Tình huống | Đường đọc/hiển thị | Đường quyết định |
| --- | --- | --- |
| Redis miss/timeout | Load nguồn với bulkhead nếu được; có thể trả stale hợp lệ | Gọi source owner có thẩm quyền |
| Caffeine L1 cũ | Có thể hiển thị estimate với nhãn freshness nếu policy cho phép | Không dùng làm bằng chứng reserve/charge |
| Inventory DB/source down | Có thể hiển thị sản phẩm nhưng phải phân biệt không có khả năng chốt | **Không tự xác nhận** reservation; trả unavailable/pending theo contract |
| Pricing unavailable | Có thể hiển thị giá tham khảo đã được đánh dấu | Không tạo quote mới nếu không xác minh policy cần thiết |
| AuthZ source unavailable | UI tùy policy; không tự cấp quyền mới | Nhạy cảm: từ chối hoặc hoãn theo chính sách đã phê duyệt |
| Payment timeout | Hiển thị `PROCESSING/UNKNOWN` nếu phù hợp | Tra cứu operation ID/đối soát, không capture lại mù |
| Event bus/outbox lag | Read model có thể stale trong deadline | Command owner vẫn bảo vệ invariant; theo dõi lag |

**Fail closed** không có nghĩa luôn trả HTTP 500; có thể trả 409, 423, 429, 503, trạng thái xử lý hoặc một response domain phù hợp. Nhưng phải tránh nói “giao dịch thành công” khi chưa có bằng chứng authority.

### Không mở đường fallback tạo stampede

Nếu Redis L2 sập và 20 JVM đều chuyển mọi request đọc trực tiếp xuống database, tải nguồn có thể tăng gấp nhiều lần. Các bảo vệ cần thiết:

- Single-flight cho hot key trong từng JVM.
- Giới hạn connection/concurrency cho read fallback.
- Bounded queue, deadline và retry budget.
- Circuit breaker tùy loại lỗi, không gộp mọi lỗi nghiệp vụ vào lỗi hệ thống.
- Giữ stale **chỉ cho đường đọc được phép**, không cho đường commit.
- Metric phân biệt cache bypass, source command, background refresh và retry.

Các cơ chế này bảo vệ **khả dụng và chi phí**, nhưng không được dùng để nới lỏng invariant.

## 25. Thiết kế key, TTL và version để không trộn quyền quyết định

Khi dùng cache cho dữ liệu tham khảo:

```text
stockHint:v3:
  tenant=t9:
  warehouse=wh1:
  sku=desk42

priceHint:v5:
  tenant=t9:
  currency=VND:
  region=HCM:
  sku=desk42:
  customerClass=public
```

Cache key phải chứa đủ **đầu vào ảnh hưởng bản sao**. Nhưng **đủ key không biến value thành quyết định hợp lệ**.

### Một cached value có metadata

```java
public record StockHint(
    String tenantId,
    String warehouseId,
    String sku,
    long estimatedAvailable,
    long sourceVersion,
    Instant loadedAt,
    Instant hardExpiresAt
) {}
```

Với request đọc, app có thể kiểm tra `now < hardExpiresAt`, version floor và tenant scope. Với lệnh reserve, app **không lấy estimatedAvailable để bỏ qua conditional update**, dù bản hint vừa được load 1 ms trước.

### Không dùng version của cache làm version của nguồn

Một `redisVersion=42` có thể chỉ là số lần set một key trong Redis, không chứng minh Inventory DB đã commit `sourceVersion=42`. Tương tự `@Version` của một entity Catalog có thể không đại diện tồn kho của các kho khác nhau.

Khi dựng version guard:

- Version phải có **nguồn sinh và phạm vi so sánh rõ**.
- Không ghép hai aggregate khác owner vào một số version nếu không có quy tắc.
- Không reset/giảm version khi failover nếu thuật toán dựa vào monotonic guarantee.
- Không tái sử dụng sourceVersion cũ sau `DEL` nếu thiếu floor/generation.
- Không log token/PII vào metric labels không giới hạn.

## 26. Kiểm thử tính đúng dưới cạnh tranh, không chỉ kiểm tra cache hit

Một unit test mock `repository.getAvailable()` trả 1 rồi xác nhận `reserve()` thành công **không chứng minh không bán vượt tồn**. Cần concurrency/failure tests trên transaction source thật.

| Bài kiểm thử | Kịch bản | Kỳ vọng |
| --- | --- | --- |
| **Hai buyer tranh 1 stock** | A và B đồng thời reserve `qty=1` khi available=1 | Tối đa một reservation được chấp nhận, available không âm |
| **100 buyer tranh 10 stock** | 100 concurrent requests khác ID, mỗi request 1 | Không quá 10 thành công, source invariant vẫn đúng |
| **Retry trùng operation** | Client gửi cùng key/payload nhiều lần | Chỉ một stock debit, response/replay nhất quán |
| **Trùng key khác payload** | Cùng key nhưng sku/qty khác | Conflict, không gộp sai lệnh |
| **Commit nhưng mất ACK** | Source commit, HTTP response timeout | Retry tra operation status; không double-debit |
| **Crash trước COMMIT** | Kill process sau UPDATE nhưng trước COMMIT | Transaction rollback, không có reservation giả |
| **Crash sau COMMIT trước event** | Process chết khi chưa notify Redis | Outbox còn event để retry, source state đúng |
| **Redis hit v20 sau commit v21** | Cache chưa được evict | UI obey freshness contract; command không dùng v20 |
| **Stale refill** | Reader load v20, writer commit v21 và evict, reader put muộn | Guard từ chối hoặc read path không chấp nhận v20 |
| **Replica lag** | Read replica v20, primary v21 | Command vẫn dùng source owner; requiredVersion được tôn trọng |
| **Lease owner pause** | A giữ Redis lease rồi GC pause > TTL, B nhận lease | Source conditional update/fencing chặn xung đột |
| **Redis primary failover** | Lock/invalidation chưa replicate rồi failover | Không làm hỏng invariant nguồn |
| **Role revoke** | Token/cached role cũ sau khi policy thu hồi | Sensitive command bị từ chối theo contract |
| **Quote expired** | Cache có quote quá `validUntil` | Checkout không chốt giá hết hạn |
| **Quota voucher** | Nhiều người cùng redeem coupon cuối | Không vượt quota, dedup theo operation/user |
| **Multi-SKU reservation** | SKU thứ ba thiếu stock | All-or-nothing hoặc compensation theo workflow đã định nghĩa |
| **Payment unknown** | PSP capture thành công nhưng timeout | Không capture lại mù; đối soát đúng operation |
| **L1 stale nhiều JVM** | A evict Redis, B vẫn có Caffeine | Không ảnh hưởng correctness của command; read contract có giới hạn |
| **Cache outage burst** | L2 down, L1 cold trên 20 JVM | Source không bị làm ngập không giới hạn |

### Kiểm thử đồng thời có barrier

```text
Given:
    inventory(t9, sku42).available = 1
    2 clients A/B with different operation IDs
    both start reserve at a shared barrier
When:
    both call authoritative Inventory reserve
Then:
    acceptedCount = 1
    rejectedOrNotReservedCount = 1
    finalAvailable = 0
    acceptedReservationCount = 1
    no duplicate debit for each operation ID
```

Một kết quả đúng trong một lượt chạy **chưa đủ**; kiểm thử lặp với isolation/concurrency thật và inject pause/timeout tại các điểm race. Để đảm bảo source, dùng integration test với đúng database engine/transaction manager thay vì chỉ một database nhúng khác semantics.

## 27. Đọc hiểu metric để tránh tối ưu sai tầng

| Metric | Tầng | Câu hỏi |
| --- | --- | --- |
| `inventory_reserve_accepted_total` / `rejected_total` | Source command | Có bao nhiêu reservation thực được chấp nhận? |
| `inventory_invariant_violation_total` | Authoritative DB | Có vi phạm bất biến nào được phát hiện? |
| `command_idempotency_replay_total` | Owner | Retry trùng được xử lý như thế nào? |
| `command_conflicting_payload_total` | Owner | Có dùng một request ID cho lệnh khác? |
| `db_transaction_commit/rollback_total` | DB | Bao nhiêu transaction nguồn đã commit/rollback? |
| `source_command_latency_p95/p99` | Owner | Chi phí của quyết định thực tế là bao nhiêu? |
| `payment_unknown_age_seconds` | Payment workflow | Outcome nào cần đối soát? |
| `outbox_oldest_pending_age` / `consumer_lag` | Event | Invalidation/read model chậm bao lâu? |
| `cache_valid_hit_ratio` / `cache_bypass_total` | Caffeine/Redis | Bao nhiêu lượt đọc được phục vụ hợp lệ? |
| `sourceVersion_mismatch_total` | Cache validation | Bao nhiêu bản sao dưới requiredVersion? |
| `stale_refill_rejected_total` | Cache sink | Bao nhiêu loader trễ bị từ chối? |
| `ui_stock_hint_age_ms` | Read model | UI đang hiển thị tín hiệu cũ bao lâu? |
| `authz_decision_source_unavailable_total` | Security | Có thời điểm phải fail closed? |
| `origin_qps/latency/connections` | DB | Cache outage có làm nguồn quá tải? |
| `api_latency_p95/p99` / `error_rate` | API | Người dùng thấy latency và lỗi gì? |

**Phân biệt metric “lỗi cache” với “bất biến nguồn bị vi phạm”.** Cache hit ratio cao nhưng reserve vượt stock là thất bại nghiêm trọng. Cache hit ratio thấp mà source vẫn đúng có thể là vấn đề hiệu năng cần giải quyết, không phải bằng chứng sai giao dịch.

### Alert nên có

- Source invariant violation hoặc discrepancy inventory/ledger.
- Số operation `UNKNOWN` tăng, quá hạn đối soát.
- Outbox backlog tăng hoặc consumer ngừng tiến triển.
- Nhiều stale writes bị từ chối sau deploy/failover.
- Latency source command p99 tăng cùng lock contention.
- Cache outage làm DB connection pool bão hòa.
- Authorization source unreachable trên đường lệnh nhạy cảm.

Không dùng raw idempotency key, token, số tài khoản hoặc tenant-specific PII làm metric label cardinality lớn. Sử dụng outcome, operation type, source owner, error class, instance/partition; log/trace chi tiết cần được bảo vệ.

## 28. Bảng quyết định: có thể dùng cache cho thao tác này không?

| Câu hỏi | Nếu “có” | Hướng thiết kế |
| --- | --- | --- |
| Kết quả chỉ để hiển thị/gợi ý, sai trong giới hạn nhỏ không tạo cam kết? | Cache có thể phù hợp | Định nghĩa stale window, key/scope, TTL, quan sát age |
| Kết quả xác nhận chuyển tài sản, đặt chỗ hoặc quota? | Cache không đủ làm authority | Đưa command tới owner có transaction/constraint |
| Có nhiều client thực hiện đồng thời trên cùng resource? | Rủi ro check-then-act | Atomic conditional update hoặc lock/serializable strategy tại source |
| Client có thể retry khi timeout? | Có khả năng duplicate side effect | Idempotency key/unique operation, status lookup |
| Cập nhật phụ thuộc nhiều service? | Không có commit SQL chung mặc định | Saga/state machine, outbox, inbox, compensation |
| Có worker cũ tiếp tục sau lease TTL? | Có khả năng stale side effect | Source validation hoặc fencing tại sink |
| Có read replica/cache bị lag? | Hiển thị stale có thể xảy ra | Freshness contract, requiredVersion, primary/owner ở đường quyết định |
| Cache value chứa role/quyền? | Có rủi ro revoke không kịp | Authorization theo policy ở action boundary |
| Lệnh được đánh dấu thành công khi Redis evict thất bại? | Database có thể đã commit | Tách source outcome khỏi cache cleanup; event retry/repair |
| Có yêu cầu audit/đối soát? | Cache không đủ làm chứng từ | Lưu operation/result/ledger record tại source |

### Tóm lại theo mức bảo đảm

**Mức A — dữ liệu hiển thị:** Caffeine/Redis/CDN, TTL, negative caching, stale-while-revalidate nếu nghiệp vụ cho phép. Ghi rõ thời điểm `lastUpdatedAt` và trường hợp bản sao không đầy đủ.

**Mức B — đọc có yêu cầu version:** Caffeine/Redis chỉ trả value khi đạt `minimumVersion`, hard deadline và quyền. Nếu không đạt, đọc nguồn/replica đủ mới có deadline; không hạ mức độ nhất quán một cách im lặng.

**Mức C — command có invariant:** source owner dùng transaction/constraint/conditional update, permission và idempotency; value cache có thể hỗ trợ UI hoặc precheck **nhưng không thay quyết định commit**.

**Mức D — workflow xuyên hệ thống:** mỗi owner bảo vệ transaction cục bộ, trao đổi operation IDs/events bền, retry/idempotent consumers, saga/compensation và đối soát trạng thái. Không dựa vào một Redis lock để hứa atomic commit toàn cụm.

## 29. Bài tập thiết kế: flash sale, coupon và payment

Một sàn thương mại chạy **12 Spring instances**. Tầng đọc có Caffeine L1 ở từng JVM, Redis L2 dùng chung và CDN cache product page. Inventory PostgreSQL là nguồn chuẩn tồn kho; Pricing giữ price quotes, Promotion quản lý voucher quota; Payment service gọi một PSP bên ngoài. Product `desk42` chỉ còn **10 đơn vị**; một voucher có quota **5 lượt**. Trong flash sale, có **30.000 người truy cập/giây**, trong đó 500 request/giây gửi lệnh mua.

Thông tin hiện tại:

```text
Product read model:
  cached stock hint = 10
  cached list price = 1,490,000 VND
  loadedAt = 10:00:00
  hardExpiresAt = 10:01:00

Inventory source:
  available = 10
  sourceVersion = 28

Promotion source:
  remainingRedemptions = 5

Checkout:
  payment timeout occasionally 3 seconds
  multiple client retries on network error
```

**Timeline lỗi cần phân tích:**

1. Tại 10:00:05, 100 request đồng thời đọc Redis và đều thấy `stockHint=10`.
2. 100 request đều gửi `POST /checkout`; một số dùng cùng idempotency key do retry.
3. Buyer A reserve một đơn vị, Inventory commit version 29.
4. Caffeine của instance B vẫn giữ stock hint version 28.
5. Read replica của Inventory còn version 28 trong khi primary đã version 29.
6. Một worker cache đọc version 28 trước commit, bị pause rồi put version 28 sau invalidation.
7. Pricing đổi policy giảm giá; voucher quota gần hết.
8. PSP capture thành công nhưng trả timeout; client lặp `POST /checkout`.
9. Publisher outbox mất kết nối tới Redis và broker trong 30 giây.
10. Redis failover xảy ra khi một distributed lock vừa được client acquire.

**Yêu cầu:**

1. Chỉ rõ source owner và invariant riêng cho Inventory, Promotion, Pricing, Order và Payment.
2. Phân biệt `GET product page` được phép stale với `POST checkout` không được tự quyết định trên cache.
3. Thiết kế SQL guarded update để Inventory không reserve quá 10 đơn vị dù 100 request đồng thời.
4. Thiết kế idempotency key scope, unique constraint và payload hash để retry không double-debit.
5. Nếu một request idempotency trùng đã được commit nhưng response mất, endpoint phải trả gì hoặc cho phép truy vấn gì?
6. Mô tả cách Promotion áp quota 5 lượt bằng điều kiện trong source transaction; vì sao Redis GET remaining=5 không đủ?
7. Nếu giá tham khảo khác quote hợp lệ của Pricing, Checkout phải phản hồi/điều chỉnh như thế nào?
8. Khi PSP timeout sau capture, vì sao không gọi capture lần nữa bằng operation ID mới?
9. Thiết kế state machine `PENDING → STOCK_RESERVED → PAYMENT_PENDING → CONFIRMED` và đường fail/compensation.
10. Redis L2 đã evict version 28 nhưng Caffeine B còn version 28: làm sao ngăn B dùng value ấy làm quyết định? Đường đọc UI xử lý ra sao?
11. Reader load version 28 trước commit version 29 rồi put muộn: mô tả version floor/generation/CAS phù hợp.
12. Read replica lag có thể làm user thấy `còn 10` sau khi đã mua một đơn vị. Hành vi nào vẫn an toàn, hành vi nào sai?
13. Redis lock TTL 5 giây mà worker A GC pause 8 giây: nguồn phải tự bảo vệ những gì?
14. Sau process crash, outbox giúp invalidation/read model recovery như thế nào và vì sao event có thể lặp?
15. Khi Redis hoàn toàn unavailable, đưa ra **hai policy riêng** cho product GET và checkout POST; giải thích giới hạn nguồn và fail-closed.
16. Nêu ít nhất 10 metric/alert để đo invariant, idempotency, source p99, cache age, outbox backlog, unknown payment và stale refill.

### Gợi ý kiểm tra thiết kế

- Chỉ Inventory source có quyền xác nhận `reservation accepted`, không phải cache.
- Một UPDATE có `WHERE available >= :qty` và ràng buộc nguồn giúp tránh oversell trên row phù hợp.
- Một idempotency key gắn unique constraint và payload fingerprint giúp không áp lệnh trùng.
- Pricing/Promotion có authority riêng; quote và quota phải được kiểm tra theo policy.
- PSP timeout có thể có nghĩa **đã xử lý nhưng mất ACK**; lưu operation ID và đối soát.
- Redis/Caffeine/CDN vẫn có thể hiển thị thông tin cũ trong contract cho phép; chúng **không được cấp quyền commit**.
- Version guard giảm stale read/re-fill, còn source conditional update mới chặn invariant sai.
- Outbox giữ bền **ý định event** trong DB transaction nhưng không tự tạo atomic transaction với Redis/PSP.

## 30. Checklist trước khi triển khai

- [ ] Mỗi nhóm dữ liệu có **authoritative owner** và quyền ghi được mô tả, không nhầm Redis read cache với source.
- [ ] Phân loại rõ view/read hint và command có nghĩa vụ/side effect.
- [ ] Invariant nghiệp vụ được viết dưới dạng điều kiện có thể test (`available >= 0`, quota, state transition, uniqueness).
- [ ] Invariant được kiểm tra **tại nơi có thẩm quyền khi ghi**; không chỉ `GET` Redis/Caffeine.
- [ ] Các command đồng thời có SQL conditional update/CAS/lock/isolation phù hợp và được test bằng DB thật.
- [ ] Có DB constraints bổ sung cho trường hợp code kiểm tra sai hoặc writer khác bỏ qua service.
- [ ] Có idempotency key scoped theo tenant/operation, unique constraint, payload fingerprint và outcome reuse.
- [ ] Client timeout được coi là kết quả **có thể không rõ**, không tự tạo operation mới để retry side effect.
- [ ] Lệnh liên quan thanh toán/số dư có ledger/transaction/audit tại owner, không dùng cached balance để debit.
- [ ] Giá chốt và voucher quota được Pricing/Promotion xác nhận; quote có scope/version/validity.
- [ ] Các thao tác quyền nhạy cảm xác nhận policy theo required freshness, không dùng grant cũ khi revoke phải có hiệu lực.
- [ ] Read replica/Redis lag không làm đường command chấp nhận dữ liệu cũ thành quyết định.
- [ ] Các tầng Caffeine/Redis/CDN có cache key theo tenant, policy, locale, currency và scope thích hợp.
- [ ] Soft TTL/hard TTL/business deadline không bị reset khi chuyển giữa L1/L2/CDN.
- [ ] Invalidation được thiết kế hậu commit hoặc qua outbox; Redis DEL không phải atomic SQL commit.
- [ ] Có version floor/tombstone/generation/CAS để chặn stale refill nếu độ mới đường đọc đòi hỏi.
- [ ] Có fan-out/TTL/reconciliation cho Caffeine nhiều JVM và Redis failover theo failure model.
- [ ] Distributed lock chỉ được dùng trong phạm vi guarantee đã hiểu; worker cũ sau TTL vẫn bị source guard/fencing xử lý.
- [ ] Multi-service workflow có states, operation IDs, saga/compensation và retry/đối soát idempotent.
- [ ] Không giữ transaction nguồn mở qua HTTP call PSP hoặc lock phân tán lâu mà không có chủ đích.
- [ ] Có chính sách khi authoritative source unavailable: fail closed/defer phù hợp; không chấp nhận command từ cache.
- [ ] Cache outage/cold start không tạo source stampede; có bulkhead, timeout, bounded concurrency, retry budget.
- [ ] Integration test race, duplicate, rollback, crash-after-commit, failover và replica lag đều PASS.
- [ ] Đã định nghĩa sự khác biệt giữa “cache hit hợp lệ”, “source transaction accepted” và “payment confirmed”.
- [ ] Dashboard/alert quan sát invariant, outbox, idempotency, reconciliation, source QPS/p99, cache staleness và trạng thái unknown.

## Kết luận

**Cache tăng tốc việc đọc thông tin; nguồn có thẩm quyền quyết định liệu một giao dịch có được chấp nhận và commit hay không.** Trong hệ thống DATA_CACHING dùng Caffeine, Redis hoặc Spring Cache, value còn TTL, cache hit cao, distributed lock đang được giữ hay replica vừa trả dữ liệu đều **không thay thế** kiểm tra invariant, authorization, idempotency và transaction của domain owner. Với tồn kho, giá, quota, thanh toán và quyền, hãy đưa điều kiện quyết định vào atomic update/constraint hoặc service sở hữu; với workflow nhiều dịch vụ, dùng state machine, outbox, retry an toàn, compensation và đối soát. Cache có thể phục vụ các view với hợp đồng độ mới rõ ràng, nhưng mọi tác dụng nghiệp vụ quan trọng phải có bằng chứng cuối cùng từ nguồn và cơ chế commit đáng tin.
