# Kiểm thử mua, gia hạn lỗi và khôi phục bằng môi trường thử nghiệm Google Play cùng StoreKit hoặc sandbox iOS

> **Chương:** Mua hàng và thuê bao  
> **Học phần:** Phát triển ứng dụng di động trên Android và iOS — thiết kế, kiểm thử và phát hành ứng dụng dùng SDK gốc, quản lý vòng đời, mạng, lưu trữ và trạng thái nền.  
> **Phạm vi:** Google Play Billing test, StoreKit Testing trong Xcode, App Store sandbox và TestFlight để kiểm chứng **mua lần đầu, giao dịch chưa hoàn tất, thanh toán/gia hạn thất bại, phục hồi sau gia hạn lỗi, hoàn tiền/thu hồi và khôi phục quyền lợi**. Mọi tài khoản và gói trong ví dụ là dữ liệu giả; không tạo giao dịch bằng tiền thật.

Ứng dụng hiện trường **FieldNotes** bán gói **Pro Monthly** để bật xuất PDF và đồng bộ nhiều thiết bị. Người dùng chạm **Mua** rồi đóng ứng dụng ngay khi cửa hàng xác nhận thanh toán. Khi quay lại, app báo “Chưa mua” dù store đã ghi giao dịch. Một khách khác có thuê bao gia hạn thất bại, đang trong thời gian **grace period**, nhưng app lập tức khóa Pro; hoặc subscription đã hết hiệu lực mà cache vẫn cho mở Pro mãi. Sau cài lại app, nút **Khôi phục giao dịch** báo thành công dù backend chưa xác minh được bất kỳ quyền lợi nào.

Những lỗi này đến từ việc trộn lẫn **giao dịch cửa hàng**, **trạng thái subscription**, **quyền lợi ứng dụng (entitlement)** và **UI**. Callback SDK trả success không tự chứng minh backend đã xác minh purchase; thanh toán gia hạn thất bại không luôn có nghĩa hết quyền ngay; còn khôi phục không phải tạo đơn hàng mới.

**Nguyên tắc:** kiểm thử từng sự kiện ở đúng môi trường, nhận biết trạng thái store được xác minh, thiết kế entitlement theo thời hạn/quyền và báo đúng phạm vi evidence. Không dùng biến `isPremium=true` cục bộ làm nguồn sự thật tài chính.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **non-consumable, consumable, auto-renewable subscription**, giao dịch, kỳ hạn và entitlement.
2. Chọn đúng **Google Play license testers/test tracks/Play Billing Lab** hoặc **Xcode StoreKit Testing, App Store sandbox, TestFlight**.
3. Kiểm thử mua: tải catalog → checkout → purchase updates → backend verification → entitlement → acknowledge/finish/consume theo nền tảng.
4. Xử lý **user cancel, pending, duplicate, already owned, declined, lỗi mạng, process death** mà không grant quyền trước xác minh.
5. Mô phỏng **renewal success/failure, grace period, account hold/billing retry, expiration, recovery, cancel, refund/revoke** theo khả năng của store tools.
6. Kiểm chứng **Google Play purchase token/Developer API/RTDN/acknowledgement** và **StoreKit verified transaction/currentEntitlements/updates/App Store Server API/Notifications V2**.
7. Thực hiện khôi phục sau reinstall, đổi máy, đổi tài khoản ứng dụng và đồng bộ trễ **mà không double grant**.
8. Thiết kế fake store, controlled clock, durable ledger, backend notifications và ma trận test có bằng chứng.
9. Phát hiện lỗi **race, out-of-order event, stale UI, misbinding giữa account A và B**, không cấp nhầm quyền.
10. Nêu ranh giới: **local StoreKit config ≠ Apple sandbox; license test ≠ giao dịch production**.

## 1. Tư duy hệ thống: giao dịch, thuê bao và quyền lợi là ba đối tượng khác nhau

### 1.1. Một lần mua có nhiều mốc

~~~text
User taps "Mua Pro"
   -> App queries store catalog & eligibility
   -> Store checkout UI / payment choice
   -> Purchase / transaction event (or pending/cancel)
   -> App/backend validates ownership and store authenticity
   -> Verified ledger record persisted
   -> Entitlement granted/updated for correct app account
   -> Store acknowledgement / finish / consume as appropriate
   -> UI observes entitlement and unlocks allowed features
~~~

Trình tự thực tế phụ thuộc store/SDK và backend. Thiết kế cần **idempotent, khôi phục sau process death** và không nhầm một callback “checkout đã đóng” với “server đã cấp Pro”.

### 1.2. Thuật ngữ

| Thuật ngữ | Ý nghĩa | Chứng cứ |
| --- | --- | --- |
| **Product ID** | Mục catalog cấu hình ở store. | Product details/offer/base plan từ SDK. |
| **Purchase / transaction** | Một giao dịch được store ghi nhận. | Play purchase token, StoreKit transaction/JWS. |
| **Subscription** | Quan hệ thuê bao và nhiều kỳ có thể gia hạn/thay đổi. | Store status, verified renewal info, expiry. |
| **Auto-renew** | Store dự kiến thu tiền kỳ tới nếu đủ điều kiện. | Renewal info; **không** tự đồng nghĩa có quyền hiện tại. |
| **Entitlement** | Quyền tính năng Pro/ExportPDF do backend quyết định. | Verified store events + backend projection. |
| **Acknowledge** | Xác nhận xử lý mua hàng với Google Play. | Play Billing/Developer API acknowledgement. |
| **Consume** | Xử lý one-time consumable để có thể mua thêm theo contract Play. | Consumption result + durable credit ledger. |
| **Finish** | Hoàn tất transaction trong StoreKit sau xử lý hợp lệ. | StoreKit transaction finish, theo lifecycle. |
| **Restore / sync** | Lấy lại giao dịch/quyền còn hợp lệ, không tạo mua mới. | Store ownership/query và backend reconciliation. |
| **Refund / revoke** | Hoàn tiền/thu hồi hoặc chấm dứt quyền theo cửa hàng. | Store API/revocation notifications và entitlement state. |

### 1.3. Loại sản phẩm quyết định test

| Loại | Google Play | Apple | Test riêng |
| --- | --- | --- | --- |
| Mua một lần không tiêu hao | In-app product xử lý theo non-consumable policy | Non-consumable | Mua, owned, reinstall/restore, refund/revoke. |
| Tiêu hao | One-time product được consume | Consumable | Credit đúng một lần, repeat purchase, replay transaction. |
| Thuê bao tự gia hạn | Subscription/base plan/offer | Auto-renewable subscription/group | Renewal, retry, grace, expiration, upgrade/downgrade. |
| Thuê bao không tự gia hạn | Tùy model/business contract | Non-renewing subscription | Hạn do product/server quản lý, không giả auto-renew. |

**“Đã thanh toán một lần” không đồng nghĩa Pro vĩnh viễn** đối với subscription. Một thuê bao có thể có nhiều giao dịch theo kỳ; giá/offer cũng có thể thay đổi.

### 1.4. Store state và app entitlement không đồng nhất

~~~text
Play purchase PENDING          -> NO_ACCESS
Play purchase PURCHASED
  but verification unavailable -> WAITING_FOR_VERIFICATION
Subscription auto-renew OFF
  paid period not expired      -> ACTIVE_UNTIL(expiry)
Subscription in verified grace -> ACTIVE_GRACE(policy)
Subscription on hold/expired   -> NO_ACCESS if no valid grant
Store refund/revocation        -> REVOKED after verified reconciliation
~~~

**Không grant chỉ vì UI purchase flow đã mở**, không revoke chỉ vì user tắt auto-renew, và không giữ quyền vô hạn sau ngày hết hạn nếu store không còn entitlement.

### 1.5. Các bất biến để kiểm thử

**E01 —** Chỉ verified transaction/store state phù hợp mới tạo entitlement.  
**E02 —** Re-delivery và notifications trùng không được double grant.  
**E03 —** Pending, cancel, declined và unverified transaction không được grant.  
**E04 —** Tắt gia hạn không mặc định hết quyền ngay.  
**E05 —** Refund, revoke, expired hoặc hold được chiếu thành quyền phù hợp; không mở Pro mãi.  
**E06 —** Restore đồng bộ quyền, **không tự mua mới**.  
**E07 —** Account A không được vô tình cấp/đẩy giao dịch sang account B.  
**E08 —** State backend và UI được reconcile khi app mở lại hoặc nhận store event.  
**E09 —** Acknowledge/finish/consume có đường retry bền để không mất giao dịch.  
**E10 —** Không log purchase token, signed JWS, account identifiers hay billing secret không cần thiết.

### 1.6. Kiến trúc hai chiều

~~~mermaid
flowchart LR
    UI["Android/iOS Paywall"] --> SDK["Play Billing / StoreKit"]
    SDK --> STORE["Store transactions"]
    UI --> BE["Backend verify / sync"]
    STORE --> NOTIFY["RTDN / App Store Server Notifications V2"]
    NOTIFY --> BE
    BE --> VERIFY["Play Developer API / App Store Server API"]
    VERIFY --> BE
    BE --> DB["Verified ledger + entitlement"]
    DB --> UI
~~~

Store server notification là **tín hiệu cần đối chiếu**, không là nơi duy nhất quyết định quyền. Thiết kế có **poll/reconcile khi app mở**, notifications có thể trùng/lỗi thứ tự và fallback khi backend mất kết nối.

## 2. Catalog, gói sản phẩm và chủ sở hữu quyền

### 2.1. Fixture dùng xuyên bài

| Thành phần | Giá trị giả | Mục đích |
| --- | --- | --- |
| Android package | `com.example.fieldnotes` | Chỉ là placeholder; app thật dùng package đã đăng ký. |
| iOS bundle ID | `com.example.fieldnotes` | Placeholder; phải đúng App Store Connect. |
| Gói tháng | `fieldnotes_pro_monthly` | Subscription Pro giả lập. |
| Gói năm | `fieldnotes_pro_yearly` | Subscription khác để thử đổi gói. |
| PDF Lifetime | `fieldnotes_pdf_lifetime` | Non-consumable. |
| Export Credit | `fieldnotes_export_credit` | Consumable; một purchase thêm một credit. |
| App account **A** | `user-A`, workspace W-1 | Có thể được gắn entitlement. |
| App account **B** | `user-B`, workspace W-2 | Không mặc nhiên được hưởng purchase của A. |
| Play store account | `play-test-A` | License tester giả (không phải email thật). |
| Apple sandbox account | `apple-sandbox-A` | Test account giả. |
| App entitlement | `PRO` / `PDF_LIFETIME` | Quyền do backend tính. |

Không có gói nào trong bảng đã được tạo thật. Khi triển khai, **Google Play có product/base plan/offer IDs, Apple có product/subscription group/offer contracts riêng**; không ép hai hệ có cùng SKU hoặc một mức giá.

### 2.2. Store account khác app account

~~~text
Store owner (Google/Apple test account)
  -> purchase token / verified transaction
  -> app backend binds to user-A under policy
  -> user-A receives PRO
~~~

Một người có thể mua qua store account X rồi chuyển đăng nhập app từ A sang B trên cùng thiết bị. Store không tự biết người dùng nội bộ nào được hưởng subscription, trừ các liên kết mà app/store protocol cung cấp. **Backend cần binding policy và chống token replay/cross-account claim**. `appAccountToken` trên Apple hoặc `obfuscatedAccountId` trên Play chỉ hỗ trợ đối chiếu, **không thay xác thực actor**.

### 2.3. Identity nào dùng cho việc nào?

| Identity | Nguồn | Vai trò |
| --- | --- | --- |
| Product ID | Catalog | Chọn loại entitlement. |
| Purchase token | Google Play | Verify, đối chiếu ownership, subscription state. |
| Order ID | Google Play, khi có | Đối soát; không là khóa duy nhất mọi lần renewal. |
| Transaction ID | StoreKit | Identity giao dịch, dùng cho dedup ledger. |
| Original transaction ID | StoreKit | Liên hệ subscription lineage khi áp dụng. |
| `appAccountToken` | StoreKit 2 nếu app cung cấp | Correlation UUID với account app. |
| Obfuscated account/profile ID | Play Billing nếu app cung cấp | Correlation đã che danh tính; không là bearer secret. |
| Entitlement ID | Backend | Quyền đã xác minh và projected expiry. |
| Store server event ID | Notification provider | Dedup event và xử lý replay. |

Một purchase token/transaction JWS có thể mang thông tin nhạy cảm phục vụ verification; **không gửi vào analytics/bug report hoặc push**. Bảo vệ server credentials và signing keys ngoài client.

### 2.4. Giá và trial lấy từ store

Không hardcode một câu **“Gói tháng luôn 99.000 VND, dùng thử 7 ngày”** làm sự thật trên mọi thiết bị. Giá, currency, billing period, trial, introductory/win-back offer, eligibility phụ thuộc account/storefront/catalog. Test paywall phải đọc dữ liệu product details hợp lệ và hiển thị **điều kiện, chu kỳ, giá, auto-renew/cancel terms** theo yêu cầu chính sách store đang áp dụng.

### 2.5. Không giả tốc độ gia hạn sandbox

Store sandbox/Xcode test có thể rút ngắn chu kỳ, đổi tốc độ thời gian, giới hạn số lần renewal. Tốc độ có thể khác giữa **local StoreKit config, Apple Sandbox, Play license testing và Play Billing Lab**, cũng thay đổi theo phiên bản công cụ. Test tốt hơn:

~~~text
Given verified subscription expiry T1
When verified renewal with expiry T2 arrives, T2 > T1
Then backend projects entitlement through T2
~~~

Không viết assertion “tháng luôn bằng đúng 5 phút” hoặc dùng `Thread.sleep` chờ một khoảng cố định chưa được môi trường xác nhận.

### 2.6. Những state miền cần bao phủ

~~~text
Purchase:
  IDLE -> CHECKOUT -> PENDING | CANCELLED | PURCHASED | FAILED

Verification:
  UNVERIFIED -> VERIFYING -> VERIFIED | INVALID | RETRYABLE

Subscription:
  ACTIVE -> RENEWED | AUTO_RENEW_DISABLED | BILLING_RETRY
         -> GRACE | HOLD | EXPIRED | REVOKED
         -> RECOVERED if verified access returns

Entitlement:
  NO_ACCESS | WAITING_FOR_VERIFICATION
  | ACTIVE_UNTIL(expiry) | ACTIVE_GRACE(until)
  | SUSPENDED | REVOKED
~~~

Các nhãn trên là **domain state cho học tập**, không phải enum chung của Google/Apple. Adapter phải map theo từng store và API version đang dùng.

## 3. Chọn đúng môi trường thử nghiệm

### 3.1. Bảng so sánh

| Nền tảng | Môi trường | Chứng minh được | Chưa chứng minh |
| --- | --- | --- | --- |
| Android | Fake BillingClient/repository | Reducer, retry, ordering, idempotency. | UI Play checkout và Developer API thật. |
| Android | Google Play license testers và bản app đủ điều kiện test | Mua thử, tùy chọn test purchase/subscription theo công cụ. | Giao dịch production hoặc mọi thị trường. |
| Android | Play Billing Lab, nếu account/OS hỗ trợ | Một số giả lập billing/subscription và eligibility. | Mọi failure mode/version. |
| Android | Staging backend + Play Developer API/RTDN | Verify, server notification reconcile trong test. | Client behavior mọi OEM. |
| iOS | Xcode **StoreKit Testing** `.storekit` file | Local simulated transactions/renewals/refunds và timing controls. | App Store Connect/sandbox server integration. |
| iOS | App Store **sandbox**, Sandbox Apple Account | Store-managed test purchase và renewals, server flows. | Thu phí thật/real bank behavior. |
| iOS | TestFlight (IAP hoạt động trong sandbox) | Distribution-like build, sandbox flow trên thiết bị. | Production charge và mọi user segments. |
| iOS | Sandbox App Store Server API/Notifications V2 | Signed transaction/notification verification, retries. | Production endpoint/config. |

**Xcode local StoreKit Testing ≠ App Store sandbox.** Chạy `.storekit` simulation tốt không đồng nghĩa cấu hình product trên App Store Connect, server verification, App Store Server Notifications đã đúng. Cũng không dùng test purchase để ghi entitlement production.

### 3.2. Test pyramid

~~~text
                  Device + real sandbox checkout
             --------------------------------------
             Store server APIs / notification test
         ----------------------------------------------
         Domain integration with fake store + fake clock
     ------------------------------------------------------
       Pure reducer / parser / entitlement unit assertions
~~~

Unit tests nên chiếm nhiều nhất để kiểm soát thứ tự events; sandbox/thiết bị chứng minh **store/OS integration** ở phạm vi thực. **Một màn hình checkout PASS không thay server verification và refund tests**.

### 3.3. Tách hẳn environment

~~~text
APP_TEST_BUILD:
  test store account / StoreKit config or Play license tester
  staging backend + test database
  sandbox/test store API endpoints
  test product/offer settings

APP_PRODUCTION:
  production build/store products
  production backend/database/keys
  production verification endpoints
~~~

**Không cấp Pro trong production DB từ sandbox transaction chỉ vì SKU giống nhau.** Verify bundle/package, product, environment, transaction lineage, signed payload, account binding và current expiry. Service account credentials/Apple private keys phải ở server.

### 3.4. Mẫu nhật ký môi trường

~~~text
Platform, device, OS:
App package/bundle, build, signature:
Google Play Billing / StoreKit SDK version:
Store environment + test account:
Product ID / base plan / offer:
Storefront / region / locale:
Staging backend environment:
RTDN / App Store Server Notifications configuration:
Test clock and sandbox renewal settings:
Evidence source and redaction policy:
~~~

Không ghi “gia hạn lỗi đã test” nếu không nêu store environment, product/offer, state/expiry trước và sau, và event evidence.

## 4. Thiết lập Google Play Billing để kiểm thử

### 4.1. Checklist ban đầu

1. Có quyền truy cập **Play Console** của ứng dụng và cấu hình in-app products/subscriptions đúng sản phẩm.
2. App có **package name**, signing và kênh phân phối phù hợp môi trường thử.
3. Tài khoản Google dùng thanh toán thử được thêm vào **license testers**, hoặc cơ chế test hợp lệ theo Play; có testing track khi flow yêu cầu.
4. Thiết bị đăng nhập **đúng Google Play account** dùng cho test; nhiều account trên máy có thể gây nhầm.
5. Play Store/Google Play services và Billing Library có phiên bản tương thích.
6. Base plans/offers đã cấu hình và account đủ điều kiện thấy product details trong môi trường test.
7. App gọi **staging backend** với Google Play Developer API access được cấu hình ở server.
8. **Real-time Developer Notifications (RTDN)** và Pub/Sub subscriber đã sẵn sàng nếu test server events.
9. Các ca độc lập có **test account sạch hoặc trạng thái ownership được reset có kiểm chứng**.
10. Có tài liệu chính xác cho tính năng pending/decline/renewal simulation ở phiên bản Play test tools đang dùng.

Chỉ cần fake repository cho unit test reducer, nhưng muốn báo **“đã thử Play checkout”** phải chứng minh account và SKU đã thực sự liên kết với Play. Không gọi mock `PURCHASED` là Play test.

### 4.2. License tester và testing track khác nhau

**License tester** cung cấp cơ chế thử thanh toán/test cards theo chính sách Play. **Testing track** phân phối bản build tới tập người thử. Điều kiện cho phép thanh toán trong các tổ hợp test account, track và app được cài có thể khác theo chính sách hiện hành; cần kiểm tra **package/signature, installed build, Play Store account, SKU availability và tester enrollment**.

Không mặc định chỉ thêm một địa chỉ vào danh sách testers đã giúp mọi máy và mọi sản phẩm mua được. Lưu setup cùng kết quả test để tái hiện.

### 4.3. Play Billing Lab khi có hỗ trợ

**Play Billing Lab** có thể cung cấp các điều khiển bổ sung để thử hành vi thanh toán/subscription/offer/region tùy version, account và chức năng hiện có. Không hứa mọi thao tác trong bài đều có nút trong Lab. Một nhật ký test:

~~~text
Play Billing Lab available: YES / NO
Control used / tool version:
Test account, product/base plan/offer:
Before: verified subscription state + expiry:
Action in Lab:
After: SDK callback, Developer API, RTDN:
Backend entitlement after reconcile:
~~~

**“Đã bật giả lập” không đủ làm bằng chứng gia hạn lỗi**. Cần trạng thái store đã được xác minh trước/sau, cùng tác động lên quyền Pro.

### 4.4. Luồng BillingClient

~~~text
BillingClient connects to Google Play
  -> queryProductDetailsAsync / eligible offers
  -> user taps Buy
  -> launchBillingFlow
  -> PurchasesUpdatedListener receives result
  -> PURCHASED vs PENDING vs user cancel/error
  -> submit token to backend / verify with Developer API
  -> upsert verified ledger + account entitlement
  -> acknowledge or consume as appropriate
  -> UI observes backend projection
~~~

Android Activity có thể bị hủy ngay sau thanh toán, còn renewals có thể tới khi app đóng. **Lắng nghe callback là chưa đủ**: khi app khởi động/kết nối lại cần query owned purchases, và backend cần RTDN/poll reconciliation.

### 4.5. Kotlin phân loại Play purchase state

~~~kotlin
import com.android.billingclient.api.Purchase

sealed interface PlayObservation {
    data class VerifyPurchase(
        val purchaseToken: String,
        val products: List<String>
    ) : PlayObservation
    data object Pending : PlayObservation
    data object UnsupportedState : PlayObservation
}

fun observePlayPurchase(p: Purchase): PlayObservation =
    when (p.purchaseState) {
        Purchase.PurchaseState.PURCHASED ->
            PlayObservation.VerifyPurchase(
                purchaseToken = p.purchaseToken,
                products = p.products
            )
        Purchase.PurchaseState.PENDING -> PlayObservation.Pending
        else -> PlayObservation.UnsupportedState
    }
~~~

**Chỉ là adapter phân loại**, chưa xử lý BillingResult, xác minh, acknowledgment hay entitlement. PURCHASED **không tự bật premium**: token phải được backend kiểm chứng về package/product/ownership/current store state. Code tùy thuộc Billing Library version, cần build/test với API thật.

### 4.6. Purchase updates và error mapping

~~~kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.BillingResult
import com.android.billingclient.api.Purchase
import com.android.billingclient.api.PurchasesUpdatedListener

class UpdatesAdapter(
    private val onPurchase: (Purchase) -> Unit,
    private val onPending: (Purchase) -> Unit,
    private val onCancel: () -> Unit,
    private val onOtherCode: (Int) -> Unit
) : PurchasesUpdatedListener {
    override fun onPurchasesUpdated(
        result: BillingResult,
        purchases: MutableList<Purchase>?
    ) {
        when (result.responseCode) {
            BillingClient.BillingResponseCode.OK -> {
                purchases.orEmpty().forEach { p ->
                    when (p.purchaseState) {
                        Purchase.PurchaseState.PURCHASED ->
                            onPurchase(p)
                        Purchase.PurchaseState.PENDING ->
                            onPending(p)
                        else -> Unit
                    }
                }
            }
            BillingClient.BillingResponseCode.USER_CANCELED ->
                onCancel()
            else -> onOtherCode(result.responseCode)
        }
    }
}
~~~

`onOtherCode` phải phân loại tiếp: **ITEM_ALREADY_OWNED, SERVICE_UNAVAILABLE, NETWORK_ERROR, DEVELOPER_ERROR, unsupported features** không có cùng UX/retry policy. Không loop checkout tự động sau mọi lỗi. `PurchasesUpdatedListener` không thay query purchases khi app được mở lại; callback có thể trùng hoặc không tới Activity đã bị kill.

### 4.7. Product details, base plans và offer token

Google Play subscription có thể có nhiều **base plans/offers**, và `ProductDetails` chứa thông tin offer/price/eligibility cho tài khoản hiện tại. Test:

- Product ID được trả khớp SKU mong đợi.
- Offer/base plan đủ điều kiện với license tester đang dùng.
- UI hiển thị formatted price/period/offer terms từ store.
- `launchBillingFlow` dùng **offer token** phù hợp nơi cần.
- Nếu product details không khả dụng, không tự tạo checkout với SKU giả.
- Không coi cache product details cũ là hợp lệ vô hạn sau đổi catalog.

Một gói thử miễn phí có thể khác điều kiện với gói không có trial; phải ghi offer trong case ID, không chỉ product ID.

### 4.8. Môi trường server và dữ liệu nhạy cảm

Backend staging verify qua **Google Play Developer API**, không tin `isPremium=true` từ client. **Service account credential không được nhúng APK**. Không log raw purchase token vào crash reports/analytics; phân quyền database và lưu store identity theo nhu cầu đối soát. Không để test purchase tạo quyền trong production database.

## 5. Android: kiểm thử mua lần đầu, bị hủy, pending và lỗi thanh toán

### 5.1. Case mua Pro lần đầu

~~~text
App account: user-A
Play account: license tester play-test-A
Product: Pro Monthly, base plan/offer eligible
Before: entitlement PRO = NO_ACCESS

1. App queries product details -> available.
2. User reviews price/terms, opens Play checkout.
3. Tester approves a test purchase.
4. SDK reports PURCHASED with token K-1.
5. Client submits K-1 to staging backend.
6. Backend verifies Play state + package/product/owner.
7. Backend records verified purchase, projects PRO
   active until verified expiry.
8. App acknowledges as appropriate.
9. UI observes authorized entitlement and unlocks Pro.
~~~

**Cần evidence thực:** catalog/offer, Billing response, Developer API verification, entitlement ledger và acknowledgement. **Không hardcode giá hoặc thời hạn sandbox**, vì product/storefront và test speed có thể khác.

### 5.2. User cancellation không phải lỗi hệ thống

~~~text
Before: NO_ACCESS
User starts checkout, presses Cancel / Back.
Expected:
  result USER_CANCELED when Play reports it
  no new verified purchase from this attempt
  entitlement remains NO_ACCESS
  UI safely returns to paywall
  no network mutation "grant PRO" is made
~~~

Nếu user **đã có Pro từ giao dịch khác**, một checkout bị hủy không xóa entitlement cũ. Mỗi test cần xác định before-state.

### 5.3. Declined test card và lỗi Billing Service

Tùy test account/tool, giao diện mua thử có thể cung cấp phương án **approval/decline**. Kiểm thử:

- **Payment declined**: không grant từ giao dịch không được xác minh.
- **Play service unavailable**: không đánh đồng với user cancel hoặc 403.
- **Network interrupted**: app có thể không biết transaction có tồn tại; phải query/reconcile.
- **Billing feature not supported**: hiển thị thông báo phù hợp, không retry vô tận.
- **Invalid product/offer**: ghi lỗi catalog/config, không tạo entitlement giả.

Lưu **BillingResponseCode và purchaseState** đã redacted; “thanh toán thất bại” quá chung để chẩn đoán.

### 5.4. Pending transaction

~~~text
T0: Checkout started.
T1: Play purchase state = PENDING.
T2: UI shows pending payment, NOT Pro.
T3: App is terminated or user goes offline.
T4: Store transitions to PURCHASED or canceled/failed.
T5: queryPurchasesAsync/RTDN finds final verified state.
T6: Backend grants only after confirmed purchase.
~~~

Không acknowledge hoặc consume như PURCHASED khi `PENDING`. Không hứa callback cuối luôn tới app lúc đang mở; server notification/reconciliation là đường phục hồi.

### 5.5. Already owned và bấm Mua hai lần

Khi một non-consumable/subscription vẫn được sở hữu, Play có thể trả **ITEM_ALREADY_OWNED** theo điều kiện. Xử lý bằng **query owned purchases + backend entitlement sync**, không tự cộng thêm credit/giao dịch từ status code.

Nếu user bấm liên tục:

~~~text
tap Buy #1 -> checkout in progress
tap Buy #2 -> UI blocks duplicate concurrent checkout
callback #1 -> verify one purchase token K-1
callback duplicate -> upsert K-1, no second grant
~~~

Back stack/UI prevention là một lớp UX; **server idempotency** mới bảo đảm không double grant khi callback/billing event bị giao lại.

### 5.6. Kill app giữa purchase và verification

~~~text
T0: Play completes PURCHASED, token K-1.
T1: App receives K-1 but process dies before backend POST.
T2: User opens app.
Expected:
  queryPurchasesAsync finds eligible owned purchase;
  backend RTDN or periodic reconciliation may also find it;
  app re-submits K-1 idempotently;
  backend verifies, grants user-A if binding valid;
  acknowledgement workflow resumes;
  no forced repurchase.
~~~

Không tự gắn K-1 vào user-B nếu B đang đăng nhập sau T2. Nếu ownership liên kết chưa rõ, yêu cầu user action/support policy phù hợp.

### 5.7. Duplicate purchase token và credit

~~~text
Purchase K-1 -> verified -> grant PRO entitlement.
SDK callback K-1 again -> update nothing unnecessary.
Query purchases returns K-1 -> reconcile, not new sale.
RTDN references K-1 -> verify current store state.
~~~

Với consumable `Export Credit`, dùng một stable purchase/transaction identity để **cộng credit đúng một lần**. Replay của cùng identity không được `balance += 1`; nhưng purchase khác C-2 phải được cộng nếu hợp lệ.

### 5.8. Acknowledge và consume khác nhau

| Trạng thái/sản phẩm | Xử lý minh họa |
| --- | --- |
| Subscription hoặc non-consumable PURCHASED, chưa ack | Verify/fulfill bền rồi **acknowledge** theo Play contract, retry nếu cần. |
| Consumable PURCHASED | Verify, ghi credit idempotent rồi **consume** theo Play contract. |
| PENDING | Không fulfill hoặc ack như purchased. |
| Refund/revocation | Reconcile entitlement/credit policy, không chỉ nhìn ack state. |

Google Play có **thời hạn xác nhận mua hàng**; nếu không acknowledge đúng có thể dẫn tới refund. **Test purchase có thể có deadline khác và ngắn hơn production**, nên kiểm tra tài liệu Play tương ứng, không viết deadline cố định trong bài kiểm thử.

**Không consume nhầm một non-consumable** vì sẽ làm hỏng mô hình ownership/restore. Với subscription, quản lý acknowledgement/renewal theo contract SDK/Developer API áp dụng, không gọi purchase UI cho từng renewal.

### 5.9. Backend tạm không thể verify

~~~text
Play: PURCHASED K-1
Backend staging: 503 / offline
App: WAITING_FOR_VERIFICATION, not PRO granted
Recovery:
  persist minimal pending verification reference safely;
  retry with bounded policy and same identity;
  query store/backend entitlements on resume;
  do not force another checkout.
~~~

Nếu backend đã ghi quyền nhưng app mất HTTP ACK, retry phải **trả kết quả ledger hiện tại**, không tạo purchase thứ hai. Không xóa token ngay khi lỗi mạng hoặc đẩy quyền sang account khác.

### 5.10. Test sản phẩm tiêu hao

~~~text
Purchase C-1 Export Credit, verified:
  backend adds exactly 1 credit, writes receipt for C-1.
Consume C-1 using Play protocol.
Purchase C-2:
  backend adds another credit.
Replay C-1:
  additional credit = 0.
Refund/revoke C-1:
  apply defined credit/debt policy.
~~~

Nếu credit đã được tiêu, refund không thể đơn giản làm `balance--` mà không có business rules. Giữ ledger rõ **purchase, grant, consumption, refund/adjustment**.

## 6. Android: gia hạn, gia hạn lỗi và phục hồi subscription

### 6.1. Phải biết chính xác base plan/offer và trạng thái

Từ một kỳ subscription đang hoạt động, các sự kiện có thể gồm:

~~~text
ACTIVE -> renewal charge succeeds -> ACTIVE with later expiry
ACTIVE -> user disables auto-renew -> ACTIVE until paid expiry
ACTIVE -> renewal charge fails -> retry/grace/hold by store policy
RETRY/GRACE -> payment recovers -> ACTIVE, new verified expiry
HOLD/EXPIRED -> payment recovers/restart -> may regain access
ACTIVE -> refund/revoke -> entitlement recomputed/revoked
~~~

Đây là luồng khái niệm, **không phải một đồ thị trạng thái cố định cho mọi base plan/region**. Play có taxonomy subscription status và lifecycle events riêng; kiểm chứng từ Developer API thay vì suy ra từ một callback trên máy.

### 6.2. Sự kiện gia hạn thành công

~~~text
Before: user-A PRO until T1 (verified).
Test store simulates renewal.
After: Developer API reports active renewal, expiry T2 > T1.
Backend upserts newest verified state.
Expected: PRO remains active until T2, not T1 + hardcoded month.
No new UI checkout is shown automatically.
~~~

Đừng cộng `expiry += 30 days` từ giờ máy hoặc mỗi lần nhận RTDN. **Store-reported expiry** mới là dữ liệu chính xác trong giới hạn API đang sử dụng.

### 6.3. Renewal payment failure

Tùy cấu hình product và Play tools:

- Thử thanh toán kỳ tới thất bại.
- Quan sát **billing retry/grace/hold** đúng với state store thực.
- Kiểm tra quyền Pro theo *verified access eligibility*, không khóa/mở theo chữ “payment failed” trong telemetry.
- Kiểm tra UI thông báo cập nhật phương thức thanh toán nếu store flow/policy cho phép.
- Khi user thay đổi phương thức và store xác nhận recovered, backend nâng lại entitlement theo state mới.

Một số cấu hình không hỗ trợ grace, hoặc account hold bắt đầu khác thời điểm. **Không tự tạo grace period giả chỉ để test pass** nếu store chưa cho phép hoặc product không có.

### 6.4. Grace period và account hold không giống nhau

| Trạng thái logic | Ý nghĩa | Hành vi app cần kiểm chứng |
| --- | --- | --- |
| **Active** | Kỳ thanh toán/entitlement còn hợp lệ. | Pro được cấp tới expiry. |
| **In grace period** | Store cho phép tiếp tục truy cập trong khoảng grace theo cấu hình. | Duy trì Pro nếu store xác minh quyền còn hiệu lực, có UI nhắc thanh toán phù hợp. |
| **On hold / suspended** | Store không còn xác nhận quyền truy cập như active/grace. | Khóa tính năng trả phí theo policy, giữ dữ liệu user. |
| **Expired** | Không còn kỳ có quyền hợp lệ. | Pro tắt, không xóa dữ liệu người dùng. |
| **Recovered / resumed** | Store xác nhận khôi phục quyền và kỳ hạn mới. | Backend cấp lại đúng expiry, UI cập nhật không cần mua lặp. |

**Billing retry** là quá trình store thử thu tiền; có thể kèm trạng thái grace/hold theo hệ thống. Không dựng enum duy nhất `PAYMENT_FAILED = EXPIRED`.

### 6.5. Huỷ tự gia hạn không là huỷ quyền ngay

~~~text
User-A subscription paid through T1.
User turns auto-renew OFF at T0, T0 < T1.
Expected:
  Play reports auto-renew canceled/disabled as applicable;
  entitlement remains ACTIVE until verified T1,
  unless refund/revocation or other store change applies;
  after expiry without renewal -> NO_ACCESS.
~~~

Đây là lỗi UI thường gặp: thấy trạng thái “Cancelled” ở trang quản lý rồi khoá Pro ngay mặc dù đã trả tiền tới T1. Ngược lại, không “vô hạn Pro” sau T1 nếu store không còn active entitlement.

### 6.6. Recover sau thanh toán lỗi

Một test lý tưởng:

~~~text
T0: Active verified expiry T1.
T1: Renewal charge fails; store enters applicable retry state.
T2: Grace if configured -> user still entitled.
T3: Hold if payment not recovered -> no premium if no eligibility.
T4: Test tool simulates payment recovery.
T5: Developer API reports active/recovered state and expiry T5+.
T6: Backend reconciles; Pro restored for user-A.
~~~

**Mỗi nhánh cần chạy độc lập**, vì tool có thể không cho ép đi qua tất cả trạng thái trong một ca. `T5+` là ký hiệu “thời hạn mới do store trả”, không một phép cộng cố định.

### 6.7. Developer API và trạng thái subscription v2

Backend cần dùng **API subscription hiện hành** (chẳng hạn `purchases.subscriptionsv2.get` theo Google Play Developer API) để đối chiếu purchase token với package, subscription state và line items/expiry khi thích hợp. Không chỉ tin một field `autoRenewing` của client như chân lý quyền.

Các việc cần kiểm:

- Token thuộc đúng app package và product/base plan context.
- Trạng thái purchase/subscription đã được store xác minh.
- Expiry line items/subscription lifecycle theo contract.
- Quyền đã có revoked/refunded/expired chưa.
- Binding với user-A hợp lệ, không bị claim bởi B.
- Processing idempotent và giữ lịch sử thay đổi để audit.

### 6.8. RTDN là tín hiệu, không là bản ghi entitlement cuối

Google Play **Real-time Developer Notifications** có thể báo những thay đổi như renewal, cancellation, grace, hold, recovery hoặc revoke tùy event/version. Server nhận:

~~~text
RTDN event -> Pub/Sub subscriber -> verify transport/auth
  -> identify purchase token/product context
  -> query Google Play Developer API for current state
  -> reconcile ledger + entitlement
  -> acknowledge notification processing
~~~

Events có thể **trùng, đến không đúng thứ tự, bị trễ**. Không tính expiry bằng “mỗi RTDN cộng một tháng”. Nếu RTDN cho kỳ cũ đến sau một kỳ mới, backend phải ưu tiên **verified current state, version/event-time rules** và không ghi lùi quyền.

### 6.9. Không nhận được RTDN thì sao?

Một hệ thống vận hành tốt phải có các đường phục hồi:

- Client `queryPurchasesAsync` khi app khởi động/foreground để đồng bộ ownership.
- Backend query store state khi có verification request.
- Scheduled reconciliation theo risk/product/quotas phù hợp.
- Công cụ vận hành đối soát receipts, expiry và missed events.

Không giả RTDN được giao *exactly once*. Nếu có backlog hoặc Pub/Sub retry, server phải handle idempotency và **tránh ack event trước durable commit** nếu cần xử lý lại.

### 6.10. Test subscription upgrade/downgrade

Khi chuyển Pro Monthly → Pro Yearly:

- Google Play có **replacement mode/proration behavior** theo Billing Library/product config hiện hành.
- Timing khi gói mới có hiệu lực có thể là ngay hoặc tại chu kỳ khác.
- Có thể có linked purchase token/subscription lineage cần đối chiếu.
- Backend không được cấp **hai Pro entitlements trùng không giới hạn** chỉ vì hai product IDs cùng xuất hiện.
- UI hiển thị trạng thái đúng theo store và backend, không hardcode “nâng cấp luôn lập tức”.

Kiểm thử cả **switch user/account** trong lúc flow đổi gói, declined/canceled flow và subsequent renewal. Tránh hardcode thời điểm/hóa đơn vốn phụ thuộc offer/replacement mode.

## 7. Android: khôi phục giao dịch và đồng bộ sau cài lại

### 7.1. “Restore” của Play là truy vấn ownership và reconcile

Google Play thường cho app **query giao dịch còn thuộc quyền sở hữu** bằng Billing Library; app có thể đặt nút “Kiểm tra lại giao dịch” để user khởi động đồng bộ, **không cần checkout mới**.

~~~text
Reinstall / new device / reopen app
 -> BillingClient connects
 -> queryPurchasesAsync for subscriptions and in-app products
 -> submit owned PURCHASED tokens to verification backend
 -> backend checks store state + account binding
 -> UI renders current entitlement
~~~

**Consumables đã consume** có thể không còn trong danh sách active ownership; phục hồi credit cần **backend ledger** đã ghi bền, không chỉ query store hiện tại.

### 7.2. Kotlin: truy vấn thuê bao được sở hữu

~~~kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.QueryPurchasesParams
import com.android.billingclient.api.Purchase

fun queryCurrentSubscriptions(
    client: BillingClient,
    verifyToken: (String) -> Unit,
    onError: (Int) -> Unit
) {
    val params = QueryPurchasesParams.newBuilder()
        .setProductType(BillingClient.ProductType.SUBS)
        .build()
    client.queryPurchasesAsync(params) { result, purchases ->
        if (result.responseCode !=
            BillingClient.BillingResponseCode.OK) {
            onError(result.responseCode)
            return@queryPurchasesAsync
        }
        purchases.filter {
            it.purchaseState == Purchase.PurchaseState.PURCHASED
        }.forEach {
            verifyToken(it.purchaseToken)
        }
    }
}
~~~

Hàm cần `BillingClient` connected và signature phù hợp version; `verifyToken` **chỉ gửi token cho backend**, không tự grant. Khi khôi phục non-consumable, query `ProductType.INAPP` theo policy; kiểm tra từng product, không giả tất cả đều subscription. Không ghi raw token vào log.

### 7.3. Restore cùng store account và app account A

~~~text
Before: store owns verified Pro Monthly, backend A has PRO.
Action: reinstall test app, select same Play account, login user-A.
Expected:
  SDK/store/backend sync discovers active purchase;
  verified expiry is current, not copied from old UI;
  PRO is restored without new payment;
  no duplicate ledger or acknowledgement side effect.
~~~

**Clear data, reinstall và đổi máy không hoàn toàn giống nhau.** Local pending state có thể mất, nhưng backend ownership mapping và store verification phải giúp khôi phục theo product policy.

### 7.4. Store account có purchase, app account B đang login

~~~text
Store account play-test-A owns token K-1.
Backend K-1 is bound to app account user-A.
Device now has app account user-B active.
Expected: do NOT grant user-B using K-1.
~~~

App có thể yêu cầu user login đúng account hoặc qua **quy trình transfer được phê duyệt** nếu product hỗ trợ. Không cho một `purchaseToken` bị claim từ A sang B chỉ vì client POST lại token.

### 7.5. Restore sau tắt auto-renew

Nếu user tắt auto-renew tại T0 nhưng kỳ paid còn hiệu lực tới verified T1, app **giữ Pro tới T1** (trừ refund/revoke khác), dù UI hiển thị “Đã tắt tự gia hạn”. Sau T1, nếu store không xác nhận quyền tiếp tục, backend thu hồi. Không ánh xạ `autoRenewing=false` thành `NO_ACCESS` ngay.

### 7.6. Restore sau refund/revoke

Lịch sử purchase không là entitlement hiện tại. Khi token bị voided/refunded/revoked hoặc subscription expired, backend requery store API/notified state và cập nhật quyền. Không grant từ cached `K-1` chỉ vì token từng hợp lệ; giữ dữ liệu user nhưng khóa những tính năng có trả phí theo chính sách.

### 7.7. Restore khi offline

~~~text
Restore attempted -> Play/Backend temporarily unreachable.
UI -> "Chưa thể xác minh giao dịch. Vui lòng thử lại."
No forced repurchase and no unconditional premium grant.
~~~

Trạng thái offline không chứng minh user **chưa mua**. Có thể dùng offline entitlement với expiry/owner đã ký và policy rõ khi business cho phép, nhưng không cho quyền vô hạn từ flag cũ.

### 7.8. Khi query owned purchases rỗng

Phân biệt:

- Đăng nhập nhầm tài khoản Google Play so với account đã mua.
- App package/signing/distribution không khớp.
- Product là consumable đã consume hoặc subscription đã hết hạn.
- Purchase đang `PENDING`, bị refund hoặc revoked.
- Backend purchase binding thuộc account app khác.
- SDK query bị lỗi (không phải danh sách thực sự rỗng).

Không tự gán “chưa trả tiền” nếu store response unavailable. Hướng user tới **support/restore** có chứng cứ theo chính sách riêng tư.

### 7.9. Khôi phục acknowledge workflow

Khi process chết sau khi verify purchase nhưng trước ack, dùng job backend hoặc WorkManager khi phù hợp:

~~~text
job: token K-1, owner user-A, ack PENDING
 -> verify current state
 -> check already-acknowledged
 -> acknowledge if permitted
 -> persist result / bounded retry
~~~

Không hứa OS chạy job đúng phút; nếu Play đã refund vì quá deadline, reconcile theo state hiện tại. **RTDN hỗ trợ nhưng không thay on-demand restore** khi user mở app.

### 7.10. Số phép đo cần ghi

Với restore, lưu **before-state, store account, app account, token identity có che, source query, backend result, expiry, ack status, UI result và có phát sinh giao dịch mới hay không**. Chỉ khi không có giao dịch mới và quyền đúng mới ghi RESTORE PASS.

## 8. iOS: StoreKit Testing trong Xcode với cấu hình cục bộ

### 8.1. Khi nào chọn StoreKit local?

**StoreKit Testing in Xcode** dùng **StoreKit Configuration File** (`.storekit`) để mô phỏng catalog và giao dịch trên máy thử, tiện cho UI/domain tests mà không yêu cầu hoàn chỉnh App Store Connect sandbox pipeline. Phù hợp để:

- Kiểm thử `Product.products(for:)` và paywall.
- Tạo giao dịch thành công, huỷ, pending/unverified theo khả năng tool.
- Thử subscription renewal, expiration, refund/revocation và interrupted purchases.
- Điều chỉnh simulated renewal speed/trial duration trong phạm vi Xcode version.
- Kiểm tra `Transaction.updates`, `currentEntitlements` và `finish()`.
- Reset transaction history giữa test fixtures độc lập.

**Giới hạn:** local config không chứng minh sản phẩm thật đã được tạo trên App Store Connect, Apple sandbox server API hoạt động, hay App Store Server Notifications V2 gửi đúng staging backend.

### 8.2. Thiết lập một StoreKit Configuration File

1. Tạo file cấu hình StoreKit trong Xcode project.
2. Thêm `fieldnotes_pro_monthly`, `fieldnotes_pro_yearly`, PDF Lifetime và Export Credit theo product types thích hợp.
3. Cấu hình subscription group/offers, giá giả và trạng thái thử.
4. Trong **Xcode Run scheme**, chọn StoreKit Configuration tương ứng khi chạy app.
5. Build/chạy trên simulator hoặc thiết bị nằm trong phạm vi StoreKit Testing được hỗ trợ.
6. Dùng StoreKit testing controls/Transaction Manager theo version để tạo mua, refund, gia hạn/lỗi.
7. Reset transactions trước ca yêu cầu “fresh customer”.
8. Ghi chính xác **Xcode version, file config, test session settings và renewal speed**.

Tên option, cách UI thao tác và API test có thể thay đổi theo Xcode. Không ghi hướng dẫn nút bấm như một contract bất biến.

### 8.3. Local StoreKit và Apple sandbox phải tách

~~~text
Xcode local .storekit:
  simulated Product/Transaction
  -> app reducer/StoreKit adapter
  -> local test verifier or domain fake

App Store sandbox/TestFlight:
  Apple-managed sandbox transaction
  -> signed transaction / server API
  -> staging verifier / entitlement ledger
~~~

Nếu backend production không xác minh được **local testing transaction** vì môi trường khác, đó có thể là kết quả đúng. Đừng tắt security verification cho mọi build; dùng dependency injection, staging endpoint và environment assertion.

### 8.4. Mô phỏng gia hạn bằng dữ liệu store trả

~~~text
Given local StoreKit verified expiry T1.
When test session advances simulated renewal
And verified transaction reports new expiry T2
Then PRO entitlement is ACTIVE_UNTIL(T2), T2 > T1.
~~~

Không hardcode “một tháng sandbox luôn là 5 phút”. Cần ghi cấu hình time acceleration và chỉ assert theo verified expiry/kết quả store trong ca đó.

### 8.5. StoreKit Test trong XCTest

Apple cung cấp **StoreKitTest** và các API như `SKTestSession` trong môi trường hỗ trợ để điều khiển test transactions. Cách xây test:

- Chạy trong test target cấu hình đúng SDK/Xcode.
- Tạo session từ file `.storekit` cho scenario.
- Xóa hoặc giữ transactions tùy fixture, **không để ca trước làm bẩn ca sau**.
- Điều khiển renewal/failure/refund theo API thực sự có trong version.
- Assert state domain sau khi observe verified transaction.
- Đối chiếu simulated server state với local verifier giả, không gọi đây là App Store sandbox test.

Nếu một simulation API không khả dụng, ghi **NOT RUN** hoặc chuyển test sang sandbox/device khác, không tạo một “mua thất bại” giả rồi gọi là OS integration PASS.

### 8.6. Cần xử lý transaction updates ngay cả khi UI đóng

Một StoreKit event có thể đến khi PaywallView không xuất hiện:

~~~text
Purchase starts in paywall
User dismisses paywall or app is suspended
Transaction becomes available
Long-lived StoreKit observation receives update
Verification + backend reconciliation persists entitlement
UI later reflects current access
~~~

Không gắn `Transaction.updates` duy nhất trong `onAppear` của PaywallView. Observer cần owner theo app/session lifecycle phù hợp, teardown/cancellation đúng, không nhân nhiều tasks mỗi lần mở paywall.

### 8.7. Các ca âm tính nên làm trong Xcode

- Product ID không tồn tại trong StoreKit configuration.
- User cancels purchase.
- Purchase pending (nếu test tool hỗ trợ).
- `VerificationResult.unverified` trong domain adapter unit.
- Duplicate transaction update, late callback.
- Refund hoặc revoke, currentEntitlements không còn quyền.
- App restart giữa verify và `finish()`.
- Subscription hết hạn sau các kỳ gia hạn rút ngắn.
- Account app đổi trong lúc local store transaction đang xử lý.

**Một local success không chứng minh account binding production đã đúng**, vì local sandbox test thường không đi qua toàn bộ server pipelines.

## 9. iOS: App Store sandbox và TestFlight

### 9.1. Sandbox Apple Account

App Store sandbox dùng **test account** và **sandbox transactions**, không thu tiền thật. Thông thường cần:

1. Cấu hình sản phẩm IAP/subscription trong **App Store Connect**, đúng bundle ID/subscription group.
2. Tạo/manage **Sandbox Apple Accounts** trong App Store Connect theo quyền của team.
3. Cài app build đúng cấu hình và chạy trên thiết bị/iOS môi trường áp dụng.
4. Xác định account sandbox đang dùng, storefront/region và account state.
5. Đảm bảo code không bị ép sang local `.storekit` configuration khi muốn thử server sandbox.
6. Backend staging dùng Apple server API sandbox và xác thực giao dịch **đúng environment**.
7. Nếu test App Store Server Notifications V2, cấu hình sandbox notification endpoint theo khả năng App Store Connect.
8. Ghi lại product group, offer, purchase/renewal state và expiry đã xác minh.

**Không dùng Apple Account thật thanh toán production để thử refund liên tục**. Test accounts phải tách với người dùng thật và dữ liệu backend staging.

### 9.2. TestFlight vẫn dùng sandbox in-app purchase

Với các bản ứng dụng phân phối qua **TestFlight**, IAP thường chạy trong **sandbox environment**, nên subscription/purchase test không thu tiền thật như bản production. Tuy nhiên:

- TestFlight build có distribution/capabilities/entitlements khác Xcode local.
- StoreKit configuration file trong Run scheme không chứng minh TestFlight đã dùng file đó.
- Một số product/offer/account eligibility cần cấu hình App Store Connect thật.
- **Sandbox renewal cadence** có thể khác Xcode local; ghi môi trường cụ thể.
- Server verification phải chấp nhận **sandbox store environment** một cách có kiểm soát.

Không gửi receipt sandbox tới production entitlement table mà không kiểm tra và phân vùng môi trường.

### 9.3. Sandbox account và app user khác nhau

~~~text
Apple sandbox tester A
  -> StoreKit transaction ID T-101
  -> backend binding to app user-A
  -> PRO entitlement for user-A

Same device switches app login to user-B.
  -> T-101 must not automatically grant PRO to B.
~~~

`appAccountToken` có thể giúp đối chiếu tài khoản ứng dụng với giao dịch theo API StoreKit 2; **không được xem như user authentication**. Backend cần bảo vệ transaction ownership theo account/app policy, không tin một `userId` nằm trong request claim.

### 9.4. Sandbox test purchase và lỗi

Với một Sandbox Apple Account:

~~~text
App user-A logs in.
Products.products(for:) returns eligible Pro SKU.
User starts StoreKit purchase.
Sandbox transaction succeeds, pending or cancelled.
App receives verification result.
Backend verifies signed transaction / server API state.
Entitlement is projected.
Transaction finished after durable processing.
~~~

Nếu user cancels → không grant mới. Nếu `.pending` → chờ Ask to Buy/other pending decision theo capability/flow thực. Nếu unverified → không grant, kiểm tra môi trường/chữ ký và cho retry/restore phù hợp.

### 9.5. Thời gian sandbox và số lần renewal

Apple sandbox có **chu kỳ gia hạn rút ngắn**, số lần tự động gia hạn tối đa trong một số môi trường và cấu hình chọn tốc độ phù hợp công cụ. Những con số cụ thể **có thể khác theo sandbox settings, Xcode/iOS và chính sách Apple hiện hành**; không dùng một bảng “7 ngày → 3 phút” mà không kiểm tra.

Một test nên ghi:

~~~text
Store environment: Apple Sandbox / TestFlight
Sandbox renewal rate: observed/configured value
Product and subscription group:
Initial verified expiry T1:
Server notification / transaction renewal:
New verified expiry T2:
Entitlement projection:
~~~

Nếu subscription sandbox ngừng tự động gia hạn vì giới hạn test, **không coi đó là hành vi production**. Reset tester/history hoặc tạo scenario khác theo hướng dẫn sandbox.

### 9.6. App Store Server API và Notifications V2 trong sandbox

Staging backend cần phân biệt:

- **Signed transaction data/JWS** từ Apple theo giao thức.
- Subscription/renewal info khi có.
- **App Store Server API** để truy vấn transaction history/current subscription status/revocation theo ID.
- **App Store Server Notifications V2** với signedPayload và notification metadata.
- **Environment** sandbox/production, bundle ID, product ID, transaction/original IDs.

**Một notification V2 không tự đủ để grant** nếu chưa xác minh chữ ký/trạng thái và ràng buộc app account. Events trùng/đến muộn cần reconcile current status; webhook delivery không được assumed exactly once.

### 9.7. App Store sandbox khác StoreKit local trong bug report

Ghi:

| Báo cáo | Viết đúng | Không viết |
| --- | --- | --- |
| Unit test | “Domain reducer 20 ca PASS với fake clock.” | “Apple billing đã được chứng minh.” |
| Xcode StoreKit local | “StoreKit config renewal mô phỏng PASS.” | “App Store sandbox server đã gửi notifications.” |
| App Store sandbox | “Thiết bị iOS nhận sandbox transaction T-101.” | “Ngân hàng đã trừ tiền thật.” |
| TestFlight | “TestFlight build nhận StoreKit transaction sandbox.” | “Production App Store purchase PASS.” |
| Server sandbox | “Verified ASSN V2 và current status trong staging.” | “Mọi real-world refund và renewals đã phủ.” |

**Không tráo nguồn bằng chứng**, nhất là khi một bug chỉ xảy ra trên TestFlight nhưng app developer đang thử Xcode local.

### 9.8. Quản lý account sandbox và trạng thái test

- Có kế hoạch reset purchase history/renewal options theo khả năng Apple.
- Không tái dùng một account với subscription vừa expired trong ca cần fresh trial.
- Tránh tạo quá nhiều offer/transaction ngoài phạm vi test mà khó xác định lineage.
- Có bản đồ tester → app account → product → backend entitlement (dữ liệu đã giảm định danh).
- Xử lý Apple sandbox account bị unavailable, login prompt, network lỗi và storefront khác.
- Không đem sandbox credentials hoặc transaction JWS raw vào ticket công khai.

## 10. iOS StoreKit 2: mua, xác minh và hoàn tất giao dịch

### 10.1. Từ Product tới PurchaseResult

Trong ứng dụng Swift dùng StoreKit 2, luồng logic:

~~~text
Product.products(for: productIDs)
  -> display.localized price/offer terms
  -> user taps Buy -> await product.purchase(...)
  -> .success(VerificationResult<Transaction>)
  -> .pending / .userCancelled / unknown future state
  -> only .verified transaction submitted for backend reconciliation
  -> store + backend establish entitlement
  -> transaction.finish() after durable handling
~~~

`Transaction` đã được StoreKit trả về không phải mã quyền bí mật trong app. **VerificationResult.verified** là cần thiết, nhưng hệ thống dùng backend vẫn cần đối chiếu **transaction ownership, appAccountToken, environment, product, expiry/revocation** trước khi cấp entitlement ở server.

### 10.2. Swift: phân loại kết quả purchase

~~~swift
import StoreKit

enum StorePurchaseAction {
    case verifyWithBackend(Transaction)
    case pending
    case cancelled
    case unsupported
}

func classifyPurchase(
    _ result: Product.PurchaseResult
) -> StorePurchaseAction {
    switch result {
    case .success(let verification):
        switch verification {
        case .verified(let transaction):
            return .verifyWithBackend(transaction)
        case .unverified:
            return .unsupported // do not grant
        }
    case .pending:
        return .pending
    case .userCancelled:
        return .cancelled
    @unknown default:
        return .unsupported
    }
}
~~~

**Đây là code minh họa phân loại**. Trong production phải log/report `.unverified` bằng error category an toàn, không gộp nó với “product unsupported” về UX nếu cần chẩn đoán. Hàm **không tự mua hoặc finish** và không chứng minh backend đã verify. Swift API có thể thay đổi theo StoreKit/iOS deployment target; kiểm tra signature thật khi build.

### 10.3. Transaction.updates cần owner sống đủ lâu

Một luồng observation:

~~~swift
import StoreKit

@MainActor
final class StoreKitObserver {
    private var updatesTask: Task<Void, Never>?
    private let processVerified: (Transaction) async -> Bool

    init(processVerified: @escaping (Transaction) async -> Bool) {
        self.processVerified = processVerified
    }

    func start() {
        guard updatesTask == nil else { return }
        updatesTask = Task { [weak self] in
            for await result in Transaction.updates {
                guard let self else { break }
                switch result {
                case .verified(let transaction):
                    let persisted = await self.processVerified(transaction)
                    if persisted {
                        await transaction.finish()
                    }
                case .unverified:
                    // Quarantine/error telemetry; no entitlement.
                    break
                }
            }
        }
    }

    func stop() {
        updatesTask?.cancel()
        updatesTask = nil
    }
}
~~~

**Kiến trúc minh họa, chưa build/run.** `processVerified` trả true **chỉ khi** backend/store operation đã được ghi bền và app có thể khôi phục kết quả, không đơn thuần khi bắt đầu HTTP request. Nếu backend offline hoặc transaction chưa được xử lý an toàn, phải có retry/reconcile và chính sách `finish` theo hướng dẫn StoreKit. Khi observer bị hủy, app cần khởi tạo lại phù hợp lifecycle; **không tạo nhiều observer từ nhiều views**.

### 10.4. Finish không đồng nghĩa “đã cấp entitlement”

Với verified transaction:

~~~text
StoreKit transaction verified
  -> App sends transaction evidence to backend
  -> Backend validates and persists account entitlement/ledger
  -> App marks processed (or can prove durable retry/reconciliation)
  -> App finishes StoreKit transaction
~~~

Nếu app gọi `finish()` trước khi lưu bất kỳ identity hoặc server verification nào và process chết, có thể khó truy vết event. Ngược lại, không finish vô hạn giao dịch đã xử lý cũng có hậu quả. **Cần chính sách thực tế về finish-after-processing và recovery** dựa trên StoreKit guidance, không dùng `finish` làm thay backend grant.

### 10.5. Không grant từ unverified transaction

~~~text
StoreKit returns success(.unverified(transaction, error)).
Expected:
  no PRO grant;
  record safe verification failure code;
  retry/reconcile through supported flow if applicable;
  avoid exposing raw JWS / personal data.
~~~

Một callback đã có transaction payload vẫn có thể là `.unverified`; code `case .success: isPremium = true` là sai. Cũng không được tự sửa signed payload để “verify”.

### 10.6. Trạng thái đang chờ và Ask to Buy

`Product.purchase()` có thể trả `.pending` trong những trường hợp cần phê duyệt hoặc xử lý thêm, như **Ask to Buy** khi áp dụng. Test:

- UI “Đang chờ xác nhận”, không hiển thị Pro.
- Không gọi `finish` cho transaction chưa có verified success.
- App có thể bị đóng trước khi approval đến.
- Khi store gửi transaction verified qua `Transaction.updates` hoặc query, backend cấp quyền.
- Khi bị từ chối/hết hạn, UI trở về trạng thái không có quyền.

Không coi `.pending` là purchase đã bị charge chắc chắn hoặc approval sẽ hoàn thành trong một khoảng thời gian cố định.

### 10.7. Product catalog và subscription groups

StoreKit `Product.products(for:)` có thể trả số lượng sản phẩm ít hơn requested IDs nếu cấu hình/account/region/availability không phù hợp. Với auto-renewable subscriptions, **subscription group**, offer eligibility và upgrade/downgrade behavior cần kiểm tra cụ thể.

**Không hardcode giá hoặc trial** trong SwiftUI; dùng localized display price/period/offer details từ StoreKit. Nếu một product không được trả về, cung cấp paywall fallback thay vì tạo fake product cho production.

### 10.8. Kiểm thử app-account token

Nếu dùng `appAccountToken`:

- Token phải được tạo/mapped theo app account policy, định dạng UUID khi API yêu cầu.
- Backend kiểm tra correlation với actor đang xác thực, **không chỉ tin một UUID từ client**.
- Khi user logout A/login B, giao dịch dành cho A không tự grant Pro cho B.
- Với restored transaction không có token theo điều kiện, có flow xác minh/claim an toàn.
- Không dùng appAccountToken như access/refresh token hoặc email có thể đoán.

## 11. iOS: quyền hiện tại và gia hạn tự động

### 11.1. Transaction.currentEntitlements

Khi app mở, StoreKit 2 cung cấp `Transaction.currentEntitlements` để truy vấn quyền giao dịch hiện tại theo StoreKit semantics:

~~~swift
import StoreKit

func currentVerifiedTransactions() async -> [Transaction] {
    var result: [Transaction] = []
    for await verification in Transaction.currentEntitlements {
        switch verification {
        case .verified(let transaction):
            if transaction.revocationDate == nil {
                result.append(transaction)
            }
        case .unverified:
            // Ignore for entitlement; log safe category.
            break
        }
    }
    return result
}
~~~

**Không dùng hàm này là đủ cho mọi loại giao dịch**: consumable đã dùng không phải quyền hiện tại cần restore như non-consumable; subscription status (grace/retry/expired) có thêm dữ liệu khác. Backend vẫn cần verify signed/store state và account binding. **Không cấp Pro chỉ vì có bất kỳ transaction nào**: lọc product, revocation, expiry, transaction ownership và eligibility.

### 11.2. Thời hạn expiry và auto-renew state

Một subscription có thể **đã tắt tự gia hạn** nhưng vẫn còn quyền tới verified `expirationDate`. Test:

~~~text
User-A purchased Pro Monthly; verified expiry=T1.
User disables auto-renew at T0, T0<T1.
Store still reports eligible current access until T1.
Expected: Pro remains active until verified T1.
At T1 without renewal/grace eligibility: Pro no longer active.
~~~

Đừng coi `willAutoRenew=false` là “revoke now”. Ngược lại, một renewal “willAutoRenew=true” không làm subscription có quyền vô hạn khi payment thất bại và grace/hold kết thúc.

### 11.3. Quan sát subscription status

StoreKit 2 cung cấp thông tin về subscription group/status/renewal khi dùng APIs tương ứng, có thể phân biệt **subscribed, expired, in grace period, in billing retry period, revoked** theo version. App/backend phải map theo chính sách store:

| Apple status/condition | Ý nghĩa thực tế cần đối chiếu | Entitlement |
| --- | --- | --- |
| Subscribed/current verified | Có quyền theo transaction/expiry. | ACTIVE theo period. |
| In grace period | Có thể tiếp tục quyền trong khoảng Apple cho phép. | ACTIVE_GRACE nếu verified eligible. |
| In billing retry period | Apple đang retry thanh toán; quyền có thể khác grace. | Không tự grant; kiểm tra eligible access/current expiry. |
| Expired | Không còn quyền kỳ đó. | NO_ACCESS nếu không có quyền khác. |
| Revoked/refunded | Cửa hàng thu hồi giao dịch. | Recompute/revoke entitlement. |

**Billing retry và grace không đồng nghĩa**. Nếu sản phẩm chưa bật Billing Grace Period, không tự cho khách miễn phí thêm kỳ chỉ vì một renewal failed.

### 11.4. Renewal là transaction mới hoặc cập nhật lineage, không là checkout UI mới

~~~text
Initial verified transaction: T-101, expiry T1.
Auto-renewal verified transaction: T-102, expiry T2>T1.
Both belong to subscription lineage original T-101 (when applicable).
Backend records T-102 once, projects PRO until T2.
~~~

Không gộp cả hai transaction vào một `isPurchased` flag mà mất lịch sử kỳ hạn/refund. Không cộng `expiry + 30 days` từ clock app. Apple sandbox may accelerate renewal, nhưng **new verified expiry** là thông tin cần assert.

### 11.5. Nguồn sự thật entitlement khi backend chưa kết nối

Một app offline có thể thấy locally verified current entitlements trên StoreKit, trong khi backend staging mất kết nối. Sản phẩm cần policy:

- Nếu mọi quyền Pro được quản lý chặt ở backend: chờ verification/binding hoặc dùng entitlement cache ngắn hạn được bảo vệ.
- Nếu feature hoàn toàn local và mô hình trust cho phép: có thể dùng verified StoreKit transaction theo Apple guidance với expiry/revocation policy phù hợp.
- Nếu account A/B khác nhau: **không bật quyền cho B chỉ vì Apple Account có purchase**.
- Khi online: reconcile server và cập nhật bản quyền đúng.

Không coi UI offline và store server có cùng dữ liệu ngay tức khắc; đồng thời không ép user mua lại khi server chỉ tạm 503.

### 11.6. Refund và revocation

Khi store báo refund/transaction revoked:

1. App/Backend nhận transaction status/revocation event.
2. Verify signed payload/current store status.
3. Update ledger và calculate entitlement theo quyền còn lại (có thể có product khác).
4. Không reset mọi purchase history.
5. UI ẩn/khóa feature tương ứng, **giữ dữ liệu cá nhân người dùng**.
6. Nếu client đã offline, áp expiry/refresh policy thay vì giữ quyền vô hạn.

Test local StoreKit refund và sandbox server refund/revocation **riêng**, vì nguồn chứng cứ khác nhau.

### 11.7. Chuyển gói trong subscription group

Khi người dùng đổi Pro Monthly → Pro Yearly:

- StoreKit xử lý timing/eligibility/proration trong **subscription group** theo quy tắc Apple.
- Product/transaction lineage, effective date và expiry phải được store xác minh.
- Backend chỉ grant entitlement tương ứng thay đổi hợp lệ, không double-count.
- UI giải thích thời điểm chuyển theo thông tin store trả, không giả “ngay bây giờ” trong mọi offer.
- Test hủy giữa flow, sản phẩm không eligible, account switch và expiry đổi.

### 11.8. Simulator local và sandbox không luôn giống nhau

Local StoreKit test có thể mô phỏng một transaction renewal rất nhanh và lặp; sandbox Apple có hệ thống account/server notifications riêng. **Một bài báo cáo cần tách “local StoreKit simulated renewal PASS” khỏi “sandbox App Store Server renewal verification PASS”**, không kết luận cả hai khi mới làm một.

## 12. iOS: mô phỏng gia hạn lỗi, grace period, billing retry và phục hồi

### 12.1. Ba tầng bằng chứng cần tách

**StoreKit local test** giúp mô phỏng renewal/failure/refund theo Xcode; **App Store sandbox** kiểm thử hành vi Apple-managed transactions/subscription status; **backend staging** kiểm chứng signed JWS, Server API và Notifications V2. Một mock state `billingRetry=true` là unit test, **không tự chứng minh Apple đã gửi billing failure**.

### 12.2. Timeline gia hạn lỗi

~~~text
T0: user-A PRO active, verified expiry T1.
T1: Sandbox renewal payment fails in an eligible test scenario.
T2: Store enters retry, perhaps grace if configured.
T3: App/backend checks eligible access:
    verified grace -> continue PRO within policy;
    no eligible period -> suspend PRO.
T4: Test tool simulates payment recovery.
T5: Store reports renewed verified expiry T6.
T6: Backend verifies, projects entitlement, UI restores PRO.
~~~

T0–T6 là **mốc logic**, không phải số phút thật. Không phải mọi product đều có grace; tool version có thể không cho ép đi qua toàn bộ trạng thái.

### 12.3. Grace period không là retry nói chung

Nếu Apple cho phép **Billing Grace Period**, user có thể tiếp tục paid access trong khoảng đã được cấu hình. Test:

- Store status thật là `inGracePeriod` và entitlement eligibility được xác nhận.
- Backend giữ Pro trong khoảng grace hợp lệ.
- UI cung cấp nhắc thanh toán phù hợp và không phát nhiều prompt.
- Grace hết, store chưa recovered → re-evaluate, có thể suspend Pro.
- Late billing-failure event đến sau successful renewal **không ghi lùi** expiry/quyền.

Không đặt `graceUntil=localClock+7days` nếu không có dữ liệu store/policy. Dùng verified state và fake clock cho reducer tests.

### 12.4. Billing retry không tự cho quyền

~~~text
Scenario A: retry + verified grace eligibility -> ACTIVE_GRACE.
Scenario B: retry, no valid current access -> NO_ACCESS.
Scenario C: recovered signed renewal -> ACTIVE_UNTIL(new expiry).
~~~

Nếu app chỉ thấy `isInBillingRetryPeriod=true` rồi bật Pro vô hạn là sai. Billing retry có thể không tương ứng grace và có chính sách riêng theo store.

### 12.5. Phân biệt cancel, payment failure, revoked

| Event | Câu hỏi | Entitlement policy |
| --- | --- | --- |
| User tắt auto-renew | Paid period có còn không? | Giữ đến verified expiry nếu eligible. |
| Payment failed | Có grace hay active access không? | Tính theo verified state, không giả hết hạn ngay. |
| Billing retry/hold | Store còn grant không? | Suspend nếu hết eligible access. |
| Refund/revoke | Có giao dịch khác vẫn cho quyền không? | Recompute, không chỉ xóa toàn bộ ledger. |
| Recovered | Kỳ mới đã verified và account phù hợp chưa? | Restore theo store expiry. |

### 12.6. Test tool không hỗ trợ tình huống mong muốn

~~~text
Scenario: billing recovery
Fake domain reducer: PASS
Xcode StoreKit simulation: PASS or NOT RUN
Apple sandbox payment-failure test: NOT RUN if unsupported
Apple sandbox server notification: PASS or NOT RUN
Production billing behavior: NOT VERIFIED
~~~

Không gọi fake test là Apple sandbox PASS. Khi thiếu capability, báo rõ giới hạn và chuyển sang môi trường có thể thử hợp lệ; không bịa một nút hay API thử nghiệm không tồn tại.

### 12.7. Sandbox renewal rate và test account history

Sandbox có thể gia hạn nhanh và dừng sau một số lần, trial eligibility có thể bị ảnh hưởng bởi history. Khi subscription expired không ngờ, kiểm tra:

1. Store account, product và subscription group.
2. Sandbox renewal rate/configuration.
3. Apple subscription status/transaction history trong môi trường tương ứng.
4. Lịch sử trial/intro offers.
5. Cơ chế reset tester/history hợp lệ trước chạy lại.

**Clear local app data không reset purchase history trên server Apple**.

### 12.8. Notifications đến sai thứ tự

~~~text
Server receives verified renewal T2.
Later receives old billing-failure event for period T1.
Expected: query verified current state;
          do not roll back PRO expiry from T2 to T1.
~~~

Server phải verify signed notification và đối chiếu Apple current status. Transaction/notification event types không được áp dụng kiểu “event cuối tới thì thắng” nếu event cũ đến muộn.

### 12.9. Gia hạn lỗi không xóa dữ liệu người dùng

Khi Pro tạm mất quyền, có thể khóa export/sync premium theo terms; **không tự xóa bản nháp, tệp, report**. Nếu background tasks tạm dừng, sau recovered phải tiếp tục theo durable checkpoint/idempotency, không nhân upload. Recovery PASS cần evidence store-before/store-after, verified expiry, backend ledger, entitlement/UI và số operation thực.

## 13. iOS: khôi phục qua currentEntitlements và AppStore.sync

### 13.1. Restore gồm ownership và entitlement binding

**Bước 1:** Lấy current verified transactions/eligibility từ StoreKit/Apple.  
**Bước 2:** Backend xác minh transaction/store status, đúng product và owner app account trước khi cấp entitlement.

**Không báo “Restore thành công” nếu chỉ hoàn thành bước 1 mà account binding/verification thất bại.** Restore không tạo giao dịch mua mới; một purchase có thể đã expired/refunded dù history còn.

### 13.2. AppStore.sync nên là hành động có chủ đích

StoreKit 2 có `AppStore.sync()` để đồng bộ lại transactions với App Store trong trường hợp phù hợp. Hàm có thể kích hoạt yêu cầu xác thực Apple Account; **không gọi trong mọi `onAppear` hoặc startup**. Ví dụ cho nút “Khôi phục mua hàng”:

~~~swift
import StoreKit

enum StoreSyncOutcome {
    case synced
    case unavailable
}

func userRequestedStoreSync() async -> StoreSyncOutcome {
    do {
        try await AppStore.sync()
        return .synced
    } catch {
        return .unavailable
    }
}
~~~

`.synced` chỉ có nghĩa sync API hoàn tất; phải tiếp tục query verified `Transaction.currentEntitlements` hoặc StoreKit status phù hợp và **backend reconcile**. Không grant Pro trong nhánh `try await AppStore.sync()` nếu chưa biết quyền.

### 13.3. Restore non-consumable

~~~text
Apple sandbox tester A owns PDF Lifetime transaction T-201.
Backend binds T-201 to user-A.
Action: reinstall app, login user-A.
Expected:
  verified current transaction found;
  backend verifies bundle/product/owner/revocation;
  PDF_LIFETIME restored without new payment;
  repeat restore -> no duplicate grant.
~~~

Nếu T-201 bị refund/revoked, **không cấp PDF_LIFETIME** từ giao dịch cũ. Khi Family Sharing được bật và quyền chia sẻ hợp lệ, áp store semantics/policy riêng, không suy mọi restore phải có cùng original payer.

### 13.4. Restore subscription đang hoạt động

~~~text
Apple sandbox user has Pro Monthly, expiry T2.
App reinstalled, app user-A logs in.
currentEntitlements/subscription status has verified eligible access.
Backend confirms subscription original transaction lineage.
UI displays PRO until verified T2, without checkout.
~~~

Nếu chỉ có **history expired** không có eligible current access, không grant. Trong grace, dùng verified grace/current status theo Apple; `expirationDate` một mình có thể chưa mô tả hết quyền trong trạng thái grace.

### 13.5. Consumable credits cần backend ledger

Consumables đã cấp/tiêu không nhất thiết còn trong currentEntitlements như non-consumable. Nếu app chỉ đọc `currentEntitlements` rồi đặt balance 0, có thể mất credit chưa dùng. Nếu replay transaction để cộng lại, lại double grant. Sau reinstall, fetch credit balance/history bền từ **backend ledger theo app account**, verify new consumable transactions riêng.

### 13.6. Restore dưới account B

~~~text
Store tester A owns T-201, backend T-201 bound user-A.
App user-B logged in on same device.
Expected:
  do not auto-grant PDF_LIFETIME to B;
  do not silently overwrite T-201 ownership;
  offer account selection/transfer flow when policy supports.
~~~

**Family Sharing** nếu product cho phép có semantics ownership khác; test family entitlements riêng. Không tiết lộ email/purchase history của A cho B trong error message.

### 13.7. No active purchase khác network error

~~~text
Store + backend confirm no eligible purchase:
  UI "Không tìm thấy giao dịch đủ điều kiện khôi phục."

Store/network sync unavailable:
  UI "Chưa thể kiểm tra giao dịch. Vui lòng thử lại."
~~~

Không kết luận “chưa mua” khi API lỗi, không ép user checkout lại để sửa một lỗi verification tạm thời.

### 13.8. Refund, expire và family share revoke

Ca restore phải phủ:

- Non-consumable refund → không grant.
- Subscription expired → không grant nếu không có access/grace khác.
- Auto-renew disabled nhưng chưa hết paid period → vẫn grant đến verified expiry.
- Family sharing entitlement bị revoke → recompute quyền.
- `VerificationResult.unverified` → không grant.
- Transaction đã bind account khác → support/transfer policy, không đổi owner tự động.

### 13.9. Crash sau backend commit trước finish

~~~text
Verified transaction T-101 submitted to backend.
Backend persisted entitlement, app dies before finish().
App restarts, receives T-101 again.
Expected:
  backend idempotently returns existing entitlement,
  app finishes transaction after durable processing,
  no duplicate credit, no new checkout.
~~~

Nếu HTTP ACK bị mất dù backend đã commit, retry same transaction identity và đọc backend current state; không giả callback bị mất đồng nghĩa user mất giao dịch.

### 13.10. Restore verification summary

**PASS** chỉ khi thấy: đúng Apple Account/test transaction, current verified status, backend app-account binding, đúng expiry/revocation, UI quyền tương ứng, **không có charge/purchase mới**, duplicate restore không nhân ledger; nếu StoreKit local fake chưa test Apple sandbox server, báo riêng.

## 14. Backend xác minh giao dịch, ledger bền và server notifications

### 14.1. Không cho client tự đặt quyền

Một app có thể bị chỉnh sửa; token/payload có thể bị gửi lại; subscription renewal/refund/revoke có thể diễn ra khi app đóng. Backend nên:

~~~text
Client purchase / RTDN / Apple notification
 -> authenticate app actor or verify notification transport
 -> query/verify authoritative store transaction and state
 -> validate environment, package/bundle, product, ownership
 -> bind to correct app account under explicit policy
 -> atomic verified ledger + entitlement projection
 -> return authorized entitlement to UI
~~~

**Purchase token hoặc Apple transaction từ client không tự cấp quyền cho app account B.** Cần chống replay/transfer trái phép và lưu kết quả đủ bền qua process death.

### 14.2. Hai nguồn có giao thức khác

| Lớp | Google Play | Apple |
| --- | --- | --- |
| Client evidence | Purchase token/product. | Verified StoreKit transaction/signed transaction. |
| Server verification | Google Play Developer API (subscription v2/one-time APIs). | Signed JWS + App Store Server API/status. |
| Store notifications | RTDN qua Cloud Pub/Sub. | App Store Server Notifications V2 signedPayload. |
| Identity | Package, product, purchase token, order/lineage. | Bundle, product, transaction ID, original transaction ID, environment. |
| Subscription | Store state, line item expiry, refund/voided. | Status/renewal info, expiry/grace, revocation. |
| Account correlation | Obfuscated account/profile ID khi dùng. | AppAccountToken khi dùng. |

**Service account credentials/Apple private keys đặt ở server**, không trong APK/IPA. Test transactions phải được phân vùng sandbox/staging, không thể cấp quyền production chỉ vì product ID trùng.

### 14.3. Mô hình ledger và entitlement

~~~text
store_transaction:
  store, environment, store_identity (protected)
  product_id, original_identity?, account_id
  verified_state, verified_expiry_utc, revoked_at_utc
  verification_version, last_verified_at_utc

entitlement:
  account_id, entitlement_type, state
  valid_until_utc, source_lineage, projection_version

processed_store_event:
  store, environment, event_identity, processed_at

credit_ledger:
  account_id, source_purchase_identity, delta, operation_id
~~~

Với **Play subscription**, một purchase token có thể gắn nhiều kỳ; không dùng token làm ID độc nhất **của mỗi renewal** rồi mất history. Với Apple, transaction ID và original transaction ID có chức năng riêng. Consumable credits dùng unique source purchase identity để không cộng trùng.

### 14.4. Transaction DB và idempotency

~~~text
BEGIN DATABASE TRANSACTION
  upsert verified transaction or updated subscription state
  compare current verified lineage/version/expiry
  enforce app-account binding policy
  recompute entitlement from currently valid store sources
  write projection version and processed-event identity
COMMIT
~~~

Nếu server chết **trước** commit, retry làm lại; nếu chết **sau** commit nhưng client mất HTTP ACK, retry cùng store identity trả quyền hiện tại, không double grant. Đối với webhook, không đánh dấu đã xử lý thành công trước durable commit nếu không có phục hồi tương ứng.

### 14.5. Đến sai thứ tự không được ghi lùi quyền

~~~text
Renewal verified -> new expiry T2.
An old payment-failure event for T1 then arrives (T1<T2).
Expected: query current store state and reconcile;
          do not roll PRO backward based on arrival order.
~~~

**Không lấy expiry lớn nhất vô điều kiện**: refund/revocation có thể thu hồi quyền sớm hơn expiry từng được cấp. Recompute theo **authoritative current state**, version và transaction lineage; nếu thiếu dữ liệu, defer/verify lại thay vì ghi đè.

### 14.6. Xử lý RTDN và ASSN V2

~~~text
Receive store event
 -> authenticate transport / verify signed payload
 -> deduplicate event when possible
 -> derive protected transaction/purchase identity
 -> query authoritative current store state
 -> apply account-binding policy
 -> atomic ledger + entitlement update
 -> acknowledge processing / retry transient errors
~~~

RTDN đi qua Pub/Sub, Apple V2 mang JWS signedPayload. **Không tin raw notification chưa xác minh**. Events có thể trùng, trễ, bị replay hoặc không đến; cần query on-demand/periodic reconciliation. Webhook delivery không có bảo đảm exactly-once theo cách ứng dụng có thể tùy tiện giả định.

### 14.7. Hai cửa sổ mất ACK

**Client:**

~~~text
Backend verifies transaction T-101 and commits PRO.
HTTP response to app is lost.
App retries same transaction T-101.
Backend returns existing PRO, no duplicate credit/renewal.
~~~

**Webhook:**

~~~text
Backend commits event E-101 but crashes before delivery ACK.
Provider redelivers E-101.
Backend idempotently checks current state and returns success.
~~~

**Business effect một lần** đến từ transaction/dedup/unique key, không đến từ giả thiết callback chỉ xuất hiện một lần.

### 14.8. Cross-account claim

K-1 hoặc T-101 đã bound user-A; user-B gửi cùng identity:

- Xác thực B nhưng **không tự chuyển ownership** sang B.
- Không trả lộ A, purchase history hay billing PII.
- Nếu app hỗ trợ chuyển/Family Sharing, kiểm tra chính sách riêng.
- Không cấp credits/Pro cho B chỉ vì local store account đang đăng nhập.
- Lưu security audit ở dạng đã giảm định danh.

Store account identity và app account identity có quan hệ cần quản trị; không được ép đồng nhất, cũng không tự coi mọi thiết bị cùng store account có cùng app-user rights.

### 14.9. Backend entitlement API

~~~json
{
  "entitlements": {
    "PRO": {
      "state": "ACTIVE",
      "validUntil": "2026-03-01T00:00:00Z"
    },
    "PDF_LIFETIME": {
      "state": "NO_ACCESS",
      "validUntil": null
    }
  },
  "projectionVersion": 18
}
~~~

Response chỉ là fixture, không đại diện một gói cụ thể đã mua. UI đọc quyền theo session/account, không tự sửa expiry để unlock. Hệ thống phải phân biệt **ACTIVE_GRACE**, **WAITING_FOR_VERIFICATION**, **SUSPENDED**, **REVOKED** nếu feature yêu cầu. Store refunds không nên xóa toàn bộ dữ liệu người dùng; storage retention và entitlement khác nhau.

## 15. Chiến lược kiểm thử: thời gian, trạng thái và bằng chứng

### 15.1. Test pyramid theo nguồn chứng cứ

| Tầng | Công cụ | Chứng minh được | Chưa chứng minh |
| --- | --- | --- | --- |
| Unit domain | Fake clock + immutable store state | Expiry/grace/revoke/cancel/replay. | Store thật sẽ gửi state đó. |
| Repository integration | Fake verifier + DB test | Durable ledger, transaction/idempotency. | API Play/Apple thật. |
| Google Play | License tester / Play Billing Lab | Checkout và subscription states khi công cụ hỗ trợ. | Production bank charge/behavior mọi quốc gia. |
| Xcode StoreKit local | `.storekit`, StoreKitTest | Swift API và simulated purchase/renew/refund. | Apple sandbox server notifications. |
| App Store sandbox/TestFlight | Sandbox Apple Account | Store-managed transaction/eligibility. | Production storefront behavior mọi nơi. |
| Backend store test | Developer API / Apple Server API | Verified state/notification/owner. | Màn hình UI mọi thiết bị. |
| Restore device test | Reinstall/clear data/đổi account | Ownership recovery và UX trên OS cụ thể. | Mọi tổ hợp OS và server outage. |

Không gom những dòng này thành một boolean `billingTestsPassed`.

### 15.2. Fake clock và interval rõ ràng

Đối với domain expiry, sử dụng **UTC instants** và hợp đồng khoảng **[start, end)**:

~~~text
Entitlement validUntil = 2026-03-01T00:00:00Z.
At 2026-02-28T23:59:59Z: ACTIVE.
At 2026-03-01T00:00:00Z: EXPIRED
unless separate verified grace/current access exists.
~~~

Đây là **fixture reducer**, không phải ngày sandbox thực. Subscription có grace thì paid expiry và eligible access end **có thể khác nhau**, phải phân biệt.

### 15.3. Đừng dùng sleep để đoán ngày gia hạn

Anti-pattern:

~~~text
purchase()
sleep(60 seconds)
assert(isPremium)
~~~

Trong unit/integration tests, dùng fake clock, `CompletableDeferred`/continuation hoặc controlled store events để:

1. Assert trạng thái trước callback.
2. Đưa verified event hoặc state vào.
3. Advance fake clock đến expiry boundary.
4. Assert entitlement đúng và không double grant.

Trong sandbox thật, dùng bounded eventual waiting, **ghi tốc độ gia hạn môi trường được cấu hình**, không khẳng định một chu kỳ bằng một số phút bất biến.

### 15.4. Fixture phải độc lập

~~~text
Scenario A: first purchase success.
Scenario B: user cancels checkout.
Scenario C: renewal failure/grace.
Scenario D: refund/revocation.
~~~

Không chạy B ngay sau A trên cùng account rồi đòi BEFORE=NO_ACCESS khi A còn owned. Dùng account sạch, StoreKit transaction reset hoặc Play test state chuẩn đã xác minh. Ghi rõ cách tạo precondition.

### 15.5. Fake verifier khác store API

Mock `verify(token)=ACTIVE` chứng minh reducer hoạt động **với input ACTIVE**, không chứng minh store chấp nhận token. API integration phải dùng **token/transaction test hợp lệ**, xác minh app/package/bundle, store environment, account binding và current expiry; record **error class**, không public raw token/JWS.

### 15.6. Paywall và UX

- Hiển thị localized price, period, intro offer và điều kiện từ store.
- Chỉ mở checkout theo **explicit user action**.
- Chặn concurrent duplicate purchase.
- Có UI **PENDING, VERIFYING, ACTIVE, CANCELLED, ERROR, RESTORE_RETRY, NO_ACTIVE_PURCHASE**.
- Không lạc quan bật premium trước verification.
- Restore không tạo mua mới.
- Text scalable/VoiceOver/TalkBack, không cắt điều kiện giá.
- Ở billing hold/grace, hiển thị đúng quyền và hướng dẫn payment recovery khi áp dụng.

### 15.7. Mẫu test report

~~~text
Test ID:
Platform, OS, app build, billing SDK version:
Store environment + test account:
Product/base plan/offer and storefront:
Backend staging and account binding:
Before store state/expiry:
Test action / simulation control:
SDK result and transaction identity (redacted):
Server verified state/notification:
Expected entitlement/UI:
Actual entitlement/UI:
Evidence link (redacted):
PASS / FAIL / NOT RUN:
Unverified layers:
~~~

**PASS chỉ khi Actual có evidence khớp Expected**. NOT RUN không phải FAIL nhưng không được đưa vào số lượng ca “đã xác minh”.

## 16. Biến trạng thái mua/thuê bao thành kiểm thử có expected rõ

### 16.1. Một state machine miền, không phải SDK enum

~~~mermaid
stateDiagram-v2
    [*] --> NoAccess
    NoAccess --> Checkout: User buys
    Checkout --> Pending: Store pending
    Checkout --> Cancelled: User cancels
    Checkout --> Verify: Purchased result
    Pending --> Verify: Store approves later
    Verify --> Active: Verified + bound
    Verify --> Waiting: Verification unavailable
    Verify --> Rejected: Invalid / wrong owner
    Active --> Grace: Failed renewal + eligible grace
    Active --> Suspended: No access / hold
    Active --> Active: Verified renewal extends expiry
    Active --> Expired: Paid access ends
    Grace --> Active: Payment recovered
    Grace --> Suspended: Grace ends without recovery
    Suspended --> Active: Verified recovery
    Active --> Revoked: Refund / revocation
    Waiting --> Verify: Retry / reconcile
    Expired --> Active: New verified purchase
    Cancelled --> NoAccess: If no other source
~~~

Đây là **mô hình khái niệm**. Một user có thể đồng thời có non-consumable và subscription; cancel checkout mới **không thu hồi** entitlement từ purchase trước. Play và Apple có taxonomy khác nhau, cần mapping cụ thể.

### 16.2. Bảng tình huống không được cấp quyền vội

| Input | Có thể grant Pro trực tiếp? | Lý do |
| --- | --- | --- |
| Play `BillingResult.OK` nhưng `PENDING` | Không | Store chưa hoàn tất purchase. |
| Play `PURCHASED` nhưng backend verify 503 | Không ngay | Chưa có verified state/owner trong server. |
| Play `ITEM_ALREADY_OWNED` | Không từ response code | Reconcile ownership hiện có. |
| Apple `.success(.unverified)` | Không | VerificationResult thất bại. |
| Apple `.pending` | Không | Chờ approval/settlement. |
| `AppStore.sync()` hoàn tất | Không từ sync alone | Chưa biết có active entitlement nào. |
| Tắt auto-renew nhưng paid period còn | Tiếp tục quyền cũ | Không phải purchase mới. |
| Renewal failed và có verified grace | Có theo grace policy | Store vẫn cho phép access có thời hạn. |
| Billing retry nhưng không còn access | Không | Retry không phải entitlement tự động. |
| Refund/revoked | Không từ giao dịch bị revoke | Recompute các nguồn quyền còn hợp lệ. |
| Restore transaction T-101 lần thứ hai | Không cộng thêm | Idempotent sync. |
| User-B nộp transaction bound user-A | Không cho B | Account ownership policy. |

### 16.3. Phân loại error theo UX

| Trường hợp | Domain state | UX |
| --- | --- | --- |
| User cancels | `CANCELLED` | Giữ paywall; không báo đã trừ tiền. |
| Payment pending | `PENDING` | Đang xử lý, chờ xác nhận. |
| Unsupported product/offer | `CONFIGURATION_ERROR` | Không fake SKU/price. |
| Store/backend 503 | `VERIFY_RETRYABLE` | Retry bounded; không yêu cầu thanh toán lại ngay. |
| Signed verification invalid | `UNVERIFIED` | Không grant, ghi category an toàn. |
| Token already bound A | `OWNER_MISMATCH` | Cho chọn tài khoản hoặc support theo policy. |
| Subscription in grace | `ACTIVE_GRACE` | Pro theo verified grace; có payment guidance. |
| Billing hold/expired | `NO_ACCESS` | Giới hạn premium, giữ user data. |
| Refund/revoked | `REVOKED` | Recompute/cập nhật entitlement. |
| Restore no active purchase | `NO_ACTIVE_PURCHASE` | Thông điệp trung tính, không coi network error. |

### 16.4. False positive và false negative

**False positive:** Cấp Pro khi pending/invalid/refunded/expired hoặc dưới account sai. Đây là rủi ro **quyền lợi, tài chính và bảo mật**.

**False negative:** Người dùng mua hợp lệ nhưng mất callback/backend 503, còn paid period/grace, hoặc restore không đồng bộ. Đây là lỗi **quyền lợi khách hàng**. Test suite phải phát hiện cả hai chiều.

### 16.5. Điều kiện PASS cho renewal recovery

1. Trước lỗi có verified subscription, expiry T1.
2. Công cụ/store có evidence renewal failure/retry/grace/hold theo fixture.
3. Backend chiếu quyền đúng khi payment chưa phục hồi.
4. Store xác minh recovered và expiry mới T2.
5. Backend cập nhật lineage/entitlement T2 **không double grant**.
6. UI Pro xuất hiện đúng app account.
7. Old notifications/callbacks không ghi lùi trạng thái.

Nếu mới làm bước 3 với fake input và chưa tạo store event bước 2/4, kết luận phải là **DOMAIN TEST PASS, STORE RECOVERY NOT RUN**.

## 17. Ma trận 64 ca kiểm thử P01–P64

**Đây là danh sách ca cần chạy, không phải biên bản đã chạy.** Mỗi ca phải có **store environment, app account, product/base plan/offer, before-state, event source, actual store/API result, entitlement/UI và evidence**. Các ca “failed” hoặc “refund” không tự kế thừa subscription đã được mua ở ca trước, trừ khi mô tả precondition rõ.

### 17.1. P01–P08: Google Play mua lần đầu

| ID | Input/thao tác | Expected |
| --- | --- | --- |
| **P01** | License tester A, SKU Pro Monthly hợp lệ, mua thành công. | Purchase PURCHASED → server verified → PRO active tới expiry; acknowledge đúng. |
| **P02** | User hủy checkout. | Không tạo grant mới; không báo payment success. |
| **P03** | Test card/checkout declined theo công cụ hỗ trợ. | Không cấp Pro; phân loại declined với service error. |
| **P04** | Billing service/network không sẵn. | Retry/fallback có giới hạn, không tạo fake purchase. |
| **P05** | Product/base plan/offer không được trả về/không eligible. | Paywall không hardcode checkout trái catalog. |
| **P06** | Purchase PENDING theo test flow. | UI pending, NO_ACCESS; không acknowledge như PURCHASED. |
| **P07** | Pending chuyển sang PURCHASED sau app restart. | Query/RTDN + backend verify rồi mới grant; không bỏ giao dịch. |
| **P08** | User bấm mua hai lần/callback PURCHASED trùng. | Một ledger grant, một entitlement; UI không tạo hai flow. |

### 17.2. P09–P16: Play acknowledgement, consumable và gia hạn

| ID | Input/thao tác | Expected |
| --- | --- | --- |
| **P09** | Verified non-consumable chưa acknowledge. | Ack đúng contract; không consume nhầm. |
| **P10** | App chết giữa backend verification và ack. | Resume ack/reconcile, không nhân purchase. |
| **P11** | Verified consumable C-1 được xử lý. | Credit +1 một lần, consume đúng; repeated callback +0. |
| **P12** | Purchase C-2 mới sau C-1 đã consume. | Credit mới +1 nếu verified; không cấm mua lại hợp lệ. |
| **P13** | Pro subscription được store renewal, expiry T2>T1. | Backend dùng verified T2, không cộng tháng đoán. |
| **P14** | Play renewal thất bại, grace được store xác nhận. | Entitlement ACTIVE_GRACE theo verified eligibility. |
| **P15** | Billing retry/hold và không còn quyền hiện hành. | Suspend premium, giữ user data. |
| **P16** | Payment recovery sau hold/retry, store verified kỳ mới. | Restore Pro đúng expiry, không checkout trùng. |

### 17.3. P17–P24: Play cancel, revoke, restore và token ownership

| ID | Input/thao tác | Expected |
| --- | --- | --- |
| **P17** | User tắt auto-renew trước paid expiry T1. | Pro vẫn active đến T1 khi store eligible. |
| **P18** | Subscription hết hạn không renewal/grace. | PRO NO_ACCESS; không xóa báo cáo user. |
| **P19** | Store refund/revoke/voided purchase. | Verified entitlement recalculated; không grant từ cached token. |
| **P20** | Reinstall, cùng Play account và app user-A. | Query/reconcile khôi phục đúng quyền, không mua mới. |
| **P21** | Reinstall, cùng store account nhưng app user-B. | Không chuyển token bound A sang B. |
| **P22** | Restore khi Play/backend offline. | VERIFY_UNAVAILABLE; không giả “chưa mua” hoặc grant bừa. |
| **P23** | Restore consumed credit C-1. | Credit balance lấy từ backend ledger; không cộng C-1 lần hai. |
| **P24** | RTDN renewal cũ đến sau current expiry mới. | Requery current state; không ghi lùi expiry. |

### 17.4. P25–P32: Xcode StoreKit Testing local

| ID | Input/thao tác | Expected |
| --- | --- | --- |
| **P25** | `.storekit` cấu hình đúng SKU Pro. | Product query trả catalog, giá/offer từ test config. |
| **P26** | Local purchase `.success(.verified)`. | Domain/temporary verifier xử lý, finish đúng; không gọi là Apple sandbox server PASS. |
| **P27** | Local purchase `.userCancelled`. | Không cấp mới; paywall giữ trạng thái. |
| **P28** | Local purchase `.pending` nếu tool hỗ trợ. | Chưa grant; chờ verified transaction. |
| **P29** | Adapter nhận `.unverified` trong unit/local test. | Reject, không bật Pro. |
| **P30** | Local simulated renewal báo expiry T2. | Entitlement projection tới T2; không hardcode sandbox minutes. |
| **P31** | Simulated refund/revocation. | Current entitlement bị recompute/revoke. |
| **P32** | App chết sau verified transaction trước finish. | On restart xử lý lại idempotent và finish hợp lệ. |

### 17.5. P33–P40: App Store sandbox/TestFlight và gia hạn

| ID | Input/thao tác | Expected |
| --- | --- | --- |
| **P33** | Sandbox Apple Account mua Pro Monthly trong app cấu hình đúng. | Verified StoreKit transaction + server sandbox verification + PRO active. |
| **P34** | TestFlight build thực hiện IAP sandbox. | Không thu tiền thật; UI/store/backend staging đúng môi trường. |
| **P35** | Sandbox product không available/offer không eligible. | Fallback paywall, không đặt giá/offer giả. |
| **P36** | Sandbox auto-renew thành công, expiry T2>T1. | Verified renewal info/JWS + ledger, PRO tới T2. |
| **P37** | Simulated Apple payment failure và verified grace. | PRO theo grace eligibility; có đúng lỗi/time evidence. |
| **P38** | Billing retry nhưng không còn eligible current access. | Không tự cho Pro; chưa recovered. |
| **P39** | Sandbox payment recovered, signed renewal kỳ mới. | PRO restored với verified expiry; old failure event không rollback. |
| **P40** | Sandbox subscription dừng gia hạn do test history/rate. | Báo đúng test-account limitation, không suy production behavior. |

### 17.6. P41–P48: Apple restore và trạng thái sở hữu

| ID | Input/thao tác | Expected |
| --- | --- | --- |
| **P41** | Reinstall app, same sandbox account, non-consumable T-201. | currentEntitlements/backend restore PDF_LIFETIME. |
| **P42** | Restore active subscription Pro. | PRO tới expiry được xác minh, không mua mới. |
| **P43** | User bấm Restore, `AppStore.sync()` hoàn tất nhưng không có entitlement. | NO_ACTIVE_PURCHASE, không báo Pro granted. |
| **P44** | Sync thất bại do network/account. | VERIFY_UNAVAILABLE, không giả chưa mua. |
| **P45** | Consumable credits sau reinstall. | Dùng backend ledger, không tạo credits từ lịch sử đã consume. |
| **P46** | Non-consumable đã refunded/revoked. | Không restore quyền bị revoke. |
| **P47** | Store transaction bound user-A, app logged in user-B. | Không chuyển quyền cho B nếu không có policy transfer/family hợp lệ. |
| **P48** | Family Sharing entitlement được cho phép rồi bị revoke. | Cấp/thu hồi đúng verified sharing state nếu feature hỗ trợ. |

### 17.7. P49–P56: backend security, idempotency và race

| ID | Input/thao tác | Expected |
| --- | --- | --- |
| **P49** | Client gửi forged `isPremium=true` không có verified store transaction. | Server từ chối, NO_ACCESS. |
| **P50** | Play token/JWS sai package/bundle/environment. | Rejected, không cross-grant staging/production. |
| **P51** | Cùng token K-1 hoặc transaction T-101 verify hai lần. | Một purchase/grant/credit effect. |
| **P52** | Backend commit xong nhưng HTTP response mất, client retry. | Readback current entitlement, không duplicate. |
| **P53** | Webhook commit xong nhưng ACK mất, provider redelivers. | Idempotent no-op/reconciliation. |
| **P54** | Old hold/failed notification đến sau recovered renewal. | Verify current store status, không ghi lùi. |
| **P55** | user-A logout và user-B login trước verification callback A. | Không render/cache/cấp quyền A cho B. |
| **P56** | Một token đã bound user-A bị user-B claim. | Owner mismatch/transfer policy, không silent overwrite. |

### 17.8. P57–P64: UI, bảo mật, test evidence và vận hành

| ID | Input/thao tác | Expected |
| --- | --- | --- |
| **P57** | Paywall có localized price/trial/period. | Text khớp eligible store product, accessibility đúng. |
| **P58** | User có Pro từ nguồn khác rồi cancel checkout mới. | Giữ entitlement trước, không reset về NO_ACCESS. |
| **P59** | Backend 503 trong restore, UI offline. | Không bắt trả tiền lại; retry bounded và thông điệp đúng. |
| **P60** | Subscription hết Pro trong khi user đang soạn bản nháp. | Giữ dữ liệu, chỉ khóa premium feature theo policy. |
| **P61** | Crash report chứa raw purchase token/JWS/account email. | Security review FAIL, loại secrets khỏi log. |
| **P62** | Sandbox purchase vô tình gửi production entitlement database. | Block theo environment; test không làm thay production. |
| **P63** | Unit fake tests PASS nhưng chưa chạy Apple sandbox/Play device. | Report nêu UNIT PASS, STORE/DEVICE NOT RUN. |
| **P64** | Release readiness review với refund/recovery/restore/security evidence. | Chỉ kết luận tầng đã thực thử; blockers ghi rõ. |

### 17.9. Test report mẫu P55: callback cũ sau đổi tài khoản

~~~text
Test ID: P55
Layer: coordinator integration + backend account policy
Fixture: user-A bound to transaction T-101, user-B is separate
Start: session A generation=8
Action:
  app submits T-101 verification, backend response delayed
  A logs out, B logs in -> generation=9
  delayed verified success under A returns
Expected:
  no Pro grant/render in B UI
  no T-101 rebound to B
  no A transaction in B cache
  stale callback ignored
Actual: ...
Evidence: redacted event trace/ledger owner/UI
Result: PASS / FAIL / NOT RUN
~~~

Đây là **mẫu Expected chưa có Actual**, không phải bằng chứng đã chạy. Fake test có thể chứng minh guard generation; backend store verification cần test riêng để kết luận ownership an toàn.

### 17.10. Ưu tiên chạy

Khi giới hạn thiết bị/tài khoản, ưu tiên **P01–P08** (mua cơ bản), **P13–P19** và **P36–P40** (renewal/grace/hold/recover), **P20–P23/P41–P47** (restore), **P49–P56** (server verification/account races), cùng **P61–P64** (privacy/release evidence). Không bỏ qua consumables nếu ứng dụng thật bán credits.

## 18. Bài thực hành FieldNotes Pro: mua, gia hạn lỗi và khôi phục

### 18.1. Bộ dữ liệu giả và giới hạn

| Thành phần | Giá trị | Vai trò |
| --- | --- | --- |
| App user **A** | `user-A`, workspace W-1 | Người mua Pro trong bài tập. |
| App user **B** | `user-B`, workspace W-2 | Không được nhận Pro của A. |
| Product Pro Monthly | `fieldnotes_pro_monthly` | Auto-renewing subscription. |
| Product PDF Lifetime | `fieldnotes_pdf_lifetime` | Non-consumable. |
| Product Export Credit | `fieldnotes_export_credit` | Consumable, +1 credit khi verified. |
| Android purchase token | `K-101` | **Opaque test symbol**, không là token Play thật. |
| Apple transaction | `T-101` | Test transaction symbol. |
| Apple original transaction | `OT-100` | Subscription lineage giả. |
| Initial expiry | `T1` | Verified expiry của kỳ ban đầu. |
| Next renewal expiry | `T2`, với `T2 > T1` | Store-provided expiry sau gia hạn hợp lệ. |
| Credits | 0 lúc bắt đầu | Chỉ tăng khi consumable verified. |
| Backend | Staging store verifier + entitlement ledger | Không dùng production DB. |

**T1/T2 là mốc logic**, không áp một khoảng phút cố định. Những tình huống Play và Apple **độc lập**; token K-101 không bao giờ được đem verify như Apple transaction T-101. **Mỗi nhánh bắt đầu bằng before-state riêng**, không lấy expired/refunded state từ nhánh trước trừ khi nêu rõ.

### 18.2. Phần A — Khởi tạo test account và catalog

Chuẩn bị hai cấu hình test:

**Android Google Play**

~~~text
Store environment: Play license testing
Play tester account: play-test-A
App account: user-A
Product: Pro Monthly with eligible base plan/offer
Backend: staging + Play Developer API
Before: PRO = NO_ACCESS
~~~

**iOS StoreKit local hoặc Apple sandbox** (ghi rõ cái nào):

~~~text
Store environment: Xcode StoreKit local OR Apple sandbox
Store account: apple-sandbox-A if using Apple sandbox
App account: user-A
Product: Pro Monthly, subscription group
Backend: test verifier OR Apple sandbox API, accordingly
Before: PRO = NO_ACCESS
~~~

Không giả **một sandbox account sử dụng được trên hai store**. Nộp bằng chứng catalog/offer metadata và môi trường, không đưa credentials/tokens thật vào bài.

### 18.3. Phần B — Mua thành công

Tại Android, simulated `PURCHASED K-101`; tại iOS, simulated verified transaction `T-101`. Với cả hai:

1. UI hiển thị giá/terms do store cung cấp.
2. User chủ động mua, không có duplicate flow.
3. Backend xác minh giao dịch theo **đúng hệ**.
4. Bind với user-A.
5. PRO trở thành `ACTIVE_UNTIL(T1)`.
6. Acknowledge/finish theo hợp đồng store sau durable handling.
7. App restart vẫn thấy đúng Pro.

**Bài nộp B:** event sequence và evidence rằng entitlement đến từ **verification** chứ không từ local boolean.

### 18.4. Phần C — Cancelled, pending và invalid

Ba fixture tách rời:

| Fixture | Dữ liệu | Kỳ vọng |
| --- | --- | --- |
| **C1 — Cancel** | User bấm cancel trước giao dịch mới, no previous Pro. | NO_ACCESS, không grant. |
| **C2 — Pending** | Store trả PENDING, approval chưa đến. | NO_ACCESS, UI pending; sau approval thì verify rồi mới grant. |
| **C3 — Invalid verification** | Client đưa token/JWS không hợp lệ hoặc sai environment. | Backend reject, NO_ACCESS, không tạo ledger paid. |

Không gọi một purchase `PENDING` là “đã trả tiền”. Nếu C1 có existing Pro từ kỳ trước, quyền đó **không nên mất**—đó là test biến thể khác.

### 18.5. Phần D — Gia hạn thành công

~~~text
Start: PRO ACTIVE_UNTIL(T1) under user-A.
Store sends verified renewal with expiry T2 > T1.
Expected:
  backend records renewal/updated lineage exactly once;
  PRO ACTIVE_UNTIL(T2);
  UI remains active, no new checkout;
  duplicate renewal event -> same state, no extra month.
~~~

Test trên **Play license tester/Billing Lab** nếu hỗ trợ, **StoreKit local** hoặc **Apple sandbox** tùy setup; ghi rõ source và clock configuration.

### 18.6. Phần E — Gia hạn lỗi có grace

Fixture E riêng:

~~~text
Before: PRO ACTIVE, expiry T1.
Store reports renewal failed and verified grace eligibility.
Expected:
  ACTIVE_GRACE while eligible;
  premium features remain available as policy permits;
  UI signals billing issue without fake charge;
  backend does not extend expiry by guessed month.
~~~

**Nếu test environment không hỗ trợ tạo grace**, chạy fake reducer event và ghi **STORE GRACE TEST NOT RUN**; không đổi tên ca sang “sandbox PASS”.

### 18.7. Phần F — Hold/expired, sau đó recovered

Fixture F:

~~~text
Store reports no eligible access after failed renewal.
Backend -> SUSPENDED or NO_ACCESS, not permanent delete.
User can access their existing non-premium data.
Store later verifies successful recovery, expiry T2.
Backend -> ACTIVE_UNTIL(T2) for user-A.
Old failed-renewal event arrives after recovery:
  current verified state must remain ACTIVE to T2.
~~~

**Bài nộp F:** before/after evidence, event ordering and server API state. Không đơn thuần click “Retry” rồi tự bật Pro mà không có verified recovered transaction.

### 18.8. Phần G — Cancel auto-renew

~~~text
Auto-renew OFF at T0, with T0<T1.
Current paid/grace eligible access until T1.
Expected:
  Pro remains active through T1 as allowed;
  UI shows renewal disabled (not “refund”);
  if no later eligible access at T1 -> NO_ACCESS.
~~~

Nhận xét vì sao **cancel auto-renew khác charge failure, refund và expiration**.

### 18.9. Phần H — Restore trên hai nền tảng

**H1 — Google Play:** reinstall app, cùng store tester/cùng user-A. Query owned purchases, backend verify, PRO restored nếu eligible; không launch checkout mới.

**H2 — Apple sandbox:** reinstall hoặc đổi thiết bị test, cùng sandbox ownership/cùng user-A. `currentEntitlements` và user-requested `AppStore.sync()` khi cần, backend verify, PRO restored nếu eligible; không tạo giao dịch mới.

**H3 — Apple PDF Lifetime:** non-consumable T-201 restore, không tạo lifetime grant thêm hai lần.

**H4 — Consumable:** sau reinstall, credit balance dựa ledger backend, không cộng lại C-1 đã consume.

**Bài nộp H:** với mỗi ca phải ghi **store environment và app account**, số transactions mới (expected 0) và entitlement sau restore.

### 18.10. Phần I — Account switch và cross-claim

~~~text
T0: K-101 / T-101 is verified and bound to user-A.
T1: User-A logs out; user-B logs in.
T2: Device queries same store-owned transaction.
T3: User-B attempts claim/restore.
Expected: user-B is not granted PRO automatically.
~~~

Nếu product hỗ trợ family/transfer, định nghĩa **policy + verified evidence riêng**; không lẫn với restore chung. Test backend phải có assertion **transaction owner không đổi** và UI B không hiện Pro trong bất kỳ frame nào.

### 18.11. Phần J — Crash và mất ACK

Hai ca độc lập:

**J1 — Client POST verification lost ACK:** backend đã commit rồi response mất; retry cùng K-101/T-101 trả entitlement hiện có, **không double grant**.

**J2 — Store notification lost ACK:** backend commit event E-1 rồi process chết; webhook redeliver; entitlement unchanged trừ verified current store status khác.

Thêm ca **app death sau purchase trước acknowledge/finish** và kiểm tra recovery. Báo một test fake replay không tự chứng minh Play/Apple webhook delivery thực.

### 18.12. Worksheet người học

~~~text
Environment:
Store account / app user:
Product/base plan/offer:

B — Purchase succeeded -> PRO state: ...
C1 — Cancel -> ...
C2 — Pending -> ...
C3 — Invalid verification -> ...
D — Renewal T2>T1 -> ...
E — Verified grace -> ...
F — No access then recovered -> ...
G — Auto-renew OFF before T1 -> ...
H1 — Play restore -> ...
H2 — Apple restore -> ...
H3 — PDF Lifetime restore -> ...
H4 — Consumable ledger -> ...
I — user-B tries to claim user-A purchase -> ...
J1 — Backend ACK lost -> ...
J2 — Webhook ACK lost -> ...

What must be stored durably? ...
Which source authorizes PRO? ...
How is refund/revocation checked? ...
Which store tests are NOT RUN? ...
~~~

### 18.13. Tự đối chiếu đáp án cho fixture

- **B:** Verified transaction + owner A → `ACTIVE_UNTIL(T1)`, ack/finish theo store protocol.
- **C1/C2/C3:** Không có verified new entitlement → NO_ACCESS/pending tương ứng.
- **D:** Verified renewal expiry T2 → quyền tới T2, duplicate event không cộng thêm.
- **E:** Grace store-verified → quyền theo grace policy, không giả renewal success.
- **F:** Hold/expired không eligible → tạm suspend; recovered verified → active T2; event lỗi cũ không ghi lùi.
- **G:** Cancel auto-renew → quyền paid period còn đến T1, không tự thu hồi trước.
- **H:** Restore không mua mới; non-consumable/idempotent và consumable ledger được phân biệt.
- **I:** B không tự hưởng mua của A.
- **J:** Retry nhận durable state, không tạo side effect lần hai.

**Đây là lời giải thiết kế cho fixture giả**, không là chứng cứ đã chạy Google Play/Apple sandbox. Ca chưa thao tác trên store phải ghi NOT RUN, không thay bằng kết quả mong đợi.

## 19. Ví dụ kiểm thử tự động cho entitlement và idempotency

### 19.1. Tách reducer khỏi SDK để test ổn định

Luồng:

~~~text
Play Billing / StoreKit / Server API
  -> StoreSpecificAdapter
  -> VerifiedStoreSnapshot (validated, owner-bound)
  -> PureEntitlementReducer
  -> DurableLedger/Projection
  -> UI
~~~

**VerifiedStoreSnapshot chỉ được tạo bởi verifier/adapter tin cậy**. Không để client JSON bất kỳ tự gán `verified=true` rồi đưa thẳng vào reducer.

### 19.2. Kotlin: reducer cho một subscription Pro

~~~kotlin
import java.time.Instant

sealed interface VerifiedSubscriptionSnapshot {
    data class Active(val expiry: Instant) :
        VerifiedSubscriptionSnapshot
    data class Grace(val eligibleUntil: Instant) :
        VerifiedSubscriptionSnapshot
    data object NoAccess : VerifiedSubscriptionSnapshot
    data object Revoked : VerifiedSubscriptionSnapshot
}

enum class ProAccess {
    ACTIVE, GRACE, NO_ACCESS
}

fun projectPro(
    snapshot: VerifiedSubscriptionSnapshot,
    now: Instant
): ProAccess = when (snapshot) {
    is VerifiedSubscriptionSnapshot.Active ->
        if (now.isBefore(snapshot.expiry)) ProAccess.ACTIVE
        else ProAccess.NO_ACCESS
    is VerifiedSubscriptionSnapshot.Grace ->
        if (now.isBefore(snapshot.eligibleUntil)) ProAccess.GRACE
        else ProAccess.NO_ACCESS
    VerifiedSubscriptionSnapshot.NoAccess,
    VerifiedSubscriptionSnapshot.Revoked ->
        ProAccess.NO_ACCESS
}
~~~

**Đây là reducer của một nguồn subscription riêng**, chưa kết hợp PDF Lifetime, Family Sharing hoặc các sản phẩm khác. `expiry` và `eligibleUntil` phải đến từ **verified store status/approved backend projection**, không từ device clock hay client purchase callback. Production cần clock skew/authorization policy và server-side enforcement.

### 19.3. Kotlin JUnit: expiry boundary và grace

~~~kotlin
import java.time.Instant
import org.junit.Assert.assertEquals
import org.junit.Test

class EntitlementReducerTest {
    private val t1 = Instant.parse("2026-03-01T00:00:00Z")

    @Test
    fun activeBeforeExpiry() {
        assertEquals(
            ProAccess.ACTIVE,
            projectPro(
                VerifiedSubscriptionSnapshot.Active(t1),
                Instant.parse("2026-02-28T23:59:59Z")
            )
        )
    }

    @Test
    fun expiresExactlyAtExclusiveBoundary() {
        assertEquals(
            ProAccess.NO_ACCESS,
            projectPro(
                VerifiedSubscriptionSnapshot.Active(t1),
                t1
            )
        )
    }

    @Test
    fun graceOnlyBeforeEligibleUntil() {
        assertEquals(
            ProAccess.GRACE,
            projectPro(
                VerifiedSubscriptionSnapshot.Grace(t1),
                Instant.parse("2026-02-28T23:59:59Z")
            )
        )
        assertEquals(
            ProAccess.NO_ACCESS,
            projectPro(
                VerifiedSubscriptionSnapshot.Grace(t1),
                t1
            )
        )
    }

    @Test
    fun revokedNeverGrantsSubscriptionSlice() {
        assertEquals(
            ProAccess.NO_ACCESS,
            projectPro(
                VerifiedSubscriptionSnapshot.Revoked,
                t1
            )
        )
    }
}
~~~

`java.time` trong Android có **API/desugaring requirements tùy minSdk**, nhưng đoạn trên là pure-JVM unit test minh họa, chưa chạy trong dự án. Những test này **không chứng minh Play grace period tồn tại**; chúng chứng minh reducer xử lý **input Grace được giả định đã verified**.

### 19.4. Kotlin: consumable grant exactly once

~~~kotlin
data class CreditLedger(
    val processedPurchaseIds: Set<String>,
    val balance: Int
)

fun applyVerifiedCreditPurchase(
    ledger: CreditLedger,
    purchaseIdentity: String
): CreditLedger {
    if (purchaseIdentity in ledger.processedPurchaseIds) {
        return ledger
    }
    return ledger.copy(
        processedPurchaseIds =
            ledger.processedPurchaseIds + purchaseIdentity,
        balance = ledger.balance + 1
    )
}
~~~

Test:

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class CreditLedgerTest {
    @Test
    fun replayDoesNotDoubleGrant() {
        val start = CreditLedger(emptySet(), 0)
        val first = applyVerifiedCreditPurchase(start, "C-1")
        val replay = applyVerifiedCreditPurchase(first, "C-1")
        val second = applyVerifiedCreditPurchase(replay, "C-2")
        assertEquals(1, first.balance)
        assertEquals(1, replay.balance)
        assertEquals(2, second.balance)
    }
}
~~~

Trong production, `Set<String>` chỉ là mô hình; phải lưu **unique purchase identity và credit balance trong một database transaction**, chống concurrent writers và rollback giữa grant/consume. Không dùng một token subscription duy nhất làm purchase ID cho từng kỳ renewal.

### 19.5. Swift: reducer tương đương

~~~swift
import Foundation

enum VerifiedSubscription {
    case active(until: Date)
    case grace(until: Date)
    case noAccess
    case revoked
}

enum ProState: Equatable {
    case active
    case grace
    case noAccess
}

func proState(
    from snapshot: VerifiedSubscription,
    at now: Date
) -> ProState {
    switch snapshot {
    case .active(let end):
        return now < end ? .active : .noAccess
    case .grace(let end):
        return now < end ? .grace : .noAccess
    case .noAccess, .revoked:
        return .noAccess
    }
}
~~~

### 19.6. XCTest: không grant tại expiry

~~~swift
import XCTest
import Foundation

final class ProStateTests: XCTestCase {
    func testPaidPeriodEndsAtExclusiveBoundary() {
        let end = Date(timeIntervalSince1970: 1_800_000_000)
        XCTAssertEqual(
            proState(from: .active(until: end), at: end),
            .noAccess
        )
    }

    func testGraceIsSeparateFromBillingRetryLabel() {
        let end = Date(timeIntervalSince1970: 1_800_000_000)
        XCTAssertEqual(
            proState(
                from: .grace(until: end),
                at: end.addingTimeInterval(-1)
            ),
            .grace
        )
        XCTAssertEqual(
            proState(from: .noAccess, at: end),
            .noAccess
        )
    }
}
~~~

**Đây là XCTest cho domain logic**, không dùng `SKTestSession` hay Apple Sandbox, nên báo **UNIT PASS nếu đã chạy**, không ghi sandbox renewal PASS.

### 19.7. Deterministic late-response test

~~~text
Arrange:
  app account A, generation 14;
  transaction T-101 from StoreKit or purchase K-101 from Play;
  fake backend holds verification response.

Act:
  A logs out, B logs in -> generation 15;
  fake backend releases verified entitlement for A.

Assert:
  no Pro rendered for B;
  no T-101/K-101 bound or copied to B;
  backend A projection remains correct;
  stale callback ignored.
~~~

Dùng Kotlin `CompletableDeferred` hoặc Swift checked continuation/fake async barrier để kiểm soát thứ tự. **Hủy request có thể không ngăn callback**, nên phải so generation/owner trước UI commit.

### 19.8. Backend contract test cho replay và môi trường

~~~text
1. Submit valid Play test token K-101 under user-A:
     expected VERIFIED, A gets PRO.
2. Repeat same token under A:
     expected idempotent state, no second grant.
3. Submit K-101 under B:
     expected owner mismatch, B does not get PRO.
4. Submit Apple sandbox T-101 to Play verifier:
     expected reject wrong store/environment.
5. Submit unverified/tampered signed payload:
     expected reject; no entitlement.
6. Revoke/refund verified transaction:
     expected current access recomputed.
7. Replay old renewal event after newer verified state:
     expected no rollback unless current store actually revoked.
~~~

Backend tests phải dùng **authenticated test actors**, không gửi `actorId=A` từ client để server tin. Store-specific test fixtures phải được verify qua correct endpoints hoặc fake verifier **chỉ rõ trong test**, không trộn evidence.

### 19.9. Test log không được chứa bí mật

~~~text
Safe:
  event=iap_reconcile
  platform=APPLE
  result=ACTIVE_GRACE
  environment=SANDBOX
  source=SERVER_NOTIFICATION
  eventTrace=opaque-non-secret

Unsafe:
  purchaseToken=complete-live-token
  signedTransactionJWS=complete-signed-payload
  appStorePrivateKey=...
  customerEmail=...
~~~

Ngay cả “mã giao dịch test” cũng cần được giảm định danh nếu nó liên kết người dùng thật trong system khác. App analytics không phải nguồn xác minh quyền.

### 19.10. Giới hạn của toàn bộ ví dụ code

Code trong mục 19 **chưa được build hoặc chạy**; không kiểm chứng API StoreKit/Play SDK thực, receipt signature, production Play Billing Library hoặc App Store Connect config. Nó minh họa cách **tách logic đã verified ra khỏi SDK** để test có tính quyết định. Thiết lập test environment, schema/transactions, real-device và API contract phải được chạy riêng trước phát hành.

## 20. Checklist nghiệm thu, chẩn đoán và vận hành billing

### 20.1. Sản phẩm, paywall và cấu hình

- [ ] Store products, base plans, subscription groups và offers được định nghĩa rõ cho từng nền tảng.
- [ ] Product IDs trong app/trình kiểm thử khớp store catalog.
- [ ] Giá, currency, billing period, trial/intro offer được lấy từ store và hiển thị điều kiện đúng.
- [ ] App không ép eligible offer không dành cho account/tester.
- [ ] Paywall có fallback khi product details unavailable.
- [ ] Không tự tạo quyền premium từ một nút hoặc product ID gửi bởi client.
- [ ] UX phân biệt purchase, cancel, pending, verification retry, restore và active subscription.
- [ ] Nút mua chặn concurrent duplicate flows và vẫn hoạt động sau Activity/scene recreation.
- [ ] Terms/auto-renew/cancel instructions được đối chiếu chính sách store hiện hành.

### 20.2. Google Play

- [ ] Play Console app package/signing và license testers/test tracks phù hợp bài test.
- [ ] Account Google Play đang dùng đúng với purchase sandbox fixture.
- [ ] Test Card/Play Billing Lab khả dụng đã được ghi rõ, không tự assume mọi control.
- [ ] ProductDetails/offerToken/base plan phù hợp product/eligibility.
- [ ] BillingClient connection và purchase updates lifecycle đúng phiên bản SDK.
- [ ] `PENDING` không grant hoặc ack như PURCHASED.
- [ ] `USER_CANCELED` không xóa existing paid access.
- [ ] Declined/service error/ITEM_ALREADY_OWNED được phân loại riêng.
- [ ] Checkout success được **backend verify với Play Developer API**, không chỉ SDK response.
- [ ] Acknowledgement đúng product type/state và trong deadline store quy định.
- [ ] Consumables được grant một lần và consume theo Play contract; non-consumables không consume nhầm.
- [ ] Re-query owned purchases khi app restart/foreground phù hợp.
- [ ] RTDN/PubSub thông báo được authenticate/reconcile và xử lý duplicate/out-of-order.
- [ ] Gia hạn thành công cập nhật expiry từ store, không cộng tháng cố định.
- [ ] Grace period và account hold được map theo verified subscription state.
- [ ] Recovery từ billing retry/hold chỉ cấp quyền khi store confirmed.
- [ ] Tắt auto-renew không cắt paid period còn hợp lệ.
- [ ] Refund/voided/revoked được cập nhật entitlement.
- [ ] Reinstall/same Play account/same app account khôi phục mà không checkout.
- [ ] Store purchase bound A không tự chuyển sang app user-B.

### 20.3. iOS StoreKit local

- [ ] StoreKit configuration `.storekit` đúng product IDs/group/test terms.
- [ ] Xcode Run scheme chọn đúng StoreKit Configuration khi muốn local test.
- [ ] StoreKit Test/Transaction Manager settings và renewal rate được ghi nhận.
- [ ] Transaction history reset thành công giữa fixtures độc lập.
- [ ] `Product.purchase` xử lý verified, unverified, userCancelled, pending và unknown future states.
- [ ] `Transaction.updates` có observer owner đủ lâu, không tạo task lặp qua paywall.
- [ ] `currentEntitlements` được dùng đúng với product type.
- [ ] `finish()` chỉ sau verified processing/đường recovery bền theo StoreKit guidance.
- [ ] Gia hạn/refund simulated có event evidence và trước/sau expiry.
- [ ] Local simulation **không** được ghi là Apple Sandbox Server integration PASS.
- [ ] Fake verifier chỉ chạy ở test environment, không bypass production verification.

### 20.4. Apple sandbox và TestFlight

- [ ] Sandbox Apple Account/App Store Connect product/group đúng.
- [ ] TestFlight build và iOS device/OS được ghi rõ khi test môi trường đó.
- [ ] App không trỏ tới `.storekit` local nếu mục tiêu là Apple-managed sandbox transaction.
- [ ] Server verifier kiểm tra Apple signed transaction/JWS, environment, bundle, product, owner.
- [ ] Apple App Store Server Notifications V2 signedPayload được verify và dedup.
- [ ] Subscription status/grace/billing retry/expiry được map theo eligible current access.
- [ ] Sandbox renewal rate/limits và transaction history được ghi nhận, không hardcode thời gian.
- [ ] Refund/revocation có test riêng trên local và Apple sandbox khi khả dụng.
- [ ] AppStore.sync chỉ dùng đúng flow, không gọi vô hạn mỗi màn hình.
- [ ] Restore non-consumable/subscription không tạo giao dịch mua mới.
- [ ] Consumable credits lấy từ backend ledger, không nhân credit từ StoreKit history.
- [ ] Family Sharing/transfer policy được kiểm thử riêng nếu feature hỗ trợ.
- [ ] Restore khi offline/server error không tự tuyên bố chưa mua.

### 20.5. Backend, idempotency và bảo mật

- [ ] Server store verification là nguồn quyết định quyền, không chấp nhận `isPremium` client.
- [ ] Sandbox/test/production databases, credentials và verification endpoints được tách.
- [ ] Package/bundle, product, environment, transaction lineage và owner được xác minh.
- [ ] Purchase token/JWS không bị replay qua app accounts.
- [ ] Ledger có unique identities cho từng purchase/transaction và policy riêng cho subscription renewals.
- [ ] Credit grant, transaction ledger và entitlement commit nhất quán, idempotent.
- [ ] Backend query current store state khi server notification đến chậm/out-of-order.
- [ ] Không dùng “latest arrival wins” làm quyền khi có refund/revoke.
- [ ] Callback/server ACK mất không tạo double effect; retry cùng store identity.
- [ ] Refund/revocation re-evaluate các nguồn entitlement còn lại.
- [ ] Session/account generation ngăn late callback A được render trong session B.
- [ ] Acknowledge/finish/consume retry có durable state, không bỏ token khi network 503.
- [ ] UI entitlement cache có TTL/owner/scope; offline access theo policy được chứng minh.
- [ ] Không log raw purchase tokens, JWS, private keys, user emails hoặc payment instrument data.
- [ ] Storage cá nhân không bị xóa tùy tiện chỉ vì subscription hết hạn.
- [ ] Backend API có rate limiting, authorization và audit categories cho token claim/restore.

### 20.6. Ma trận kiểm thử thực tế

- [ ] Đã chạy các ca **P01–P08** hoặc đánh NOT RUN rõ cho ca thiếu Play test capability.
- [ ] Đã chạy ack/consume/replay **P09–P12**.
- [ ] Renewal/grace/hold/recovered **P13–P19** có store status evidence.
- [ ] Play restore **P20–P23** thực sự không tạo purchase mới.
- [ ] Xcode StoreKit local **P25–P32** được báo đúng là local simulation.
- [ ] Apple Sandbox/TestFlight **P33–P40** có environment evidence, không giả local thành sandbox.
- [ ] Apple restore **P41–P48** có signed/current ownership and backend binding.
- [ ] Server security/race **P49–P56** có API/integration evidence.
- [ ] UX/privacy/release **P57–P64** được review.
- [ ] Có test A/B account switch sau purchase, trong lúc verification và khi restore.
- [ ] Có test app kill trước/giữa/sau backend commit/ack hoặc StoreKit finish.
- [ ] Có test popup cancel, PENDING, backend 503, refund, expired và no active purchase.
- [ ] Không gọi fake-clock test là bằng chứng actual store renewal.
- [ ] Test report có `Actual`, environment, store state/expiry và mã PASS/FAIL/NOT RUN.

### 20.7. Runbook: “Đã mua nhưng app chưa bật Pro”

~~~text
1. Confirm correct app account and correct store account.
2. Identify platform/store environment, product/base plan/offer.
3. Observe transaction ownership and purchase/PENDING state.
4. Check store verification: Play Developer API or Apple Server API.
5. Check backend app-account binding and ledger.
6. Check entitlement projection/version and UI session.
7. Check acknowledge/finish errors without exposing raw tokens.
8. If API temporarily unavailable, retry same identity.
9. Offer Restore/Sync rather than suggesting duplicate checkout.
10. Add regression test for the failing verification window.
~~~

Không bắt user chụp raw purchase token hoặc gửi Apple Account password. Hỗ trợ khách hàng qua **opaque support reference, masked order information và authenticated channels** theo chính sách bảo mật.

### 20.8. Runbook: “Đang trong grace nhưng app khóa Pro”

~~~text
1. Verify product/base plan and whether grace is enabled.
2. Identify current store subscription status and eligible access.
3. Check store grace/paid expiry as verified, not local time guess.
4. Check whether old webhook overwrote newer ledger version.
5. Check whether UI cache expired before backend refresh.
6. Recompute entitlement from authoritative store state.
7. Add fake-clock boundary test and sandbox/device test.
8. Communicate billing guidance without exposing payment data.
~~~

Không sửa lỗi bằng cách cấp **Pro vô thời hạn** khi backend không verify được; dùng chính sách retry/offline entitlement có giới hạn nếu có.

### 20.9. Runbook: “Restore không tìm thấy giao dịch”

~~~text
1. Check Play/Apple store account and app account separately.
2. Check product is subscription/non-consumable/consumable.
3. Check store current ownership vs history vs refund/expiry.
4. Check store sandbox/TestFlight/local configuration.
5. Check API status: EMPTY vs NETWORK_ERROR vs INVALID.
6. Check backend transaction bound owner and transfer policy.
7. If a valid transaction exists, reconcile idempotently.
8. If unavailable, offer retry/support; do not force repurchase.
~~~

### 20.10. Câu hỏi chặn release

1. User bị trừ tiền/đã mua hợp lệ nhưng app crash, có thể restore mà không trả tiền hai lần không?
2. Pending hoặc unverified transaction có thể bật Pro do client flag không?
3. Một subscription auto-renew OFF có bị tắt Pro **trước paid expiry** không?
4. Billing retry/grace/account hold có được map theo store eligibility thật không?
5. Refund/revoked có cập nhật quyền dù app chưa mở nhiều ngày không?
6. Sandbox token/JWS có thể làm production database cấp quyền không?
7. Apple `AppStore.sync()` success có bị nhầm là “đã mua” không?
8. Consumable replay có thể tăng balance hai lần không?
9. Notification renewal cũ có thể ghi lùi trạng thái sau recovery không?
10. Purchase bound A có thể được restore vào B khi dùng cùng store account không?
11. App account B có thể thấy dữ liệu/transaction của A từ local cache không?
12. Báo cáo có tách **unit, local StoreKit, Play test, Apple sandbox, server contract và device** chưa?

Nếu chưa có bằng chứng cho **verification, cross-account, restore và renewal recovery**, không đủ cơ sở tuyên bố tính năng billing production-ready chỉ vì một demo checkout thành công.

## 21. Tài liệu tham khảo, kiến thức củng cố và kết luận

### 21.1. Google Play Billing

- [Android Developers — Google Play Billing overview](https://developer.android.com/google/play/billing): tổng quan purchase flow, product types, SDK và các nguyên tắc.
- [Android Developers — Test your Google Play Billing integration](https://developer.android.com/google/play/billing/test): license testers, test purchases, pending, test tools và môi trường test.
- [Android Developers — Integrate the Google Play Billing Library](https://developer.android.com/google/play/billing/integrate): kết nối BillingClient, ProductDetails, purchase update handling, acknowledgement và consumption.
- [Android Developers — Subscriptions](https://developer.android.com/google/play/billing/subscriptions): subscription base plans, offers, lifecycle, replacement modes và entitlement handling.
- [Android Developers — Subscription lifecycle](https://developer.android.com/google/play/billing/lifecycle/subscriptions): các trạng thái thay đổi, renewal, grace, hold và recovery.
- [Android Developers — Real-time Developer Notifications](https://developer.android.com/google/play/billing/rtdn-reference): các sự kiện lifecycle và hướng xử lý notification.
- [Google Play Developer API — Purchases.subscriptionsv2.get](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.subscriptionsv2/get): truy vấn verified subscription status theo purchase token.
- [Google Play Developer API — Purchases products](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.products): verify one-time product purchase.
- [Google Play Console Help — License testing](https://support.google.com/googleplay/android-developer/answer/6062777): test account eligibility và thiết lập Play Console.

**Lưu ý:** Chính sách Play, payment methods, các công cụ như **Play Billing Lab**, Billing Library SDK và test subscription timing có thể thay đổi. Dùng hướng dẫn phiên bản hiện đang triển khai, không hardcode thời hạn grace/test renewal trong ứng dụng.

### 21.2. Apple StoreKit, sandbox và TestFlight

- [Apple Developer — StoreKit](https://developer.apple.com/documentation/storekit): Product, Transaction, verification, current entitlements và sync APIs.
- [Apple Developer — In-App Purchase](https://developer.apple.com/in-app-purchase/): khả năng IAP/subscriptions và tích hợp cửa hàng.
- [Apple Developer — Testing In-App Purchases with Sandbox](https://developer.apple.com/documentation/storekit/testing-in-app-purchases-with-sandbox): Sandbox Apple Accounts, giao dịch và các giới hạn môi trường.
- [Apple Developer — Setting up StoreKit Testing in Xcode](https://developer.apple.com/documentation/xcode/setting-up-storekit-testing-in-xcode): file cấu hình `.storekit`, Xcode Run scheme và test simulator.
- [Apple Developer — StoreKit Test](https://developer.apple.com/documentation/storekittest): API `SKTestSession` và local StoreKit transaction testing.
- [Apple Developer — Product](https://developer.apple.com/documentation/storekit/product): catalog, purchases, display prices và subscription information.
- [Apple Developer — Transaction](https://developer.apple.com/documentation/storekit/transaction): verified transactions, current entitlements, updates và finish.
- [Apple Developer — AppStore](https://developer.apple.com/documentation/storekit/appstore): đồng bộ transactions với `AppStore.sync()` khi user cần.
- [Apple Developer — Auto-renewable subscriptions](https://developer.apple.com/app-store/subscriptions/): subscription groups, offers, billing retry/grace và quyền thuê bao.
- [Apple Developer — TestFlight](https://developer.apple.com/testflight/): phân phối build cho người thử, môi trường in-app purchase.
- [Apple Developer — App Store Server API](https://developer.apple.com/documentation/appstoreserverapi): truy vấn transaction history, subscription status và server verification.
- [Apple Developer — App Store Server Notifications](https://developer.apple.com/documentation/appstoreservernotifications): signed notifications V2, subscription/refund/revoke events.

**StoreKit Testing local khác App Store sandbox và TestFlight.** Đọc phần test environment của mỗi API/test session, đối chiếu signed transactions/Apple Server API theo đúng môi trường. Không lấy StoreKit local simulation làm bằng chứng Apple sandbox server đã gọi webhook.

### 21.3. Security, idempotency và kiểm soát dữ liệu

- [OWASP API Security Top 10](https://owasp.org/API-Security/): server authorization, object/tenant access, untrusted requests và resource usage.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): mobile data storage, security và communication.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): tránh secrets trong audit/crash logs.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): GET/POST, status codes, retries và điều kiện request.
- [SQLite — Transaction](https://www.sqlite.org/lang_transaction.html): atomicity và commit/rollback; áp dụng cho local/staging ledgers khi dùng SQLite.

### 21.4. Giới hạn kỹ thuật và tính thời điểm

Các ví dụ **chưa được build/run**, chưa kiểm chứng trên Play Console, Google Play Billing Lab, App Store Connect, Xcode StoreKit Testing, TestFlight hoặc sandbox server thật. API signatures, những trạng thái subscription, test time acceleration, deadlines acknowledgement, StoreKit sandbox capabilities, offer eligibility và store policies có thể thay đổi theo **SDK, OS, account, storefront và thời điểm**.

Trước production:

1. Chọn Billing Library/StoreKit deployment versions và kiểm tra API thật.
2. Xác nhận catalog, base plans, subscription groups/offers, product availability.
3. Thiết lập Play license testing và Apple sandbox theo hướng dẫn hiện tại.
4. Thử UI trên **thiết bị/test account thật**, có đủ positive/negative cases.
5. Verify Developer API / App Store Server API và store notifications trong staging.
6. Kiểm tra **account binding, replay, refunds, restore và renewal failures**.
7. Ghi actual evidence và giới hạn thiết bị/store test environment.
8. Chỉ gửi production sau khi chạy đúng các phạm vi rủi ro cao trong ma trận phát hành.

**Đây là tài liệu STEP 4 được viết và đọc lại theo yêu cầu kỹ thuật**, không phải báo cáo kiểm thử đã chạy hoặc vòng QA học thuật STEP 6.

### 21.5. Mười câu hỏi tự kiểm tra

1. **Purchase callback `PURCHASED` có đủ để cấp Pro không?**  
   Không, backend cần verify store state/package/product/account binding và ghi entitlement bền.

2. **Pending transaction có phải user đã thanh toán xong không?**  
   Không, chưa grant; đợi store verified completion hoặc cancellation.

3. **Vì sao license testing khác testing track?**  
   Một bên cung cấp test purchase eligibility/methods, bên kia phân phối build; điều kiện kết hợp phải kiểm tra.

4. **StoreKit local và App Store sandbox có tương đương?**  
   Không. Local config mô phỏng giao dịch, sandbox dùng Apple-managed test transactions và server pipeline.

5. **Nếu user tắt auto-renew hôm nay, Pro có mất ngay không?**  
   Không mặc định; thường giữ tới verified paid expiry nếu còn eligible access.

6. **Nếu renewal failed nhưng có grace, Pro có nên bị khóa ngay không?**  
   Không khi store xác minh grace vẫn cho access; nếu không có quyền/grace thì khóa theo policy.

7. **AppStore.sync thành công có đồng nghĩa Pro đã được restore không?**  
   Không. Vẫn phải query current entitlements, verify transaction và app account binding.

8. **Vì sao consumable restore khác non-consumable?**  
   Consumable đã consume không đơn giản còn active ownership; phải dùng backend credit ledger để tránh mất hoặc nhân credit.

9. **Nếu webhook renewal cũ đến sau recovery, nên xử lý thế nào?**  
   Query verified current store state, không ghi lùi theo arrival order.

10. **Một purchase token đã bound user-A có thể được app user-B claim không?**  
    Không tự động. Chỉ theo transfer/family policy có kiểm chứng, không chỉ do thiết bị dùng chung store account.

### 21.6. Những lỗi thiết kế phải tránh

~~~text
ANTI-PATTERN 1:
  onPurchaseSuccess -> isPremium=true in SharedPreferences
  => không verify store, không bền/cross-device, dễ giả.

ANTI-PATTERN 2:
  onRenewalFailed -> set PRO=false immediately
  => có thể sai khi verified grace period vẫn cho access.

ANTI-PATTERN 3:
  onCancelAutoRenew -> revoke PRO now
  => bỏ mất paid access còn hiệu lực.

ANTI-PATTERN 4:
  AppStore.sync() returns -> show "Restore Success" unconditionally
  => sync không chứng minh current eligible purchase.

ANTI-PATTERN 5:
  every RTDN event -> subscriptionExpiry += 30 days
  => duplicate/out-of-order và sandbox accelerated time sai.

ANTI-PATTERN 6:
  every consumable callback -> creditBalance++
  => replay/double credit.

ANTI-PATTERN 7:
  same purchase token accepted under any user ID
  => cross-account entitlement theft.

ANTI-PATTERN 8:
  backend unavailable -> force user to buy again
  => duplicate checkout, support costs, poor UX.

ANTI-PATTERN 9:
  sandbox receipt accepted in production without environment guard
  => production entitlement spoofing.
~~~

### 21.7. Kết luận

**Kiểm thử mua hàng và thuê bao không chỉ là mở được checkout.** Một ứng dụng di động đáng tin phải phân biệt sự kiện checkout, trạng thái giao dịch, kết quả xác minh của cửa hàng, kỳ gia hạn, quyền lợi theo tài khoản và thao tác cập nhật UI. Các trạng thái **PENDING, CANCELLED, PURCHASED, GRACE, BILLING_RETRY, HOLD, EXPIRED, RECOVERED và REVOKED** đều cần đường xử lý riêng, với **backend verification, idempotency và durable ledger** khi sản phẩm cung cấp quyền đa thiết bị.

Trên Android, sử dụng **Google Play license testers, testing tracks và Play Billing Lab** trong phạm vi được hỗ trợ để thử purchase, pending, decline, renewal, grace/hold/recovery, acknowledge/consume và khôi phục qua query purchases. Trên iOS, dùng **Xcode StoreKit Testing** để kiểm soát simulated transactions và **App Store sandbox/TestFlight** để kiểm thử store-managed transactions/verified Apple server pipeline. **Không trộn kết quả từ hai môi trường** và không hardcode tốc độ gia hạn sandbox như lịch production.

Khôi phục đúng có nghĩa **tìm lại quyền còn hợp lệ cho đúng người**, không tạo giao dịch mới, không cộng credit hai lần và không cho account B hưởng purchase của A. Gia hạn lỗi được xử lý theo **quyền hiện tại do store xác minh**; grace có thể giữ Pro, hold/expired có thể tạm khóa, recovery cấp lại quyền đúng expiry. Với ma trận ca thử, bộ fixture độc lập và bằng chứng phân tầng, nhóm phát triển có thể chứng minh ứng dụng **không thu phí lặp ngoài ý muốn, không mở quyền sai và không đánh mất quyền người dùng đã thanh toán hợp lệ**.
