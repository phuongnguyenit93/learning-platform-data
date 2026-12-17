# Xác minh giao dịch phía máy chủ trước khi cấp quyền lợi

Người dùng mua gói **Study Notes Pro** trong một ứng dụng Android. Google Play Billing Library báo một `Purchase` có trạng thái `PURCHASED` trên thiết bị. Nếu lập trình viên lập tức đặt `isPro = true` trong `DataStore` hoặc `ViewModel`, một ứng dụng đã bị chỉnh sửa, một callback bị lặp hoặc một `purchaseToken` lấy từ tài khoản khác có thể khiến quyền lợi được cấp sai. Ngay cả giao dịch hợp lệ cũng có thể đang **PENDING**, bị hoàn tiền, hết hạn thuê bao hoặc chưa được gắn với tài khoản đúng.

Giải pháp của bài: **gửi purchase token đến backend an toàn, backend gọi Google Play Developer API, kiểm trạng thái sản phẩm/tài khoản và tính duy nhất, ghi entitlement bền vững theo giao dịch rồi mới cấp quyền lợi**. Sau khi cấp entitlement hợp lệ, backend **acknowledge hoặc consume** theo loại sản phẩm; khách hàng nhìn thấy quyền lợi qua API/Flow của backend chứ không tin một Boolean tự đặt trong ứng dụng.

Bài thuộc chương **Giao dịch mở rộng**, mô-đun **ANDROID_APPLICATION_DEVELOPMENT**: phát triển Android bằng **Kotlin, Jetpack Compose**, màn hình dựa **ViewModel và luồng dữ liệu**, lưu trữ qua **Room**, hỗ trợ mất mạng và tác vụ nền bằng **WorkManager**, kiểm thử thiết bị, đo hiệu năng và phát hành qua **Google Play**. Trọng tâm không phải thiết kế màn thanh toán đẹp, mà là **ranh giới tin cậy sau giao dịch**: Google Play xác minh mua hàng, backend sở hữu entitlement, Android UI chỉ trình bày quyền đã được máy chủ xác nhận.

> **Bất biến quan trọng:** `onPurchasesUpdated()`, `purchase.purchaseState == PURCHASED` và `queryPurchasesAsync()` đều là **tín hiệu để backend xác minh**, không tự thân là quyết định cấp Pro. Đối với một lần mua mới, đợi backend xác nhận giao dịch thực, liên kết đúng tài khoản, ghi entitlement idempotent; **không cấp quyền lợi khi giao dịch còn PENDING**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `ProductDetails`, `Purchase`, `purchaseToken`, `orderId`, `productId`, `subscriptionState` và **entitlement** trong hệ thống mua hàng.
2. Giải thích vì sao kiểm `Purchase.PurchaseState.PURCHASED` **chỉ ở client** không đủ để chống replay/sửa app/sai chủ tài khoản.
3. Thiết kế luồng **Android BillingClient → backend đã đăng nhập → Google Play Developer API → entitlement ledger → UI**.
4. Sử dụng đúng API backend xác minh **one-time product** và **subscription** (ví dụ `purchases.productsv2.getproductpurchasev2` hoặc `purchases.products.get`; `purchases.subscriptionsv2.get`).
5. Kiểm tra package, product, trạng thái thanh toán, chủ tài khoản, tính duy nhất của token, quyền hiện có và kết quả chống gian lận **trước khi cấp quyền**.
6. Thực hiện **transaction/idempotency** để callback lặp, thiết bị gửi lại hoặc webhook đến nhiều lần không cấp gói Pro/đơn vị hàng hóa hai lần.
7. Phân biệt quyền lợi của **non-consumable**, **consumable** và **subscription**, cũng như thời điểm `acknowledge` hoặc `consume`.
8. Hiểu vì sao PENDING không được mở quyền; nhận biết thuê bao ACTIVE, CANCELED chưa hết hạn, GRACE PERIOD, ON_HOLD, EXPIRED, PAUSED và cách đọc `lineItems.expiryTime`.
9. Sử dụng **Real-time developer notifications (RTDN)** như tín hiệu cần truy vấn lại trạng thái, không là chứng cứ đủ để grant/revoke trực tiếp.
10. Thiết kế app offline-first với **Room/StateFlow/WorkManager** mà không nhầm entitlement cache với xác minh thanh toán mới.
11. Viết test cho replay token, race hai tài khoản, đứt mạng sau server commit, acknowledgement chưa hoàn tất, hoàn tiền, nâng cấp thuê bao và khôi phục mua hàng.
12. Hoàn thành bài thực hành có dữ kiện, timeline, kết quả đúng và các biến thể độc lập.

## 2. Tình huống xuyên suốt: Study Notes Pro

Dữ liệu giả lập của bài, **không phải purchase token thật**:

| Trường | Giá trị giả lập |
| --- | --- |
| Package Android | `com.example.studynotes` |
| Tài khoản đang đăng nhập | `scope-A`, backend user `user-A` |
| Product non-consumable | `notes_pro_lifetime` |
| Quyền lợi | `EXPORT_PRO`: xuất ghi chú với định dạng nâng cao |
| Giao dịch T1 | token ký hiệu `tok-P101` |
| Google Play xác minh T1 | `PURCHASED`, đúng package/product |
| Chủ đã xác minh của T1 | `user-A` |
| Backend trước T1 | `user-A` chưa có `EXPORT_PRO` |
| Backend sau T1 | Đã ghi entitlement có source token T1, chỉ **một** lần |
| Trạng thái acknowledge lúc xác minh | Chưa acknowledge |
| Tài khoản thứ hai | `scope-B` / `user-B`, không sở hữu T1 |
| Giao dịch T2 (ca đối chiếu) | token `tok-P102`, `PENDING` |
| Kết quả đúng của T2 | **Không cấp** `EXPORT_PRO` vì chưa hoàn tất thanh toán |

### Timeline chuẩn cho T1

~~~text
10:00  User A đã đăng nhập, bấm mua notes_pro_lifetime.
       Android launchBillingFlow cho sản phẩm được chọn.

10:01  Play Billing báo Purchase(T1):
       productId=notes_pro_lifetime,
       purchaseState=PURCHASED,
       purchaseToken=tok-P101.
       UI: "Đang xác minh" — CHƯA mở EXPORT_PRO.

10:02  App gửi tok-P101 đến backend bằng HTTPS
       trong session đã xác thực user-A.
       Backend ghi request và gọi Google Play Developer API.

10:03  Google Play trả bằng chứng T1 hợp lệ:
       đúng package/product, PURCHASED,
       account binding hợp lệ, token chưa gắn user khác.
       Backend transaction:
         upsert purchase(T1 → user-A),
         grant entitlement EXPORT_PRO cho user-A,
         lưu việc cần acknowledge.
       Commit thành công.

10:04  Backend acknowledge T1 với Google Play
       (hoặc lên lịch retry nếu lỗi tạm thời).
       UI tải lại entitlement từ backend → EXPORT_PRO = true.

10:05  Cùng token tok-P101 được gửi lại
       từ cùng thiết bị hoặc thiết bị khác.
       Backend trả kết quả đã xử lý, KHÔNG grant lần thứ hai.
~~~

**Ghi chú:** 10:00–10:05 là mốc giả định để hiểu thứ tự, không phải SLA của BillingClient, Google Play API hay mạng. Quyền Pro được xác định bởi **commit backend lúc 10:03**; acknowledge là bước Play biết đã giao quyền, không phải tín hiệu để bật Pro trên client.

### Mục tiêu nghiệp vụ và phi mục tiêu

Bài triển khai một gói **non-consumable mở vĩnh viễn theo điều kiện còn hợp lệ**. Từ “lifetime” không có nghĩa miễn khỏi **refund/revoke, fraud remediation hoặc chính sách tài khoản**; backend vẫn phải theo dõi voided purchases và xử lý thu hồi đúng hợp đồng.

Bài còn dùng **subscription** và **consumable** để đối chiếu nhưng không thay đổi loại T1 giữa chừng. Không tính thuế/giá khu vực hay tự viết checkout thay cho Google Play.

## 3. Nguồn sự thật và các ranh giới tin cậy

| Nguồn | Có thể tin để làm gì? | Không đủ cho việc gì? |
| --- | --- | --- |
| `BillingClient` trên thiết bị | Khởi chạy flow và nhận tín hiệu `Purchase` | Không là hệ thống sở hữu entitlement |
| `purchaseToken` từ client | Định danh để **backend truy vấn Google Play** | Không tự chứng minh token hợp lệ/chưa dùng |
| `orderId` | Tham chiếu giao dịch khi có | **Không** làm khóa duy nhất entitlement; một số giao dịch không có |
| **Google Play Developer API** | Kiểm tính hợp lệ, sản phẩm, thanh toán và lifecycle được Play ghi nhận | Không biết toàn bộ chính sách quyền app/user nội bộ |
| **Backend auth/session** | Xác định user đăng nhập đang gửi request | Không tự chứng minh họ đã mua sản phẩm |
| **Backend entitlement ledger** | Quyền lợi app nào thuộc user nào; ghi nhận grant/revoke | Phải được cập nhật từ kết quả Play API và business policy |
| **Room/StateFlow/Compose** | Hiển thị bản cache và trạng thái UI | Không tự grant quyền server-side mới |
| **RTDN Pub/Sub** | Báo cần kiểm lại trạng thái sau biến động | Không chứa đủ mọi thông tin để grant/revoke mà không query lại |
| **WorkManager** | Retry gửi token/đồng bộ dữ liệu app khi mất mạng | Không thay backend verification hoặc Play purchase acknowledgement |

**Hai việc độc lập:** Google Play chứng minh giao dịch thuộc package/product và có trạng thái nhất định. Backend của Study Notes **quyết định chủ quyền lợi**, ngăn replay và lưu entitlement. Phải có cả hai mới cho tài khoản sử dụng tính năng bảo vệ.

### Tại sao không dựa vào chữ ký/JSON gửi từ client?

Ngay cả khi client có các trường `purchaseState` và `products`, kẻ tấn công có thể gửi một HTTPS request giả đến backend với JSON đã sửa. Mã nằm trên thiết bị không phải vùng tin cậy hoàn toàn. Backend **không gán quyền dựa trên những giá trị client tự khai**, mà gọi Google Play Developer API bằng quyền máy chủ đã cấu hình.

Token là **bí mật bearer-like nhạy cảm**: ai có được token có thể thử gửi lại nó vào một hệ thống cấu hình sai. Vì vậy không log toàn token trong Logcat, crash reports, analytics, URL query của app, hoặc sao chép vào WorkManager Data không cần thiết.

## 4. Sơ đồ luồng từ mua đến quyền lợi

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Android BillingClient
    participant B as Backend Study Notes
    participant P as Google Play Developer API
    participant D as DB entitlement
    participant UI as Compose/Room Flow

    U->>A: Chọn notes_pro_lifetime
    A-->>UI: Purchase(T1, PURCHASED, token)
    UI->>UI: Đang xác minh; chưa mở Pro
    UI->>B: POST /billing/verify (JWT user-A, token)
    B->>P: productsv2.getproductpurchasev2(token)
    P-->>B: package/product/PURCHASED/ackState
    B->>B: Validate account mapping, token reuse, fraud policy
    B->>D: Transaction: bind token + entitlement + ack outbox
    D-->>B: COMMIT thành công
    B->>P: Acknowledge non-consumable T1
    P-->>B: Acknowledge thành công hoặc lỗi tạm
    B-->>UI: Entitlement EXPORT_PRO đã xác nhận
    UI-->>U: Mở tính năng xuất nâng cao
~~~

**Hai bất biến:**

- **Trước khi Play xác minh và backend commit entitlement:** không trả `GRANTED` cho tính năng chỉ Pro.
- **Nếu backend commit rồi mạng hỏng trước khi client nhận response:** backend **không cấp hai lần** khi token được gửi lại; trả trạng thái entitlement đã tồn tại.

### Truy cập tính năng ở nhiều điểm

Giao diện có thể ẩn/hiện nút “Xuất nâng cao” dựa vào entitlement server. Nhưng **backend xuất file/sync Pro cũng phải kiểm entitlement mỗi khi thực thi chức năng bảo vệ**. Nếu chỉ ẩn nút trong Compose, một client đã bị sửa vẫn có thể gọi API Pro trực tiếp.

## 5. Phân biệt loại sản phẩm và cách cấp quyền

| Loại | Ví dụ | Quyền lợi | Sau verified PURCHASED |
| --- | --- | --- | --- |
| **Non-consumable one-time** | `notes_pro_lifetime` | Bật `EXPORT_PRO` cho user đã xác minh | Grant idempotent, **acknowledge** |
| **Consumable one-time** | `export_credit_10` | Cộng 10 lượt xuất theo số lượng được mua và policy | Cộng credit **một lần có ledger**, rồi **consume** |
| **Auto-renewing subscription** | `notes_pro_monthly` | Pro khi vòng đời/expiry cho phép | Cập nhật entitlement theo SubscriptionPurchaseV2; **acknowledge token mới** |
| **Prepaid subscription** | `notes_pro_prepaid` | Pro trong thời hạn đã thanh toán | Xử lý PENDING/top-up và expiry; acknowledge đúng token mới |

**Consumable không giống non-consumable:** một token đã được consume để cho người dùng mua thêm. Vì vậy **không thể chỉ lưu Boolean `hasPurchased`**. Sổ cái credit phải có `grant_transaction_id/token`, số lượng đơn vị và balance/adjustment để tránh cộng hai lần. Với multi-quantity purchase, xử lý `quantity` đúng API và chính sách, không cố định mỗi token là một đơn vị.

**Subscription không giống lifetime:** phải kiểm trạng thái hiện tại, `lineItems` và thời gian hết hạn; `CANCELED` *có thể vẫn được dùng đến cuối kỳ đã trả*, `IN_GRACE_PERIOD` thường vẫn được cấp quyền, `ON_HOLD`/`EXPIRED` không. Không chỉ đọc `expiryTime` mà bỏ trạng thái.

**Giao dịch PENDING không cấp bất kỳ quyền lợi nào của lần mua đó.** Một subscription upgrade/top-up PENDING **không xóa quyền từ subscription cũ** khi quyền cũ còn hợp lệ; chờ new purchase được hoàn tất, sau đó đối chiếu `linkedPurchaseToken`.

## 6. Android BillingClient chỉ chuyển tín hiệu, không tự cấp Pro

`BillingClient` chịu trách nhiệm kết nối Google Play, hiển thị flow thanh toán, truy vấn những purchase liên quan và nhận callback. App phải có đường xử lý:

- `PurchasesUpdatedListener.onPurchasesUpdated` sau `launchBillingFlow` hoặc sự kiện khi Play Billing kết nối.
- `queryPurchasesAsync` khi kết nối lại/`onResume` hoặc tại điểm lifecycle phù hợp, vì callback **có thể bị bỏ lỡ khi app không chạy**, người dùng hoàn tất pending ngoài app hoặc đổi thiết bị.
- **RTDN backend** cho thay đổi ngoài ứng dụng, không phụ thuộc việc người dùng đang mở màn thanh toán.
- Một bước `POST /billing/verify` bằng session ứng dụng **đang được xác thực**, truyền purchase token đúng product type.

Ví dụ cốt lõi ở client, không chứa bước tạo toàn bộ checkout UI:

~~~kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.BillingResult
import com.android.billingclient.api.Purchase
import com.android.billingclient.api.PurchasesUpdatedListener

interface BillingPurchaseSubmitter {
    fun enqueueVerification(
        purchaseToken: String,
        productIdsHint: List<String>,
        productType: String
    )
}

class StudyNotesPurchaseListener(
    private val submitter: BillingPurchaseSubmitter,
    private val requestedType: String
) : PurchasesUpdatedListener {

    override fun onPurchasesUpdated(
        billingResult: BillingResult,
        purchases: MutableList<Purchase>?
    ) {
        if (
            billingResult.responseCode !=
            BillingClient.BillingResponseCode.OK
        ) {
            // Chuyển trạng thái lỗi checkout cho UI.
            // Không tự grant quyền chỉ vì đã mở billing flow.
            return
        }

        purchases.orEmpty().forEach { purchase ->
            when (purchase.purchaseState) {
                Purchase.PurchaseState.PURCHASED -> {
                    // Đây là sự kiện cần server verification,
                    // KHÔNG là lệnh bật isPro = true.
                    submitter.enqueueVerification(
                        purchaseToken = purchase.purchaseToken,
                        productIdsHint = purchase.products,
                        productType = requestedType
                    )
                }

                Purchase.PurchaseState.PENDING -> {
                    // Chỉ hiển thị Đang chờ thanh toán.
                    // KHÔNG grant hoặc acknowledge.
                }

                else -> {
                    // Trạng thái không hoàn tất; không grant.
                }
            }
        }
    }
}
~~~

**Giới hạn ví dụ:** `requestedType` chỉ là thông tin ngữ cảnh cho một BillingClient/wrapper demo; production không được cố đoán loại sản phẩm từ “nút vừa bấm” khi nhận purchase ngoài app hoặc khi nhiều product types cùng tồn tại. Gọi `queryPurchasesAsync` cho `ProductType.INAPP` và `ProductType.SUBS` theo API phiên bản đang dùng, rồi dispatch từng purchase cùng loại thực. Callback không bảo đảm app đang mở hoặc người dùng còn ở tài khoản lúc mua. `productIdsHint` là **gợi ý client không tin cậy**, backend phải đối chiếu product thực Google Play trả về.

**Khi mất mạng:** app có thể giữ trạng thái `AwaitingVerification` và gửi lại token bằng một hàng đợi bảo vệ phù hợp. Không lưu token nguyên văn vào log, `WorkManager.Data`, saved state hoặc các sự kiện analytics. Tốt hơn để backend nhận token sớm và tiếp quản verification/ack; nếu offline hoàn toàn, lưu token ở một kênh app-private có chính sách bảo mật và retry khi session cùng user còn hiệu lực.

### Obfuscated Account ID: thêm bằng chứng liên kết, không chứa email

Khi mở Billing flow, app có thể đặt một **ID đã làm mờ** đại diện cho backend user:

~~~kotlin
import com.android.billingclient.api.BillingFlowParams

fun billingFlowForAccount(
    productParams: List<BillingFlowParams.ProductDetailsParams>,
    opaqueAccountId: String
): BillingFlowParams =
    BillingFlowParams.newBuilder()
        .setProductDetailsParamsList(productParams)
        .setObfuscatedAccountId(opaqueAccountId)
        .build()
~~~

`opaqueAccountId` phải do hệ thống xác định ổn định/không chứa PII trực tiếp (ví dụ giá trị server tạo, hash/HMAC phù hợp), **không phải email, username hoặc access token**. Google Play có thể trả lại thông tin obfuscated trong phản hồi để backend đối chiếu, nhưng không phải mọi hình thức mua ngoài app đều có đủ metadata này. Khi thiếu, dùng quy trình khôi phục/liên kết có kiểm soát, **không mặc định ai đang giữ token đều là chủ hợp lệ**.

## 7. Giao thức HTTPS từ Android tới backend

Để dễ kiểm thử, định nghĩa một endpoint **đã xác thực**, không dựa vào user ID do app tự gửi.

~~~http
POST /api/v1/billing/verify
Authorization: Bearer <app-session-token>
Content-Type: application/json

{
  "store": "GOOGLE_PLAY",
  "purchaseToken": "tok-P101",
  "productTypeHint": "INAPP",
  "productIdsHint": ["notes_pro_lifetime"]
}
~~~

Các chuỗi ở đây là **fixture**, không phải thông tin mua thật. Backend lấy `user-A` từ **session được xác thực**, không từ một trường `userId` do client cung cấp. Kiểm kích thước request, xác thực `store`/product type trong allowlist, rate limiting và chống abuse để tránh token oracle.

Phản hồi gợi ý:

~~~json
{
  "verification": "VERIFIED",
  "entitlements": [
    {
      "feature": "EXPORT_PRO",
      "active": true,
      "source": "GOOGLE_PLAY"
    }
  ],
  "acknowledgement": "QUEUED"
}
~~~

Trạng thái trên là **schema ứng dụng tự thiết kế**, không phải JSON trực tiếp từ Play Developer API. Ý nghĩa `VERIFIED` chỉ được dùng **sau khi Google Play xác nhận hợp lệ và backend transaction entitlement commit**. `acknowledgement = QUEUED` cho biết backend vẫn có việc cần làm với Google Play; entitlement đã cấp không bị client tự tính bằng cách cộng tokens.

Các kết quả khác:

| Mã domain từ backend | Điều kiện | UI |
| --- | --- | --- |
| `PENDING_PAYMENT` | Google Play còn PENDING | “Đang chờ thanh toán”, không mở Pro |
| `VERIFYING` | Google API tạm thời không truy cập được | Chờ/retry, không suy thành mua thất bại |
| `VERIFIED` | Google hợp lệ + backend commit entitlement | Hiện quyền từ server |
| `ALREADY_PROCESSED` | Cùng token gắn đúng user đã được xử lý | Đọc quyền hiện có; không cấp trùng |
| `TOKEN_BOUND_TO_OTHER_USER` | Token đã được liên kết với tài khoản khác | Chặn giao quyền, hỗ trợ account recovery |
| `INVALID_PURCHASE` | Google xác minh sai/đã hủy/từ chối theo contract | Không cấp |
| `ACCOUNT_REVIEW_REQUIRED` | Mapping/eligibility cần xác minh bổ sung | Không tự gán token/entitlement |
| `SERVER_ERROR_RETRYABLE` | Google API/DB tạm lỗi | Retry có backoff, không tự grant |

**Tránh trả raw purchase token** trong response, URL redirect, error text, màn Compose, clipboard hoặc structured logs. Với support cần tham chiếu, dùng `purchaseRecordId` nội bộ hoặc token fingerprint HMAC đã rút gọn, không chia sẻ bí mật đầy đủ.

### Vì sao không gộp ngay “Play đã trả PURCHASED” với “entitlement đã có”?

Bởi có các khoảng thời gian mà:

- Server đang gọi Google API, chưa biết có hợp lệ không.
- Play xác nhận nhưng **DB commit entitlement thất bại**; không thể trả `VERIFIED`.
- DB đã commit nhưng response đến client bị mất; client gửi lại token và nhận `ALREADY_PROCESSED`.
- Play đã refund/void một giao dịch cũ; entitlement cần được thu hồi theo chính sách và bằng chứng mới.
- Subscription còn hiệu lực sau khi user bấm cancel; không nên xóa quyền trước `expiryTime` nếu state còn cho phép.

## 8. Server gọi Google Play Developer API để xác minh

Cần cấu hình Google Play Developer API **trên backend**, với service account/quyền Play Console phù hợp và scope OAuth `https://www.googleapis.com/auth/androidpublisher`. Không đóng gói service-account JSON, khóa private hay OAuth credential máy chủ vào APK/Flutter asset/Gradle BuildConfig.

### Endpoint xác minh thực tế

| Product type | API backend dùng để kiểm | Thông tin cần đối chiếu |
| --- | --- | --- |
| **One-time product v2** | `purchases.productsv2.getproductpurchasev2(packageName, token)` | `purchaseStateContext.purchaseState`, `productLineItem[].productId`, acknowledgement, account metadata |
| **One-time product (endpoint phổ biến khác)** | `purchases.products.get(packageName, productId, token)` | `purchaseState`, `productId`, `acknowledgementState`, `consumptionState`, quantity |
| **Subscription** | `purchases.subscriptionsv2.get(packageName, token)` | `subscriptionState`, `lineItems[].productId`/`expiryTime`, linked token, acknowledgement, account metadata |

Backend phải dùng **packageName lấy từ cấu hình server**, không copy vô điều kiện giá trị client gửi. Với one-time v2, `purchaseStateContext.purchaseState == PURCHASED`; với API products v1, `purchaseState == 0` có nghĩa đã mua. **Không lấy số 0 của API v1 so thẳng với enum string của v2.** Với subscription v2, không có Boolean chung “PURCHASED”; backend đánh giá state và từng line item/expiry như một lifecycle subscription.

Ví dụ URL là **hình thức minh họa**, không gọi từ thiết bị Android:

~~~text
GET https://androidpublisher.googleapis.com/androidpublisher/v3/
    applications/com.example.studynotes/
    purchases/productsv2/tokens/{purchaseToken}

GET https://androidpublisher.googleapis.com/androidpublisher/v3/
    applications/com.example.studynotes/
    purchases/subscriptionsv2/tokens/{purchaseToken}
~~~

Đường dẫn thực là **một URL liên tục**; dấu xuống dòng ở đây để người học nhìn rõ. Service-to-service Google API dùng access token OAuth của backend trong `Authorization`, hoàn toàn **khác** token thanh toán từ Android được đưa ở path parameter. Phải redaction cả hai token trong access logs/gateway/trace. Sử dụng SDK/HTTP client quản lý encoding và retry; không tự đưa URL chứa token vào crash message.

### Kiểm những gì trước khi grant?

Một tập điều kiện tối thiểu cho `notes_pro_lifetime`:

1. Backend đã xác thực request là **user-A**.
2. Token không rỗng, có định dạng/độ dài hợp lý và không bị rate-limited.
3. Backend gọi Google API **trên package `com.example.studynotes` được cấu hình**.
4. Play trả dữ liệu hợp lệ, `purchaseState == PURCHASED` theo đúng API phiên bản.
5. Product line item là `notes_pro_lifetime` (hoặc nằm trong allowlist có mapping thật); không lấy `productIdsHint` từ client làm căn cứ.
6. Dữ liệu account/obfuscated ID có thể xác minh khớp với user-A; trường hợp thiếu/mâu thuẫn dùng quy trình binding/recovery rõ ràng.
7. `purchaseToken` chưa từng cấp entitlement cho **user khác**; token này có một record duy nhất trong hệ thống.
8. Không có dấu hiệu revoked/voided/refund/consumed sai loại, tùy loại sản phẩm và kết quả API, trạng thái được kiểm/reconcile.
9. Business eligibility/fraud policy cho phép giao sản phẩm theo điều khoản của ứng dụng.
10. Backend ghi **purchase record + entitlement** bền vững trong transaction idempotent.
11. **Sau khi grant**, đưa nhiệm vụ acknowledge/consume vào queue và xử lý nhanh, có retry.
12. API trả quyền đã được commit; client không tự bật entitlement trước phản hồi này.

**Không dùng `orderId` làm primary key chống phát lại**: một số giao dịch không có orderId; subscription renewal còn có các order IDs theo kỳ, token mới có ý nghĩa riêng. Token là định danh giao dịch cần quản lý duy nhất; backend có thể lưu **HMAC/token hash để đánh unique** và bản mã hóa token để gọi lại Play API khi cần.

### Lỗi Google API phải được phân loại

- HTTP 401/403 **của Google Developer API** có thể là lỗi OAuth/service-account permission/quyền Play Console, **không** chứng minh người dùng gian lận.
- 429/5xx/timeout có thể là lỗi tạm, cần backoff và retry.
- 404/invalid token có thể nghĩa token không thuộc package hoặc không hợp lệ, nhưng phải theo hợp đồng API và có chính sách xử lý trong lúc Play propagation delay; không suy mọi lỗi mạng là invalid.
- Google API trả `PENDING` là **trạng thái thanh toán**, không phải backend outage.
- Một API trả `CANCELLED`/revoked không được grant; review quyền đã cấp trước đây để thu hồi/điều chỉnh theo business policy.

## 9. State machine từ purchase event đến entitlement

~~~mermaid
stateDiagram-v2
    [*] --> OBSERVED: Client thấy token
    OBSERVED --> WAITING_PAYMENT: Play còn PENDING
    OBSERVED --> VERIFYING: Play báo PURCHASED / cần kiểm
    WAITING_PAYMENT --> VERIFYING: Play chuyển PURCHASED
    WAITING_PAYMENT --> REJECTED: Pending bị hủy
    VERIFYING --> RETRY_VERIFICATION: Google API tạm lỗi
    RETRY_VERIFICATION --> VERIFYING: Retry backoff
    VERIFYING --> REJECTED: Sai package/product/token/account
    VERIFYING --> GRANTED: Play valid + DB commit
    GRANTED --> ACK_PENDING: Chưa acknowledge/consume
    ACK_PENDING --> ACK_DONE: Play API thành công
    ACK_PENDING --> ACK_PENDING: Retry idempotent
    GRANTED --> REVOKED: Refund/void/expiry theo xác minh
    ACK_DONE --> REVOKED: Refund/void/expiry theo xác minh
~~~

**State machine trên phân tách việc xác minh, entitlement và acknowledgement:** trong database thật nên là các trường/state riêng, tránh hiểu rằng entitlement tạm mất khi chuyển từ `GRANTED` sang `ACK_PENDING`. `ACK_DONE` không làm sống lại một purchase đã bị revoked.

| Giai đoạn | Đã có bằng chứng từ Play? | Entitlement mới? | Đã thông báo Play? |
| --- | --- | --- | --- |
| `OBSERVED` | Chỉ có token client | Chưa | Chưa |
| `WAITING_PAYMENT` | Play xác nhận pending | **Chưa** | Không acknowledge |
| `VERIFYING` | Đang gọi/đánh giá Play | Chưa | Chưa |
| `RETRY_VERIFICATION` | Chưa chắc chắn | Chưa | Chưa |
| `GRANTED` | Play valid và DB commit | **Có** | Có thể chưa |
| `ACK_PENDING` | Grant đã bền vững | **Có** | Đang retry |
| `ACK_DONE` | Grant đã bền vững | **Có** | Có |
| `REJECTED` | Xác minh sai/không hợp lệ | Không | Không acknowledge/consume |
| `REVOKED` | Đã xác minh thu hồi/hết hạn | Quyền bị điều chỉnh | Tùy giao dịch/lifecycle |

**Đừng hiểu thanh toán PENDING là “mua xong nhưng chưa trả tiền thì vẫn cho dùng thử Pro”**: nếu muốn trial miễn phí, sản phẩm cần một quyền trial **riêng do backend quyết định** theo điều kiện, không mượn pending purchase để giả làm quyền đã mua.

## 10. Liên kết token với tài khoản và ngăn replay

Trong app có nhiều tài khoản, người dùng có thể đang ở `scope-A` khi mở Google Play checkout, rồi đổi sang `scope-B` trước lúc callback hoặc một webhook đến. **Chủ của purchase không phải “người đang được chọn trên UI vào thời điểm callback”.**

Một bảng token ownership minh họa:

| Token | Package/product đã xác minh | Owner backend | Kết quả |
| --- | --- | --- | --- |
| `tok-P101` | `com.example.studynotes/notes_pro_lifetime`, PURCHASED | `user-A` | Grant `EXPORT_PRO` cho A một lần |
| `tok-P101` gửi lần 2 từ A | Cùng purchase | `user-A` | Trả quyền đã có, không grant mới |
| `tok-P101` gửi từ B | Cùng purchase | `user-A` | **Từ chối bind sang B**; không tự copy quyền |
| `tok-P102` | notes_pro_lifetime, PENDING | `user-A` (nếu mapping hợp lệ) | Không cấp quyền cho purchase pending |
| `tok-P103` | Sai product/package | Không có | Từ chối, không cấp |

**Không suy account owner chỉ từ purchaseToken client gửi.** Token uniqueness là rào chống duplicate; việc mapping user còn cần session, dữ liệu obfuscated từ Play (nếu có), lịch sử account/subscription và chính sách khôi phục giao dịch. Với out-of-app purchase không có binding rõ, có thể cần người dùng xác nhận/đăng nhập đúng profile trước khi grant.

### Đừng giao quyền nếu token mới liên kết thuê bao cũ thuộc B

`SubscriptionPurchaseV2.linkedPurchaseToken` có thể chỉ tới token cũ khi upgrade/downgrade/resubscribe/top-up. Khi xuất hiện, backend phải **đối chiếu owner của linked token**, cập nhật chuỗi token và entitlement để không giữ đồng thời hai tài khoản được Pro từ cùng một chuỗi subscription. Nếu linked token thuộc B trong khi request đến từ A, không tự chuyển B→A chỉ vì A đang đăng nhập.

### Bảo vệ token và purchase ledger

- Không hiển thị token nguyên văn trong error banner, Compose state, email support hay Logs.
- Lưu token đủ để re-query Play; có thể mã hóa ở DB và dùng `HMAC(token)` làm khóa tra cứu có unique index. Không dùng hash không có khóa rồi khẳng định nó bảo vệ hoàn toàn trước rò dữ liệu.
- Không lưu service-account key trong APK, `BuildConfig`, Room client hay `res/raw`.
- Tất cả giao dịch backend đến Google dùng IAM/Play Console permissions tối thiểu phù hợp, audit và secret rotation.
- Không lưu `obfuscatedAccountId` là email dạng cleartext; Google yêu cầu giá trị đã làm mờ.
- Với thông tin người dùng trong DB, tổ chức retention/xóa dữ liệu theo pháp lý và nghiệp vụ; vẫn cần giữ bằng chứng chống replay và refund trong phạm vi hợp lệ.

## 11. Thiết kế ledger: purchase, entitlement và acknowledge outbox

Một field `isPro = true` không cho biết quyền được cấp từ purchase nào, đã xác minh khi nào, có bị hoàn tiền không và có gán sang tài khoản khác không. Backend cần một sổ cái tối thiểu.

~~~text
backend_purchase:
  token_hash (UNIQUE)
  token_ciphertext (để truy vấn Play lần nữa khi cần)
  store, package_name, product_type, product_id
  owner_user_id
  payment_state
  verified_at
  last_play_observation
  entitlement_effect_applied (boolean/domain version)
  acknowledged_at? / consumed_at?
  linked_previous_token_hash?
  refund_or_revoked_at?

backend_entitlement:
  owner_user_id
  feature_key
  source_purchase_token_hash
  access_state
  valid_until? (subscription)
  updated_at
  UNIQUE theo nghiệp vụ (owner, feature, source)

acknowledge_job:
  token_hash (UNIQUE)
  operation = ACK_NON_CONSUMABLE | ACK_SUBSCRIPTION | CONSUME
  attempts, next_retry_at, last_error_category
  status = PENDING | COMPLETE
~~~

**Đây là sơ đồ logic, không phải SQL migration hoàn chỉnh.** Với consumable, thêm **credit_ledger** và xử lý quantity/partial refunds, không tái sử dụng Boolean entitlement lifetime:

~~~text
credit_ledger:
  event_id (UNIQUE, ví dụ tokenHash + lineItemId)
  owner_user_id
  product_id
  units_delta (+10 khi verified, -N nếu chargeback policy)
  source_token_hash
  created_at

credit_balance:
  owner_user_id
  units
  updated_at
~~~

**Tại sao ledger cần nằm ở backend?**

- Hai thiết bị có thể gửi cùng token đồng thời.
- Client có thể bị chỉnh sửa hoặc khôi phục state cũ.
- RTDN có thể đến muộn hoặc lặp.
- Lỗi mạng có thể khiến Android không biết server đã commit hay chưa.
- Refund/revoke có thể xảy ra khi app không mở.
- A/B có thể dùng cùng Google Play account trên thiết bị nhưng khác user account nội bộ.
- Acknowledge có thể lỗi sau khi backend đã cấp entitlement; cần retry mà không grant lại.

### Atomicity: purchase + quyền + nhiệm vụ acknowledge cùng transaction

Với non-consumable `notes_pro_lifetime`, sau khi Play xác nhận hợp lệ và mapping A thành công:

~~~sql
-- PSEUDOCODE SQL, cần điều chỉnh theo DB backend.
BEGIN;

-- Chèn token với UNIQUE(token_hash), hoặc lock record
-- cũ (SELECT ... FOR UPDATE) trong transaction.
INSERT INTO backend_purchase (...)
VALUES (...);

-- Upsert một quyền theo owner + feature + source.
INSERT INTO backend_entitlement (...)
VALUES (...)
ON CONFLICT (...) DO UPDATE ...;

-- Ghi nhiệm vụ ACK ra outbox bền vững.
INSERT INTO acknowledge_job (...)
VALUES (...)
ON CONFLICT (token_hash) DO NOTHING;

COMMIT;
~~~

**Trong production**, phần `ON CONFLICT DO UPDATE` phải tuân theo chính sách: không được làm sống lại một entitlement đã bị revoked, không đổi `owner_user_id` của token đã ràng buộc, không vô tình gia hạn thuê bao bằng snapshot cũ. Việc check token đã tồn tại cần nằm **bên trong transaction cùng unique constraint**, không chỉ `SELECT` trước rồi `INSERT` ở bước sau.

### Failure matrix

| Lỗi xảy ra ở đâu? | Trạng thái cần còn trong DB | Hành động kế tiếp |
| --- | --- | --- |
| Google API timeout trước verification | Chưa có grant mới | Retry verify, không ack |
| Play trả PENDING | Chưa có grant mới | Chờ Play đổi trạng thái/RTDN |
| Play xác nhận hợp lệ, DB transaction rollback | Chưa có grant mới | Retry verify/grant cùng token |
| DB commit grant xong, HTTP response về app bị mất | Entitlement có, ACK job có | Client gửi lại token; backend trả cùng entitlement |
| DB commit xong, Google ack timeout | Entitlement có, ACK job pending | Retry Play acknowledge sau khi kiểm state |
| Google ack thành công, backend ghi COMPLETE thất bại | Entitlement có, ACK job pending | Đọc acknowledgementState, chấp nhận đã ACK rồi đánh dấu COMPLETE |
| RTDN refund đến sau khi đã grant | Purchase có, entitlement cần reconcile | Query Play/voided, thu hồi/điều chỉnh quyền |
| Hai request A+B cùng token | UNIQUE/lock ngăn cấp hai chủ | A thắng hợp lệ, B bị từ chối/chờ review |

**Không để một lỗi acknowledge khiến server quyết định “chưa từng xác minh” và grant lại lần nữa.** Entitlement commit và trạng thái ack là hai phép đo khác nhau.

## 12. Backend verification bằng Kotlin: policy trước, DB transaction sau

Đoạn sau là **mã khung Kotlin phía máy chủ** (không phải Android source) tập trung vào thứ tự bảo mật; adapter Google API/SQL và cấu hình OAuth **chưa triển khai**. Backend có thể chạy Ktor, Spring hay nền tảng khác; cùng nguyên tắc.

### Các kiểu domain không tiết lộ token khi log

~~~kotlin
data class VerifyRequest(
    val purchaseToken: String,
    val productTypeHint: String
)

data class AuthenticatedUser(
    val userId: String
)

enum class OneTimePaymentState {
    PURCHASED, PENDING, CANCELLED, UNKNOWN
}

data class VerifiedOneTimePurchase(
    val packageName: String,
    val productIds: Set<String>,
    val state: OneTimePaymentState,
    val obfuscatedAccountId: String?,
    val acknowledgementPending: Boolean
)

interface PlayPurchaseVerifier {
    // Bên trong gọi purchases.productsv2.getproductpurchasev2
    // hoặc purchases.products.get đúng phiên bản.
    suspend fun verifyOneTime(
        packageName: String,
        purchaseToken: String
    ): VerifiedOneTimePurchase
}

interface PurchaseOwnershipPolicy {
    suspend fun checkBinding(
        userId: String,
        playObfuscatedId: String?
    ): Boolean
}

// Chỉ trả nhóm kết quả nghiệp vụ, không echo token.
sealed interface GrantDecision {
    data object Granted : GrantDecision
    data object AlreadyGranted : GrantDecision
    data object PendingPayment : GrantDecision
    data object Rejected : GrantDecision
}
~~~

`VerifiedOneTimePurchase` là **domain object do adapter đáng tin của backend xây dựng từ Google API**, không phải JSON client đưa vào. Trường `packageName` cần phản ánh package được gọi/xác minh theo server configuration; trong Play products v2 response có thể không có `packageName` độc lập, vì package nằm trong **request path**. Không giả định field này được Play trả trực tiếp rồi trust nó.

### Hợp đồng transaction

~~~kotlin
interface EntitlementLedger {

    // Hợp đồng: transaction có UNIQUE token, account binding,
    // quyền lợi và ack-job commit nguyên tử.
    // Khi cùng token đến từ B sau A, phải REJECT.
    suspend fun grantLifetimeOnce(
        tokenHash: String,
        encryptedToken: ByteArray,
        expectedPackage: String,
        expectedProduct: String,
        ownerUserId: String,
        feature: String
    ): GrantDecision
}

interface ServerTokenProtector {
    fun hmacToken(token: String): String
    fun encryptForStorage(token: String): ByteArray
}
~~~

`grantLifetimeOnce` **không được** chỉ thêm entitlement dựa vào `tokenHash` mà bỏ kiểm owner. Hợp đồng bắt buộc: cùng token đã gắn A → A gọi lại idempotent, B gọi → rejected. Với hai request chạy song song, unique constraint và transaction isolation/locking trên backend phải loại được race.

### Orchestrator: grant đúng sau khi Google xác minh

~~~kotlin
class BillingVerificationService(
    private val play: PlayPurchaseVerifier,
    private val owners: PurchaseOwnershipPolicy,
    private val tokens: ServerTokenProtector,
    private val ledger: EntitlementLedger
) {
    private val appPackage = "com.example.studynotes"
    private val lifetimeProduct = "notes_pro_lifetime"

    suspend fun verifyLifetime(
        request: VerifyRequest,
        user: AuthenticatedUser
    ): GrantDecision {
        require(request.purchaseToken.isNotBlank())
        if (request.productTypeHint != "INAPP") {
            return GrantDecision.Rejected
        }

        // Mọi call Play Developer API dùng package
        // cứng từ backend, KHÔNG tin package client.
        val verified = play.verifyOneTime(
            appPackage,
            request.purchaseToken
        )

        if (
            verified.packageName != appPackage ||
            lifetimeProduct !in verified.productIds
        ) {
            return GrantDecision.Rejected
        }

        when (verified.state) {
            OneTimePaymentState.PENDING ->
                return GrantDecision.PendingPayment

            OneTimePaymentState.CANCELLED,
            OneTimePaymentState.UNKNOWN ->
                return GrantDecision.Rejected

            OneTimePaymentState.PURCHASED -> Unit
        }

        // Đối chiếu user với metadata account đã được
        // Google Play xác thực và recovery policy nội bộ.
        if (
            !owners.checkBinding(
                user.userId,
                verified.obfuscatedAccountId
            )
        ) {
            return GrantDecision.Rejected
        }

        // Đã xác minh purchase, sau đó DB transaction
        // claim token + grant + ack job atomically.
        return ledger.grantLifetimeOnce(
            tokenHash = tokens.hmacToken(request.purchaseToken),
            encryptedToken = tokens.encryptForStorage(
                request.purchaseToken
            ),
            expectedPackage = appPackage,
            expectedProduct = lifetimeProduct,
            ownerUserId = user.userId,
            feature = "EXPORT_PRO"
        )
    }
}
~~~

**Giới hạn quan trọng của ví dụ:**

- Chưa chứa **Google API OAuth adapter**, DB migrations, unique transaction implementation hay endpoint HTTP auth. Đây là hợp đồng điều phối, **không được copy như full server chạy production**.
- `checkBinding` phải định nghĩa rõ chính sách khi `obfuscatedAccountId` không có, khi mua ngoài app, khi account linking xảy ra và khi user đã được cấp quyền từ trước. **Không chấp nhận null là hợp lệ cho mọi user** chỉ để tránh làm phiền.
- `hmacToken` phải sử dụng secret server-side an toàn; `encryptForStorage` dùng kho khóa/backend crypto phù hợp. Không tự viết “mã hóa” bằng Base64.
- Trong backend, mọi nhánh trả lỗi không nên phản hồi token hoặc Google raw API error. Phân loại lỗi mạng/Google API riêng thành **Retryable**, thay vì bắt mọi exception rồi trả `Rejected`.
- State `PENDING` trên Google Play luôn **không grant**. `PURCHASED` chỉ được grant nếu mọi điều kiện account/product/uniqueness/eligibility/anti-fraud đã qua.
- Nếu cùng token đã bị revoke, lần gọi lại không thể chỉ thấy `AlreadyGranted` rồi bật Pro. Entitlement hiện tại phải được đọc từ ledger sau reconciliation mới nhất; trạng thái revoked không được upsert lại từ snapshot cũ.
- `request.productTypeHint` chỉ hỗ trợ routing; backend nên quyết định loại thực từ metadata Play và allowlist, tránh để client ép nhánh verifier yếu hơn.
- Thời điểm Play verification và DB grant có thể bị refund ngay sau đó. RTDN/Voided Purchases API/reconciliation cần có cơ chế thu hồi entitlement; không hứa trạng thái grant tồn tại vĩnh viễn vì đã verify một lần.

### Test cho hàm pure policy

Với phần domain, nên tách các quy tắc “được phép grant không?” thành hàm thuần Kotlin để test dễ hơn. Ví dụ:

~~~kotlin
fun eligibleForLifetimeGrant(
    state: OneTimePaymentState,
    verifiedPackage: String,
    verifiedProductIds: Set<String>,
    expectedPackage: String,
    expectedProduct: String,
    accountBindingValid: Boolean
): Boolean =
    state == OneTimePaymentState.PURCHASED &&
        verifiedPackage == expectedPackage &&
        expectedProduct in verifiedProductIds &&
        accountBindingValid
~~~

Dù hàm trả true, **chưa thể coi đã grant** cho tới khi ledger transaction commit và token uniqueness được kiểm trong DB.

## 13. Acknowledge và consume: gọi đúng lúc, đúng loại

Google Play yêu cầu thông báo rằng **giao dịch đã được xử lý và quyền lợi được giao**. Acknowledge không được dùng để thay thế việc xác minh thanh toán.

| Loại | Sau khi backend đã grant | Cách xử lý |
| --- | --- | --- |
| Non-consumable | Quyền lifetime đã commit | `purchases.products.acknowledge` trên backend (nếu chưa ACK) |
| Consumable | Credit/đơn vị đã được ghi ledger | `purchases.products.consume` để cho phép mua tiếp |
| Subscription mới | Subscription entitlements đã được ghi đúng state/line item | `purchases.subscriptions.acknowledge` cho token mới nếu chưa ACK |
| Subscription renewal | Reconcile trạng thái/expiry và entitlement | **Không cần acknowledge lại** kỳ renewal theo token cũ |
| Purchase PENDING | Chưa grant quyền | **Không acknowledge, không consume** |
| Purchase rejected/invalid | Không grant | Không acknowledge/consume; xử lý invalid/refund/revoke theo policy |

**Thứ tự bắt buộc trong mô hình backend của bài:**

~~~text
1. Play Developer API verify PURCHASED & identity/product.
2. Backend transaction grant entitlement + ack-job → COMMIT.
3. Ack-worker đọc ack-job và gọi Google Play API.
4. Nếu Google thành công hoặc đã ACK, mark ack-job COMPLETE.
5. Nếu timeout/5xx, retry với backoff; KHÔNG grant lại.
~~~

Acknowledge **trước khi** entitlement thực sự được commit có thể dẫn đến trạng thái Play nghĩ user đã nhận hàng, nhưng backend không có quyền. Ngược lại, cấp quyền mà quên acknowledge có thể làm Play tự hoàn tiền/thu hồi vì không xác nhận.

**Thời hạn:** Google Play nêu cửa sổ acknowledge tiêu chuẩn **3 ngày**, tính từ khi giao dịch chuyển thành `PURCHASED` (không tính thời gian còn `PENDING`). Trong môi trường **license tester**, giao dịch test có thể bị tự refund nhanh hơn, chẳng hạn **3 phút**, nên test phải xác minh ack gần như ngay lập tức. Đừng thiết kế job chỉ chạy sau nhiều ngày hoặc dựa vào việc user mở app lần nữa.

### Vì sao nên acknowledge phía backend?

- App có thể bị kill sau khi Play hoàn tất checkout.
- Thiết bị mất mạng, nhưng RTDN/backend vẫn có thể biết transaction đã hoàn tất.
- User có thể không mở app trong cửa sổ ack.
- Gọi Play API từ backend với quyền server giúp nhất quán purchase ledger/ack queue và không cần Android app cầm service credential.

**Đừng acknowledge mọi Purchase từ callback trước khi server verification.** Với `PENDING` sẽ sai; với token giả/không gắn đúng user, backend có thể đang từ chối giao quyền.

### Consumable: không làm tăng credit hai lần

Giả sử mua `export_credit_10`:

~~~text
Token C1 → quantity = 1, 10 credits per unit.
Backend verify PURCHASED + product/owner.
Transaction:
  INSERT credit_ledger UNIQUE(C1, lineItem) units_delta=+10
  UPDATE credit_balance +10
  INSERT consume_job(C1)
Commit.
Google Play consume(C1).
Callback/HTTP retry C1 → ledger đã có, +0 lần.
~~~

Nếu user mua **quantity = 2**, số credit theo policy là **20**, nhưng vẫn ghi một **event duy nhất của purchase** với quantity=2 và delta=20 (hoặc từng line item với unique key phù hợp). Không chia quantity thành nhiều event không có idempotency. Nếu chargeback/partial refund, xử lý **debit/adjustment có audit** dựa vào trạng thái refund thực chứ không tự xóa ledger history.

## 14. Subscription v2: trạng thái và quyền lợi phải cập nhật theo thời gian

**Không viết `if (subscriptionState != EXPIRED) pro = true`.** API trả nhiều trạng thái, mỗi trạng thái có ý nghĩa quyền lợi riêng.

| SubscriptionPurchaseV2 state | Cách hiểu | Quyền Pro trong chính sách thông thường |
| --- | --- | --- |
| `SUBSCRIPTION_STATE_PENDING` | Chờ thanh toán ban đầu | **Không cấp quyền mới** |
| `SUBSCRIPTION_STATE_ACTIVE` | Đã active theo Play | Có, cho line item/expiry hợp lệ |
| `SUBSCRIPTION_STATE_IN_GRACE_PERIOD` | Thanh toán gia hạn lỗi nhưng còn grace | **Tiếp tục quyền** trong grace theo Play |
| `SUBSCRIPTION_STATE_CANCELED` | Đã hủy tự gia hạn, **có thể chưa hết kỳ** | Tiếp tục tới `lineItems.expiryTime` nếu chưa hết và Play policy cho phép |
| `SUBSCRIPTION_STATE_ON_HOLD` | Hết grace, đang giữ tài khoản do thanh toán lỗi | **Tạm dừng quyền** |
| `SUBSCRIPTION_STATE_PAUSED` | Thuê bao đã tạm dừng | **Tạm dừng quyền** |
| `SUBSCRIPTION_STATE_EXPIRED` | Đã hết hạn | **Thu hồi quyền** |
| `SUBSCRIPTION_STATE_PENDING_PURCHASE_CANCELED` | Pending subscription bị hủy | Không cấp quyền mới; xem linked token nếu có subscription cũ |
| `SUBSCRIPTION_STATE_UNSPECIFIED` | Không xác định | Không grant mới; retry/review |

**Không chỉ dựa vào state:** xem `lineItems[].productId`, `lineItems[].expiryTime`, base plan/offer nếu quyền lợi khác nhau, số items, `linkedPurchaseToken` khi thay gói, và backend clock hợp lệ. `SubscriptionPurchaseV2` có thể có nhiều `lineItems` (ví dụ add-ons), nên **không tự lấy phần tử đầu tiên và bỏ qua phần khác**. Nếu mapping entitlement dựa product-specific line items, phải xử lý theo từng product với expiry riêng.

### CANCELED chưa chắc hết quyền

Ví dụ subscription ¥/tháng bắt đầu ngày 01, user hủy auto-renew ngày 15, `expiryTime` là ngày 01 tháng sau; quyền thường tồn tại đến hết kỳ đã trả. Nếu backend thu hồi ngay khi nhận RTDN `SUBSCRIPTION_CANCELED` thì gây mất quyền trái chính sách. Nhưng nếu Play báo cancel trong tình huống account hold và expiry đã ở quá khứ, có thể cần dừng ngay theo snapshot. **Đánh giá state + expiry thực, không suy từ tên notification**.

### Nâng cấp/downgrade và linked token

Một lần thay đổi subscription có thể cấp **purchase token mới** và trường `linkedPurchaseToken` trỏ token cũ. Backend phải:

1. Query Play cho **token mới**.
2. Kiểm principal/product/plan hợp lệ và owner của **linked token cũ**.
3. Nếu token mới đang `PENDING`, **không cấp quyền của gói mới**, tiếp tục policy cho gói cũ nếu còn hợp lệ.
4. Khi token mới được Play xác nhận hợp lệ, **điều chỉnh entitlement** theo hiệu lực/expiry/line item của thay đổi; ngăn hai owner hưởng cùng subscription chain.
5. Acknowledge **token mới** nếu Play yêu cầu; renewal với token cũ không cần acknowledge mỗi kỳ.
6. Sau refund/expiry/revoke, cập nhật lại quyền theo thông tin Play mới nhất.

**Account hold và grace không phải lỗi network của app:** đây là các state do Play trả; WorkManager retry HTTP không làm giải quyết việc thanh toán. UI có thể dẫn người dùng đến luồng quản lý thuê bao được Play hỗ trợ, nhưng quyền backend vẫn phản ánh state hiện tại.

## 15. RTDN: một thông báo là lý do kiểm tra, không là quyết định grant

**Real-time developer notifications** được Google Play chuyển tới backend qua **Google Cloud Pub/Sub**. Chúng có thể báo purchase, renewal, cancellation, pause, expire, pending completion, refund/void; những event này **không phải dữ liệu entitlement đầy đủ**.

~~~mermaid
sequenceDiagram
    participant P as Google Play
    participant Q as Cloud Pub/Sub
    participant B as Backend RTDN consumer
    participant API as Play Developer API
    participant DB as Purchase + entitlement DB
    participant U as Android UI

    P->>Q: Subscription/one-time state changed
    Q-->>B: RTDN message (token, event hint)
    B->>B: Verify Pub/Sub delivery + dedup
    B->>API: GET current purchase by token
    API-->>B: Current authoritative state/lineItems
    B->>DB: Transaction reconcile entitlement/revoke
    DB-->>U: Next authenticated entitlement refresh
~~~

**Quy tắc vận hành:**

- Xác thực nguồn Pub/Sub push/pull theo cấu hình backend; không public một endpoint nhận JSON “Play báo thanh toán” mà ai cũng gửi được.
- Pub/Sub có thể **redeliver** cùng message; RTDN có thể đến trễ hoặc **không theo thứ tự thời gian tuyệt đối**. Xử lý idempotent.
- Thông báo chỉ dẫn **“hãy đọc trạng thái mới nhất”**. Gọi `purchases.subscriptionsv2.get` hoặc API one-time theo token, rồi tính entitlement từ **snapshot hiện tại**.
- Nếu Play API tạm lỗi, lưu task retry/backoff và **không grant/revoke theo thông tin chưa xác minh**.
- Không dùng timestamp của RTDN đơn lẻ để quyết định subscription đã hết; Play state và expiry là căn cứ.
- Ghi tối thiểu thông tin RTDN, tránh log token trong Pub/Sub/trace và đảm bảo retention.
- Dùng **Voided Purchases API** theo khuyến nghị để phát hiện chargeback/refund/voided purchase, kết hợp RTDN và reconciliation.
- Thiết kế periodic reconciliation có giới hạn/quota hợp lý cho entitlement còn hoạt động, không spam Developer API vì mỗi lần UI recompose.

### Race giữa client verification và RTDN

Ví dụ: backend đã verify T1 PURCHASED lúc 10:03; 10:04 nhận RTDN purchase hoàn tất; cả hai worker cùng xử lý một token. Nếu ledger thiếu khóa duy nhất và transaction, có thể tạo hai bản quyền lợi/credit. Nếu có unique token + idempotency, cả hai trở thành **hai yêu cầu cho cùng một trạng thái** và chỉ một lần grant.

Một trường hợp ngược: RTDN về refund đến ngay sau grant, nhưng một callback Android cũ lại gửi T1 PURCHASED. Backend phải kiểm dữ liệu Play mới và trạng thái revoked/voided đã được ghi, **không để callback cũ “làm sống lại” quyền đã thu hồi**. Với các đợt update song song, dùng locking/version/snapshot freshness policy và resync sau commit để tránh ghi đè state mới bằng kết quả GET cũ.

## 16. Offline-first: WorkManager retry, nhưng không tự quyết định entitlement

Ứng dụng Android có thể lưu ghi chú bằng **Room** khi mất mạng. Tuy nhiên, **xác minh một giao dịch mới** cần backend gọi Google Play API. “Offline-first” không có nghĩa mọi tính năng Pro có thể được cấp mới ngay khi client thấy một Purchase callback.

### Ba luồng riêng

~~~mermaid
flowchart TD
    A["BillingClient purchaseToken"] --> B["Token handoff có bảo vệ"]
    B --> C["Backend verify + entitlement transaction"]
    C --> D["App refresh entitlement qua HTTPS"]
    D --> E[("Room cache entitlement theo account")]
    E --> F["ViewModel StateFlow → Compose"]
    G["Room notes/outbox"] --> H["WorkManager sync ghi chú"]
    H --> I["Backend Notes API"]
    J["RTDN Google Play"] --> C
    K["Ack-job backend"] --> L["Google Play ack/consume"]
    C --> K
~~~

| Nguồn dữ liệu | Sở hữu bởi | Có thể offline? | Có được cấp quyền mua mới? |
| --- | --- | --- | --- |
| Note local/outbox | Room của ứng dụng | Có | Không |
| Purchase token vừa callback | App private secure handoff nếu cần retry | Có thể chờ gửi | **Không** |
| Purchase verification | Backend + Google Play API | Không trong thiết bị offline | **Có sau server commit** |
| Entitlement snapshot đã xác minh trước đó | Backend, cache tùy chọn ở Room | Theo chính sách | Chỉ tiếp tục quyền đã có theo TTL/policy, không tạo grant |
| Acknowledge/consume | Backend ack-job + Play API | Backend tự retry | Không thay thế grant |
| Upload note/attachment | WorkManager + backend | Work retry khi mạng có | Backend kiểm entitlement lúc thực thi |

### Khi Android đã nhận PURCHASED nhưng không có mạng

Ví dụ ở 10:01 client nhận T1 `PURCHASED`, nhưng mất Internet ngay trước `POST /billing/verify`. UI nên hiển thị:

> “Thanh toán đang chờ xác minh. Quyền Pro sẽ được bật khi kết nối và xác minh hoàn tất.”

**Không cấp `EXPORT_PRO` dựa vào `purchase.purchaseState` hoặc local Boolean.** Nếu tích hợp yêu cầu “mua hàng offline”, cần thiết kế rõ hậu quả và quyền tạm từ backend/policy không thể bị thao túng; với bài này không cấp bất kỳ quyền lợi mới nào cho đến khi server xác minh thành công.

Nếu lưu token tạm trước khi gửi, dữ liệu phải ở một kho app-private phù hợp, có encryption/threat model, account owner cố định và policy xóa an toàn. **Không** lưu raw token trong `WorkData` vì WorkManager Data là nơi lưu tham số scheduler nhỏ, có vòng đời riêng và có thể vô tình xuất hiện trong chẩn đoán/log.

Một WorkRequest chỉ chứa tham chiếu opaque:

~~~kotlin
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf

private const val KEY_BILLING_HANDOFF_ID =
    "billing_handoff_id"

class BillingVerificationScheduler(
    private val workManager: WorkManager
) {
    fun enqueueHandoff(handoffId: String) {
        require(handoffId.isNotBlank())

        val request =
            OneTimeWorkRequestBuilder<BillingHandoffWorker>()
                .setInputData(
                    workDataOf(
                        KEY_BILLING_HANDOFF_ID to handoffId
                    )
                )
                .setConstraints(
                    Constraints.Builder()
                        .setRequiredNetworkType(
                            NetworkType.CONNECTED
                        )
                        .build()
                )
                .build()

        workManager.enqueueUniqueWork(
            "billing-handoff-$handoffId",
            ExistingWorkPolicy.KEEP,
            request
        )
    }
}
~~~

`handoffId` phải là **opaque ID**, không là token, email, orderId hoặc raw user ID. Hàng trong local secure handoff store giữ `ownerScope` cố định và trạng thái gửi; Worker không được nhìn `selectedAccount` trên UI rồi gửi T1 với session B.

### Worker gửi token theo owner, backend mới xác minh

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException
import java.io.IOException

enum class HandoffOutcome {
    VERIFIED_BY_BACKEND,
    ALREADY_PROCESSED,
    PENDING_PAYMENT,
    ACCOUNT_REVIEW_REQUIRED,
    TEMPORARILY_UNAVAILABLE,
    INVALID_TOKEN
}

interface PurchaseHandoffEngine {
    suspend fun deliver(handoffId: String): HandoffOutcome
}

class BillingHandoffWorker(
    appContext: Context,
    params: WorkerParameters,
    private val engine: PurchaseHandoffEngine
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val id = inputData.getString(KEY_BILLING_HANDOFF_ID)
            ?.takeIf { it.isNotBlank() }
            ?: return Result.failure()

        return try {
            when (engine.deliver(id)) {
                HandoffOutcome.VERIFIED_BY_BACKEND,
                HandoffOutcome.ALREADY_PROCESSED,
                HandoffOutcome.PENDING_PAYMENT,
                HandoffOutcome.ACCOUNT_REVIEW_REQUIRED,
                HandoffOutcome.INVALID_TOKEN ->
                    Result.success()

                HandoffOutcome.TEMPORARILY_UNAVAILABLE ->
                    Result.retry()
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (_: IOException) {
            Result.retry()
        }
    }
}
~~~

**Điểm chú ý:**

- Constructor thêm `PurchaseHandoffEngine` cần **WorkerFactory/DI**, WorkManager mặc định không tự cung cấp nó.
- `Result.success()` cho `PENDING_PAYMENT`, `INVALID_TOKEN` hoặc `ACCOUNT_REVIEW_REQUIRED` chỉ nghĩa **worker không retry mù**; không có nghĩa người dùng được Pro. Engine phải persist trạng thái chờ/failed thích hợp, không xóa vô căn cứ purchase handoff cần xử lý.
- `TEMPORARILY_UNAVAILABLE` là lỗi backend/Google API tạm, nên retry với backoff. Không biến Google API 503 thành “token giả”.
- Sau backend commit, client nên refresh entitlement từ backend. Đừng set Pro=true vì `WorkInfo.State.SUCCEEDED`.
- `ExistingWorkPolicy.KEEP` có race nếu handoff được thêm khi work cũ chuẩn bị kết thúc; cần **reconciliation pending handoffs** khi app start/đăng nhập lại, không chỉ phụ thuộc một enqueue.
- **Backend RTDN + ack worker** là đường phục hồi quan trọng khi app không được mở trong cửa sổ 3 ngày.
- Khi user A logout/switch sang B, handoff T1 không được tự bind sang B. Store phải tạm dừng hoặc chỉ dùng credential A theo policy; có thể yêu cầu A đăng nhập lại để hoàn tất liên kết.

### Quyền Pro đã xác minh và dùng offline

Nếu user A **đã có entitlement hợp lệ được server xác minh từ trước**, app có thể cho phép **một phần tính năng local** hoạt động offline trong giới hạn TTL/chính sách, tùy nguy cơ và kiểu product. Nhưng với **subscription**, backend có thể đã nhận RTDN hết hạn/hold/refund khi thiết bị offline, nên cache không phải nguồn chân lý vô thời hạn.

**Khác biệt:** “Tiếp tục tạm sử dụng quyền đã xác minh gần đây theo policy” khác hoàn toàn “tự cấp quyền mới từ Purchase chưa server verify”.

## 17. ViewModel/Compose chỉ hiển thị entitlement đã được backend công nhận

UI cần biểu diễn riêng **quá trình mua**, **quá trình xác minh** và **trạng thái Pro**. Một trường `isPro` chỉ đọc từ `Purchase` sẽ gây lỗi.

~~~kotlin
enum class VerificationUiPhase {
    IDLE,
    AWAITING_PAYMENT,
    VERIFYING,
    NEEDS_NETWORK,
    VERIFIED,
    REQUIRES_REVIEW,
    ERROR
}

data class ProEntitlementUiState(
    val accountScopeKey: String,
    val phase: VerificationUiPhase,
    val serverConfirmedPro: Boolean,
    val usingOfflineCache: Boolean
)
~~~

`serverConfirmedPro` chỉ lấy từ **entitlement snapshot do backend kiểm** hoặc một local cache đã ký/được ràng buộc account và còn hiệu lực theo chính sách. Không gán true trong `onPurchasesUpdated`.

### Repository cung cấp Flow theo account

~~~kotlin
import kotlinx.coroutines.flow.Flow

interface AccountEntitlementRepository {
    // Có thể đọc Room cache của snapshot đã lấy từ backend;
    // repository chịu trách nhiệm TTL/account binding.
    fun observeEntitlement(
        accountScopeKey: String
    ): Flow<ProEntitlementUiState>

    suspend fun refreshFromBackend(
        accountScopeKey: String
    )
}
~~~

ViewModel có thể dùng `selectedAccountFlow.flatMapLatest { account -> repo.observeEntitlement(account) }` và `stateIn(viewModelScope, SharingStarted.WhileSubscribed(...))`. **Khi đổi A→B, hãy gắn scope vào state và so với tài khoản đang chọn** trước khi render để tránh hiện Pro A trong một frame của B do StateFlow còn giữ snapshot cũ.

UI:

~~~kotlin
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun ProFeatureGate(
    selectedScope: String,
    state: ProEntitlementUiState,
    onBuy: () -> Unit,
    onRetryVerification: () -> Unit,
    onOpenProExport: () -> Unit
) {
    if (state.accountScopeKey != selectedScope) {
        Text("Đang chuyển tài khoản")
        return
    }

    when {
        state.serverConfirmedPro -> {
            Button(onClick = onOpenProExport) {
                Text("Xuất ghi chú nâng cao")
            }
            if (state.usingOfflineCache) {
                Text("Đang dùng quyền đã xác minh trước đó (ngoại tuyến)")
            }
        }

        state.phase == VerificationUiPhase.AWAITING_PAYMENT ->
            Text("Đang chờ Google Play hoàn tất thanh toán")

        state.phase == VerificationUiPhase.VERIFYING ->
            Text("Đang xác minh giao dịch")

        state.phase == VerificationUiPhase.NEEDS_NETWORK -> {
            Text("Cần kết nối để xác minh giao dịch")
            Button(onClick = onRetryVerification) {
                Text("Thử xác minh lại")
            }
        }

        state.phase == VerificationUiPhase.REQUIRES_REVIEW ->
            Text("Giao dịch cần kiểm tra tài khoản")

        else ->
            Button(onClick = onBuy) {
                Text("Mở khóa Study Notes Pro")
            }
    }
}
~~~

**Đây là UI gate**, không phải security boundary. API thực hiện xuất Pro trên backend vẫn phải kiểm entitlement từ server; nếu tính năng làm local-only, app thực thi policy offline đã xác định. Không phát thông điệp “Thanh toán thất bại” chỉ vì client mất Internet trước khi server verification; trạng thái khi ấy **chưa xác định**, không phải mua đã bị Play hủy.

### Không tự mở checkout lặp từ recomposition

~~~kotlin
// PHẢN VÍ DỤ: render lại có thể tự mở thanh toán.
@Composable
fun BadPaywall() {
    launchBillingFlowEveryTime()
}
~~~

Chỉ mở Google Play Billing flow từ **tác vụ người dùng** hoặc luồng foreground được xác định. Đừng mở thanh toán từ `WorkManager` hoặc BroadcastReceiver. Đừng coi Play Billing Library response code `OK` của bước mở flow là đã thanh toán xong; kết quả purchase còn phải được xử lý và server verify.

## 18. Khôi phục mua hàng và nhiều thiết bị: không grant theo client cache

Người dùng có thể cài lại app, đổi điện thoại, dùng hai thiết bị cùng Google Account hoặc hoàn tất giao dịch ngoài app. Vì vậy:

1. Khi app kết nối Google Play Billing, truy vấn những giao dịch đang thuộc Play account qua `queryPurchasesAsync` cho INAPP/SUBS theo quy trình cập nhật.
2. Gửi token phát hiện được tới backend **với session user hiện tại**.
3. Backend kiểm Play API, token ledger và chủ đã gắn.
4. Nếu token cũ đã được cấp cho đúng A: trả entitlement A đang có; không grant lại credit.
5. Nếu token cũ thuộc B: không âm thầm chuyển sang A; hướng người dùng đăng nhập đúng account hoặc trải qua khôi phục có xác minh.
6. Với subscription, backend tính quyền **theo lifecycle hiện tại**, không sử dụng một Boolean đã cache khi purchase thành công từ năm trước.
7. Nếu token bị void/refund, reconcile để điều chỉnh quyền; việc client `queryPurchasesAsync` không trả token có thể là tín hiệu thiếu dữ liệu, **không tự chứng minh mọi quyền trên server đã hết**.
8. Các giao dịch ngoài app/renewals cần đường **RTDN backend** để cập nhật ngay cả khi người dùng không mở Android app.

### Tại sao không đọc tài khoản Play làm tài khoản ứng dụng?

Một thiết bị có thể dùng một Google Account để thanh toán nhưng hai user profile A/B trong Study Notes. `BillingClient` không cung cấp một cách chung để server tin rằng token tự thuộc user app đang mở. Vì thế dùng session backend, obfuscated account ID (nếu có), lịch sử linked tokens và quy trình khôi phục. **Không chuyển quyền Pro giữa A/B chỉ bằng cách switch UI.**

### Khôi phục consumable khác non-consumable

Non-consumable có thể là quyền đang sở hữu, nên khôi phục dựa ledger/verified state. Consumable sau khi consume có thể không còn xuất hiện trong `queryPurchasesAsync`, nhưng **credit ledger của backend vẫn phải phản ánh những credit đã cấp và đã sử dụng**. Không dùng “query không thấy purchase” để xóa toàn bộ balance. Chargeback/refund xử lý riêng theo bằng chứng.

## 19. Bảo mật backend, quota và quyền riêng tư

### 19.1. Token và service-account credentials

- `purchaseToken` là dữ liệu nhạy cảm; truyền **HTTPS** qua endpoint đã xác thực, không đưa vào deep link, query string, analytics hoặc logs.
- Backend có thể giữ encrypted token và token fingerprint/HMAC unique để phục vụ Play API/reconciliation. Nếu dùng observability, redaction cả URL path tới Google API vì token nằm trong path.
- Service account và OAuth credential dùng gọi Google API chỉ ở **backend**, quản lý bằng secret manager/service identity, quyền Play Console phù hợp.
- Không đóng gói JSON key vào APK, không đưa `serviceAccountKey` vào Room, không gửi token Android Publisher OAuth xuống client.
- API server phải rate limit và audit hành vi verify đáng ngờ; response không biến endpoint thành token-validity oracle chi tiết cho mọi caller.

### 19.2. Phân biệt gian lận với outage

- Play API 429/5xx/timeout → lỗi tạm; có retry/backoff và cảnh báo vận hành.
- Play API 401/403 do service account sai quyền → lỗi triển khai/ops, không phải người dùng gian lận.
- Purchase trạng thái `PENDING` → chờ thanh toán, không grant/ack.
- Package/product/owner sai hoặc token bị từ chối theo bằng chứng Play → không grant và cần xử lý reject/review.
- Chargeback/refund/void → reconcile và thu hồi/điều chỉnh entitlement theo chính sách; nếu cần quy trình refund/revoke, dùng API tương ứng từ backend có quyền.
- Replay cùng token của owner cũ → trả quyền đã có; replay bởi user khác → không bind.

### 19.3. RTDN security

- Xác minh quyền nhận Pub/Sub và cấu hình auth endpoint/push subscription đúng chuẩn; không tin `data` base64 chỉ vì payload có tên product.
- Dedupe messageId và **mức nghiệp vụ token**; Pub/Sub redelivery/out-of-order phải an toàn.
- Sau RTDN, **query Google Play API** để biết state thật, không lấy tên event làm entitlements.
- Retention và replay window phải bảo đảm hệ thống chịu được server downtime; dùng dead-letter queue/alert khi cần.
- Reconciliation định kỳ cho các quyền đang hoạt động, cân nhắc Play API quota/throttling.

### 19.4. Quyền lợi và dữ liệu ghi chú

Với Study Notes Pro, entitlement mở tính năng **xuất nâng cao** chứ không được dùng làm lý do xóa ghi chú khi thuê bao hết hạn. Nếu user bị thu hồi Pro:

- Không cho tạo **lệnh Pro mới** trên backend sau khi entitlement không còn.
- Ghi chú đã lưu trong Room vẫn theo chính sách dữ liệu người dùng, không tự xóa vì subscription expired.
- Các lệnh `WorkManager` đang pending cần kiểm entitlement **tại thời điểm thực thi**, không chỉ tại lúc enqueue.
- Nếu lệnh xuất đã chạy xong rồi sau đó refund, xử lý hậu quả theo policy; không có phép “thu hồi ngược” mọi tệp người dùng từng xuất.
- Đối với offline local UX, tách bản cache Pro đã xác minh và quyền mới; không để token callback tự mở tính năng bảo vệ.

### 19.5. Thay đổi schema và rollout

- Các bảng `purchase/entitlement/acknowledge_job` cần **migration bảo toàn bản ghi** và unique constraints; không dùng destructive reset làm mất bằng chứng chống replay.
- Triển khai migration/feature flag theo thứ tự để client cũ gửi token vẫn xử lý đúng. Backend không phụ thuộc một màn UI mới mới xác minh được mua hàng.
- Test app upgrade và service rollout song song; không có khoảng thời gian backend có thể cấp quyền từ JSON client chưa verified.
- API và Billing Library thay đổi theo thời gian; dùng tài liệu và yêu cầu Play mới nhất khi chốt bản phát hành.

## 20. Unit test: quyết định grant và idempotency tối thiểu

Tách chính sách “đủ điều kiện để **thử** grant” ra khỏi I/O Play API và DB transaction để test nhanh.

~~~kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class PurchaseEligibilityTest {
    private val appPackage = "com.example.studynotes"
    private val product = "notes_pro_lifetime"

    @Test
    fun verifiedPurchasedMatchingAccountIsEligible() {
        assertTrue(
            eligibleForLifetimeGrant(
                OneTimePaymentState.PURCHASED,
                appPackage,
                setOf(product),
                appPackage,
                product,
                accountBindingValid = true
            )
        )
    }

    @Test
    fun pendingNeverGrants() {
        assertFalse(
            eligibleForLifetimeGrant(
                OneTimePaymentState.PENDING,
                appPackage,
                setOf(product),
                appPackage,
                product,
                accountBindingValid = true
            )
        )
    }

    @Test
    fun wrongProductIsRejected() {
        assertFalse(
            eligibleForLifetimeGrant(
                OneTimePaymentState.PURCHASED,
                appPackage,
                setOf("export_credit_10"),
                appPackage,
                product,
                accountBindingValid = true
            )
        )
    }

    @Test
    fun wrongAccountBindingIsRejected() {
        assertFalse(
            eligibleForLifetimeGrant(
                OneTimePaymentState.PURCHASED,
                appPackage,
                setOf(product),
                appPackage,
                product,
                accountBindingValid = false
            )
        )
    }

    @Test
    fun wrongPackageIsRejected() {
        assertFalse(
            eligibleForLifetimeGrant(
                OneTimePaymentState.PURCHASED,
                "com.example.otherapp",
                setOf(product),
                appPackage,
                product,
                accountBindingValid = true
            )
        )
    }
}
~~~

**Đây là test thuần Kotlin cho predicate**, không chứng minh ledger unique/DB commit hoặc Play API được gọi thực. Nếu chỉ chạy năm assert này, hệ thống vẫn có thể cấp hai quyền từ cùng token khi hai requests vào đồng thời.

### Fake ledger: replay cùng user không grant trùng

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

private enum class ClaimResult {
    GRANTED, ALREADY_GRANTED, OWNER_CONFLICT
}

// Fake chỉ mô phỏng, KHÔNG thread-safe và KHÔNG bền vững.
private class FakeTokenClaimLedger {
    private val ownerByToken = mutableMapOf<String, String>()
    var newGrants = 0
        private set

    fun claim(tokenHash: String, user: String): ClaimResult {
        val existing = ownerByToken[tokenHash]
        if (existing != null) {
            return if (existing == user) {
                ClaimResult.ALREADY_GRANTED
            } else {
                ClaimResult.OWNER_CONFLICT
            }
        }

        ownerByToken[tokenHash] = user
        newGrants++
        return ClaimResult.GRANTED
    }
}

class BillingReplayTest {
    @Test
    fun sameTokenSameOwnerOnlyGrantsOnce() {
        val ledger = FakeTokenClaimLedger()

        assertEquals(
            ClaimResult.GRANTED,
            ledger.claim("hash-P101", "user-A")
        )
        assertEquals(
            ClaimResult.ALREADY_GRANTED,
            ledger.claim("hash-P101", "user-A")
        )
        assertEquals(1, ledger.newGrants)
    }

    @Test
    fun replayByBDoesNotTransferEntitlementFromA() {
        val ledger = FakeTokenClaimLedger()

        ledger.claim("hash-P101", "user-A")
        assertEquals(
            ClaimResult.OWNER_CONFLICT,
            ledger.claim("hash-P101", "user-B")
        )
        assertEquals(1, ledger.newGrants)
    }
}
~~~

**Không dùng fake Map này làm backend thật.** Nó không chống hai process, nhiều replica, retry sau restart, transaction rollback hay refund. Backend thật phải có UNIQUE constraint/transaction isolation, ledger bất biến và receipt. Khi thấy `ALREADY_GRANTED`, cần đọc **entitlement hiện hành** từ DB, không trả Pro=true nếu giao dịch đã bị revoke sau lần grant trước.

### Test khi server commit nhưng response mất

~~~text
1. Client gửi tok-P101.
2. Google API verified PURCHASED.
3. Backend DB commit purchase+EXPORT_PRO+ack-job.
4. Server response bị mất, client nhận IOException.
5. Client gửi lại cùng tok-P101 với user-A.
6. DB unique phát hiện purchase của A.
7. API trả entitlement hiện tại, không insert grant thứ hai.
8. Ack-job chỉ có một logical job (có thể retry nhiều lần).
~~~

Test cần dùng **DB thực** (ví dụ PostgreSQL với transaction) để chứng minh unique, concurrency và commit/rollback. Với consumable, còn phải assert `credit_balance` chỉ cộng 10 một lần; với subscription, phải assert expiry/state không bị làm mới từ response cũ.

## 21. Ma trận kiểm thử thanh toán và quyền lợi

| Mã | Kịch bản | Kết quả bắt buộc |
| --- | --- | --- |
| T01 | Android BillingClient báo PURCHASED T1 | UI hiện VERIFYING; không tự set Pro |
| T02 | Backend gọi Play API cho đúng package | Xác minh bằng OAuth server, không dùng JSON client làm nguồn |
| T03 | Play trả PURCHASED + product đúng | Có thể **xét** grant sau khi kiểm owner/uniqueness |
| T04 | Play trả PENDING | Không grant, không acknowledge/consume |
| T05 | Pending T2 sau đó PURCHASED | Lượt xác minh mới mới có thể grant |
| T06 | Pending T2 bị canceled | Không grant, UI hiển thị kết quả đúng |
| T07 | Play trả package khác hoặc token không hợp lệ | Không grant |
| T08 | Client gửi product hint Pro nhưng Play trả sản phẩm khác | Không grant sai tính năng |
| T09 | Backend auth user-A, obfuscated ID hợp lệ A | Có thể bind T1 vào A theo policy |
| T10 | Backend auth user-B, token T1 đã thuộc A | Chặn replay/chuyển quyền |
| T11 | T1 được gửi 2 lần bởi A | Một entitlement grant, trả trạng thái hiện hành |
| T12 | Hai request T1 đồng thời từ hai thiết bị A | Unique DB/locking, không grant hai lần |
| T13 | A và B đồng thời claim T1 | Token chỉ được bind một chủ hợp lệ |
| T14 | Play verify xong nhưng DB transaction rollback | Không trả VERIFIED; retry |
| T15 | DB commit grant xong nhưng response client mất | Retry cùng T1 trả ALREADY_PROCESSED, không grant lại |
| T16 | DB commit grant, ack API timeout | Ack-job pending; retry ack, không grant lại |
| T17 | Google ack thành công nhưng local job status update lỗi | Lượt sau đọc acknowledgementState, không xử lý sai |
| T18 | Non-consumable đã được acknowledge | Không gọi ack mù hoặc cấp quyền trùng |
| T19 | Consumable quantity=1, +10 credits | Credit ledger một event +10 |
| T20 | Consumable quantity=2 | Credit theo quantity được Play xác minh, không bỏ sót |
| T21 | Retry consumable C1 sau network loss | Không cộng credit lần hai |
| T22 | Consume C1 chưa được xử lý | Backend retry, không tăng credits lại |
| T23 | Subscription ACTIVE, lineItem đúng và chưa hết hạn | Grant theo gói/expiry |
| T24 | Subscription trong grace period | Giữ entitlement theo chính sách Play |
| T25 | Subscription ON_HOLD | Không dùng Pro từ subscription bị hold |
| T26 | Subscription PAUSED | Quyền bị tạm ngừng |
| T27 | Subscription CANCELED nhưng chưa hết kỳ | Giữ quyền tới expiry nếu state/line item cho phép |
| T28 | Subscription EXPIRED | Thu hồi quyền từ subscription |
| T29 | Subscription pending top-up/upgrade | Giữ quyền gói cũ hợp lệ, không grant gói mới |
| T30 | Subscription linkedPurchaseToken trỏ token của B | Không gán chuỗi thuê bao cho A |
| T31 | RTDN subscription purchased đến 2 lần | Query Play, idempotent ledger |
| T32 | RTDN refund đến trễ hoặc out of order | Query current state, không tin event name |
| T33 | Client callback cũ đến sau khi backend đã revoke | Không làm sống lại Pro chỉ từ cache cũ |
| T34 | Google Play API 429/503 | Retry/backoff, không coi token invalid |
| T35 | Service-account không đủ Play Console permission | Báo lỗi vận hành, không quy gian lận user |
| T36 | Android mất Internet sau callback PURCHASED | Chờ backend verification; không mở Pro mới |
| T37 | Android WorkManager return success khi T2 pending | UI không báo Pro đã mở |
| T38 | WorkData chứa purchaseToken/JWT | Review/test phát hiện và thay bằng opaque handoffId |
| T39 | Backend có Pro A, UI chuyển A→B | Không hiện entitlement A trên màn B |
| T40 | User logout A khi token T1 còn pending handoff | Không gửi dưới session B |
| T41 | Reinstall trên thiết bị khác, Play trả token cũ | Backend ledger khôi phục quyền theo owner hiện hành |
| T42 | queryPurchasesAsync không trả consumable đã consume | Không xóa credit đã cấp hợp lệ |
| T43 | Test license tester unacknowledged | Phát hiện auto-refund nhanh, ack trong cửa sổ test |
| T44 | Subscription price/plan change và renewal | Không acknowledge lại renewal không có token mới |
| T45 | Backend grant Pro rồi nhận Voided Purchase | Reconcile refund/revoke, điều chỉnh quyền và audit |
| T46 | Backend DB migration khi có ack-job pending | Không mất token ledger hoặc job |
| T47 | UI Pro click nhưng backend entitlement đã expired | API protected từ chối, không dựa Boolean UI |
| T48 | Play API request trace/log | Không lộ token trong URL/analytics |
| T49 | Font scale lớn/TalkBack | Đọc rõ Đang xác minh/Chờ thanh toán/Mở quyền |
| T50 | Process death sau local handoff trước upload | Recovery đúng scope, không cấp quyền client |
| T51 | Test out-of-app purchase/renewal | Backend RTDN + Play API cập nhật dù app không mở |
| T52 | Backend outage kéo dài gần hạn ack | Cảnh báo vận hành, ưu tiên ack job và reconciliation |

### Chia test theo lớp

**Domain/JUnit:** state/eligibility, account binding, mapping product→feature, replay token, subscription state policy. **Backend DB integration:** transaction rollback, unique token race, entitlement/ack-job cùng commit, credit ledger, revoke. **Google API contract test:** products v2/products get/subscriptions v2, package/product mismatches, pending/expiry, 401/403/429/5xx. **RTDN integration:** Pub/Sub delivery verification, dedup, out-of-order, state re-query, refund/void. **Android Billing test:** `onPurchasesUpdated`, `queryPurchasesAsync`, pending purchase, app kill, multiple devices, Compose UI gate. **WorkManager test:** account-scoped handoff retry và không log token. **E2E Play:** license testers, Play Billing Lab, Play test tracks và khi phù hợp các luồng out-of-app.

**License tester caveat:** Test purchase không được acknowledge trong môi trường license test có thể **tự refund rất nhanh** (tài liệu nêu khoảng 3 phút cho một số ca). Đây là lý do kiểm thử ack-job và cảnh báo gần deadline phải nghiêm túc; không dùng thời gian test làm giá trị cho giao dịch production.

## 22. Bài thực hành: chỉ mở quyền sau Google Play verification và backend commit

**Dữ kiện ca cơ sở** — giả lập, độc lập với các biến thể bên dưới:

| Thông tin | Giá trị |
| --- | --- |
| Ứng dụng | `com.example.studynotes` |
| Chủ giao dịch | Backend `user-A`, app `scope-A` |
| Account khác | Backend `user-B`, app `scope-B` |
| Product | `notes_pro_lifetime`, loại **non-consumable** |
| Quyền lợi | `EXPORT_PRO`: xuất ghi chú nâng cao |
| Token T1 | `tok-P101` (chỉ là ký hiệu fixture, không phải token thật) |
| Token T2 | `tok-P102` (fixture riêng, không cùng giao dịch với T1) |
| Trước mua | User A và B đều chưa có `EXPORT_PRO` |
| Play trả cho T1 | `PURCHASED`, package/product đúng, obfuscated account mapping đúng A |
| T1 sau backend verification | Chưa acknowledge |
| Play trả cho T2 | `PENDING`, owner dự kiến A |
| Chính sách | Một token chỉ cấp cho một user hợp lệ; backend grant trước ack |
| Network | Thành công tới lúc server commit; sau đó một response có thể mất |
| Hình thức quyền | Không dùng local Boolean mua hàng để mở quyền mới |

**Timeline cơ sở:**

~~~text
10:00  User A chọn mua notes_pro_lifetime.
       App launchBillingFlow.

10:01  onPurchasesUpdated nhận T1 PURCHASED.
       App hiển thị "Đang xác minh", chưa bật EXPORT_PRO.

10:02  App gửi tok-P101 qua HTTPS với session user-A.
       Backend gọi Google Play Developer API.

10:03  Google Play trả T1 đúng package/product/owner,
       PURCHASED và chưa ACK.
       Backend transaction:
          claim token tok-P101 gắn user-A
          grant EXPORT_PRO(user-A)
          add acknowledge-job(T1)
       COMMIT.

10:04  Backend gọi Play acknowledge T1.
       UI refresh entitlement backend.
       EXPORT_PRO(user-A)=true, EXPORT_PRO(user-B)=false.

10:05  App gửi lại tok-P101 với user-A.
       Backend phát hiện đã xử lý và trả quyền hiện hành.
       Không tạo entitlement thứ hai.

10:06  Callback báo T2 PENDING.
       Backend kiểm Google Play vẫn PENDING.
       Không grant thêm bất kỳ quyền từ T2.
~~~

### Nhiệm vụ

1. **10:01:** Vì sao `Purchase.PurchaseState.PURCHASED` chưa đủ để bật `EXPORT_PRO`? Kể ba rủi ro nếu app đặt `isPro=true` ngay.
2. **10:02:** Backend xác minh bằng API nào cho một **one-time product**? Dữ liệu package/product/state/owner lấy từ đâu?
3. **10:03:** Nêu **tất cả điều kiện** phải vượt qua trước khi grant: purchase state, package, product, account binding, token uniqueness, fraud/eligibility, DB commit.
4. **10:03:** Tại sao transaction phải bao gồm token claim, entitlement grant và acknowledge-job? Điều gì xảy ra nếu chỉ ghi hai trong ba?
5. **10:04:** Non-consumable cần `acknowledge` hay `consume`? Có nên gọi nó trước khi backend grant?
6. **10:05:** T1 được gửi lần thứ hai từ **user-A**, trả kết quả nào và số lần grant mới là bao nhiêu?
7. Nếu `user-B` gửi lại token T1 đã thuộc A, backend phải làm gì? Có được chuyển entitlement sang B?
8. **10:06:** T2 đang PENDING có được cấp quyền hay acknowledge không? Vì sao?
9. Nếu Google Play API trả 503 sau khi client báo PURCHASED, UI nên hiển thị gì? Có được coi mua thất bại hoặc cấp Pro luôn không?
10. Nếu server đã commit T1 nhưng response về client mất, làm sao tránh grant hai lần khi client retry?
11. Tại sao `orderId` không nên làm primary key chống duplicate purchase?
12. Nếu muốn khôi phục mua hàng trên thiết bị mới, client cần gọi API nào để phát hiện token và backend xử lý ra sao?
13. Nếu Android đang ở `scope-B` khi callback của T1 đến, có thể gửi token với session B mà vẫn mong nhận Pro A không?
14. Với một gói **subscription** thay cho lifetime, giải thích vì sao cần `subscriptionsv2.get` và `lineItems.expiryTime`.
15. Subscription `CANCELED` nhưng chưa hết hạn có cần tước quyền ngay không? So sánh `ON_HOLD` và `IN_GRACE_PERIOD`.
16. Nêu cách backend xử lý **RTDN refund** và vì sao event name không đủ để thu hồi quyền ngay.
17. Viết hai test: T1 được submit hai lần bởi A chỉ grant một lần; T1 bị B replay không được cấp quyền.
18. Mô tả cách tránh lộ purchase token/service account trong WorkManager Data, logs và crash telemetry.
19. Nếu app mất mạng trước khi chuyển token lên backend, WorkManager có thể giúp gì và **không thể** tự làm gì?
20. Phân biệt `WorkInfo.State.SUCCEEDED` của handoff job với trạng thái `EXPORT_PRO` được backend commit.

### Đáp án tự đối chiếu

| Thời điểm | Token | Kết quả Google/Backend | `EXPORT_PRO` của A | `EXPORT_PRO` của B |
| --- | --- | --- | --- | --- |
| Trước 10:00 | — | Chưa purchase | **false** | **false** |
| 10:01 | T1 | Client thấy PURCHASED, **chưa server verified** | **false** | false |
| 10:02 | T1 | Backend đang gọi Play API | **false** | false |
| **10:03** | T1 | Google valid + backend transaction **COMMIT** | **true** | **false** |
| 10:04 | T1 | Backend acknowledge; app đọc entitlement | **true** | false |
| 10:05 | T1 replay | Token đã bind A; idempotent | **true** (không grant trùng) | false |
| 10:06 | T2 PENDING | Không grant/ack T2 | **true** (do T1) | false |

**Lưu ý bảng:** `EXPORT_PRO(A)=true` tại 10:06 **không phải quyền từ T2 PENDING**; đó là quyền đã cấp hợp lệ từ T1. Nếu T1 không tồn tại trong một biến thể độc lập, T2 PENDING một mình **không làm Pro=true**.

**Lời giải khái quát:**

- **Câu 1–4:** Client có thể bị can thiệp và callback có thể lặp; backend truy vấn Play API với package cấu hình, kiểm purchased/product/owner, uniqueness và grant trong DB transaction. Nếu DB rollback, không có quyền, dù Google đã trả PURCHASED.
- **Câu 5:** Non-consumable **acknowledge sau khi entitlement đã được grant**. `consume` là đường xử lý cho consumable.
- **Câu 6–7:** Cùng token do A gửi lại → idempotent, không grant lần 2. B gửi → từ chối gán quyền sang B, có quy trình hỗ trợ nếu user thật cần khôi phục account.
- **Câu 8:** T2 PENDING không được grant, acknowledge hay consume. Nếu về sau chuyển PURCHASED, thực hiện verification mới.
- **Câu 9–10:** Google 503/timeout là trạng thái xác minh tạm lỗi; giữ `VERIFYING/NEEDS_NETWORK` và retry. Nếu backend đã commit, token uniqueness/ledger giúp idempotent.
- **Câu 11:** `orderId` có thể thiếu và không thay thế purchaseToken duy nhất.
- **Câu 12–13:** Client gọi `queryPurchasesAsync` cho loại phù hợp, gửi token với đúng session; backend đối chiếu owner, không tự gán A→B khi account switch.
- **Câu 14–15:** Subscription v2 có `subscriptionState` và `lineItems`/expiry. `CANCELED` có thể còn quyền tới cuối kỳ; `IN_GRACE_PERIOD` thường giữ; `ON_HOLD` không còn quyền.
- **Câu 16:** RTDN là tín hiệu; backend gọi Google Developer API/Voided API để đối chiếu rồi update entitlement idempotent.
- **Câu 17:** Hai test `BillingReplayTest` ở mục 20, bổ sung integration test DB thật cho concurrent requests.
- **Câu 18:** Service account chỉ ở backend; token không đưa vào URLs/log/WorkData. Dùng opaque handoff ID trong WorkManager và kho bảo vệ tách riêng.
- **Câu 19–20:** WorkManager retry gửi token khi network có nhưng **không thể thay thế backend verification/Play API**. `WorkInfo.SUCCEEDED` không là entitlement; quyền lấy từ backend transaction đã commit.

### Biến thể độc lập A — T1 chưa commit vì database lỗi

**Thay một dữ kiện 10:03:** Google Play xác nhận T1 hợp lệ, nhưng transaction DB bị rollback. Không có token record/entitlement/ack-job được commit.

**Đáp án:** A **chưa được** `EXPORT_PRO`. Backend retry transaction (nếu Google API/state còn hợp lệ), không acknowledge trước khi giao quyền. Khi commit thành công mới cho quyền và enqueue acknowledge.

### Biến thể độc lập B — Server commit T1, response bị mất

**Thay một dữ kiện 10:04:** DB đã commit T1/Pro/AckJob, nhưng HTTP response trả về Android bị mất trước khi UI nhận.

**Đáp án:** Backend đã grant **một lần**, Android vẫn tạm hiện VERIFYING. Client retry cùng T1, backend nhận ra token đã gắn A, trả entitlement hiện hành; không grant thêm. Ack-job xử lý độc lập.

### Biến thể độc lập C — Chỉ có T2 PENDING, không có T1

Trong biến thể này **không xảy ra giao dịch T1**. User A chỉ tạo token `tok-P102` và Google Play xác minh trạng thái là `PENDING`.

**Đáp án:** `EXPORT_PRO(A)=false` suốt lúc token PENDING, không ack/consume. Nếu Play sau đó báo PURCHASED, backend phải xác minh lại và grant khi đủ điều kiện. Nếu pending bị hủy, không có entitlement được cấp.

### Biến thể độc lập D — B phát lại token của A

T1 đã commit hợp lệ cho user A, nhưng **user-B** đăng nhập và gửi `tok-P101` tới endpoint verification.

**Đáp án:** Backend không chuyển token owner sang B; nếu trả lỗi `TOKEN_BOUND_TO_OTHER_USER` thì không tiết lộ thông tin riêng về A. User B không nhận `EXPORT_PRO`. Hỗ trợ account linking/recovery là luồng riêng cần xác minh.

### Biến thể độc lập E — Subscription bị hủy trước khi hết kỳ

Thay one-time product bằng **subscription `notes_pro_monthly`**. Backend Play v2 trả `SUBSCRIPTION_STATE_CANCELED`, nhưng `lineItems.expiryTime` vẫn **ở tương lai**, account mapping đúng A.

**Đáp án:** Đối với policy phổ biến, quyền Pro có thể tiếp tục **tới hết kỳ đã trả**, không thu hồi ngay khi user bấm cancel. Nếu Play chuyển `ON_HOLD` hoặc `EXPIRED`, cần điều chỉnh theo snapshot/state mới nhất. Mọi quyền phải gắn đúng product/line item và expiry, không chỉ so một Boolean `cancelled`.

### Biến thể độc lập F — Consumable được gửi lại sau khi đã consume

Thay sản phẩm bằng `export_credit_10` (mỗi đơn vị cho **10 credit**). Backend đã verify token C1 quantity=1 và commit credit +10; Play consume C1 thành công. Sau đó client gửi lại C1.

**Đáp án:** Ledger chỉ có **một grant +10** từ C1, retry không cộng thêm. Không chờ `queryPurchasesAsync` còn trả purchase C1 đã consume mới tin đã cấp credits; backend credit ledger là nguồn dữ liệu.

## 23. Checklist review và các lỗi điển hình

| Câu hỏi review | Tiêu chí đạt |
| --- | --- |
| Client nhận PURCHASED có tự bật Pro? | **Không** |
| Có truyền token qua HTTPS tới backend đã auth? | Có |
| Package của Play API lấy từ đâu? | Cấu hình backend tin cậy |
| Product ID được verify ở đâu? | Từ Play API, không chỉ client hint |
| Trạng thái PENDING xử lý ra sao? | Không grant/ack, chờ xác minh mới |
| Token unique và owner mapping? | Unique DB + account check |
| Replay A/A? | Idempotent, không grant trùng |
| Replay A/B? | Từ chối chuyển owner |
| Ledger + entitlement + ack-job atomic? | Có |
| Ack non-consumable sau commit grant? | Có |
| Consumable quantity/credits được ghi đúng? | Có ledger units và consume |
| Subscription v2 có state/expiry/line items? | Có |
| CANCELED và ON_HOLD phân biệt? | Có |
| Pending upgrade có giữ gói cũ hợp lệ? | Có theo policy |
| Linked token được đối chiếu owner? | Có |
| RTDN có query lại Google? | Có |
| RTDN duplicate/out-of-order an toàn? | Có |
| Voided/refund/revoke có đường reconcile? | Có |
| Google API temporary failure có backoff? | Có |
| Google API 401/403 được phân biệt với fraud? | Có |
| Deadline acknowledge được monitor? | Có |
| Client WorkData có raw token không? | Không |
| Service-account key trong APK không? | **Không** |
| Room cache có tự tạo quyền Pro không? | Không |
| API Pro có kiểm entitlement ở backend? | Có |
| User switch A→B có giữ scope đúng? | Có |
| Handoff process-death có recovery? | Có |
| Backend DB migration giữ purchase ledger? | Có |
| License testers/Play Billing Lab được dùng? | Có |
| Có E2E out-of-app, renewal, chargeback? | Có |
| Logs/analytics có redaction token/PII? | Có |

### Những phản ví dụ phải phát hiện

~~~kotlin
// PHẢN VÍ DỤ #1: tin callback client và mở tính năng ngay.
if (purchase.purchaseState == Purchase.PurchaseState.PURCHASED) {
    localPrefs.isPro = true
}

// PHẢN VÍ DỤ #2: coi đã acknowledge là đã xác minh account.
if (purchase.isAcknowledged) {
    localPrefs.isPro = true
}

// PHẢN VÍ DỤ #3: client tự nhận userId bất kỳ.
// POST /billing/verify?userId=B&token=tok-P101

// PHẢN VÍ DỤ #4: WorkInfo.SUCCEEDED là điều kiện mở quyền.
// isPro = workInfo.state == WorkInfo.State.SUCCEEDED
~~~

- `purchase.isAcknowledged` **không thay thế** việc kiểm chủ tài khoản và entitlement hiện hành ở backend.
- Một `Boolean` trong DataStore/Room có thể là cache UI, không phải quyền mới do giao dịch vừa được xác minh.
- Không dùng `orderId` làm primary key, không bỏ qua `productId` và package, không grant `PENDING`.
- Không gọi `acknowledgePurchase()` trước khi giao entitlement hợp lệ chỉ để tránh refund.
- Không dùng `queryPurchasesAsync` để quyết định toàn bộ quyền subscription sau chargeback/expiry khi backend đã có trạng thái mới hơn.
- Không đánh dấu backend `VERIFIED` nếu Google API vừa timeout hoặc DB transaction chưa commit.
- Không bắt mọi exception rồi đánh dấu token `INVALID`; lỗi quyền service account phải đi vào vận hành, không được trách user.
- Không cấp hai lần consumable vì callback hoặc RTDN lặp.
- Không cho subscription `CANCELED` tự động hết hạn ngay nếu kỳ đã trả còn hiệu lực.
- Không cất service-account JSON, purchase token raw trong Android BuildConfig/WorkData/Logcat.

**Quy tắc tổng hợp:** **“Giao dịch được Play xác minh và quyền đã được backend commit” là hai điều kiện cần cùng có**. Thiết bị và WorkManager chỉ điều phối, không định nghĩa ai được hưởng quyền lợi.

## 24. Tài liệu chính thức và tổng kết

Các liên kết sau là nguồn kiểm tra API/contract khi phát triển và trước khi phát hành; **nên đối chiếu tài liệu mới nhất của Google Play** cho phiên bản Billing Library, Play Developer API, policy và thời hạn/nhóm sản phẩm đang sử dụng.

- [Android Developers — Integrate the Google Play Billing Library](https://developer.android.com/google/play/billing/integrate): `BillingClient`, Purchase callback, `queryPurchasesAsync`, xử lý PENDING và acknowledge.
- [Android Developers — Fight fraud and abuse](https://developer.android.com/google/play/billing/security): xác minh phía backend, purchaseToken uniqueness, eligibility và chống replay.
- [Android Developers — Getting ready for Play Billing](https://developer.android.com/google/play/billing/getting-ready): Play Console permissions, Developer API, RTDN.
- [Google Play Developer API — purchases.productsv2.getproductpurchasev2](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.productsv2/getproductpurchasev2): one-time purchase v2 status.
- [Google Play Developer API — ProductPurchaseV2](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.productsv2): `purchaseStateContext`, productLineItems, ack status.
- [Google Play Developer API — purchases.products.get](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.products/get): one-time product endpoint và các state v1.
- [Google Play Developer API — purchases.subscriptionsv2.get](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.subscriptionsv2/get): thuê bao v2 và lifecycle.
- [Google Play Developer API — SubscriptionPurchaseV2](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.subscriptionsv2): `subscriptionState`, `lineItems`, `linkedPurchaseToken`.
- [Android Developers — Subscription lifecycle](https://developer.android.com/google/play/billing/lifecycle/subscriptions): subscription cancel, pause, grace, hold, expire, RTDN.
- [Android Developers — About subscriptions](https://developer.android.com/google/play/billing/subscriptions): product, plan và cơ chế thuê bao.
- [Android Developers — Real-time developer notifications](https://developer.android.com/google/play/billing/rtdn-reference): event types, Pub/Sub, yêu cầu query Play API để lấy trạng thái đầy đủ.
- [Android Developers — Test your Billing integration](https://developer.android.com/google/play/billing/test): kiểm thử thanh toán và backend sync.
- [Android Developers — Test one-time products](https://developer.android.com/google/play/billing/test/one-time): license tester, pending, chargeback và acknowledge.
- [Android Developers — Set up billing tests](https://developer.android.com/google/play/billing/test/setup): license testers, Play Billing Lab và test tracks.
- [Google Play Billing Library release notes](https://developer.android.com/google/play/billing/release-notes): thay đổi API và yêu cầu version.
- [Android Developers — Android app architecture](https://developer.android.com/topic/architecture): ViewModel, UI/data layer và nguồn sự thật.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): Room/WorkManager, retry và data consistency.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): bền vững tác vụ nền và constraint.

**Tổng kết:** **Không cấp Pro từ `Purchase` trên Android** dù BillingClient báo `PURCHASED`. Hãy gửi token an toàn tới backend với session người dùng đã được xác thực. Backend gọi Google Play Developer API với package và quyền máy chủ, kiểm **product, trạng thái thanh toán, owner/account mapping, token duy nhất, refund/void và eligibility**. Chỉ sau khi **transaction purchase + entitlement + acknowledge-job commit** mới mở quyền; acknowledge/consume đúng loại sản phẩm, có retry và monitor deadline. Các lượt callback, RTDN, app reinstall và network retry phải **idempotent**, không làm grant lặp hoặc chuyển quyền sang tài khoản khác. Với subscription, cập nhật quyền theo lifecycle và `lineItems.expiryTime`, không dựa vào một Boolean. Room/Compose hiển thị entitlement đã được backend xác nhận, WorkManager chỉ chuyển token/retry offline, còn backend vẫn kiểm quyền khi thực thi tính năng Pro. Nhờ ranh giới này, Study Notes vừa xử lý giao dịch chắc chắn hơn vừa giữ được trải nghiệm offline mà không mở quyền lợi trước khi đã xác minh.





