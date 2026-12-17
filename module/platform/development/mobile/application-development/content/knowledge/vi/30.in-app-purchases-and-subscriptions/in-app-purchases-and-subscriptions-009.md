# Đối chiếu hoàn tiền, thu hồi hoặc hết hạn rồi cập nhật quyền trên máy chủ và các thiết bị liên quan

Một người dùng đã mua gói Premium trên điện thoại, dùng được tính năng trả phí trong nhiều tuần, rồi yêu cầu **hoàn tiền (refund)**. Cửa hàng chấp thuận hoàn tiền trong khi ứng dụng không chạy. Ở một tình huống khác, thuê bao **hết hạn** vì không gia hạn; ở tình huống khác nữa, cửa hàng **thu hồi giao dịch (revocation)**. Nếu backend vẫn trả `premium=true` hoặc điện thoại khác giữ mãi một cờ cache cũ, người dùng sẽ nhìn thấy quyền khác nhau giữa các thiết bị. Ngược lại, nếu backend nhận một webhook trễ và thu hồi **toàn bộ** quyền mà không kiểm tra người dùng vẫn có một giao dịch hợp lệ khác, ứng dụng có thể khóa nhầm dịch vụ đã được trả tiền.

Vấn đề không chỉ là **nhận thông báo của cửa hàng**. Hệ thống phải đối chiếu trạng thái có thẩm quyền của Google Play hoặc App Store, cập nhật **transaction ledger và entitlement** theo quy tắc nghiệp vụ, sau đó truyền **phiên bản quyền mới** tới các thiết bị đã đăng nhập; mọi API nhạy cảm phải kiểm quyền phía máy chủ. Kể cả khi push bị mất, app đang offline hoặc người dùng đổi máy, kết quả phải có đường phục hồi chính xác.

Đây là bài thuộc chương **Mua hàng và thuê bao** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá khi nào giải pháp đa nền tảng là phù hợp. Trọng tâm bài này là **vòng đời quyền sau giao dịch**, không phải cách thiết kế màn hình thanh toán ban đầu. Những mẫu API và mã chỉ phục vụ học tập; khi triển khai cần đối chiếu phiên bản SDK, API cửa hàng và chính sách sản phẩm đang áp dụng.

> **Nguyên tắc cốt lõi:** **Hoàn tiền/thu hồi/hết hạn là thay đổi trạng thái thương mại, không phải một lệnh “tắt Premium” gửi trực tiếp tới một chiếc điện thoại.** Backend xác minh sự kiện và tính lại quyền; mọi thiết bị đọc entitlement snapshot của đúng tài khoản, có phiên bản, thời điểm hiệu lực và giới hạn sử dụng offline rõ ràng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **refund**, **revocation**, **subscription expiration**, **auto-renew off**, **billing retry**, **grace period**, **account hold**, **voided purchase** và sự kiện gia hạn.
2. Mô tả luồng **store state → store notification/API verification → backend ledger → entitlement projection → API authorization → mobile clients**.
3. Giải thích vì sao webhook RTDN/App Store Server Notifications V2 chỉ là **tín hiệu đối soát**, không phải bằng chứng duy nhất hay một lệnh trực tiếp áp trạng thái.
4. Thiết kế Google Play reconciliation bằng Google Play Developer API, Real-time Developer Notifications (RTDN), các API kiểm trạng thái subscription/product và Voided Purchases API khi phù hợp.
5. Thiết kế App Store reconciliation bằng App Store Server API, App Store Server Notifications V2, signed transaction/renewal info; hiểu vai trò `Transaction.currentEntitlements`, `Transaction.updates` và `revocationDate` của StoreKit 2.
6. Tính entitlement từ **nhiều nguồn grant**, nhiều kỳ subscription, nhiều product/offer và sự kiện hoàn tiền mà không thu hồi nhầm các quyền độc lập.
7. Xây **idempotent ledger**, versioned projection, immutable audit và cơ chế chống xử lý notification trùng/sai thứ tự.
8. Thiết kế client đồng bộ giữa nhiều thiết bị qua push hint, foreground fetch, phiên bản entitlement, cache có giới hạn và kiểm authorization phía server.
9. Xác định điều gì có thể/cannot bảo đảm khi thiết bị offline, user force-quit, app bị kill hoặc store API đang lỗi.
10. Lập test matrix sandbox/backend/device, bao gồm race conditions, account A/B, refund sau renewal và các tình huống bảo toàn dữ liệu người dùng.

## 2. Tình huống xuyên suốt: thu hồi Premium nhưng hai thiết bị chưa đồng bộ

Ứng dụng **Nhật ký hiện trường** cho phép kỹ thuật viên lưu báo cáo offline. Gói `premium_monthly` mở tính năng **đồng bộ nhiều thiết bị**, **xuất file nâng cao** và **tăng dung lượng upload**. Account ứng dụng `test-A` được đăng nhập trên hai installation:

- `device-android-A1`: điện thoại Android có mạng.
- `device-ios-A2`: iPhone đang ngoại tuyến.

Trong **nhánh Google Play**, A đã mua qua Play trên Android và backend cấp `premium_access` cho account A; trên iPhone, app có thể đọc entitlement của **cùng tài khoản ứng dụng** nếu chính sách sản phẩm và quy tắc phân phối của các store cho phép. Trong **nhánh App Store**, giả định A mua qua App Store và hai thiết bị cũng có quyền backend theo policy tương ứng. **Hai nhánh là hai giao dịch thử nghiệm độc lập**, không dùng cùng một purchase token giữa hai store.

### 2.1. Dữ liệu fixture

| Thuộc tính | Giá trị giả định | Ý nghĩa |
|---|---|---|
| Account | `test-A` | Chủ sở hữu entitlement backend |
| Account thử cách ly | `test-B` | Không được thừa hưởng quyền A |
| Product | `premium_monthly` | Thuê bao có kỳ hạn |
| Entitlement | `premium_access` | Quyền dùng tính năng trả phí |
| Store reference | `STORE-TX-221` | Mã giả, không phải token/JWS thực |
| Domain event | `EV-REFUND-221` | Sự kiện backend đối chiếu |
| Kỳ đã xác nhận | Từ **2030-04-01 00:00 UTC** đến trước **2030-05-01 00:00 UTC** | Fixture độc lập với ngày hiện tại |
| Entitlement trước điều chỉnh | `projectionVersion=12`, ACTIVE | Quyền đã được backend xác nhận |
| Refund hiệu lực | **2030-04-15 10:00 UTC** | Store có bằng chứng thu hồi kỳ hiện hành |
| Store webhook đến backend | **10:03 UTC** | Tín hiệu có thể đến trễ |
| Backend xác minh/commit | **10:04 UTC** | Phiên bản entitlement cập nhật thành `v13` |
| Android kiểm quyền lại | **10:04:20 UTC** | Client online fetch được v13 |
| iPhone trở lại có mạng | **11:30 UTC** | Trước đó có thể vẫn giữ cache v12 |

**Mọi ngày giờ, ID và trạng thái ở bảng là dữ liệu giả định** để thiết kế và tính toán, không phải hành vi thực tế đã đo của Google/Apple. Không dùng một giao dịch `STORE-TX-221` đồng thời ở Play và App Store.

### 2.2. Kết quả nghiệp vụ đúng

Ở **10:00 UTC**, store đã có một thay đổi hiệu lực nhưng backend chưa nhận/verify; không thể yêu cầu một chiếc máy offline biết ngay. Ở **10:04 UTC**, backend đã xác minh refund nên **API cloud export yêu cầu Premium phải từ chối account A** nếu không còn grant hợp lệ nào khác. Android online có thể nhận thông báo phiên bản mới qua push hoặc foreground fetch. iPhone ngoại tuyến **có thể còn hiển thị snapshot v12** theo offline policy đã công bố; khi trở lại mạng, nó phải fetch v13 và áp feature gating nhất quán.

**Không nhầm thời điểm store refund effective với thời điểm backend biết/commit hoặc thời điểm UI thay đổi.** Một độ trễ phát hiện trạng thái thực tế là một chỉ số vận hành cần đo, không thể làm cho thiết bị offline bị thu hồi tức thì chỉ bằng gửi push.

### 2.3. Những nhánh khác phải tách riêng

Để tránh suy luận sai, bài sử dụng thêm các **nhánh độc lập**:

- **EXP:** thuê bao hết hạn lúc `2030-05-01 00:00 UTC`, không có kỳ gia hạn hợp lệ.
- **CANCEL:** người dùng tắt auto-renew vào `2030-04-20` nhưng kỳ đã trả tiền vẫn còn đến cuối tháng.
- **RENEW:** cửa hàng ghi kỳ mới trước khi một notification “EXPIRED” cũ tới trễ.
- **CREDIT:** một purchase consumable `export_credits_10` đã được cấp 10 credits rồi bị void/refund.
- **MULTI-GRANT:** account còn một non-consumable hợp lệ mở cùng tính năng, dù subscription bị refund.
- **OWNER:** A logout, B login trên cùng một máy, rồi entitlement update dành cho A đến muộn.

Các nhánh không được cộng lại như một lịch giao dịch thật nếu không có đầy đủ thứ tự hiệu lực và bằng chứng riêng.

## 3. Thuật ngữ: refund, revoke và expire không đồng nghĩa

| Khái niệm | Bản chất | Câu hỏi phải đặt |
|---|---|---|
| **Refund** | Cửa hàng/merchant hoàn lại khoản thanh toán theo quy tắc hiện hành | Hoàn tiền toàn bộ hay một phần? Quyền bị thu hồi từ lúc nào? |
| **Revocation** | Một giao dịch hoặc entitlement từ store không còn được thừa nhận theo trạng thái đã xác minh | Có `revocationDate`/effective time và reason nào? |
| **Expiration** | Kỳ quyền theo thời gian kết thúc, không có kỳ tiếp theo đang có hiệu lực | Có renewal/grace/extension nào hợp lệ không? |
| **Auto-renew off** | Người dùng không muốn tự gia hạn cho kỳ sau | Quyền của kỳ đã thanh toán còn đến khi nào? |
| **Billing retry** | Store đang thử lại thanh toán gia hạn | App có grace entitlement hay đã vào hold? |
| **Grace period** | Khoảng thời gian store có thể duy trì quyền theo chương trình/chính sách | Store/config/product cho phép quyền gì? |
| **Account hold** | Thuê bao bị giữ do vấn đề thanh toán theo provider rules | Khi nào dừng quyền? Có thể phục hồi không? |
| **Voided purchase** | Một giao dịch Play bị void do refund/chargeback/hủy/lý do liên quan | Cần đảo fulfillment nào? Tính credits đã dùng ra sao? |
| **Rebilling/Renewal** | Một kỳ giao dịch mới theo subscription lifecycle | Có bị trùng period/transaction cũ không? |
| **Client cache stale** | Thiết bị chưa biết projection mới nhất | Cần fetch theo account/version, không tự tin local Boolean |

### 3.1. Auto-renew off thường **không** phải revoke ngay

Nếu A tắt auto-renew ngày 20/04 nhưng store xác minh kỳ hiện tại còn tới 01/05, app không nên tắt Premium ngay 20/04. Cần phân biệt:

```text
renewalPreference = AUTO_RENEW_DISABLED
currentPaidPeriod = [2030-04-01, 2030-05-01)
entitlement = ACTIVE until 2030-05-01 if no earlier revocation
```

Ngược lại, **refund/revocation effective 15/04** có thể làm quyền dừng sớm hơn 01/05 theo contract. Không lấy ngày hết hạn cũ để bỏ qua một revocation mới đã verify.

### 3.2. Expired chưa đủ để kết luận account không còn quyền

Một account có thể sở hữu:

- Thuê bao `premium_monthly` kỳ cũ đã EXPIRED.
- Một **non-consumable** `premium_lifetime_unlock` còn hợp lệ.
- Một entitlement Premium do hợp đồng tổ chức được cấp độc lập, nếu backend sản phẩm hỗ trợ.

Khi một source grant hết hạn, **tính lại toàn bộ các grants có thể cấp quyền**; không set `account.isPremium=false` ngay chỉ vì subscription A hết hạn.

### 3.3. Refund của consumable cần chính sách riêng

Một giao dịch `export_credits_10` có thể đã được cộng 10 credits và người dùng đã dùng 7. Khi giao dịch đó bị refund/void, backend không thể giải quyết bằng việc “xóa 10 credits” thiếu ngữ cảnh. Cần chính sách rõ về credits **đã sử dụng**, balances âm, debt/hold, bù trừ hợp lệ, fraud và hỗ trợ khách hàng. Transaction ledger và usage ledger phải có dấu vết, không xóa historical effects.

### 3.4. Mọi loại thay đổi đều cần bằng chứng store

Một webhook có type `REFUND`, một client báo `expired=true` hoặc một hệ điều hành phát event **không tự đủ** để thay đổi quyền. Bằng chứng phải đến từ store verification API/signed transaction/renewal data phù hợp; backend kiểm package/bundle/product/environment, owner linkage, effective date và trạng thái hiện hành.

## 4. Kiến trúc đối chiếu từ cửa hàng tới các thiết bị

```mermaid
flowchart TD
    STORE["Google Play / App Store: transaction state"] --> EVENT["RTDN / App Store Server Notifications V2"]
    STORE --> API["Provider verification/status APIs"]
    EVENT --> Q["Authenticated event intake, durable queue, dedupe"]
    Q --> VERIFY["Query and verify store current state"]
    API --> VERIFY
    VERIFY --> REDUCE["Idempotent ledger + entitlement reducer"]
    REDUCE --> DB["Versioned entitlement snapshot v13"]
    DB --> ENFORCE["Backend API authorization checks"]
    DB --> HINT["Push/SSE/notification: entitlement version changed"]
    HINT --> A1["Android device A1 online"]
    HINT -.-> A2["iOS device A2 offline: hint may not arrive"]
    A1 --> FETCH["Authenticated GET entitlement v13"]
    A2 --> RESUME["On reconnect/foreground, fetch v13"]
    FETCH --> UI["Update repository & feature gates"]
    RESUME --> UI
    DB --> AUDIT["Audit / monitoring / reconciliation jobs"]
```

### 4.1. Những mốc tuyệt đối không được gộp

| Mốc | Điều chứng minh | Điều chưa chứng minh |
|---|---|---|
| Store refund đã có hiệu lực | Store thương mại đã thay đổi | Backend đã biết hoặc device đã biết |
| Webhook accepted | Endpoint backend nhận request | Signature hợp lệ/current status đã verify |
| Store API verified | Backend có snapshot đáng tin của store | Entitlement reducer/DB đã commit |
| Entitlement projection v13 commit | Backend quyền đã thay đổi | Mọi thiết bị đã fetch v13 |
| Push provider accepted | Push hint đã được nhận bởi provider | Device đã hiện/đã đồng bộ |
| Device callback received | App có cơ hội refresh | Local DB cập nhật thành công |
| Client repository committed v13 | Thiết bị có snapshot mới | User đã xem màn hình Premium |
| Server Premium API denied | Server đang thực thi quyền mới | Offline UI đã cập nhật tức thì |

**Push chỉ là tín hiệu.** Server endpoint thực hiện cloud upload/export phải luôn kiểm quyền **server-side** phù hợp operation. Nếu client giữ `isPremium=true`, nó vẫn không được dùng API trả phí sau khi server đã thu hồi entitlement.

### 4.2. Vì sao không broadcast “setPremium=false”?

Một lệnh từ webhook đến client với nội dung `{"isPremium":false}` có thể đến muộn, trùng, sai account hoặc sau một giao dịch mua hợp lệ khác. Thiết kế tốt hơn:

```json
{
  "kind": "entitlements_changed",
  "accountScopeHint": "opaque-scope",
  "projectionVersionHint": "13"
}
```

Client xác định **tài khoản hiện tại** và fetch entitlement snapshot có authorization từ backend. Không coi hint version là nguồn cấp/thu hồi quyền, không gửi raw purchase token/JWS hay chi tiết refund vào push body.

## 5. Google Play: nhận và xác minh thay đổi sau mua

### 5.1. Ba nguồn tín hiệu cần phối hợp

| Nguồn | Khi nào hữu ích | Giới hạn |
|---|---|---|
| **RTDN — Real-time Developer Notifications** | Gợi ý subscription/product đổi trạng thái khi app không chạy | Delivery bất đồng bộ, có thể trùng, trễ; không đủ làm current entitlement |
| **Google Play Developer API** | Truy vấn và xác minh purchase/subscription state theo token/product/package | Cần backend credentials, quota, xử lý response/các trường theo phiên bản |
| **Voided Purchases API** | Phát hiện các giao dịch bị void như refund/chargeback khi phù hợp | Phạm vi loại giao dịch, cửa sổ dữ liệu/filters/retention theo API; không phải event log vô hạn |

Trên Android client, **BillingClient** còn cho phép query những purchase hiện được Play báo thuộc store account. Tuy nhiên nó **không** thay backend verification, không trả đủ mọi voided/consumed transaction đã xảy ra trong lịch sử và không giải quyết account binding.

### 5.2. Subscription RTDN phải dẫn đến truy vấn store

Ví dụ event từ Google infrastructure có thể cho biết token thuộc một subscription có thay đổi. Một server handler nên làm:

```text
RTDN message via configured Pub/Sub delivery:
  authenticate Pub/Sub push source / IAM according to deployment
  decode and validate message envelope/schema
  record event reference idempotently and enqueue verification
  ACK transport only after durable acceptance into queue

verification worker:
  resolve packageName, purchaseToken, expected app/environment
  call Google Play Developer API (subscription status endpoint)
  validate state, line items, product/plan, expiry, linked token
  compare current evidence to ledger and owner mapping
  atomically recompute entitlement snapshot
  emit entitlement-version-changed event if changed
```

RTDN có thể thông báo sự kiện cancel/renew/recover/on hold/expired/revoked theo contract và phiên bản API. Nhưng **“subscription canceled” có thể chỉ nghĩa auto-renew đã tắt**, trong khi kỳ quyền đã trả vẫn hiệu lực. Không gán quyền DISABLED chỉ vì tên notification có từ CANCEL. Backend truy vấn **line items/expiration/current subscription state** rồi ánh xạ theo sản phẩm.

### 5.3. Vị trí của SubscriptionsV2, Product Purchases và Voided Purchases

Trong tích hợp Google Play hiện đại, các nhóm API thường tương ứng:

- **Subscriptions V2**: query trạng thái thuê bao, line items, expiry, renewal context theo package/purchase token.
- **One-time product purchases**: kiểm trạng thái sản phẩm mua một lần và các thông tin cần thiết theo API hiện hành.
- **Voided Purchases API**: đối chiếu các giao dịch bị void trong phạm vi thời gian và filter hợp lệ; hữu ích khi RTDN bị mất hoặc cần xử lý giao dịch tiêu hao/chargeback.

Một purchase token có thể đổi khi subscription được nâng cấp, đổi gói hoặc đăng ký lại tùy dòng nghiệp vụ. Backend cần theo dõi **subscription lineage/linked purchase token** theo dữ liệu store, không gắn mọi quyền vào một token vĩnh viễn. **Không giữ raw purchase token trong client analytics**; backend bảo vệ token dùng để query API.

### 5.4. Refund không nhất thiết giống void một subscription vĩnh viễn

Một event voided có thể tác động tới:

- Giao dịch **consumable** đã fulfillment; cần điều chỉnh balance/usage ledger theo product policy.
- Một **non-consumable** đã hoàn tiền; thu hồi grant phát sinh từ giao dịch đó nếu store xác nhận.
- Một **kỳ thuê bao**; cần phân tích subscription current state, effective time và các kỳ khác còn hợp lệ.

Đừng viết một handler “nếu voided ⇒ set user.premium=false” cho tất cả product types. **Refund xử lý theo source grant/transaction-period**, sau đó mới recompute effective entitlement.

### 5.5. Một backend event intake tránh mất dữ liệu khi server restart

```mermaid
flowchart TD
    R["RTDN Pub/Sub push"] --> AUTH{"Valid authenticated transport + schema?"}
    AUTH -->|"No"| REJ["Reject, sanitized audit"]
    AUTH -->|"Yes"| Q["Insert dedupe record + durable verification job"]
    Q --> ACK["ACK Pub/Sub transport"]
    Q --> API["Query Google Play current purchase state"]
    API --> APPLY{"Verified + owner mapped?"}
    APPLY -->|"No"| HOLD["Retry/hold owner conflict; no arbitrary revocation"]
    APPLY -->|"Yes"| DB["Ledger event + projection vNext transaction"]
    DB --> PUB["Entitlement changed for account"]
```

Nếu worker gọi store API trước khi **đưa vào queue bền vững**, một crash có thể làm mất cơ hội đối chiếu dù Pub/Sub đã nhận ACK. Cần thiết kế ACK/queue/job retry theo hạ tầng thật, kiểm idempotency. Không ACK chỉ dựa trên việc đọc header hoặc parse JSON xong khi nhiệm vụ chưa được lưu.

### 5.6. Trường hợp RTDN đến muộn hơn thời điểm expiry

Giả sử store xác nhận quyền hết lúc **00:00 UTC** nhưng RTDN đến backend lúc **00:17**. Nếu backend authorization chỉ dựa vào cron/webhook, account có thể được grant sai trong 17 phút. Đối với thuê bao đã biết expiry:

1. Lưu `effectiveUntil` được xác minh trong entitlement projection.
2. Mỗi authorization request so thời điểm server hiện hành với validity window và policy grace.
3. Có scheduled reconciliation trước/sau expiry khi cần, đồng thời xử lý RTDN.
4. Khi store API xác nhận kỳ gia hạn mới, cập nhật grant/expiry và version.
5. Không tự extend 30 ngày chỉ vì *dự đoán* auto-renew sẽ thành công.

Như vậy, **expiry đã biết có thể được thực thi ngay tại backend theo đồng hồ server**, ngay cả khi thông báo EXPIRED chưa tới. Với grace/billing retry cần policy theo trạng thái có thẩm quyền.

### 5.7. Mobile Play BillingClient chỉ bổ sung bằng chứng

Android app đang foreground có thể dùng `BillingClient.queryPurchasesAsync` để phát hiện store purchase hiện hành và gửi token về backend sau auth. Nhưng:

```text
Play query reports currently owned subscription:
  -> submit protected token candidate to backend
  -> backend verify store/current owner
  -> backend entitlement vNext (if changed)
  -> Android fetch current entitlement snapshot
```

Nếu `queryPurchasesAsync` không tìm thấy subscription tại thiết bị B, không được lập tức xóa **entitlement account A đã có nguồn khác**; backend chính là nơi tổng hợp các quyền hợp lệ. Và nếu query trả một purchase nhưng đã gắn cho app account khác, **không cấp lại** chỉ vì thiết bị đang dùng cùng Play store account.

### 5.8. Các lỗi phải phân loại

| Lỗi | Ý nghĩa | Hành động |
|---|---|---|
| API store 5xx/timeout | Tạm chưa xác minh được | Retry/backoff, không tự coi refund |
| API store 401/403 | Credentials/IAM sai hoặc quyền API thiếu | Báo lỗi cấu hình, không spam retry |
| Token không tìm thấy | Có thể invalid, đổi token, sai package/environment | Kiểm linkage/chẩn đoán, không revoke hàng loạt |
| Voided purchase verified | Source transaction không còn hợp lệ theo thời điểm | Reconcile riêng source effect/grant |
| RTDN duplicate | Một notification tới nhiều lần | Idempotent queue/ledger |
| RTDN out-of-order | Sự kiện cũ tới sau trạng thái mới | Query current state, version/effective date |
| Billing client offline | Không hỏi store được từ thiết bị | Backend snapshot + offline lease, refresh khi online |

## 6. App Store: signed notifications, expiration và revocation

### 6.1. App Store Server Notifications V2 là tín hiệu backend

Apple có **App Store Server Notifications V2** để gửi cập nhật trạng thái thuê bao và giao dịch tới endpoint server đã cấu hình. Payload có thể chứa **signedPayload (JWS)** với notification metadata và signed transaction/renewal details theo trường hợp. Cần:

1. Kiểm chữ ký JWS và trust chain Apple theo verifier/library được hỗ trợ.
2. Kiểm bundle ID, app Apple ID khi applicable, environment sandbox/production, subtype và định danh notification.
3. Dedupe notification UUID/event identity.
4. Xác định original transaction ID/transaction ID và account linkage.
5. Nếu cần, query **App Store Server API** để biết status/current transaction/history thay vì chỉ suy từ một event.
6. Ghi event source và reduce entitlement trong DB transaction, không cấp/thu hồi tùy tiện.

**Không** tin một HTTP POST có chữ `notificationType=REFUND` nếu `signedPayload` chưa được verify. Chỉ base64 decode JWS header/payload không phải signature verification.

### 6.2. Các nhóm sự kiện cần hiểu theo effective state

| Nhóm Apple notification | Ý nghĩa có thể liên quan | Backend phải làm |
|---|---|---|
| `REFUND` / refund-related events | Giao dịch đã được hoàn tiền, có signed transaction update | Verify signed fields và effective revocation; không tắt grant khác |
| `REVOKE` | Quyền/giao dịch bị thu hồi theo store semantics | Kiểm revocationDate/transaction, recompute source grant |
| `EXPIRED` | Kỳ subscription kết thúc theo tình trạng store | Kiểm có renewal/grace/extension mới không |
| `DID_FAIL_TO_RENEW` | Có vấn đề khi gia hạn, có thể có grace/billing retry | Không mặc định mọi trường hợp đều hết quyền ngay |
| `DID_RENEW` / renewal-related | Có kỳ mới hợp lệ | Ghi đúng transaction/period, không cộng trùng |
| `DID_CHANGE_RENEWAL_STATUS` | Người dùng thay đổi auto-renew preference | Không coi tắt auto-renew là refund tức thì |
| `GRACE_PERIOD_EXPIRED` hoặc tương đương theo API | Hết quyền grace đã cấp | Reconcile current subscription/grant |

Tên loại notification/subtype có thể được mở rộng/thay đổi theo Apple documentation; triển khai phải có **default handler an toàn**: log event type đã sanitize, enqueue verification nếu có transaction identity hợp lệ, không suy đoán quyền dựa trên một enum chưa biết.

### 6.3. StoreKit 2 trên thiết bị không phải nguồn quyền server

Trong iOS, StoreKit 2 cung cấp:

- `Transaction.currentEntitlements`: những quyền StoreKit đang báo hiện hữu theo context cửa hàng.
- `Transaction.updates`: luồng thay đổi transactions khi app được chạy.
- `Transaction.revocationDate`: thông tin thu hồi liên quan giao dịch khi được store cung cấp.
- `Transaction.expirationDate`: thời điểm hết hạn với loại giao dịch có kỳ.
- `Product.SubscriptionInfo.Status` và các API liên quan: hỗ trợ đọc thông tin subscription theo StoreKit.

Một `Transaction.currentEntitlements` rỗng không chứng minh app account không còn **mọi** entitlement backend, đặc biệt nếu backend có quyền từ store khác hoặc grant doanh nghiệp. Ngược lại, một client đang offline có thể chưa biết một revocation mới. **Server vẫn phải kiểm chính sách cấp quyền cho những API trả phí.**

### 6.4. Swift: duyệt những transaction có thể ảnh hưởng quyền

```swift
import Foundation
import StoreKit

struct StoreEntitlementCandidate {
    let productId: String
    let transactionId: UInt64
    let originalId: UInt64
    let expiresAt: Date?
    let revokedAt: Date?
    let signedTransaction: String
}

func verifiedCurrentStoreCandidates()
    async -> [StoreEntitlementCandidate] {

    var result: [StoreEntitlementCandidate] = []
    for await verification in Transaction.currentEntitlements {
        switch verification {
        case .verified(let tx):
            result.append(
                StoreEntitlementCandidate(
                    productId: tx.productID,
                    transactionId: tx.id,
                    originalId: tx.originalID,
                    expiresAt: tx.expirationDate,
                    revokedAt: tx.revocationDate,
                    signedTransaction: tx.jwsRepresentation
                )
            )
        case .unverified:
            // Never treat an unverified transaction as a grant.
            continue
        }
    }
    return result
}
```

**Đây chỉ là code thu thập candidates**, không phải đoạn chứng minh đã refund. API `currentEntitlements` phản ánh những quyền store hiện còn theo contract; giao dịch đã refund/hết hạn có thể **không xuất hiện** trong danh sách, nên không thể dùng vòng lặp này để điều tra đầy đủ lịch sử revocation. Dùng Transaction history/update và **App Store Server API/Notifications** trên backend để đối chiếu. Không gửi JWS vào logs; chỉ chuyển có bảo mật tới verifier. Mã mẫu chưa được build hay thử trên thiết bị.

### 6.5. Swift: fetch backend entitlement riêng sau store update

```swift
import Foundation

struct EffectiveEntitlement: Decodable, Sendable {
    let entitlementId: String
    let accountScope: String
    let access: String
    let version: Int64
    let verifiedAt: Date
    let validUntil: Date?
}

protocol EntitlementBackend: Sendable {
    func fetchCurrentEntitlement(
        for accountScope: String
    ) async throws -> EffectiveEntitlement
}

func refreshServerBackedPremium(
    backend: any EntitlementBackend,
    authenticatedAccount: String
) async throws -> EffectiveEntitlement {
    let snapshot = try await backend.fetchCurrentEntitlement(
        for: authenticatedAccount
    )
    guard snapshot.accountScope == authenticatedAccount else {
        throw EntitlementError.ownerMismatch
    }
    return snapshot
}

enum EntitlementError: Error {
    case ownerMismatch
}
```

**Cảnh báo production:** trong code thật `accountScope` không được dùng để chọn account tùy ý ở server; backend suy account từ auth token. Client cũng cần version compare, session-generation fence và local transaction khi ghi snapshot. Việc `access="ACTIVE"` do response giả chưa chứng minh chữ ký hay TLS nếu ứng dụng chưa xác thực server; mã chỉ minh họa tách backend fetch khỏi StoreKit.

### 6.6. App Store Server API và kiểm lineage

Một thuê bao tự gia hạn có thể có **nhiều transaction IDs** nhưng liên kết bởi original transaction ID/chuỗi subscription; từng kỳ có thời gian hiệu lực khác nhau. App Store Server API giúp kiểm thông tin subscription status/transaction history tùy endpoint. Backend nên:

- Giữ original transaction ID và exact transaction/period identity.
- Không áp event `EXPIRED` cũ lên subscription đã gia hạn kỳ mới.
- Nếu có upgrade/downgrade trong subscription group, xem quyền cuối cùng theo store/subscription policy.
- Nếu refund một transaction cụ thể, xác định grant/period bị ảnh hưởng thay vì xóa mọi quyền của original ID.
- Nếu có family sharing hoặc offers đặc biệt, kiểm chính sách product/ownership theo store rules.

**Không dùng đơn thuần `webhook.receivedAt` làm thứ tự quyền**; cần signed effective data và current store state.

## 7. Backend ledger: lưu sự kiện, tính quyền từ nhiều nguồn

### 7.1. Vì sao một cờ `isPremium` là quá ít?

Một Boolean không thể cho biết:

- Quyền phát sinh từ **store nào, product nào, transaction nào**?
- Có nhiều nguồn grant hợp lệ đồng thời không?
- Kỳ hiệu lực từ lúc nào tới lúc nào? Kỳ nào bị refund?
- Auto-renew đã tắt nhưng quyền còn đến khi nào?
- Google Play có voided một consumable đã tiêu dùng không?
- Khi user mở app trên thiết bị mới, snapshot đã xác minh gần nhất là version nào?
- Cửa hàng không phản hồi API: trạng thái **không xác minh được** khác **bị thu hồi** thế nào?

Thay vì set/delete Boolean trong webhook, backend duy trì **store evidence + source grants + entitlement projection**.

### 7.2. Schema khái niệm

```text
StoreEvidence {
  evidenceKey              // stable store/environment/app/transaction identity
  store: GOOGLE_PLAY | APP_STORE
  environment: SANDBOX | PRODUCTION
  appIdentifier
  productId
  purchaseTokenRef         // protected/enc reference if needed
  originalTransactionRef   // subscription lineage when applicable
  transactionPeriodRef     // distinct billing period/line item if relevant
  verifiedState
  effectiveFrom / effectiveUntil
  revokedAt / refundAt / voidedAt
  verifiedAt
  providerStateVersionRef  // if store provides trustworthy ordering context
}

EntitlementGrant {
  accountScope
  entitlementId
  sourceEvidenceKey
  grantKind: SUBSCRIPTION_PERIOD | NON_CONSUMABLE | ORGANIZATION | OTHER
  validFrom / validUntil
  status: ACTIVE | GRACE | REVOKED | EXPIRED | ON_HOLD
  lastStoreVerifiedAt
  policyVersion
}

EntitlementProjection {
  accountScope
  entitlementId
  effectiveAccess: ENABLED | DISABLED | LIMITED | NEEDS_VERIFICATION
  projectionVersion
  nextKnownChangeAt
  lastRecomputedAt
}

EntitlementOutboxEvent {
  eventId
  accountScope
  entitlementId
  previousProjectionVersion
  newProjectionVersion
  createdAt
  dispatchStatus
}
```

Đây không phải SQL schema để copy thẳng; trong thực tế cần unique constraints, foreign keys, transaction isolation, privacy retention, encryption và quy tắc xử lý các dòng period. Bảo vệ raw purchase token/JWS bằng khóa, quyền và retention phù hợp; khi log chỉ dùng hashed/opaque references.

### 7.3. Phân biệt evidence bất biến với effective state

Nếu có bản ghi “giao dịch đã mua hợp lệ ngày 01/04”, và store xác minh một refund ngày 15/04:

- **Không xóa bằng chứng mua ban đầu** khiến audit mất lịch sử.
- Ghi thêm **evidence/event** revocation và đánh dấu grant/source period không còn hiệu lực theo policy.
- Tính lại projection v12 → v13 với nguyên nhân đã giảm nhạy cảm.
- Ghi entitlement-change outbox **trong cùng transaction** với projection.

Khi outbox dispatch push thất bại, **backend quyền đã thu hồi đúng**; client vẫn bắt kịp bằng version fetch hoặc login/foreground reconciliation. Nếu commit projection thành công nhưng push chưa gửi, đừng rollback entitlement.

### 7.4. Nguyên tắc nhiều grants

```text
Grant A: premium_monthly via Play, ACTIVE until Apr 15 refund
Grant B: premium_lifetime_unlock via App Store, VALID indefinitely

revoke Grant A:
  Grant A -> REVOKED
  Grant B -> remains VALID
  effective premium_access -> ENABLED
```

Ví dụ giả định chỉ hợp lệ khi sản phẩm/backend policy **cho phép hai nguồn grant cùng cấp một entitlement**; mỗi store/product/vùng có quy tắc riêng. Quan trọng là reducer xét **toàn bộ nguồn còn hợp lệ**, không hardcode refund subscription ⇒ tắt mọi Premium.

### 7.5. Reducer ở mức toán học

Với tập grants \(G\) cùng entitlement và account, thời điểm server đáng tin \(t\), định nghĩa:

\[
\operatorname{Valid}(g,t) =
g.\text{verified}
\land \neg g.\text{revoked}
\land t \geq g.\text{validFrom}
\land (g.\text{validUntil}=\varnothing \lor t<g.\text{validUntil}).
\]

Nếu product policy không có trạng thái đặc biệt, effective access là:

\[
\operatorname{Enabled}(G,t)=
\exists g\in G:\operatorname{Valid}(g,t).
\]

Đây là **mô hình cơ sở**, không thay mapping cụ thể **grace, hold, paused, plan precedence, family sharing, upgrades** hay account-wide restrictions. Khi store API không phản hồi, không đơn giản xem `verified=false` và thu hồi tất cả; phân biệt *previously verified* với *verification temporarily unavailable*.

### 7.6. Thời điểm expiry có thể thực thi trong authorization mà không chờ cron

Nếu grant đã verify có `validUntil=2030-05-01T00:00:00Z` và không có grace/renewal mới, API tại `00:00:01Z` có thể từ chối request Premium bằng **server clock**. Không cần đợi webhook `EXPIRED` mới chạy một lệnh `isPremium=false`. Tuy nhiên bản projection cache có thể cần TTL/nextKnownChangeAt/authorization validation để tránh trả sai; backend nên đảm bảo mỗi quyết định quyền **phản ánh thời điểm hiệu lực**.

Một cache quyền ở API gateway có thể gây chênh lệch nếu TTL quá dài. Với endpoint thay đổi/tiết lộ dữ liệu nhạy cảm, dùng version-aware authorization hoặc kiểm state ở hệ thống có thẩm quyền, xác định rõ giới hạn staleness.

### 7.7. Idempotency key và cạnh tranh từ nhiều nguồn

```text
RTDN event R1 for STORE-TX-221
App Store/Play purchase query sends old transaction candidate
Server reconciliation job queries same store state
Client reconnect posts stale evidence
```

Bốn trigger có thể khiến backend kiểm cùng một transaction. Không tạo bốn revocations, bốn notifications cấp quyền hoặc bốn khoản debit credits. Khóa theo **store + environment + app + verified transaction/period + effect kind**, lưu idempotency của event/effect và serialize mọi lần thay đổi quyền **theo account/entitlement**.

### 7.8. Atomic entitlement change + outbox

Pseudocode nghiệp vụ:

```text
verified = queryAndValidateStore(evidenceReference)
// Network I/O is outside the DB transaction.
if verified is transiently unavailable:
    keep current ledger state; enqueue retry
    return

begin DB transaction:
    owner = getVerifiedOwnerBinding(verified.transactionIdentity)
    if owner unknown or conflicts:
        record HOLD/REVIEW, no unauthorized grant
        commit; return

    lock entitlement projection(owner, entitlementId)
    upsert verified store evidence idempotently
    apply revocation/expiry/renewal to exact source grant(s)
    before = entitlement projection
    after = recompute from all grants + effective dates + policy
    if after != before:
        version = before.version + 1
        write projection(version, after)
        insert EntitlementOutboxEvent(owner, entitlementId, version)
commit

outbox worker:
    publish version-change hint, retry safely if provider fails
```

**Production caveat:** nếu verification response cũ hơn một verification mới đã commit, **không ghi đè** current state bằng response cũ. Dùng store effective period/status, compare-and-set hoặc requery theo policy; có thể cần lock/serialization ở mức original transaction lineage. Không gọi store HTTP bên trong DB transaction dài.

### 7.9. Refund toàn phần, refund một phần và trách nhiệm accounting

Refund money và entitlement là **hai domain có thể liên kết nhưng không đồng nhất**. Có thể:

- Một phần tiền được refund nhưng một phần dịch vụ vẫn được hưởng.
- Full refund khiến source grant bị revoke.
- Consumable đã tiêu dùng trước refund, cần debt/restriction theo chính sách công bằng và store rules.
- Thu hồi vì fraud/chargeback có policy khác hủy tự gia hạn.

**Không suy tự động `refundAmount > 0` ⇒ entitlement DISABLED toàn bộ.** Backend policy phải map theo loại giao dịch, số lượng/period và verified store semantics; việc xử lý tài chính/accounting có luồng audit riêng. Nếu gặp tình huống pháp lý hoặc store policies không rõ, đặt HOLD và cần review thay vì tự xóa dữ liệu user.

## 8. Consumable bị hoàn tiền: đảo fulfillment có kiểm soát

### 8.1. Bài toán 10 credits đã cấp và 7 đã dùng

Giả sử (nhánh `CREDIT` độc lập) account A mua `export_credits_10`, backend verify rồi grant **10 credits**. A sử dụng **7 credits** cho bảy lần export có server receipt. Khi cửa hàng xác nhận giao dịch bị void:

```text
Purchase K-CREDIT-221:
  verified grant: +10 credits (once)
  spent via 7 authorized operations: -7
  visible balance before void: 3

Void evidence:
  source transaction K-CREDIT-221 confirmed voided
```

**Không đơn giản xóa dòng grant +10** trong ledger: balance sẽ thành **−7** và mất dấu vết nguồn. Thiết kế cần immutable debit/reversal/adjustment event với nguyên nhân và giới hạn:

- **Chặn dùng số credits còn lại** của giao dịch voided nếu sản phẩm có thể truy xuất nguồn.
- Nếu chỉ có pooled balance, tính phần cần thu hồi dựa trên policy, có thể đặt **debt/hold** thay vì cho balance âm người dùng không hiểu.
- Không tự rollback bảy export đã hoàn thành trong quá khứ hay xóa file đã tạo.
- Nếu giao dịch đã được điều chỉnh trước đó, **không đảo thêm lần nữa** khi webhook duplicate.
- Giữ audit: ai, transaction nào, credit effect nào và store evidence nào gây điều chỉnh.

### 8.2. Phép tính khi không có credits từ nguồn khác

Nếu product policy là thu hồi tối đa **số credits còn lại** của giao dịch bị void:

\[
\text{Credits chưa dùng} = \max(0,10-7)=3,
\]

và thu hồi tối đa 3 credits còn lại; 7 credits đã sử dụng được ghi nhận để xử lý chính sách sau (không tự xóa các tác vụ hoàn thành). Nếu policy yêu cầu đòi lại đủ 10, hệ thống cần thiết kế debt/hold **riêng và minh bạch**, không âm thầm trừ credits của giao dịch khác khi chưa được phép. Đây là lựa chọn sản phẩm, không phải hành vi mặc định của Play/App Store.

### 8.3. Ledger điều chỉnh idempotent

```text
CreditLedgerEvent:
  sourceTransactionKey = K-CREDIT-221
  effect = GRANT_10, adjustmentKey=K-CREDIT-221:GRANT_10
  effect = SPEND_1, operationId=EX-01 ... EX-07
  effect = VOID_ADJUSTMENT, adjustmentKey=K-CREDIT-221:VOID_V1
```

Tất cả operations cần unique keys; `VOID_V1` chỉ là key giả lập phải gắn với verified store event/period. Nếu cùng void notification giao hai lần, không thêm hai VOID_ADJUSTMENT. Nếu store thay đổi quyết định/partial refund, tính delta adjustment theo evidence mới, không rollback lịch sử không có audit.

### 8.4. Tránh lỗi “hoàn tiền rồi vẫn mua/tiêu hao vô hạn”

Server endpoints tiêu credits phải kiểm **current balance/restriction state** trong transaction trước khi thực hiện operation. Client offline có thể hiển thị balance cũ, nhưng khi upload/export server yêu cầu quyền/credits phải enforce sau khi refund. Nếu ứng dụng cho phép export **hoàn toàn offline**, cần quota local lease hoặc policy hậu đối soát; **không thể đảm bảo chặn offline tức thì** khi store revoke mà thiết bị chưa nhận.

## 9. Từ entitlement backend đến nhiều thiết bị

### 9.1. Đặt backend làm nguồn quyết định cuối

Sau khi projection chuyển từ v12 ACTIVE sang v13 DISABLED ở **10:04 UTC**:

1. **Backend API** ngừng cho account A thực hiện những operation yêu cầu Premium, trừ khi có grant khác hợp lệ.
2. Backend ghi một event `entitlement_version_changed` (account/entitlement/version) trong outbox.
3. Dịch vụ thông báo có thể gửi **FCM data hint** tới Android và **APNs background/visible hint** tới iOS, hoặc sử dụng kênh realtime khi app đang foreground.
4. Mỗi device **không tự gán `premium=false` từ hint**, mà xác minh session và GET snapshot server.
5. Client commit snapshot mới theo **owner + projectionVersion** và cập nhật UI, local capabilities, queues.
6. Nếu hint bị mất, app **foreground/resume/login/network reconnect** vẫn fetch snapshot và phát hiện version mới.

**Một signal gửi tới hai thiết bị không phải hai lệnh thay đổi quyền.** Quyền đã thay đổi tại backend một lần, còn các device chỉ **học trạng thái mới**. Không cần backend chờ device ACK để enforce authorization.

### 9.2. Snapshot API rõ account, version và hạn

```http
GET /v1/me/entitlements?sinceVersion=12 HTTP/1.1
Host: api.example.invalid
Authorization: Bearer REDACTED_TEST_ACCESS_TOKEN
Accept: application/json
```

Ví dụ response sau refund:

```json
{
  "accountScope": "test-A",
  "projectionVersion": 13,
  "serverTimeUtc": "2030-04-15T10:04:20Z",
  "entitlements": [
    {
      "entitlementId": "premium_access",
      "access": "DISABLED",
      "reasonClass": "STORE_STATUS_CHANGED",
      "effectiveAt": "2030-04-15T10:00:00Z",
      "nextCheckAt": "2030-04-16T10:00:00Z"
    }
  ],
  "nextCursor": "entitlements-13"
}
```

**Chỉ là API giả định** trên host `example.invalid`; không dùng làm endpoint sản phẩm thật. Server lấy `accountScope` từ authenticated session, không cho client query tài khoản bất kỳ bằng cách thay chuỗi URL. Client không thể dựa vào `reasonClass` tổng quát để suy store/billing details nhạy cảm; nếu UI cần giải thích hoặc quản lý subscription, dùng flow phù hợp của store.

### 9.3. Vì sao version quan trọng hơn thứ tự callback?

Giả sử các sự kiện tới thiết bị như sau:

```text
backend v12 ACTIVE
backend v13 DISABLED (verified refund)
client receives hint for v13
client starts GET v13
backend later publishes v14 ENABLED (another valid grant)
client GET v14 completes first
old GET v13 completes later
```

Nếu app ghi response theo thứ tự đến, nó sẽ **quay về DISABLED v13** dù backend đã bật lại quyền v14. Repository phải kiểm:

\[
\text{Chỉ áp snapshot nếu }v_{\mathrm{incoming}}\geq v_{\mathrm{committed}}
\]

**v13/v14 là version tuần tự của cùng account/projection domain**, không được đem version global khác tenant so tùy ý. Nếu endpoint có đồng thời nhiều entitlement kinds, thiết kế revision/changelog rõ ràng: một account-wide version hoặc phiên bản per entitlement với semantics nhất quán. Cần validate response owner và authenticity **ngay trước local commit**.

### 9.4. Push hint không chứng minh đã đồng bộ

Khi backend dispatch v13:

| Quan sát | Ý nghĩa | Không chứng minh |
|---|---|---|
| FCM/APNs accepted | Provider nhận gửi | Device đã chạy/đã nhận |
| Android `onMessageReceived` | Callback nhận hint trong một lượt thực thi | Client đã GET v13 |
| iOS background callback | OS cấp cơ hội xử lý trong trường hợp tương ứng | DB đã commit |
| UI foreground fetch | Client bắt đầu đọc snapshot | Request chắc chắn thành công |
| Local DB commit v13 | Device có snapshot đã được xác minh | Server API ở phía khác tự cập nhật nếu không kiểm |
| User mở trang Premium | UI render theo repository state | Tài khoản đã đọc điều khoản hoàn tiền |

FCM/APNs không tạo cam kết delivery đến mọi device, đặc biệt khi offline, force-stop/force-quit hoặc bị OS điều tiết. Không thiết kế quyền server dựa trên device ACK hoặc kỳ vọng silent push sẽ luôn chạy ngay.

### 9.5. Backend có nhiều installation/token

Một account có thể sở hữu nhiều installation đang hoạt động:

```text
AccountScope test-A:
  device-android-A1: FCM token registered + subscription authorized
  device-ios-A2: APNs/FCM token + subscription authorized
  old-device-A0: token invalid or logout
```

Backend nên gửi version hints tới **các installation còn được phép** theo notification preferences, privacy và token registry. Không gửi raw store refund reason, purchase token/JWS hoặc số tiền vào push. Nếu token invalid, chỉ deactivate mapping đó, **không rollback entitlement** hoặc xóa transaction ledger.

### 9.6. Chủ động kiểm trên server-side endpoints

Giả sử `GET /v1/me/entitlements` trả DISABLED v13, nhưng thiết bị A2 vẫn offline và UI local báo ACTIVE v12. Khi A2 gửi upload sau khi có mạng:

```http
POST /v1/reports/CV-221/attachments HTTP/1.1
Host: api.example.invalid
Authorization: Bearer REDACTED_TEST_ACCESS_TOKEN
Content-Type: application/json

{"fileId":"TEST-FILE-221","operationId":"UP-221"}
```

Backend phải kiểm entitlement/quotas tại thời điểm **được phép commit operation**, không tin client flag. Nếu không còn quyền, trả lỗi cấu trúc hợp lý như `ENTITLEMENT_REQUIRED`/403 theo API contract và **không thực hiện Premium-only mutation**. Không chỉ chặn nút trên UI, vì một APK/IPA có thể bị sửa hoặc request HTTP được gọi trực tiếp.

### 9.7. Race: quyền đổi khi upload đang chạy

Một upload lớn bắt đầu lúc 09:59, refund effective 10:00, backend xác minh lúc 10:04. Tại lúc commit final upload lúc 10:05, cần policy:

- Kiểm quyền **khi bắt đầu** và/hoặc **khi commit** theo hợp đồng sản phẩm.
- Nếu quyền bị thu hồi giữa chừng, quyết định **dừng, finish an toàn, hoặc cho hoàn tất thao tác đã được chấp nhận** theo business rules.
- Không để upload nửa chừng làm corrupt file hoặc âm thầm xóa local pending media.
- Idempotency key cho upload để retry sau connectivity/auth mà không tạo double storage charges.
- Telemetry phải ghi outcome, thời điểm kiểm entitlement và policy version.

**Không giả store refund làm HTTP upload đang tiến hành tự hủy ngay trên mọi thiết bị**. Việc chuyển trạng thái server và flow đang chạy cần quy tắc transaction riêng.

## 10. Android: cách client nhận một entitlement version mới

### 10.1. FCM data message chỉ báo cần refresh

Một backend có thể gửi:

```json
{
  "message": {
    "token": "REDACTED_TEST_FCM_TOKEN",
    "data": {
      "kind": "entitlements_changed",
      "versionHint": "13",
      "scopeHint": "test-A"
    },
    "android": {
      "priority": "NORMAL",
      "ttl": "1800s",
      "collapse_key": "entitlement-refresh"
    }
  }
}
```

Đây là **hình dạng FCM HTTP v1 minh họa**; backend phải có project/credentials hợp lệ và dùng token registry đúng account. Với normal-priority data message, Android có thể hoãn xử lý trong Doze/App Standby; TTL 1800s không đảm bảo message tới trong 30 phút. **Không gửi entitlement state/price/refund reason trực tiếp để app áp.** Collapse chỉ tối ưu hints đang chờ, không xóa server event log.

### 10.2. Kotlin: parser giới hạn schema và định danh

```kotlin
data class EntitlementHint(
    val kind: String,
    val versionHint: Long
)

fun parseEntitlementHint(data: Map<String, String>): EntitlementHint? {
    if (data["kind"] != "entitlements_changed") return null
    val value = data["versionHint"]?.toLongOrNull() ?: return null
    if (value < 0) return null
    return EntitlementHint(
        kind = "entitlements_changed",
        versionHint = value
    )
}
```

**Version hint không phải authority**: app chỉ dùng để so local checkpoint và xin fetch. `scopeHint` trong payload nếu có không thể chứng minh owner; backend/HTTP response và session hiện hành vẫn phải xác thực. Backend không nên đưa owner ID rõ hoặc PII không cần thiết trong push.

### 10.3. Kotlin: reducer chống response cũ

```kotlin
data class EntitlementSnapshot(
    val accountScope: String,
    val projectionVersion: Long,
    val premiumEnabled: Boolean,
    val verifiedAtEpochSeconds: Long
)

enum class ApplyResult {
    APPLIED,
    IGNORED_STALE,
    REJECTED_OWNER
}

fun evaluateIncomingEntitlement(
    currentAccount: String,
    currentVersion: Long,
    incoming: EntitlementSnapshot
): ApplyResult {
    if (incoming.accountScope != currentAccount) {
        return ApplyResult.REJECTED_OWNER
    }
    if (incoming.projectionVersion <= currentVersion) {
        return ApplyResult.IGNORED_STALE
    }
    return ApplyResult.APPLIED
}
```

Đây là hàm thuần để test, **không tự commit database**; bản production cần đọc current version và thực hiện compare-and-set trong cùng transaction dưới đúng account/session generation. Nếu app account A logout và B login giữa request, phải check lại account ở thời điểm commit, không chỉ khi bắt đầu request.

### 10.4. Hạ tầng Android phù hợp

Một luồng Android có thể là:

```text
FirebaseMessagingService.onMessageReceived
  -> parse small hint, mark refreshRequested if authenticated
  -> enqueue WorkManager if appropriate; do not long-block callback

WorkManager (network constraint):
  -> authenticated GET /me/entitlements
  -> owner/version validation in transaction
  -> publish repository state to Compose/View UI

Activity onStart / account login / network reconnect:
  -> check lastSuccessfulEntitlementFetch and owner
  -> refresh even if no FCM message was delivered
```

**WorkManager không có hard deadline**, high-priority FCM không tự bảo đảm gọi callback đúng giây và foreground service không phải cách lách quyền/power restrictions. Với client đang mở màn hình thanh toán, có thể dùng foreground repository request thay vì chờ worker. Đừng giữ trạng thái entitlement chỉ trong Activity hoặc singleton bị process kill.

### 10.5. Logout và token rotation

Google Play store account có thể khác app account. Khi A logout, B login trên cùng Android:

- FCM token có thể vẫn là cùng installation; backend rebind/unsubscribe theo auth policy.
- Hint A đến muộn **không** khiến app gọi API với credentials B rồi áp snapshot A.
- Bộ nhớ entitlement cache phải partition theo account.
- `BillingClient.queryPurchasesAsync` có thể trả giao dịch store thuộc tài khoản Play hiện tại, **không tự cấp quyền ứng dụng B**.
- Nếu B chưa có Premium, giao diện B vẫn FREE dù thiết bị từng hiển thị Premium A.

## 11. iOS: entitlement refresh sau App Store state change

### 11.1. App Store server event có thể đến khi app không chạy

Backend nhận App Store Server Notifications V2, verify và tính lại entitlement. iOS client có thể:

- Khi foreground, GET entitlement snapshot sau login/resume.
- Nếu app đang chạy và thấy `Transaction.updates`, queue reconciliation với backend.
- Có thể nhận push hint về version thay đổi nếu entitlement/permission/platform policy cho phép.
- Khi user chọn Restore, `AppStore.sync()` theo flow có ngữ cảnh; **không gọi liên tục để ép cửa hàng cập nhật**.

App Store Server Notification gửi tới **backend**, không có nghĩa iPhone cũng nhận một callback cùng thời điểm. StoreKit 2 verified transaction có giá trị xác minh ở client nhưng vẫn không tự giải quyết account binding hoặc quyền server.

### 11.2. Swift: repository version-check

```swift
import Foundation

struct EntitlementSnapshot: Codable, Sendable {
    let accountScope: String
    let version: Int64
    let premiumEnabled: Bool
    let verifiedAtUtc: Date
}

enum SnapshotDecision: Equatable {
    case apply
    case ignoreOlderOrEqual
    case rejectWrongOwner
}

func decideSnapshot(
    currentAccount: String,
    currentVersion: Int64,
    incoming: EntitlementSnapshot
) -> SnapshotDecision {
    guard incoming.accountScope == currentAccount else {
        return .rejectWrongOwner
    }
    return incoming.version > currentVersion
        ? .apply
        : .ignoreOlderOrEqual
}
```

Một `actor`/repository serializable có thể quyết định và commit snapshot atomically, tránh UI SwiftUI nhận v13 sau v14. Nếu đang có một cache chứa entitlement từ nhiều nguồn, version snapshot **của backend** cần được dùng; không dựa vào thời gian JWS được download hoặc local receipt updatedAt để so trạng thái account-wide.

### 11.3. Trường hợp `Transaction.revocationDate` xuất hiện

Nếu StoreKit 2 xác minh một transaction có `revocationDate != nil`:

- Không coi transaction đó là grant hiện hành từ store.
- Nếu app có backend, gửi signed transaction reference qua kênh bảo vệ khi auth phù hợp hoặc trigger server reconciliation.
- Backend verify revocation/period/owner từ Apple Server API/notifications.
- Client fetch entitlement projection được tính lại từ **tất cả grants**, không set toàn account Premium=false nếu có grant khác.

Vì `Transaction.currentEntitlements` liệt kê các quyền **hiện hành**, những transaction đã revoked có thể không được trả về; không thiết kế refund detection chỉ bằng cách lặp currentEntitlements. Trường hợp cần đầy đủ lịch sử phải dùng signed updates/history/server API theo contract.

### 11.4. Các giới hạn nền của iOS

APNs silent push, Background App Refresh và BGTaskScheduler là best-effort, đặc biệt khi iPhone offline/Low Power Mode/user force-quit. **Không có API nào bảo đảm cập nhật entitlement cache trên iPhone offline đúng 10:04**. Backend vẫn phải enforce các API Premium khi iPhone online. Client hiển thị trạng thái offline cache phù hợp, cập nhật khi có cơ hội.

### 11.5. Một luồng SwiftUI an toàn hơn Global Boolean

```text
EntitlementRepository (per authenticated account)
  -> serverVerifiedSnapshot with version + validity
  -> entitlementState: FREE | ACTIVE | LIMITED | VERIFYING | STALE
  -> UI observes repository state
  -> API calls remain server-authorized
```

Thay vì một `@AppStorage("isPremium")` toàn cục, dùng cache account-scoped có version và effective dates. SwiftUI có thể render state rõ ràng khi app chuyển tài khoản. Nếu backend response có owner khác current session, **không commit** dù `premiumEnabled=true`.

## 12. Offline: quyền server và cache không thể đồng bộ tức thì

### 12.1. Những trạng thái cần phân biệt

| Backend / thiết bị | Người dùng có thể thấy | Quy tắc đúng |
|---|---|---|
| Server v13 DISABLED, Android v13 DISABLED | Premium không còn; lý do phù hợp | Server không cho API Premium |
| Server v13 DISABLED, iPhone offline v12 ACTIVE | UI có thể còn cache theo policy | Không hứa revocation real time offline |
| Server v13 DISABLED, iPhone reconnect | “Đang kiểm tra quyền”, fetch v13 | Commit v13, tắt feature nếu không còn grant khác |
| Server v14 ENABLED do grant mới | Một máy còn v13 DISABLED | App fetch v14; không áp response v13 muộn |
| Backend verification API timeout | Store state chưa xác minh mới | Không tùy tiện tắt mọi grants dựa trên network error |
| User B login, cache A v12 | B không được thấy quyền A | Partition/reset/fence session |

**Không thể thực hiện revocation tức thì ở một máy hoàn toàn offline** mà vẫn cho phép máy tự chạy mọi tính năng không cần server. Đây là **trade-off kiến trúc**, cần mô tả trung thực cho product/security; đừng giải quyết bằng một giả định push chắc chắn được giao.

### 12.2. Offline entitlement lease

Nếu sản phẩm cần dùng được một số tính năng Premium offline, backend có thể cấp một snapshot được xác thực/bảo vệ với:

```text
OfflineEntitlementLease:
  accountScope = test-A
  entitlementId = premium_access
  lastServerConfirmedVersion = 12
  serverTimeAtIssue = 2030-04-15T09:00Z
  maxOfflineAge = 24 hours (EXAMPLE POLICY, not store rule)
  storeVerifiedEffectiveUntil = 2030-05-01T00:00Z
  permittedOfflineOperations = [LOCAL_ADVANCED_EXPORT]
  forbiddenWithoutServer = [CLOUD_UPLOAD, SERVER_EXPORT]
```

Client chỉ cho phép những operation được policy cấp, khi lease còn trong hạn và đúng owner. Cần xử lý chỉnh đồng hồ, thiết bị reboot, anti-tamper nếu use case cần bảo mật; local lease không chống được mọi hành vi root/jailbreak hay offline clock manipulation. Khi app online, bắt buộc đồng bộ entitlement mới, không “reset” lease bằng cách tự tính thêm 24 giờ từ local time.

### 12.3. Thiết kế thời gian cho thuê bao sắp hết hạn

Giả sử:

- Store verified paid period kết thúc lúc `2030-05-01 00:00 UTC`.
- Lease offline maxAge còn 24 giờ kể từ verified snapshot.
- Không có renewal/grace evidence mới.

Thời điểm được phép hoạt động theo offline policy phải không vượt:

\[
t_{\mathrm{allowUntil}}
=\min\bigl(t_{\mathrm{lastVerified}}+T_{\mathrm{offlineLease}},
t_{\mathrm{storeEffectiveUntil}}\bigr).
\]

Đây là công thức thiết kế sản phẩm **khi không có grace extension khác**. Nếu user gian lận đồng hồ, tính toán local phải có biện pháp bảo vệ/fallback; với chức năng rủi ro cao nên yêu cầu online. Không coi một subscription cũ được kéo qua ngày expiry vì thiết bị không có mạng.

### 12.4. Đừng xóa dữ liệu khi mất entitlement

Khi refund hoặc expiry:

- Người dùng vẫn có thể cần xem **các báo cáo đã tạo**, theo chính sách lưu trữ và quyền riêng tư.
- Giữ pending uploads/local edits an toàn, không xóa vĩnh viễn chỉ vì Premium giảm.
- Dừng hoặc giới hạn tính năng cloud premium theo entitlement hiện hành.
- Cho giải thích quyền thay đổi, đường quản lý thuê bao và hỗ trợ/restore phù hợp.
- Nếu có server data retention/quota cần giảm, dùng quy trình thông báo, grace và export theo hợp đồng; **không xóa không báo trước**.
- Tách quyền sử dụng tính năng với quyền sở hữu dữ liệu cá nhân.

### 12.5. Pending background jobs khi quyền bị thu hồi

Một WorkManager/URLSession background upload có thể đã enqueue trước refund. Khi nhận snapshot v13:

1. Cập nhật repository state và invalidate cached authorization.
2. Với job chưa bắt đầu, đánh dấu `WAITING_FOR_ENTITLEMENT` hoặc cancel có journal theo policy.
3. Với job đang chạy, áp policy cancellation/commit an toàn; không giả mọi OS job dừng tức thì.
4. Khi quyền được cấp lại v14, chỉ resume những pending operations còn hợp lệ và idempotent.
5. Không đưa token của account mới vào retry work tạo dưới account cũ.

**Backend vẫn kiểm quyền mỗi operation**, nên một client không kịp hủy job sẽ không được commit Premium-only request trái chính sách.

## 13. Chuyển tài khoản và nhiều thiết bị là bài toán authorization

### 13.1. A logout, B login, hint A tới muộn

```text
10:04 Backend projection for A -> v13 DISABLED
10:05 A logs out on device-android-A1
10:06 B logs in on same installation
10:07 Delayed push hint: A version 13 arrives
```

Kết quả đúng:

- App không load cache A hoặc gọi `GET /me/entitlements` bằng token B rồi áp theo A.
- FCM/APNs token là **định tuyến installation**, không phải quyền account.
- Backend đã rebind/deactivate token subscription A theo auth/notification policy; message đang queue vẫn có thể đến.
- Session generation của B khác A; mọi response của A đến muộn đều bị **fence tại local commit**.
- Nếu B có một Premium grant riêng, không tắt nó chỉ vì event A.

### 13.2. Hai devices đồng bộ quyền không giống nhau về thời điểm

| Device | Điều kiện | Khi nào dự kiến có v13? |
|---|---|---|
| Android A1 | Đang online/foreground | Có thể fetch ngay; kiểm server API sau projection v13 |
| iOS A2 | Offline tới 11:30 | Không thể fetch trước có mạng; reconcile khi reconnect/foreground |
| Device A3 | App chưa mở nhiều tuần | Lấy snapshot khi đăng nhập/mở hoặc OS cấp cơ hội |
| Device B1 | Tài khoản B | Không nhận và không áp entitlement A |

Không định nghĩa UX success là “đã gửi xong một FCM push đến A1 và APNs push đến A2”. Kết quả đúng là **server authorization đúng**, từng device **eventually refresh** khi có auth/network/cơ hội.

### 13.3. Dữ liệu có thể vẫn đọc được nhưng không còn quyền ghi

Khi Premium bị thu hồi:

- Tính năng **server** (cloud export/upload/sync quota) phải bị chặn theo policy.
- Dữ liệu local đã tạo có thể tiếp tục read-only/basic access nếu hợp đồng sản phẩm cho phép.
- Backend không trả 403 cho toàn bộ API một cách tùy tiện nếu những endpoint đọc dữ liệu cơ bản vẫn được phép.
- Với các workspace/team roles, entitlement account không tự thay thế membership/tenant authorization; cần **cả hai** điều kiện phù hợp.

Ví dụ: user A có Premium nhưng không thuộc workspace X ⇒ vẫn không đọc dữ liệu workspace X. User A bị refund Premium nhưng vẫn sở hữu báo cáo cơ bản ⇒ không được xóa/ẩn nhầm toàn bộ nội dung.

## 14. Observability: đo store, server và từng device riêng biệt

### 14.1. Các mốc ghi nhận nên có

```text
Store domain:
  store, environment, app/product
  signed transaction or purchase token opaque ref
  storeEffectiveAt
  storeChangeClass (REFUND / REVOKE / EXPIRE / RENEW ...)

Backend:
  storeEventReceivedAt
  eventSourceVerifiedAt / sourceType
  storeApiVerificationCompletedAt
  ledgerMutationCommittedAt
  projectionVersionBefore / After
  entitlementOutboxCreatedAt
  backendApiAuthorizationDecisionAt

Client installation:
  appBuild / OS / platform
  currentAccountOpaqueRef
  hintReceivedAt (if observed)
  entitlementFetchStartedAt / EndedAt
  localSnapshotVersionBefore / After
  featureGateUpdatedAt
  accountSessionGeneration
```

**Không log raw purchaseToken, signed JWS, Apple ID, Google account, email, tên khách hàng hoặc thông tin tài chính không cần thiết.** Nếu muốn đo trên nhiều thiết bị, cần privacy/consent/retention policy, không kết hợp installation identifiers thành profile vượt mục đích.

### 14.2. Metric có ý nghĩa hơn “số push đã gửi”

| Metric | Định nghĩa | Ranh giới |
|---|---|---|
| Store effective → backend verified | Verification completed – effective timestamp | Có thể có clock/semantics khác giữa store/server |
| Backend commit → authorization enforced | Thời điểm các API Premium thực hiện state mới | Không đồng nghĩa mọi cache client đã đổi |
| Backend projection → device fetched | Local fetch commit – backend commit, nếu có telemetry | Không đồng nghĩa push được giao |
| Offline client stale duration | Khoảng v12 còn được dùng trước khi v13 được confirm | Phải ghi rõ offline policy |
| Webhook verification failure rate | % events valid intake nhưng không xác minh được store | Không tự suy store rollback |
| Reconciliation backlog age | Tuổi các transaction cần query lại | Có thể bị hạn chế quota/API |
| Out-of-order event ignored count | Số event response cũ bị reducer giữ nguyên | Không nhất thiết là lỗi |
| Refund adjustment duplicate prevented | Unique adjustment ID đã được lưu | Không đo được chính xác billing accuracy từ count này |
| Server entitlement mismatch rate | Số account có state backend khác verified current store state | Cần sampling/verification policy rõ |
| Cross-device convergence | % online active installations fetch version mới trong window định nghĩa | Không bao gồm offline devices như thể đã giao |

**Store refund event + verified backend effect + device fetch** là ba lớp metric khác nhau. Không đặt một boolean `refundDelivered=true` rồi dùng cho tất cả.

### 14.3. Tính toán với fixture A

Store refund hiệu lực lúc **10:00:00 UTC**, webhook tới backend **10:03:00**, backend verified/commit **10:04:00**, Android fetch **10:04:20** và iPhone bắt đầu có mạng lúc **11:30:00**:

\[
\Delta_{\mathrm{effective\rightarrow webhook}}=
\boxed{3\ \text{phút}}.
\]

\[
\Delta_{\mathrm{effective\rightarrow backend}}=
\boxed{4\ \text{phút}}.
\]

\[
\Delta_{\mathrm{backend\rightarrow AndroidFetch}}=
\boxed{20\ \text{giây}}.
\]

\[
\Delta_{\mathrm{effective\rightarrow iPhoneNetwork}}=
\boxed{1\ \text{giờ}\ 30\ \text{phút}}.
\]

\[
\Delta_{\mathrm{backend\rightarrow iPhoneNetwork}}=
\boxed{1\ \text{giờ}\ 26\ \text{phút}}.
\]

**Đây là phép toán từ fixture, không phải độ trễ hay SLA của Play/App Store/FCM/APNs.** Mốc **11:30** chỉ là thời điểm iPhone có mạng lại, chưa chứng minh nó đã fetch v13. Nếu test không có actual client commit timestamp thì **không** gán 11:30 làm “đã cập nhật entitlement”. Giữa hai hệ thống cần xét time synchronization và store effective timestamp semantics.

### 14.4. Làm gì khi store notification không đến?

Không được phụ thuộc duy nhất webhook. Có thể triển khai:

1. Theo dõi những subscription có `nextKnownChangeAt` sắp đến.
2. Lên lịch server-side verification gần expiry/renewal windows theo store/API quotas.
3. Trigger verification khi user login/restore/purchase context gửi chứng cứ mới.
4. Dùng Voided Purchases API/App Store Server API history/notification history khi phù hợp cho reconciliation backlog.
5. Theo dõi trạng thái **STORE_VERIFICATION_UNKNOWN** khi API lỗi tạm.
6. Kiểm entitlement ở server theo **known validUntil** ngay cả trước khi webhook về.

Không gọi API store liên tục mỗi 5 giây cho hàng triệu account; cần batching, retry/backoff, quotas, prioritization. Không dùng client polling làm bằng chứng refund đã đến nếu app chưa được mở.

### 14.5. Runbook khi refund mà Premium vẫn hoạt động

Một sự cố production:

```text
Alert: VERIFIED_REFUND_NOT_REFLECTED_IN_ENTITLEMENT
  1. Identify opaque store transaction + affected account.
  2. Verify webhook signature/source, delivery and queue status.
  3. Query store current state via authorized backend API.
  4. Check exact grant/period and owner mapping.
  5. Inspect reducer decisions, projection version and DB commit.
  6. Check server API authorization cache/TTL if v13 already committed.
  7. Inspect device client version only after server enforcement correct.
  8. Replay reconciliation idempotently; record sanitized incident.
```

Nếu backend projection v13 đúng nhưng API vẫn cho phép cloud export, **đó là lỗi server authorization/cache**; đừng đổ lỗi cho thiết bị chưa nhận FCM/APNs. Nếu API đã deny nhưng iPhone offline còn thấy nút Premium, đó là vấn đề UX/offline policy và phải ghi nhận đúng tầng.

### 14.6. Runbook khi quyền bị thu hồi nhầm

Khi account vẫn còn một non-consumable hợp lệ nhưng UI báo Premium mất:

1. Kiểm ledger các source grants khác còn valid.
2. Kiểm reducer có áp refund lên **toàn account** thay vì đúng source.
3. Kiểm notification out-of-order và cached verification response.
4. Recompute projection với store current state và tất cả grants.
5. Tăng projection version nếu effective access thay đổi; không reuse v13 cho một state khác.
6. Phát event version changed, clients foreground fetch.
7. Không tự xóa lịch sử refund/transaction để “sửa nhanh”.

Một sửa lỗi ở backend phải có audit và idempotent reprocessing, không là thao tác SQL thủ công “set isPremium=true” bỏ qua ledger.

## 15. Hàm quyết định entitlement: test không phụ thuộc SDK

### 15.1. Reducer Kotlin cho source grants

```kotlin
enum class Access {
    ENABLED,
    DISABLED
}

data class VerifiedEntitlementGrant(
    val ownerAccount: String,
    val entitlementId: String,
    val verified: Boolean,
    val revoked: Boolean,
    val validFromEpochSeconds: Long,
    val validUntilEpochSeconds: Long?
)

fun effectiveAccessAt(
    authenticatedAccount: String,
    entitlementId: String,
    serverNowEpochSeconds: Long,
    grants: List<VerifiedEntitlementGrant>
): Access {
    val hasValidGrant = grants.any { g ->
        g.ownerAccount == authenticatedAccount &&
            g.entitlementId == entitlementId &&
            g.verified &&
            !g.revoked &&
            serverNowEpochSeconds >= g.validFromEpochSeconds &&
            (g.validUntilEpochSeconds == null ||
             serverNowEpochSeconds < g.validUntilEpochSeconds)
    }
    return if (hasValidGrant) Access.ENABLED else Access.DISABLED
}
```

Hàm này mô tả **business rule cơ sở**, không hỗ trợ grace/hold/upgrade và không tự xác minh `g.verified`. Một bản production phải lấy grants đã store-verified từ backend ledger/DB và mapping theo product policy. Nếu store API đang lỗi tạm, đừng đơn giản sửa mọi `verified=false`; cần trạng thái uncertainty và **last trusted evidence**.

### 15.2. Kotlin JUnit: refund không tắt quyền khác

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class EntitlementRefundPolicyTest {
    private val paidPeriod = VerifiedEntitlementGrant(
        ownerAccount = "test-A",
        entitlementId = "premium_access",
        verified = true,
        revoked = false,
        validFromEpochSeconds = 100,
        validUntilEpochSeconds = 300
    )

    @Test
    fun refundedOnlyGrantDisablesPremium() {
        assertEquals(
            Access.DISABLED,
            effectiveAccessAt(
                "test-A", "premium_access", 200,
                listOf(paidPeriod.copy(revoked = true))
            )
        )
    }

    @Test
    fun anotherValidGrantPreservesPremium() {
        val lifetime = paidPeriod.copy(
            revoked = false,
            validUntilEpochSeconds = null
        )
        assertEquals(
            Access.ENABLED,
            effectiveAccessAt(
                "test-A", "premium_access", 500,
                listOf(paidPeriod.copy(revoked = true), lifetime)
            )
        )
    }

    @Test
    fun autoRenewOffDoesNotExpirePaidPeriod() {
        // Auto-renew preference is separate; paid period stays valid.
        assertEquals(
            Access.ENABLED,
            effectiveAccessAt(
                "test-A", "premium_access", 200, listOf(paidPeriod)
            )
        )
    }

    @Test
    fun expiryBoundaryIsExclusive() {
        assertEquals(
            Access.DISABLED,
            effectiveAccessAt(
                "test-A", "premium_access", 300, listOf(paidPeriod)
            )
        )
    }

    @Test
    fun cannotUseAccountAsEntitlement() {
        assertEquals(
            Access.DISABLED,
            effectiveAccessAt(
                "test-B", "premium_access", 200, listOf(paidPeriod)
            )
        )
    }

    @Test
    fun unverifiedCannotGrant() {
        assertEquals(
            Access.DISABLED,
            effectiveAccessAt(
                "test-A", "premium_access", 200,
                listOf(paidPeriod.copy(verified = false))
            )
        )
    }
}
```

**Unit tests mẫu chưa được chạy**; chúng chỉ chứng minh logic ở tầng thuần. Test cần thêm những policy có grace/billing retry, store effective dates và DB transaction concurrency. Không dùng hàm này trong client để cấp server API access.

### 15.3. Kotlin JUnit: snapshot không quay lùi version

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class EntitlementSnapshotOrderingTest {
    @Test
    fun lateV13CannotOverwriteV14() {
        val incoming = EntitlementSnapshot(
            accountScope = "test-A",
            projectionVersion = 13,
            premiumEnabled = false,
            verifiedAtEpochSeconds = 100
        )
        assertEquals(
            ApplyResult.IGNORED_STALE,
            evaluateIncomingEntitlement("test-A", 14, incoming)
        )
    }

    @Test
    fun accountBRejectsSnapshotA() {
        val incoming = EntitlementSnapshot(
            accountScope = "test-A",
            projectionVersion = 13,
            premiumEnabled = false,
            verifiedAtEpochSeconds = 100
        )
        assertEquals(
            ApplyResult.REJECTED_OWNER,
            evaluateIncomingEntitlement("test-B", 12, incoming)
        )
    }
}
```

### 15.4. Swift policy tương đương

```swift
import Foundation

struct VerifiedGrant {
    let accountScope: String
    let entitlement: String
    let verified: Bool
    let revoked: Bool
    let from: Date
    let until: Date?
}

func premiumEnabled(
    for account: String,
    now: Date,
    grants: [VerifiedGrant]
) -> Bool {
    grants.contains { grant in
        guard grant.accountScope == account,
              grant.entitlement == "premium_access",
              grant.verified,
              !grant.revoked,
              now >= grant.from else {
            return false
        }
        if let expires = grant.until, now >= expires {
            return false
        }
        return true
    }
}
```

```swift
import XCTest

final class PremiumAfterRefundTests: XCTestCase {
    func testRefundedGrantDisablesAccess() {
        let grant = VerifiedGrant(
            accountScope: "test-A",
            entitlement: "premium_access",
            verified: true,
            revoked: true,
            from: Date(timeIntervalSince1970: 100),
            until: Date(timeIntervalSince1970: 300)
        )
        XCTAssertFalse(
            premiumEnabled(
                for: "test-A",
                now: Date(timeIntervalSince1970: 200),
                grants: [grant]
            )
        )
    }

    func testWrongAccountCannotReusePremium() {
        let grant = VerifiedGrant(
            accountScope: "test-A",
            entitlement: "premium_access",
            verified: true,
            revoked: false,
            from: Date(timeIntervalSince1970: 100),
            until: nil
        )
        XCTAssertFalse(
            premiumEnabled(
                for: "test-B",
                now: Date(timeIntervalSince1970: 200),
                grants: [grant]
            )
        )
    }
}
```

Trong production, Swift policy chỉ hoạt động trên **last trusted snapshot** với offline lease. Backend là nơi quyết định quyền server. Trước khi build trên Swift/Xcode version thật, cần phối hợp actor isolation, thread-safe repository và DI; đây không phải mã đã chạy.

## 16. Kiểm thử backend reducer với store notifications trùng

### 16.1. Một source event có thể tới nhiều đường

```text
Server receives:
  RTDN or App Store Server Notification V2 event
  periodic reconciliation query
  client restore query
  manually retried verification after store API timeout
All refer to STORE-TX-221 source period.
```

Một mã giao dịch chỉ có **một bản ghi verified state hiện hành theo semantics**, còn mỗi lần audit state change được lưu với event identity. Không tạo nhiều `REVOKE_PREMIUM` effects chỉ vì request count tăng.

### 16.2. Integration test với DB thực

Fixture:

```text
Initial:
  entitlement v12 = ENABLED
  sourceGrant STORE-TX-221 valid
  refund evidence effective Apr 15 10:00

20 parallel workers:
  each verifies same store refund evidence
  each calls entitlement reducer

Expected:
  exact source revoked once (idempotent effect key)
  entitlement v13 = DISABLED (if no other valid grant)
  unique entitlement-change event for v13
  all workers converge to same projection
  version never jumps to v32 just because 20 callbacks
```

Một DB unique index/transactional lock/retry phải thật sự bảo vệ race; **unit fake in-memory map chạy tuần tự không chứng minh được concurrency safety**. Nếu business policy phát ra nhiều events vì metadata changes không ảnh hưởng effective access, cần phân biệt projection metadata version và entitlement-access-changed event.

### 16.3. Tests không được bỏ qua

| Race | Bất biến |
|---|---|
| RENEW state mới verified trước EXPIRED cũ | Không quay quyền về EXPIRED dựa delivery order |
| Refund chỉ một source, còn source B hợp lệ | Effective Premium vẫn ENABLED |
| Store API tạm 503, backend đang có verified grant | Không coi network error là refund |
| 20 refund webhooks trùng | Một source-effect adjustment, không nhân event |
| v14 client response về trước v13 | Client không hạ version khi v13 tới muộn |
| A logout/B login giữa API fetch | Response A không commit vào cache B |
| Device offline nhiều giờ | Server API vẫn enforce v13, client fetch khi có mạng |
| Pending upload A đang chạy lúc revoke | Chặn/finalize theo policy, không mất local draft |

## 17. Ma trận kiểm thử refund, revoke, expire và đa thiết bị

**Đây là test plan `REF-01..REF-80` chưa được thực thi**, không phải bản kết quả kiểm thử thiết bị thật. Khi chạy, dùng **PASS** nếu có actual/evidence phù hợp; **FAIL** nếu vi phạm expected; **BLOCKED** nếu thiếu sandbox account/API/device; **N/A** nếu tính năng/platform không hỗ trợ và có lý do. Tách unit/integration/store sandbox/device/production observation.

### 17.1. Store notification và backend verification

| Mã | Tình huống kiểm thử | Kết quả mong đợi | Tầng |
|---|---|---|---|
| **REF-01** | Google Play RTDN về subscription change | Validate transport/source, enqueue store verification | Webhook |
| **REF-02** | RTDN có payload malformed | Reject/quarantine không sửa entitlement | Security |
| **REF-03** | RTDN giả có purchase token không thuộc app | Verify app/package/product trước mọi grant/revoke | Store verify |
| **REF-04** | RTDN event trùng nhiều lần | Dedupe/one verified state effect | Idempotency |
| **REF-05** | RTDN đến sau khi backend đã reconcile trạng thái mới hơn | Không downgrade entitlement theo arrival time | Ordering |
| **REF-06** | Google Play subscription state có renewal line item mới | Cập nhật đúng kỳ/expiry sau verification | Subscription |
| **REF-07** | Google Play auto-renew bị tắt giữa kỳ | Quyền đã trả còn tới expiry nếu không có revoke khác | Business |
| **REF-08** | Grace period được store xác nhận | Áp đúng grace policy, không hardcode active/expired | Subscription |
| **REF-09** | Account hold sau retry payment | Entitlement đúng store/product policy | Subscription |
| **REF-10** | Store API Google trả timeout/503 | Retry có giới hạn, không mặc định revoke | Resilience |
| **REF-11** | Voided Purchases API báo void consumable | Ledger adjustment một lần theo policy | Accounting |
| **REF-12** | Voided purchase thuộc app/product khác | Không đụng grants hiện tại | Authorization |
| **REF-13** | RTDN không đến, known expiry đã qua | Backend authorization thực thi expiry/verified period | Backend |
| **REF-14** | Refund effective trước validUntil cũ | Quyền source tương ứng dừng từ thời điểm hợp lệ | Effective time |
| **REF-15** | Package/app ID không khớp server config | Không sửa entitlement | Verification |
| **REF-16** | Subscription linked token thay đổi khi upgrade | Giữ lineage và mapping owner, không mất quyền hợp lệ | Subscription |

### 17.2. App Store Server Notifications V2 và StoreKit

| Mã | Tình huống kiểm thử | Kết quả mong đợi | Tầng |
|---|---|---|---|
| **REF-17** | App Store Notifications V2 `signedPayload` hợp lệ | Verify JWS/trust chain/bundle/environment rồi enqueue | Apple webhook |
| **REF-18** | HTTP POST giả REFUND không có chữ ký | Reject, không thu hồi quyền | Security |
| **REF-19** | Notification UUID lặp | Không double adjust/revoke | Idempotency |
| **REF-20** | REFUND liên quan transaction có revocationDate | Xác minh effective state và đúng source | Apple store |
| **REF-21** | EXPIRED notification tới sau DID_RENEW mới | Không thu hồi kỳ mới vì event cũ | Ordering |
| **REF-22** | DID_CHANGE_RENEWAL_STATUS tắt auto-renew | Không ngắt quyền trước expiry đã trả | Preference |
| **REF-23** | DID_FAIL_TO_RENEW có grace policy | Không hardcode expired cho mọi case | Subscription |
| **REF-24** | App Store Server API tạm unavailable | Last trusted state + retry, không tự refund | Reliability |
| **REF-25** | Original transaction ID có nhiều renewal transactions | Tính đúng từng period và lineage | Subscription |
| **REF-26** | Upgrade/downgrade trong subscription group | Policy chọn quyền đang hiệu lực từ store | Product |
| **REF-27** | Refund chỉ một kỳ, kỳ khác vẫn hợp lệ | Không xóa toàn bộ transaction history/grants | Ledger |
| **REF-28** | StoreKit `Transaction.updates` nhận state mới | Trigger backend reconciliation, không tự set global Boolean | iOS |
| **REF-29** | StoreKit `currentEntitlements` rỗng khi offline | Không xem đây là bằng chứng toàn account đã mất mọi grant | iOS |
| **REF-30** | iOS `revocationDate` được verify | Không coi transaction revoked là current grant | StoreKit |
| **REF-31** | AppStore.sync chỉ khi user restore | Không prompt store account liên tục ở mỗi launch | iOS UX |
| **REF-32** | Sandbox transaction gửi nhầm vào production env | Reject/cách ly, không cấp/revoke production bừa | Environment |

### 17.3. Server ledger, entitlement reducer và API enforcement

| Mã | Tình huống kiểm thử | Kết quả mong đợi | Tầng |
|---|---|---|---|
| **REF-33** | Refund đã verify duy nhất source Premium | Projection v12 ACTIVE → v13 DISABLED | Backend |
| **REF-34** | Refund source A nhưng grant B lifetime còn hợp lệ | Premium vẫn ENABLED | Multi-grant |
| **REF-35** | Một account có 2 store sources hợp lệ | Reduce theo đúng product policy/store rules | Authorization |
| **REF-36** | 20 refund webhooks xử lý đồng thời | Một adjustment/effect và version change có ý nghĩa | DB concurrency |
| **REF-37** | Store state mới verified trước response query cũ | Không overwrite state mới bằng response cũ | Race |
| **REF-38** | Backend chết sau verify trước DB commit | Retry evidence; projection trước đó nhất quán | Crash |
| **REF-39** | DB commit ledger nhưng trước outbox dispatch | Entitlement mới bền và outbox còn cho retry | Transactional outbox |
| **REF-40** | Push dispatch thất bại sau backend commit | API vẫn enforce quyền mới, không rollback | Reliability |
| **REF-41** | Known subscription expiry qua nửa đêm UTC | Server kiểm t<validUntil, đúng boundary | Time |
| **REF-42** | Subscription có grace/hold active | Tính policy không phụ thuộc Boolean cứng | Reducer |
| **REF-43** | Partial refund theo product policy | Chỉ điều chỉnh grants/amount phù hợp evidence | Accounting |
| **REF-44** | Unknown owner mapping cho store event | HOLD/review, không gắn quyền tài khoản bất kỳ | Ownership |
| **REF-45** | Store event belongs account A, request claims B | Backend reject cross-account mutation | Security |
| **REF-46** | Play/Apple verification API lỗi credential | Có config alert, không retry nóng/grant giả | Operations |
| **REF-47** | v13 DISABLED đã commit, API Premium upload mới | Server denies mutation theo policy | API auth |
| **REF-48** | v13 revoked source nhưng service cache giữ v12 lâu | Tests phát hiện staleness/correct invalidation | Backend cache |

### 17.4. Consumables, usage ledger và không xóa dữ liệu

| Mã | Tình huống kiểm thử | Kết quả mong đợi | Tầng |
|---|---|---|---|
| **REF-49** | 10 credits grant, 7 spent trước void | Ledger bảo toàn grant/spend/adjustment lịch sử | Accounting |
| **REF-50** | Void refund và policy thu hồi credits chưa dùng | Thu hồi tối đa 3 remaining, không xóa 7 exports | Business |
| **REF-51** | Cùng void event tới 4 lần | Một VOID_ADJUSTMENT effect | Idempotency |
| **REF-52** | Refund có credits từ giao dịch khác | Không tự trừ credits hợp lệ không thuộc giao dịch void | Source isolation |
| **REF-53** | User mất Premium khi còn pending local notes | Không xóa drafts chưa sync | Data safety |
| **REF-54** | User có attachment server đã tạo trước refund | Retention/export/access theo policy, không delete mù | Data retention |
| **REF-55** | Upload Premium bắt đầu trước revoke, commit sau | Quyết định theo start/commit policy, idempotent result | Operation race |
| **REF-56** | Client API call tự gắn `isPremium=true` | Backend bỏ qua cờ, kiểm authoritative entitlement | Server security |

### 17.5. Android/iOS và đa thiết bị

| Mã | Tình huống kiểm thử | Kết quả mong đợi | Tầng |
|---|---|---|---|
| **REF-57** | Android A1 nhận FCM hint v13 | Fetch authenticated snapshot, không apply payload trực tiếp | Android |
| **REF-58** | Android Doze khiến FCM không tới | Foreground refresh vẫn phát hiện v13 | Android power |
| **REF-59** | Android WorkManager chưa được cấp lượt | Server vẫn deny Premium; local không báo đã sync | Android scheduler |
| **REF-60** | iOS A2 offline tới 11:30 | Không hứa callback/đã v13 lúc offline | iOS offline |
| **REF-61** | iOS A2 reconnect và GET v13 | Local projection cập nhật, gated UI theo v13 | iOS |
| **REF-62** | iOS app user force-quit trước store/server event | Foreground refresh khi mở, không phụ thuộc silent push | iOS lifecycle |
| **REF-63** | StoreKit `Transaction.updates` đến trong app foreground | Không dùng transaction callback làm backend authority | iOS |
| **REF-64** | Android BillingClient query purchase cũ | Không tự grant nếu store refund/owner mismatch | Android Billing |
| **REF-65** | Client v14 ENABLED commit trước response v13 | Ignore v13, version không giảm | Local concurrency |
| **REF-66** | Device A1 có mạng, A2 offline | A1 có thể v13 trước; API server luôn đúng; A2 catch up | Multi-device |
| **REF-67** | A logout/B login và hint A tới muộn | B không nhận dữ liệu/quyền A | Account fencing |
| **REF-68** | Network request A về sau khi B login | Local owner/session-generation check chặn commit | Security |
| **REF-69** | Old device token invalid | Token mapping cleanup, không xóa source ledger | Device registry |
| **REF-70** | User cài app thiết bị mới và login A | Entitlement current snapshot fetch, không cần old push | Restore |
| **REF-71** | Offline lease hết hạn dù client clock bị chỉnh | Policy clock integrity/online fallback phù hợp | Security |
| **REF-72** | iPhone offline hiển thị v12 nhưng API server v13 | Test ghi rõ client stale vs server enforced | Evidence |

### 17.6. UX, vận hành và phát hành

| Mã | Tình huống kiểm thử | Kết quả mong đợi | Tầng |
|---|---|---|---|
| **REF-73** | Store webhook accepted nhưng verification chưa xong | Không báo entitlement đã revoked | Observability |
| **REF-74** | Provider accepted push nhưng device callback không thấy | Metric NOT_OBSERVED, không bịa local commit | Telemetry |
| **REF-75** | Store API timeout, user vẫn có grant đã verify | UI VERIFYING/STALE theo policy, không báo refund giả | UX |
| **REF-76** | User đọc thông báo mất Premium | Text trung tính, đường quản lý/khôi phục, không tiết lộ reason riêng tư | UX privacy |
| **REF-77** | TalkBack/VoiceOver/font lớn | Trạng thái quyền, lý do hạn chế và nút hỗ trợ truy cập được | Accessibility |
| **REF-78** | SDK Play/StoreKit hoặc server notification schema đổi | Regression versioning và unknown-event safe default | Release |
| **REF-79** | Fake provider/unit test PASS nhưng chưa test sandbox thật | Ghi device/server integration BLOCKED đúng tầng | QA evidence |
| **REF-80** | Refund fixture store 10:00, backend v13 10:04, Android fetch 10:04:20, iPhone reconnect 11:30 | Server quyền đúng và client eventually converges khi online | E2E |

### 17.7. Cách ghi nhận kết quả theo tầng

Một ca như `REF-57` có thể **unit PASS** cho parser và **device BLOCKED** nếu không có FCM token/test device thật; **không ghép thành “Android push production PASS”**. Một ca `REF-47` có thể integration PASS khi API dùng test DB entitlement v13 để deny request, dù device A2 chưa online. Test report nên có:

```text
Case ID: REF-__
Environment: UNIT | INTEGRATION | PLAY_SANDBOX | APPLE_SANDBOX | DEVICE
Product / store / build: [actual]
Account scope: [opaque test owner]
Transaction ref: [hashed/opaque]
Store effective time/state: [verified fixture]
Backend ledger/projection version: [before -> after]
Server authorization result: [observed]
Client installation / OS / account: [observed]
Client snapshot version: [before -> after or NOT_OBSERVED]
Result: PASS | FAIL | BLOCKED | N/A
Evidence: [sanitized logs, DB queries, API traces, UI captures]
Limitations: [environment/clock/policy constraints]
```

Không đưa raw purchase tokens, JWS, private store credentials hay PII vào tài liệu test và bug tracker. Đối với event không quan sát được trên device, ghi `NOT_OBSERVED`, không tự suy từ backend webhook.

## 18. Bài thực hành tổng hợp: refund và hội tụ quyền trên hai máy

### 18.1. Đề bài nhánh REFUND

Cho account `test-A` mua gói `premium_monthly` với source transaction `STORE-TX-221` ở một store test. **Chọn đúng một store** cho từng lượt lab: Google Play **hoặc** App Store. Ban đầu:

```text
backend entitlement v12:
    account=test-A
    entitlement=premium_access
    access=ENABLED
    source=STORE-TX-221
    paid period=[2030-04-01T00:00Z, 2030-05-01T00:00Z)

installation device-android-A1: cached v12, online
installation device-ios-A2: cached v12, offline until 11:30Z
```

Store xác minh hoàn tiền/thu hồi effective **10:00Z ngày 15/04/2030**. Webhook đến backend lúc **10:03Z**, verification/store API confirm + ledger/projection commit **10:04Z** thành **v13 DISABLED** (giả định không còn grant hợp lệ khác). Android fetch v13 lúc **10:04:20Z**, iPhone có mạng lại **11:30Z**.

Hãy thiết kế:

1. Webhook intake và kiểm signature/auth source.
2. Verification query theo từng store, không tin một event đơn lẻ.
3. Source-grant update + entitlement reducer + transactional outbox.
4. Server API enforcement và quyền của endpoint upload Premium.
5. Version-change hint gửi tới mỗi installation.
6. Android foreground/WorkManager/FCM path.
7. iOS foreground/StoreKit/backend fetch path.
8. Offline lease/time-bound feature gating.
9. Cross-account A/B fencing và phòng response v13 ghi đè v14.
10. Bằng chứng test cho server và từng device.

**Không cần thiết bị online để backend thu hồi quyền server.** Khi iPhone offline, các tác vụ chỉ thực hiện local cần chính sách phù hợp; những API server sẽ kiểm lại khi request tới.

### 18.2. Tự đối chiếu luồng đúng

```text
10:00  Store refund effective for STORE-TX-221
10:03  Backend receives event hint, validates source
10:04  Backend rechecks store current transaction state
10:04  Transaction ledger marks exact source revoked
10:04  Recompute grants: no alternate valid source -> DISABLED v13
10:04  Server premium endpoints use v13/validity decision
10:04  Outbox holds entitlement_changed(test-A, version=13)
10:04:20 Android authenticates and fetches v13
11:30  iPhone network returns; v12 may remain until fetch is successful
11:30+ iPhone fetches/commits v13 when permitted; UI adjusts
```

Không đặt `device-ios-A2 localVersion=13` ngay lúc 11:30 nếu chưa có **actual authenticated fetch/DB commit**. 11:30 chỉ là network recovery fixture. Nếu iPhone không foreground/OS chưa cấp lượt, thời điểm local update có thể muộn hơn. Nếu store notification không tới, server reconciliation job/expiry/Voided Purchases API/Apple Server API vẫn phải có đường phát hiện theo policy.

### 18.3. Phép tính kiểm tra

Từ fixture:

\[
10{:}03-10{:}00 = \boxed{3\text{ phút}}.
\]

\[
10{:}04-10{:}00 = \boxed{4\text{ phút}}.
\]

\[
10{:}04{:}20-10{:}04{:}00 = \boxed{20\text{ giây}}.
\]

\[
11{:}30-10{:}00 = \boxed{1\text{ giờ }30\text{ phút}}.
\]

\[
11{:}30-10{:}04 = \boxed{1\text{ giờ }26\text{ phút}}.
\]

**Đây là số học giả định, không phải SLA của store hoặc OS.** Nếu Android không fetch lúc 10:04:20 trong một lượt thực tế, không dùng mốc fixture làm kết quả đo. Độ trễ của iPhone khi offline **không chứng minh FCM/APNs lỗi**; store webhook có thể đã thành công còn iPhone không có mạng.

### 18.4. Nhánh EXP — hết hạn mà không có kỳ mới

Trong lượt **độc lập** (không có refund 15/04):

```text
Subscription period: [Apr 1, May 1) UTC
auto-renew: OFF or failed without valid extension
backend lastVerifiedExpiry: May 1 00:00Z
current server request: May 1 00:00:01Z
```

Kết quả: **đúng boundary**, kỳ cũ không còn quyền. Không cần đợi một webhook EXPIRED tới mới biết thời gian hết hạn; API kiểm server clock/verified validity window và grace policy. Nếu user đã renew và backend có kỳ mới hợp lệ, đừng tắt quyền vì webhook kỳ cũ đến muộn.

### 18.5. Nhánh CANCEL — tắt auto-renew không làm mất kỳ đã trả

Trong lượt riêng:

```text
Apr 20  User disables auto-renew
Apr 25  User opens app and uses a paid feature
May 1   Previously verified current paid period ends
```

Nếu store xác nhận paid period vẫn hiệu lực tới 01/05, **Apr 25 vẫn ACTIVE**. Đừng hiện “Đã hết Premium” ngay 20/04 chỉ vì `autoRenew=false`. App có thể hiển thị “Gói sẽ hết hạn vào …” theo backend snapshot; sau expiry mới hạn chế nếu không có extension/grant khác.

### 18.6. Nhánh RENEW — event cũ đến sau kỳ mới

```text
Apr 30 Store verifies new period through Jun 1
May 1  Backend projection reflects new valid period
May 1  A delayed notification EXPIRED for old Apr period arrives
```

Backend phải query/verify current state và xử lý transaction period; không set toàn account DISABLED theo event đến sau. Nếu refund của **kỳ mới** đến sau đó với effective evidence hợp lệ, kết quả sẽ khác; không đóng đinh mọi event EXPIRED là stale khi không có dữ liệu.

### 18.7. Nhánh MULTI-GRANT — refund một nguồn không tắt nguồn khác

Cho:

```text
Grant 1: premium_monthly, refunded Apr 15 -> REVOKED
Grant 2: premium_lifetime_unlock, valid -> ACTIVE
Policy: either grant confers premium_access
```

Reducer tính:

\[
\operatorname{Enabled} = 
\operatorname{Valid}(\text{Grant 1}) \lor
\operatorname{Valid}(\text{Grant 2}) = \boxed{\text{true}}.
\]

Ledger cần ghi Grant 1 revoked, nhưng projection **không chuyển DISABLED** nếu Grant 2 còn hợp lệ. Có thể tăng metadata/audit version tùy contract, nhưng không phát false “Premium revoked” đến các devices.

### 18.8. Nhánh CREDIT — refund 10 credits sau khi đã dùng 7

Một lượt riêng không liên quan subscription:

```text
One-time consumable grant: +10 credits
Usage operations: 7 x -1 credit
Remaining balance from this purchase before void: 3
Store void/refund is verified
```

Nếu business policy là khóa **phần chưa dùng** của nguồn bị void, điều chỉnh **3 credits còn lại** đúng một lần, không xóa lịch sử 7 exports. Nếu policy muốn recovery của 10 credits đã cấp, cần quy trình debt/hold và điều khoản minh bạch; không mặc định Play/App Store tự quyết định cách trừ local balance.

### 18.9. Nhánh OWNER — A logout, B login

Giả sử iPhone A2 offline, A logout và B login sau khi mạng trở lại. Một refresh hint của A tới muộn:

- Backend `GET /me/entitlements` dùng auth của B, không trả entitlement A.
- Client cache account-scoped, chỉ commit snapshot có owner B.
- Nếu signed transaction của App Store/Play vẫn có trên thiết bị, backend không tự linked sang B.
- Mọi pending uploads/worker từ A phải giữ owner fencing và không dùng token B.
- B không bị DISABLED vì event refund của A nếu B có grant riêng; B cũng không được Premium từ A.

### 18.10. Mẫu biên bản thực hành

```text
Test run: REFUND-221-A1 / REFUND-221-A2
Store: GOOGLE_PLAY or APP_STORE
Environment: SANDBOX (not production)
Product / transaction ref: premium_monthly / HASHED-STORE-TX-221
App account: test-A
Backend projection initial: v12 ENABLED

Store refund effectiveAt: [fixture/verified source]
Store event source/auth verified?: [YES/NO]
Store API state verified?: [YES/NO, sanitized]
Backend ledger source revoked?: [YES/NO]
Projection after: [version / effective access]
Server Premium API authorization: [actual request outcome]
Outbox dispatched?: [YES/NO]

Android:
  OS/app version / network: [...]
  push callback observed: [...] / NOT_OBSERVED
  entitlement GET/DB version: [...]
  UI state: [...]

iOS:
  OS/app version / offline window: [...]
  push/StoreKit callback observed: [...] / NOT_OBSERVED
  entitlement GET/DB version: [...]
  UI state: [...]

Expected:
  backend denies unauthorized Premium operations after v13
  no wrong-owner grants, no lost personal drafts
  version never decreases; devices catch up after auth/network
  no trust in push provider acceptance as device sync receipt

Result per layer: PASS / FAIL / BLOCKED / N/A
Evidence: sanitized store/API events, DB audit, UI screenshots
```

### 18.11. Tiêu chí nghiệm thu

| Điều kiện | Đạt khi |
|---|---|
| Store evidence | Refund/revoke/expire được verify đúng nguồn/transaction/environment |
| Entitlement reducer | Chỉ source bị ảnh hưởng được sửa; grants độc lập còn nguyên |
| Backend security | API Premium enforce current valid rights, không tin client |
| Outbox | Version-change event bền, retry được khi push provider lỗi |
| Device consistency | Version v13 (hoặc mới hơn) được fetch khi device online/auth |
| Offline truth | Không tuyên bố iPhone offline đã revoke tức thì |
| Account isolation | A event không ảnh hưởng B |
| Consumable | Void adjustment một lần, không xóa usage history |
| Lifecycle | Client startup/foreground có reconciliation không cần push |
| QA | Các ca liên quan có evidence đúng tầng và giới hạn rõ |

## 19. Checklist trước khi phát hành

### 19.1. Google Play và RTDN

- [ ] Backend đã cấu hình Play Developer API permissions/credentials đúng package và môi trường.
- [ ] RTDN được nhận qua pipeline có xác thực transport và durable queue, không tin payload của request tự xưng Google.
- [ ] Subscription/product state được query **current** theo API phù hợp, không suy từ RTDN event type một mình.
- [ ] Purchase token/lineage/plan/product được map đúng account, không tự lấy store account làm app account.
- [ ] Auto-renew off, grace, billing retry/hold, expired, refunded, revoked, paused/upgrade có test và policy rõ.
- [ ] Refund/voided purchase được đối chiếu qua Voided Purchases API khi thích hợp với product scope.
- [ ] Backend có đường reconciliation khi RTDN trễ/mất hoặc API tạm unavailable.
- [ ] Thời điểm expiry đã verify có thể được enforce theo server clock, không phụ thuộc cron/webhook delivery.
- [ ] Consumable void không tạo double-debit hoặc mất usage history.
- [ ] Google API rate limits/errors được phân loại, retry có backoff không nóng.

### 19.2. App Store và StoreKit 2

- [ ] App Store Server Notifications V2 signedPayload được **verify chữ ký/trust chain**, bundle và environment.
- [ ] Transaction/original transaction/period lineage được lưu đầy đủ theo store semantics.
- [ ] REFUND/REVOKE/EXPIRED/DID_RENEW/DID_FAIL_TO_RENEW và unknown event types có mapping an toàn.
- [ ] App Store Server API được dùng khi cần xác minh current subscription status/history.
- [ ] Backend không thu hồi toàn account chỉ dựa một notification EXPIRED tới muộn.
- [ ] StoreKit 2 `Transaction.updates`/`currentEntitlements` đóng vai trò evidence/client sync, không phải backend authorization.
- [ ] `revocationDate` và `expirationDate` được hiểu đúng loại transaction, không coi currentEntitlements là toàn bộ refund history.
- [ ] `AppStore.sync()` chỉ được gọi theo user restore action/contract thích hợp, không spam để “lấy quyền mới”.
- [ ] iPhone thật/Sandbox/TestFlight với store app id và environment phù hợp được dùng khi kiểm end-to-end.
- [ ] Apple server credentials/JWS không được nhúng vào app, logs/analytics không ghi signed payload nhạy cảm.

### 19.3. Backend ledger và source entitlement

- [ ] Ledger lưu verified store evidence/events theo khóa unique của store + transaction/period + environment.
- [ ] Refund/revoke chỉ ảnh hưởng đúng source grant; projection recompute **tất cả grants**.
- [ ] Auto-renew off không tự chấm dứt một kỳ đã trả.
- [ ] Partial refund có product policy, không tự đồng nhất với full revocation.
- [ ] Grace/account hold được map theo provider/product rules.
- [ ] Out-of-order response/store notification không overwrite verified newer state.
- [ ] DB transaction/locks/CAS chống 20 duplicate webhooks tạo nhiều adjustments.
- [ ] Transactional outbox được ghi cùng entitlement projection khi state thay đổi.
- [ ] Server API premium actions kiểm authorization đúng thời điểm, không tin client cache.
- [ ] Cache ở API gateway/service có TTL/version invalidation không vượt policy.
- [ ] Mỗi change có audit: source evidence, owner, effectiveAt, verifiedAt, projectionVersion.
- [ ] Store API outage được phân biệt với refund/revocation verified.
- [ ] Support/admin corrections có audit và workflow, không chỉ SQL toggle một Boolean.
- [ ] Account-tenant ownership được kiểm trước grant và trước mỗi privileged operation.

### 19.4. Android/iOS clients và offline

- [ ] Entitlement cache được phân vùng theo account, session generation và projection version.
- [ ] App xử lý v13 tới sau v14 mà không ghi đè trạng thái mới hơn.
- [ ] Logout A/login B chặn callback, token và response A ghi vào UI/DB B.
- [ ] Mọi device foreground/login/reconnect đều có đường fetch entitlement không cần push.
- [ ] Push version hint không chứa refund reason riêng tư, raw purchase token hoặc PII.
- [ ] WorkManager/BGTask/silent push được xem là **cơ hội**, không có SLA cập nhật máy offline.
- [ ] Offline entitlement lease có expiry/maxAge/owner/allowed features và clock policy rõ.
- [ ] Server-only features không thể được sử dụng bằng client flag cũ.
- [ ] Pending uploads/local drafts không bị xóa khi Premium revoked.
- [ ] User có thể đọc lại dữ liệu cơ bản hoặc xuất dữ liệu theo retention/contract.
- [ ] UI phân biệt `ACTIVE`, `EXPIRED`, `VERIFYING`, `REVOKED`, `STALE_OFFLINE`.
- [ ] Trạng thái/nút hỗ trợ có thể dùng với TalkBack/VoiceOver, Dynamic Type và màn hình nhỏ.
- [ ] Push delivery telemetry không được coi là dữ liệu local đã commit.

### 19.5. QA và vận hành

- [ ] Đã có integration tests với verified refund và nhiều nguồn grant.
- [ ] Đã có concurrency test double revoke/double credit debit.
- [ ] Đã có test Store Notification/RTDN bị drop/trễ/duplicate/out-of-order.
- [ ] Đã có device test Android/iOS trên sandbox tương ứng khi có credentials.
- [ ] Đã có test device offline và reconnect nhưng không giả update trước khi fetch.
- [ ] Đã có test account A→B khi network/push response đang bay.
- [ ] Đã có evidence riêng cho backend authorization vs UI/cache convergence.
- [ ] Logs không chứa PII, signed JWS, raw purchase tokens hoặc service keys.
- [ ] Dashboard có refund verification backlog, projection mismatch và premium API denial anomalies.
- [ ] Các ca `REF-01..REF-80` có PASS/FAIL/BLOCKED/N/A dựa trên bằng chứng đúng tầng.

## 20. Những lỗi hiểu sai thường gặp

| Nhận định | Vì sao sai | Thiết kế đúng |
|---|---|---|
| “Store báo REFUND nên set `isPremium=false` trên mọi máy” | Có thể còn grant khác, máy offline, push trễ | Server verify source rồi recompute grants/version |
| “Tắt auto-renew đồng nghĩa hết hạn ngay” | Kỳ đã thanh toán có thể còn quyền | Giữ tới expiry nếu store không revoke |
| “EXPIRED webhook tới sau là trạng thái mới nhất” | Delivery không bảo đảm thứ tự | Query current store, effective period |
| “Play RTDN là API xác minh” | Nó chủ yếu báo có state change | Developer API verify, ledger reducer |
| “App Store Notification V2 chỉ cần parse JSON” | JWS cần signature/trust validation | Verify đầy đủ rồi query nếu cần |
| “Một refund phải xóa tất cả purchases cũ” | Audit/consumable/other grants sẽ sai | Immutable evidence + source effects |
| “Voided consumable: trừ 10 credits ở mỗi webhook” | Có duplicate, credits đã sử dụng | Unique adjustment key + usage policy |
| “Server chờ mọi device nhận push mới dừng Premium” | Offline device có thể không bao giờ ACK | Server auth enforce ngay theo state |
| “FCM/APNs accepted là device đã cập nhật” | Provider accepted chưa chứng minh callback/fetch | Device snapshot receipt/version riêng |
| “iOS đang offline phải mất Premium đúng 10:04” | Không có mạng/OS callback | Offline lease rõ, server-side auth |
| “Android WorkManager chạy đúng ngay sau RTDN” | Scheduler/OS quyết định | Foreground catch-up + no hard SLA |
| “Cache entitlement version v13 có thể ghi sau v14” | Downgrade UI/feature gates | Monotonic version transaction |
| “Cùng Play/App Store account = cùng app owner” | Store account khác app account | Backend owner binding và authorization |
| “A logout thì hint A đã queue biến mất” | Transport delivery có thể trễ | Token rebind + session fencing |
| “Refund Premium phải xóa hết báo cáo của user” | Quyền tính năng khác quyền dữ liệu | Safe retention/feature gating |
| “API 403 là đủ để kết luận store refund thành công” | Có thể role/tenant/other auth reasons | Phân loại denial source và verification |
| “Store API timeout đồng nghĩa hết quyền” | Không có bằng chứng mới | Retry + last trusted state policy |
| “Refund partial nên luôn revoke toàn bộ” | Tùy product/payment terms | Source-specific refund policy |
| “Gửi email chi tiết refund vào push để hỗ trợ” | Rò dữ liệu lên lock screen/provider | Opaque hint, authenticated UI |
| “Một device online nghĩa tất cả đều sync” | Installations có network/OS khác nhau | Per-device checkpoint monitoring |
| “Clock trên máy chỉnh lùi là kéo offline lease vô hạn” | Dễ bị lạm dụng | Server time/TTL/secure clock policy |
| “Chỉ unit test là đủ chứng minh Play/App Store integration” | Chưa verify sandbox/real OS/provider | Tách unit/integration/device evidence |
| “Chỉ cần đợi RTDN để enforce expiry” | Webhook có thể đến trễ/mất | Check known validity time tại backend |
| “Phản ứng REFUND bằng SQL set user.premium=false” | Không idempotent, xóa grants khác | Transaction ledger + entitlement reducer |

## 21. Câu hỏi tự kiểm tra

1. Refund, revocation và expiration khác nhau ở điểm nào?
2. Vì sao người dùng tắt auto-renew không nhất thiết mất quyền Premium ngay?
3. Tại sao một account có subscription expired vẫn có thể còn entitlement từ non-consumable khác?
4. RTDN có vai trò gì và vì sao backend cần query Google Play Developer API?
5. Voided Purchases API hữu ích trong trường hợp nào và không thể thay thế điều gì?
6. App Store Server Notifications V2 cần xác minh những phần nào trước khi xử lý?
7. Vì sao chỉ decode JWS signedPayload là chưa đủ?
8. `Transaction.revocationDate` và `Transaction.currentEntitlements` trên iOS có vai trò khác nhau thế nào?
9. Vì sao currentEntitlements rỗng không đủ để xóa mọi backend grants?
10. Đối với một subscription gia hạn, original transaction ID liên hệ các kỳ ra sao?
11. Một refund của kỳ cũ có nhất thiết thu hồi kỳ đã gia hạn mới không?
12. Backend nên lưu những gì trong transaction ledger và entitlement projection?
13. Tại sao không xóa evidence mua ban đầu khi có refund?
14. Điều kiện để một source grant được xem là hợp lệ tại thời điểm server \(t\) là gì?
15. Tại sao cần version monotonic của entitlement projection?
16. Khi v14 response đến trước v13, client cần làm gì?
17. Vì sao push notification chỉ nên mang một entitlement version hint?
18. Backend có nên chờ Android và iPhone xác nhận fetch v13 rồi mới deny Premium API không?
19. Có thể buộc một iPhone offline cập nhật refund state tức thì không?
20. Offline entitlement lease cần bao gồm những trường và giới hạn nào?
21. Thiết bị thay đổi giờ hệ thống có thể tác động thế nào tới offline entitlement?
22. Tại sao server Premium upload cần kiểm quyền tại thời điểm operation?
23. Một upload đang chạy khi Premium bị revoke cần chính sách gì?
24. Phân biệt refund amount, revocation of grant và thay đổi balance credits ra sao?
25. Khi đã grant 10 credits, dùng 7 rồi giao dịch bị void, còn bao nhiêu chưa dùng?
26. Vì sao không tự xóa lịch sử bảy export khi refund?
27. Nếu một void notification tới 4 lần, có được trừ credits 4 lần không?
28. Tại sao một backend store API timeout không được mặc định là một refund?
29. Nếu RTDN EXPIRED đến sau RENEWED, backend cần dùng bằng chứng nào?
30. Khi account A logout/B login trên một máy, FCM/APNs token có thể giống trước không?
31. Làm sao ngăn response entitlement của A ghi vào cache của B?
32. Một account có hai devices online/offline khác nhau, khi nào mỗi máy biết v13?
33. Ở fixture refund effective 10:00, backend commit 10:04, độ trễ phát hiện là bao nhiêu?
34. Từ backend 10:04 đến Android fetch 10:04:20 là bao nhiêu giây?
35. iPhone có mạng lại 11:30 có tự chứng minh đã commit v13 không?
36. Vì sao không thể quy thời gian offline của iPhone là lỗi APNs/FCM?
37. Server-side monitoring cần tách store, ledger, API authorization và device metrics thế nào?
38. Khi Premium bị thu hồi, vì sao không nên xóa ngay local drafts/báo cáo?
39. Integration test 20 concurrent refund webhooks cần chứng minh invariant nào?
40. Một báo cáo release phải phân biệt PASS/BLOCKED giữa store sandbox, backend và OS device test như thế nào?

**Kết luận:** hoàn tiền, thu hồi hoặc hết hạn là **sự kiện thay đổi bằng chứng và khoảng hiệu lực của từng giao dịch**, không phải nút tắt Premium trên một thiết bị. Google Play RTDN/Developer API/Voided Purchases và App Store Server Notifications V2/Server API giúp backend phát hiện, xác minh và đối chiếu thay đổi; backend phải giữ ledger, tính **tất cả source grants**, cập nhật projection có version và kiểm quyền ngay trên server. Android và iOS chỉ fetch snapshot đúng tài khoản khi có cơ hội; push là hint, thiết bị offline có thể còn cache cũ, nhưng không được làm giảm tính đúng của server. Với `STORE-TX-221`, dù Android cập nhật v13 trước iPhone, **quyền server phải nhất quán, không thu hồi nhầm grant độc lập, không double-adjust credits và không làm mất dữ liệu cá nhân**.








