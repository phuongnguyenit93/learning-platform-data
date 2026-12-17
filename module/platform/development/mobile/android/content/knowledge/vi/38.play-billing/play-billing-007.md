# Kiểm tra đổi tài khoản, mất mạng và mất phản hồi trong giao dịch thử

## Mục tiêu học tập

Bài này thuộc chương **Giao dịch mở rộng** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT** — phát triển Android với Kotlin, Jetpack Compose, ViewModel, Room, luồng dữ liệu offline-first và WorkManager. Trọng tâm không phải làm một nút “Mua” đơn giản, mà là **kiểm tra giao dịch thử qua Google Play Billing khi thiết bị và tài khoản thay đổi vào đúng thời điểm xấu nhất**.

Ví dụ xuyên suốt là ứng dụng **Sổ tay học tập** bán sản phẩm thử nghiệm `notebook_premium` (giả định là **one-time non-consumable** mở khóa tính năng Premium cho tài khoản trong ứng dụng). Người học đăng nhập tài khoản Sổ tay **A**, mở Google Play purchase UI, nhưng có thể mất mạng, bị hệ thống hủy Activity hoặc đăng nhập sang Sổ tay **B** trước khi kết quả xác minh tới nơi.

Sau bài này, bạn có thể:

1. Phân biệt **tài khoản Google Play thanh toán**, **tài khoản đăng nhập Sổ tay** và **chủ sở hữu entitlement** trên backend; không tự gộp chúng.
2. Hiểu `BillingClient.launchBillingFlow` trả `OK` chỉ có nghĩa **đã khởi tạo luồng**; không phải bằng chứng đã thanh toán.
3. Tách sự kiện `PurchasesUpdatedListener`, kết quả `queryPurchasesAsync`, bản ghi backend và trạng thái `PurchaseState.PENDING/PURCHASED`.
4. Xây cơ chế **reconcile** khi callback bị mất: query trên kết nối Billing thành công và khi app trở lại foreground; backend nhận RTDN, kiểm tra Google Play Developer API.
5. Không tự cấp Premium nếu Purchase đang `PENDING`, token chưa được backend xác minh, hoặc mapping account chưa rõ.
6. Bảo vệ kết quả mua A khỏi callback đến muộn sau khi người dùng logout A/login B; dùng `accountId`, `sessionEpoch` và idempotency.
7. Phân biệt mất mạng **trước** checkout, **sau Play xác nhận nhưng trước callback**, và **sau backend đã commit nhưng trước client nhận HTTP response**.
8. Xử lý mã lỗi transient như `NETWORK_ERROR` và `SERVICE_DISCONNECTED` mà không tự khởi chạy checkout mới liên tục.
9. Ghi ledger purchase token có khóa duy nhất trên backend, triển khai “**at-least-once delivery, exactly-once effect**” khi cấp entitlement.
10. Xác nhận (acknowledge) giao dịch **đã PURCHASED và được xử lý**, tiêu thụ (consume) sản phẩm consumable theo contract; không acknowledge `PENDING`.
11. Gắn Flow entitlement đã xác minh vào ViewModel/Compose; vẫn lưu note text bằng Room dù Billing tạm gián đoạn.
12. Dùng **license testers**, **Play Billing Lab** và test tracks để tái tạo lỗi; không dùng thanh toán thật khi không cần.
13. Viết unit/integration tests với fake gateway, fake backend, HTTP fault injection, account switch và process death.
14. Giải bài thực hành với timeline A/B, số lần callback, retry và kết quả entitlement chính xác.

**Nguyên tắc trung tâm:** *Kết quả thanh toán của Google Play là dữ liệu cần xác minh và gán đúng tài khoản; callback mất không có nghĩa giao dịch thất bại, còn callback thành công không tự chứng minh tài khoản hiện hành được mở Premium.*

### Phạm vi, giả định và lưu ý phiên bản

- Sản phẩm thử `notebook_premium` là **one-time, non-consumable**, mở Premium một lần cho **một tài khoản Sổ tay hợp lệ** theo chính sách backend. Không tự giả định rằng một giao dịch của Play có thể được cấp tự do cho mọi tài khoản Sổ tay trên cùng thiết bị.
- Ví dụ `premium_monthly` dùng cho tình huống **subscription** mở rộng; có quy tắc lifecycle/acknowledgement khác. Không đánh đồng cancel với hết hạn ngay.
- Bộ ví dụ viết theo **Play Billing Library API hiện đại** (tham chiếu tài liệu Google Play Billing 9.x, tại thời điểm biên soạn). Google đã phát hành **9.2.1 ngày 08/12/2026**; khi tích hợp thực tế cần đối chiếu release notes, Gradle dependency và yêu cầu hỗ trợ phiên bản của Play.
- Dữ liệu A/B, purchase tokens `tok-X` và thời điểm trong bài thực hành đều là **dữ liệu giả lập**, không phải giao dịch thật.
- Phân biệt ba tầng kiểm thử: **unit fake**, **integration với backend giả có fault injection**, và **license-tester transactions thật trong môi trường Play thử nghiệm**. Không thể chứng minh callback/race ngoài đời chỉ bằng một unit test.

---

## 1. Nhận diện ba danh tính trong giao dịch

### 1.1. Tài khoản Google Play khác tài khoản Sổ tay

Một máy có thể có:

| Chủ thể | Ví dụ | Vai trò |
|---|---|---|
| Google Play account | `play-tester@example.invalid` | Tài khoản Play thực hiện mua/thanh toán |
| Sổ tay account A | `account-A`, epoch `7` | Người dùng đang đăng nhập khi bấm mua |
| Sổ tay account B | `account-B`, epoch `8` | Người dùng đăng nhập sau khi A logout |
| Backend entitlement owner | `account-A` | Tài khoản được backend cấp Premium khi token hợp lệ |

Google Play **không tự biết** ứng dụng Sổ tay sẽ cấp quyền cho A hay B theo quy tắc nội bộ. Một thiết bị có nhiều tài khoản Google có thể chọn tài khoản Play theo cách ứng dụng được tải/cài đặt; tên Google account người dùng nhìn thấy không thay thế quy trình liên kết **tài khoản trong app**.

### 1.2. Đổi tài khoản trong app không đổi chủ giao dịch Play

~~~text
T0: Sổ tay đăng nhập A/epoch7.
T1: A nhấn mua notebook_premium.
T2: Play xác nhận giao dịch purchaseToken=tok-X.
T3: Sổ tay logout A, login B/epoch8.
T4: Callback Play hoặc backend response mới trở về.
~~~

Nếu ở T4 code lấy `session.currentUser` **hiện hành B** và bật `isPremium=true` cho B thì đó là **lỗi phân quyền**. Token `tok-X` phải được gắn với context purchase của A, được backend xác minh và chỉ cấp entitlement theo chính sách liên kết hợp lệ.

### 1.3. Session epoch chặn callback của phiên cũ

~~~kotlin
data class PurchaseScope(
    val appAccountId: String,
    val sessionEpoch: Long,
    val productId: String
)

data class PurchaseAttempt(
    val attemptId: String,
    val scope: PurchaseScope,
    val startedAtMillis: Long
)
~~~

`sessionEpoch` là số thứ tự tăng mỗi lần đổi phiên, kể cả **logout A rồi login lại A**. Cùng `appAccountId=A` nhưng epoch 7 và epoch 9 là hai vòng đời UI/session khác nhau. Epoch dùng để **fence UI callback**, không có nghĩa backend phải từ chối một giao dịch thực đã mua cho A chỉ vì phiên hiện tại không còn. Backend xử lý purchase theo account owner đã được xác minh, còn UI B không được lộ trạng thái của A.

### 1.4. Obfuscated account ID không phải email

Khi khởi tạo Billing flow, có thể gửi `setObfuscatedAccountId(...)` là ID ổn định, **không phải email/PII dạng rõ**. Google Play cho phép dùng thuộc tính này để hỗ trợ liên kết giao dịch với tài khoản nội bộ và phát hiện bất thường. Nên dùng hash/HMAC hoặc định danh ngẫu nhiên ổn định được backend quản lý; tránh đưa raw email/JWT/access token vào trường này.

~~~kotlin
// Ví dụ logic trước lúc launch checkout.
// stableObfuscatedAccountId được backend cấp và kiểm soát;
// không gọi accountId.toString() nếu đó là PII.
data class CheckoutContext(
    val attempt: PurchaseAttempt,
    val stableObfuscatedAccountId: String
)
~~~

**Quan trọng:** `setObfuscatedAccountId` là **tín hiệu hỗ trợ**, không thay thế backend verification và policy owner binding. Một số giao dịch ngoài ứng dụng hoặc phiên cũ không có identifier này; không tự gán token không rõ nguồn cho account B chỉ vì B đang đăng nhập. Backend có thể cần trạng thái **unassigned/needs-review** và một luồng restore/claim an toàn.

---

## 2. Trạng thái nào thực sự mở khóa Premium?

### 2.1. Thứ tự mua hàng tiêu chuẩn

~~~mermaid
sequenceDiagram
    participant UI as Compose
    participant Client as BillingClient
    participant Play as Google Play
    participant Server as Secure backend
    participant DB as Entitlement DB
    UI->>Client: launchBillingFlow (theo A/epoch7)
    Client->>Play: Mở checkout
    Play-->>Client: Purchase PENDING hoặc PURCHASED
    Client->>Server: Gửi purchaseToken trong phiên A
    Server->>Play: Google Play Developer API verify
    Play-->>Server: Trạng thái mua, product, owner hints
    Server->>DB: Tx token unique + entitlement A
    Server-->>Client: Account A entitlement verified
    Server->>Play: Ack/consume khi thích hợp
    Client-->>UI: Re-read entitlement của phiên hiện hành
~~~

**Các mốc có ý nghĩa khác nhau:**

| Sự kiện | Nó chứng minh gì? | Đã được mở Premium chưa? |
|---|---|---|
| `launchBillingFlow` trả `OK` | Checkout đã khởi chạy | **Chưa** |
| `onPurchasesUpdated(OK, list)` | Client có Purchase object | **Chưa**, phải xét state và backend |
| `PurchaseState.PENDING` | Chưa hoàn tất thanh toán | **Không** |
| `PurchaseState.PURCHASED` | Play báo đã mua | **Chưa tự cấp**, phải verify/account bind |
| Backend verify token và commit ledger A | Mua hợp lệ, entitlement gán A | **Có, cho A** |
| App B đang đăng nhập | UI account hiện tại B | **Không tự được quyền của A** |
| `acknowledge` thành công | Google Play được báo đã xử lý | Không thay thế verification/entitlement |
| Backend nhận RTDN | Có sự kiện lifecycle cần kiểm tra lại | Không coi RTDN là chứng cứ tự đủ |

### 2.2. Không ack hoặc consume khi PENDING

~~~text
PurchaseState.PENDING:
  → Chưa cấp entitlement.
  → Chưa acknowledge.
  → Chưa consume.
  → UI: "Thanh toán đang chờ hoàn tất".
  → Theo dõi qua queryPurchasesAsync và RTDN.

PurchaseState.PURCHASED:
  → Backend xác minh Play Developer API.
  → Kiểm tra owner/product/anti-replay.
  → Commit quyền lợi một lần.
  → Acknowledge non-consumable và initial subscription
    hoặc consume consumable theo contract.
~~~

Đối với **one-time non-consumable** như `notebook_premium`, cần acknowledge giao dịch đã được xử lý. Đối với **consumable**, consume để người dùng có thể mua lại, nhưng chỉ sau khi đã xác minh/cấp số lượng tương ứng an toàn. Với subscription, **initial purchase** cần acknowledge, **renewal thông thường không cần acknowledge riêng**; entitlement còn phụ thuộc trạng thái subscription và thời hạn.

**Thời hạn acknowledge:** trong môi trường sản xuất, hướng dẫn Play quy định cửa sổ 3 ngày cho nhiều giao dịch đã `PURCHASED`. Với **license test purchase**, mốc tự hoàn tiền vì không acknowledge được rút ngắn còn **3 phút**. Vì vậy bài kiểm thử cần xác nhận logic ack/consume thật, không chỉ xem có mở Premium trên UI.

### 2.3. Không ghi entitlement từ một boolean local

Sai:

~~~kotlin
// SAI: user có thể đổi account giữa callback,
// và callback OK không đủ bằng chứng grant.
if (billingResult.responseCode ==
    BillingClient.BillingResponseCode.OK
) {
    preferenceStore.isPremium = true
}
~~~

Đúng là **backend** cung cấp `VerifiedEntitlement` theo `accountId` và client hiển thị qua Flow của đúng phiên. Nếu đang offline, app có thể dùng **cache entitlement đã được backend xác minh trước đó** theo chính sách TTL/expiry, nhưng **không tự kích hoạt quyền mới từ token chưa verify**.

---

## 3. Ba tình huống mất mạng không giống nhau

### 3.1. Mất mạng trước khi mở checkout

~~~text
T0 user A nhấn Mua.
T1 thiết bị mất mạng, Play Billing không mở checkout.
T2 BillingClient trả NETWORK_ERROR / SERVICE_UNAVAILABLE
   hoặc Billing UI báo không thể hoàn thành.
~~~

**Kết luận:** chưa có bằng chứng đã tạo giao dịch. UI nêu vấn đề kết nối và cho người dùng **chủ động thử lại sau**. Không đánh dấu đã mua, nhưng cũng không cần xóa dữ liệu Sổ tay. Không retry bằng cách tự mở checkout mười lần.

### 3.2. Mất mạng sau khi Play đã ghi nhận thanh toán

~~~text
T0 user A mở checkout.
T1 Google Play xác nhận tok-X, PurchaseState.PURCHASED.
T2 thiết bị mất Wi-Fi/di động trước khi onPurchasesUpdated.
T3 app không nhận callback và bị background/kill.
T4 có mạng, app mở lại.
~~~

**Kết luận:** mất callback **không phải giao dịch thất bại**. Kết nối lại Billing, gọi `queryPurchasesAsync`, gửi token về backend xác minh; backend RTDN có thể đã nhận sự kiện ngay cả khi app offline.

UI nên nói: **“Chưa thể xác nhận trạng thái giao dịch. Chúng tôi sẽ kiểm tra lại khi có kết nối.”** Không khẳng định **“Bạn chưa thanh toán”** hoặc khởi chạy checkout mới tự động.

### 3.3. Backend đã cấp nhưng HTTP response về client bị mất

~~~text
T0 app gửi tok-X + session của A tới backend.
T1 backend gọi Play Developer API → PURCHASED hợp lệ.
T2 backend COMMIT unique purchaseToken + Premium cho A.
T3 response 200 bị mất giữa backend và điện thoại.
T4 app retry request kiểm tra tok-X.
~~~

Nếu backend ghi ledger có khóa duy nhất purchase token, lần retry T4 **không cấp thêm** entitlement. Backend trả kết quả hiện có cho A. Đây là mẫu **at-least-once request / idempotent server side effect**, khác với cố chứng minh client chỉ gọi một lần.

### 3.4. Ma trận quyết định theo vị trí lỗi

| Nơi xảy ra lỗi | Điều biết chắc | Điều không được suy đoán | Hành động |
|---|---|---|---|
| Trước checkout | Billing call thất bại | Đã mua | Hiện retry do user chọn |
| Sau Play thành công, trước callback | Có thể Play đã thu phí | Chắc chắn chưa mua | Query/reconcile |
| Sau nhận Purchase, trước server verify | Có token/state local | Premium hợp lệ | Queue verify an toàn |
| Sau server commit, trước HTTP response | Có thể A đã được cấp | Cần cấp lại | Retry idempotent và đọc entitlement |
| Sau grant, trước ack | A đã có quyền trên backend | Play đã được báo xử lý | Retry ack/consume |
| Sau ack, trước client nhận ack result | Có thể đã ack | Ack chắc chắn thất bại | Query state và retry an toàn |
| Khi user A→B | Phiên UI đã đổi | Token của A thuộc B | Fence và gán đúng owner |

---

## 4. Tích hợp BillingClient để không phụ thuộc một callback

### 4.1. Một BillingClient quản lý ở tầng data, không phải mỗi Composable

Nên có một adapter duy nhất được khởi tạo với `applicationContext`; Activity/Compose chỉ yêu cầu bắt đầu checkout khi người dùng nhấn nút. Adapter kết nối Billing và phát sự kiện cho repository xử lý.

~~~kotlin
import android.content.Context
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.BillingResult
import com.android.billingclient.api.PendingPurchasesParams
import com.android.billingclient.api.Purchase
import com.android.billingclient.api.PurchasesUpdatedListener

class BillingClientHolder(
    context: Context,
    private val sink: (BillingResult, List<Purchase>?) -> Unit
) : PurchasesUpdatedListener {

    val client: BillingClient = BillingClient
        .newBuilder(context.applicationContext)
        .setListener(this)
        .enablePendingPurchases(
            PendingPurchasesParams.newBuilder()
                .enableOneTimeProducts()
                .build()
        )
        // Có từ Billing Library 8.0.0;
        // vẫn kiểm tra kết quả mỗi API call.
        .enableAutoServiceReconnection()
        .build()

    override fun onPurchasesUpdated(
        billingResult: BillingResult,
        purchases: List<Purchase>?
    ) {
        sink(billingResult, purchases)
    }
}
~~~

**Lưu ý tích hợp:**

- `sink` chỉ nhận callback và **chuyển cho processor** có kiểm tra trạng thái; không gọi `setPremium(true)` ngay tại đây.
- `onPurchasesUpdated` không nhất thiết được gọi khi app đã chết, mất kết nối Billing hay purchase hoàn tất ngoài app.
- Đường giải pháp phải có **query** trên kết nối thành công và khi app trở lại foreground; backend nên có **RTDN** cho lifecycle liên quan.
- `enableAutoServiceReconnection()` hỗ trợ tự kết nối lại khi Billing service bị ngắt ở phiên bản hiện đại, nhưng **không đảm bảo** mọi cuộc gọi thành công hoặc mạng có lại ngay.
- Với subscriptions và các phương thức pending khác, dùng cấu hình `PendingPurchasesParams` theo loại sản phẩm/phiên bản thư viện đang áp dụng. Không copy code mẫu mà bỏ các cấu hình bắt buộc từ release notes.
- Đóng Billing connection phù hợp lifecycle của holder khi không còn sử dụng, không tạo connection mới chỉ vì Compose recompose.
- Không gọi `launchBillingFlow` từ Worker hoặc tự chạy lại sau `NETWORK_ERROR`. Nó phải là **hành động thanh toán trực tiếp của người dùng**.

### 4.2. Lưu snapshot account khi người dùng bấm Mua

Giả sử UI đã lấy `ProductDetails` hợp lệ từ Play và chọn đúng offer/product params. Trước lúc launch, chụp ngữ cảnh:

~~~kotlin
data class ActiveAppSession(
    val accountId: String,
    val epoch: Long,
    val obfuscatedAccountId: String
)

data class CheckoutStart(
    val attemptId: String,
    val expectedSession: ActiveAppSession,
    val productId: String,
    val startedAt: Long
)
~~~

Trong lớp use case:

~~~text
1. Kiểm tra app session vẫn hợp lệ.
2. Query ProductDetails và chọn offer phù hợp.
3. Ghi local CheckoutStart pending cho A/epoch7.
4. Tạo BillingFlowParams kèm obfuscatedAccountId của A.
5. Gọi launchBillingFlow() từ Activity, trên user click.
6. Nếu launch trả OK: chỉ ghi "Checkout opened".
7. Nếu launch lỗi: ghi mã lỗi; KHÔNG cấp Premium.
8. Khi có callback hoặc query: giao cho processor.
~~~

### 4.3. Gắn obfuscated account ID khi khởi chạy flow

Với `productDetails`/`offerToken` đã được chọn đúng cho sản phẩm (API có thay đổi qua các đời Billing Library):

~~~kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.BillingFlowParams
import com.android.billingclient.api.ProductDetails

fun openPremiumCheckout(
    billingClient: BillingClient,
    activity: android.app.Activity,
    productDetails: ProductDetails,
    selectedOfferToken: String,
    session: ActiveAppSession
): Int {
    val item = BillingFlowParams.ProductDetailsParams
        .newBuilder()
        .setProductDetails(productDetails)
        .setOfferToken(selectedOfferToken)
        .build()

    val params = BillingFlowParams.newBuilder()
        .setProductDetailsParamsList(listOf(item))
        .setObfuscatedAccountId(
            session.obfuscatedAccountId
        )
        .build()

    // Chỉ trả responseCode; đây KHÔNG phải kết quả mua.
    return billingClient.launchBillingFlow(
        activity,
        params
    ).responseCode
}
~~~

**Cần kiểm tra trong app thực:**

- Sản phẩm và offer token lấy từ `queryProductDetailsAsync` còn hợp lệ; không hardcode token/giá.
- Một số loại purchase option/offer có quy tắc token khác nhau; dùng metadata từ API tương ứng.
- `session.obfuscatedAccountId` được backend cung cấp; không phải email, access token hay tên người dùng.
- Đối với người dùng chưa đăng nhập Sổ tay, xác định **chính sách account linking** trước khi mở mua; tránh trạng thái không biết cấp Premium cho ai.
- Xác minh lại account trước và sau khi launch; nếu user đổi account khi Play UI đang chạy thì callback muộn **không** được áp lên account mới.
- Response code `OK` ở đây = checkout **được mở**, không phải `PurchaseState.PURCHASED`.
- Không dùng `selectedOfferToken` rỗng nếu offer được chọn yêu cầu token; nếu thiếu offer hợp lệ, disable nút mua và hiển thị lý do.

### 4.4. queryPurchasesAsync: đường hồi phục khi mất callback

Google khuyến nghị query khi kết nối Billing thành công và khi app trở lại foreground, vì callback có thể không tới trong điều kiện mất mạng, tắt app hoặc giao dịch xảy ra ngoài app.

~~~kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.QueryPurchasesParams

fun queryCurrentPlayPurchases(
    billingClient: BillingClient,
    onResult: (
        productType: String,
        responseCode: Int,
        purchases: List<com.android.billingclient.api.Purchase>
    ) -> Unit
) {
    listOf(
        BillingClient.ProductType.INAPP,
        BillingClient.ProductType.SUBS
    ).forEach { productType ->
        val params = QueryPurchasesParams.newBuilder()
            .setProductType(productType)
            .build()

        billingClient.queryPurchasesAsync(params) {
            result, purchases ->

            onResult(
                productType,
                result.responseCode,
                purchases
            )
        }
    }
}
~~~

**Ranh giới quan trọng:**

1. Query từ Google Play **không thay backend validation**. Kết quả chỉ là tập Purchase objects mà BillingClient có thể truy vấn theo Play account/loại sản phẩm tại thời điểm đó.
2. `responseCode != OK` **không** đồng nghĩa “người dùng không sở hữu sản phẩm”. Tránh đưa list rỗng vào logic revoke khi query lỗi.
3. `OK + empty list` nghĩa query đó không tìm thấy active owned purchases trong phạm vi truy vấn. **Không đủ để xóa ngay backend entitlement** nếu subscription lifecycle, account mapping, network, cross-sell, refund hoặc token đã consume cần kiểm tra riêng.
4. Với subscriptions đang **suspended**, các phiên bản mới có option `includeSuspendedSubscriptions` để truy vấn phục vụ UI/quản lý; suspended **không** có nghĩa còn quyền sử dụng. Backend xử lý lifecycle.
5. Những giao dịch cross-sell ở hosting app có đường backend/RTDN riêng; không suy `queryPurchasesAsync` bao phủ mọi loại giao dịch.
6. Query được gọi theo sự kiện có kế hoạch (connect, resume, retry do người dùng), **không poll vô hạn mỗi frame Compose**.
7. Có thể query đồng thời INAPP/SUBS, nhưng mỗi kết quả phải giữ `productType` và xử lý lỗi độc lập.

### 4.5. Khi queryPurchasesAsync trả ITEM_ALREADY_OWNED?

`ITEM_ALREADY_OWNED` thường gặp lúc cố mua thứ đã sở hữu hoặc cache Play không đồng bộ. Quy trình đúng: **query lại purchases**, reconcile backend, rồi hiển thị trạng thái sở hữu hoặc cho retry do người dùng chọn nếu Play cache đã được cập nhật và backend không tìm thấy purchase. Không tự tạo order mới và không ghi duplicate entitlement.

### 4.6. Phân biệt danh sách mua với “lịch sử mua”

Không lấy `queryPurchasesAsync()` làm API duyệt toàn bộ lịch sử giao dịch của Google Play. Ví dụ một sản phẩm **consumable đã consume** có thể không còn trong active-owned query; entitlement/ledger trên backend phải theo dõi hành vi đã được cấp. Dùng Google Play Developer API, backend ledger, RTDN/Voided Purchases API theo use case, không cố khôi phục mọi lịch sử từ thiết bị.

---

## 5. Tách lỗi của Billing khỏi trạng thái thanh toán

### 5.1. Hợp đồng error không được trả false đơn giản

~~~kotlin
sealed interface PlayQueryOutcome {
    data class Received(
        val purchases: List<PlayPurchaseSnapshot>
    ) : PlayQueryOutcome

    data class Retryable(
        val responseCode: Int
    ) : PlayQueryOutcome

    data class NotAvailable(
        val responseCode: Int
    ) : PlayQueryOutcome
}

data class PlayPurchaseSnapshot(
    val productId: String,
    val purchaseToken: String,
    val purchaseState: Int,
    val acknowledged: Boolean,
    val obfuscatedAccountId: String?,
    val productType: String
)
~~~

**Chú ý:** `purchaseToken` là dữ liệu nhạy cảm giống một bằng chứng mua có giá trị. Tránh đưa nó vào logs, analytics, URL, SavedStateHandle/Compose state hay WorkManager Data. Nếu buộc phải lưu để retry offline, bảo vệ ở storage phù hợp và gắn chặt với account scope; ưu tiên chuyển sớm tới backend tin cậy rồi quản lý token trong backend.

### 5.2. Phân loại mã lỗi hay dùng

| `BillingResponseCode` | Ý nghĩa | Phản ứng |
|---|---|---|
| `OK = 0` | API call thành công ở **bước đó** | Xử lý dữ liệu trả về; không tự grant |
| `USER_CANCELED = 1` | Người dùng hủy checkout | Không cấp quyền; UI trở về trạng thái trước |
| `SERVICE_DISCONNECTED = -1` | Mất kết nối với Play Billing service | Reconnect/auto reconnection, retry query có giới hạn |
| `SERVICE_UNAVAILABLE = 2` | Service hiện không dùng được | Backoff/retry thích hợp |
| `NETWORK_ERROR = 12` | Lỗi mạng giữa thiết bị và hệ thống Play | Retry **query/reconcile**, không auto mở checkout mới |
| `BILLING_UNAVAILABLE = 3` | Mua hàng không khả dụng với user/thiết bị/Play | Giải thích, user sửa điều kiện nếu được |
| `ITEM_UNAVAILABLE = 4` | Sản phẩm/offer không mua được | Re-fetch product details, không tự grant |
| `ITEM_ALREADY_OWNED = 7` | Play cho rằng sản phẩm đã sở hữu | Query, backend reconcile, không duplicate |
| `ITEM_NOT_OWNED = 8` | Play không công nhận sở hữu cho operation | Query/recheck trước retry |
| `ERROR = 6` | Lỗi chung trong Billing/Play | Không suy giao dịch thất bại hoàn toàn; reconcile |

**Lưu ý:** `SERVICE_TIMEOUT` (-3) là mã **đã deprecated** ở phiên bản hiện đại; đừng thiết kế toàn bộ logic dựa vào nó. Bộ mã khác nhau giữa đời thư viện, cần xem docs theo version thực tế.

### 5.3. Kết quả từ listener có thể cần xử lý lại

~~~kotlin
fun handlePurchasesUpdated(
    responseCode: Int,
    purchases: List<PlayPurchaseSnapshot>?
): String = when (responseCode) {
    BillingClient.BillingResponseCode.OK ->
        if (purchases.isNullOrEmpty()) {
            "QUERY_RECONCILE"
        } else {
            "PROCESS_PURCHASES"
        }

    BillingClient.BillingResponseCode.USER_CANCELED ->
        "USER_CANCELED"

    BillingClient.BillingResponseCode.NETWORK_ERROR,
    BillingClient.BillingResponseCode.SERVICE_DISCONNECTED,
    BillingClient.BillingResponseCode.SERVICE_UNAVAILABLE ->
        "RETRY_QUERY_LATER"

    BillingClient.BillingResponseCode.ITEM_ALREADY_OWNED ->
        "QUERY_RECONCILE"

    else -> "SHOW_ERROR_AND_OFFER_RECONCILE"
}
~~~

Đây là **hàm diễn giải phản ứng**, không phải xử lý thực tế. `"PROCESS_PURCHASES"` phải gọi pipeline verify token. `"QUERY_RECONCILE"` thực hiện query khi Billing connection sẵn sàng, không giả định đã mua và không tự mở checkout lại.

### 5.4. Vì sao không retry purchase flow như HTTP GET?

Một HTTP GET thông thường thường an toàn để retry; còn **mở luồng mua hàng** có thể làm người dùng tưởng phải trả tiền lần hai, gặp already-owned hoặc tạo nhiều attempts. Khi outcome không rõ, **ưu tiên query/reconcile**, còn `launchBillingFlow` mới chỉ diễn ra khi người dùng chủ động quyết định mua lại sau khi được hiển thị trạng thái.

---

## 6. Backend là nguồn sự thật về quyền lợi

### 6.1. Backend phải verify trước khi cấp

Một callback Play chứa `purchaseToken` là lời **khai** của client. Backend tự gọi Google Play Developer API để kiểm tra:

- `packageName` ứng dụng, `productId`/offer/plan đúng contract.
- Token thực sự tồn tại, hợp lệ và thuộc trạng thái phù hợp.
- Đối với one-time product: xác định purchase state/quantity/consumption/acknowledgement.
- Đối với subscription: trạng thái lifecycle, item, hiệu lực, thời hạn và những token liên kết khi upgrade/replace theo API.
- Chủ sở hữu app-account có hợp lệ/đã liên kết không; có match obfuscated ID được gửi từ checkout và backend records không.
- Token đã được claim bởi account khác hay chưa.
- Chính sách chống gian lận, refund, chargeback và revoke.

### 6.2. Bảng dữ liệu tối thiểu cho exactly-once effect

~~~sql
-- LƯỢC ĐỒ KHÁI NIỆM trên server, không phải Room client.

CREATE TABLE verified_purchases (
    purchase_token_hash TEXT PRIMARY KEY,
    encrypted_purchase_token BLOB NOT NULL,
    package_name TEXT NOT NULL,
    product_id TEXT NOT NULL,
    owner_account_id TEXT NOT NULL,
    play_state TEXT NOT NULL,
    grant_status TEXT NOT NULL,
    processed_at TIMESTAMP NOT NULL
);

CREATE TABLE entitlements (
    account_id TEXT NOT NULL,
    entitlement_id TEXT NOT NULL,
    status TEXT NOT NULL,
    source_token_hash TEXT NOT NULL,
    PRIMARY KEY (account_id, entitlement_id)
);

CREATE UNIQUE INDEX uq_entitlement_source_token
    ON entitlements(source_token_hash);
~~~

Đây là **schema khái niệm**. Production cần tính đến subscription nhiều chu kỳ/line items, quantity cho consumable, refunds, linked purchase tokens, audit events, quyền truy cập bảng và mã hóa token. Điểm quan trọng của bài là **một token không tạo hai grant cho hai tài khoản**.

### 6.3. Backend verify-and-grant phải idempotent

~~~text
POST /billing/verify (authenticated app-account A)
  body: { productId, purchaseToken, checkoutAttemptId? }

Server:
  1. Authenticate session và xác định expected account.
  2. Kiểm tra token có đã gán owner chưa.
     - Đã gán A → trả kết quả hiện có (idempotent).
     - Đã gán B → CONFLICT; tuyệt đối không chuyển quyền tùy tiện.
  3. Gọi Google Play Developer API kiểm tra purchase hiện hành.
  4. Chỉ nếu trạng thái hợp lệ PURCHASED và account claim đạt:
     BEGIN TRANSACTION
       INSERT token ledger UNIQUE (hoặc đọc existing)
       UPSERT entitlement cho đúng owner,
       ghi audit/outbox ACK cần làm
     COMMIT
  5. Server-side ack/consume theo loại giao dịch,
     retry có giới hạn và theo trạng thái Play thực tế.
  6. Response: entitlement của đúng account, không tiết lộ
     token/owner khác cho người không có quyền.
~~~

**Phân biệt các kết quả:**

| Backend result | Ý nghĩa | UI |
|---|---|---|
| `GRANTED(A)` | Token đã verify/claim hợp lệ cho A | Chỉ màn hình A nhận Premium |
| `ALREADY_GRANTED(A)` | Retry cùng token của A | Không cấp lần nữa |
| `PENDING` | Play chưa hoàn tất thanh toán | “Đang chờ”, không unlock |
| `OWNER_CONFLICT` | Token đã thuộc account khác | Không reassign sang account hiện hành |
| `NEEDS_ACCOUNT_LINK` | Không đủ bằng chứng owner | Hướng dẫn restore/link có xác thực |
| `INVALID_OR_REVOKED` | Play xác nhận không hợp lệ/bị thu hồi | Không grant/revoke theo policy |
| `TEMPORARY_UNAVAILABLE` | Google API/backend/network lỗi | Retry verify, không kết luận chưa mua |

### 6.4. Tránh bug “đã grant trên server nhưng UI B vẫn thành Premium”

Server trả `GRANTED(A)` trong khi Sổ tay đã login B. Client không được diễn giải:

~~~kotlin
// SAI: biến global làm B nhận Premium của A.
globalPremiumFlow.value = serverResult.isGranted
~~~

Đúng: UI chỉ observe entitlement đúng active account, có cơ chế `accountEpoch` hoặc scope session:

~~~kotlin
data class VerifiedEntitlement(
    val accountId: String,
    val productId: String,
    val active: Boolean,
    val verifiedAtMillis: Long
)

fun canDisplayEntitlement(
    entitlement: VerifiedEntitlement,
    currentAccountId: String
): Boolean =
    entitlement.active &&
        entitlement.accountId == currentAccountId
~~~

**Lưu ý:** client-side check giúp tránh UI nhầm, nhưng **backend** vẫn phải authorize API Premium theo owner. Không cho client quyết định quyền truy cập tài nguyên trả phí chỉ dựa trên DataStore boolean.

### 6.5. RTDN hỗ trợ phục hồi khi app không mở

Real-time Developer Notifications (RTDN) đưa sự kiện từ Google Play tới backend khi trạng thái mua/subscription thay đổi. Backend cần:

1. Xác thực và parse notification theo contract của Google/Cloud Pub/Sub.
2. Dùng token/product từ sự kiện để **gọi lại Play Developer API**.
3. Xử lý idempotent, chịu được duplicate hoặc out-of-order events.
4. Cập nhật ledger/entitlement theo snapshot Play tin cậy, không chỉ theo loại thông báo.
5. Grant/revoke/ack theo quy định loại sản phẩm.
6. Đồng bộ UI Sổ tay qua account-scoped entitlement Flow/API ở lần mở tiếp theo.

RTDN **không thay thế** `queryPurchasesAsync` trên client: cả hai là các nguồn tín hiệu bổ sung cho backend verification; cũng không có bảo đảm mọi kiểu giao dịch đều được client query giống nhau.

---

## 7. Purchase processor: xác minh owner trước khi gắn quyền lợi

### 7.1. Không dùng một Boolean làm kết quả toàn bộ giao dịch

~~~kotlin
sealed interface VerifyPurchaseResult {
    data class Granted(
        val ownerAccountId: String,
        val productId: String
    ) : VerifyPurchaseResult

    data class AlreadyGranted(
        val ownerAccountId: String,
        val productId: String
    ) : VerifyPurchaseResult

    data object PendingPayment : VerifyPurchaseResult
    data object NeedsAccountLink : VerifyPurchaseResult
    data object OwnerConflict : VerifyPurchaseResult
    data object InvalidPurchase : VerifyPurchaseResult

    data class TemporaryFailure(
        val errorCode: String
    ) : VerifyPurchaseResult
}
~~~

Các kết quả này khác nhau về nghiệp vụ:

- `Granted(A)` hoặc `AlreadyGranted(A)`: backend đã xác minh và cấp đúng A.
- `PendingPayment`: chưa đủ điều kiện grant/ack.
- `NeedsAccountLink`: token hợp lệ có thể tồn tại nhưng chưa xác định được chủ tài khoản Sổ tay.
- `OwnerConflict`: token đã thuộc tài khoản khác, không chuyển quyền tùy tiện.
- `InvalidPurchase`: backend/Play xác nhận token không hợp lệ hoặc đã bị thu hồi theo policy.
- `TemporaryFailure`: mất mạng, Play Developer API chưa trả kết quả; **không khẳng định chưa thanh toán**.

### 7.2. Owner resolution không được đồng nhất với tài khoản đang đăng nhập

~~~kotlin
sealed interface OwnerResolution {
    data class Known(
        val accountId: String,
        val evidence: String
    ) : OwnerResolution

    data object NeedsLink : OwnerResolution
    data object Conflict : OwnerResolution
}

interface PurchaseOwnerResolver {
    suspend fun resolve(
        purchaseToken: String,
        obfuscatedAccountId: String?,
        productId: String
    ): OwnerResolution
}
~~~

`PurchaseOwnerResolver` phải dựa vào bằng chứng mà backend xác minh: ledger đã gán token, identifier đã làm mờ được liên kết hợp lệ với app account, hoặc một quy trình claim có xác thực. **Không** thực hiện `owner = currentSession.accountId` chỉ vì callback đến lúc B đang online. Nếu không có bằng chứng, trả `NeedsLink`.

### 7.3. Use case chặn callback A tác động lên UI phiên B

~~~kotlin
import com.android.billingclient.api.Purchase
import kotlinx.coroutines.CancellationException
import java.io.IOException

data class AccountSessionSnapshot(
    val accountId: String,
    val epoch: Long
)

interface SessionSnapshotReader {
    suspend fun current(): AccountSessionSnapshot?
}

interface PurchaseVerifier {
    // Server tự kiểm chứng token qua Google Play,
    // làm owner binding và transaction idempotent.
    suspend fun verifyAndGrant(
        expectedOwnerAccountId: String,
        productId: String,
        purchaseToken: String
    ): VerifyPurchaseResult
}

sealed interface ProcessPurchaseOutcome {
    data object Pending : ProcessPurchaseOutcome
    data object NeedsAccount : ProcessPurchaseOutcome
    data object Conflict : ProcessPurchaseOutcome
    data object Invalid : ProcessPurchaseOutcome

    data class Verified(
        val ownerAccountId: String,
        val visibleInCurrentSession: Boolean
    ) : ProcessPurchaseOutcome

    data class Deferred(
        val reason: String
    ) : ProcessPurchaseOutcome
}

class ProcessPlayPurchaseUseCase(
    private val owners: PurchaseOwnerResolver,
    private val sessions: SessionSnapshotReader,
    private val verifier: PurchaseVerifier
) {
    suspend fun process(
        purchase: PlayPurchaseSnapshot
    ): ProcessPurchaseOutcome {
        when (purchase.purchaseState) {
            Purchase.PurchaseState.PENDING ->
                return ProcessPurchaseOutcome.Pending

            Purchase.PurchaseState.PURCHASED -> Unit

            else -> return ProcessPurchaseOutcome.Invalid
        }

        val ownership = owners.resolve(
            purchaseToken = purchase.purchaseToken,
            obfuscatedAccountId =
                purchase.obfuscatedAccountId,
            productId = purchase.productId
        )

        return when (ownership) {
            OwnerResolution.NeedsLink ->
                ProcessPurchaseOutcome.NeedsAccount

            OwnerResolution.Conflict ->
                ProcessPurchaseOutcome.Conflict

            is OwnerResolution.Known -> {
                val before = sessions.current()

                // Không gửi token của A tới endpoint
                // authenticated bằng phiên B.
                if (before?.accountId != ownership.accountId) {
                    return ProcessPurchaseOutcome.Deferred(
                        "OWNER_NOT_ACTIVE"
                    )
                }

                val result = try {
                    verifier.verifyAndGrant(
                        expectedOwnerAccountId =
                            ownership.accountId,
                        productId = purchase.productId,
                        purchaseToken = purchase.purchaseToken
                    )
                } catch (cancelled: CancellationException) {
                    throw cancelled
                } catch (io: IOException) {
                    return ProcessPurchaseOutcome.Deferred(
                        "BACKEND_NETWORK_UNAVAILABLE"
                    )
                }

                when (result) {
                    is VerifyPurchaseResult.Granted,
                    is VerifyPurchaseResult.AlreadyGranted -> {
                        val verifiedOwner = when (result) {
                            is VerifyPurchaseResult.Granted ->
                                result.ownerAccountId
                            is VerifyPurchaseResult.AlreadyGranted ->
                                result.ownerAccountId
                            else -> error("Unexpected result")
                        }

                        val after = sessions.current()
                        val sameSession =
                            before == after &&
                                after?.accountId == verifiedOwner

                        ProcessPurchaseOutcome.Verified(
                            ownerAccountId = verifiedOwner,
                            visibleInCurrentSession =
                                sameSession
                        )
                    }

                    VerifyPurchaseResult.PendingPayment ->
                        ProcessPurchaseOutcome.Pending

                    VerifyPurchaseResult.NeedsAccountLink ->
                        ProcessPurchaseOutcome.NeedsAccount

                    VerifyPurchaseResult.OwnerConflict ->
                        ProcessPurchaseOutcome.Conflict

                    VerifyPurchaseResult.InvalidPurchase ->
                        ProcessPurchaseOutcome.Invalid

                    is VerifyPurchaseResult.TemporaryFailure ->
                        ProcessPurchaseOutcome.Deferred(
                            result.errorCode
                        )
                }
            }
        }
    }
}
~~~

**Ranh giới ví dụ:**

- `OwnerResolution.Known` chỉ được sinh khi backend/adapter có bằng chứng đủ tin cậy. Nếu client không có mapping, phải trả `NeedsLink`.
- Khi B đang đăng nhập mà token thuộc A, use case defer authenticated request; backend RTDN có thể tiếp tục verify/grant A **không phụ thuộc session B**.
- Khi A logout/login lại A với epoch mới trong lúc verify, `before != after`, không cập nhật UI từ phiên A cũ. UI phiên mới tự đọc entitlement server theo account.
- Backend đã grant trước khi response bị timeout thì client nhận `Deferred`; retry idempotent lấy lại `AlreadyGranted(A)`, không cấp thêm.
- `ProcessPurchaseOutcome` không chứa purchaseToken, không đưa token ra Compose/logs.
- Backend vẫn phải kiểm tra xác thực, product/owner/token/permission; check phía client chỉ giảm nhầm trạng thái UI, không phải security boundary cuối.

### 7.4. Product và quantity cần đối chiếu trên server

Nếu một `Purchase` có nhiều product IDs/quantity trong mô hình được Play hỗ trợ, không chỉ lấy `products.first()` rồi bỏ qua phần còn lại. Backend kiểm tra `packageName`, từng product/quantity/offer đúng contract; consumable nhiều đơn vị cấp đúng số lượng **một lần** theo token, subscription replacement có thể có token lineage. Non-consumable trong bài chọn **một product và một entitlement**, đơn giản hơn những mô hình đó.

---

## 8. Room và WorkManager theo dõi quá trình, không tự xác định Premium

### 8.1. Purchase attempt là workflow record

~~~kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "purchase_attempts",
    indices = [Index("accountId", "status")]
)
data class PurchaseAttemptEntity(
    @PrimaryKey val attemptId: String,
    val accountId: String,
    val sessionEpoch: Long,
    val productId: String,
    val status: String,
    val startedAtMillis: Long,
    val lastCheckedAtMillis: Long?
)
~~~

Status có thể là `CHECKOUT_OPENED`, `NEEDS_RECONCILE`, `PENDING_PLAY`, `VERIFYING`, `VERIFIED`, `NEEDS_ACCOUNT_LINK`. Đó là **trạng thái của workflow client**, không phải một entitlement có giá trị để backend authorize API Premium.

### 8.2. Token cần được bảo vệ trong quá trình retry

- Không ghi purchaseToken vào Logcat/analytics, URL query, Crashlytics custom keys, Compose UI state, SavedStateHandle hoặc WorkManager Data.
- Nếu app cần lưu token để verify sau khi offline, bảo vệ storage app-private phù hợp threat model và scope tài khoản; xóa pending secrets khi server đã tiếp nhận.
- Khi chỉ cần local dedup/hiển thị, có thể lưu **fingerprint/hash** token. Fingerprint không thay raw token để backend gọi Play Developer API.
- Backend quản lý purchaseToken có truy cập giới hạn, encryption/audit. Ledger dùng unique token hoặc HMAC-index ổn định để chặn replay và gán trùng.
- Tránh truyền token trong GET URL; gửi qua TLS endpoint có authentication, backend vẫn phải kiểm chứng với Google.

### 8.3. Reconcile sau mất callback

~~~text
purchase_attempts:
  account=A, epoch=7
  attempt=try-42
  status=NEEDS_RECONCILE

Khi Billing connected / app foreground / user bấm Kiểm tra lại:
  → queryPurchasesAsync(INAPP, SUBS)
    - query ERROR: giữ attempt; retry có giới hạn
    - query OK có Purchase: resolve owner + verify server
    - query OK không có token: không suy chắc "chưa mua";
      đối chiếu backend/RTDN trước khi kết luận
  → nhận backend VerifiedEntitlement(account-scoped)
  → UI active account đọc lại quyền lợi
~~~

**Không** enqueue WorkManager job gọi lại `launchBillingFlow()`. Purchase flow cần một hành động trực tiếp của người dùng, không được thực hiện từ background chỉ vì callback biến mất.

### 8.4. WorkManager cho backend verify an toàn

~~~kotlin
import android.content.Context
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf

class PurchaseReconcileScheduler(
    private val context: Context
) {
    fun scheduleBackendCheck(
        accountId: String,
        attemptId: String
    ) {
        val request =
            OneTimeWorkRequestBuilder<VerifyPendingPurchaseWorker>()
                .setInputData(
                    workDataOf("attempt_id" to attemptId)
                )
                .build()

        WorkManager.getInstance(context)
            .enqueueUniqueWork(
                "billing-verify:$accountId:$attemptId",
                ExistingWorkPolicy.KEEP,
                request
            )
    }
}
~~~

`VerifyPendingPurchaseWorker` là class dự án cần tạo với WorkerFactory/Hilt; code trên chỉ minh họa cách lập lịch. WorkManager `Data` chỉ giữ **opaque attempt ID**, không giữ token. Worker lấy dữ liệu bảo vệ từ repository, kiểm tra account scope/authorization, không dùng session B để verify giao dịch của A.

**Khi nào cần Worker?** Khi app đã biết token và có workflow backend verification hợp lệ, cần thử lại khi kết nối phục hồi. `queryPurchasesAsync` chủ yếu dùng khi Billing connection/foreground sẵn sàng; backend RTDN cho phép reconcile lúc app không chạy. Nếu backend đã nhận token và có owner mapping thì có thể xử lý hoàn toàn ở server.

### 8.5. Mất mạng không được xóa local purchase attempt

~~~text
Worker gọi backend verify tok-X:
  IOException / timeout
  → Giữ purchase attempt NEEDS_RECONCILE.
  → Retry có backoff khi mạng trở lại.
  → Không setPremium=false cho mọi tài khoản.
  → Không mở checkout mới.
  → Nếu server đã commit: trả AlreadyGranted(A).
~~~

Ngược lại `OwnerConflict`/`InvalidPurchase` đã được backend xác nhận không phải lỗi mạng; đưa vào trạng thái xử lý/support thay vì retry vô hạn.

### 8.6. Sổ tay offline-first vẫn hoạt động

Room tiếp tục lưu/hiển thị ghi chú miễn phí trong lúc Billing không sẵn sàng. Dữ liệu Premium đã được backend verify trước đó có thể được cache **theo account và TTL/expiry rõ ràng**, nhưng token Purchase mới chưa verify không được mở khóa Premium offline. Worker đồng bộ ghi chú không nên bị vô hiệu chỉ vì Billing đang mất kết nối.

---

## 9. ViewModel và Compose: phân biệt “chưa rõ” với “thất bại”

### 9.1. UI state theo sự thật nghiệp vụ

~~~kotlin
sealed interface BillingUiState {
    data object Loading : BillingUiState
    data object AvailableToBuy : BillingUiState
    data object OpeningCheckout : BillingUiState
    data object AwaitingPlayResult : BillingUiState

    data object PaymentPending : BillingUiState
    data object VerifyingWithServer : BillingUiState

    data class TemporaryProblem(
        val message: String
    ) : BillingUiState

    data object NeedsAccountResolution : BillingUiState
    data object UserCanceled : BillingUiState
    data object PurchaseInvalid : BillingUiState

    data class PremiumActive(
        val verifiedOwnerAccountId: String
    ) : BillingUiState
}
~~~

Điểm then chốt: `TemporaryProblem` và `AwaitingPlayResult` **không** có nghĩa “Play chưa trừ tiền”. `PaymentPending` chưa được grant. `PremiumActive` chỉ đến từ backend entitlement đã xác minh, scope tài khoản đúng.

### 9.2. Composable không đưa purchase token ra UI

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun PremiumPurchasePanel(
    state: BillingUiState,
    onBuy: () -> Unit,
    onCheckAgain: () -> Unit,
    onContactSupport: () -> Unit
) {
    Column {
        when (state) {
            BillingUiState.Loading ->
                Text("Đang kiểm tra quyền Premium…")

            BillingUiState.AvailableToBuy ->
                Button(onClick = onBuy) {
                    Text("Mở Google Play để mua Premium")
                }

            BillingUiState.OpeningCheckout,
            BillingUiState.AwaitingPlayResult ->
                Text("Đang thực hiện giao dịch…")

            BillingUiState.PaymentPending ->
                Text(
                    "Thanh toán đang chờ hoàn tất. " +
                        "Premium chỉ mở sau khi xác minh."
                )

            BillingUiState.VerifyingWithServer ->
                Text("Đang xác minh với máy chủ…")

            is BillingUiState.TemporaryProblem -> {
                Text(state.message)
                Button(onClick = onCheckAgain) {
                    Text("Kiểm tra lại giao dịch")
                }
            }

            BillingUiState.NeedsAccountResolution -> {
                Text(
                    "Chưa xác định được tài khoản Sổ tay " +
                        "được liên kết với giao dịch."
                )
                Button(onClick = onContactSupport) {
                    Text("Hỗ trợ liên kết giao dịch")
                }
            }

            BillingUiState.UserCanceled ->
                Text("Bạn đã hủy lượt mua.")

            BillingUiState.PurchaseInvalid ->
                Text(
                    "Chưa thể xác minh giao dịch hợp lệ. " +
                        "Bạn có thể kiểm tra hoặc nhờ hỗ trợ."
                )

            is BillingUiState.PremiumActive ->
                Text("Premium đã được xác minh.")
        }
    }
}
~~~

Không hiển thị raw account email, purchaseToken, order ID hay token error trong UI trừ trường hợp hỗ trợ được thiết kế riêng và bảo vệ dữ liệu.

### 9.3. Cập nhật entitlement chỉ từ Flow theo tài khoản

Một model hiển thị có thể dựa vào:

~~~kotlin
data class VerifiedEntitlement(
    val accountId: String,
    val productId: String,
    val active: Boolean,
    val checkedAtMillis: Long
)

fun entitlementVisibleForAccount(
    entitlement: VerifiedEntitlement,
    activeAccountId: String
): Boolean =
    entitlement.active &&
        entitlement.accountId == activeAccountId
~~~

ViewModel nên dùng `flatMapLatest` theo active session để observe entitlement account-scoped từ repository. Khi logout A/login B:

~~~text
UI đang chờ verify tok-X của A.
Phiên đổi sang B/epoch8.
Backend hoàn tất VerifiedEntitlement(A).

Đúng:
  - backend giữ Premium của A.
  - A đăng nhập lại, query server và thấy Premium.
  - B không thấy Premium của A.
  - callback A cũ không ghi globalPremium=true.
~~~

Client check chỉ nhằm tránh UI bleed; **API Premium phía server** vẫn phải kiểm tra authenticated account và entitlement chính thức.

### 9.4. Không tự hiển thị nút “Mua lại” sau mất callback

Nếu Play có thể đã thanh toán nhưng client chưa xác minh được, CTA ưu tiên là **“Kiểm tra lại giao dịch”**, không phải “Thanh toán lần nữa”. Sau khi reconcile đủ thông tin, app mới quyết định hiện trạng thái mua, đã sở hữu, chờ hay liên hệ hỗ trợ.

### 9.5. Cache Premium khi offline là bài toán policy riêng

Có thể cache **entitlement đã verified trước đó** theo account và TTL/expiry, nhất là để người dùng không mất trải nghiệm đã mua khi mất mạng ngắn hạn. Nhưng:

- Mua mới chưa verify → không grant chỉ từ callback.
- Cache A không bao giờ được đọc dưới B.
- Subscription cần tính expiry/grace/on-hold/revoke; không lưu `isPremium=true` vĩnh viễn.
- Khi online, đồng bộ lại backend source of truth.
- Điều kiện xử lý offline cần công bố trong yêu cầu sản phẩm và test riêng.

---

## 10. Acknowledge, consume, retry và refund

### 10.1. Quy tắc theo loại sản phẩm

| Loại | Khi `PURCHASED` + verified/granted | Bước Play sau grant |
|---|---|---|
| Non-consumable `notebook_premium` | Grant một lần cho owner | **Acknowledge** nếu chưa ack |
| Consumable `ai_credits_pack` | Grant số lượng đúng một lần/token/quantity | **Consume** theo policy |
| Subscription `premium_monthly` ban đầu | Grant theo trạng thái subscription và hạn | **Acknowledge initial purchase** |
| Subscription renewal | Cập nhật hạn/lifecycle của entitlement | Không ack mỗi renewal thông thường |
| `PENDING` | Không grant | Không acknowledge/consume |
| Refund/voided/expired | Revoke/adjust theo policy | Cập nhật backend, không giữ quyền sai |

Lưu ý đối với consumable: `consume` có thể tạo khả năng mua lại; **không** consume trước khi backend đã ghi quyền lợi/idempotency tương ứng, nếu không người mua có thể bị mất hàng khi client/backend lỗi.

### 10.2. Acknowledgement là một workflow có retry riêng

~~~text
Backend ledger:
  purchaseToken tok-X → PURCHASED, owner=A
  entitlement Premium A → GRANTED
  acknowledgment → ACK_PENDING

Server job:
  Kiểm tra Play acknowledgement state
  Nếu chưa ACK, gọi acknowledge tương ứng
  Nếu response bị mất, query lại state và retry an toàn
  Khi xác nhận, đánh dấu ACKED
~~~

**Không** gộp retry ACK vào thao tác cấp lại Premium. Server ledger chống grant trùng ngay cả khi ACK API bị gọi lại sau timeout.

### 10.3. Deadline acknowledgement trong test

Theo hướng dẫn Play, cửa sổ acknowledge thông thường cho một giao dịch đã `PURCHASED` là **3 ngày**, nhưng giao dịch của **license tester** có thể **tự refund sau khoảng 3 phút** nếu chưa xử lý acknowledge/consume theo quy định. Vì vậy:

- Test phải xác nhận trạng thái ack, không chỉ hiển thị Premium.
- Không để job ACK chạy backoff lần đầu quá mốc test.
- Không coi 3 phút là quy định của thanh toán production.
- Cửa sổ bắt đầu sau khi pending chuyển thành purchased, không phải khi vẫn `PENDING`.
- Nếu refund vì không ACK, backend phải revoke entitlement theo Google Play, không giữ cache vĩnh viễn.

### 10.4. Subscription không đồng nghĩa “user hủy là hết quyền ngay”

Các trạng thái subscription có thể gồm active, canceled but not expired, grace period, account hold, paused/suspended, expired hoặc revoked. Backend phải quyết định entitlement dựa trên **current Play lifecycle** chứ không dựa vào một lần `onPurchasesUpdated` cũ.

Với Library hiện đại, query subscriptions suspended có option riêng trong `QueryPurchasesParams`. Không mặc định suspended vẫn có quyền, và không lấy empty list từ query làm lý do xóa entitlement mà chưa hỏi backend.

### 10.5. Backend xử lý duplicate/out-of-order RTDN

~~~text
RTDN subscription change #17 → delivered.
RTDN subscription change #17 → delivered again.
RTDN subscription change #16 → arrives late.

Server:
  - Dedupe transport message/operation khi phù hợp.
  - Dùng event như tín hiệu; fetch Play Developer API state mới.
  - Cập nhật entitlement theo snapshot hiện hành.
  - Không rollback trạng thái mới chỉ vì message cũ tới muộn.
~~~

Đối với one-time refund/chargeback, backend nên dùng Voided Purchases API/RTDN theo khả năng và policy để revoke/adjust. Không có client callback **không** có nghĩa backend không thể phát hiện thay đổi.

---

## 11. Thiết lập môi trường thử đúng và an toàn

### 11.1. License tester không dùng tiền thật

Cấu hình Google Play Console:

1. Có ứng dụng/package và sản phẩm `notebook_premium` được cấu hình hợp lệ trong Play Console.
2. Thêm tài khoản thử nghiệm vào nhóm **license testers**.
3. Đăng nhập Google Play Store trên thiết bị/emulator tương thích bằng account tester.
4. Dùng payment methods thử nghiệm (luôn phê duyệt, luôn từ chối, thẻ thanh toán chậm).
5. Bảo đảm backend test có thể verify **test purchase** qua Google Play Developer API với quyền phù hợp.
6. Dùng Play Billing Lab để mô phỏng response codes và một số trạng thái lifecycle.
7. Test thêm qua internal/closed testing track khi cần đánh giá việc phân phối thực.
8. Không dùng thẻ thật ngoài trường hợp pre-release production-readiness có chủ đích, hiểu rõ rủi ro charge.

**Chú ý account Google Play trên thiết bị:** thiết bị nhiều account có thể dùng account đã tải ứng dụng hoặc account đầu tiên tùy lịch sử cài đặt. Không được suy rằng người dùng login Sổ tay bằng A thì Google Play sẽ tự mua bằng cùng email. Trước thử nghiệm, xác nhận account mua trong màn hình Play.

### 11.2. Công cụ nên dùng đúng mục đích

| Công cụ | Kiểm được gì | Không thay thế |
|---|---|---|
| Fake `PlayPurchaseGateway` | Callback bị mất, duplicate, lỗi theo thứ tự cố định | Play checkout thật |
| Fake backend ledger | Idempotency, owner conflict, response mất | Google Developer API production |
| MockWebServer/fault injection | Timeout/503/response lost khi verify | Billing service state thật |
| License tester và test cards | Purchase approved/declined/pending test | Chính sách backend account mapping |
| Play Billing Lab Response Simulator | Một số `BillingResult` codes | Mọi race của process/account/RTDN |
| Play Console test track | App phân phối qua Play, tester hành vi thật | Unit test edge cases |
| Backend RTDN test/consumer | Delivered duplicate/out-of-order/reconcile | Client query on foreground |
| Android emulator/device | Đổi Wi-Fi/airplane, restart app, multi-account UI | Backend idempotency DB |

### 11.3. Play Billing Lab Response Simulator chỉ dành cho môi trường thử

Theo tài liệu Google, Response Simulator yêu cầu Billing Library phù hợp và các metadata test trong Android manifest; phải dùng cấu hình **non-production** và **loại bỏ flags trước khi publish**. Một cấu hình được tài liệu mô tả:

~~~xml
<application ...>
    <!-- Chỉ trong manifest dành cho debug/test variant. -->
    <meta-data
        android:name="com.google.android.play.largest_release_audience.NONPRODUCTION"
        android:value="" />

    <meta-data
        android:name="com.google.android.play.billingclient.enableBillingOverridesTesting"
        android:value="true" />
</application>
~~~

**Không** mang `enableBillingOverridesTesting` vào release production. Đây là config mô phỏng lỗi, không phải cách thay đổi hành vi billing thật của người dùng.

### 11.4. Test không được dựa trên thời lượng tự gia hạn giả

License tester có thời gian renewal/acknowledge rút ngắn. Khi test subscription, tránh hardcode các khoảng thời gian này vào business logic production. Nên sử dụng backend subscription state và thời hạn thật từ Play Developer API.

### 11.5. Test account A/B rõ cả hai tầng

Một bài test đổi tài khoản có thể gồm:

~~~text
Google Play buyer = play-tester-1 (không đổi)
Sổ tay account A/epoch7 → click Mua
Sổ tay account B/epoch8 → login sau khi Play UI mở
Backend purchase owner = A (được kiểm chứng)

Các assertion:
  - Play purchase token tok-X vẫn là của giao dịch đã mua.
  - Token không được gán sang B.
  - B không có Premium.
  - Khi login lại A, A có Premium sau reconcile.
  - Entitlement ledger chỉ ghi tok-X một lần.
~~~

Nếu tester **đổi cả tài khoản Play Store** trên máy, đó là **một chiều kiểm thử khác**. Cần ghi lại biến môi trường này, vì queryPurchasesAsync có thể trả tập sở hữu khác; tuyệt đối không lấy việc query rỗng sau đổi Play account làm bằng chứng cần revoke A.

---

## 12. Unit test: account switch và callback muộn

### 12.1. Fake session không phụ thuộc Android framework

~~~kotlin
class FakeSessionReader(
    var value: AccountSessionSnapshot?
) : SessionSnapshotReader {
    override suspend fun current(): AccountSessionSnapshot? =
        value
}

class FakeOwnerResolver(
    private val ownersByObfuscatedId: Map<String, String>
) : PurchaseOwnerResolver {
    override suspend fun resolve(
        purchaseToken: String,
        obfuscatedAccountId: String?,
        productId: String
    ): OwnerResolution {
        val ownerId = obfuscatedAccountId?.let {
            ownersByObfuscatedId[it]
        }

        return if (ownerId == null) {
            OwnerResolution.NeedsLink
        } else {
            OwnerResolution.Known(
                accountId = ownerId,
                evidence = "TEST_OWNER_MAPPING"
            )
        }
    }
}
~~~

`FakeOwnerResolver` chỉ mô phỏng backend mapping được xác thực. Trong production, client **không** tự tin mọi obfuscated ID không đổi đều thuộc account mà nó khai; backend còn phải kiểm chứng Play token, app, account binding.

### 12.2. Fake backend chỉ grant một lần/token

~~~kotlin
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

class IdempotentFakeVerifier : PurchaseVerifier {
    private val guard = Mutex()
    private val ownerByToken = mutableMapOf<String, String>()

    var grants = 0
        private set

    var calls = 0
        private set

    override suspend fun verifyAndGrant(
        expectedOwnerAccountId: String,
        productId: String,
        purchaseToken: String
    ): VerifyPurchaseResult =
        guard.withLock {
            calls++
            val existing = ownerByToken[purchaseToken]

            when {
                existing == null -> {
                    ownerByToken[purchaseToken] =
                        expectedOwnerAccountId
                    grants++

                    VerifyPurchaseResult.Granted(
                        ownerAccountId = expectedOwnerAccountId,
                        productId = productId
                    )
                }

                existing == expectedOwnerAccountId ->
                    VerifyPurchaseResult.AlreadyGranted(
                        ownerAccountId = existing,
                        productId = productId
                    )

                else ->
                    VerifyPurchaseResult.OwnerConflict
            }
        }
}
~~~

Đây là **fake nghiệp vụ**, không gọi Google Play Developer API. Nó giả định token là hợp lệ để test logic idempotency. Bài integration/backend test phải tự kiểm tra token thực qua Google Play (package/product/state/owner/quantity/expiry).

### 12.3. Helper tạo PurchaseSnapshot thử

~~~kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.Purchase

fun purchased(
    token: String = "tok-X",
    obfuscatedId: String? = "obf-A"
): PlayPurchaseSnapshot =
    PlayPurchaseSnapshot(
        productId = "notebook_premium",
        purchaseToken = token,
        purchaseState = Purchase.PurchaseState.PURCHASED,
        acknowledged = false,
        obfuscatedAccountId = obfuscatedId,
        productType = BillingClient.ProductType.INAPP
    )

fun pending(
    token: String = "tok-X"
): PlayPurchaseSnapshot =
    purchased(token).copy(
        purchaseState = Purchase.PurchaseState.PENDING
    )
~~~

### 12.4. Test PURCHASED vẫn không được cấp cho phiên B

~~~kotlin
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ProcessPlayPurchaseTest {
    private val owners = FakeOwnerResolver(
        mapOf("obf-A" to "A")
    )

    @Test
    fun tokenOfA_whenLoggedInB_neverGrantsB() = runTest {
        val sessions = FakeSessionReader(
            AccountSessionSnapshot("B", 8)
        )
        val backend = IdempotentFakeVerifier()
        val processor = ProcessPlayPurchaseUseCase(
            owners,
            sessions,
            backend
        )

        val result = processor.process(
            purchased(token = "tok-A")
        )

        assertEquals(
            ProcessPurchaseOutcome.Deferred(
                "OWNER_NOT_ACTIVE"
            ),
            result
        )
        assertEquals(0, backend.calls)
        assertEquals(0, backend.grants)
    }

    @Test
    fun pendingPurchase_neverGrantsEntitlement() = runTest {
        val sessions = FakeSessionReader(
            AccountSessionSnapshot("A", 7)
        )
        val backend = IdempotentFakeVerifier()
        val processor = ProcessPlayPurchaseUseCase(
            owners, sessions, backend
        )

        assertEquals(
            ProcessPurchaseOutcome.Pending,
            processor.process(pending())
        )
        assertEquals(0, backend.calls)
        assertEquals(0, backend.grants)
    }

    @Test
    fun purchaseWithNoMapping_needsAccountLink() =
        runTest {
            val sessions = FakeSessionReader(
                AccountSessionSnapshot("B", 8)
            )
            val backend = IdempotentFakeVerifier()
            val processor = ProcessPlayPurchaseUseCase(
                owners, sessions, backend
            )

            assertEquals(
                ProcessPurchaseOutcome.NeedsAccount,
                processor.process(
                    purchased(
                        token = "tok-unknown",
                        obfuscatedId = null
                    )
                )
            )
            assertEquals(0, backend.grants)
        }

    @Test
    fun duplicateCallbacks_areIdempotentForA() = runTest {
        val sessions = FakeSessionReader(
            AccountSessionSnapshot("A", 7)
        )
        val backend = IdempotentFakeVerifier()
        val processor = ProcessPlayPurchaseUseCase(
            owners, sessions, backend
        )

        val first = processor.process(purchased())
        val second = processor.process(purchased())

        assertTrue(
            first is ProcessPurchaseOutcome.Verified
        )
        assertTrue(
            second is ProcessPurchaseOutcome.Verified
        )
        assertEquals(2, backend.calls)
        assertEquals(1, backend.grants)
    }
}
~~~

**Kết quả:** callback tới hai lần khiến backend verify có thể được gọi hai lần, nhưng **hiệu ứng cấp Premium** chỉ một lần. Test không yêu cầu call count = 1; yêu cầu **grant count = 1**.

### 12.5. Test đổi phiên *trong khi* backend đang verify

Kết quả verify có thể bắt đầu dưới A/epoch7 rồi kết thúc khi B/epoch8 đã active. Cần kiểm tra cả trước/sau await.

~~~kotlin
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.async
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class BillingAccountSwitchTest {

@Test
fun accountSwitchDuringVerification_doesNotUpdateB() =
    runTest {
        val started = CompletableDeferred<Unit>()
        val complete = CompletableDeferred<Unit>()

        val sessions = FakeSessionReader(
            AccountSessionSnapshot("A", 7)
        )

        val backend = object : PurchaseVerifier {
            override suspend fun verifyAndGrant(
                expectedOwnerAccountId: String,
                productId: String,
                purchaseToken: String
            ): VerifyPurchaseResult {
                assertEquals("A", expectedOwnerAccountId)
                started.complete(Unit)
                complete.await()

                // Backend vẫn được phép grant cho owner A.
                return VerifyPurchaseResult.Granted(
                    ownerAccountId = "A",
                    productId = productId
                )
            }
        }

        val processor = ProcessPlayPurchaseUseCase(
            owners = FakeOwnerResolver(
                mapOf("obf-A" to "A")
            ),
            sessions = sessions,
            verifier = backend
        )

        val deferred = async {
            processor.process(purchased("tok-A"))
        }

        started.await()
        sessions.value = AccountSessionSnapshot("B", 8)
        complete.complete(Unit)

        val result = deferred.await()

        assertTrue(result is ProcessPurchaseOutcome.Verified)
        result as ProcessPurchaseOutcome.Verified
        assertEquals("A", result.ownerAccountId)
        assertFalse(result.visibleInCurrentSession)
    }
}
~~~

Test này chứng minh **UI B không được cập nhật từ response A**. Một test bổ sung nên dùng **logout A/epoch7 rồi login lại A/epoch9**: cùng account ID nhưng epoch khác, `visibleInCurrentSession` vẫn phải false vì callback thuộc phiên cũ.

### 12.6. Test 20 callback cùng token chỉ grant một lần

~~~kotlin
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class BillingDuplicateTest {

@Test
fun twentyDuplicateCallbacks_onlyOneGrant() = runTest {
    val sessions = FakeSessionReader(
        AccountSessionSnapshot("A", 7)
    )
    val backend = IdempotentFakeVerifier()
    val processor = ProcessPlayPurchaseUseCase(
        owners = FakeOwnerResolver(
            mapOf("obf-A" to "A")
        ),
        sessions = sessions,
        verifier = backend
    )

    val outcomes = List(20) {
        async {
            processor.process(purchased("tok-X"))
        }
    }.awaitAll()

    assertEquals(20, outcomes.size)
    assertTrue(
        outcomes.all {
            it is ProcessPurchaseOutcome.Verified
        }
    )
    assertEquals(1, backend.grants)
}
}
~~~

`Mutex` của fake mô phỏng atomic unique ledger; **trong backend thật** cần unique database constraint/transaction, không trông chờ một `Mutex` trong process vì server có thể chạy nhiều instance.

---

## 13. Test lost HTTP response và retry không cấp trùng

### 13.1. Tình huống: backend commit nhưng client nhận IOException

~~~text
Call #1 verify(tok-X, A):
  Server:
    - Play verification = PURCHASED.
    - Ledger insert tok-X owner=A.
    - Premium grant A.
  Network:
    - Response 200 bị drop.
  Client:
    - IOException / timeout.

Call #2 verify(tok-X, A):
  Server:
    - Tìm thấy token đã grant A.
    - Không INSERT entitlement lần nữa.
    - Trả ALREADY_GRANTED(A).
  Client:
    - UI A đọc quyền Premium đã xác minh.
~~~

### 13.2. Fake lỗi response sau commit

~~~kotlin
import java.io.IOException

class LostResponseVerifier(
    private val delegate: IdempotentFakeVerifier
) : PurchaseVerifier {
    private var firstResponseDropped = false

    override suspend fun verifyAndGrant(
        expectedOwnerAccountId: String,
        productId: String,
        purchaseToken: String
    ): VerifyPurchaseResult {
        val committed = delegate.verifyAndGrant(
            expectedOwnerAccountId,
            productId,
            purchaseToken
        )

        if (!firstResponseDropped) {
            firstResponseDropped = true
            throw IOException(
                "Simulated dropped HTTP response"
            )
        }

        return committed
    }
}
~~~

### 13.3. Test backend chỉ cấp một lần dù client thấy lỗi lần đầu

~~~kotlin
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class BillingResponseLostTest {

@Test
fun responseLostAfterCommit_retryDoesNotDoubleGrant() =
    runTest {
        val ledger = IdempotentFakeVerifier()
        val sessions = FakeSessionReader(
            AccountSessionSnapshot("A", 7)
        )

        val processor = ProcessPlayPurchaseUseCase(
            owners = FakeOwnerResolver(
                mapOf("obf-A" to "A")
            ),
            sessions = sessions,
            verifier = LostResponseVerifier(ledger)
        )

        val first = processor.process(
            purchased("tok-response-lost")
        )
        assertEquals(
            ProcessPurchaseOutcome.Deferred(
                "BACKEND_NETWORK_UNAVAILABLE"
            ),
            first
        )
        assertEquals(1, ledger.grants)

        val second = processor.process(
            purchased("tok-response-lost")
        )
        assertTrue(
            second is ProcessPurchaseOutcome.Verified
        )
        assertEquals(1, ledger.grants)
        assertEquals(2, ledger.calls)
    }
}
~~~

Nếu app gửi một token lên server nhiều lần do process death/WorkManager retry, điều kiện **không cấp trùng** vẫn phải giữ bằng DB uniqueness. Đây là test cần có ngay cả khi callback Play không bị lặp.

### 13.4. Test lost Billing callback không phải failed purchase

Tạo fake gateway có:

~~~text
launchBillingFlow → OK
onPurchasesUpdated → KHÔNG BAO GIỜ ĐƯỢC GỌI
user trở về app → queryPurchasesAsync INAPP → [tok-X PURCHASED]
server verify(tok-X, A) → GRANTED(A)
~~~

Assert:

1. Trước query, UI không hiển thị Premium hoặc “giao dịch thất bại”.
2. `launchBillingFlow` chỉ gọi **một lần** từ click.
3. Không có tự động “mở checkout lần hai”.
4. Sau `queryPurchasesAsync`, backend verify được gọi.
5. Backend grant A một lần; UI A active, B không active.

Dùng fake để điều khiển thứ tự; sau đó test thật với license tester và mạng ngắt giữa checkout/callback, vì hành vi callback thực tế phụ thuộc Play/system.

### 13.5. Test query trả ERROR không được coi là empty-ownership

~~~text
Billing query result:
  responseCode = NETWORK_ERROR
  purchases = []

Wrong:
  revokeAllPremiumForCurrentAccount()

Correct:
  retain verified entitlement state per policy
  mark reconciliation pending
  retry query with backoff when network returns
~~~

Kể cả `query OK + []`, backend có thể đã có entitlement do purchase ngoài app/Play account khác/consumed item. Đừng dùng “không thấy trong client” để revoke khi thiếu backend lifecycle verification.

---

## 14. Kịch bản kiểm thử thiết bị thật và Play Billing Lab

### 14.1. Chia test thành ba lớp độc lập

**Lớp 1 — Unit test không cần Play:**

- Fake `PurchaseOwnerResolver`, session A/B và fake backend ledger.
- Callback đến trễ/đến hai lần, pending → purchased, network timeout.
- Fake monotonic clock / coroutine dispatchers để điều khiển thứ tự.
- Assert **grant count** và **owner** chứ không chỉ text UI.

**Lớp 2 — Backend/HTTP integration:**

- Google Play Developer API sandbox/test purchase hoặc stub dữ liệu verify có contract.
- Backend DB transaction unique token.
- Network response bị drop sau commit.
- RTDN duplicate/out-of-order.
- ACK/consume retries, refund/revoke và subscription state.
- Auth account A/B, không lộ trạng thái của tài khoản khác.

**Lớp 3 — Android + Play test purchase:**

- License tester trên thiết bị có Google Play Store.
- Test cards approve/decline/slow pending.
- Google Play Billing Lab Response Simulator.
- App background/kill, mất mạng, xoay màn hình.
- Đổi tài khoản trong Sổ tay và, trong bộ test riêng, đổi Google Play account.
- So sánh client trace (không có secret) với backend ledger/Play state.

Không yêu cầu mọi lỗi khó đều phải được tái tạo bằng thao tác kéo Wi-Fi thủ công. Các race khó có thể dùng fake/fault injection để cho kết quả **deterministic**, sau đó bổ sung test thiết bị đại diện.

### 14.2. Test mạng ngắt trước lúc mua

Thực hiện:

1. Login Sổ tay A, sản phẩm được query khi còn mạng.
2. Tắt kết nối mạng trước khi nhấn Mua hoặc dùng Response Simulator cho `NETWORK_ERROR` nếu hỗ trợ tình huống tương ứng.
3. Nhấn Mua một lần.
4. Ghi nhận `launchBillingFlow` response; nếu không mở được checkout, UI báo lỗi tạm.
5. Khôi phục kết nối; nhấn nút “Kiểm tra lại giao dịch” trước khi đề nghị mua lại.
6. Nếu xác minh chưa có giao dịch, người dùng **có thể chủ động mua lại**.

Assert không có Premium mới nếu không có token được backend verify; không tự tạo nhiều purchase flows.

### 14.3. Test mạng ngắt sau thanh toán nhưng trước callback

1. License tester mua thành công sản phẩm thử.
2. Dùng fault injection có kiểm soát ở adapter callback/query để mô phỏng app **không nhận** `onPurchasesUpdated`. Với test thiết bị, có thể chuyển background/ngắt mạng đúng mốc nhưng không dựa vào timing ngẫu nhiên để đánh giá logic đơn vị.
3. Đóng/restart app.
4. Kết nối Billing; gọi `queryPurchasesAsync` cho loại `INAPP`.
5. Nếu trả Purchase `PURCHASED`, verify backend.
6. Nếu backend đã nhận RTDN và grant A, gọi lại verify phải trả idempotent.
7. UI hiện Premium A khi backend xác nhận; không có double grant.

**Tránh diễn giải sai:** việc Wi-Fi tắt không đảm bảo mọi giao dịch sẽ không sinh callback. Cần test fake để **chủ động bỏ callback** và test Play thật để kiểm tra dòng trạng thái thực tế.

### 14.4. Test mất mạng giữa backend request/response

Cấu hình backend test:

~~~text
Request: POST verify(tok-X, account=A)
Server:
    Google verify → PURCHASED
    INSERT unique token tok-X → owner A
    GRANT premium A
    COMMIT
Response:
    đóng kết nối trước khi client nhận 200
~~~

Sau đó:

- App nhận IOException/timeout, UI tạm thời “Chưa thể xác minh”.
- Backend ledger phải có **một** grant.
- Retry cùng token trả `ALREADY_GRANTED(A)`.
- Không xóa cache verified cũ của A hoặc bật Premium cho B.
- ACK/consume độc lập tiếp tục thực hiện; không vì HTTP response mất mà quên hạn ACK.

### 14.5. Test đổi tài khoản **trước** callback

~~~text
Play buyer vẫn là play-tester-1.
10:00 A/epoch7 nhấn Mua.
10:01 Play transaction PURCHASED.
10:01:30 A logout, B/epoch8 login.
10:02 onPurchasesUpdated của A tới muộn.
~~~

Kỳ vọng:

- Callback không gọi `verifyAndGrant(tok-X, expectedOwner=B)`.
- Nếu backend đã biết token thuộc A, xử lý trên server/đợi A login lại.
- B vẫn Free (trừ khi B có entitlement riêng).
- Khi A login lại epoch9, A query backend và nhận Premium nếu token đã verified.
- Nếu token owner chưa xác định, UI hỗ trợ account linking; không gán tự động B.

### 14.6. Test đổi tài khoản **sau** backend commit

~~~text
A gửi verify tok-X.
Server commit entitlement A.
A logout, B login.
HTTP 200 GRANTED(A) đến khi B đang active.
~~~

Kỳ vọng:

- Backend entitlement A đã đúng.
- `ProcessPurchaseOutcome.Verified(owner=A, visible=false)`.
- ViewModel B chỉ đọc account-scoped entitlement B.
- Không có global premium flag làm B nhận quyền.
- Login lại A → Premium được khôi phục từ backend.

### 14.7. Test logout A rồi login lại A/epoch mới

Tuy account ID cùng là A nhưng epoch thay đổi:

~~~text
T0 A/epoch7 khởi tạo verify.
T1 Logout A.
T2 Login lại A/epoch9.
T3 Response của request T0 trả về.
~~~

Kỳ vọng: request cũ **không trực tiếp cập nhật UI theo epoch9**. Tuy nhiên server entitlement của A vẫn được lưu đúng và phiên mới có thể query lại để thấy. Epoch là **UI/session fencing**, không phải cách xóa một quyền lợi thực đã mua.

### 14.8. Test pending purchase với thẻ thanh toán chậm

License testers có phương thức thử pending tự hoàn tất hoặc từ chối sau vài phút.

**Slow approves:**

~~~text
Checkout -> PENDING
  -> Không grant, không ACK
Sau một khoảng:
  -> PURCHASED (có thể khi app đang đóng)
  -> Query/RTDN tìm thấy
  -> Verify → grant đúng owner
  -> ACK
~~~

**Slow declines:**

~~~text
Checkout -> PENDING
  -> Không grant
Play later canceled/declined
  -> Không grant
  -> Không ACK
  -> UI nói payment chưa hoàn tất/từ chối,
     không tự retry purchase flow.
~~~

Đừng đặt kiểm thử dựa trên số phút cụ thể của thẻ thử vì mô phỏng của Google có thể thay đổi. Assert trạng thái theo **event và query/Developer API**.

### 14.9. Test đổi Google Play account trên cùng thiết bị

Kịch bản khác với A/B login:

1. Play tester 1 mua `notebook_premium`.
2. App owner A đã verify entitlement.
3. Chuyển Play Store account sang tester 2 (qua bước test có kiểm soát).
4. `queryPurchasesAsync` có thể trả kết quả khác theo account Play được chọn.
5. Backend vẫn phải xử lý entitlement A theo lifecycle/ownership đã xác minh; **không revoke A chỉ vì một query client rỗng**.
6. Nếu tester 2 mua sản phẩm, token khác phải đi qua owner binding rõ ràng.
7. Đừng lấy email Play account hoặc vị trí trong danh sách account để đoán owner.

### 14.10. Test process death trong lúc checkout

Có thể dùng lệnh test/đóng app trong emulator để mô phỏng process bị kill, nhưng **không** clear app data nếu mục tiêu là quan sát Room pending attempt còn lại.

Kỳ vọng:

- Activity recreation không tự mở checkout lần hai.
- Local pending attempt vẫn có hoặc được rehydrate.
- Khi app mở lại, kết nối Billing và query/reconcile.
- Không dùng biến `remember { isPurchased = ... }` làm nguồn thật.
- Backend RTDN vẫn xử lý giao dịch nếu có event/owner.
- WorkManager không tự khởi chạy checkout.
- Nếu process bị force-stop, không hứa WorkManager tự chạy đúng giờ khi app chưa được mở lại.

### 14.11. Test subscription ngoài ứng dụng

Với `premium_monthly`, mua/restore/cancel trên Play Store hoặc qua kênh được hỗ trợ có thể làm client không nhận `PurchasesUpdatedListener`. Backend nhận RTDN khi phù hợp, gọi Play Developer API và cập nhật entitlement. Client hỏi entitlement khi app mở lại. Không tự cho rằng subscription đã hết quyền ngay khi user nhấn “Hủy”; cần xem expiry/hold/grace/suspended thực tế.

---

## 15. Ma trận nghiệm thu

| Mã | Ca kiểm thử | Kết quả bắt buộc |
|---|---|---|
| PB-01 | `launchBillingFlow() == OK` | Chỉ “checkout opened”, chưa grant |
| PB-02 | User hủy purchase UI | Không grant; không tự hỏi mua lại |
| PB-03 | Play trả `PENDING` | Không grant, không ack/consume |
| PB-04 | `PENDING → PURCHASED` khi app foreground | Verify backend, grant đúng account |
| PB-05 | `PENDING → PURCHASED` khi app đóng | Query/RTDN recovery |
| PB-06 | Pending sau đó bị hủy | Không grant |
| PB-07 | Play purchase approved, backend verify fail | Không fake premium |
| PB-08 | Client mất mạng trước checkout | UI retry tự nguyện, không grant |
| PB-09 | Client mất mạng sau Play success trước callback | Query/reconcile khi có mạng |
| PB-10 | Callback hoàn toàn không đến | Không gọi mua lại tự động |
| PB-11 | Callback đến hai lần cùng token | Backend grant một lần |
| PB-12 | 20 callback đồng thời cùng token | Unique ledger, chỉ một grant |
| PB-13 | Backend commit rồi response mất | Retry idempotent, không double grant |
| PB-14 | Server verify API timeout trước commit | Không grant, retry sau |
| PB-15 | Backend verify trả OWNER_CONFLICT | Không gán sang account khác |
| PB-16 | Token không có obfuscated account mapping | NeedsLink, không grant B |
| PB-17 | A/epoch7 mua, B/epoch8 active khi callback | B không Premium |
| PB-18 | A logout/login lại A/epoch9 | Callback epoch7 không sửa UI epoch9 |
| PB-19 | A có entitlement, B login | UI B không đọc cache A |
| PB-20 | Backend GRANTED(A), response tới lúc B active | UI B không hiển thị Premium |
| PB-21 | Play account đổi, query trả rỗng | Không tự revoke backend entitlement |
| PB-22 | Billing query trả NETWORK_ERROR | Không diễn giải như không sở hữu |
| PB-23 | Billing query OK nhưng list trống | Reconcile backend trước kết luận |
| PB-24 | Billing SERVICE_DISCONNECTED | Reconnect/backoff query |
| PB-25 | Billing SERVICE_UNAVAILABLE | Retry có giới hạn |
| PB-26 | Billing ITEM_ALREADY_OWNED | Query/reconcile, không tạo duplicate |
| PB-27 | Product details/offer không hợp lệ | Không launch/không grant |
| PB-28 | RTDN duplicate | Idempotent processing |
| PB-29 | RTDN out-of-order | Fetch Play state mới, không rollback sai |
| PB-30 | One-time non-consumable PURCHASED verified | Grant + ACK đúng quy tắc |
| PB-31 | Consumable PURCHASED verified | Grant quantity once + consume |
| PB-32 | Subscription initial verified | Grant theo lifecycle + ACK |
| PB-33 | Subscription renewal | Không ACK riêng mỗi renewal |
| PB-34 | Ack response mất | Recheck/retry; không grant lại |
| PB-35 | Test purchase không ack đúng hạn | Phát hiện refund/revoke |
| PB-36 | Refund/chargeback sau grant | Backend cập nhật/revoke |
| PB-37 | Subscription canceled but not expired | Không revoke quá sớm |
| PB-38 | Subscription on hold/suspended | Không grant trái policy |
| PB-39 | Subscription được phục hồi | Đọc backend state mới |
| PB-40 | Client offline sau khi đã verify từ trước | Cache account-scoped theo policy |
| PB-41 | Client offline với token chưa verify | Không mở Premium lần đầu |
| PB-42 | Worker retry token của A khi B login | Không gửi bằng session B |
| PB-43 | WorkManager Data | Không chứa purchaseToken/access token |
| PB-44 | Process kill khi checkout | Query/recovery, không duplicate flow |
| PB-45 | Process kill sau Room attempt trước query | Rehydrate pending attempt |
| PB-46 | App không nhận callback mua ngoài app | Query/RTDN phục hồi |
| PB-47 | Compose recomposition | Không tự launchBillingFlow |
| PB-48 | Backend ledger nhiều server instances | DB unique constraint giữ một grant |
| PB-49 | Google Play buyer khác app account | Owner policy rõ, không auto-map |
| PB-50 | Logs/analytics | Không lộ purchaseToken, email, raw receipt |
| PB-51 | Basic text note/offline Room | Vẫn hoạt động khi Billing mất kết nối |
| PB-52 | UI xác minh mất phản hồi | Hiện “Kiểm tra lại”, không nói “chưa mua” |
| PB-53 | Payment rejected trong môi trường test | Không grant và có UX rõ |
| PB-54 | Non-consumable đã sở hữu | Không đề nghị mua lại vô cớ |
| PB-55 | Play Billing Lab test overrides | Chỉ nằm trong debug/nonproduction |
| PB-56 | Backend owner verification qua Google API | Không tin obfuscated ID đơn độc |
| PB-57 | Purchase quantity >1 (nếu hỗ trợ) | Cấp đúng quantity một lần |
| PB-58 | Subscription replacement/linked token | Tránh double entitlement |
| PB-59 | Session logout rồi retry HTTP | Không gửi A token dưới B |
| PB-60 | Account A đăng nhập lại | Restore entitlement đã verify |

**Điểm nghiệm thu trọng yếu:** *token được xử lý đúng một lần về mặt hiệu ứng* và *entitlement chỉ thuộc một account đúng*. Một test chỉ có màn hình hiện chữ “Mua thành công” là **không đạt**, kể cả payment test được Google Play chấp nhận.

---

## 16. Bài thực hành: một giao dịch thử, hai tài khoản, ba lần mất tín hiệu

### 16.1. Dữ kiện và giả định

Đây là **một kịch bản giả định có thời gian cố định** để học cách kiểm thử. Các biến thể phía sau là tình huống độc lập, **không** cộng thêm giao dịch hoặc grant vào kịch bản chính.

~~~text
Sản phẩm: notebook_premium
Loại: one-time non-consumable
Chính sách: một purchaseToken chỉ gán cho tối đa
           một tài khoản Sổ tay, backend xác minh trước grant.

Google Play buyer = play-tester-G1 (không đổi).
Sổ tay A/epoch7 khởi tạo checkout.
Sổ tay B/epoch8 đăng nhập sau khi A logout.
Sổ tay A/epoch9 đăng nhập lại.

Purchase token giả = tok-777.
Obfuscated ID lúc launch = obf-A.
Backend có ledger UNIQUE(purchaseToken).
Đây là license tester và test cards, không phải tiền thật.
~~~

**Timeline:**

| Mốc | Thời điểm | Sự kiện |
|---|---|---|
| T0 | 14:00:00 | A/epoch7 bấm Mua, `launchBillingFlow` trả `OK` |
| T1 | 14:01:00 | Play trả trạng thái `PENDING` cho `tok-777` |
| T2 | 14:02:00 | Play chuyển `tok-777` sang `PURCHASED`; app mất mạng/background, không nhận callback |
| T3 | 14:02:15 | Backend nhận RTDN, verify Play API, xác nhận `obf-A`, commit ledger owner A và grant Premium A |
| T4 | 14:02:20 | Backend gọi ACK; response HTTP ACK bị mất dù Play đã xử lý |
| T5 | 14:02:40 | Backend query lại acknowledgement state và thấy `ACKED` |
| T6 | 14:03:00 | User logout A, login B/epoch8 |
| T7 | 14:04:00 | B mở app, Billing query `INAPP` thấy `tok-777 PURCHASED` vì Play buyer vẫn là G1 |
| T8 | 14:10:00 | User logout B, login A/epoch9, query và bắt đầu kiểm tra `tok-777` |
| T9 | 14:10:10 | Backend trả `ALREADY_GRANTED(A)` nhưng app mất HTTP response |
| T10 | 14:10:30 | App retry cùng token, backend trả `ALREADY_GRANTED(A)`; UI A đọc entitlement |

**Giả định:** tại T3 backend xác minh thành công sản phẩm, package, token và owner A. T4 Play thật sự đã ACK dù response thất lạc; T5 chỉ kiểm tra lại. Mốc thời gian không phải bảo đảm độ trễ RTDN/WorkManager trong môi trường thật.

### 16.2. Câu hỏi tự làm

1. Ở T0, `launchBillingFlow() == OK` có đủ để cấp Premium A không?
2. T1 `PENDING` có được grant hoặc ACK không?
3. T2 thiếu callback: có thể kết luận chưa mua và mở checkout lần hai tự động không?
4. T3 backend có thể grant A dù điện thoại offline không? Với điều kiện gì?
5. T4 response ACK mất: có cần grant Premium A một lần nữa khi ACK retry không?
6. T5 `ACKED` cho biết điều gì; có phải người học đã nhìn thấy notification không?
7. Ở T7, B đang đăng nhập nhưng query Play thấy token. B có Premium không?
8. Nếu B gọi `verify(tok-777, owner=B)` thì backend phải làm gì?
9. T8 login A/epoch9: callback epoch7 có được tự chỉnh Compose state của phiên mới không?
10. T9 response backend mất: có cần cấp lại Premium không?
11. T10 `ALREADY_GRANTED(A)`: UI A có Premium không? Backend đã có bao nhiêu **hiệu ứng grant**?
12. Trong timeline có bao nhiêu **giao dịch mua Play** được thực hiện?
13. Nên cho nút **Mua lại** hay **Kiểm tra lại giao dịch** khi outcome chưa rõ?
14. Có được gửi token A qua endpoint được xác thực bởi B để “xử lý hộ” không?
15. Nêu năm test quan trọng nhất của kịch bản.

### 16.3. Bảng tự đối chiếu

| Mốc | Play state | Entitlement A | Entitlement B | Kết quả |
|---|---|---|---|---|
| T0 | Checkout opened | Không đổi | Không đổi | Không grant |
| T1 | PENDING | **Không** | **Không** | Không ACK |
| T2 | PURCHASED | Chờ verify | Không | Query/RTDN recovery |
| T3 | PURCHASED verified | **GRANTED một lần** | Không | Ledger tok-777 owner A |
| T4 | ACK response lost | GRANTED | Không | Recheck ACK, không grant lại |
| T5 | ACKED | GRANTED | Không | Play đã ghi ACK |
| T6 | Đã mua | GRANTED backend | Không | UI B chỉ đọc B |
| T7 | Query có tok-777 | GRANTED backend | **Không** | Không gán token A cho B |
| T8 | Đã mua | GRANTED backend | Không | A/epoch9 hỏi lại |
| T9 | Server ALREADY_GRANTED, response lost | GRANTED | Không | Retry idempotent |
| T10 | Server ALREADY_GRANTED | **GRANTED** | Không | UI A thấy Premium |

**Kết quả đếm:**

~~~text
Số token PURCHASED hợp lệ của kịch bản: 1 (tok-777).
Số lần khởi tạo checkout:                 1 (T0).
Số hiệu ứng grant Premium trong ledger:   1 (cho A).
Số tài khoản được gán tok-777:           1 (A).
Số lần B được grant từ tok-777:          0.
Số checkout tự khởi chạy vì mất callback: 0.
Số lần verify/retry có thể diễn ra:      nhiều.
Số hiệu ứng ACK Play đã xác nhận:        1.
~~~

### 16.4. Lời giải các câu hỏi

1. **Không:** `launchBillingFlow() == OK` chỉ nói checkout đã mở.
2. **Không:** T1 chưa thanh toán hoàn tất, không grant/ACK.
3. **Không:** callback mất không chứng minh thất bại; cần query và server reconcile.
4. **Có:** nếu backend RTDN có tín hiệu, verify Play API hợp lệ, owner A được xác nhận và transaction idempotent.
5. **Không:** grant đã commit tại T3; ACK là workflow riêng.
6. `ACKED` chỉ nói Play đã ghi nhận xử lý, không phải người dùng thấy UI notification.
7. **Không:** Play buyer G1 và app account B là hai danh tính khác nhau.
8. Trả `OWNER_CONFLICT`/tương đương, không tự reassign sang B.
9. **Không:** callback epoch7 không trực tiếp cập nhật UI epoch9; epoch9 lấy lại entitlement A từ backend.
10. **Không:** HTTP lost chỉ làm client chưa nhận câu trả lời, không xóa ledger.
11. **Có** sau khi UI A đọc entitlement đã verified. **Grant count = 1**.
12. **1** giao dịch mua Play, không tính các lần verify/query/ACK là mua mới.
13. **Kiểm tra lại giao dịch** là lựa chọn an toàn trước.
14. **Không:** không dùng session B để gửi token A. Backend RTDN hoặc A login đúng scope xử lý.
15. Các test: pending không grant/ACK; callback mất nhưng query phục hồi; A không bị gán sang B; commit+response lost không double grant; ACK lost thì query/retry vẫn ACKED.

### 16.5. Pseudo-assertions để thực hành

~~~text
T1:
  assert(premiumA == false)
  assert(ackCalls == 0)

T3:
  assert(ledger.count(tok-777) == 1)
  assert(entitlementOwner(tok-777) == A)

T7:
  assert(uiAccount == B)
  assert(uiPremiumB == false)
  assert(verifyTokenOfAUnderSessionB == 0)

T10:
  assert(uiAccount == A)
  assert(uiPremiumA == true)
  assert(ledger.grantCount(tok-777) == 1)
  assert(playAckState(tok-777) == ACKED)
~~~

Đây là pseudo-code cho test assertions, không phải hàm Kotlin chạy độc lập. Purchase token giả chỉ dùng trong môi trường test; không in purchase token thật trong logs.

---

### 16.6. Biến thể độc lập A — Giao dịch chờ rồi bị từ chối

Một **giao dịch khác** có token giả `tok-declined`. Play trả `PENDING`, sau đó phương thức thanh toán chậm bị từ chối.

**Câu hỏi:** cần grant, ACK hay refund thủ công không?

**Đáp án:** Không grant, không ACK token đang PENDING/canceled. UI hiện trạng thái “Chưa hoàn tất thanh toán” và người dùng có thể chủ động thử lại nếu muốn. Không cộng token này vào số giao dịch thành công của timeline chính.

### 16.7. Biến thể độc lập B — Server grant rồi ACK thất bại

Một token khác `tok-ack-later` được backend verify và grant A; khi ACK thì Google Play chưa sẵn sàng hoặc HTTP timeout, ledger ghi `ACK_PENDING`.

**Câu hỏi:** có cấp lại Premium lần nữa khi retry ACK? Có tự xóa quyền A lập tức?

**Đáp án:** Không grant lại. Backend cần retry ACK nhanh theo policy, đọc acknowledgement state khi response không rõ và theo dõi deadline. Quyền đã grant có thể tiếp tục theo policy cho tới khi Play trả trạng thái refund/revoke. Nếu do không ACK Play hoàn tiền, backend phải điều chỉnh entitlement theo sự thật từ Play; không được bỏ qua hậu quả đó.

### 16.8. Biến thể độc lập C — Đổi Google Play account

Play tester G1 mua token `tok-G1` gắn A, rồi tester chuyển Store sang G2. `queryPurchasesAsync` trả list rỗng trong context mới.

**Đáp án:** Không tự revoke A từ query rỗng. Backend cần dựa trên token và lifecycle qua Play Developer API/RTDN, kiểm tra chính sách owner và refund. Việc đổi Play account không đồng nghĩa một token đã verified “biến mất” khỏi ledger server.

### 16.9. Biến thể độc lập D — Subscription cancel nhưng còn hạn

Một giao dịch subscription `premium_monthly` độc lập đã được server verify cho A. User hủy auto-renew vào ngày 15; Play vẫn xác nhận quyền còn hiệu lực đến ngày 30 của kỳ đã trả.

**Đáp án:** Không revoke Premium ngay ngày 15 chỉ vì nhấn Cancel. Backend dùng trạng thái subscription và expiry/lifecycle hiện hành. Không suy quy tắc này trực tiếp cho consumable hoặc non-consumable.

### 16.10. Biến thể độc lập E — Consumable quantity 3, retry ba lần

Một token khác `tok-credits` mua `quantity=3` credits. Backend commit +3 credits cho A, response bị mất, client gửi retry cùng token thêm ba lần.

**Đáp án:**

~~~text
Số lượng Play xác minh:     3
Số lần HTTP verify gọi:     4 (lần đầu + 3 retry)
Số token duy nhất:          1
Tổng credits được grant:    3
KHÔNG PHẢI:                3 × 4 = 12
~~~

Backend dùng token + quantity và ledger idempotent; consume theo policy sau khi quyền lợi tương ứng đã ghi chắc chắn. Nếu endpoint bất cẩn cộng credits mỗi lần retry, test phải thất bại.

### 16.11. Bài mở rộng: tự viết test

Viết hoặc bổ sung các test:

1. `verify(tok-X, A)` lần đầu `Granted(A)`, lần sau `AlreadyGranted(A)`.
2. `verify(tok-X, B)` bị từ chối vì token thuộc A.
3. `PurchaseState.PENDING` không bao giờ gọi verifier.
4. Query trả `NETWORK_ERROR` trong khi A có cache entitlement verified hợp lệ → không revoke hàng loạt.
5. Callback A/epoch7 tới sau logout/login A/epoch9 → phiên mới không nhận event cũ trực tiếp.
6. Backend grant A, ACK pending → retry ACK không grant lại.
7. 20 purchase events từ callback/query/RTDN cùng token → DB chỉ có **một** grant.
8. User đã sở hữu non-consumable → app query/reconcile, không tự mở checkout lặp.

---

## 17. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| `launchBillingFlow() == OK` rồi bật Premium | Grant trước khi mua thành công | Chờ PURCHASED + backend verify |
| Nhận `PENDING` rồi grant/ack | Mở quyền khi chưa trả tiền | Chỉ xử lý sau khi chuyển PURCHASED |
| Callback biến mất nghĩa giao dịch thất bại | Có thể khiến user mua lại | queryPurchasesAsync + backend reconcile |
| Checkout lỗi mạng là auto launch lại | Spam purchase flow/có thể gặp already-owned | Retry query, user quyết định mua |
| Mỗi callback đều cộng entitlement | Double grant | Unique purchase token ledger |
| Backend commit rồi response mất thì grant lại | Double grant | Idempotency và trả AlreadyGranted |
| Dùng account đang login làm owner mọi token | Premium của A sang B | Owner resolution đã xác minh |
| Chỉ so sánh account ID, bỏ session epoch | Callback cũ sửa UI phiên mới | Account + epoch fencing |
| Obfuscated ID bằng raw email/JWT | Rò PII hoặc bị Play chặn | Stable opaque identifier, HMAC/hash |
| Tin obfuscated ID client như bằng chứng đủ | Sai owner/fraud | Verify Play API và server mapping |
| Dùng callback để cập nhật global `isPremium=true` | UI B hưởng quyền A | Account-scoped entitlement Flow |
| Không có callback thì không có recovery | Người mua không thấy Premium | Query trên connect/resume + RTDN |
| Query lỗi trả list rỗng → revoke | Mất quyền giả | Phân biệt error với empty successful |
| Query OK rỗng → revoke luôn | Mất entitlement ngoài app/Play account khác | Reconcile lifecycle server |
| Không xử lý Play account khác app account | Lẫn user và buyer | Test hai danh tính riêng |
| Chỉ dùng purchaseToken lần đầu, không lưu ledger | Không chống replay | Backend UNIQUE(token) |
| Dùng Order ID thay token cho mọi idempotency | Dễ sai với renewal/replacement | Model theo purchaseToken/lineage |
| Lưu token vào WorkManager.Data/logs | Rò bằng chứng mua | Secure store/backend + opaque attempt ID |
| Worker tự gọi launchBillingFlow | Không có user consent/Activity | Không mua trong background |
| Ack trước verify/grant | Mất quyền dù giao dịch đã xử lý | Grant verified rồi ack/consume |
| Quên ack hoặc ack PENDING | Refund/lifecycle sai | Job ack riêng theo state |
| ACK response mất = chắc chưa ACK | Có thể retry không đúng | Query acknowledgement state |
| Consume consumable trước grant | Người mua mất quyền nhận hàng | Ledger/quantity trước consume |
| Dùng cache Premium không expiry cho subscription | Giữ quyền sai khi on hold/revoke | Backend lifecycle + TTL |
| RTDN duplicate tạo grant mới | Double grant | Idempotent server processor |
| RTDN đến muộn rollback state mới | Entitlement sai | Fetch Play current state |
| Test bằng payment thật không kiểm soát | Rủi ro tài chính | License tester/test cards |
| Mang Billing Lab overrides vào production | Sai môi trường/policy | Chỉ manifest test variant |
| Chỉ test happy path | Không thấy race/lost callback | Fault injection + A/B test |
| Bỏ qua test basic notes offline | Billing lỗi chặn nghiệp vụ chính | Room/WorkManager core độc lập |

---

## 18. Checklist nghiệm thu

### Trước khi mở checkout

- [ ] Sản phẩm/offer lấy qua `queryProductDetailsAsync` phù hợp bản Billing Library.
- [ ] Chỉ gọi `launchBillingFlow` khi người dùng nhấn rõ ràng.
- [ ] Ghi purchase attempt trước khi launch, gắn `accountId`/`epoch`.
- [ ] Có `obfuscatedAccountId` ổn định không chứa raw email/PII.
- [ ] Khi `launchBillingFlow` trả `OK`, UI chỉ ghi checkout started.
- [ ] Hỗ trợ user hủy hoặc billing unavailable mà không tự grant.

### Khi Play trả Purchase hoặc callback bị mất

- [ ] Xử lý cả `PurchasesUpdatedListener` và `queryPurchasesAsync`.
- [ ] Query khi Billing connection thành công và app foreground/resume.
- [ ] Response code lỗi không bị diễn giải thành “không sở hữu”.
- [ ] Không tự mua lại khi chưa rõ trạng thái giao dịch.
- [ ] `PENDING` không được grant/ACK/consume.
- [ ] `PURCHASED` được gửi backend xác minh.
- [ ] Tách subscription, consumable, non-consumable, quantity/linked tokens.
- [ ] Có đường phục hồi từ RTDN khi app không chạy.

### Backend và tài khoản

- [ ] Backend gọi Google Play Developer API, kiểm tra package/product/state.
- [ ] Token chỉ claim được bởi một owner hợp lệ.
- [ ] DB có unique token constraint/transaction; duplicate callback không double grant.
- [ ] Backend xử lý response lost sau commit idempotent.
- [ ] A/epoch7 mua, B/epoch8 active: B không nhận quyền A.
- [ ] Logout/login lại A/epoch9: callback cũ không trực tiếp sửa UI mới.
- [ ] Token không rõ owner có `NeedsLink`, không tự gán user hiện hành.
- [ ] Google Play buyer khác app account được test tách biệt.
- [ ] Backend API Premium authorize dựa vào entitlement của user đang đăng nhập.
- [ ] Không log raw purchaseToken, thông tin payment hay email tester.

### Acknowledge, retry và lifecycle

- [ ] Non-consumable đã PURCHASED/verified được acknowledge.
- [ ] Consumable grant quantity đúng một lần rồi consume theo contract.
- [ ] Initial subscription ack theo policy, không ack mỗi renewal.
- [ ] Server theo dõi ack state và xử lý response ack bị mất.
- [ ] Test license tester không bỏ sót deadline xử lý ngắn.
- [ ] Có xử lý refund/revoke/chargeback, subscription hold/suspended/expired.
- [ ] RTDN duplicate/out-of-order không tạo quyền trùng/trạng thái sai.
- [ ] Retry lỗi mạng với backoff, không mua hộ từ WorkManager.
- [ ] WorkManager.Data không chứa purchaseToken/access token.

### Kiểm thử và UX

- [ ] Có unit test token owner A nhưng B active.
- [ ] Có test callback đến muộn sau account switch.
- [ ] Có test 20 duplicate Purchase events chỉ một grant.
- [ ] Có test backend commit rồi HTTP response lost.
- [ ] Có test Play success nhưng callback client bị mất.
- [ ] Có test query error và query OK rỗng khác nhau.
- [ ] Có test PENDING approved/declined bằng thẻ thử.
- [ ] Có test account Play bị đổi, không revoke A từ query rỗng.
- [ ] Có test process kill và cold-start reconcile.
- [ ] Có test ACK/consume/refund và subscription lifecycle.
- [ ] Có ma trận test API codes qua Play Billing Lab nonproduction.
- [ ] UI dùng “Kiểm tra lại giao dịch” khi outcome chưa rõ.
- [ ] UI B không đọc entitlement/cache của A.
- [ ] Note text, Room và offline sync vẫn hoạt động khi Billing tạm không dùng được.

**Kết luận:** kiểm thử Google Play Billing ở điều kiện xấu không chỉ kiểm tra một hộp thoại thanh toán thành công. Cần xác minh **tài khoản nào được quyền**, **purchaseToken đã có trạng thái gì**, **backend đã commit hay chưa**, và **callback/response nào có thể bị mất**. Cách tổ chức vững là **query/reconcile thay vì mua lại**, **verify qua Google Play Developer API**, **ledger token idempotent**, **account + session epoch fencing**, **ack/consume riêng**, và **backend RTDN** để phục hồi khi app offline hoặc bị đóng. Nhờ vậy Sổ tay không cấp quyền nhầm sang B, không cấp trùng cho A, và không làm mất quyền lợi đã mua chỉ vì một phản hồi mạng bị thất lạc.

---

## Tài liệu tham khảo chính thức

- [Android Developers — Integrate the Google Play Billing Library](https://developer.android.com/google/play/billing/integrate)
- [Android Developers — Google Play Billing Library release notes](https://developer.android.com/google/play/billing/release-notes)
- [Android Developers — Handle BillingResult response codes](https://developer.android.com/google/play/billing/errors)
- [Android Developers — Test Google Play Billing integration](https://developer.android.com/google/play/billing/test)
- [Android Developers — Set up your billing test environment](https://developer.android.com/google/play/billing/test/setup)
- [Android Developers — Test one-time products](https://developer.android.com/google/play/billing/test/one-time)
- [Android Developers — Test subscriptions](https://developer.android.com/google/play/billing/test/subscriptions)
- [Android Developers — Simulate BillingResult responses](https://developer.android.com/google/play/billing/test-response-codes)
- [Android Developers — Fight fraud and abuse](https://developer.android.com/google/play/billing/security)
- [Android Developers — Process one-time product purchases](https://developer.android.com/google/play/billing/one-time-products)
- [Android Developers — Subscription lifecycle](https://developer.android.com/google/play/billing/subscriptions)
- [Android Developers — Pending transactions](https://developer.android.com/google/play/billing/integrate#pending)
- [Android Developers — BillingClient reference](https://developer.android.com/reference/com/android/billingclient/api/BillingClient)
- [Android Developers — BillingFlowParams.Builder](https://developer.android.com/reference/com/android/billingclient/api/BillingFlowParams.Builder)
- [Android Developers — QueryPurchasesParams reference](https://developer.android.com/reference/com/android/billingclient/api/QueryPurchasesParams)
- [Google Play Developer API — Purchases.products](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.products)
- [Google Play Developer API — Purchases.subscriptionsv2](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.subscriptionsv2)
- [Google Play Developer API — Voided Purchases](https://developers.google.com/android-publisher/voided-purchases)
- [Android Developers — Real-time Developer Notifications](https://developer.android.com/google/play/billing/rtdn-reference)
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Offline-first apps](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel)
- [Android Developers — State in Compose](https://developer.android.com/develop/ui/compose/state)
- [Kotlin Coroutines — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html)
