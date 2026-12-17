# Khôi phục quyền lợi và xử lý thay đổi trạng thái mua

> **Chương:** Giao dịch mở rộng  
> **Module:** ANDROID_APPLICATION_DEVELOPMENT — phát triển ứng dụng Android bằng Kotlin và Jetpack Compose, quản lý màn hình qua ViewModel/Flow, lưu dữ liệu bằng Room, đồng bộ ngoại tuyến bằng WorkManager, kiểm thử trên thiết bị và phát hành qua Google Play.

Người dùng đã mua gói **NotePocket Pro** để mở khóa tìm kiếm nâng cao và đồng bộ nhiều thiết bị. Hôm sau họ cài lại ứng dụng. Nút “Mua Pro” lại xuất hiện dù Google Play đã ghi nhận giao dịch. Một người dùng khác đã hủy gia hạn thuê bao, nhưng ứng dụng lập tức khóa Pro, mặc dù chu kỳ đã trả phí **chưa kết thúc**. Người thứ ba bị từ chối thanh toán, sau đó sửa phương thức thanh toán trong Google Play; backend không cập nhật, nên quyền lợi không được khôi phục.

Ba sự cố này có chung gốc rễ: ứng dụng đang nhầm **sự kiện mua** với **trạng thái quyền lợi hiện tại**. Google Play Billing có thể phát callback trong khi ứng dụng đang chạy, nhưng callback không phải nguồn lịch sử đầy đủ, không thay thế việc kiểm tra trạng thái từ Google Play trên backend và không thay thế quy tắc ánh xạ giao dịch sang tài khoản của ứng dụng.

Bài học xây dựng quy trình:

```text
Google Play (purchase + lifecycle)
       ↙                                  ↘
BillingClient ở Android               RTDN ở backend
  - onPurchasesUpdated                   - Google Cloud Pub/Sub
  - queryPurchasesAsync                 - đồng bộ ngay cả khi app đóng
       ↘                                  ↙
      Backend xác minh qua Google Play Developer API
                ↓
      Ledger purchaseToken + quyền sở hữu tài khoản
                ↓
        Quyền lợi hiện tại (entitlement)
                ↓
     Room cache/StateFlow → Compose UI
```

Ứng dụng mẫu **NotePocket** có một sản phẩm không tiêu hao `pro_lifetime` và một thuê bao `notes_pro_monthly`. Nhiệm vụ của hệ thống là **khôi phục quyền lợi đúng người, đúng thời hạn, đúng trạng thái**, không cấp trùng, không khóa quá sớm và không giữ quyền sau khi đã bị thu hồi.

> **Độ mới của tài liệu:** Nội dung đối chiếu hướng dẫn Google Play Billing công khai tới **15/12/2026**. Bản Play Billing Library được tài liệu Android nêu tại thời điểm này là **9.2.1 (08/12/2026)**. API/chính sách và thời hạn hỗ trợ có thể thay đổi; trước khi đưa bản lên Google Play, đối chiếu lại [release notes](https://developer.android.com/google/play/billing/release-notes), [integration guide](https://developer.android.com/google/play/billing/integrate) và [lifecycle guide](https://developer.android.com/google/play/billing/lifecycle/subscriptions). Bài không tự tạo sản phẩm thật trên Play Console hay chạy giao dịch thật; những ID, server endpoint và tài khoản bên dưới là **giả định phục vụ học tập**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **giao dịch** (purchase), **sản phẩm** (product), **purchase token** và **quyền lợi** (entitlement).
2. Khôi phục quyền mua không tiêu hao và thuê bao khi người dùng **đổi thiết bị, cài lại ứng dụng, đổi mạng hoặc bỏ lỡ callback**.
3. Hiểu khác biệt giữa nút **“Khôi phục giao dịch đã mua”** và thao tác **“Restore” một thuê bao đã hủy nhưng chưa hết hạn**.
4. Dùng `PurchasesUpdatedListener` và `queryPurchasesAsync()` cho cả `INAPP`, `SUBS` theo mẫu Play Billing Library 9.
5. Phân loại `PENDING`, `PURCHASED`, lỗi truy vấn, giao dịch không còn trong danh sách và quyền sử dụng được backend xác minh.
6. Thiết kế backend dùng **Google Play Developer API**, ledger purchase token và cơ chế **idempotent fulfillment**.
7. Xử lý đúng **acknowledgement**, **consume** và quy tắc ba ngày sau khi giao dịch hoàn tất.
8. Giải thích trạng thái thuê bao: **ACTIVE**, **CANCELED**, **IN_GRACE_PERIOD**, **ON_HOLD**, **PAUSED**, **EXPIRED** và trường hợp khôi phục/đổi gói.
9. Dùng **Real-time Developer Notifications (RTDN)** để cập nhật ngay cả khi app tắt, nhưng vẫn truy vấn Google Play làm nguồn trạng thái mới nhất.
10. Không cấp quyền Pro của tài khoản A cho tài khoản B chỉ vì hai người dùng chung một thiết bị.
11. Thiết kế Room/StateFlow/Compose thể hiện **đang xác minh**, **đã kích hoạt**, **chờ thanh toán**, **tạm gián đoạn** và **cần đăng nhập lại**.
12. Kiểm thử callback trùng, RTDN trễ/sai thứ tự, account hold → recovered, token thay mới, refund, offline và process death.

## 1. Bốn khái niệm không được gộp làm một

| Khái niệm | Ví dụ | Tính chất |
| --- | --- | --- |
| **Product ID** | `pro_lifetime`, `notes_pro_monthly` | Định danh món hàng/thuê bao trong cấu hình Google Play; **không chứng minh** người dùng đã mua. |
| **Purchase token** | `token-T1` (mã giả, không phải token thật) | Định danh duy nhất của một purchase instance. Dùng để **xác minh và chống xử lý trùng** trên backend; có thể thay khi tạo giao dịch mới/đổi gói. |
| **Purchase state** | `PENDING`, `PURCHASED` | Tình trạng thanh toán trên client; không phản ánh mọi nhánh vòng đời thuê bao. |
| **Entitlement** | `hasPro=true` cho `appUserId=A` tới một thời điểm nhất định | Quyền ứng dụng cho phép sử dụng tính năng, phải tính từ trạng thái **đã xác minh** cùng chính sách sản phẩm. |

Một người có thể có nhiều purchase token theo thời gian nhưng **chỉ một quyền Pro** tại một thời điểm. Ngược lại, một token có thể đã xuất hiện trong callback nhưng chưa được xác minh, hoặc đã bị refund/thu hồi; **không được vì có token mà cấp quyền vĩnh viễn**.

### 1.1. Ba loại sản phẩm phổ biến

| Loại | Ví dụ | Cách khôi phục/xử lý |
| --- | --- | --- |
| **One-time non-consumable** | Mua `pro_lifetime` một lần. | Truy vấn `INAPP` còn sở hữu; backend xác minh và duy trì quyền lâu dài cho tới khi bị revoke/refund theo chính sách. **Acknowledge** nếu cần, không consume. |
| **One-time consumable** | Mua `10_export_credits`. | Backend ghi cộng số lượt **đúng một lần mỗi purchase token**, sau đó **consume** để mua tiếp. Không dựa vào danh sách sở hữu hiện thời để cộng lại số lượt đã tiêu. |
| **Subscription** | `notes_pro_monthly` tự gia hạn hoặc prepaid. | Entitlement phụ thuộc trạng thái và thời hạn của từng line item/gói; xử lý grace/hold/pause/canceled/expired/plan change. Mỗi **purchase token mới** cần xử lý và acknowledge khi thích hợp; renew thông thường không cần acknowledge lại. |

**Một sản phẩm không tiêu hao** khác **gói thuê bao**: `pro_lifetime` không có kỳ hạn hàng tháng, nhưng vẫn có thể bị hoàn tiền hoặc thu hồi. **Consumable** lại khác cả hai: quyền đã giao có thể trở thành credit nội bộ và tiếp tục tồn tại sau khi purchase được consume; không thể “khôi phục số credit chưa dùng” chỉ từ `queryPurchasesAsync`.

### 1.2. Hai nghĩa khác nhau của từ “khôi phục”

1. **Restore purchases / khôi phục quyền lợi:** Người dùng đã sở hữu một giao dịch hợp lệ. App tìm lại chứng cứ (query Play, backend ledger), xác minh và cấp lại quyền trong UI **không thu tiền lần nữa**. Phù hợp sau cài lại/đổi thiết bị/đăng nhập lại.
2. **Restore canceled subscription / hủy rồi khôi phục gia hạn:** Người dùng đã hủy tự động gia hạn nhưng thuê bao **chưa hết hạn**; họ có thể “restore” để bật lại gia hạn thông qua Google Play. Trên Billing Library **9.2.1+** có luồng **subscription management actions** cho những thuê bao đủ điều kiện. Nếu thuê bao đã **EXPIRED**, thường phải mua lại, không thể dùng hành động “restore” ấy để đảo ngược một kỳ đã kết thúc.

Nút giao diện **“Khôi phục giao dịch đã mua”** trong ứng dụng nên làm **reconcile/query**, không tự gọi `launchBillingFlow()` tạo giao dịch mới. Nút **“Quản lý gia hạn”** có thể mở Play-managed subscription management, tùy API/thiết bị/gói được hỗ trợ.

## 2. Vì sao callback mua thành công không đủ để khôi phục quyền?

`PurchasesUpdatedListener` nhận giao dịch khi một luồng mua hoàn thành hoặc cập nhật **trong lúc ứng dụng có kết nối Billing**. Nhưng trong thực tế:

- Google Play xác nhận giao dịch rồi điện thoại **mất mạng** trước khi app nhận callback.
- Người dùng hoàn tất thanh toán `PENDING` khi **ứng dụng đã tắt**.
- Mua hoặc đổi gói trên **thiết bị khác**.
- Người dùng đổi máy, cài lại ứng dụng khiến biến `remember { hasPro = true }` mất.
- Người dùng nhận promo/reward từ Google Play ngoài nút mua trong ứng dụng.
- Subscription vào **account hold**, khôi phục, hết hạn, bị refund khi app không chạy.
- Ứng dụng đang mở nhưng Play Billing connection bị ngắt hoặc callback có danh sách null/rỗng.

Do đó:

**Mỗi lần kết nối Billing thành công, và khi app quay lại foreground theo chính sách, hãy truy vấn giao dịch hiện có bằng `queryPurchasesAsync()`.** Sau đó gửi những purchase token cần đối soát về backend. Backend còn phải tự nhận **RTDN** và kiểm tra Google Play khi có thay đổi quan trọng. <https://developer.android.com/google/play/billing/integrate>

### 2.1. Ba đường phát hiện cùng đi vào một processor

```mermaid
flowchart TD
    A["PurchasesUpdatedListener"] --> P["Purchase processor"]
    B["queryPurchasesAsync: INAPP + SUBS"] --> P
    C["RTDN trên backend"] --> V["Google Play Developer API"]
    P --> S["Backend: verify token + app user"]
    S --> V
    V --> L["Purchase ledger"]
    L --> E["Entitlement theo user"]
    E --> UI["Room cache / StateFlow / Compose"]
```

Không viết ba nhánh “cấp Pro” độc lập trong listener, query và RTDN. Cả ba nên đi vào **một pipeline idempotent**: cùng token và trạng thái xác minh sẽ tạo ra **cùng kết quả quyền lợi**. Dùng `purchaseToken` làm khóa nghiệp vụ, không dùng `orderId` làm khóa duy nhất: không phải mọi loại giao dịch/reward đều có order ID.

### 2.2. Không đánh dấu hết Pro vì query lỗi hoặc trả danh sách trống tạm thời

Một lỗi `SERVICE_UNAVAILABLE`/`SERVICE_DISCONNECTED` là **không xác định**, không phải bằng chứng giao dịch bị refund. Thậm chí một truy vấn thành công trả rỗng cũng cần xét phạm vi:

- Query `INAPP` chỉ trả các one-time purchase thuộc phạm vi truy vấn còn sở hữu/chưa consume; **không trả lịch sử consumable đã consume**.
- Query `SUBS` có hành vi khác nhau với subscription bị suspended; cần đặt `includeSuspendedSubscriptions(true)` nếu muốn nhìn rõ một số trạng thái đang tạm gián đoạn, và phải xác minh server trước khi cấp quyền.
- Cross-sell purchase thuộc một **owning app** khác có thể không xuất hiện trong query của hosting app.
- Play account trên thiết bị có thể khác app account đang đăng nhập; quyền cần gắn với **chủ sở hữu đúng**.

Vì vậy client không thực hiện `if (purchases.isEmpty()) hasPro=false` như một quy tắc tuyệt đối. Backend dùng trạng thái và thời hạn đã xác minh, nguồn RTDN/Play API, chính sách cache và TTL; UI thể hiện **đang kiểm tra** nếu chưa có dữ liệu đáng tin.

## 3. Android: quan sát purchase và truy vấn lại khi foreground

Đối với một ứng dụng mới, thư viện **Play Billing Library 9.2.1** phù hợp với tài liệu cập nhật ngày 15/12/2026. Gradle mẫu:

```kotlin
// app/build.gradle.kts — mẫu cho project dùng Kotlin DSL.
dependencies {
    implementation("com.android.billingclient:billing:9.2.1")
    // Chỉ thêm billing-ktx cùng phiên bản nếu dùng
    // các extension suspend của thư viện này:
    // implementation("com.android.billingclient:billing-ktx:9.2.1")
}
```

Đây là ví dụ **không chạy Gradle trong bài học**. Trước khi phát hành phải kiểm tra version chính thức được phép sử dụng tại thời điểm upload, [release notes](https://developer.android.com/google/play/billing/release-notes) và [migration guide PBL 9](https://developer.android.com/google/play/billing/migrate-gpblv9). Từ PBL 9, nhiều API cũ như `queryPurchaseHistoryAsync` hoặc `enablePendingPurchases()` **không tham số** đã bị loại; không copy ví dụ `SkuDetails` cũ rồi kỳ vọng chạy.

### 3.1. Data class chỉ dùng để báo có chứng cứ mua cho backend

```kotlin
// billing/PlayPurchaseSignal.kt
data class PlayPurchaseSignal(
    val purchaseToken: String,
    val productIds: List<String>,
    val productType: String,
    val purchaseState: Int,
    val acknowledgedOnClient: Boolean
)

interface PurchaseSignalSender {
    // POST có auth bằng app session hiện hành.
    // Backend mới xác minh trạng thái thực qua Google.
    suspend fun submit(signal: PlayPurchaseSignal)
}
```

`purchaseToken` là dữ liệu nhạy cảm của luồng giao dịch. Không ghi raw token vào Logcat/Crashlytics/analytics; không nhét token vào `Intent` exported hoặc query parameter URL public. Có thể gửi token qua HTTPS trong authenticated request tới **backend do app kiểm soát**. Hãy tránh lưu token raw trong Room nếu không có lý do rõ ràng và biện pháp phù hợp.

### 3.2. Billing client nhận sự kiện và đối soát cả INAPP lẫn SUBS

```kotlin
// billing/PlayPurchaseObserver.kt
import android.content.Context
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.BillingClientStateListener
import com.android.billingclient.api.BillingResult
import com.android.billingclient.api.PendingPurchasesParams
import com.android.billingclient.api.Purchase
import com.android.billingclient.api.PurchasesUpdatedListener
import com.android.billingclient.api.QueryPurchasesParams
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch

class PlayPurchaseObserver(
    context: Context,
    private val appScope: CoroutineScope,
    private val sender: PurchaseSignalSender,
    private val onBillingError: (Int) -> Unit
) {
    private val listener =
        PurchasesUpdatedListener { result, purchases ->
            when (result.responseCode) {
                BillingClient.BillingResponseCode.OK -> {
                    if (purchases.isNullOrEmpty()) {
                        // Callback không chứa snapshot đầy đủ.
                        refreshIfReady()
                    } else {
                        purchases.forEach { onPurchase(it) }
                    }
                }
                BillingClient.BillingResponseCode.USER_CANCELED -> {
                    // Người dùng đóng purchase dialog.
                    // KHÔNG xóa quyền Pro đang sở hữu.
                }
                else -> onBillingError(result.responseCode)
            }
        }

    private val billingClient =
        BillingClient.newBuilder(context.applicationContext)
            .setListener(listener)
            .enablePendingPurchases(
                PendingPurchasesParams.newBuilder()
                    .enableOneTimeProducts()
                    // Nếu hỗ trợ prepaid plans có pending:
                    // .enablePrepaidPlans()
                    .build()
            )
            .enableAutoServiceReconnection()
            .build()

    // Các phương thức lifecycle bên dưới được gọi
    // tuần tự từ main thread / app coordinator.
    private var connecting = false

    fun onAppForeground() {
        if (billingClient.isReady) {
            refreshIfReady()
            return
        }
        if (connecting) return
        connecting = true

        billingClient.startConnection(
            object : BillingClientStateListener {
                override fun onBillingSetupFinished(
                    result: BillingResult
                ) {
                    connecting = false
                    if (result.responseCode ==
                        BillingClient.BillingResponseCode.OK
                    ) {
                        refreshIfReady()
                    } else {
                        onBillingError(result.responseCode)
                    }
                }

                override fun onBillingServiceDisconnected() {
                    connecting = false
                    // Auto reconnection chạy ở các API call sau.
                    // Không tự startConnection() đệ quy ở đây.
                }
            }
        )
    }

    private fun refreshIfReady() {
        if (!billingClient.isReady) return
        queryType(BillingClient.ProductType.INAPP)
        queryType(BillingClient.ProductType.SUBS)
    }

    private fun queryType(productType: String) {
        val builder = QueryPurchasesParams.newBuilder()
            .setProductType(productType)

        if (productType == BillingClient.ProductType.SUBS) {
            // Chỉ là bằng chứng để backend đối soát,
            // không phải lý do cấp quyền cho ON_HOLD.
            builder.includeSuspendedSubscriptions(true)
        }

        billingClient.queryPurchasesAsync(builder.build()) {
                result, purchases ->
            if (result.responseCode ==
                BillingClient.BillingResponseCode.OK
            ) {
                purchases.forEach { purchase ->
                    onPurchase(purchase, productType)
                }
            } else {
                onBillingError(result.responseCode)
                // Lỗi query không đồng nghĩa "không sở hữu".
            }
        }
    }

    private fun onPurchase(
        purchase: Purchase,
        type: String = "UNKNOWN"
    ) {
        val signal = PlayPurchaseSignal(
            purchaseToken = purchase.purchaseToken,
            // PBL 9.2.1: API per-item, không dùng API cũ
            // getProducts()/isAutoRenewing() đã deprecated.
            productIds = purchase.productsList.map {
                it.productId
            },
            productType = type,
            purchaseState = purchase.purchaseState,
            acknowledgedOnClient = purchase.isAcknowledged
        )

        appScope.launch {
            // Repository gửi lên backend có auth, retry
            // an toàn nếu mạng gián đoạn; chỉ backend grant.
            sender.submit(signal)
        }
    }

    fun close() {
        billingClient.endConnection()
    }
}
```

**Giới hạn của khung mã:** `onPurchasesUpdated` không tự mang product type một cách đáng tin cho mọi trường hợp; ở ví dụ, `type = "UNKNOWN"` khiến **backend phải tự phân loại/xác minh token** và product IDs, không được tin type từ client. App thực có thể lưu dữ kiện loại product lúc phát billing flow để tối ưu truy vấn, nhưng không lấy nó làm chứng cứ bảo mật.

Khung này giả định callback lifecycle được điều phối trên main thread theo một coordinator app-scoped. `appScope` là coroutine scope do Application/DI quản lý, **không** tự tạo scope mới cho mỗi Activity; `sender.submit` phải có error/retry handling. Không nên để exception HTTP không bắt trong một `launch`: production cần `try/catch CancellationException` và ghi job đối soát bền vững (nếu cần) vào Room/outbox. Thư viện có thể trả cùng token qua callback, query và RTDN, nên backend bắt buộc **idempotent**.

### 3.3. Khi nào gọi onAppForeground?

Có thể dùng `Application.ActivityLifecycleCallbacks` hoặc app lifecycle observer để gọi một cách có kiểm soát khi ứng dụng quay lại foreground. Không cần mở một `BillingClient` mới mỗi recomposition của Compose hay tạo hai listener trong hai Activity. Khi app đóng hoặc coordinator kết thúc theo vòng đời, gọi `endConnection()`.

```kotlin
// Pseudocode wiring, không phải callback lifecycle hoàn chỉnh.
class BillingForegroundCoordinator(
    private val observer: PlayPurchaseObserver
) {
    fun onForeground() = observer.onAppForeground()
    fun onRelease() = observer.close()
}
```

Một điểm quan trọng: `queryPurchasesAsync` có thể trả **subscription đang suspended** nếu bật option tương ứng; **đừng cấp Pro cho mọi phần tử được trả**. Gửi token về backend và áp state/expiry đã xác minh.

### 3.4. Phân loại purchaseState trên client

| State/callback | Điều app nên làm | Điều app không được làm |
| --- | --- | --- |
| `PurchaseState.PENDING` | Hiện “Chờ thanh toán”, gửi tín hiệu có kiểm soát về backend nếu cần, đối soát lại khi foreground/RTDN. | **Không** cấp quyền, **không** acknowledge/consume. |
| `PurchaseState.PURCHASED` | Gửi token về backend xác minh, chờ entitlement được xác nhận, xử lý ack/consume theo loại product. | Không đặt `hasPro=true` chỉ vì client nói PURCHASED. |
| `USER_CANCELED` từ launch flow | Đóng progress, có thể giữ nguyên quyền cũ. | Không hủy một subscription đã mua hoặc xóa cache Pro cũ. |
| `SERVICE_DISCONNECTED`/`SERVICE_UNAVAILABLE` | Retry/reconnect có backoff, giữ trạng thái kiểm tra thất bại. | Không biến lỗi thành bằng chứng revoke. |
| Query trả rỗng | Ghi nhận snapshot hiện tại trong đúng phạm vi, yêu cầu backend reconcile nếu cần. | Không suy “mọi quyền lợi của user đều bằng 0”. |

**Thời hạn acknowledge:** Google Play yêu cầu acknowledge **sau khi giao dịch được hoàn tất và quyền đã được cấp**. Với giao dịch `PENDING`, bộ đếm ba ngày **chỉ bắt đầu khi chuyển sang `PURCHASED`**. Giao dịch `PENDING` thất bại/hết hạn không bao giờ được cấp entitlement. Các prepaid subscription plan có thể hỗ trợ pending transaction khi thư viện/cấu hình cho phép; không nói “subscription không bao giờ pending”. <https://developer.android.com/google/play/billing/integrate>

## 4. Backend: xác minh bằng Google Play rồi mới cấp quyền

Backend là **nguồn quyết định entitlement** của ứng dụng có tài khoản và tính năng Pro dùng trên nhiều thiết bị. Client gửi token, nhưng **không được tự xác nhận token là hợp lệ** hay tự quyết định người nhận.

### 4.1. Quy trình xử lý một purchase token

```mermaid
sequenceDiagram
    participant UI as Android / BillingClient
    participant APP as Backend ứng dụng
    participant PLAY as Google Play Developer API
    participant DB as Purchase ledger / Entitlements

    UI->>APP: POST /billing/purchases/reconcile (token, auth)
    APP->>PLAY: productsv2.getproductpurchasev2 hoặc subscriptionsv2.get
    PLAY-->>APP: Trạng thái mới nhất + product/package/account
    APP->>APP: Xác minh product, package, owner, eligibility
    alt PURCHASED và được xác minh
      APP->>DB: Transaction: ghi token, grant/update entitlement
      DB-->>APP: Commit
      APP->>PLAY: Acknowledge hoặc consume nếu cần
      PLAY-->>APP: ACK/consume result
      APP-->>UI: EntitlementSnapshot mới
    else PENDING hoặc lỗi xác minh
      APP-->>UI: Pending / verifying / rejected
    end
```

**Các bước bảo vệ bắt buộc:**

1. Endpoint nhận request **đã xác thực tài khoản ứng dụng**; lấy `appUserId` từ session, không tin user ID trong JSON body.
2. Lấy purchase token và **phân loại product type từ metadata đã xác thực**, không tin `productType="SUBS"` do client tự điền.
3. Với one-time products, dùng **`purchases.productsv2.getproductpurchasev2`** (hoặc endpoint phù hợp theo tài liệu tại thời điểm triển khai). Với subscription, dùng **`purchases.subscriptionsv2.get`** để nhận `subscriptionState`, line items và expiry. Các API này chạy **trên server** với quyền truy cập Google Play Developer API, **không** nhúng service-account secret vào APK.
4. Kiểm tra `packageName`, product ID(s), trạng thái thanh toán, token chưa gắn trái phép với user khác, tính hợp lệ của `obfuscatedAccountId`/external identifiers nếu có, các điều kiện eligibility/fraud và quota cần thiết.
5. Lưu **purchase ledger** theo token với constraint unique. Khi đã xử lý token, đồng bộ lại trạng thái nhưng **không grant thưởng/credit lần hai**.
6. Trong database transaction, cập nhật **entitlement** theo source token, thời hạn và policy; kết quả lần sau phải idempotent. Với subscription thay gói, xử lý linked token trong cùng logic ownership.
7. Sau khi **đã cấp quyền** và ledger commit, acknowledge (không tiêu hao/thuê bao) hoặc consume (consumable) nếu cần. Với backend, nên lưu **acknowledgement job** bền vững để retry khi Google API tạm lỗi.
8. Trả `EntitlementSnapshot` đã xác minh về client. UI chỉ hiển thị quyền tương ứng với **app user đang active**.

Không gửi `orderId` làm khóa ledger duy nhất. Google Play công bố `purchaseToken` là định danh thích hợp cho dedup và một số giao dịch/reward **không có `orderId`**. <https://developer.android.com/google/play/billing/security>

### 4.2. Mô hình ledger tối thiểu

Một thiết kế dữ liệu backend (pseudocode SQL, không phải schema sẵn của dự án):

```sql
CREATE TABLE play_purchases (
    token_hash           VARCHAR(128) PRIMARY KEY,
    token_ciphertext     BYTEA NOT NULL,
    app_user_id          VARCHAR(128) NOT NULL,
    product_kind         VARCHAR(24) NOT NULL,
    product_ids_json     TEXT NOT NULL,
    verified_state       VARCHAR(64) NOT NULL,
    entitlement_until    TIMESTAMP NULL,
    linked_token_hash    VARCHAR(128) NULL,
    acknowledged         BOOLEAN NOT NULL DEFAULT FALSE,
    last_verified_at     TIMESTAMP NOT NULL
);

CREATE TABLE user_entitlements (
    app_user_id          VARCHAR(128) NOT NULL,
    entitlement_key      VARCHAR(64) NOT NULL,
    source_token_hash    VARCHAR(128) NOT NULL,
    active               BOOLEAN NOT NULL,
    valid_until          TIMESTAMP NULL,
    PRIMARY KEY (app_user_id, entitlement_key, source_token_hash)
);

CREATE TABLE consumable_grants (
    token_hash           VARCHAR(128) PRIMARY KEY,
    app_user_id          VARCHAR(128) NOT NULL,
    granted_units        INTEGER NOT NULL,
    created_at           TIMESTAMP NOT NULL
);
```

Ở đây `token_hash` là khóa lập chỉ mục nhất quán (ví dụ HMAC hoặc hash với chính sách bảo vệ phù hợp), còn token nguyên bản cần được mã hóa khi lưu nếu backend cần gọi Google Play sau đó. `BYTEA` là cú pháp PostgreSQL minh họa; kiểu thực tế tùy DB. Không log token raw; không lưu token trong analytics. `user_entitlements` được định danh theo **user và nguồn entitlement**, để một revoked token không vô tình xóa quyền Pro từ **một purchase khác vẫn hợp lệ**.

Với thuê bao nhiều line items, offer/base plans và các sự kiện nâng/hạ gói, bảng thực tế phải lưu thêm item-level expiry, replacement mode, thời gian hiệu lực và quan hệ token. Đây là **mẫu khái niệm** giúp hiểu idempotency, không phải schema production đã xử lý mọi subscription feature mới của Billing 9.

### 4.3. Pseudocode backend xử lý idempotent

```text
reconcilePurchase(authenticatedUser, purchaseToken):
  if purchaseToken empty:
      return INVALID_REQUEST

  playRecord = GooglePlayDeveloperAPI.verify(purchaseToken)
  if Play API unavailable:
      return VERIFY_RETRY_LATER
  if packageName/productId outside our allowlist:
      return INVALID_PURCHASE

  owner = resolveVerifiedOwner(
      authenticatedUser, playRecord.externalAccountIdentifiers,
      existingTokenOwner
  )
  if owner conflicting or unresolved:
      return OWNERSHIP_REVIEW_REQUIRED

  begin database transaction
    existing = lockPurchaseRow(purchaseToken)

    if playRecord has pending payment:
        upsertPurchase(state=PENDING)
        // Do not grant and do not ACK/consume.
    else if Play says purchased and eligible:
        upsertPurchase(state=VERIFIED)
        applyEntitlementState(owner, token, Play state + expiry)
        if consumable and not previously granted(token):
            insertUniqueGrant(token, creditUnits)
            creditBalance(owner) += creditUnits
        if new linkedPurchaseToken:
            retireReplacedTokenFromItsPreviousEntitlement()
        enqueueAckOrConsumeIfNeeded(token)
    else:
        upsertPurchase(state=REVOKED/EXPIRED/etc)
        removeOrSuspendOnlyThisTokenEntitlement()
  commit transaction

  after commit:
    processAckOrConsumeFromDurableQueue()
    return serverEntitlementSnapshot(owner)
```

**Đặc biệt:** server phải trả các quyết định có căn cứ theo **Google Play API mới nhất**. Một request client gửi purchase token cũ sau khi đã refund không được ghi đè bản record backend mới hơn chỉ vì nó đến muộn. Trạng thái cập nhật và quyền nên được tính **dựa vào kết quả Play API tại lúc reconcile** hoặc cơ chế versioning/order bảo vệ.

### 4.4. Nếu token đã gắn với tài khoản A rồi người B đăng nhập?

Giả sử thiết bị có cùng Google Play account, nhưng NotePocket hỗ trợ **nhiều app account**:

```text
Google Play purchaseToken = token-T1
Backend ledger: token-T1 thuộc appUserId = A
B đăng nhập trên cùng thiết bị
queryPurchasesAsync() vẫn có thể nhìn thấy token-T1
```

**Tuyệt đối không** viết:

```kotlin
// SAI: thấy purchase trên thiết bị là cấp Pro cho
// bất kỳ app account đang đăng nhập.
if (purchase.purchaseState == Purchase.PurchaseState.PURCHASED) {
    currentUser.hasPro = true
}
```

Backend phải kiểm tra `purchaseToken` đã liên kết với **A**. B không tự nhiên sở hữu Pro chỉ vì dùng chung thiết bị; cần quy trình account recovery/transfer riêng nếu sản phẩm hợp lệ cho phép, có xác minh và audit. Nếu giao dịch mua **ngoài app** không có obfuscated account ID, sản phẩm có thể yêu cầu người dùng **chọn/đăng nhập tài khoản muốn nhận quyền**; không mặc định gán token cho tài khoản đăng nhập đầu tiên sau cài lại mà không xét risk/điều khoản.

### 4.5. Không nhầm “verify thất bại” với “bị refund”

Khi backend không kết nối được Google Play API (timeout, 429, 503), nên trả `VERIFY_RETRY_LATER` và giữ trạng thái **chưa biết**, không quyết định người dùng gian lận và không xóa Pro ngay. Ngược lại, nếu Google xác nhận giao dịch **bị revoked/refunded/expired**, backend phải cập nhật quyền tương ứng.

Nếu xác minh/kiểm tra gian lận **thật sự thất bại** và sản phẩm không thể fulfill hợp lệ, hướng dẫn Play khuyến nghị không cấp quyền, không acknowledge/consume sai; thực hiện **refund + revoke rõ ràng qua Developer API khi phù hợp**, không cố đợi ba ngày cho giao dịch tự bị hoàn tiền. <https://developer.android.com/google/play/billing/security>

## 5. Acknowledge, consume và quy tắc không cấp trùng

Google Play phân biệt **“đã nhận tiền thành công”** với **“nhà phát triển đã giao quyền lợi”**. Acknowledgement thông báo app đã xử lý/giao hàng, không phải nơi tạo quyền Pro.

| Trường hợp | Cấp quyền khi nào? | Thao tác sau giao quyền | Có cho mua lại cùng product? |
| --- | --- | --- | --- |
| `PENDING` một lần | **Chưa cấp.** | Không ack, không consume. | Đợi kết quả thanh toán/hủy. |
| `PURCHASED` non-consumable | Sau xác minh và gắn user hợp lệ. | **Acknowledge** nếu chưa ack. | Thường không, khi đang sở hữu. |
| `PURCHASED` consumable | Sau xác minh và credit grant **đúng một lần/token**. | **Consume** (cũng đáp ứng yêu cầu ack). | Có, sau khi consume hợp lệ. |
| `PURCHASED` subscription token mới | Sau xác minh trạng thái/line items phù hợp. | **Acknowledge token mới** nếu cần. | Hành vi mua lại/đổi gói phụ thuộc plan và trạng thái. |
| Subscription **renewal** thông thường | Cập nhật expiry/state khi Google xác minh renew. | **Không acknowledge lại chỉ vì renew** nếu không có token mua mới cần ack. | Theo cấu hình gói. |
| Refund/revoked | Không giữ quyền đã bị vô hiệu. | Reconcile ledger/entitlement, xử lý theo policy. | Tùy trạng thái Play/sản phẩm. |

Google Play quy định **tối đa ba ngày** để acknowledge giao dịch mới đã hoàn tất, nếu không giao dịch có thể tự hoàn tiền và quyền bị thu hồi. Với `PENDING`, thời gian ba ngày chỉ bắt đầu **sau khi chuyển `PURCHASED`**. Đừng chờ người dùng mở lại ứng dụng để ack nếu backend đã xác minh được qua RTDN; vì app có thể không mở trong ba ngày. <https://developer.android.com/google/play/billing/integrate>

### 5.1. Thứ tự an toàn khi server có thể chết giữa hai bước

```text
Play confirms PURCHASED
        ↓
Backend verifies + checks owner
        ↓
Database transaction:
    - entitlement grant/update
    - ledger token
    - enqueue ack/consume job
        ↓
Commit thành công
        ↓
Backend gọi Google Play acknowledge/consume
        ↓
Đánh dấu ack job hoàn tất; retry nếu mạng lỗi
```

- **Crash trước DB commit:** không có grant; retry cùng token có thể xử lý lại.
- **Crash sau DB commit, trước ack:** quyền đã có, ack job còn để retry; **không grant lại**.
- **Crash sau Play ack, trước khi lưu “ack done”:** lần retry cần truy vấn/check trạng thái đã ack/consume, không tạo thêm credit.
- **Crash sau consume, trước khi app hiện UI:** consumable đã không còn trong query sở hữu; **ledger backend** vẫn giữ credit đã giao và khôi phục đúng số dư khi đăng nhập.

Với app hoàn toàn không có backend, BillingClient có API `acknowledgePurchase()`/`consumeAsync()`; nhưng sản phẩm có đồng bộ nhiều thiết bị và tài khoản như NotePocket nên **ưu tiên xử lý server** để giảm gian lận, tránh mất acknowledgement và giữ ledger bền vững.

### 5.2. Những hiểu nhầm về acknowledgement

- **Acknowledge không phải “grant Pro”:** phải xác minh/gắn chủ sở hữu/fulfill trước.
- **Consume không phải “refund”:** nó đánh dấu consumable đã được xử lý để sản phẩm có thể được mua lại, không hủy entitlement credit đã giao.
- **Một token không thể cấp credit lần nữa sau mỗi lần app khởi động:** dùng constraint unique theo token.
- **Renew không tạo “một lần mua non-consumable mới”:** cập nhật thuê bao; chỉ ack nếu token mới cần được acknowledge.
- **`isAcknowledged() == true` không chứng minh quyền còn hiệu lực:** token có thể bị refunded/expired/superseded. Backend vẫn cần Google state mới nhất.

## 6. Vòng đời thuê bao: hủy gia hạn không giống hết quyền sử dụng

Với subscription, `Purchase.PurchaseState.PURCHASED` trên client **không đủ** để biết người dùng còn Pro hay không. Backend phải dùng trạng thái **`purchases.subscriptionsv2.get`** và expiry theo **line item**. Chẳng hạn một subscription có thể **đã CANCELED** nhưng người dùng vẫn được sử dụng tới cuối kỳ trả phí. Mặt khác, khi đã vào **ON_HOLD**, app nên khóa quyền thuê bao cho tới khi người dùng khắc phục thanh toán, mặc dù purchase token cũ có thể vẫn tồn tại. <https://developer.android.com/google/play/billing/lifecycle/subscriptions>

### 6.1. Bảng entitlement theo trạng thái backend

| `subscriptionState` / tình huống | Có cấp Pro? | Hành động backend và UI |
| --- | --- | --- |
| `SUBSCRIPTION_STATE_PENDING` cho giao dịch mới | **Không**, cho tới khi giao dịch hoàn tất. | Hiển thị “Chờ thanh toán”; không ack, không grant mới. |
| `SUBSCRIPTION_STATE_ACTIVE` | **Có**, nếu line items, thời hạn và owner xác minh hợp lệ. | Cấp/tiếp tục Pro, lưu expiry và cập nhật ở renewal/RTDN. |
| `SUBSCRIPTION_STATE_IN_GRACE_PERIOD` | **Có**, trong grace hợp lệ. | Giữ quyền, thông báo nhẹ nhàng để cập nhật phương thức thanh toán. |
| `SUBSCRIPTION_STATE_ON_HOLD` | **Không** cho quyền của thuê bao này. | Ngừng entitlement thuê bao, hướng dẫn sửa thanh toán; không xóa dữ liệu ghi chú. |
| `SUBSCRIPTION_STATE_PAUSED` | **Không** trong giai đoạn pause đã có hiệu lực. | Giữ dữ liệu, chờ resume theo Google Play. |
| `SUBSCRIPTION_STATE_CANCELED` (hết hạn **chưa đến**) | **Có** tới `expiryTime` còn hiệu lực theo Google. | Đánh dấu không gia hạn, nhưng **không khóa Pro ngay**. |
| `SUBSCRIPTION_STATE_CANCELED` (expiry đã qua) | **Không**. | Không để một trạng thái CANCELED kéo dài vô hạn quyền sử dụng. |
| `SUBSCRIPTION_STATE_EXPIRED` | **Không**. | Thu hồi entitlement thuê bao, giữ dữ liệu local nếu chính sách sản phẩm cho phép. |
| `SUBSCRIPTION_STATE_PENDING_PURCHASE_EXPIRED` | **Không** cho giao dịch pending đã hết hạn. | Không coi payment pending là giao dịch hoàn tất. |

**Nguồn sự thật là kết quả API mới nhất và quy tắc cụ thể của gói.** Subscription nhiều line items, installment/deferred replacement, prepaid top-up hoặc entitlement khác có thể làm quyết định thực tế phức tạp hơn một cột state. Bảng là quy tắc nền để hiểu trạng thái đơn giản; không bỏ qua line-item expiry và chuyển gói.

### 6.2. Canceled: vẫn giữ Pro đến thời điểm đã trả tiền

Ví dụ giả định:

```text
2026-12-15  Người A mua notes_pro_monthly.
2027-01-15  Thời điểm hết kỳ đã trả phí.
2026-12-20  A tắt tự động gia hạn trên Google Play.

Ngay sau 2026-12-20:
  subscriptionState = CANCELED
  expiryTime = 2027-01-15 (còn tương lai)
  => A vẫn được dùng Pro cho tới hết quyền hiện có.

Khi đã hết hiệu lực và Play xác nhận expired:
  => Thu hồi entitlement của subscription.
```

Đừng xử lý RTDN `SUBSCRIPTION_CANCELED` bằng lệnh `UPDATE user_entitlements SET active = false` không xét expiry. Google Play có nhiều lý do cancellation; nếu subscription CANCELED vì account hold với expiry đã qua, khi đó quyền phải ngừng **ngay** theo kết quả API.

### 6.3. Grace period: thanh toán lỗi nhưng quyền vẫn hoạt động

Khi Google Play chưa thu được tiền gia hạn, một subscription auto-renewing có thể vào **grace period** và Google tiếp tục thử thanh toán. Trong thời gian grace, người dùng **vẫn giữ quyền**. Backend lắng nghe `SUBSCRIPTION_IN_GRACE_PERIOD` và query `subscriptionsv2.get`. Ứng dụng nên giúp người dùng sửa phương thức thanh toán qua Google Play, không tự “mua lại” để chữa lỗi.

Có thể có giai đoạn **silent grace** (ví dụ Google vẫn thể hiện ACTIVE trong thời gian retry ban đầu), nên không phải mọi lỗi thanh toán đều phát một thông báo grace ngay. Không dùng “đã quá giờ expiry cũ trong local cache” như bằng chứng duy nhất để khóa Pro nếu backend/Play vừa kéo dài entitlement trong grace.

### 6.4. Account hold: tạm khóa và khôi phục khi thanh toán thành công

Hết grace mà thanh toán vẫn lỗi, subscription có thể vào **ON_HOLD**. Lúc đó phải **ngừng quyền từ subscription** nhưng không xóa ghi chú/backup của người dùng. Khi người dùng khắc phục payment method, Google có thể gửi `SUBSCRIPTION_RECOVERED`; backend query lại `subscriptionsv2.get`, xác nhận ACTIVE và **khôi phục Pro**. Một lần recovery từ hold **thường giữ cùng purchase token** — vì vậy không thể dùng logic “đã thấy token này rồi thì bỏ qua hoàn toàn” cho vòng đời subscription.

Phân biệt hai thao tác idempotent:

- **One-time consumable fulfillment:** mỗi token **chỉ grant credit một lần**.
- **Subscription state refresh:** cùng token có thể đổi `ACTIVE → IN_GRACE_PERIOD → ON_HOLD → ACTIVE`; backend **phải cập nhật trạng thái mới**, không grant trùng nhưng cũng không bỏ qua khôi phục.

### 6.5. Paused và resume

Một thuê bao có thể được **lên lịch tạm dừng** vào kỳ sau, khi đó trạng thái trước thời điểm pause còn ACTIVE. Đến khi PAUSED thực sự có hiệu lực, quyền tương ứng bị tạm dừng. Sau resume và Google xác nhận ACTIVE, khôi phục theo state mới. Không tự coi mọi người nhấn “Tạm dừng” là mất quyền ngay giây đó.

### 6.6. Thay đổi gói, token mới và linkedPurchaseToken

Nâng/hạ gói hoặc đăng ký lại có thể tạo **purchase token mới**. Google Play Developer API có thể trả `linkedPurchaseToken` để liên hệ token mới với token cũ. Backend phải:

1. Xác minh token mới và tính hợp lệ của chủ sở hữu.
2. Xác định **thời điểm hiệu lực** của gói mới theo line items, offer và replacement mode.
3. Loại bỏ khả năng **token cũ cấp quyền cho một tài khoản khác** sau khi đã thay thế đúng cách.
4. Chỉ cấp benefit gói mới **khi nó thực sự có hiệu lực**, nhất là `ReplacementMode.DEFERRED`.
5. Acknowledge **token mới** khi giao dịch mới được hoàn tất và quy định yêu cầu.

Với deferred replacement, token mới có thể xuất hiện **trước** khi gói mới thực sự bắt đầu; quyền ở kỳ cũ vẫn cần được tôn trọng. Không viết logic đơn giản “token mới = gói mới active ngay, token cũ = revoke tức thì” nếu điều đó làm người dùng mất phần quyền đã trả phí. Dùng `purchases.subscriptionsv2.get` và line items tại thời điểm xử lý. <https://developer.android.com/google/play/billing/subscriptions>

### 6.7. Luồng “Restore” của quản lý thuê bao trên PBL 9.2.1+

Google Play Billing Library 9.2.1 bổ sung **subscription management actions**, trong đó có khả năng **RESTORE** cho một thuê bao **đã hủy nhưng chưa hết hạn** khi Google Play cho phép. App có thể truy vấn các hành động khả dụng của chính `Purchase`, sau đó mở **Google Play-owned flow**.

Không được nhầm thao tác này với việc cài lại ứng dụng rồi nhấn “Khôi phục quyền lợi đã mua”. Chức năng query/restore entitlement **không cần** người dùng hủy hoặc đổi quyết định gia hạn.

Nếu gói/thiết bị chưa hỗ trợ flow quản lý trong app, cung cấp đường mở Google Play Subscriptions Center theo tài liệu. **Không tự vẽ một nút “Khôi phục gia hạn” rồi đặt flag active trên server** mà không có xác nhận Play. <https://developer.android.com/google/play/billing/subscription-management-actions>

## 7. RTDN: nhận thay đổi trạng thái khi ứng dụng đã tắt

**Real-time Developer Notifications (RTDN)** cho phép Google Play thông báo các sự kiện mua một lần và vòng đời subscription tới backend thông qua **Google Cloud Pub/Sub** đã cấu hình. Đây là một **tín hiệu rằng cần đối soát**, không phải bằng chứng đủ để cấp quyền.

```mermaid
sequenceDiagram
    participant PLAY as Google Play
    participant PUB as Cloud Pub/Sub
    participant API as Backend notification handler
    participant JOB as Reconcile job
    participant VER as Developer API
    participant DB as Purchase ledger
    participant UI as Android

    PLAY->>PUB: Subscription/one-time event (token)
    PUB->>API: Message ID + notification payload
    API->>DB: Durable store event, dedup messageId
    API-->>PUB: ACK sau khi lưu/queue an toàn
    API->>JOB: Trigger verify by purchaseToken
    JOB->>VER: subscriptionsv2.get / productsv2.get
    VER-->>JOB: Latest verified state
    JOB->>DB: Update token + entitlement
    UI->>DB: GET /entitlements/current (auth)
    DB-->>UI: Latest verified snapshot
```

### 7.1. Không dùng notificationType làm trạng thái cuối cùng

Ví dụ server nhận `SUBSCRIPTION_CANCELED`, sau đó `SUBSCRIPTION_RECOVERED`. Vì hệ thống Pub/Sub/queue/network có thể phân phối lại hoặc sai thứ tự, một `CANCELED` đến muộn **không được** ghi đè `ACTIVE` mới hơn chỉ dựa vào tên sự kiện. Với mỗi RTDN:

1. Xác minh nguồn/authentication của kênh nhận theo cấu hình Pub/Sub, kiểm tra `packageName` và payload hợp lệ.
2. Dedupe bằng **Pub/Sub `messageId`** để giảm xử lý trùng của cùng thông báo. Dedupe ở tầng này không thay idempotency theo purchase token.
3. Ghi message vào queue/DB bền vững rồi mới xác nhận với Pub/Sub; tránh ACK quá sớm trước khi nội dung được lưu.
4. Trên worker backend, gọi **Google Play Developer API** với token để lấy **trạng thái mới nhất**. Không cấp/trừ entitlement chỉ từ `notificationType`.
5. Upsert ledger và entitlement trong transaction, xử lý đồng thời/race cho một token, version/verified-at/freshness đúng.
6. Nếu Developer API lỗi tạm thời, retry có backoff. Không biến lỗi mạng thành EXPIRED.
7. Có periodic reconciliation và giám sát cho trường hợp RTDN bị cấu hình sai, chậm hoặc không đến.

### 7.2. Các RTDN điển hình

| Nhóm | Ví dụ notification | Hành vi mong đợi |
| --- | --- | --- |
| Mua thuê bao | `SUBSCRIPTION_PURCHASED` | Lấy token mới, verify, gắn account, grant và ack. |
| Gia hạn | `SUBSCRIPTION_RENEWED` | Lấy expiry/line items mới và cập nhật, **không grant credit một lần nữa**. |
| Chuyển grace | `SUBSCRIPTION_IN_GRACE_PERIOD` | Query state mới, giữ Pro nếu còn grace. |
| Sang hold | `SUBSCRIPTION_ON_HOLD` | Query state mới, tạm ngừng entitlement subscription. |
| Phục hồi | `SUBSCRIPTION_RECOVERED` | Query xác nhận ACTIVE, khôi phục quyền. |
| Hủy gia hạn | `SUBSCRIPTION_CANCELED` | Query expiry; **giữ quyền nếu còn kỳ đã thanh toán**. |
| Hết hạn | `SUBSCRIPTION_EXPIRED` | Query xác nhận EXPIRED rồi thu hồi nguồn entitlement. |
| Pending one-time hoàn tất | `ONE_TIME_PRODUCT_PURCHASED` | Query productsv2, cấp quyền + ack/consume nếu hợp lệ. |
| Pending one-time hủy/revoke | `ONE_TIME_PRODUCT_CANCELED` | Query lại, không grant nếu chưa hoàn tất; xử lý revoke đúng. |
| Hoàn tiền sản phẩm đã mua | **Voided Purchases API** và các tín hiệu liên quan | Đối soát transaction bị void/refund và thu hồi quyền theo policy. |

Các loại event/khả năng opt-in của **one-time RTDN** tùy cấu hình Google Play Console, không được mặc định mọi app đều nhận. Và **không chỉ RTDN mới báo hoàn tiền**: với giao dịch đã mua bị void/refund, cần dùng **Voided Purchases API** và quy trình server reconciliation. <https://developer.android.com/google/play/billing/lifecycle/one-time>

### 7.3. Nếu app chưa từng nhận token qua client?

Người dùng có thể mua ngoài ứng dụng, đổi thiết bị hoặc app đóng khi purchase hoàn tất. Backend RTDN có thể nhìn thấy token trước khi có request từ client. Cần:

- Kiểm tra `externalAccountIdentifiers`/obfuscated account mapping nếu purchase có giá trị đó.
- Nếu không xác định được app account an toàn, **chưa gán cho tài khoản bất kỳ**. Lưu record chờ xác minh/claim; khi user đăng nhập và query mua, đối soát.
- Nếu purchase thuộc một **owning app** khác trong luồng cross-sell, xử lý theo `packageName` của owning app và backend quyền tương ứng; query từ hosting app không đảm bảo trả token đó.
- Đừng tự gửi token/PII cho người dùng qua notification email không cần thiết; kênh hỗ trợ/claim phải có xác thực.

### 7.4. WorkManager và RTDN có vai trò khác nhau

- **WorkManager Android:** phù hợp với retry việc **gửi chứng cứ token/sync trạng thái UI** từ thiết bị khi có mạng, không phải engine duy nhất quản lý subscription.
- **Backend RTDN + Google API:** có thể cập nhật entitlement ngay cả khi người dùng **không mở NotePocket trong nhiều tháng**.
- **Room/StateFlow:** lưu snapshot cho UI offline và có thể hiển thị đang chờ đối soát, không tự sinh giao dịch hợp lệ.

Không gửi tác vụ ghi nhận thanh toán vào một WorkManager yêu cầu người dùng mở app trước hạn ba ngày rồi bỏ qua backend ack. Nếu app có backend, backend nên xử lý acknowledgement bền vững sau khi xác minh/giao quyền.

## 8. Room, ViewModel và Compose: hiển thị quyền lợi đã được backend xác minh

NotePocket vẫn cần hoạt động offline. Người dùng có thể đọc ghi chú local ngay cả khi chưa kết nối lại Google Play, nhưng những tính năng **Pro** phải được kiểm soát theo một snapshot entitlement có nguồn gốc tin cậy. Không lưu đơn giản `settings.isPro = true` vĩnh viễn sau khi thấy callback.

### 8.1. Phân biệt ba nguồn dữ liệu

| Nguồn | Ý nghĩa | Có đủ để mở Pro? |
| --- | --- | --- |
| `Purchase` từ BillingClient | Bằng chứng có một purchase token và tình trạng thanh toán ở mức client. | **Không**, cần verify server + account ownership. |
| `EntitlementSnapshot` từ backend, đã auth | Quyền app cho `appUserId`, thời hạn/hạn chế, trạng thái nguồn. | Có thể dùng để hiển thị và cấp quyền theo policy; backend vẫn enforce. |
| Room cache của snapshot | Giữ UI không trắng khi offline/process restart. | Chỉ trong **chính sách cache/TTL rõ ràng**, không phải quyền vĩnh viễn bất chấp revoke. |

Backend phải kiểm tra entitlement cho các API server như sync nhiều thiết bị hoặc xuất tài liệu Pro. Nếu client bị chỉnh sửa APK/Room, server vẫn từ chối yêu cầu không có quyền. **Room cache chỉ là local presentation state**, không phải cơ chế chống gian lận duy nhất.

### 8.2. Mẫu entity giữ snapshot theo app user

```kotlin
// data/local/EntitlementCacheEntity.kt
import androidx.room.Entity

@Entity(
    tableName = "entitlement_cache",
    primaryKeys = ["appUserId", "entitlementKey"]
)
data class EntitlementCacheEntity(
    val appUserId: String,
    val entitlementKey: String,
    val granted: Boolean,
    val validUntilEpochMillis: Long?,
    val verifiedAtEpochMillis: Long,
    val serverRevision: Long
)
```

```kotlin
// data/local/EntitlementDao.kt
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface EntitlementDao {
    @Query(
        "SELECT * FROM entitlement_cache " +
            "WHERE appUserId = :user AND entitlementKey = :key " +
            "LIMIT 1"
    )
    fun observe(
        user: String,
        key: String
    ): Flow<EntitlementCacheEntity?>

    @Upsert
    suspend fun upsert(value: EntitlementCacheEntity)

    @Query(
        "DELETE FROM entitlement_cache WHERE appUserId = :user"
    )
    suspend fun clearForUser(user: String)
}
```

Room entity ở trên là **mẫu riêng**; nếu app có database notes/outbox, thêm entity bằng migration đúng và giữ data user. `serverRevision` giúp tránh response snapshot cũ ghi đè kết quả mới của cùng user. Trong production cần dùng transaction hoặc `UPDATE ... WHERE serverRevision < :newRevision`, không blind `@Upsert` khi hai request backend hoàn tất sai thứ tự. Token mua **không cần** nằm trong bảng cache UI; server ledger giữ token được bảo vệ.

### 8.3. Quy tắc hiển thị có giới hạn thời gian

```kotlin
// ui/EntitlementDecision.kt
enum class AccessDecision {
    ENABLED,
    DISABLED,
    CHECKING
}

data class VerifiedEntitlementSnapshot(
    val appUserId: String,
    val granted: Boolean,
    val validUntilEpochMillis: Long?,
    val verifiedAtEpochMillis: Long
)

/**
 * Hàm này phục vụ UI LOCAL; không dùng làm
 * authorization thay cho backend API.
 */
fun decideProAccess(
    activeUserId: String?,
    snapshot: VerifiedEntitlementSnapshot?,
    nowEpochMillis: Long,
    maxOfflineAgeMillis: Long = 24L * 60L * 60L * 1000L
): AccessDecision {
    if (activeUserId == null) {
        return AccessDecision.DISABLED
    }
    if (snapshot == null ||
        snapshot.appUserId != activeUserId
    ) {
        return AccessDecision.CHECKING
    }
    if (!snapshot.granted) {
        return AccessDecision.DISABLED
    }

    // 24 giờ chỉ là GIẢ ĐỊNH chính sách cache app mẫu,
    // không phải yêu cầu bắt buộc của Google Play.
    val age = nowEpochMillis - snapshot.verifiedAtEpochMillis
    if (age < 0L || age > maxOfflineAgeMillis) {
        return AccessDecision.CHECKING
    }

    if (snapshot.validUntilEpochMillis != null &&
        nowEpochMillis >= snapshot.validUntilEpochMillis
    ) {
        // Hết thời hạn cached: cần hỏi server
        // thay vì tự khẳng định EXPIRED vĩnh viễn.
        return AccessDecision.CHECKING
    }
    return AccessDecision.ENABLED
}
```

Đây là **quy tắc UI mô phỏng**, không phải diễn giải pháp lý hoặc quy định Google. Trong thực tế bạn cần chọn thời gian cache hợp lý theo giá trị mua, mức rủi ro, kỳ vọng dùng offline, khả năng revoke và thiết kế backend. Đồng hồ thiết bị có thể bị người dùng chỉnh; **server phải enforce** và có thể phát snapshot ký/hạn chế để kiểm tra offline nếu yêu cầu bảo mật cao. Không để cache Pro local cho A làm B được mở khóa khi thay app account.

Khi snapshot cũ hết hạn kiểm chứng, màn UI nên cho người dùng biết “Chưa xác minh được quyền lợi — hãy kết nối mạng” thay vì khẳng định “Bạn chưa từng mua”. Việc chặn hay cho tạm dùng offline trong thời gian chưa xác minh là **policy sản phẩm có rủi ro** cần được quyết định rõ; không giữ entitlement mãi mãi chỉ vì một lần trước đó Pro từng active.

### 8.4. Quan sát theo session, không chỉ theo tên tài khoản cuối cùng

```kotlin
// ui/ProEntitlementViewModel.kt
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn

data class AccountSessionKey(
    val appUserId: String,
    val epoch: String
)

sealed interface ProUiState {
    data object SignedOut : ProUiState
    data class Checking(
        val session: AccountSessionKey
    ) : ProUiState
    data class Granted(
        val session: AccountSessionKey
    ) : ProUiState
    data class NotGranted(
        val session: AccountSessionKey
    ) : ProUiState
}

interface EntitlementsRepository {
    fun observeVerifiedPro(
        appUserId: String
    ): Flow<VerifiedEntitlementSnapshot?>
}

@OptIn(ExperimentalCoroutinesApi::class)
class ProEntitlementViewModel(
    sessions: StateFlow<AccountSessionKey?>,
    private val entitlements: EntitlementsRepository,
    private val clockMillis: () -> Long
) : ViewModel() {

    val uiState: StateFlow<ProUiState> =
        sessions.flatMapLatest { session ->
            if (session == null) {
                flowOf(ProUiState.SignedOut)
            } else {
                entitlements.observeVerifiedPro(
                    session.appUserId
                ).map { snapshot ->
                    when (decideProAccess(
                        session.appUserId,
                        snapshot,
                        clockMillis()
                    )) {
                        AccessDecision.ENABLED ->
                            ProUiState.Granted(session)
                        AccessDecision.DISABLED ->
                            ProUiState.NotGranted(session)
                        AccessDecision.CHECKING ->
                            ProUiState.Checking(session)
                    }
                }
            }
        }.stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = ProUiState.SignedOut
        )
}
```

`flatMapLatest` ngừng thu thập Flow của user A khi session chuyển sang B, và state mới mang `AccountSessionKey(epoch)`. Nhưng với `stateIn(WhileSubscribed)`, **một giá trị cache A có thể tồn tại trong khoảnh khắc subscribe lại**. Route còn cần so khớp session active ở thời điểm render, tương tự mô hình guard dưới đây.

Lưu ý: một thay đổi của **đồng hồ** không khiến Room Flow tự emit. Nếu UI cần khóa đúng thời điểm `validUntil` khi app vẫn mở liên tục, thêm cơ chế refresh định kỳ theo lifecycle/clock, hoặc một scheduler/timeout UI, không chỉ map timestamp một lần.

### 8.5. Render guard chống một khung hình Pro của A hiện trên B

```kotlin
// ui/ProUiGuard.kt
fun visibleForAccount(
    active: AccountSessionKey?,
    value: ProUiState
): ProUiState = when {
    active == null -> ProUiState.SignedOut

    value is ProUiState.Granted &&
        value.session == active -> value

    value is ProUiState.NotGranted &&
        value.session == active -> value

    value is ProUiState.Checking &&
        value.session == active -> value

    else -> ProUiState.Checking(active)
}
```

Compose route **không** tự lấy `Purchase.PurchaseState` rồi điều khiển nút mua/Pro. UI thu thập `uiState` và `activeSession` đã được ViewModel cung cấp, đối chiếu lại qua `visibleForAccount` trước khi vẽ:

```kotlin
// ui/ProStatusScreen.kt
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun ProStatusScreen(
    state: ProUiState,
    onRestorePurchases: () -> Unit
) {
    when (state) {
        ProUiState.SignedOut ->
            Text("Đăng nhập để kiểm tra quyền Pro")

        is ProUiState.Checking ->
            Text("Đang kiểm tra quyền lợi đã mua…")

        is ProUiState.Granted ->
            Text("NotePocket Pro đã được kích hoạt")

        is ProUiState.NotGranted ->
            Text("Chưa có quyền Pro cho tài khoản này")
    }

    Button(onClick = onRestorePurchases) {
        Text("Khôi phục giao dịch đã mua")
    }
}
```

Nút này cần được route/controller nối tới thao tác `queryPurchasesAsync + backend entitlement refresh`, có trạng thái loading/error và giới hạn request. Nó **không** khởi chạy purchase UI tạo giao dịch mới. Khi người dùng chưa đăng nhập, nên hướng dẫn đăng nhập tài khoản ứng dụng phù hợp trước khi claim.

## 9. Quy trình khôi phục entitlement trên thiết bị mới hoặc sau khi bỏ lỡ callback

**Khôi phục quyền lợi** là một workflow có điểm bắt đầu, kiểm tra ownership, trạng thái trung gian và kết quả rõ ràng:

1. **Đăng nhập app account** mà người dùng dùng để mua (nếu app có hệ thống tài khoản). Không tự giả định Play account = app account.
2. Khi foreground/kết nối Billing thành công, gọi `queryPurchasesAsync` cho `INAPP` và `SUBS`. Nếu cần điều tra subscription tạm gián đoạn, sử dụng `includeSuspendedSubscriptions(true)` và vẫn phải verify server.
3. Với mỗi token được trả, gửi yêu cầu **reconcile** đã xác thực đến backend. Trùng token qua listener/query không tạo thêm thưởng.
4. Backend kiểm tra Google Play, map đúng owner, áp quyền và thời hạn, xử lý acknowledgment nếu còn thiếu.
5. App gọi `GET /entitlements/current` hoặc nhận snapshot mới qua Flow, ghi cache **theo đúng app user** và cập nhật Compose.
6. Nếu query không thể kết nối Play hoặc backend lỗi, hiện trạng thái **thử lại/đang xác minh**, không nói “giao dịch không tồn tại”.
7. Nếu token đã gắn với user khác, không cấp cho user hiện tại; hiển thị thông báo trung lập và chuyển sang luồng hỗ trợ/khôi phục tài khoản.
8. Nếu chưa có token nhưng backend ledger của account đang đăng nhập có quyền đã xác minh (ví dụ credit consumable đã giao, cross-sell hoặc record subscription cần query server), backend có thể trả quyền hiện hành theo policy mà không cần đòi token xuất hiện lại trong `queryPurchasesAsync`.
9. Với subscription expired/hold/refund, UI chỉ phản ánh entitlement đúng trạng thái; không “khôi phục” bằng sửa `hasPro` cục bộ.
10. Ghi telemetry kỹ thuật đã redact như `restore_started`, `verify_retry`, `entitlement_applied`; **không** log purchase token, email, thông tin thanh toán.

### 9.1. Khi nào nên có nút “Khôi phục giao dịch”?

Trên một màn **Tài khoản → Quyền lợi**, nút giúp người dùng tự đối soát sau cài lại/đổi thiết bị hoặc lỗi kết nối, dù hệ thống vẫn cần **auto-restore** khi app khởi động/foreground. Nút không phải bằng chứng user đã mua. Không bắt buộc người dùng nhấn “Khôi phục” mỗi lần muốn dùng nội dung đã trả tiền.

Với **consumable credits**, nút khôi phục không được tìm lịch sử đã consume rồi **cộng credit lần hai**. Backend dùng ledger và balance đã ghi sau lần mua. Với subscription, một nút **“Quản lý gói”** riêng có thể mở Google Play để đổi thanh toán/hủy/khôi phục gia hạn.

### 9.2. Trạng thái UI phục hồi rõ ràng

| Tình huống | Thông điệp có ích | Không nên hiện |
| --- | --- | --- |
| Google Play đang kết nối | “Đang kết nối Google Play…” | “Bạn chưa mua gì” ngay. |
| Có token, server đang verify | “Đang xác minh giao dịch…” | “Mua thành công, đã mở Pro” trước verify. |
| Giao dịch PENDING | “Thanh toán đang chờ hoàn tất.” | “Pro đã kích hoạt”. |
| Backend xác minh ACTIVE/valid | “Đã khôi phục Pro cho tài khoản này.” | “Đã mua lại gói mới”. |
| Thuê bao CANCELED còn hạn | “Gói sẽ hết hạn vào …; Pro vẫn dùng được tới đó.” | “Đã hủy Pro ngay”. |
| Thuê bao ON_HOLD | “Thanh toán cần được cập nhật để sử dụng Pro.” | “Bạn chưa từng mua”. |
| Backend lỗi mạng | “Chưa thể kiểm tra. Thử lại khi có mạng.” | “Bạn mất quyền vì không có mạng”. |
| Token liên kết account A, B đang đăng nhập | “Giao dịch gắn với tài khoản khác. Đăng nhập đúng tài khoản hoặc liên hệ hỗ trợ.” | “Pro được cấp cho B”. |
| Expired/refunded đã xác minh | “Gói hiện không còn hiệu lực.” | “Đã kích hoạt vĩnh viễn” vì cache cũ. |

### 9.3. Giới hạn của những gì client có thể khôi phục

- **Consumable đã consume:** không còn là active purchase để query theo cùng cách; ledger và số dư server mới là nguồn khôi phục.
- **Một số subscription đã hết hạn lâu:** token có thời gian sử dụng hạn chế khi gọi Google API; backend phải lưu lịch sử và trạng thái đã xác minh để phục vụ audit/support.
- **Promo hoặc purchase ngoài app:** có thể không có obfuscated account identifier; cần bước claim an toàn.
- **Cross-sell:** purchase thuộc owning app khác không tự hiện trong truy vấn hosting app.
- **Dữ liệu ghi chú Pro:** khôi phục **entitlement** không có nghĩa tự khôi phục nội dung Room đã xóa. Muốn ghi chú xuất hiện trên thiết bị mới cần backend sync, account scope và quyền truy cập riêng.

## 10. Các trường hợp rủi ro: out-of-order, refund, account switch và lỗi mạng

### 10.1. Trùng callback và hai thiết bị cùng khôi phục

Giả sử cùng `token-T1` tới backend ba lần:

```text
t0: PurchasesUpdatedListener gửi T1 từ điện thoại A.
t1: queryPurchasesAsync gửi T1 từ điện thoại A.
t2: Google Play RTDN gửi T1 khi điện thoại đã tắt.
t3: Điện thoại B cũng query ra T1 sau khi cài mới.

Tất cả vẫn là MỘT purchase token T1,
không phải bốn giao dịch có phí độc lập.
```

Nếu đây là `pro_lifetime`, chỉ cần entitlement Pro dựa trên **một source token**. Nếu đây là consumable 10 credit, backend chỉ tăng **10 credit một lần**, không phải 40. Nếu đây là subscription, mỗi lần kiểm tra lại vẫn có thể **cập nhật trạng thái/expiry** của cùng token; không bỏ qua mọi lần verify chỉ vì token đã được ghi nhận.

### 10.2. Notification đến sai thứ tự

```text
Google Play:
  10:00  ON_HOLD
  10:10  RECOVERED → ACTIVE

Đường truyền:
  10:11  Backend nhận RECOVERED trước.
  10:12  Backend nhận ON_HOLD trễ.
```

Nếu server chỉ lưu `lastNotificationType`, trạng thái cuối thành ON_HOLD **sai**. Hãy dùng thông báo làm trigger gọi `subscriptionsv2.get`; lần xử lý muộn vẫn nhận **trạng thái mới nhất**, không phải chuyển ngược theo tên event. Trong môi trường đồng thời, cần serialize các transaction theo token hoặc áp phiên bản/freshness phù hợp để một kết quả verify cũ không commit sau kết quả verify mới.

### 10.3. Refund và revoke

`pro_lifetime` có thể đã được cấp, acknowledge, rồi **bị hoàn tiền và thu hồi**. Khôi phục không có nghĩa “đã từng PURCHASED thì vĩnh viễn Pro”. Khi backend xác minh giao dịch bị void/refund/revoke qua các tín hiệu và API chính thức, phải **gỡ entitlement do source token đó cấp**.

Nếu user vẫn sở hữu **một token khác hợp lệ** cấp Pro, không xóa toàn bộ quyền chỉ vì một source bị refund. Dùng ledger gắn **entitlement source token** để tính quyền tổng hợp.

Với consumable đã tiêu dùng một phần trước refund, chính sách xử lý credit/negative balance/fraud cần định nghĩa riêng và phù hợp với Google Play/điều khoản sản phẩm. Không tự rút tiền từ người dùng hoặc xóa ghi chú của họ chỉ vì một refund.

### 10.4. Mạng lỗi trong giai đoạn acknowledge

Backend đã verify và grant, nhưng Google Developer API ack timeout. Cần giữ **ack job bền vững**, retry ngắn với backoff/quota phù hợp, không đợi người dùng mua lần nữa. Nếu backend đã nhận ACK nhưng response bị mất, đọc trạng thái acknowledgement trước khi gọi lại và đảm bảo toàn bộ xử lý idempotent.

**Quy tắc:** không từ chối quyền đã được backend xác minh chỉ vì API acknowledgement tạm lỗi; nhưng phải có giám sát để xử lý trước hạn ba ngày. Nếu tình trạng kéo dài và Play đã auto-refund, cập nhật entitlement theo trạng thái mới, không giả định grant mãi.

### 10.5. Đổi tài khoản khi request cũ về muộn

```text
t0: App account A active, backend request token-T1 đang chờ.
t1: Người dùng đăng xuất A, đăng nhập B.
t2: Backend A trả "GRANTED" về máy.
```

Nếu ViewModel ghi `_hasPro=true` toàn cục ở t2, B sẽ nhìn thấy quyền A. Cần capture `AccountSessionKey(A, epoch)` khi gửi request, gắn kết quả với user A và **chặn publish sang B**. Room cache có khóa `appUserId`, không ghi kết quả A vào row B. Backend vẫn phải kiểm tra ownership, không tin UI guard đơn lẻ.

### 10.6. Client query và backend state khác nhau

Đôi khi một `Purchase` xuất hiện trong query nhưng backend nói subscription `ON_HOLD`. **Backend đã xác minh state mới nhất** cần quyết định entitlement. Query từ client giúp tìm **chứng cứ** và phục hồi sau mất callback, không được override backend thành Pro ngay.

Nếu backend tạm không truy cập được Google, UI phải phân biệt `CHECKING`/`RETRY_LATER` với `NOT_GRANTED`. Một app có chính sách offline có thể tạm dùng snapshot đã verify trong thời gian giới hạn, nhưng server vẫn enforce khi kết nối lại.

### 10.7. Sự kiện thử mua bị USER_CANCELED

`USER_CANCELED` chỉ nói người dùng đóng hoặc hủy **luồng thanh toán đang mở**, không có nghĩa họ hủy **subscription hiện tại**. Người dùng có thể đang sở hữu `pro_lifetime` nhưng vừa hủy một nỗ lực mua add-on; đừng gọi `revokePro()` vì response code này.

### 10.8. Mua từ tài khoản Play khác với app account

Một thiết bị có thể chứa nhiều Google account. Khi người dùng mở NotePocket bằng app account B nhưng Play đang hiển thị purchase từ Play account X đã từng gắn vào app account A, không được tự chuyển quyền A→B. Cần account recovery/claim hợp lệ, hỗ trợ khách hàng và kiểm tra token ownership. Nếu app hỗ trợ nhiều người dùng trên một thiết bị, **tách hẳn session, cache, navigation và purchase UI** theo app account.

## 11. Hóa logic thuê bao thành hàm thuần để kiểm thử

Phần Google Play API và database là bất đồng bộ, nhưng quy tắc cơ bản **có quyền hay không theo state/expiry đã verify** có thể kiểm thử bằng Kotlin thuần, giúp tránh lỗi “CANCELED = mất quyền ngay”.

### 11.1. Model trạng thái backend đã chuẩn hóa

```kotlin
// domain/VerifiedSubscription.kt
enum class VerifiedSubscriptionState {
    ACTIVE,
    IN_GRACE_PERIOD,
    CANCELED,
    ON_HOLD,
    PAUSED,
    EXPIRED,
    PENDING
}

data class VerifiedSubscription(
    val appUserId: String,
    val tokenId: String,
    val state: VerifiedSubscriptionState,
    val expiryEpochMillis: Long?
)

/**
 * Cho một subscription đơn giản với đúng một line item.
 * Backend phải dùng dữ liệu đã verify với Google Play.
 */
fun subscriptionEntitled(
    verified: VerifiedSubscription,
    nowEpochMillis: Long
): Boolean {
    val validUntil = verified.expiryEpochMillis
        ?: return false

    val beforeExpiry = nowEpochMillis < validUntil
    return when (verified.state) {
        VerifiedSubscriptionState.ACTIVE,
        VerifiedSubscriptionState.IN_GRACE_PERIOD,
        VerifiedSubscriptionState.CANCELED ->
            beforeExpiry

        VerifiedSubscriptionState.ON_HOLD,
        VerifiedSubscriptionState.PAUSED,
        VerifiedSubscriptionState.EXPIRED,
        VerifiedSubscriptionState.PENDING ->
            false
    }
}
```

**Điều kiện giả định:** `expiryEpochMillis` là expiry *mới nhất đã xác minh* sau khi Google áp grace/renewal. Đây là **quy tắc tối giản của một line item**. Khi backend nhận một subscription nhiều line items, plan transition, item replacement deferred hoặc installment, cần tính entitlement theo **thời gian hiệu lực từng line item**, không dùng cứng hàm này cho mọi gói.

### 11.2. Unit test các nhánh quan trọng

```kotlin
// test/VerifiedSubscriptionTest.kt
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Instant

class VerifiedSubscriptionTest {
    private val now = Instant.parse(
        "2026-12-20T12:00:00Z"
    ).toEpochMilli()

    private val future = Instant.parse(
        "2027-01-15T00:00:00Z"
    ).toEpochMilli()

    private val past = Instant.parse(
        "2026-12-19T00:00:00Z"
    ).toEpochMilli()

    private fun subscription(
        state: VerifiedSubscriptionState,
        expiry: Long = future
    ) = VerifiedSubscription(
        appUserId = "account-a",
        tokenId = "sub-S1",
        state = state,
        expiryEpochMillis = expiry
    )

    @Test
    fun canceledButPaidPeriodNotEnded_hasAccess() {
        assertTrue(
            subscriptionEntitled(
                subscription(VerifiedSubscriptionState.CANCELED),
                now
            )
        )
        assertFalse(
            subscriptionEntitled(
                subscription(
                    VerifiedSubscriptionState.CANCELED,
                    expiry = past
                ),
                now
            )
        )
    }

    @Test
    fun graceKeepsAccess_butHoldDoesNot() {
        assertTrue(
            subscriptionEntitled(
                subscription(
                    VerifiedSubscriptionState.IN_GRACE_PERIOD
                ),
                now
            )
        )
        assertFalse(
            subscriptionEntitled(
                subscription(VerifiedSubscriptionState.ON_HOLD),
                now
            )
        )
        assertFalse(
            subscriptionEntitled(
                subscription(VerifiedSubscriptionState.PAUSED),
                now
            )
        )
    }

    @Test
    fun recoveredSubscriptionBecomesActiveAgain() {
        val recovered = subscription(
            VerifiedSubscriptionState.ACTIVE
        )
        assertTrue(
            subscriptionEntitled(recovered, now)
        )
        assertFalse(
            subscriptionEntitled(
                subscription(VerifiedSubscriptionState.EXPIRED),
                now
            )
        )
    }

    @Test
    fun pendingPurchaseDoesNotGrantAccess() {
        assertFalse(
            subscriptionEntitled(
                subscription(VerifiedSubscriptionState.PENDING),
                now
            )
        )
    }
}
```

Dùng `Instant.parse` với mốc **UTC cố định**, không phụ thuộc đồng hồ/tốc độ CI. Test này không gọi network, không cần Play account và không đụng giao dịch thật. Nó **không chứng minh** Google Play trả state nào; trạng thái có thật cần được xác minh bằng integration test, license tester và Developer API.

### 11.3. Unit test quyền lợi theo account và cache TTL

```kotlin
// test/EntitlementDecisionTest.kt
import org.junit.Assert.assertEquals
import org.junit.Test

class EntitlementDecisionTest {
    @Test
    fun snapshotForA_neverGrantsB() {
        val snapshot = VerifiedEntitlementSnapshot(
            appUserId = "account-a",
            granted = true,
            validUntilEpochMillis = null, // lifetime
            verifiedAtEpochMillis = 1000L
        )

        assertEquals(
            AccessDecision.ENABLED,
            decideProAccess(
                "account-a",
                snapshot,
                nowEpochMillis = 2000L
            )
        )

        assertEquals(
            AccessDecision.CHECKING,
            decideProAccess(
                "account-b",
                snapshot,
                nowEpochMillis = 2000L
            )
        )
    }

    @Test
    fun expiredCacheDoesNotClaimFreshlyVerifiedAccess() {
        val snapshot = VerifiedEntitlementSnapshot(
            appUserId = "account-a",
            granted = true,
            validUntilEpochMillis = 5000L,
            verifiedAtEpochMillis = 1000L
        )
        assertEquals(
            AccessDecision.CHECKING,
            decideProAccess(
                "account-a",
                snapshot,
                nowEpochMillis = 6000L
            )
        )
    }
}
```

`AccessDecision.CHECKING` khi cached expiry qua không có nghĩa server đã xác nhận EXPIRED. Có thể subscription vừa được renew/recover mà app chưa cập nhật. Tùy chức năng, UI có thể hiện “Đang xác minh” và backend dùng Play API/RTDN để quyết định trạng thái cuối.

### 11.4. Kiểm thử idempotent consumable

Nếu `token-C1` mua 10 lượt xuất PDF:

```text
Backend nhận token-C1 (PURCHASED) lần 1:
    INSERT consumable_grants(token-C1, +10) thành công
    credits(account-a) += 10
    enqueue consume(token-C1)

Backend nhận lại token-C1 lần 2, lần 3:
    UNIQUE(token-C1) đã tồn tại
    KHÔNG cộng thêm credit

Backend bị restart:
    consumable_grants vẫn có token-C1
    GET /credits trả đúng số dư đã ghi
```

Một test nên gửi **100 request đồng thời cùng token-C1** và assert tổng credit chỉ tăng 10, không tăng 1.000. Đây là test cần transaction/concurrency **trên backend**, không thể chứng minh bằng `if (!seenTokens.contains(token))` trong ViewModel vì nhiều thiết bị/process có thể chạy đồng thời.

## 12. Kiểm thử tích hợp với Google Play và backend

Unit test policy là cần nhưng **không đủ**. Một hệ thống billing thực phải kiểm tra giao dịch bằng **license testers, Play Billing Lab, Play Console test track**, backend Developer API và RTDN. Các kiểm thử phải dùng test account/product/permission phù hợp, không dùng giao dịch thu tiền thật của khách hàng và không phát tán purchase token.

### 12.1. Những tầng cần được thử độc lập

| Tầng | Công cụ/đầu vào | Cần chứng minh |
| --- | --- | --- |
| Kotlin domain logic | JUnit + fixed UTC times | Grace/hold/cancel/expiry mapping đúng. |
| BillingClient wrapper | Fake billing source/testable gateway | Truy vấn INAPP/SUBS khi foreground, xử lý callback null, lỗi và trùng token. |
| Room cache + ViewModel | In-memory Room/test dispatcher | Không phát nhầm entitlement của A sang B, snapshot cũ không ghi đè mới. |
| Android/Play | License testers / Play Billing Lab / internal track | PENDING→PURCHASED, canceled pending, promo/out-of-app, account/store capabilities. |
| Backend Google Play verify | Staging service account có quyền phù hợp | Token/package/product/owner/state, ack/consume và API error. |
| RTDN handler | Pub/Sub test messages + event replay | Dedupe messageId, retry, fetch latest state, không tin thứ tự event. |
| Subscription lifecycle | Test plan và công cụ rút ngắn thời gian phù hợp | ACTIVE→GRACE→HOLD→RECOVERED, CANCELED→EXPIRED. |
| Refund/revoke | Play Console/test data khi được phép | Gỡ đúng source entitlement, không gỡ entitlement hợp lệ khác. |
| Bảo mật | Multiple app accounts/modified client | Không claim token của A vào B hoặc dùng `orderId` làm khóa. |
| Observability | Redacted logs/metrics/alerts | Báo lỗi ack sắp quá hạn, RTDN lag, token verify thất bại. |

Tài liệu liên quan: [Test your Google Play Billing integration](https://developer.android.com/google/play/billing/test) và [Play Billing Lab](https://developer.android.com/google/play/billing/test#billing-lab). Tên thao tác cụ thể trong công cụ test có thể thay đổi theo phiên bản thư viện và Play Console.

### 12.2. Ma trận ca bắt buộc

| ID | Bối cảnh | Expected |
| --- | --- | --- |
| `B01` | Mua `pro_lifetime` thành công, callback có `PURCHASED`. | Backend verify → grant cho đúng user → ack. |
| `B02` | User đóng flow mua, client nhận `USER_CANCELED`. | Không tạo purchase mới; **không xóa Pro cũ**. |
| `B03` | Giao dịch delayed payment `PENDING`. | Không grant, không ack; UI “chờ thanh toán”. |
| `B04` | Pending chuyển PURCHASED khi app tắt. | RTDN xử lý; foreground query bổ sung; grant/ack đúng một lần. |
| `B05` | Pending bị hủy/hết thời hạn. | Không grant quyền từ pending. |
| `B06` | Callback mua thành công rồi điện thoại mất mạng. | Query/reconcile ở lần foreground kế tiếp; không yêu cầu mua lại. |
| `B07` | Cài lại app trên thiết bị mới, cùng owner. | Khôi phục non-consumable/thuê bao hợp lệ từ query/ledger. |
| `B08` | Một token qua listener + query + RTDN. | Idempotent grant, ack và credit; không nhân đôi. |
| `B09` | Consumable đã consume, app cài lại. | Backend ledger giữ số dư, không cộng lại token cũ. |
| `B10` | Subscription tự gia hạn. | Gia hạn expiry/entitlement, **không ack lại token cũ** theo renewal thông thường. |
| `B11` | Hủy gia hạn trước expiry. | Tiếp tục Pro tới expiry hiện hành. |
| `B12` | Canceled và expiry đã qua. | Gỡ quyền từ subscription. |
| `B13` | IN_GRACE_PERIOD với expiry hợp lệ. | Vẫn có quyền, khuyên sửa payment method. |
| `B14` | ON_HOLD sau grace. | Ngừng entitlement subscription, **không xóa ghi chú**. |
| `B15` | ON_HOLD→RECOVERED cùng token. | Restore quyền sau Play verify ACTIVE. |
| `B16` | Pause có hiệu lực rồi resume. | Pause không có quyền; resume ACTIVE thì cấp lại. |
| `B17` | Đổi plan có `linkedPurchaseToken`. | Không cấp trùng token cũ/mới, tuân thời điểm effective. |
| `B18` | Deferred plan replacement. | Giữ quyền cũ đúng kỳ; chỉ cấp quyền gói mới khi có hiệu lực. |
| `B19` | Refund/revoke `pro_lifetime` đã ack. | Cập nhật ledger và gỡ đúng source, không tin cache Pro vĩnh viễn. |
| `B20` | RTDN CANCELED cũ đến sau RECOVERED. | Fetch latest state, không ghi lùi ACTIVE. |
| `B21` | Backend Google Play API 503 hoặc 429. | Retry/backoff, trạng thái verifying; không tự revoke vì lỗi mạng. |
| `B22` | Backend ack timeout sau grant. | Ack job retry, không grant lại; cảnh báo nếu sắp ba ngày. |
| `B23` | A logout, B login trước khi response A về. | B không thấy Pro A; server từ chối claim chéo owner. |
| `B24` | Play account và app account không khớp. | Hiện luồng xác nhận/chuyển tài khoản, không auto-claim cho B. |
| `B25` | Subscription suspended được query nhờ option mới. | Query là tín hiệu, không cấp Pro nếu backend ON_HOLD. |
| `B26` | RTDN một lần gửi lại cùng messageId. | Một record event xử lý bền vững; purchase token vẫn có idempotency riêng. |
| `B27` | Hosting app có cross-sell purchase của owning app. | Backend quản lý theo owning package; không giả định hosting query trả purchase. |
| `B28` | License tester mua reward/promo không có order ID. | Ledger dùng purchase token, entitlement đúng, không crash vì null order ID. |
| `B29` | Người dùng offline lâu hơn cache TTL. | UI có trạng thái chưa xác minh rõ ràng; server tiếp tục enforce. |
| `B30` | Người dùng nhấn “Khôi phục giao dịch” nhiều lần. | Coalesce/retry hợp lý, không mở purchase flow hoặc tính phí. |

### 12.3. Test race giữa hai bản entitlement snapshot

Fake backend trả các response sau:

```text
Request R1 của A: được gửi lúc 10:00, revision=8.
Request R2 của A: gửi lúc 10:01, revision=9.
R2 trả về trước → Pro revoked theo Google.
R1 trả về sau → Pro granted theo cache cũ.

Kỳ vọng:
  Room/cache cuối cùng giữ revision=9.
  Không cho revision=8 ghi đè revision=9.
```

Đây là lỗi **out-of-order response** trong app, độc lập với RTDN. Repository cần transaction/conditional update theo server revision hoặc generation token. Với account A→B, phải thêm guard theo `AccountSessionKey` **ngay trước publish**, không chỉ theo product ID.

### 12.4. Không khẳng định “bản test đã mua” là tiền thật

Với **license testers** có công cụ giả lập delayed payment, gia hạn nhanh và lỗi thanh toán phục vụ QA. Bản test không nhất thiết phản ánh chính xác mọi thanh toán/địa phương và có thể bị giới hạn bởi Play Store/thiết bị; hãy kiểm tra version được Google hỗ trợ. Không dùng hardcoded `purchaseState=PURCHASED` hoặc chỉnh SharedPreferences `isPro=true` làm bằng chứng integration Play.

### 12.5. Kiểm tra log/telemetry an toàn

Được phép ghi metrics kỹ thuật ở mức đủ vận hành:

```text
billing_query_ok
billing_verify_retry
subscription_state_transition=ON_HOLD
purchase_ack_pending_count=2
rtdn_duplicate_message_count=1
entitlement_snapshot_revision=9
```

Nhưng **không** ghi:

```text
raw_purchase_token=...
oauth_access_token=...
google_service_account_private_key=...
user_email_in_analytics=...
full_order_payload_with_payment_details=...
```

Không chuyển Google Play service-account key vào app hay các công cụ client-side logging; sử dụng least privilege ở backend, rotate secrets và quản lý quyền truy cập vào log/ticket theo chính sách.

## 13. Bảng lỗi thường gặp và hướng xử lý

| Phản mẫu / triệu chứng | Nguyên nhân | Sửa bằng |
| --- | --- | --- |
| Cài lại app, Pro biến mất | `hasPro` chỉ ở `remember`/SharedPreferences. | Query Play, xác minh backend, cache theo account. |
| Callback không tới vì app đã đóng | Chỉ nghe `PurchasesUpdatedListener`. | Query foreground + RTDN. |
| Nhấn Restore lại mở checkout và thu tiền | Dùng `launchBillingFlow` cho nút khôi phục. | Reconcile hiện có, không mở purchase mới. |
| Không thấy consumable sau cài lại nên cộng lại 10 credit | Quên ledger sau khi consume. | Ledger balance+grant unique theo token. |
| PENDING được cấp Pro | Coi token là purchase hoàn tất. | Chỉ grant sau PURCHASED + verify. |
| Pending bị auto-refund nhưng vẫn Pro | Grant trước khi payment hoàn tất. | Revoke/không grant, xử lý canceled pending. |
| PENDING bị acknowledge | Không kiểm tra state. | Chỉ acknowledge khi PURCHASED và đã fulfill. |
| Giao dịch tự refund sau ba ngày | Chưa ack/consume dù đã grant. | Backend durable ack job, cảnh báo và retry. |
| Token đã ack thì nghĩ Pro vĩnh viễn | Ack không chứng minh không bị refund. | Verify state + Voided Purchases API. |
| Một token tạo ba quyền Pro/credit | Listener, query và RTDN grant độc lập. | Transaction/unique purchase token. |
| `orderId` làm PK | Một số giao dịch/reward không có order ID. | Dùng purchase token. |
| User đổi A→B được Pro của A | Client tin Play account/current app user. | Server ownership binding, UI session guard. |
| Backend 503 bị coi là expired | Không phân biệt network error và state. | CHECKING/RETRY, giữ verified snapshot theo policy. |
| Canceled subscription bị khóa ngay | Không kiểm tra expiry. | Giữ quyền đến hết kỳ đã trả. |
| Account hold vẫn cho Pro | Chỉ xem `PurchaseState.PURCHASED`. | `subscriptionsv2.get` và policy trạng thái. |
| Grace bị khóa | Dùng expiry cũ trong cache. | Query mới, tôn trọng grace/expiry đã kéo dài. |
| Recover từ hold không cấp lại quyền | Bỏ qua token đã biết. | Update trạng thái cùng token khi ACTIVE trở lại. |
| Renew lại cộng 10 credit | Gộp subscription với consumable. | Token+entitlement policy theo product kind. |
| Token mới sau đổi gói bị xử lý như người mới | Không theo `linkedPurchaseToken`. | Liên kết/retire token cũ đúng thời điểm, giữ owner. |
| Deferred replacement mở gói mới sớm | Chỉ thấy token mới mà không xét effective time. | Dựa vào line items/expiry/replacement mode. |
| RTDN CANCELED tới muộn ghi đè RECOVERED | Tin thứ tự notification. | Query Google latest, transaction version/freshness. |
| App không mở nhiều ngày thì không ack | Chỉ xử lý trên Android client. | Backend RTDN + ack server. |
| Room cache của A hiện trong màn B | Không phân vùng owner, giữ state khi login switch. | Key by appUserId, ViewModel/Compose guard. |
| Pro mất sau process death dù ledger có | Không restore snapshot khi session khởi tạo. | Repository đọc cache có TTL và refresh backend. |
| Query SUBS không thấy hold | Không include suspended khi cần điều tra. | `includeSuspendedSubscriptions(true)`; verify server. |
| Hosting app không tìm thấy cross-sell | Cross-sell thuộc owning app. | Backend verify/ACK theo owning package. |
| Refund chỉ xóa toàn bộ quyền User | Không theo source token. | Revoke từng source, tổng hợp entitlement đúng. |
| Server gọi Developer API từ APK | Lộ service-account credentials. | Chuyển verify/ack sang backend. |
| Play Billing 9 nhưng dùng API `SkuDetails` cũ | API đã bị loại/deprecated. | Dùng `ProductDetails`/`QueryPurchasesParams` và migration guide. |
| Debug trace chứa token | Log hoặc crash SDK thu dữ liệu nhạy cảm. | Redact, access control, privacy audit. |
| Offline có quyền Pro vĩnh viễn vì cache | Không TTL/không refresh/revocation. | Policy bounded cache, server auth/enforcement. |
| Hết thuê bao thì xóa cả ghi chú | Gộp entitlement và quyền sở hữu dữ liệu. | Chính sách hạ cấp không làm mất dữ liệu ngoài ý muốn. |
| User không tìm thấy cách hủy gia hạn | UX bỏ link quản lý. | Play Subscriptions Center hoặc management action khi hỗ trợ. |

## 14. Bài thực hành: khôi phục Pro, pending payment, refund và subscription recovery

**Bối cảnh:** Ứng dụng **NotePocket** cho phép dùng ghi chú offline, dùng Room lưu nội dung và WorkManager đồng bộ. Người dùng đăng nhập bằng tài khoản ứng dụng riêng, mua quyền Pro bằng Google Play Billing Library **9.2.1**. Backend có Google Play Developer API, RTDN qua Pub/Sub và ledger theo `purchaseToken`.

Trong bài tập, mọi purchase token/ID là **mã giả** không phải token hợp lệ của Google Play. Thời gian ghi theo **UTC**, quy tắc xét expiry là `now < expiryTime` mới còn quyền. Không dùng đồng hồ thực của ngày làm bài. Tài khoản ứng dụng **A** và **B** là hai danh tính khác nhau, nhưng thiết bị vẫn dùng **cùng Google Play account** trừ khi đề nói khác.

### Dữ liệu sản phẩm giả định

| Product | Loại | Quyền lợi | Xử lý |
| --- | --- | --- | --- |
| `pro_lifetime` | `INAPP` không tiêu hao | Mở tính năng Pro lâu dài khi token còn hợp lệ. | Verify → grant → acknowledge. |
| `credits_10_exports` | `INAPP` tiêu hao | Cộng 10 lượt xuất PDF. | Verify → credit **một lần/token** → consume. |
| `notes_pro_monthly` | `SUBS` | Mở Pro trong thời hạn thuê bao. | Verify trạng thái/expiry, ACK token mới khi cần. |

### Timeline **chính** — mua không tiêu hao và khôi phục

```text
2026-12-15 08:00  A bắt đầu mua pro_lifetime.
                   Tạo token-L1, trạng thái PENDING.
                   Chưa có entitlement.

2026-12-15 09:00  A đóng ứng dụng.

2026-12-15 10:00  Google Play chuyển token-L1 sang PURCHASED.
                   App không chạy; RTDN tới backend.

2026-12-15 10:05  Backend xác minh productsv2,
                   token-L1 thuộc app account A.
                   Ledger grant pro_lifetime cho A,
                   acknowledgement hoàn tất.

2026-12-15 11:00  A cài lại NotePocket, đăng nhập A,
                   queryPurchasesAsync trả token-L1.
                   App gửi token-L1 về backend lần 2.

2026-12-15 12:00  A đăng xuất, B đăng nhập trên cùng máy.
                   Google Play account không đổi;
                   query vẫn có thể thấy token-L1.

2026-12-16 09:00  Pub/Sub gửi lại một RTDN của token-L1.

2026-12-17 15:00  Token-L1 được refund/revoked,
                   backend phát hiện qua API/voided purchase
                   và cập nhật entitlement.

2026-12-18 08:00  A đăng nhập lại, bấm
                   "Khôi phục giao dịch đã mua".
```

Các phần **S1**, **S2**, **S3**, **C1** sau đây là **ca độc lập**, không tự cộng quyền Pro/token vào timeline chính nếu đề không nói rõ.

### Ca độc lập S1 — hủy gia hạn khi vẫn còn kỳ trả phí

```text
Product: notes_pro_monthly
Owner: A
Token: sub-S1
Backend state: SUBSCRIPTION_STATE_CANCELED
Thời điểm hủy: 2026-12-20 12:00 UTC
expiryTime: 2027-01-15 00:00 UTC
Tại 2026-12-21 00:00 UTC: gói chưa hết kỳ đã trả.
Tại 2027-01-15 00:00 UTC: giả định Google xác nhận EXPIRED.
```

### Ca độc lập S2 — grace, hold rồi recovered

```text
Product: notes_pro_monthly
Owner: A
Token: sub-S2 (không đổi trong recovery)
2026-12-21 12:00  ACTIVE, expiry do Google xác minh.
2026-12-22 12:00  IN_GRACE_PERIOD, expiry được kéo dài.
2026-12-24 12:00  ON_HOLD sau khi grace kết thúc.
2026-12-25 12:00  Người dùng sửa payment method.
                   Google Play xác nhận ACTIVE,
                   gửi SUBSCRIPTION_RECOVERED.
```

Giả sử mọi thời điểm ACTIVE/GRACE ở đây có line item `expiryTime` hợp lệ trong tương lai do Google trả về.

### Ca độc lập S3 — deferred replacement

```text
Token cũ: sub-OLD (notes_pro_monthly)
Token mới: sub-NEW (notes_pro_annual)
linkedPurchaseToken: sub-OLD
2026-12-27 10:00  A chọn chuyển gói DEFERRED.
2027-01-10 00:00  Gói mới mới bắt đầu có hiệu lực.
Trước 2027-01-10, quyền của gói cũ còn hợp lệ.
```

### Ca độc lập C1 — credit tiêu hao

```text
Product: credits_10_exports
Owner: A
Token: token-C1
PurchaseState: PURCHASED
Backend đã verify và cộng 10 credit, consume token-C1.
Lần sau ứng dụng cài lại và RTDN/queue gửi
token-C1 lặp ba lần.
```

### Câu hỏi

1. Ở **08:00 ngày 15/12**, token-L1 là `PENDING`. NotePocket được cấp Pro cho A chưa? Có cần acknowledge chưa?
2. Ở **10:00**, ứng dụng đã đóng. Cơ chế nào có thể khiến backend vẫn biết token-L1 đã thành `PURCHASED`?
3. Ở **10:05**, hãy viết thứ tự tối thiểu của backend trước khi acknowledge token-L1.
4. Ở **11:00**, khi cài lại app, phải gọi API Android nào để tìm lại non-consumable và thuê bao? Có cần hiển thị billing checkout lần nữa không?
5. Tại sao request token-L1 lần hai ở **11:00** không được tạo thêm một quyền Pro hoặc một giao dịch mới?
6. Ở **12:00**, B thấy token-L1 qua Google Play trên cùng thiết bị. Backend có được gán Pro của A cho B không? Giải thích Play account và app account.
7. RTDN gửi lại ở **16/12** có làm grant thêm Pro không? Cần hai lớp dedup nào cho RTDN và purchase?
8. Sau refund/revoke ở **17/12**, backend và UI cần làm gì với source entitlement token-L1?
9. Ngày **18/12**, A nhấn “Khôi phục giao dịch”. Có được thay `hasPro=true` vì token đã từng PURCHASED không?
10. **S1:** Khi thuê bao CANCELED nhưng expiry còn tương lai (21/12), A có giữ Pro không? Tại đúng thời điểm expiry 15/01 với state EXPIRED thì sao?
11. **S2:** Xác định entitlement ở ACTIVE, IN_GRACE_PERIOD, ON_HOLD và sau RECOVERED. Token recovery có nhất thiết phải thay không?
12. **S3:** Nếu đã thấy token sub-NEW ngày 27/12, được bật ngay quyền của gói annual không? Xử lý `linkedPurchaseToken` thế nào?
13. **C1:** Gửi lặp token-C1 ba lần có được cộng tổng cộng 40 credit (lần đầu 10 + ba lần 10) không? Từ đâu khôi phục số credit sau cài lại?
14. **Ca độc lập:** Backend Google API 503 khi verify token, client hiện “Không có giao dịch”. Nhận định này có đúng không? Chọn state UI thích hợp.
15. **Ca độc lập:** Người dùng hủy **một purchase dialog** nhận `USER_CANCELED`. Có được thu hồi subscription đã có không?
16. **Ca độc lập:** RTDN `ON_HOLD` đến muộn sau `RECOVERED`. Backend cần dùng nguồn thông tin và cơ chế đồng thời nào để không ghi lùi state?
17. Nêu ít nhất **tám ca kiểm thử** cho tính năng khôi phục, có pending, mất callback, đổi tài khoản, subscription hold, duplicate, refund và offline.
18. Phân biệt nút **“Khôi phục giao dịch đã mua”** và hành động **“Restore subscription”** mới trong PBL 9.2.1. Người đã EXPIRED có nên bấm nút nào để mua lại?

### Tự đối chiếu

**1. PENDING:** Chưa cấp Pro vì thanh toán chưa hoàn tất; không acknowledge/consume khi còn PENDING. Mốc ba ngày bắt đầu **sau** khi token-L1 chuyển PURCHASED.

**2. Khi app đã đóng:** Google Play có thể gửi **RTDN** vào Cloud Pub/Sub đã cấu hình; backend xử lý và gọi Developer API. Khi A mở app, `queryPurchasesAsync` còn có thể phát hiện giao dịch đã hoàn tất.

**3. Grant và acknowledge:** Nhận token, gọi `purchases.productsv2.getproductpurchasev2`; kiểm tra package/product/owner/PURCHASED/fraud, transaction ghi ledger token-L1 + entitlement của A + durable ack job, commit, rồi ack với Google nếu cần. Không ack trước khi giao quyền hợp lệ.

**4. Cài lại:** Kết nối `BillingClient`, gọi `queryPurchasesAsync` cho `INAPP` và `SUBS`, chuyển token/đối soát backend, lấy entitlement snapshot. Không mở `launchBillingFlow` và không thu tiền lần hai.

**5. Request trùng:** Token-L1 là **cùng một purchase instance**; backend unique theo purchase token và entitlement source, xử lý idempotent. Không đồng nghĩa có hai lần mua chỉ vì hai lần query.

**6. Account B:** Không được tự cấp Pro B. Google Play account trên thiết bị có thể nhìn thấy token nhưng **backend ledger đã gắn A**; B cần đăng nhập đúng app account/luồng khôi phục account có xác minh.

**7. RTDN trùng:** Dedupe `messageId` để tránh làm lại công việc cùng notification và dùng purchase token unique/idempotency để tránh grant trùng dù notification khác nhau cùng nhắc một giao dịch.

**8. Refund:** Backend xác minh token-L1 đã revoked/refunded, gỡ **source entitlement token-L1** và phát snapshot mới cho A. Không xóa dữ liệu ghi chú offline tùy tiện. Nếu A có nguồn Pro khác hợp lệ thì tổng hợp theo những nguồn đó.

**9. Restore sau refund:** Không. Nút chỉ query và reconcile. Giao dịch đã bị thu hồi không tự có quyền trở lại vì từng có `PURCHASED`/đã ack.

**10. S1 CANCELED:** **Vẫn Pro** khi `now < 2027-01-15T00:00Z` và Google xác nhận expiry còn hiệu lực. Từ thời điểm expiry với `EXPIRED`, **không Pro** từ thuê bao đó.

**11. S2:** ACTIVE có quyền; IN_GRACE_PERIOD có quyền; ON_HOLD **không**; RECOVERED sau verify ACTIVE thì **khôi phục quyền**. Trong ví dụ `sub-S2` vẫn là token cũ, không cần sinh token mới để restore từ hold.

**12. S3 deferred:** Không cấp gói annual ngay 27/12 nếu chỉ hiệu lực 10/01. Backend xác minh line items, liên hệ `linkedPurchaseToken=sub-OLD`, tránh hai nguồn cấp chéo user và tôn trọng quyền gói cũ cho tới thời điểm chuyển. Token mới được xử lý/ack theo quy định.

**13. C1 credits:** **Không** cộng bốn lần. Chỉ `+10` một lần cho token-C1 trong transaction có uniqueness; consume không làm mất ledger balance. Sau cài lại, `GET /credits` backend trả số dư hợp lệ, không suy từ danh sách purchase chưa consume.

**14. Google 503:** Sai khi hiện “Không có giao dịch”. Đây là **VERIFY_RETRY_LATER/CHECKING**, cần retry có backoff và tôn trọng cache đã xác minh trong chính sách cho phép; không tự coi token là refunded.

**15. USER_CANCELED:** Chỉ hủy flow mua đang mở; không chứng minh subscription đang sở hữu đã bị canceled. Không revoke quyền cũ.

**16. RTDN sai thứ tự:** Dùng event làm trigger **query `subscriptionsv2.get` trạng thái mới nhất**, serialize/có guard freshness cho việc cập nhật token. Không ghi state chỉ bằng notificationType.

**17. Test cases:** Pending không grant; pending chuyển PURCHASED khi app tắt; canceled pending; mất callback khi offline; reinstall/restore; duplicate listener/query/RTDN; A→B; CANCELED còn hạn; grace; hold; recovered; refund; deferred replacement; backend API 503; ack retry; consumable dedup; snapshot stale. Chọn ít nhất tám và ghi expected cụ thể.

**18. Hai nghĩa restore:** “Khôi phục giao dịch đã mua” là **tìm lại và xác minh entitlement hiện có**, không mở checkout. “Restore subscription” qua management actions có thể **bật lại gia hạn** cho gói **đã hủy nhưng chưa hết hạn** khi Google cho phép. Nếu **EXPIRED**, người dùng thường cần **mua lại qua billing flow hợp lệ**, không giả mạo RESTORE trên server.

## 15. Checklist phát hành tính năng mua và khôi phục Pro

Trước mỗi bản phát hành lên Google Play, nhóm Android/backend/release nên đối chiếu:

- **Library/version:** dùng Billing Library được Play Console hỗ trợ; nếu chuyển PBL 7/8 → 9 thì cập nhật API bị loại, không dùng `SkuDetails` hay `queryPurchaseHistoryAsync`. Xem [release notes](https://developer.android.com/google/play/billing/release-notes).
- **Một BillingClient active:** không tạo listener khác nhau ở mỗi Composable hoặc Activity; quản lý kết nối và auto reconnection đúng lifecycle.
- **Foreground query:** khi kết nối thành công và app foreground, query cả `INAPP`/`SUBS`; không chỉ dựa trên purchase flow callback.
- **Trạng thái purchase:** PENDING không grant/ack; PURCHASED chuyển lên backend xác minh; USER_CANCELED không revoke quyền đang có.
- **Prepaid pending:** nếu app bán prepaid subscription có pending, cấu hình hỗ trợ pending plans phù hợp và xử lý chuyển trạng thái hoàn tất/hủy.
- **Server-side verify:** Developer API xác minh package, product IDs, token, trạng thái, expiry, eligibility/owner; không giữ service-account key trong APK.
- **Ownership:** app account A/B được phân tách; token không tự chuyển người dùng khi Play account trùng; out-of-app purchase thiếu mapping cần claim có xác minh.
- **Idempotency:** ledger unique theo purchase token; RTDN dedup messageId; consumable credit grant đúng một lần/token.
- **Acknowledge/consume:** làm sau fulfillment hợp lệ, job có retry bền vững và cảnh báo hạn ba ngày; subscription renewal không ack lại nếu không có purchase token mới.
- **Subscription lifecycle:** CANCELED còn hạn giữ quyền, GRACE vẫn giữ quyền, ON_HOLD/PAUSED/EXPIRED xử lý đúng; RECOVERED khôi phục sau verify.
- **Thay gói:** xử lý `linkedPurchaseToken`, token mới, line items, deferred replacement và thời điểm hiệu lực; không dùng một Boolean `isAutoRenewing` cũ làm quyết định.
- **RTDN:** cấu hình Pub/Sub, lưu event bền vững, xử lý duplicate/out-of-order, verify qua Developer API, có periodic reconciliation dự phòng.
- **Refund/void:** có quy trình Voided Purchases API và nguồn sự thật để thu hồi entitlement đúng token; không dựa chỉ trên danh sách query hiện có.
- **Room/UI:** chỉ cache snapshot đã xác minh, theo `appUserId`; giới hạn offline, serverRevision/generation và guard chống response cũ A hiện trên B.
- **UX:** hiển thị trạng thái đang xác minh, thanh toán chờ, grace/hold, không có quyền, khôi phục và quản lý thuê bao **riêng biệt**.
- **Dữ liệu người dùng:** hết Pro không tự xóa ghi chú offline hoặc outbox khi điều khoản chưa cho phép; backend vẫn enforce các API cần Pro.
- **Bảo mật:** không log token/secret/order payload nhạy cảm; sử dụng HTTPS, auth, least privilege và privacy policy/Data safety phản ánh dữ liệu giao dịch/SDK thực tế.
- **Kiểm thử:** license testers, Play Billing Lab, cài lại, đổi thiết bị, app đóng lúc pending hoàn tất, lỗi API, RTDN trùng, A→B, hold/recover, cancel/expiry, refund và ack timeout.
- **Theo dõi vận hành:** alert purchase verify failures, RTDN lag, số ack chưa xử lý gần thời hạn, mismatch ledger và số trường hợp restore thất bại.
- **Release:** test build thực được phân phối và sản phẩm Play Console tương ứng; bảo đảm UI pricing/subscription disclosures và chính sách Google Play được cập nhật trước rollout.

## 16. Ghi nhớ và tài liệu chính thức

**Khôi phục Pro không phải việc tái tạo một biến Boolean.** Khi app khởi động, cài lại hoặc quay về foreground, `BillingClient.queryPurchasesAsync` giúp tìm giao dịch còn liên quan. Tuy nhiên, quyền lợi phải đến từ **backend đã xác minh Google Play** và gắn đúng **app account**; purchase token được xử lý **idempotent**.

**Thay đổi subscription có ý nghĩa khác nhau:** hủy tự động gia hạn thường **vẫn được dùng đến hết kỳ**; grace **vẫn dùng được**; hold/paused/expired **không có quyền từ thuê bao đó**; recovered có thể **khôi phục quyền trên cùng token**. RTDN là tín hiệu đi đối soát **trạng thái mới nhất**, không phải lệnh bật/tắt Pro chỉ dựa trên tên event.

**Acknowledge/consume là bước giao hàng**, không phải bằng chứng quyền vĩnh viễn. Hoàn tiền và revoke phải được xử lý ngay cả với một token đã được acknowledge. Room/Compose chỉ trình bày snapshot có kiểm soát, không thay authorization backend. Hệ thống tốt giúp người dùng **không phải trả tiền lần nữa** để lấy lại quyền đã mua hợp lệ, đồng thời không để một token tạo credit/entitlement trùng hoặc cấp quyền cho tài khoản khác.

### Tài liệu tham khảo chính thức — rà soát theo ngày phát hành

- [Android Developers — Integrate the Google Play Billing Library](https://developer.android.com/google/play/billing/integrate): BillingClient, purchase listener, `queryPurchasesAsync`, PENDING/PURCHASED, grant và acknowledge/consume.
- [Android Developers — Google Play Billing Library release notes](https://developer.android.com/google/play/billing/release-notes): bản 9.2.1 (08/12/2026) và API mới/loại bỏ API cũ.
- [Android Developers — Migrate to PBL 9](https://developer.android.com/google/play/billing/migrate-gpblv9): thay đổi so với PBL 7/8, `PendingPurchasesParams` và các API query mới.
- [Android Developers — Billing version deprecation FAQ](https://developer.android.com/google/play/billing/deprecation-faq): mốc phiên bản được hỗ trợ khi đăng app/update.
- [Android Developers — Subscription lifecycle](https://developer.android.com/google/play/billing/lifecycle/subscriptions): cancel, grace, hold, pause, expire, recovered và `subscriptionsv2.get`.
- [Android Developers — Sell subscriptions](https://developer.android.com/google/play/billing/subscriptions): base plans, offers, pending prepaid, deferred replacement, `linkedPurchaseToken`.
- [Android Developers — Subscription management by users](https://developer.android.com/google/play/billing/subscription-management-actions): quản lý/hủy/restore gia hạn bằng Play-managed flow trong PBL 9.2.1+.
- [Android Developers — One-time purchase lifecycle](https://developer.android.com/google/play/billing/lifecycle/one-time): RTDN, sản phẩm không tiêu hao/tiêu hao, Google API productsv2 và refund.
- [Android Developers — Integrate Play with your secure backend](https://developer.android.com/google/play/billing/backend): Pub/Sub RTDN và backend verification.
- [Android Developers — Fight fraud and abuse](https://developer.android.com/google/play/billing/security): purchase token unique, verify owner, chống claim chéo account và Voided Purchases API.
- [Android Developers — Test your billing integration](https://developer.android.com/google/play/billing/test): license testers, Play Billing Lab, pending và subscription lifecycle QA.
- [Google Play Developer API — Subscriptions V2](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.subscriptionsv2/get): nguồn trạng thái thuê bao mới nhất.
- [Google Play Developer API — One-time product purchases V2](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.productsv2/getproductpurchasev2): verify token một lần và trạng thái mua.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): cache snapshot theo tài khoản, transaction và migration.
- [Android Developers — Compose lifecycle-aware state](https://developer.android.com/develop/ui/compose/state): Flow/StateFlow và hiển thị entitlement theo vòng đời.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): retry công việc thiết bị có thể trì hoãn; không thay backend RTDN/ack.
