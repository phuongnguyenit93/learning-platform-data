# Hoàn tất xác nhận giao dịch theo yêu cầu của loại sản phẩm

> **Học phần:** Giao dịch mở rộng  
> **Ngữ cảnh:** `ANDROID_APPLICATION_DEVELOPMENT` — phát triển ứng dụng Android bằng Kotlin và Jetpack Compose; tổ chức màn hình bằng ViewModel/luồng dữ liệu, lưu ghi chú trong Room, đồng bộ offline bằng WorkManager, kiểm thử trên thiết bị và phát hành qua Google Play. Bài này đi sâu vào **bước hoàn tất giao dịch sau khi mua**: xác minh thanh toán, **cấp quyền lợi**, và gọi **acknowledge** hoặc **consume** đúng loại sản phẩm trong Google Play Billing.  
> **Phạm vi:** Các sản phẩm số được bán qua hệ thống thanh toán Google Play. Không dùng ví dụ để thay thế quy định về giao dịch ngoài Play, thuế, hóa đơn hoặc chính sách phân phối của từng thị trường.

## 1. Bài toán: một ứng dụng ghi chú có ba sản phẩm số

Giả sử ứng dụng ghi chú bán ba sản phẩm minh họa:

| Mã sản phẩm | Người dùng nhận được | Loại về mặt nghiệp vụ |
|---|---|---|
| `notes_pro_lifetime` | Mở khóa tính năng Pro **vĩnh viễn**. | **Non-consumable one-time product**. |
| `ai_credits_100` | Thêm **100 lượt xử lý tài liệu** vào ví tài khoản. | **Consumable one-time product**. |
| `notes_pro_monthly` | Quyền Pro trong **thời gian subscription còn hiệu lực**. | **Subscription**. |

Ba sản phẩm đều có thể tạo một giao dịch Google Play, nhưng hành động hoàn tất **không giống nhau**:

- `notes_pro_lifetime`: kiểm tra đã mua hợp lệ, cấp quyền Pro vĩnh viễn, rồi **acknowledge** nếu chưa xác nhận.
- `ai_credits_100`: kiểm tra đã mua hợp lệ, cộng chính xác số lượt được mua **một lần**, rồi **consume** để đánh dấu đã xử lý và cho phép mua tiếp. Consume đồng thời đáp ứng nghĩa vụ acknowledge.
- `notes_pro_monthly`: khi một **giao dịch subscription mới cần xác nhận** được hoàn tất, cấp entitlement theo kỳ/gói đã xác minh rồi **acknowledge**; các kỳ auto-renew thông thường **không cần acknowledge lại**, nhưng vẫn phải cập nhật hạn dùng/trạng thái.

Nếu app chỉ hiện “Thanh toán thành công!” rồi không xác nhận đúng hạn, Google Play có thể hoàn tiền và thu hồi quyền lợi. Nếu app xác nhận trước khi thực sự cấp quyền lợi hoặc khi giao dịch còn `PENDING`, trạng thái giữa người dùng, backend và Google Play có thể bị sai.

## 2. Mục tiêu sau bài

Bạn sẽ có thể:

1. Phân biệt rõ **purchase**, **payment state**, **entitlement**, **acknowledgement** và **consumption**.
2. Quyết định đúng việc cần gọi sau một giao dịch theo **loại sản phẩm và tình trạng giao dịch**, không theo tên SKU.
3. Giải thích vì sao chỉ xử lý `PURCHASED`; không cấp quyền hoặc finalize giao dịch `PENDING`.
4. Hiểu thời hạn xác nhận thường là **3 ngày**, thời điểm bắt đầu và ngoại lệ quan trọng của **prepaid subscription ngắn hạn**.
5. Dùng Play Billing Library phía Android để nhận sự kiện, `queryPurchasesAsync` và chuyển purchase token đến backend an toàn.
6. Triển khai nghiệp vụ backend **verify → grant durable entitlement → acknowledge/consume** với idempotency.
7. Phân biệt server API `purchases.products.acknowledge`, `purchases.products.consume` và `purchases.subscriptions.acknowledge`.
8. Xử lý callback trùng, process death, mất mạng, token đã hoàn tất, refund/revoke và RTDN đến trễ.
9. Phân vùng quyền lợi của tài khoản A/B, không để một token bị cộng điểm ở hai tài khoản.
10. Kiểm thử consumable, non-consumable, subscription, pending, sandbox, phục hồi và các lỗi có thể gây thiệt hại tài chính.
11. Hiển thị UI rõ “Đang chờ thanh toán”, “Đang xác minh”, “Đã cấp quyền” và “Cần hỗ trợ” trong Compose.
12. Biết phần nào phải kiểm tra lại trong tài liệu Google Play khi nâng Billing Library.

## 3. Thuật ngữ không được đánh đồng

| Thuật ngữ | Ý nghĩa | Có tự chứng minh giao dịch hoàn tất? |
|---|---|---|
| `purchaseToken` | Định danh/bằng chứng dùng để truy vấn, xác minh giao dịch với Google Play. | **Không**, phải hỏi Google Play trạng thái thực. |
| `PURCHASED` | Google Play báo giao dịch ở trạng thái mua thành công. | Là điều kiện cần trước fulfillment, **chưa** thay backend verification. |
| `PENDING` | Chưa hoàn tất bước thanh toán/phê duyệt cần thiết. | **Không**, chưa cấp quyền. |
| `entitlement` | Quyền truy cập hoặc giá trị sản phẩm mà **hệ thống của bạn** đã cấp. | Là trạng thái nghiệp vụ, phải lưu bền vững. |
| `acknowledge` | Thông báo Google Play rằng app đã xử lý và cấp quyền lợi. | Không tự tạo ra quyền Pro/credits trong database app. |
| `consume` | Đánh dấu one-time product đã tiêu thụ để có thể mua lại; **cũng được tính là acknowledge**. | Không tự bảo đảm credits đã cộng đúng một lần. |
| `orderId` | Tham chiếu đơn hàng trong một số tình huống thanh toán. | **Không** làm idempotency key đáng tin cho mọi purchase. |
| `RTDN` | Real-time Developer Notification: tín hiệu vòng đời mua hàng gửi đến backend. | **Không**, phải gọi Google Play Developer API kiểm trạng thái. |

**Sai lầm cốt lõi:** nghĩ rằng `BillingClient.acknowledgePurchase()` hoặc `consumeAsync()` “cấp sản phẩm” thay ứng dụng. Hai API này chỉ thông báo/xử lý trạng thái với Google Play; app vẫn phải có ledger entitlement riêng.

## 4. Quy trình chuẩn: verify → grant → finalize

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant APP as Android BillingClient
    participant BACK as Backend xác thực
    participant PLAY as Google Play Developer API
    participant DB as Entitlement DB
    U->>APP: Xác nhận mua
    APP-->>BACK: purchaseToken + app session
    BACK->>PLAY: Truy vấn giao dịch mới nhất
    PLAY-->>BACK: Trạng thái, product, owner/quantity, ack/consume
    BACK->>BACK: Kiểm package, SKU, state, owner, fraud
    alt PURCHASED và hợp lệ
        BACK->>DB: Transaction cấp quyền/credits một lần
        DB-->>BACK: Đã commit durable
        BACK->>PLAY: ACK hoặc CONSUME theo loại
        PLAY-->>BACK: Kết quả finalization
        BACK->>DB: Ghi nhận completed hoặc retry
        BACK-->>APP: Entitlement hiện hành
        APP-->>U: Đã nhận quyền lợi
    else PENDING
        BACK-->>APP: Chưa hoàn tất, không cấp quyền/ACK
    else Không hợp lệ
        BACK-->>APP: Từ chối và xử lý lỗi/hoàn tiền
    end
```

**Thứ tự là ranh giới trách nhiệm:**

1. **Phát hiện** giao dịch từ Android hoặc RTDN.
2. **Xác minh** với Google Play từ backend tin cậy.
3. **Cấp quyền lợi một lần**, lưu bằng transaction.
4. **Xác nhận/tiêu thụ với Google Play** theo loại sản phẩm sau khi đã cấp được quyền.
5. **Reconcile/retry** nếu bước số 4 lỗi; không cấp thêm quyền lợi mỗi lần retry.
6. **Theo dõi refund/void/revoke** và điều chỉnh entitlement theo policy.

Google Play khuyến nghị xử lý phía backend để giảm nguy cơ mất xác nhận khi app offline hoặc không mở lại. Không nhúng khóa Google Play Developer API/service account vào APK.

## 5. Bảng quyết định quan trọng nhất

| Loại | Ví dụ | Sau verify `PURCHASED` và grant thành công | Không nên làm |
|---|---|---|---|
| **Consumable one-time** | 100 AI credits, tiền ảo trong app. | **CONSUME** (server `purchases.products.consume` hoặc client `consumeAsync` theo kiến trúc). | Không chỉ ACK rồi quên consume nếu cần bán lại; không consume trước khi cộng quyền lợi bền vững. |
| **Non-consumable one-time** | Pro vĩnh viễn, tắt quảng cáo vĩnh viễn. | **ACKNOWLEDGE** (server `purchases.products.acknowledge` hoặc client `acknowledgePurchase`). | Không consume: có thể làm mất semantics sở hữu/khôi phục. |
| **Subscription mới** | Pro hàng tháng, đăng ký gói mới. | **ACKNOWLEDGE** khi giao dịch/token mới cần xác nhận. | Không consume subscription; không ACK nếu `PENDING`. |
| **Auto-renewal thông thường** | Gia hạn gói Pro hàng tháng. | **Cập nhật entitlement/expiry/state** từ server; thường **không ACK riêng cho mỗi renewal**. | Không dùng tín hiệu renewal như giao dịch mua mới để cấp gấp đôi credits. |
| **Prepaid plan top-up** | Mua thêm kỳ của gói trả trước. | **ACKNOWLEDGE top-up** theo deadline tương ứng. | Không mặc định top-up đã được xác nhận vì gói ban đầu đã ACK. |
| **PENDING của bất kỳ loại được hỗ trợ** | Thanh toán chờ tiền mặt/duyệt. | Chờ; báo pending; xác minh lại khi có tín hiệu. | **Không** grant, ACK hoặc consume. |
| **Đã ACK/đã consume** | Callback nhận trùng. | Bỏ qua finalization đã xong; đối chiếu entitlement một lần. | Không xem callback trùng là lượt mua mới. |
| **Rejected/refunded/revoked** | Mua gian lận, hoàn tiền. | Không cấp mới; reconciliation/revoke theo chính sách. | Không ACK để “chữa lỗi” thanh toán chưa hợp lệ. |

**Chính sách sản phẩm được quyết định ở catalog/backend**, không tin tuyệt đối loại sản phẩm hoặc tên SKU mà client tự gửi.

## 6. Thời hạn ACK: ba ngày không phải quy tắc áp dụng máy móc cho mọi trường hợp

Theo tài liệu Google Play Billing:

- Đối với giao dịch đã hoàn tất cần xử lý, xác nhận thường phải trong **3 ngày**; nếu không, giao dịch có thể **bị hoàn tiền và thu hồi**.
- Với giao dịch `PENDING`, đồng hồ xác nhận **chỉ bắt đầu khi giao dịch chuyển sang `PURCHASED`**, không tính thời gian đang chờ thanh toán.
- **Prepaid subscription plan từ một tuần trở lên** phải ACK trong **3 ngày**.
- **Prepaid plan ngắn hơn một tuần** phải ACK trong **một nửa thời lượng gói**: ví dụ gói 3 ngày → thời hạn **1,5 ngày**.
- **Prepaid top-up** cũng là giao dịch cần ACK theo yêu cầu; không dùng ACK gói cũ thay cho top-up.
- Quy trình thực tế nên hoàn thành **ngay khi quyền lợi đã được cấp**, không đợi gần deadline mới chạy job.

```text
Ví dụ: One-time product
T0: PENDING  ------(5 ngày chờ)------>  T1: PURCHASED
                                           |
                                           | ACK/CONSUME sớm
                                           | Cửa sổ thường: 3 ngày từ T1
                                           v
                                        Completed

Ví dụ: Prepaid plan 3 ngày
T1: PURCHASED → ACK trong 1,5 ngày kể từ mốc được tính
```

**Tại sao phải có retry độc lập trên server?** App có thể bị kill, logout, mất mạng hoặc không bao giờ mở lại. Nếu chỉ để Activity gọi ACK thì bạn không kiểm soát được deadline.

Nguồn đối chiếu: [Integrate the Google Play Billing Library](https://developer.android.com/google/play/billing/integrate), [About subscriptions — prepaid acknowledgement](https://developer.android.com/google/play/billing/subscriptions).

## 7. Phân biệt one-time product consumable và non-consumable

Trong Google Play, cả hai đều là one-time products; **ứng dụng quyết định mô hình entitlement và cơ chế tiêu thụ** theo sản phẩm đã cấu hình.

**Consumable**:

- Có thể mua lại sau khi giao dịch trước được consume.
- Thường cộng vào số dư/quyền sử dụng có thể cạn.
- Mỗi **purchaseToken hợp lệ** chỉ được credit một lần, kể cả callback trùng.
- Một lần mua có thể có **quantity lớn hơn 1** nếu sản phẩm hỗ trợ multi-quantity; credit theo quantity đã được Play xác minh.

**Non-consumable**:

- Một lần mua hợp lệ cho quyền không cần tiêu thụ để mua lại.
- `isAcknowledged` không đồng nghĩa quyền đang được app cấp theo user B; account attribution vẫn cần.
- Khi restore, query + server verification giúp khôi phục quyền mua; không tự cộng quyền từ một String lưu trong DataStore.
- Nếu giao dịch bị void/refund, quyền có thể cần bị thu hồi theo điều kiện sản phẩm và chính sách.

**Đừng dùng `consumeAsync` chỉ vì muốn test mua lại một non-consumable**: đó là thay đổi semantics sở hữu, không phải bước “reset sandbox” chung cho mọi loại.

## 8. Subscription: ACK không phải toàn bộ việc quản lý thuê bao

Subscription có nhiều trạng thái vòng đời, không chỉ `PURCHASED` hoặc `PENDING`. Backend cần theo dõi:

| Trạng thái subscription | Quyền Pro thường xử lý thế nào? |
|---|---|
| **ACTIVE** | Cho truy cập trong thời gian đã xác minh. |
| **CANCELED nhưng chưa hết hạn** | Người dùng thường còn quyền tới hết kỳ đã trả, không khóa ngay vì tắt tự gia hạn. |
| **IN_GRACE_PERIOD** | Theo chính sách Play, thường tiếp tục quyền khi đang thử thu thanh toán. |
| **ON_HOLD** | Thông thường tạm ngừng quyền do vấn đề thanh toán. |
| **PAUSED** | Không cấp quyền trong kỳ tạm dừng theo lifecycle. |
| **EXPIRED** | Quyền hết hiệu lực theo kỳ. |
| **PENDING của prepaid** | Chưa cấp quyền của giao dịch chưa hoàn tất. |

**ACK là xác nhận một purchase cần ACK**; **entitlement subscription** lại là quyền sử dụng biến đổi theo `subscriptionState`, line items và `expiryTime`. Một subscription đã ACK từ tháng trước **không chứng minh hôm nay vẫn ACTIVE**.

- Đăng ký mới có purchase token mới cần được kiểm xử lý/ACK.
- Gia hạn auto-renew thông thường **không cần ACK riêng mỗi kỳ**.
- Upgrade/downgrade/re-signup hoặc token mới cần kiểm status ACK, không áp công thức “chỉ lần mua đầu đời” cho mọi trường hợp.
- Prepaid top-up phải xác nhận theo yêu cầu riêng.
- Trường hợp **deferred replacement** có thể tạo token mới và entitlement cũ còn hiệu lực trong giai đoạn chuyển; backend phải kiểm line items, `linkedPurchaseToken` và thời điểm thay đổi quyền trước khi ACK đúng transaction. Không tự mở quyền gói mới ngay khi user chỉ đặt lịch chuyển ở kỳ sau.

**Tính đúng quyền theo trạng thái mới nhất của Google Play**, không chỉ xử lý một lần trong callback UI.

Nguồn: [About subscriptions](https://developer.android.com/google/play/billing/subscriptions).

## 9. One-time product có thể có quantity > 1

Giả sử user mua gói `ai_credits_100` với **quantity=3**:

```text
1 purchaseToken T
productId = ai_credits_100
quantity = 3

Entitlement cần cấp:
3 × 100 = 300 credits

Sau khi cấp durable 300 credits:
CONSUME đúng purchaseToken T một lần
```

**Không xử lý theo “một token luôn bằng một đơn vị sản phẩm”** khi hỗ trợ multi-quantity. Tuy nhiên cũng **không** cấp thêm 300 nếu callback của T đến ba lần.

Backend phải kiểm quantity theo **API Play**, không lấy số lượng do client tự gửi. Với sản phẩm có nhiều line items/entitlements, cần xét từng dòng được verify và policy chống cộng trùng tổng quyền.

Không bật multi-quantity trong Play Console cho sản phẩm chưa có logic này. Một non-consumable Pro lifetime thường không có ý nghĩa mua ba bản cho cùng một account.

## 10. Purchase token là khóa cho idempotency, không dùng orderId

Các tình huống có thể xảy ra:

- `onPurchasesUpdated` phát cùng token hai lần vì kết nối hoặc Activity được tạo lại.
- `queryPurchasesAsync` trả lại token đã được xử lý.
- RTDN gửi lại cùng một sự kiện (at-least-once delivery).
- Worker retry sau HTTP 503.
- Hai thiết bị của cùng tài khoản cùng phát hiện một purchase.
- Một số loại quyền/mã ưu đãi không có `orderId`.

Dùng khóa duy nhất hợp lý ở backend:

```text
UNIQUE (playPackageName, purchaseTokenHash)

PurchaseLedger:
  packageName
  purchaseTokenHash
  verifiedProduct / lineItem details
  assignedAccountId
  purchaseState
  entitlementGranted
  grantQuantity
  finalizationKind = ACK | CONSUME
  finalizationState = NOT_REQUIRED | DUE | DONE | RETRY
  verifiedAt
  lastAttemptAt
  auditMetadata
```

`purchaseTokenHash` là khóa tra cứu nội bộ từ token đủ entropy; backend vẫn cần giữ token gốc trong kho bảo vệ hoặc cơ chế đọc bảo mật phù hợp nếu phải gọi Google Play API lại. Không dùng hash như token gửi Google Play.

**Không log full purchase token**, không dùng nó làm user-facing ID, không nhét vào Analytics/Crashlytics/notification. Token là dữ liệu nhạy cảm cần giữ ở backend hoặc truyền qua HTTPS từ client đã xác thực.

Nguồn: [Fight fraud and abuse](https://developer.android.com/google/play/billing/security).

## 11. Phát hiện purchase qua nhiều đường — đừng phụ thuộc một callback

Google Play có thể báo mua hàng qua:

- `PurchasesUpdatedListener` khi một billing flow trả về hoặc khi app đang sống nhận cập nhật.
- `BillingClient.queryPurchasesAsync()` khi app mở lại/`onResume`/reconnect — phát hiện mua thành công nhưng callback bị bỏ lỡ.
- **RTDN** gửi tới backend (Google Cloud Pub/Sub) — biết về pending completion, renewals, cancels, refunds và sự kiện cần reconcile.
- Backend đối soát định kỳ với Google Play Developer API khi hệ thống cần.

```mermaid
flowchart TD
    A["onPurchasesUpdated"] --> E["Backend ingest(token)"]
    B["queryPurchasesAsync INAPP/SUBS"] --> E
    C["RTDN: Pub/Sub"] --> F["Backend query Play API"]
    D["Recovery / reconciliation"] --> F
    E --> F
    F --> G{"Purchase hợp lệ?"}
    G -->|PENDING| H["Pending; chưa grant"]
    G -->|PURCHASED| I["Transaction grant once"]
    I --> J["ACK hoặc CONSUME + retry"]
    G -->|CANCELED/REVOKED| K["Reconcile / revoke"]
```

**RTDN là tín hiệu, không phải dữ liệu authoritative đầy đủ.** Sau khi nhận, backend hỏi Google Play trạng thái hiện tại. Một RTDN đến trễ không được ghi đè trạng thái mới hơn bằng snapshot cũ.

Đừng thiết kế đơn giản rằng “user nhấn mua thì listener chắc sẽ chạy trước timeout”, vì người dùng có thể hoàn tất ở thiết bị khác hoặc khi app chưa mở.

## 12. Phần Android: cấu hình BillingClient có pending support

Ví dụ Kotlin minh họa cho phiên bản Play Billing Library mới, nơi `PendingPurchasesParams` hỗ trợ khai các loại pending purchases phù hợp:

```kotlin
import android.content.Context
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.PendingPurchasesParams
import com.android.billingclient.api.Purchase
import com.android.billingclient.api.PurchasesUpdatedListener

class NotesBillingController(
    context: Context,
    private val onPurchaseObserved: (Purchase) -> Unit,
    private val onBillingError: (Int) -> Unit
) {
    private val listener = PurchasesUpdatedListener {
            result, purchases ->
        if (result.responseCode ==
            BillingClient.BillingResponseCode.OK
        ) {
            purchases.orEmpty().forEach(onPurchaseObserved)
        } else {
            onBillingError(result.responseCode)
        }
    }

    val client: BillingClient =
        BillingClient.newBuilder(context.applicationContext)
            .setListener(listener)
            .enablePendingPurchases(
                PendingPurchasesParams.newBuilder()
                    .enableOneTimeProducts()
                    .build()
            )
            .build()
}
```

**Đây là ví dụ cấu hình, chưa có** connect/disconnect lifecycle, BillingClientStateListener, product details/offer selection và purchase flow. Nếu bán **prepaid subscriptions có pending**, kiểm thêm cấu hình enable prepaid plans mà phiên bản Play Billing Library tương ứng yêu cầu.

Không dùng `BillingResponseCode.OK` như bằng chứng sản phẩm đã được cấp: đó chỉ là kết quả thao tác billing; vẫn phải kiểm `purchase.purchaseState` và backend verification.

Khi nâng Billing Library, kiểm API/khả năng tương thích theo tài liệu chính thức thay vì cố định một ví dụ cũ. Phiên bản mới có thể thay đổi các overload, yêu cầu khởi tạo và chính sách hỗ trợ.

## 13. Phản ứng với PURCHASED và PENDING trong callback

Phân loại bằng một handler không cấp quyền trực tiếp:

```kotlin
import com.android.billingclient.api.Purchase

sealed interface PurchaseObservation {
    data class ReadyForVerification(
        val token: String,
        val productIds: List<String>
    ) : PurchaseObservation

    data class WaitingForPayment(
        val token: String
    ) : PurchaseObservation

    data object Unavailable : PurchaseObservation
}

fun classifyPurchase(purchase: Purchase): PurchaseObservation =
    when (purchase.purchaseState) {
        Purchase.PurchaseState.PURCHASED ->
            PurchaseObservation.ReadyForVerification(
                token = purchase.purchaseToken,
                productIds = purchase.products
            )

        Purchase.PurchaseState.PENDING ->
            PurchaseObservation.WaitingForPayment(
                token = purchase.purchaseToken
            )

        else ->
            PurchaseObservation.Unavailable
    }
```

Ứng dụng gửi `ReadyForVerification` tới backend đã xác thực bằng HTTPS; **đừng lấy `productIds` phía client làm nguồn giá hoặc quyền cuối**. Backend truy vấn Play API và áp catalog/quyền thực.

Nếu `PENDING`:

- Không bật Pro, không cộng credits.
- Hiển thị “Đang chờ hoàn tất thanh toán” cùng hướng dẫn phù hợp.
- Không acknowledge/consume.
- Lưu **metadata trạng thái** ở backend nếu cần theo dõi, nhưng không lưu token ở Room/WorkManager Data bừa bãi.
- Requery/reconcile khi hệ thống báo hoàn tất.

Nếu user hủy purchase flow và Play trả mã `USER_CANCELED`, không coi đó là `PURCHASED`. Đừng báo “đã thanh toán” chỉ vì billing dialog đã đóng.

## 14. Query purchases khi app quay lại

Một app có thể mất callback vì process death, mất mạng hoặc user thanh toán trên thiết bị khác. Khi BillingClient kết nối hợp lệ, query các loại sản phẩm có thể sở hữu:

```kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.Purchase
import com.android.billingclient.api.QueryPurchasesParams

fun queryOwnedPurchases(
    client: BillingClient,
    productType: String,
    onFound: (List<Purchase>) -> Unit,
    onError: (Int) -> Unit
) {
    val params = QueryPurchasesParams.newBuilder()
        .setProductType(productType)
        .build()

    client.queryPurchasesAsync(params) { result, purchases ->
        if (result.responseCode ==
            BillingClient.BillingResponseCode.OK
        ) {
            onFound(purchases)
        } else {
            onError(result.responseCode)
        }
    }
}
```

Gọi cho:

```kotlin
queryOwnedPurchases(
    client,
    BillingClient.ProductType.INAPP,
    onFound = ::processObservedPurchases,
    onError = ::reportBillingQueryError
)

queryOwnedPurchases(
    client,
    BillingClient.ProductType.SUBS,
    onFound = ::processObservedPurchases,
    onError = ::reportBillingQueryError
)
```

Hai callback được truyền là functions của ứng dụng cần định nghĩa. Bảo đảm client ready/kết nối trước khi query, không chồng vô hạn các truy vấn khi Activity liên tục resume.

**Giới hạn quan trọng:** purchase của consumable **đã consume** thường không còn xuất hiện như một sản phẩm đang sở hữu trong `queryPurchasesAsync`; backend ledger mới là nguồn phục hồi credits. Một danh sách rỗng **không có nghĩa người dùng chưa từng mua hàng**.

Ngoại lệ cross-sell: nếu sản phẩm được bán qua hosting app nhưng thuộc owning app khác, query của hosting app không trả về mua hàng đó; xử lý cần qua backend/RTDN và API bằng package của owning app.

Nguồn: [Integrate Google Play with your server backend](https://developer.android.com/google/play/billing/backend).

## 15. Android không tự finalize khi nhận PURCHASED

Anti-pattern:

```kotlin
fun onPurchasesUpdatedUnsafe(purchase: Purchase) {
    // SAI: phản hồi PURCHASED không đủ để cấp quyền/consume.
    localCredits += 100

    billingClient.consumeAsync(
        ConsumeParams.newBuilder()
            .setPurchaseToken(purchase.purchaseToken)
            .build()
    ) { _, _ -> }
}
```

Tại sao sai:

- Không kiểm `PENDING`.
- Không xác minh package/product/owner/quantity/voided.
- Không lưu credit transaction bền vững; app crash sau consume có thể mất quyền của user.
- Callback trùng có thể cộng credits hai lần.
- Có thể consume non-consumable do dựa vào action sai.
- Mọi `BillingResult` callback đều bị bỏ qua.
- Không có backend reconciliation khi app không mở.

**Không chữa bằng cách chỉ thêm `if (isAcknowledged) return`**: trạng thái đã ACK không chứng minh entitlement đã được cấp trong database ứng dụng, và consumable sau consume cũng có lifecycle khác.

## 16. Backend API: chỉ chuyển token + account session an toàn

Một request client gửi backend:

```kotlin
data class PurchaseVerificationRequest(
    val purchaseToken: String,
    val reportedProductIds: List<String>
)

data class PurchaseVerificationResponse(
    val state: String,
    val message: String
)

interface PurchaseBackendApi {
    @POST("v1/billing/verify-purchase")
    suspend fun verifyPurchase(
        @Body request: PurchaseVerificationRequest
    ): PurchaseVerificationResponse
}
```

Các annotation `@POST`, `@Body` đến từ Retrofit và phải import trong project. Backend phải lấy **accountId từ phiên đã được xác thực**, không tin một `accountId` tự nhập trong JSON.

- Client token chỉ là input để backend gọi Google Play; không được dùng như quyền truy cập trực tiếp tới một note.
- Backend biết package name được phép, catalog SKU, mapping entitlement, purchase ownership và điều kiện phòng chống gian lận.
- `reportedProductIds` chỉ là gợi ý hỗ trợ chẩn đoán; **verified product lines của Google Play** mới quyết định.
- Phản hồi có thể là `PENDING`, `VERIFYING`, `GRANTED` hoặc `NEEDS_SUPPORT` theo API contract của bạn.
- UI chỉ hiện Pro/credits khi backend entitlement đã bền vững và được xác nhận phù hợp; không unlock premium chỉ vì local flag.

Không lưu service-account JSON hoặc Play Developer API credentials vào ứng dụng Android.

## 17. Domain model cho quyết định finalization

Tách logic quyền và thao tác Google Play thành mô hình có thể unit test:

```kotlin
enum class ProductKind {
    CONSUMABLE, NON_CONSUMABLE, SUBSCRIPTION
}

enum class VerifiedState {
    PENDING, PURCHASED, CANCELED
}

enum class FinalizationAction {
    WAIT, ACKNOWLEDGE, CONSUME, ALREADY_DONE, REJECT
}

data class VerifiedPurchase(
    val verifiedByPlayApi: Boolean,
    val state: VerifiedState,
    val kind: ProductKind,
    val entitlementCommitted: Boolean,
    val alreadyAcknowledged: Boolean,
    val alreadyConsumed: Boolean
)

fun decideFinalization(p: VerifiedPurchase): FinalizationAction {
    if (!p.verifiedByPlayApi) return FinalizationAction.REJECT
    if (p.state == VerifiedState.PENDING) {
        return FinalizationAction.WAIT
    }
    if (p.state != VerifiedState.PURCHASED) {
        return FinalizationAction.REJECT
    }
    if (!p.entitlementCommitted) {
        return FinalizationAction.WAIT
    }

    return when (p.kind) {
        ProductKind.CONSUMABLE ->
            if (p.alreadyConsumed) {
                FinalizationAction.ALREADY_DONE
            } else {
                FinalizationAction.CONSUME
            }

        ProductKind.NON_CONSUMABLE,
        ProductKind.SUBSCRIPTION ->
            if (p.alreadyAcknowledged) {
                FinalizationAction.ALREADY_DONE
            } else {
                FinalizationAction.ACKNOWLEDGE
            }
    }
}
```

Đây là **policy reducer đơn giản**, không là Play SDK API. Subscription đã chuyển thành các line items/renewals, plan mới, top-up và mua hàng phức tạp cần một lớp phân tích purchase lifecycle riêng **trước** reducer; hàm trên giả định đã biết chính xác transaction hiện tại có phải giao dịch cần ACK hay không. Không dùng `VerifiedState.PURCHASED` của một subscription renewal để ACK lại vô điều kiện.

Nói cách khác: **catalog + Play state + transaction history** quyết định loại hành động; reducer chỉ làm rõ trạng thái “chưa grant thì không finalize”.

## 18. Server-side Verify: không tin client nói đã thanh toán

Với one-time product, backend ưu tiên truy vấn **`purchases.productsv2.getproductpurchasev2`** để lấy trạng thái hiện thời/line items từ Google Play Developer API. Với subscription, backend dùng API phù hợp để đọc `subscriptionState`, expiry, line items và token liên quan, ví dụ **`purchases.subscriptionsv2.get`**.

Backend phải kiểm:

1. Token do Google Play công nhận, gắn đúng **package ứng dụng**.
2. Product IDs/line items thuộc catalog cho phép; giá trị quyền được map từ **server catalog**.
3. Purchase state đã `PURCHASED`, không phải pending/canceled/expired.
4. Owner account khớp hợp đồng account binding/`obfuscatedExternalAccountId` nếu cấu hình; không gửi quyền của A sang B.
5. Quantity và offer/plan đã được verify; không cấp amount theo request body.
6. Token chưa bị gắn và cấp quyền cho một tài khoản khác.
7. Không có trạng thái void/refund/revoke đã biết cần chặn quyền.
8. Với subscription, trạng thái hiện tại có thực sự cho phép quyền trong khoảng đang xét.
9. Response API có thể mới hơn RTDN; không overwrite bằng event cũ.
10. Quyền Google Play Developer API/secret chỉ tồn tại trên backend.

Một ví dụ mô tả response đã **chuẩn hóa bởi backend**, không phải JSON nguyên gốc từ Google:

```json
{
  "packageName": "com.example.notes",
  "tokenHash": "opaque-hash-only",
  "verifiedState": "PURCHASED",
  "products": [
    {
      "productId": "ai_credits_100",
      "quantity": 3,
      "kind": "CONSUMABLE"
    }
  ],
  "accountId": "account-A",
  "entitlementCommitted": false
}
```

Không tin tokenHash từ client để gọi API; backend tính tokenHash từ purchaseToken hợp lệ. JSON ở trên chỉ là **đối tượng nội bộ của dự án** để học kiến trúc.

## 19. Idempotency ở database: cộng credits đúng một lần

Một transaction ở backend (pseudocode, không giả định hệ quản trị DB cụ thể):

```text
BEGIN TRANSACTION

  lock PurchaseLedger(packageName, tokenHash)

  IF token already assigned to a different account:
      ROLLBACK and flag investigation

  IF entitlementGrant for this token already committed:
      DO NOT add credits again
      COMMIT without duplicate grant
  ELSE:
      validate current verified purchase snapshot
      quantity = quantityFromGooglePlay
      creditsToAdd = catalogUnitCredits * quantity
      INSERT unique entitlementGrant(tokenHash, accountId, creditsToAdd)
      UPDATE wallet SET balance = balance + creditsToAdd
      INSERT/UPDATE purchase ledger finalizationState = DUE
      COMMIT

AFTER COMMIT:
  invoke Google Play CONSUME for consumable
  mark finalization DONE on success
  otherwise schedule retry without re-granting credits
```

**Không đặt lời gọi HTTP Google Play trong transaction SQL dài.** Commit entitlement và ledger trước, gọi Play ngoài transaction, rồi ghi nhận finalization. Nếu hệ thống chết giữa chừng, retry chỉ hoàn thành thao tác còn thiếu.

Với nhiều line items, unique constraint phải đại diện **đúng đơn vị quyền** (purchase token và line item/entitlement khi cần) chứ không chỉ dựa vào string productId. Với một token quantity 3, grant 300 **một lần**, không phải 3 lần vì request được gửi lại.

## 20. Vì sao consume trước khi cấp credits là lỗi nguy hiểm?

Giả sử:

```text
T0: Google Play trả PURCHASED token T
T1: Android gọi consumeAsync(T) → Google Play ghi consumed
T2: App crash trước khi Room cộng 100 credits
T3: Người dùng mở lại app
T4: queryPurchasesAsync không còn trả T như purchase chưa consume
T5: App không có ledger → 100 credits có thể bị mất
```

Thiết kế an toàn hơn:

```text
Verify T (server)
→ Transaction grant 100 credits, ledger mark GRANTED/DUE
→ Call consume(T)
→ Record consumed DONE
→ nếu consume lỗi, retry từ ledger T, KHÔNG grant 100 lần hai
```

**Cảnh báo quan trọng:** nếu consumable đã được consume bằng hệ thống khác mà ledger chưa có grant, bạn cần một đường hỗ trợ/reconciliation phù hợp; chỉ đọc trạng thái owned hiện hành ở client là không đủ để chứng minh việc cũ đã được fulfillment.

Nếu chọn “chờ consume thành công mới phát entitlement” trong một client-only demo, Google Play có hướng dẫn xử lý trường hợp này, nhưng phải **theo dõi token bền vững và không làm mất giao dịch** khi mạng/process lỗi. Backend vẫn là lựa chọn khuyến nghị.

## 21. Vì sao acknowledge trước khi cấp quyền cũng sai?

Giả sử Pro lifetime mua thành công T, app gọi ACK ngay khi callback nhận về, nhưng backend chưa kịp tạo entitlement:

- Google Play tin rằng bạn đã xử lý giao dịch.
- User vẫn bị khóa tính năng Pro nếu grant thất bại.
- Một lỗi idempotency có thể khiến app không thử grant lại vì “đã acknowledged”.
- Support khó xác minh app đã thực sự cấp quyền hay chưa.

Thứ tự nên là **Play verify → entitlement commit → ACK**. Nếu ACK thất bại nhưng entitlement đã commit:

- UI có thể thể hiện quyền đã được cấp theo entitlement hợp lệ.
- Backend **phải retry ACK**, không cấp entitlement thêm lần nữa.
- Không trì hoãn vô hạn vì deadline.
- Nếu phát hiện giao dịch bị thu hồi/void, cập nhật quyền theo policy và thông báo minh bạch.

**ACK là bước xác nhận đã hoàn tất**, không phải nút “unlock premium” của app.

## 22. API server: ACK và consume đúng nhóm tài nguyên

| Giao dịch đã được verify | Google Play Developer API trên backend |
|---|---|
| Consumable one-time | `purchases.products.consume` |
| Non-consumable one-time | `purchases.products.acknowledge` |
| Subscription transaction cần ACK | `purchases.subscriptions.acknowledge` |

Trước khi gọi:

- Kiểm purchase token thuộc package chính xác.
- Kiểm `acknowledgementState` hoặc `consumptionState` theo API phù hợp, vì cùng giao dịch có thể đã được xử lý bởi lần retry trước.
- Chỉ chuyển bước finalization sang DONE khi đã xác minh **thành công hoặc trạng thái hiện tại tương đương đã hoàn tất**.
- Không coi lỗi timeout như bằng chứng chắc chắn API chưa thực hiện: server có thể đã xử lý nhưng response bị mất.
- Khi HTTP trả error "already consumed"/"already acknowledged", **truy vấn trạng thái hiện tại** rồi reconcile, không tự cấp lại quyền.

Google Play Developer API credentials cần ở backend với service account/permissions tối thiểu; Android app **không** được gọi API này bằng private service account JSON nhúng trong APK.

## 23. Phương án client-side ACK/consume khi không có backend

Với ứng dụng demo chỉ có client, Play Billing Library cung cấp các API trực tiếp. **Chỉ gọi sau khi app đã xác minh/cấp quyền theo thiết kế được chấp nhận**, không đặt callback này ngay trong `launchBillingFlow` mà bỏ qua business state.

### ACK cho non-consumable hoặc subscription cần ACK

```kotlin
import com.android.billingclient.api.AcknowledgePurchaseParams
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.Purchase

fun acknowledgeOnClientAfterGrant(
    billing: BillingClient,
    purchase: Purchase,
    entitlementAlreadyCommitted: Boolean,
    onResult: (Boolean) -> Unit
) {
    if (!entitlementAlreadyCommitted ||
        purchase.purchaseState != Purchase.PurchaseState.PURCHASED
    ) {
        onResult(false)
        return
    }

    if (purchase.isAcknowledged) {
        onResult(true)
        return
    }

    val params = AcknowledgePurchaseParams.newBuilder()
        .setPurchaseToken(purchase.purchaseToken)
        .build()

    billing.acknowledgePurchase(params) { result ->
        onResult(
            result.responseCode ==
                BillingClient.BillingResponseCode.OK
        )
    }
}
```

### Consume cho consumable đã được cấp quyền

```kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.ConsumeParams
import com.android.billingclient.api.Purchase

fun consumeOnClientAfterGrant(
    billing: BillingClient,
    purchase: Purchase,
    entitlementAlreadyCommitted: Boolean,
    onResult: (Boolean) -> Unit
) {
    if (!entitlementAlreadyCommitted ||
        purchase.purchaseState != Purchase.PurchaseState.PURCHASED
    ) {
        onResult(false)
        return
    }

    val params = ConsumeParams.newBuilder()
        .setPurchaseToken(purchase.purchaseToken)
        .build()

    billing.consumeAsync(params) {
            result, returnedToken ->
        // Kiểm cả BillingResult và token được callback trả về.
        onResult(
            result.responseCode ==
                BillingClient.BillingResponseCode.OK &&
                returnedToken == purchase.purchaseToken
        )
    }
}
```

**Chỉ nên dùng như ví dụ API**: các hàm này **không tự triển khai** backend verification, ownership, persisted retry, chống callback trùng, tiêu thụ trước khi Play xác nhận quyền, hoặc đường recover khi process chết. Không chạy cả server ACK và client ACK/consume đồng thời cho cùng token như hai chủ sở hữu độc lập.

**Mô hình production khuyến nghị:** server là chủ sở hữu quá trình verify/grant/finalize; client nhận entitlement qua backend và chỉ có thể dùng phương án client-side khi có quyết định kiến trúc rõ ràng.

## 24. Kiểm tra isAcknowledged đúng nhưng không đánh đồng với entitlement

`Purchase.isAcknowledged` cho biết trạng thái acknowledgement từ phía client response. Nó **không** nói:

- Hệ thống của bạn đã cộng 100 credits vào A.
- Quyền Pro lifetime đã gắn đúng account.
- Subscription đã hết hạn hay đang account hold.
- Consumable đã được tính một lần vào wallet.
- Token không từng bị refund sau đó.

Do đó:

```text
isAcknowledged == true
    ≠ backend account entitled
    ≠ paid subscription currently active
    ≠ consumable wallet balance correctly credited
```

Cũng không nên ACK lại chỉ vì backend ledger chưa có row, vì cần kiểm hiện trạng thái Play và phục hồi entitlement theo cơ chế đối soát, không phát thêm quyền lợi dựa trên cờ client.

## 25. Retry và bù lỗi: ba trạng thái độc lập

Một ledger nên có **trạng thái giao dịch** và **trạng thái finalize** riêng:

```text
Purchase lifecycle:
  OBSERVED
  PENDING
  VERIFIED_PURCHASED
  REJECTED/REVOKED

Entitlement lifecycle:
  NOT_GRANTED
  GRANTED
  SUSPENDED/REVOKED

Play finalization:
  NOT_DUE
  DUE
  IN_FLIGHT
  DONE
  RETRY
  TERMINAL_ERROR/INVESTIGATE
```

Ví dụ:

| Purchase | Entitlement | Finalize | Việc cần làm |
|---|---|---|---|
| PENDING | NOT_GRANTED | NOT_DUE | Chờ state change. |
| PURCHASED hợp lệ | GRANTED | DUE | ACK/consume đúng loại sớm. |
| PURCHASED hợp lệ | GRANTED | RETRY | Retry finalization, **không grant lại**. |
| PURCHASED hợp lệ | GRANTED | DONE | Không gửi duplicate fulfillment. |
| PURCHASED hợp lệ | NOT_GRANTED | NOT_DUE | Kiểm tra lỗi cấp quyền; không ACK sớm. |
| CANCELED/VOIDED | REVOKED/suspension | n/a | Reconcile user entitlement theo policy. |

Lỗi mạng/HTTP timeout có thể xảy ra ở **bất kỳ bước nào**. Retry cần backoff có giới hạn, audit metadata và cơ chế cảnh báo khi gần deadline; không chỉ log một thông báo rồi bỏ.

## 26. WorkManager và backend job: ai phải đảm bảo deadline?

Trong hệ sinh thái offline-first của ứng dụng:

- **WorkManager trên thiết bị** có thể xếp lịch gửi token/metadata tới backend khi mạng có; nhưng không chạy đúng thời điểm, không đánh thức app đã force-stop và không thể bảo đảm user mở lại trong hạn.
- **Backend job/queue** nên là nơi chủ động thực thi finalize Play API, retry và đối soát deadline.
- **RTDN** giúp backend biết về purchase mới hoặc chuyển trạng thái ngay cả khi app đóng.
- **Room** có thể lưu trạng thái UI không nhạy cảm “đang xác minh” cho trải nghiệm offline, nhưng không nên chứa private Google service account key.
- Khi client gửi token thành công, backend trả trạng thái đã nhận xử lý, **không hứa đã ACK** nếu backend còn đang retry.

```mermaid
flowchart LR
    A["Android Billing purchase token"] --> B["Backend ingest"]
    C["RTDN / Google PubSub"] --> B
    B --> D["Play API verification"]
    D --> E["Entitlement DB transaction"]
    E --> F["Backend durable finalize queue"]
    F --> G["Google Play ACK/CONSUME"]
    G --> H["Ledger DONE"]
    I["Android WorkManager"] -. "Fallback gửi token khi online" .-> B
```

WorkManager vẫn hữu ích khi mất mạng, nhưng **deadline thanh toán là trách nhiệm backend production** khi bạn có server. Một job định kỳ duy nhất mỗi ngày có thể quá chậm cho prepaid gói ngắn; hãy xếp lịch ngay khi hoàn tất và retry theo chính sách phù hợp.

## 27. Đơn hàng được mua ngoài ứng dụng hoặc trên thiết bị khác

Một trường hợp:

1. User A có tài khoản cùng Google Play account trên điện thoại và tablet.
2. Tablet mua subscription khi điện thoại offline.
3. App điện thoại không hề nhận `PurchasesUpdatedListener` lúc đó.
4. Backend vẫn có thể nhận RTDN và cập nhật entitlement.
5. Lần tiếp theo điện thoại online, UI đọc entitlement A mới từ backend.

**Không chỉ gắn quyền mua với Activity đã mở billing dialog.** Luồng khôi phục phải có server và account binding. `queryPurchasesAsync` khi app chạy lại cũng giúp phát hiện non-consumables/subscriptions hiện sở hữu.

Nếu mua ngoài app và không có `obfuscatedExternalAccountId`, backend **không tự đoán một tài khoản người dùng để gắn**; ứng dụng có thể cần bước chọn/link account có xác thực, đảm bảo một token không bị claim bởi hai tài khoản khác nhau.

Một lần mua trên Google Play account không tự động cho mọi account nội bộ trên cùng thiết bị hưởng quyền, trừ khi sản phẩm có chính sách chia sẻ quyền được thiết kế rõ.

## 28. Account A/B và ownership purchaseToken

Tình huống dễ bị khai thác:

```text
T0: User đang đăng nhập A, mua ai_credits_100, token T.
T1: Google Play trả PURCHASED.
T2: Client gửi token T để verify, mạng chậm.
T3: User logout A, đăng nhập B.
T4: Request T kết thúc.
T5: Một repository lỗi cộng 100 credits vào currentAccount B.
```

Giải pháp:

- Chụp **account scope bất biến** lúc tạo yêu cầu, gắn session đã xác thực.
- Backend đối chiếu account binding, package, product, giao dịch đã gắn owner nào.
- Purchase token có **unique binding**: một token không thể cộng cho A rồi lại cộng cho B.
- Khi session client đổi, UI A không được ghi vào StateFlow quyền lợi B.
- Backend hoàn tất entitlement cho owner hợp lệ A nếu đã được chứng minh, ngay cả khi A không còn active trên thiết bị, hoặc áp policy hỗ trợ nếu owner chưa xác định.
- Không dùng `currentAccountId` mutable sau suspend để suy chủ giao dịch.
- RTDN không chứa session Android; backend phải tra ledger/ownership thay vì lấy tài khoản active trên một thiết bị.

**Entitlement là dữ liệu backend gắn account**, không phải một flag `premium=true` toàn ứng dụng trong DataStore.

## 29. Refund, chargeback và revoked purchases

ACK/consume thành công **không khóa vĩnh viễn** trạng thái thanh toán. Giao dịch có thể bị hoàn tiền, chargeback hoặc bị thu hồi sau đó.

Hệ thống cần:

1. Lắng nghe RTDN phù hợp và/hoặc **Voided Purchases API**.
2. Truy vấn trạng thái Google Play mới nhất, xác định token/order/line items.
3. Cập nhật ledger theo event version/time/snapshot phù hợp, không để message cũ ghi đè trạng thái mới.
4. Với lifetime non-consumable, thu hồi quyền nếu giao dịch bị revoke theo policy.
5. Với subscription, cập nhật theo state/expiry; cancel tự gia hạn chưa đồng nghĩa hết quyền.
6. Với consumable đã chi tiêu một phần, cần **chính sách hoàn tiền/đảo entitlement/balance** có kiểm toán; không xóa điểm âm một cách tùy tiện rồi làm hỏng tài khoản.
7. Thông báo cho user minh bạch và có kênh hỗ trợ.

Nếu backend xác định purchase không thể fulfill hoặc thất bại verification/fraud check, **không ACK/consume**, và dùng quy trình refund/revoke sớm phù hợp loại sản phẩm thay vì chờ cửa sổ ACK hết hạn.

Nguồn: [One-time purchase lifecycle](https://developer.android.com/google/play/billing/lifecycle/one-time), [Integrate Billing Library](https://developer.android.com/google/play/billing/integrate).

## 30. Quyền riêng tư và bảo mật giao dịch

Các dữ liệu nên được bảo vệ:

- `purchaseToken` và liên hệ token ↔ tài khoản.
- User account ID, `obfuscatedExternalAccountId` và thông tin thanh toán truy vấn từ server.
- Google Play Developer API service credentials (chỉ trên backend).
- Server wallet balance, subscription expiry và lịch sử quyền.
- Log giao dịch, request traces và test artifacts.

**Không làm:**

```kotlin
// SAI: log dữ liệu có thể nhạy cảm.
Log.d("Billing", "PurchaseToken=" + purchase.purchaseToken)
```

**Nên làm:**

```kotlin
Log.i(
    "Billing",
    "Purchase observed; state=" + purchase.purchaseState
)
```

Với telemetry production, chỉ ghi trạng thái/số lượng/thời gian/token hash hoặc correlation ID đã bảo vệ, không log full token. Không truyền Play service-account JSON qua BuildConfig, assets hoặc manifest. Không đưa token vào WorkManager `Data` nếu không có chính sách bảo vệ và vòng đời rõ.

Nếu backend sử dụng `setObfuscatedAccountId()` khi launch flow, đây là **mã định danh đã băm/ẩn thích hợp**, không phải email thuần hay mật khẩu; backend vẫn cần kiểm owner.

## 31. UI Compose: trạng thái từ server, không bật Pro chỉ từ callback

Mô hình UI:

```kotlin
sealed interface BillingUiState {
    data object Idle : BillingUiState
    data object WaitingForPayment : BillingUiState
    data object Verifying : BillingUiState

    data class Entitled(
        val description: String
    ) : BillingUiState

    data class NeedsSupport(
        val message: String
    ) : BillingUiState
}
```

Composable demo:

```kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun BillingStatus(
    viewModel: BillingViewModel
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    when (val current = state) {
        BillingUiState.Idle ->
            Text("Chọn sản phẩm để mua")

        BillingUiState.WaitingForPayment ->
            Text("Giao dịch đang chờ hoàn tất")

        BillingUiState.Verifying ->
            Text("Đang xác minh giao dịch")

        is BillingUiState.Entitled ->
            Text(current.description)

        is BillingUiState.NeedsSupport ->
            Text(current.message)
    }
}
```

`BillingViewModel`/Flow/backend repository là lớp cần triển khai. UI nhận **entitlement server** làm nguồn sự thật; khi A→B, thu thập lại theo account scope. Không giữ mã premium cũ trong `rememberSaveable` rồi mở quyền B.

Đối với `PENDING`, hiển thị rõ thanh toán chưa hoàn tất; không khuyến khích người dùng bấm thanh toán lại vô hạn trước khi được xác minh trạng thái.

## 32. Tình huống mất mạng ở từng điểm

| Mốc lỗi | Trạng thái có thể xảy ra | Hành động an toàn |
|---|---|---|
| Sau khi user trả tiền, trước callback | Play có thể đã `PURCHASED`. | Query trên resume/RTDN, không yêu cầu trả lại ngay. |
| Android gửi token tới backend nhưng timeout | Backend có thể đã nhận hoặc chưa. | Retry idempotent theo token. |
| Verify Play API bị timeout | Chưa đủ cơ sở cấp quyền mới. | Retry verify, UI “Đang xác minh”. |
| Backend grant credits commit, ACK/consume lỗi | Entitlement đã grant, finalization còn DUE. | Retry finalization, **không grant lại**. |
| Consume thành công, response Play bị mất | Google có thể đã consumed. | Query consumption state, mark DONE, không grant lại. |
| Backend ghi DONE thất bại sau ACK | Play đã ACK nhưng local chưa biết. | Query Play và reconcile. |
| User logout trong lúc verify | Token có owner đã bind hoặc cần claim. | Không gắn sang account khác; UI đổi scope. |
| Backend xử lý RTDN cũ sau sự kiện refund | Play state hiện tại có thể đã revoked. | Requery authoritative, monotonic state transition. |

**Một nguyên tắc xuyên suốt:** HTTP timeout là **“không biết kết quả”**, không phải chắc chắn thao tác thất bại. Tất cả các đường retry phải idempotent và có truy vấn trạng thái cuối.

## 33. Testing: license testers, internal track và môi trường giả lập

Kiểm thử thanh toán không nên chạy bằng tài khoản người dùng thật và tiền thật khi không cần:

- Tạo one-time products/subscriptions trong Play Console test configuration phù hợp.
- Dùng **license testers** và bản app được phân phối/thiết lập để Play Billing hoạt động đúng.
- Kiểm chứng các payment instruments mô phỏng delayed success/cancel, lỗi, pending.
- Dùng **Play Billing Lab**/công cụ thử subscription khi hỗ trợ để mô phỏng gia hạn, hủy, grace, account hold, upgrade/downgrade.
- Kiểm backend RTDN/Google API responses trên test account, không hardcode trạng thái vào app để tuyên bố đã xác minh hoàn chỉnh.
- Mỗi test có purchase token/ID riêng, không dùng token thật trong tài liệu, screenshot/log công khai.
- Kiểm thử trên thiết bị/app version phù hợp Play và billing library, kể cả sau process death.

**Unit tests** cho reducer/idempotency dùng fake Play API; **integration tests** cho DB + backend worker; **end-to-end tests** cho Play sandbox/license testers. Một tầng không thay thế tầng kia.

Nguồn: [Test your Google Play Billing Library integration](https://developer.android.com/google/play/billing/test).

## 34. Unit test cho finalization reducer

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class FinalizationDecisionTest {

    private fun purchase(
        kind: ProductKind,
        state: VerifiedState = VerifiedState.PURCHASED,
        granted: Boolean = true,
        acked: Boolean = false,
        consumed: Boolean = false
    ) = VerifiedPurchase(
        verifiedByPlayApi = true,
        state = state,
        kind = kind,
        entitlementCommitted = granted,
        alreadyAcknowledged = acked,
        alreadyConsumed = consumed
    )

    @Test
    fun consumableAfterGrantRequiresConsume() {
        assertEquals(
            FinalizationAction.CONSUME,
            decideFinalization(purchase(ProductKind.CONSUMABLE))
        )
    }

    @Test
    fun nonConsumableAfterGrantRequiresAck() {
        assertEquals(
            FinalizationAction.ACKNOWLEDGE,
            decideFinalization(purchase(ProductKind.NON_CONSUMABLE))
        )
    }

    @Test
    fun subscriptionNewPurchaseRequiresAck() {
        assertEquals(
            FinalizationAction.ACKNOWLEDGE,
            decideFinalization(purchase(ProductKind.SUBSCRIPTION))
        )
    }

    @Test
    fun pendingMustNotGrantOrFinalize() {
        assertEquals(
            FinalizationAction.WAIT,
            decideFinalization(
                purchase(
                    ProductKind.CONSUMABLE,
                    state = VerifiedState.PENDING
                )
            )
        )
    }

    @Test
    fun notFulfilledMustNotFinalize() {
        assertEquals(
            FinalizationAction.WAIT,
            decideFinalization(
                purchase(
                    ProductKind.NON_CONSUMABLE,
                    granted = false
                )
            )
        )
    }

    @Test
    fun alreadyConsumedIsDone() {
        assertEquals(
            FinalizationAction.ALREADY_DONE,
            decideFinalization(
                purchase(
                    ProductKind.CONSUMABLE,
                    consumed = true
                )
            )
        )
    }

    @Test
    fun alreadyAcknowledgedIsDone() {
        assertEquals(
            FinalizationAction.ALREADY_DONE,
            decideFinalization(
                purchase(
                    ProductKind.SUBSCRIPTION,
                    acked = true
                )
            )
        )
    }
}
```

Test thêm `verifiedByPlayApi=false` và `CANCELED` trả REJECT; đây là lỗi an toàn nếu reducer được gọi từ data chưa tin cậy.

Nhắc lại: reducer không tự đọc trạng thái thực từ Google Play và không thay semantic xử lý renewal/prepaid/line items.

## 35. Integration test ledger: callback và retry trùng

Một backend test nên tạo fake Google API trả:

```text
token T:
  package=com.example.notes
  product=ai_credits_100
  quantity=3
  state=PURCHASED

Giả lập 5 request song song đến cùng token T.
Expected:
  wallet A tăng đúng 300 credits
  chỉ 1 entitlementGrant record cho token T
  1 finalization DUE/DONE
  retry không cộng thêm 300
  owner B cố claim T -> bị chặn
```

Test thêm crash injection:

1. Crash sau **verify** nhưng trước DB grant → request mới grant một lần.
2. Crash sau **grant commit** nhưng trước consume → finalization queue còn DUE.
3. Crash sau **consume success** nhưng trước DONE commit → reconcile Play consumption state, không grant lại.
4. Mất response Play → trạng thái cuối được xác minh lại.
5. Hai worker cùng xử lý token → unique constraint/transaction tránh double grant.
6. Refund sau consume → ledger cập nhật voided/revoked, không xóa audit history.
7. Token có `orderId=null` → ledger vẫn hoạt động theo purchase token.

Đừng chỉ test bằng một single-thread fake list; cần chạy trên database có **unique constraint và transaction concurrency** thực tế theo hệ quản trị đang dùng.

## 36. Subscription tests: trạng thái mới nhất quyết định quyền

Kịch bản:

| Test | Play state/biến cố | Kỳ vọng backend |
|---|---|---|
| S01 | Initial subscription `PURCHASED` | Cấp quyền theo plan đã verify, ACK token mới. |
| S02 | Renewal auto-renew | Update expiry/state, **không ACK riêng mỗi kỳ**. |
| S03 | User hủy auto-renew, chưa hết kỳ | Còn quyền tới expiry nếu policy/Play state cho phép. |
| S04 | Grace period | Tiếp tục quyền theo contract grace. |
| S05 | Account hold | Tạm ngừng quyền theo state. |
| S06 | Expired | Không còn Pro sau expiry. |
| S07 | Upgrade/downgrade token mới | Process token/line items và entitlement transition đúng, ACK nếu cần. |
| S08 | Deferred replacement | Không cấp quyền plan mới trước thời điểm được phép. |
| S09 | Prepaid initial | ACK sau `PURCHASED`, không đợi hết hạn. |
| S10 | Prepaid top-up | ACK top-up, kéo dài quyền đúng kỳ. |
| S11 | Prepaid 3 ngày | ACK trong **1,5 ngày**, không áp 3 ngày. |
| S12 | Prepaid pending | Không cấp quyền hay ACK tới khi hoàn tất. |
| S13 | Renewal RTDN lặp/đến trễ | Không cộng entitlement/trạng thái hai lần. |
| S14 | A đổi sang B trong lúc token verify | Không gắn entitlement A vào B. |
| S15 | Subscription refunded/revoked | Reconcile quyền theo trạng thái mới nhất. |

Các ca trên là **định hướng tình huống**; những điều kiện liên quan grace, replacement, pending và add-ons cần đối chiếu đặc điểm sản phẩm đã bật trong Play Console và API v2.

## 37. Ma trận kiểm thử one-time products

| ID | Input | Hành động/kỳ vọng |
|---|---|---|
| P01 | Consumable `PURCHASED`, quantity 1 | Grant 100 credits một lần rồi CONSUME. |
| P02 | Consumable `PURCHASED`, quantity 3 | Grant 300 credits một lần rồi CONSUME. |
| P03 | Consumable `PENDING` | Không grant, không consume. |
| P04 | Consumable canceled | Không grant, không finalize. |
| P05 | Consumable consume thất bại | Grant không lặp, retry consume. |
| P06 | Consumable đã consumed | Không grant lại, kiểm ledger. |
| P07 | Consumable purchase lại sau consumed | Token mới hợp lệ → grant mới đúng quantity. |
| P08 | Non-consumable `PURCHASED` | Grant Pro lifetime một lần rồi ACK. |
| P09 | Non-consumable `isAcknowledged=true` | Không ACK lại, entitlement/owner vẫn cần reconcile. |
| P10 | Non-consumable không verify được | Không grant/ACK, retry hoặc reject. |
| P11 | One-time 3 ngày chưa ACK | Báo rủi ro refund/revoke, không đợi hết cửa sổ. |
| P12 | Pending 5 ngày rồi PURCHASED | Deadline bắt đầu khi PURCHASED, không từ PENDING. |
| P13 | Callback được gửi hai lần | Không double grant. |
| P14 | Process chết trước callback | Query/RTDN phát hiện sau đó. |
| P15 | Client gửi product ID giả | Server bỏ qua khi Play API khác. |
| P16 | B gửi token đã bind A | Không chuyển entitlement sang B. |
| P17 | Play API timeout | Không coi timeout là PURCHASED hoặc finalize thành công. |
| P18 | RTDN lặp messageId | Không tái xử lý side-effect gây duplicate. |
| P19 | Token có orderId null | Idempotency vẫn đúng. |
| P20 | Refund sau ACK | Reconcile/revoke đúng policy. |
| P21 | Billing callback thành công nhưng backend offline | UI Verifying/Retry, không unlock local không kiểm chứng. |
| P22 | Backend grant thành công, client offline | Backend vẫn finalize ACK/CONSUME; UI sync sau. |
| P23 | Cross-sell owning app khác | Backend dùng đúng owning package, không gọi consume ở hosting app. |
| P24 | Hai thiết bị cùng mua/restore | Wallet và quyền nhất quán backend. |

**Không dùng mỗi bài test P08 “mua Pro thành công” để tuyên bố Billing đã tích hợp xong.** Các ca failure/retry mới chứng minh tiền đã trả không mất quyền và một token không được cấp hai lần.

## 38. Các lỗi triển khai phổ biến

| Hiện tượng | Nguyên nhân | Cách sửa |
|---|---|---|
| Người dùng trả tiền nhưng mất quyền sau vài ngày | Không ACK/CONSUME đúng hạn. | Server finalize sớm, retry, cảnh báo deadline. |
| Consumable chỉ ACK nên không mua lại được | Không consume. | Sau grant, gọi consume đúng token. |
| Pro lifetime bị consume nhầm | Dùng cùng helper consumable cho mọi SKU. | Catalog mapping loại sản phẩm; non-consumable ACK. |
| Subscription renew bị ACK lại mọi kỳ | Không phân biệt token/giao dịch mới với renewal. | Theo dõi subscription lifecycle và acknowledgement state. |
| Prepaid top-up mất quyền | Không ACK top-up. | Xử lý mỗi top-up theo deadline của gói. |
| Prepaid 3 ngày dùng deadline 3 ngày | Bỏ qua ngoại lệ 1/2 thời lượng. | 1,5 ngày; finalize ngay sau grant. |
| Cộng credits khi `PENDING` | Chỉ kiểm listener OK. | Chờ `PURCHASED` và backend verify. |
| Cộng credits gấp đôi | Không có unique token grant/transaction. | Idempotent ledger + unique constraint. |
| Mua quantity=3 nhưng chỉ cấp 100 | Luôn coi quantity=1. | Lấy quantity verified từ Google Play. |
| Consume thành công nhưng credits mất | Consume trước khi commit grant. | Commit ledger/grant trước, retry finalize độc lập. |
| App offline nên ACK không được gửi | Để client làm chủ finalization. | Backend+RTDN+durable queue. |
| `isAcknowledged=true` nhưng user không Pro | Nhầm ACK với entitlement. | Reconcile backend grant theo account. |
| A logout, B được cộng credits | Dùng currentAccount mutable sau await. | Owner binding/token unique/scope gate. |
| Restore không thấy consumable cũ | Consumable đã consumed không còn owned list. | Backend wallet ledger là nguồn quyền. |
| User cancel subscription vẫn Pro đến hạn | Nhầm cancel with expiry. | Xem expiry/state; đây có thể là hành vi đúng. |
| Grace period bị khóa ngay | Không map subscription state đúng. | Áp quy tắc grace theo Play. |
| Account hold vẫn dùng Pro | Chỉ dựa vào cờ ACK. | Reconcile subscription state/expiry. |
| Order ID null làm mất giao dịch | Dùng orderId làm khóa chính. | purchaseToken idempotency. |
| RTDN đến trễ ghi đè trạng thái mới | Dùng event payload làm sự thật. | Query Play latest + versioned reconciliation. |
| Refund nhưng entitlement không đổi | Không xử lý void/revoke. | Voided Purchases API/RTDN + policy. |
| Key Play service account có trong APK | Nhầm client/server trust boundary. | Secret ở backend, verify API từ server. |
| App báo hoàn tất khi backend vẫn retry | UI lấy BillingResponseCode.OK làm entitlement. | UI state từ backend ledger. |
| WorkManager gửi token bằng tài khoản khác | Work input/session không cố định owner. | Immutable account scope + backend binding. |
| Callback consume nhận OK nhưng token khác | Bỏ qua returnedToken. | Kiểm token và reconcile. |

## 39. Bài tập thực hành

### Bài 1 — Phân loại sản phẩm

Với `notes_pro_lifetime`, `ai_credits_100`, `notes_pro_monthly`, hãy ghi: loại sản phẩm, quyền nhận được, bước finalize đúng và hệ thống nào chịu trách nhiệm quyết định quyền lợi.

### Bài 2 — PENDING

Một giao dịch consumable ở `PENDING` từ ngày 1, chuyển `PURCHASED` ngày 5. User đã phải trả tiền mặt bên ngoài app. Khi nào bắt đầu đếm cửa sổ xác nhận? Khi nào được cộng credits?

### Bài 3 — Quantity

User mua `ai_credits_100`, quantity 3, token T. Backend nhận callback T ba lần. Cần cộng bao nhiêu credits và finalize bao nhiêu lần?

### Bài 4 — Consume trước khi grant

Một developer gọi `consumeAsync` trước khi ghi credits vào Room; app bị kill ngay sau consume. Có thể mất quyền như thế nào? Thiết kế lại quy trình.

### Bài 5 — ACK lifetime

Pro lifetime T đã verify và entitlement commit thành công nhưng Play ACK bị timeout. User vẫn bị khóa Pro hay không? Cần retry bước nào để không grant trùng?

### Bài 6 — Renewal

Subscription Pro gia hạn tự động hàng tháng. Có cần ACK từng kỳ không? Điều gì vẫn phải được cập nhật ở backend?

### Bài 7 — Prepaid 3 ngày

Một top-up prepaid dài 3 ngày được mua vào lúc 12:00 ngày thứ Hai. Theo quy tắc một nửa thời lượng, hạn ACK theo bài là bao lâu sau khi `PURCHASED`? Vì sao không được dùng 3 ngày?

### Bài 8 — Subscription hold

User hủy auto-renew, vẫn còn 10 ngày đã trả; một user khác bị account hold. Quyền Pro của hai người nên khác nhau thế nào?

### Bài 9 — Callback trùng

Hai thiết bị cùng gửi token T tới backend; mỗi request chạy trên worker khác. Unique constraint/transaction cần bảo đảm điều gì?

### Bài 10 — Order ID

Một purchase từ chương trình ưu đãi có `orderId=null` nhưng có `purchaseToken` hợp lệ. Có được bỏ giao dịch vì không có order ID không?

### Bài 11 — Android offline

Client nhận `PURCHASED` rồi mất mạng trước khi gọi backend, user không mở app thêm ba ngày. Nếu chỉ dùng WorkManager client để ACK, rủi ro gì? Cách tăng độ tin cậy với RTDN/server?

### Bài 12 — A/B

A khởi tạo mua T rồi chuyển sang B khi verify chưa xong. Backend cần quy tắc nào để ngăn B nhận entitlement của A?

### Bài 13 — RTDN cũ

RTDN `SUBSCRIPTION_RENEWED` đến sau thông báo `SUBSCRIPTION_EXPIRED`. Backend có nên dùng event mới nhận để đánh dấu ACTIVE không? Hãy đề xuất phương pháp reconcile.

### Bài 14 — Đã consumed nhưng chưa DONE

Server gọi consume T thành công, mất response, ledger còn `RETRY`. Lần chạy sau nên làm gì? Có được cộng credits lần nữa không?

### Bài 15 — Client-only fallback

Trong demo không có backend, bạn dùng `acknowledgePurchase` và `consumeAsync`. Cần những bước kiểm tra/giới hạn nào để tránh cấp quyền trong `PENDING`, xử lý callback trùng và mất trạng thái khi app crash?

### Bài 16 — Kiểm thử toàn diện

Chọn tối thiểu 10 ca từ P01–P24/S01–S15 để lập test plan gồm input, kết quả quyền lợi, thao tác ACK/CONSUME và nguồn dữ liệu dùng để xác minh.

### Bài 17 — Refund

User mua Pro lifetime, ACK thành công, sau đó giao dịch bị hoàn tiền và revoke. Hệ thống phải xử lý như thế nào? Cờ `isAcknowledged=true` có đảm bảo quyền Pro vĩnh viễn không?

### Bài 18 — UI state

Một màn Compose báo “Đã thanh toán!” ngay khi `launchBillingFlow` trả BillingResponseCode.OK, nhưng backend vẫn đang verify. Hãy đề xuất trạng thái UI và nguồn sự thật đúng.

## 40. Lời giải gợi ý và tự đối chiếu

**Bài 1.** Lifetime là non-consumable → ACK; 100 credits là consumable → CONSUME; monthly là subscription → ACK giao dịch mới cần xác nhận. Entitlement được backend/ledger quyết định sau Play verification, không phải trực tiếp từ callback.

**Bài 2.** Đồng hồ ACK bắt đầu khi giao dịch chuyển `PURCHASED` vào ngày 5, không tính bốn ngày `PENDING`. Chỉ cộng credits sau `PURCHASED` và verify/owner/quantity hợp lệ.

**Bài 3.** 3 × 100 = **300 credits** đúng **một lần** cho token T. Consume token T một lần; retry an toàn không làm cộng 300 lần nữa.

**Bài 4.** Consume làm Play xem item đã tiêu thụ, purchase có thể biến mất khỏi owned list trước khi credits lưu bền. Cần server verify, transaction grant+ledger trước, consume và retry theo ledger.

**Bài 5.** Backend có thể báo entitlement Pro hợp lệ nếu đã commit; **retry ACK** có kiểm trạng thái, không grant lại. Cần giải quyết trước deadline nếu không có nguy cơ refund/revoke.

**Bài 6.** Renewal auto-renew thông thường **không cần ACK lại mỗi kỳ**. Backend cập nhật expiry, state, quyền trong grace/hold/expired và xử lý token mới khi thay plan/re-signup phù hợp.

**Bài 7.** Ba ngày có thời hạn ACK bằng **1,5 ngày (36 giờ)** từ `PURCHASED`; nếu `PURCHASED` 12:00 thứ Hai thì hạn minh họa là **00:00 thứ Tư**. Nên ACK ngay, không đợi hạn.

**Bài 8.** Người đã hủy nhưng chưa hết kỳ thường còn Pro tới expiry. Người trong account hold thường phải tạm ngừng quyền theo lifecycle; không dùng một boolean `isCancelled` hoặc `isAcknowledged` đơn lẻ để quyết định.

**Bài 9.** Unique key dựa purchase token (kèm package) và transaction/lock bảo đảm grant đúng một lần, một owner được bind, không double spend/credits. Có thể retry finalize nhiều lần nhưng không retry fulfillment.

**Bài 10.** Không. `orderId` có thể null; dùng purchaseToken làm idempotency key và verify theo Google Play API, không bỏ quyền hợp lệ.

**Bài 11.** WorkManager client có thể không chạy khi app bị force-stop/không mở lại, token không tới backend nên trễ ACK. Kết hợp RTDN backend, Play API verify và durable finalization queue; tránh chỉ phụ thuộc Activity.

**Bài 12.** Gắn token theo owner có xác thực, không tin currentAccount mutable sau await; nếu user B cố claim T đã bind A, từ chối và hỗ trợ theo policy.

**Bài 13.** Không dùng thứ tự RTDN đến như thứ tự trạng thái thực. Truy vấn Google Play Developer API trạng thái mới nhất, cập nhật ledger theo quy tắc thời gian/version và không cho event cũ phục hồi quyền không hợp lệ.

**Bài 14.** Query Play consumption state: nếu đã consumed thì mark DONE; nếu chưa, retry consume. Không cộng credits vì entitlement đã commit theo token T.

**Bài 15.** Chỉ `PURCHASED`, verify trong giới hạn có thể, lưu grant/token durable, check duplicate, phân loại SKU, ACK/consume đúng loại, xử lý BillingResult/reconnect/query onResume và timeout. Client-only vẫn yếu hơn backend trong bảo mật/đảm bảo deadline.

**Bài 16.** Một tập hợp hợp lý: P01, P02, P03, P05, P08, P09, P13, P14, P16, P20, S01, S02, S08, S10, S11, S12. Mỗi test assert grant count, owner, state Google Play, deadline và idempotent ledger.

**Bài 17.** ACK chỉ là đã báo xử lý; refund/revoke có thể xảy ra sau đó. Backend nghe RTDN/Voided Purchases API, kiểm Play và thu hồi entitlement theo policy, audit rõ.

**Bài 18.** Billing flow mở/đóng và response OK không trực tiếp chứng minh backend grant. UI nên đi qua `Verifying`, `WaitingForPayment` nếu PENDING, rồi `Entitled` khi backend báo quyền đã commit; lỗi cần retry/support có thông báo phù hợp.

## 41. Checklist vận hành trước khi phát hành

- [ ] Catalog sản phẩm có loại consumable, non-consumable, subscription rõ ràng ở backend.
- [ ] Mỗi sản phẩm có mapping entitlement/quantity/owner không dựa vào String client.
- [ ] Android BillingClient bật pending support theo phiên bản và loại sản phẩm đã cấu hình.
- [ ] `PurchasesUpdatedListener` xử lý trạng thái; không grant từ response code OK đơn lẻ.
- [ ] Có `queryPurchasesAsync` trên reconnect/resume khi phù hợp để recover missed callbacks.
- [ ] Có RTDN và backend verify/reconciliation để phát hiện giao dịch ngoài app hoặc khi client offline.
- [ ] Backend dùng Play Developer API với service credentials an toàn, không nằm trong APK.
- [ ] Chỉ grant khi Google Play xác minh `PURCHASED`/subscription entitlement hiện tại hợp lệ.
- [ ] Không cấp quyền, acknowledge hoặc consume giao dịch `PENDING`.
- [ ] Cấp quyền bền vững qua transaction với idempotency purchaseToken.
- [ ] Mỗi token bind đúng một owner hoặc có quy trình claim rõ; không cấp A cho B.
- [ ] Multi-quantity được xử lý theo quantity Play verified, không grant lặp khi callback retry.
- [ ] Consumable được `consume` sau grant; không chỉ ACK nếu cần repurchase.
- [ ] Non-consumable được `acknowledge` sau grant, không consume.
- [ ] Subscription mua mới/top-up/plan change được phân tích token và ACK theo yêu cầu.
- [ ] Renewal auto-renew thông thường không ACK riêng từng kỳ.
- [ ] Prepaid dưới một tuần áp deadline bằng nửa thời lượng, gói ≥1 tuần thường 3 ngày.
- [ ] Không đợi gần 3 ngày; finalize ngay sau entitlement commit.
- [ ] Lưu finalization DUE/RETRY/DONE độc lập với GRANTED để retry không cấp lặp.
- [ ] Timeout Google Play API được reconcile trước khi xác định chưa thành công.
- [ ] Xử lý refund/revoke/void, subscription grace/hold/expired theo state mới nhất.
- [ ] RTDN duplicate/late đã có dedup theo messageId và verify state authoritative.
- [ ] Cross-sell dùng owning app/package đúng khi áp dụng.
- [ ] User UI chỉ báo Entitled sau khi backend đã cấp quyền thật.
- [ ] Không log purchaseToken/raw account data hoặc service credentials.
- [ ] Đã test license testers, pending delayed success/cancel, crash, offline, RTDN và refund.
- [ ] Có cảnh báo các giao dịch đã grant nhưng finalize chưa DONE, đặc biệt gần deadline.
- [ ] Có runbook hỗ trợ giao dịch có tiền nhưng quyền chưa cấp, tiêu thụ trùng và refund.
- [ ] Theo dõi phiên bản Billing Library, changes Google Play Developer API và policy mới.

## 42. Tài liệu Google Play chính thức

Cần đối chiếu lại khi nâng Play Billing Library hoặc bật sản phẩm mới, đặc biệt với prepaid, multi-quantity, add-on, cross-sell và alternative billing:

1. [Integrate the Google Play Billing Library into your app](https://developer.android.com/google/play/billing/integrate) — purchase detection, `PURCHASED`/`PENDING`, `acknowledgePurchase`, `consumeAsync`, 3-day window, multi-quantity.
2. [One-time purchase lifecycle](https://developer.android.com/google/play/billing/lifecycle/one-time) — Play API verification, quantity, refunds, consume/ack.
3. [About subscriptions](https://developer.android.com/google/play/billing/subscriptions) — subscription states, initial purchase, renewals, deferred replacements, prepaid top-ups và deadline ngắn.
4. [Integrate Google Play with your server backend](https://developer.android.com/google/play/billing/backend) — RTDN, API, ownership và finalization server.
5. [Fight fraud and abuse](https://developer.android.com/google/play/billing/security) — xác minh, purchase token/idempotency, bảo vệ quyền lợi.
6. [Test your Billing Library integration](https://developer.android.com/google/play/billing/test) — license testers, pending transactions và Play Billing Lab.
7. [Google Play Billing Library release notes](https://developer.android.com/google/play/billing/release-notes) — thay đổi API và chính sách từng phiên bản.
8. [BillingClient API reference](https://developer.android.com/reference/com/android/billingclient/api/BillingClient) — acknowledgePurchase, consumeAsync, queryPurchasesAsync.

**Lưu ý phiên bản:** API mới có thể thêm loại sản phẩm/gói, line items, trạng thái và điều kiện xác nhận. Các snippet trong bài là minh họa cho nguyên tắc hiện hành, **không phải backend production hoàn chỉnh**. Hãy dùng phiên bản thư viện tương thích/được Play hỗ trợ khi triển khai thật và kiểm tra tài liệu vừa cập nhật.

## 43. Tổng kết

**Hoàn tất xác nhận giao dịch theo yêu cầu của loại sản phẩm** nghĩa là thiết kế đúng **hành động cuối sau khi đã xác minh và cấp quyền lợi**: **consume** với consumable one-time, **acknowledge** với non-consumable và subscription có giao dịch mới cần xác nhận; không finalize `PENDING` và không ACK từng lần auto-renew thông thường. Đặc biệt **prepaid top-up** và **prepaid plan ngắn hơn một tuần** có quy tắc deadline riêng, không được áp công thức ba ngày máy móc.

Một triển khai tin cậy của ứng dụng Android Kotlin/Jetpack Compose phải kết hợp **BillingClient** phát hiện mua hàng, **backend** xác minh Google Play và cấp entitlement một lần, **purchase-token ledger** chống double grant, **finalization queue** retry ACK/CONSUME, **RTDN** để không bỏ sót giao dịch khi app đóng, **Room/WorkManager** cho phần trải nghiệm offline có ranh giới, và **reconciliation** khi refund, chuyển gói hoặc đổi tài khoản. Quy tắc cốt lõi để bảo vệ cả người dùng lẫn nhà phát triển là: **xác minh trước, cấp quyền bền vững đúng một lần, rồi hoàn tất với Google Play đúng loại và đúng hạn**.

