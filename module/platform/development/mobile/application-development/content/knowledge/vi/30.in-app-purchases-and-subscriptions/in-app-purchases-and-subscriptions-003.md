# Xác minh purchase token hoặc giao dịch có chữ ký trên máy chủ và gắn bằng chứng với đúng sản phẩm, tài khoản

## Mục tiêu học tập

Hoàn thành bài này, người học có thể:

1. Giải thích tại sao một kết quả mua thành công trên thiết bị **không đủ** để backend mở khóa tài nguyên trả phí.
2. Phân biệt **purchase proof**, **store verification**, **account binding**, **product catalog mapping**, **entitlement**, **acknowledgement/finish** và **trạng thái gia hạn**.
3. Xác minh Google Play purchaseToken bằng Google Play Developer API đối với sản phẩm mua một lần hoặc subscription.
4. Xác minh Apple StoreKit 2 signed transaction JWS trên backend, nhận biết khác biệt giữa chữ ký hợp lệ, trạng thái còn hiệu lực và quyền của user.
5. Gắn kết giao dịch với đúng application identity, environment, store product ID, loại sản phẩm, tài khoản và tenant.
6. Sử dụng Android obfuscatedAccountId/profileId và Apple appAccountToken làm tín hiệu binding, nhưng không nhầm với session authentication.
7. Chống replay một bằng chứng trên nhiều account, duplicate credit, callback tới muộn và race conditions trong database.
8. Phân biệt PENDING/PURCHASED, acknowledgement/consume trên Google và verified/unverified/finish trên Apple.
9. Xử lý subscription upgrade/downgrade, renewal, cancellation, grace period, on hold, expiry và refund/revocation.
10. Reconcile entitlement bằng Google Real-time Developer Notifications và App Store Server Notifications V2, không tin notification payload một cách mù quáng.
11. Thiết kế kiểm thử, bảo mật token/JWS, phản hồi khi backend/store API unavailable và bảo vệ offline access.
12. Áp dụng các mẫu Kotlin, Swift, backend pseudocode, bảng quyết định và bài thực hành.

**Phạm vi:** Bài thuộc chương **Mua hàng và thuê bao** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**, đào tạo thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS với SDK gốc, vòng đời, quyền, lưu trữ ngoại tuyến, tác vụ nền và lựa chọn đa nền tảng khi thích hợp. SPECIAL_NOTE rỗng, không có ràng buộc thêm.

**Tình huống xuyên suốt — FieldReports:** Ứng dụng quản lý báo cáo hiện trường có gói Premium cấp quyền xuất PDF chất lượng cao và dùng phân tích nâng cao. Nhân viên **An** mua gói khi đăng nhập tài khoản **A**, tenant **X**. **Bình** đăng nhập tài khoản **B**, tenant **Y** trên cùng điện thoại sau đó. Các product IDs minh họa: Google Play subscription **fr_premium_monthly_android**, Apple App Store subscription **fr_premium_monthly_ios**. Backend map cả hai vào một entitlement nội bộ **premium_reports**. Đây là IDs học tập, không phải SKU của một ứng dụng thực.

**Bất biến quan trọng nhất:** Một giao dịch **đúng chữ ký hoặc được cửa hàng công nhận** chưa tự chứng minh account đang gọi API là người được phép nhận quyền. Phải kiểm tra **đúng store → đúng app → đúng product → đúng trạng thái → đúng account/tenant → không cấp trùng**.

## 1. Vấn đề: Client nói mua thành công chưa thể tin được

Một thiết kế sai:

~~~text
POST /premium/unlock
Authorization: FieldReports-Session-A

{
  "productId": "premium_annual",
  "purchaseSuccessful": true,
  "accountId": "B",
  "expiresAt": "2099-01-01"
}

Backend:
  if purchaseSuccessful:
      grant(accountId, productId, expiresAt)
~~~

Đối tượng tấn công có thể sửa APK/IPA, giả request hoặc replay bằng chứng; một lỗi thông thường cũng có thể gửi callback mua hàng thuộc A khi B đã đăng nhập.

Các kiểu sai thường gặp:

- Client đổi gói tháng thành năm hoặc sửa ngày hết hạn.
- Backend tin productId do body gửi, không xem product thực cửa hàng bán.
- Cùng một purchase token được dùng để unlock hai account.
- User được cấp quyền khi giao dịch vẫn PENDING.
- Subscription đã bị refund vẫn được mở Premium.
- Cùng webhook được giao hai lần khiến backend cộng hai lượt credit.
- Backend đánh dấu đã giao hàng nhưng chưa lưu được transaction, tạo khó khăn khi acknowledge/finish.
- App mở Premium dựa trên cờ local isPurchased mà server không kiểm tra.

**Giải pháp:** Thiết bị chuyển tiếp proof qua HTTPS theo phiên đăng nhập hợp lệ. Máy chủ xác minh với Google/Apple; chỉ sau khi kiểm tra nguồn gốc, owner, catalog và trạng thái mới cập nhật entitlement bằng transaction DB.

## 2. Những khái niệm phải tách biệt

| Khái niệm | Chứng cứ hoặc trạng thái | Nguồn quyết định |
| --- | --- | --- |
| Intent mua | User bấm Subscribe | UI/user |
| Bằng chứng mua | purchaseToken; signedTransaction JWS | Google/Apple Store |
| Xác minh nguồn gốc | Developer API; verifier JWS | Backend/server-side |
| Product mapping | storeProductId → premium_reports | Catalog allowlist trên backend |
| Account binding | Proof gắn account A, tenant X | Authenticated session + binding ledger |
| Purchase lifecycle | Purchased/Pending/Expired/Revoked... | Store verified state |
| Entitlement | Premium Active/Grace/Expired... | Backend reducer |
| Acknowledge/consume | Google purchase completion | Store API theo loại sản phẩm |
| Finish | StoreKit 2 Transaction.finish() | Sau khi đã deliver/persist |
| Business authorization | Có cho export R-104 không? | Backend AuthZ cho account/report |

Một giao dịch có thể **hợp lệ về chữ ký** nhưng đã hết hiệu lực; hoặc được cửa hàng bán đúng sản phẩm nhưng **không thuộc tài khoản A**; hoặc thuộc A nhưng **không cho phép truy cập tenant Y**. Đây là các kiểm tra độc lập.

### 2.1. Không dùng cùng cách xác minh cho hai Store

Google purchaseToken là chuỗi opaque cần gửi tới **Google Play Developer API**; không phải một JWT mà backend tự decode/verify. Apple StoreKit 2 cung cấp giao dịch ký dạng **JWS** có thể xác minh chữ ký/chứng chỉ ở backend. Không lấy Apple JWS gửi sang Google, không dùng Play orderId làm chứng cứ chữ ký.

## 3. Mô hình trust boundaries

~~~mermaid
flowchart TD
    U["User account A/X"] --> SDK["BillingClient / StoreKit 2"]
    SDK --> STORE["Google Play / App Store"]
    STORE --> PROOF["purchaseToken / signed JWS"]
    PROOF --> CLIENT["Client transmits proof via HTTPS"]
    CLIENT --> AUTH["Backend authenticates account A"]
    AUTH --> VERIFY["Google Developer API / Apple signed data verification"]
    VERIFY --> APP["Validate package/bundle + environment"]
    APP --> PRODUCT["Validate catalog storeProductId/type"]
    PRODUCT --> OWNER["Check account binding and anti-replay"]
    OWNER --> STATE["Check state, expiry, revocation"]
    STATE --> LEDGER["Atomic proof ledger + entitlement effects"]
    LEDGER --> ACK["Store acknowledgement / finish workflow"]
    LEDGER --> ACCESS["Premium API checks entitlement"]
    STORE --> HOOK["RTDN / App Store Server Notifications V2"]
    HOOK --> REFRESH["Requery or validate latest verified state"]
    REFRESH --> LEDGER
~~~

Backend chỉ quyết định quyền sau khi chứng minh đủ điều kiện. Nhận webhook không tự đồng nghĩa đã giao được Premium. Gọi acknowledge thành công không tự thay product catalog mapping.

## 4. Các bất biến kiểm soát mua hàng

1. **Authenticity:** Google xác nhận purchaseToken; Apple JWS được verify bằng cơ chế tin cậy.
2. **Application:** packageName/bundleId/appAppleId kỳ vọng phải khớp, do backend cấu hình.
3. **Environment:** Production, Sandbox, license testers/test purchases được phân biệt.
4. **Product:** product ID và product type dựa vào response đã xác minh, không dựa client claim.
5. **Ownership:** Logical purchase có owner binding ổn định, không tự chuyển theo currentUser.
6. **State:** PENDING không được grant; revoked/expired/on hold xử lý theo policy.
7. **Unique effect:** Cùng proof/event không được cộng credit hoặc grant nhiều lần.
8. **Atomicity:** Proof record và entitlement effect được commit/khôi phục an toàn.
9. **Revocation:** Refund, chargeback hoặc expiry có đường thu hồi quyền.
10. **Server authority:** Mọi endpoint trả phí kiểm tra entitlement phía backend.
11. **Supportability:** Có cách khôi phục legitimate purchases/restore khi app bị kill.
12. **Privacy:** Token/JWS không có trong log, analytics, crash report, URL hoặc bản sao công khai.
13. **User fairness:** Đừng khóa vĩnh viễn người mua thật vì store API tạm unavailable.
14. **Authorization:** Tenant X/Y khác nhau; app purchase không tự cấp quyền vào mọi báo cáo.
15. **Audit:** Lưu kết quả đã xác minh, nguồn thời gian, reason codes và history sự kiện.

## 5. Hai Store dùng hai loại bằng chứng và vòng đời khác nhau

| Bước | Google Play | Apple App Store |
| --- | --- | --- |
| SDK | Play Billing Library | StoreKit 2 |
| Bằng chứng | purchaseToken | signedTransactionInfo/JWS hoặc Transaction.jwsRepresentation |
| Verify server | Google Play Developer API | Apple JWS verifier / App Store Server API |
| One-time product | purchases.productsv2.getproductpurchasev2 | Verified signed transaction + latest store info |
| Subscription | purchases.subscriptionsv2.get | Signed transaction + status/history/renewal |
| Product ID | productLineItem.productId hoặc lineItems[].productId | productId đã ký |
| App identity | packageName trusted config | bundleId, appAppleId khi thích hợp |
| Account marker | obfuscatedAccountId/profileId | appAccountToken UUID |
| Dedupe chính | purchaseToken + effect key | transactionId + subscription lineage |
| Store event | RTDN qua Cloud Pub/Sub | ASSN V2 signedPayload |
| Store workflow | Acknowledge hoặc consume | Transaction.finish() |
| Quyền hiện tại | State, line item expiry, voided/refunded status | Expiry, revocation, ownership, grace/status |

Các bước có thể chung trong domain reducer, nhưng **không cố đồng nhất** signed JWS thành Play purchaseToken hoặc dùng orderId làm dedupe key.

## 6. Server catalog: gắn product vào entitlement

Catalog được kiểm soát trên backend, không nằm ở một field do client tự viết.

~~~text
Internal entitlement:
  code: premium_reports
  capabilities:
    - export_high_quality_pdf
    - advanced_report_analytics

Store catalog:
  GOOGLE_PLAY:
    packageName: com.example.fieldreports
    storeProductId: fr_premium_monthly_android
    type: SUBSCRIPTION
    entitlementCode: premium_reports
    ownerScope: USER_ACCOUNT
    environment: PRODUCTION

  APP_STORE:
    bundleId: com.example.fieldreports.ios
    storeProductId: fr_premium_monthly_ios
    type: AUTO_RENEWABLE_SUBSCRIPTION
    entitlementCode: premium_reports
    ownerScope: USER_ACCOUNT
    environment: PRODUCTION
~~~

**Chú ý:** Google subscriptions có basePlan/offer; một product có thể có nhiều offers và line items. Không lấy offerId, mức giá hay duration do client gửi để tự suy SKU. Backend đọc các item từ response cửa hàng và map vào allowlist.

### 6.1. Product scope không đồng nghĩa account scope

Trong FieldReports, ví dụ Premium gắn **từng account**. Nếu doanh nghiệp bán gói thuộc **tenant**, cần một policy khác: ai có quyền mua, tenant được hưởng quyền, số ghế, quy tắc chuyển/thu hồi ghế và authz. Đừng lấy tenantId bất kỳ từ body request để grant.

### 6.2. Product đúng nhưng app sai vẫn phải reject

Store product ID có thể trùng giữa môi trường hoặc ứng dụng khác. Luôn kiểm tra app identifier trong dữ liệu verified/config. Không cho token của package com.other.app mở entitlement FieldReports.

## 7. Account binding là kiểm tra riêng

Một user có thể dùng Apple Account/Google Play account khác với tài khoản FieldReports. Store không tự biết account A/X trên backend.

~~~text
FieldReports login: A/X
Store account: external Apple/Google account Z
Store proof: purchase identity P
Backend ledger: store+application+P -> bound owner A
Premium policy: A may use premium_reports
~~~

Backend không cần lấy email tài khoản Apple/Google để xác thực tài khoản FieldReports.

### 7.1. Không tin accountId trong request body

Server lấy principal từ session/JWT đã xác minh: nếu bearer thuộc A nhưng body.accountId=B, reject hoặc bỏ qua field. Bằng chứng purchase là một claim về **store transaction**, còn bearer session là claim về **đang gọi API là ai**. Chúng phải được liên kết bằng policy.

### 7.2. Không tự chuyển chủ sở hữu khi đăng nhập tài khoản B

Nếu token/JWS đã ràng A, request từ B phải trả ACCOUNT_BINDING_CONFLICT hoặc flow hỗ trợ/restore hợp lệ. Không dùng upsert owner_id=currentUser làm cách xử lý mặc định.

### 7.3. Apple Family Sharing và chính sách đa ghế

Family sharing có thể cho phép user khác trong family hưởng quyền sản phẩm đủ điều kiện. Điều đó **không** tự tương đương việc một account bất kỳ replay cùng một proof. Cần kiểm tra inAppOwnershipType/ownership và policy của store, xác minh entitlement cho người hưởng quyền hợp lệ, không đơn thuần đổi owner giao dịch gốc.

## 8. API verify: authenticated request chứa evidence, không chứa quyết định

Ví dụ Google:

~~~http
POST /api/v1/billing/proofs/verify HTTP/1.1
Authorization: Bearer <FIELDREPORTS_SESSION>
Content-Type: application/json

{
  "store": "GOOGLE_PLAY",
  "purchaseToken": "<OPAQUE_PLAY_TOKEN>",
  "clientReportedProductId": "fr_premium_monthly_android",
  "clientOperationId": "verify-104"
}
~~~

Ví dụ Apple:

~~~json
{
  "store": "APP_STORE",
  "signedTransaction": "<COMPACT_APPLE_JWS>",
  "clientReportedProductId": "fr_premium_monthly_ios",
  "clientOperationId": "verify-105"
}
~~~

Đây là API của **FieldReports giả định**, không phải endpoint có sẵn của Google/Apple.

**Tiền đề:** Session người gọi đã xác thực. Backend tự lấy account A và tenant context; server-configured package/bundle/environment; clientReportedProductId chỉ là hint để so khớp. Dùng HTTPS, giới hạn kích thước/request rate, không log proof. clientOperationId không được thay purchase identity làm khóa dedupe.

Response:

~~~json
{
  "verificationStatus": "VERIFIED_AND_BOUND",
  "entitlement": {
    "code": "premium_reports",
    "state": "ACTIVE",
    "validUntil": "2027-02-10T00:00:00Z"
  },
  "serverRevision": "entitlement-rev-108"
}
~~~

validUntil chỉ là **dữ kiện minh họa**, không do client chọn; với non-consumable có thể không expiry, với subscription tính từ nguồn store verified mới nhất.

## 9. Google Play purchaseToken là opaque proof

Google Play Billing Library trả Purchase với purchaseToken và products. Theo hướng dẫn bảo mật của Google, client gửi token lên backend; server dùng Google Play Developer API kiểm tra purchase và trạng thái.

Không nên:

- Decode purchaseToken thành JWT và tin claims giả;
- Tin client Purchase.purchaseState là đủ để server grant;
- Chỉ dùng orderId làm dedupe (có purchase không có orderId);
- Dùng screenshot hóa đơn thay verified proof;
- Dùng productId từ client làm entitlement;
- Cho hai accounts cùng claim token không có policy;
- Lộ token trong URL/log/analytics;
- Bỏ qua acknowledgement lifecycle.

### 9.1. Google Play Developer API credentials

Chỉ backend giữ service credentials/OAuth access có quyền phù hợp trong Google Play Console. Không nhúng service-account private key vào APK, không gửi access token của developer tới client. Cần rotate credentials, log lỗi coarse-grained và kiểm soát quota.

### 9.2. PENDING không được mở Premium

Một pending purchase chưa được xác nhận hoàn tất. Trạng thái UI có thể là “Đang chờ thanh toán”; backend chưa grant entitlement. Khi Play chuyển PURCHASED thì xác minh lại, grant theo policy rồi acknowledge/consume tương ứng.

## 10. Google Play: one-time product qua productsv2

Google Play Developer API endpoint:

~~~http
GET https://androidpublisher.googleapis.com/androidpublisher/v3/applications/{packageName}/purchases/productsv2/tokens/{token}
Authorization: Bearer <SERVER_GOOGLE_OAUTH_TOKEN>
~~~

Response **ProductPurchaseV2** bao gồm (tùy loại sản phẩm/trường):

| Trường | Dùng như thế nào |
| --- | --- |
| purchaseStateContext.purchaseState | PURCHASED / PENDING / CANCELLED theo enum |
| productLineItem[] | Product ID thực tế, có thể nhiều line items |
| productOfferDetails | Offer details và quantity/consumption khi có |
| acknowledgementState | Chưa/đã acknowledge |
| obfuscatedExternalAccountId | Đối chiếu owner marker nếu app đã cung cấp |
| obfuscatedExternalProfileId | Marker profile nếu có |
| orderId | Hỗ trợ chăm sóc khách hàng, có thể không có |
| testPurchaseContext | Nhận biết test purchase khi được cung cấp |

Backend phải xem tất cả line items/quantity hợp lệ và map theo catalog. Không cấp một Premium subscription dựa trên purchase của một consumable khác.

### 10.1. Consume và acknowledge khác nhau

Non-consumable thường cần acknowledge sau khi server giao entitlement. Consumable thường được consume sau khi ghi durable effect (ví dụ 100 credits) để user có thể mua lại. Credit effect phải unique theo purchase identity và item/quantity; một retry consume không được tự cộng credits lần nữa.

## 11. Google Play: subscription qua subscriptionsv2

Endpoint:

~~~http
GET https://androidpublisher.googleapis.com/androidpublisher/v3/applications/{packageName}/purchases/subscriptionsv2/tokens/{token}
Authorization: Bearer <SERVER_GOOGLE_OAUTH_TOKEN>
~~~

Response **SubscriptionPurchaseV2** có các vùng:

| Trường | Mục đích |
| --- | --- |
| subscriptionState | ACTIVE, IN_GRACE_PERIOD, CANCELED, ON_HOLD, PAUSED, EXPIRED, PENDING... |
| lineItems[].productId | ID gói thật, cho phép mapping chính xác |
| lineItems[].expiryTime | Thời hạn của line item đó |
| lineItems[].offerDetails | basePlanId/offerId theo response có xác minh |
| acknowledgementState | Trạng thái cần acknowledge initial purchase |
| externalAccountIdentifiers | Obfuscated account/profile IDs nếu có |
| linkedPurchaseToken | Token cũ liên kết khi thay thế subscription |
| latestOrderId | ID hỗ trợ/kế toán, không unique key chính |
| canceledStateContext/onHoldStateContext | Bối cảnh giải thích trạng thái |
| testPurchase | Dấu hiệu test purchase khi có |

**Đọc toàn bộ lineItems có liên quan**, không giả rằng lúc nào chỉ có một product hoặc thời hạn gói nằm ở top-level.

### 11.1. CANCELED chưa chắc đã hết quyền

User hủy gia hạn nhưng có thể giữ quyền tới cuối kỳ đã trả. Ngược lại refund/revoke/expired làm quyền mất theo hợp đồng. Grace period thông thường vẫn có quyền, account hold thường không. Server quyết định từ store state + expiry + chính sách sản phẩm.

### 11.2. linkedPurchaseToken khi nâng/hạ gói

Google cảnh báo rằng nếu response có linkedPurchaseToken, backend cần chấm dứt entitlement cũ thuộc linked token phù hợp để tránh hai accounts nhận cùng purchase chain. Việc thay thế subscription có thể phát token mới; phải reconcile chain, owner và unique binding trước khi grant.

## 12. Obfuscated account/profile IDs là bằng chứng hỗ trợ binding

Khi xây BillingFlowParams, Android có thể đặt obfuscatedAccountId cho account của dịch vụ; Google trả lại obfuscatedExternalAccountId trong response khi giá trị được đặt.

~~~text
Authenticated FieldReports account A
→ server gives opaque non-PII account binding marker
→ BillingFlowParams.setObfuscatedAccountId(marker)
→ user purchases from Google Play
→ Play Developer API response contains marker
→ backend compares with expected marker for A
~~~

Không gửi email, số điện thoại hoặc raw PII vào obfuscated fields. Marker có thể là server-generated opaque ID/hash có chủ đích với định dạng/giới hạn API cho phép.

**Không nhầm marker với authentication:** Client có thể bị sửa, vì vậy vẫn cần authenticated request và server binding ledger. Nếu marker vắng trong legacy purchase, backend không tự grant cho ai gửi token trước theo kiểu bất kỳ; cần restore/claim policy có audit, kiểm tra proof chưa bị bind và điều kiện có thể chứng minh.

## 13. Kotlin: đưa account binding marker vào Google Billing flow

Ví dụ minh họa sử dụng Google Play Billing Library khi user A đã đăng nhập. Client nhận **obfuscated marker** do backend cung cấp, không tự dùng email hoặc account raw ID.

~~~kotlin
import android.app.Activity
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.BillingFlowParams
import com.android.billingclient.api.ProductDetails

fun launchPremiumSubscriptionPurchase(
    activity: Activity,
    billingClient: BillingClient,
    productDetails: ProductDetails,
    selectedOfferToken: String,
    obfuscatedAccountMarker: String
) {
    require(obfuscatedAccountMarker.isNotBlank())
    // Trong production, marker phải đúng giới hạn Google API
    // và được sinh/mapping bởi backend theo account đã xác thực.

    val productParams =
        BillingFlowParams.ProductDetailsParams.newBuilder()
            .setProductDetails(productDetails)
            .setOfferToken(selectedOfferToken)
            .build()

    val flowParams =
        BillingFlowParams.newBuilder()
            .setProductDetailsParamsList(
                listOf(productParams)
            )
            .setObfuscatedAccountId(obfuscatedAccountMarker)
            .build()

    val billingResult =
        billingClient.launchBillingFlow(
            activity,
            flowParams
        )

    // Không cấp Premium tại đây.
    // BillingResult cho biết quá trình launch đã được OS/SDK
    // chấp nhận hay lỗi, không là kết quả thanh toán.
}
~~~

**Giới hạn:** Dùng một ProductDetails và offer token mà app đã truy vấn qua BillingClient; có BillingClient connection, lifecycle và product IDs được server catalog cho phép. Nếu offer không hợp lệ hoặc không áp dụng cho user, phải hiển thị lỗi. Với one-time products, phần lựa chọn offer có API/contract tương ứng; không sao chép luồng subscription sang mọi loại hàng hóa.

### 13.1. Chống callback đổi tài khoản

Trước khi khởi phát mua, tạo một purchase intent record:

~~~text
PurchaseIntent:
    intentId: opaque
    accountId: A
    tenantId: X
    accountSessionGeneration: 42
    allowedStoreProductId: fr_premium_monthly_android
    obfuscatedAccountMarker: opaque-A
    createdAt
    state: INITIATED | PENDING_STORE | EVIDENCE_RECEIVED |
           VERIFYING | VERIFIED | CONFLICT | CANCELLED
~~~

Nếu callback tới sau khi B login, **không đổi owner sang B**. Dữ liệu được giữ chờ A xác thực lại, hoặc gửi verify qua một backend flow đã được xác thực và gắn với A khi policy cho phép. Việc app nhận được Purchase object không có nghĩa phải grant cho currentAccount.

## 14. Kotlin: Purchase callback chỉ thu thập bằng chứng

Google BillingClient có PurchasesUpdatedListener và queryPurchasesAsync; cả hai có thể tạo một đường đến bằng chứng. Một skeleton xử lý:

~~~kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.BillingResult
import com.android.billingclient.api.Purchase
import com.android.billingclient.api.PurchasesUpdatedListener

interface PurchaseEvidenceOutbox {
    fun persistPendingPurchase(
        purchaseToken: String,
        claimedProducts: List<String>,
        purchaseIntentId: String?
    )
    fun markStorePending(token: String)
    fun reportBillingError(code: Int)
}

class EvidenceListener(
    private val outbox: PurchaseEvidenceOutbox,
    private val findOriginalIntentId: (Purchase) -> String?
) : PurchasesUpdatedListener {

    override fun onPurchasesUpdated(
        billingResult: BillingResult,
        purchases: MutableList<Purchase>?
    ) {
        if (billingResult.responseCode !=
            BillingClient.BillingResponseCode.OK
        ) {
            outbox.reportBillingError(
                billingResult.responseCode
            )
            return
        }

        purchases.orEmpty().forEach { purchase ->
            when (purchase.purchaseState) {
                Purchase.PurchaseState.PURCHASED -> {
                    outbox.persistPendingPurchase(
                        purchase.purchaseToken,
                        purchase.products,
                        findOriginalIntentId(purchase)
                    )
                }

                Purchase.PurchaseState.PENDING ->
                    outbox.markStorePending(
                        purchase.purchaseToken
                    )

                else -> Unit
            }
        }
    }
}
~~~

**Quan trọng:** Chỉ lưu evidence trong encrypted/private outbox và kích hoạt backend verification hợp lệ; **không mở premium ở callback**. findOriginalIntentId không phải một API sẵn có của Google; đây là mapping nội bộ có thể thiếu sau process death. Nếu không xác định được A, chuyển WAITING_FOR_ACCOUNT thay vì dùng user hiện tại B.

### 14.1. Đừng dựa vào duy nhất onPurchasesUpdated

App có thể crash/restart, user chuyển thiết bị hoặc purchase được hoàn tất ngoài màn hình. Khi BillingClient sẵn sàng, query purchases theo loại sản phẩm có thể được dùng để phát hiện proof cần đối chiếu; backend nhận webhook/RTDN và cập nhật ledger riêng. **RESTORE** là cơ hội xác minh lại, không phải request grant tự động cho account B.

### 14.2. Ẩn purchaseToken

purchaseToken là proof giá trị. Đừng đưa token vào logcat, event analytics, error screens, Intent extra tới app khác, hoặc báo cáo hỗ trợ nguyên văn. Khi cần tra cứu sự cố, dùng fingerprint hash ngắn được bảo vệ và operation ID nội bộ.

## 15. Backend: verify Google phải so từ store result, không từ client

Pseudo-code độc lập framework:

~~~text
verifyGooglePurchase(authenticatedPrincipal, purchaseToken,
                     optionalClientProductHint):

    expectedApp = serverConfig.playPackageName

    if proof is too long, malformed or rate-limited:
        return INVALID_INPUT

    product = googlePlayDeveloperApi.productsV2.get(
        packageName = expectedApp,
        token = purchaseToken
    )

    if product is not a product token:
        subscription = googlePlayDeveloperApi.subscriptionsV2.get(
            packageName = expectedApp,
            token = purchaseToken
        )
        verified = normalizeSubscription(subscription)
    else:
        verified = normalizeOneTimeProduct(product)

    if provider temporarily unavailable:
        return RETRYABLE_VERIFICATION_ERROR

    if verified.purchaseState is not eligible:
        return PENDING_OR_INVALID

    if verified.appPackage != expectedApp:
        return APP_ID_MISMATCH

    if verified.productItems not allowed in server catalog:
        return PRODUCT_MISMATCH

    if verified.obfuscatedAccountMarker present:
        compare against server expected marker for authenticated principal

    begin database transaction:
        lock proof identity and linked purchase identities
        reject conflicting existing owner
        enforce line item, quantity and entitlement policy
        insert verified purchase event idempotently
        apply entitlement exactly once
        write acknowledgement outbox when required
    commit

    return SERVER_ENTITLEMENT_SNAPSHOT
~~~

**Không phải mã chạy được:** Tên APIs ở pseudo-code mô tả adapters, không phải method signatures của một SDK cụ thể. Khi product lookup thất bại, **phân biệt not-found với 401/403 cấu hình server, 429 và 5xx**; không tự thử mọi endpoint vô hạn. Subscription/products V2 endpoint được chọn theo loại đã xác định từ client catalog/Play message, với xử lý lỗi rõ và không suy “token này gian lận” từ timeout.

### 15.1. Product hint mismatch

Nếu client nói fr_premium_monthly_android nhưng Play trả fr_export_credit_pack, **reject hoặc process theo verified product policy được phép, không grant Premium theo hint**. Đừng để client tự tạo product category với giá cao hơn.

### 15.2. Google credentials bị lỗi

401/403 từ Google API có thể là lỗi OAuth/service account permission của backend, không nhất thiết là user fraud. Trả PENDING_VERIFICATION hoặc trạng thái service unavailable có retry; đừng revoke mọi user đang có entitlement hợp lệ chỉ vì backend mất quyền gọi Developer API trong vài phút.

## 16. Google acknowledgement và consume: hoàn tất sau giao quyền

Google yêu cầu acknowledgement đúng thời hạn cho các giao dịch cần xác nhận; purchase initial không được acknowledge có nguy cơ bị auto-refund sau thời hạn theo chính sách Google (thường ba ngày tính từ khi chuyển PURCHASED). Để tránh lệ thuộc client online, backend nên:

~~~text
1. Google validates purchase state and product.
2. Backend binds purchase to rightful account.
3. Backend durably grants item/entitlement in DB.
4. Backend writes ACK_REQUIRED in an outbox.
5. Worker calls Google acknowledge/consume when needed.
6. On success, mark ACKED; on timeout recheck store state.
7. If retries fail, alert and reconcile before refund deadline.
~~~

Subscription **renewal** thông thường không phải acknowledge lại như initial subscription purchase. Consumable dùng consume để cho phép mua lại khi đã giao credits; non-consumable/subscription thường dùng acknowledge. **Không gọi acknowledge như bằng chứng đã giao quyền** trước khi local effect commit.

### 16.1. Crash sau DB commit, trước acknowledge

Nếu server crash tại bước 4–5, outbox còn ACK_REQUIRED; worker tiếp tục sau restart. Nếu ack đã hoàn tất nhưng response mất, query trạng thái acknowledgement rồi xử lý idempotently. Không tạo một lượt Premium mới khi retry ack.

### 16.2. Phát hiện giao dịch không đủ điều kiện

Nếu store state PENDING, product mismatch, binding conflict hoặc fraud checks fail, **không grant và không acknowledge/consume như đã giao hàng**. Với các trường hợp fraud/rejected fulfillment, áp quy trình revoke/refund chính thức theo hướng dẫn Google, không âm thầm ghi thành purchase accepted.

## 17. Apple StoreKit 2: verified trên thiết bị và signed JWS

StoreKit 2 Product.purchase(options:) có thể trả:

- success(VerificationResult.verified(transaction)): StoreKit đã xác minh transaction trên thiết bị;
- success(.unverified(transaction, error)): không vượt kiểm tra StoreKit, không mở khóa dựa vào nó;
- pending: chờ approval/Ask to Buy hoặc hoàn tất thanh toán, chưa grant;
- userCancelled: user hủy, không phải fraud;
- lỗi khác: có thể liên quan mạng, store, config hoặc entitlement.

Giao dịch StoreKit 2 có **jwsRepresentation** dạng compact JWS. Backend có thể xác minh JWS trực tiếp bằng App Store Server Library hoặc gọi App Store Server API khi cần lấy trạng thái mới nhất.

### 17.1. Không tự tạo chữ ký cho giao dịch mua

Apple ký transaction; client không tự ký một JSON do nó đặt productId/expiry rồi gửi để server chấp nhận. App account token là giá trị liên kết do ứng dụng đưa vào purchase options, không phải public key xác minh chữ ký.

### 17.2. JWS là chuỗi ba phần

~~~text
BASE64URL(protected-header)
.
BASE64URL(signed-payload)
.
BASE64URL(signature)
~~~

**Chỉ Base64URL-decode payload là chưa verify.** Một attacker có thể thay payload rồi giữ một signature vô nghĩa. Trước khi tin productId/appAccountToken/expiresDate, backend phải xác minh chữ ký/chứng chỉ theo contract Apple.

## 18. Swift: gắn appAccountToken vào purchase options

Với StoreKit 2, Product.PurchaseOption.appAccountToken nhận **UUID** do app/server quản lý để liên kết với account.

~~~swift
import StoreKit
import Foundation

struct AuthenticatedPurchaseContext {
    let accountId: String
    let accountTokenUUID: UUID
    let sessionGeneration: Int
}

protocol SignedProofSubmitter {
    func submitSignedTransaction(
        _ jws: String,
        owner: AuthenticatedPurchaseContext
    ) async throws -> ServerEntitlementDecision
}

enum ServerEntitlementDecision {
    case granted
    case pending
    case bindingConflict
    case rejected
    case cancelled
}

func purchasePremium(
    product: Product,
    owner: AuthenticatedPurchaseContext,
    submitter: SignedProofSubmitter
) async throws -> ServerEntitlementDecision {
    let result = try await product.purchase(
        options: [
            .appAccountToken(owner.accountTokenUUID)
        ]
    )

    switch result {
    case .success(let verification):
        switch verification {
        case .verified(let transaction):
            // jwsRepresentation is signed store evidence;
            // the backend still decides entitlement & owner.
            let decision = try await
                submitter.submitSignedTransaction(
                    transaction.jwsRepresentation,
                    owner: owner
                )

            if case .granted = decision {
                await transaction.finish()
            }
            return decision

        case .unverified:
            return .rejected
        }

    case .pending:
        return .pending

    case .userCancelled:
        return .cancelled

    @unknown default:
        return .pending
    }
}
~~~

**Skeleton, không phải checkout production:** Bỏ qua price UI, transaction updates, restore và retries; userCancelled được xử lý riêng thành **CANCELLED**, không phải fraud hoặc purchase verification failure. Không catch network error rồi tự finish; nếu backend chưa persist/deliver, cần retry trên unfinished transactions. Owner truyền vào submitter phải được kiểm tra với login session hiện tại và **không tự thay** khi user B đăng nhập.

### 18.1. Vì sao appAccountToken không phải accountId?

UUID giúp Apple trả lại một marker do app đặt; không gửi email/username thật. Backend nên cấp/giữ một UUID opaque liên kết tài khoản có quy tắc rõ. Không tự cấp một UUID mới mỗi lần retry của cùng account nếu cần đối chiếu lịch sử, trừ khi server có mapping tương ứng.

### 18.2. StoreKit finish không giống ack của Google

Transaction.finish() báo StoreKit rằng đã hoàn tất workflow giao nội dung/quyền. Nó không là bằng chứng Apple đã ký khác, và không có nghĩa server đã gửi email/đã kiểm tra tenant. Trước khi finish, bảo đảm backend effect đã durable hoặc có quy trình giao hàng theo hướng dẫn Apple.

## 19. Backend: xác minh Apple JWS đúng lớp mật mã

Backend nên dùng **App Store Server Library** phù hợp ngôn ngữ có khả năng verifyAndDecodeTransaction, verifyAndDecodeRenewalInfo hoặc API verifier tương đương. Một triển khai đầy đủ cần:

1. Parse compact JWS với giới hạn kích thước, thuật toán/chứng chỉ hợp lệ.
2. Kiểm tra certificate chain x5c, chữ ký và trust anchor Apple, constraints/signing date theo library contract.
3. Không chấp nhận header alg=none hoặc key tự chỉ định bởi client.
4. Kiểm tra transaction signed payload sau khi verify, không tin decoded payload trước verify.
5. So bundleId với app ID backend cấu hình; so appAppleId khi áp dụng.
6. So environment production/sandbox và nguồn chứng chỉ/endpoint.
7. So productId với store catalog allowlist, loại subscription/one-time.
8. So transactionId/originalTransactionId, appAccountToken, ownership type.
9. Kiểm tra purchaseDate, expiresDate, revocationDate và các trạng thái mới nhất từ server API khi cần.
10. Gắn với authenticated account, chống replay, commit một entitlement effect đúng policy.

**Không tự viết một hàm verifyApple() chỉ làm Base64URL-decode**. Hãy dùng thư viện chính thức và test chain trust/expired cert/invalid signature/environment; tránh tự nhận một chứng chỉ bất kỳ nhúng trong x5c là Apple.

### 19.1. Chữ ký hợp lệ không đồng nghĩa còn Premium

Một signed transaction của tuần trước vẫn có thể xác minh chữ ký dù subscription hôm nay bị revoked. Đừng từ chối JWS chỉ vì nó không mới theo vài phút tùy tiện; dùng **store state và timestamp/notification history mới nhất** để xác định entitlement hiện hành.

### 19.2. Apple API JWT khác transaction JWS

Backend gọi **App Store Server API** bằng developer API authentication JWT được ký bằng private key/cấu hình từ App Store Connect. Transaction JWS do Apple ký là **proof** của store. Chúng là hai loại chữ ký có mục đích khác nhau; không đưa developer private key vào app hoặc dùng appAccountToken làm secret của JWT.

## 20. Apple transaction identity và subscription lineage

Các trường thường dùng trong verified JWSTransactionDecodedPayload:

| Trường | Vai trò |
| --- | --- |
| transactionId | Unique ID cho giao dịch cụ thể/renewal; chống grant trùng |
| originalTransactionId | Liên kết các giao dịch trong subscription chain |
| productId | Store product đã bán |
| bundleId | App owner identity |
| appAppleId | App Store app identity khi có/áp dụng |
| environment | Production/Sandbox |
| appAccountToken | UUID do ứng dụng cấp lúc purchase nếu có |
| purchaseDate | Mốc mua, không tự quyết định đang active |
| expiresDate | Hết hạn subscription cho kỳ đã ký |
| revocationDate/revocationReason | Refund/revoke; điều chỉnh quyền |
| inAppOwnershipType | Mua trực tiếp hay family-shared khi hỗ trợ |
| signedDate | Thời điểm ký payload, dùng đối chiếu/kiểm tra |
| offerType/offerIdentifier | Thông tin chương trình ưu đãi, không thay product mapping |

### 20.1. Hai khóa uniqueness khác mục tiêu

- **transactionId** xác định transaction/renewal cụ thể, phù hợp dedupe từng event/effect.
- **originalTransactionId** liên kết subscription qua thời gian; dùng để tìm quyền cuối kỳ và chống tạo entitlement gốc mới mỗi renewal.

Không đặt UNIQUE(originalTransactionId) trên mọi transaction history rows nếu muốn lưu nhiều renewal events hợp lệ; đặt một bảng chain riêng và unique per transaction event.

### 20.2. Purchase ownership và family-sharing

Giao dịch có thể có family-sharing semantics. Không coi family-sharing một proof được phép copy cho vô hạn accounts. Xác minh ownership, eligibility và account-specific entitlements theo contract, lưu chain/holder rõ ràng. Nếu sản phẩm chưa hỗ trợ Family Sharing, cần hành vi có giải thích và không lách entitlement.

## 21. Swift: không bỏ qua Transaction.updates và unfinished

StoreKit 2 có thể cung cấp các giao dịch hoàn tất ngoài purchase callback: gia hạn, Ask to Buy, restore, chuyển thiết bị. App nên nghe **Transaction.updates** khi chạy và xử lý **Transaction.unfinished** khi khởi động.

~~~swift
import StoreKit

final class StoreKitEventCoordinator {
    private var updatesTask: Task<Void, Never>?

    func start(
        onVerified: @escaping @Sendable (
            Transaction
        ) async -> Void
    ) {
        updatesTask?.cancel()
        updatesTask = Task {
            for await result in Transaction.updates {
                if Task.isCancelled { break }
                switch result {
                case .verified(let transaction):
                    await onVerified(transaction)
                case .unverified:
                    // Do not unlock.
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

**Production requirements:** Store Coordinator nên sống đủ lâu trong app, không gắn vào một SwiftUI View ngắn hạn; cũng cần duyệt Transaction.unfinished/restore vào cùng backend verifier. Không tự finish chỉ vì nhận event; chỉ finish sau khi durable fulfillment theo policy. AppAccountToken có thể vắng từ các transaction cũ/ngoài app; cần server claim policy đúng, không gán tự động cho currentUser.

## 22. Restore purchase không phải lỗ hổng account takeover

Khi user đổi thiết bị hoặc cài lại app, storefront account có thể trả transaction đã mua. Một sản phẩm hợp lệ có thể thiếu appAccountToken/obfuscatedAccountId từ phiên bản cũ.

**Luồng restore:**

1. User bấm “Khôi phục giao dịch” hoặc app khởi tạo cơ chế được store hỗ trợ.
2. Client lấy purchase token / verified signed transactions phù hợp.
3. Gửi evidence đến backend qua authenticated session account hiện hành.
4. Backend verify store identity, app ID, product, lifecycle.
5. Tra server ledger xem proof/chain đã gắn owner nào.
6. Nếu owner trùng → rehydrate entitlement, trả snapshot; không cấp trùng.
7. Nếu owner khác → ACCOUNT_BINDING_CONFLICT; không tự chuyển.
8. Nếu chưa có owner và marker vắng → áp claim policy đã công bố (có thể cần support/review).
9. Không cần yêu cầu user mua lại trước khi có cơ hội kiểm tra quyền hợp lệ.

### 22.1. User có thể dùng cùng Apple/Google store account cho nhiều app accounts?

Có thể xảy ra trên thiết bị chung. Nhưng khả năng store trả proof **không tự cấp quyền chuyển nhượng** trong sản phẩm của bạn. Product phải xác định policies: một subscription cho một account, cho nhiều seats, chuyển account một lần qua support, hoặc Family Sharing theo điều kiện. Cần triển khai để tránh cả gian lận lẫn khóa nhầm user trả tiền.

### 22.2. App transaction ID không thay purchase ID

Apple có appTransactionId dùng nhận diện app download transaction/account trong các use cases; **không tự dùng nó thay transactionId/originalTransactionId của mọi in-app purchase**. Chọn đúng định danh cho từng effect và subscription chain.

## 23. Backend schema: evidence, binding, entitlement, effects

Một schema khái niệm:

~~~text
PurchaseProof:
    proofId: internal UUID
    store: GOOGLE_PLAY | APP_STORE
    appIdentifier: canonical
    environment: PRODUCTION | SANDBOX | TEST
    externalPurchaseKeyHash: unique per store/app/env
    externalTransactionId?
    originalTransactionId?
    encryptedRawProofRef?           # only if requery needs raw token
    productType
    verifiedProductId
    verifiedPayloadFingerprint
    verifierVersion
    verifiedAt
    latestStoreState
    latestStoreStateVersion?
    expiresAt?
    revokedAt?
    boundAccountId?
    boundTenantId?
    createdAt / updatedAt

PurchaseEvent:
    storeEventIdentity: unique
    purchaseProofId
    eventType
    verifiedEffectiveAt
    rawNotificationRefEncrypted?
    processedAt
    processingResult

Entitlement:
    entitlementId
    accountId
    tenantId? / scope
    entitlementCode
    sourceStore
    sourcePurchaseProofId / sourceLineage
    state: ACTIVE | GRACE | SUSPENDED | EXPIRED | REVOKED
    validFrom
    validUntil?
    revision
    updatedAt

GrantEffect:
    effectKey: unique
    accountId
    entitlementCode
    effectType
    quantity?
    committedAt

StoreActionOutbox:
    purchaseProofId
    action: ACKNOWLEDGE | CONSUME | RECONCILE | ...
    state: PENDING | IN_PROGRESS | DONE | RETRYABLE
    attempts / nextEligibleAt
~~~

**Lưu ý:** Đối với Google, server có thể cần giữ raw purchaseToken được mã hóa để gọi Developer API; **hash để index uniqueness** không đủ thay raw token cho network requery. Store event JWS có thể chứa thông tin riêng tư; lưu hạn chế, retention chặt và không log payload.

### 23.1. Unique constraints

Các ràng buộc nên có:

- Google: UNIQUE(store, appIdentifier, environment, purchaseTokenDigest) cho purchase identity.
- Apple: UNIQUE(store, appIdentifier, environment, transactionId) cho transaction history.
- Subscription lineage: UNIQUE(store, appIdentifier, environment, originalTransactionId) trong bảng lineage, **không** trong bảng từng renewal transaction.
- UNIQUE(effectKey) để một purchase line/quantity hoặc renewal không tạo nhiều credits/grants.
- Unique active ownership binding hoặc row-level lock để A và B không cùng claim.
- Webhook delivery ID unique khi provider có stable ID; xử lý không phụ thuộc order arrival.

## 24. Atomic binding và entitlement commit

Cùng một token Play được gửi từ A và B đồng thời. Nếu code đọc “chưa có owner”, rồi hai transactions insert không có lock, cả hai có thể được grant.

~~~text
Transaction T1 (A): SELECT owner WHERE proofKey=P → none
Transaction T2 (B): SELECT owner WHERE proofKey=P → none
T1: grant A
T2: grant B
~~~

**Giải pháp:** Unique proof row và database row lock/serializable transaction/advisory lock theo purchase identity; effect idempotency. Một flow:

~~~text
begin transaction
    SELECT / INSERT purchase_identity WITH UNIQUE constraint
    lock purchase_identity row
    if existing boundAccountId is not null and != authenticatedUser:
        return ACCOUNT_BINDING_CONFLICT
    validate verified product and expected binding marker
    bind owner if empty and claim policy allows
    UPSERT purchase event with unique external transaction key
    INSERT entitlement_effect ON CONFLICT DO NOTHING
    recompute entitlement from verified lifecycle
    enqueue store acknowledgement if required
commit
~~~

Đừng giữ database lock trong khi gọi Google/Apple API qua Internet nếu có thể tránh: verify outside transaction, sau đó revalidate freshness/consistency và commit với transaction ngắn; có path reconcile khi store state thay đổi giữa verify và commit.

### 24.1. Một request hoàn tất nhưng response bị mất

Client retry cùng purchaseToken/JWS. Backend đọc verified proof record đã commit và trả **cùng entitlement revision**, không grant lần hai. Nếu gặp conflict, trả reason an toàn, không tiết lộ account/email đang giữ purchase.

## 25. Apple appAccountToken: điểm neo account khi ký giao dịch

Khi purchase(options: [.appAccountToken(uuid)]), Apple trả lại appAccountToken trong verified transaction khi được cung cấp. Backend đối chiếu UUID này với mapping account A.

~~~text
server account A → UUID opaque token T
client calls Product.purchase(appAccountToken: T)
Apple signed JWS has appAccountToken: T
backend verifies Apple signature
backend compares T to authoritative account A mapping
backend records purchase lineage → account A
~~~

**Lưu ý ngoại lệ:** appAccountToken có thể nil với giao dịch cũ, ngoài app, family sharing hoặc user mua trước khi feature được triển khai. Apple có App Store Server API **Set App Account Token** cho các điều kiện hỗ trợ; nhưng vì có cơ chế cập nhật marker nên appAccountToken **không phải chứng cứ bất biến tuyệt đối về người sở hữu từ ngày đầu**. Phải kết hợp server binding history, unique constraints và authorization policy.

### 25.1. UUID không phải token truy cập

UUID appAccountToken là marker correlation. Đừng sử dụng nó làm API bearer secret, đừng suy rằng ai biết UUID có quyền vào tài khoản. Backend session, quyền report và identity binding vẫn phải kiểm tra.

## 26. Thuê bao là một state machine, không phải cờ purchased

Một giao dịch được store xác nhận có thể thay đổi quyền theo thời gian.

~~~mermaid
stateDiagram-v2
    [*] --> NOT_PURCHASED
    NOT_PURCHASED --> PENDING: User starts checkout
    PENDING --> VERIFYING: Store completes payment
    VERIFYING --> ACTIVE: Proof valid, bound to owner
    VERIFYING --> CONFLICT: Owner/product mismatch
    VERIFYING --> VERIFY_RETRY: Provider temporarily unavailable
    ACTIVE --> GRACE: Billing recovery grace
    GRACE --> ACTIVE: Payment recovered
    GRACE --> ON_HOLD: Grace ended
    ACTIVE --> CANCELED_ENTITLED: Renewal cancellation
    CANCELED_ENTITLED --> EXPIRED: Paid time ends
    ON_HOLD --> ACTIVE: Payment recovered
    ACTIVE --> REVOKED: Refund or revocation
    VERIFY_RETRY --> VERIFYING: Retry same proof
~~~

Đây là **domain abstraction**, không phải enum nguyên văn của Google/Apple. Subscription PENDING **không được cấp**; Google subscription IN_GRACE_PERIOD thông thường còn entitlement, ON_HOLD thường mất quyền; CANCELED có thể vẫn dùng tới lineItems[].expiryTime. Apple signed transaction có thể hợp lệ về chữ ký nhưng đã expiresDate trong quá khứ hoặc bị revocationDate.

### 26.1. Ma trận chuyển quyền

| Trạng thái đã xác minh | Kết quả backend |
| --- | --- |
| Play PENDING | PENDING_PAYMENT, chưa grant |
| Play PURCHASED one-time và product/binding đúng | Grant đúng item/quantity idempotently |
| Play subscription ACTIVE và chưa hết expiry | ACTIVE |
| Play IN_GRACE_PERIOD | Thường tiếp tục entitlement theo chính sách grace |
| Play ON_HOLD / PAUSED | Tạm ngừng quyền theo trạng thái và hợp đồng |
| Play CANCELED, expiry tương lai | Quyền có thể còn tới paid-through date |
| Play EXPIRED / revoked | Không cấp quyền mới, thu hồi phù hợp |
| Apple JWS invalid signature | REJECT_UNVERIFIED |
| Apple JWS valid, product/app đúng, nonrevoked, active | Grant theo store status và owner |
| Apple billing grace hợp lệ | Thực hiện grace policy đã xác minh |
| Apple refunded/revoked | Recompute/thu hồi quyền |
| Store API tạm unavailable | VERIFY_RETRY; không tự kết luận gian lận |

**Đừng đánh đồng user hủy auto-renew với hoàn tiền:** Đã trả tiền tới cuối kỳ thường vẫn có quyền. Ngược lại bị revoke/chargeback có thể cần ngừng ngay.

## 27. Google Real-time Developer Notifications (RTDN)

Google Play RTDN qua **Cloud Pub/Sub** báo sự kiện đổi trạng thái. Theo tài liệu Google, phải hỏi lại **Google Play Developer API** sau RTDN để có trạng thái đầy đủ, không dùng riêng loại notification làm kết luận.

~~~mermaid
sequenceDiagram
    participant G as Google Play
    participant Q as Cloud Pub/Sub
    participant H as Authenticated Webhook
    participant A as Play Developer API
    participant DB as Purchase Ledger
    G->>Q: Purchase/renewal/refund signal
    Q->>H: Push or pull event
    H->>H: Verify authenticated delivery
    H->>DB: Persist dedupe key / reconcile job
    H->>A: subscriptionsv2.get or productsv2.get
    A-->>H: Latest provider state
    H->>DB: Product + owner + state reconciliation
    DB-->>H: Idempotent entitlement update
~~~

**Bảo mật:** Pub/Sub push request cần xác thực delivery identity/audience phù hợp; Base64 data do người gửi cung cấp không là chữ ký purchase. Store response mới là nguồn authoritative.

### 27.1. Duplicates và events không theo thứ tự

- Lưu Pub/Sub message ID và purchase identity.
- ACK delivery khi công việc đã được ghi bền vững theo contract.
- 429/5xx của Google API → outbox retry/backoff.
- Cùng event gửi lại → không cộng credit lặp.
- Event cũ tới muộn → không ghi đè snapshot mới bằng trạng thái cũ.
- Khi linkedPurchaseToken xuất hiện, reconcile chain và owner trước khi grant.
- Nếu token chưa có ledger owner, thực hiện claim policy, không tự gắn vào current user tưởng tượng.

### 27.2. One-time refund vẫn ảnh hưởng entitlement

Non-consumable/consumable cũng có thể refunded, voided hoặc chargeback. Dùng cơ chế **Voided Purchases API**, notification và trạng thái verified tương ứng khi áp dụng, để xử lý thu hồi/negative credit theo policy. Consume không xóa purchase history hoặc idempotency ledger.

## 28. App Store Server Notifications V2 (ASSN V2)

Apple gửi **signedPayload** là JWS. Bên trong có thể có **signedTransactionInfo** và **signedRenewalInfo** được ký riêng.

~~~mermaid
sequenceDiagram
    participant A as App Store
    participant H as FieldReports Webhook
    participant V as Apple Signed Data Verifier
    participant S as App Store Server API
    participant DB as Ledger
    A->>H: POST signedPayload
    H->>V: Verify outer JWS and certificate trust
    V-->>H: Verified notificationUUID, type, subtype
    H->>V: Verify nested signed data
    V-->>H: Verified product/transaction/renewal
    H->>DB: Record idempotent event
    H->>S: Fetch latest status if necessary
    S-->>H: Authoritative transaction/status data
    H->>DB: Recompute entitlement and ownership
~~~

**Không** Base64URL-decode signedPayload rồi grant, vì signature có thể giả. Xác minh source/app identity/environment trước khi xử lý event.

### 28.1. Ba định danh khác chức năng

- **notificationUUID:** dedupe một notification V2 bị giao lặp.
- **transactionId:** dedupe một transaction/renewal effect.
- **originalTransactionId:** nhóm subscription lineage và tìm current entitlement.

Các notifications có UUID khác nhau vẫn có thể liên quan cùng transaction. Dùng cả notification ID lẫn transaction/effect unique constraints.

### 28.2. Đừng lấy notification tới cuối cùng làm current state

DID_RENEW có thể tới sau EXPIRED hoặc REFUND do delay. Lấy signed effective time và query latest subscription statuses/transaction history khi cần, không cập nhật entitlement kiểu last-arrived-wins.

### 28.3. Sandbox/production separation

JWS chứa environment. Khi gọi App Store Server API cần endpoint đúng production hoặc sandbox. Nếu chưa biết environment, Apple có quy trình thử production rồi fallback sandbox **chỉ với transaction-not-found code phù hợp**; không chuyển sang sandbox ngẫu nhiên khi production trả 401/403/429.

## 29. FieldReports: An mua, Bình phát lại proof

~~~mermaid
sequenceDiagram
    actor A as An, account A/X
    participant C as FieldReports Client
    participant P as Google Play / App Store
    participant B as Billing Backend
    participant V as Store Verifier
    participant L as Purchase Ledger
    actor X as Bình, account B/Y
    A->>C: Subscribe Premium
    C->>P: Buy with marker for A
    P-->>C: purchaseToken / signed JWS
    C->>B: Verify proof, authenticated A
    B->>V: Source + app + product + state check
    V-->>B: Verified purchase, binding marker A
    B->>L: Unique proof, bind A, grant premium_reports
    B-->>C: ACTIVE for A
    Note over C: A logout, B login
    X->>C: Resubmit old proof
    C->>B: Verify proof, authenticated B
    B->>L: Existing owner A != B
    L-->>B: ACCOUNT_BINDING_CONFLICT
    B-->>C: Generic conflict/support flow
~~~

**Proof vẫn có thể là thật**, nhưng B không được sử dụng. Trả thông báo trung tính để không tiết lộ tên/email của A. Nếu An đăng nhập A trên thiết bị mới rồi restore, server có thể trả entitlement đã bind A mà không grant thêm effect.

### 29.1. Android linked token thuộc account khác

Nếu subscription upgrade token mới nói linkedPurchaseToken thuộc A nhưng request từ B, **không tự chuyển chuỗi sang B**. Cần account conflict handling/review; không để cả A và B cùng sở hữu một chain.

### 29.2. Apple appAccountToken đã có thể thay đổi qua API

Apple có endpoint Set App Account Token cho điều kiện được hỗ trợ, do đó không coi marker hiện tại là chứng cứ lịch sử **bất biến tuyệt đối**. Kết hợp account binding ledger và entitlement history, không overwrite owner chỉ vì marker mới trong transaction.

## 30. Tam giác xác minh: Store proof × Product × Account

| Verified proof | Verified product | Owner | Quyết định |
| --- | --- | --- | --- |
| Play token PURCHASED, package đúng | Premium monthly | A với marker A | Grant nếu catalog/lifecycle hợp lệ |
| Play token PURCHASED | Export credits | A | Chỉ grant credits, không Premium |
| Play token PENDING | Premium | A | Chưa grant |
| Play token hợp lệ đã gắn A | Premium | B | Binding conflict |
| Play token mới linked token A | Premium | B | Không auto transfer chain |
| Apple JWS chữ ký đúng | Premium monthly | A với appAccountToken A | Grant/renew theo current state |
| Apple JWS chữ ký sai | Premium | A | Reject |
| Apple JWS bundleId khác | Premium-like | A | App mismatch |
| Apple JWS sandbox gửi production | Premium | A | Không cấp paid production |
| Apple JWS hết hạn hoặc revoked | Premium | A | Không tiếp tục quyền trái store state |
| Apple purchase family-shared | Eligible product | User liên quan | Áp ownership policy, không tùy tiện replay |
| Apple proof đúng nhưng ledger đã gắn A | Premium | B | Binding conflict |

**Không để client tự sửa productId/accountId/expiresAt** để giải quyết conflict. Backend xác minh mọi cạnh của tam giác.

## 31. Token/JWS là chứng cứ có giá trị, cần bảo vệ

- Truyền qua HTTPS, không qua URL query, deep link hoặc clipboard.
- Không log raw purchaseToken, signed JWS, store credential, Apple API JWT.
- Không nhúng Google service-account key hoặc Apple App Store Server API signing private key vào ứng dụng.
- Hash purchaseToken cho unique index; lưu raw token **mã hóa** nếu cần gọi Developer API sau này.
- Giới hạn kích thước request, rate-limit verification endpoint, audit abusive reuse.
- Redact request body ở API gateways, proxies, APM tracing và crash analytics.
- Không phản hồi conflict với email/tên của người đang giữ purchase.
- Lưu provider evidence retention theo luật/chính sách và access least privilege.
- Không coi appAccountToken/obfuscatedAccountId là bearer authentication token.
- Không dùng orderId thay purchaseToken làm primary key.
- Kiểm soát developer API secrets bằng secret manager/KMS và rotate có quy trình.
- Token/JWS hợp lệ **có thể bị replay**: chữ ký không tự chống việc sử dụng hai lần, ledger mới làm việc đó.

## 32. Provider outage không có nghĩa khách hàng chưa mua

Nếu backend chưa xác minh được khi Google API/Apple API timeout:

~~~text
PROOF_RECEIVED
→ VERIFYING
→ RETRYABLE_PROVIDER_ERROR
→ PENDING_VERIFICATION
→ RECONCILE_WITH_STORE
→ VERIFIED_AND_BOUND
→ ENTITLEMENT_ACTIVE
~~~

Hiển thị “Đang kiểm tra giao dịch” và cho retry/restore. Đừng bắt user mua lại ngay; cũng không tự mở Premium vô điều kiện chỉ vì client nói success.

### 32.1. Những outcome khác nhau

| Sự cố | Hành vi |
| --- | --- |
| Provider 429/5xx | Retry bounded/backoff; giữ proof |
| Backend OAuth 401/403 khi gọi Google | Sửa server configuration, không gán user fraud |
| Apple JWS signature invalid | Reject proof, không tự retry bằng bản payload đã sửa |
| Proof valid nhưng account mismatch | Binding conflict/support flow |
| Session FieldReports hết hạn | Chờ login đúng owner, không lấy token B |
| Server commit nhưng response mất | Retry same proof; trả cùng entitlement revision |
| Initial Play purchase chưa acknowledge | Ưu tiên worker ack trước store deadline |
| Apple StoreKit transaction chưa finish | Resume unfinished after durable fulfillment |
| Không có mạng ở client | Giữ evidence trong private outbox theo policy, không log |

### 32.2. Caching quyền trả phí khi offline

Một entitlement snapshot do backend từng xác minh có thể được cache theo TTL/account để UX offline hoạt động **trong phạm vi đã công bố**; không có nghĩa server endpoints được bỏ qua AuthZ. Khi refund/revocation và app offline, tính năng offline có thể tạm hiển thị snapshot cũ theo policy có giới hạn; phải reconcile khi online và tuyệt đối không tiếp tục quyền vô thời hạn.

## 33. Đổi gói, gia hạn, hoàn tiền và nhiều line items

### 33.1. Google linkedPurchaseToken

Khi Play trả linkedPurchaseToken:

1. Tìm linked token trong ledger.
2. Kiểm tra owner consistency giữa cũ và mới.
3. Tính hiệu lực replacement/deferred items đúng store state.
4. Gỡ entitlement trùng từ token cũ khi nó đã bị thay thế theo policy.
5. Không mở hai quyền paid trên hai accounts từ cùng lineage.
6. Lưu history để giải quyết support/refund, không đơn giản xóa mọi dấu vết.

### 33.2. Apple subscription lineage

- Mỗi renewal có transactionId mới, thường cùng originalTransactionId.
- Cập nhật quyền bằng verified dates/status/revocation, không chỉ nhận notification type.
- Family sharing/ownership cần policy riêng, không tự chuyển giao vô hạn.
- appAccountToken có thể nil hoặc được cập nhật; binding history vẫn quan trọng.
- Refund một kỳ không nhất thiết xóa mọi transaction history; entitlement reducer tính current state phù hợp.

### 33.3. Consumables khác subscriptions

Consumable credits sử dụng **quantity ledger** có unique effect key, không dùng active-until một cách máy móc. Subscription dùng **validity interval/state**; non-consumable có thể không có expiry nhưng vẫn có refund/revocation. Một hàm grantEverythingOnPurchased() là sai kiến trúc.

## 34. Premium API vẫn cần AuthZ trên báo cáo

Ví dụ An gọi:

~~~http
POST /api/v1/reports/R-104/export-high-quality
Authorization: Bearer <SESSION_A>
~~~

Backend kiểm tra:

1. Session account A hợp lệ.
2. A thuộc tenant X và có quyền export R-104.
3. Entitlement premium_reports của A đang được cho phép.
4. Report chưa bị xóa/thu hồi hoặc policy không cấm export.
5. Quota, rate limit và audit của thao tác.
6. Nếu tạo tài nguyên mới, có idempotency nếu cần.

**Không được tin:** Header Is-Premium=true; một Boolean trong SharedPreferences; screenshot receipt; hoặc Google/Apple store account đang đăng nhập trên điện thoại nhưng không có binding backend.

### 34.1. Cờ tính năng và doanh nghiệp cấp license

Một remote feature flag có thể bật UI nhưng không phải store purchase. Nếu doanh nghiệp trả tiền ngoài store hoặc dùng free trial theo quy định nền tảng, mô hình entitlement phải có **issuer/source** riêng và policy rõ; không giả một purchaseToken không tồn tại.

## 35. Crash recovery: không mất giao dịch đã trả, không grant trùng

| Điểm lỗi | Phục hồi |
| --- | --- |
| Client chết sau store charge trước khi gửi proof | StoreKit Transaction.updates/unfinished; Play queryPurchasesAsync |
| Server verify xong trước DB commit | Retry verify + unique transaction |
| DB commit rồi response mất | Replay same evidence → same entitlement |
| DB grant thành công nhưng Play ack chưa làm | Durable acknowledgement outbox |
| Play ack xong nhưng response mất | Recheck acknowledgementState, không grant lại |
| Apple giao nội dung nhưng chưa finish | Resume unfinished transaction, verify prior fulfillment |
| Webhook và client verification tới cùng lúc | Lock purchase identity, unique effect key |
| Refund notification trễ hoặc lặp | Query/reconcile current store state |
| Account A logout, B login trước callback | Captured owner, session-generation guard |
| Signed proof thiếu binding marker từ legacy purchase | Manual/restore claim policy, audit |
| Provider API bị throttled | Exponential backoff, no false fraud |
| Subscription expired nhưng local app offline | Time-bounded cached policy, server AuthZ ở online endpoints |

Bài học về độ tin cậy: **Cửa hàng, backend và app là ba hệ thống độc lập**. Một transaction phải có đường tiếp tục sau crash ở bất cứ điểm nào, không chỉ khi happy-path callback được gọi đúng một lần.

## 36. Ma trận 80 ca kiểm thử xác minh và ràng buộc giao dịch

Các ca sau kiểm tra **kết quả kinh doanh đúng** và ngăn lộ quyền, không chỉ kiểm tra StoreKit/BillingClient có gọi callback. Cần chạy sandbox/license tester và backend staging tách biệt production; dùng fake provider responses cho fault injection, thiết bị thật cho lifecycle, cửa hàng thật/test cho kiểm tra tích hợp. Không dùng token/JWS thật trong báo cáo lỗi công khai.

| Mã | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| **PAY01** | Client gửi purchaseSuccessful=true không có proof | Backend reject, không grant |
| **PAY02** | Client sửa productId monthly thành annual | Server so verified product + catalog, không nâng quyền |
| **PAY03** | Client sửa expiresAt 2099 | Ignored; use verified expiry |
| **PAY04** | Client body.accountId=B, bearer session A | Không grant B; reject/mismatch |
| **PAY05** | Client gửi đúng token nhưng không authenticated | 401, không tiết lộ purchase record |
| **PAY06** | Client gửi proof quá dài hoặc malformed | 400/rate-limit, không gọi store vô hạn |
| **PAY07** | Play purchaseToken hợp lệ nhưng packageName khác | Reject app mismatch |
| **PAY08** | Play token giả/ngẫu nhiên | Không grant |
| **PAY09** | Google API timeout/503 | PENDING_VERIFICATION và retry |
| **PAY10** | Google Developer API service credentials bị 403 | Backend configuration error, không gán fraud cho user |
| **PAY11** | Google API 429 | Bounded backoff, không tight loop |
| **PAY12** | Google PURCHASED one-time non-consumable | Bind/grant một lần đúng SKU |
| **PAY13** | Google PENDING one-time purchase | Chưa grant, chưa acknowledge như đã giao |
| **PAY14** | Google CANCELLED purchase | Không grant entitlement mới |
| **PAY15** | Google productLineItem có nhiều items | Kiểm tra từng product/quantity đúng catalog |
| **PAY16** | Google productOfferDetails quantity > 1 | Effect ledger phản ánh đúng quantity/policy |
| **PAY17** | Google orderId absent | Dedupe vẫn hoạt động với purchaseToken |
| **PAY18** | Google obfuscatedExternalAccountId khớp A | Binding pass khi các điều kiện khác đúng |
| **PAY19** | Google obfuscatedExternalAccountId thuộc B nhưng session A | Binding conflict, không ghi đè |
| **PAY20** | Google marker thiếu với legacy purchase | Controlled restore/claim, không auto-first-claimer vô điều kiện |
| **PAY21** | Google obfuscated ID chứa raw email | Privacy test fail; sửa marker scheme |
| **PAY22** | Play subscription ACTIVE và expiry tương lai | ACTIVE nếu product/owner đúng |
| **PAY23** | Play subscription PENDING | Chưa grant |
| **PAY24** | Play subscription IN_GRACE_PERIOD | Grace entitlement theo policy |
| **PAY25** | Play subscription ON_HOLD | Ngừng/tạm quyền theo Google policy |
| **PAY26** | Play subscription PAUSED | Trạng thái phù hợp, không giả active |
| **PAY27** | Play subscription CANCELED nhưng expiry tương lai | Vẫn quyền tới paid-through nếu eligible |
| **PAY28** | Play subscription EXPIRED | Không tiếp tục Premium |
| **PAY29** | Play linkedPurchaseToken của cùng A | Reconcile chain, không duplicate |
| **PAY30** | Play linkedPurchaseToken đã bind A, token mới claim bởi B | Không auto chuyển quyền |
| **PAY31** | Google subscription có nhiều lineItems | Không chỉ tin lineItems[0] |
| **PAY32** | Google initial subscription chưa acknowledged | Server ACK outbox hoạt động |
| **PAY33** | Google renew subscription | Không acknowledge như một initial mới |
| **PAY34** | Google ack trả timeout sau thành công | Recheck state, không grant lần nữa |
| **PAY35** | Google consumable được consume sau grant | Credits ghi một lần và có thể mua lại |
| **PAY36** | Duplicate consumable verification | Không cộng credits lần hai |
| **PAY37** | One-time refund/voided purchase | Thu hồi/adjust đúng policy |
| **PAY38** | Google RTDN gửi giả không có authenticated Pub/Sub | Reject, không grant |
| **PAY39** | Google RTDN genuine nhưng payload chỉ là signal | Query Developer API trước update |
| **PAY40** | Google RTDN delivered hai lần | Idempotent event processing |
| **PAY41** | Google RTDN cũ đến sau renewal mới | Không stale-overwrite current entitlement |
| **PAY42** | Apple JWS có ba đoạn nhưng signature giả | Reject dù JSON parse thành công |
| **PAY43** | Apple JWS alg=none/unsupported | Reject verifier |
| **PAY44** | Apple JWS x5c chain không tin cậy | Reject |
| **PAY45** | Apple JWS bundleId sai | Reject |
| **PAY46** | Apple JWS environment sandbox tới production | Không paid entitlement production |
| **PAY47** | Apple JWS productId ngoài allowlist | Không grant |
| **PAY48** | Apple JWS appAccountToken khớp A | Bind A nếu chưa conflict |
| **PAY49** | Apple appAccountToken thuộc B trong session A | Conflict |
| **PAY50** | Apple appAccountToken nil, transaction cũ | Restore/claim policy an toàn |
| **PAY51** | Apple JWS chữ ký đúng nhưng expiresDate quá khứ | Không cấp active vì chữ ký |
| **PAY52** | Apple JWS có revocationDate | Recompute/revoke entitlement |
| **PAY53** | Apple family-shared purchase | Ownership eligibility riêng; không arbitrary replay |
| **PAY54** | Apple transactionId gửi lại nhiều lần | Unique transaction/effect |
| **PAY55** | Apple renewal mới transactionId, cùng originalTransactionId | Lưu được history, tính current lineage |
| **PAY56** | Apple ASSN V2 signedPayload giả | Verify outer JWS thất bại, reject |
| **PAY57** | Apple ASSN V2 outer valid nhưng nested JWS giả | Reject nested effect |
| **PAY58** | Apple notificationUUID giao hai lần | Dedupe, không grant lại |
| **PAY59** | Apple notification cũ tới sau REFUND | Không phục hồi quyền trái latest verified state |
| **PAY60** | Apple App Store Server API 429/503 | Backoff và reconcile |
| **PAY61** | Apple Production 401 | Không thử Sandbox bừa bãi như fallback |
| **PAY62** | Apple verified transaction pending finish khi backend offline | StoreKit unfinished/retry; không mất giao dịch |
| **PAY63** | Apple Transaction.updates nhận renewal khi app mở | Backend reverify/idempotent |
| **PAY64** | Apple StoreKit pending Ask to Buy | Chưa grant, xử lý khi được approve |
| **PAY65** | Apple userCancelled checkout | Không báo fraud, không unlock |
| **PAY66** | Apple StoreKit unverified | Không grant |
| **PAY67** | App bị kill sau store purchase trước upload proof | Query/restoration thu lại proof |
| **PAY68** | Backend commit entitlement, response HTTP mất | Same proof retry → same revision |
| **PAY69** | Backend commit xong trước acknowledge rồi crash | Outbox tiếp tục |
| **PAY70** | Hai requests A và B claim cùng proof đồng thời | Unique constraint/lock chỉ một owner |
| **PAY71** | Cùng purchase event từ webhook và client đồng thời | Không duplicate grant/credits |
| **PAY72** | User A logout, B login trước purchase callback | Không gắn proof A với B |
| **PAY73** | An restore trên thiết bị khác nhưng vẫn account A | Khôi phục cùng entitlement, không charge lại |
| **PAY74** | Bình restore store purchase đã bind A | Conflict/support flow, không chuyển owner |
| **PAY75** | Tenant Y truy cập report của tenant X dù B có Premium | Backend resource AuthZ reject |
| **PAY76** | App cached Premium=true sau expiry | API kiểm tra server entitlement, không tin local flag |
| **PAY77** | Cấu hình test product trong production | Không grant paid production |
| **PAY78** | Store purchase refunded khi thiết bị offline | Cache chỉ có TTL/policy, server thu hồi online |
| **PAY79** | PurchaseToken/JWS xuất hiện trong access log | Security test fail, redact |
| **PAY80** | Backend verifier deploy version mới, schema thay đổi | Migration/reconcile không mất active legitimate purchases |

### 36.1. Bộ test có thể tự động hóa

- **Unit:** Product catalog mapping, state reducer, owner match, offer/line-item validation, unique effect key, expiry/grace, error classification.
- **Integration:** Fake Google Play API responses, Apple signed JWS fixtures/verifier library, Pub/Sub authenticated delivery, App Store notifications V2, database transaction locking.
- **Concurrency:** Đồng thời A/B gửi cùng proof; cùng proof tới từ webhook và client; nhiều workers xử lý một token.
- **End-to-end:** Android license testing và iOS StoreKit Testing/Sandbox, restore trên thiết bị thứ hai, Ask to Buy/pending, refund, upgrade và renewal.
- **Chaos:** Kill process, database unavailable, provider 429, mạng ngắt sau commit, ack/finish bị trễ và webhook out-of-order.
- **Security:** Mismatch package/bundle, altered JWS, replay, account switch, 403 backend report, secrets in logs, Sandbox/Production confusion.
- **Accessibility/UX:** UI “Đang kiểm tra”, “Giao dịch cần khôi phục”, “Không thể liên kết với tài khoản này”; không buộc mua lại khi verification pending.

### 36.2. Định nghĩa PASS

PASS khi entitlement dựa trên **verified store state + product + rightful account**, không duplicate effect, có thể recover sau lỗi. FAIL khi một proof của A mở quyền cho B, một SKU thấp mở quyền SKU cao, backend grant khi PENDING, receipt giả được nhận hoặc expired/revoked vẫn có server-paid access trái policy.

### 36.3. Template kết quả test

~~~text
Case ID: PAYxx
Store: GOOGLE_PLAY | APP_STORE
Environment: SANDBOX | PRODUCTION_TEST
Backend account/tenant: ...
Input proof identity: internal hashed test ID only
Trusted app ID and verified product: ...
Source status / expiry / ownership: ...
Expected binding and entitlement: ...
Observed database events/effect count: ...
ACK/finish status: ...
Verdict: PASS | FAIL
~~~

**Không ghi raw purchaseToken/JWS, developer API secrets hoặc dữ liệu thanh toán cá nhân** vào bản test chia sẻ.

## 37. Bài tập thực hành: ngăn giao dịch được gán sai sản phẩm và tài khoản

### 37.1. Đề bài

FieldReports bán gói Premium qua:

- Android Google Play subscription product: **fr_premium_monthly_android**.
- iOS App Store auto-renewable subscription product: **fr_premium_monthly_ios**.
- Cả hai map vào entitlement nội bộ **premium_reports**.
- An dùng account **A**, tenant **X**, đã mua và nhận proof trên điện thoại.
- Bình dùng account **B**, tenant **Y**, đăng nhập sau đó trên cùng thiết bị.
- Backend có bảng account, tenant membership, report authorization và API cấp quyền xuất PDF chất lượng cao.
- Store có thể trả trạng thái PENDING, ACTIVE, IN_GRACE_PERIOD, ON_HOLD, CANCELED, EXPIRED hoặc giao dịch revoked.
- App có thể bị kill, webhook có thể đến lặp/trễ; provider tạm timeout.

**Thiết kế sai hiện tại:**

~~~text
POST /billing/verify:
    account = request.body.accountId
    product = request.body.productId
    if purchaseToken.length > 20 or signedJws.hasThreeParts:
        entitlement[account][product] = true

onPlayCallback:
    if purchase.purchaseState == PURCHASED:
        setPremium(currentAccount, true)
        acknowledgeImmediatelyWithoutBackend()

onStoreKitSuccess:
    transaction.finish()
    setPremium(currentAccount, true)

onWebhook:
    if event.type == RENEWED:
        addOneYear(currentAccount)
    if event.type == EXPIRED:
        setPremium(false)

onRestore:
    entitlement[currentAccount] = true
~~~

### 37.2. Nhiệm vụ

1. Liệt kê ít nhất **18 lỗi** của thiết kế trên, phân loại authenticity, product, ownership, lifecycle, duplicates, fraud và backend AuthZ.
2. Vẽ sequence Google Play purchaseToken → backend → Developer API → account binding → entitlement → acknowledge.
3. Vẽ sequence Apple StoreKit2 signed transaction → JWS verifier → product/account match → entitlement → finish.
4. Thiết kế catalog ánh xạ hai store products vào premium_reports, có appId/environment/type.
5. Giải thích vì sao Play token không được decode như JWT và vì sao Apple payload Base64-decode chưa có giá trị xác minh.
6. Viết Kotlin BillingFlowParams có obfuscatedAccountId non-PII và purchase callback không tự grant.
7. Viết Swift StoreKit2 purchase(options: [.appAccountToken(...)]) và submit jwsRepresentation.
8. Thiết kế API /billing/proofs/verify chỉ lấy account từ authenticated session.
9. Liệt kê các fields bắt buộc phải lấy từ Google ProductPurchaseV2 và SubscriptionPurchaseV2.
10. Liệt kê những điều backend phải kiểm tra trong Apple JWSTransactionDecodedPayload và certificate chain.
11. Thiết kế database unique constraints/token digest storage/subscription lineage/effect ledger.
12. Viết pseudocode transaction khi A và B cùng claim một proof.
13. Xử lý linkedPurchaseToken Google khi nâng gói và token cũ thuộc user khác.
14. Xử lý originalTransactionId Apple qua renewal, refund và family sharing.
15. Vẽ state machine subscription ACTIVE/GRACE/HOLD/CANCELED/EXPIRED/REVOKED.
16. Thiết kế Google RTDN và Apple ASSN V2, xác thực webhook, dedupe và reconcile current store status.
17. Thiết kế ack/consume outbox Google và finish transaction Apple sau giao quyền.
18. Thiết kế retry khi provider 429/503 và crash sau DB commit trước HTTP response.
19. Thiết kế restore trên thiết bị mới của cùng A và conflict khi B dùng store account cũ.
20. Kiểm tra Premium API vẫn xác minh A có quyền vào R-104 trong tenant X.
21. Chọn ít nhất **35 ca PAY01–PAY80**, bao gồm JWS tamper, PENDING, linked token conflict, Apple family sharing, webhook repeat, refund, offline và account switch.
22. Đề xuất release gates và monitoring để không khóa nhầm legitimate buyers và không cấp sai quyền.

### 37.3. Mẫu báo cáo nộp

~~~text
A. Store verification contracts
   Google: token -> Developer API -> trusted product/state
   Apple: JWS -> verified chain -> trusted transaction/status

B. Product and owner policy
   catalog allowlist
   app/environment identity
   session authenticated user
   obfuscated account / appAccountToken
   binding conflict and controlled restore

C. Persistence
   proof ledger, unique keys, original transaction lineage
   atomic account binding, effect dedupe
   acknowledgement outbox and notifications

D. Lifecycle
   purchase, pending, active, grace, canceled,
   hold, expired, refund, revoke, retry

E. Tests
   PAYxx, expected state, verified source,
   account and product mapping, observed effect count

F. Release gates
   no cross-account sharing without policy
   no false entitlement
   no lost legitimate payment
   no raw proof in logs
~~~

### 37.4. Gợi ý tự đối chiếu

<details>
<summary>Chỉ xem sau khi đã tự làm bài</summary>

**Google:** Không tin PurchaseState client; gửi purchaseToken tới backend dùng productsv2 hoặc subscriptionsv2 API. Lấy verified productId, purchaseState, expiry/lineItems và externalAccountIdentifiers; gắn với authenticated account + unique ledger. Pending không grant. Acknowledge initial eligible purchase sau khi entitlement đã được ghi bền vững; consume consumable sau khi effect bền vững.

**Apple:** StoreKit2 verified giúp client, nhưng backend vẫn xác minh JWS certificate chain/signature và bundleId/environment/productId/account token. originalTransactionId nhóm subscription, transactionId dedupe renewal. Không finish trước durable fulfillment. ASSN V2 signedPayload và nested signed data cần verify.

**Account:** Token/JWS của An A/X không được bind sang Bình B/Y, dù cùng thiết bị; dùng conflict/support flow. Cùng A restore ở thiết bị mới trả cùng entitlement. Backend API luôn kiểm tra quyền report/tenant.

**Subscription:** Canceled còn paid-through time không tự revoked; grace/hold/refund tùy verified store status. RTDN/ASSN chỉ là tín hiệu, cần reconcile state, chống webhook duplicate/out-of-order.

**Bảo mật:** Không log proof, không dùng client product hint làm authorization, không cấp Premium nhờ một JSON có ba đoạn dấu chấm.

</details>

## 38. Checklist triển khai và phát hành

### 38.1. App và catalog

- [ ] Google packageName / Apple bundleId/appAppleId được backend cấu hình, không lấy từ client tùy ý.
- [ ] Store product IDs có catalog allowlist và map entitlement đúng type.
- [ ] Base plan/offer/quantity được lấy từ verified store result, không tự tính từ giá.
- [ ] Sandbox/test entitlement tách production.
- [ ] Product settings trong Play Console/App Store Connect phù hợp app thực tế.
- [ ] Entitlement per-user/per-tenant/per-seat có policy rõ.
- [ ] Paid resource APIs luôn kiểm tra backend entitlement **và** report AuthZ.

### 38.2. Google Play verification

- [ ] App gửi purchaseToken qua HTTPS, không gửi quyền thành công tự khai.
- [ ] Backend dùng Google Play Developer API productsv2/subscriptionsv2 đúng loại.
- [ ] Không decode token Google như JWT.
- [ ] Server kiểm tra purchaseState, productLineItems, quantity/offer và expiry.
- [ ] PENDING không grant.
- [ ] obfuscatedAccountId/profileId là non-PII, có mapping server.
- [ ] Linked purchase tokens được reconcile đúng owner và replacement policy.
- [ ] orderId không là unique purchase key.
- [ ] Initial eligible purchase được acknowledge đúng thời hạn.
- [ ] Consumable được consume sau durable delivery, không cộng credit trùng.
- [ ] Subscription renewals không bị xử lý như initial ack.
- [ ] Voided/refund/chargeback có đường cập nhật entitlement.
- [ ] RTDN Pub/Sub delivery được authenticate và query Google API cho current state.
- [ ] Service-account credential chỉ ở server, có rotation/least privilege.
- [ ] Provider 401/403 config errors, 429 và 5xx được phân biệt với invalid user proof.

### 38.3. Apple verification

- [ ] StoreKit2 verified/unverified/pending/userCancelled được phân loại riêng.
- [ ] App gửi transaction.jwsRepresentation, không chỉ cờ purchase success.
- [ ] JWS được verify bằng Apple-signed certificate chain/trust anchor phù hợp.
- [ ] Không tin x5c hoặc alg do client tùy ý chỉ định; không Base64-decode rồi grant.
- [ ] Verify bundleId, environment, appAppleId khi phù hợp.
- [ ] Verify productId, transactionId, originalTransactionId, dates và revocation.
- [ ] appAccountToken UUID non-PII được map đúng account khi có.
- [ ] Marker vắng/updated có controlled restore, không auto overwrite owner.
- [ ] Family sharing/ownership được xử lý theo policy.
- [ ] Transaction.finish() sau durable fulfillment theo contract.
- [ ] Transaction.updates và unfinished/restore được xử lý sau app restart.
- [ ] ASSN V2 signedPayload được verify, nested signed data cũng được verify.
- [ ] notificationUUID và transactionId có idempotency khác nhau.
- [ ] Get subscription status/history khi cần phân xử current entitlement.
- [ ] Apple App Store Server API private key/JWT chỉ trên backend.
- [ ] Production/Sandbox routing theo environment và lỗi cụ thể, không try mọi endpoint ngẫu nhiên.

### 38.4. Ownership và database

- [ ] Client session xác định account hiện hành trên backend.
- [ ] Không tin accountId/tenantId do body tự khai.
- [ ] Đã bind A thì không upsert owner=B khi B replay.
- [ ] Unique proof identity + row locks/serializable transaction chống race.
- [ ] Unique effect keys chống duplicate credits/entitlement grant.
- [ ] Google token digest được index; raw token nếu lưu phải encrypted/least privilege.
- [ ] Apple transactionId được dùng cho event uniqueness.
- [ ] Apple originalTransactionId được dùng cho subscription chain, không thay event ID.
- [ ] Proof verified record, ownership và entitlement effect commit atomically.
- [ ] Ack/consume outbox survive process crash.
- [ ] Refund/revoke/expiry không bị stale webhook phục hồi quyền sai.
- [ ] Client callback sau logout không gán vào currentAccount khác.
- [ ] Restore cùng account không tạo charge/entitlement effect mới.
- [ ] Conflict response không tiết lộ owner cũ.
- [ ] Account disabled hoặc mất tenant membership không truy cập reports dù có Premium.

### 38.5. UX, privacy và vận hành

- [ ] Pending verification không nói “Thanh toán thất bại” khi chưa biết kết quả.
- [ ] Có trạng thái retry, restore và hỗ trợ người mua hợp lệ.
- [ ] Không bắt người dùng mua lại ngay vì provider tạm 429/503.
- [ ] Không mở Premium vô điều kiện khi offline chưa từng xác minh.
- [ ] Offline entitlement cache có TTL/account scope và reconcile.
- [ ] Lỗi product mismatch, proof conflict được diễn đạt trung tính, không lộ PII.
- [ ] Logs/proxy/analytics/APM không chứa raw token/JWS hoặc API private keys.
- [ ] Có alert cho initial unacknowledged purchases sát deadline.
- [ ] Có metrics pending verification age, purchase conflicts, ack failures, refunds.
- [ ] Có test duplicate webhook, out-of-order, client retry và concurrent A/B claims.
- [ ] Có test real device/store sandbox, subscription renewal, cancel, grace, hold, revoke.
- [ ] App restore/transaction history không mất quyền khi process bị kill.
- [ ] Security release gate chặn false Premium, double credit, cross-tenant grant và proof replay.
- [ ] Content QA STEP 6 và kiểm thử SDK cụ thể được thực hiện trước publish.

## 39. Tài liệu tham khảo chính thức và bổ sung

Đối chiếu API với Google/Apple SDK/version hiện dùng vì loại sản phẩm, webhook states, offer metadata và chính sách cửa hàng có thể thay đổi. Các ví dụ ở bài dùng tên FieldReports giả định, không được coi là endpoints production.

### 39.1. Google Play / Android

1. [Google Play Billing — Fight fraud and abuse](https://developer.android.com/google/play/billing/security).
2. [Google Play Billing — Integrate the Billing Library](https://developer.android.com/google/play/billing/integrate).
3. [Google Play Billing — Getting ready and API access](https://developer.android.com/google/play/billing/getting-ready).
4. [Google Play Billing — Subscription lifecycle](https://developer.android.com/google/play/billing/lifecycle/subscriptions).
5. [Google Play Billing — About subscriptions](https://developer.android.com/google/play/billing/subscriptions).
6. [Google Play Billing — Real-time developer notifications](https://developer.android.com/google/play/billing/rtdn-reference).
7. [Google Play Billing — Handling pending transactions](https://developer.android.com/google/play/billing/lifecycle/one-time-products).
8. [Google Play Developer API — ProductPurchaseV2 resource](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.productsv2).
9. [Google Play Developer API — productsv2.getproductpurchasev2](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.productsv2/getproductpurchasev2).
10. [Google Play Developer API — SubscriptionPurchaseV2 resource](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.subscriptionsv2).
11. [Google Play Developer API — subscriptionsv2.get](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.subscriptionsv2/get).
12. [Google Play Developer API — subscriptions acknowledge](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.subscriptions/acknowledge).
13. [Google Play Developer API — products acknowledge](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.products/acknowledge).
14. [Google Play Developer API — products consume](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.products/consume).
15. [Google Play Developer API — Voided Purchases](https://developers.google.com/android-publisher/voided-purchases).
16. [Google Play BillingClient](https://developer.android.com/reference/com/android/billingclient/api/BillingClient).
17. [Google Play Purchase](https://developer.android.com/reference/com/android/billingclient/api/Purchase).
18. [Google Play BillingFlowParams](https://developer.android.com/reference/com/android/billingclient/api/BillingFlowParams).
19. [Google Play ProductDetails](https://developer.android.com/reference/com/android/billingclient/api/ProductDetails).
20. [Google Cloud Pub/Sub — Authenticated push subscriptions](https://cloud.google.com/pubsub/docs/authenticate-push-subscriptions).
21. [Google Play Billing — Test your implementation](https://developer.android.com/google/play/billing/test).

### 39.2. Apple StoreKit / App Store Server

22. [Apple — StoreKit Transaction](https://developer.apple.com/documentation/storekit/transaction).
23. [Apple — Product purchase options](https://developer.apple.com/documentation/storekit/product/purchaseoption).
24. [Apple — Product.PurchaseOption.appAccountToken](https://developer.apple.com/documentation/storekit/product/purchaseoption/appaccounttoken(_:)).
25. [Apple — Transaction.appAccountToken](https://developer.apple.com/documentation/storekit/transaction/appaccounttoken).
26. [Apple — Transaction.finish](https://developer.apple.com/documentation/storekit/transaction/finish()).
27. [Apple — StoreKit Transaction.updates](https://developer.apple.com/documentation/storekit/transaction/updates).
28. [Apple — Transaction.unfinished](https://developer.apple.com/documentation/storekit/transaction/unfinished).
29. [Apple — App Store Server API](https://developer.apple.com/documentation/appstoreserverapi).
30. [Apple — JWSTransactionDecodedPayload](https://developer.apple.com/documentation/appstoreserverapi/jwstransactiondecodedpayload).
31. [Apple — JWSTransaction](https://developer.apple.com/documentation/appstoreserverapi/jwstransaction).
32. [Apple — App Store Server API data types](https://developer.apple.com/documentation/appstoreserverapi/data-types).
33. [Apple — Get Transaction Info](https://developer.apple.com/documentation/appstoreserverapi/get-transaction-info).
34. [Apple — Get All Subscription Statuses](https://developer.apple.com/documentation/appstoreserverapi/get-all-subscription-statuses).
35. [Apple — Get Transaction History](https://developer.apple.com/documentation/appstoreserverapi/get-transaction-history).
36. [Apple — Set App Account Token](https://developer.apple.com/documentation/appstoreserverapi/set-app-account-token).
37. [Apple — App Store Server Notifications V2](https://developer.apple.com/documentation/appstoreservernotifications/app-store-server-notifications-v2).
38. [Apple — Receiving App Store Server Notifications](https://developer.apple.com/documentation/appstoreservernotifications/receiving-app-store-server-notifications).
39. [Apple — signedPayload (notifications)](https://developer.apple.com/documentation/appstoreservernotifications/signedpayload).
40. [Apple — App Store Server Library (official open source)](https://github.com/apple/app-store-server-library-node).
41. [Apple — Testing In-App Purchases with Sandbox](https://developer.apple.com/documentation/storekit/testing-in-app-purchases-with-sandbox).
42. [Apple — StoreKit Testing in Xcode](https://developer.apple.com/documentation/xcode/setting-up-storekit-testing-in-xcode).
43. [Apple — Subscription offers and lifecycle](https://developer.apple.com/documentation/storekit/auto-renewable-subscriptions).
44. [Apple — StoreKit 2 documentation](https://developer.apple.com/storekit/).
45. [Apple — App Store Review Guidelines](https://developer.apple.com/app-store/review/guidelines/).

### 39.3. Identity, signatures, security

46. [IETF RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515).
47. [IETF RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519).
48. [OWASP MASVS — Authentication and Authorization](https://mas.owasp.org/MASVS/04-MASVS-AUTH/).
49. [OWASP MASVS — Network Communication](https://mas.owasp.org/MASVS/05-MASVS-NETWORK/).
50. [OWASP MASVS — Storage](https://mas.owasp.org/MASVS/02-MASVS-STORAGE/).
51. [OWASP MASTG — Mobile App Security Testing Guide](https://mas.owasp.org/MASTG/).
52. [OWASP ASVS — Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/).

## 40. Kết luận: không chỉ xác minh Store, mà còn xác minh người được hưởng quyền

**Google Play:** Client gửi purchaseToken opaque; backend dùng Developer API để lấy product IDs, purchase/subscription state, expiry, account markers và replacement links. Acknowledge/consume chỉ sau durable fulfillment, với retry an toàn và reconciliation. Google RTDN là tín hiệu phải đối chiếu với Store API.

**Apple App Store:** StoreKit 2 trả verified transactions và signed JWS; backend xác minh chữ ký/chứng chỉ với Apple verifier, bundleId/environment/productId, appAccountToken, transaction lineage, expiry và revocation. StoreKit finish sau giao hàng, App Store Server Notifications V2 phải verify outer/nested signed data và có dedupe.

**Chung:** Backend **không tin client accountId, productId hoặc expiresAt**. Mọi proof hợp lệ cần gắn với account/tenant đúng theo policy, có unique identity và không thể mở quyền cho người khác chỉ vì họ tìm thấy token. Premium API phải kiểm tra resource authorization độc lập. Mọi retry/webhook/restore nên idempotent; mọi sự cố tạm thời có thể recover mà không đánh mất quyền của người mua thật.

**Câu kiểm tra cuối cùng:** Khi Bình (B/Y) gửi một bằng chứng Premium hợp lệ của An (A/X), backend trả **ACCOUNT_BINDING_CONFLICT**, chứ không trả Premium cho Bình, không tự đổi chủ bằng chứng, và cũng không làm mất Premium hợp lệ của An.
