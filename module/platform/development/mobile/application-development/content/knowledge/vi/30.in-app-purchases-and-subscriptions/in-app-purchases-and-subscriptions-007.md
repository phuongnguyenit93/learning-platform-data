# Đối chiếu quyền khi gia hạn lỗi với grace period của hai cửa hàng, account hold Google Play và billing retry App Store

## Mục tiêu và bối cảnh

Ứng dụng **Kiểm Kê Nhanh** chạy trên Android và iOS, bán gói thuê bao **Pro** để xuất báo cáo nâng cao và xử lý dữ liệu ngoại tuyến. Đầu tháng, cửa hàng thử thu phí gia hạn Pro nhưng phương thức thanh toán của nhân viên A bị từ chối. Trên một thiết bị Android, Google Play vẫn có thể cho người dùng sử dụng gói trong **grace period** trước khi chuyển sang **account hold**. Trên iPhone, App Store có thể tiếp tục **billing retry** nhưng **chỉ tiếp tục cấp quyền trả phí nếu người dùng đang ở billing grace period hoặc có một entitlement hợp lệ khác**. Nếu dùng một boolean `isRetryingPayment` để mở quyền cho cả hai nền tảng, ứng dụng sẽ cấp sai Pro; nếu khóa Pro ngay khi thấy một giao dịch gia hạn lỗi, lại có thể tước quyền hợp lệ trong grace period.

Bài học thuộc chương **Mua hàng và thuê bao** của module **MOBILE_APPLICATION_DEVELOPMENT**: phát triển, kiểm thử và phát hành ứng dụng Android/iOS, làm việc với SDK gốc, vòng đời, quyền, lưu trữ ngoại tuyến, tác vụ nền và lựa chọn đa nền tảng. Bài tập trung **đối chiếu quyền khi gia hạn lỗi** giữa Google Play và App Store, không phải hướng dẫn mở purchase sheet hay bán mọi loại sản phẩm từ đầu. `SPECIAL_NOTE` của bài được giao là rỗng; ví dụ thời gian, số người, mã sản phẩm và cửa hàng dưới đây là **dữ kiện giả định để học**, không phải cấu hình/giá trị mặc định của nhà cung cấp.

Sau bài, người học có thể:

1. Tách **lỗi thu phí gia hạn**, **cơ chế cửa hàng đang retry**, **thời gian còn được cấp quyền**, **ý định tự gia hạn**, **ngày hết quyền** và **trạng thái hoàn tiền**.
2. Đọc chính xác **Google Play `SUBSCRIPTION_STATE_IN_GRACE_PERIOD` / `SUBSCRIPTION_STATE_ON_HOLD`** và trường hợp Play **silent grace** còn được biểu diễn dưới dạng `ACTIVE`.
3. Phân biệt **App Store `inGracePeriod`** với **`inBillingRetryPeriod`**; hiểu tại sao `isInBillingRetry = true` **không** tự chứng minh entitlement đang active.
4. Sử dụng **Google Play Developer API `purchases.subscriptionsv2.get`**, **RTDN** và **StoreKit 2** / **App Store Server API**, **Server Notifications V2** theo mô hình server-authoritative.
5. Xây **entitlement reducer** có account scope, thời hạn và version chống event đến trễ; phục hồi khi thanh toán thành công trong grace hoặc account hold/billing retry.
6. Thiết kế UI cảnh báo người dùng cập nhật phương thức thanh toán mà không nhầm với lỗi bảo mật/khóa tài khoản; bảo vệ dữ liệu nháp offline khi mất quyền Pro.
7. Kiểm thử bằng **Play test purchases / RTDN / Developer API** và **StoreKit testing, App Store sandbox, server notifications**, kể cả khi app không chạy.

## 1. Định nghĩa trước khi so hai cửa hàng

### 1.1. Lỗi gia hạn không nhất thiết là hủy đăng ký

Một thuê bao có thể hết kỳ đã trả tiền nhưng cửa hàng vẫn cố thu phí lần nữa. Phân biệt các sự kiện:

| Sự kiện | Ý nghĩa | Có thể còn Pro? |
|---|---|---|
| **Renewal payment failed** | Một lần thu phí tự động không thành công | Có thể **có** trong grace hoặc tình huống store vẫn coi active |
| **Billing retry ongoing** | Store đang thử thu lại khoản phí | **Không tự suy ra có quyền** |
| **Grace period active** | Store xác nhận thời gian tiếp tục hưởng dịch vụ dù chưa thu được phí mới | **Có** trong phạm vi grace hợp lệ |
| **Google Play account hold** | Sau grace, Play tạm giữ entitlement do chưa khôi phục thanh toán | **Không** từ subscription đang hold |
| **App Store retry without grace / after grace** | Apple vẫn cố thu tiền nhưng không còn entitlement của subscription đó | **Không**, trừ khi có quyền khác hợp lệ |
| **Billing recovery/renewed** | Store đã thu thành công và khôi phục/gia hạn | **Có** sau khi xác minh trạng thái mới |
| **Canceled auto-renew** | Người dùng đã tắt gia hạn cho kỳ sau | Có thể còn quyền đến thời hạn đã trả tiền |
| **Expired** | Cửa hàng xác nhận không còn kỳ/quyền hiệu lực | Không, trừ entitlement khác |
| **Refund/revoked** | Giao dịch/quyền bị cửa hàng thu hồi | Không còn quyền từ giao dịch bị thu hồi |

**Quy tắc cốt lõi:** `paymentRetrying`, `willAutoRenew` và `hasEntitlementNow` là **ba thông tin khác nhau**. Không dùng một trường để suy ra cả ba.

### 1.2. Hai ngày rất dễ nhầm

- **Ngày hết kỳ đã trả tiền** (`paidThrough`, `transactionExpiresAt`): khoản thời gian dịch vụ được giao dịch đã thu phí trước đó bảo đảm.
- **Ngày hết grace period** (`graceEndsAt`): giới hạn quyền **tạm tiếp tục** theo quy định của store khi thu phí gia hạn thất bại.

Ví dụ một thuê bao trả tiền đến **01/01 00:00 UTC**, có grace được provider xác nhận đến **04/01 00:00 UTC**. Trong ngày **02/01**, ngày `paidThrough` đã qua nhưng quyền vẫn **được cấp** nếu hiện đang ở verified grace. Không tự rút ra `graceEndsAt` từ `paidThrough + 3 ngày` trong production: cửa hàng cấu hình/điều chỉnh theo từng sản phẩm, loại gia hạn và trạng thái thực.

### 1.3. Entitlement thuộc tài khoản, không thuộc màn hình

Một cửa hàng có thể gắn giao dịch với tài khoản store; ứng dụng lại có tài khoản người dùng/tenant riêng. Trong thiết kế nhiều tài khoản:

```text
App account A
    -> verified store subscription S1
       -> entitlement PRO_REPORTS

App account B
    -> another subscription or none

User A logout -> B login on same phone.
Store S1 later recovers from billing error.
Only account A may receive S1 entitlement according to
verified ownership/transfer policy; never auto-grant B.
```

Nếu một subscription đến từ **Family Sharing** hoặc các trạng thái cùng subscription group, phải xét toàn bộ quyền hợp lệ cho đúng account theo điều kiện store/sản phẩm; không chỉ lấy bản ghi đầu tiên, cũng không suy một trạng thái retry là toàn bộ người dùng đã mất Pro.

### 1.4. Thời gian cửa hàng là nguồn đáng tin

Đồng hồ điện thoại có thể bị chỉnh. Dùng thời gian từ **provider-verified state và backend clock** làm nền tảng quyết định; client có thể cache một snapshot được ký/xác minh để hoạt động offline có giới hạn. Không lấy **thời điểm client nhận push** làm ngày bắt đầu grace, không cộng “30 ngày” theo calendar từ máy người dùng.

## 2. Ma trận đối chiếu Google Play và App Store

### 2.1. Bảng quyết định entitlement

| Giai đoạn / thuộc tính | **Google Play** | **App Store** |
|---|---|---|
| Giao dịch gia hạn bị từ chối | Play có thể retry; grace period theo base plan; có **silent grace** trong một số cấu hình | App Store bắt đầu **billing retry**; có thể có Billing Grace Period nếu app đã bật và renewal đủ điều kiện |
| Trong **grace** được store xác nhận | `SUBSCRIPTION_STATE_IN_GRACE_PERIOD` → **còn quyền**. Ở silent grace có thể vẫn `ACTIVE` | StoreKit `.inGracePeriod` / Server API status `4` → **còn quyền** |
| Ngoài grace nhưng store vẫn retry | Hết grace thường vào `SUBSCRIPTION_STATE_ON_HOLD` → **mất quyền** | `.inBillingRetryPeriod` / Server API status `3` → **không còn quyền từ subscription đó** |
| Khôi phục thành công **trong grace** | Trở lại `ACTIVE`; ngày gia hạn thường giữ lịch gốc theo Play policy | `DID_RENEW` (có thể subtype `BILLING_RECOVERY`) / renewed transaction → quyền active |
| Khôi phục thành công **sau grace** | `SUBSCRIPTION_RECOVERED` / `ACTIVE`; khi phục hồi từ account hold, ngày gia hạn được đặt lại theo Play | `DID_RENEW` subtype `BILLING_RECOVERY`; entitlement active từ kỳ mới/verified dates |
| Không khôi phục | Có thể hủy/hết hạn theo cấu hình hold/cancellation, `EXPIRED` → không quyền | Kết thúc billing retry, `EXPIRED` subtype `BILLING_RETRY` → không quyền |
| Nguồn trạng thái phía server | `purchases.subscriptionsv2.get`, `subscriptionState`, `lineItems[].expiryTime` | App Store Server API subscription status/transactions, verified signed renewal data |
| Kênh thay đổi bất đồng bộ | **Real-time Developer Notifications (RTDN)** → query Developer API | **App Store Server Notifications V2** → verify JWS + reconcile |
| Client snapshot | `queryPurchasesAsync(SUBS)` có thể vẫn trả giao dịch trong grace, **không trả subscription đang hold** | StoreKit 2 `Product.SubscriptionInfo.Status.state`, `Transaction.currentEntitlements` có active/grace |
| Nhắc sửa phương thức thanh toán | Play In-App Messaging hoặc deep link đúng store | App Store billing management và thông báo giải thích; theo đường dẫn/SDK chính thức |

Với **App Store**: trạng thái `.inBillingRetryPeriod` là **retry không có quyền** của subscription đó, còn `.inGracePeriod` vừa cho thấy Apple có thể đang retry, vừa **được hưởng dịch vụ**. Với **Google Play**: account hold không phải là grace period được đổi tên; **hold chủ đích ngắt entitlement**. <https://developer.android.com/google/play/billing/lifecycle/subscriptions> · <https://developer.apple.com/documentation/storekit/product/subscriptioninfo/renewalstate>

### 2.2. Apple billing retry là một quá trình, grace là một khoảng quyền

Tưởng tượng hai trục độc lập:

```text
Store trying to collect payment?             YES / NO
User entitled to paid subscription content?  YES / NO

Apple inGracePeriod:
    retry=YES, entitlement=YES

Apple inBillingRetryPeriod after grace/no grace:
    retry=YES, entitlement=NO

Apple subscribed after recovery:
    renewal succeeded, entitlement=YES
```

Do đó, đoạn code `if isInBillingRetry { enablePro() }` **sai**. Trong App Store Server API, `status=3` (billing retry) và `status=4` (grace) là hai trạng thái tách biệt; cả hai có thể liên quan đến một lỗi thu phí nhưng **quyền khác nhau**. <https://developer.apple.com/documentation/appstoreserverapi/status>

### 2.3. Google Play silent grace: một trường hợp dễ khóa nhầm

Tài liệu vòng đời Play mô tả một **silent grace period** khi có lỗi thanh toán, kể cả nếu grace cấu hình bằng 0 ngày: Play vẫn dành **tối thiểu một ngày** để retry; trong thời gian đó subscription **được báo `ACTIVE`**. Không có nghĩa mọi sự cố gia hạn sẽ luôn có đúng 24 giờ mà nhà phát triển tự thêm: trạng thái thực phụ thuộc dữ liệu Play, cấu hình base plan và diễn biến provider.

**Đúng:** server thấy `SUBSCRIPTION_STATE_ACTIVE` được xác minh → tiếp tục quyền, dù một log thanh toán trước đó báo lỗi. **Sai:** thấy `paymentAttemptFailed` rồi tự đặt `DENIED` trong lúc provider còn báo `ACTIVE`. Tài liệu: <https://developer.android.com/google/play/billing/lifecycle/subscriptions>.

### 2.4. Không phải mọi subscription Apple đều đủ điều kiện grace

Billing Grace Period của Apple cần được **bật/cấu hình trong App Store Connect**, áp dụng cho các loại và kỳ gia hạn đủ điều kiện, không bắt buộc có ở mọi ứng dụng. Apple hiện nêu ngoại lệ cho **monthly subscriptions with a 12-month commitment**. Nếu không có grace, sau gia hạn lỗi App Store vẫn có thể retry nhưng người dùng **không được entitlement** từ subscription đó. Đừng hardcode “iOS luôn miễn phí thêm 16 ngày”. <https://developer.apple.com/help/app-store-connect/manage-subscriptions/enable-billing-grace-period-for-auto-renewable-subscriptions>.

### 2.5. Các cặp trạng thái hay bị trộn lẫn

| Kết luận sai | Kết luận đúng |
|---|---|
| “Còn retry nghĩa là còn Pro” | **Phải xem verified grace/active hoặc quyền khác** |
| “Hết kỳ trả tiền nghĩa là khóa ngay” | Grace hợp lệ có thể **kéo dài entitlement** |
| “Đã vào account hold thì user đã hủy gói” | Hold do lỗi thanh toán; user có thể **khôi phục** bằng sửa phương thức thanh toán |
| “App Store billing retry là grace” | Retry là quá trình **thu lại tiền**; grace là khoảng **cấp dịch vụ** |
| “Ngừng auto-renew nghĩa là hết Pro” | Còn hiệu lực kỳ đã trả tiền đến store-backed expiry, nếu chưa refund/revoke |
| “Cứ cộng graceDuration vào expiresAt” | Dùng **dữ liệu provider**; grace có thể đã kết thúc/không đủ điều kiện |
| “Client cache ACTIVE là nguồn sự thật mãi mãi” | Cache chỉ dùng offline theo **expiry/staleness policy** |
| “Một notification ACTIVE cũ nhất định mới hơn HOLD” | Webhook có thể **đến sai thứ tự**, cần query hiện trạng |

## 3. Hai dòng thời gian minh họa

### 3.1. Google Play: gia hạn lỗi, grace, hold, recovery

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> ACTIVE: Failed renewal in silent grace, provider still ACTIVE
    ACTIVE --> IN_GRACE: Grace reported by Play
    IN_GRACE --> ACTIVE: Payment recovered during grace
    IN_GRACE --> ON_HOLD: Grace ends, payment unresolved
    ACTIVE --> ON_HOLD: Applicable path after silent grace
    ON_HOLD --> ACTIVE: SUBSCRIPTION_RECOVERED
    ON_HOLD --> EXPIRED: Hold ends without recovery
    EXPIRED --> ACTIVE: New verified purchase if eligible
    note right of IN_GRACE: Entitlement ON
    note right of ON_HOLD: Entitlement OFF
```

Sơ đồ là **mô hình nghiệp vụ giản lược**, không bao trùm mọi chế độ pause/installment/cancel/repurchase. Các nhánh silent grace và hold phụ thuộc cấu hình Play thực tế. Khi phục hồi **trong grace**, Play thường giữ lịch gia hạn gốc; phục hồi **từ account hold** có thể đặt lại ngày gia hạn. Không tự tính ngày mới; dùng verified `lineItems[].expiryTime` trên subscription resource.

### 3.2. App Store: retry có grace và retry không grace

```mermaid
stateDiagram-v2
    [*] --> SUBSCRIBED
    SUBSCRIBED --> IN_GRACE: DID_FAIL_TO_RENEW / GRACE_PERIOD
    SUBSCRIBED --> BILLING_RETRY: DID_FAIL_TO_RENEW / no grace
    IN_GRACE --> SUBSCRIBED: DID_RENEW / BILLING_RECOVERY
    IN_GRACE --> BILLING_RETRY: GRACE_PERIOD_EXPIRED
    BILLING_RETRY --> SUBSCRIBED: DID_RENEW / BILLING_RECOVERY
    BILLING_RETRY --> EXPIRED: EXPIRED / BILLING_RETRY
    SUBSCRIBED --> REVOKED: Verified revocation/refund
    note right of IN_GRACE: Entitlement ON
    note right of BILLING_RETRY: Entitlement OFF if no other valid source
```

Apple StoreKit 2: `.subscribed` và `.inGracePeriod` là các trạng thái được hưởng dịch vụ; `.inBillingRetryPeriod`, `.expired`, `.revoked` không tự mang quyền, **trừ khi subscription group còn trạng thái khác hợp lệ**. Server Notifications V2 phân biệt `DID_FAIL_TO_RENEW` (có hoặc không có subtype `GRACE_PERIOD`), `GRACE_PERIOD_EXPIRED` và `DID_RENEW` với `BILLING_RECOVERY`. <https://developer.apple.com/documentation/appstoreservernotifications/notificationtype>

### 3.3. Ví dụ mốc UTC để tự kiểm

**Nhánh Play P1 (giả định để học):** provider xác nhận `IN_GRACE_PERIOD` từ **2027-02-01 00:00 UTC** đến trước **2027-02-04 00:00 UTC**; sau đó báo `ON_HOLD`, và người dùng thanh toán lại thành công lúc **2027-02-06 10:00 UTC**. Quyết định tại **02/02 12:00** là **cấp Pro**; tại **05/02 12:00** là **không cấp Pro**; tại **06/02 11:00** là **cấp trở lại** sau xác minh trạng thái `ACTIVE`.

**Nhánh Apple I1 (độc lập P1):** provider xác nhận `inGracePeriod` đến trước **2027-03-04 00:00 UTC**, sau đó `inBillingRetryPeriod`. Nếu chưa có quyền khác: tại **03/03 12:00** **có Pro**, tại **03/05 12:00** **không Pro**, dù Apple vẫn đang thử thu tiền. Mọi thời điểm trong hai nhánh trên là UTC và **không cộng dữ kiện Play sang Apple**.

### 3.4. Ranh giới đúng bằng ngày kết thúc

Khi contract xác định `graceEndsAt` là **giới hạn trên loại trừ**, entitlement grace hợp lệ khi `asOf < graceEndsAt` và provider xác nhận đang grace. Ngay tại `asOf == graceEndsAt`, không tự cấp thêm một giây vì string date hiển thị giống ngày. Nhưng nếu server status vừa được cửa hàng cập nhật thành `ACTIVE`, entitlement có thể tiếp tục nhờ **nguồn khác (kỳ đã khôi phục)**; không hardcode “hết grace là deny trong mọi trường hợp” mà bỏ qua trạng thái hiện tại.

## 4. Google Play: grace, account hold và phục hồi

### 4.1. Nguồn trạng thái đáng tin

Khi mua lần đầu hoặc khi gia hạn thay đổi, backend nhận **RTDN** cho subscription hoặc biết từ client purchase token, sau đó gọi **Google Play Developer API `purchases.subscriptionsv2.get`** với đúng package name và purchase token. Trường quan trọng:

| Trường | Ý nghĩa |
|---|---|
| `subscriptionState` | Trạng thái vòng đời hiện hành của subscription |
| `lineItems[].expiryTime` | Thời điểm hết quyền do provider mô tả đối với line item |
| `lineItems[].productId` | Sản phẩm thực tế của entitlement |
| `lineItems[].autoRenewingPlan.autoRenewEnabled` | Ý định auto-renew của line item; **không tự thay quyết định quyền** |
| `linkedPurchaseToken` khi có | Liên kết giao dịch thay thế/upgrade/re-subscribe theo quy tắc provider |
| `externalAccountIdentifiers` khi đã gắn | Hỗ trợ đối chiếu app account đã gắn với purchase |
| `acknowledgementState` | Theo dõi acknowledge mua mới; **không phải trạng thái grace** |

RTDN là **tín hiệu gọi API kiểm tra lại**, không phải giá trị trạng thái cuối có thể apply một cách mù quáng. Token là dữ liệu nhạy cảm và có thời hạn tra cứu theo Play; backend phải lưu ownership, event audit, trạng thái đã verify và plan reconciliation khi token không còn có thể query.

### 4.2. Bảng mapping trạng thái Play

| `subscriptionState` | Entitlement Pro từ subscription này | Hành động |
|---|---|---|
| `SUBSCRIPTION_STATE_ACTIVE` | **Cấp quyền** nếu line item hợp lệ | Cập nhật store-backed expiry; bao gồm trường hợp silent grace được biểu diễn ACTIVE |
| `SUBSCRIPTION_STATE_IN_GRACE_PERIOD` | **Cấp quyền** | Lưu grace/current expiry từ API, nhắc sửa payment method nhẹ nhàng |
| `SUBSCRIPTION_STATE_ON_HOLD` | **Không cấp quyền** | Tạm khóa paid-only features, hiển thị cách khôi phục |
| `SUBSCRIPTION_STATE_PAUSED` | Không cấp từ subscription đang pause | Dùng provider state/scheduling để phục hồi đúng lúc |
| `SUBSCRIPTION_STATE_EXPIRED` | Không cấp | Ghi nhận kết thúc, không tiếp tục dựa cache cũ |
| `SUBSCRIPTION_STATE_PENDING` | Không cấp | Chờ thanh toán hoàn tất, không gọi là đã mua |
| `SUBSCRIPTION_STATE_CANCELED` | **Còn có thể cấp đến store-backed `expiryTime` trong tương lai** | Tách tắt gia hạn khỏi mất quyền; xem lý do/expiry/authorization |
| Khác/không xác minh được | **UNKNOWN**, không tự mở vĩnh viễn | Retry verification, áp dụng offline policy có giới hạn |

Với `CANCELED`, không được suy cứ canceled là revoke ngay: một đăng ký người dùng chủ động tắt gia hạn có thể vẫn đang trong kỳ đã thanh toán. Ngược lại, `ON_HOLD` là một quyết định mất quyền có chủ đích dù người dùng chưa hủy gói. Nếu có refund/revoke độc lập thì phải áp dụng theo provider state/fulfillment policy thay vì `CANCELED` chung.

### 4.3. Grace được báo bằng API như thế nào?

Payload rút gọn **chỉ minh họa các trường**, không dùng token/order ID thật:

```json
{
  "subscriptionState": "SUBSCRIPTION_STATE_IN_GRACE_PERIOD",
  "lineItems": [
    {
      "productId": "inventory.pro.monthly",
      "expiryTime": "2027-02-04T00:00:00Z",
      "autoRenewingPlan": {
        "autoRenewEnabled": true
      }
    }
  ]
}
```

Ở grace, Play có thể **gia hạn động `expiryTime`** theo quá trình grace để phản ánh quyền còn hiệu lực. Đừng tự lưu một giá trị `expiryTime` cũ rồi áp dụng suốt đời gói; khi nhận notification hoặc khi người dùng mở app, backend phải reconcile. Trong grace, `queryPurchasesAsync(SUBS)` vẫn có thể trả subscription như active; do đó **query từ client là tín hiệu hỗ trợ**, không đủ để mô tả trạng thái thu phí và xử lý backend.

### 4.4. Account hold được báo ra sao?

```json
{
  "subscriptionState": "SUBSCRIPTION_STATE_ON_HOLD",
  "lineItems": [
    {
      "productId": "inventory.pro.monthly",
      "expiryTime": "2027-02-01T00:00:00Z"
    }
  ]
}
```

Ở account hold, `expiryTime` đã nằm trong quá khứ và **không còn entitlement từ subscription này**. Play **không trả subscription đang account hold** trong `queryPurchasesAsync()` theo mô tả lifecycle hiện hành. Vì vậy, absence trong query không đủ để phân biệt **hold**, **expired**, **refund**, **đổi tài khoản Store** hoặc lỗi kết nối; phải tra server state và liên kết purchase đã có.

### 4.5. Chuỗi RTDN quan trọng

| RTDN type | Dùng để | Kiểm tra sau khi nhận |
|---|---|---|
| `SUBSCRIPTION_IN_GRACE_PERIOD` | Play báo vào grace | `subscriptionsv2.get`, xác nhận trạng thái và expiry hiện tại |
| `SUBSCRIPTION_ON_HOLD` | Play báo mất quyền do chưa thu phí | Query và chuyển entitlement sang suspended nếu thật sự ON_HOLD |
| `SUBSCRIPTION_RECOVERED` | Phục hồi từ hold | Query, khôi phục `ACTIVE`, cập nhật `expiryTime` mới |
| `SUBSCRIPTION_RENEWED` | Gia hạn thành công | Query và cập nhật kỳ, không cấp thêm một “Pro” độc lập |
| `SUBSCRIPTION_CANCELED` | Gia hạn bị hủy/chấm dứt theo loại sự kiện | Query lý do và ngày hết quyền; có thể chưa mất quyền ngay |
| `SUBSCRIPTION_EXPIRED` | Kỳ/quyền hết | Query xác nhận `EXPIRED`, thu hồi quyền từ subscription |

RTDN có thể **trùng, trễ hoặc bị giao lại**. Nếu server nhận `ON_HOLD` muộn sau `RECOVERED`, không được dùng “last callback wins” làm quyền từ ACTIVE → HOLD. Query `subscriptionsv2.get` vào thời điểm xử lý và cập nhật atomically từ trạng thái verified hiện hành.

### 4.6. Silent grace và thông điệp người dùng

Nếu grace cấu hình bằng **0 ngày**, Play vẫn có thể cung cấp **silent grace tối thiểu một ngày** như tài liệu hiện hành. Trong khoảng đó subscription vẫn **ACTIVE**; app **không khóa Pro** khi mới thấy failed payment attempt. Đừng tự gửi email nói “Tài khoản bị khóa” chỉ từ log thất bại; đợi provider state diễn đạt rõ.

Khi `IN_GRACE_PERIOD`, có thể hiển thị: “Thanh toán gia hạn gặp vấn đề; gói Pro vẫn đang hoạt động trong thời gian cho phép. Hãy cập nhật phương thức thanh toán trên Google Play.” Khi `ON_HOLD`, UI cần rõ: “Quyền Pro đang tạm ngưng do chưa hoàn tất thanh toán; nháp và dữ liệu hiện có vẫn được giữ theo chính sách.”

### 4.7. Recovery trong grace và trong account hold

**Trong grace:** người dùng sửa thẻ trước khi grace hết, Play gia hạn thành công; sau API verification, quyền vẫn liên tục và ngày gia hạn theo lịch cũ của plan.

**Trong account hold:** gói đã mất quyền; nếu người dùng khắc phục thanh toán và provider báo `SUBSCRIPTION_RECOVERED`/`ACTIVE`, cấp lại từ verified state. Google Play nêu rằng khi phục hồi từ hold, **ngày gia hạn được đặt lại** theo provider, nên không tự cộng kỳ từ ngày hết grace cũ.

Một số trường hợp **repurchase** khi gói đã hold/hết hạn có thể tạo **purchase token mới**. Backend phải kiểm `linkedPurchaseToken`, quyền app account và quan hệ gói trước khi revoke/grant, không gán token mới vào account đang mở bất kỳ.

### 4.8. Kotlin: reducer có ý thức về hold và paid expiry

Ví dụ này là **pure Kotlin** ở tầng domain, không phải DTO trực tiếp từ thư viện Billing:

```kotlin
import java.time.Instant

enum class PlayLifecycleState {
    ACTIVE,
    IN_GRACE_PERIOD,
    ON_HOLD,
    PAUSED,
    PENDING,
    CANCELED,
    EXPIRED,
    UNKNOWN
}

data class VerifiedPlaySnapshot(
    val ownerAccount: String,
    val state: PlayLifecycleState,
    val effectiveExpiry: Instant?,
    val fetchedAt: Instant,
    val hasVerifiedRevocation: Boolean
)

enum class AccessDecision {
    ALLOW, DENY, UNKNOWN
}

fun playAccess(
    data: VerifiedPlaySnapshot,
    requestedAccount: String,
    asOf: Instant
): AccessDecision {
    if (data.ownerAccount != requestedAccount ||
        data.hasVerifiedRevocation
    ) return AccessDecision.DENY

    return when (data.state) {
        PlayLifecycleState.ACTIVE,
        PlayLifecycleState.IN_GRACE_PERIOD,
        PlayLifecycleState.CANCELED -> {
            // Store state đã verify; không giữ quyền quá expiry.
            if (data.effectiveExpiry == null) {
                AccessDecision.UNKNOWN
            } else if (asOf.isBefore(data.effectiveExpiry)) {
                AccessDecision.ALLOW
            } else {
                AccessDecision.DENY
            }
        }
        PlayLifecycleState.ON_HOLD,
        PlayLifecycleState.PAUSED,
        PlayLifecycleState.PENDING,
        PlayLifecycleState.EXPIRED -> AccessDecision.DENY
        PlayLifecycleState.UNKNOWN -> AccessDecision.UNKNOWN
    }
}
```

**Giới hạn quan trọng:** `VerifiedPlaySnapshot` phải sinh từ backend sau xác minh Google Play API, **không** do client tự gán enum. Với `ACTIVE`/grace, provider thường trả expiry ở tương lai; khi snapshot quá cũ, trước khi cấp quyền lâu dài vẫn phải dùng **freshness policy** của backend. `CANCELED` cần thêm reason/revocation để phân biệt một user tự hủy renewal nhưng còn paid period với giao dịch bị thu hồi; `hasVerifiedRevocation` là thuộc tính business do backend xác nhận, không lấy từ UI. Một subscription khác đang active cũng có thể cấp cùng capability, nên hàm đơn lẻ **không phải** phép tổng hợp tất cả nguồn quyền.

### 4.9. Android client: query purchases chỉ hỗ trợ đồng bộ

```kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.QueryPurchasesParams
import com.android.billingclient.api.Purchase

fun refreshPlaySubscriptionCandidates(
    billing: BillingClient,
    onCandidate: (Purchase) -> Unit
) {
    val params = QueryPurchasesParams.newBuilder()
        .setProductType(BillingClient.ProductType.SUBS)
        .build()

    billing.queryPurchasesAsync(params) { result, purchases ->
        if (result.responseCode ==
            BillingClient.BillingResponseCode.OK
        ) {
            purchases.forEach(onCandidate)
        }
    }
}
```

Hàm này giúp app gửi purchase tokens chưa xử lý lên backend; nó **không phát hiện đầy đủ `ON_HOLD`** vì Play không trả held subscription trong query. Nếu kết quả rỗng, **không xóa ngay toàn bộ quyền** mà cần hỏi backend entitlement đã xác minh, xử lý trạng thái offline/token rotation và nguồn quyền khác. Ngược lại, **không cấp Pro trực tiếp chỉ vì query trả Purchase**; gọi backend verification và kiểm app account.

### 4.10. Thời hạn và account hold cấu hình ở đâu?

Grace/account hold được cấu hình trong **Google Play Console theo base plan và điều kiện hiện hành**. Đừng hardcode quy tắc “mọi gói đều 7 ngày grace, 30 ngày hold”; cấu hình/giá trị mặc định có thể thay đổi. Tài liệu Play lifecycle hiện mô tả cơ chế tính hold mặc định dựa trên tổng khoảng recovery và grace, nhưng ứng dụng phải **đọc trạng thái đã verify**, không suy ngược từ số ngày mặc định. Kiểm tra khi tạo/chỉnh base plan, khi deploy và sau mọi thay đổi chính sách. <https://developer.android.com/google/play/billing/lifecycle/subscriptions>

## 5. App Store: `inGracePeriod` khác `inBillingRetryPeriod`

### 5.1. Trạng thái StoreKit 2 nào cấp quyền?

StoreKit 2 có `Product.SubscriptionInfo.RenewalState` phản ánh tình trạng thuê bao:

| `RenewalState` | Entitlement từ trạng thái này | Giải thích |
|---|---|---|
| `.subscribed` | **Có** | Subscription hiện hợp lệ |
| `.inGracePeriod` | **Có** | Gia hạn gặp lỗi nhưng Apple đã cấp khoảng grace hợp lệ |
| `.inBillingRetryPeriod` | **Không** từ trạng thái này | Apple vẫn thu thử; grace không có hoặc đã hết |
| `.expired` | **Không** | Không còn kỳ hợp lệ |
| `.revoked` | **Không** | App Store đã thu hồi quyền |

**Ngoại lệ quan trọng về nhóm:** người dùng có thể có **nhiều `Status` trong subscription group**, ví dụ Family Sharing. Một mục `.expired` không phủ nhận một mục `.subscribed` khác đang cấp đúng quyền. Hãy chọn entitlement theo **tất cả status đã xác minh**, subscription group, mức dịch vụ/offer và app account policy, không chỉ `statuses.first`.

### 5.2. Cách hiểu trường `isInBillingRetry` và ngày grace

Trong `Product.SubscriptionInfo.RenewalInfo`:

- `isInBillingRetry == true` nghĩa Apple **đang cố thu lại tiền**, không có nghĩa quyền đang active.
- `gracePeriodExpirationDate` có thể xuất hiện nếu subscription **đang ở billing grace period** và app/renewal đủ điều kiện.
- `gracePeriodExpirationDate == nil` không có nghĩa “được grace vô hạn”; thường là không ở grace.
- `RenewalState.inGracePeriod` cùng ngày grace được xác minh cho biết **khoảng thời gian cấp dịch vụ**.

Ngay khi grace hết, StoreKit có thể báo `.inBillingRetryPeriod`; **không được tiếp tục mở Pro chỉ vì `isInBillingRetry` vẫn true**. <https://developer.apple.com/documentation/storekit/product/subscriptioninfo/renewalinfo/isinbillingretry> · <https://developer.apple.com/documentation/storekit/product/subscriptioninfo/renewalinfo/graceperiodexpirationdate>

### 5.3. Swift: truy vấn toàn bộ subscription statuses

```swift
import Foundation
import StoreKit

struct AppleSubscriptionSnapshot {
    let productID: String
    let state: Product.SubscriptionInfo.RenewalState
    let transactionExpiration: Date?
    let graceExpiration: Date?
    let isBillingRetry: Bool
}

func loadVerifiedAppleStatuses(
    subscriptionGroupID: String
) async throws -> [AppleSubscriptionSnapshot] {
    let statuses = try await Product.SubscriptionInfo.status(
        for: subscriptionGroupID
    )

    return statuses.compactMap { status in
        guard case .verified(let transaction) = status.transaction,
              case .verified(let renewal) = status.renewalInfo
        else {
            return nil // Không grant từ dữ liệu unverified.
        }

        return AppleSubscriptionSnapshot(
            productID: transaction.productID,
            state: status.state,
            transactionExpiration: transaction.expirationDate,
            graceExpiration: renewal.gracePeriodExpirationDate,
            isBillingRetry: renewal.isInBillingRetry
        )
    }
}
```

Đoạn mã trên minh họa **đọc trạng thái StoreKit 2**, không phải một verifier server hoàn chỉnh. Trên ứng dụng thật, backend vẫn phải verify signed transaction/renewal information, bundle/environment, app account ownership và product entitlement. Khi một item `unverified`, không im lặng thay bằng `ACTIVE`; ghi trạng thái cần xác minh và hiển thị fallback an toàn. Cần kiểm tra APIs với iOS deployment target/Swift SDK cụ thể.

### 5.4. Swift: quyết định cục bộ đúng với retry/grace

```swift
import Foundation
import StoreKit

enum LocalPaidAccess: Equatable {
    case allowed
    case denied
    case needsVerification
}

func appleAccess(
    _ snapshot: AppleSubscriptionSnapshot,
    asOf: Date
) -> LocalPaidAccess {
    let state = snapshot.state

    if state == .subscribed {
        guard let expiration = snapshot.transactionExpiration
        else { return .needsVerification }
        return asOf < expiration ? .allowed : .denied
    }

    if state == .inGracePeriod {
        guard let graceEnd = snapshot.graceExpiration
        else { return .needsVerification }
        return asOf < graceEnd ? .allowed : .denied
    }

    if state == .inBillingRetryPeriod ||
        state == .expired ||
        state == .revoked {
        return .denied
    }

    return .needsVerification
}
```

**Chú ý:** Hàm minh họa `appleAccess` là một **quyết định cho một snapshot**; khi có nhiều status, cần lọc những trạng thái verified thuộc **đúng account/capability** rồi kết hợp quyền hợp lệ. `.subscribed` dùng `transactionExpiration` như một guard nhất quán; nếu số liệu local vừa stale so với trạng thái được store cập nhật, phải **requery**, không tự kết luận giao dịch bị revoke. `.inGracePeriod` cần grace-end; không dùng `isBillingRetry` một mình làm allow. Logic production nên lấy **server-backed entitlement decision** làm nguồn chính cho API trả phí.

### 5.5. Một user có nhiều statuses

Giả định subscription group có ba trạng thái, mỗi mục đã được xác minh:

```text
Status #1:
    product = ProBasic
    state = expired

Status #2:
    product = ProBusiness
    state = inGracePeriod
    graceExpiration > serverNow

Status #3:
    product = ProBasic family-shared
    state = subscribed
```

Không được thấy #1 hết hạn rồi tước mọi Pro, cũng không dùng `any active` để mở **ProBusiness** cho người chỉ có **ProBasic**. Backend phải có **mapping product → capability/feature tier**, tính quyền cao nhất hợp lệ từ các nguồn được phép chia sẻ và đúng app account. Sau khi grace của #2 hết, #3 có thể vẫn cấp ProBasic dù ProBusiness không còn.

### 5.6. App Store Server API: status code 3 và 4

Ở App Store Server API, kiểu trạng thái auto-renewable subscription được tài liệu ghi:

| `status` | Ý nghĩa | Quyền từ subscription đó |
|---:|---|---|
| 1 | Active | Có |
| 2 | Expired | Không |
| 3 | Billing retry | Không |
| 4 | Billing grace period | Có |
| 5 | Revoked | Không |

Đây là **status của một subscription record**, không phải mức quyền cuối của **mọi** sản phẩm, mọi subscription group hoặc app account. Với `status=3`, app không được tự cho Pro vì vẫn retry. Với `status=4`, app được tiếp tục dịch vụ trong khoảng grace đã xác minh. <https://developer.apple.com/documentation/appstoreserverapi/status>

### 5.7. App Store Server Notifications V2

| Notification type/subtype | Điều cửa hàng báo | Tác động đúng sau verify/reconcile |
|---|---|---|
| `DID_FAIL_TO_RENEW` / `GRACE_PERIOD` | Gia hạn lỗi và vào grace | Tiếp tục quyền trong verified grace |
| `DID_FAIL_TO_RENEW` / không có grace subtype | Gia hạn lỗi và billing retry không grace | Không cấp entitlement từ subscription đã lapse |
| `GRACE_PERIOD_EXPIRED` | Hết grace nhưng Apple có thể vẫn retry | Ngừng entitlement của subscription nếu chưa recovered |
| `DID_RENEW` / `BILLING_RECOVERY` | Retry thu được tiền, renewed | Query/verify transaction mới, khôi phục quyền |
| `EXPIRED` / `BILLING_RETRY` | Retry kết thúc mà không hồi phục | Giữ trạng thái expired, không tự tiếp tục quyền |
| `DID_CHANGE_RENEWAL_STATUS` | Ý định tự gia hạn thay đổi | **Không mặc định revoke** kỳ đã trả tiền |

Những thông báo trên có **`signedPayload` JWS**, nên backend phải verify chữ ký/chứng thực, environment, bundle, subscription group và account linkage theo hướng dẫn App Store Server Library. Notification là **event**; để xử lý thứ tự và cập nhật chính xác, có thể query **App Store Server API** sau khi xác minh. <https://developer.apple.com/documentation/appstoreservernotifications/notificationtype>

### 5.8. Ví dụ server observation khi grace kết thúc

```json
{
  "platform": "APP_STORE",
  "appAccountKey": "opaque-account-A",
  "originalTransactionId": "original-transaction-001",
  "appStoreServerStatus": 3,
  "isInBillingRetry": true,
  "gracePeriodExpiresDate": null,
  "latestTransactionExpiresDate": "2027-03-01T00:00:00Z",
  "observedAt": "2027-03-04T00:03:00Z"
}
```

Đây là **DTO server do ví dụ tự định nghĩa**, không phải response JSON nguyên văn App Store API; cần giữ nguyên semantics của provider thực. Dù đang retry, `status=3` không còn entitlement từ giao dịch này. Không tự chuyển `status=4` vì `isInBillingRetry=true` hoặc vì thấy `expiresDate` của tháng đã trả tiền.

### 5.9. Đừng dùng `currentEntitlements` để suy chi tiết billing retry

`Transaction.currentEntitlements` của StoreKit 2 phát các giao dịch **có quyền hiện hành**, trong đó có auto-renewing subscriptions ở trạng thái `.subscribed` hoặc `.inGracePeriod`. Nó không trả toàn bộ lịch sử giao dịch expired/revoked và **không giúp phân biệt rõ** “retry không grace” với “không từng mua”. Muốn hướng dẫn người dùng sửa billing method, dùng `Product.SubscriptionInfo.status`/server subscription status và renewal data, chứ không chỉ kiểm một sequence rỗng. <https://developer.apple.com/documentation/storekit/transaction/currententitlements>

### 5.10. Apple billing retry không phải 60 ngày được dùng Pro

Tài liệu Apple mô tả quá trình **thử thu lại tiền trong khoảng thời gian giới hạn** (ví dụ chu kỳ retry của Apple có thể kéo dài nhiều tuần theo loại subscription), nhưng **không đồng nghĩa thời gian được hưởng dịch vụ bằng toàn bộ thời gian retry**. Grace được bật theo config App Store Connect và các kỳ hạn đủ điều kiện; khi grace đã hết, thu phí vẫn có thể được retry nhưng user **không có entitlement** của subscription này. Không hardcode “Apple retry 60 ngày thì cho Pro 60 ngày” hoặc tự kéo grace tới cùng ngày retry ends.

### 5.11. UI cập nhật phương thức thanh toán trên iOS

Trong `.inGracePeriod`, hiển thị thông báo nhẹ: “Thanh toán gia hạn đang gặp vấn đề; Pro vẫn còn hoạt động trong thời gian cho phép. Hãy kiểm tra phương thức thanh toán trong tài khoản App Store.” Trong `.inBillingRetryPeriod` **không có quyền**, hiển thị “Pro tạm ngừng do thanh toán gia hạn chưa hoàn tất; gói có thể được khôi phục khi App Store thu phí thành công”. Có thể hướng user tới trang quản lý payment trong App Store theo cách được Apple hỗ trợ; không yêu cầu nhập Apple ID/password/card details trong WebView của ứng dụng.

Không phát prompt mỗi lần mở screen hoặc tự thử một external payment để “sửa” subscription App Store. Việc cập nhật phương thức thanh toán do cửa hàng/người dùng kiểm soát; app chỉ **đối soát và khôi phục quyền** sau khi Apple báo giao dịch hợp lệ.

## 6. Hợp nhất hai nền tảng vào một hợp đồng entitlement

### 6.1. Nguồn thật khác nhau, quyết định nghiệp vụ thống nhất

Đề xuất mô hình phía backend:

```text
AppAccount
    accountKey
    tenantKey
    sessionPolicy

StoreSubscription
    store = PLAY | APP_STORE
    environment = SANDBOX | PRODUCTION
    storeSubscriptionIdentity / purchaseToken
    originalTransactionID?
    productID
    subscriptionGroup / basePlan?
    ownerAccountKey
    sourceState
    providerPaidThrough?
    providerGraceUntil?
    inBillingRetry?
    renewalIntent?
    providerLastVerifiedAt
    providerEventSequence?

EntitlementProjection
    ownerAccountKey
    capability = PRO_REPORTS
    access = ACTIVE | GRACE | SUSPENDED | EXPIRED | REVOKED |
             UNKNOWN
    effectiveUntil?
    reasonCode
    sourceSubscriptionIdentity
    revision
    reconciledAt

StoreEventInbox
    platform
    environment
    eventIdentity
    storeSubscriptionIdentity
    eventType
    rawPayloadHash
    receivedAt
    verifiedAt
    processedAt
```

Các trường có dấu hỏi là optional tùy store/model, không giả mọi provider đều trả trường cùng tên. `StoreEventInbox` có idempotency key để **không xử lý event duplicate nhiều lần**; `EntitlementProjection` là snapshot server đã xác minh để mobile và API đọc.

### 6.2. Canonical result và nguyên nhân

Thay vì chỉ lưu `isPremium: Bool`, có thể trả:

```json
{
  "accountKey": "opaque-A",
  "capability": "PRO_REPORTS",
  "access": "GRACE",
  "canUsePaidFeatures": true,
  "reasonCode": "PLAY_GRACE_VERIFIED",
  "effectiveUntil": "2027-02-04T00:00:00Z",
  "checkedAt": "2027-02-02T10:00:00Z",
  "revision": 18
}
```

API trên là **hợp đồng nội bộ minh họa**, không phải SDK store. `canUsePaidFeatures` được quyết định **bởi server** theo verified source, account binding và capability mapping. Client không được tự thay `access` thành `ACTIVE` vì banner error đã biến mất.

### 6.3. Một bảng ánh xạ chung

| Source state đã verify | Canonical access | User-facing message |
|---|---|---|
| Play ACTIVE | `ACTIVE` | “Pro đang hoạt động” |
| Play IN_GRACE_PERIOD | `GRACE` | “Pro còn dùng trong grace; cập nhật thanh toán” |
| Play ON_HOLD | `SUSPENDED` | “Pro tạm ngưng; kiểm tra thanh toán trên Google Play” |
| Play EXPIRED | `EXPIRED` | “Gói đã hết hiệu lực” |
| Apple subscribed | `ACTIVE` | “Pro đang hoạt động” |
| Apple inGracePeriod | `GRACE` | “Pro còn dùng trong grace; cập nhật thanh toán trên App Store” |
| Apple inBillingRetryPeriod | `SUSPENDED` | “Pro tạm ngưng dù App Store đang retry” |
| Apple expired | `EXPIRED` | “Gói đã hết hiệu lực” |
| Verified refund/revoked | `REVOKED` | “Giao dịch đã bị thu hồi” |
| Unknown/unverified | `UNKNOWN` | “Chưa thể kiểm tra quyền, thử lại” |

**Canonical `SUSPENDED`** có thể gom hai tình huống UI: Play `ON_HOLD` và Apple `inBillingRetryPeriod` (không grace), nhưng **sourceReason phải giữ riêng** cho support, UX sửa payment, metrics và debugging. Đừng biến hết trạng thái suspended thành “người dùng tự hủy gói”.

### 6.4. Bản đồ từ tín hiệu tới quyết định

```mermaid
flowchart TD
    N["Store event / app purchase observation / periodic reconciliation"] --> V["Verify source and account ownership"]
    V --> Q{"Which store?"}
    Q -->|"Google Play"| P["Call subscriptionsv2.get and read subscriptionState"]
    Q -->|"App Store"| A["Verify JWS / call App Store Server API"]
    P --> MAP["Map store state to entitlement candidate"]
    A --> MAP
    MAP --> G{"Any valid entitlement for this capability?"}
    G -->|"Yes, paid or grace"| AL["ACTIVE / GRACE"]
    G -->|"No verified entitlement"| DE["SUSPENDED / EXPIRED / REVOKED"]
    G -->|"Verification unavailable"| UN["UNKNOWN + bounded cache policy"]
    AL --> TX["Atomic, revisioned entitlement update"]
    DE --> TX
    UN --> TX
    TX --> MOB["Mobile renders UX and server enforces API access"]
```

Không chỉ dựa vào một subscription khi sản phẩm hỗ trợ **nhiều cấp gói hoặc Family Sharing**; giải quyết `Any valid entitlement` theo **từng capability**, hợp đồng sharing và đúng account. Khi nguồn chưa xác minh được, `UNKNOWN` không được tự đổi thành `ACTIVE` vô hạn.

## 7. Backend reconciliation, idempotency và xử lý sai thứ tự

### 7.1. Cùng một subscription có nhiều nguồn cập nhật

Một giao dịch hoặc trạng thái gia hạn có thể được quan sát bởi:

1. Client Android khi `queryPurchasesAsync` trả purchase token.
2. Play RTDN sau khi state đổi.
3. Client iOS qua `Product.SubscriptionInfo.Status`, `Transaction.updates` hoặc `currentEntitlements`.
4. App Store Server Notifications V2.
5. Một job backend định kỳ tự đối soát các subscriptions có quyền/trạng thái cần chú ý.
6. User bấm nút “Thử kiểm tra lại quyền” sau khi cập nhật payment method.

**Không có thứ tự giao nhận tuyệt đối** giữa các nguồn này. Một RTDN báo hold có thể đến sau sự kiện recovered; một notification `DID_FAIL_TO_RENEW` có thể tới sau `DID_RENEW/BILLING_RECOVERY`. Khi đó **không apply payload cũ để đảo ngược trạng thái hiện tại**.

### 7.2. Quy trình ingest webhook

```mermaid
sequenceDiagram
    participant ST as Store provider
    participant WH as Verified webhook inbox
    participant API as Store server API
    participant DB as Entitlement database
    participant APP as Mobile app
    ST->>WH: Event: hold/retry/grace/recovery
    WH->>WH: Authenticate provider; verify payload/JWS
    WH->>DB: Insert event ID/hash IF ABSENT
    WH->>API: Fetch current subscription for store identity
    API-->>WH: Verified current state, expiry/grace
    WH->>DB: Transaction: compare owner, revision; update entitlement
    DB-->>WH: New canonical entitlement revision
    APP->>DB: Authorized GET entitlement
    DB-->>APP: ACTIVE / GRACE / SUSPENDED
```

Play RTDN qua Google Cloud Pub/Sub cần **xác thực transport/nguồn** và query Developer API, không nhận JSON do bất kỳ HTTP client nào gửi như event chính thức. Apple V2 `signedPayload` cần **xác minh JWS/trust chain, bundle, environment**; chỉ decode payload không phải verification. Giữ credential Google Developer API/App Store Server API **trên server**, không nhúng vào ứng dụng.

### 7.3. Idempotency theo event và trạng thái

Hai lớp khác nhau:

- **Webhook inbox dedup:** cùng `providerNotificationID` hoặc delivery event identity có thể được gửi N lần; chỉ một sự kiện logic được xử lý một lần hoặc đánh dấu đã xử lý. Tránh xử lý double trigger.
- **Entitlement projection reconciliation:** ngay cả **những events khác nhau** có thể mô tả một state provider đã lỗi thời; phải lấy current verified provider state và so revision/order, không vì chúng là event khác nhau mà cứ apply state.

Ví dụ:

```text
T0 Play API: ON_HOLD -> server entitlement=SUSPENDED rev=7
T1 Play API: ACTIVE after recovery -> entitlement=ACTIVE rev=8
T2 Old SUBSCRIPTION_ON_HOLD RTDN delivered again

Correct:
    Requery Play API at T2 -> ACTIVE
    Dedup or reconcile -> remain ACTIVE rev=8

Wrong:
    apply event name directly -> SUSPENDED rev=9
```

Số revision `rev=8` ở đây là **revision DB ứng dụng**, không phải số phiên bản tự động của Play. Nếu Store API không thể truy vấn vì lỗi mạng, không coi notification cũ là bằng chứng đủ để thu hồi hoặc mở quyền ngay; áp dụng policy `UNKNOWN`/backoff có giới hạn.

### 7.4. Model DB và khóa duy nhất

```sql
-- Lược đồ khái niệm, không phải migration đầy đủ.
CREATE TABLE store_subscriptions (
    store TEXT NOT NULL,
    environment TEXT NOT NULL,
    store_identity TEXT NOT NULL,
    app_account_key TEXT NOT NULL,
    store_product_id TEXT NOT NULL,
    last_verified_source_state TEXT NOT NULL,
    store_expiry_at TEXT,
    grace_ends_at TEXT,
    billing_retry_flag INTEGER,
    last_verified_at TEXT NOT NULL,
    projection_revision BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (store, environment, store_identity)
);

CREATE TABLE store_event_inbox (
    store TEXT NOT NULL,
    environment TEXT NOT NULL,
    event_identity TEXT NOT NULL,
    store_identity TEXT NOT NULL,
    received_at TEXT NOT NULL,
    verified_at TEXT,
    processing_state TEXT NOT NULL,
    PRIMARY KEY (store, environment, event_identity)
);

CREATE TABLE account_entitlements (
    app_account_key TEXT NOT NULL,
    capability TEXT NOT NULL,
    entitlement_state TEXT NOT NULL,
    entitlement_until TEXT,
    source_identity TEXT,
    revision BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (app_account_key, capability)
);
```

Chú ý: `store_identity` cần định nghĩa khác nhau theo platform: Play purchase token với lineage thông qua linked token; Apple original transaction/subscription group với **từng renewal transaction ID** làm chứng cứ kỳ mới. Backend cần bảo vệ dữ liệu nhạy cảm, xử lý key rotation, xác thực ownership, index per app/tenant, ledger/audit và migration thực tế. **Không dùng một original transaction ID để dedup và bỏ mọi renewals**.

### 7.5. Một reducer thuần để tổng hợp các nguồn quyền

```kotlin
import java.time.Instant

enum class SourceAccess { PAID, GRACE, BLOCKED, UNKNOWN }
enum class Capability { PRO_REPORTS, ADVANCED_OCR }

data class VerifiedCapabilitySource(
    val account: String,
    val capability: Capability,
    val access: SourceAccess,
    val validUntil: Instant?,
    val revoked: Boolean,
    val verifiedAt: Instant
)

data class CapabilityResult(
    val canUse: Boolean,
    val needsRecheck: Boolean
)

fun combineVerifiedSources(
    account: String,
    capability: Capability,
    candidates: List<VerifiedCapabilitySource>,
    asOf: Instant
): CapabilityResult {
    val scoped = candidates.filter {
        it.account == account && it.capability == capability
    }

    val allowed = scoped.any {
        !it.revoked &&
        (it.access == SourceAccess.PAID ||
            it.access == SourceAccess.GRACE) &&
        it.validUntil != null &&
        asOf.isBefore(it.validUntil)
    }

    return CapabilityResult(
        canUse = allowed,
        needsRecheck = !allowed &&
            scoped.any { it.access == SourceAccess.UNKNOWN }
    )
}
```

Ví dụ này chỉ tính **có ít nhất một source quyền hợp lệ** và nhu cầu recheck, không tự đánh đồng “một basic subscription” với “một ProBusiness entitlement”: `capability` phải được product-to-feature mapping đúng. `verifiedAt` cần có freshness check ở lớp gọi; **không cấp vô hạn từ snapshot cũ**. Trong backend, quyết định trên chỉ được chạy sau provider verification và account binding, còn transaction DB phải bảo đảm không ghi đè projection bằng bản cũ.

### 7.6. Không dựa hoàn toàn vào timestamp nhận sự kiện

Timestamp `receivedAt` do backend tạo khi webhook tới **không** là thứ tự business của trạng thái store. Sự kiện có thể trễ, duplicate hoặc được phát lại sau khi hệ thống retry. Hãy:

1. Verify nguồn.
2. Dùng store identity/lineage để fetch **current** state.
3. Nếu state query thất bại, giữ retry/inbox, không ép active/hold theo event name.
4. Áp dụng projection update dưới transaction với **monotonic revision** nội bộ, scope đúng account.
5. Ghi audit lý do, provider dates và trạng thái trước/sau để hỗ trợ khách hàng.

Thứ tự theo `eventDate` cũng chưa đủ khi có **nhiều transaction nguồn** (Family Sharing, thay đổi gói, renewal, upgrade). Cần resolver biết provider semantics, không chỉ `MAX(timestamp)`.

### 7.7. Timeout lúc đang xử lý

```text
00:00:00  Apple server notification says GRACE_PERIOD_EXPIRED.
00:00:01  Backend attempts App Store Server API query.
00:00:02  API times out.
00:00:03  Mobile opens Pro report.
```

Backend không nên tự giả `ACTIVE` vĩnh viễn vì không query được, cũng không nên kết luận “người dùng gian lận” vì API tạm lỗi. Thiết kế **bounded verification freshness policy**, có trạng thái `UNKNOWN` và UI thông tin rõ. Những tác vụ cần kiểm quyền trên server có thể tạm từ chối trả phí khi không có quyền đã verified còn hiệu lực; **nháp được lưu** để người dùng không mất dữ liệu.

### 7.8. Session fence và account ownership

Ví dụ:

```text
A/G11 mua subscription trên iPhone.
A logout, B/G12 login.
Apple DID_RENEW/BILLING_RECOVERY arrives for originalTransactionID S-A.

Correct:
    verify S-A owner = account A
    update A entitlement only
    do not publish Pro to B, even if B is current UI account.
```

Ngược lại, nếu A login lại G13, quyền A đã được backend cập nhật có thể được tải lại; không bắt A mua tiếp vì epoch G11 đã hết. **Session generation** ngăn callback cũ ghi UI sai; **subscription owner** thuộc account A là quan hệ riêng, có thể tồn tại qua các lần login.

### 7.9. Client API và quyền tại backend

Ứng dụng có thể dùng endpoint nội bộ:

```http
GET /api/me/entitlements/PRO_REPORTS
Authorization: Bearer <user-session-token>
```

Response do server xác thực account:

```json
{
  "capability": "PRO_REPORTS",
  "access": "SUSPENDED",
  "source": "PLAY_ACCOUNT_HOLD",
  "canUse": false,
  "verificationState": "VERIFIED",
  "lastCheckedAt": "2027-02-05T10:00:00Z",
  "revision": 31
}
```

Không lấy `appAccountKey` tùy ý từ query để trả quyền người khác; server định danh từ session. Trường `source` không chứa purchase token/JWS thô. Với lỗi backend, trả `UNKNOWN`/retryable error cụ thể, không serialize `canUse=true` mặc định cho mọi lỗi.

## 8. Offline-first và vòng đời ứng dụng

### 8.1. Khi máy mất mạng lúc grace sắp hết

Ứng dụng kiểm kê có thể cần tạo báo cáo từ dữ liệu đang có dù không có Internet. Chính sách có thể phân biệt:

| Tính năng | Khi quyền Pro chưa xác minh được do offline | Khuyến nghị |
|---|---|---|
| Xem/sửa phiếu kiểm kê cơ bản | Không phụ thuộc Pro | **Không xóa/chặn dữ liệu cơ bản** |
| Lưu nháp báo cáo Pro đã nhập | Có thể giữ local | Lưu nháp để tránh mất dữ liệu |
| Xuất báo cáo Pro offline | Phụ thuộc verified cached entitlement và policy | Chỉ cho nếu cache **còn hiệu lực và được phép** |
| Đồng bộ báo cáo Pro lên server | Có API account authorization | Server kiểm quyền ở thời điểm xử lý |
| Xem lịch sử đã tạo trước khi mất Pro | Product/retention policy | Không tự xóa lịch sử do payment hold |
| Nâng gói/cập nhật phương thức thanh toán | Cần store/network | Hiển thị đường mở store khi có mạng |

Đừng tự thêm 30 ngày grace của ứng dụng chỉ vì backend không gọi được store; nếu muốn offline exception, phải có **business policy riêng, được ghi nhận**, không quảng cáo đó là quyền được Google/Apple xác nhận.

### 8.2. Entitlement cache nên lưu gì?

```text
OfflineEntitlementSnapshot:
    accountKey = A
    capability = PRO_REPORTS
    lastVerifiedAccess = GRACE
    lastProviderVerifiedAtUtc
    verifiedEntitlementUntilUtc
    localCacheIssuedAt
    maxOfflineStalenessPolicy
    snapshotRevision
    signature / integrity metadata if architecture requires
```

**Quy tắc an toàn:** khi offline, không kéo `verifiedEntitlementUntilUtc` xa hơn bằng thời điểm user mở app. Một cache grace có expiry trong quá khứ không được xem là quyền còn hiệu lực chỉ vì user tắt mạng. Để chống thay đổi đồng hồ, cân nhắc server-issued lease, monotonic time trên session hiện tại và chống rollback phù hợp threat model; không thể bảo đảm chống gian lận hoàn toàn bằng đồng hồ máy cá nhân.

### 8.3. App resume và process death

```text
T0 iOS receives inGracePeriod, stores bounded snapshot.
T1 App terminated by OS.
T2 Grace expires, Apple continues billing retry.
T3 App relaunches, old UI view model still thinks PRO=true.
```

Ở T3 phải load **current server entitlement hoặc StoreKit statuses** và không cho phép view model cũ tự ghi `Pro=true`. Nếu offline, dùng bounded cache policy; nếu grace đã hết theo verified expiry, **ngừng quyền paid-only** dù lần cuối trong RAM là true. Tương tự Android WorkManager có thể thức dậy sau hold, nhưng worker chỉ sync/refresh; không tự cấp Pro.

### 8.4. Background tasks không phải cron thanh toán

Android WorkManager hoặc iOS BGTaskScheduler **không đảm bảo chạy đúng phút** grace hết; thiết bị có thể tắt, tắt background refresh, force-quit hoặc mất mạng. Entitlement server cần dựa vào provider notification/API, còn client check quyền khi:

- Đăng nhập/mở paywall/mở tính năng Pro.
- App foreground/resume hoặc account switch.
- Người dùng nhấn “Kiểm tra lại thanh toán”.
- Nhận server push entitlement revision, nhưng chỉ dùng như **wake-up**, không làm nguồn đáng tin.

Không lập timer mỗi phút để liên tục gọi Play/Apple API bằng client credentials; privileged store APIs dùng backend, tuân quota/backoff/verification policy.

### 8.5. Kiểm dữ liệu khi quyền Pro mất tạm thời

Khi Google Play ON_HOLD hoặc App Store billing retry ngoài grace:

1. Không xóa toàn bộ báo cáo/ảnh người dùng đã lưu.
2. Không tự đăng xuất người dùng: **lỗi thanh toán ≠ tài khoản bị thu hồi xác thực**.
3. Có thể tạm khóa hành động **xuất báo cáo nâng cao mới** nhưng giữ quyền đọc/dữ liệu cơ bản theo hợp đồng.
4. Hiển thị trạng thái payment và nút mở store để sửa phương thức thanh toán.
5. Khi recovery được verified, mở lại Pro **không buộc tạo báo cáo mới từ đầu**.
6. Nếu có policy xóa dữ liệu sau khi gói hết hạn lâu ngày, phải tách khỏi trạng thái hold ngắn hạn, thông báo rõ và tuân retention.

### 8.6. Đừng để callback cũ phục hồi nhầm UI

Ở Android Compose/SwiftUI, callback fetch entitlement có thể đến sau khi user logout A và login B:

```text
T0 A/G11 GET /entitlements starts.
T1 A logout; B/G12 login.
T2 A entitlement response = ACTIVE arrives.

Wrong: uiState.isPro = true for B.

Correct: match response account/session generation
         before updating B UI; discarded stale result.
```

Backend vẫn cập nhật entitlement thực cho A, nhưng **không leak** capability, thông báo thanh toán, email, hóa đơn hoặc subscription status của A sang B. Tài khoản App Store/Google Play trên thiết bị không tự bằng tài khoản app đang mở.

## 9. UX khi gia hạn lỗi: giúp sửa thanh toán, tránh đổ lỗi cho người dùng

### 9.1. Thông điệp cần nói rõ quyền hiện tại

| Platform + state | Thông điệp phù hợp | CTA |
|---|---|---|
| Play IN_GRACE_PERIOD | “Pro vẫn đang hoạt động; thanh toán gia hạn cần được cập nhật.” | “Cập nhật trên Google Play” |
| Play ON_HOLD | “Pro đang tạm ngừng do chưa thể gia hạn thanh toán.” | “Khắc phục thanh toán / Kiểm tra lại” |
| Play ACTIVE sau recovery | “Gói Pro đã được khôi phục.” | “Tiếp tục công việc” |
| Apple inGracePeriod | “Pro vẫn còn hoạt động trong thời gian gia hạn được phép.” | “Kiểm tra thanh toán trong App Store” |
| Apple inBillingRetryPeriod | “Pro tạm ngừng, App Store vẫn đang thử gia hạn.” | “Cập nhật phương thức thanh toán” |
| Apple subscribed sau billing recovery | “Thanh toán đã hoàn tất; Pro hoạt động trở lại.” | “Tiếp tục công việc” |
| Không query được store/API | “Chưa thể kiểm tra giấy phép lúc này.” | “Thử lại khi có mạng” |

Không dùng câu “Tài khoản bị khóa vì nợ phí” khi người dùng chỉ gặp một lỗi thu phí. Không báo “Đã hủy gói” cho `ON_HOLD` hoặc `.inBillingRetryPeriod`; trạng thái subscription có thể được khôi phục và còn cần hướng dẫn sửa payment method.

### 9.2. Mẫu banner cho Play grace

```text
┌────────────────────────────────────────────────────┐
│ Thanh toán Pro cần được cập nhật                  │
│                                                    │
│ Pro của bạn vẫn hoạt động trong thời gian grace.  │
│ Nếu vấn đề chưa được khắc phục, quyền có thể      │
│ tạm ngưng sau thời hạn cửa hàng xác nhận.         │
│                                                    │
│ [Cập nhật thanh toán trên Google Play]            │
│ [Để sau]                                           │
└────────────────────────────────────────────────────┘
```

Nếu backend có `graceEndsAt` verified, có thể hiển thị mốc cụ thể **với múi giờ/định dạng phù hợp** và refresh khi state đổi. Nếu không có verified date, **không bịa “còn đúng 3 ngày”**. Tránh countdown tự gia hạn khi app offline; thời gian hiển thị có thể cũ và cần nhãn lần kiểm tra gần nhất.

### 9.3. Khi hold hoặc retry ngoài grace

```text
Pro reports: Temporarily unavailable
Saved drafts: Retained
Basic inventory tasks: Available

Reason:
    Google Play account hold
    OR App Store billing retry after grace

Actions:
    Manage payment in the respective store
    Check entitlement again
    Contact support without sharing card details
```

Không ép user **mua thêm một subscription mới** trong khi store đang thử thu kỳ cũ; có thể phát sinh đăng ký trùng hoặc quyền khó đối soát. Cần kiểm tình trạng current subscription và storefront guidelines trước khi đưa CTA mua lại. Nếu đã hết hạn hoàn toàn và user tự chọn mua mới, flow đi theo quy tắc store và account ownership.

### 9.4. Accessibility và quyền riêng tư

- Không dùng màu cam/đỏ làm thông tin duy nhất; trạng thái phải có chữ.
- TalkBack/VoiceOver đọc được mốc ngày, nút cập nhật và tình trạng quyền.
- Không hiển thị số thẻ, địa chỉ billing hoặc tên Apple ID/Google Account của người dùng trong banner/logs.
- Không gửi notification công khai trên màn khóa ghi số tiền hoặc lý do ngân hàng từ chối nếu privacy policy không cho phép.
- Không nhắc thanh toán mỗi lần render Compose/SwiftUI view; áp dụng frequency cap phù hợp.
- Nếu active account là B, không cho B thấy thông tin thanh toán hay trạng thái của A.
- Nút “Kiểm tra lại” phải fetch canonical state, không tự set quyền active để chiều lòng người dùng.

## 10. Ma trận kiểm thử grace, hold và billing retry

Unit tests kiểm **bảng quyết định**, integration tests kiểm **transaction/backend/API/Webhook**, sandbox/device tests kiểm **StoreKit/Play/OS lifecycle**. Đừng chỉ test “mua được gói lần đầu”; lỗi gia hạn xảy ra theo thời gian và thường khi app không chạy.

### 10.1. Trạng thái nền tảng và quyền

| Mã | Tình huống | Kỳ vọng |
|---|---|---|
| SUB-001 | Play `ACTIVE`, verified expiry tương lai | Cấp Pro |
| SUB-002 | Play silent grace còn `ACTIVE` dù có failed-payment log | **Không khóa Pro** |
| SUB-003 | Play `IN_GRACE_PERIOD`, expiry hiện hành tương lai | Cấp Pro trong grace |
| SUB-004 | Play grace hết, API báo `ON_HOLD` | Ngừng Pro từ gói đó |
| SUB-005 | Play đang `ON_HOLD`, retry payment vẫn còn | Không tự bật Pro |
| SUB-006 | Play `ON_HOLD` -> `RECOVERED/ACTIVE` | Khôi phục Pro sau verify |
| SUB-007 | Play recovery trong grace | Pro liên tục, lịch gia hạn theo provider |
| SUB-008 | Play recovery từ account hold | Pro trở lại, ngày gia hạn mới theo API |
| SUB-009 | Play user canceled auto-renew, expiry vẫn tương lai | Còn quyền paid period khi đủ điều kiện |
| SUB-010 | Play `EXPIRED` và không có quyền khác | Không Pro |
| SUB-011 | Play `PENDING` | Không grant |
| SUB-012 | Play refunded/revoked | Thu hồi quyền từ giao dịch đó |

### 10.2. App Store states, retry và grace

| Mã | Tình huống | Kỳ vọng |
|---|---|---|
| SUB-013 | Apple `.subscribed`, future expiry | Có quyền |
| SUB-014 | Apple `.inGracePeriod`, grace end tương lai | Có quyền |
| SUB-015 | Apple `.inGracePeriod` nhưng `isInBillingRetry=true` | **Vẫn có quyền** trong grace |
| SUB-016 | Apple `.inBillingRetryPeriod`, không có quyền khác | Không Pro |
| SUB-017 | Apple `isInBillingRetry=true` nhưng `gracePeriodExpirationDate=nil` | Không tự suy có grace |
| SUB-018 | Apple `.inGracePeriod` tại đúng `graceEnd` loại trừ | Không tiếp tục grace cũ nếu chưa recovered |
| SUB-019 | Apple `.expired` | Không quyền từ subscription đó |
| SUB-020 | Apple `.revoked` | Không quyền từ subscription đó |
| SUB-021 | Apple Server API `status=3` | Billing retry, không entitlement |
| SUB-022 | Apple Server API `status=4` | Billing grace, còn quyền |
| SUB-023 | Apple `DID_RENEW/BILLING_RECOVERY` | Xác minh renewed transaction rồi khôi phục |
| SUB-024 | Apple không bật/không đủ điều kiện grace | Failed renewal không tự được Pro thêm ngày |

### 10.3. Giới hạn thời gian và trạng thái khác nhau

| Mã | Tình huống | Kỳ vọng |
|---|---|---|
| SUB-025 | `asOf` trước grace-end 1 giây, provider còn grace | Còn quyền |
| SUB-026 | `asOf` đúng grace-end, provider chuyển hold/retry | Hết quyền grace |
| SUB-027 | `asOf` sau grace-end 1 giây | Không dùng cache grace để mở Pro |
| SUB-028 | Client clock bị chỉnh lùi 3 ngày | Backend/verified lease chống kéo dài quyền |
| SUB-029 | Provider kéo grace expiry hợp lệ | Snapshot được đối soát và cập nhật |
| SUB-030 | Cấu hình grace đổi sau khi người dùng đã vào grace | Không tự áp cấu hình mới hồi tố |
| SUB-031 | Play plan grace cấu hình 0, còn silent ACTIVE | Không cắt sớm theo config 0 |
| SUB-032 | Apple billing retry kéo dài sau grace | Không dùng retry-end thay grace-end |
| SUB-033 | Canceled auto-renew trong kỳ đã trả tiền | Không khóa ngay nếu chưa revoke |
| SUB-034 | Refund có hiệu lực trước expiry | Thu hồi theo verified revocation |
| SUB-035 | Gia hạn thành công với expiry mới | Không giữ expiry cũ |
| SUB-036 | Subscription tháng 12/1 có tháng dài ngắn khác nhau | Không `+30 days` tùy ý |

### 10.4. Backend webhook, source verification và thứ tự

| Mã | Tình huống | Kỳ vọng |
|---|---|---|
| SUB-037 | Play `SUBSCRIPTION_ON_HOLD` RTDN | Gọi subscriptionsv2.get rồi cập nhật |
| SUB-038 | Play `SUBSCRIPTION_RECOVERED` RTDN | Gọi API và grant lại đúng owner |
| SUB-039 | Play ON_HOLD event tới sau RECOVERED | Không rollback entitlement ACTIVE |
| SUB-040 | Apple `DID_FAIL_TO_RENEW/GRACE_PERIOD` | Verify JWS và grace |
| SUB-041 | Apple `GRACE_PERIOD_EXPIRED` | Query current status, không tự gia hạn grace |
| SUB-042 | Apple `DID_RENEW/BILLING_RECOVERY` | Verify renewed transaction |
| SUB-043 | Apple `DID_FAIL_TO_RENEW` cũ tới sau recovery | Không rollback active |
| SUB-044 | Webhook duplicate 4 lần | Một logical inbox event |
| SUB-045 | Webhook fake/unverified JWS | Không cấp hoặc tước quyền theo payload giả |
| SUB-046 | Store API timeout | Retry/UNKNOWN, không giả state |
| SUB-047 | Cross-environment sandbox token trên production | Từ chối/mapping đúng môi trường |
| SUB-048 | Token thuộc package/bundle khác | Không claim entitlement |
| SUB-049 | Provider state đổi nhưng webhook mất | Periodic/on-demand reconcile phát hiện |
| SUB-050 | Renewal transaction mới cùng original transaction ID | Cập nhật kỳ mới, không dedup nhầm |

### 10.5. Account, capability và family

| Mã | Tình huống | Kỳ vọng |
|---|---|---|
| SUB-051 | A mua Play, B login khi hold event tới | Chỉ thay entitlement A |
| SUB-052 | A logout/login lại với epoch mới | Quyền account A vẫn được khôi phục từ backend |
| SUB-053 | B cố claim token subscription A | Account binding chặn |
| SUB-054 | iOS group có status expired và subscribed hợp lệ khác | Không deny cả group do một entry |
| SUB-055 | Một source chỉ cấp Basic, source khác cấp Business | Tính quyền đúng capability tier |
| SUB-056 | Family Sharing status hợp lệ | Tính theo điều kiện sharing/ownership |
| SUB-057 | Status `unverified` trên iOS | Không dùng làm grant |
| SUB-058 | Backend đã revoke A nhưng B còn subscription riêng | Không xóa B |
| SUB-059 | Renewal status mới tới khi màn đang ở account B | UI B không nhận response A |
| SUB-060 | User mua hai subscriptions từ hai stores | Tổng hợp theo product/capability, không gộp trạng thái bằng một boolean |

### 10.6. Offline, UX và lifecycle

| Mã | Tình huống | Kỳ vọng |
|---|---|---|
| SUB-061 | App ở nền khi Play chuyển sang hold | Khi mở lại recheck, không giữ PRO=true RAM |
| SUB-062 | App bị kill khi Apple grace hết | Backend/server status quyết định khi relaunch |
| SUB-063 | Device offline trong verified grace còn thời hạn | Offline policy cho quyền có giới hạn |
| SUB-064 | Device offline khi verified grace đã hết | Không tiếp tục cấp grace bằng wall clock cũ |
| SUB-065 | Entitlement cache bị rollback/clock chỉnh | Chặn kéo dài quá policy |
| SUB-066 | Google account hold có 20 local drafts | Giữ drafts, không xóa dữ liệu |
| SUB-067 | Apple inBillingRetryPeriod, user mở Free inventory | Không khóa chức năng miễn phí |
| SUB-068 | User vừa sửa payment method trên Play | Nút recheck fetch backend, không tự set ACTIVE |
| SUB-069 | Android `queryPurchasesAsync` rỗng vì hold | Client không suy “chưa từng mua” |
| SUB-070 | StoreKit `currentEntitlements` rỗng khi retry | Dùng status/server để phân biệt retry/never purchased |
| SUB-071 | User đã tắt auto-renew nhưng paid period còn | UX nói còn hiệu lực đến ngày store-backed |
| SUB-072 | Notifications hiển thị thông tin thanh toán trên lock screen | Không lộ tài khoản/thẻ/số tiền riêng tư |

### 10.7. Recovery, thanh toán lại và phát hành

| Mã | Tình huống | Kỳ vọng |
|---|---|---|
| SUB-073 | Play recovery sau hold tạo expiry mới | Ghi theo provider, không tự giữ lịch cũ |
| SUB-074 | Apple billing recovery sau grace expired | Quyền mới từ renewed transaction verified |
| SUB-075 | User chưa recovery nhưng app hiển thị “đã khôi phục” | Test phát hiện UX sai |
| SUB-076 | User đổi payment method, store vẫn retry | Không tự yêu cầu mua gói thứ hai |
| SUB-077 | RTDN/Apple Server Notification backlog | Idempotent xử lý, không spam alerts |
| SUB-078 | Google Play Console grace/hold config đổi | Test base plan mới, không phá người đang grace |
| SUB-079 | Apple bật grace sandbox trước production | Test đủ eligibility và thời hạn |
| SUB-080 | StoreKit Test/Play tester có tốc độ kỳ hạn khác production | Dùng verified accelerated sandbox state, không hardcode real days |
| SUB-081 | Entitlement server unavailable | App phân biệt UNKNOWN với DENY và bảo vệ dữ liệu |
| SUB-082 | Chuyển account giữa lúc response in-flight | UI không leak trạng thái subscription |
| SUB-083 | Refund và recovery cùng gần thời điểm | Verify current provider state/lineage trước grant |
| SUB-084 | Phát hành app cũ + app mới cùng backend | Mapping states/version tương thích; không thêm quyền sai |

## 11. Các kiểm thử bằng mã

### 11.1. JUnit: Play grace còn quyền, hold mất quyền

```kotlin
import java.time.Instant
import org.junit.Assert.assertEquals
import org.junit.Test

class PlayEntitlementReducerTests {
    private val now = Instant.parse("2027-02-02T12:00:00Z")
    private val future = Instant.parse("2027-02-04T00:00:00Z")

    private fun snapshot(
        state: PlayLifecycleState,
        expiry: Instant? = future,
        owner: String = "A"
    ) = VerifiedPlaySnapshot(
        ownerAccount = owner,
        state = state,
        effectiveExpiry = expiry,
        fetchedAt = now,
        hasVerifiedRevocation = false
    )

    @Test
    fun graceRetainsAccess() {
        assertEquals(
            AccessDecision.ALLOW,
            playAccess(snapshot(PlayLifecycleState.IN_GRACE_PERIOD), "A", now)
        )
    }

    @Test
    fun accountHoldRevokesFromThisSource() {
        assertEquals(
            AccessDecision.DENY,
            playAccess(snapshot(PlayLifecycleState.ON_HOLD), "A", now)
        )
    }

    @Test
    fun silentGraceStillActiveMayRetainAccess() {
        assertEquals(
            AccessDecision.ALLOW,
            playAccess(snapshot(PlayLifecycleState.ACTIVE), "A", now)
        )
    }

    @Test
    fun oldGraceCannotPassExpiryBoundary() {
        assertEquals(
            AccessDecision.DENY,
            playAccess(
                snapshot(PlayLifecycleState.IN_GRACE_PERIOD),
                "A", future
            )
        )
    }

    @Test
    fun wrongAccountNeverClaimsPurchase() {
        assertEquals(
            AccessDecision.DENY,
            playAccess(snapshot(PlayLifecycleState.ACTIVE), "B", now)
        )
    }

    @Test
    fun unknownMustNotBecomeActive() {
        assertEquals(
            AccessDecision.UNKNOWN,
            playAccess(snapshot(PlayLifecycleState.UNKNOWN), "A", now)
        )
    }
}
```

Các tests chạy **domain reducer**, không tạo RTDN hay gọi Play API thật. Khi tích hợp, thêm test backend server verified source, purchase token owner, cache staleness và nhiều subscriptions cùng capability. Không suy từ pure test rằng Google Play sẽ luôn trả snapshot đúng thời điểm; đó là phần sandbox/device.

### 11.2. Swift XCTest: grace khác billing retry

```swift
import Foundation
import StoreKit
import XCTest

final class AppleEntitlementTests: XCTestCase {
    private let now = Date(
        timeIntervalSince1970: 1_800_000_000
    )

    private func snapshot(
        state: Product.SubscriptionInfo.RenewalState,
        retry: Bool,
        graceEnd: Date?
    ) -> AppleSubscriptionSnapshot {
        AppleSubscriptionSnapshot(
            productID: "inventory.pro.monthly",
            state: state,
            transactionExpiration: now.addingTimeInterval(86400),
            graceExpiration: graceEnd,
            isBillingRetry: retry
        )
    }

    func testGraceWithBillingRetryStillEntitles() {
        let s = snapshot(
            state: .inGracePeriod,
            retry: true,
            graceEnd: now.addingTimeInterval(3600)
        )
        XCTAssertEqual(appleAccess(s, asOf: now), .allowed)
    }

    func testRetryWithoutGraceDoesNotEntitle() {
        let s = snapshot(
            state: .inBillingRetryPeriod,
            retry: true,
            graceEnd: nil
        )
        XCTAssertEqual(appleAccess(s, asOf: now), .denied)
    }

    func testAtGraceEndDoesNotExtendByOneSecond() {
        let s = snapshot(
            state: .inGracePeriod,
            retry: true,
            graceEnd: now
        )
        XCTAssertEqual(appleAccess(s, asOf: now), .denied)
    }

    func testNoGraceExpiryNeedsVerification() {
        let s = snapshot(
            state: .inGracePeriod,
            retry: true,
            graceEnd: nil
        )
        XCTAssertEqual(
            appleAccess(s, asOf: now),
            .needsVerification
        )
    }
}
```

Đây là test xử lý **state có sẵn**, không phải một cuộc mua qua sandbox. `now` là mốc thời gian độc lập, cố định giúp tests tái lập. Khi ứng dụng đổi deployment target/StoreKit, kiểm biên dịch theo SDK và test tiếp với provider-verified snapshots. Nếu có một `Status` khác cấp quyền hợp lệ trong cùng group, backend phải kết hợp đúng entitlement thay vì dùng một quyết định `.denied` của source này cho cả account.

### 11.3. Integration test: hold notification đến muộn sau recovery

```text
Arrange:
    Account A has verified Play subscription S-1.
    Backend projection revision 10 = ON_HOLD.
    Fake Google API can return evolving current state.

Act:
    Current API becomes ACTIVE after recovery.
    Handle SUBSCRIPTION_RECOVERED -> projection rev11 ACTIVE.
    Later receive delayed SUBSCRIPTION_ON_HOLD RTDN.
    Handler queries current API -> still ACTIVE.

Assert:
    Projection remains ACTIVE for A.
    No second entitlement source is duplicated.
    No B account is modified.
    Audit records the delayed event without reverting state.
```

### 11.4. Integration test: Apple hết grace nhưng còn retry

```text
Arrange:
    App Store API status 4 GRACE, graceEndsAt = 04/03 00:00 UTC.
    Account A Pro is ACTIVE through grace.

Act:
    Receive verified GRACE_PERIOD_EXPIRED notification.
    App Store API now returns status 3 BILLING_RETRY.

Assert:
    Account A entitlement is SUSPENDED, not ACTIVE.
    In-app billing action points to App Store payment settings.
    A basic/offline drafts remain accessible.
    Later DID_RENEW/BILLING_RECOVERY + verified status 1
        restores Pro with new provider-backed expiry.
```

### 11.5. Integration test: một account khác đang ở màn hình

```text
Arrange:
    A/G11 has Play Pro in grace.
    A starts entitlement request and then logs out.
    B/G12 logs in.

Act:
    A request returns GRACE.
    Separate Apple subscription of B enters BILLING_RETRY.

Assert:
    A GRACE response never updates B UI.
    B entitlement decision uses B verified source.
    A Pro/account invoices are not exposed to B.
    A may reload its correct entitlement after login again.
```

### 11.6. Sandbox/device tests không thể thay bằng mock

- **Google Play Console/test purchases**: cấu hình grace/hold của base plan, thử payment decline, recover trong grace, recover từ hold và verify `subscriptionsv2.get`/RTDN.
- **Android app**: khi hold `queryPurchasesAsync` không còn trả subscription; app vẫn hiển thị đúng lý do từ backend.
- **Google silent grace**: chỉ kiểm trên môi trường/test plan hỗ trợ; không tự mô phỏng một hardcoded date để kết luận API sẽ báo `ACTIVE`.
- **Apple StoreKit Test + App Store sandbox**: bật Billing Grace Period cho sandbox, mô phỏng failed renewal, hết grace, billing retry và billing recovery.
- **Apple App Store Server Notifications V2**: verify signedPayload, subtype `GRACE_PERIOD`, `GRACE_PERIOD_EXPIRED`, `BILLING_RECOVERY`, duplicate/out-of-order.
- **Nhiều trạng thái Apple trong group**: Family Sharing/plan tiers nếu product hỗ trợ, đảm bảo một status hết hạn không xóa quyền khác.
- **Android/iOS offline**: đồng hồ chỉnh sai, process kill trong grace, relaunch khi hold/retry, backend unavailable.
- **Account switching**: A logout/B login trong lúc Play RTDN/Apple V2 cập nhật; UI và stored cache không lẫn dữ liệu.

## 12. Bài thực hành: Pro mất quyền lúc nào, khôi phục lúc nào?

### 12.1. Quy tắc dữ kiện của bài tập

Kiểm Kê Nhanh có một tính năng `PRO_REPORTS` chỉ dành cho khách hàng có entitlement hiện hành. Mọi subscription từ Play/App Store đều đã được **backend xác minh nguồn, product và app-account ownership**, trừ khi nhánh nói rõ là `UNKNOWN`. Các mốc ngày giờ là **UTC**, một khoảng quyền kết thúc theo **giới hạn trên loại trừ** (`asOf < end`). Sự kiện/khoảng trạng thái không có trong dữ kiện không được tự thêm.

**Sáu nhánh A–F độc lập:** không cộng thời gian, quyền, số webhook hoặc số tài khoản giữa các nhánh. Nên làm **từng nhánh trước khi xem đáp án ở mục 13**.

### 12.2. Nhánh A — Play silent grace, grace, hold và recovery

Giả định Play đã xác minh trạng thái cho account A như sau; các mốc được chọn cho bài tính, **không phải độ dài mặc định Play**:

| Khoảng thời gian UTC | Store-backed state | Ghi chú |
|---|---|---|
| Trước 01/02/2027 00:00 | `ACTIVE` đã trả tiền | Kỳ cũ |
| 01/02 00:00 đến trước 02/02 00:00 | `ACTIVE` | Renewal failed, Play silent grace |
| 02/02 00:00 đến trước 05/02 00:00 | `IN_GRACE_PERIOD` | Grace được Play xác nhận |
| 05/02 00:00 đến trước 07/02 15:00 | `ON_HOLD` | Chưa khắc phục được payment |
| Từ 07/02 15:00 | `ACTIVE` | Play báo `SUBSCRIPTION_RECOVERED`, xác minh expiry mới |

Câu hỏi:

1. Có được tắt Pro ngay lúc **01/02 01:00 UTC** vì renewal payment failed không?
2. Tại **03/02 12:00** user có Pro không? Nguyên nhân?
3. Tại đúng **05/02 00:00**, user có Pro từ subscription này không?
4. Tại **07/02 14:59**, user có Pro không?
5. Tại **07/02 16:00**, user có Pro không nếu backend đã verify `ACTIVE`?
6. Khoảng **tạm ngưng Pro liên tục** của nhánh này dài bao nhiêu giờ?
7. Ngày gia hạn tiếp theo sau khôi phục từ hold nên lấy từ đâu?

### 12.3. Nhánh B — Apple grace hết nhưng billing retry còn tiếp diễn

Giả định Apple cung cấp timeline đã verify, **độc lập với Play nhánh A**:

| Khoảng thời gian UTC | App Store status | Quyền từ subscription |
|---|---|---|
| Trước 01/03/2027 00:00 | `.subscribed` | Có |
| 01/03 00:00 đến trước 04/03 00:00 | `.inGracePeriod`, `isInBillingRetry=true` | Có |
| 04/03 00:00 đến trước 12/03 09:00 | `.inBillingRetryPeriod`, không còn grace | Không |
| Từ 12/03 09:00 | `.subscribed`, backend đã verify `DID_RENEW/BILLING_RECOVERY` | Có |

Không có entitlement nào khác của account trong nhánh này.

Câu hỏi:

1. Apple đang retry từ 01/03: có phải cả thời gian retry đều được cấp Pro không?
2. Tại **03/03 23:59:59** user còn Pro không?
3. Tại **04/03 00:00** user còn Pro không?
4. Tại **10/03 12:00** user còn Pro không dù `isInBillingRetry=true`?
5. Tại **12/03 10:00** user đã có Pro chưa?
6. Khoảng bị tạm ngưng liên tục dài bao nhiêu **ngày và giờ**, nếu dùng UTC?
7. Trên App Store Server API, status code ứng với **grace** và **billing retry không grace** lần lượt là gì?

### 12.4. Nhánh C — Nhiều Apple subscription statuses cùng group

Một người dùng của account C có ba `Status` **đã verify**, độc lập với nhánh B:

| Status | Product | State | Phạm vi cấp quyền |
|---|---|---|---|
| C1 | `pro.basic` | `.expired` | BASIC cũ không còn |
| C2 | `pro.business` | `.inBillingRetryPeriod`, không grace | BUSINESS hiện không có quyền |
| C3 | `pro.basic.family` | `.subscribed`, Family Sharing hợp lệ | BASIC đang có quyền |

Hai capabilities độc lập: `BASIC_REPORTS` và `BUSINESS_REPORTS`. Giả định **BASIC không tự cấp BUSINESS**, FAMILY source C3 được account C phép dùng và chưa hết hạn.

Câu hỏi:

1. Nếu code chỉ xét `statuses.first.state`, nó có thể đưa ra quyết định nào sai?
2. C có được dùng `BASIC_REPORTS` không?
3. C có được dùng `BUSINESS_REPORTS` không?
4. `isInBillingRetry` của C2 có khiến BUSINESS được cấp không?
5. Nếu C3 bị revoke mà C2 vẫn retry ngoài grace, còn capability nào được grant từ ba sources?
6. Cần dùng khóa nào để tránh dùng status của account C cho account khác?

### 12.5. Nhánh D — RTDN 12 callbacks nhưng chỉ ba chuyển trạng thái

Một subscription Play của account D có ba thay đổi trạng thái đã xác minh theo **thứ tự thực tế**:

1. `IN_GRACE_PERIOD` (event `E-G`).
2. `ON_HOLD` (event `E-H`).
3. `ACTIVE` sau `SUBSCRIPTION_RECOVERED` (event `E-R`).

Hệ thống nhận tổng cộng **12 webhook delivery callbacks**, phân bổ:

| Logical event | Số lần callback cùng event identity |
|---|---:|
| E-G | 4 |
| E-H | 3 |
| E-R | 5 |

**Lần callback đến cuối cùng** là một E-H bị gửi lại, sau khi E-R đã được backend áp dụng. Ở thời điểm đó, Google Play Developer API vẫn trả trạng thái hiện hành `ACTIVE`; giả định entitlement không bị revoke và paid expiry còn tương lai.

Câu hỏi:

1. Tổng số **unique logical events** là bao nhiêu?
2. Có bao nhiêu **callback occurrences trùng** vượt số unique events?
3. Backend có được lấy event cuối E-H để chuyển trạng thái hiện tại sang HOLD không?
4. Sau khi query current Play API, quyền cuối của account D là gì?
5. Nếu webhook inbox không có unique key, những lỗi nào có thể xảy ra?
6. Một account B đang mở UI trên cùng máy có được nhận entitlement của D không?

### 12.6. Nhánh E — Grace offline, giới hạn cache sáu giờ

Một account E có **Apple grace verified** trên server; app nhận snapshot đã ký/đối soát với:

```text
lastServerVerifiedAt = 2027-06-10 12:00 UTC
graceEndsAt         = 2027-06-12 00:00 UTC (exclusive)
offlineLeaseMaxAge  = 6 hours (exclusive)
app account         = E
capability          = PRO_REPORTS
```

Giả định app **offline liên tục sau 10/06 12:00**, server-issued lease có thể xác định thời gian trôi qua đáng tin trong phiên kiểm thử và **không có nguồn Pro khác**. Chính sách nội bộ: khi offline, chỉ cấp Pro nếu **cả verified grace chưa hết và tuổi lease nhỏ hơn 6 giờ**.

Câu hỏi:

1. Hạn sử dụng Pro **offline theo lease** là mốc nào, sớm hơn grace hay cache limit?
2. Tại **10/06 17:00** còn Pro offline không?
3. Tại đúng **10/06 18:00** còn Pro offline không?
4. Tại **10/06 19:00** còn Pro offline không?
5. Tại **12/06 00:00**, nếu chưa verify recovered, có được mở Pro chỉ từ snapshot này không?
6. Nếu user chỉnh ngày điện thoại về 09/06, app nên tin đồng hồ mới hay cần phòng vệ gì?
7. Nháp báo cáo đang soạn dở phải xử lý thế nào khi lease không còn hợp lệ?

### 12.7. Nhánh F — Hai account và hai capabilities

Một thiết bị có hai tài khoản app A và B, user chuyển A → B. Backend đã verified các nguồn quyền:

| Account | Capability | Nguồn và trạng thái |
|---|---|---|
| A | `PRO_REPORTS` | Google Play `ON_HOLD` |
| A | `ADVANCED_CHARTS` | Non-consumable **ACTIVE** và hợp lệ độc lập |
| B | `PRO_REPORTS` | App Store `.inGracePeriod` còn hiệu lực |
| B | `ADVANCED_CHARTS` | Không có entitlement |

Trong khi B đang hiển thị màn hình, một callback entitlement Pro của A/G11 trả về sau khi A đã logout; B đang ở G12. Không có quyền được chia sẻ qua Family Sharing hoặc chuyển nhượng giữa A/B ở nhánh này.

Câu hỏi:

1. Với **A**, hai capabilities nào được/không được dùng?
2. Với **B**, hai capabilities nào được/không được dùng?
3. Có bao nhiêu trong **bốn cặp account × capability** được cấp quyền?
4. Response của A/G11 có được đặt `isPro=true` vào state màn B/G12 không?
5. Có thể chặn tính năng `ADVANCED_CHARTS` của A chỉ vì Play Pro đang hold không?
6. Khi A login lại G13, Pro có tự active không nếu Play vẫn hold?
7. Nếu B hết grace và sang billing retry không grace, cặp nào trong bảng thay đổi?

### 12.8. Sản phẩm người học cần nộp

Hãy thiết kế:

1. **Bảng ánh xạ provider state → paid entitlement** cho Play và App Store, giữ sourceReason.
2. Sơ đồ/lưu đồ **Play grace → account hold → recovered** và **Apple grace → billing retry → recovered**.
3. Backend data model store subscriptions/entitlement revision/webhook inbox với account binding.
4. Client Kotlin/Swift đọc trạng thái, không coi presence trong `queryPurchasesAsync` hay `currentEntitlements` là toàn bộ lịch sử.
5. Reconciliation pipeline từ **RTDN/Apple Server Notifications V2** tới provider API và entitlement.
6. Chính sách Pro/offline drafts/bounded cache/account switching.
7. Đáp án số liệu/timeline A–F với timestamp UTC cụ thể; không cộng dữ kiện giữa nhánh.
8. Tối thiểu **3 unit tests, 3 integration tests, 8 sandbox/device tests**, trong đó bắt buộc có Play silent grace, Apple retry không grace, hold/recovery và webhook đến trễ.

## 13. Đáp án và cách tự đối chiếu

### 13.1. Nhánh A — Play: 63 giờ account hold

Theo giả định các đoạn trạng thái không chồng lấn và đã được Play xác minh:

| Mốc | Provider state | Quyền từ Pro |
|---|---|---|
| 01/02 01:00 | `ACTIVE` (silent grace) | **CÓ** |
| 03/02 12:00 | `IN_GRACE_PERIOD` | **CÓ** |
| 05/02 00:00 | `ON_HOLD` (đúng đầu khoảng hold) | **KHÔNG** |
| 07/02 14:59 | `ON_HOLD` | **KHÔNG** |
| 07/02 16:00 | `ACTIVE` sau verified recovery | **CÓ** |

Tính thời gian hold:

```text
Hold start: 2027-02-05 00:00 UTC
Recovery:   2027-02-07 15:00 UTC

Feb 05 00:00 -> Feb 07 00:00 = 2 days = 48 hours
Feb 07 00:00 -> Feb 07 15:00 = 15 hours
Total suspended = 48 + 15 = 63 hours.
```

Ngày gia hạn tiếp theo phải lấy từ **`lineItems[].expiryTime`/subscription state sau Play recovery**, không lấy ngày silent grace hoặc cộng cứng một tháng vào 01/02. Trong grace Play giữ quyền, trong account hold không cấp quyền, và khi recover thành công được grant lại theo verified API.

### 13.2. Nhánh B — Apple: retry không grace tạm ngưng 8 ngày 9 giờ

| Mốc | Apple verified state | Quyền |
|---|---|---|
| 03/03 23:59:59 | `.inGracePeriod` | **CÓ** |
| 04/03 00:00 | `.inBillingRetryPeriod` | **KHÔNG** |
| 10/03 12:00 | `.inBillingRetryPeriod`, `isInBillingRetry=true` | **KHÔNG** |
| 12/03 10:00 | `.subscribed` sau `DID_RENEW/BILLING_RECOVERY` | **CÓ** |

Tính thời gian:

```text
Grace ends:         2027-03-04 00:00 UTC
Billing recovery:   2027-03-12 09:00 UTC

Mar 04 00:00 -> Mar 12 00:00 = 8 days = 192 hours
Mar 12 00:00 -> Mar 12 09:00 = 9 hours
Total suspended = 192 + 9 = 201 hours
                = 8 days 9 hours.
```

Trong App Store Server API: **status 4 = Billing Grace Period**, **status 3 = Billing Retry Period** không còn grace. Apple vẫn retry payment không có nghĩa Pro vẫn active. Lần khôi phục lúc 12/03 09:00 là **một verified renewal mới**, không phải tự kéo dài grace cũ. Tất cả mốc là giả định của đề.

### 13.3. Nhánh C — Một status expired không phủ nhận nguồn quyền khác

| Capability | Nguồn hợp lệ | Quyền |
|---|---|---|
| `BASIC_REPORTS` | C3 Family Sharing `.subscribed` | **CÓ** |
| `BUSINESS_REPORTS` | C2 đang `.inBillingRetryPeriod` không grace | **KHÔNG** |

Nếu code chỉ xét C1 là `.expired`, nó có thể **khóa nhầm BASIC**, bỏ qua entitlement Family Sharing hợp lệ. Nếu chỉ nhìn C2 `isInBillingRetry=true` rồi grant, lại **mở nhầm BUSINESS**. Nếu C3 bị revoke trong khi C1 expired/C2 retry ngoài grace, không nguồn nào trong ba statuses còn cấp hai capabilities. Mọi status phải kiểm **subscription group, product-to-capability, verified ownership, app account C**; không dùng quyền của account khác.

### 13.4. Nhánh D — 12 callbacks, chỉ 3 logical events

```text
E-G callbacks = 4
E-H callbacks = 3
E-R callbacks = 5
Total callback deliveries = 4 + 3 + 5 = 12

Unique logical event identities = 3
Duplicate callback occurrences = 12 - 3 = 9
```

Webhook cuối là E-H **đến trễ**, nhưng current Google Play API vẫn trả `ACTIVE` do recovery; quyền cuối của D là **ACTIVE**, không phải HOLD. Backend cần unique `(store, environment, eventIdentity)` để chống xử lý duplicate, đồng thời **fetch current subscription** để event khác nhau nhưng stale không ghi đè state. Nếu không có dedup, có thể tạo nhiều audit/notifications/triggers và double side effects. D và B là hai account độc lập; trạng thái D không bao giờ được xuất hiện trong UI tài khoản B.

### 13.5. Nhánh E — Offline lease hết trước grace

Hai giới hạn:

```text
Provider grace end        = 2027-06-12 00:00 UTC
Server verified snapshot = 2027-06-10 12:00 UTC
Maximum offline lease age = 6 hours
Offline lease end        = 2027-06-10 18:00 UTC

Effective local limit = earlier of
    graceEnd and offlineLeaseEnd
  = 2027-06-10 18:00 UTC (exclusive).
```

| Thời điểm | Tuổi snapshot | Quyền Pro offline |
|---|---:|---|
| 10/06 17:00 | 5 giờ | **CÓ**, còn trong verified grace và lease |
| 10/06 18:00 | 6 giờ | **KHÔNG**, chạm giới hạn loại trừ |
| 10/06 19:00 | 7 giờ | **KHÔNG** |
| 12/06 00:00 | 36 giờ | **KHÔNG**, cả lease và grace đều hết |

Người dùng chỉnh clock về 09/06 **không được kéo dài lease**; ứng dụng dùng chống clock rollback/monotonic lease/server time phù hợp threat model. Khi không thể xác minh, lưu **nháp báo cáo trên thiết bị**, hiển thị “Chưa thể kiểm tra quyền Pro” và yêu cầu kết nối để đối soát; không xóa dữ liệu hay tự mở paid export vô hạn.

### 13.6. Nhánh F — Đếm đúng theo account và capability

| Account | Capability | Quyền |
|---|---|---|
| A | `PRO_REPORTS` (Play ON_HOLD) | **KHÔNG** |
| A | `ADVANCED_CHARTS` (non-consumable hợp lệ) | **CÓ** |
| B | `PRO_REPORTS` (Apple grace hợp lệ) | **CÓ** |
| B | `ADVANCED_CHARTS` (không có source) | **KHÔNG** |

```text
Granted account x capability pairs = 2 of 4.
```

Response Pro của A/G11 đến sau khi B/G12 login **không được đặt `isPro=true` cho B**. A vẫn dùng `ADVANCED_CHARTS` nhờ non-consumable độc lập dù Pro bị hold; không tước toàn bộ premium capabilities chỉ vì một subscription gặp lỗi. Khi A/G13 login lại, Pro vẫn **không active** nếu Play chưa được xác minh recovered. Nếu B hết grace và chuyển sang billing retry không grace, cặp **B/`PRO_REPORTS`** đổi từ CÓ sang KHÔNG, làm số cặp được grant còn **1/4**, trong khi A charts vẫn CÓ.

### 13.7. Đáp án nhanh đúng/sai

1. “Có lỗi thu phí gia hạn thì khóa Pro ngay” — **Sai** trong provider-verified grace/silent ACTIVE.
2. “Google Play account hold vẫn cấp Pro vì Google đang retry” — **Sai**.
3. “Apple `isInBillingRetry=true` thì Pro active” — **Sai** nếu không có grace/entitlement khác.
4. “Apple status 4 và status 3 đều là retry nên đều cho quyền” — **Sai**.
5. “Play `queryPurchasesAsync` rỗng chứng minh user chưa từng đăng ký” — **Sai**.
6. “`Transaction.currentEntitlements` rỗng đủ phân biệt không từng mua với đang retry” — **Sai**.
7. “RTDN/Webhook có thể đến sai thứ tự” — **Đúng**.
8. “Một status Apple expired đủ để chặn mọi Family Sharing khác” — **Sai**.
9. “Hết grace nhưng API đã verified recovered ACTIVE thì vẫn phải khóa” — **Sai**.
10. “Mất quyền Pro tạm thời nghĩa là phải xóa nháp” — **Sai**, trừ policy nghiệp vụ khác đã quy định rõ.

## 14. Lỗi thường gặp và cách phòng tránh

| Anti-pattern | Hậu quả | Giải pháp |
|---|---|---|
| `if (billingRetry) enablePro()` cho mọi store | Apple retry ngoài grace vẫn được Pro | Quyền dựa `.inGracePeriod`/verified state |
| `if (paymentFailed) disablePro()` | Khóa nhầm Play silent grace/grace và Apple grace | Provider entitlement authority |
| Dùng App Store status 3 như status 4 | Cấp quyền sai cho expired retry | Mapping 3=retry no entitlement; 4=grace entitlement |
| Tự cộng grace 7/16/30 ngày từ expiry client | Sai thời hạn và storefront configuration | Verified graceEnd/current state |
| Tự cho Play grace=0 nghĩa mất quyền ngay phút đầu | Bỏ qua silent grace Play có thể còn ACTIVE | Đọc subscriptionsv2.get state |
| Coi Play account hold là canceled tự nguyện | Hỗ trợ sai, user tưởng đã ngừng bị tính phí | Giữ source reason ON_HOLD |
| Coi `queryPurchasesAsync` rỗng là hủy lịch sử | Không thấy hold/expired rõ ràng | Backend entitlement ledger |
| Coi `currentEntitlements` là toàn bộ lịch sử retry | Không phân biệt user chưa từng mua/đang retry | StoreKit subscription status + server API |
| Dùng `renewalInfo.isInBillingRetry` một mình | Mở Pro quá grace | Check `RenewalState` + verified grace date |
| Chỉ xét status đầu tiên trong Apple group | Bỏ Family Sharing/plan hợp lệ | Evaluate all verified statuses by capability |
| Không verify `Status.transaction` / `renewalInfo` | Tin unverified StoreKit state | VerificationResult handling + backend |
| Apply RTDN event name trực tiếp | Hold cũ đến sau recovered làm revoke sai | Query current provider state |
| Dùng `receivedAt` để xếp true state | Event trễ thắng vì nhận muộn | Source-aware reconciliation |
| Dùng webhook JSON chưa verify | Forged refund/recovery | Signature/JWS/API verification |
| Ghi raw token/JWS vào log | Rò bí mật giao dịch | Secure logging, redaction |
| Backend grant cho current account khi callback tới | A mua, B đang login được Pro | Persist account binding/epoch guard |
| Kéo dài Pro offline mãi vì cache ACTIVE | Quyền có thể hết/refund/hold | Bounded verified lease |
| Khóa tất cả màn khi Pro tạm ngưng | Mất truy cập dữ liệu và chức năng miễn phí | Feature-granular entitlements |
| Xóa nháp báo cáo lúc bị hold | Mất dữ liệu không liên quan thanh toán | Retention/offline drafts policy |
| Bắt mua gói mới khi vẫn retry | Tăng nguy cơ double subscription | Dẫn người dùng sửa payment method |
| Tắt auto-renew được coi là revoke ngay | Mất kỳ đã trả tiền | Store-backed paidUntil |
| Recovery từ Play hold dùng lịch expiry cũ | Sai ngày gia hạn mới | Query new `lineItems[].expiryTime` |
| Một original transaction ID chặn mọi renewal Apple | Bỏ giao dịch gia hạn hợp lệ | Subscription lineage + per-renewal verification |
| `UNKNOWN` bị coi chắc chắn `ACTIVE` | Rủi ro cấp quyền sai | Explicit UNKNOWN + offline policy |
| `UNKNOWN` bị báo “bạn không thanh toán” | Gây hoang mang khi API outage | Phân biệt unverifiable với failed payment |
| Timer trên thiết bị được coi là server cron | OS có thể không chạy app | Server notifications/API |
| Sandbox grace được suy như thời gian production | Tests sai kỳ hạn | Use provider-verified dates in each environment |
| Không test thời điểm đúng graceEnd | Có thể cấp dư 1 giây hoặc khóa sớm | Boundary tests trước, bằng, sau |
| Dùng current entitlement của account A cho B sau login | Rò quyền và thông tin thanh toán | Account + session-generation guard |
| Dùng retry status từ source đã bị revoke | Cấp lại quyền đã bị thu hồi | Verify refund/revocation và source ownership |
| Chặn luôn non-consumable khi subscription bị hold | Tước quyền sản phẩm độc lập | Per-capability entitlement aggregation |
| Xóa trạng thái grace khi crash và không query lại | Quyền nhấp nháy/tạm mất | Persistent snapshot + reconciliation |
| Gọi store API từ client bằng server private key | Lộ bí mật | Secure backend credentials |

### 14.1. Năm điều bắt buộc phân biệt

1. **Play grace có quyền**; **Play account hold không có quyền** từ subscription đang hold.
2. **Apple inGracePeriod có quyền**; **Apple inBillingRetryPeriod không tự có quyền**, dù vẫn retry thu phí.
3. **Provider active** có thể đến **sau lỗi thu phí**; không khóa từ failed attempt log.
4. **Tắt tự gia hạn** không giống **mất quyền ngay**, và **refund/revoke** khác **billing retry**.
5. **Account nhận callback** không phải **account sở hữu giao dịch**; phân quyền phải dựa vào binding verified.

## 15. Checklist thiết kế và phát hành

### 15.1. Product/store configuration

1. [ ] Xác định product IDs/base plans/subscription groups/capabilities thực.
2. [ ] Đọc config Google Play grace/account hold theo từng base plan.
3. [ ] Kiểm silent grace của Google Play theo tài liệu/SDK/release hiện hành.
4. [ ] Bật/cấu hình Apple Billing Grace Period cho môi trường đúng nếu sản phẩm chọn dùng.
5. [ ] Xác nhận Apple renewal types đủ điều kiện grace và những ngoại lệ.
6. [ ] Không hardcode một số ngày grace chung cho mọi store/plan.
7. [ ] Xác nhận product-to-capability mapping giữa Android/iOS/backend.

### 15.2. Android/Play

8. [ ] Lưu purchase token/account binding bền vững và an toàn.
9. [ ] Query Play Developer API `purchases.subscriptionsv2.get` khi xử lý RTDN.
10. [ ] Mapping `ACTIVE`/`IN_GRACE_PERIOD` → entitlement hợp lệ theo provider expiry.
11. [ ] Mapping `ON_HOLD` → không cấp Pro từ gói này.
12. [ ] Mapping `CANCELED` kiểm paid-through/expiry, không auto revoke.
13. [ ] Mapping `EXPIRED`/revoke theo provider state.
14. [ ] Không dùng `queryPurchasesAsync` một mình để nhận biết hold.
15. [ ] Dùng RTDN `SUBSCRIPTION_IN_GRACE_PERIOD`, `ON_HOLD`, `RECOVERED`, `RENEWED`, `EXPIRED`.
16. [ ] Khôi phục từ hold lấy `expiryTime` mới theo Play; không cộng từ lịch cũ.

### 15.3. iOS/App Store

17. [ ] Dùng `Product.SubscriptionInfo.status(for:)` hoặc product subscription status khi cần.
18. [ ] Phân biệt `.subscribed`, `.inGracePeriod`, `.inBillingRetryPeriod`, `.expired`, `.revoked`.
19. [ ] Kiểm `VerificationResult.verified` cho transaction/renewal info.
20. [ ] Xác minh `gracePeriodExpirationDate` khi ở grace; không dùng retry flag làm quyền.
21. [ ] Xử lý nhiều statuses trong group, kể cả Family Sharing khi hợp lệ.
22. [ ] Đối chiếu App Store Server API codes 1/2/3/4/5 theo tài liệu hiện hành.
23. [ ] Verify Apple Server Notifications V2 JWS và các subtype tương ứng.
24. [ ] Xử lý `DID_FAIL_TO_RENEW/GRACE_PERIOD`, `GRACE_PERIOD_EXPIRED`.
25. [ ] Xử lý `DID_RENEW/BILLING_RECOVERY`, `EXPIRED/BILLING_RETRY`.
26. [ ] Không suy `currentEntitlements` rỗng = chưa bao giờ mua.

### 15.4. Backend, entitlement và bảo mật

27. [ ] Store event inbox idempotent, verify provider authenticity.
28. [ ] Reconcile **current store state**, không apply webhook theo thứ tự nhận.
29. [ ] Account/tenant/store identity + environment được verify ở mọi request.
30. [ ] Subscription lineage/linked token/transaction renewal được giữ đúng.
31. [ ] Có account entitlement revision và transaction/CAS để chặn update stale.
32. [ ] Có **grace effective end** và **lastVerifiedAt** từ provider.
33. [ ] Có trạng thái `UNKNOWN` riêng cho lỗi xác minh.
34. [ ] Có xử lý refund/revoke độc lập với failed renewal.
35. [ ] Không log purchase token, JWS, payment secrets, email thô.
36. [ ] Server API kiểm PRO capability ở thời điểm paid-only action.
37. [ ] Không nhận account ID do client tự khai làm ownership duy nhất.
38. [ ] Có periodic reconciliation và xử lý provider API outage/backoff.

### 15.5. Offline và UX

39. [ ] Bounded offline lease không vượt verified grace/expiry.
40. [ ] Không dựa duy nhất vào wall clock người dùng.
41. [ ] Nháp dữ liệu không bị xóa khi Pro tạm ngưng.
42. [ ] Free features tiếp tục hoạt động theo product policy.
43. [ ] Nói rõ quyền còn hay đã tạm ngưng trong UI.
44. [ ] CTA sửa payment đúng cửa hàng (Play/App Store).
45. [ ] Không kích hoạt purchase sheet mới tự động chỉ vì renewal failed.
46. [ ] Tôn trọng accessibility/font scale/locale và riêng tư màn khóa.
47. [ ] Không hiển thị trạng thái billing của A khi B active.
48. [ ] Khi recovery, user quay lại công việc đang làm mà không mất nháp.

### 15.6. Tests và vận hành

49. [ ] Boundary tests 1 giây trước/bằng/sau `graceEnd`.
50. [ ] Google Play silent grace, grace, account hold và recovery.
51. [ ] Apple grace enabled/disabled, billing retry và recovery.
52. [ ] Webhook duplicate, out-of-order và API timeout.
53. [ ] iOS StoreKit statuses nhiều nguồn/Family Sharing.
54. [ ] App kill/relaunch, offline cache và đổi account.
55. [ ] Mất quyền Pro nhưng non-consumable hợp lệ vẫn active.
56. [ ] Sandbox/test environment có kỳ gia hạn tăng tốc; không suy sang production.
57. [ ] Theo dõi production metrics: grace, hold/retry, recovery, involuntary churn, sai quyền.
58. [ ] Review bản mới nhất của Play Billing, StoreKit, Developer API và store policies trước phát hành.

## 16. Tài liệu chính thức để đối chiếu khi triển khai

| Nguồn | Nội dung và cách dùng |
|---|---|
| [Google Play Subscription Lifecycle](https://developer.android.com/google/play/billing/lifecycle/subscriptions) | Grace, silent grace, account hold, RTDN types và `subscriptionsv2.get` |
| [Google Play About Subscriptions](https://developer.android.com/google/play/billing/subscriptions) | Phân biệt grace/hold và cấu hình base plan |
| [Google Play Billing — Integrate](https://developer.android.com/google/play/billing/integrate) | BillingClient, query purchases và purchase flow |
| [Apple RenewalState](https://developer.apple.com/documentation/storekit/product/subscriptioninfo/renewalstate) | `.subscribed`, `.inGracePeriod`, `.inBillingRetryPeriod`, `.expired`, `.revoked` |
| [Apple RenewalInfo.isInBillingRetry](https://developer.apple.com/documentation/storekit/product/subscriptioninfo/renewalinfo/isinbillingretry) | Retry flag **không tự là entitlement** |
| [Apple RenewalInfo.gracePeriodExpirationDate](https://developer.apple.com/documentation/storekit/product/subscriptioninfo/renewalinfo/graceperiodexpirationdate) | Thời điểm kết thúc grace theo StoreKit |
| [Apple Enable Billing Grace Period](https://developer.apple.com/help/app-store-connect/manage-subscriptions/enable-billing-grace-period-for-auto-renewable-subscriptions) | Cấu hình môi trường, kỳ hạn và eligibility |
| [App Store Server API Subscription Status](https://developer.apple.com/documentation/appstoreserverapi/status) | Codes 1 active, 2 expired, 3 retry, 4 grace, 5 revoked |
| [Apple Server Notifications V2 Types](https://developer.apple.com/documentation/appstoreservernotifications/notificationtype) | `DID_FAIL_TO_RENEW`, `GRACE_PERIOD_EXPIRED`, `DID_RENEW`, `EXPIRED` |
| [StoreKit currentEntitlements](https://developer.apple.com/documentation/storekit/transaction/currententitlements) | Giao dịch đang có quyền, không thay toàn bộ history/status |
| [Apple Reducing Involuntary Subscriber Churn](https://developer.apple.com/documentation/storekit/reducing-involuntary-subscriber-churn) | Thiết kế grace và giảm mất thuê bao ngoài ý muốn |

**Lưu ý về thời điểm và version:** bài xác định nguyên lý từ các tài liệu chính thức được đối chiếu khi soạn; con số cấu hình grace/hold, eligibility, tên API, chính sách subscription đặc biệt và giao diện cửa hàng **có thể đổi** theo store release, loại subscription và quốc gia. Trước khi triển khai thật, xác minh docs hiện hành cho **Play Billing Library, Google Play Developer API, StoreKit/iOS SDK và App Store Server API** đang dùng; test trên sandbox và thiết bị tương thích. Không biến một timeline giả định của bài thành giá trị cố định trong production.

## 17. Tổng kết

Khi **gia hạn thuê bao thất bại**, ứng dụng phải trả lời hai câu hỏi tách biệt: **cửa hàng còn đang thử thu tiền không**, và **cửa hàng hiện xác nhận người dùng còn quyền với sản phẩm nào, đến khi nào**. Google Play cho quyền trong `IN_GRACE_PERIOD` và có thể vẫn báo `ACTIVE` ở silent grace; sau đó **`ON_HOLD` ngắt quyền Pro** đến khi thanh toán được khôi phục. App Store phân biệt **`.inGracePeriod` có quyền** với **`.inBillingRetryPeriod` không tự có quyền**, dù Apple vẫn tiếp tục retry thu phí.

Để không khóa nhầm hoặc mở sai quyền, backend cần đối soát **Google Play `subscriptionsv2.get`/RTDN** và **StoreKit 2/App Store Server API/Notifications V2**, xác minh chữ ký/ownership, xử lý event trùng/sai thứ tự, tổng hợp từng capability theo account và dùng **provider-backed expiry/grace**. Client chỉ là giao diện của entitlement đã xác minh, hỗ trợ cache offline có giới hạn, hướng dẫn cập nhật payment đúng cửa hàng và **giữ nháp/dữ liệu** khi Pro tạm ngưng.

**Điểm cần nhớ:** **Retry thanh toán không đồng nghĩa còn quyền; grace là quyền tạm thời do cửa hàng xác nhận; account hold Google Play và billing retry App Store ngoài grace đều không nên cấp entitlement của gói đó.** Nếu cửa hàng khôi phục gia hạn hợp lệ, cấp lại quyền từ trạng thái verified mới — không từ callback cũ hoặc ngày tự cộng trên thiết bị.







