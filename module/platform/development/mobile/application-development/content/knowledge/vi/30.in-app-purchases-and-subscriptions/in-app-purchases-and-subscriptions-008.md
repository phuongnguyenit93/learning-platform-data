# Áp dụng thay đổi gói, hủy tự gia hạn và thời điểm hết quyền theo trạng thái đã xác nhận từ cửa hàng

## 1. Bài toán: đã bấm hủy nhưng vì sao vẫn được dùng gói Pro?

Một ứng dụng **Sổ tay hiện trường** hỗ trợ các gói thuê bao Basic và Pro để đồng bộ báo cáo trên Android/iOS. Người dùng mua Pro cho chu kỳ **01/04–01/05**, sau đó bấm **Hủy tự gia hạn** vào ngày 20/04. Nếu ứng dụng lập tức hạ quyền về Basic chỉ vì nhận sự kiện “Cancel”, người dùng có thể bị tước phần quyền đã thanh toán. Nhưng nếu ứng dụng giữ Pro mãi vì cờ `isPremium=true` trong local storage, người dùng có thể dùng quá hạn sau khi thuê bao hết hiệu lực, bị hoàn tiền hoặc bị thu hồi quyền.

Tương tự, người dùng chọn **đổi Pro sang Basic** nhưng cửa hàng xác nhận thay đổi **có hiệu lực vào kỳ kế tiếp**. Màn hình có thể nói “Bạn đã chọn Basic cho kỳ sau”, còn quyền trong kỳ hiện tại **vẫn là Pro**. Với một nâng cấp có hiệu lực ngay, trạng thái khác: cần xác minh giao dịch mới/cơ chế thay thế rồi mới nâng quyền, không tự suy từ việc mở purchase sheet.

Nguyên tắc xuyên suốt:

> **Quyền sử dụng hiện tại (entitlement) phải xuất phát từ dữ liệu mua hàng/trạng thái thuê bao được cửa hàng xác nhận và thời điểm hiệu lực tương ứng; ý định của người dùng, UI callback, notification hoặc cờ auto-renew không đủ để quyết định một mình.**

Bài thuộc chương **Mua hàng và thuê bao** của module **MOBILE_APPLICATION_DEVELOPMENT**, hướng tới thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, xử lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời cân nhắc đa nền tảng. Bài tập trung vào **chuyển gói, hủy gia hạn, grace period, billing retry/account hold, expiration, refund/revocation, khôi phục, xác minh server và UI trung thực**. `SPECIAL_NOTE` được giao rỗng; các gói, giao dịch và mốc thời gian trong bài là ví dụ học tập, không phải sản phẩm thực tế.

### 1.1. Mục tiêu

Sau khi học, bạn có thể:

1. Tách **purchase intent**, **subscription renewal preference**, **store lifecycle state** và **entitlement hiện tại**.
2. Giải thích vì sao `cancelAutoRenew` thường chỉ dừng thanh toán kỳ sau, không tự chấm dứt quyền đang trả tiền; phân biệt **expiry, grace period, hold, pause, refund/revoke**.
3. Biết Google Play **subscription product, base plan, offer, replacement mode, purchase token, RTDN, SubscriptionPurchaseV2** và khác biệt giữa thay đổi ngay với `ReplacementMode.DEFERRED`.
4. Biết Apple **StoreKit 2 `Transaction`/`Product.SubscriptionInfo.Status`/`RenewalInfo`, subscription group, `autoRenewPreference`, App Store Server API/Notifications V2**, và quy tắc thay đổi gói.
5. Thiết kế **backend xác minh trạng thái cửa hàng**, xác nhận thông báo được ký/xác thực, truy vấn lại nguồn đáng tin, dùng idempotency, chống race và xử lý event đến trễ.
6. Tính đúng **thời điểm hạ/nâng/quay lại quyền** trong các timeline có giờ UTC rõ ràng, không lấy thời gian client làm bằng chứng.
7. Thiết kế API `GET /me/entitlements`, giao diện trạng thái và đường quản lý thuê bao, có khả năng khôi phục sau reinstall/logout/account switch.
8. Kiểm thử chủ động trên Google Play license testers, Apple Sandbox/StoreKit Testing/TestFlight, kết hợp server fixtures cho tình huống khó tái hiện.
9. Đánh giá rủi ro riêng tư, chính sách cửa hàng, hoàn tiền, cross-platform purchasing và cache/offline behavior.

### 1.2. Dữ kiện giả định xuyên suốt

| Ký hiệu | Ý nghĩa | Điều kiện của ví dụ |
|---|---|---|
| `A`, `B` | Hai tài khoản app độc lập. | A đã mua Pro; B không tự sở hữu quyền A. |
| `BASIC` | Gói cơ bản. | Mức quyền thấp hơn Pro. |
| `PRO` | Gói cao. | Có các tính năng nâng cao của ứng dụng. |
| `ENT-A-101` | Subscription entitlement được ánh xạ trong backend. | Không tự tạo chỉ từ UI success. |
| `P-G-101` | Google Play purchase token giả định. | **Không** in token thật trong log/URL của tài liệu. |
| `T-A-101` | Apple transaction ID giả định. | Có thể thuộc cùng original transaction ID/subscription group. |
| `2026-04-01T00:00:00Z` | Đầu kỳ minh họa. | Sử dụng UTC để kiểm tra phép tính. |
| `2026-05-01T00:00:00Z` | Mốc hết kỳ minh họa. | Quyền Pro giữ đến trước mốc này khi còn hợp lệ, trừ refund/revoke/hold. |

Ví dụ này không mô tả giá, thuế, tỉ lệ hoàn tiền hay thời hạn trial mặc định. Những yếu tố đó phải lấy **đúng từ store configuration/offer cụ thể**, không tự suy vì gói tên Pro hoặc Basic.

## 2. Năm khái niệm thường bị gộp sai

### 2.1. Phân biệt transaction và entitlement

| Khái niệm | Ví dụ | Điều không được suy ra |
|---|---|---|
| **Purchase flow intent** | User bấm Upgrade/Cancel; purchase sheet mở. | Cửa hàng đã hoàn tất/thay đổi quyền. |
| **Verified transaction** | Play API xác nhận purchase token, Apple JWS được xác thực. | Tất cả kỳ về sau tự được thanh toán hoặc mọi product đều active. |
| **Renewal preference** | `autoRenewEnabled=false`, `willAutoRenew=false`. | Quyền hiện tại lập tức hết. |
| **Store lifecycle state** | ACTIVE, CANCELED, IN_GRACE_PERIOD, ON_HOLD, PAUSED, EXPIRED, REVOKED… | Mọi trạng thái đều có cùng cách áp quyền trên hai cửa hàng. |
| **Effective entitlement** | `PRO` từ `validFrom` đến `validUntil` khi không bị revoke. | Có thể lưu vĩnh viễn trong một cờ local không cần đối chiếu. |

Một người dùng có thể **đang có quyền Pro nhưng không tự gia hạn**, hoặc **đã chọn Basic kỳ sau nhưng hiện vẫn Pro**, hoặc **đang billing retry mà quyền đã mất**. Thiết kế không được dùng duy nhất `isSubscribed` để biểu diễn tất cả trường hợp.

### 2.2. Bốn thời điểm phải phân biệt

~~~text
t_request     user bắt đầu chọn đổi gói/hủy
t_storeEvent  store tạo giao dịch/thay đổi trạng thái
t_effective   thay đổi quyền bắt đầu có hiệu lực
t_observed    backend/app lần đầu nhận và xác minh trạng thái
~~~

`t_observed` có thể muộn hơn `t_effective` vì thông báo trễ hoặc thiết bị offline. Phải lưu **thời điểm cửa hàng xác nhận** và tính quyền theo trạng thái hợp lệ, không quyết định “có Pro đến t_observed+30 ngày” nếu cửa hàng đã cho `expiryTime` khác.

### 2.3. Có thể có trạng thái dự kiến khác quyền hiện tại

~~~text
Current entitlement: PRO
Current valid until: 2026-05-01T00:00:00Z
Auto-renew: disabled
Scheduled next plan: none
UI: "Pro của bạn còn hiệu lực đến 01/05; sẽ không tự gia hạn."
~~~

Với downgrade deferred:

~~~text
Current entitlement: PRO
Current valid until: 2026-05-01T00:00:00Z
Auto-renew: enabled
Scheduled next plan: BASIC
UI: "Pro đến 01/05; Basic dự kiến bắt đầu từ kỳ kế tiếp."
~~~

Hai trường hợp **cùng được dùng Pro hiện tại**, nhưng UX gia hạn khác nhau. Các field ở trên là **domain representation tự thiết kế**, không phải một response có cùng tên fields từ cả Play và App Store.

### 2.4. Cancellation không đồng nhất refund và revoke

- **Tắt auto-renew**: thường cho dùng đến hết kỳ đã thanh toán/được hưởng, sau đó mới mất quyền nếu không gia hạn.
- **Refund/chargeback/revocation**: có thể làm quyền **mất ngay** theo store-confirmed revocation state, không chờ ngày hết kỳ in trên transaction cũ.
- **Billing grace**: cửa hàng cho phép tiếp tục quyền trong khoảng grace dù gia hạn thanh toán chưa hoàn tất.
- **Billing retry không có grace / account hold**: có thể **không còn quyền** dù cửa hàng còn thử thu tiền.
- **Pause**: một số nền tảng/loại thuê bao cho lịch pause có hiệu lực sau kỳ hiện tại; khi thực sự paused thì không giống canceled-still-active.

### 2.5. Không được tự áp chính sách khấu trừ thời gian

Nếu cửa hàng chọn proration, credit hay billing-date adjustment, app **không** tự tính kiểu “đã dùng 20/30 ngày, hoàn 1/3 tiền” để quyết định access. Cần đọc **replacement mode, transaction, expiry/effective dates và trạng thái subscription hiện hành**, vì cách tính tiền và thời điểm đổi gói phụ thuộc **store, base plan/offer, country, config và loại sản phẩm**.

## 3. Sơ đồ nguồn sự thật: yêu cầu → cửa hàng → quyền

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant APP as Ứng dụng
    participant STORE as Google Play / App Store
    participant BE as Backend entitlement service
    participant API as Store Server API
    U->>APP: Chọn đổi gói hoặc hủy gia hạn
    APP->>STORE: Mở luồng do store quản lý
    STORE-->>APP: Kết quả local / giao dịch có thể chờ
    APP->>BE: Gửi purchase token / signed transaction reference
    BE->>API: Xác minh trạng thái và owner/store account
    API-->>BE: Verified subscription & effective dates
    BE->>BE: Idempotent entitlement reconciliation
    BE-->>APP: Current plan + validUntil + nextChange
    STORE-->>BE: RTDN / Server Notification V2 (có thể trễ/lặp)
    BE->>API: Requery/verify after event
    API-->>BE: Latest authoritative state
    BE-->>APP: Entitlement update on next sync/push
~~~

### 3.1. Những nguồn không đủ tin cậy nếu đứng một mình

| Nguồn | Hữu ích | Không đủ làm quyết định cuối |
|---|---|---|
| Local UI nút “Hủy” / “Đổi gói” | Biết user intent. | Không chứng minh store chấp nhận. |
| `BillingResult.OK` hoặc StoreKit purchase callback | Biết flow tạo kết quả cần xử lý. | Không thay server verify và effective entitlement. |
| Local `SharedPreferences/UserDefaults` cờ premium | Là cache UX offline. | Dễ stale, đổi tài khoản/restore. |
| Push từ backend tới app | Gợi ý refresh. | Có thể mất, trễ hoặc giả mạo nếu thiếu auth. |
| Google RTDN qua Pub/Sub | Event về store state để trigger reconciliation. | Không đủ làm toàn bộ snapshot entitlement; phải gọi Play API. |
| Apple App Store Server Notifications V2 | Signed event có transaction/renewal info. | Cần xác minh chữ ký và xét ordering/current state; query server API khi cần. |
| Verified store/server snapshot | Trạng thái và mốc hiệu lực có thẩm quyền cho giao dịch. | Vẫn cần mapping đúng user app, policy và xử lý other entitlements. |

### 3.2. Cửa hàng quyết định giao dịch, backend quyết định quyền trong app

Google/Apple xác nhận các dữ kiện như product, token/transaction, state và expiration/revocation. Backend **diễn giải** những dữ kiện đã được xác minh thành feature flags/tier trong app. Backend **không được bịa** rằng user đã gia hạn/hoàn tiền; store **không tự biết** role/tenant của user trong hệ thống sản phẩm.

### 3.3. Quyết định quyền phải xét toàn bộ quyền hợp lệ

Một tài khoản có thể có **hai giao dịch độc lập** ở các nền tảng khác nhau, hoặc một người được hưởng qua cơ chế chia sẻ được store hỗ trợ. Không nên lấy **notification mới nhất** hoặc **một giao dịch đã expired** rồi lập tức đặt `tier=FREE` nếu còn giao dịch hợp lệ khác. Có chính sách xử lý **subscription group, base plan/offer, add-ons, family sharing, prepaid vs auto-renew, overlapping windows và ownership**.

## 4. Domain model: entitlement như khoảng thời gian có nguồn đã kiểm chứng

### 4.1. Mô hình tối thiểu

~~~text
StoreSubscriptionRecord:
  platform: GOOGLE_PLAY | APP_STORE
  storeEnvironment: production | sandbox
  appPackageOrBundleId: verified
  storePurchaseKey: opaque unique reference (protected)
  appAccountId: immutable binding
  productId: verified
  basePlanOrSubscriptionGroup: optional store-specific
  transactionStatus: verified state
  autoRenewIntent: true | false | unknown
  effectiveFromUTC: instant
  effectiveUntilUTC: instant or notYetKnown
  revokedAtUTC: instant or null
  scheduledChange: target plan + effective time or null
  lastStoreVerifiedAtUTC: instant
  reconciliationVersion: monotonic local revision

EffectiveEntitlement:
  accountId
  tier: FREE | BASIC | PRO
  accessUntilUTC
  reason: ACTIVE | CANCELED_BUT_VALID | GRACE | NONE | ...
  nextPlan: BASIC | PRO | none
  nextPlanEffectiveAtUTC: instant or none
  asOfUTC
~~~

Các field là **ví dụ thiết kế domain**, không trùng schema store. Không lưu `purchaseToken`/signed JWS nguyên văn vào log, analytics hoặc URL hiển thị; cần bảo vệ trong secure backend storage và xem xét retention. `lastStoreVerifiedAtUTC` là thời điểm đối chiếu, **không phải** ngày hết quyền.

### 4.2. Tier là thuộc tính suy ra, không lưu bằng event cuối

~~~text
Entitlement(A, time) =
  determine strongest applicable verified rights
  from all relevant store purchase records for account A
  where effective time window includes time
  and no store-confirmed revocation disqualifies the right
  and store-specific grace/hold/state rules are satisfied.
~~~

Nếu user có hai independent entitlements (một gói Pro từ Play, một gói Basic từ App Store), thuật toán có thể chọn Pro, không làm Free vì Basic đã expire. Cần chính sách chống **cross-platform double billing** và user guidance riêng, nhưng không hạ quyền một giao dịch hợp lệ chỉ vì giao dịch khác bị hủy.

### 4.3. Quyền có thời hạn từ store, không từ đồng hồ thiết bị

So sánh thời gian dùng **UTC trusted server clock** và effective intervals đã store-verified. Client clock có thể bị chỉnh; hạn chế việc app kéo dài `accessUntilUTC` chỉ vì thiết bị offline. Với expiry sát giờ, đồng bộ có thể trễ; phải tách **trạng thái cửa hàng cuối xác nhận** khỏi **giờ thiết bị đang hiển thị** và có chính sách offline cache bounded rõ.

### 4.4. Quyền sản phẩm và quyền kinh doanh khác nhau

`PRO` có thể bật export nâng cao và upload lớn, nhưng tài khoản B **không được** xem dữ liệu A chỉ vì cả hai đều Pro. Entitlement là **một lớp authorization**, phải kết hợp account authentication, workspace/role, report ownership và feature-specific policy. Khi hết Pro, ứng dụng không tự xóa dữ liệu người dùng; chỉ giới hạn tính năng theo cam kết/UX.

## 5. State machine: hiện tại, đã hủy, đang chờ, grace và hết quyền

### 5.1. State machine domain khái quát

~~~mermaid
stateDiagram-v2
    [*] --> None
    None --> PendingVerification: Purchase intent/transaction
    PendingVerification --> Active: Store-verified active entitlement
    PendingVerification --> None: Pending/rejected/unverified
    Active --> CancelledEffectiveLater: Auto-renew disabled
    CancelledEffectiveLater --> Active: Reactivated before expiry
    CancelledEffectiveLater --> Expired: Reaches verified end
    Active --> ScheduledPlanChange: Deferred plan selection
    ScheduledPlanChange --> Active: Store-confirmed new plan effective
    Active --> Grace: Renewal payment issue with grace
    Grace --> Active: Billing recovered
    Grace --> OnHoldOrRetryNoAccess: Grace ends, store state confirms
    OnHoldOrRetryNoAccess --> Active: Recovery verified
    OnHoldOrRetryNoAccess --> Expired: Store state expired
    Active --> Paused: Pause becomes effective
    Paused --> Active: Resume verified
    Active --> Revoked: Refund/revoke confirmed
    CancelledEffectiveLater --> Revoked: Refund/revoke confirmed
    Grace --> Revoked: Refund/revoke confirmed
    Expired --> Active: New verified purchase
~~~

Đây là **domain abstraction**; một số states/names chỉ đúng trên một nền tảng. Không tự gửi domain `OnHoldOrRetryNoAccess` sang Apple rồi cho rằng Apple có enum giống Google. Apple có `inBillingRetryPeriod`, còn Google Play `SUBSCRIPTION_STATE_ON_HOLD`; mapping phải dựa store-specific rules.

### 5.2. Bảng quyền theo trạng thái tổng quát

| Trạng thái đã xác minh | Quyền truy cập hiện tại | Ghi chú |
|---|---|---|
| Active, expiry còn trong tương lai | Có quyền theo product hiện hành. | Dùng verified tier, không tự nâng vì UI. |
| Auto-renew off, kỳ hiện tại còn hiệu lực | **Vẫn có quyền** đến `effectiveUntil`. | Không đồng nhất cancellation với revoke. |
| Deferred downgrade chờ renewal | **Gói cũ** tiếp tục cho tới mốc thay đổi được store xác nhận. | UI hiển thị nextPlan riêng. |
| Upgrade immediate đã verified | Quyền mới từ effective time. | Store có thể tính proration/credit khác nhau. |
| Grace period có quyền theo store | Vẫn có quyền trong grace. | Theo dõi grace end/renewal update. |
| On hold / billing retry không có entitlement | Không cấp quyền thuê bao tương ứng. | Có thể hiện hướng dẫn cập nhật thanh toán. |
| Pause effective | Không có quyền trong thời gian pause theo Play. | Pause schedule trước kỳ khác effective pause. |
| Expired | Thu hồi quyền của record hết hạn. | Vẫn xét các entitlements khác. |
| Refunded/revoked | Thu hồi quyền theo store-confirmed revocation/effective date. | Không chờ endAt cũ nếu revoke lập tức. |
| Purchase pending/unverified | Không cấp **quyền mới** từ intent chưa xác minh. | Quyền cũ đang hợp lệ không bị xóa vì pending. |

### 5.3. Không định nghĩa “Cancel = Free” bằng một handler

Một anti-pattern:

~~~kotlin
// SAI: callback của nút hủy có thể chỉ tắt auto-renew.
fun onCancelClicked() {
    repository.setTier("FREE")
    cache.clearAllPremiumData()
}
~~~

Thay bằng “Mở quản lý thuê bao → chờ xác minh store → hiển thị auto-renew off và `validUntil` → áp quyền theo verified effective state”. Khi hết quyền, **không tự xóa bản nháp/ảnh của người dùng**, chỉ giải thích giới hạn chức năng và export/recovery policy phù hợp.

## 6. Thay đổi gói: tách lựa chọn, giao dịch và thời điểm hiệu lực

### 6.1. Bốn bước

1. User đang có **tier hiện tại** đã xác minh.
2. User chọn target tier; app giải thích **ước tính** cách tính phí và ngày đổi theo thông tin cửa hàng, không tự khẳng định.
3. Store áp cơ chế thay thế/đổi nhóm, xác nhận giao dịch và effective timing.
4. Backend đối chiếu trạng thái (kể cả các giao dịch cũ), tạo `currentTier` và `scheduledNextTier`; UI nhận kết quả mới.

### 6.2. Một bảng so sánh

| Tình huống | Android Play thông thường | Apple App Store thông thường |
|---|---|---|
| Nâng từ Basic lên Pro | Cơ chế `ReplacementMode` do app chọn và store áp, có lựa chọn immediate/proration/credit hoặc deferred; phải xác minh mode và line items. | Upgrade trong subscription group thường có hiệu lực ngay. |
| Hạ từ Pro về Basic | Thường chọn `ReplacementMode.DEFERRED` để dùng hết kỳ Pro đã trả, nhưng mode cụ thể do UX/store config. | Downgrade trong group thường có hiệu lực ở renewal tiếp theo. |
| Crossgrade/đổi chu kỳ | Phụ thuộc replacement mode, base plan/offer/add-ons. | Phụ thuộc cấp gói và kỳ hạn; cùng duration/khác duration có timing khác. |
| Tắt auto-renew | Thường vẫn được dùng đến paid/current commitment end nếu không bị revoke. | `willAutoRenew=false` nhưng current transaction có thể còn active tới expiry. |
| Hoàn tiền/thu hồi | Requery store; revoked access có thể ngay. | `Transaction.revocationDate` hoặc verified server history/status có thể yêu cầu thu hồi ngay. |

Không cố áp một timeline từ Android sang iOS. **Chính sách thực tế phụ thuộc cấu hình gói, subscription group, địa phương và API hiện hành**; những quy tắc chung chỉ giúp xác định dữ liệu cần truy vấn.

### 6.3. UI không nên hiển thị “Đã nâng cấp” ngay khi nhấn

Đầu tiên có thể hiển thị **“Đang xác nhận thay đổi với cửa hàng”**. Sau khi store/server xác nhận:

- Nếu effective now: **“Bạn đã có Pro”** và quyền Pro được áp.
- Nếu deferred: **“Pro sẽ bắt đầu khi kỳ hiện tại kết thúc”** hoặc **“Basic sẽ thay Pro từ [mốc được xác nhận]”**.
- Nếu pending payment: **“Giao dịch đang chờ xử lý; gói hiện tại giữ nguyên”**.
- Nếu canceled: **“Bạn đã đóng màn thanh toán; chưa có thay đổi gói”**.

### 6.4. Refund không phải downgrade

Một user từ Pro chọn Basic theo deferred replacement thì **vẫn có Pro đến ngày hiệu lực**. Nhưng user nhận refund/chargeback khiến Pro bị revoked thì **không được giữ Pro đến cùng ngày** chỉ vì cùng có chữ “hạ”. Phải dựa **loại sự kiện và verified revocation**, không chỉ tên plan sau cùng.

## 7. Google Play: subscription product, base plan, offer và replacement mode

### 7.1. Phân biệt các lớp sản phẩm

Trong mô hình Google Play Subscriptions hiện đại:

- **Subscription product** xác định sản phẩm subscription (Product ID).
- **Base plan** biểu diễn chu kỳ/kiểu tính phí, ví dụ auto-renewing hoặc prepaid; có base plan ID.
- **Offer** biểu diễn một đề nghị giá/khuyến mãi/eligibility trên base plan; có offer token để launch đúng lựa chọn.
- **Purchase token** định danh giao dịch/instance phía Play và là khóa backend dùng để truy vấn trạng thái; có thể đổi khi thay gói/repurchase.
- **Line items** trong `SubscriptionPurchaseV2` phản ánh quyền, expiry và các thông tin chuyển gói/add-ons, không thể luôn rút về “một SKU với một expiry”.

Ví dụ gói `PRO` là domain tier. Store có thể có product `field_pro`, base plan `monthly_auto` và offer `trial_eligible`. Backend ánh xạ các product/base plan hợp lệ sang tier, **không tin tier do client gửi**.

### 7.2. Quy tắc upgrade/downgrade do cửa hàng áp

Google Play có các lựa chọn `BillingFlowParams.SubscriptionUpdateParams.ReplacementMode` như `CHARGE_PRORATED_PRICE`, `WITHOUT_PRORATION`, `CHARGE_FULL_PRICE`, `WITH_TIME_PRORATION` và `DEFERRED` trong những cấu hình phù hợp. Mỗi mode có tác động khác nhau tới tính phí, billing date và **thời điểm quyền mới có hiệu lực**. Không dùng enum mode như một công thức tài chính riêng do app tự tính.

| Loại thay đổi | Một lựa chọn thường được tài liệu khuyến nghị | Đường entitlement phải theo dõi |
|---|---|---|
| Upgrade cấp quyền cao hơn, muốn sớm | `CHARGE_PRORATED_PRICE` ở trường hợp phù hợp. | Sau verified replacement, quyền mới hiệu lực ngay theo store. |
| Downgrade muốn dùng hết kỳ đã trả | `DEFERRED`. | Gói cũ tiếp tục tới mốc store-confirmed; gói mới bắt đầu ở kỳ sau. |
| Upgrade trong trial và giữ trial | `WITHOUT_PRORATION` nếu contract phù hợp. | Không tự kết luận hết trial hoặc thu tiền ngay. |
| Đổi base plan/add-ons | Chọn mode được API hỗ trợ cho mục tiêu. | Xem `lineItems`, current entitlement và pending transition. |

**Điểm version:** `ProrationMode` cũ và `ReplacementMode` mới khác behavior; `ProrationMode.DEFERRED` đã deprecated từ Play Billing Library 6. Khi viết app mới phải tham chiếu `ReplacementMode.DEFERRED` và dữ liệu V2, không sao chép tutorial cũ làm mất token mới. Xem [Google Play — About subscriptions](https://developer.android.com/google/play/billing/subscriptions).

### 7.3. Flow chuyển gói Android (skeleton)

~~~kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.BillingFlowParams
import com.android.billingclient.api.ProductDetails

fun upgradeOrDowngradeParams(
    currentPurchaseToken: String,
    targetProduct: ProductDetails,
    selectedOfferToken: String,
    deferred: Boolean
): BillingFlowParams {
    val product = BillingFlowParams.ProductDetailsParams.newBuilder()
        .setProductDetails(targetProduct)
        .setOfferToken(selectedOfferToken)
        .build()

    val update = BillingFlowParams.SubscriptionUpdateParams
        .newBuilder()
        .setOldPurchaseToken(currentPurchaseToken)
        .setSubscriptionReplacementMode(
            if (deferred)
                BillingFlowParams.ReplacementMode.DEFERRED
            else
                BillingFlowParams.ReplacementMode.CHARGE_PRORATED_PRICE
        )
        .build()

    return BillingFlowParams.newBuilder()
        .setProductDetailsParamsList(listOf(product))
        .setSubscriptionUpdateParams(update)
        .build()
}
~~~

Mẫu dùng các tên API phổ biến ở Play Billing Library hiện đại, **không phải mã hoàn chỉnh và chưa được biên dịch**. Dự án phải kiểm tra **Billing Library version**, availability của replacement mode đối với plans/offers/add-ons, `BillingClient` connection, verified `ProductDetails`/offer eligibility, foreground activity, purchase listener, ack và server confirmation. Không hardcode `deferred=false` chỉ vì target tier cao hơn; hãy chọn mode theo **store-supported contract** và UX đã công bố.

### 7.4. `BillingResult.OK` không đủ

`launchBillingFlow(...)` có thể trả result cho việc launch, còn `PurchasesUpdatedListener` và `queryPurchasesAsync(...)` cung cấp purchase updates theo vòng đời. Một purchase có thể `PENDING`, user hủy, Play UI lỗi hoặc offer không còn eligible. **Không nâng tier khi gọi `launchBillingFlow` trả OK**. Khi có purchase token cần backend verify với Play và xử lý `Purchase.PurchaseState.PURCHASED`, ack, cùng domain entitlement.

### 7.5. Lưu token mới và quan hệ token cũ

Khi replacement tạo **purchase token mới**, backend phải:

1. Verify token mới qua Play Developer API.
2. Xác định đúng app account owner và token lineage/`linkedPurchaseToken` khi có.
3. Không để token cũ và token mới **cấp hai gói trùng** nếu chỉ là một subscription chain.
4. Acknowledge purchase mới khi cần, trong khoảng thời gian store yêu cầu.
5. Reconcile theo `lineItems/effective expiry` thay vì dựa token xuất hiện mới là Pro mới ngay.

Trong `ReplacementMode.DEFERRED`, **token mới có thể xuất hiện ngay nhưng quyền hiện tại vẫn là gói cũ**. Đây là điểm rất dễ lập trình sai.

## 8. Google Play `ReplacementMode.DEFERRED`: token mới không đồng nghĩa gói mới có hiệu lực

### 8.1. Luồng deferred chính xác cần biết

Giả sử A dùng `PRO`, kỳ hiện tại còn đến `2026-05-01T00:00:00Z`, và chọn `BASIC` theo `DEFERRED` ngày 20/04.

~~~text
20/04  A chọn BASIC với ReplacementMode.DEFERRED.
       Store xác nhận replacement flow.
       App nhận token mới P-G-NEW.
       Backend verify P-G-NEW.

Trước 01/05:
       Current entitlement = PRO.
       Scheduled next entitlement = BASIC.
       Token mới đại diện chuỗi đã được chuyển.

01/05 (nếu kỳ tiếp theo thực sự có hiệu lực):
       Store line items/effective dates xác nhận BASIC.
       Backend reconcile, chuyển entitlement sang BASIC.
~~~

**Lưu ý cập nhật quan trọng**: tài liệu hiện hành mô tả `queryPurchasesAsync()` có thể trả **token mới ngay** khi chọn deferred replacement, trong khi entitlement vẫn gắn với **old product** cho tới kỳ chuyển. Backend khi gọi `purchases.subscriptionsv2.get` cho token mới có thể thấy **hai line items**: line cũ có `expiryTime` tương lai và `DeferredItemReplacement`, line mới **chưa có `expiryTime`** vì chưa bắt đầu. Không lấy `productId` của line thứ hai rồi nâng/hạ ngay. Xem [Google Play — Handle deferred replacement](https://developer.android.com/google/play/billing/subscriptions#deferred-replacement).

### 8.2. Snapshot V2 minh họa (rút gọn)

~~~json
{
  "subscriptionState": "SUBSCRIPTION_STATE_ACTIVE",
  "linkedPurchaseToken": "OLD_TOKEN_REFERENCE_PLACEHOLDER",
  "lineItems": [
    {
      "productId": "field_pro",
      "expiryTime": "2026-05-01T00:00:00Z",
      "deferredItemReplacement": {
        "productId": "field_basic"
      }
    },
    {
      "productId": "field_basic"
    }
  ]
}
~~~

Đây là **minh họa cấu trúc dữ liệu rút gọn**, không phải response đầy đủ hoặc chính xác mọi trường/kiểu của Play API; field names/cấu trúc `DeferredItemReplacement` cần lấy từ **API version hiện hành**. Các token trong thực tế là bí mật vận hành nên không đưa vào ví dụ nguyên bản. Bất biến quan trọng là **chỉ line có hiệu lực hiện tại được dùng để tính quyền hiện tại**, còn line chờ thể hiện chuyển gói ở mốc xác nhận.

### 8.3. Tại ngày chuyển

Khi current period hết và replacement bắt đầu:

- Play có thể gửi `SUBSCRIPTION_RENEWED` cho token mới.
- `purchases.subscriptionsv2.get` phản ánh line cũ đã hết, line mới có `expiryTime` tương lai và các trường auto-renew tương ứng.
- Backend recompute tier, chuyển từ Pro sang Basic đúng thời điểm.
- Nếu thanh toán thất bại/grace/hold hoặc user đổi quyết định trước mốc, **không** tự áp lịch mà store đã không còn xác nhận.

### 8.4. Đồng bộ dữ liệu backend không phải bật đúng vào “00:00 timer”

Một scheduled job theo `t_effective` có thể giúp refresh, nhưng **không** thay kiểm tra trạng thái store tại mốc đổi. Nếu RTDN chậm, backend nên có reconciliation job và client sync khi mở app; đừng hardcode `setTier(BASIC)` chỉ vì timestamp local qua 00:00 nếu kỳ renewal thất bại hoặc kế hoạch đã bị thay đổi.

### 8.5. Pending replacement khác unacknowledged purchase

`DEFERRED` có purchase token mới cần **xử lý và acknowledge** theo store contract, dù tier mới chưa có hiệu lực. Không nhầm “chưa cấp Basic” với “bỏ qua xác minh/ack token mới”. Nếu không ack đúng hạn, store có thể refund/cancel transaction; hệ thống sẽ lặp lại lỗi khó truy vết.

## 9. Google Play: hủy gia hạn và quy tắc giữ quyền đến cuối kỳ

### 9.1. `SUBSCRIPTION_CANCELED` thường không làm mất quyền lập tức

Một thuê bao auto-renewing không theo installment bị user tắt gia hạn sẽ gửi RTDN `SUBSCRIPTION_CANCELED`. `purchases.subscriptionsv2.get` thường trả `SUBSCRIPTION_STATE_CANCELED` và `lineItems[].expiryTime` là ngày user **mất quyền**. Nếu ngày đó còn tương lai và không có revoked/hold exception, user **giữ quyền** cho đến kỳ đã thanh toán kết thúc.

Ví dụ:

~~~text
Play verified state      = SUBSCRIPTION_STATE_CANCELED
Product                  = field_pro
expiryTime               = 2026-05-01T00:00:00Z
Current server time      = 2026-04-20T10:00:00Z

Entitlement:
  tier                   = PRO
  validUntil             = 2026-05-01T00:00:00Z
  autoRenew              = false
  UI                     = "Pro còn hiệu lực đến 01/05; đã tắt tự gia hạn."
~~~

Không đặt `tier=FREE` ngay trong handler `SUBSCRIPTION_CANCELED`. Sau mốc hiệu lực, xác minh `SUBSCRIPTION_EXPIRED` hoặc state/time hiện tại tương ứng và chỉ thu hồi quyền record đó.

### 9.2. Hủy khi `expiryTime` đã ở quá khứ

Google Play lifecycle nêu rõ hủy trong **account hold** có thể có `expiryTime` đã ở quá khứ. Vì vậy quy tắc “CANCELED luôn còn quyền đến tương lai” là sai; cần **đọc ngày expiry và lifecycle state**. Nếu `expiryTime<=now` và store xác nhận không còn entitlement, thu hồi ngay record đó, không cho thêm một chu kỳ.

### 9.3. Installment subscriptions cần xét commitment period

Google Play hỗ trợ các **installment subscriptions** có cam kết trả theo nhiều kỳ. User hủy có thể dẫn đến RTDN `SUBSCRIPTION_CANCELLATION_SCHEDULED`, trạng thái vẫn `ACTIVE` và có `pendingCancellation`; quyền duy trì theo kỳ cam kết/contract cho tới khi hủy thực sự có hiệu lực. Không xem mọi cancel như “ngày kết thúc chu kỳ tháng hiện tại”. Developer cancellation types cũng có semantics khác nhau như dừng tự gia hạn sau cam kết hoặc dừng thanh toán tương lai. **Kiểm tra đúng loại subscription/contract** trước tính entitlement.

### 9.4. Restore/restart trước expiry

Người dùng đã hủy nhưng chưa hết quyền có thể bật lại auto-renew (restore) qua Google Play. Khi có RTDN `SUBSCRIPTION_RESTARTED` và verified snapshot đổi thành hoạt động gia hạn, backend:

- Giữ tier hiện tại nếu còn valid.
- Đổi cờ renewal và UI thành “Sẽ gia hạn”.
- Không tự cấp một chu kỳ kép hoặc tăng `expiryTime` bằng 30 ngày.
- Đối chiếu với purchase lineage/tokens.

“Resubscribe” sau khi subscription đã **hết hạn** là tình huống khác, có thể tạo token mới và thời gian hiệu lực mới.

### 9.5. Đường hủy hợp lệ cho user

Ứng dụng nên có **nút Quản lý thuê bao** mở Google Play subscriptions center theo flow/deep link được Google hỗ trợ. Không giả nút “Đã gửi yêu cầu hủy” làm quyền bị thu hồi ngay; sau khi user quay lại, refresh server/Play state. Nếu sản phẩm có server-side cancellation API do developer kiểm soát, phải xác thực owner, audit, hiển thị policy và xác minh trạng thái sau gọi.

## 10. Google Play: grace period, account hold, pause và recovery

### 10.1. Gia hạn thanh toán không thành công có nhiều giai đoạn

Khi gia hạn auto-renew thất bại, Google Play có thể có **silent retry/grace period** và **account hold** theo cấu hình/chính sách. Trong thời gian grace, user **tiếp tục quyền** dù phương thức thanh toán chưa xử lý. Khi thật sự chuyển sang `SUBSCRIPTION_STATE_ON_HOLD`, user **mất quyền thuê bao** và có cơ hội sửa thanh toán để khôi phục. Các khoảng thời gian cụ thể thay đổi theo plan, store config và chính sách; **không hardcode “grace luôn 3 ngày”**. Xem [Google Play — Subscription lifecycle](https://developer.android.com/google/play/billing/lifecycle/subscriptions).

### 10.2. Grace không phải “user đã gia hạn thành công”

~~~text
Renewal payment fails.
Store enters grace: entitlement may remain.
Backend verifies IN_GRACE_PERIOD + effective date.
UI: "Đang có vấn đề thanh toán; bạn vẫn có thể dùng Pro trong thời gian gia hạn."

If recovered:
  Store confirms ACTIVE + new expiry.
  Backend updates accessUntil to verified date.

If progresses to account hold:
  Store confirms ON_HOLD.
  Backend suspends Pro entitlement.
  UI offers payment update/manage subscription.
~~~

Không nói “cửa hàng đã thu tiền” chỉ vì grace còn quyền. Không giữ Pro vô hạn nếu grace chấm dứt mà store xác nhận hold/expired.

### 10.3. Account hold không giống một nút tự hủy

Ở `SUBSCRIPTION_STATE_ON_HOLD`, Play có thể đang cố thu tiền và user có thể phục hồi. `queryPurchasesAsync()` mặc định có thể không trả subscription đang hold; **điều đó không phải bằng chứng có refund vĩnh viễn**. Khi RTDN `SUBSCRIPTION_RECOVERED` tới và API xác nhận ACTIVE với `expiryTime` mới, khôi phục Pro. Không giả rằng một kết quả rỗng client luôn là hết hạn: app offline/đăng nhập Play account khác cũng có thể tạo kết quả không đầy đủ.

### 10.4. Pause: lịch pause và pause thực sự là hai giai đoạn

Người dùng có thể chọn tạm dừng thuê bao Play theo cấu hình. `SUBSCRIPTION_PAUSE_SCHEDULE_CHANGED` chỉ nói **đã lên lịch pause**, thường user vẫn dùng tới hết kỳ đã thanh toán. `SUBSCRIPTION_PAUSED` khi pause bắt đầu mới là lúc **mất quyền thuê bao**; resume sẽ khôi phục khi store xác nhận. Không suy “user bấm Pause = đóng Pro ngay”, tương tự cancellation.

### 10.5. Prepaid plans và non-renewing semantics

Một prepaid subscription có thể **không tự gia hạn theo thiết kế**. Vì vậy cờ auto-renew false ở prepaid **không** có nghĩa “người dùng vừa hủy”; quyền vẫn dựa expiration và top-up/defer events. Khi plan transition, nhận diện **base plan type**/add-ons và không áp công thức của monthly auto-renew cho prepaid.

### 10.6. Hold/cancel/revoke khác nhau trong bảo toàn dữ liệu

Khi quyền Pro tạm ngưng hoặc hết:

- Không xóa báo cáo người dùng đã tạo nếu policy cho giữ lại.
- Có thể cho xem/tải dữ liệu và hiển thị paywall cho **hành động Pro mới** theo product promise.
- Không tiếp tục background job sử dụng feature Pro nếu server đã xác nhận không có quyền.
- Có đường khôi phục khi thanh toán được sửa, nhưng **không tự grant trước xác minh**.

## 11. Google Play: RTDN là tín hiệu; `purchases.subscriptionsv2.get` là snapshot cần tra

### 11.1. Vì sao chỉ đọc tên event là không đủ?

Real-time Developer Notifications (RTDN) đến qua Google Cloud Pub/Sub có thể chậm, được gửi lại hoặc không đến đúng thứ tự nghiệp vụ. Một event `SUBSCRIPTION_CANCELED` từ giờ trước có thể tới **sau** `SUBSCRIPTION_RESTARTED`. Nếu handler xử lý theo **thứ tự nhận event** và đặt `isPremium=false` từ canceled, user bị thu hồi sai. Quy trình đúng:

~~~mermaid
flowchart TD
    RTDN[RTDN SubscriptionNotification] --> AUTH[Validate Pub/Sub subscription and message]
    AUTH --> QUEUE[Durable queue by token/package]
    QUEUE --> API[Play Developer API subscriptionsv2.get]
    API --> VERIFY[Check app package, product, account lineage, state, lineItems]
    VERIFY --> RECON[Idempotent reconcile verified snapshot]
    RECON --> ENT[Account entitlement aggregate]
    ENT --> CLIENT[Client GET /me/entitlements]
    RECON --> LOG[Minimal outcome metrics]
~~~

### 11.2. Response rút gọn minh họa

~~~json
{
  "kind": "androidpublisher#subscriptionPurchaseV2",
  "subscriptionState": "SUBSCRIPTION_STATE_CANCELED",
  "lineItems": [
    {
      "productId": "field_pro",
      "expiryTime": "2026-05-01T00:00:00Z"
    }
  ],
  "startTime": "2026-04-01T00:00:00Z"
}
~~~

Đây là **dữ liệu giả lập/rút gọn**, không có account identifiers, purchase token hay fields đầy đủ. Tên status/line item được minh họa theo Play API; khi triển khai, phải validate data types, environmental scope, add-on semantics, permissions/auth và store API version. Không gửi purchase token qua log query string hoặc analytics.

### 11.3. Những field cần kiểm tra

| Nhóm | Kiểm tra | Sai lầm điển hình |
|---|---|---|
| Store identity | Package name, app/platform, verified token, environment. | Cho test/sandbox token cấp quyền production. |
| Product identity | `productId`, basePlan/offer, line items. | Tin productId do client gửi. |
| Lifecycle | `subscriptionState` và các state contexts. | Áp quyền theo tên RTDN duy nhất. |
| Time | `lineItems[].expiryTime`/deferred start/next renewal. | Tự cộng 30 ngày từ event arrival. |
| Lineage | `linkedPurchaseToken` và chain transitions. | Cho token cũ + token mới thành hai entitlements. |
| Pending changes | `deferredItemReplacement`, pending cancellation/plan transitions. | Bật gói mới từ lúc user chọn. |
| Account binding | User app hiện tại, purchase ownership rules. | Gán token A cho B khi login thiết bị chung. |

### 11.4. Khi RTDN không đến

Backend phải có reconciliation schedule và có thể chủ động verify token khi:

- Client mua mới, đổi gói hoặc quay lại màn quản lý thuê bao.
- User mở ứng dụng sau thời gian dài/offline.
- Đến gần mốc `expiryTime` hoặc scheduled transition.
- Có tranh chấp refund/chargeback, unexpected missing entitlement.
- Có lỗi delivery của Pub/Sub hoặc store API.

Không chỉ dựa vào “server đã nhận ít nhất một RTDN” rồi ngưng kiểm tra vô hạn. Cần retry có backoff, idempotency, poison-message handling và giám sát độ trễ.

### 11.5. Acknowledge purchase không phải grant quyền

Google Play yêu cầu acknowledgement theo contract và deadline của Play cho những purchases cần ack, nếu không có thể bị tự refund/cancel. Khi có **token mới ngay cả với deferred replacement**, vẫn phải xử lý acknowledgement đúng. `acknowledgePurchase()` hoặc Developer API ack **không chứng minh quyền của gói mới đã bắt đầu**; nó chỉ là bước xác nhận purchase xử lý. App/backend nên verify trước khi ack; không ack purchase `PENDING` như đã hoàn tất.

## 12. Google Play: các ca khó – refund, revoke, multiple lines và transition

### 12.1. Revoke/chargeback thắng ngày expiry cũ

Nếu Play xác nhận `SUBSCRIPTION_REVOKED` và khi tra `purchases.subscriptionsv2.get` record không còn quyền, backend phải thu hồi entitlement theo mốc store xác nhận, **không giữ đến expiry cũ**. RTDN có thể đến muộn; cập nhật state theo verified source và hỗ trợ audit/as-of.

### 12.2. Add-ons không phù hợp một enum FREE/BASIC/PRO đơn giản

Google Play có mô hình subscriptions with add-ons. Một record có nhiều `lineItems`, mỗi line tương ứng thành phần quyền khác nhau và có thể có điều kiện chuyển/hoàn tiền. Entitlement engine production nên map **feature grants**, ví dụ `PRO_CORE`, `EXPORT_ADDON`, thay vì ép toàn bộ thành một `productId`. Khi revoke một addon, không nhất thiết thu hồi subscription core còn active.

### 12.3. Scheduled plan transitions khác manual DEFERRED

Google Play có `planTransitionDetails` cho một số base plans (ví dụ student plan chuyển sang fallback khi không còn eligibility). State transitions như scheduled/in-progress/completed/canceled có thể thay đổi quyền ở renewal; `SUBSCRIPTION_PLAN_TRANSITION_UPDATED` là tín hiệu, còn khi hoàn tất có thể đến qua `SUBSCRIPTION_RENEWED`. **Đừng áp “mọi đổi gói đều tạo token mới”**: scheduled transition có thể giữ token cũ theo mô hình hiện hành.

### 12.4. Một token mới không cấp quyền cho hai tài khoản

Khi user thay tài khoản trong ứng dụng, một token Play có thể được client của B gửi lên dù đã được gắn với A trên backend. Không tự chuyển `ownerAccountId` nếu chính sách không cho phép, không lộ lịch sử của A. Cần account linking/transfer policy rõ và có bằng chứng ownership theo Play/account binding; `obfuscatedAccountId` giúp đối soát nhưng không thay server authorization.

### 12.5. Kết luận riêng cho Play

**Quyết định tier dùng snapshot V2, line item đang effective, thời gian và state; RTDN chỉ là trigger, purchase token mới và auto-renew flag không tự làm tier mới effective.** Chính sự phân biệt này giúp app không hạ Pro ngay sau cancel hoặc nâng Pro sớm ở deferred upgrade.

## 13. Apple: subscription groups và thời điểm nâng/hạ gói

### 13.1. Đơn vị thay đổi trên App Store

Apple tổ chức các **auto-renewable subscriptions** vào **subscription groups**. Các tiers trong group và cách xếp mức dịch vụ quyết định user có thể upgrade/downgrade/crossgrade và **khi nào thay đổi có hiệu lực**. StoreKit hiển thị products và App Store quản lý billing; app không tự tạo entitlement bằng cách gọi một API đổi giá nội bộ.

Trong quy tắc thông thường của Apple:

- **Upgrade** lên service level cao hơn: có thể có hiệu lực **ngay**, bắt đầu kỳ mới, phần chưa dùng được xử lý theo store policy.
- **Downgrade** xuống service level thấp hơn: thường có hiệu lực **ở lần gia hạn kế tiếp**.
- **Crossgrade**: cùng level/cùng duration có thể immediate, khác duration có thể deferred. Các trường hợp commitment/multiseat/offer có chi tiết riêng.

Những quy tắc này cần kiểm tra **App Store Connect subscription group, subscription levels, duration, billing plan type** và chính sách hiện hành. Apple có cả những cấu hình **monthly billing with a 12-month commitment**, nơi downgrade có thể được dời **đến hết cam kết**, không phải chỉ sau một tháng. Xem [Apple — Handling subscriptions billing](https://developer.apple.com/documentation/storekit/handling-subscriptions-billing) và [Supporting monthly subscriptions with 12-month commitment](https://developer.apple.com/documentation/storekit/supporting-monthly-subscriptions-with-a-12-month-commitment).

### 13.2. `currentProductID` khác `autoRenewPreference`

StoreKit 2 `Product.SubscriptionInfo.RenewalInfo` có:

- `currentProductID`: sản phẩm hiện tại.
- `autoRenewPreference`: product ID dự kiến tự gia hạn (có thể khác sản phẩm hiện tại, hoặc `nil`).
- `willAutoRenew`: preference có tự gia hạn ở kỳ sau không.
- `renewalDate`, `gracePeriodExpirationDate`, `isInBillingRetry` và những giá trị liên quan theo SDK.

Ví dụ:

~~~text
currentProductID = "field_pro"
autoRenewPreference = "field_basic"
willAutoRenew = true
current transaction expiry = 2026-05-01T00:00:00Z

Domain:
  current tier = PRO
  scheduled next tier = BASIC
  effective at next renewal if store confirms
~~~

Đọc `autoRenewPreference="field_basic"` rồi hạ quyền ngay là **sai**: nó nói về **renewal preference**, không phải transaction đang cấp quyền. Xem [Apple — RenewalInfo.autoRenewPreference](https://developer.apple.com/documentation/storekit/product/subscriptioninfo/renewalinfo/autorenewpreference).

### 13.3. Khi user đổi ý trước ngày renewal

Nếu user chọn downgrade rồi lại chọn Pro trước khi kỳ kết thúc, Apple có thể phát `DID_CHANGE_RENEWAL_PREF` với subtype tương ứng/empty cho việc quay lại product hiện tại. Backend không được giữ scheduled Basic trong DB như một lệnh bất biến. Hãy đối chiếu `RenewalInfo`/server API status mới nhất; UI hiển thị nextPlan theo nguồn đã xác nhận.

### 13.4. Upgrade có thể tạo transaction thay thế ngay

Khi upgrade immediate, StoreKit 2 có thể phát **transaction mới** và transaction cũ có dấu hiệu được upgrade/superseded (ví dụ `isUpgraded`). Nếu backend chỉ nhìn ngày expiry cũ của Basic và tiếp tục cộng hai quyền, có thể cấp sai. Reconcile **cả group** và chọn verified transaction hiện hành, dựa trên effective date/product thay vì suy “Basic còn đến hết tháng nên Pro chỉ sau đó”.

### 13.5. Không tự tính giá hoàn tiền của Apple

“Unused portion”/proration/discount/commitment được App Store xử lý theo rules. Không lấy phép tính nội bộ của ứng dụng thay store price calculation rồi hiển thị “Apple sẽ hoàn đúng 50%”. Store sheet là nguồn về giá/thuế và các điều khoản; UI app chỉ mô tả **nguyên tắc** với wording không cam kết số khi không có xác nhận.

## 14. StoreKit 2: status, Transaction và RenewalInfo phải được xác minh

### 14.1. Các đối tượng quan trọng

| API/đối tượng | Dữ liệu | Vai trò |
|---|---|---|
| `Product` | Thông tin product, giá/offer local store, subscription details. | Hiển thị gói và mua. |
| `Transaction` | Verified transaction, product ID, dates, revocation state, ownership. | Xác minh giao dịch đã xảy ra và khoảng quyền. |
| `Transaction.currentEntitlements` | Các giao dịch hiện còn entitlement theo StoreKit. | Khôi phục trạng thái local sau launch; không chỉ từ purchase callback. |
| `Transaction.updates` | Stream transaction changes. | Phản ứng renew/change/refund xảy ra ngoài app. |
| `Product.SubscriptionInfo.Status` | State của subscription group với verified transaction/renewal info. | Phân biệt subscribed, grace, retry, expired, revoked. |
| `RenewalInfo` | `willAutoRenew`, `autoRenewPreference`, billing retry và grace dates. | Hiển thị kế hoạch gia hạn/scheduled downgrade. |
| App Store Server API | Server-side signed status/transaction history. | Reconcile entitlement khi app offline/uninstall. |

### 14.2. Các StoreKit 2 renewal states

Apple tài liệu `Product.SubscriptionInfo.RenewalState` cho các trạng thái điển hình:

| State | Quyền subscription này? | Ý nghĩa |
|---|---|---|
| `.subscribed` | **Có**, nếu verified transaction hợp lệ. | Đang được cấp quyền. |
| `.inGracePeriod` | **Có**, trong grace. | Apple yêu cầu cung cấp đầy đủ dịch vụ trong grace. |
| `.inBillingRetryPeriod` | **Không** theo state này nếu không có entitlement khác. | Apple còn retry payment nhưng grace đã không cấp quyền. |
| `.expired` | Không. | Subscription hết hiệu lực. |
| `.revoked` | Không. | Quyền bị thu hồi. |

**Rất quan trọng:** không lấy một `Status` expired duy nhất để đóng tài khoản nếu **status khác trong cùng group** vẫn đang subscribed/grace (ví dụ Family Sharing hoặc nhiều nguồn entitlement). Xem [Apple — SubscriptionInfo.RenewalState](https://developer.apple.com/documentation/storekit/product/subscriptioninfo/renewalstate).

### 14.3. Swift mẫu đọc trạng thái và không đánh đồng auto-renew với entitlement

~~~swift
import Foundation
import StoreKit

struct VerifiedAppleStatusSnapshot {
    let productId: String
    let subscriptionState: String
    let validUntil: Date?
    let willAutoRenew: Bool
    let nextProductId: String?
}

func fetchVerifiedSubscriptionStatuses(
    for product: Product
) async throws -> [VerifiedAppleStatusSnapshot] {
    guard let subscription = product.subscription else {
        return []
    }

    let statuses = try await subscription.status
    return statuses.compactMap { status in
        guard case .verified(let transaction) = status.transaction,
              case .verified(let renewal) = status.renewalInfo else {
            return nil
        }

        // Những trạng thái này KHÔNG tương đương nhau về quyền.
        let state = switch status.state {
        case .subscribed: "subscribed"
        case .inGracePeriod: "grace"
        case .inBillingRetryPeriod: "retry_without_grace"
        case .expired: "expired"
        case .revoked: "revoked"
        default: "unknown"
        }

        return VerifiedAppleStatusSnapshot(
            productId: transaction.productID,
            subscriptionState: state,
            validUntil: transaction.expirationDate,
            willAutoRenew: renewal.willAutoRenew,
            nextProductId: renewal.autoRenewPreference
        )
    }
}
~~~

Đây là **Swift/StoreKit 2 skeleton cho mục đích học**, dựa trên Swift có switch expression (Swift 5.9+), không phải thư viện entitlement production. Cần điều chỉnh concurrency/availability theo Xcode/deployment target; code chưa tổng hợp các statuses cùng group, không xử lý revocationDate, Family Sharing/ownership, as-of validation, offline errors, appAccountToken hay backend binding. Không lấy `validUntil == nil` làm “vĩnh viễn active” ở subscription. Trong thực tế chỉ cấp quyền sau khi cả **verified transaction và store state** phù hợp, đồng thời có backend reconciliation khi user account được quản lý server.

### 14.4. `Transaction.currentEntitlements` và giới hạn

StoreKit 2 `Transaction.currentEntitlements` emit verified latest transaction cho những purchases hiện có quyền, gồm auto-renewable subscription trong `subscribed` hoặc `inGracePeriod`; refunded/revoked không xuất hiện theo tài liệu Apple. Tuy vậy nó **không cho bạn đầy đủ lý do đã hủy, future plan hoặc billing retry diagnostics**. Dùng `SubscriptionInfo.Status/RenewalInfo` cho thông tin kế hoạch, và server API nếu backend quản lý nhiều thiết bị. Xem [Apple — Transaction.currentEntitlements](https://developer.apple.com/documentation/storekit/transaction/currententitlements).

### 14.5. Lắng nghe transaction updates

~~~swift
import StoreKit

func listenToTransactionUpdates(
    onVerified: @escaping (Transaction) async -> Void
) -> Task<Void, Never> {
    Task {
        for await result in Transaction.updates {
            switch result {
            case .verified(let transaction):
                await onVerified(transaction)
                // Finish only after own transaction processing policy.
                await transaction.finish()
            case .unverified:
                // Log type only; do not grant entitlement.
                break
            }
        }
    }
}
~~~

Đây là **luồng minh họa**: production phải giữ `Task` theo app lifetime, tránh start nhiều listeners, bảo đảm xử lý **bền/idempotent trước finish** nếu cần server confirmation, tránh vô hạn chặn callback và quản lý lỗi backend/offline. `transaction.finish()` không phải lời hứa user đã trả tiền kỳ sau hoặc tier đã đổi. Khi app khởi động, ngoài updates cần **reconcile currentEntitlements/status** vì các giao dịch có thể thay đổi ngoài lúc app chạy.

## 15. Apple: hủy tự gia hạn không làm mất quyền kỳ hiện tại

### 15.1. `willAutoRenew=false` không phải `revoked=true`

Người dùng vào Settings/App Store để tắt gia hạn. StoreKit 2 `RenewalInfo.willAutoRenew` trở thành false; App Store Server Notifications V2 có `DID_CHANGE_RENEWAL_STATUS` subtype `AUTO_RENEW_DISABLED`. Transaction hiện tại **có thể vẫn `subscribed` và `expirationDate` trong tương lai**.

~~~text
20/04  Current product = field_pro
       RenewalInfo.willAutoRenew = false
       SubscriptionInfo.Status.state = subscribed
       Transaction.expirationDate = 01/05 00:00Z

Kết luận:
  Hiện vẫn có Pro.
  Tự gia hạn tắt.
  Pro dự kiến dừng ở 01/05 nếu không có giao dịch mới.
~~~

Không đặt `Pro=false` ngay trong handler `DID_CHANGE_RENEWAL_STATUS/AUTO_RENEW_DISABLED`. Khi mốc expiry đến, xác minh state/store/server trước khi cập nhật quyền, vì user có thể đã bật lại auto-renew hoặc có entitlement khác.

### 15.2. Cho user quản lý trong giao diện App Store

Apple có `AppStore.showManageSubscriptions(in:)` để mở sheet quản lý subscription trong một `UIWindowScene` phù hợp. Ở đó user có thể xem, nâng, hạ hoặc hủy subscription của ứng dụng theo khả năng của store. Ví dụ:

~~~swift
import StoreKit
import UIKit

@MainActor
func presentAppStoreSubscriptionManagement(
    from scene: UIWindowScene
) async {
    do {
        try await AppStore.showManageSubscriptions(in: scene)
        // User có thể đóng mà không thay đổi.
        // Refresh verified statuses after returning/when app active.
    } catch {
        // Show a safe fallback and avoid claiming cancellation succeeded.
    }
}
~~~

Đây là mẫu rút gọn; cần scene đúng ở iPad multiwindow, availability handling và UI fallback theo SDK. **Không** gọi sheet rồi tự đặt `autoRenew=false` trong DB; chờ/store-verify. Xem [Apple — AppStore.showManageSubscriptions](https://developer.apple.com/documentation/storekit/appstore/showmanagesubscriptions(in:)).

### 15.3. Khi user bật lại tự gia hạn

Apple có thể gửi `DID_CHANGE_RENEWAL_STATUS/AUTO_RENEW_ENABLED`; backend xác minh updated `RenewalInfo` và transaction hiện tại. Nếu user còn trong kỳ đã trả, tier vẫn Pro và chỉ copy gia hạn đổi. Không tự cộng 30 ngày cho expiry hiện tại trước khi kỳ mới được cửa hàng xác nhận.

### 15.4. Refund request không đồng nghĩa refund completed

Apple có flow yêu cầu hoàn tiền; **việc user gửi yêu cầu** hoặc App Store xin consumption data **không đồng nghĩa transaction đã bị refund**. Khi Apple xác nhận refund/revocation trong signed transaction/server notifications, mới cập nhật quyền tương ứng. Không thu hồi Pro chỉ vì callback “refund requested”, cũng không giữ Pro sau verified revocation.

### 15.5. Trường hợp user có Family Sharing

Một user có thể hưởng entitlement hợp lệ qua Family Sharing, dù transaction mà họ tự mua đã expired. Khi tính quyền phải **tổng hợp trạng thái được Apple xác nhận** thay vì dùng một originalTransactionId duy nhất. Ngược lại, `REVOKE` có thể báo entitlement từ family/organization không còn được chia sẻ, không nhất thiết user bị phạt hoặc chủ tài khoản mua bị refund.

## 16. Apple: downgrade có lịch chờ, upgrade ngay và crossgrade phức tạp

### 16.1. Timeline downgrade Pro → Basic

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant SK as App Store/StoreKit
    participant BE as Backend
    participant APP as App
    U->>SK: Chọn BASIC từ PRO
    SK-->>BE: DID_CHANGE_RENEWAL_PREF/DOWNGRADE
    BE->>SK: Verify RenewalInfo/transaction/group
    SK-->>BE: current PRO, next BASIC, renewal 01/05
    BE-->>APP: PRO active + next BASIC
    Note over APP: Trước 01/05 vẫn có quyền PRO
    SK-->>BE: Renewal/transaction effective BASIC
    BE->>SK: Verify latest signed status
    SK-->>BE: BASIC active
    BE-->>APP: BASIC now, PRO ended
~~~

Nếu Apple không thực hiện renewal vào 01/05 vì payment issue, user đổi ý hoặc thay đổi commitment, **không** tự cấp Basic vào đúng ngày chỉ vì lúc 20/04 từng có một preference. Verified transaction mới và state có thẩm quyền.

### 16.2. `autoRenewPreference` có thể được đổi nhiều lần

User có thể downgrade, đổi sang tier khác, rồi hủy gia hạn. Backend không nên tạo một “lịch job set tier BASIC ngày 01/05” không thể hủy. Cần **replace/cancel schedule theo verified renewal info mới nhất**, và tại effective time vẫn reconcile.

### 16.3. Upgrade immediate

Khi StoreKit xác nhận upgrade trong cùng group có hiệu lực ngay, app backend có thể nâng Pro từ transaction mới/snapshot, không chờ ngày expiry của Basic cũ. Cần xử lý transaction cũ được upgrade/superseded và tránh cùng lúc cấp hai line entitlements trùng nhau.

### 16.4. Crossgrades và commitments

Apple thường cho crossgrade cùng level và duration hiệu lực ngay, khác duration có thể ở renewal; nhưng các biến thể monthly/yearly commitment/multiseat/intro offers có quy định riêng. **Không hardcode bảng quyền dựa vào string “monthly→yearly”**; lấy group tier ordering và các transaction/renewal fields đã verified.

### 16.5. Không tự gắn SKU sang gói nền tảng khác

Nếu Basic được mua trên Apple và Pro được mua trên Google Play, đó **không phải** một App Store/Play replacement giữa hai store. Backend có thể theo business rules cấp quyền mạnh nhất trong app account, nhưng cần **tránh double billing**, giải thích quản lý/hủy từng cửa hàng và không thay payment method/auto-renew của store khác.

## 17. Apple: grace period, billing retry, expiration và revocation

### 17.1. Apple `inGracePeriod` vẫn có entitlement

Khi renewal payment thất bại nhưng app đã bật Billing Grace Period trong App Store Connect và Apple cho phép user hưởng grace, `SubscriptionInfo.Status.state == .inGracePeriod`; `RenewalInfo.gracePeriodExpirationDate` chứa ngày kết thúc grace. Apple yêu cầu **tiếp tục cung cấp dịch vụ trong suốt grace**. `isInBillingRetry` có thể true đồng thời, vì Apple vẫn đang thử thanh toán. Xem [Apple — gracePeriodExpirationDate](https://developer.apple.com/documentation/storekit/product/subscriptioninfo/renewalinfo/graceperiodexpirationdate).

### 17.2. Retry không có quyền sau grace

Nếu grace kết thúc mà payment vẫn chưa được sửa, state có thể là `.inBillingRetryPeriod`: Apple tiếp tục thử thu tiền nhưng **không có entitlement từ subscription record này**. Không cho Pro chỉ vì `isInBillingRetry=true`. Nếu một subscription/status khác vẫn subscribed hoặc grace, user có thể vẫn có quyền từ nguồn đó.

### 17.3. `DID_FAIL_TO_RENEW` không là revoke ngay trong mọi cấu hình

Thông báo thất bại gia hạn có thể đi kèm `GRACE_PERIOD` subtype nếu store bật grace; Apple cũng có `GRACE_PERIOD_EXPIRED` và `EXPIRED` với nguyên nhân riêng. Backend phải verify signed notification và đọc subscription status/transaction/grace expiration, không viết:

~~~swift
// SAI: billing failure có thể đang grace.
if notificationType == "DID_FAIL_TO_RENEW" {
    premium = false
}
~~~

### 17.4. Refund/revocation

StoreKit 2 `Transaction.revocationDate`/`revocationReason` (khi có) và App Store Server Notifications V2 như `REFUND`/`REVOKE` báo mất quyền theo loại giao dịch; `REVOKE` đặc biệt liên quan quyền được chia sẻ qua Family Sharing/organization/multiseat. Backend không giữ quyền chỉ vì `expirationDate` cũ còn ở tương lai sau khi verified revocation effective. Nếu Apple đảo refund theo cơ chế phù hợp (ví dụ notification `REFUND_REVERSED`), reconcile trạng thái mới, không cố định banned forever.

### 17.5. Price increase, consent và gia hạn không chắc chắn

Apple có price-increase consent flow trong những trường hợp áp dụng, và user có thể không đồng ý dẫn tới subscription không được gia hạn/expired. Không tự gia hạn bằng một giá store chưa xác nhận hoặc giữ Pro mãi sau `expiryTime`. UI nên mở đường quản lý billing/consent theo StoreKit/App Store và hiển thị trạng thái đã được xác minh.

## 18. App Store Server API và Notifications V2: source đã ký, không phải JSON tùy ý

### 18.1. Server API và notifications có nhiệm vụ khác

| Nguồn | Nội dung hữu ích | Quy tắc |
|---|---|---|
| App Store Server Notifications V2 | `notificationType`, `subtype`, signed transaction/renewal information. | Verify JWS/trust chain, environment, bundle ID, then reconcile. |
| Get All Subscription Statuses | Trạng thái theo subscription groups, current signed transaction và renewal info. | Khi cần snapshot hiện tại; không chỉ event name. |
| Get Transaction Info/History | Giao dịch cụ thể, lineage, product, expiration/revocation. | Đối soát khi app restore hoặc missing notifications. |
| StoreKit 2 local `status/currentEntitlements` | Verified app-side view của StoreKit. | Tốt cho responsive UI/offline, backend vẫn cần account mapping. |

Apple [Get All Subscription Statuses](https://developer.apple.com/documentation/appstoreserverapi/get-all-subscription-statuses) dùng transaction identifier theo contract và trả status theo group; API hỗ trợ các states như active/grace và không tự nhận một “boolean isPremium” duy nhất.

### 18.2. Các V2 event cần xử lý

| Notification type/subtype | Ý nghĩa điển hình | Quyết định an toàn |
|---|---|---|
| `SUBSCRIBED / INITIAL_BUY` | Lần đầu đăng ký. | Verify signed transaction/current status rồi cấp. |
| `DID_CHANGE_RENEWAL_PREF / DOWNGRADE` | Chọn gói thấp hơn kỳ sau. | Giữ current tier, lưu pending tier đã confirmed. |
| `DID_CHANGE_RENEWAL_PREF / UPGRADE` | Chọn upgrade. | Xác minh transaction mới/effective timing. |
| `DID_CHANGE_RENEWAL_STATUS / AUTO_RENEW_DISABLED` | Tắt auto-renew. | Vẫn giữ quyền current transaction còn valid. |
| `DID_CHANGE_RENEWAL_STATUS / AUTO_RENEW_ENABLED` | Bật lại auto-renew. | Update renewal preference, không cộng expiry tùy ý. |
| `DID_RENEW` | Gia hạn thành công. | Verify new transaction expiry và tier. |
| `DID_FAIL_TO_RENEW / GRACE_PERIOD` | Có vấn đề thanh toán, đang grace. | Giữ quyền nếu status/grace confirmed. |
| `GRACE_PERIOD_EXPIRED` | Hết grace, còn có thể billing retry. | Thu hồi quyền của record không còn entitlement. |
| `EXPIRED` | Hết quyền theo store state. | Thu hồi record, vẫn xét các rights khác. |
| `REFUND` | Hoàn tiền được xác nhận. | Apply revocation/entitlement theo signed transaction. |
| `REVOKE` | Quyền chia sẻ bị thu hồi. | Bỏ entitlement từ sharing source, không nhầm user tự hủy. |

Tài liệu Apple có thêm **các event mới/biến thể multiseat/commitment/offer**. Khi handler không nhận ra event, **lưu outcome an toàn và query status** thay vì tự đặt `FREE` hoặc throw khiến pipeline ngưng. Xem [App Store Server Notifications V2 — notificationType](https://developer.apple.com/documentation/appstoreservernotifications/notificationtype).

### 18.3. Verify chữ ký trước khi tin dữ liệu

`signedPayload`/`signedTransactionInfo`/`signedRenewalInfo` thường là **JWS**, không chỉ một JSON dễ decode. Backend phải:

1. Xác thực JWS signature/certificate trust chain đúng Apple verifier/SDK được hỗ trợ; không chỉ Base64 decode.
2. Kiểm tra **bundle ID/app identity**, environment (`Sandbox` vs `Production`), appAppleId khi được yêu cầu.
3. Xác minh transaction ID, original transaction ID/subscription group, product, dates và revocation.
4. Xác định **account binding** (ví dụ `appAccountToken` nếu đã thiết kế) nhưng không xem token này thay login/session auth.
5. Dedupe notification và reconcile trạng thái hiện tại/ordering.
6. Chỉ cấp quyền sau persist transaction/entitlement hợp lệ trong backend.

Tránh tự viết certificate/JWS verifier từ đầu nếu Apple có thư viện máy chủ hỗ trợ, và tránh token/API secret trong source code. Apple server API dùng authentication credentials phù hợp và secure key management.

### 18.4. Notification đến trễ hoặc thiếu

Apple hỗ trợ **Get Notification History** và **Request/Test Notification** trong App Store Server API. Khi webhook downtime, chủ động reconcile những purchase records có nguy cơ stale và xử lý notification history/retries. **Không** lấy event arrival timestamp làm `effective date`; signed transaction dates và status có thẩm quyền hơn.

### 18.5. Apple server status cũng có nhiều nguồn quyền

Server có thể trả nhiều subscription groups/statuses, gồm Family Sharing hoặc multiseat source. Một event expired của một transaction không đủ để đặt user Free khi status khác trong cùng account còn entitled. Entitlement aggregator phải xét tất cả verified records và mapping đúng account ownership/source.

## 19. Backend entitlement engine: chỉ nhận verified purchase records

### 19.1. Kiến trúc khuyến nghị

~~~mermaid
flowchart TD
    CLIENT[Android/iOS app] -->|purchase ref or sync request with auth| API[Authenticated billing endpoint]
    PLAY[Google Play RTDN] --> IN[Notification ingress]
    APPLE[App Store Notifications V2] --> IN
    IN --> QUEUE[Durable queue + dedupe]
    API --> RECON[Store reconciliation worker]
    QUEUE --> RECON
    RECON --> PLAYAPI[Play Developer API]
    RECON --> ASAPI[Apple Server API / JWS verification]
    PLAYAPI --> SNAP[Verified purchase snapshots]
    ASAPI --> SNAP
    SNAP --> DATABASE[(Purchase records + lineage)]
    DATABASE --> AGGR[Entitlement aggregate by account]
    AGGR --> ENT[(Effective entitlement store)]
    ENT --> OUT[GET /me/entitlements]
    OUT --> CLIENT
~~~

### 19.2. Bất biến dữ liệu

1. **Mỗi verified store purchase key có môi trường và app scope**; không lẫn Sandbox/Production hoặc package/bundle khác.
2. **Một purchase không tự gán cho hai app accounts** nếu product policy không hỗ trợ chuyển quyền có kiểm soát.
3. **RTDN/webhook chỉ kích hoạt verify/reconcile**; không cập nhật tier trực tiếp từ chuỗi subtype lẻ.
4. **Acknowledge/finish** purchase theo store contract nhưng không biến nó thành grant khi state chưa có quyền.
5. **Effective intervals** đến từ store-confirmed timestamps, có override bởi revocation/hold/expiry tương ứng.
6. **Scheduled change** chỉ là kế hoạch, không phải tier hiện tại.
7. **Một record hết hạn không xóa rights của record khác** đã verified.
8. **Reconciliation idempotent**: xử lý cùng event 10 lần tạo cùng trạng thái/ledger, không 10 quyền mới.
9. **Logs không chứa purchase token, signed JWS, user email, payment method**.
10. **Không xóa dữ liệu do người dùng tạo** vì hết entitlement; chỉ áp feature restrictions theo cam kết.

### 19.3. Các bảng logic minh họa

~~~text
purchase_records:
  store, environment, purchase_key_hash_or_protected_ref
  app_account_id, product_id, group_or_base_plan
  transaction_or_line_item_id, store_state
  start_at_utc, end_at_utc, revoked_at_utc
  verified_at_utc, store_state_version, lineage_id

scheduled_changes:
  lineage_id, current_product, next_product
  effective_at_utc, store_verified_at_utc
  status: pending | replaced | effective | cancelled

effective_entitlements:
  app_account_id, feature_key, effective_tier
  valid_until_utc, computed_at_utc, revision
  source_refs (protected), reason

inbox_event_dedupe:
  store, environment, event_notification_id
  first_seen_at_utc, process_result
~~~

Đây là **schema minh họa**. Với Play multiple line items và Apple Family Sharing/multiseat, một purchase transaction có thể gắn **nhiều feature grants**, nên production cần quan hệ normalized phù hợp. `purchase_key_hash_or_protected_ref` phải cho phép **tra lại token an toàn** khi server cần gọi Play, không chỉ hash không thể đảo rồi mất khả năng verify; dùng protected encrypted vault/reference.

### 19.4. Không dùng browser/client làm billing admin

App không nên mang Google Play Developer API service-account key, Apple App Store Server API private key hoặc certificate-verifier secret ở mobile binary. Backend thực hiện request thông qua **server credentials bảo vệ**, rate-limit, audit và identity checks. Mobile chỉ gửi token/transaction reference qua HTTPS authenticated API với đúng scope.

## 20. Reconciliation algorithm: kiểm tra trạng thái hiện tại thay vì ghi theo thứ tự event

### 20.1. Pseudocode quy trình

~~~typescript
type Platform = "GOOGLE_PLAY" | "APP_STORE";

type ReconcileJob = {
  platform: Platform;
  environment: "sandbox" | "production";
  purchaseReference: string; // protected; never log raw.
};

async function reconcile(job: ReconcileJob): Promise<void> {
  const verified = await storeGateway.fetchAndVerify(job);
  // Throws/retries on temporary failure; no FREE by default.

  await database.withPurchaseLineageLock(
    verified.lineageId,
    async tx => {
      const owner = await tx.resolveBoundAccount(verified);
      if (!owner) {
        await tx.quarantineUnboundPurchase(verified);
        return;
      }

      await tx.upsertVerifiedStoreSnapshot(verified);
      await tx.replaceScheduledChangesFrom(verified);

      const all = await tx.loadAllVerifiedPurchaseGrants(owner);
      const next = computeEntitlements(
        all,
        tx.trustedEvaluationTime()
      );
      await tx.upsertEntitlementsIdempotently(owner, next);
    }
  );
}
~~~

Mã là **pseudocode**: `storeGateway`, `database`, `computeEntitlements` chưa triển khai; một transaction chứa network fetch không nên giữ DB lock quá lâu, nên gọi store API **trước** khi lock và kiểm tra snapshot version khi commit. Token lineage lock/optimistic compare-and-swap tránh RTDN cũ ghi đè result mới. Không xem thời gian server nhận event như version tuyệt đối; có thể cần verified purchase/renewal sequence và query refreshed state. Khi store API đang lỗi, **không tự chuyển entitlement thành FREE** trong hàm catch.

### 20.2. Compute quyền phải xét thời điểm và từng source

~~~typescript
type VerifiedGrant = {
  feature: string;
  tierRank: number;
  startsAtMs: number;
  endsAtMs: number;
  revokedAtMs?: number;
  serviceAllowedNow: boolean;  // Derived from verified store state.
};

function isUsableAt(
  grant: VerifiedGrant,
  nowMs: number
): boolean {
  if (!grant.serviceAllowedNow) return false;
  if (nowMs < grant.startsAtMs) return false;
  if (nowMs >= grant.endsAtMs) return false;
  if (grant.revokedAtMs !== undefined &&
      nowMs >= grant.revokedAtMs) return false;
  return true;
}
~~~

**Giới hạn quan trọng:** đây chỉ là **core interval predicate**, không phải phép ánh xạ trực tiếp Play/Apple. `serviceAllowedNow` phải được suy từ store-specific state (grace/hold/pause/Apple renewal state) và trusted snapshots. Scheduled item `endsAtMs` chưa có không được biến thành Infinity. Nếu Play account hold hoặc Apple inBillingRetryPeriod không còn service, `serviceAllowedNow=false` ngay cả khi một trường expiry cũ còn tương lai. Với Apple grace, effective end có thể cần xét `gracePeriodExpirationDate` chứ không chỉ `Transaction.expirationDate`. Thực tế còn cần multiple grants, family sharing, add-ons và server reconciliation.

### 20.3. Tại sao không chỉ dùng expiry?

| Dữ liệu | Có đủ quyền không? | Vì sao |
|---|---|---|
| `expiryTime` tương lai + state ACTIVE | Thường có. | Đang ở kỳ có quyền. |
| `expiryTime` tương lai + refunded/revoked | **Không** nếu store xác nhận revoked effective. | Refund/revoke thắng expiry cũ. |
| `expiryTime` cũ đã qua + Play grace confirmed | Có thể vẫn có quyền theo grace state/updated effective date. | Cần store-specific lifecycle, không chỉ timestamp cũ. |
| `Transaction.expirationDate` cũ qua + Apple `inGracePeriod` | Vẫn có quyền trong grace theo Apple. | Dùng status/gracePeriodExpirationDate. |
| Deferred new line chưa có expiry | Chưa cấp gói mới. | Chỉ scheduled change, không active. |
| Một transaction expired, transaction khác subscribed | Còn quyền từ transaction kia. | Aggregate all valid rights. |

### 20.4. Idempotency và sự kiện đến sai thứ tự

Ví dụ Pub/Sub gửi `CANCELED` lúc 10:00, `RESTARTED` lúc 10:05, nhưng backend nhận `RESTARTED` trước rồi `CANCELED` sau. Nếu cả hai handler gọi **latest Play Developer API** rồi cập nhật cùng snapshot verified, kết quả cuối vẫn phản ánh store hiện tại. Với Apple, một signed event cũ có thể được xác thực chữ ký nhưng đã **lỗi thời** so với renewal info mới; phải đối chiếu transaction/renewal dates/current status và versioning. **Signature valid không có nghĩa event là newest**.

### 20.5. Store API không sẵn sàng

Khi store API trả 429/5xx hoặc mạng backend chập chờn:

- Giữ **last verified record** và `verificationStale=true`, không ghi một event “expired” tự suy đoán từ lỗi network.
- Áp known boundaries: nếu một quyền có `validUntil` đã xác nhận và không có grace/recovery mới, có thể đến lúc phải reevaluate/hạn chế theo policy; không gia hạn vô hạn.
- Retry có exponential backoff/jitter và tôn trọng rate-limit.
- Client có UX “Đang xác minh trạng thái mua hàng”, cho user thử lại.
- Với tình huống có nguy cơ user bị từ chối nhầm, ưu tiên reconciliation và support flow; không tự “grant Pro 30 ngày” không có store evidence.

## 21. API app ↔ backend: current entitlement, future change và stale verification

### 21.1. Response ví dụ

~~~json
{
  "accountId": "A",
  "tier": "PRO",
  "accessUntil": "2026-05-01T00:00:00Z",
  "renewal": {
    "autoRenew": false,
    "nextPlan": null,
    "nextEffectiveAt": null
  },
  "entitlementReason": "CANCELED_BUT_VALID",
  "verification": {
    "status": "VERIFIED",
    "verifiedAt": "2026-04-20T10:00:00Z"
  },
  "revision": 42
}
~~~

Đây là **API contract giả định**, không phải Apple/Play SDK response. Client **không gửi accountId trong request để tự chọn người khác**: backend lấy account từ authenticated session, chỉ trả rights của account đó. `accessUntil` là absolute UTC time của quyền hiện tại, không phải auto-renew next payment date. Khi có `nextPlan`, đó là *scheduled/expected* theo cửa hàng, không tự hứa sẽ trở thành active nếu renewal không hoàn tất.

### 21.2. Endpoint đề xuất

| Endpoint | Nhiệm vụ | Bảo mật |
|---|---|---|
| `GET /me/entitlements` | Trả active features và status/next change. | Session auth, account-scoped caching. |
| `POST /me/billing/sync` | Yêu cầu backend reconcile các purchase references đã được gửi/bind. | Rate limit; không nhận userId khác do client chọn. |
| `POST /me/billing/claim` | Client gửi purchase reference, backend verify/bind theo policy. | Anti-replay, store/account checks; không grant từ payload client. |
| `GET /me/billing/history` | Hiển thị các record đã được verify (nếu sản phẩm hỗ trợ). | Chỉ account owner, không trả raw token/JWS/payment data. |
| Store webhook ingress | Nhận RTDN/ASSN V2. | Provider auth/signature validation, queue/dedupe. |

Không đặt `purchaseToken` trong query string GET vì proxies, CDN logs và analytics có thể lưu URL. Với claim/sync, gửi qua HTTPS request body có auth, bảo vệ telemetry, và nếu bắt buộc lưu token thì mã hóa/ACL thích hợp.

### 21.3. Client không tự grant quyền theo callback

~~~text
User taps "Nâng cấp"
  → Store purchase flow
  → app receives purchase token / signed transaction
  → backend claim + verify
  → backend computes entitlement
  → GET /me/entitlements
  → UI updates tier and feature gates
~~~

Trong offline-first app có thể cần hiển thị quyền dựa **verified StoreKit local state** để giảm độ trễ, nhưng phải giữ nhất quán với account binding/server policy. **Không** làm `onPurchaseSuccess { isPro = true }` khi chưa biết plan effective và entitlement owner.

### 21.4. Revision để chống callback đến muộn

Backend trả `revision` monotonic theo account. Nếu response với revision 42 về sau response revision 43, client không được ghi đè tier mới bằng kết quả cũ. Tuy nhiên revision chỉ bảo vệ ordering **từ backend**; nó không thay xác minh store hay server authorization. Nếu logout A, request A về khi B đang login, **không** apply revision 42 của A lên state B dù giá trị cao hơn.

### 21.5. Đồng bộ nhiều nền tảng

Nếu người dùng đăng nhập cùng account trên Android và iOS, backend có thể đồng bộ feature entitlement theo product policy. Nhưng:

- **Google Play không điều khiển auto-renew của Apple**, và ngược lại.
- Store-account khác nhau có thể tạo **hai subscriptions trả tiền**; giải thích rõ, cung cấp đường quản lý từng store, không tự gộp charges.
- Mỗi purchase phải được bind tới app account đúng và không double-grant vượt quyền.
- Các chính sách cửa hàng về thanh toán số, cross-platform access và entitlement links phải được đối chiếu với khu vực/loại app hiện hành trước phát hành.

## 22. Offline, process death và cache: không tước quyền sai, cũng không gia hạn vô hạn

### 22.1. Thiết bị có thể không nghe thấy cancellation/revocation

User có thể hủy trên thiết bị khác hoặc qua trang quản lý web, app đang offline. Nếu client chỉ dùng Boolean `isPro` local, không biết khi nào đổi. Cần:

1. Cache `tier/accessUntil/asOf/revision` của **backend verified result** hoặc StoreKit verified local records phù hợp.
2. Refresh khi app mở, quay lại foreground, purchase update, chuẩn bị tới expiry và login/logout.
3. Chặn cache A hiển thị cho B.
4. Không kéo dài `accessUntil` theo device clock.
5. Có chính sách offline grace UI được ghi rõ, **không tự nhận nó là cửa hàng đã gia hạn**.

### 22.2. Khi hết hạn trong lúc offline

~~~text
Last verified server entitlement:
  PRO until 2026-05-01T00:00:00Z

Device offline at 2026-05-01T00:05:00Z

Safe UI:
  "Chúng tôi chưa thể xác minh gia hạn.
   Một số tính năng Pro có thể tạm dừng; dữ liệu vẫn được giữ."

Not safe:
  "Pro đã tự gia hạn 30 ngày"
  vì không có transaction mới.
~~~

Nếu sản phẩm có business policy hỗ trợ offline work đã được cấp phát/đã thanh toán, cần hạn chế bằng **signed, expiring entitlement token** từ backend với TTL hợp lý, account scope và cơ chế reconciliation. Đây là chính sách app/offline capability, **không** thay được store-verified renewal. Không dựa vào clock device không đáng tin để kéo dài hết hạn.

### 22.3. Grace period của store khác offline grace do app tự tạo

**Store grace period** là một lifecycle state được Play/Apple xác nhận, thường cho giữ entitlement theo quy định. **App offline grace** là một chính sách local để hoạt động khi không thể verify, nếu có, không được gọi là “cửa hàng đã cho grace” và phải review fraud/security/UX. Không copy `gracePeriodExpirationDate` từ record khác hoặc tự đặt +3 ngày.

### 22.4. Process restart/reinstall

Sau reinstall, cờ local mất, nhưng purchase record ở store/backend có thể vẫn hợp lệ. App cần query StoreKit 2 `Transaction.currentEntitlements`/`Product.SubscriptionInfo.Status` và Play `queryPurchasesAsync` theo contract rồi **sync backend**, không bắt user mua lại chỉ vì local cache rỗng. Tuy nhiên Play account khác/Apple ID khác có thể không trả cùng purchases; hướng dẫn đăng nhập đúng store account và support, không tự cấp quyền để “chữa lỗi”.

### 22.5. Không xóa dữ liệu khi downgraded

Khi chuyển PRO → BASIC, user có thể vượt quota Basic (số báo cáo, dung lượng export). Đừng **xóa 90% báo cáo** chỉ vì tier giảm; thiết kế policy rõ như **giữ quyền đọc/tải về nhưng hạn chế tạo mới/export vượt quota** nếu phù hợp hợp đồng. Nói rõ các hành vi trước khi user chọn gói; tách entitlement gates khỏi data retention.

## 23. Account binding và chống dùng một giao dịch cho hai tài khoản

### 23.1. Vì sao device/store account và app account khác nhau?

Một điện thoại có thể đăng nhập app A rồi B nhưng Play account/Apple ID **không đổi**. StoreKit hoặc BillingClient có thể trả lại purchases vẫn thuộc cùng người thanh toán, trong khi user app đã khác. Nếu backend nhận token từ B rồi tự gắn lại entitlement A sang B, có thể gây lộ dữ liệu và chuyển quyền trái policy.

### 23.2. Một sơ đồ race

~~~text
t0  App account A mua Pro, backend bind purchase P-G-101 to A.
t1  A logout khỏi app, user login B.
t2  BillingClient trên cùng thiết bị trả P-G-101.
t3  B cố POST /me/billing/claim với token đó.

ĐÚNG:
  Verify store purchase.
  Resolve existing owner binding = A.
  Do not silently move entitlement to B.
  Show safe conflict/help/restore flow according to policy.
~~~

Không dùng `obfuscatedAccountId` (Play) hoặc `appAccountToken` (Apple) như **mật khẩu** cho phép lấy tài khoản; chúng là hints giúp ánh xạ/kiểm toán và được store hỗ trợ theo contract. Auth app, ownership rules và account merge/transfer cần quy trình riêng.

### 23.3. Token rotation/lineage khi thay gói

Google Play replacement có thể sinh token mới liên kết token cũ; backend phải cho phép **một chain cùng owner** thay vì coi mỗi token là người mua mới. Apple original transaction ID / group state hỗ trợ lịch sử; cần phân biệt transaction ID kỳ hiện tại với original ID của chain. Nếu user xóa account và tạo account mới, quyết định có thể claim/restore theo chính sách, không tự cho phép B dùng dữ liệu riêng của A.

### 23.4. Ngăn replay/forgery

- Verify token/JWS **tại store**, không tin JSON `{"productId":"pro"}` do client gửi.
- Kiểm tra package/bundle, environment, product configured trong app, store purchase status.
- Store one-owner binding với DB unique/transaction, idempotent claim.
- Rate-limit `claim` và `sync`, bảo vệ credential/token trong transit/storage.
- Không log full token/JWS hoặc đặt trong deep link.
- Không để user chỉ biết token là có thể đọc report người mua.

### 23.5. Multi-window và concurrent sessions

Một account có thể đang dùng hai thiết bị, hai scenes iPad, hoặc vừa mua trên Android vừa mở iOS. Entitlement reconciliation phải thread-safe; app dùng backend `revision` và owner check. Khi user logout giữa purchase callback, kết quả được xử lý theo immutable owner/operation intent, không tự viết vào current account khác. Notification duplicate không tạo multiple grants.

## 24. UI/UX: “Hủy gia hạn”, “Đổi gói” và “Hết quyền” phải nói đúng sự thật

### 24.1. Bốn nhãn khác nhau

| Backend verified state | UI phù hợp | UI sai |
|---|---|---|
| PRO active, renew on | “Pro đang hoạt động; dự kiến gia hạn ngày …” | “Đã thanh toán mọi kỳ tương lai.” |
| PRO active, renew off | “Đã tắt tự gia hạn. Pro còn hiệu lực đến …” | “Đã hủy: bạn không còn Pro từ hôm nay.” |
| PRO active, scheduled Basic | “Pro hiện tại; Basic dự kiến từ kỳ tiếp theo …” | “Bạn đang dùng Basic” ngay. |
| Upgrade processing/unknown | “Đang xác nhận thay đổi với cửa hàng.” | “Đã nâng cấp thành công” trước verified transaction. |
| Grace period | “Có vấn đề thanh toán; quyền tạm thời tiếp tục theo cửa hàng đến …” | “Đã thanh toán gia hạn thành công.” |
| Hold/retry without entitlement | “Quyền Pro tạm ngưng; cập nhật phương thức thanh toán.” | “Tài khoản đã bị xóa” hoặc “Bạn đã chủ động hủy.” |
| Expired | “Pro đã hết hiệu lực; dữ liệu vẫn được giữ theo chính sách.” | “Mọi báo cáo của bạn đã bị xóa.” |
| Refunded/revoked | “Quyền của giao dịch này đã bị thu hồi.” | “Hết hạn tự nhiên” nếu dữ kiện refund khác. |

### 24.2. Tên ngày phải đi kèm ý nghĩa

“Ngày 01/05” có thể là **end of entitlement**, **renewal charge date**, **scheduled downgrade effective** hoặc **end of grace**. Hiển thị nhãn cụ thể và timezone phù hợp; dùng absolute UTC backend nhưng format theo locale của user. Không dán một date vào mọi dòng “Ngày hết hạn”, vì nó có thể phản ánh ngày gia hạn khác với ngày mất quyền.

### 24.3. Hướng dẫn user tự quản lý

Android: nút quản lý thuê bao qua Google Play flow. Apple: `AppStore.showManageSubscriptions(in:)` hoặc UI quản lý App Store theo tài liệu. Không khóa user trong app hoặc làm nút “Hủy” giả. Sau khi đóng store sheet, refresh trạng thái; nếu chưa nhận thay đổi, **“Chưa xác nhận được trạng thái mới”** thay vì tự đặt cancel.

### 24.4. Accessibility và localization

Một banner “Canceled” có thể gây hiểu nhầm người dùng mất gói ngay. Dùng câu đầy đủ “Tự gia hạn đã tắt, Pro còn hiệu lực đến …”; VoiceOver/TalkBack đọc được trạng thái và ngày. Không chỉ dùng màu xanh/đỏ để biểu thị active/cancel, không dùng countdown gần đúng thay absolute time đã verified. Với app đa quốc gia, timezone/DST, tiền tệ, thuế và điều khoản store phải hiển thị đúng.

### 24.5. Không ép người dùng mua hai lần

Nếu backend đang lỗi hoặc Apple/Play vừa processing, không lập tức chuyển toàn màn thành paywall và khuyến khích user mua lại. Cho **Restore/Sync purchases** và trạng thái chờ verify, tránh charge kép. Nếu user có subscription ở store khác, thông báo quản lý tương ứng, không giả cửa hàng mới sẽ tự hủy giao dịch cũ.

## 25. Ma trận kiểm thử 48 ca: verified state và entitlement đúng thời điểm

Các ca là **bộ đề kiểm thử/expected behavior**, **không phải kết quả đã chạy**. Dùng tài khoản sandbox/test stores và backend fixture. Mỗi ca reset token/transaction/session/timeline **độc lập**, không dùng một notification từ ca khác làm đầu vào. Một PASS về UI không thay thế backend verification và một `store API accepted` không chứng minh tất cả thiết bị đã nhận push.

### 25.1. T01–T10: Google Play purchase và thay đổi gói

| Mã | Điều kiện | Kết quả đúng |
|---|---|---|
| **T01** | User chọn Pro, `launchBillingFlow` trả OK nhưng chưa có purchase. | Không cấp Pro từ flow launch; chờ verified purchase. |
| **T02** | Giao dịch ở `PurchaseState.PENDING`. | Không grant Pro mới, không ack như PURCHASED; current valid tier giữ nguyên. |
| **T03** | Purchase chuyển PURCHASED, token đã verified và đúng A. | Grant đúng line item/tier, ack purchase theo contract. |
| **T04** | Google Play `ReplacementMode.DEFERRED` Pro→Basic, token mới xuất hiện ngay. | Vẫn Pro đến effective date của old line, lưu scheduled Basic. |
| **T05** | Deferred token mới có old line expiry tương lai và new line chưa có expiry. | Không coi new line đang active, vẫn xử lý/ack token mới phù hợp. |
| **T06** | Đến mốc deferred replacement, Play xác nhận new Basic line expiry tương lai. | Chuyển Pro→Basic khi verified effective; không cấp trùng hai tiers. |
| **T07** | User upgrade Basic→Pro với immediate mode được Play áp. | Backend verify replacement và grant Pro từ effective time, không chờ Basic expiry cũ. |
| **T08** | Offer/token hết eligibility giữa lúc user chọn và launch. | Flow lỗi/cancel hợp lệ, không grant/chuyển gói theo UI selection. |
| **T09** | `linkedPurchaseToken` nối old/new instance của cùng chain. | Link lineage đúng owner, không double-count, không cấp cho B. |
| **T10** | RTDN `SUBSCRIPTION_PURCHASED` gửi lặp nhiều lần. | Idempotent backend, purchase/entitlement không bị cấp trùng; ack trạng thái đúng. |

### 25.2. T11–T20: Google Play cancellation, grace, hold, pause

| Mã | Điều kiện | Kết quả đúng |
|---|---|---|
| **T11** | User tắt auto-renew Pro 20/04, verified expiry 01/05. | Pro vẫn có tới trước 01/05, renewal=false. |
| **T12** | `SUBSCRIPTION_CANCELED` đến với `expiryTime` đã quá khứ trong account hold. | Không tự giữ Pro; xét state/expiry và revoke entitlement record đã hết. |
| **T13** | User restore/restart auto-renew trước expiry. | Giữ Pro, cập nhật auto-renew=true, không tự cộng thời gian kỳ mới. |
| **T14** | Play nhận `SUBSCRIPTION_EXPIRED` và V2 xác nhận expired. | Thu hồi quyền record hết hạn; vẫn xét các source khác. |
| **T15** | Play grace được store xác nhận sau payment failure. | Pro tiếp tục trong grace, UI có lời nhắc thanh toán. |
| **T16** | Store chuyển sang `SUBSCRIPTION_STATE_ON_HOLD`. | Pro không còn được hưởng từ record đang hold, không nhầm voluntary cancel. |
| **T17** | Hold recover, V2 xác nhận ACTIVE với expiry mới. | Khôi phục Pro và date đúng store, không giữ ngày expiry cũ. |
| **T18** | Pause scheduled nhưng chưa effective. | Pro còn trong current paid period. |
| **T19** | Pause đã effective, store state PAUSED. | Không hưởng Pro trong pause; chờ resume xác minh. |
| **T20** | User hủy installment với còn thời hạn commitment. | `pendingCancellation`/scheduled state, không hạ Pro theo monthly next date nếu cam kết dài hơn. |

### 25.3. T21–T30: Apple StoreKit 2 và Notifications V2

| Mã | Điều kiện | Kết quả đúng |
|---|---|---|
| **T21** | StoreKit purchase callback có `.unverified` transaction. | Không grant Pro; xử lý verification error an toàn. |
| **T22** | `Transaction.currentEntitlements` có verified Pro còn hiệu lực. | App refresh Pro theo đúng account/store state; backend sync riêng. |
| **T23** | Apple Pro→Basic downgrade, `autoRenewPreference=Basic`, currentProductID=Pro. | Giữ Pro trước renewal, Basic chỉ scheduled. |
| **T24** | Apple Basic→Pro upgrade immediate, transaction mới verified. | Grant Pro từ effective transaction, loại Basic superseded theo group. |
| **T25** | Apple crossgrade có khác duration/commitment. | Đọc verified effective dates/rules, không hardcode đổi vào 00:00. |
| **T26** | User tắt auto-renew nhưng state `subscribed` còn expiry tương lai. | Pro tiếp tục; UX giải thích đã tắt gia hạn nhưng còn hạn. |
| **T27** | `.inGracePeriod` và `gracePeriodExpirationDate` tương lai. | Pro vẫn được hưởng trong grace; không tắt vì billing retry flag. |
| **T28** | `.inBillingRetryPeriod` sau grace mà không còn entitlement khác. | Không cấp Pro từ transaction này, gợi ý sửa billing. |
| **T29** | `REFUND` và verified `revocationDate` đã có hiệu lực. | Thu hồi quyền ngay theo store, không đợi expiry cũ. |
| **T30** | `REVOKE` của Family Sharing nhưng user có Pro mua riêng active. | Thu hồi quyền qua sharing source, **vẫn giữ** Pro từ source mua riêng. |

### 25.4. T31–T40: Backend event stream, security và ordering

| Mã | Điều kiện | Kết quả đúng |
|---|---|---|
| **T31** | Play RTDN `RESTARTED` được xử lý trước `CANCELED` cũ. | Requery latest V2; không bị downgrade sai do arrival order. |
| **T32** | Apple `DID_CHANGE_RENEWAL_PREF` cũ tới sau `DID_RENEW` mới. | Verified current renewal/transaction thắng event cũ. |
| **T33** | Apple Server Notification có JWS signature không hợp lệ. | Reject/quarantine, không grant; log reason category không raw payload. |
| **T34** | Apple JWS hợp lệ nhưng `environment=Sandbox` đi vào production backend. | Không gán production paid entitlement. |
| **T35** | Play token hợp lệ nhưng package ID/product không thuộc app. | Reject claim, không grant Pro. |
| **T36** | A logout, B login và gửi purchase token đã bind A. | B không tự nhận entitlement A, hỗ trợ conflict/restore đúng policy. |
| **T37** | Một RTDN/webhook nhận 8 lần. | Dedupe + idempotent reconcile, không 8 quyền. |
| **T38** | Backend API gọi store bị 503/429. | Không đặt FREE tự động vì lỗi mạng; retry/mark stale và áp known boundaries. |
| **T39** | Store record Pro revoked nhưng còn verified Basic từ source khác. | Effective tier BASIC, không FREE nếu Basic hợp lệ. |
| **T40** | Backend xử lý cùng chain trên hai workers đồng thời. | Serialize/optimistic version, không stale write hoặc double-grant. |

### 25.5. T41–T48: Offline, UI, retention và tích hợp nhiều nền tảng

| Mã | Điều kiện | Kết quả đúng |
|---|---|---|
| **T41** | App offline khi đến ngày expiry theo last verified record. | Không tự kéo dài 30 ngày; UX “chưa xác minh gia hạn”, bảo toàn user data. |
| **T42** | Reinstall app, local `isPremium` mất, store/backend còn verified Pro. | Restore/sync purchases, không ép mua lại. |
| **T43** | User bấm quản lý thuê bao, sheet mở rồi đóng không thay đổi. | Không tự đặt cancellation/upgrade vì sheet đã mở. |
| **T44** | User có Pro hợp lệ từ Apple, Basic Play expired. | Backend aggregate Pro theo quyền, không FREE vì Play event expired. |
| **T45** | App hạ Pro→Basic sau expiry, có 200 reports vượt quota mới. | Không âm thầm xóa reports; read/export/create policy nhất quán. |
| **T46** | Backend và client clocks lệch 5 phút. | Quyền dựa verified UTC/server evaluation, không theo đồng hồ client tùy chỉnh. |
| **T47** | Telemetry/crash logger thử in raw purchase token/JWS. | Redact/deny logging, chỉ event type/outcome/opaque correlation. |
| **T48** | App nhận 2 entitlement responses revision 43 rồi 42 khi user vẫn A. | Không để revision 42 overwrite 43; khi đổi account kiểm tra owner trước. |

### 25.6. Tách correctness và event delivery

| Tầng | Điều cần chứng minh | Không thể kết luận |
|---|---|---|
| Unit/reducer | State mapping cancel≠expiry, deferred, grace/hold, revoked, multiple grants. | Store thật sẽ gửi event đúng thứ tự. |
| Play Billing test | New token, replacement, purchase ack, Android billing flow. | Mọi production renewal sẽ cùng timing sandbox. |
| Apple StoreKit Testing | Upgrade/downgrade, renewal status, grace/retry, refund simulation. | Server Notifications V2 và App Store Connect production đều hoàn hảo. |
| Server integration | Signed verification, account ownership, dedupe, transaction, revocation. | UI đã thể hiện đúng ngày/giờ local. |
| E2E multi-device | App/reinstall/logout/other platform access, stale callbacks. | Mọi country policy/payment method giống nhau. |
| Reliability/monitoring | Delayed/missing RTDN/ASSN, API outage, reconciliation lag. | Cửa hàng sẽ luôn gửi webhook trước expiry. |

### 25.7. Ghi chú kiểm thử sandbox thực tế

Google Play **license testers và Play Billing Lab** hỗ trợ accelerated renewals, grace/hold simulation và test payment methods, nhưng một số tính năng như pause/resubscribe có thể luôn được bật cho testers dù console production tắt. Apple StoreKit Testing trong Xcode và App Store Sandbox cũng có accelerated renewal, refund/failed billing, grace/retry và cancellation; **sandbox timing khác production** và có thể xảy ra lapse ngắn trong lúc giả lập. Không thiết lập deadline production từ khoảng 5 phút sandbox. Xem [Google Play — Test subscriptions](https://developer.android.com/google/play/billing/test/subscriptions) và [Apple — Testing at all stages](https://developer.apple.com/documentation/storekit/testing-at-all-stages-of-development-with-xcode-and-the-sandbox).

## 26. Bài thực hành: xác định quyền A ở từng mốc theo cửa hàng

### 26.1. Mô hình và quy tắc của bài

Ứng dụng thử có hai gói:

- `BASIC`: các tính năng cơ bản.
- `PRO`: cấp cao hơn Basic.
- Khi không có subscription trả phí nào được xác nhận, app dùng `FREE`.
- Quyền theo **UTC store-verified snapshots**, tính tại instant được hỏi; **tại đúng `effectiveUntil`, khoảng quyền cũ kết thúc** nếu không có state/grace/transaction mới cho quyền.
- Nếu có hai verified grants độc lập, chọn tier **cao nhất còn hiệu lực** trong các feature tương ứng; mỗi ca độc lập, không cộng quyền giữa các ca.
- `Account A` đã có Pro ở đầu kỳ; `Account B` không tự nhận quyền của A. Các token/transaction IDs đều giả.
- Server có API xác minh Google Play `purchases.subscriptionsv2.get` và Apple signed status; RTDN/ASSN V2 có thể đến trễ.

**Định nghĩa time window cho ca không nói khác:** giao dịch PRO được cửa hàng xác nhận có hiệu lực từ **2026-04-01T00:00:00Z đến trước 2026-05-01T00:00:00Z**. Chọn mốc UTC để tránh suy từ timezone thiết bị; các ca test grace/revoke sẽ **ghi đè** quy tắc khi có dữ kiện store-confirmed riêng.

### 26.2. Tình huống C1–C18 độc lập

| Ca | Dữ kiện cửa hàng xác nhận / kịch bản | Câu hỏi |
|---|---|---|
| **C1 — Play tự hủy** | Google Play state CANCELED, Pro `expiryTime=01/05 00:00Z`, auto-renew off vào **20/04 10:00Z**. | A có Pro lúc **21/04 00:00Z** không? UI nói gì? |
| **C2 — Play hết hạn** | C1 được coi là **ca riêng**, sau đó Play state EXPIRED xác nhận từ `01/05 00:00Z`, không có rights khác. | A có Pro lúc **01/05 00:00Z** không? |
| **C3 — Play deferred** | 20/04 A đổi Pro→Basic qua `ReplacementMode.DEFERRED`, token mới đã verified, old line expiry **01/05 00:00Z**, new line chưa có expiry. | Current tier và scheduled tier ngày **20/04**? Có ack token mới không? |
| **C4 — Play deferred effective** | Đến **01/05 00:00Z**, Play xác nhận old line ended/new Basic line active đến **01/06 00:00Z**. | Tier ở 01/05 00:00Z và vì sao? |
| **C5 — Play hold** | Payment failure, trước đó grace đã kết thúc, V2 tại **02/05 00:00Z** xác nhận `ON_HOLD`; không source khác. | Có Pro không? Khôi phục thế nào? |
| **C6 — Play grace** | Store xác nhận `IN_GRACE_PERIOD` còn service ở **01/05 12:00Z**, grace chưa kết thúc. | Có quyền Pro và phải nói gì với user? |
| **C7 — Play refund** | Store xác nhận Pro revoked effective **25/04 08:00Z**, dù expiry cũ là 01/05. | Tier lúc 25/04 09:00Z? |
| **C8 — Play pause scheduled** | `SUBSCRIPTION_PAUSE_SCHEDULE_CHANGED` vào 20/04, pause bắt đầu `01/05 00:00Z`. | Pro ngày 25/04? Có Pro khi `PAUSED` effective? |
| **C9 — Apple tự hủy** | `willAutoRenew=false`, `Status=.subscribed`, `Transaction.expirationDate=01/05 00:00Z`. | Có Pro tại 22/04 00:00Z? |
| **C10 — Apple downgrade** | 20/04 `currentProductID=Pro`, `autoRenewPreference=Basic`, `willAutoRenew=true`, Pro expires 01/05. | Current tier và next tier? |
| **C11 — Apple upgrade** | A đang Basic, StoreKit verified transaction Pro effective **20/04 10:00Z**, Basic bị superseded. | Tier lúc 20/04 10:01Z? |
| **C12 — Apple grace** | `Status=.inGracePeriod`, `gracePeriodExpirationDate=03/05 00:00Z`, còn hiệu lực lúc 02/05. | Pro có được tiếp tục trong grace? |
| **C13 — Apple retry** | Sau C12 nhưng là **ca trạng thái riêng**, tại **03/05 00:00Z** `Status=.inBillingRetryPeriod` không còn entitlement khác. | Có Pro không dù `isInBillingRetry=true`? |
| **C14 — Apple refund** | `Transaction.revocationDate=25/04 08:00Z`, `Status=.revoked`, expires 01/05. | Tier lúc 25/04 09:00Z? |
| **C15 — Apple Family Sharing** | Family-granted Pro bị REVOKE, nhưng A có Basic mua riêng active đến 01/06. | Tier sau revoke? |
| **C16 — RTDN sai thứ tự** | Backend nhận Play RESTARTED mới trước CANCELED cũ, latest verified Play snapshot ACTIVE Pro expiry 01/06. | Có được hạ Pro bởi event cũ không? |
| **C17 — Account switch** | A có token `P-G-101` đã bind; B login trên cùng device và gửi token này lên claim. | Có được cấp Pro cho B không? |
| **C18 — Date math** | Pro verified until **2026-05-01T00:00:00Z**, user tắt gia hạn **20/04 10:00Z**, không renew/grace. | Tính số ngày giờ còn quyền Pro tại thời điểm hủy; có được cộng thêm 30 ngày không? |

### 26.3. Yêu cầu bài làm

1. Vẽ luồng **UI → Play/StoreKit → backend verify → effective entitlements → UI**, phân biệt cancellation và refund.
2. Lập bảng **C1–C18** với `currentTier`, `nextTier`, `validUntil`, `autoRenew`, `verification evidence` và câu UI ngắn.
3. Giải thích **Google Play deferred**: vì sao token mới có thể xuất hiện ngay nhưng Pro còn quyền, và tại sao phải ack token mới theo contract.
4. Giải thích **StoreKit 2**: `currentProductID` khác `autoRenewPreference`, `willAutoRenew=false` khác `revoked`.
5. Với C18, tính số **ngày, giờ và giây** từ 20/04 10:00Z đến 01/05 00:00Z, nêu rõ end-exclusive.
6. Với C15/C16/C17, chứng minh backend không áp quyền chỉ từ một notification/transaction và không chuyển quyền A sang B.
7. Thiết kế **ít nhất 8 ca QA** có Play canceled-but-valid, deferred, hold, Apple grace/retry, refund, out-of-order notification, logout/restore.
8. Viết UX microcopy cho **đang còn quyền sau hủy**, **đang chờ đổi gói**, **đang xác minh thanh toán** và **quyền đã hết nhưng dữ liệu vẫn giữ**.
9. Đề xuất telemetry chỉ gồm **platform, event_type, verification_result, entitlement_transition, timestamp, case ID**, không log raw purchase token/JWS hoặc thông tin thẻ.

### 26.4. Trường hợp không đủ bằng chứng

Nếu trong ca khác user mới **bấm nút** đổi gói, app chỉ nhận `launchBillingFlow OK` hoặc Apple quản lý sheet đóng, **chưa có verified store state**, kết luận phải là **PendingVerification/NoConfirmedChange**, không tự chọn PRO/BASIC. Một store API tạm lỗi là **chưa xác minh được**, không bằng “đã hết quyền”; dùng last verified record với known end/owner, retry và UX rõ.

## 27. Đáp án bài thực hành: 18 timeline độc lập

### 27.1. Bảng lời giải C1–C18

| Ca | Quyền hiện tại tại mốc hỏi | Bằng chứng và lý do |
|---|---|---|
| **C1** | **PRO** tại 21/04. | Play `CANCELED` với expiry 01/05 tương lai; auto-renew off không tước quyền đã trả. |
| **C2** | **FREE** từ 01/05 00:00Z. | Play `EXPIRED` confirmed, không có source khác; old interval end-exclusive. |
| **C3** | **PRO**, `nextPlan=BASIC`, còn Pro đến 01/05. | Play DEFERRED new token đã có nhưng old line còn effective; xử lý ack token mới nếu `PURCHASED`/cần ack. |
| **C4** | **BASIC** từ 01/05 00:00Z, valid đến trước 01/06. | Verified Play line mới effective, old line ended. |
| **C5** | **FREE** từ record này. | Play `ON_HOLD`, grace đã hết, không source khác; có thể recover sau khi payment được xử lý và V2 ACTIVE. |
| **C6** | **PRO** tại 01/05 12:00Z. | Play `IN_GRACE_PERIOD` được xác nhận; giải thích payment issue/grace, không nói đã charge thành công. |
| **C7** | **FREE** tại 25/04 09:00Z. | Verified revoke effective 25/04 08:00Z thắng old expiry 01/05. |
| **C8** | **PRO** 25/04; **không PRO** khi `PAUSED` có hiệu lực từ 01/05. | Scheduled pause khác actual paused state; chờ verified recovery. |
| **C9** | **PRO** tại 22/04. | Apple state subscribed/transaction still valid; `willAutoRenew=false` là preference. |
| **C10** | **PRO**, `nextPlan=BASIC` dự kiến ở renewal 01/05. | `currentProductID=Pro`, `autoRenewPreference=Basic`; chưa có Basic effective. |
| **C11** | **PRO** tại 20/04 10:01Z. | Apple verified immediate upgrade transaction effective 10:00Z; Basic superseded. |
| **C12** | **PRO** trong grace ngày 02/05. | Apple `.inGracePeriod`, grace end 03/05; chưa hết quyền. |
| **C13** | **FREE** từ record đang retry tại 03/05 00:00Z. | `.inBillingRetryPeriod` không entitlement khác dù `isInBillingRetry=true`. |
| **C14** | **FREE** lúc 25/04 09:00Z. | Apple `.revoked`/`revocationDate` effective 08:00Z. |
| **C15** | **BASIC**. | Family-granted PRO đã REVOKE, nhưng Basic mua riêng active đến 01/06. |
| **C16** | **PRO**, renewal enabled theo verified ACTIVE snapshot. | Không áp `CANCELED` cũ chỉ vì event về trễ; truy vấn latest Play V2. |
| **C17** | B **không được cấp PRO** từ token A. | Account A đã bind; cùng thiết bị/Play account không là bằng chứng chuyển quyền. |
| **C18** | Pro thêm **10 ngày 14 giờ**, hết từ 01/05 00:00Z; không tự cộng tháng. | 20/04 10:00Z → 01/05 00:00Z. |

### 27.2. C18: phép tính thời gian còn quyền

Từ **2026-04-20T10:00:00Z** đến **2026-05-01T00:00:00Z**:

\[
L = 10\ \text{ngày}+14\ \text{giờ}
  = 10\times24+14=254\ \text{giờ}
\]

\[
L = 10\times86\,400+14\times3\,600
  = \boxed{914\,400\ \text{giây}}
\]

Quyền PRO tồn tại trong khoảng **[2026-04-01T00:00:00Z, 2026-05-01T00:00:00Z)** theo dữ kiện bài; dấu ngoặc đóng/mở dùng để biểu diễn **end-exclusive**. Khi user hủy ngày 20/04, **không** lấy số 10 ngày 14 giờ còn lại rồi cộng vào ngày 01/05; đó chính là phần quyền **đã nằm trong current period**. Nếu cửa hàng xác nhận renewal/recovery/deferral mới, mốc expiry sẽ thay đổi theo store, không phải phép cộng thủ công.

### 27.3. C3/C4: trình tự deferred Play

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant APP as Android
    participant P as Google Play
    participant BE as Backend
    U->>APP: Đổi Pro -> Basic 20/04
    APP->>P: ReplacementMode.DEFERRED
    P-->>APP: Token mới P-G-NEW
    APP->>BE: Claim token mới (auth A)
    BE->>P: subscriptionsv2.get + verify
    P-->>BE: Old PRO line expiry 01/05, new BASIC pending
    BE->>BE: Link tokens + acknowledge + keep PRO
    BE-->>APP: PRO now; BASIC next
    P-->>BE: Verified renewed BASIC effective 01/05
    BE->>P: Requery latest V2
    P-->>BE: BASIC line active until 01/06
    BE-->>APP: BASIC now
~~~

Không gọi `BASIC` là active ngay 20/04 chỉ vì new token đã xuất hiện. Đồng thời **đừng bỏ qua token mới** với lý do quyền Basic chưa bắt đầu; verify, bind, acknowledge theo store contract. Nếu Play trả lỗi/replacement pending/không có transaction hợp lệ, không áp transition tự suy.

### 27.4. C10/C11: Apple current vs next

| Tình huống | `currentProductID`/current verified transaction | `autoRenewPreference` | Tier |
|---|---|---|---|
| C10, downgrade scheduled | Pro đến 01/05 | Basic | Pro hiện tại, Basic dự kiến. |
| C11, upgrade verified immediate | Pro transaction từ 20/04 10:00Z | Phụ thuộc renewal plan hiện tại | Pro từ effective upgrade. |

Với C10, App Store có thể chuyển Basic khi renewal thành công; nếu user hủy auto-renew hoặc payment issue trước đó, **không bắt buộc** có Basic vào ngày 01/05. Với C11, transaction Pro mới chính là bằng chứng đổi ngay, không cần đợi hết Basic cũ.

### 27.5. C5/C6/C12/C13: quyền trong quá trình thanh toán gặp lỗi

~~~text
PLAY:
  Verified IN_GRACE_PERIOD  => PRO stays.
  Verified ON_HOLD         => PRO suspended (unless other grant).
  Verified RECOVERED ACTIVE=> PRO returns with new verified expiry.

APPLE:
  Verified .inGracePeriod        => PRO stays.
  Verified .inBillingRetryPeriod => no PRO from this subscription.
  Verified .subscribed recovered => PRO returns if transaction valid.
~~~

Không dùng `isInBillingRetry`/`SUBSCRIPTION_CANCELED` như một phép toán Boolean chung. Phải xét đúng status và effective service period.

### 27.6. C15/C16/C17: ba bất biến của backend

1. **Multiple grants:** Family Sharing Pro bị revoked không làm mất Basic còn valid từ mua riêng.
2. **Out-of-order delivery:** RTDN `CANCELED` cũ không thay verified ACTIVE snapshot mới hơn; reconciliation phải idempotent/current-aware.
3. **One purchase/one authorized ownership:** B không được claim token đã bind A nếu chưa qua transfer policy hợp lệ; không dùng purchase token làm credential cho báo cáo A.

### 27.7. Microcopy

| Trạng thái | Câu gợi ý |
|---|---|
| Hủy nhưng còn hạn | “Bạn đã tắt tự gia hạn. Pro còn hiệu lực đến 01/05/2026 theo trạng thái cửa hàng đã xác nhận.” |
| Đổi gói chờ | “Bạn vẫn dùng Pro. Basic dự kiến bắt đầu ở kỳ gia hạn tiếp theo, sau khi cửa hàng xác nhận.” |
| Đang xác minh | “Đang kiểm tra thay đổi thuê bao với cửa hàng. Quyền đã được xác nhận trước đó vẫn được giữ trong thời hạn hợp lệ.” |
| Grace | “Cửa hàng đang xử lý vấn đề thanh toán. Quyền Pro tiếp tục trong thời gian gia hạn đã xác nhận.” |
| Hold / Retry | “Quyền Pro đang tạm ngưng do vấn đề thanh toán. Bạn có thể kiểm tra thanh toán trong cửa hàng.” |
| Hết quyền | “Pro đã hết hiệu lực. Báo cáo của bạn vẫn được giữ theo chính sách dữ liệu; bạn có thể xem các tính năng hiện còn.” |
| Refund/revoked | “Cửa hàng đã xác nhận giao dịch bị hoàn tiền hoặc thu hồi; quyền tương ứng đã thay đổi.” |

Các câu này chỉ đúng khi backend có verified evidence; nếu không, dùng “Chưa thể xác minh…” và không bịa một ngày. Ngày hiển thị theo locale/timezone và phải ghi rõ **đến trước mốc UTC nào** ở phần technical detail khi cần support.

## 28. Test harness: verified snapshots, reducer và đồng hồ giả

### 28.1. Dữ liệu test giả tách khỏi store credentials

~~~typescript
type TestGrant = {
  source: "PLAY" | "APP_STORE";
  accountId: string;
  productTier: "BASIC" | "PRO";
  activeFromMs: number;
  activeUntilMs: number;
  allowedByVerifiedState: boolean;
  revokedAtMs?: number;
};

const at = (utc: string): number =>
  Date.parse(utc);

const proCanceledButValid: TestGrant = {
  source: "PLAY",
  accountId: "A",
  productTier: "PRO",
  activeFromMs: at("2026-04-01T00:00:00Z"),
  activeUntilMs: at("2026-05-01T00:00:00Z"),
  allowedByVerifiedState: true
};
~~~

**Lưu ý:** `allowedByVerifiedState=true` ở đây là **kết quả đã được fake store verifier xác minh trong fixture**, không phải field client được phép gửi. Trong production, backend chỉ tính giá trị đó sau verified state mapping/ownership.

### 28.2. Pure entitlement reducer (minh họa)

~~~typescript
const RANK = { FREE: 0, BASIC: 1, PRO: 2 } as const;
type Tier = keyof typeof RANK;

function tierForAccountAt(
  accountId: string,
  nowMs: number,
  grants: TestGrant[]
): Tier {
  const valid = grants.filter(g =>
    g.accountId === accountId &&
    g.allowedByVerifiedState &&
    nowMs >= g.activeFromMs &&
    nowMs < g.activeUntilMs &&
    (g.revokedAtMs === undefined ||
     nowMs < g.revokedAtMs)
  );
  if (valid.some(g => g.productTier === "PRO")) return "PRO";
  if (valid.some(g => g.productTier === "BASIC")) return "BASIC";
  return "FREE";
}
~~~

Code chỉ giải **một feature-tier rank** và **interval đã verified**. Không thể đưa trực tiếp Play `subscriptionState` hay Apple `RenewalState` vào `allowedByVerifiedState` từ request body. Grace có thể yêu cầu effectiveUntil khác expiry cũ, paused/hold có serviceAllowed=false; add-ons/multiseat có feature composition phức tạp hơn. Source truth là verified backend store records.

### 28.3. Unit tests cho cancel, expiry và refund

~~~typescript
const grants = [proCanceledButValid];

if (tierForAccountAt(
  "A", at("2026-04-20T10:00:00Z"), grants
) !== "PRO") throw new Error("Cancel must retain paid entitlement");

if (tierForAccountAt(
  "A", at("2026-05-01T00:00:00Z"), grants
) !== "FREE") throw new Error("Expiry boundary is exclusive");

const revoked = [{
  ...proCanceledButValid,
  revokedAtMs: at("2026-04-25T08:00:00Z")
}];

if (tierForAccountAt(
  "A", at("2026-04-25T09:00:00Z"), revoked
) !== "FREE") throw new Error("Revocation effective before expiry");

if (tierForAccountAt(
  "B", at("2026-04-20T10:00:00Z"), grants
) !== "FREE") throw new Error("Cross-account leak");
~~~

Đây là **test giả** không có store secrets, thích hợp chứng minh interval math/owner guard. Nó **không** chứng minh giao dịch Google/Apple thực, không bao phủ all Apple statuses hay replacement line items. Test adapter verification riêng phải đưa chính xác `IN_GRACE_PERIOD`, `ON_HOLD`, `.inBillingRetryPeriod`, `revocationDate` vào reducer.

### 28.4. Unit tests deferred vs immediate

~~~typescript
const deferred = [
  {
    source: "PLAY" as const,
    accountId: "A",
    productTier: "PRO" as const,
    activeFromMs: at("2026-04-01T00:00:00Z"),
    activeUntilMs: at("2026-05-01T00:00:00Z"),
    allowedByVerifiedState: true
  },
  {
    source: "PLAY" as const,
    accountId: "A",
    productTier: "BASIC" as const,
    activeFromMs: at("2026-05-01T00:00:00Z"),
    activeUntilMs: at("2026-06-01T00:00:00Z"),
    allowedByVerifiedState: true
  }
];

// Phía trên giả định store đã xác nhận cả hai intervals
// tại những mốc tương ứng, KHÔNG phải tự tạo Basic ngay
// khi new purchase token xuất hiện.
if (tierForAccountAt(
  "A", at("2026-04-20T10:00:00Z"), deferred
) !== "PRO") throw new Error("Deferred changed too early");

if (tierForAccountAt(
  "A", at("2026-05-01T00:00:00Z"), deferred
) !== "BASIC") throw new Error("Deferred did not switch");
~~~

Ở **bản production**, đừng materialize `BASIC` như một verified grant có hiệu lực trong tương lai **chỉ từ scheduled preference** nếu renewal chưa được store xác nhận. Ví dụ trên mô phỏng **ca C4 đã có store verification về hiệu lực mới**, không mô tả C3 còn pending.

### 28.5. Bài test event ordering

~~~text
Fixture:
  10:00 store state = CANCELED, Pro expiry 01/05
  10:05 store state = RESTARTED/ACTIVE, Pro expiry 01/05

Delivery order:
  handler receives RESTARTED first
  handler receives CANCELED second

Backend behavior:
  each event triggers latest store query
  reconcile writes verified ACTIVE snapshot
  final autoRenew=true
  tier=PRO, no double grant
~~~

Nếu test này chỉ đưa **event name** vào reducer và mong event name “mới nhất” được xác định bằng arrival sequence, test design đã sai. Cần fake store gateway trả **latest verified snapshot** và kiểm tra optimistic version/transaction update.

### 28.6. End-to-end sandbox và fixture

1. Play license tester đổi gói `DEFERRED`: capture token mới (bảo vệ), V2 line items trước và sau renewal; xác minh ack/tier.
2. Play license tester hủy/restore, billing failures bằng Play Billing Lab; capture RTDN → get lifecycle state.
3. Apple StoreKit config: upgrade/downgrade/disable auto-renew, billing retry/grace và refund; capture verified statuses.
4. Apple Sandbox: xác minh ASSN V2 và App Store Server API cùng account/group; không dùng Xcode-only kết quả để chứng minh server notification path.
5. Backend fake gateway: out-of-order, duplicate, 429/503, revoked, sandbox production mismatch, account switch.
6. Client UI: offline expiry, reinstall, wrong store account, account A→B, responses đảo thứ tự, data retention khi downgrade.

### 28.7. Telemetry an toàn

~~~text
case_code,platform,store_event,verification,transition,latency_ms
T04,play,DEFERRED_VERIFIED,valid,PRO_TO_BASIC_SCHEDULED,104
T11,play,CANCELED,valid,RENEW_OFF_PRO_REMAINS,152
T27,apple,GRACE,valid,PRO_RETAINS,211
T29,apple,REFUND,valid,PRO_REVOKED,98
T31,play,OUT_OF_ORDER,valid,NO_STALE_OVERWRITE,301
T38,play,STORE_UNAVAILABLE,retryable,NO_FORCED_FREE,1000
~~~

Các giá trị và thời gian chỉ là **dữ liệu giả lập**. Không log raw `purchaseToken`, signed JWS, payment method, user email, store account identifier hay thông tin thẻ; dùng internal opaque correlation ID có retention/ACL khi cần điều tra.

## 29. Các anti-pattern gây tước quyền sai hoặc cấp quyền quá hạn

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Nút `Hủy tự gia hạn` lập tức đặt `isPro=false`. | User mất quyền kỳ đã thanh toán. | Store-verified cancellation + `effectiveUntil`. |
| `autoRenewEnabled=false` hoặc `willAutoRenew=false` được coi như expired. | Hạ gói sớm. | Tách renewal intent và current entitlement. |
| Chỉ xem `expiryTime`, bỏ revocation. | Refund/chargeback vẫn dùng Pro. | Verified revoke/transaction revocationDate thắng expiry cũ. |
| Chỉ xem `expiryTime`, bỏ grace. | Người dùng bị khóa trong grace được store cho phép. | Map grace status và grace end chính xác. |
| Cấp Pro vì `isInBillingRetry=true` của Apple. | Cấp quyền ngoài grace. | Apple `inBillingRetryPeriod` không tự entitlement. |
| Play `ON_HOLD` vẫn Pro vì “đang cố thu tiền”. | Tiếp tục quyền khi store đã hold. | Thu hồi tạm quyền record, recover khi ACTIVE verified. |
| Play pause schedule được coi pause effective. | Mất quyền trước khi kỳ hiện tại kết thúc. | Phân biệt `PAUSE_SCHEDULE_CHANGED` và `PAUSED`. |
| `ReplacementMode.DEFERRED` có token mới nên ngay lập tức hạ Pro→Basic. | Hạ quyền trước kỳ đã trả. | Check old active line/deferred replacement. |
| Token mới DEFERRED chưa có gói mới effective nên bỏ qua ack. | Purchase có thể bị refund vì không ack đúng. | Verify/bind/ack token mới theo contract. |
| Dùng deprecated `ProrationMode.DEFERRED` tutorial cũ như API chuẩn mới. | Token/lineage behavior sai. | `ReplacementMode` phù hợp và SubscriptionsV2. |
| Google Play `linkedPurchaseToken` không được xử lý. | Double grant, gắn sai account. | Chain token ownership và dedupe. |
| Play `SUBSCRIPTION_CANCELED` luôn nghĩa “còn tới tương lai”. | Hold cancel có expiry quá khứ. | Query V2 state và expiry actual. |
| Play installment cancellation coi giống monthly cancel. | Mất quyền trước commitment end. | Xem `pendingCancellation` và commitment contract. |
| Prepaid autoRenew=false bị coi user chủ động cancel. | UX sai và tính ngày sai. | Xem base plan type, prepaid expiry/top-up. |
| Server tự cộng 30 ngày từ `SUBSCRIPTION_RENEWED` nhận được. | Timing/term sai, lố quyền. | Dùng verified expiryTime mới. |
| Store events được xử lý theo arrival order. | RTDN cũ ghi đè state mới. | Requery latest snapshot + version/idempotency. |
| Một RTDN `CANCELED` được dùng làm snapshot không cần Play API. | Không biết expiry/hold/plan details. | `purchases.subscriptionsv2.get`. |
| Dùng `orderId` Play làm unique purchase key. | Một số giao dịch không có orderId. | Purchase token/verified lineage. |
| `BillingResult.OK` launch flow = đã mua. | Cấp quyền cho canceled/pending purchase. | Purchase state + backend verify. |
| `PurchaseState.PENDING` được ack/grant. | Chưa thanh toán vẫn có quyền. | Đợi PURCHASED/verified ack. |
| Mỗi renewal Play đòi ack lại như token mới. | Logic xử lý sai/requests thừa. | Ack new purchase token theo contract, renewals khác. |
| Store API trả 503 → tự đặt FREE. | Khóa user vì lỗi hệ thống. | Last verified snapshot/known expiry, retry và status stale. |
| Store API lỗi → tự cấp 30 ngày Pro mới. | Cấp quyền không có chứng cứ store. | Bounded offline policy, không tự renew. |
| Dùng đồng hồ client để kéo dài expiry. | Time spoofing/không nhất quán. | Trusted UTC/store dates, server as-of. |
| Apple `autoRenewPreference=Basic` được coi Basic active. | Hạ quyền trước renewal. | `currentProductID` và verified transaction. |
| Apple upgrade immediate bị đợi Basic expiry cũ. | User thanh toán nâng cấp nhưng bị giữ Basic. | Verify Pro transaction/effective new period. |
| Apple downgrade luôn vào tháng sau dù đang 12-month commitment. | Mô tả thời điểm quyền sai. | Xem group/commitment/billing plan rules. |
| Apple `DID_CHANGE_RENEWAL_STATUS/AUTO_RENEW_DISABLED` = revoke. | Mất entitlement còn hạn. | Giữ subscribed đến expiry. |
| Apple `DID_FAIL_TO_RENEW` được coi ngay lập tức hết Pro. | Bỏ qua grace. | Xem `inGracePeriod`/grace date. |
| Apple `Transaction.currentEntitlements` được coi có mọi renewal preference. | Không biết scheduled downgrade/cancellation. | Đọc `SubscriptionInfo.Status/RenewalInfo`. |
| Chỉ Base64 decode Apple JWS mà không verify signature. | Giả mạo transaction/notification. | Apple verifier/trust chain + environment/bundle. |
| Valid signed Apple notification cũ được coi newest. | Stale downgrade/revoke. | Ordering/current status server API. |
| Nhận Apple sandbox event nhưng cấp production tier. | Entitlement bị giả. | Verify environment và app identity. |
| Transaction revoked không còn trong currentEntitlements nên auto xóa toàn dữ liệu. | Mất dữ liệu do downgrade/refund. | Entitlement gate riêng từ data-retention policy. |
| Apple Family Sharing revoke đặt toàn account FREE. | Xóa quyền mua riêng còn active. | Aggregate all verified status sources. |
| Một originalTransactionId = mọi status trong app. | Bỏ qua group/multiseat/other entitlement. | Theo group/lineage và các grants. |
| Token Play thuộc A được B claim vì cùng máy. | Cross-account entitlement leak. | Immutable account binding và transfer policy. |
| App cached `isPremium` trong UserDefaults/Preferences vĩnh viễn. | Không phản ánh refund/expire/logout. | Refresh, bounded verified cache, account scope. |
| Reinstall xóa cờ Pro → ép user mua lại. | Double billing, support tickets. | Restore query purchases/server verification. |
| Hai store subscriptions được tự hủy chéo. | App tuyên bố thao tác không kiểm soát. | Quản lý từng store, cảnh báo double billing. |
| On-hold UI ghi “user đã hủy”. | Sai nguyên nhân và gây hiểu nhầm. | “Vấn đề thanh toán; quyền đang tạm ngưng”. |
| “Đã mở quản lý thuê bao” được coi “đã hủy”. | Dữ liệu backend sai. | Reverify khi user quay lại. |
| `accessUntil` lấy từ ngày user bấm cancel cộng 30 ngày. | Thừa hoặc thiếu quyền. | Lấy expiry store-confirmed. |
| Stale response revision 42 ghi đè revision 43. | Gói cũ sống lại. | Monotonic revision + account guard. |
| Một subscription expired đóng mọi feature dù có add-ons/rights khác. | Tước quyền hợp lệ. | Aggregate by product/source/feature. |
| Downgrade Basic xóa tất cả reports vượt quota. | Mất dữ liệu người dùng không mong đợi. | Graceful limitations/read-only/export policy. |
| Log full Play token/Apple JWS ở HTTP URL. | Lộ purchase identifiers và khả năng replay. | Body HTTPS, encrypted storage, redaction. |
| Chỉ test “mua mới thành công”. | Bỏ sót cancel, refund, grace, hold, restore và deferred. | Full lifecycle matrix. |
| Sandbox renewal 5 phút được coi production SLA. | Deadline sản phẩm sai. | Phân biệt accelerated test và production periods. |
| Cứ nhận push là coi app đã refresh quyền. | Delivery không bảo đảm, cache stale. | Foreground/background reconciliation và backend revision. |

## 30. Checklist release: quyền gói, renewal và trạng thái cửa hàng

### 30.1. Domain và dữ liệu

- [ ] Định nghĩa current tier, renewal preference, next plan, effective time, verification state riêng.
- [ ] Có diagram cancellation vs expiry vs refund vs grace/hold/retry/pause.
- [ ] UI không đặt `isPro=false` chỉ vì user bấm hủy.
- [ ] Quyền Pro còn đến verified paid end nếu cancel non-revoked.
- [ ] Có rule rõ cho current/product next plan và các commitment terms.
- [ ] Không áp scheduled change thành current tier trước store-confirmed effective time.
- [ ] Purchase token/transaction IDs được bảo vệ, không là authorization cho report.
- [ ] Feature grants tách business record retention/quota.
- [ ] Multiple verified purchases và Family Sharing/add-ons được tổng hợp đúng.
- [ ] Timezone UI rõ, expiry server UTC, end-exclusive rule nhất quán.

### 30.2. Google Play

- [ ] Product/base plan/offer catalog mapping server-side, không tin productId client.
- [ ] Play Billing Library và Developer API versions đúng release, không dùng legacy ProrationMode tùy tiện.
- [ ] Purchase listener và `queryPurchasesAsync` xử lý PURCHASED/PENDING/USER_CANCELED.
- [ ] `launchBillingFlow OK` không tự grant.
- [ ] `ReplacementMode.DEFERRED` có new token ngay nhưng old entitlement còn effective.
- [ ] Backend parse `SubscriptionPurchaseV2.lineItems` và `deferredItemReplacement` theo API hiện hành.
- [ ] Token lineage/`linkedPurchaseToken` không double-count/cross-account.
- [ ] Verify package/product/subscriptionState/expiryTime trước entitlement.
- [ ] Ack mọi new purchase token cần ack theo store contract, kể cả deferred replacement.
- [ ] Cancel state với future expiry giữ quyền; cancel trong hold với past expiry không.
- [ ] Installment/pending cancellation và prepaid semantics không bị gộp vào auto-renew.
- [ ] Grace giữ quyền; ON_HOLD và PAUSED effective thì không.
- [ ] RECOVERED/RESTARTED/ReSUBSCRIBE làm thay đổi quyền theo verified state.
- [ ] REVOKED/EXPIRED thu hồi đúng record, không xóa rights khác.
- [ ] RTDN Pub/Sub trigger requery, có dedupe/out-of-order/retry.
- [ ] Play Billing Lab và license testers chạy upgrade/downgrade/cancel/hold/pause/recovery.

### 30.3. Apple App Store

- [ ] StoreKit 2 verified transactions/statuses trước quyền.
- [ ] Subscription group levels/durations/commitment rules được cấu hình và mapping đúng.
- [ ] `currentProductID` phân biệt `autoRenewPreference` và `willAutoRenew`.
- [ ] Scheduled downgrade giữ current tier cho tới effective renewal.
- [ ] Upgrade immediate áp transaction mới và không double grant old one.
- [ ] `Transaction.currentEntitlements`/`Transaction.updates` có lifecycle handling và finish policy.
- [ ] `.subscribed`, `.inGracePeriod` là service-entitled theo verified conditions.
- [ ] `.inBillingRetryPeriod`, `.expired` và `.revoked` không tự grant từ record đó.
- [ ] `gracePeriodExpirationDate` được lưu/đọc đúng; payment issue UX trung thực.
- [ ] Refund request không đồng nghĩa completed refund; verify revocation evidence.
- [ ] App Store manage subscription sheet mở đúng UIWindowScene, không tự cập nhật khi chỉ open/close.
- [ ] ASSN V2 signedPayload/JWS verification và current server API reconciliation.
- [ ] Verify bundle/environment/group/product và account linkage trước grant.
- [ ] Family Sharing, multiseat và duplicate subscription sources không bị tước nhầm.
- [ ] StoreKit Testing trong Xcode + Sandbox có upgrade/downgrade/grace/retry/refund/expiration.

### 30.4. Backend, bảo mật và sync

- [ ] Backend có `GET /me/entitlements` trả account-scoped current/next/effective/verification fields.
- [ ] Store credentials ở server secret manager; không bundle key API trong APK/IPA.
- [ ] Play tokens qua backend store verify; Apple JWS verify signature/cert/claims.
- [ ] Mua mới/restore/RTDN/ASSN/near-expiry đều có reconciliation path.
- [ ] Idempotency/dedupe/lineage lock và out-of-order processing.
- [ ] Server downtime không tự đặt FREE, cũng không gia hạn vô hạn.
- [ ] Last-verified cache có TTL/offline policy, không dựa device clock làm nguồn thực.
- [ ] Account A purchase không tự bind cho B trên thiết bị chung.
- [ ] Environment sandbox/prod phân tách cứng.
- [ ] Backend responds monotonic revision, client không apply stale version.
- [ ] Retention và logs không chứa token/JWS/payment info; metrics tối thiểu.
- [ ] Rate limit/fraud/ownership tests cho endpoint claim/sync.
- [ ] Data khi downgrade không bị xóa tự động trái UX/retention policy.
- [ ] Paid feature gates kiểm tra **server-side** trên APIs quan trọng, không chỉ ẩn nút UI.

### 30.5. UX, support và policy

- [ ] Giao diện nói rõ “Tự gia hạn đã tắt nhưng còn quyền đến …”.
- [ ] Scheduled downgrade/upgrade có current và next tier riêng.
- [ ] Payment pending, grace, hold, retry, expired, refund mỗi trạng thái có microcopy chính xác.
- [ ] Có nút Manage/Restore/Sync purchases không dụ mua lại ngay khi API lỗi.
- [ ] Không hứa cửa hàng chắc chắn thu phí/hoàn tiền khi chưa xác nhận.
- [ ] Ngày renewal, current expiry, grace end và effective next change được gắn nhãn đúng.
- [ ] Display currency/price/legal disclosures theo cửa hàng/khu vực, không dùng giá hardcoded sai.
- [ ] Refund/revoked và store disputes có support/audit path.
- [ ] Play/App Store payment policies mới nhất được kiểm tra cho digital goods/region/app type.
- [ ] Không điều khiển cancellation của Play từ iOS hoặc ngược lại.
- [ ] Accessibility: trạng thái qua text, không chỉ màu; đọc thời điểm rõ.

### 30.6. Test evidence

- [ ] Cả 48 ca kế hoạch hoặc bộ tương đương được mapping vào QA tickets.
- [ ] Có snapshot verified source fields, app account, revision, time và expected tier.
- [ ] Có test exact expiry boundary, cancel-before-expiry, grace end và refund-before-expiry.
- [ ] Có Play DEFERRED new token/old line và Apple current-vs-next preference.
- [ ] Có restore/restart, account switch, sandbox-prod mismatch và multi-source entitlements.
- [ ] Có duplicate/out-of-order webhook và store API 429/503.
- [ ] Có device offline/clock skew/reinstall/multi-device.
- [ ] Có logs redaction, security scanning/permissions và user data preservation.
- [ ] Không dùng real production purchases/credit cards để kiểm thử nếu sandbox fixture đủ.
- [ ] Ghi rõ **giả lập** khác **đã xác nhận bằng cửa hàng**, không dùng test timings làm production SLA.

## 31. Câu hỏi tự kiểm tra và đáp án

### 31.1. Câu hỏi

**Câu 1.** Vì sao nút “Hủy tự gia hạn” không được hạ quyền Pro ngay khi user bấm?

**Câu 2.** Phân biệt purchase intent, verified transaction, renewal preference và current entitlement.

**Câu 3.** Một snapshot `autoRenew=false`, `expiryTime` còn tương lai nói điều gì?

**Câu 4.** Refund/revocation khác voluntary cancel như thế nào đối với thời điểm mất quyền?

**Câu 5.** `t_request`, `t_effective` và `t_observed` có thể khác nhau vì sao?

**Câu 6.** Những thành phần chính của Google Play subscription product model là gì?

**Câu 7.** `ReplacementMode.DEFERRED` Pro→Basic trên Google Play ảnh hưởng quyền hiện tại ra sao?

**Câu 8.** Vì sao new purchase token ở Google Play deferred chưa có nghĩa Basic đã effective?

**Câu 9.** Với Google Play DEFERRED token mới, khi nào cần acknowledge?

**Câu 10.** Tại sao không dùng `ProrationMode.DEFERRED` từ tutorial cũ làm quy tắc mới?

**Câu 11.** Vì sao backend phải gọi `purchases.subscriptionsv2.get` sau RTDN?

**Câu 12.** Một `SUBSCRIPTION_CANCELED` trên Play luôn còn quyền đến một ngày trong tương lai không?

**Câu 13.** Google Play grace và account hold khác nhau về entitlement thế nào?

**Câu 14.** Scheduled pause khác `SUBSCRIPTION_STATE_PAUSED` thế nào?

**Câu 15.** Installment subscription có thể hủy nhưng vẫn active do điều kiện gì?

**Câu 16.** Prepaid plan `autoRenew=false` có đủ chứng minh user đã chọn hủy không?

**Câu 17.** `currentProductID` và `autoRenewPreference` trong StoreKit 2 khác gì?

**Câu 18.** Quy tắc chung về Apple upgrade, downgrade và crossgrade trong subscription group?

**Câu 19.** StoreKit 2 `.subscribed`, `.inGracePeriod` và `.inBillingRetryPeriod` khác nhau về entitlement?

**Câu 20.** Apple `isInBillingRetry=true` có đủ để tiếp tục Pro không?

**Câu 21.** Apple `DID_CHANGE_RENEWAL_STATUS/AUTO_RENEW_DISABLED` có phải refund không?

**Câu 22.** Apple `Transaction.currentEntitlements` khác `SubscriptionInfo.Status/RenewalInfo` ở mục đích nào?

**Câu 23.** Tại sao backend cần verify Apple JWS certificate/signature và environment?

**Câu 24.** Một App Store Server Notification V2 được ký hợp lệ nhưng gửi trễ có thể làm hạ tier sai không? Phòng thế nào?

**Câu 25.** Khi Apple Family Sharing Pro bị REVOKE nhưng user có Basic mua riêng, kết quả nên thế nào?

**Câu 26.** User B login trên cùng máy A và gửi purchase token của A, backend có nên cấp Pro cho B không?

**Câu 27.** Khi store API bị lỗi 503, vì sao không nên tự đặt FREE hoặc tự kéo dài Pro 30 ngày?

**Câu 28.** User hủy Pro vào 20/04/2026 lúc 10:00Z, validUntil 01/05/2026 lúc 00:00Z. Còn bao lâu?

**Câu 29.** Một event `SUBSCRIPTION_EXPIRED` đến cho Play nhưng còn Apple Pro verified trên cùng app account. Có được hạ Free không?

**Câu 30.** Nêu ba trạng thái UI cần phân biệt và năm loại dữ liệu không được ghi vào telemetry billing phổ thông.

### 31.2. Đáp án gợi ý

1. Hủy tự gia hạn thường dừng kỳ thanh toán tương lai; kỳ đã thanh toán vẫn có quyền đến verified expiry nếu không bị revoke/hold. Cần đọc store state.
2. Purchase intent là hành động user; verified transaction là sự kiện store xác nhận; renewal preference là kế hoạch kỳ sau; current entitlement là quyền service thực tại một thời điểm theo data store verified.
3. Đang có quyền đến expiry nếu lifecycle state phù hợp; không tự thu tiền ở kỳ sau, UI phải nói “còn hiệu lực đến…” thay vì “đã hết”.
4. Cancel thường vẫn hưởng current period; refund/revoke xác nhận có thể chấm dứt quyền **trước expiry cũ**, tùy effective revocation.
5. User bấm trước, store có thể áp ngay/ở renewal, RTDN/webhook có thể giao trễ, backend chỉ nhận sau đó.
6. Subscription product, base plan, offer/offer token, purchase token và `SubscriptionPurchaseV2.lineItems` với states/expiry.
7. Gói Pro cũ giữ đến khi hết hiệu lực; Basic được đánh dấu scheduled, không current.
8. Google Play `queryPurchasesAsync` có thể trả token mới ngay; V2 vẫn có old Pro line với expiry tương lai và new Basic line chưa bắt đầu/không có expiry.
9. Khi token mới đã là purchase hợp lệ cần acknowledge theo Play contract/deadline, kể cả target tier deferred; không ack `PENDING`.
10. `ProrationMode.DEFERRED` deprecated và có behavior surfacing token khác `ReplacementMode.DEFERRED`; cần SDK/API version hiện hành.
11. RTDN chỉ là trigger, có thể trễ/lặp/sai thứ tự; V2 snapshot cung cấp subscriptionState, lineItems, expiry, pending changes và lineage để tính quyền.
12. Không. Một canceled subscription trong account hold có thể có expiry ở quá khứ và không còn quyền; phải xem store state/time.
13. Grace theo Play vẫn cho dịch vụ trong thời hạn; ON_HOLD không có quyền subscription từ record đó cho đến khi recover verified.
14. Pause scheduled là kế hoạch tương lai, current paid period còn service; PAUSED effective thì service bị tạm dừng.
15. User/contract có commitment nhiều kỳ; `pendingCancellation` có thể tồn tại trong khi state ACTIVE cho tới hết cam kết.
16. Không. Prepaid có thể không tự gia hạn từ thiết kế; expiry/top-up khác voluntary cancel auto-renewing.
17. Current product là tier đang subscribed; autoRenewPreference là product dự kiến renewal, có thể khác hoặc nil. Không chuyển tier từ next preference ngay.
18. Upgrade thường immediate, downgrade thường deferred đến renewal, crossgrade phụ thuộc duration/group/commitment; xác minh từng store config/transaction.
19. `subscribed` và `inGracePeriod` có service; `inBillingRetryPeriod` sau/no grace không có entitlement từ record đó, trừ khi có source khác.
20. Không. Billing retry flag có thể true khi grace còn service hoặc sau grace không còn service; dùng RenewalState/grace expiration và các records khác.
21. Không. Đó là tắt tự gia hạn; current transaction có thể còn valid đến expiry. Refund/revoke là state/event riêng.
22. `currentEntitlements` hỗ trợ tìm các transactions hiện có quyền; `Status/RenewalInfo` cho state/grace/renewal preference/scheduled plan chi tiết hơn.
23. Nếu chỉ decode Base64, đối tượng có thể giả mạo trạng thái Pro. Phải xác minh chữ ký/chain, bundle/environment/product và ownership.
24. Có nếu handler chỉ áp event name theo arrival. Reconcile latest verified status và version, không để event cũ overwrite state mới.
25. Thu hồi source Family Sharing Pro, nhưng giữ Basic mua riêng nếu còn hiệu lực; effective tier = Basic.
26. Không tự động. Token đã bind A, store payment account khác app identity; cần ownership/transfer policy an toàn.
27. Lỗi API không chứng minh expired, nhưng cũng không chứng minh có kỳ mới. Giữ last verified state/known end, retry và UX stale; không bịa expiry.
28. **10 ngày 14 giờ = 254 giờ = 914.400 giây** trước mốc end-exclusive.
29. Không. Phải aggregate tất cả rights có hiệu lực của app account, cả Play/Apple nếu business policy cho phép; Apple Pro còn active thì effective Pro.
30. Ví dụ **Pro active/renew off**, **scheduled Basic**, **Pro revoked/expired** là ba trạng thái khác nhau. Không log purchaseToken, signed JWS, payment credentials/card data, user email/account identifiers thô, full store API response/authorization headers.

## 32. Tài liệu chính thức, phạm vi phiên bản và các giới hạn

### 32.1. Google Play Billing và Developer API

- [Android Developers — About subscriptions](https://developer.android.com/google/play/billing/subscriptions): subscription products/base plans/offers, replacement modes, DEFERRED behavior và purchase token mới.
- [Android Developers — Subscription lifecycle](https://developer.android.com/google/play/billing/lifecycle/subscriptions): cancellation, expire, grace, account hold, pause, restore/resubscribe và trạng thái V2.
- [Android Developers — Integrate Google Play Billing](https://developer.android.com/google/play/billing/integrate): BillingClient, purchase flow/listener, query purchases và xử lý purchases.
- [Android Developers — Fight fraud and abuse](https://developer.android.com/google/play/billing/security): purchaseToken, server verification, acknowledge và pending purchases.
- [Android Developers — Manage purchases](https://developer.android.com/google/play/billing/manage-purchases): cancel, refund/revoke, defer billing và quản lý purchases.
- [Android Developers — Google Play Billing Library release notes](https://developer.android.com/google/play/billing/release-notes): cập nhật SDK, API deprecations và hành vi theo phiên bản.
- [Google Play Developer API — purchases.subscriptionsv2.get](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.subscriptionsv2/get): server-side snapshot của subscription theo token.
- [Google Play Developer API — purchases.subscriptionsv2](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.subscriptionsv2): get, cancel, revoke, defer và các phương thức theo version.
- [Android Developers — Real-time developer notifications](https://developer.android.com/google/play/billing/rtdn-reference): các RTDN event names và công dụng.
- [Android Developers — Test subscriptions](https://developer.android.com/google/play/billing/test/subscriptions): license testers, Play Billing Lab, accelerated renewals và billing failure/grace/hold.

**Lưu ý 2026:** Google Play đã bổ sung mô hình add-ons/line-items và plan transitions vào tài liệu. Vì vậy production code phải dùng **API/SDK hiện hành** và kiểm tra schema trong Developer API, không chỉ parse một single `productId`/`expiryTime` hoặc giả mọi `SUBSCRIPTION_PURCHASED` có cùng số line items.

### 32.2. Apple StoreKit 2 và subscription lifecycle

- [Apple Developer — StoreKit](https://developer.apple.com/documentation/storekit): products, transactions, entitlements và subscription APIs.
- [Apple Developer — Product.SubscriptionInfo](https://developer.apple.com/documentation/storekit/product/subscriptioninfo): `status` và subscription group metadata.
- [Apple Developer — SubscriptionInfo.Status](https://developer.apple.com/documentation/storekit/product/subscriptioninfo/status-swift.struct): `state`, signed transaction và renewal info.
- [Apple Developer — SubscriptionInfo.RenewalState](https://developer.apple.com/documentation/storekit/product/subscriptioninfo/renewalstate): subscribed/grace có quyền, retry/expired/revoked không tự cấp quyền.
- [Apple Developer — SubscriptionInfo.RenewalInfo](https://developer.apple.com/documentation/storekit/product/subscriptioninfo/renewalinfo): willAutoRenew, autoRenewPreference, grace/billing retry.
- [Apple Developer — RenewalInfo.autoRenewPreference](https://developer.apple.com/documentation/storekit/product/subscriptioninfo/renewalinfo/autorenewpreference): next plan không phải current plan.
- [Apple Developer — RenewalInfo.gracePeriodExpirationDate](https://developer.apple.com/documentation/storekit/product/subscriptioninfo/renewalinfo/graceperiodexpirationdate): service entitlement trong billing grace.
- [Apple Developer — Transaction.currentEntitlements](https://developer.apple.com/documentation/storekit/transaction/currententitlements): verified transactions hiện còn được hưởng.
- [Apple Developer — Handling subscriptions billing](https://developer.apple.com/documentation/storekit/handling-subscriptions-billing): upgrade/downgrade/crossgrade, billing retry và price consent.
- [Apple Developer — Supporting monthly subscriptions with 12-month commitment](https://developer.apple.com/documentation/storekit/supporting-monthly-subscriptions-with-a-12-month-commitment): trường hợp thay đổi gói với cam kết dài hạn.
- [Apple Developer — AppStore.showManageSubscriptions(in:)](https://developer.apple.com/documentation/storekit/appstore/showmanagesubscriptions(in:)): mở giao diện quản lý thuê bao của App Store.

### 32.3. App Store Server API và notifications

- [Apple Developer — App Store Server API](https://developer.apple.com/documentation/appstoreserverapi): server-side status, transactions, refunds, notification history, API authentication.
- [Apple Developer — Get All Subscription Statuses](https://developer.apple.com/documentation/appstoreserverapi/get-all-subscription-statuses): verified subscription status theo app/subscription groups.
- [Apple Developer — App Store Server Notifications](https://developer.apple.com/documentation/appstoreservernotifications): V2 signed payloads và lifecycle events.
- [Apple Developer — NotificationType](https://developer.apple.com/documentation/appstoreservernotifications/notificationtype): event/subtype như `DID_CHANGE_RENEWAL_PREF`, `DID_CHANGE_RENEWAL_STATUS`, `REFUND` và `GRACE_PERIOD_EXPIRED`.
- [Apple Developer — Testing Apple In-App Purchases in Xcode](https://developer.apple.com/documentation/storekit/testing-in-app-purchases-in-xcode): cấu hình StoreKit local testing, renewal rates, grace, billing retry.
- [Apple Developer — Testing failing subscription renewals](https://developer.apple.com/documentation/storekit/testing-failing-subscription-renewals-and-in-app-purchases): mô phỏng billing retry/grace ở Sandbox.
- [Apple Developer — Testing at all stages](https://developer.apple.com/documentation/storekit/testing-at-all-stages-of-development-with-xcode-and-the-sandbox): Xcode StoreKit Testing so với App Store Sandbox.
- [Apple Developer — Testing an auto-renewable subscription](https://developer.apple.com/documentation/storekit/testing-an-auto-renewable-subscription): accelerated renewal, lapse và chuỗi gia hạn trong Sandbox.
- [Apple — App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/): IAP/subscription presentation, user rights và regional compliance.

### 32.4. Bảo mật và privacy

- [OWASP MASVS](https://mas.owasp.org/MASVS/): mobile secure storage, authentication, platform APIs và sensitive data handling.
- [Google Play — Payments policy](https://support.google.com/googleplay/android-developer/answer/9858738): yêu cầu xử lý thanh toán trong ứng dụng tùy loại sản phẩm/khu vực và ngoại lệ có điều kiện.
- [Google Play — User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311): data minimization và disclosure.
- [Apple — App Store Review Guidelines](https://developer.apple.com/app-store/review/guidelines/): in-app purchase/subscriptions, privacy và trách nhiệm ứng dụng.

### 32.5. Điều gì là dữ kiện thật, điều gì chỉ là mô hình?

1. **Store verification mới là nguồn cho quyền thực**, không phải bảng giả lập trong bài. Những trạng thái và tên API được đối chiếu tài liệu Google/Apple, nhưng rules/versions có thể đổi theo SDK, plan type, offer, country, add-ons, Family Sharing và billing commitments.
2. Các mã Kotlin/Swift/TypeScript là **code sketches**, chưa phải project biên dịch hoàn chỉnh. Cần Gradle/SPM dependencies, BillingClient connection, `PurchasesUpdatedListener`, StoreKit async lifecycle, back-end store adapters, JWS verification, DB transactions, admin secrets, retries và security tests.
3. `PRO/BASIC`, account A/B, `ENT-A-101`, `P-G-101`, `T-A-101`, dates **01/04–01/05/2026**, expiry của ca deferred **01/06/2026**, grace end **03/05/2026**, và mọi metrics đều là **dữ kiện bài tập**. Không lấy làm billing period/price/TTL mặc định của cửa hàng.
4. **Sandbox/test timings bị tăng tốc** và có một số tính năng/renewal behavior khác production. Cần kiểm thử cả sandbox/server notifications và instrumented integration, ghi rõ mode. Không suy gia hạn 5 phút trong test có nghĩa production sẽ callback đúng giờ.
5. **Không có đúng một state chung cho mọi store**. Google Play `SUBSCRIPTION_STATE_ON_HOLD` và Apple `inBillingRetryPeriod` có semantics riêng, dù cả hai có thể không cấp entitlement. Apple `autoRenewPreference` và Play `deferredItemReplacement` cùng biểu diễn kế hoạch nhưng data model khác. Domain adapter phải được kiểm thử.
6. **Có quyền truy cập app không đồng nghĩa quyền sở hữu dữ liệu người khác**: billing entitlement cần kết hợp authentication, account binding, workspace/role/report authorization.
7. Khi Store API unavailable, user có thể **vẫn đang có quyền nhưng chưa được xác minh mới**; cần thể hiện freshness và retry. Không tự tạo một kỳ renewal, cũng không tước quyền trước mốc đã xác nhận chỉ vì network error.
8. **STEP 4 này chỉ soạn bài kiến thức**. Chưa có kiểm thử StoreKit/Play Billing thật, chưa biên dịch mã, chưa phát hành hoặc chạy vòng Content QA STEP 6.

## 33. Tổng kết: entitlement do cửa hàng xác nhận, không do nút bấm

### 33.1. Sáu nguyên tắc cần nhớ

1. **Cancel không phải expiry:** tắt auto-renew thường giữ quyền đến hết paid/current commitment period; xem verified end/state.
2. **Scheduled không phải effective:** Google Play DEFERRED hoặc Apple downgrade lên lịch chưa cấp gói mới ngay; new purchase token/renewal preference cần được phân biệt current tier.
3. **Grace khác hold/retry:** giữ quyền trong grace được store xác nhận, mất quyền khi store state không còn service, khôi phục sau verified recovery.
4. **Refund/revoke thắng expiry cũ:** verified revocation có thể chấm dứt quyền trước ngày người dùng tưởng còn hạn.
5. **RTDN/ASSN là tín hiệu:** luôn verify/canonicalize store state, dedupe, chịu được notification trễ/lặp và multiple concurrent rights.
6. **Account và dữ liệu phải được bảo vệ:** không dùng purchase token làm quyền truy cập báo cáo, không gán token A cho B, không xóa dữ liệu chỉ vì downgrade/expired.

### 33.2. Quy trình ra quyết định cuối cùng

~~~mermaid
flowchart TD
    USER[User changes plan or disables renewal] --> FLOW[Google Play / App Store managed flow]
    FLOW --> REF[Purchase ref or signed transaction notification]
    REF --> VERIFY[Backend: verify store identity, account, signature/state]
    VERIFY --> SNAP[Latest verified subscription snapshot]
    SNAP --> CURRENT[Determine current effective grant]
    SNAP --> FUTURE[Record next plan/renewal preference separately]
    CURRENT --> MERGE[Aggregate all valid grants and feature rights]
    MERGE --> API[GET /me/entitlements with revision]
    FUTURE --> API
    API --> UI[UI: current tier, renewal, effective date, freshness]
    API --> GATE[Server feature authorization by account]
    SNAP --> SCHED[Reconcile on notification, foreground, expiry boundaries]
    SCHED --> VERIFY
~~~

### 33.3. Một quy tắc kiểm thử trước release

Hãy hỏi với từng nhánh:

> Nếu user **chỉ tắt gia hạn**, liệu chúng ta có giữ quyền tới đúng verified end? Nếu user **chỉ chọn gói mới cho kỳ sau**, liệu gói hiện tại có được giữ? Nếu cửa hàng **đã hoàn tiền/thu hồi quyền**, liệu ứng dụng có chấm dứt quyền kịp thời? Nếu thông báo **đến muộn**, liệu state có bị quay ngược? Nếu user đổi account, liệu một purchase có bị chuyển nhầm sang người khác?

Một hệ thống trả lời được năm câu trên bằng **verified store evidence và test fixtures** đã tiến gần hơn đến correctness so với một hệ thống chỉ có màn thanh toán đẹp.

**Kết luận:** trong ứng dụng Android/iOS bán thuê bao, nút **Đổi gói**, **Hủy tự gia hạn** hoặc một webhook riêng lẻ không phải là thời điểm cấp/thu hồi quyền. Google Play có `ReplacementMode.DEFERRED`, line items, cancellation, grace, account hold và pause; Apple có subscription groups, `RenewalInfo`, trạng thái StoreKit 2, Billing Grace Period và signed Server Notifications V2. Ứng dụng cần backend **xác minh nguồn cửa hàng, ánh xạ giao dịch theo đúng tài khoản, tính thời điểm quyền có hiệu lực, tổng hợp các quyền hợp lệ và phản ứng idempotent trước event lặp/đến trễ**. Khi UI nói rõ **gói đang dùng**, **kế hoạch kỳ sau**, **ngày quyền thực sự kết thúc** và **mức xác minh**, người dùng không bị khóa Pro sớm sau khi hủy, cũng không được cấp gói không tồn tại sau refund hoặc failed renewal. Đó là nền tảng của hệ thống mua hàng và thuê bao đáng tin, có thể kiểm thử và vận hành bền vững.
