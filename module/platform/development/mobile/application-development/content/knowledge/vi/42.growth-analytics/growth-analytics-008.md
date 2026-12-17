# Đo phễu paywall từ hiển thị gói đến mua và gia hạn bằng giao dịch đã xác minh cùng mẫu số người đủ điều kiện

## Bối cảnh, phạm vi và mục tiêu

Ứng dụng giả định **Kho Di Động** có bản **Android (Kotlin/Jetpack Compose, Google Play Billing)** và **iOS (Swift/SwiftUI, StoreKit 2)**. Người dùng tạo phiếu kho, chụp chứng từ, xem dữ liệu ngoại tuyến và đồng bộ bằng tác vụ nền. Gói **Premium** bổ sung xuất báo cáo nâng cao và lưu ảnh không giới hạn theo chính sách sản phẩm. Paywall xuất hiện ở màn hình nâng cấp sau khi backend xác định tài khoản có thể mua gói phù hợp; một số khách hàng đã có subscription, đang dùng thử, được doanh nghiệp cấp quyền hoặc chưa đủ điều kiện ưu đãi.

Marketing nhìn thấy 1.000 sự kiện `purchase_button_tap`, analytics SDK báo 800 `in_app_purchase`, nhưng backend chỉ có 730 lần bắt đầu subscription hợp lệ và một phần là **free trial chưa thu tiền**. Đến tháng sau, 500 thông báo `DID_RENEW`/`SUBSCRIPTION_RENEWED` đến từ hai cửa hàng, gồm bản gửi trùng, sự kiện chưa đối chiếu, nâng/hạ gói và tài khoản vẫn trong grace period. Nếu lấy **tất cả lượt mở app làm mẫu số**, hoặc cộng trực tiếp các callbacks để gọi là “người trả tiền”, phễu tăng trưởng sẽ sai và có thể thúc đẩy đội sản phẩm đưa ra quyết định gây mất quyền lợi người dùng.

Đây là bài **“Đo phễu paywall từ hiển thị gói đến mua và gia hạn bằng giao dịch đã xác minh cùng mẫu số người đủ điều kiện”** trong chương **Đo tăng trưởng di động**, thuộc module **MOBILE_APPLICATION_DEVELOPMENT**: phát triển, kiểm thử và phát hành Android/iOS bằng SDK gốc, vòng đời, quyền, lưu trữ ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng. Mọi số liệu/cấu hình/ứng dụng trong bài là **giả định độc lập để học**, không đại diện một sản phẩm hoặc hệ thống thanh toán có thật. Không có ghi chú đặc biệt bổ sung.

### Sau bài, học viên có thể

1. Vẽ **phễu từ người đủ điều kiện → paywall opportunity → gói được nhìn thấy → CTA → store checkout → giao dịch đã xác minh → quyền được cấp → gia hạn đủ điều kiện/được xác minh**.
2. Định nghĩa **mẫu số người đủ điều kiện**, tránh dùng MAU, mọi app sessions, mọi impressions hoặc mọi store callbacks sai mục đích.
3. Phân biệt **UI intent, checkout attempt, pending, canceled, verified subscription start, verified paid charge, free trial, entitlement, renewal, refund/revoke**.
4. Thu thập sự kiện ở **Android Google Play Billing** và **iOS StoreKit 2** mà không cấp quyền chỉ dựa trên `purchase_button_tap`.
5. Xây **server-side verified transaction ledger** dùng App Store Server API/Notifications V2 và Google Play Developer API `purchases.subscriptionsv2.get`/RTDN.
6. Áp dụng idempotency/deduplication theo **Apple transactionId/originalTransactionId** và **Google purchaseToken + kỳ billing đã kiểm chứng**, không lấy notification count làm revenue.
7. Đo **first paid conversion**, **trial starts**, **trial→paid**, **renewal realization**, grace/retry/hold, churn và hoàn tiền với thời gian/currency/cohort rõ.
8. Xử lý **mua ngoài ứng dụng, restore, nâng/hạ gói, đổi thiết bị, offline, callback đến trễ, account switch và observation censoring**.
9. Thiết kế analytics có **consent/privacy, dữ liệu tối thiểu, A/B assignment, attribution và kiểm toán nguồn tiền**.
10. Giải 100 mục tiêu kiểm thử và sáu bài toán độc lập có lời giải theo mẫu số, đơn vị và thời điểm.

**Nguyên tắc quan trọng nhất:** **Ghi nhận người dùng *muốn mua* ở client, nhưng xác nhận *đã mua/đã gia hạn/đã thu tiền/được quyền* từ bằng chứng cửa hàng và backend.** Các kết luận này dùng **những mẫu số khác nhau**; không được thay thế lẫn nhau.

**Thời điểm đối chiếu tài liệu:** 15/12/2026. Các trạng thái/SDK/Server APIs của Apple và Google Play có thể thay đổi; trước khi triển khai bản thật cần kiểm phiên bản StoreKit, Play Billing Library, App Store Server API, Google Play Developer API và chính sách cửa hàng đang áp dụng. Không dùng giả định từ một ví dụ cho mọi kiểu gói subscription, thị trường và offering.

## 1. Định nghĩa ba tầng phễu

### 1.1. Tầng A — Ai thực sự có cơ hội mua?

**Eligible user** ở đây là **một identity duy nhất trong khoảng thời gian và thị trường xác định**, thỏa tất cả điều kiện sản phẩm đã công bố và được hệ thống xác nhận trước lúc trình bày offer. Ví dụ:

- Tài khoản đúng app/environment/storefront/country mà gói có bán.
- Có quyền đăng nhập/thuộc phân khúc được phép mua, không nằm trong holdout không được hiển thị.
- Chưa sở hữu entitlement khiến việc bán gói đó không phù hợp; hoặc được phép đổi gói theo policy.
- Device/OS/store có khả năng mua đúng sản phẩm, cấu hình product đã fetch thành công khi cần.
- Nếu hiển thị **free trial/intro offer**, phải kiểm **đủ điều kiện ưu đãi riêng**; user eligible mua giá thường **không nhất thiết eligible trial**.
- Không bị loại chỉ vì chưa thấy paywall, nếu câu hỏi là **eligible→paywall exposure**.

**Không dùng:** `all_active_users` hoặc `all_sessions` làm mẫu số “người đủ điều kiện” khi bao gồm người đã có premium, người ở quốc gia không bán gói, hoặc người không thể dùng store flow. Với câu hỏi “paywall conversion sau khi nhìn thấy”, mẫu số lại là **eligible unique users đã thực sự có paywall opportunity/exposure**, không phải tất cả eligible users.

### 1.2. Tầng B — Họ đã nhìn thấy và làm gì?

| Bước | Tên event gợi ý | Đếm đúng |
|---|---|---|
| Đủ điều kiện | `paywall_eligible` | Unique eligible identity/cohort snapshot |
| Có cơ hội hiển thị | `paywall_opportunity` | User vào luồng có thể hiển thị, ghi reason không hiển thị |
| Gói tải được và render | `plan_impression` | Gói/price actually rendered in viewport, không chỉ network success |
| Tương tác | `plan_selected`, `subscribe_cta_tapped` | Intent; không phải purchase |
| Mở Store sheet | `store_checkout_started` | Đã gọi store flow; có thể cancel/deferred |
| Phản hồi cửa hàng | `purchase_pending`, `purchase_cancelled`, `purchase_result_received` | Observed client states; không tự coi thu tiền |
| Backend xác minh | `verified_subscription_started` | Unique eligible start/transaction chain, state valid |
| Thu tiền thực | `verified_paid_charge` | Monetary charge occurrence đã verified theo kỳ |
| Quyền sử dụng | `entitlement_granted` | Authorized active/grace business access |

**Không cộng số event từ các bước rồi gọi là số users**. Một người có thể mở paywall ba lần, xem hai gói, chạm CTA hai lần nhưng chỉ có một subscription start. Chọn granularity **unique eligible account per cohort window** hoặc **opportunity ID** và giữ nhất quán trên từng tỷ lệ.

### 1.3. Tầng C — Gia hạn và giữ quyền

Sau subscription start, phễu không kết thúc:

```text
Verified subscription start
  -> active entitlement / trial (may have zero initial cash charge)
  -> reaches a real renewal due opportunity
  -> store attempts charge / retry / grace / hold / canceled
  -> verified successful renewal transaction (new paid period)
  -> entitlement state after renewal, refund, revoke or expiry
  -> next eligible renewal period
```

Một **free trial start** có thể hợp lệ và cấp quyền nhưng **không có tiền**; một **billing grace period** có thể cho phép tiếp tục quyền nhưng **chưa phải renewal charge thành công**. Ngược lại, một **verified paid renewal** có thể xuất hiện khi app chưa mở hoặc user không nhìn thấy paywall tháng này. Đây là lí do **renewal numerator bắt nguồn store transactions/server ledger**, không từ client paywall/analytics events.

### 1.4. Sơ đồ phễu và vòng gia hạn

```mermaid
flowchart TD
    E["Eligible unique account<br/>policy/market/store compatibility"] --> O["Paywall opportunity"]
    O --> I["Plan/offer impression visible"]
    I --> C["CTA intent / store checkout"]
    C --> S{"Store result"}
    S -->|"Cancelled"| N["No purchase"]
    S -->|"Pending / deferred"| P["Pending; no paid conversion yet"]
    S -->|"Transaction candidate"| V["Server verifies store proof"]
    V -->|"Invalid/wrong env/replay"| X["Rejected / investigate"]
    V -->|"Valid free trial"| T["Verified trial start; $0 initial"]
    V -->|"Valid charged start"| B["Verified first paid charge"]
    T --> A["Entitlement per verified state"]
    B --> A
    A --> D{"Eligible renewal due?"}
    D -->|"Not due / censored"| W["Wait; exclude due denominator"]
    D -->|"Due"| R{"Store verified renewal?"}
    R -->|"Paid successfully"| RR["Verified renewal charge"]
    R -->|"Retry/grace unresolved"| U["State separate from paid renewal"]
    R -->|"Expired/revoked"| L["No paid renewal; entitlement policy"]
    RR --> A
```

### 1.5. Tỷ lệ nào thuộc tầng nào?

| Chỉ số | Tử số | Mẫu số | Trả lời |
|---|---|---|---|
| Eligible→paywall reach | Unique eligible có paywall impression | Unique eligible snapshot | Phễu có tới được người có thể mua không? |
| Paywall→plan visible | Eligible paywall viewers thấy ít nhất một plan đủ giá | Eligible paywall viewers | Product metadata/pricing có hiển thị thành công không? |
| Plan→CTA | Eligible users chạm CTA | Eligible users thấy plan | Offer hấp dẫn và hành động được không? |
| Checkout→verified starts | Unique verified first starts | Eligible users đã bắt đầu checkout | Quy trình store tới subscription start hiệu quả? |
| Eligible→verified start | Unique eligible verified starts trong attribution window | Eligible users trong cohort | Growth conversion chính của cohort? |
| Eligible→first paid | Unique eligible có verified first paid charge | Eligible users trong cohort | Có bao nhiêu người trở thành người trả tiền? |
| Due→verified renewal | Unique eligible renewal opportunities có successful verified renewal trong cửa sổ | Unique renewal opportunities **đến kỳ** | Khả năng gia hạn của các kỳ đã thực sự đủ thời gian? |
| Trial→first paid | Trial cohorts có verified first paid charge đúng window | Trial starts đủ thời gian để chuyển sang paid | Trial có chuyển thành doanh thu? |

Chỉ số **“verified start / paywall viewers”** và **“verified start / all eligible”** đều có ích, nhưng trả lời **hai câu khác nhau**. Gắn tên, thời gian và denominator vào dashboard; không chỉ dùng nhãn “conversion rate 7%”.

## 2. Xác định mẫu số người đủ điều kiện đúng thời điểm

### 2.1. Đóng băng eligibility snapshot

Một schema dạng event/warehouse:

```text
Eligibility snapshot key:
  environment + store + appId + paywallFlow + cohortId + accountId

At eligibility evaluation:
  evaluatedAt (UTC)
  eligible: true/false/unknown
  reason: EXISTING_PREMIUM / UNSUPPORTED_MARKET / ...
  allowedPlanIds and allowedOfferType
  current store/verified entitlement snapshot revision
  app build, platform and storefront
  rollout/experiment assignment

Privacy:
  retain restricted account mapping on backend;
  send only minimum pseudonymous event properties to analytics.
```

Snapshot cần được **lưu bền hoặc tái dựng từ lịch sử dữ liệu** để mẫu số không bị thay đổi ngược khi account mua gói sau đó. Nếu hôm nay loại hết những người đã chuyển sang premium khỏi cohort của tuần trước, dashboard tuần trước sẽ **tự tăng conversion** mà không có hành vi mới.

### 2.2. Tách các loại “eligible”

| Định nghĩa | Điều kiện | Có ích cho |
|---|---|---|
| **Product-eligible** | Account có thể mua ít nhất một SKU đúng storefront/OS | Eligible→purchase growth |
| **Offer-eligible** | Account được cửa hàng cho intro/free trial/discount tương ứng | Trial offer conversion |
| **Paywall-reachable** | Có code path/feature flag khiến người đó có cơ hội thấy paywall | Entry-point reach |
| **Actually exposed** | Rendered plan/offer đã thật sự được nhìn thấy | Paywall UX/price testing |
| **Payment-ready** | Store flow khả dụng, thông tin không stale, không bị chặn | Checkout conversion |
| **Renewal-due eligible** | Subscription period đến kỳ và đủ observation window | Renewal rate |

Một user có thể **product-eligible** nhưng **không offer-eligible** cho trial; hoặc assigned treatment nhưng **không exposed** vì họ không mở màn hình. Không chia `trial starts` cho toàn bộ users được thấy offer thường nếu mục tiêu là hiệu quả trial.

### 2.3. Apple introductory offer eligibility

StoreKit hỗ trợ kiểm `Product.SubscriptionInfo.isEligibleForIntroOffer` và kiểm theo subscription group; Apple mô tả việc đủ điều kiện dùng introductory offer khác với việc sản phẩm có cấu hình introductory offer. Do đó phải kiểm **có offer thật** và **user được hưởng offer**, không chỉ `isEligibleForIntroOffer == true`. Tham khảo [Apple — isEligibleForIntroOffer](https://developer.apple.com/documentation/storekit/product/subscriptioninfo/iseligibleforintrooffer).

Đối với user đang có subscription trong cùng group hoặc đã hưởng intro offer trước đó, nhãn “7 ngày miễn phí” có thể sai. Chỉ render **offer/giá từ store product details** tương ứng account/storefront; nếu trạng thái không chắc chắn, không mặc định quảng cáo trial.

### 2.4. Google Play base plan và offer eligibility

Google Play Billing cung cấp product details và các offer đủ điều kiện cho current account/market; cached `ProductDetails` quá cũ có thể khiến `launchBillingFlow` thất bại hoặc user không đủ điều kiện offer cũ. Tham khảo [Android Developers — Integrate the Google Play Billing Library](https://developer.android.com/google/play/billing/integrate).

Product-eligible không đồng nghĩa **mọi offer token đều dùng được**. Ghi riêng:

- Product ID/base plan và offer token được chọn, khi phù hợp.
- Giá kỳ đầu/kỳ sau, billing period và currency trong store-provided details.
- Trạng thái loaded/error/offer unavailable.
- Trường hợp pending purchase, subscription replacement/downgrade, grace/account hold.

Không đặt user “not eligible” chỉ vì network tạm lỗi: dùng `eligibility_unknown` để **không ép giảm mẫu số** khi app không tải được product details.

### 2.5. Các thao tác loại người dùng khỏi mẫu số phải có lý do

Giả sử cohort có 20.000 accounts:

- 3.000 đã có Premium đúng group/product và không thuộc paywall target.
- 1.000 ở storefront không mở bán.
- 1.000 không tương thích store/billing theo policy và đã **được xác minh**.

Mẫu số product-eligible là **15.000** nếu các nhóm loại **không trùng nhau** và đúng policy/time snapshot. Nếu 700 user không tải được product details do network, **đó không tự chứng minh họ không đủ điều kiện**; ghi trạng thái UNKNOWN/coverage, báo cả denominator hợp lệ và tỷ lệ unknown. Không âm thầm loại nhóm có conversion thấp vì không tải được giá.

### 2.6. Anonymous và logged-in identities

Paywall có thể hiển thị trước login. Cần quyết định đo theo:

1. **Anonymous install/session** ở tầng UI khi chưa thể xác minh account.
2. **Stable authenticated account** ở tầng product eligibility và entitlement.
3. **Store account/subscription chain** ở tầng Apple/Google transactions.

Ba identity không mặc nhiên 1:1. Một người có hai thiết bị; một thiết bị có A/B accounts; một subscription có thể restore/chia sẻ family hoặc đổi gói; store account không giống login tài khoản ứng dụng. Cần **identity linking có bằng chứng và privacy**, không hợp nhất dựa vào email/GPS/device fingerprint.

### 2.7. Count distinct theo đúng grain

```text
Eligible users: DISTINCT app_account_id in frozen cohort.
Plan impressions: DISTINCT (paywall_opportunity_id, plan_id) if question is plan reach.
Paywall viewers: DISTINCT eligible app_account_id with verified visible impression.
Verified starts: DISTINCT subscription chain new-start attributed to account.
Paid charges: DISTINCT verified economic transaction/period ID.
Renewal opportunities: DISTINCT (subscription_chain_id, due_billing_period).
Successful renewal: one verified charge for matched due opportunity.
```

Nếu dùng `COUNT(*)` trên client event log để làm “buyers”, một user chạm CTA hai lần sẽ thành hai người; nếu dùng `COUNT(DISTINCT transactionId)` cho “retained subscribers” thì một user gia hạn ba kỳ sẽ thành ba người. **Grain là một phần của định nghĩa KPI**.

### 2.8. Thời gian sự kiện khác thời gian xử lý

Mọi tầng nên lưu:

- **Event time:** lúc UI impression/transaction xảy ra (đúng nguồn tin cậy).
- **Received/processing time:** lúc backend nhận và verify.
- **Store signed/transaction period time:** event-time authoritative khi có.
- **Cohort snapshot time** và **attribution window**.
- **Watermark/cutoff** để biết dữ liệu đã đủ hoàn thiện chưa.

Một renewal thành công vào 23:58 UTC nhưng notification đến 00:04 UTC hôm sau phải được gắn **kỳ giao dịch phù hợp**, không cộng nhầm doanh thu/trạng thái chỉ theo processing day. Các timezone hiển thị có thể địa phương hóa nhưng tính cohort bằng **UTC và quy tắc phân kỳ rõ**.

### 2.9. Quyền, privacy và eligibility không được điều khiển bằng analytics

Không lấy một trường `is_premium=true` do analytics SDK lưu trên client làm bằng chứng **store entitlement**. User có thể sửa local state, offline hoặc privacy opt-out. Backend thực hiện authorization theo **store-verified subscription record** và business/account policy; telemetry client chỉ đo UX. Người dùng từ chối analytics/tracking **không làm mất quyền mua và sử dụng Premium**.

## 3. Thiết kế event contract từ paywall impression đến checkout

### 3.1. Event name khác semantic của event

Một event như `paywall_view` không được tùy tiện kích hoạt ở `onCreate` hoặc `onAppear` nếu nội dung chưa có giá/gói. Hãy phân biệt:

| Event | Trigger thực | Bảo vệ |
|---|---|---|
| `paywall_eligibility_evaluated` | Backend/app xác định product/offer eligibility | Snapshot reason và state UNKNOWN |
| `paywall_opportunity_created` | User điều hướng vào entry point được phép | Dedupe opportunity ID |
| `paywall_rendered` | Paywall layout sẵn sàng | Không gọi 2× do recomposition |
| `plan_impression_visible` | Plan và price thực sự rendered và được xem | Product/storefront/price revision |
| `plan_selected` | User đổi plan | Không suy là purchase |
| `subscribe_cta_tapped` | User bấm CTA | Dedupe action intent |
| `store_checkout_requested` | Client gọi StoreKit/Play Billing | Có thể không mở sheet |
| `store_checkout_presented` | Xác minh sheet đã xuất hiện nếu SDK/UI có bằng chứng | Không bịa visibility từ request |
| `store_result_observed` | Deferred/pending/cancel/success candidate | Không cấp quyền dựa trên callback |
| `purchase_verification_requested` | Client gửi JWS/token tới backend | Redact credentials, retry idempotent |
| `purchase_verified_server` | Server xác minh nguồn cửa hàng và account matching | Ledger event; no double count |
| `entitlement_state_changed` | Backend cập nhật quyền theo store state | Có thể grace, revoked, expired |

Một số store SDK chỉ cung cấp **thành công/thất bại của thao tác launch**, không có event “sheet đã hiện thật”. Nếu không có bằng chứng, đặt stage là `checkout_requested` thay vì tạo `checkout_presented` giả. Trình bày sự thiếu đo lường như coverage gap.

### 3.2. Ghi một event theo chuẩn an toàn

```json
{
  "event_name": "plan_impression_visible",
  "event_id": "EV_EXAMPLE_001",
  "event_at_utc": "2026-12-15T09:30:00Z",
  "cohort_id": "PAYWALL_RC520_202612",
  "opportunity_id": "OPP_EXAMPLE_71",
  "app_platform": "ios",
  "app_build": "520",
  "paywall_variant": "premium_v2",
  "plan_id": "premium_monthly",
  "storefront": "VN",
  "price_source": "store_product_details",
  "offer_type": "regular",
  "experiment_arm": "A"
}
```

**Không dùng raw account ID, email, Apple ID, Google account ID, purchase token hoặc signed JWS làm thuộc tính analytics không hạn chế quyền.** Các ID giả định là placeholders, không phải event do SDK có sẵn. `event_id`/`opportunity_id` giúp dedupe và join trong backend được bảo vệ, nhưng **nối store transaction với UI intent có thể không hoàn hảo**; không dùng fingerprint của thiết bị để bù.

### 3.3. Bằng chứng “gói đã hiển thị”

Một màn hình hiển thị hai gói “Tháng” và “Năm” cần:

1. Nhận product details từ đúng App Store/Google Play account/storefront.
2. Render localized price/billing period/trial terms **đúng với offer eligible**.
3. Xử lý loading/empty/error và người dùng không có store service.
4. Chỉ emit `plan_impression_visible` khi text/price thực sự hiện trong UI.
5. Không emit lại khi màn hình Compose recomposes hoặc SwiftUI body reevaluates.
6. Nếu banner che toàn bộ giá hoặc app background trước hiển thị, không suy chắc user nhìn thấy.
7. Dùng time and viewability criteria rõ do team thiết kế; **không tự nhận chuẩn 1 giây/50% của một nền tảng** nếu không có policy.

Nên giữ hai metric **“paywall rendered”** và **“plan visible”** riêng, vì khung paywall có thể hiện nhưng store product metadata không tải được.

### 3.4. Multiple impressions và phân tích theo opportunity

Giả sử user U mở paywall ba lần, mỗi lần nhìn hai gói, rồi mua một lần:

```text
Unique eligible users:          1
Paywall opportunities:          3
Plan impressions:               6
CTA clicks:                     perhaps 2
Verified subscription starts:   1
Verified first paid charges:    0 or 1 depending on trial/payment
```

Đổi mẫu số từ users sang impressions mà vẫn gọi “user conversion” làm số giảm giả. Khi so UI A/B, có thể sử dụng **per eligible user ITT** để giữ tính nhân quả của randomization, và metric chẩn đoán **per exposed opportunity**. Không lẫn hai tỷ lệ.

### 3.5. Price impression phải có nguồn cửa hàng

Không lưu cứng một giá “99.000 VND” trong analytics rồi suy doanh thu bởi:

- Storefront/currency/tax và offer có thể khác theo thị trường.
- Có trial miễn phí, intro price, discounted phase, nâng/hạ gói.
- Có price increase consent, billing retry, refund, voucher và family sharing.
- Gói tại thời điểm hiển thị có thể đã đổi trước lúc người dùng thanh toán.

Dùng **store-provided localized presentation price** cho UX và analytics diagnostic dimensions; **doanh thu tài chính** cần đối chiếu giao dịch verified và nguồn financial reports/settlements thích hợp, không lấy price label nhân với click count.

### 3.6. Attribution window không phải thời gian thuê bao

Ví dụ sản phẩm đặt **7 ngày kể từ lần đầu đủ điều kiện** để quy một first start cho cohort paywall, trong khi trial có thể kéo dài 14 ngày và renewal 1 tháng sau. Đây là **quy tắc phân tích giả định**, không phải SDK rule. Các bảng cần ghi:

- Start attribution window: đủ điều kiện → verified subscription start.
- Trial conversion window: khi kết thúc trial có đủ thời gian observe paid charge.
- Renewal observation window: kỳ đã đến hạn + allowed processing/retry window.
- Event-time và data finalization cutoff.

Một mua hàng xảy ra qua trang quản lý của store **không nhất thiết thuộc paywall impression hiện tại**. Cho phép bảng `store_verified_unattributed`; không ép ghép vào CTA cuối cùng bằng thiết bị/PII.

### 3.7. Nơi ghi event trong Android/iOS

**Android:** ViewModel/domain layer gửi event khi state UI chuyển sang rendered/visible và khi user intent xảy ra; không emit trong mỗi Compose recomposition. **iOS:** SwiftUI model/coordinator phát event khi offer đã render và user interaction; không đặt network analytics side effect trực tiếp trong `body`. Với cả hai:

- Event ID từ domain operation, giữ nhất quán qua retry.
- Có consent/analytics opt-out trước khi gửi telemetry.
- Batch/offline queue không tạo new event IDs khi upload lại.
- Flush/SDK background delivery theo OS policy; không bảo đảm event gửi tức thì.
- Telemetry không thay store verification.

### 3.8. Dữ liệu chẩn đoán khác ledger tài chính

| Data stream | Độ tin cậy | Mục đích |
|---|---|---|
| Client analytics SDK | Best effort, sampling, privacy controls | UX reach, friction, experiments |
| Store callback | Store flow state observed client-side | UX completion/pending/cancel |
| Server received proof | Chưa đủ nếu chưa verify | Reconciliation queue |
| **Store-verified transaction ledger** | Source-of-truth after verification | Starts, paid transactions, renewals, entitlement |
| Store financial/settlement reports | Tài chính với reporting lag, fees/taxes | Revenue/proceeds accounting reconciliation |

Không dùng Firebase `in_app_purchase` auto event như một bản ghi ledger đã đối chiếu hoàn tiền hoặc subscription state. Firebase có auto IAP tracking theo SDK/integration, nhưng việc **đếm tiền và quyền** vẫn cần store/backend evidence. Tham khảo [Firebase — Measure in-app purchases on iOS](https://firebase.google.com/docs/analytics/ios/measure-in-app-purchases) và [Android](https://firebase.google.com/docs/analytics/android/measure-in-app-purchases).

## 4. iOS StoreKit 2 và App Store Server: chỉ đếm transaction đã xác minh

### 4.1. Purchase result có các trạng thái khác nhau

StoreKit 2 trả kết quả mua dưới các trường hợp:

- `.success(.verified(transaction))`: StoreKit đã xác minh chữ ký transaction ở client. Backend vẫn cần **kiểm nguồn/bundle/environment/account ownership, dedupe và trạng thái hiện hành** trước khi ghi ledger/grant.
- `.success(.unverified(...))`: **không cấp quyền/ghi purchase paid success** dựa trên payload chưa xác minh.
- `.pending`: giao dịch cần xác nhận thêm, ví dụ Ask to Buy; **chưa phải paid conversion**.
- `.userCancelled`: user đóng/không hoàn tất flow; **không đồng nghĩa churn subscription hiện có**.

Tài liệu [Apple — StoreKit Transaction](https://developer.apple.com/documentation/storekit/transaction) mô tả JWS và `VerificationResult`. StoreKit `Transaction.currentEntitlements` cho biết các transactions đang cấp quyền theo loại product/renewal state, nhưng **không phải danh sách mọi lần thu tiền**; không dùng nó để đếm renewals lịch sử.

### 4.2. Swift sample: client gửi proof, không tự ghi verified revenue

```swift
import StoreKit

enum PaywallPurchaseOutcome {
    case awaitingVerification
    case pending
    case cancelled
    case failed
}

protocol PurchaseProofSubmitter {
    // Backend must validate JWS, account, environment, product and idempotency.
    // Completion means proof DURABLY accepted for verification, NOT paid revenue.
    func submit(jws: String) async throws
}

func purchasePremium(
    product: Product,
    submitter: PurchaseProofSubmitter
) async -> PaywallPurchaseOutcome {
    do {
        let result = try await product.purchase()
        switch result {
        case .success(let verification):
            switch verification {
            case .verified(let transaction):
                try await submitter.submit(jws: transaction.jwsRepresentation)
                // Complete StoreKit delivery after durable transaction handling.
                // Do not claim the backend has verified/charged solely from here.
                await transaction.finish()
                return .awaitingVerification
            case .unverified:
                return .failed
            }
        case .pending:
            return .pending
        case .userCancelled:
            return .cancelled
        @unknown default:
            return .failed
        }
    } catch {
        return .failed
    }
}
```

**Giới hạn snippet:** không bao gồm xác thực user session, lifecycle của `Transaction.updates`, retry khi backend offline, privacy-safe logging hoặc xử lý entitlement/UI. App thật cần **finish transaction đúng cách khi đã xử lý/deliver**, kiểm `Transaction.currentEntitlements` khi khởi động và nghe updates để nhận các giao dịch hoàn tất ngoài view; không nên bỏ transaction chưa submit thành công mà không có cơ chế retry. **Không cộng `awaitingVerification` vào verified purchase numerator.**

### 4.3. Signed transaction và server-side validation

App Store Server API sử dụng **JWS-signed transaction/renewal information** cho các endpoints như `Get Transaction Info`, `Get Transaction History` và `Get All Subscription Statuses`. Backend phải xác minh bằng library/verification đúng vendor trust chain:

1. Chữ ký/chuỗi chứng chỉ/algorithms và timestamps đúng.
2. Bundle ID, app Apple ID khi applicable, environment Sandbox/Production và store context.
3. Product ID, subscription group, transaction ID/original transaction ID.
4. Purchase/expiration/revocation dates, offer/trial, ownership type và transaction type.
5. Không đã xử lý cùng transaction occurrence, không gắn subscription chain nhầm account.
6. Entitlement transition có phù hợp latest store subscription state?

Apple API có thể trả lịch sử giao dịch sau khi app đã gỡ; **đếm renewal bằng giao dịch trong ledger**, không chờ client mở ứng dụng. Tham khảo [Apple — App Store Server API](https://developer.apple.com/documentation/appstoreserverapi) và [Get Transaction History](https://developer.apple.com/documentation/appstoreserverapi/get-transaction-history).

### 4.4. Apple App Store Server Notifications V2

Một notification V2 có `signedPayload` JWS, `notificationUUID` để nhận dạng gửi trùng, `notificationType/subtype`, `signedDate` và có thể kèm signed transaction/renewal data. Backend:

```text
Receive signedPayload.
Validate signed payload against Apple trust, app and environment.
Reject invalid/mismatched signed payload before business mutation.
Deduplicate notificationUUID (transport dedup).
Extract verified transaction and subscription chain keys.
Upsert transaction occurrence with unique key (economic dedup).
Reconcile latest subscription state if notification is stale/out of order.
Write idempotent entitlement and analytics facts.
Acknowledge notification after durable enqueue/handling.
```

Apple có thể retry notifications và khuyến nghị dùng lịch sử khi outage; `notificationUUID` giúp nhận dạng notification gửi trùng, nhưng **hai notifications khác UUID cũng có thể liên quan cùng transaction**. Vì vậy cần **hai lớp dedupe**: notification UUID và underlying transaction occurrence. Tham khảo [Apple — notificationUUID](https://developer.apple.com/documentation/appstoreservernotifications/notificationuuid), [Receiving notifications](https://developer.apple.com/documentation/appstoreservernotifications/receiving-app-store-server-notifications) và [Responding to notifications](https://developer.apple.com/documentation/appstoreservernotifications/responding-to-app-store-server-notifications).

### 4.5. Các loại notification khác nhau không cộng thành “renewal”

| Type/subtype minh họa | Cần hiểu | Có làm tăng paid renewal count không? |
|---|---|---|
| `SUBSCRIBED` | Bắt đầu subscription, có thể trial/offer | Không mặc nhiên; classify start/trial/paid |
| `DID_RENEW` | Renewed, có thể billing recovery | **Chỉ khi xác minh unique paid renewal transaction** |
| `DID_FAIL_TO_RENEW` | Payment retry/grace | **Không**; chưa có charge thành công |
| `GRACE_PERIOD_EXPIRED` | Hết grace, retry có thể tiếp tục | Không |
| `EXPIRED` | Hết hiệu lực do lý do cụ thể | Không |
| `REFUND`/`REVOKE` | Hoàn tiền/thu hồi | Adjust revenue/entitlement; không tạo purchase |
| `DID_CHANGE_RENEWAL_STATUS` | Auto-renew changed | Không có nghĩa đã hết quyền ngay |

Một notification chỉ phản ánh **snapshot tại thời điểm ký**; có thể đã cũ khi đến server. Để biết trạng thái hiện hành, đối chiếu `Get All Subscription Statuses`/transaction history thích hợp.

Tham khảo [Apple — notificationType](https://developer.apple.com/documentation/appstoreservernotifications/notificationtype) và [Get Notification History](https://developer.apple.com/documentation/appstoreserverapi/get-notification-history).

### 4.6. Subscription chain và khóa đếm

Với Apple:

- `transactionId` thường định danh một transaction occurrence cụ thể.
- `originalTransactionId` giúp liên kết chuỗi subscription; **không dùng một original ID làm unique key cho mọi paid renewal**, vì các kỳ gia hạn có thể có transaction IDs khác nhau.
- Store transaction có **offer/trial/ownership/revocation** phải được phân loại.
- Một user có subscription theo **Family Sharing** không đồng nghĩa đã tự mua; phân biệt entitlement recipient với purchaser khi xác định paying subscribers.
- Khi đổi gói trong cùng subscription group, kiểm logic/proration/transaction chain để không tính thành một **new subscriber** thứ hai.

Source-of-truth ledger có thể dùng unique key `(environment, appId, transactionId)` sau khi xác minh Apple; ghi `originalTransactionId` cho cohort/chain linkage. Không giả một account app luôn tương ứng duy nhất một Apple ID.

### 4.7. Grace period và billing retry không phải paid renewal

Apple cho phép Billing Grace Period theo cấu hình; người dùng có thể **được tiếp tục quyền** khi gia hạn lỗi, nhưng nếu chưa có payment transaction thành công thì **paid renewal numerator chưa tăng**. Một số retry recover về sau có event `DID_RENEW` với subtype `BILLING_RECOVERY`; cần verify charge/period, không cộng trước bằng event `DID_FAIL_TO_RENEW`. Tham khảo [Apple — Billing Grace Period](https://developer.apple.com/help/app-store-connect/manage-subscriptions/enable-billing-grace-period-for-auto-renewable-subscriptions/).

Định nghĩa **entitlement retention** và **paid renewal retention** là hai chỉ số riêng. Nếu tắt auto-renew ngày hôm nay nhưng quyền kéo dài đến cuối kỳ, user **chưa phải expired churn hôm nay**.

### 4.8. TestFlight, Sandbox và StoreKit Testing

Các giao dịch sandbox/test có thể có lifecycle/clock nhanh hơn production. Khi thử:

1. Dùng StoreKit Testing/Xcode và Sandbox phù hợp.
2. Phân loại `environment`; **tuyệt đối không đếm thử nghiệm vào production revenue**.
3. Kiểm delayed Ask to Buy/pending, cancellations, refunds, revoke, trial→paid, retry/grace.
4. Gửi trùng hoặc đảo thứ tự notifications tới backend staging để test idempotency.
5. Kiểm account restore qua reinstall; paid entitlement không cần paywall mới.
6. Đối chiếu server-derived ledger với app UI state.

Không dùng sandbox lifecycle rút ngắn làm bằng chứng renewal rate production sẽ giống hệt. Server notifications có thể khác retry delivery giữa môi trường; xem Apple docs hiện hành trước khi thiết kế SLA.

## 5. Android Google Play Billing: purchase token, RTDN và SubscriptionPurchaseV2

### 5.1. Khi người dùng bấm mua, ta biết được gì?

Trên Android, `BillingClient.launchBillingFlow` khởi tạo checkout bằng ProductDetails/offer token. `PurchasesUpdatedListener` hoặc query purchases có thể trả về purchase state:

- `Purchase.PurchaseState.PENDING`: hành động thanh toán còn chờ; **không cấp entitlement, không đếm verified paid purchase**.
- `Purchase.PurchaseState.PURCHASED`: client đã nhận trạng thái purchased, cần **gửi purchaseToken tới backend để xác minh qua Google Play Developer API**.
- User cancel hoặc BillingResponseCode lỗi: ghi **checkout outcome**, không tạo purchase.
- Restore/query trên app reopen có thể trả lại purchase hiện hữu; **không đếm first purchase mới một lần nữa**.

Google khuyến nghị chỉ cấp quyền sau khi xác minh purchase có trạng thái purchased và thực hiện acknowledge khi cần; **initial subscription purchases cần acknowledgement, renewals không cần acknowledge lại**. Tham khảo [Google — Integrate Play Billing](https://developer.android.com/google/play/billing/integrate).

### 5.2. Kotlin sample: nhận purchase candidate, không tự grant

```kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.BillingResult
import com.android.billingclient.api.Purchase
import com.android.billingclient.api.PurchasesUpdatedListener

sealed interface PurchaseObservation {
    data class NeedsServerVerification(val token: String) : PurchaseObservation
    data class Pending(val products: List<String>) : PurchaseObservation
    data object CancelledOrFailed : PurchaseObservation
}

fun observeBillingCallback(
    billingResult: BillingResult,
    purchases: List<Purchase>?,
    onObservation: (PurchaseObservation) -> Unit
) {
    if (billingResult.responseCode != BillingClient.BillingResponseCode.OK) {
        onObservation(PurchaseObservation.CancelledOrFailed)
        return
    }
    purchases.orEmpty().forEach { purchase ->
        when (purchase.purchaseState) {
            Purchase.PurchaseState.PURCHASED ->
                onObservation(
                    PurchaseObservation.NeedsServerVerification(
                        token = purchase.purchaseToken
                    )
                )
            Purchase.PurchaseState.PENDING ->
                onObservation(
                    PurchaseObservation.Pending(purchase.products)
                )
            else ->
                onObservation(PurchaseObservation.CancelledOrFailed)
        }
    }
}

val billingListener = PurchasesUpdatedListener { result, purchases ->
    observeBillingCallback(result, purchases) { observation ->
        // Route to a durable domain handler, never analytics-only or raw logs.
        // Token is a sensitive proof; send to authenticated backend via TLS.
        // Server verification and acknowledgement are separate async steps.
    }
}
```

**Giới hạn:** Kotlin `data object` đòi compiler version phù hợp; snippet là kiến trúc minh họa, chưa khởi tạo BillingClient/connection lifecycle, chưa invoke `queryPurchasesAsync`, chưa xử lý tất cả purchase types/response codes, chưa compile. Client không được log purchaseToken vào analytics, không đưa raw token vào Crashlytics breadcrumbs. Tại server, purchaseToken được bảo vệ và gắn với account theo quy trình; **UI callback không phải confirmed revenue**.

### 5.3. Xác minh qua Google Play Developer API

Với subscription, backend gọi **`purchases.subscriptionsv2.get`** bằng purchase token và đúng app package, dùng credentials server có quyền hạn tối thiểu. Trường `SubscriptionPurchaseV2` có thể bao gồm:

| Trường | Ý nghĩa với analytics/revenue |
|---|---|
| `subscriptionState` | Pending, active, grace, hold, paused, canceled, expired… |
| `lineItems[]` | Từng product/base plan và kỳ hiệu lực, có thể nhiều items |
| `startTime` | Nguồn thời gian bắt đầu subscription theo API |
| `acknowledgementState` | Trạng thái acknowledge của purchase khi áp dụng |
| `linkedPurchaseToken` | Liên kết purchase trước khi replacement/upgrade/downgrade |
| `externalAccountIdentifiers` | Id hỗ trợ map account nếu từng được cung cấp hợp lệ |
| `testPurchase` | Phân biệt test purchases, không cộng production |
| `regionCode` | Region context, không thay financial report currency |

Google mô tả `SubscriptionPurchaseV2` với nhiều subscription states và line items; cần đọc **chính trạng thái được trả về**, không tự map mọi token còn tồn tại thành Premium active. Tham khảo [Google Play Developer API — purchases.subscriptionsv2](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.subscriptionsv2).

### 5.4. PurchaseToken khác orderId

Google khuyến nghị dùng `purchaseToken` làm khóa nhận dạng purchase, không dùng `orderId` làm primary key vì không phải mọi purchase đều có order ID. **Quan trọng:** một purchase token có thể tồn tại qua nhiều **renewal events/kỳ thuê bao**, nên **không chỉ dùng unique purchaseToken để dedupe số renewal occurrences**. Cần key có chain/token và **verified billing period/renewal transaction occurrence** từ nguồn server-authoritative, cộng với lifecycle/lineItems. Với plan replacement, token mới có thể liên kết token cũ qua `linkedPurchaseToken`.

Tham khảo [Google — Fight fraud and abuse](https://developer.android.com/google/play/billing/security). Phân biệt:

```text
Unique purchase token:
  identify subscription purchase resource/instance.

Unique subscription chain:
  link replacements and renewals for counting distinct subscribers.

Unique paid renewal occurrence:
  store-verified new paid billing period/transaction, not RTDN delivery.

Order ID:
  useful when present for accounting reconciliation,
  but not a universal identity key for all purchase types.
```

Nếu dữ liệu API hiện có không đủ chứng minh một **unique paid renewal occurrence**, hãy ghi `RENEWAL_UNVERIFIED` hoặc đối chiếu tài chính; **không suy chỉ từ RTDN count hoặc gia hạn thời gian do deferred extension**.

### 5.5. Real-time Developer Notifications (RTDN)

Google Play RTDN thường đi qua **Google Cloud Pub/Sub**; nó báo một sự thay đổi và chứa purchase token/notification type. Hướng xử lý:

1. Nhận notification từ nguồn đã xác thực, kiểm publish subscription/project.
2. Chống duplicate delivery/retry, giữ raw payload ở nơi bảo mật cần thiết.
3. Gọi `purchases.subscriptionsv2.get` để **lấy trạng thái mới nhất**, không coi RTDN là toàn bộ proof.
4. Kiểm `packageName`, purchase token, product/lineItems, state, test flag và account mapping.
5. Upsert subscription state và canonical ledger idempotently.
6. Chỉ ghi **paid renewal** khi verified actual economic renewal period, không phải mỗi RTDN type.
7. Ack Pub/Sub sau khi sự kiện được xử lý bền hoặc enqueue đáng tin.

RTDN có thể đến trễ, lặp, hoặc notification của trạng thái cũ đến sau trạng thái mới. **Không áp `subscriptionState` cũ chỉ vì notification có timestamp mới hơn network request**; lưu version/event time và query trạng thái authoritative. Tham khảo [Google — RTDN reference](https://developer.android.com/google/play/billing/rtdn-reference) và [Subscription lifecycle](https://developer.android.com/google/play/billing/lifecycle/subscriptions).

### 5.6. State machine Google Play và cách đếm

| State / notification | Ý nghĩa thực hành | Có phải verified new cash charge? |
|---|---|---|
| `SUBSCRIPTION_STATE_PENDING` | Chưa hoàn tất thanh toán | **Không** |
| `SUBSCRIPTION_STATE_ACTIVE` | Quyền có thể đang active theo store | **Không đủ** để chứng minh kỳ mới vừa được thu tiền |
| `SUBSCRIPTION_STATE_IN_GRACE_PERIOD` | Gia hạn chưa trả nhưng quyền có thể tiếp tục | Không |
| `SUBSCRIPTION_STATE_ON_HOLD` | Payment issue, thường phải tạm dừng quyền | Không |
| `SUBSCRIPTION_STATE_PAUSED` | Tạm dừng kỳ theo policy | Không |
| `SUBSCRIPTION_STATE_CANCELED` | Auto-renew đã hủy, quyền có thể còn đến expiry | Không |
| `SUBSCRIPTION_STATE_EXPIRED` | Subscription hết hạn theo nguồn cửa hàng | Không |
| `SUBSCRIPTION_RENEWED` RTDN | Dấu hiệu renewal | Chỉ sau khi xác minh kỳ/charge |
| `SUBSCRIPTION_RECOVERED` RTDN | Hồi phục từ hold/pause | Phân loại period/charge, không mặc nhiên first paid |
| `SUBSCRIPTION_ITEMS_CHANGED` RTDN | Thay line items/bundle | Không mặc nhiên là new subscriber |

Google Play có thể cho **grace period** với quyền còn hiệu lực và **account hold** khi gia hạn thất bại, gây thay đổi quyền theo trạng thái. **Không đánh dấu churn ngay khi user tắt auto-renew**, và không coi một gia hạn trong grace chưa thu tiền là paid retention. Tham khảo [Google — Subscription lifecycle](https://developer.android.com/google/play/billing/lifecycle/subscriptions).

### 5.7. Plan/base-plan/offer replacements

Một customer nâng từ monthly sang yearly, đổi base plan hoặc có deferred replacement:

- Có thể xuất hiện **purchaseToken mới** nhưng cùng một subscriber chain.
- `linkedPurchaseToken` giúp nối theo hướng được Google cung cấp; cần quy trình cập nhật quyền cũ và mới theo trạng thái/lineItems thực.
- Một replacement không tự là **new subscriber**; không cộng vào first-start numerator nếu account đã active từ trước.
- Có thể có proration, charge adjustments hoặc lịch đổi hiệu lực khác; cần store financial evidence nếu tính **gross/net cash**, không nhân giá list.
- Tránh hai entitlement active chồng nhau do xử lý token mới trước khi loại token cũ.

### 5.8. Acknowledge không phải paid conversion

Google Play yêu cầu acknowledgement initial purchase theo quy tắc áp dụng, nhưng:

```text
Store verified PURCHASED
    -> backend validates account/product/purchase token
    -> entitlement grant under business policy
    -> acknowledge if required and not already acknowledged
    -> analytics event for verified start/first charge as applicable
```

**Acknowledgement success** nói backend/client đã báo nhận mua, không tự là một payment transaction mới. Nếu mua trial và được acknowledge, **không gọi nó là first paid**. Renewals không cần acknowledge như initial subscription purchase theo Google guidance.

### 5.9. Mua qua store không có client paywall session

User có thể:

- Gia hạn tự động khi app tắt.
- Hủy/quay lại trong subscription management của store.
- Restore sau đổi điện thoại.
- Mua một offer qua luồng ngoài app được store hỗ trợ.
- Đổi gói khi đang có subscription.

Backend vẫn cập nhật ledger/entitlement theo store notifications/API, kể cả không có paywall exposure gần đây. Với **attribution**, có thể ghi `unattributed_store_activity` thay vì ép khớp lần CTA cuối cùng và gây false ROI.

### 5.10. Một khoảng trống dữ liệu thường gặp

Google Play subscription resource thể hiện state/lineItems, nhưng **không phải lúc nào cũng chứa mọi chi tiết giá thực thu, taxes/fees/settlement currency theo cách kế toán cần**. Với LTV/ARPU/MRR thực, đối chiếu verified financial/earnings reports và trạng thái refund/chargeback; không dựng “USD 9.99 paid” chỉ vì product catalog niêm yết 9.99. Cùng nguyên tắc áp dụng App Store. Với **tỷ lệ renewal**, có thể đo verified successful charge occurrence mà không cần giả tiền còn thiếu.

## 6. Canonical ledger: hợp nhất iOS/Android mà không nhân đôi doanh thu

### 6.1. Một người dùng có thể tạo nhiều dòng dữ liệu

Kiến trúc gợi ý:

```mermaid
flowchart LR
    UI["Android/iOS paywall UI analytics<br/>eligible/visible/CTA"] --> UX["Consent-aware UX events"]
    SK["StoreKit 2 / signed transaction"] --> VER["Secure purchase verification service"]
    AS["Apple Server Notifications V2 / API"] --> VER
    PG["Play Billing purchaseToken"] --> VER
    RT["Google Play RTDN + subscriptionsv2"] --> VER
    VER --> RAW["Immutable verification evidence<br/>restricted access"]
    VER --> LED["Canonical transaction + subscription ledger"]
    LED --> ENT["Backend entitlement/access"]
    LED --> FIN["Financial settlement/reconciliation"]
    UX --> DW["Analytics warehouse"]
    LED --> DW
    FIN --> DW
    DW --> METRIC["Eligible-based funnel, trials,<br/>paid conversion, due-period renewals"]
```

**Client events là best effort**; ledger của store cần được dựng server-side bằng proof đã verify và giữ **identity/transaction lineage** theo policy. Nên tách **cấp quyền ngay sau giao dịch** khỏi **warehouse reporting có độ trễ**, nhưng cả hai sử dụng chung quy tắc chống giả mạo và tương thích business.

### 6.2. Sơ đồ dữ liệu canonical

Một mô hình đề xuất, **không phải schema Apple/Google trả nguyên dạng**:

```sql
-- Pseudocode SQL: exact types/constraints depend on the DB.
CREATE TABLE store_transactions (
    source_store          TEXT NOT NULL,
    environment           TEXT NOT NULL,
    app_id                TEXT NOT NULL,
    store_occurrence_key  TEXT NOT NULL,
    subscription_chain_id TEXT NOT NULL,
    account_id_restricted TEXT,
    product_id            TEXT NOT NULL,
    transaction_kind      TEXT NOT NULL,
    purchase_at_utc       TIMESTAMP,
    period_start_utc      TIMESTAMP,
    period_end_utc        TIMESTAMP,
    charge_verified       BOOLEAN NOT NULL DEFAULT FALSE,
    is_free_trial         BOOLEAN NOT NULL DEFAULT FALSE,
    is_refunded           BOOLEAN NOT NULL DEFAULT FALSE,
    store_proof_digest    TEXT NOT NULL,
    verified_at_utc       TIMESTAMP NOT NULL,
    PRIMARY KEY (
        source_store, environment, app_id, store_occurrence_key
    )
);

CREATE TABLE subscription_periods (
    source_store           TEXT NOT NULL,
    environment            TEXT NOT NULL,
    subscription_chain_id  TEXT NOT NULL,
    period_key             TEXT NOT NULL,
    due_at_utc             TIMESTAMP NOT NULL,
    due_status             TEXT NOT NULL,
    paid_renewal_verified  BOOLEAN NOT NULL DEFAULT FALSE,
    confirmed_at_utc       TIMESTAMP,
    PRIMARY KEY (
        source_store, environment, subscription_chain_id, period_key
    )
);
```

**Thiết kế minh họa:** `store_occurrence_key` phải được tạo từ **verified economic occurrence**, không dùng tùy ý client event ID. Với Apple có thể là verified transactionId; với Google phải có source-proven billing period/renewal identity, **không tự coi purchaseToken khác nhau là hai new subscribers**. Cần bảng account binding/lineage restricted và lịch sử entitlement riêng; nhiều users dùng chung subscription/Family Sharing phải được phân loại đúng để không nhân số người trả tiền.

### 6.3. Khóa và tầng dedup

| Tầng | Định danh để dedupe | Lý do |
|---|---|---|
| Client UI event | event ID/opportunity ID | Không nhân sự kiện do retries/recomposition |
| Apple notification delivery | `notificationUUID` | Duplicate notification retries |
| Apple economic transaction | Verified `transactionId` + environment/app | Renewal khác transactionId |
| Apple subscription chain | `originalTransactionId` + app/environment | Theo dõi same subscriber qua kỳ |
| Google RTDN transport | Pub/Sub message ID + message identity, khi phù hợp | Redelivery không gây processing lặp |
| Google purchase resource | Verified `purchaseToken` + app/environment | Purchase instance/token uniqueness |
| Google renewal occurrence | Source-verified renewal period/transaction event | Token tồn tại qua nhiều kỳ |
| Google replacement chain | `linkedPurchaseToken` và lineage graph | Không đếm đổi gói thành new subscriber |
| Paywall attribution | Eligible identity/cohort + verified start link | Không double credit qua nhiều CTA |

Không để **transport dedupe** thay **economic dedupe**. Hai RTDN khác message IDs có thể mô tả cùng một subscription state; một renewal có thể được nhận từ **client và server notification**; vẫn chỉ có **một verified paid occurrence**.

### 6.4. Event-sourcing theo evidence và trạng thái

Nên lưu:

1. **Raw signed proof** trong restricted storage, có retention/audit.
2. Verification result: accepted/rejected, environment, verified_at, source.
3. Canonical transaction occurrence, unique constraint và product/offer classification.
4. Subscription chain và kỳ service/economic billing.
5. Current entitlement state, valid through/grace/hold/revoked.
6. Materialized analytics facts với timestamp/cutoff và metric definition revision.
7. Reconciliation discrepancies so với Apple/Google current states và financial reports.

Nếu notification đến sai thứ tự, **không overwrite trạng thái mới bằng trạng thái cũ**; lấy **latest verified store state** khi cần. Nếu một transaction đã ghi paid rồi bị refunded, **không xóa record gốc** mà ghi refund/revocation adjustment để các metric theo “gross at time” và “net as of cutoff” được tái dựng.

### 6.5. Tách paid charge khỏi entitlement

Một account có thể đang **entitled nhưng chưa thu phí mới**, ví dụ trial, grace period hoặc family sharing. Ngược lại, transaction đã thu tiền có thể bị refund/revoke về sau. Định nghĩa:

```text
verified_subscription_start:  new valid subscription instance/chain,
                              may be zero-price trial.

verified_paid_first_charge:   first economic charge of subscription chain
                              actually verified, not UI checkout success.

verified_paid_renewal:       successful paid recurrence for a due period.

entitled_as_of(timestamp):    valid access per latest store/business state,
                              may include trial or permitted grace.

net_revenue_as_of(cutoff):    verified gross charges minus verified refunds
                              (before separately defined taxes/fees/FX).
```

Không gọi một user trong grace “đã churn” nếu còn quyền; cũng không gọi họ “đã trả phí gia hạn” nếu chưa có charge. **Churn trạng thái quyền** và **revenue churn** có nghĩa khác nhau.

### 6.6. Idempotent backend flow

```text
Receive candidate JWS / purchaseToken / store notification
    -> authenticate source and verify store proof
    -> validate appId, environment, product and purchase state
    -> link account only with proven ownership/consent
    -> INSERT/UPSERT economic occurrence by authoritative unique key
    -> INSERT/UPSERT subscription period and entitlement state atomically
    -> emit outbox event "ledger_entry_verified" exactly once logically
    -> warehouse consumes idempotently
    -> reconcile store latest state and settlements separately
```

**Exactly once delivery qua network không được giả định**. Có thể bảo đảm **logical once-effect** bằng unique constraints, transactional outbox, idempotent consumers và reprocessing. Notification handler cần ack khi đã **durably enqueued/processed** theo contract; retry phải an toàn. Một webhook 200 response không tự chứng minh warehouse đã cập nhật.

### 6.7. Identity và ownership

| Tình huống | Nguyên tắc |
|---|---|
| Client mua khi chưa login | Store transaction ở trạng thái verified nhưng **account attribution pending**; không gắn đại một user |
| Account A logout, B login | Không dùng token/JWS từ A để tự cấp quyền B |
| Restore trên thiết bị khác | Gắn quyền sau khi xác minh store claim và account policy |
| Family Sharing (Apple) | Entitlement recipient có thể khác paying purchaser |
| Google replacement token | Link chains, tránh double first-purchase |
| Một user mua trên iOS rồi Android | Identity account unified có thể dùng cùng entitlement nhưng hai store chains cần chính sách chống duplicate |
| Enterprise entitlement | Premium access không có store purchase; loại khỏi paid conversion, phân loại đúng eligibility |

Không tạo cross-platform tracking graph bằng device fingerprints. User consent/privacy rules vẫn áp dụng ngay cả khi cần đo conversion. Nếu không biết ownership chắc chắn, tách `UNATTRIBUTED_VERIFIED_STORE_TRANSACTION` và điều tra thay vì tự gán “mua thành công từ paywall”.

## 7. Đo gia hạn: mẫu số là kỳ thực sự đến hạn, không phải mọi subscribers

### 7.1. “Renewal eligible” khác “active subscription”

Một user mới bắt đầu annual plan hôm qua đang active nhưng **chưa thể gia hạn tháng này**. Một user free trial 14 ngày chưa kết thúc cũng chưa đến kỳ trả phí. Một user đã đổi gói sang plan khác có thể có lịch billing và kỳ entitlement khác. Nếu lấy mọi active subscription ngày 01/01 làm mẫu số gia hạn trong tháng 01, chỉ số sẽ thấp một cách giả tạo.

**Renewal due opportunity** là **(subscription chain, billing period)** mà, theo verified store schedule, đã đến **thời điểm dự kiến thu tiếp** và đủ điều kiện quan sát theo định nghĩa metric. Với nhiều store/plan, cần:

- Original subscription chain và current verified product/base plan.
- Due date/renewal schedule theo store (có thể đổi sau billing recovery, pause hoặc plan change).
- Trial/free intro/paid period, installment commitment hoặc offer phase.
- Current status: active, grace, retry, hold, paused, canceled, expired, refunded/revoked.
- Thời gian cắt dữ liệu và khoảng **retry/settlement grace** chờ kết luận.
- Whether opportunity is due, not due, terminal failure, successful, or **still unresolved/right-censored**.

Người mua nhưng **hủy auto-renew trước cuối kỳ** vẫn có thể có kỳ trả tiền hiện tại hợp lệ; tại due date, tùy định nghĩa, họ là **eligible renewal opportunity** với outcome no-renewal. Nhưng nếu đã chuyển plan, subscription bị admin extension hoặc bị hold trước khi due, phải có policy phân loại cụ thể, không trộn tùy ý.

### 7.2. Ba kiểu renewal rate khác nhau

**(A) Realized renewal rate as of cutoff**:

```text
verified successful paid renewals observed by cutoff
--------------------------------------------------- × 100
all renewal opportunities due by cutoff
```

Unresolved retry/late store verification **chưa được tính thành success**, nên A là tỷ lệ realized tại thời điểm báo cáo, có thể tăng sau reconciliation.

**(B) Completed-case renewal rate**:

```text
verified successes with final outcome
-------------------------------------- × 100
verified successes + final failures
```

B loại unresolved cases khỏi mẫu số; hữu ích như metric diagnostic **nhưng có thể thiên lệch** nếu cases chưa xong không ngẫu nhiên (ví dụ retry khó). Không được gọi B là “tỷ lệ gia hạn toàn cohort”.

**(C) Matured fixed-window renewal rate**, khuyến nghị cho so cohort:

```text
verified renewals by due_at + fixed outcome window
-------------------------------------------------- × 100
renewal opportunities whose due_at + window <= analysis cutoff
```

C đảm bảo mọi kỳ có cùng cơ hội hoàn thành trong một **fixed window đã thống nhất** (ví dụ 7 ngày, theo giả định nghiên cứu; không khẳng định Apple/Google đều kết thúc retry sau 7 ngày). Nếu store retry window dài hơn, báo thêm recovered after-window. **Không dùng một fixed window quá ngắn rồi gắn nhãn final churn**.

### 7.3. Right-censoring: kỳ chưa đến hạn phải loại khỏi mẫu số

Ví dụ `analysis_cutoff=2026-12-15T00:00Z`:

| Subscription | Verified next due | Tình trạng tại cutoff | Đưa vào renewal due denominator? |
|---|---|---|---|
| Monthly A | 2026-12-10 | Đã có paid renewal | Có |
| Monthly B | 2026-12-12 | Billing retry chưa xong | Có với as-of rate; unresolved với completed-case |
| Annual C | 2027-01-20 | Chưa đến hạn | **Không** |
| Trial D | 2026-12-25 | Trial chưa kết thúc | **Không** |
| Monthly E | 2026-12-01 | Expired/no renewal cuối kỳ | Có |
| Monthly F | 2026-12-14 | Vừa đến hạn, cửa sổ 7 ngày chưa trưởng thành | Có với as-of; **chưa** với matured fixed-window |

Phải chọn định nghĩa báo cáo trước; nếu đổi denominator giữa tháng này và tháng sau theo cách khác mà không gắn version, chart renewal sẽ có biến động giả.

### 7.4. Trial→paid conversion

**Trial start** là subscription bắt đầu với free-trial entitlement đã xác minh; **first paid** chỉ xuất hiện khi store có charge thật sau trial hoặc trước đó theo offer structure. Với trial conversion:

```text
Numerator:
  unique trial subscription chains with verified first paid charge
  within specified period after trial expiration.

Denominator:
  verified trial chains with enough observation time for that window,
  excluding not-yet-matured trial cohorts.
```

Nếu có 500 trial starts, 200 trial mới bắt đầu hôm qua, còn 300 đã qua hết thời gian trial + window, **không chia first paid 150 cho 500 rồi gọi mature trial conversion 30%**; dùng 150/300=50% cho mature window, kèm 200 chưa đủ dữ liệu. Tuy nhiên **150/500=30%** có thể là realized as-of rate trên toàn cohort nếu gắn nhãn đúng và lưu ý censoring.

### 7.5. Đừng nhầm renewal với retention entitlement

| Trạng thái | Quyền Premium hiện thời | Có verified renewal charge kỳ mới? |
|---|---|---|
| Active paid period | Có | Có thể thuộc kỳ trước, chưa kỳ mới |
| Free trial | Có | Không có paid first charge |
| Apple Billing Grace Period | Có theo grace policy | Chưa, tới khi recovery verified |
| Google grace period | Có theo store state | Chưa nếu chưa có successful charge |
| Google account hold | Thường không theo current state/policy | Không |
| Cancel auto-renew, chưa expiry | Có đến hết kỳ hiện tại | Không phải renewal mới |
| Refund/revoke | Cập nhật theo store/business entitlement | Điều chỉnh net, không xóa gross history |
| Family Sharing | Có thể có quyền | Không tự là purchaser |

**Entitlement user retention** có thể cao hơn **paid renewal realization** do trial/grace. Chúng không thể hoán đổi trong báo cáo.

### 7.6. Cohort by start date vs cohort by renewal due

Hai bảng khác nhau:

**Start cohort:** accounts bắt đầu trial/paid trong tuần đầu tháng 11; theo dõi 30/60/90 ngày, trial paid conversion và LTV của cùng cohort.

**Due cohort:** những kỳ subscription **dự kiến đến hạn trong tháng 12**, bất kể subscription bắt đầu khi nào; theo dõi paid renewals on-time/recovered/final failure.

Một user có thể thuộc start cohort tháng 8 và **ba due cohorts** của các tháng tiếp theo. Nếu dashboard đo “người gia hạn tháng 12” theo start cohort tháng 12 thì mất phần lớn renewals.

### 7.7. Cohort changes: upgrade, downgrade, pause, price consent

Với plan changes:

- Update next due date và service period theo **verified store state**, không tự cộng 30 ngày.
- Distinguish replacement transaction/new token from paid renewal/new subscriber.
- Keep history before replacement; không xóa kỳ đã hoàn tất.
- Price change cần user consent tùy store market/policy; **không tự gọi user declined là voluntary churn ngay nếu quyền vẫn còn**.
- Pause/defer/extension có thể làm kỳ gia hạn được lên lại; không cộng một “missed renewal” giả vào lịch cũ.
- Installment/commitment subscriptions có quy tắc khác monthly auto-renew thông thường; tách plan type khi tính.

Không viết một SQL `date_add(purchase_date, interval '30 day')` cho mọi monthly subscription; kỳ tháng, timezone, platform và recovery có thể dịch chuyển.

### 7.8. Trạng thái dữ liệu cuối kỳ báo cáo

Một báo cáo nghiêm túc cần dòng ghi chú:

```text
Report: December 2026 cohort.
Measurement: verified paid renewal within 7 days of a due date.
Cutoff: 2027-01-08T00:00:00Z.
Included: due dates through 2027-01-01T00:00Z.
Excluded: not-yet-matured due dates, sandbox/test products.
Unresolved: separately listed, no automatic failure/churn assertion.
Source: canonical verified store ledger + current state reconciliation.
Revenue: not inferred from subscription status alone.
```

Số ngày ở đây là **quy ước phân tích minh họa**, không phải một thời hạn bắt buộc của cửa hàng. Lịch báo cáo/kiểm soát hoàn tiền/retry cần gắn dữ liệu thực.

## 8. Doanh thu, hoàn tiền và những KPI không thể suy từ paywall

### 8.1. Phân biệt bốn nhóm số

| Tên | Ví dụ | Không được suy |
|---|---|---|
| **Verified start** | Subscription trial hoặc paid được store xác minh | Không có nghĩa đã thu tiền |
| **Verified gross paid occurrence** | Charge kỳ đầu/gia hạn đã xác minh | Chưa trừ refund/fees/taxes |
| **Net recognized as defined** | Gross trừ verified refunds trong cutoff, có kế toán định nghĩa | Không phải mặc định app proceeds |
| **Store proceeds/settlements** | Earnings/financial reports từ store, taxes, commissions, FX | Không bằng giá niêm yết × sessions |

Một biểu đồ “MRR = subscriptions × monthly list price” thường sai khi có annual plans, intro price, family sharing, sales tax, refunds, exchange rates và trial. Nếu muốn MRR chuẩn, cần **quy tắc revenue normalization** được finance thống nhất; không tự nhận chỉ từ subscription status.

### 8.2. Revenue net tại thời điểm khác nhau

Một first paid charge xảy ra tháng 11, refund tháng 12:

- Báo cáo **gross bookings tháng 11** giữ event tháng 11.
- Bảng **net as-of tháng 12** có refund adjustment âm hoặc record riêng.
- Báo cáo finance phải áp policy về recognition/settlement; có thể điều chỉnh tháng/kỳ khác.
- Không xóa transaction gốc chỉ vì đã refund; nếu xóa, funnel tháng 11 thay đổi và không giải thích được.

**“User từng verified paid”** và **“net paid transactions chưa refund as of cutoff”** là hai tập khác nhau. Cần tách metric names rõ ràng.

### 8.3. Annual vs monthly và giá theo địa phương

Một subscription annual thu một lần 12 tháng:

- Một verified charge occurrence, không phải 12 renewal transactions.
- Annual MRR-normalized có thể bằng charge/12 theo quy tắc business, nhưng **không tạo 12 fake store events**.
- Nếu refund một phần, đã đổi plan, hoặc gross gồm taxes, cần finance policy.
- Không cộng VND và USD raw rồi đặt đơn vị chung; cần FX rate/source/time nếu báo cáo đa tiền tệ.

### 8.4. ARPU, ARPPU, LTV cần chính sách population

```text
ARPU (cohort, period) = defined net revenue / active or eligible users
ARPPU                 = defined net revenue / verified paying users
LTV                   = cumulative contribution per acquisition cohort,
                        with time horizon, refunds/fees and censoring stated
```

Không dùng “all app installs” khi dashboard đặt tiêu đề **eligible ARPU**, và không dùng paywall viewers để nói ARPU của mọi active subscribers. Nếu so acquisition campaigns, note paid channel/consent/attribution limitations; các thiết bị iOS ATT denied không thể bị ép theo dõi bằng fingerprint.

### 8.5. Dedupe Firebase auto purchase events và custom analytics

Firebase Analytics có thể tự log `in_app_purchase` tùy SDK/integration. Nếu developer còn tự log `purchase` hoặc `in_app_purchase` từ callback, có thể có **hai analytics events cho cùng một store transaction**. Vì vậy:

- Không cộng hai event streams vào finance ledger.
- Với custom conversion event, dùng **server verified canonical event ID** khi event có thể truyền an toàn.
- Audit SDK auto-collection và source tag.
- Tránh log purchaseToken/JWS hoặc Apple original transaction IDs vào hệ thống quảng cáo.
- So dashboard analytics với server ledger bằng **reconciliation report**, không ép hai nguồn luôn bằng nhau vì consent/sampling/offline lag.

### 8.6. Mua không hoàn tất và revenue reporting

Checkout pending/canceled, payment authorization failure, Ask to Buy, Google pending, Apple billing retry, Google account hold — tất cả **không được tự động biến thành paid purchase**. Bản thân “đã mở store sheet” có thể giúp tối ưu UI nhưng **không phải tiền**. Một pre-authorized hoặc free-trial start phải chờ store-authoritative economic evidence trước khi báo first paid.

### 8.7. Ledger và tài chính có thể lệch mà không phải fraud

Các lý do:

- Store financial report có cutoff/timezone/settlement lag khác transaction event.
- Tax, commission, FX, promotional pricing, refund processing.
- Transactions ngoài app hoặc late validation.
- Thiếu store API permission, ingestion outage, retries/backfill.
- Anonymous/unattributed subscriptions, Family Sharing, linked tokens.
- Các loại deferred/extended subscription kỳ sau nhưng chưa charge.

Nếu chênh lệch lớn, cần **điều tra và ghi confidence**, không chỉnh tay số paywall impressions để cho revenue khớp.

### 8.8. Một bảng kết quả phải có metric contract

```yaml
# Schema minh họa: không phải cấu hình chính thức Google/Apple.
metric_id: eligible_to_verified_first_paid_7d
unit: unique_authenticated_accounts
numerator: verified_first_paid_charge_within_7d_of_eligibility
denominator: frozen_product_eligible_accounts
time_zone: UTC
attribution_window_days: 7
excluded_store_environments: [sandbox, test]
identity_resolution: server_verified_account_binding_only
store_sources: [app_store, google_play]
refund_adjustment: separate_metric
unknown_eligibility: reported_not_silently_excluded
event_grain: account_per_cohort
cutoff_policy: wait_for_source_reconciliation_watermark
owner: growth_data_team
version: 1
```

Một metric definition cần được version hóa khi đổi window/population. Không so “7-day first paid conversion” với “30-day any subscription start” rồi gọi là cùng KPI.

## 9. Attribution, thí nghiệm paywall và sai lệch chọn mẫu

### 9.1. Randomized assignment nên trước paywall

Một thử nghiệm về giao diện paywall nên randomize **eligible account** vào A/B **trước khi hiển thị**:

```text
Eligibility snapshot
    -> stable random assignment A or B
    -> paywall opportunity
    -> actual plan impression / CTA
    -> store verification
    -> first paid conversion within fixed window.
```

Tỷ lệ **intention-to-treat (ITT)** cho paid conversion dùng **verified paid unique accounts / all eligible assigned accounts**, giữ cả những account không mở paywall. Tỷ lệ **on-exposure** dùng exposed accounts và có thể **bị selection bias** nếu chính variant ảnh hưởng ai mở/nhìn thấy paywall.

### 9.2. Đừng đo “chỉ những người đã click”

Giả sử A/B có cùng 6.000 eligible accounts:

- A cho 4.000 người xem giá, 160 người verified first paid.
- B cho 4.200 người xem giá, 210 người verified first paid.

ITT A=160/6000, B=210/6000 phản ánh toàn assignment; conditional paid-per-exposed A=160/4000, B=210/4200 có thể giúp chẩn đoán nhưng **không thay ITT**. B có thể thay đổi reach, nên chỉ tính trên người xem paywall sẽ bỏ hiệu ứng upstream.

### 9.3. SRM và randomization checks

Trước phân tích uplift:

- **Sample Ratio Mismatch (SRM):** actual assignment ratio có lệch thiết kế 50/50 đáng kể không?
- Eligibility có bị đo lại sau assignment khiến nhóm B mất người hay không?
- Event logging của một variant có thiếu do UI bug?
- Firebase/SDK consent khác nhau giữa groups?
- Store availability và offer eligibility có phân phối tương đương?
- Old/existing premium accounts có bị loại bất đối xứng?
- Cross-platform user identity có bị split thành hai identities?

Không gọi một chênh lệch phần trăm là **statistically significant** khi chưa chạy inference thích hợp và xem sample, alpha/power, multiple comparisons, sequential peeking. Với dữ liệu ít, đưa confidence interval/bounds và ghi “directional”.

### 9.4. Exposure không có nghĩa causal attribution

Một user nhìn thấy paywall ngày 1, mua qua App Store settings ngày 5:

- Có thể là **eligible-to-paid conversion** trong 7-day cohort.
- Có thể **không có một paywall-attributed checkout** chắc chắn.
- Nếu user đã xem paywall trên Android nhưng trả tiền qua iOS, identity linkage cần proof và privacy; không tự ghi “Android paywall generated App Store revenue”.

Tách **cohort growth KPI** khỏi **last-touch attribution**; đừng dùng marketing claim quá mức.

### 9.5. Giá, trial length và offer eligibility là confounders

Nếu A hiển thị giá thường còn B hiển thị 7 ngày free trial cho những người đủ điều kiện, “B có nhiều subscription starts” chưa chứng minh B có **nhiều first paid** hoặc revenue hơn. Đo:

- Eligible for regular product; eligible for intro offer.
- Trial starts vs paid starts.
- Trial→paid matured conversion.
- Renewals and net revenue as of cutoff.
- Offer country/currency/plan mix.
- Refund/chargeback and support complaints.

Một thí nghiệm premium UX có thể tăng CTA nhưng giảm trust/retention; không chỉ tối đa hóa click.

### 9.6. Holdout và privacy constraints

Holdout cần được định nghĩa trong eligible population. Nếu user tắt analytics/ATT, app vẫn phải tôn trọng quyền; có thể chỉ đo **server-side verified purchase** theo chính sách phù hợp và không thu thêm tracking identifiers. Việc thiếu client exposure có thể làm **UX funnel incompleteness**; báo coverage thay vì tự gắn những người đó là “không thấy paywall”.

### 9.7. Phân tích survival cho dài hạn

Với renewal 90 ngày, không phải mọi subscription bắt đầu tháng 11 đã có 90 ngày observation vào ngày 15/12. Có thể:

- Dùng **matured cohort** đủ 90 ngày.
- Dùng survival analysis/Kaplan–Meier khi censoring conditions phù hợp và dữ liệu đủ chất lượng.
- Báo số at-risk, số churn/renewed và censored theo từng thời điểm.

Không tự áp survival method nếu source renewal periods/payment statuses thiếu tin cậy hoặc censoring phụ thuộc lỗi payment/availability; cần nêu giả định. KPI đơn giản với **fixed due-window matured denominator** thường phù hợp hơn cho dashboard hoạt động.

## 10. Query, dashboard, quyền riêng tư và kiểm soát chất lượng dữ liệu

### 10.1. Truy vấn eligible→paid trên một cohort đã đóng băng

Giả sử warehouse có:

```text
eligible_cohort:
  cohort_id, account_id, eligible_at_utc, eligible_bool,
  product_id, platform, experiment_arm

paywall_impressions:
  event_id, account_id, cohort_id, opportunity_id,
  visible_at_utc, plan_id

verified_paid_first:
  account_id, subscription_chain_id, paid_at_utc,
  verified_at_utc, source_store, environment
```

Một query **pseudocode Postgres-like** cho 7-day first paid conversion:

```sql
WITH eligible AS (
    SELECT DISTINCT cohort_id, account_id, eligible_at_utc
    FROM eligible_cohort
    WHERE cohort_id = :cohort_id
      AND eligible_bool = TRUE
),
paid AS (
    SELECT DISTINCT e.cohort_id, e.account_id
    FROM eligible e
    JOIN verified_paid_first p
      ON p.account_id = e.account_id
     AND p.environment = 'production'
     AND p.paid_at_utc >= e.eligible_at_utc
     AND p.paid_at_utc < e.eligible_at_utc + INTERVAL '7 days'
    -- In production: ensure an actual NEW first charge for the product,
    -- and exclude charges unrelated to this acquisition cohort.
),
counts AS (
    SELECT
        COUNT(*) AS eligible_users,
        COUNT(p.account_id) AS first_paid_users
    FROM eligible e
    LEFT JOIN paid p
      ON p.cohort_id = e.cohort_id
     AND p.account_id = e.account_id
)
SELECT
    eligible_users,
    first_paid_users,
    CASE WHEN eligible_users = 0 THEN NULL
         ELSE 100.0 * first_paid_users / eligible_users
    END AS eligible_to_first_paid_pct
FROM counts;
```

**Chưa phải query production đầy đủ:** cần fix identity (account merge/multiple eligible snapshots), product eligibility, already-paid account histories, cohort immutability, late events, store offer classification, chain ownership và transaction revocations. Nếu account có hai eligibility snapshots trong cùng cohort, `DISTINCT cohort_id,account_id,eligible_at_utc` vẫn có thể tạo nhiều hàng; nên **khóa duy nhất `(cohort_id, account_id)` từ ETL** thay vì trông chờ query ad hoc tự sửa.

### 10.2. SQL mẫu cho matured due renewal

Giả định warehouse có một hàng **unique (chain_id, period_key)**, period due và verified paid renewal outcome, ETL đã đối chiếu latest store states:

```sql
WITH matured_due AS (
    SELECT
        subscription_chain_id,
        period_key,
        due_at_utc,
        paid_renewal_verified
    FROM subscription_periods
    WHERE due_at_utc + INTERVAL '7 days' <= :analysis_cutoff_utc
      AND due_status != 'NOT_APPLICABLE'
      AND environment = 'production'
),
result AS (
    SELECT
        COUNT(*) AS matured_due_periods,
        COUNT(*) FILTER (WHERE paid_renewal_verified = TRUE)
            AS verified_paid_renewal_periods
    FROM matured_due
)
SELECT
    matured_due_periods,
    verified_paid_renewal_periods,
    CASE WHEN matured_due_periods = 0 THEN NULL
         ELSE 100.0 * verified_paid_renewal_periods
              / matured_due_periods
    END AS paid_renewal_7d_pct
FROM result;
```

**Giới hạn:** Schema minh họa ở phần 6 không có `environment` trong `subscription_periods` nếu đã thiết kế có thì query phù hợp; cần chuẩn hóa lineItems và kỳ due thực, avoid cross-environment. `NOT_APPLICABLE` phải có evidence (extension/pause/plan migration) chứ không được gán khi renewal thất bại. Cần **late-data/reconciliation watermark** và tính lại lịch due khi recovery đổi kỳ; không gọi chưa thấy renewal là final failure nếu cửa sổ store còn mở.

### 10.3. Denominator cross-check: ba con số phải có quan hệ

Với một cohort và cùng granularity/window:

```text
0 <= unique eligible paywall viewers <= unique eligible users.
0 <= unique eligible plan viewers <= eligible paywall viewers.
0 <= unique eligible CTA users <= eligible plan viewers.

But:
  verified purchasers may exist without this cohort's observed CTA,
  because stores can process purchases outside the app or telemetry can be lost.
```

Không tự ép `verified paid first <= observed CTA` nếu store transactions ngoài client xảy ra đúng cohort. Thay vào đó tách:

- **Attributed verified starts:** có chain liên kết chắc chắn với entry point trong window.
- **Verified unattributed starts:** store proof hợp lệ nhưng không có verified UI link.
- **Eligible-to-start cohort numerator:** tất cả verified starts thuộc cohort theo rule, gồm unattributed nếu policy cho phép.

Đây là một ngoại lệ quan trọng: phễu hiển thị dạng Sankey luôn giảm dần có thể **che giấu conversion ngoài app**, vì data plane không hoàn toàn tuân tuyến tính UI events.

### 10.4. Dashboard có ba tab độc lập

| Tab | Bảng điều khiển | Người sử dụng |
|---|---|---|
| **Paywall experience** | Eligible, opportunity, plan visible, CTA, checkout requested, cancellations, load failures | Product/UX/Marketing |
| **Verified commerce** | Verified starts, trial starts, first paid charges, renewals due/success, refunds, entitlements | Growth/Finance/Billing |
| **Data quality/operations** | Notification lag/dup, invalid signatures, unknown eligibility, unmatched transactions, warehouse freshness, store reconciliation diff | Data/Backend/SRE |

Không che tab **data quality** khi nó làm metrics trông xấu. Một dashboard tăng trưởng tốt hiển thị **coverage, cutoff và uncertainty** bên cạnh conversion.

### 10.5. Nguồn gốc của số tiền

Một record financial reporting nên có:

```text
store, country/storefront, currency, billing period, charge event time,
product/base plan/offer, quantity, verified charge status,
gross amount source, refund status, tax/fee/FX policy,
settlement period and report source.
```

Nếu số tiền chưa được verified/reconciled, đừng dùng giá trên paywall làm số tài chính. Nếu cần dự báo MRR dựa giá niêm yết, ghi **model estimate** và confidence, không gọi “realized revenue”.

### 10.6. Consent và App Privacy/Data Safety

Apple App Privacy, ATT và Google Play Data Safety/tracking requirements phụ thuộc **dữ liệu, mục đích, vendor SDK và user consent**. Để đo phễu:

- Chỉ gửi analytics những event properties cần thiết, không gửi purchase token/JWS/raw receipts.
- Không dùng Apple ID, Google account identifier hay thiết bị fingerprint để ghép cross-platform.
- Dùng scoped pseudonymous account key nếu chính sách cho phép; hash ID vẫn có thể linkable.
- Store purchase verification là chức năng quyền lợi/billing; **không bắt user bật advertising tracking** để nhận Premium.
- Nếu user opt-out optional analytics, backend vẫn phải xác minh giao dịch/cấp quyền.
- Bảo vệ transaction ledgers, payment evidence, retention và RBAC theo quy định/contract.
- Phân biệt **Revenue reporting hợp pháp theo mục đích billing** với third-party tracking/ads attribution.

Nguồn tra thêm [Apple — App privacy details](https://developer.apple.com/app-store/app-privacy-details/), [Apple — User Privacy and Data Use](https://developer.apple.com/support/user-privacy-and-data-use/) và [Google Play — Data safety](https://support.google.com/googleplay/android-developer/answer/10787469).

### 10.7. Xử lý missing mobile telemetry

Mobile app có thể offline, bị kill, không được OS cho background chạy hoặc user tắt analytics. Hệ quả:

- Event `plan_impression` có thể **bị thiếu/delayed**.
- Store transaction vẫn xảy ra; server receives notification.
- App open lần sau có thể replay queued UI events.
- Một user restore purchase không có CTA của tuần hiện tại.
- Revenue/renewal warehouse có thể hoàn thiện trễ hơn dashboard UI.

Tạo **event ingestion watermark** và tỷ lệ thiếu stage, không chỉnh metric purchase để “bằng CTA”. Trong thí nghiệm A/B, missingness khác nhau theo variant là một lỗi cần điều tra trước khi kết luận uplift.

### 10.8. Data freshness và reconciliation report

```text
Each daily report:
  store_verified_ledger_latest_event_at
  apple_notification_lag_p95
  google_rtdn_lag_p95
  store_api_reconciliation_completed_at
  invalid_signature_count
  duplicate_notification_count
  unknown_account_binding_count
  sandbox_transactions_excluded
  refunds_pending_reconciliation
  eligible_population_finalized_at
  transaction_revenue_currency_coverage
```

Một ngày có `0 purchases` cùng lúc `store API credentials expired` là **UNKNOWN/reporting outage**, không được kết luận “paywall hết chuyển đổi” rồi bật quảng cáo mạnh hơn.

### 10.9. Audit ingestion event contract

| Quy tắc | Hành động khi vi phạm |
|---|---|
| UI event không có event ID | Quarantine/dedupe best effort, báo coverage |
| Store proof invalid signature | Reject, không entitlement và revenue |
| Store environment sandbox trong Prod report | Exclude/quarantine, điều tra pipeline |
| Apple notificationUUID duplicate | Ignore duplicate transport effect |
| Google RTDN duplicate | Process idempotently/skip already handled |
| Purchase token đã gắn account A, client B claim | Reject/review ownership |
| Renewal state from stale notification | Query current authoritative state |
| Store IDs không thể match UI attribution | Keep unattributed verified record |
| Free trial counted as paid | Metric definition/ETL FAIL |
| Refund ignored | Net revenue reporting incomplete |
| Currency missing | Block consolidated revenue or separate UNKNOWN |

### 10.10. Không tối ưu paywall bằng cách làm trải nghiệm gây hại

Một UI paywall có thể tăng CTA nhờ nút đóng khó tìm, điều khoản gia hạn ẩn hoặc mặc định gói cao nhất. Những thay đổi đó có thể làm tăng `subscribe_cta_tapped` nhưng gây **refund, complaints, chargebacks và churn**. Với subscription:

- Hiển thị rõ giá, chu kỳ, trial expiration và renewal terms theo store policy.
- Không gọi purchase sheet khi user chưa có intent rõ.
- Xử lý cancel/pending không gây áp lực/loop.
- Cung cấp đường restore/manage subscription phù hợp.
- Không ngăn người dùng xem phiếu cũ chỉ vì không mua Premium nếu product contract không yêu cầu.
- Đánh giá net revenue, refunds, long-term retention và accessibility, không chỉ click-through rate.

## 11. Ma trận 100 mục tiêu kiểm thử phễu paywall và gia hạn

Các mã `PAY-001` đến `PAY-100` là **mục tiêu kiểm thử/kiểm toán dữ liệu**, không phải tuyên bố 100 tests đã chạy. Một mục có thể là unit test domain, instrumented UI, sandbox StoreKit/Play Billing, webhook replay, SQL regression, warehouse reconciliation hoặc security/privacy review. Mỗi case phải chỉ rõ **nguồn, app build, store environment, cohort, account grain, cutoff, expected oracle và người chịu trách nhiệm**. Một chữ PASS phải dựa trên evidence; nếu thiếu proof, ghi **UNKNOWN**.

### 11.1. Eligibility, mẫu số và identity

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| PAY-001 | User đã có Premium còn nằm trong “new buyer eligible” | Loại đúng lý do khỏi cohort new-first-purchase |
| PAY-002 | User ở storefront không bán SKU | Exclusion có verified store context |
| PAY-003 | ProductDetails load lỗi network | UNKNOWN, không tự NOT_ELIGIBLE |
| PAY-004 | Trial offer hết quyền, regular plan vẫn mua được | Product-eligible, trial-ineligible |
| PAY-005 | A logout rồi B login trên cùng thiết bị | Eligibility/identity re-evaluate |
| PAY-006 | Một account mở app trên hai devices | Distinct eligible account chỉ một |
| PAY-007 | Cohort mua Premium rồi chạy lại query | Frozen denominator không giảm giả |
| PAY-008 | Anonymous user chưa link account | Chưa ép vào verified account buyer |
| PAY-009 | App enterprise entitlement không qua store | Định nghĩa paid cohort loại/ghi N/A |
| PAY-010 | User ở A/B holdout không được show paywall | Eligibility/reach/experiment scope rõ |

### 11.2. Paywall/plan impression và UI intent

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| PAY-011 | Compose recomposition 5 lần trên một opportunity | Không tạo 5 impressions giả |
| PAY-012 | SwiftUI body re-render sau price fetch | Một event khi price visible |
| PAY-013 | Paywall shell hiện nhưng ProductDetails không tải | Rendered ≠ plan visible |
| PAY-014 | Hai gói cùng hiện trên màn hình | Grain plan impression rõ |
| PAY-015 | CTA bấm hai lần trước store sheet | Không thành hai paid buyers |
| PAY-016 | User chọn gói nhưng rời màn hình | Không tính checkout |
| PAY-017 | Store sheet launch request thất bại | Không gán checkout-presented giả |
| PAY-018 | User cancel StoreKit/Play Billing | No verified purchase |
| PAY-019 | User pending Ask to Buy/Play pending | Pending riêng, không paid |
| PAY-020 | User mua ngoài app không có CTA | Store verified unattributed |

### 11.3. Offer/pricing/product correctness

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| PAY-021 | iOS intro-eligible nhưng offer chưa cấu hình | Không quảng cáo free trial giả |
| PAY-022 | Apple subscription group đã dùng trial | Không claim intro-eligible |
| PAY-023 | Google Play offer token cached đã stale | Refresh eligible offer/details |
| PAY-024 | User thấy regular plan thay trial do không eligible | Segmentation đúng |
| PAY-025 | Giá VN khác US/local currency | Store-provided localized price |
| PAY-026 | Plan annual được hiển thị nhưng user chọn monthly | Attribution theo purchased product |
| PAY-027 | Free trial start không thu tiền | Count starts, not first paid |
| PAY-028 | Intro discounted period trả tiền thật | Classify paid/trial chính xác |
| PAY-029 | Price increase consent pending | Không tự count paid renewal |
| PAY-030 | UI hiển thị nhầm kỳ billing | QA/release gate FAIL |

### 11.4. Apple StoreKit 2 và server verification

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| PAY-031 | `Product.purchase()` trả `.pending` | Không grant/paid event |
| PAY-032 | `.success(.unverified)` | Reject/unverified, no paid |
| PAY-033 | Verified JWS nhưng sai bundle ID | Server rejects |
| PAY-034 | Verified JWS Sandbox vào Prod | Sandbox quarantined |
| PAY-035 | StoreKit transaction `finish()` rồi app restart | Không nhân new buyer lần hai |
| PAY-036 | `Transaction.currentEntitlements` có grace entitlement | Không mặc định paid renewal |
| PAY-037 | Apple notificationUUID được gửi lại | Transport dedupe |
| PAY-038 | Two notifications cùng transactionId | Economic dedupe |
| PAY-039 | `DID_RENEW/BILLING_RECOVERY` | Verify transaction/period, renewal classified |
| PAY-040 | `EXPIRED` đến sau trạng thái mới hơn | Reconcile current store status |

### 11.5. Google Play purchase token và RTDN

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| PAY-041 | Purchase state PENDING | No entitlement/paid |
| PAY-042 | Client `PURCHASED` nhưng token invalid | Server reject |
| PAY-043 | Store token đã gắn account A, B claim | Ownership block |
| PAY-044 | RTDN `SUBSCRIPTION_RENEWED` duplicate | One economic renewal only |
| PAY-045 | Different renewal periods share token | Do not suppress all after first |
| PAY-046 | Replacement creates new linked purchase token | Same subscription lineage, not first buyer |
| PAY-047 | RTDN state-only message | Không tạo fake paid charge |
| PAY-048 | Google `SUBSCRIPTION_STATE_IN_GRACE_PERIOD` | Entitlement policy, no paid charge until verified |
| PAY-049 | Google `SUBSCRIPTION_STATE_ON_HOLD` | Entitlement/access update, no paid renewal |
| PAY-050 | Subscription acknowledgement retry | No extra economic transaction |

### 11.6. Canonical ledger và reconciliation

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| PAY-051 | Apple notification và client proof cùng transaction | One ledger occurrence |
| PAY-052 | Google RTDN và client submit same token | Idempotent state update |
| PAY-053 | Webhook events đến đảo thứ tự | Current verified state wins |
| PAY-054 | Verified transaction thiếu account attribution | Unattributed bucket, not fabricated |
| PAY-055 | Family Sharing recipient nhận entitlement | Không ghi người nhận thành paying purchaser |
| PAY-056 | Refund tháng sau cho charge tháng trước | Immutable gross + adjustment |
| PAY-057 | Xóa transaction sau refund | Ledger audit FAIL |
| PAY-058 | Financial report khác API-derived price | Reconciliation, not price × events |
| PAY-059 | Prod API credentials hết hạn | Data quality UNKNOWN, không báo 0 conversions |
| PAY-060 | ETL process replay một ngày | Unique constraints prevent duplication |

### 11.7. Renewal due, grace, censoring và churn

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| PAY-061 | Annual subscriber chưa đến hạn | Không vào monthly due denominator |
| PAY-062 | Trial chưa hết nhưng report paid renewal | FAIL |
| PAY-063 | Due kỳ được store xác minh | One renewal opportunity key |
| PAY-064 | Successful on-time verified renewal | Count one success |
| PAY-065 | Billing retry unresolved | Không auto success/final churn |
| PAY-066 | Paid recovery trong fixed outcome window | Count verified successful renewal |
| PAY-067 | Grace entitlement active chưa có charge | Entitled ≠ paid renewal |
| PAY-068 | Pause/defer reschedules due date | Update due opportunity schedule |
| PAY-069 | Trial cohort chưa mature | Exclude from matured trial→paid denominator |
| PAY-070 | Auto-renew canceled nhưng current entitlement active | Không gọi user đã expired ngay |

### 11.8. A/B paywall, attribution và sample quality

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| PAY-071 | Randomized eligible A/B 50/50 | Assignment ratio check |
| PAY-072 | Chỉ tính users exposed ở một arm | ITT population vẫn đủ assigned |
| PAY-073 | Variant B tăng paywall reach | Evaluate both reach and ITT paid |
| PAY-074 | 2 lần CTA trên một account | One unique payer if one verified charge |
| PAY-075 | Purchase ngoài app không có paywall event | Unattributed verified conversion |
| PAY-076 | A/B có trial offer eligibility khác nhau | Stratify/flag confounder |
| PAY-077 | Một cohort chỉ có 3 charges | Uncertainty/min sample reported |
| PAY-078 | Peeking daily sau nhiều variants | Inference/multiple-testing policy |
| PAY-079 | Device ID hashed được dùng tracking trái phép | Privacy gate FAIL |
| PAY-080 | ATT/analytics opt-out dẫn thiếu impression | Coverage disclosed, purchase rights intact |

### 11.9. Financial definitions, refunds và currencies

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| PAY-081 | 100 free trials counted as $ paid | Revenue metric FAIL |
| PAY-082 | Annual charge nhân thành 12 transactions | Economic dedupe FAIL |
| PAY-083 | Two currencies cộng raw | No unified revenue without FX |
| PAY-084 | Refund phát sinh sau report cutoff | Net as-of re-evaluation |
| PAY-085 | Family Sharing counted as two purchasers | Unique payer correction |
| PAY-086 | Catalog list price dùng thay actual paid amount | Finance reconciliation required |
| PAY-087 | Backend entitlement active nhưng bill retry | Paid vs entitled distinct |
| PAY-088 | Acknowledgement counted as paid | No duplicate paid event |
| PAY-089 | Refund event lặp | One refund adjustment |
| PAY-090 | Ad campaign claim last-click without proof | Attribution unknown |

### 11.10. Reliability, privacy và release governance

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| PAY-091 | JWS/purchaseToken raw in analytics event | Security/privacy FAIL |
| PAY-092 | Sandbox test transaction in Prod dashboard | Excluded/quarantined |
| PAY-093 | Notification endpoint returns 200 before durable save | Reliability correction |
| PAY-094 | Store server API outage during report | Unknown/freshness banner |
| PAY-095 | Purchase received after app kill | Server event makes ledger complete |
| PAY-096 | Wrong account on restore flow | Require verified ownership binding |
| PAY-097 | Plan impression event missing price | Diagnostics coverage FAIL |
| PAY-098 | Warehouse metric definition revised silently | Versioned KPI contract required |
| PAY-099 | Growth experiment increases refunds/deceptive UX | Guardrails stop despite CTA increase |
| PAY-100 | Close subscription growth report | Eligible denominator, verified starts/renewals, refunds, cutoff and evidence documented |

### 11.11. Test matrix theo lớp

| Lớp | Nên thử |
|---|---|
| **Unit domain** | Eligibility reasons, distinct identity, event dedupe, trial/paid/renewal classification |
| **Android instrumentation** | ProductDetails, CTA, pending/cancel/restore, lifecycle/offline, process death |
| **iOS StoreKit Testing** | Verified/unverified, pending Ask to Buy, refund/revoke, trial/intro, updates |
| **Backend integration** | JWS signature/environment, Google token verification, duplicate/out-of-order notifications, linked tokens |
| **Warehouse SQL** | Frozen denominators, matured due periods, distinct grains, late arrivals/refunds |
| **Operational drills** | Store API outage, sandbox leakage, wrong-account claim, backfill/rebuild consistency |
| **Privacy/security** | No raw proofs in analytics, consent-aware telemetry, role-based ledger access |

**Không biến 100 ô này thành 100% compliance**. Một lỗi cấp quyền dựa trên purchase giả, account A→B hoặc ghi free trial thành doanh thu phải được xử lý trước khi dùng dashboard hay phát hành tính năng thanh toán.

## 12. Thực hành: sáu bộ dữ liệu phễu độc lập

### 12.1. Cách đọc đề và cách chấm

Sáu nhánh **A, B, C, D, E, F hoàn toàn độc lập**. Không cộng số accounts trong nhánh A với RTDN nhánh D, không cộng refunds nhánh F vào renewals nhánh C. Tất cả dữ liệu là **synthetic**, giả định được store/backend xác minh đúng như đề bài, không phải số liệu thị trường hoặc ngưỡng Apple/Google. Nếu nguồn bằng chứng không đủ, câu trả lời phải là **UNKNOWN/chưa tính**, không tự suy ra success.

Quy ước:

```text
Share (%) = matching DISTINCT entities / valid matching denominator × 100
Percentage-point difference = later rate (%) - earlier rate (%)
Relative uplift (%) = (new rate / baseline rate - 1) × 100

Verified subscription start:
  a valid store-confirmed new subscription start, may be free trial.

Verified paid first charge:
  the new subscription chain's first verified economic charge.

Verified paid renewal:
  a distinct store-confirmed paid recurrence in a due period.

Unresolved retry or pending:
  not a paid success and not necessarily final churn.
```

### 12.2. Nhánh A — Tính phễu và đúng mẫu số người đủ điều kiện

Một ứng dụng có **20.000 authenticated accounts** trong cohort tuần 1. Ba nhóm loại trừ **không trùng nhau**, được xác minh tại đầu cohort:

- **3.000** đã có Premium và không thuộc mục tiêu “first purchase”.
- **1.000** ở storefront không mở bán gói.
- **1.000** không tương thích billing theo policy đã xác minh.

Trên các **eligible unique accounts** còn lại, cùng attribution window:

| Stage | Số unique eligible accounts |
|---|---:|
| Paywall đã hiển thị ít nhất một lần | 9.000 |
| Ít nhất một gói/giá đã thật sự visible | 7.200 |
| Chạm Subscribe CTA | 1.800 |
| Bắt đầu checkout qua store | 1.500 |
| Có verified new subscription start | 780 |
| Trong 780 starts: **first paid charge verified** | 480 |
| Trong 780 starts: **free trial start, chưa thu tiền** | 300 |

Ngoài 780 starts, còn **45 checkout đang pending/thiếu store verification** trong tập 1.500; chúng **không** được tính paid/start. Các kết quả khác trong checkout không được phân loại thêm trong đề. Tất cả stage counts là **distinct accounts** và đều thuộc cùng 15.000 eligible cohort.

Câu hỏi:

1. Mẫu số product-eligible là bao nhiêu?
2. Tỷ lệ eligible→paywall, paywall→plan visible?
3. Plan visible→CTA và CTA→store checkout?
4. Checkout→verified starts?
5. Eligible→verified starts?
6. Eligible→**first paid** và eligible→**free trial starts**?
7. Có được cộng 45 pending vào numerator không?
8. Marketing nói “780 người trả tiền”; đúng hay sai? Nêu hai KPI chính xác.

### 12.3. Nhánh B — Apple Notifications V2 và đếm giao dịch kinh tế

Server nhận **100 notification deliveries**, được đội kiểm thử phân chia thành **bốn tập không trùng nhau**:

- **22 delivery** là gửi lặp `notificationUUID` đã xử lý.
- **5 delivery** có signature/verification thất bại.
- **3 delivery** thuộc Sandbox, không phải Production.
- **70 delivery** là valid unique Production notifications sau các loại trừ trên.

Trong **70 valid unique Production notifications**:

- **50** cho thấy **new verified economic transaction occurrences** chưa từng được ghi trong ledger:
  - **30 new subscription starts**: gồm **12 free trial zero-price** và **18 verified first paid charges**.
  - **20 verified paid renewal occurrences** của các subscriptions cũ, các kỳ đã đến hạn.
- **20** là thông báo **status-only** (renewal status, billing retry/grace/other changes) **không tạo economic occurrence mới**.

Giả định **mọi verified first paid/renewal nói trên thực sự có charge**, không có refund trong bộ dữ liệu nhánh B; 12 trial không thu tiền. Không có dữ liệu giá nên **không được tính amount**.

Câu hỏi:

1. Tỷ lệ unique valid Production notifications trên deliveries?
2. Bao nhiêu deliveries không được dùng làm transaction facts, và thuộc nhóm nào?
3. Có bao nhiêu **economic occurrences** khác nhau?
4. Có bao nhiêu verified **new starts**?
5. Có bao nhiêu verified **first paid** và verified **paid renewals**?
6. Tổng paid economic occurrences của hai loại vừa nêu?
7. Vì sao không cộng 100 hoặc 70 vào “new paid subscribers”?
8. Nếu 20 status-only về sau trigger queries có state thay đổi, có được sửa paid occurrences mà không có verified charge mới không?

### 12.4. Nhánh C — Renewal due với retry và right-censoring

Một cohort subscription có **1.000 chains**, tất cả được xác minh, trong báo cáo ngày cutoff:

- **150 chains chưa đến ngày renewal due** tính tới cutoff.
- **850 chains đã đến due date**, tách thành bốn nhóm không trùng:
  - **620** có verified paid renewal **đúng hạn**.
  - **80** có verified paid renewal **hồi phục sau lỗi thanh toán trong observation window đã định**.
  - **100** đã xác minh **final non-renewal/expired** theo policy cho cửa sổ đó.
  - **50** còn **billing retry/unknown outcome chưa kết thúc** tại cutoff.

Không có plan migration/rescheduling trong nhánh C. Định nghĩa **as-of renewal success** dùng tất cả **850 due opportunities**, và **known-case renewal rate** chỉ dùng 620+80 successes và 100 final failures (loại 50 unresolved). **Không gọi 50 là final churn**.

Câu hỏi:

1. Mẫu số **renewal-due** và số chưa đến hạn?
2. Tổng verified successful paid renewals?
3. As-of renewal success trên 850 due?
4. Known-case renewal rate (chỉ final outcomes)?
5. Tỷ lệ on-time và recovered trên due denominator?
6. Final failure và unresolved chiếm bao nhiêu % due opportunities?
7. Có được tính 150 chưa đến hạn vào renewal denominator không?
8. Nếu 50 unresolved thành paid sau cutoff, dashboard “as-of cutoff” ban đầu có sai không? Cần mô tả version/time ra sao?

### 12.5. Nhánh D — Google Play RTDN, pending và plan replacement

Một ứng dụng Android có **4.000 eligible unique accounts** trong cohort; **2.400** trong số đó nhìn thấy paywall/plan. Backend nhận **800 RTDN deliveries**, chia các nhóm **không trùng nhau**:

- **120** duplicate notifications đã xử lý.
- **50** Sandbox/test deliveries.
- **30** không vượt qua server verification/provenance checks.
- **600** valid Production notifications, được backend đối chiếu:
  - **360 verified new subscription starts**: **140 free-trial starts** và **220 first paid starts**.
  - **120 verified paid renewal occurrences** của subscriptions đang tồn tại.
  - **60 plan/base-plan replacement events** được link token cũ; **không** là first start hoặc due paid renewal **theo metric của bài này**. Đề không cho biết có proration charge.
  - **60 lifecycle/status-only events** không tạo new paid occurrence.

Trong nhánh D, các **360 new starts là 360 distinct eligible accounts**; 140 trial chưa thu tiền. Không có thông tin số tiền, trial paid conversion về sau hoặc refunds.

Câu hỏi:

1. Tỷ lệ valid Production notifications trên tổng RTDN deliveries?
2. Có bao nhiêu notification deliveries không vượt qua các bộ lọc?
3. Verified new subscription starts là bao nhiêu?
4. Verified first paid starts, free-trial starts và paid renewal occurrences?
5. Eligible→new start và eligible→first paid?
6. Eligible→free trial và paywall viewers→verified new start?
7. Có thể lấy `purchaseToken count` hoặc 60 replacements để cộng new paid subscribers không?
8. Có thể tính realized revenue từ 220+120 events nếu không biết actual charge amount/refund/proration không?

### 12.6. Nhánh E — A/B paywall: ITT và conditional exposure khác nhau

Một A/B test randomize đúng **12.000 eligible accounts** vào **A và B, mỗi nhóm 6.000**, với cùng eligibility logic và 7-day attribution window. Giả định mỗi account chỉ có một verified first paid charge trong window nếu paid:

| Metric | A | B |
|---|---:|---:|
| Assigned eligible accounts | 6.000 | 6.000 |
| Plan/paywall actually exposed accounts | 4.000 | 4.200 |
| Verified **first paid** accounts | 160 | 210 |
| Verified **free-trial starts** (không thu tiền) | 80 | 105 |

Các paid và trial accounts **không trùng trong cùng arm**; toàn bộ thuộc eligible assignment, đã được xác minh với backend/store. Không có refunds hoặc future renewals trong dữ kiện.

Câu hỏi:

1. ITT **first paid conversion** theo eligible accounts của A và B?
2. Absolute difference theo **percentage points** và relative lift của B?
3. First paid conversion trên **exposed accounts** từng arm?
4. Tổng verified subscription start (paid+trial) và start rate theo eligible cho A/B?
5. B tăng start rate bao nhiêu percentage points?
6. Vì sao không gọi 80/105 free trials là paid conversions?
7. Có đủ dữ liệu để kết luận **statistical significance/long-term net revenue uplift** không?
8. Nếu B khiến nhiều user được exposed hơn, vì sao ITT nên là primary decision metric?

### 12.7. Nhánh F — Gross, refunds, net và giới hạn của paying users

Một financial reconciliation dataset **chỉ chứa giao dịch USD, tất cả amount đã được store/finance xác minh**. Trong kỳ:

- **300 verified first paid charge occurrences**, mỗi charge đúng **10 USD**.
- **200 verified paid renewal occurrences**, mỗi charge đúng **10 USD**.
- **180 verified free trial starts**, **0 USD**, không trùng với 300 first paid occurrences trong cùng kỳ.
- Sau đó, trước analysis cutoff đã có **30 complete refunds của first charges** và **20 complete refunds của renewal charges**, mỗi refund **10 USD**, không có refund lặp.
- Không có taxes/fees/FX trong dữ kiện; những khoản này phải được xem riêng nếu muốn store proceeds.

Giả định có một first paid charge cho mỗi unique first-paying account trong 300 first charges; 200 renewals **có thể thuộc chính những người đã trả trước**, nên không được cộng làm 500 distinct paying users nếu không có identity dedupe.

Câu hỏi:

1. Verified gross paid occurrences và gross paid amount?
2. Tổng refund occurrences và refund amount?
3. Net paid amount **sau refund trước fees/taxes** là bao nhiêu USD?
4. Refund occurrence rate trên verified paid occurrences?
5. Net unrefunded paid occurrences as-of cutoff?
6. 180 trial starts đóng góp bao nhiêu verified gross cash trong kỳ?
7. Có thể gọi `300+200=500 paying users` không?
8. Có thể dùng net 4.500 USD làm developer proceeds đã nhận từ cửa hàng không? Vì sao?

### 12.8. Hồ sơ học viên cần nộp

1. **Metric contract** cho eligible→plan visible, eligible→verified new start, eligible→first paid, trial→paid và due→verified renewal.
2. **Eligibility snapshot** với reason, account granularity, storefront/offer eligibility, app build và cutoff.
3. **iOS StoreKit 2/Apple Server API** event-handling plan gồm verified JWS, notificationUUID và original transaction chain.
4. **Google Play Billing/RTDN/subscriptionsv2** plan gồm purchaseToken, pending, linked tokens, acknowledgement, grace/hold.
5. **Canonical backend ledger schema** có dedupe keys, raw evidence restricted, provenance, refund adjustments và account isolation.
6. **Warehouse SQL** với cohort frozen, maturation/watermarks, trial/paid separation và QA assertions.
7. **Đáp án A–F độc lập** có số học, đơn vị, đúng denominator và verdict UNKNOWN nếu thiếu.
8. Chọn ít nhất **4 eligibility tests, 4 UI event tests, 4 Apple/Google proof tests, 4 ledger/renewal checks và 2 privacy/security drills** từ `PAY-001`..`PAY-100`.

## 13. Đáp án và tự đối chiếu sáu nhánh

### 13.1. Nhánh A — Eligible 15.000; verified starts 5,2%, paid 3,2%

```text
All authenticated accounts = 20,000.
Disjoint exclusion groups:
  Already Premium = 3,000.
  Unsupported storefront = 1,000.
  Unsupported billing = 1,000.

Product-eligible denominator:
  20,000 - 3,000 - 1,000 - 1,000 = 15,000 accounts.

Eligible -> paywall reach:
  9,000 / 15,000 × 100 = 60.00%.

Paywall -> plan visible:
  7,200 / 9,000 × 100 = 80.00%.

Plan visible -> CTA:
  1,800 / 7,200 × 100 = 25.00%.

CTA -> checkout:
  1,500 / 1,800 × 100 = 83.33%.

Checkout -> verified starts:
  780 / 1,500 × 100 = 52.00%.

Eligible -> verified subscription start:
  780 / 15,000 × 100 = 5.20%.

Eligible -> verified first paid:
  480 / 15,000 × 100 = 3.20%.

Eligible -> verified free trial start:
  300 / 15,000 × 100 = 2.00%.
```

**45 pending/unknown không được cộng vào 780 starts** vì chưa có verified store outcome. Trong 780 starts có **480 verified first paid**, **300 free trial**; marketer nói “780 người trả tiền” là **sai**. Hai KPI nên báo:

- **5,20% eligible→verified new subscription start**, gồm paid và free trial.
- **3,20% eligible→verified first paid charge**, chỉ nhóm đã có charge.

Không có dữ liệu renewal/trial→paid nên không suy 300 trial sẽ trở thành paying users; cũng không biết eventual outcome của 45 pending.

### 13.2. Nhánh B — 70/100 valid production notifications; 38 paid occurrences

```text
Total delivery attempts = 100.

Duplicates = 22.
Invalid signature = 5.
Sandbox/test = 3.
Accepted unique valid Production notifications:
  100 - 22 - 5 - 3 = 70.

Valid Production notification share:
  70 / 100 × 100 = 70.00%.

Excluded delivery attempts:
  22 + 5 + 3 = 30.

Verified new economic occurrences:
  30 new starts + 20 paid renewals = 50.

Among new starts:
  12 free trials (zero cash).
  18 first paid charges.
  Check: 12 + 18 = 30.

Paid economic occurrences:
  18 first paid + 20 paid renewal = 38.

Status-only without new economic occurrence:
  20.
Check: 50 + 20 = 70.
```

**Không có 100 hoặc 70 “new paid subscribers”**: 100 là số deliveries, 70 là unique valid notifications, 50 là economic occurrences **gồm renewals**, và chỉ **18 là first paid charges**. Có **30 new subscription starts** nhưng 12 trial không thu tiền. Nếu 20 status-only làm backend query trạng thái mới, chỉ ghi thêm paid occurrence khi **có verified new economic transaction riêng**. Không có giá nên không tính tiền.

### 13.3. Nhánh C — 82,35% realized as-of renewal, 87,5% known-case

```text
Subscription chains in source cohort = 1,000.
Not-yet-due chains = 150.
Due renewal opportunities = 1,000 - 150 = 850.

Verified successful paid renewals:
  620 on-time + 80 recovered = 700.

Check due outcomes:
  620 + 80 + 100 final failures + 50 unresolved = 850.

As-of success (all due opportunities):
  700 / 850 × 100 ≈ 82.35%.

Known-case success (only terminal outcomes):
  700 / (700 + 100) × 100
  = 700 / 800 × 100 = 87.50%.

On-time due rate:
  620 / 850 × 100 ≈ 72.94%.

Recovered paid renewal share of due:
  80 / 850 × 100 ≈ 9.41%.

Final non-renewal:
  100 / 850 × 100 ≈ 11.76%.

Unresolved:
  50 / 850 × 100 ≈ 5.88%.
```

**150 chưa đến hạn không vào renewal-due denominator**. **50 còn retry/unknown** không phải verified renewal nhưng **chưa phải final churn**. Hai rates 82,35% và 87,50% trả lời khác nhau; báo rõ names/cutoff. Khi 50 có outcome sau cutoff, có thể:

1. Giữ **historical as-of snapshot** 82,35% tại cutoff cũ.
2. Xuất **restated/as-of-later report** với paid successes/failures mới và evidence.
3. Với matured fixed-window metric, chỉ so các kỳ đã có đủ cửa sổ quan sát.

Không âm thầm sửa dashboard trước đây mà không có version/finalization note.

### 13.4. Nhánh D — 75% RTDN hợp lệ, first-paid 5,5% eligible

```text
RTDN deliveries = 800.
Duplicate = 120.
Sandbox/test = 50.
Verification fail = 30.

Valid Production notifications:
  800 - 120 - 50 - 30 = 600.

Valid share:
  600 / 800 × 100 = 75.00%.

Excluded delivery attempts:
  120 + 50 + 30 = 200.

Classifications of the 600 valid:
  360 new verified subscription starts.
  120 verified paid renewals.
  60 plan replacements (not first start or due renewal here).
  60 lifecycle/status-only.
  Check: 360 + 120 + 60 + 60 = 600.

Among 360 new starts:
  140 free trial.
  220 first paid.
  Check: 140 + 220 = 360.

Eligible -> verified new starts:
  360 / 4,000 × 100 = 9.00%.

Eligible -> verified first paid:
  220 / 4,000 × 100 = 5.50%.

Eligible -> verified trial:
  140 / 4,000 × 100 = 3.50%.

Paywall viewers -> verified new starts:
  360 / 2,400 × 100 = 15.00%.
```

**Không cộng 60 plan replacements thành 60 new subscribers**, dù có `linkedPurchaseToken` mới. 120 paid renewals thuộc existing subscriber periods; **không thêm vào first paid starts**. Nếu xét **hai loại charge đã nêu** có 220+120=340 verified paid occurrences, nhưng replacements có thể có financial adjustments chưa được đề cung cấp, nên **không tuyên bố 340 là mọi tiền thu hoặc tính realized revenue**. Không biết actual amounts/refunds/proration.

### 13.5. Nhánh E — First paid ITT: A 2,67%, B 3,50%

```text
Eligible assignment:
  A = 6,000 accounts.
  B = 6,000 accounts.

ITT verified first paid:
  A = 160 / 6,000 × 100 ≈ 2.6667% ≈ 2.67%.
  B = 210 / 6,000 × 100 = 3.50%.

Absolute paid-rate difference:
  3.50% - 2.6667% ≈ +0.8333 percentage points.

Relative paid-rate lift:
  (3.50 / 2.6667 - 1) × 100
  = 31.25% (B vs A).

Conditional first paid per exposed accounts:
  A = 160 / 4,000 × 100 = 4.00%.
  B = 210 / 4,200 × 100 = 5.00%.

Verified new subscription starts:
  A = 160 paid + 80 trial = 240.
  B = 210 paid + 105 trial = 315.

Eligible -> verified new start:
  A = 240 / 6,000 × 100 = 4.00%.
  B = 315 / 6,000 × 100 = 5.25%.

Start-rate absolute difference:
  5.25% - 4.00% = +1.25 percentage points.
```

B có higher observed first-paid and start conversion theo dữ kiện, nhưng **không đủ cơ sở để tuyên bố statistical significance, causality chắc chắn, LTV hay net revenue uplift**: cần inference plan, confidence intervals, sample ratio checks, trial→paid/renewals, refunds và cohort consistency. Trial **80/105** là subscription starts hợp lệ nhưng **chưa thu tiền**, không được cộng vào 160/210 first paid.

**ITT là primary decision metric** vì nó giữ toàn bộ randomized eligible assigned accounts, kể cả users không exposed. B có nhiều exposed accounts hơn (4.200 so với 4.000), và sự khác biệt reach này có thể là một phần hiệu ứng UI; chỉ dùng conditional exposed denominator có thể gây selection bias.

### 13.6. Nhánh F — Gross $5.000, hoàn $500, net $4.500

```text
Verified first paid occurrences = 300.
Verified paid renewal occurrences = 200.
Total verified paid occurrences = 300 + 200 = 500.

First paid gross:
  300 × $10 = $3,000.

Renewal gross:
  200 × $10 = $2,000.

Gross cash (per exercise assumptions):
  $3,000 + $2,000 = $5,000.

Refunded first paid occurrences:
  30 × $10 = $300.

Refunded paid renewal occurrences:
  20 × $10 = $200.

Total refunded occurrences:
  30 + 20 = 50.

Total refund amount:
  $300 + $200 = $500.

Net amount after refunds, before fees/taxes:
  $5,000 - $500 = $4,500.

Refund occurrence rate:
  50 / 500 × 100 = 10.00%.

Unrefunded paid occurrences at cutoff:
  500 - 50 = 450.

Free trial starts:
  180 × $0 = $0 verified gross cash in this period.
```

**500 paid occurrences không chứng minh 500 distinct paying users**: 200 renewals có thể đến từ chính 300 accounts đã first paid ở kỳ trước. Chỉ có thể khẳng định 300 first paid occurrences thuộc 300 accounts theo giả định; unique paying users cả kỳ cần account/chain dedupe.

**$4.500 là net sau refunds trong bộ dữ liệu giả định, trước taxes/fees**, không phải developer proceeds đã nhận. Muốn proceeds cần official store financial/settlement reports và chính sách tax/commission/FX, không suy từ paywall niêm yết.

### 13.7. Mười hai nhận định đúng/sai

1. “CTA tap là store-verified paid conversion.” — **Sai**.
2. “Free trial bắt đầu thành công có thể cấp entitlement nhưng chưa có first paid charge.” — **Đúng**.
3. “Người đã có Premium nên luôn nằm trong mẫu số new-first-purchase.” — **Sai**.
4. “Một user có thể có nhiều paywall impressions nhưng chỉ một verified first start.” — **Đúng**.
5. “Apple notificationUUID duplicate và transactionId duplicate là cùng một loại khóa.” — **Sai**.
6. “Google Play purchaseToken nên được backend xác minh qua subscriptionsv2.” — **Đúng**.
7. “Google subscription renewal cần acknowledge như initial purchase mỗi kỳ.” — **Sai**.
8. “Grace entitlement có nghĩa paid renewal đã được thu.” — **Sai**.
9. “Annual subscription chưa đến hạn tháng này không vào monthly renewal due denominator.” — **Đúng**.
10. “Refund sau tháng có purchase có thể cần adjustment thay vì xóa record gốc.” — **Đúng**.
11. “Nếu A/B có same paid-per-exposed rate, ITT luôn bằng nhau.” — **Sai**.
12. “Có verified store transaction nhưng không có client CTA event có thể do mua/renew ngoài app hoặc thiếu telemetry.” — **Đúng**.

## 14. Anti-patterns: những cách đo phễu paywall tạo ra KPI sai

| Sai lầm | Hậu quả | Cách đúng |
|---|---|---|
| Dùng all MAU làm mẫu số eligible first buy | Pha existing subscribers và non-eligible users | Frozen product-eligible cohort |
| Đổi eligible denominator sau khi người dùng mua | Conversion quá khứ tự tăng | Immutable snapshot + versioned definition |
| Loại users không tải được ProductDetails như not eligible | Che lỗi network/SDK | UNKNOWN + coverage |
| Gộp regular-product eligible với trial-offer eligible | Trial conversion không có nghĩa | Separate offer eligibility |
| Không phân biệt storefront và unsupported market | Sai reach/pricing | Storefront checks, explicit reasons |
| Dùng số app opens làm paywall impressions | Users chưa thấy gói bị đếm | Actual rendered visible plan |
| Emit impression mỗi Compose recomposition | Inflated denominator | Once per opportunity/visibility |
| Emit impression mỗi SwiftUI body evaluation | Inflated events | Domain viewability state |
| UI shell loading được tính là price impression | Offer chưa hiển thị | Plan/price loaded + visible |
| Price hardcoded thay store-provided price | Sai currency/trial/terms | Store product details at display time |
| ProductDetails cache cũ trong Play Billing | Offer token invalid | Refresh eligible offer details |
| Apple isEligibleForIntroOffer true tức store có free trial | Claim offer không cấu hình | Check actual intro offer existence |
| Chỉ có `plan_selected` mà tính purchase | Click ≠ transaction | Verified store proof |
| CTA click 3× thành 3 paying users | Double count | Distinct account/chain |
| Checkout requested coi store sheet đã thực hiện | Sheet có thể không mở | Explicit observation stages |
| Purchase cancelled coi subscription churn | Nhầm luồng mới với subscription hiện có | Separate acquisition/renewal states |
| Pending purchase ghi first paid | Premature grant/revenue | Wait store PURCHASED verification |
| Ask to Buy pending cấp Premium | User chưa được duyệt | Pending UX and later verify |
| StoreKit .unverified vẫn grant | Security issue | Reject and investigate |
| Client `PURCHASED` được xem final authority | Can be replayed/misbound | Backend Play Developer API |
| Apple JWS decode nhưng không verify signature | Forged transactions | Trusted signature validation |
| JWS đúng chữ ký nhưng sai app/environment | Cross-app/sandbox contamination | Check bundle/app/environment |
| Xử lý token/JWS không kiểm account owner | Cross-account entitlement leak | Verified ownership binding |
| Apple notificationUUID làm unique economic key | New notifications same transaction double paid | Transaction occurrence dedupe |
| Apple originalTransactionId làm unique paid charge key | Mất mọi renewals sau lần đầu | transactionId per occurrence |
| Google RTDN message count là renewals | Status/duplicates counted as money | Query subscriptionsv2 + period proof |
| Google orderId làm primary key mọi purchases | Có purchases không có orderId | PurchaseToken resource identity |
| Google purchaseToken count = renewal count | Token có thể trải nhiều kỳ | Verified recurring period grain |
| Google linkedPurchaseToken mới = user mới | Upgrade/downgrade inflate growth | Subscription chain merge |
| Một renewal có client+server notifications nên cộng hai | Double count | Canonical ledger unique key |
| Acknowledge lặp được coi paid twice | Không có economic event mới | Acknowledge is processing signal |
| App Store grace period counted as paid renewal | Thu tiền chưa thành công | Entitled vs paid separate |
| Google account hold counted as paid active | False revenue/entitlement | Current store status checks |
| Auto-renew OFF -> churn ngay | User còn entitlement đến expiry | Due/expiry state |
| Family Sharing recipient = paying buyer | Overcount paid users | Purchaser vs beneficiary |
| Trial starts được cộng tiền list price | Cash không phát sinh | Trial=0 unless actual charge |
| Intro discount nhân giá regular | Overstated revenue | Verified actual charge |
| Annual plan được mô phỏng thành 12 store renewals | Double count economics | One real charge and normalization separately |
| Refund xóa purchase row | Historical audit mất | Append adjustment |
| Tổng VND+USD không FX | Số tiền vô nghĩa | Currency-specific or FX policy |
| Dùng displayed price × clicks làm MRR | Không phải thu tiền | Verified charge/settlement |
| Gọi net after refunds là store proceeds | Chưa fees/taxes/FX | Official financial reconciliation |
| Dùng currentEntitlements để đếm mọi paid renewals | Chỉ là current entitlement snapshot | Transaction history/ledger |
| Đếm mọi active subscribers là due opportunities | Bao gồm annual/trial chưa đến kỳ | Verified due period denominator |
| Tính 50 unresolved retry thành final churn | Overstated churn | Pending/retry category |
| Loại 50 retry khỏi mẫu số rồi gọi final cohort rate | Selection bias | As-of vs completed-case labels |
| Đổi cutoff khi chart cũ xấu | Metrics không đối chiếu được | Watermark/versioned reporting |
| Dùng processing date thay purchase event time | Late notification lệch kỳ | Event-time with cutoff |
| Trial chưa mature vẫn vào trial→paid denominator | False low conversion | Matured trial cohort |
| Dùng last paywall click gán mọi store renewal | Attribution sai | Unattributed store activity allowed |
| Không có CTA thì bỏ verified purchase khỏi ledger | Lost transactions | Store authoritative separately |
| Apple/Google store account được xem bằng app account | Wrong ownership | Explicit verified linking |
| Lấy hashed email/GPS làm cross-device identifier | Privacy/tracking risk | Scoped account mapping |
| ATT denied thì không cho user mua | Trái trải nghiệm/quyền mua | Commerce independent of ad tracking |
| Analytics opt-out nhưng server không cấp entitlement | Trộn telemetry và business rights | Server verification unaffected |
| Đưa signed JWS/purchaseToken vào analytics tags | Lộ chứng cứ thanh toán | Server restricted storage |
| Raw transaction payload trong Crashlytics | Sensitive data leakage | Redacted reference only |
| Firebase auto IAP + custom purchase events cộng thẳng | Double count | Source tags and server ledger |
| Toàn bộ sandbox vào production dashboards | Phóng đại revenue | Strict environment separation |
| App Store Notification HTTP 200 trước khi durable save | Mất notification qua outage | Durable queue/processing ack |
| Sợ retry nên reject all duplicates bằng generic 500 | Throttle/retry storm | Idempotent 2xx for processed |
| Status notification mới ghi đè current state dù stale | Entitlement rollback sai | Reconcile latest store state |
| Backend API outage được hiển thị là zero sales | False business crisis | Data freshness UNKNOWN |
| A/B phân tích chỉ users đã exposed | Selection bias | ITT eligible-assigned |
| A/B group 50/50 nhưng không kiểm SRM | Randomization lỗi | Assignment checks |
| Thấy +0,8pp thì gọi statistically significant | Không đủ inference | Confidence/power plan |
| Tăng CTA bằng dark patterns/ẩn renewal terms | Refund/trust/regulatory risk | Transparent paywall UX |
| 99 PASS tests nhưng 1 forged purchase được grant | Hard security failure | Stop and fix verification |
| Trộn Apple/Google renewal windows | Không cùng policy/period | Platform-aware due reconciliation |
| Không có owner/kết luận definition | KPI đổi mỗi sprint | Versioned metric contract |

### 14.1. Ba lớp kết quả không được tự “ép khớp”

Một dashboard có thể có:

```text
Client paywall impressions:          10,000.
SDK auto in_app_purchase events:       900.
Backend verified subscription starts: 780.
Backend verified first paid charges:   480.
```

Không có phương trình bắt buộc các con số đó bằng nhau. App có thể có sessions offline, SDK auto event bị thiếu/đúp, trial zero-price, account restore, purchase ngoài app và late store notification. **Chẩn đoán từng chênh lệch bằng source/identity/period**, không chỉnh sửa số ledger cho giống marketing events.

### 14.2. Hard invariants nên được bảo vệ hơn một chỉ số đẹp

- **Never grant entitlement based only on client CTA or unauthenticated token.**
- **Never count a trial start as a paid charge unless store actually confirms charge.**
- **Never count the same economic transaction twice because of notification retries.**
- **Never count a subscription not yet due in renewal denominator.**
- **Never reuse another account's purchase proof to grant the wrong account.**
- **Never hide missing store verification under a zero-sales chart.**
- **Never monetize tracking data in violation of user permissions/consent.**

Nếu một trong các invariants này FAIL, sửa pipeline/store handling trước khi dùng KPI để quyết định giá/marketing spend.

### 14.3. Đừng tối ưu acquisition để phá retention

Một paywall “thành công” trong tuần đầu có thể làm tăng:

- Refunds do trial terms không rõ.
- Billing-support tickets và review 1 sao.
- Involuntary churn vì không giải thích expiry/charge.
- Permission/privacy complaints khi ad SDK thu dữ liệu trái mục đích.
- Cancellation ngay trước kỳ trả phí, làm trial→paid thấp.

Do đó **A/B decision framework** nên có verified first paid ITT, matured trial→paid, refund-adjusted revenue, renewal retention, complaints/chargeback và guardrails, không chỉ CTA click lift.

### 14.4. Sự kiện “buyer” cũng không tự là một người

Một subscription có thể có paid purchaser, family-share beneficiary, active user trong app, payer doanh nghiệp và tài khoản dùng đa thiết bị. Khi báo “paying users”, phải xác định **ai trả tiền** theo store/finance evidence, không lấy mọi `entitlement_granted` row. Với Google Play token replacement và Apple originalTransactionId, vẫn cần mapping đúng identity chain; không gom các accounts bằng tên hoặc email không được phép.

## 15. Runbooks chẩn đoán sai lệch phễu paywall và subscriptions

### 15.1. Runbook A — Apple notifications đến trùng hoặc sai thứ tự

**Triệu chứng:** dashboard ghi 20 paid renewals từ Apple, nhưng số store transactions verified mới chỉ 12; logs có nhiều `DID_RENEW` được gửi lại.

```text
Intake:
  production appId/bundleId, environment, notification type,
  notificationUUID, signedDate, transactionId, originalTransactionId.

Verify:
  JWS signature/trust chain, Apple app identity, timestamps,
  store transaction and renewal info signed by Apple.

Deduplicate:
  notificationUUID as transport key;
  transactionId as economic occurrence key.

Reconcile:
  Get Transaction History / Get All Subscription Statuses
  for current state if notification stale/out-of-order.

Report:
  deliveries, valid unique notifications, unique paid renewals,
  error/duplicate/unresolved counts as different fields.
```

Không sửa bằng cách bỏ `DID_RENEW` events hàng loạt theo `originalTransactionId`: như vậy sẽ **xóa mọi renewals hợp lệ sau lần đầu**. Dùng `transactionId` cho từng paid occurrence và `originalTransactionId` cho chain. Apple notifications có thể retry; cần trả HTTP success sau khi đã bền hóa xử lý để không gây mất sự kiện, và dùng Notification History khi ingestion outage. Tham khảo [Apple — Responding to App Store Server Notifications](https://developer.apple.com/documentation/appstoreservernotifications/responding-to-app-store-server-notifications).

### 15.2. Runbook B — Google RTDN cho thấy tăng “purchases” dù chỉ đổi plan

**Triệu chứng:** sau khi ra yearly plan, growth dashboard tăng 60 “new buyers” nhưng backend thấy 60 `linkedPurchaseToken` replacement.

1. Kiểm purchaseToken, `subscriptionState` và `lineItems` qua `purchases.subscriptionsv2.get`, không chỉ RTDN type.
2. Kiểm `linkedPurchaseToken` để nối purchase instance cũ/mới.
3. Xác định 60 operations là **upgrade/downgrade/replacement** hay thực sự new subscriber starts.
4. Kiểm trạng thái paid/proration/deferral; **không suy tiền từ token mới**.
5. Dedupe RTDN transport và canonical chain/period riêng.
6. Cập nhật subscription state/entitlement đúng account và idempotently.
7. Backfill metric first paid/new starts sau khi versioned definition được review.

Nếu nhận token mới nhưng trước đó user đã thuộc same subscription chain, **không tính thêm unique new buyer**. Với kỳ charge mới, phải có verified economic occurrence riêng, không dùng replacement count.

### 15.3. Runbook C — Eligible conversion tăng đột ngột nhưng transactions không đổi

**Triệu chứng:** tỷ lệ eligible→first paid tăng từ 3% lên 6%, nhưng số verified paid purchases giữ nguyên 300.

Kiểm mẫu số:

```text
Old denominator = 10,000 eligible accounts -> 300/10,000 = 3.0%.
New denominator = 5,000 eligible accounts  -> 300/5,000  = 6.0%.

Ask:
  Did eligibility logic change?
  Did new Premium customers get removed from historical cohort?
  Were unknown ProductDetails/network failures marked ineligible?
  Did account-id merge or data partition change?
  Did store country/rollout eligibility change?
```

Đừng khen paywall vì conversion doubled trước khi giải thích population. Khôi phục **frozen cohort snapshots** và versioned metric definition, công bố trước/sau với cùng eligibility logic khi có thể.

### 15.4. Runbook D — Free trial làm “paid conversion” bị thổi phồng

**Triệu chứng:** một UX variant tăng 500 trial starts, dashboard doanh thu báo tăng 500 paid subscribers ngay ngày đầu.

1. Lấy verified subscription starts và phân loại **free trial/discounted paid/regular paid** theo transaction và offer.
2. Không dùng catalog price nhân số trial starts.
3. Xây **trial maturity cohorts**, mỗi trial đủ window sau due.
4. Chỉ ghi first paid khi có **actual verified charge**, không dùng future expectation.
5. Theo dõi cancellation trước trial end và retry/grace sau due.
6. Đối chiếu App Store/Google settlements khi tính realized revenue.
7. Nếu thí nghiệm chưa đủ matured, báo **trial start lift** và **paid outcome pending**, không gọi ROI đã được chứng minh.

Không chặn entitlement trial hợp lệ chỉ vì chưa có tiền; **quyền và charge là hai trạng thái độc lập**.

### 15.5. Runbook E — Renewal rate giảm khi billing retry tăng

**Triệu chứng:** ngày 15, renewal “rate” giảm mạnh vì thêm nhiều subscriptions đang retry.

```text
Segment each due opportunity:
  verified paid on-time
  verified paid recovery within window
  final non-renewal/expired after correct store state
  unresolved billing retry/grace
  not-yet-due / window not matured

Compute separately:
  as-of realized successful renewals / all due
  completed-case success / terminal outcomes
  matured fixed-window success / matured due opportunities
```

Với Apple Billing Grace Period có thể **tiếp tục quyền** dù chưa thu tiền; Google grace/hold có ngữ nghĩa riêng. Không gọi tất cả retry là churn hoặc tất cả grace là paid renewal. Kiểm latest store statuses sau notification, đặc biệt recovery có thể **thay due schedule**. Báo số unresolved và data cutoff, không tự xóa các rows khó.

### 15.6. Runbook F — Net revenue dashboard không khớp store settlements

**Triệu chứng:** server ledger báo gross 10.000 USD, dashboard finance nhận 8.900 USD, marketing suy “1.100 USD thất thoát”.

Phân loại sai lệch:

| Nhóm | Cần kiểm |
|---|---|
| Refund/chargeback | Có verified adjustments khác kỳ không? |
| Tax/commission | Store fee/market tax có làm payout khác gross không? |
| Currency/FX | Dùng source FX rate và settlement currency nào? |
| Period cutoff | Event date vs settlement date, timezone và late reports |
| Offer price | Trial/intro/discount actual paid amount vs list price |
| Ledger dedupe | Notification replay/plan replacement có double count không? |
| Missing transactions | Apple/Google API sync hoặc store financial report outage |
| Identity | Family Sharing/enterprise access có bị gọi paying user không? |

Không điều chỉnh paid conversion numerator để làm dollar totals khớp. Cần reconciliation record và **finance-approved metric names**: gross bookings, refunds, net-after-refunds và actual store proceeds.

### 15.7. Runbook G — Giao dịch store hợp lệ bị cấp Premium cho account khác

**Triệu chứng:** cùng một purchase token được user B submit để nhận entitlement, trong khi server đã bind token/chain với account A.

1. **Ngừng grant** cho claim mới khi ownership chưa rõ, bảo toàn entitlement đúng của account A.
2. Kiểm signed JWS/Google purchaseToken resource, bundle/package/product/environment.
3. Kiểm account binding gốc, externalAccountIdentifiers nếu được thiết kế hợp pháp, lịch sử restore và family sharing.
4. Không lấy client-supplied email/device ID/analytics user ID làm bằng chứng duy nhất.
5. Lưu sanitized incident evidence và hạn chế quyền truy cập raw purchase proofs.
6. Sửa restore/transfer policy có reviewer và user verification phù hợp; không tự đánh dấu B là purchaser.
7. Test account A→B, logout/login, two devices, reused proof/replay và failed ownership validation.

Đây là **security/entitlement hard blocker**. KPI tăng trưởng không được ưu tiên hơn tránh cấp quyền sai và lộ thông tin đăng ký người khác.

### 15.8. Runbook H — A/B paywall có uplift nhưng nhóm exposed khác nhau

**Triệu chứng:** nhóm B trả phí 5% trên exposed users, A 4%; team công bố “+25% revenue” ngay lập tức.

Quy trình:

- Kiểm assignment ratio và eligibility frozen giống nhau.
- Tính **ITT paid conversion trên eligible assigned** trước.
- Kiểm plan visibility/exposure coverage theo variant.
- Kiểm actual paid vs trial, offer eligibility và price mix.
- Kiểm refunds, complaints, renewal outcomes nếu thời gian cho phép.
- Chạy inference/uncertainty chính thức, không tuyên bố significance từ phần trăm đơn lẻ.
- Không gọi **paid conversion lift** là **revenue lift** nếu amounts/proceeds chưa được đối chiếu.

Một variant có thể tăng reach nhưng giảm paid-per-exposed; ITT giúp ghi nhận tổng hiệu ứng, còn conditional metrics dùng giải thích cơ chế.

### 15.9. Runbook I — Store API hoặc webhook pipeline outage

**Triệu chứng:** chỉ số verified purchases về 0 trong hai giờ, trong khi paywall CTA không giảm; server logs cho thấy App Store/Google credentials hoặc Pub/Sub lỗi.

```text
Contain reporting risk:
  mark verified purchase KPI UNKNOWN / DATA_DELAY,
  do not call it actual zero revenue.

Protect customer rights:
  keep durable pending verification queue,
  avoid granting unverified claims,
  preserve valid entitlements under documented policy.

Repair:
  refresh privileged service credentials safely,
  restore webhook/PubSub processing,
  replay notifications idempotently,
  call store authoritative APIs to reconcile current state/history.

Validate:
  no duplicate ledger occurrences,
  no cross-account mapping,
  sandbox excluded,
  due periods/refunds updated,
  publish restated data with cutoff/watermark.
```

Không xóa database rows hoặc cấp Premium vô điều kiện để “fix chart”. Một outage dữ liệu có thể làm khách đã trả tiền tạm không thấy entitlement; cần một thiết kế **customer-safe verification recovery** tuân store/auth rules và message hỗ trợ rõ.

### 15.10. Mẫu incident report chẩn đoán tăng trưởng

```text
Incident: INC-GROWTH-EXAMPLE-042
Scope: Android + iOS subscription paywall, production cohort
Symptom: analytics reports 900 purchases vs 730 verified starts.
Metric version: eligible_to_verified_start_7d/v2
Eligibility: frozen 15,000 unique eligible accounts.

Evidence:
  client event ingestion watermark
  Apple JWS / Google purchaseToken verification summaries
  signed notification / RTDN duplicate counters
  sandbox excluded count
  first paid vs free trial split
  subscription ownership mismatch count
  renewal due + unresolved retry cohort
  finance settlement reconciliation status

Interim decision:
  merchant KPIs use verified canonical ledger;
  UX conversion stats marked partial coverage;
  no change to entitlements without verified store proof.

Resolution:
  verify causes, replay idempotently,
  publish corrected versioned metric and postmortem.
```

Đây là **incident giả định**, không phải báo cáo từ hệ thống thật. Không chèn raw customer receipts, JWS, purchase token, email hoặc tài khoản thật vào issue công khai.

## 16. Checklist 80 điểm đo phễu paywall từ eligible đến verified renewal

Checklist cho **một bản app, product catalog, store environment, attribution window, cohort và report cutoff xác định**. Mỗi mục có `PASS / FAIL / UNKNOWN / N/A có lý do` cùng owner và evidence. Chúng không phải 80 tests tự động bắt buộc: một số thuộc App Store Connect/Play Console, backend security, accounting hoặc privacy. **Một giao dịch giả có thể cấp quyền, một token gắn nhầm tài khoản hoặc một pipeline đếm tiền hai lần** là hard blocker dù các mục khác PASS.

### 16.1. Mẫu số đủ điều kiện, sản phẩm và cohort

1. [ ] Cohort eligible được xác định trước outcome, có ID và thời gian UTC.
2. [ ] Mẫu số đếm distinct authenticated app accounts khi phù hợp với câu hỏi.
3. [ ] Existing Premium/enterprise entitlement có exclusion reason riêng.
4. [ ] Unsupported storefront/OS/billing cases được xác minh trước khi loại.
5. [ ] User gặp lỗi network/product details được ghi UNKNOWN, không tự ineligible.
6. [ ] Product-eligible và introductory-offer-eligible được tách rõ.
7. [ ] App product IDs/base plans/offer tokens đúng market/feature version.
8. [ ] Cohort denominator snapshot không bị recalculated theo purchases tương lai.
9. [ ] Anonymous→account identity linking có evidence và privacy controls.
10. [ ] Attribution window, report cutoff, environment và metric version được ghi.

### 16.2. Paywall, gói được hiển thị và UI intent

11. [ ] Paywall opportunity và plan impression có event IDs/grain rõ.
12. [ ] Plan impression chỉ xảy ra khi offer/price thực sự rendered/visible.
13. [ ] Compose recomposition không tạo nhiều paid-intent impressions giả.
14. [ ] SwiftUI body/scene restart không nhân event lên vô hạn.
15. [ ] Price/billing period/trial terms được lấy từ store-provided details.
16. [ ] Chỉ hiển thị intro/free trial cho user/offer eligible.
17. [ ] CTA click và checkout-requested được tách khỏi store result.
18. [ ] Store sheet cancellation/pending/failed có trạng thái riêng, không paid.
19. [ ] Nhiều paywall visits của cùng user không thành nhiều unique buyers.
20. [ ] Paywall copy có price/renewal terms, accessibility và restore/manage UX đúng.

### 16.3. iOS StoreKit/App Store Server

21. [ ] StoreKit 2 `.verified/.unverified/.pending/.cancelled` được xử lý riêng.
22. [ ] Client không cấp Premium chỉ từ callback mà thiếu backend policy.
23. [ ] JWS được backend xác minh signature/trust, bundleId và environment.
24. [ ] Apple transactionId/originalTransactionId được dùng đúng occurrence/chain.
25. [ ] Apple notificationUUID duplicate không gây transaction insert lặp.
26. [ ] Notifications V2 được xử lý idempotently, kiểm signed payload.
27. [ ] Store history/status được dùng để reconcile khi notifications out-of-order.
28. [ ] Billing Grace Period và retry không tự tạo paid renewal.
29. [ ] Apple Sandbox/TestFlight transactions bị loại khỏi Prod revenue.
30. [ ] Refund/revoke/Family Sharing được phản ánh đúng quyền và người trả phí.

### 16.4. Google Play Billing/Developer API

31. [ ] Play Billing `PENDING` không được cấp entitlement hoặc first paid.
32. [ ] Client `PURCHASED` là candidate, backend xác minh token qua Google.
33. [ ] Backend kiểm packageName/product/state/environment/account matching.
34. [ ] `purchaseToken` là purchase identity, không dùng `orderId` làm universal key.
35. [ ] RTDN duplicate/replay không tạo unique charges.
36. [ ] Google `subscriptionsv2.get` được gọi để xác minh current state.
37. [ ] `linkedPurchaseToken`/plan replacement không làm tăng new buyer giả.
38. [ ] Grace/account hold/cancel/expired/paused states được xử lý chính xác.
39. [ ] Initial purchase acknowledgement và recurring renewal được tách.
40. [ ] Test/Production notifications, plan lineItems và account binding được kiểm.

### 16.5. Canonical ledger, tiền và hoàn tiền

41. [ ] Ledger có store, app/environment, occurrence ID và proof digest.
42. [ ] Có unique constraints chống cùng economic occurrence insert hai lần.
43. [ ] Subscription chain riêng với transaction occurrence và account owner.
44. [ ] Trial start và paid charge là facts khác, không nhân zero-price trial.
45. [ ] Renewal paid chỉ ghi khi verified distinct billing period/charge.
46. [ ] Late/out-of-order notifications được reconcile với latest store state.
47. [ ] Refund/revoke ghi adjustment, không xóa lịch sử giao dịch gốc.
48. [ ] Net/gross/proceeds/commission/taxes/FX được định nghĩa bởi finance.
49. [ ] Không cộng amounts khác currency thiếu approved FX policy.
50. [ ] Ledger và store reports có reconciliation/freshness counters.

### 16.6. Renewal, trial→paid, churn và censoring

51. [ ] Mẫu số renewal là distinct store-verified due opportunities.
52. [ ] Annual/trial chưa đến hạn không bị cộng monthly due denominator.
53. [ ] Có due date/period key chính xác từ store, không tự date+30 ngày.
54. [ ] Unresolved billing retry/grace được tách khỏi final non-renewal.
55. [ ] As-of và completed-case renewal rates không dùng chung nhãn.
56. [ ] Matured fixed-window cohort đủ observation time/cutoff.
57. [ ] Trial→first paid chỉ dựa actual paid charges, không trial starts.
58. [ ] Canceled auto-renew chưa expired không bị gắn churn ngay.
59. [ ] Plan upgrade/downgrade/pause/extension điều chỉnh lịch kỳ đúng.
60. [ ] Reports có source watermark và restatement policy cho late verification.

### 16.7. Attribution, experiments, privacy và UX

61. [ ] Random assignment trước exposure, stable eligible identity.
62. [ ] ITT first paid dùng eligible assigned denominator, không only exposed.
63. [ ] SRM/eligibility/telemetry missingness được kiểm theo A/B arm.
64. [ ] No statistical significance claim khi chưa có inference và sample plan.
65. [ ] Trial/regular paid/refunds/renewals được dùng cùng short-term growth KPIs.
66. [ ] Không dùng device fingerprint để ghép Apple/Google cross-platform.
67. [ ] Raw JWS, purchase token, email/PII không có trong analytics events.
68. [ ] Analytics consent/ATT không điều kiện hóa cấp quyền sau mua.
69. [ ] Store-subscription terms không bị che, dark patterns được tránh.
70. [ ] Entitlement/family sharing/multiple devices không bị cộng thành paying users.

### 16.8. Vận hành, CI, security và kết luận release

71. [ ] Store API credentials/restricted proofs không có trong client/PR jobs.
72. [ ] CI chạy unit/integration tests cho verified proof và idempotency.
73. [ ] Sandbox refund/pending/retry/trial/recovery được test trên hai nền tảng.
74. [ ] Apple notifications/Google RTDN có replay, duplicate và ordering tests.
75. [ ] Data pipeline outage hiển thị UNKNOWN/DATA_DELAY, không zero giả.
76. [ ] Wrong-account purchase token/restore attempt bị backend từ chối.
77. [ ] Có runbook đối chiếu ERP/finance reports và refund backfills.
78. [ ] Dashboard hiển thị numerator, denominator, unit, cutoff và sample count.
79. [ ] Có reviewer cho metric contract version và post-release monitoring.
80. [ ] Báo cáo closure chỉ kết luận từ eligible cohort và **verified store ledger** với caveats đúng.

### 16.9. Những điểm không được bỏ qua khi chart “đẹp”

Một dashboard có tỷ lệ 8% paid trên eligible nhưng **đếm trial thành paid**, **bao gồm Sandbox** hoặc **trùng Apple transaction IDs** thì chưa đáng tin. Tương tự, một renewal dashboard 90% nhưng loại billing retry khỏi mẫu số mà không ghi rõ completed-case sẽ dễ khiến product team hiểu sai. Các KPI trọng yếu đều cần **data contract + reconciliation evidence**, không chỉ một câu SQL chạy thành công.

## 17. Nguồn kỹ thuật chính thức và giới hạn cập nhật

Các nguồn dưới đây được đối chiếu khi soạn bài ngày **15/12/2026**. Tài liệu Apple/Google và SDKs thay đổi theo thời gian, đặc biệt subscription lifecycle, offer eligibility, linked tokens và trường API. Khi triển khai cần đọc phiên bản đang có hiệu lực, thông báo App Store Connect/Google Play Console và product/offer configurations thật. Những mã Kotlin/Swift/SQL ở đây là ví dụ giáo dục, không phải dự án đã build hoặc API credentials thật.

| Vấn đề | Nguồn tham khảo |
|---|---|
| StoreKit 2 transactions, verification | [Apple — Transaction](https://developer.apple.com/documentation/storekit/transaction) |
| StoreKit currentEntitlements | [Apple — Transaction.currentEntitlements](https://developer.apple.com/documentation/storekit/transaction/currententitlements) |
| StoreKit intro offer eligibility | [Apple — isEligibleForIntroOffer](https://developer.apple.com/documentation/storekit/product/subscriptioninfo/iseligibleforintrooffer) |
| StoreKit introductory offers | [Apple — Implementing introductory offers](https://developer.apple.com/documentation/storekit/implementing-introductory-offers-in-your-app) |
| Apple App Store Server API | [Apple — App Store Server API](https://developer.apple.com/documentation/appstoreserverapi) |
| Apple signed transaction history | [Apple — Get Transaction History](https://developer.apple.com/documentation/appstoreserverapi/get-transaction-history) |
| Apple subscription status | [Apple — Get All Subscription Statuses](https://developer.apple.com/documentation/appstoreserverapi/get-all-subscription-statuses) |
| Apple notifications V2 ingest | [Apple — Receiving notifications](https://developer.apple.com/documentation/appstoreservernotifications/receiving-app-store-server-notifications) |
| Apple notification duplicate ID | [Apple — notificationUUID](https://developer.apple.com/documentation/appstoreservernotifications/notificationuuid) |
| Apple notifications type/subtypes | [Apple — notificationType](https://developer.apple.com/documentation/appstoreservernotifications/notificationtype) |
| Apple retry/outage recovery | [Apple — Responding to notifications](https://developer.apple.com/documentation/appstoreservernotifications/responding-to-app-store-server-notifications) |
| Apple grace/retry | [Apple — Billing Grace Period](https://developer.apple.com/help/app-store-connect/manage-subscriptions/enable-billing-grace-period-for-auto-renewable-subscriptions/) |
| Apple StoreKit Testing | [Apple — StoreKit Testing in Xcode](https://developer.apple.com/documentation/xcode/setting-up-storekit-testing-in-xcode) |
| Google Play Billing purchase flow | [Android Developers — Integrate Play Billing](https://developer.android.com/google/play/billing/integrate) |
| Google verification and token security | [Android Developers — Fight fraud and abuse](https://developer.android.com/google/play/billing/security) |
| Google subscriptions | [Android Developers — About subscriptions](https://developer.android.com/google/play/billing/subscriptions) |
| Google subscription lifecycle | [Android Developers — Subscription lifecycle](https://developer.android.com/google/play/billing/lifecycle/subscriptions) |
| Google Play RTDN | [Android Developers — RTDN reference](https://developer.android.com/google/play/billing/rtdn-reference) |
| Google subscriptionsv2 resource | [Google Play Developer API — purchases.subscriptionsv2](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.subscriptionsv2) |
| Apple IAP analytics events | [Firebase — Measure iOS IAP](https://firebase.google.com/docs/analytics/ios/measure-in-app-purchases) |
| Google IAP analytics events | [Firebase — Measure Android IAP](https://firebase.google.com/docs/analytics/android/measure-in-app-purchases) |
| Ecommerce event semantics | [Firebase — Measure ecommerce](https://firebase.google.com/docs/analytics/measure-ecommerce) |
| Apple App Privacy | [Apple — App privacy details](https://developer.apple.com/app-store/app-privacy-details/) |
| Apple data-use/ATT | [Apple — User Privacy and Data Use](https://developer.apple.com/support/user-privacy-and-data-use/) |
| Google Play Data safety | [Google — Data safety](https://support.google.com/googleplay/android-developer/answer/10787469) |

### 17.1. Kiểm lại trước khi dùng trong ứng dụng thật

1. Xác định **App Store/Google Play app ID, subscription group/product ID/base plans/offers** thật.
2. Ghi **StoreKit, Play Billing Library, Android SDK, iOS/Xcode** versions và các API phù hợp.
3. Xác minh **offer eligibility theo store** và cách hiện localized price/trial terms.
4. Kiểm server verification, notification retry/duplication và current subscription state APIs.
5. Kiểm chính sách **pending, grace, retry, account hold, paused, plan changes và refunds** cho từng platform/market.
6. Kiểm store reporting/finance settlement currency, tax/fee/proration và data cutoff.
7. Kiểm cách xử lý account ownership, restore/Family Sharing và server entitlement.
8. Kiểm App Privacy/Data Safety, SDK auto-collection và các yêu cầu về consent.
9. Chạy test với Sandbox/TestFlight/Play license testers, **không trộn vào production ledger**.
10. Lưu metric contract có owner/version, code review và QA evidence trước khi dùng quyết định kinh doanh.

### 17.2. Khi chọn giải pháp đa nền tảng

Với Flutter, React Native hay Kotlin Multiplatform:

- UI paywall có thể dùng chung business model nhưng native store bridges vẫn khác.
- Google Play purchaseToken/RTDN và Apple JWS/Notifications V2 **không hoán đổi**.
- Mọi SDK wrapper cần cung cấp trạng thái pending/cancel/verified với semantics có kiểm.
- Không để code Dart/JavaScript/client-only quyết định verified backend entitlement.
- Việc auto-collect `in_app_purchase` của từng analytics SDK có thể khác và trùng custom logging.
- Mô hình canonical metrics **eligible account + verified store ledger + due period** có thể dùng chung trên backend.
- Giữ platform-specific consent/tracking/offer eligibility/storefront pricing phù hợp.

Chỉ vì một thư viện đa nền tảng có method `purchasePremium()` không có nghĩa nó đã xử lý transaction revocation, family sharing, linked tokens hoặc renewal due data chính xác. Phải test theo cửa hàng.

### 17.3. Những việc chưa được làm trong bước viết bài

Tài liệu này là **nội dung học tập** và chưa:

- Ký, cài, chạy StoreKit 2/Play Billing trên app thật.
- Kết nối private keys, App Store Server API, Google Play Developer API hay Pub/Sub.
- Tạo thử genuine purchase hoặc refund ở sandbox/production.
- Chạy JUnit/XCTest, SQL warehouse, reconciliation/financial reports thật.
- Kiểm Content QA học thuật của **STEP 6** hay phát hành bất kỳ bản ứng dụng nào.

Các examples đều cần quyền truy cập hệ thống thích hợp, dữ liệu synthetic, review bảo mật, điều kiện store hiện hành và kiểm toán của người phụ trách trước khi triển khai.

## 18. Kết luận

**Đo phễu paywall từ hiển thị gói đến mua và gia hạn bằng giao dịch đã xác minh cùng mẫu số người đủ điều kiện** yêu cầu **hai đường dữ liệu bổ sung nhau**. Đường thứ nhất đo UX: ai đủ điều kiện, ai thấy gói/giá, ai chọn plan/chạm CTA và có thật mở store flow không. Đường thứ hai đo doanh nghiệp: App Store/Google Play đã xác minh subscription start, first paid charge, paid renewal theo kỳ, refund và trạng thái entitlement nào. **Không được lấy click/callback/notification delivery thay giao dịch kinh tế có bằng chứng**.

Mẫu số cũng cần đúng với câu hỏi: **eligible unique users** cho conversion từ cơ hội mua, **exposed eligible users** cho trải nghiệm paywall, **matured trial starts** cho trial→paid, và **verified subscription due opportunities** cho gia hạn. Người đã có Premium, người không bán gói, người chưa đến due date và người đang retry chưa kết luận phải có trạng thái/lý do minh bạch; không âm thầm xóa họ khỏi dữ liệu để làm tỷ lệ đẹp hơn.

Trên iOS, dùng **StoreKit 2 verified transactions, App Store Server API và Notifications V2** với chữ ký và dedupe theo transaction/chain đúng loại. Trên Android, dùng **Play Billing purchase states, purchaseToken, `subscriptionsv2.get` và RTDN**, phân biệt pending/active/grace/hold, token replacement và kỳ gia hạn. Hợp nhất trong **canonical server ledger** có proof, idempotency, quyền tài khoản, refund adjustments và reconciliation; UI analytics chỉ đo những gì user nhìn thấy/làm, chịu hạn chế offline/privacy.

**Điểm cần nhớ:** **Một phễu paywall đáng tin không hỏi “bao nhiêu người bấm mua?” rồi gọi đó là tăng trưởng; nó hỏi “bao nhiêu người thực sự đủ điều kiện, đã nhìn thấy offer nào, có bao nhiêu subscription starts và paid renewal periods được cửa hàng xác minh, và bao nhiêu tiền còn lại sau refunds theo cùng quy tắc thời gian?”** Khi phân biệt đúng người, sự kiện, giao dịch và kỳ đến hạn, đội sản phẩm mới có cơ sở để tối ưu tăng trưởng mà không làm sai quyền lợi người dùng hay báo cáo doanh thu.










