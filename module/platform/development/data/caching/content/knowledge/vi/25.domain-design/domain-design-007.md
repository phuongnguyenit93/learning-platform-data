# Xử lý độ mới của giá, khuyến mãi và tồn kho

## 1. Vì sao “cache đúng” trong thương mại điện tử không đồng nghĩa “cache còn TTL”?

Một trang sản phẩm có thể hiển thị:

```text
SKU: LAPTOP-42
Giá niêm yết:       25.000.000 VND
Giá sau khuyến mãi: 22.500.000 VND
Tồn kho hiển thị:   7 sản phẩm
```

Tại thời điểm người dùng xem trang, thông tin này có thể đến từ Caffeine L1, Redis L2 hoặc CDN. Nhưng trong vài giây sau:

- Bộ phận vận hành đổi giá từ 25 triệu thành 24 triệu đồng.
- Chương trình giảm 10% hết hạn đúng 00:00.
- Hai khách khác cùng đặt 6 sản phẩm, làm số lượng có thể bán giảm mạnh.

Nếu API vẫn trả giá hoặc số lượng cũ vì cache entry còn 60 giây TTL, có thể xuất hiện:

1. **Hiển thị sai:** người dùng nhìn thấy giá hoặc khuyến mãi đã hết hiệu lực.
2. **Ra quyết định sai:** ứng dụng tính tổng tiền checkout bằng giá cũ thay vì kiểm tra điều kiện hiện hành.
3. **Hứa bán hàng không thể giao:** hệ thống chấp nhận đặt vượt tồn kho vì dựa vào cached quantity.
4. **Lệch quyền lợi:** coupon đã dùng, vượt ngân sách hoặc bị thu hồi vẫn được áp dụng.

**Cache là bản sao dùng để tối ưu đường đọc, không phải nguồn thẩm quyền cho các quyết định tiền và tồn kho.** Với những quyết định có tác động tài chính hoặc cam kết hàng hóa, cần xác định rõ thời điểm chốt, revision, chính sách giữ giá và thao tác giao dịch ở nguồn có thẩm quyền.

Bài thuộc chương **Thiết kế nghiệp vụ** của module **DATA_CACHING**. Mục tiêu của module là giảm độ trễ và tải nguồn dữ liệu nhưng vẫn kiểm soát tính đúng đắn, độ mới và dung lượng; thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán và ứng dụng Caffeine, Redis, Spring Cache để đo hiệu quả vận hành. Ở đây, thiết kế cache được dẫn dắt từ **bất biến nghiệp vụ của giá, khuyến mãi và tồn kho**, không bắt đầu bằng việc chọn một con số TTL chung.

Sau bài này, bạn có thể:

1. Phân biệt **giá tham khảo**, **giá báo cho khách**, **giá đã được chốt trên đơn**, và chính sách điều chỉnh giá.
2. Phân biệt **khuyến mãi đang hiển thị** với **quyền đủ điều kiện và ngân sách/limit áp dụng thực sự**.
3. Phân biệt **tồn kho quan sát**, **available-to-promise**, **reservation** và **cam kết giao hàng**.
4. Định nghĩa **freshness budget** theo loại dữ liệu và điểm quyết định nghiệp vụ.
5. Thiết kế cache key đủ tenant, thị trường, tiền tệ, price list, customer segment, campaign revision và warehouse/stock scope.
6. Kết hợp TTL, invalidation sau commit, outbox, revision/generation guard và bounded fallback.
7. Dùng Caffeine/Redis/Spring Cache đúng vai trò, không dùng cache để quyết định bán vượt hàng.
8. Kiểm thử race cập nhật giá, đúng mốc giờ khuyến mãi, tranh đặt hàng, sự kiện lặp/mất và cache outage.

## 2. Ba domain khác nhau dù cùng xuất hiện trên trang sản phẩm

| Dữ liệu | Câu hỏi nghiệp vụ | Tốc độ thay đổi | Hậu quả khi stale | Ranh giới quyết định |
| --- | --- | --- | --- | --- |
| **Giá** | Khách phải trả bao nhiêu, theo price list/currency nào? | Theo bảng giá, thuế, hợp đồng, flash sale | Hiển thị sai; tính tổng tiền không đúng | Pricing/quote/checkout |
| **Khuyến mãi** | Ai đủ điều kiện, giảm bao nhiêu, còn ngân sách/lượt áp dụng không? | Theo lịch, user, coupon usage, quota | Áp mã hết hạn hoặc vượt ngân sách | Promotion eligibility/redemption |
| **Tồn kho** | Còn bao nhiêu có thể hứa bán tại kho/kênh này? | Từng đơn, nhập/xuất, hold, hủy, trả hàng | Oversell, trải nghiệm hủy đơn | Inventory reservation/commit |

**Không gom các field vào một bản ghi cache duy nhất mà không hiểu vòng đời của chúng.** Giá có thể được cập nhật theo phiên bản bảng giá, khuyến mãi hết hạn theo đồng hồ, còn tồn kho đổi theo từng lần đặt hàng. Một `ProductDetailDTO` chứa cả ba trường thường phải chấp nhận policy **theo từng phần**, hoặc được coi là một snapshot đã chốt ở một thời điểm với giới hạn sử dụng rõ.

### 2.1. Ba loại “đúng” khác nhau

- **Đúng về hình thức:** response chứa field kiểu dữ liệu hợp lệ, JSON parse thành công.
- **Đúng về phiên bản:** dữ liệu thuộc revision/generation hoặc khoảng hiệu lực mà reader yêu cầu.
- **Đúng về quyết định nghiệp vụ:** giá được xác nhận ở bước checkout; coupon được kiểm tra và tiêu dùng đúng limit; tồn kho được đặt giữ nguyên tử.

Một cache hit 99,9% không bảo đảm ba loại đúng này. Nếu trả tồn kho cũ rất nhanh rồi chấp nhận đơn dựa vào đó, hệ thống chỉ **sai nhanh hơn**.

## 3. Mô hình luồng đọc và luồng chốt giao dịch

```mermaid
flowchart TD
    U["Người dùng mở trang sản phẩm"] --> P["Product-page aggregation"]
    P --> L1["Caffeine L1 (dữ liệu hiển thị)"]
    L1 -->|Miss| L2["Redis L2 (snapshot/version)"]
    L2 -->|Miss| S["Pricing / Promotion / Inventory read APIs"]
    S --> DB["Nguồn dữ liệu có thẩm quyền"]
    P --> D["Hiển thị giá, ưu đãi, dự kiến còn hàng"]
    D --> C["Người dùng xác nhận đặt hàng"]
    C --> Q["Pricing quote / current policy validation"]
    Q --> E["Promotion eligibility + redemption guard"]
    E --> R["Inventory atomic reservation"]
    R --> T["Order commit / payment workflow"]
    T --> O["Transactional outbox / invalidation events"]
    O -. "Nâng revision, xóa/cập nhật bản sao" .-> L2
    O -. "Thông báo hoặc version guard" .-> L1
```

**Đường hiển thị** ưu tiên độ trễ và khả dụng có giới hạn, có thể dùng dữ liệu cũ đã gắn nhãn theo chính sách. **Đường chốt giao dịch** phải tái xác minh các bất biến nghiệp vụ ở nguồn phù hợp; không chuyển thẳng giá/tồn kho cache trong browser thành lệnh ghi có hiệu lực.

### 3.1. Ranh giới hợp đồng giữa các service

Hãy định nghĩa output theo ý nghĩa nghiệp vụ thay vì trả một `long quantity` hoặc `BigDecimal price` trơ trọi:

```json
{
  "sku": "LAPTOP-42",
  "currency": "VND",
  "displayPrice": "25000000",
  "priceListId": "retail-vn",
  "priceRevision": 73,
  "promotionRevision": 18,
  "inventoryRevision": 291,
  "observedAt": "2026-12-05T03:00:00Z",
  "availabilityLabel": "LOW_STOCK",
  "displayOnly": true
}
```

Đây là **một ví dụ response hiển thị**, không phải schema chung bắt buộc. `observedAt` cho biết thời điểm quan sát/kiểm chứng theo hợp đồng, không tự chứng minh hàng còn ở thời điểm checkout. Các `revision` nên do nguồn có thẩm quyền cấp, không suy từ thời điểm ghi Redis.

## 4. Định nghĩa freshness budget theo hành động

Trước khi cấu hình TTL, hỏi:

1. Đọc cache phục vụ **hiển thị**, **gợi ý**, **báo giá**, hay **ghi đơn**?
2. Nếu thông tin cũ N giây, ai chịu tổn thất và hệ thống được phép làm gì?
3. Có mốc **hard validity** nào, ví dụ coupon hết hạn lúc 00:00 hoặc báo giá hết hạn sau 5 phút?
4. Có cơ chế invalidation tin cậy sau commit không, hay chỉ dựa vào TTL?
5. Khi Redis/origin lỗi, có thể phục vụ bản cũ hay phải từ chối quyết định?

Một bảng **ví dụ để thảo luận**, không phải con số production:

| Use case | Freshness mong muốn | Có thể stale khi lỗi? | Kiểm tra lại ở đâu? |
| --- | --- | --- | --- |
| Trang danh mục, giá gợi ý | Vài chục giây đến vài phút nếu business cho phép | Có thể trong giới hạn rõ và có nhãn | Pricing/checkout |
| Giá checkout cần xác nhận | Theo pricing policy đang hiệu lực hoặc quote đã phát còn hạn | Không chốt giá từ bản cache chưa xác nhận | Pricing quote/transaction |
| Banner khuyến mãi công khai | Đến trước thời điểm kết thúc campaign | Có thể hiển thị cũ rất ngắn nếu chấp nhận, nhưng không áp ưu đãi sai | Promotion eligibility |
| Coupon cá nhân, quota còn lại | Theo trạng thái đủ điều kiện và lượt sử dụng hiện tại | Không tiêu coupon bằng cache cũ | Redemption atomic check |
| Badge “còn hàng” | Độ cũ nhỏ, mang tính tham khảo | Có thể khi UI ghi rõ, tùy policy | Inventory reservation |
| Giữ hàng trong giỏ | Phải có token reservation còn hạn | Không dùng stale để kéo dài hold | Inventory reservation ledger |
| Chốt đơn và giảm tồn | Nhất quán nguyên tử theo phạm vi SKU/kho/kênh | Không chấp nhận oversell vì cache lỗi | Transaction/atomic reservation |

### 4.1. Stale budget không nhất thiết là một TTL

Một chính sách có thể gồm:

```text
freshUntil: thời điểm dữ liệu được phép phục vụ như bản mới
displayStaleUntil: thời điểm cuối được hiển thị snapshot cũ khi nguồn lỗi
businessValidUntil: thời điểm domain còn cho phép dùng giá/khuyến mãi
storageExpireAt: thời điểm cache provider được phép xóa vật lý
```

Chúng có thể khác nhau. **Giữ entry trong Redis 10 phút không có nghĩa giá đó có hiệu lực 10 phút.** TTL vật lý chỉ là vòng đời bản sao, không phải lời hứa thương mại.

### 4.2. Sai lầm thường gặp: gia hạn độ mới sau cache hit

Không đổi `observedAt` hay `loadedAt` thành thời điểm hiện tại mỗi khi phục vụ một bản cache cũ. Làm vậy biến dữ liệu không được kiểm chứng thành “mới” mãi mãi và che giấu origin outage.

## 5. Giá niêm yết, giá báo, giá chốt và chính sách giữ giá

“Giá sản phẩm” không phải luôn là một giá trị. Có thể có:

- **List/display price:** giá tham khảo trên trang sản phẩm.
- **Price-list price:** theo thị trường, tenant, kênh, tier hoặc hợp đồng.
- **Promotional effective price:** sau quy tắc ưu đãi theo điều kiện hiện hành.
- **Quoted price:** giá được hệ thống báo cho một basket/customer cụ thể, có ID và thời hạn.
- **Committed order price:** giá đã chốt theo điều khoản giao dịch và được lưu trên đơn.

Một `PriceView` trong Redis có thể phù hợp để hiển thị. Nhưng **không bắt khách thanh toán theo giá vừa đọc từ cache** nếu policy yêu cầu lấy bảng giá hiện tại hoặc sử dụng một quote có hiệu lực.

### 5.1. Snapshot giá phục vụ hiển thị

```json
{
  "sku": "LAPTOP-42",
  "market": "VN",
  "currency": "VND",
  "priceListId": "retail-2026",
  "basePrice": "25000000",
  "priceRevision": 73,
  "effectiveFrom": "2026-12-01T00:00:00Z",
  "effectiveUntil": "2026-12-07T17:00:00Z",
  "loadedAt": "2026-12-05T03:00:00Z"
}
```

Số tiền nên dùng **đơn vị tiền tệ xác định** với `BigDecimal` (hoặc integer minor units có quy tắc rõ). Tránh số thực floating-point làm giá tiền; thống nhất rounding, tax-inclusive/exclusive và currency scale.

### 5.2. Quote là một hợp đồng khác với cache price

Ví dụ:

```json
{
  "quoteId": "Q-83417",
  "customerScope": "account-17",
  "basketHash": "hash-of-validated-basket",
  "currency": "VND",
  "items": [
    {"sku": "LAPTOP-42", "quantity": 1, "unitPrice": "22500000"}
  ],
  "pricingRevision": 73,
  "promotionRevision": 18,
  "validUntil": "2026-12-05T03:05:00Z",
  "status": "ISSUED"
}
```

Một quote có thể được lưu trong hệ thống bền hoặc cache theo contract, nhưng **quote ID không tự là quyền thanh toán**. Khi chốt:

1. Xác thực chủ quote, basket, quantity, currency và thời hạn.
2. Xác định chính sách: **giữ nguyên giá đã báo trong thời hạn** hay **tính lại giá ở checkout**.
3. Kiểm tra ưu đãi/coupon theo điều khoản của quote.
4. Reserve tồn kho và tạo order theo transaction/saga phù hợp.
5. Đảm bảo retry cùng `idempotencyKey` không tạo đơn/chiết khấu lặp.

**Đừng âm thầm đổi giá từ 22,5 triệu lên 24 triệu ở bước thanh toán** nếu điều khoản đã hứa giữ giá; cũng không cố giữ giá cũ khi quote hết hạn nếu policy không cho phép. Đây là quyết định nghiệp vụ cần thể hiện trong API/UX.

### 5.3. Khi giá thay đổi, phiên bản quan trọng hơn TTL

```text
t0: priceRevision=73, giá 25.000.000
t1: DB COMMIT revision=74, giá 24.000.000
t2: Redis có thể vẫn còn revision 73
t3: Request checkout yêu cầu minPricingRevision=74
```

Ở `t3` không được chấp nhận cached revision 73 chỉ vì TTL còn 30 giây. Reader phải tải revision đủ mới, hoặc đưa ra lỗi/tạm dừng chốt nếu không có nguồn thẩm quyền sẵn sàng. Nếu business **cho phép giữ giá quote revision 73**, hệ thống phải nhận diện quote hợp lệ riêng, không suy từ việc một cache key còn tồn tại.

## 6. Khuyến mãi: freshness theo lịch, điều kiện và ngân sách

Một campaign khuyến mãi có nhiều lớp:

```text
Campaign definition:
  promoId, startAt, endAt, discount rule, eligible SKUs/segments

Eligibility:
  tenant, customer, membership tier, geographic region, basket

Budget/quotas:
  maxRedemptions, perCustomerLimit, remainingBudget, redeemedCount

Redemption:
  consume coupon/slot, bind to order, idempotent commit/rollback
```

**Không lưu một `isEligible=true` duy nhất trong cache theo `promoId` rồi dùng cho mọi khách.** Quyền áp dụng có thể phụ thuộc user, basket, trạng thái membership và số lần đã sử dụng.

### 6.1. Đúng tới mốc giờ chuyển pha

Ví dụ campaign:

```text
Start: 2026-12-05 10:00 Asia/Ho_Chi_Minh
End:   2026-12-05 10:30 Asia/Ho_Chi_Minh
Quy tắc thời gian: [startAt, endAt) = bắt đầu inclusive, kết thúc exclusive
```

Nếu campaign end lúc 10:30, cached banner hoặc promotion rule có TTL 30 phút và tạo lúc 10:20, không nên tiếp tục quảng cáo “đang giảm” tới 10:50 như chưa có gì xảy ra. **TTL hiệu lực tối đa phải tôn trọng deadline của campaign**, ví dụ:

```text
effectiveCacheTtl = min(configuredTtl, endAt - now, nextKnownRuleBoundary - now)
```

Đồng thời cần invalidation/recalculation khi có thay đổi sớm, ví dụ campaign bị thu hồi lúc 10:15. TTL ngắn tới deadline không thay sự kiện hủy.

### 6.2. Eligibility snapshot khác redemption atomic

Một phép tính “đủ điều kiện tham gia” có thể được cache ngắn để hiển thị nút “Áp dụng” nếu policy cho phép. Nhưng một coupon chỉ được dùng **tối đa một lần/user** phải được tiêu dùng bằng thao tác có kiểm tra nguyên tử hoặc cơ chế đảm bảo tương đương. Hai người/thiết bị có thể cùng thấy `eligible=true` từ cache; chỉ một redemption thực sự được phép commit nếu limit là 1.

### 6.3. Khuyến mãi chồng nhau cần ruleset revision

Nếu chính sách “không cộng dồn” đổi thành “cho phép cộng dồn” trong một đợt deploy, cached result chỉ mang `promoId` mà không gắn **rule-set revision/stacking policy** có thể sai dù giá gốc không đổi.

Một key hoặc envelope thường cần phân biệt:

```text
market | tenant | customerSegment | basketSignature
| priceListRevision | promotionRuleRevision | effectiveTimeWindow
```

Không đưa raw token, email, dữ liệu nhạy cảm hoặc một request ID mới mỗi lần vào key. Với promotion per-customer, cần kiểm tra quyền trên mỗi request và cân nhắc không cache kết quả nhạy cảm.

## 7. Tồn kho: “đang hiển thị” khác “có thể hứa bán”

Các khái niệm:

- **On-hand:** số lượng vật lý theo sổ kho.
- **Allocated/reserved:** hàng đã dành cho đơn, đơn chưa hoàn tất hoặc lệnh chuyển kho.
- **Safety stock:** lượng dự phòng không nên bán.
- **Available-to-promise (ATP):** số lượng có thể tiếp nhận cam kết theo công thức đã được nghiệp vụ xác nhận.
- **Available-to-sell (ATS):** khái niệm đôi khi dùng trong hệ thống bán lẻ; phải định nghĩa hợp đồng nếu khác ATP.

Một mô hình đơn giản:

```text
available = max(0, onHand - reserved - safetyStock)
```

Trong thực tế có thể còn incoming stock, preorders, backorders, channels, warehouse routing, damaged stock, pack size và reservation expiry. **Không dùng công thức trên như chuẩn bắt buộc của mọi hệ thống**.

### 7.1. Vì sao cache số nguyên tồn kho không an toàn để chốt đơn?

```mermaid
sequenceDiagram
    participant A as Khách A
    participant B as Khách B
    participant C as Redis cache (available=1)
    participant I as Inventory DB
    A->>C: GET available(SKU)=1
    B->>C: GET available(SKU)=1
    A->>I: Đặt 1 món
    B->>I: Đặt 1 món
    Note over I: Nếu không có atomic guard, cả hai có thể được chấp nhận
```

Không thể tránh oversell chỉ bằng TTL=1 giây hoặc `SETNX` trên key cache của inventory. Cần **điều kiện ghi nguyên tử** ở inventory source/ledger, hoặc một reservation service được chứng minh bảo toàn bất biến trong tình huống retry, failover và nhiều node.

### 7.2. UI hiển thị nên dùng những nhãn không hứa quá mức

Ví dụ:

```text
“Còn hàng” / “Sắp hết” / “Cần kiểm tra lại”
“Tình trạng tồn kho cập nhật lúc 10:02”
“Giỏ hàng không giữ hàng; chỉ giữ sau khi đặt hàng thành công”
```

Khi tồn kho biến động rất nhanh, một nhãn trạng thái với timestamp có thể hợp lý hơn hiển thị “còn chính xác 7 món” dựa vào snapshot cũ.

## 8. Những bất biến cần giữ trong quá trình chốt đơn

Một số bất biến thường gặp:

| Bất biến | Nguồn kiểm tra | Vì sao cache read không đủ? |
| --- | --- | --- |
| Không bán vượt available của kho/kênh | Inventory transaction/atomic reservation | Concurrent reads cùng thấy số cũ |
| Coupon single-use không được tiêu hai lần | Promotion redemption ledger | Cache eligibility không phải atomic consumption |
| Không vượt campaign budget | Budget reservation/ledger với atomic check | Hai đơn song song cùng thấy budget cũ |
| Tổng giá trên order khớp quote/policy | Pricing quote validation + order snapshot | Giá hiển thị có thể đã hết hiệu lực |
| Payment retry không tạo order kép | Idempotency/unique constraint | Cache key không tự giải quyết retry |
| Không hoàn tất đơn khi một bước bắt buộc thất bại | Transaction/saga + compensation | Redis/cache put không commit cùng DB |

**Phân biệt trạng thái tham khảo và trạng thái có ràng buộc pháp lý/tiền tệ.** Mọi thứ trên trang có thể được cập nhật bất đồng bộ, nhưng việc chốt đơn phải thể hiện hợp đồng rõ nếu nguồn dữ liệu tạm mất.

## 9. Cache key phải giữ đúng ngữ cảnh nghiệp vụ của từng loại dữ liệu

Một key chỉ chứa `sku` có thể trả nhầm:

- Giá của tenant A cho tenant B;
- Giá VND cho khách đang xem USD;
- Giá B2B cho khách retail;
- Tồn kho kho Hà Nội cho khách được phục vụ từ kho TP.HCM;
- Khuyến mãi theo thành viên VIP cho khách không đủ điều kiện.

### 9.1. Ba nhóm key đề xuất theo hợp đồng

```text
PriceDisplayV4:
  tenantId / market / channel / priceListId / sku / currency
  + segment (nếu ảnh hưởng giá)
  + priceRuleRevision hoặc namespace generation phù hợp

PromotionDisplayV3:
  campaignId / ruleRevision / market / channel / eligibilitySegment
  + effectiveWindow (nếu cần)

InventoryAvailabilityV2:
  sku / fulfillmentRegion / warehousePool / salesChannel
  + inventoryRevision hoặc generation floor theo policy
```

Đây là **mẫu tư duy**, không phải yêu cầu đưa mọi field vào mọi key. Nếu giá hoàn toàn không phụ thuộc segment thì thêm segment chỉ gây cache fragmentation; nếu inventory là tồn kho toàn kênh và các kho được cộng chung, key phải phản ánh đúng scope nghiệp vụ thực tế.

### 9.2. Biểu diễn key ổn định, tránh collision

Ghép thẳng:

```text
tenant + ":" + sku
```

có thể đụng key khi input chứa dấu `:`. Dùng validation chặt, canonical encoding, length-prefix hoặc một immutable composite key với serializer rõ. Nếu Redis dùng chung nhiều service, key cần namespace app/environment/schema/region. **Không đưa raw password, access token, cookie hoặc PII vào Redis key**; nó có thể xuất hiện trong log và công cụ vận hành.

### 9.3. Key không thay kiểm tra quyền

`tenantId` do client truyền phải được kiểm tra với principal thật, không chỉ dùng làm thành phần cache key. Cache hit chỉ an toàn nếu response thuộc đúng phạm vi truy cập. Với promotion per-user, cân nhắc tách dữ liệu campaign công khai khỏi phần kiểm tra eligibility/limits theo user.

## 10. TTL theo sự kiện và deadline, không chỉ một hằng số

Giả sử:

```text
configuredTtl     = 120s
campaign.endAt    = t + 25s
priceList.validTo = t + 90s
```

Đối với một view phụ thuộc cả giá và campaign, **cửa sổ fresh** cần bị chặn bởi deadline gần nhất trong các ràng buộc đã biết. Mô hình:

```text
freshUntil = min(
  loadedAt + configuredFreshness,
  nextPriceBoundary,
  nextPromotionBoundary,
  nextInventoryPolicyBoundary
)
```

Nhưng mô hình này **chưa xử lý thay đổi sớm** không có trong lịch (admin tắt promotion, giá bị sửa khẩn cấp, kho bị kiểm kê). Khi đó cần invalidation/version notification sau commit.

### 10.1. Soft TTL và hard validity

Ví dụ cache:

```json
{
  "schemaVersion": 4,
  "sourceRevision": 74,
  "loadedAt": "2026-12-05T03:00:00Z",
  "freshUntil": "2026-12-05T03:00:30Z",
  "displayStaleUntil": "2026-12-05T03:02:00Z",
  "businessValidUntil": "2026-12-05T03:01:00Z",
  "payload": {"sku": "LAPTOP-42", "displayPrice": "24000000"}
}
```

Nếu policy chỉ cho phép hiển thị giá hợp lệ trước `businessValidUntil`, một snapshot còn nằm trong Redis nhưng đã quá `businessValidUntil` không được phục vụ như giá hiện hành. `displayStaleUntil` cũng không tự vượt qua giới hạn hợp đồng giá. Với tồn kho, **hard validity của quyết định bán thường là thao tác reservation tại thời điểm đó**, không phải một timestamp snapshot.

### 10.2. Retention dài hơn freshness

Nếu muốn giữ một bản công khai cũ để phục vụ khi upstream lỗi, Redis TTL vật lý phải đủ dài để entry còn tồn tại trong giới hạn fallback; reader vẫn phải kiểm tra soft TTL và hard stale limit. Nếu dùng `SET key value EX 30`, key bị xóa sau 30 giây, không có body cũ để fallback sau đó.

**Chỉ cho phép stale trong những trường hợp nghiệp vụ chấp nhận.** Không dùng “stale-if-error” để hoàn tất một đơn hàng bằng coupon đã thu hồi hoặc với stock không còn.

### 10.3. Jitter và thời điểm khuyến mãi hết hạn

Để tránh hàng loạt entry hết TTL cùng lúc, có thể thêm jitter ngẫu nhiên/ổn định theo key vào cache lifecycle. Nhưng nếu campaign dừng lúc 10:30, **jitter không được kéo validity sang 10:31**. Phân tán thời điểm refresh bằng cách kết thúc sớm hơn hard deadline, không kéo dài qua deadline.

## 11. Giá hiển thị trong Spring Cache: chỉ lưu snapshot có phiên bản

Ví dụ đơn giản với một cache region dành cho giá hiển thị:

```java
import java.math.BigDecimal;
import java.time.Instant;

public record DisplayPrice(
    String tenantId,
    String sku,
    String priceListId,
    String currency,
    BigDecimal amount,
    long priceRevision,
    Instant effectiveFrom,
    Instant effectiveUntil,
    Instant observedAt
) {}
```

Service:

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class DisplayPriceReader {
    private final PriceSource priceSource;

    public DisplayPriceReader(PriceSource priceSource) {
        this.priceSource = priceSource;
    }

    @Cacheable(
        cacheNames = "displayPriceV4",
        keyGenerator = "displayPriceKeyGenerator",
        unless = "#result == null"
    )
    public DisplayPrice view(
            String tenantId,
            String sku,
            String priceListId,
            String currency) {
        return priceSource.loadDisplayPrice(
            tenantId, sku, priceListId, currency);
    }
}
```

`PriceSource` và `displayPriceKeyGenerator` là các thành phần ứng dụng phải triển khai. Một `KeyGenerator` nên trả key canonical có đủ tenant, SKU, price-list và currency, tránh collision do delimiters. **Annotation không tự so `priceRevision`, không tự kiểm tra `effectiveUntil` và không tự invalidate sau DB commit**.

### 11.1. Chọn TTL trong provider là một bước riêng

Caffeine có thể dùng expiration theo write; RedisCacheManager có thể dùng `RedisCacheConfiguration.entryTtl(...)` cho region. Nếu freshness phụ thuộc `effectiveUntil` từng entry, TTL cố định theo region chưa chắc đủ: cần reader kiểm tra business validity hoặc cơ chế per-entry expiry phù hợp provider/version.

Ví dụ:

```java
// Pseudocode kiểm tra tại đường hiển thị:
DisplayPrice price = displayPriceReader.view(...);
if (!now.isBefore(price.effectiveUntil())) {
    // Không phục vụ như giá đang có hiệu lực.
    // Nạp lại nguồn hoặc dùng UI thông báo chưa có giá hiện hành.
}
```

Trong ứng dụng Spring dùng proxy, lời gọi `this.view(...)` bên trong cùng bean có thể không đi qua interceptor của `@Cacheable`. Đặt validation trước/sau cache ở tầng service rõ ràng, không giả định annotation luôn kích hoạt khi tự gọi nội bộ.

### 11.2. Không trả cache mutable cho nhiều request

DTO giá nên là immutable snapshot. Khi dùng Caffeine, cache có thể trả cùng tham chiếu Java; nếu caller sửa amount/segment list trên cached object, request sau có thể nhìn dữ liệu đã bị chỉnh ngoài ý muốn. Với Redis, serialization tạo object copy khi đọc nhưng không chữa sự sai lệch schema/revision.

## 12. Checkout: chốt quote, promo và reservation bằng một quy trình có kiểm chứng

```mermaid
sequenceDiagram
    participant U as Client
    participant O as Checkout/Order Service
    participant P as Pricing
    participant M as Promotion
    participant I as Inventory
    participant DB as Order DB
    U->>O: POST /checkout với basket + idempotencyKey
    O->>O: Xác thực khách và kiểm tra retry
    O->>P: Validate quote hoặc tính giá theo policy
    P-->>O: Giá/thuế/currency + pricingRevision
    O->>M: Validate rules và reserve/consume coupon quota
    M-->>O: Promotion hold / redemption id
    O->>I: Reserve SKU/quantity theo kho
    I-->>O: reservationToken + expiresAt hoặc OUT_OF_STOCK
    O->>DB: Commit order snapshot và trạng thái
    DB-->>O: Order id + total
    O-->>U: Order result / yêu cầu thanh toán
```

Sơ đồ thể hiện **các bước nghiệp vụ**, không tuyên bố ba service tự commit trong một database transaction. Với microservice riêng, cần **saga/state machine**, các reservation có TTL, idempotency, compensation và xử lý giao dịch thanh toán không chắc chắn. Thứ tự reserve coupon/stock tùy chiến lược; bất kỳ bước nào lỗi phải giải phóng các holds thích hợp hoặc để TTL hết theo contract.

### 12.1. Không tin tổng tiền do client gửi

Client có thể gửi:

```json
{
  "sku": "LAPTOP-42",
  "quantity": 2,
  "clientUnitPrice": "1",
  "couponCode": "SALE10"
}
```

`clientUnitPrice` chỉ là dữ liệu hiển thị, **không phải nguồn tính tiền**. Order service phải lấy giá hợp lệ từ quote có scope hoặc tự tính theo source/policy đã được ký nhận, áp thuế/phí và tính tổng ở server.

### 12.2. “Giữ giá” không đồng nghĩa “giữ hàng”

Một quote giá có hiệu lực 5 phút có thể không giữ hàng 5 phút. Ngược lại, reservation inventory 3 phút có thể không giữ mức khuyến mãi quá 3 phút nếu chính sách không nói vậy. Phải có **các token/lifetime độc lập** và trạng thái rõ trong UX/API.

## 13. Inventory reservation: điều kiện giảm số lượng nguyên tử

Giả sử một bảng lưu một số lượng có thể bán:

```sql
CREATE TABLE inventory_available (
  warehouse_id VARCHAR(64) NOT NULL,
  sku VARCHAR(128) NOT NULL,
  available BIGINT NOT NULL,
  revision BIGINT NOT NULL,
  PRIMARY KEY (warehouse_id, sku),
  CHECK (available >= 0)
);
```

Đây là **mô hình tối giản cho bài học**, không bao gồm on-hand/reserved ledger, receiving, returns, multiple units hoặc distributed warehouses.

Một cách không oversell là atomic conditional update trong DB:

```sql
UPDATE inventory_available
SET available = available - :qty,
    revision = revision + 1
WHERE warehouse_id = :warehouse
  AND sku = :sku
  AND available >= :qty;
```

Điều kiện thành công: **số row được cập nhật phải bằng 1**. Nếu 0, lượng available hiện tại không đủ hoặc key không tồn tại; xử lý thành “không giữ được hàng”, không cố âm thầm chấp nhận order.

### 13.1. Vì sao phải ở cùng transaction với reservation record?

Nếu hệ thống vừa trừ available, vừa tạo reservation token, hai thao tác phải được phối hợp nhất quán:

```text
BEGIN
  kiểm tra idempotency key / reservation đã tồn tại
  UPDATE available WHERE available >= qty
  INSERT reservation(id, sku, warehouse, qty, expiresAt, status='HELD')
  INSERT outbox(stockReserved, revision)
COMMIT
```

Với một DB hỗ trợ transaction tương ứng, những thay đổi này nên nằm trong **cùng giao dịch** để tránh trừ số lượng rồi crash trước khi ghi reservation. Nếu dữ liệu trải trên nhiều DB/service, cần cơ chế saga/compensation và bảo vệ duplicate messages.

### 13.2. Kiểm tra input và tràn số

Không nhận `qty <= 0`; xác định số nguyên dương trong giới hạn của loại hàng, đơn vị bán, max order quantity. Nếu có số lượng tồn rất lớn hoặc nhiều unit conversions, cần tránh overflow và round sai. Một check constraint `available >= 0` không thay validation nghiệp vụ ở API.

### 13.3. Redis không phải nguồn thẩm quyền chỉ vì `DECRBY` nguyên tử

`DECRBY` trên một key Redis là một thao tác nguyên tử tại node xử lý, nhưng **không tự tạo transaction bền vững** giữa inventory ledger, order DB, event và payment, cũng không bảo đảm mọi failover sẽ không làm mất write đã ACK. Có thể chọn Redis làm nguồn quản lý tồn theo kiến trúc đã thiết kế riêng, nhưng cần phân tích durability/replication, idempotency, reconciliation và chống oversell. Mặc định an toàn hơn cho bài học là **cache availability để hiển thị, nguồn transaction để reserve**.

## 14. Reservation expiry và vấn đề trả lại hàng

Một hold có thể hết hạn sau 3 phút:

```text
HELD -> CONFIRMED   (đơn đã hoàn tất theo policy)
HELD -> EXPIRED     (quá hạn chưa xác nhận)
HELD -> RELEASED    (khách hủy hoặc checkout thất bại)
```

Khi release/expire, hệ thống phải tăng lại lượng available **đúng một lần**. Nếu worker timeout, retry và payment callback đồng thời, không được hoàn kho hai lần.

### 14.1. State transition có điều kiện

```sql
UPDATE inventory_reservation
SET status = 'RELEASED'
WHERE reservation_id = :reservationId
  AND status = 'HELD';
```

Chỉ khi transition từ `HELD` sang `RELEASED` cập nhật thành công đúng một row mới thực hiện điều chỉnh ledger/inventory **trong cùng transaction hoặc workflow có bảo đảm idempotency**. Không tách hai ghi thành một chuỗi không được bảo vệ.

### 14.2. Không dựa hoàn toàn vào TTL của Redis để hoàn kho

Redis key reservation tự hết hạn không đồng nghĩa event đã được xử lý bền vững và available đã tăng lại. Expired-key notifications không phải một hàng đợi giao dịch có replay mạnh. Cần nguồn reservation record/ledger và một worker quét/transition idempotent theo `expiresAt`, có retry và reconciliation.

### 14.3. Rủi ro giữ hàng quá lâu

Nếu reservation worker dừng, nhiều hàng có thể bị giữ mãi; nếu worker chạy trễ, khách có thể nhận phản hồi “đã hết hạn” nhưng callback thanh toán lại đến sau. Thiết kế rõ **thời điểm được xác nhận**, thứ tự xử lý late payment và chính sách hoàn tiền, thay vì coi TTL là chân lý duy nhất.

## 15. Khuyến mãi có quota: atomic redemption và idempotency

Giả sử campaign `SALE10` chỉ cho 100 lượt dùng. Hai checkout cùng lúc đọc Redis:

```text
remainingUses = 1
Checkout A: thấy 1 -> dự định áp
Checkout B: thấy 1 -> dự định áp
```

Nếu cả hai chốt đơn bằng số cached này, budget có thể bị vượt. Cần kiểm tra và tiêu quota nguyên tử, ví dụ:

```sql
UPDATE promotion_budget
SET remaining_uses = remaining_uses - 1,
    revision = revision + 1
WHERE promotion_id = :promoId
  AND remaining_uses >= 1
  AND starts_at <= :authoritativeNow
  AND ends_at > :authoritativeNow;
```

**Phải xác minh row count = 1** và ghi redemption có `orderId`/`idempotencyKey` duy nhất trong cùng transaction nếu cùng DB. Ở production, thời điểm authoritative có thể lấy từ DB/server clock theo policy, không dùng một clock client tùy ý. Nếu coupon per-user giới hạn 1 lần, cần unique constraint hoặc cơ chế tương đương để tránh hai đơn cùng user đều tiêu được.

### 15.1. Công thức giảm giá phải có version và rounding

Nếu giảm 10% tối đa 2 triệu, tính giá:

```text
base=25,000,000 VND
10% của base = 2,500,000
cap=2,000,000
discount=2,000,000
final=23,000,000 (trước/ sau thuế tùy contract)
```

Không chỉ cache `discountPercent=10` rồi để các service tự áp thứ tự discounts, tax, rounding khác nhau. Dùng **PromotionRuleRevision** và quote có các thành phần tổng tiền có thể audit.

### 15.2. Quota đã hết nhưng banner còn xuất hiện?

UI có thể hiển thị banner đã cache trong một khoảng stale chấp nhận được, nhưng nút “áp mã” phải xử lý `NOT_ELIGIBLE`/`LIMIT_REACHED` rõ. Nếu điều khoản không cho phép tiếp tục quảng cáo khi hết quota, policy hiển thị cần invalidation nhanh hoặc chuyển sang bản thông báo hết lượt.

## 16. Phân rã cache region theo tốc độ thay đổi và quyền sở hữu

Một API product detail thường cần tổng hợp nhiều nguồn:

```text
ProductInfo (tên, ảnh, thông số)    -> catalog service
DisplayPrice                       -> pricing service
PromotionBadge                     -> promotion service
AvailabilityView                   -> inventory service
```

Thay vì cache một `ProductDetailDTO` với một TTL cho mọi thứ, có thể giữ các **cache region độc lập**:

| Region | Khóa logic | Freshness ví dụ | Chủ sở hữu invalidation |
| --- | --- | --- | --- |
| `productInfoV5` | tenant/sku/locale | 10 phút | Catalog |
| `displayPriceV4` | tenant/sku/priceList/currency | 30 giây | Pricing |
| `promoBadgeV3` | campaign/sku/market/segment/ruleset | Đến deadline hoặc tối đa 20 giây | Promotion |
| `availabilityViewV2` | sku/warehousePool/channel | 2–5 giây nếu domain cho phép | Inventory |

**Các TTL là ví dụ thảo luận, không phải best practice chung.** Với một số mô hình kho biến động cao, hiển thị số lượng chính xác có thể đòi hỏi read-through gần thời gian thực hoặc đổi UI sang nhãn “ước tính”.

### 16.1. Aggregation không bảo đảm snapshot nguyên tử

Nếu API lần lượt đọc:

```text
priceRevision=74 tại t0
promotionRevision=18 tại t0+30ms
inventoryRevision=291 tại t0+60ms
```

Response là **một tổ hợp trạng thái quan sát ở ba thời điểm khác nhau**, không nhất thiết là một snapshot transaction xuyên service. Với **trang xem**, eventual consistency có thể chấp nhận. Với **tổng tiền trên đơn**, phải dùng cơ chế quote/validation để chốt tập quy tắc nhất quán theo business.

### 16.2. Tránh cascade invalidation không cần thiết

Một update tồn kho 1 món không nhất thiết invalidate toàn `productInfoV5` và `displayPriceV4`. Nếu cache cả ProductDetailDTO, bạn có thể phải xóa một response lớn dù chỉ badge availability thay đổi. Tách region giúp giảm write amplification và stampede, đổi lại tăng số lượt đọc/ghép và có thể có mixed revisions cần giải thích.

### 16.3. Khi nào vẫn nên cache response tổng hợp?

Với trang công khai nhiều traffic, có thể cache một **rendered response** rất ngắn ở edge để giảm origin load, nhưng:

- Phải xác định hard stale budget cho mọi field.
- Không đưa thông tin khách cá nhân/giá theo hợp đồng không được chia sẻ vào public CDN.
- Không để một `ETag` chỉ đổi theo product info mà bỏ qua price/promo revisions nếu body phụ thuộc các phần đó.
- Phải purge/refresh khi field critical đổi hoặc chấp nhận explicit display lag.

## 17. Đường cập nhật sau commit: transactional outbox và bản sao cache

Thay đổi giá thành revision 75:

```mermaid
sequenceDiagram
    participant A as Pricing Admin
    participant DB as Pricing DB
    participant OB as Outbox
    participant W as Event Dispatcher
    participant C as Redis/Caffeine
    participant R as Price Reader
    A->>DB: BEGIN; update price revision 75
    DB->>OB: INSERT PriceChanged key+revision=75 (same transaction)
    DB-->>A: COMMIT success
    W->>OB: Poll undispatched events
    OB-->>W: PriceChanged revision 75
    W->>C: Invalidate / advance revision floor
    C-->>W: Ack
    W->>OB: Mark dispatched / retry on failure
    R->>C: GET snapshot
    C-->>R: MISS hoặc revision đáp ứng floor
    R->>DB: Load current price nếu cần
```

**Nguyên tắc quan trọng:**

1. **DB transaction** cập nhật giá cùng event outbox, tránh trường hợp commit data nhưng crash trước khi tạo sự kiện.
2. **Dispatcher at-least-once** có thể giao event lặp; consumer phải idempotent.
3. **Thứ tự event** có thể đảo giữa partition/retry; chỉ dùng mốc revision tăng theo phạm vi phù hợp, không nhận event cũ làm current revision giảm.
4. **Cache invalidation có thể lỗi** dù DB đã commit; hệ thống cần retry, monitoring lag và TTL như một giới hạn stale bổ sung.
5. **Không tự khẳng định toàn hệ thống mạnh nhất quán ngay sau commit** chỉ vì dùng outbox: event delivery luôn có độ trễ, cần read watermark hoặc đọc nguồn khi yêu cầu read-your-writes.

### 17.1. Payload event tối thiểu

```json
{
  "eventId": "evt-5d7d",
  "type": "PriceChanged",
  "tenantId": "tenant-A",
  "sku": "LAPTOP-42",
  "priceListId": "retail-vn",
  "currency": "VND",
  "dataRevision": 75,
  "schemaVersion": 2,
  "occurredAt": "2026-12-05T03:01:20Z"
}
```

Event nên ghi **định danh/phiên bản đủ cho invalidation**, không nhất thiết chứa toàn bộ giá trị nhạy cảm. Nếu dùng event để cập nhật cache trực tiếp, cần schema, quyền và ordering chặt hơn.

### 17.2. Invalidation theo SKU có thể phải xóa nhiều biến thể

Nếu thay giá theo một price list, sự kiện phải xác định rõ ảnh hưởng tới:

```text
tenant-A / LAPTOP-42 / retail-vn / VND
tenant-A / LAPTOP-42 / retail-vn / USD (nếu quy đổi phụ thuộc bản giá)
tenant-A / LAPTOP-42 / vip-vn / VND (chỉ nếu policy có dependency)
```

Đừng xóa mọi tenant/currency/region nếu chỉ một price list đổi, nhưng cũng không xóa mỗi variant VND khi USD được tính từ chính VND đó. Có thể dùng **dependency graph, versioned namespace, index key variants** hoặc tách cached base data khỏi derived view.

## 18. Chống “stale fill”: loader cũ ghi đè dữ liệu mới

Tình huống:

```mermaid
sequenceDiagram
    participant L as Loader A
    participant DB as Price DB
    participant W as Writer
    participant R as Redis L2
    L->>DB: SELECT price revision 74
    DB-->>L: Price revision 74
    Note over L: Loader bị chậm trước PUT
    W->>DB: COMMIT new price revision 75
    W->>R: Invalidate K / publish minRevision=75
    L->>R: PUT revision 74 (late)
    Note over R: Nếu PUT vô điều kiện, cache sống lại giá cũ
```

TTL ngắn không ngăn sai ngay sau write. `@CacheEvict` chạy đúng vẫn có thể bị late loader ghi lại value cũ.

### 18.1. Version-aware publication

Một bản sao cache nên có:

```text
keyVersion/schemaVersion
dataRevision (monotonic trong phạm vi một logical key)
generation/epoch nếu đổi đồng loạt hoặc cutover
loadedAt
freshUntil / businessValidUntil
payload
```

Publish chỉ được chấp nhận khi:

```text
incoming.schema is expected
incoming.generation >= activeGeneration
incoming.dataRevision >= knownRevisionFloor
incoming.dataRevision >= currentlyCachedRevision (nếu có)
```

**Không trộn** `schemaVersion`, `dataRevision` và `generation`: schema biểu diễn dữ liệu, revision biểu thị thứ tự cập nhật một record, generation điều khiển việc chuyển thế hệ cache.

### 18.2. Redis compare-and-put phải nguyên tử

Một thiết kế Redis có thể dùng Lua/CAS để so sánh revision/generation tại điểm ghi và từ chối bản cũ. Không làm:

```text
GET currentRevision
if incomingRevision >= currentRevision:
    SET cacheValue
```

bằng hai roundtrip rời rạc khi nhiều writer cạnh tranh; race vẫn tồn tại. Trong Redis Cluster, các key dùng trong một Lua script phải nằm trên hash slot phù hợp. Giá trị revision floor còn có **lifecycle riêng**: nếu floor hết TTL trước khi loader cũ hoàn tất hoặc mất sau failover, fencing có thể bị vô hiệu. Cần thiết kế recovery/fallback theo mức nhất quán yêu cầu.

### 18.3. Caffeine L1 cũng cần bảo vệ ghi lùi

Trong một JVM, loader có thể chạy trước khi event invalidation tới; sau đó `cache.put` trực tiếp ghi lại snapshot revision 74. Một cơ chế dùng `ConcurrentMap.compute`/atomic update theo revision/generation hoặc **read-path minRevision guard** giúp chặn. Nhưng nếu pod offline mất event, chỉ local compare không đủ; phải có cách lấy floor/generation mới khi kết nối lại.

## 19. Đọc ngay sau ghi: watermark cho read-your-writes

Một admin vừa chỉnh giá và được xác nhận commit revision 75. Nếu request tiếp theo đọc qua pod khác, Redis replica hoặc Caffeine L1 chưa nhận event, có thể nhận revision 74.

**Hợp đồng read-your-writes** có thể yêu cầu:

```http
GET /pricing/tenant-A/LAPTOP-42
X-Min-Price-Revision: 75
```

Header chỉ là minh họa giao diện; thường minRevision nên lấy từ trusted session/response context hoặc token đã xác thực, **không tin giá trị client để vượt authorization**.

Reader:

1. Kiểm tra cached `dataRevision >= minRevision`.
2. Nếu không đạt, bypass cache và đọc nguồn có thể bảo đảm thấy commit đó, hoặc đợi replica bắt kịp trong deadline.
3. Nếu quá deadline, trả trạng thái “chưa thể xác nhận dữ liệu mới” thay vì âm thầm trả 74 như 75.
4. Khi publish 75, từ chối mọi late loader 74 nếu contract yêu cầu monotonicity.

Với inventory, minRevision hữu ích cho **thông tin hiển thị**, nhưng **quyết định reserve vẫn cần atomic operation**. Một cache revision 100 không chứng minh available không thay đổi thành 101 ngay sau lúc đọc.

## 20. Caffeine L1 + Redis L2: nhiều tầng, nhiều cách dữ liệu cũ sống lại

```mermaid
flowchart LR
    R["Product page request"] --> L1["Caffeine L1: snapshot + revision"]
    L1 -->|Miss / version too low| L2["Redis L2: shared snapshot + revision"]
    L2 -->|Miss / too old| O["Pricing/Promotion/Inventory API"]
    O --> DB["Authoritative storage"]
    DB --> O
    O --> L2
    L2 --> L1
```

Caffeine L1 thường giữ object theo tham chiếu trong một JVM. Redis L2 thường serialize/deserialize; L2 dùng chung **không có nghĩa L1 các pod tự đồng bộ**.

### 20.1. Không kết hợp hai TTL mà quên chính sách độ mới

Ví dụ:

```text
Caffeine L1 TTL = 20s
Redis L2 TTL = 60s
Inventory changed at t0 + 1s
No invalidation event reached pod B
```

Pod B có thể trả snapshot cũ cho tới khi policy ép tải lại. Đặt L1 ngắn hơn L2 **giảm một phần thời gian lưu tại JVM**, nhưng không bảo đảm inventory mới. Đối với trang sản phẩm, UI có thể chấp nhận lag nhỏ; checkout không được dùng số L1/L2 để chốt.

### 20.2. Chọn TTL theo từng cache region

RedisCacheManager cho phép cấu hình `RedisCacheConfiguration` riêng theo region; CaffeineCacheManager có thể đăng ký native caches với expiration/maximum size riêng. Không để `availabilityViewV2` vô tình dùng TTL 30 phút của `productInfoV5` vì cache name bị gõ sai hoặc manager tạo region động.

### 20.3. Invalidation tới L2 nhưng chưa tới L1

Một `PriceChanged` xóa Redis L2 không tự xóa Caffeine L1 ở pod B. Có thể:

- Pub/sub sự kiện nhanh để xóa L1 kèm durable catch-up/generation khi mất kết nối.
- Gắn minRevision/generation được đọc hoặc kiểm tra theo nhịp phù hợp.
- Dùng L1 TTL nhỏ nếu business chấp nhận cửa sổ eventual consistency còn lại.
- Bỏ L1 cho field cực nhạy nếu chi phí consistency cao hơn latency tiết kiệm.

Không để Redis pub/sub **không bền** là đường duy nhất cho invalidation phải được đảm bảo sau pod restart.

## 21. Spring Cache và việc phân định boundary

Một service read-only:

```java
@Cacheable(
    cacheNames = "availabilityViewV2",
    keyGenerator = "availabilityKeyGenerator",
    unless = "#result == null"
)
public AvailabilitySnapshot view(
        String sku, String warehousePool, String salesChannel) {
    return inventoryReadSource.loadView(
        sku, warehousePool, salesChannel);
}
```

Một command service:

```java
@Transactional
public ReservationToken reserve(
        String sku, String warehouse, long quantity,
        String idempotencyKey) {
    // Validate quantity, ownership, uniqueness.
    // Atomically test-and-decrement inventory at source.
    // Create reservation record and outbox event in same transaction.
    // Return the committed reservation token.
}
```

**Không thêm `@Cacheable` lên `reserve(...)`**. Command này có side effect, cần chạy theo idempotency/transaction policy, không được bỏ qua body chỉ vì cùng input đã từng tạo cached result. Nếu cần deduplicate retried commands, dùng một **idempotency ledger** (unique constraints + saved outcome) chứ không coi method cache là tương đương.

### 21.1. `@CachePut` và `@CacheEvict` không commit nguyên tử với DB

Ngay cả khi write method có `@Transactional`, các side effect tới Redis và DB có thể không cùng transaction. Có thể dùng transaction-aware cache manager để defer một số thao tác sau commit, nhưng điều đó **không cung cấp durable exactly-once outbox**.

Đối với giá/khuyến mãi/tồn kho, nên đặt event/outbox trong DB transaction của chủ sở hữu rồi xử lý invalidation idempotent. Dùng `@CacheEvict` đơn giản khi rủi ro mất invalidation được business chấp nhận hoặc có cơ chế bổ trợ.

### 21.2. Self-invocation và cache interception

Trong Spring AOP proxy mode thông thường, gọi `this.view(...)` từ cùng bean có thể bypass interceptor `@Cacheable`. Khi đo hiệu năng/độ mới, hãy kiểm tra đường gọi có qua Spring proxy không; unit test `new Service(...)` không chứng minh annotation hoạt động.

## 22. Error handling: cache outage khác lỗi nghiệp vụ

| Tình huống | Trang hiển thị | Checkout / redemption / reserve |
| --- | --- | --- |
| Redis L2 timeout, DB khỏe | Có thể bypass cache và tải nguồn với quota | Đi theo nguồn có thẩm quyền, không tự bỏ transaction |
| DB giá timeout | Có thể hiển thị giá cũ **có nhãn** nếu policy cho phép và còn hard stale budget | Không tự chốt giá cũ; validate quote hợp lệ hoặc trả lỗi/degraded |
| Promotion engine không sẵn sàng | Có thể ẩn badge/hiển thị trạng thái chưa xác nhận | Không tiêu coupon dựa vào eligible cache cũ |
| Inventory read API timeout | Có thể hiển thị “đang kiểm tra tồn kho” | Reservation source phải hoạt động hoặc trả “không giữ được hàng” |
| Campaign vừa bị thu hồi | Invalidate/ẩn banner theo policy | Không chấp nhận redemption mới bất kể cache entry còn |
| Price revision mismatch | Không trình bày như giá đang hiệu lực | Tải lại/quote lại hoặc báo xung đột trước payment |
| Inventory reserve trả 0 row | Điều chỉnh UI sau phản hồi | Thất bại có kiểm soát, không oversell |
| Cache deserialize lỗi schema | Không cast/biến thành giá 0 | Không dùng data sai; nguồn thẩm quyền/return error |

### 22.1. Fail-open và fail-closed phải theo hành động

**Fail-open cho việc đọc hiển thị** có thể hợp lý khi cache lỗi nhưng nguồn còn khỏe, miễn có admission control để không làm nguồn quá tải. **Fail-closed cho việc tiêu coupon/giữ hàng** thường là lựa chọn đúng khi không thể kiểm tra bất biến. Không áp một `CacheErrorHandler` “nuốt mọi lỗi” rồi coi cả hai đường đều an toàn.

### 22.2. Không biến timeout thành “không có hàng”

`404/NOT_FOUND`, `OUT_OF_STOCK`, `NOT_ELIGIBLE` và `UPSTREAM_TIMEOUT` là các trạng thái khác nhau. Một timeout từ inventory read API không chứng minh available = 0. Nếu UI muốn tránh bán sai, có thể hiển thị “chưa xác nhận” chứ không tự bịa ra số tồn 0.

### 22.3. Negative cache có thời hạn rất khác positive cache

Nếu SKU không tồn tại và nguồn đã xác nhận, có thể cache kết quả âm ngắn để tránh spam đọc. Nhưng product mới được tạo cần invalidation; negative cache không được lưu một lỗi mạng như confirmed absent. Campaign vừa mở cũng tương tự: cache kết luận `NOT_STARTED` quá lâu có thể làm chương trình không xuất hiện đúng giờ.

## 23. Mốc giờ, múi giờ và sự kiện scheduled

Một campaign có `startsAt` và `endsAt` cần một hợp đồng thời gian:

- Lưu thời điểm hiệu lực bằng `Instant`/UTC để so sánh xuyên máy.
- Chỉ dùng `ZoneId` để chuyển từ lịch địa phương đã được nghiệp vụ định nghĩa.
- Nếu dùng “cuối ngày theo giờ Việt Nam”, xác định rõ timezone và phép biến đổi thành instant.
- Dùng khoảng `[startAt, endAt)`, tránh double-validity tại đúng giây ranh giới.
- Nguồn xác nhận tại checkout phải dùng clock có thẩm quyền đã được vận hành đồng bộ.
- Đừng dựa vào một scheduled eviction luôn chạy đúng millisecond deadline; read path vẫn phải kiểm tra hard expiry.

### 23.1. Trong Java: kiểm tra thời gian có hiệu lực

```java
import java.time.Instant;

static boolean isEffective(
        Instant now, Instant startsAt, Instant endsAt) {
    return !now.isBefore(startsAt) && now.isBefore(endsAt);
}
```

Nếu `endsAt <= startsAt`, campaign configuration không hợp lệ; validate khi publish. Tính “đang hiệu lực” nên làm trên clock **được inject** (ví dụ `Clock`) để có thể test boundary, không dùng `Instant.now()` rải rác khiến test flaky.

### 23.2. Scheduler và cache TTL làm việc bổ trợ

Worker scheduled có thể preload và invalidates đúng mốc giá/khuyến mãi. Nhưng nếu worker crash, cache vẫn phải không phục vụ value quá `businessValidUntil`. Ngược lại, chỉ dựa vào TTL cũng chưa phản ứng kịp với thay đổi ngoài lịch.

## 24. Dữ liệu bất đồng bộ: đảm bảo chất lượng tại nguồn và phát hiện trễ

Price update có thể được truyền qua message bus; inventory changes có thể đến từ POS, warehouse scanner hoặc order service. Không có một thời điểm toàn cục mà mọi cache đều đồng bộ nếu các kênh có độ trễ khác nhau.

Hãy phân biệt:

| Chỉ số thời gian | Nguồn | Ý nghĩa |
| --- | --- | --- |
| `sourceCommittedAt` | DB transaction hoặc authoritative ledger | Khi dữ liệu thật đã được chốt |
| `eventOccurredAt` | Producer/domain event | Thời điểm nghiệp vụ ghi nhận sự kiện |
| `eventPublishedAt` | Outbox dispatcher | Khi event rời nguồn |
| `eventConsumedAt` | Consumer | Khi một subscriber xử lý |
| `cachePublishedAt` | Cache writer | Khi snapshot được ghi vào cache |
| `responseServedAt` | API/edge | Khi người dùng nhận response |

**Tuổi cache** đo từ `cachePublishedAt` có thể rất nhỏ dù **độ trễ dữ liệu** tính từ `sourceCommittedAt` là hàng phút. Đừng chỉ đo Redis TTL để kết luận thông tin còn mới.

### 24.1. Sự kiện đến không đúng thứ tự

```text
Event priceRevision=75 đến trước
Event priceRevision=74 đến sau do retry
```

Consumer không được ghi lùi `74` lên cache `75`. Dùng per-entity revision monotonic và conditional compare. `occurredAt` chưa chắc đủ để xếp thứ tự nếu producer clocks lệch.

### 24.2. Mất sự kiện và phục hồi

Pub/sub không bền có thể hữu ích để giảm latency invalidation, nhưng không đảm bảo consumer offline nhận lại event. Với price/promo critical, dùng outbox + durable log/queue phù hợp, kiểm tra consumer offset và có **reconciliation** định kỳ giữa nguồn và cache/read model.

### 24.3. Reconciliation tồn kho

Một inventory snapshot có thể lệch vì reservation expiry event bị xử lý muộn. Cần đối chiếu available với reservation ledger và physical/on-hand records theo scope, detect negative/duplicate adjustments, và phát một revision mới để refresh cache. Không dùng phép cộng/trừ cache như ledger giao dịch nếu không có durable audit.

## 25. Kiểm thử giá và quote: đúng phiên bản, tiền tệ và thời hạn

### 25.1. Unit test cho thời điểm hết hiệu lực

Ví dụ một value object giá (các field chính):

```java
import java.math.BigDecimal;
import java.time.Instant;

record PriceQuote(
    String quoteId,
    String customerId,
    String basketHash,
    String currency,
    BigDecimal total,
    long pricingRevision,
    Instant expiresAt
) {
    boolean isUsableBy(
            String customer,
            String currentBasketHash,
            String requestedCurrency,
            Instant now) {
        return customerId.equals(customer)
            && basketHash.equals(currentBasketHash)
            && currency.equals(requestedCurrency)
            && now.isBefore(expiresAt);
    }
}
```

Đây là kiểm tra **một phần** của quote, chưa gồm trạng thái đã dùng/hủy, chữ ký, tax, promotion budget, tồn kho hoặc authorization. Khi đặt hàng, phải xác minh thêm các yếu tố này trong đường giao dịch phù hợp.

JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class PriceQuoteTest {
    private final Instant deadline =
        Instant.parse("2026-12-05T03:05:00Z");

    private final PriceQuote quote = new PriceQuote(
        "Q-83417", "account-17", "basket-hash-1", "VND",
        new BigDecimal("22500000"), 73L, deadline);

    @Test
    void quoteIsUsableBeforeExpiryForSameCustomerAndBasket() {
        assertTrue(quote.isUsableBy(
            "account-17", "basket-hash-1", "VND",
            deadline.minusNanos(1)));
    }

    @Test
    void quoteExpiresAtExactDeadline() {
        assertFalse(quote.isUsableBy(
            "account-17", "basket-hash-1", "VND", deadline));
    }

    @Test
    void quoteCannotBeReusedWithDifferentCustomerOrBasket() {
        assertFalse(quote.isUsableBy(
            "account-18", "basket-hash-1", "VND",
            deadline.minusSeconds(1)));
        assertFalse(quote.isUsableBy(
            "account-17", "basket-hash-2", "VND",
            deadline.minusSeconds(1)));
    }
}
```

**Lưu ý:** Thời hạn báo giá chỉ có ý nghĩa nếu policy thực sự cam kết giữ giá trong thời hạn đó; nếu giá cần tính lại khi checkout, test phải xác nhận đường dùng quote không bypass chính sách cập nhật mới. Đừng suy `quote.isUsableBy()==true` nghĩa coupon còn quota và hàng còn để reserve.

### 25.2. Test rounding và coupon stacking

Các trường hợp nên bao gồm:

```text
Giá nguyên đơn vị nhỏ nhất của currency;
Giảm theo % + discount cap;
Giảm từng dòng trước/ sau tax theo contract;
Hai coupon có/không được stack;
Đổi thứ tự coupon có làm thay tổng tiền?
Thuế suất có effective date và jurisdiction;
Refund một phần sau khi giá/campaign đã đổi;
BigDecimal compareTo/scale và rounding mode;
Không dùng floating-point để kiểm tra tiền.
```

Một `PromotionRuleRevision` mới phải làm cache key hoặc invalidation nhận biết rule mới; test cả trường hợp **total không đổi nhưng discount explanation thay** nếu UI/audit phụ thuộc explanation.

## 26. Kiểm thử mốc thời gian khuyến mãi bằng `Clock`

Một hàm kiểm tra campaign đang hiệu lực:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class CampaignWindow {
    private final Instant startsAt;
    private final Instant endsAt;
    private final Clock clock;

    public CampaignWindow(
            Instant startsAt, Instant endsAt, Clock clock) {
        this.startsAt = Objects.requireNonNull(startsAt);
        this.endsAt = Objects.requireNonNull(endsAt);
        this.clock = Objects.requireNonNull(clock);
        if (!endsAt.isAfter(startsAt)) {
            throw new IllegalArgumentException("Invalid campaign window");
        }
    }

    public boolean isActive() {
        Instant now = clock.instant();
        return !now.isBefore(startsAt) && now.isBefore(endsAt);
    }
}
```

Test với `Clock.fixed(...)` ở trước, đúng và sau boundary:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class CampaignWindowTest {
    private final Instant start =
        Instant.parse("2026-12-05T03:00:00Z");
    private final Instant end =
        Instant.parse("2026-12-05T03:30:00Z");

    private CampaignWindow at(Instant instant) {
        return new CampaignWindow(start, end,
            Clock.fixed(instant, ZoneOffset.UTC));
    }

    @Test
    void respectsInclusiveStartExclusiveEnd() {
        assertFalse(at(start.minusNanos(1)).isActive());
        assertTrue(at(start).isActive());
        assertTrue(at(end.minusNanos(1)).isActive());
        assertFalse(at(end).isActive());
        assertFalse(at(end.plusNanos(1)).isActive());
    }
}
```

Test này xác nhận **logic rule theo thời gian**, chưa xác nhận distributed cache tự invalidate đúng mốc. Cần integration test Redis/Caffeine/CDN: entry có `freshUntil` không kéo dài quá `end`, snapshot cũ không được dùng để áp coupon lúc `now == end` dù Redis key còn.

### 26.1. Thử thay đổi campaign ngoài lịch

```text
Given:
  Campaign active tới 10:30, promoRevision=18;
  Redis cache cho badge đang giữ revision 18.

When:
  Admin hủy campaign lúc 10:12, DB commit revision 19;
  Outbox phát CampaignCancelled(revision=19).

Then:
  Redemption sau 10:12 không được chấp nhận.
  UI có thể có lag trong budget công khai đã chấp nhận,
  nhưng không kéo dài hiển thị nếu policy cấm.
  Loader revision 18 đến muộn không ghi đè revision 19.
```

### 26.2. Thử quota và coupon single-use đồng thời

Chạy 100 yêu cầu áp một campaign còn 1 lượt:

```text
Given: remainingUses=1, perCustomerLimit=1.
When: 100 checkout đồng thời cùng promotionId.
Then:
  Số redemption thành công <=1.
  Budget không âm, không chấp nhận lặp idempotency.
  Những yêu cầu không đủ quota có trạng thái lỗi đúng.
  Redis eligibility cache không quyết định thành công.
```

Test cần dùng transaction DB thật với isolation/config thực và nhiều connection; mock repository đơn luồng sẽ **không** chứng minh atomicity.

## 27. Kiểm thử oversell bằng hai transaction và hàng trăm request

### 27.1. Kịch bản tối thiểu

```text
Inventory authoritative:
  warehouse=W1, sku=LAPTOP-42, available=1, revision=291

Client A đọc cache: available=1
Client B đọc cache: available=1

Hai lệnh reserve cùng gửi quantity=1.

Kết quả đúng:
  Một transaction conditional UPDATE thành công (1 row);
  Transaction còn lại thấy 0 row và trả OUT_OF_STOCK.
  Inventory available cuối = 0, không âm.
  Chỉ có một reservation HELD hợp lệ.
```

Nếu cả hai reserve thành công, đó là lỗi bất biến nghiệp vụ **dù cache hit rate rất cao**.

### 27.2. Test độ bền của idempotency

```text
Client gửi reserve(requestId=K) nhưng mất response.
Client retry reserve(requestId=K) 5 lần.

Expected:
  Không trừ available 5 lần.
  Trả lại cùng reservation outcome hoặc xử lý retry an toàn.
  Không tạo 5 reservation tokens.
```

Không dùng `Cache.get(K)` làm cơ chế idempotency duy nhất nếu entry có thể bị evict và khiến retry tạo command mới. Cần unique constraint/ledger có vòng đời bằng hoặc dài hơn cửa sổ retry thực tế.

### 27.3. Test release/confirm race

Một hold gần hết hạn, trong lúc payment callback xác nhận:

```text
Worker A: EXPIRE reservation
Worker B: CONFIRM reservation

Expected:
  Chỉ một state transition được commit.
  Không vừa xác nhận vừa trả hàng về available.
  Duplicate event không hoàn kho hoặc trừ hàng lần thứ hai.
```

Với nhiều service/saga, cần xác định giao thức bù trừ và reconciliation cuối, không chỉ dựa vào optimistic lock trên một bản ghi ở một service.

### 27.4. Test chuyển kho và nhiều channel

Khi cùng SKU có thể bán qua web và POS, hai kênh có thể dựa vào các pool có khả năng overlap. Một key `available:SKU` không đủ nếu available khác theo warehouse/fulfillment scope. Test mua từ hai channel đồng thời và chứng minh ledger không tính cùng đơn vị hàng vào hai pools mà không có quy tắc phân bổ.

## 28. Integration test cache sau transaction commit và race loading

Một suite với Spring, database test, Redis test/Caffeine manager thật nên kiểm tra:

```text
Scenario A — Price update after commit
  Seed priceRevision=73.
  Load cache revision 73.
  Commit revision 74.
  Verify invalidation arrives/replayed.
  Next read with minRevision=74 never accepts 73.

Scenario B — DB rollback
  Begin update to revision 74.
  Rollback transaction.
  No valid cache update to revision 74 may be published.
  Original committed state remains authoritative.

Scenario C — Late fill
  Loader A reads revision 73, pause before cache PUT.
  Writer commits revision 74 and advances floor.
  Resume A.
  Assert cache does NOT regress from 74 to 73.

Scenario D — Duplicate event
  Deliver PriceChanged(74) twice.
  Assert idempotent processing, no repeated harmful updates.

Scenario E — Out-of-order event
  Deliver PriceChanged(75), then PriceChanged(74).
  Assert known revision/generation never decreases.

Scenario F — Missed event
  Pod B offline, update to 76, reconnect.
  Assert bounded reconciliation/generation check detects mismatch.

Scenario G — Redis failover
  Simulate cache key/floor lost or reverted (in test setup).
  Assert read path still obeys correctness critical minRevision.

Scenario H — Key collision/security
  Tenant A and B same SKU, different prices/promotions;
  Assert never reuse each other's snapshots/permissions.
```

### 28.1. Đừng dùng mock-only test để khẳng định consistency

Mock `RedisTemplate`, repository và event bus hữu ích cho unit logic, nhưng không chứng minh:

- DB row-level conditional update là nguyên tử;
- Transaction rollback và outbox record thật cùng một commit;
- Redis Lua/CAS atomicity dưới concurrency;
- Replica lag/failover và TTL lifecycle;
- Message ordering/replay qua broker;
- Spring `@Cacheable` được intercept khi gọi bean từ ApplicationContext.

Đối với các bất biến không được phá, cần **integration/fault tests** trên hạ tầng kiểm thử đại diện, với dữ liệu/namespace cô lập, không chạm production.

### 28.2. Quan sát test bằng invariant, không chỉ response HTTP

Một bài load test 100 đơn đồng thời cần kiểm tra thêm **bảng reservation, ledger available, promotion budget, outbox event count, idempotency keys và order states**. 100 response `200` không chứng minh hệ thống không oversell hoặc không giảm ngân sách quá mức.

## 29. Đo độ mới: Age của Redis entry không phải là data lag

Các chỉ số nên tách:

| Metric/SLI gợi ý | Ý nghĩa |
| --- | --- |
| `price_data_lag_seconds` | Thời gian từ source commit/revision tới snapshot được phục vụ |
| `promotion_rule_lag_seconds` | Độ trễ ứng dụng của campaign revision/điều kiện |
| `inventory_observation_age_seconds` | Tuổi của available snapshot trả về |
| `cache_fresh_hit_total` | Hit đáp ứng freshness/revision |
| `cache_stale_display_total` | Trả stale để hiển thị theo policy |
| `cache_rejected_stale_total` | Từ chối giá trị cũ quá budget hoặc sai version |
| `cache_version_regression_rejected_total` | Số lần late fill/event thấp revision bị chặn |
| `outbox_publish_lag_seconds` | DB commit tới event dispatch |
| `invalidation_consumer_lag_seconds` | Event dispatch tới L1/L2 invalidation |
| `price_quote_expired_total` | Số quote không còn đủ điều kiện chốt |
| `promotion_redemption_conflict_total` | Quota/per-user limit bị từ chối |
| `inventory_reservation_conflict_total` | Atomic reserve thất bại vì không đủ available |
| `inventory_reconciliation_drift` | Sai lệch ledger/source cần điều tra |
| `origin_price_qps`, `origin_inventory_qps` | Tải nguồn sau cache miss/stampede |

Tên trên là **gợi ý thiết kế**, không có nghĩa Spring/Redis/Micrometer tự cung cấp toàn bộ. Cần phân tích SLI theo tenant tier/channel/region nếu có ích, nhưng **không đưa raw SKU, user ID, email, coupon code hoặc key cache vào metric labels** vì cardinality và rủi ro riêng tư.

### 29.1. Đo end-to-end freshness bằng revision

Một metric `cache_age_seconds=2` có thể báo tốt, nhưng message bus đang trễ 15 phút. Redis entry vừa được refresh từ một **read replica cũ** có thể vẫn có `revision=73` trong khi DB primary đã `revision=75`.

Muốn đánh giá độ mới, cần so:

```text
servedRevision vs knownCommittedRevision
observedAt vs sourceCommittedAt
lastEventApplied vs authoritativeEventOffset
```

Không phải lúc nào reader cũng biết `knownCommittedRevision` mà không tải nguồn. Có thể dùng sampling, event watermark, source health metrics và hợp đồng minRevision cho những luồng quan trọng. **Không biến một phép đo khó thành lời cam kết mạnh hơn hệ thống có thể chứng minh.**

### 29.2. Hit rate cao có thể gây tổn thất lớn

Ví dụ:

```text
Product detail:
  hit rate = 99%
  latency p99 giảm từ 120ms xuống 25ms

Nhưng:
  một số giá checkout dùng cached amount cũ
  hoặc một coupon được redeem hai lần.
```

Đây là **thất bại correctness**, không phải thành công về performance. Dashboard phải có chỉ số kinh doanh: số trường hợp phải đổi giá ở checkout, số đơn out-of-stock sau khi đã nhận, budget overrun, số yêu cầu quote expired, số event invalidation trễ và stale vượt ngưỡng.

### 29.3. So sánh phiên bản A/B của policy TTL

Thay `displayPriceV4` TTL từ 60 giây xuống 15 giây có thể tăng price-source QPS. Test phải so:

- p50/p95/p99 product page;
- Redis/Caffeine hit/miss;
- Price-source QPS/CPU và DB p99;
- Stale rate/data lag trước và sau;
- Các lần price revision mismatch tại checkout;
- Cache memory/eviction;
- Tải sau khi 1.000 key hết hạn cùng lúc.

Không kéo dài TTL vượt freshness budget chỉ để giảm CPU. Nếu muốn vừa nhanh vừa mới hơn, tối ưu invalidation/outbox, precompute hot keys hoặc thay API hiển thị thay vì nới hợp đồng dữ liệu.

## 30. Runbook: sai giá, áp khuyến mãi nhầm hoặc tồn kho lệch

### 30.1. Phát hiện sai giá hiển thị

1. Ghi nhận `tenant/sku/priceList/currency` đã chuẩn hóa; không thu thập token/PII không cần thiết.
2. So `priceRevision` và `sourceCommittedAt` trên snapshot với DB source.
3. Xác định reader hit CDN, Caffeine, Redis hay DB; kiểm tra đường `@Cacheable` có được Spring intercept không.
4. Xác minh event `PriceChanged` từ outbox có được dispatch/apply cho đúng key variants hay chưa.
5. Kiểm tra cache key không bỏ tenant, channel, currency hoặc price list.
6. Nếu sai ở checkout, **tạm chặn đường chốt giá từ cache** và chuyển sang quote/source validation phù hợp.
7. Invalidate theo logical scope; không clear tất cả region nếu chưa đánh giá tải nguồn sau miss.
8. Theo dõi sự xuất hiện của revision mới, tải DB và số request hiển thị dữ liệu cũ sau sửa.

### 30.2. Campaign bị hủy nhưng vẫn áp coupon

1. Xác nhận `campaignRevision` và `endAt/cancelledAt` tại nguồn.
2. Dừng cho phép **redemption mới** tại transaction boundary, không chỉ ẩn banner.
3. Kiểm tra consumer nào vẫn xử lý eligibility cache cũ, hoặc request nào dùng expired quote.
4. Rà soát per-user use limit và budget ledger để phát hiện overspend.
5. Xác định giao dịch đã commit, cách bù trừ/hỗ trợ khách theo policy — không tự xóa order ledger.
6. Sửa invalidation/revision guard và test retry/out-of-order event trước khôi phục.

### 30.3. Tồn kho hiển thị còn nhưng đặt hàng thất bại

Đây có thể là **hành vi hợp lệ** khi UI cho phép tồn kho hiển thị hơi cũ và một người khác vừa giữ hàng. Nhưng tỷ lệ lỗi quá cao cần điều tra:

- Độ tuổi snapshot và event lag;
- Warehouse scope/fulfillment routing khác nhau;
- Reservation expiry/release worker có trễ không;
- Oversell prevention atomic UPDATE có hoạt động đúng không;
- Nhiều pod/campaign flash sale tạo tải vượt capacity;
- Cách UI giải thích “tình trạng tham khảo” có rõ không.

Nếu số đơn **đã chấp nhận** vượt số hàng thật, đây không còn là vấn đề UI stale: phải kiểm tra **reservation ledger/idempotency/transaction isolation** và quy trình bù trừ.

### 30.4. Outbox consumer lag hoặc Redis outage

```text
Tình huống:
  DB primary vẫn commit thay đổi.
  Redis hoặc event consumer chậm/không sẵn sàng.

Trang xem:
  Có thể dùng stale trong giới hạn và ghi telemetry,
  hoặc hiển thị trạng thái đang cập nhật.

Checkout:
  Luôn chốt qua nguồn/quote/reservation có thẩm quyền;
  không phụ thuộc cache đã nhận invalidation.

Phục hồi:
  Replay outbox theo offset/eventId;
  reject event revision cũ;
  reconcile hot SKUs và coupon budgets;
  giảm preload, giới hạn DB QPS;
  quan sát lag tới khi về ngưỡng.
```

**Không xem Redis phục hồi kết nối là hoàn tất incident**. Cần chứng minh giá/khuyến mãi/tồn kho đang phục vụ có revision đúng, reservation ledger không lệch và backlog sự kiện đã được xử lý hoặc đối chiếu.

## 31. Tình huống thực hành tổng hợp: flash sale đa kho

### 31.1. Yêu cầu

Một sàn thương mại điện tử mở flash sale:

```text
SKU: LAPTOP-42
Original price: 25.000.000 VND
Flash sale: 10% nhưng giảm tối đa 2.000.000
Campaign window: 10:00–10:30 giờ Việt Nam
Campaign quota: 500 redemptions
Inventory: kho HCM có 300, kho HN có 250
Web + mobile chia sẻ cùng quota campaign
Web/API peak: 20.000 reads/s, 1.000 checkout attempts/s
```

Các con số chỉ là **bối cảnh giả định** để phân tích kiến trúc và kiểm thử, không phải benchmark hoặc năng lực thực tế của Caffeine/Redis/DB.

### 31.2. Đề xuất ranh giới nghiệp vụ

```mermaid
flowchart TD
    A["Catalog/Product Page"] --> B["PriceDisplay cache"]
    A --> C["PromoBadge cache"]
    A --> D["InventoryAvailability cache"]
    B --> UI["Trang xem: tham khảo + observedAt"]
    C --> UI
    D --> UI
    UI --> CH["Checkout command"]
    CH --> Q["Validate price quote/revision"]
    Q --> PR["Atomic promo quota reservation"]
    PR --> IR["Atomic inventory reservation W1/W2"]
    IR --> ORD["Order state machine + ledger"]
    ORD --> OUT["Commit outbox events"]
    OUT --> IC["Invalidate/advance cache generation"]
    IC --> B
    IC --> C
    IC --> D
```

Không có một global transaction qua Pricing, Promotion, Inventory và Order nếu chúng ở DB/service riêng. Sơ đồ biểu diễn luồng **saga** cần xử lý hold/release/compensation idempotent.

### 31.3. Cache policy giả định

| Dữ liệu | Region/key | Chính sách minh họa |
| --- | --- | --- |
| Price display | tenant/sku/currency/priceList | Fresh 20 s, invalidation theo revision |
| Promo banner | campaign/market/segment/ruleset | Fresh không vượt mốc 10:30 và quota visibility policy |
| Availability badge | sku/warehouse pool/channel | Fresh 2 s hoặc dùng nhãn LOW_STOCK khi high contention |
| Price quote | quoteId + customer/basket scope | Valid 3 phút theo policy, lưu outcome có audit |
| Promotion quota | authoritative budget ledger | Atomic decrement/unique redemption, **không chốt bằng cached remaining** |
| Inventory reservations | authoritative inventory ledger | Atomic conditional reserve theo kho/sku |

Nếu 1.000 checkout attempts/s đến cùng SKU và campaign quota, **DB/service command path phải được thiết kế cho tải và contention thật**. Cache read path không loại bỏ contention ở bước tiêu quota/reserve; có thể cần queue/shard/tokenization hoặc kiến trúc inventory reservation chuyên dụng nhưng vẫn bảo toàn bất biến.

### 31.4. Race cần mô phỏng

```text
10:29:59.900  Khách A lấy quote còn hợp lệ tới 10:31.
10:30:00.000  Campaign hết hạn theo rule [start,end).
10:30:00.050  Khách A bấm checkout.
```

Kết quả **phụ thuộc hợp đồng**:

- Nếu quote đã cam kết khuyến mãi còn được dùng tới 10:31 và quota được hold hợp lệ, hệ thống có thể chấp nhận theo policy.
- Nếu campaign rules quy định mọi redemption phải hoàn tất trước 10:30, hệ thống phải từ chối/điều chỉnh quote, thông báo rõ.

Không thể suy đáp án chỉ từ Redis TTL hoặc số `endAt`; cần quyết định nghiệp vụ về **lúc nào quyền giảm giá được cấp và lúc nào phải tiêu lượt**.

### 31.5. Capacity và xử lý cache lạnh

Ở t=10:00, cả price/promo/availability cache có thể cùng đổi version hoặc hết TTL. Nếu 20.000 reads/s đồng loạt miss, backend bị đè. Giải pháp:

- Prewarm hot SKU/variants có quota trước lúc mở bán, không preload toàn catalog.
- Single-flight theo key và **global loader limit**; rate limit nguồn theo QPS.
- TTL jitter có kiểm soát nhưng không vượt hard campaign boundary.
- Cache riêng price/promo/availability, tránh invalidating product metadata không cần thiết.
- Admission policy cho long-tail keys, fallback UI “đang cập nhật” thay vì tạo vô hạn refresh jobs.
- Theo dõi DB/Redis p99 và số checkout success/failed vì quota/stock, không chỉ HTTP 200.

### 31.6. Tiêu chí hoàn thành bài thực hành

1. Không oversell kho HCM/HN trong thử nghiệm concurrent checkout.
2. Không vượt 500 redemption, không tiêu trùng coupon per-user.
3. Tổng tiền order khớp quote/policy hợp lệ và rounding rules.
4. Không phục vụ giá/promo sai tenant, currency hoặc business deadline.
5. Cache stale được phát hiện bằng revision/age; không có late fill ghi lùi.
6. Lỗi Redis không khiến command path bỏ kiểm tra quota/stock.
7. Origin QPS và p95/p99 đạt mục tiêu dưới peak load và cold-cache thử nghiệm.

## 32. Ma trận quyết định cache theo loại thao tác

| Thao tác | Có nên tin vào cache? | Có thể stale? | Điều kiện đúng bắt buộc |
| --- | --- | --- | --- |
| Render tên/ảnh sản phẩm | Có, nếu không nhạy và phù hợp policy | Thường có thể | Version/locale/tenant đúng |
| Hiển thị giá tham khảo | Có, theo freshness budget | Có thể giới hạn + nhãn | Price list/currency/market đúng |
| Hiển thị banner promo | Có, trong thời gian hợp lệ | Có thể giới hạn; không vượt hard deadline | Campaign/segment/ruleset đúng |
| Hiển thị badge availability | Có, nếu ghi rõ tham khảo | Có thể rất ngắn | Warehouse pool/channel đúng |
| Tạo/validate quote | Có thể tối ưu lookup, không bỏ business validation | Theo hợp đồng quote | Customer/basket/version/tax đúng |
| Tiêu coupon quota | Không chốt bằng cache read | Không cho dùng bản cũ để commit | Atomic budget + idempotency |
| Reserve stock | Không chốt bằng cache read | Không | Atomic conditional reservation |
| Confirm order/payment | Không chỉ dựa vào cache | Không | Transaction/saga/order ledger |
| Admin đọc ngay giá vừa sửa | Cache phải đáp ứng minRevision hoặc bypass | Không nếu read-your-writes yêu cầu | Known committed revision |
| Báo cáo thống kê doanh số | Có thể cache snapshot | Theo policy report | Data as-of timestamp rõ |

## 33. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách thiết kế lại |
| --- | --- | --- |
| Dùng TTL 5 phút chung cho product info, price, promo và inventory | Giảm chi phí code nhưng stale critical field | Cache region/freshness theo domain |
| Cache key chỉ có SKU | Giá/stock nhầm tenant, market, warehouse | Đủ chiều và authorize |
| Coi Redis TTL là hạn hợp lệ của quote | Chốt giá đã hết contract | Quote validUntil + state + server validation |
| Dùng stale-if-error cho checkout | Chấp nhận giá/coupon/stock không còn đúng | Giới hạn stale chỉ ở read display khi được phép |
| Đọc cached available rồi `UPDATE` không kiểm tra | Oversell khi requests đồng thời | Conditional atomic update/ledger |
| Dùng `DECRBY` Redis mà bỏ order DB/ledger | Không đồng bộ failover, retry, audit | Durable reservation + reconciliation |
| Để expired Redis reservation tự giải phóng kho | Missed/replayed notification gây lệch | Expiry transition idempotent ở nguồn |
| Cache `eligible=true` cho mọi khách theo promoId | Lộ/áp sai quyền và quota | Eligibility scope + atomic redemption |
| Khuyến mãi hết hạn nhưng entry TTL còn dài | Áp mã hết hạn | Hard time-bound + invalidation |
| Dùng clock của client để chốt coupon | Client có thể đổi giờ | Authoritative server/DB clock |
| Thay giá chỉ xóa một variant VND | Các currencies/segments khác còn cũ | Dependency/version strategy |
| Xóa cache trước DB commit | Reader nạp lại bản chưa commit | After-commit event/outbox |
| Loader cũ ghi lại revision thấp sau invalidate | Stale fill làm hồi sinh dữ liệu cũ | Conditional publish/version fence |
| Event revision 74 đến sau 75 vẫn được ghi | Đọc lùi giá | Ignore older revision |
| Redis pub/sub là kênh invalidation duy nhất | Pod offline bỏ lỡ event | Durable replay/generation reconciliation |
| Chỉ đo Redis hit rate | Không thấy data lag, over-redemption, oversell | Business SLI + revision metrics |
| Khi lỗi nguồn, biến timeout thành NOT_FOUND | Thông báo hết hàng sai | Phân loại lỗi domain và degraded UI |
| Gọi self-invoked `@Cacheable` và nghĩ cache có hiệu lực | Behavior/perf khác thiết kế | Test qua Spring proxy |
| `@Cacheable` trên reserve command | Có thể bỏ qua side effect | Idempotency ledger + transaction |
| Clear mọi region mỗi lần stock đổi | Cold-cache stampede | Tách data regions/invalidate đúng scope |
| Áp conversion/rounding mỗi service một kiểu | Sai giá/thuế và audit | Centralized pricing rules và snapshot |
| Khi hết hàng thì chấp nhận đơn trước rồi reconcile sau không có policy | Có thể vi phạm cam kết bán | Định nghĩa preorder/backorder rõ nếu business cho phép |

## 34. Câu hỏi tự kiểm tra

**Câu 1.** Tại sao `displayPrice` có TTL còn hiệu lực vẫn không đủ để xác nhận tổng tiền checkout?

**Câu 2.** Phân biệt `priceListPrice`, `quotedPrice` và `committedOrderPrice`.

**Câu 3.** Nếu quote còn hiệu lực 5 phút nhưng campaign kết thúc sau 1 phút, khách có được áp ưu đãi trong phút thứ 4 không?

**Câu 4.** Product detail chứa tên, giá, khuyến mãi và tồn kho. Vì sao một TTL chung cho cả response có thể không hợp lý?

**Câu 5.** Hai request cùng thấy Redis `available=1`. Điều gì phải bảo đảm khi reserve?

**Câu 6.** Tại sao `DECRBY` Redis nguyên tử chưa đủ để thay thế inventory reservation ledger?

**Câu 7.** Negative cache cho `NOT_FOUND` có nên lưu một timeout từ inventory API như “hết hàng” không?

**Câu 8.** Khi coupon có `perCustomerLimit=1` và `remainingUses=1`, cached eligibility true có thể cho hai checkout thành công không?

**Câu 9.** Nêu ít nhất bốn chiều cache key có thể quan trọng với giá.

**Câu 10.** Với khuyến mãi `[startAt, endAt)`, nếu `now == endAt` thì còn hiệu lực không?

**Câu 11.** Vì sao jitter TTL không được đẩy ngày hết hạn của campaign sang tương lai?

**Câu 12.** Giải thích sự khác biệt giữa `loadedAt`, `sourceCommittedAt` và `businessValidUntil`.

**Câu 13.** Writer commit price revision 75, loader đã đọc revision 74 đến Redis sau đó. Làm sao ngăn stale fill?

**Câu 14.** Tại sao một sự kiện `PriceChanged(74)` tới sau `PriceChanged(75)` không được làm revision giảm?

**Câu 15.** Vì sao xóa Redis L2 không đảm bảo mọi pod Caffeine L1 đều bỏ bản cũ?

**Câu 16.** Cache event tới trễ 30 giây nhưng API admin cần đọc ngay giá vừa cập nhật. Thiết kế nào giúp read-your-writes?

**Câu 17.** `@Cacheable` có phù hợp với `reserveStock` có side effect không?

**Câu 18.** Retry cùng idempotency key sau client timeout nên trả reservation outcome thế nào?

**Câu 19.** Một reservation `HELD` bị worker expire và payment callback xác nhận cùng lúc. Bất biến gì phải được bảo vệ?

**Câu 20.** Nếu Redis lỗi còn database price khỏe, có nên trả 503 cho mọi request xem giá không? Nếu database cũng lỗi thì sao?

**Câu 21.** Vì sao chỉ đo `cache_age_seconds` có thể bỏ sót source event lag?

**Câu 22.** Khi nguồn promotion quota có 500 slots, 1.000 checkout đồng thời, điều kiện nào giúp không vượt quota?

**Câu 23.** Khuyến mãi theo quy tắc giảm 10% tối đa 2.000.000 VND, giá gốc 25.000.000. Giá trước thuế/phí sau chiết khấu là bao nhiêu theo quy tắc đó?

**Câu 24.** Tại sao kiểm thử concurrency bằng Mockito đơn luồng chưa chứng minh hệ thống không oversell?

**Câu 25.** Khi one-shot event pub/sub bị mất vì pod offline, cơ chế nào giúp hồi phục invalidation?

**Câu 26.** Tại sao Caffeine/Redis data cache có thể cho phép eventual consistency ở trang xem nhưng command path vẫn phải fail-closed?

**Câu 27.** Nếu cùng SKU được bán qua kho Hà Nội và TP.HCM, key `availability:SKU` có đủ không?

**Câu 28.** Vì sao không nên tự động cộng TTL của CDN, Caffeine và Redis thành “độ cũ tối đa” mà không xét revision?

### Đáp án gợi ý

1. TTL chỉ nói một entry còn được cache; giá chốt cần quote/policy còn hiệu lực, đúng tiền tệ, giảm giá/thuế và revision thích hợp.
2. Price-list price là giá theo bảng/điều kiện, quoted price là giá báo cho basket/customer có thời hạn, order price là snapshot đã commit trên đơn.
3. **Phụ thuộc hợp đồng quote/campaign.** Nếu đã cấp quyền giữ ưu đãi trong quote và giữ quota hợp lệ thì có thể; nếu mọi redemption phải trước `endAt` thì không.
4. Chúng có tốc độ thay đổi, phạm vi key, invalidation và hậu quả stale khác nhau; nên tách region hoặc áp hard validity cho field quan trọng.
5. Chỉ một transaction được reserve nếu available thật chỉ 1; dùng atomic conditional update/ledger và kiểm tra row count.
6. Nó không tự đồng bộ order DB, reservation record, payment, retry/failover và audit; cần nguồn/ledger và reconciliation.
7. **Không.** Timeout không chứng minh SKU không tồn tại hoặc hết hàng; dùng trạng thái lỗi/chưa xác nhận.
8. Chỉ khi command path thiếu atomic guard mới có thể xảy ra; phải chặn bằng budget ledger, unique constraint/idempotency.
9. Tenant, market, channel, price list, currency, SKU, segment/tier và revision tùy policy.
10. Không; `endAt` là ranh giới exclusive.
11. TTL cache không được làm một campaign hết hạn sống thêm quá hard business deadline.
12. `loadedAt` là lúc nạp bản sao; `sourceCommittedAt` là lúc nguồn commit; `businessValidUntil` là deadline domain cho phép dùng.
13. Conditional publish theo revision floor/generation và cached revision, thực hiện nguyên tử khi cạnh tranh.
14. Event retry/out-of-order có thể đến sau; consumer chỉ áp revision mới hơn và idempotent.
15. Mỗi Caffeine JVM giữ entry riêng; cần thông báo, version guard, TTL và reconciliation/catch-up.
16. Dùng `minRevision`/watermark từ commit, cache guard và authoritative read/replica catch-up khi snapshot quá cũ.
17. Không; `@Cacheable` có thể bỏ qua body khi hit, không phù hợp command thay đổi trạng thái. Dùng idempotency ledger/transaction.
18. Không reserve/trừ số lượng lần hai; trả lại kết quả đã commit hoặc trạng thái retry an toàn.
19. Chỉ một transition được commit, không vừa giữ thành công vừa hoàn kho hoặc release hai lần.
20. Khi DB khỏe, có thể bypass cache với quota. Khi DB lỗi, chỉ hiển thị stale trong budget được phép hoặc trả degraded; checkout vẫn cần nguồn/quote hợp lệ.
21. Entry mới có thể được tạo từ replica/consumer đã chậm nhiều phút; cần đo nguồn commit revision và lag của event.
22. Atomic conditional decrement/claim slot, per-customer unique/idempotency và transaction/saga phù hợp.
23. Giảm 10% là 2,5 triệu nhưng bị cap 2 triệu; giá còn **23.000.000 VND** trước các phần thuế/phí bổ sung nếu có.
24. Mock không kiểm tra transaction isolation, locking, unique constraints và race trên nhiều database connections.
25. Transactional outbox/durable queue replay, consumer offset, generation reconciliation và revision guard.
26. UI có thể chấp nhận thông tin tham khảo cũ có nhãn; quota/stock/giá chốt là bất biến không được quyết định từ bản sao chưa xác nhận.
27. Không đủ nếu tồn kho/fulfillment khác theo warehouse pool/kênh; key phải mang đúng scope hoặc API phải định nghĩa tổng hợp nhất quán.
28. Các lớp có thể re-publish bản cũ và tạo freshness mới từ dữ liệu nguồn stale; chỉ revision/source timestamp và đường invalidation đầy đủ mới cho biết data age thực.

## 35. Checklist trước triển khai production

- [ ] Có **data owner** rõ cho Price, Promotion, Inventory; không có hai service cùng âm thầm quyết định nguồn thẩm quyền của một field.
- [ ] Phân biệt **dữ liệu hiển thị** với **giá/ưu đãi/hàng hóa đã cam kết**; checkout không chốt từ cache hit thông thường.
- [ ] Mỗi use case có normal freshness budget, degraded stale budget và business hard validity được phê duyệt.
- [ ] Cache regions tách theo lifecycle cần thiết; TTL/hard expiry không gom bừa product info, giá, promo và tồn kho.
- [ ] Cache key phân biệt đúng tenant, market, channel, currency, price list, segment, SKU, warehouse pool, campaign/ruleset khi kết quả phụ thuộc.
- [ ] Có canonical key encoding; không để delimiter collision, không dùng raw tokens/PII trong key/log/metric.
- [ ] Authorize tenant/customer và validate basket/quote trước khi trả response hoặc chốt giao dịch.
- [ ] Giá dùng `BigDecimal` hoặc đơn vị tiền tệ chính xác, có policy tax/rounding/stacking và revision có thể audit.
- [ ] Quote có ID, customer/basket scope, validUntil, status/idempotency và rõ chính sách giữ giá vs tính lại.
- [ ] Campaign có `startsAt/endsAt`, timezone/clock có thẩm quyền, ranh giới `[startAt,endAt)`, ruleset revision và cơ chế hủy sớm.
- [ ] Coupon eligibility không thay atomic redemption; quota/per-user limits được kiểm tra tại transaction boundary.
- [ ] Tồn kho có khái niệm on-hand/reserved/safety/available được định nghĩa theo kho/kênh, không chỉ một số nguyên Redis.
- [ ] Reservation kiểm tra và giảm available **nguyên tử**, ghi ledger/outbox, có trạng thái HELD/CONFIRMED/RELEASED/EXPIRED và idempotent release.
- [ ] Retry, payment timeout, late callback và hold expiry không tạo double charge, double reserve hoặc double release.
- [ ] Không cache command có side effect bằng `@Cacheable`; dùng idempotency ledger/unique constraints.
- [ ] Price/Promo/Inventory updates sinh event sau commit bằng outbox nếu không được mất invalidation.
- [ ] Consumer chấp nhận duplicate/out-of-order, không ghi lùi revision, có dead-letter/replay và lag monitoring.
- [ ] Cache envelope giữ schemaVersion/dataRevision/generation/loadedAt/hard validity phù hợp.
- [ ] Loader cũ không thể ghi stale fill sau invalidate; Redis/Caffeine publication có fence phù hợp.
- [ ] Read-your-writes dùng minRevision/authoritative read khi cần; không chỉ dựa vào TTL.
- [ ] Caffeine L1 + Redis L2 có contract invalidation/catch-up; pub/sub không bền không phải đường duy nhất.
- [ ] Cache outage có fail-open read display trong quota, nhưng không bỏ qua kiểm tra quota/stock/quote của command path.
- [ ] Không biến timeout thành NOT_FOUND/OUT_OF_STOCK/NOT_ELIGIBLE; lỗi domain và lỗi hạ tầng được phân biệt.
- [ ] Có unit test boundary `endAt` và `validUntil` bằng Clock giả, không lệ thuộc `Thread.sleep`.
- [ ] Có integration test atomic inventory reservation, promotion budget, per-customer limits, rollback, outbox, duplicate event và late fill.
- [ ] Có fault test Redis outage/failover, nguồn/replica lag, pod offline, nhiều kho và cả cache cold start.
- [ ] Có load test flash sale với contention thật, source quota, single-flight, queue depth và p95/p99.
- [ ] Dashboard hiển thị **source revision lag, stale rejections, quote conflicts, promo budget/redeem conflicts, inventory oversell/reconciliation drift**, không chỉ cache hit.
- [ ] Có runbook chặn command unsafe, replay event, đối chiếu ledger và dọn cache đúng scope, không lạm dụng `FLUSHALL`.
- [ ] Có quy trình reconciliation định kỳ và owner xử lý sai lệch sau incident.
- [ ] Có kế hoạch rollback schema/key version và cache warm-up có giới hạn khi triển khai mới.

## 36. Kết luận: cache quyết định tốc độ đọc, domain quyết định tính hợp lệ

Để quản lý độ mới của **giá, khuyến mãi và tồn kho**, cần nhìn chúng là **ba luồng trạng thái nghiệp vụ khác nhau**:

- **Giá:** cache giúp hiển thị nhanh; quote/policy quyết định giá được hứa giữ và giá trên order đã commit.
- **Khuyến mãi:** cache giúp tìm/rendere rule và banner; thời gian hiệu lực, eligibility, per-user limit và budget cần kiểm tra ở điểm tiêu ưu đãi.
- **Tồn kho:** cache giúp ước tính available; inventory reservation/ledger với thao tác có điều kiện nguyên tử mới là nơi quyết định có thể cam kết bán.

```mermaid
flowchart LR
    A["Bản sao cache: nhanh, có thể cũ"] --> B["Hiển thị tham khảo"]
    B --> C["Khách xác nhận giao dịch"]
    C --> D["Price quote/policy validation"]
    D --> E["Promotion quota + eligibility commit"]
    E --> F["Atomic inventory reservation"]
    F --> G["Order transaction/saga"]
    G --> H["Outbox + revision invalidation"]
    H -. "Làm mới, không ghi lùi" .-> A
```

**Kết luận cốt lõi:** TTL không phải quy định hiệu lực thương mại, cache hit không phải chứng cứ còn hàng, và invalidation đơn thuần chưa chặn được stale fill. Trong **DATA_CACHING**, thiết kế vững cần **cache key đủ ngữ cảnh**, **TTL theo deadline/độ cũ được chấp nhận**, **transaction/outbox/invalidation**, **revision/generation fencing**, **giới hạn tải khi cache miss**, và **bất biến giao dịch tại nguồn có thẩm quyền**. Chỉ khi những yếu tố đó được kiểm thử dưới cạnh tranh, timeout và thay đổi lịch/giá thực tế, hệ thống mới giảm độ trễ/tải nguồn mà không đổi lấy sai giá, vượt ưu đãi hoặc bán vượt tồn kho.
