# Khôi phục giao dịch và đối chiếu trạng thái với hệ thống máy chủ

Khi người dùng mua một gói dịch vụ qua Google Play hoặc App Store, ứng dụng có thể nhận thông báo giao dịch thành công từ SDK của hệ điều hành. Nhưng nếu ứng dụng bị đóng trước khi báo cho backend, người dùng đổi máy, giao dịch ở trạng thái *pending*, thuê bao được gia hạn trong lúc không mở app hoặc cửa hàng hoàn tiền, **trạng thái quyền sử dụng (entitlement)** hiển thị trong ứng dụng có thể khác trạng thái thực tế của cửa hàng. Giải quyết vấn đề đó đòi hỏi **khôi phục giao dịch, xác minh bằng chứng mua và đối chiếu trạng thái giữa ứng dụng — máy chủ — cửa hàng**, chứ không chỉ lưu một cờ `isPremium=true` trên thiết bị.

Đây là bài thuộc chương **Tích hợp hệ điều hành** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá khi nào nên dùng giải pháp đa nền tảng. Nội dung tập trung vào giao dịch mua trong ứng dụng/thuê bao thông qua **Google Play Billing** và **Apple StoreKit**, kết hợp backend cấp quyền, cơ chế khôi phục, thông báo server và kiểm tra bất nhất. Những ví dụ mã là minh họa kiến trúc; trước khi phát hành phải đối chiếu **SDK, API, chính sách store và sản phẩm** đang được hỗ trợ ở thời điểm tích hợp.

> **Nguyên tắc:** cửa hàng quản lý giao dịch thương mại; backend xác minh và quyết định quyền của tài khoản ứng dụng; ứng dụng là nơi người dùng nhìn thấy kết quả. Không một callback, mã giao dịch, ảnh chụp hóa đơn hoặc cờ trong local storage nào tự đủ để thay thế toàn bộ chuỗi đối chiếu.

## 1. Mục tiêu học tập

Sau khi học, người học có thể:

1. Phân biệt **purchase transaction**, **purchase token/JWS**, **entitlement**, **fulfillment**, **acknowledge/consume/finish** và **restore/reconcile**.
2. Vẽ chuỗi giao dịch từ native purchase sheet đến store transaction, backend validation, entitlement và UI.
3. Giải thích vì sao **restore purchase** khác với “mua lại”, và vì sao không thể phục hồi mọi loại sản phẩm theo cùng một cách.
4. Thiết kế Android bằng **Google Play BillingClient**: purchase updates, query purchases, pending purchase, token verification và acknowledge/consume.
5. Thiết kế iOS bằng **StoreKit 2**: `Product.purchase()`, `VerificationResult`, `Transaction.currentEntitlements`, `Transaction.updates`, `AppStore.sync()` và `Transaction.finish()`.
6. Biết khi nào backend cần **Google Play Developer API/Real-time Developer Notifications** và **App Store Server API/App Store Server Notifications V2**, cũng như giới hạn của notifications.
7. Cấp quyền theo **server-verified state**, hỗ trợ offline có giới hạn, rollback/expiry/refund/revocation và ngăn chuyển quyền nhầm giữa account A/B.
8. Xử lý duplicate/out-of-order events, crash sau thanh toán, delayed store notifications, trạng thái pending, subscription renewal/grace/account hold.
9. Xây ledger bất biến/idempotent, quy tắc reconciliation và observability để chứng minh quyền sử dụng không bị cấp trùng hay mất.
10. Lập kế hoạch kiểm thử sandbox/test purchases, thiết bị thật, store server notifications, mạng lỗi và vòng đời app.

## 2. Tình huống thực hành: gói Premium cho Nhật ký hiện trường

Ứng dụng **Nhật ký hiện trường** cho phép tạo báo cáo offline miễn phí. Người dùng có thể mua **gói Premium** để đồng bộ nhiều thiết bị, tải tệp lớn và giữ lịch sử báo cáo trên server. Một số sản phẩm có thể được bán dưới dạng **thuê bao tự gia hạn**; một số tính năng khác có thể là **mua một lần không tiêu hao**, hoặc **gói lượt tín dụng có thể tiêu hao**. Mỗi loại đòi hỏi hợp đồng phục hồi khác nhau.

### 2.1. Dữ kiện giả định

| Thành phần | Mã/thông tin | Vai trò |
|---|---|---|
| Tài khoản ứng dụng | `accountScope=test-A` | Chủ quyền sử dụng trong backend |
| Tài khoản khác trên cùng máy | `test-B` | Kiểm tra rò quyền khi logout/login |
| Sản phẩm thuê bao | `premium_monthly` | Gói Premium tự gia hạn trong ví dụ |
| Sản phẩm vĩnh viễn | `offline_export_unlock` | Mua một lần, không tiêu hao |
| Sản phẩm tiêu hao | `export_credits_10` | 10 lượt export cần ledger chống cấp hai lần |
| Giao dịch thử | `TX-091` | ID nghiệp vụ trong hệ thống test, không phải token thật |
| Installation | `installation-091` | Thiết bị hiện hành, không là chủ sở hữu vĩnh viễn |
| Server entitlement | `premium_access` | Quyền backend quyết định sau verification |
| Store | `GOOGLE_PLAY` hoặc `APP_STORE` | Chạy **hai nhánh nền tảng riêng**, không cùng một giao dịch |

Tài liệu dùng các mã ***giả lập*** để không lộ purchase token, JWS hoặc order ID thật. Mọi mốc thời gian ở bài thực hành là **fixture minh họa**, không phải SLA của Google/Apple.

### 2.2. Luồng mẫu với thời gian

Người dùng A bắt đầu mua gói vào **09:00**. Store trả trạng thái giao dịch hợp lệ hoặc đang chờ xác nhận theo trường hợp; ứng dụng có thể bị kill lúc **09:01:30** trước khi backend xử lý. Sau đó backend nhận event store hoặc client reconnect và xác minh giao dịch; người dùng mở app lúc **09:08**. Nếu backend chưa xác minh được store, UI phải phản ánh **đang xác minh** thay vì vội bật Premium vĩnh viễn.

Hai tình huống khác, **không cộng vào cùng lần thanh toán**, là (1) người dùng mua trên thiết bị cũ rồi cài trên thiết bị mới; (2) giao dịch đã được xác nhận nhưng về sau bị **hoàn tiền/thu hồi quyền**. Bài sẽ mô tả riêng cách phục hồi và giới hạn của từng tình huống.

### 2.3. Năm câu hỏi mở đầu

- **Ai thu tiền?** Google Play/App Store qua purchase flow của store, không phải một HTTP endpoint tùy ý trong app.
- **Ai kiểm chứng giao dịch?** Backend sử dụng bằng chứng store và API/verification phù hợp; client chỉ hỗ trợ thu thập/signaling.
- **Ai quyết định entitlement?** Backend theo giao dịch đã xác minh, tài khoản được liên kết và chính sách sản phẩm.
- **Ai trình bày kết quả?** Client đọc entitlement từ backend/repository, có thể tạm biểu diễn trạng thái chưa xác minh.
- **Ai xử lý khi app không chạy?** Store, hệ thống thông báo server và backend reconciliation; app không phải luôn sống để nhận callback.

## 3. Từ điển quan trọng trước khi viết code

| Thuật ngữ | Ý nghĩa | Không được suy |
|---|---|---|
| **Product** | Mục hàng được store cấu hình và app được phép bán | Mỗi product ID chỉ có một giao dịch suốt đời |
| **Transaction** | Sự kiện mua/gia hạn/giao dịch do cửa hàng ghi nhận | Một transaction tự cấp entitlement vĩnh viễn |
| **Purchase token** | Token định danh một giao dịch/chuỗi mua trong Google Play API theo contract | Token là thông tin đăng nhập của user |
| **Signed transaction (JWS)** | Bản ghi giao dịch có chữ ký được StoreKit/App Store Server cung cấp | Chuỗi có chữ ký đã tự được verify nếu app chỉ decode |
| **Original transaction ID** | Định danh liên kết chuỗi giao dịch Apple theo contract của loại sản phẩm | Luôn bằng transaction ID mới nhất |
| **Entitlement** | Quyền sử dụng sản phẩm/tính năng sau quyết định chính sách | Tương đương toàn bộ receipt trong local storage |
| **Fulfillment** | Cấp hàng hóa/quyền/tín dụng tương ứng | Store SDK báo success là chắc đã cấp xong |
| **Acknowledge** | Android xác nhận giao dịch đủ điều kiện đã được xử lý theo store contract | Đồng nghĩa với consume hoặc verify |
| **Consume** | Android xử lý sản phẩm tiêu hao để có thể mua lại theo contract | Tự chứng minh backend đã cộng tín dụng đúng một lần |
| **Finish** | StoreKit đánh dấu app đã xử lý giao dịch theo contract | Xóa backend obligation hoặc thay store verification |
| **Restore** | Tìm lại các giao dịch/quyền người dùng sở hữu khi app mất local state hoặc đổi máy | Tạo giao dịch mua mới, hay phục hồi mọi consumable |
| **Reconcile** | So sánh trạng thái store/back-end/client, xác minh và cập nhật chênh lệch | Chỉ gọi query local và gán `isPremium=true` |
| **Subscription status** | Tình trạng một chuỗi thuê bao theo store, gồm expiration/renewal/hold/revoke... | Một Boolean active đơn giản là đủ cho mọi tình huống |
| **RTDN / App Store Server Notifications** | Sự kiện bất đồng bộ store gửi tới backend | Sự kiện đã đến chính là snapshot cuối cùng, đầy đủ |

### 3.1. “Store thành công” khác “tài khoản ứng dụng có quyền”

Người dùng có thể đang đăng nhập **test-B** trong app nhưng dùng cùng store account vốn đã mua bằng **test-A**. Nếu app chỉ nhìn một store purchase rồi cấp cho tài khoản hiện tại, người dùng B có thể hưởng quyền không được phép hoặc tạo tranh chấp ownership.

Backend phải có **chính sách liên kết entitlement** rõ: store account/order/purchase token được gắn với app account thế nào, có cho chuyển đổi/hợp nhất không, khi nào cần support flow, và thông báo lỗi không tiết lộ danh tính người mua cũ. **Không tự động cấp lại cho tài khoản B chỉ vì thiết bị có giao dịch cũ**.

### 3.2. “Restore” khác “sync lại local”

Một app có thể “restore” bằng cách hỏi native store API về những giao dịch hiện được người dùng sở hữu rồi gửi chứng cứ backend xác minh. Một app khác có thể khôi phục Premium khi đăng nhập chỉ bằng **backend entitlement đã verify từ trước**, dù store SDK chưa trả callback mới. Hai đường này bổ sung nhau:

1. Backend là nơi quyết định quyền theo tài khoản ứng dụng.
2. Store cung cấp giao dịch/bằng chứng và trạng thái thuê bao.
3. Client làm **reconciliation** khi login/start, khi người dùng bấm **Khôi phục mua hàng**, khi app vào foreground và khi purchase callback có chứng cứ mới.

Trạng thái **“đã phục hồi”** chỉ hợp lệ khi quyền tương ứng được xác nhận theo backend policy, không phải khi một nút restore hoàn tất mà không có entitlement nào.

## 4. Kiến trúc ba bên và những điểm có thể đứt chuỗi

```mermaid
flowchart TD
    U["User mua Premium"] --> UI["Android Billing / iOS StoreKit UI"]
    UI --> STORE{"Store purchase state / signed transaction"}
    STORE -->|"Pending"| WAIT["Không cấp quyền; theo dõi và hỏi lại"]
    STORE -->|"Purchased / verified candidate"| APP["App nhận purchase evidence"]
    APP --> API["Authenticated submit evidence to backend"]
    API --> VERIFY["Backend verify with store APIs/signatures"]
    VERIFY -->|"Not valid/owner mismatch"| HOLD["PENDING/REJECTED; no entitlement"]
    VERIFY -->|"Verified + linked owner"| LEDGER["Idempotent transaction ledger"]
    LEDGER --> ENT["Entitlement state in backend"]
    ENT --> CLIENT["App fetches current entitlement"]
    STORE --> NOTIF["Store server notification / RTDN"]
    NOTIF --> VERIFY
    STORE --> QUERY["Store query/restore on demand"]
    QUERY --> APP
    CLIENT --> USER["UI: Premium active / pending / expired / blocked"]
```

**Sơ đồ không hàm ý** mọi store server notification luôn tới hoặc tới trước client. Nhánh **client gửi chứng cứ** và **store báo server** có thể đua nhau, trùng hoặc tới sai thứ tự. Vì vậy ledger và entitlement reducer ở backend phải idempotent; store notification là **trigger xác minh**, không phải bằng chứng duy nhất để bật/tắt quyền.

### 4.1. Những mốc cần tách biệt

```text
09:00        User taps Buy
09:00:xx     Store purchase sheet presented
09:01:xx     Store reports purchased / pending / cancelled
09:01:30     App may die before submitting evidence
09:02..      Backend validation may or may not occur
09:04..      Store notification may reach backend, or be delayed
09:08        User opens app and requests entitlement reconciliation
```

Nếu callback success đến lúc 09:01 nhưng app chưa kịp lưu một receipt/transaction ID, **đừng tin biến RAM**. Lần khởi động sau phải hỏi store về **các giao dịch đủ điều kiện** và hỏi backend về entitlement hiện hành.

### 4.2. Những chỗ crash thường gặp

| Điểm chết | Dữ liệu có thể còn | Chiến lược phục hồi |
|---|---|---|
| Trước store purchase | Không có giao dịch | UI cho thử lại theo hành động người dùng |
| Store đang chờ xác nhận | Pending ở store; app có thể không chạy | Không cấp Premium; query sau, chờ notification |
| Store đã mua, app chưa nhận callback | Store có giao dịch | Query purchases/current entitlements và backend reconciliation |
| App nhận chứng cứ, chưa gọi backend | Store vẫn có giao dịch | Durable journal nếu có; query lại store |
| Backend verify xong, client chưa nhận response | Backend ledger/entitlement đã commit | Fetch entitlement bằng account/auth, không tạo quyền mới |
| Backend đã ghi entitlement, chưa ack/finish | Store có thể cần finalize | Retry finalize theo contract, tách fulfillment idempotency |
| Store gửi refund/revoke khi app offline | Store state đổi, backend có thể nhận notification | Backend verify cập nhật, client fetch khi online |
| App logout hoặc đổi account | Store vẫn có giao dịch của store account | Owner fencing; không cấp cho account mới tùy tiện |

### 4.3. Không có quyền vĩnh viễn chỉ từ trạng thái local

```text
WRONG:
  onPurchaseSuccess -> preferences.isPremium = true forever
  onAppLaunch      -> read isPremium

BETTER:
  onPurchaseEvidence -> submit/reconcile with backend
  server             -> validate store, link owner, update entitlement
  client             -> fetch/observe backend-confirmed entitlement
  offline            -> apply explicit bounded policy using last trusted snapshot
```

Một số sản phẩm ngoại tuyến có thể dùng **verified local store transaction** làm dữ liệu bổ sung khi chưa liên lạc backend, nhưng phải có **chính sách và giới hạn rõ**, đặc biệt cho thuê bao có khả năng hết hạn/hoàn tiền. Không mặc định “offline thì Premium mãi mãi”.

## 5. Phân loại sản phẩm: không có một chiến lược restore chung cho tất cả

| Sản phẩm | Ví dụ | Khôi phục điển hình | Điều cần ghi nhớ |
|---|---|---|---|
| **Non-consumable** | Mở tính năng xuất báo cáo vĩnh viễn | Store entitlement/transaction history và backend mapping | Không tạo một giao dịch mới khi user chọn Restore |
| **Auto-renewable subscription** | `premium_monthly` | Đối chiếu chuỗi subscription, kỳ hiện tại và quyền theo trạng thái | Renewal, refund, grace/hold/revoke có thể thay đổi quyền |
| **Consumable** | `export_credits_10` | **Backend fulfillment ledger** theo purchase token/transaction; không chỉ dựa danh sách current entitlements | Sau consume/finish, store API phía thiết bị có thể không trả lại như non-consumable |
| **Prepaid/non-renewing** | Gói kỳ hạn theo cấu hình store/product | Theo giao dịch và policy expiry/renew trên backend | Không giả tất cả subscription đều auto-renew |
| **Ưu đãi/offer/trial** | Intro price/trial | Dùng trạng thái verified từ store và backend policy | Không suy “trial còn” chỉ từ UI purchase sheet |
| **Bán ngoài store khi được phép** | Hợp đồng doanh nghiệp/entitlement server | Backend identity/licensing | Phải tuân thủ quy tắc thanh toán của từng store/loại nội dung/vùng |

### 5.1. Non-consumable có thể restore, nhưng vẫn phải kiểm owner

Một sản phẩm không tiêu hao thường được store gắn với account tại cửa hàng. Khi cài app trên thiết bị mới, SDK có cách truy vấn các giao dịch/quyền còn sở hữu. Nhưng **store account** và **app account** là hai khái niệm khác. Nếu người dùng cài trên thiết bị có store account cũ nhưng đăng nhập app account khác, backend cần chính sách chuyển quyền/hỗ trợ rõ, không tự gắn giao dịch đã liên kết với A sang B.

### 5.2. Consumable không tự khôi phục bằng danh sách giao dịch hiện hành

Với một gói **10 lượt export**, backend cần ghi một fulfillment duy nhất theo store transaction:

```text
STORE PURCHASE → VERIFIED
  → ledger effect +10 credits ONCE
  → balance used by authorized account
  → store consume/finish as appropriate
```

Khi người dùng đổi máy, số lượt còn lại được khôi phục từ **backend balance/fulfillment ledger**, không phải lấy StoreKit `currentEntitlements` rồi cộng thêm 10, hay dùng Google Play query active purchases sau khi đã consume. Nếu backend không có ledger, giao dịch đã tiêu hao có thể không thể phục hồi tin cậy chỉ từ API hiện hành của client.

### 5.3. Subscription là trạng thái theo thời gian, không phải Boolean

Hệ thống có thể gặp:

- Mua thành công kỳ đầu, auto-renew đang bật.
- Kỳ tiếp theo đã gia hạn nhưng client chưa mở app.
- User tắt auto-renew; **quyền thường còn đến hết kỳ đã trả**, không lập tức hủy.
- Thanh toán gia hạn thất bại, vào grace/account hold tùy cấu hình store.
- Gói được nâng/hạ cấp, thay đổi base plan/offer và kỳ hiệu lực.
- Store hoàn tiền hoặc thu hồi giao dịch, có thể ngừng entitlement trước expiration trước đó.
- Subscription chuyển account/storefront/region hoặc dữ liệu giao dịch bị cập nhật sau thông báo ban đầu.

Do đó backend phải phân biệt **bằng chứng trạng thái từ store**, **thời gian hiệu lực**, **thời điểm thông tin được xác minh** và **chính sách business**; không chỉ set `isPremium=true` khi purchase callback đầu tiên xảy ra.

## 6. Android: Google Play Billing và những điểm bắt buộc kiểm

### 6.1. Luồng Android ở mức thiết kế

```mermaid
flowchart TD
    A["User chọn Premium trong app"] --> P["BillingClient query ProductDetails"]
    P --> L["launchBillingFlow với offer hợp lệ"]
    L --> S{"Purchase update/state"}
    S -->|"PENDING"| Q["Chờ; không grant entitlement"]
    S -->|"PURCHASED"| J["Persist purchase token candidate"]
    J --> B["Backend verify token với Google Play Developer API"]
    B --> V{"Package/product/state/owner valid?"}
    V -->|"No"| X["Denied/pending; diagnostics"]
    V -->|"Yes"| E["Idempotent entitlement/credit grant"]
    E --> K["Acknowledge hoặc consume đúng loại"]
    K --> R["Client query backend entitlement"]
    Q --> T["Query again on resume + RTDN/server updates"]
    T --> J
```

**Lưu ý về phiên bản:** Google Play Billing Library, lớp callback, phương thức `enablePendingPurchases`, offer token và quy tắc xử lý có thể thay đổi theo phiên bản dependency/target. Mã minh họa bên dưới biểu thị các API phổ biến, không phải cam kết tương thích mọi version; cần dùng tài liệu chính thức cho SDK build đang khóa.

### 6.2. `PurchasesUpdatedListener` không phải callback duy nhất

Store purchase sheet có thể:

- Trả giao dịch **PURCHASED**.
- Trả **PENDING** khi phương thức thanh toán chưa hoàn tất.
- Bị user cancel.
- Trả lỗi/connection interrupted.
- Thành công sau khi app bị kill, vì cửa hàng xác nhận giao dịch ngoài tiến trình app.

Vì vậy, **mỗi lần app trở lại trạng thái phù hợp** nên có cơ chế hỏi store qua `queryPurchasesAsync` cho các product types tương ứng và hỏi backend entitlement; không phụ thuộc `PurchasesUpdatedListener` chỉ chạy một lần chính xác. Android BillingClient lifecycle cần connect/disconnect hợp lý, xử lý service disconnected, không giữ Activity đã destroy.

### 6.3. Kotlin: mô hình gom purchase candidates từ các entry points

```kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.BillingResult
import com.android.billingclient.api.Purchase
import com.android.billingclient.api.PurchasesUpdatedListener

interface VerifiedPurchaseCandidateSink {
    fun recordCandidate(
        purchaseToken: String,
        productIds: List<String>,
        purchaseState: Int
    )
}

class PurchaseUpdateCollector(
    private val sink: VerifiedPurchaseCandidateSink
) : PurchasesUpdatedListener {

    override fun onPurchasesUpdated(
        billingResult: BillingResult,
        purchases: MutableList<Purchase>?
    ) {
        if (billingResult.responseCode != BillingClient.BillingResponseCode.OK) {
            // Cancelled, unavailable, disconnected, and other results
            // require distinct UX/diagnostics; do not grant here.
            return
        }
        purchases.orEmpty().forEach { purchase ->
            when (purchase.purchaseState) {
                Purchase.PurchaseState.PURCHASED,
                Purchase.PurchaseState.PENDING -> {
                    sink.recordCandidate(
                        purchaseToken = purchase.purchaseToken,
                        productIds = purchase.products,
                        purchaseState = purchase.purchaseState
                    )
                }
                else -> Unit
            }
        }
    }
}
```

**Quan trọng:** `recordCandidate()` chỉ tạo **bằng chứng cần kiểm**, không grant Premium. Sink là interface dự án phải triển khai với validation, persistence, auth/account và scheduling an toàn; callback không nên ghi DB/main thread lâu hoặc gọi network blocking. `Purchase.products` có thể gồm nhiều product IDs theo product model/SDK; backend kiểm tra exact product/offer/package tương ứng. Mã chỉ xử lý `BillingResponseCode.OK` cho demo; production cần phân loại cancellation, error, disconnect và retry.

### 6.4. Kotlin: hỏi lại những giao dịch đang được store báo sở hữu

```kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.Purchase
import com.android.billingclient.api.QueryPurchasesParams

fun queryCurrentPlayPurchases(
    client: BillingClient,
    sink: VerifiedPurchaseCandidateSink
) {
    val productTypes = listOf(
        BillingClient.ProductType.INAPP,
        BillingClient.ProductType.SUBS
    )

    productTypes.forEach { productType ->
        val params = QueryPurchasesParams.newBuilder()
            .setProductType(productType)
            .build()

        client.queryPurchasesAsync(params) { result, purchases ->
            if (result.responseCode != BillingClient.BillingResponseCode.OK) {
                // Record sanitized error; query can be retried later.
                return@queryPurchasesAsync
            }
            purchases.forEach { purchase: Purchase ->
                if (purchase.purchaseState ==
                    Purchase.PurchaseState.PURCHASED ||
                    purchase.purchaseState ==
                    Purchase.PurchaseState.PENDING
                ) {
                    sink.recordCandidate(
                        purchase.purchaseToken,
                        purchase.products,
                        purchase.purchaseState
                    )
                }
            }
        }
    }
}
```

**Cần trước khi gọi:** BillingClient phải connected/sẵn sàng; query INAPP/SUBS theo loại sản phẩm app bán, SDK trả kết quả bất đồng bộ. Không suy `purchases.isEmpty()` nghĩa user chưa từng tiêu dùng consumables, chưa từng mua ở tài khoản khác, hoặc backend entitlement phải xóa ngay. Đối với thuê bao hết hạn/đã hoàn tiền, backend phải hỏi store status theo contract, không chỉ nhìn snapshot client.

### 6.5. Tài khoản Google Play không tự trùng tài khoản ứng dụng

Một purchase token là bằng chứng từ Play cần xác minh **package name, product/plan, purchase state, trạng thái hoàn tiền/thu hồi, thời điểm và tính nhất quán**. Nó không tự chứng minh user hiện login `test-B` là chủ của entitlement `test-A`. Với Android BillingFlowParams, trường **obfuscated account/profile identifier** nếu use case/SDK cho phép có thể hỗ trợ liên kết/anti-fraud; nhưng:

- Không gửi email, số điện thoại, token auth hoặc ID nhạy cảm dạng rõ.
- Không tin một obfuscated identifier do client tự tạo là đủ để cấp quyền.
- Server vẫn phải kiểm authentication và mapping ledger của token.
- Một subscription purchase token có thể thay đổi khi có các giao dịch/upgrade/re-subscribe theo quy tắc; backend không mặc định token cũ luôn là ID duy nhất của một subscription vĩnh viễn.

Nếu token đã liên kết với A mà B cố restore, hãy trình bày thông điệp trung tính (“Giao dịch đã liên kết với một tài khoản khác”), cung cấp quy trình hỗ trợ/chuyển quyền theo policy, không làm lộ email A.

### 6.6. PENDING là trạng thái thanh toán, chưa phải quyền

Một giao dịch có thể chờ xác nhận vì phương thức thanh toán, giao dịch từ ngoài app hoặc các quy tắc store. Khi `purchaseState == PENDING`:

1. Hiển thị **“Đang chờ cửa hàng xác nhận”**, không gắn `premium_access=ACTIVE`.
2. Lưu token/ID candidate an toàn nếu app có quyền và cần đối soát.
3. Query lại store và backend trên các cơ hội phù hợp; không poll mỗi vài giây suốt ngày.
4. Khi store thực sự chuyển sang `PURCHASED`, backend verify rồi mới grant quyền.
5. Nếu pending bị hủy/không hoàn tất, đóng pending state theo bằng chứng, không tự charge/lặp mua.

**Đừng acknowledge hoặc consume một giao dịch chưa ở trạng thái đủ điều kiện.** Thời hạn acknowledge (khi áp dụng) và đồng hồ đếm được xác định theo store contract cho **PURCHASED**; không lấy timestamp user bấm Buy làm điểm bắt đầu cho pending giao dịch chưa hoàn tất.

## 7. Android: acknowledge, consume và fulfillment idempotent

### 7.1. Thứ tự giao dịch cần rõ

Cho một sản phẩm không tiêu hao hoặc thuê bao, luồng có tính bảo toàn:

```text
Store PURCHASED
  -> backend receives purchase token
  -> backend verifies purchase with Google Play
  -> backend transaction stores ledger and entitlement for correct owner
  -> app/backend acknowledges transaction when required
  -> client refreshes entitlement from server
```

Với consumable, bước cuối về phía Play thường là **consume theo API hợp lệ** thay vì ack riêng; việc consume cho phép mua lại sản phẩm. **Không consume trước khi hệ thống đã có cách bền vững để bảo toàn fulfillment**. Nếu app bị kill sau khi consume nhưng trước khi cộng credits mà backend không lưu ledger, có nguy cơ mất lượt. Ngược lại, nếu backend cộng credits rồi nhận callback consume/verification trùng, phải **không cộng lần thứ hai**.

### 7.2. Vì sao acknowledge quan trọng?

Google Play có hợp đồng **xác nhận mua hàng trong một khoảng thời gian nhất định** sau khi mua đủ điều kiện. Nếu không thực hiện, giao dịch có thể bị hoàn tiền/thu hồi theo chính sách; thời hạn/chế độ xử lý phải tra cứu theo store và Billing version hiện hành. Khi backend đã xác minh và cấp quyền, nên finalization một cách đáng tin cậy thay vì bỏ quên. Nhưng acknowledge/consume **không** được dùng làm “cờ verification”; một transaction chưa hợp lệ không được cấp Premium chỉ vì client có thể gọi API acknowledge.

### 7.3. Kotlin: acknowledge sản phẩm không tiêu hao/thuê bao

```kotlin
import com.android.billingclient.api.AcknowledgePurchaseParams
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.Purchase

fun acknowledgeVerifiedPurchase(
    client: BillingClient,
    purchase: Purchase,
    backendGrantedEntitlement: Boolean,
    onResult: (Boolean) -> Unit
) {
    if (purchase.purchaseState !=
        Purchase.PurchaseState.PURCHASED) {
        onResult(false)
        return
    }
    if (!backendGrantedEntitlement) {
        // Do not acknowledge based solely on local UI success.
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

    client.acknowledgePurchase(params) { result ->
        onResult(
            result.responseCode ==
                BillingClient.BillingResponseCode.OK
        )
    }
}
```

**Đây là đoạn mã minh họa**: `backendGrantedEntitlement` phải đến từ kết quả được backend xác minh cho **đúng token + product + owner**, không phải Boolean mà caller tự đặt true. Trước khi đưa vào production phải xử lý BillingClient connection, error codes, retry, quá hạn, chống gọi trùng, trường hợp server đã tự acknowledge qua Google Play Developer API và hóa đơn trùng. **Không khởi động acknowledge song song ở client và server thiếu phối hợp**, vì có thể tạo lỗi trạng thái/race không cần thiết.

### 7.4. Kotlin: consume khi đã bảo toàn credits

```kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.ConsumeParams
import com.android.billingclient.api.Purchase

fun consumeAfterDurableCreditGrant(
    client: BillingClient,
    purchase: Purchase,
    serverLedgerCommitted: Boolean,
    onResult: (Boolean) -> Unit
) {
    if (purchase.purchaseState !=
        Purchase.PurchaseState.PURCHASED ||
        !serverLedgerCommitted
    ) {
        onResult(false)
        return
    }

    val params = ConsumeParams.newBuilder()
        .setPurchaseToken(purchase.purchaseToken)
        .build()
    client.consumeAsync(params) { result, consumedToken ->
        val ok = result.responseCode ==
            BillingClient.BillingResponseCode.OK &&
            consumedToken == purchase.purchaseToken
        // If it failed or the response was lost, reconcile store
        // state and backend ledger before attempting again.
        onResult(ok)
    }
}
```

**Không dùng cách này để tiêu hao `premium_monthly`.** Consumable vs non-consumable là product contract. Nếu backend đã cộng 10 credits theo token rồi client gọi `consumeAsync` hai lần vì timeout, ledger vẫn phải giữ **một fulfillment**. Ở lần khôi phục sau khi token đã được consume, số credits còn lại lấy từ backend ledger/account, không cộng lại vì một callback cũ.

### 7.5. State machine của fulfillment

| Trạng thái backend | Ý nghĩa | Bước hợp lệ tiếp |
|---|---|---|
| `EVIDENCE_RECEIVED` | Có token từ app/notification, chưa verify đủ | Query/verify store |
| `STORE_PENDING` | Store báo chưa thanh toán hoàn tất | Chờ update; không grant |
| `STORE_PURCHASED_VERIFIED` | Store xác nhận và bằng chứng khớp product/package | Resolve owner/linkage |
| `FULFILLMENT_COMMITTED` | Ledger/entitlement đã ghi bền theo đúng account | Acknowledge/consume/finish phù hợp |
| `STORE_FINALIZED` | Store xác nhận bước finalization cần thiết | Theo dõi renew/revoke/refund |
| `ON_HOLD` | Gặp owner conflict/auth/fraud uncertainty | Không cấp mới; hỗ trợ/retry |
| `REVOKED` | Store verified refund/revocation hoặc policy yêu cầu | Cập nhật entitlement/ledger theo chính sách |

**Không nên** coi các trạng thái này là một enum tuyến tính đơn giản cho mọi loại store. Một subscription có nhiều kỳ/giao dịch và entitlement có thể đổi theo thời gian; ledger nên lưu sự kiện và quyết định theo phiên bản/period, không “set FINALIZED thì không cần xem nữa”.

## 8. Android: Google Play Developer API và RTDN

### 8.1. Backend mới là nơi kiểm tra thật

Backend dùng **Google Play Developer API** phù hợp loại mua hàng và phiên bản endpoint để xác thực token. Kiểm tối thiểu:

1. Token/product/package name trỏ đúng ứng dụng/cấu hình phát hành.
2. Purchase state thực sự đủ điều kiện cấp quyền, không còn PENDING.
3. Product ID, subscription base plan/offer nếu có, loại hàng hóa phù hợp entitlement được xin.
4. Tình trạng acknowledgment/consumption/finalization và refund/revocation nếu API cung cấp.
5. Thời gian hiệu lực/expiry/current subscription lifecycle được diễn giải theo contract.
6. Token/order/transaction linkage chưa bị cấp trùng cho account khác trái policy.
7. Response đến từ API/auth đúng store, không phải JSON do client tự khai.

Không cấp quyền chỉ vì client gửi `productId=premium_monthly` và `success=true`; client có thể bị sửa/hook, request có thể replay, hoặc token là của giao dịch khác.

### 8.2. RTDN là trigger, không phải bảng entitlement hoàn chỉnh

**Real-time Developer Notifications (RTDN)** cung cấp sự kiện liên quan thay đổi trạng thái mua/thuê bao qua hạ tầng thông báo của Google. Backend nhận event, xác minh nguồn/transport theo cấu hình và **query Google Play API** để lấy trạng thái hiện hành. Hãy nghĩ:

```text
Google Play state changes
  -> RTDN delivered to backend (may delay/duplicate/miss)
  -> backend enqueues verification by purchaseToken
  -> Google Play Developer API current state
  -> idempotent ledger/entitlement update
```

RTDN payload hoặc event type có thể chứa subscription/one-time product change ID, nhưng **không tự đủ** để kết luận Premium còn hạn, bị refund hay cần cấp bao nhiêu credits. Đọc state hiện hành của store và mapping account. Nếu notification không đến, cần **periodic/triggered server reconciliation** cho các subscription/active purchases trọng yếu, với rate limit phù hợp.

### 8.3. Subscription lifecycle và thời gian

| Tình trạng thuê bao | Ý nghĩa đối với backend | Điều tránh làm |
|---|---|---|
| New purchase verified | Có kỳ/entitlement sau khi linked owner | Không grant cho mọi account cùng device |
| Renewed | Cập nhật kỳ hiệu lực theo store verification | Không tăng gấp đôi thời hạn khi notification trùng |
| User canceled renewal | Có thể vẫn được hưởng phần đã trả cho tới expiry | Không revoke ngay chỉ do auto-renew off |
| Grace period | Cửa hàng có thể cho quyền tiếp tục theo cấu hình | Không hardcode quyền mọi store/grace giống nhau |
| Account hold/payment failure | Trạng thái quyền cần tuân thủ store và product policy | Không tự coi “payment failed” là đã refund toàn bộ |
| Paused/deferred/resubscribed | Quyền và ngày hiệu lực có thể thay đổi theo store API | Không suy từ một sự kiện cũ |
| Refund/revocation | Có thể cần revoke/sửa balance theo policy | Không tiếp tục Premium dựa local cache vô hạn |
| Upgrade/downgrade | Có thể tạo token/lineage mới và kỳ đổi | Không gắn vĩnh viễn một token duy nhất |

Vì danh mục trạng thái API và endpoint có thể thay theo Google Play Billing/Developer API version, bài tập dùng **nhóm trạng thái nghiệp vụ** thay vì đóng đinh mọi enum/tên endpoint có thể thay đổi. Khi triển khai thật, ghi lại mapping cụ thể vào tài liệu backend và test từng trường hợp sandbox.

### 8.4. Tại sao orderId không phải idempotency key chung?

Một `orderId` có thể không có khi PENDING hoặc thay đổi theo renewal/period. Các loại purchase có định danh khác nhau, và một subscription có thể gồm nhiều kỳ. Backend cần chọn **khóa giao dịch store ổn định theo semantics**: Play purchase token + product/store scope/entitlement kind, hoặc token + dòng renewal/period khi thực hiện accounting phù hợp. Không dùng timestamp user bấm Buy hay accountId đơn lẻ làm unique transaction key.

Một hệ thống ledger phải trả lời được:

- Giao dịch này đã verify chưa?
- Nó thuộc product/tenant/owner nào?
- Có bao nhiêu lần fulfillment đã commit? (**Một** lần cho cùng consumable transaction.)
- Kỳ thuê bao hiện tại nào đang hiệu lực?
- Đã refund/revoke chưa?
- Store finalization có cần retry không?

## 9. iOS: StoreKit 2 và giao dịch có chữ ký

### 9.1. Chọn StoreKit 2 khi deployment target hỗ trợ

Trong ứng dụng Swift/SwiftUI native dùng StoreKit 2, có các API quan trọng:

| API | Trách nhiệm | Không thay thế |
|---|---|---|
| `Product.products(for:)` | Lấy product metadata/giá được StoreKit cung cấp | Backend entitlement |
| `Product.purchase()` | Khởi chạy giao dịch mua qua store | Server verification/fulfillment |
| `VerificationResult<Transaction>` | Phân biệt transaction đã được StoreKit xác minh chữ ký và không xác minh được | Kiểm owner tài khoản app/tenant, current subscription server status |
| `Transaction.currentEntitlements` | Liệt kê giao dịch/quyền đang được StoreKit báo đủ điều kiện ở thiết bị | Toàn bộ lịch sử consumables/ledger backend |
| `Transaction.updates` | Luồng cập nhật giao dịch sau purchase/ngoài purchase sheet | Một callback được bảo đảm duy nhất hoặc mọi refund update đúng giờ |
| `AppStore.sync()` | Yêu cầu đồng bộ lại thông tin giao dịch với App Store khi người dùng chủ động restore | Tự cấp quyền khi backend chưa verify |
| `Transaction.finish()` | Đánh dấu app đã xử lý giao dịch theo StoreKit contract | Xóa obligations của backend hoặc hoàn tiền |

StoreKit có nhiều phiên bản/cách tích hợp; code Swift trong bài dùng API StoreKit 2 phổ biến nhưng **không thay thế kiểm tra deployment target, Xcode/SDK, entitlement, sandbox/TestFlight và server API hiện hành**.

### 9.2. Kiểm verified trước khi xem là bằng chứng

`Product.purchase()` có thể trả các nhánh:

- **Success + verified transaction**: StoreKit xác minh được giao dịch ở tầng client; app tiếp tục liên kết với owner/backend.
- **Success + unverified transaction**: không được grant chỉ vì result là success; ghi lỗi an toàn, tìm con đường xác minh hợp lệ.
- **Pending**: Ask to Buy hoặc giao dịch chưa hoàn tất; app chờ update, không bật Premium.
- **User cancelled**: không báo thanh toán đã thất bại do server, không tạo giao dịch mới âm thầm.
- **Thrown error**: phân loại lỗi StoreKit/connection và cho retry thích hợp; không tự grant.

**Verified bởi StoreKit trên client ≠ entitlement đã được backend cấp cho account ứng dụng.** Với hệ thống có server, cần chuyển bản ghi có chữ ký/transaction reference tới backend, verify và map owner theo chính sách.

### 9.3. Swift: điều phối mua hàng theo state machine

```swift
import Foundation
import StoreKit

enum PurchaseUIState {
    case waitingForStore
    case pendingStoreApproval
    case userCancelled
    case waitingForServerVerification
    case unverifiedStoreTransaction
}

protocol StoreTransactionGateway: Sendable {
    // Backend must verify JWS, app/owner, product and status.
    func submitSignedTransaction(
        _ signedJWS: String,
        expectedProductId: String
    ) async throws
}

func purchasePremium(
    product: Product,
    backend: any StoreTransactionGateway
) async throws -> PurchaseUIState {
    let result = try await product.purchase()

    switch result {
    case .success(let verification):
        switch verification {
        case .verified(let transaction):
            // Never grant permanent entitlement from this callback.
            // Backend may still respond with PENDING/CONFLICT.
            try await backend.submitSignedTransaction(
                transaction.jwsRepresentation,
                expectedProductId: transaction.productID
            )
            return .waitingForServerVerification

        case .unverified:
            return .unverifiedStoreTransaction
        }

    case .pending:
        return .pendingStoreApproval

    case .userCancelled:
        return .userCancelled

    @unknown default:
        return .waitingForStore
    }
}
```

**Đoạn mã cố ý chưa gọi `transaction.finish()` và chưa cấp Premium**: nó chỉ minh họa tách purchase sheet khỏi backend. Trong production, transaction processing coordinator phải xử lý **durable evidence, verification/fulfillment, finalize và retry** theo contract; việc không bao giờ finish sẽ gây giao dịch chưa hoàn tất/lặp cập nhật. Nếu backend không reachable, hãy lưu một intent/transaction reference được bảo vệ, retry theo policy và vẫn cho user xem trạng thái pending, thay vì vô hạn treo giao dịch hoặc tự gắn `premium_access=true`.

Không đưa `transaction.jwsRepresentation` vào analytics/logs hay UI; chuỗi này chứa signed transaction data cần xử lý bảo mật. Backend phải **verify chữ ký/trust chain, bundle ID/app environment/product, transaction state và owner linkage**, không chỉ parse JSON trong JWS.

### 9.4. Lắng nghe Transaction.updates ngoài màn hình mua

Giao dịch có thể hoàn tất khi user không ở purchase screen: Ask to Buy được phê duyệt, status thay đổi, quá trình mua ở thiết bị khác hoặc app restart. Khi app đang chạy, nên có **một update listener có lifecycle rõ**:

```swift
import StoreKit

@MainActor
final class StoreUpdateCoordinator {
    private var updatesTask: Task<Void, Never>?

    func start(
        onVerifiedTransaction:
            @escaping @Sendable (Transaction) async -> Void
    ) {
        guard updatesTask == nil else { return }
        updatesTask = Task {
            for await result in Transaction.updates {
                if Task.isCancelled { break }
                switch result {
                case .verified(let transaction):
                    await onVerifiedTransaction(transaction)
                case .unverified:
                    // Report sanitized issue; do not grant.
                    continue
                }
            }
        }
    }

    func stop() {
        updatesTask?.cancel()
        updatesTask = nil
    }
}
```

**Khung minh họa chưa làm đầy đủ:** không tự động `finish()`, chưa lưu evidence, chưa có exception handling của backend/commit, chưa phân owner hay sử dụng actor/service DI. Một `Task<Void,Never>` không nên vô tình giữ UI View tạo mới khi navigation; đặt coordinator ở app/service lifetime thích hợp. Tùy Swift 6 strict concurrency và StoreKit SDK, cần xem lại actor/sendability captures trước khi build.

**Không chỉ nghe `Transaction.updates`.** Lúc app khởi động lại, nhiều entitlement đã tồn tại nhưng không có update mới trong lifetime; phải hỏi `Transaction.currentEntitlements` và backend.

### 9.5. Swift: đọc quyền đang hiện hữu ở StoreKit

```swift
import StoreKit

struct VerifiedStoreRecord: Sendable {
    let productId: String
    let transactionId: UInt64
    let originalTransactionId: UInt64
    let signedJWS: String
}

func currentVerifiedStoreRecords() async -> [VerifiedStoreRecord] {
    var records: [VerifiedStoreRecord] = []
    for await result in Transaction.currentEntitlements {
        switch result {
        case .verified(let tx):
            guard tx.revocationDate == nil else { continue }
            records.append(
                VerifiedStoreRecord(
                    productId: tx.productID,
                    transactionId: tx.id,
                    originalTransactionId: tx.originalID,
                    signedJWS: tx.jwsRepresentation
                )
            )
        case .unverified:
            continue
        }
    }
    return records
}
```

StoreKit 2 `currentEntitlements` là đường đọc **các quyền hiện hành mà StoreKit biết**, không phải toàn bộ lịch sử đơn hàng/consumable đã finish. Nếu không tìm thấy một transaction ở đây, backend **không được ngay lập tức** xóa mọi entitlement server một cách mù quáng — có thể do khác account, offline, sync lag, store API limitation hoặc product type. Cần lấy store status có thẩm quyền và xét chính sách sản phẩm/owner.

### 9.6. Restore button và AppStore.sync()

Apple StoreKit 2 cung cấp `AppStore.sync()` để cập nhật dữ liệu giao dịch theo yêu cầu người dùng. Nó có thể yêu cầu xác thực Apple Account; **không gọi tự động liên tục mỗi lần app launch** để tránh làm phiền. UI điển hình:

```swift
import StoreKit

enum RestoreOutcome {
    case noVerifiedRecords
    case submittedForReconciliation(Int)
}

func restorePurchasesOnUserAction(
    backend: any StoreTransactionGateway
) async throws -> RestoreOutcome {
    // Invoke from explicit "Khôi phục mua hàng" action.
    try await AppStore.sync()

    let records = await currentVerifiedStoreRecords()
    guard !records.isEmpty else {
        return .noVerifiedRecords
    }

    for record in records {
        try await backend.submitSignedTransaction(
            record.signedJWS,
            expectedProductId: record.productId
        )
    }
    return .submittedForReconciliation(records.count)
}
```

**Quan trọng:** `submittedForReconciliation(n)` **không phải** “khôi phục thành công n gói Premium”; nó chỉ cho biết app đã gửi n records để kiểm chứng. Backend có thể trả owner mismatch, expired, revoked hoặc sản phẩm không thuộc phạm vi. Sau khi gửi, UI phải **fetch current backend entitlement** rồi hiển thị kết quả thực. Nếu không có record, app vẫn nên hỏi backend xem tài khoản app đã có entitlement từ nguồn hợp lệ trước đó hay chưa.

### 9.7. Transaction.finish() và việc không bỏ rơi giao dịch

StoreKit 2 có `transaction.finish()` sau khi app **hoàn thành xử lý giao dịch và cung cấp quyền/giá trị đúng contract**. Nếu mạng chập chờn và backend không khả dụng, sản phẩm cần một chiến lược:

1. Lưu evidence/transaction ID trong journal bảo vệ hoặc đảm bảo có đường query lại StoreKit.
2. Ghi trạng thái **WAITING_FOR_VERIFICATION**; không grant tùy ý.
3. Retry/ask backend theo policy; backend ledger đảm bảo không fulfill hai lần.
4. Khi fulfillment được xác nhận/đã bền, `finish()` theo StoreKit hướng dẫn.
5. Nếu app crash trước finish, lần chạy sau tìm lại unfinished/updates và tiếp tục; không bỏ quên transaction.

Không thực thi finish một cách mù quáng ngay khi `purchase()` trả verified nhưng trước khi có bất kỳ cách bền vững nào đảm bảo người dùng sẽ nhận quyền. Ngược lại, không để transaction **không finish vô hạn** chỉ vì UI screen đã đóng. Đây là nghĩa vụ của purchase coordinator ở cấp app/service, không phải của một View.

## 10. App Store Server API và App Store Server Notifications V2

### 10.1. Tại sao iOS cần backend verification?

Ngay cả khi `VerificationResult.verified` trên thiết bị, backend vẫn cần:

- Nhận evidence/signed transaction tương ứng product/app/bundle.
- Xác minh JWS theo Apple trust chain hoặc dùng API/library xác minh phù hợp; kiểm environment/storefront theo hợp đồng.
- Liên kết **original transaction ID/transaction ID** với đúng app account/tenant.
- Kiểm subscription status, expiration, auto-renew, grace, revocation/refund và family sharing nếu product hỗ trợ.
- Phân biệt giao dịch mới/renewal khỏi lịch sử đã xử lý.
- Lưu event ledger/entitlement bền để user đăng nhập thiết bị khác lấy quyền đúng.

**App Store Server API** hỗ trợ truy vấn thông tin giao dịch/subscription theo API hiện hành. Backend có thể dùng **App Store Server Notifications V2** để nhận sự kiện như renewal, expiration, refund, revocation/renewal preferences... và gọi store API xác minh current state.

### 10.2. V2 signedPayload không được chỉ base64 decode

Một notification V2 có thể mang `signedPayload` dạng JWS với dữ liệu như notification type/subtype, signed transaction info và signed renewal info. Xử lý đúng:

```text
receive App Store Server Notification V2
  -> verify JWS signature, certificate chain, bundle ID/environment
  -> dedupe notification UUID / event identity
  -> resolve originalTransactionId / transactionId
  -> query/validate current transaction/subscription state as needed
  -> map to authorized appAccount owner
  -> reduce entitlement in DB transaction
  -> record signed event and provider status safely
```

Không tin một HTTP POST mang JSON `notificationType=REFUND` nhưng không có chữ ký/verification. Không lấy việc event type là **DID_RENEW** làm bằng chứng kỳ chưa từng được cấp; backend phải dùng store period/transaction IDs/idempotency để tránh gia hạn hai lần vì retry notification.

### 10.3. Original transaction ID và subscription group

Một chuỗi thuê bao Apple có thể có **nhiều transaction IDs** qua renewal; original transaction ID giúp truy ra chuỗi mua theo StoreKit contract. Với subscription groups/product upgrades, entitlement policy phải chọn trạng thái **hiện hành và quyền cao nhất hợp lệ** theo app rules, không lấy transaction cũ đầu tiên mà ignore mọi renewal/revoke. Không dùng một transaction ID làm key cho toàn bộ thời hạn vĩnh viễn.

### 10.4. Refund, revocation và entitlement snapshot

Giả sử App Store Server Notifications báo refund tại thời điểm app offline:

- Backend verify event/store status.
- Nếu entitlement phải revoke, backend cập nhật state/reason/time theo policy.
- Khi client online, nó fetch entitlement mới và tắt feature có quyền bị thu hồi; xử lý dữ liệu người dùng đã tạo theo chính sách công bằng và riêng tư.
- Không xóa báo cáo gốc/các bản nháp cá nhân chỉ vì Premium không còn, trừ khi có hợp đồng rõ; chuyển sang read-only/limited feature nếu phù hợp.
- Nếu client còn bản snapshot offline, cho phép sử dụng theo **offline entitlement lease** đã định nghĩa, không dựa mãi vào local `isPremium`.

Store notification có thể đến muộn/sai thứ tự; **mốc effective date, transaction state và current verification** quyết định chứ không phải mốc receipt của backend.

## 11. Backend: purchase ledger và entitlement projection

### 11.1. Vì sao cần hai loại dữ liệu?

**Transaction ledger** trả lời: cửa hàng đã ghi nhận giao dịch nào, bằng chứng ra sao, thuộc account nào, đã fulfillment mấy lần, có bị refund/revoke không? **Entitlement projection** trả lời: **ngay lúc này** account có thể dùng tính năng nào, đến khi nào, với hạn chế nào?

Hai bảng không đồng nhất. Một người có thể mua non-consumable và sau đó mua thuê bao; hai store transactions có thể tạo cùng một entitlement `premium_access`. Khi thuê bao bị refund, không được tắt entitlement nếu account vẫn có quyền hợp lệ từ non-consumable khác.

### 11.2. Schema tham khảo

```text
StoreTransactionLedger {
  store: GOOGLE_PLAY | APP_STORE
  environment: SANDBOX | PRODUCTION
  appIdentifier: packageName or bundleId
  storeTransactionKey: stable key derived from store contract
  originalTransactionKey: optional subscription lineage
  productId
  accountScope: opaque owner/tenant
  tokenRefEncrypted: optional protected Play purchase token
  signedEvidenceRef: optional protected Apple JWS record
  purchaseState: PENDING | VERIFIED | REVOKED | REFUNDED | ...
  purchasedAt, expiresAt, revokedAt: store-derived timestamps
  verifiedAt: backend timestamp
  fulfillmentState: NOT_GRANTED | GRANTED | BLOCKED
  finalizationState: REQUIRED | DONE | RETRY_PENDING | NOT_APPLICABLE
  storeVersionOrEffectivePeriod: optional
}

EntitlementGrant {
  accountScope
  entitlementId: premium_access
  sourceStore, sourceTransactionKey
  productId
  effectiveFrom, effectiveUntil: time range / nullable
  status: ACTIVE | GRACE | EXPIRED | REVOKED | BLOCKED
  lastVerifiedAt
  policyVersion
}

EntitlementSnapshot {
  accountScope
  entitlementId
  effectiveAccess: ENABLED | DISABLED | LIMITED | VERIFYING
  validUntil
  projectionVersion
  generatedAt
}
```

**Đây là mô hình khái niệm**, không dùng trực tiếp làm schema production: Play purchase token có thể cần **mã hóa có thể giải mã an toàn** để gọi store API; hash/opaque key có thể dùng để index mà không log token. Apple JWS cần bảo vệ, retention/PII policy. Các trường `expiresAt`/status khác nhau giữa loại sản phẩm; không ép mọi non-consumable có thời gian hết hạn.

### 11.3. Khóa duy nhất cần đúng phạm vi

```text
UNIQUE(store, environment, appIdentifier, storeTransactionKey)
UNIQUE(storeTransactionKey, fulfillmentEffectKey, accountScope)
```

**Lưu ý ký hiệu:** đây là ràng buộc ý tưởng, không phải câu SQL đã được triển khai. Một transaction có thể có nhiều quyền/fulfillment effects hợp lệ nếu product bundle; khóa idempotency nên theo **effect đã cam kết**. Đối với consumable `export_credits_10`, một payment đã verified thường tạo đúng **một** hiệu ứng `GRANT_10_CREDITS`; retry cùng receipt không tạo thêm 10 credits. Khi mua thêm lần mới, store cung cấp một transaction identity khác theo contract.

### 11.4. Transaction bất biến và snapshot có thể thay đổi

Ledger nên lưu các **sự kiện đã được xác minh** và nguồn, trong khi entitlement projection có thể đổi theo trạng thái mới nhất. Ví dụ:

```text
09:02  Purchase verified, tx K1 => entitlement ACTIVE to period end
Next month renewal K2 => extends entitlement after verifying new period
Later refund K2 => revokes/refunds that period according to policy
Another valid non-consumable K3 => may continue premium_access
```

Không “xóa sạch ledger K2” khi có refund; cần audit một cách giảm nhạy cảm để có thể đối soát, tranh chấp và kiểm lỗi. Khi quyền thay đổi, backend tính **tất cả grants còn hợp lệ** theo product policy.

### 11.5. Từng nền tảng có định danh riêng

| Store | Định danh quan trọng | Điểm cần cẩn trọng |
|---|---|---|
| Google Play | Purchase token, product/plan, package name, subscription lineage theo API | Subscription/token có thể thay đổi; consumable consume xong không nằm trong active purchases |
| App Store | Transaction ID, original transaction ID, product ID, signed transaction/JWS | Renewal tạo transactions mới; currentEntitlements không là toàn bộ consumable history |
| App account | Opaque account/tenant ID được authenticated | Không tự lấy store token làm primary user ID |
| Backend domain | Entitlement grant ID và fulfillment effect key | Không dùng purchase callback timestamp làm unique key |

### 11.6. Một bản entitlement snapshot phải đủ rõ cho client

```json
{
  "accountScope": "test-A",
  "entitlementId": "premium_access",
  "effectiveAccess": "ENABLED",
  "validUntil": "2030-01-31T23:59:59Z",
  "projectionVersion": 42,
  "verifiedAt": "2030-01-15T09:02:00Z",
  "source": "STORE_VERIFIED",
  "offlineUsePolicy": {
    "allowed": true,
    "maxAgeSeconds": 86400
  }
}
```

Các timestamp là **giả định về một môi trường test**; không liên quan ngày hệ thống hiện tại. Trên thực tế backend chỉ đưa dữ liệu client cần, không tiết lộ purchase token/JWS/bằng chứng nhạy cảm. `validUntil` có thể null cho quyền vĩnh viễn; `verifiedAt` không tự bảo đảm không có hoàn tiền ngay sau đó.

## 12. Thuật toán backend verify — link — grant — finalize

### 12.1. Một request từ client không phải bằng chứng đủ

Client gửi về backend một **candidate** với store/product/evidence. Backend cần validate:

```text
Authenticated POST /purchase-evidence
  accountScope <- from server auth session (not trusted body)
  store <- expected client platform, validated
  package/bundle/appIdentifier <- server config
  productId <- request hint, verified against store response
  purchaseToken or signedTransaction <- protected body
```

Endpoint phải có rate limit, request size limit, TLS, anti-abuse và logging giảm nhạy cảm. Không lưu raw evidence vào URL query, không dùng screenshot hóa đơn làm nguồn cấp quyền tự động.

### 12.2. Transaction reducer pseudocode

```text
handlePurchaseEvidence(request, authenticatedAccount):
  reject malformed store/product/evidence
  storeState = verifyWithStore(
      evidence=request.evidence,
      expectedAppIdentifier=serverConfig.appId,
      expectedEnvironment=serverConfig.environment
  )

  if storeState.invalid or app/product mismatch:
      return REJECTED_WITHOUT_GRANT

  if storeState.PENDING:
      recordPendingCandidateSafely()
      return WAITING_FOR_STORE

  lock storeTransactionKey/lineage to serialize concurrent processing
  begin backend DB transaction:
      existingLink = findStableOwnerBinding(storeTransactionKey)
      if existingLink belongs to another account:
          insert dispute/support state, no entitlement grant
          commit and return OWNER_CONFLICT

      upsert immutable verified store transaction record
      bind owner if not linked and policy permits
      effectKey = derive stable fulfillment effect
      if effectKey not already granted:
          insert grant/credit ledger effect exactly once
      recompute current entitlement from valid grants/periods
      increment projection version only if state changed
  commit

  enqueue store finalization if required and not done
  return CONFIRMED_ENTITLEMENT_SNAPSHOT
```

**Để thực thi thật:** API store verification là network I/O, thường không nên giữ database lock suốt cuộc gọi mạng. Nên verify bên ngoài transaction, sau đó **kiểm lại state/owner dưới DB lock** và áp dụng compare-and-set/idempotency; nếu response có thể cũ, reconciliation lại với store trước khi quyết định revoke/expiry. Pseudocode mô tả thứ tự logic, không có ý nghĩa “giữ một SQL transaction mở trong 60 giây”.

### 12.3. Tại sao cần transaction ở backend?

Giả sử cùng token `K1` được gửi đến từ:

- Android `PurchasesUpdatedListener`.
- Android `queryPurchasesAsync` khi mở app.
- Google RTDN.
- Một retry API do client mất response.

Nếu mỗi nhánh có logic riêng “thấy K1 thì insert +10 credits”, người dùng nhận **40 credits** cho một lần mua. Một unique fulfillment effect key + DB transaction/idempotent reducer ngăn duplicate dù server nhận nhiều event. Với thuê bao, token/renewal period cần khóa theo đúng contract, không cộng kỳ hiệu lực theo số notifications.

### 12.4. Không grant khi owner conflict

Store transaction K1 đã liên kết với app account A. B đang login trên cùng thiết bị và gửi lại K1:

```text
backend auth = B
store evidence K1 verifies as valid
ledger binding K1 -> A
=> OWNER_CONFLICT / SUPPORT_FLOW
=> no Premium to B
```

Store evidence hợp lệ **không giải quyết tranh chấp app ownership**. Backend cần chính sách hỗ trợ khi khách thực sự đổi tài khoản và quyền lợi cần chuyển, nhưng chuyển ownership phải là một giao dịch quản trị riêng có kiểm soát/audit, không do một client callback tự quyết.

### 12.5. Finalization có thể tách bất đồng bộ

Sau ledger commit, một background server worker có thể thực hiện store finalization nếu store hỗ trợ:

```text
FULFILLMENT_COMMITTED
  -> FINALIZE_REQUESTED
  -> Google acknowledge/consume or Apple finish coordination
  -> FINALIZED when store confirms
```

Với Apple `Transaction.finish()` thực hiện ở client StoreKit 2, backend không mặc nhiên có đúng API tương đương để “finish” transaction như client; coordinator phải phối hợp trạng thái đã fulfill và client retries. Với Google Play, một số finalization API có thể thực hiện qua client hoặc server theo API hợp lệ; chọn một owner của bước này và có reconciliation. **Không ghi FINALIZED chỉ vì enqueue yêu cầu thành công**.

## 13. Thông báo store là trigger: out-of-order, duplicate và missing events

### 13.1. Notification có thể đến sai thứ tự

Ví dụ thuê bao:

```text
T0: Store verifies subscription ACTIVE through Jan 31
T1: Store renews for Feb
T2: Backend sees renewal notification for Feb
T3: An older "expired Jan" notification arrives late
```

**Sai:** thấy T3 thì set entitlement EXPIRED, dù store đã có kỳ Feb hợp lệ.

**Đúng:** xử lý event theo **store transaction/period effective time và current status**; query store, reconcile, chỉ cập nhật projection nếu trạng thái có thẩm quyền mới hơn. Không mặc định message delivery order phản ánh transaction order.

### 13.2. Notification có thể bị mất

Backend có thể mất một RTDN/App Store Server Notification do cấu hình, retry/retention, lỗi endpoint hoặc downtime. Do đó:

- Client query current store purchases/entitlements khi có cơ hội.
- Backend định kỳ đối soát active subscriptions quan trọng theo API/quota hợp lệ.
- Khi user bấm Restore, backend thực hiện verification on-demand.
- Khi user đăng nhập lại, backend trả entitlement snapshot gần nhất và nếu stale có thể queue verification.
- Có monitoring **số subscription cần verify**, **lastVerificationAge** và **provider notification failure**.

Không dùng cron gọi store API mỗi vài giây cho mọi account; phải cân đối quotas, latency, quyền và chi phí. Mục tiêu là **event-driven + bounded reconciliation**.

### 13.3. Notification không phải quyền cấp phát

Một HTTP request báo “REFUND” không được trực tiếp xóa entitlement. Hệ thống phải verify signature/source và hỏi store current state khi cần. Ngược lại, một notification “RENEWED” không được cấp thêm một kỳ khi token/period đã ghi trước đó.

### 13.4. Khi chứng cứ mới không thống nhất với dữ liệu cũ

Backend có thể đang lưu kỳ entitlement tới 31/01, store API mới cho thấy refund hiệu lực 20/01. Ledger nên ghi **source evidence mới**, giảm validUntil/revoke theo policy, phát projection version tăng và cho client biết quyền đã thay đổi. Nếu API trả transient error, **không** mặc định “không có entitlement” rồi tắt tính năng tức thì; xử lý trạng thái **UNVERIFIED_STALE**/grace policy phù hợp cho tới khi có chứng cứ chắc chắn.

### 13.5. Một reducer cần xử lý từ nhiều nguồn

```text
Client candidate (Play/StoreKit)
RTDN / App Store Server Notification
Scheduled subscription state refresh
User-initiated Restore
Support-verified account transfer
Refund/revocation reconciliation
        |
        v
Common verification + idempotent entitlement reducer
        |
        v
Versioned EntitlementSnapshot for client
```

Khi mọi entry point đi qua cùng reducer, ít có nguy cơ mỗi webhook tự set Boolean `active` theo logic riêng và gây đảo trạng thái tùy thứ tự callback.

## 14. Offline, mất kết nối store và entitlement cache

### 14.1. Có ba mạng có thể lỗi độc lập

Một purchase flow liên quan:

1. Kết nối **app ↔ Google Play/App Store SDK/store service**.
2. Kết nối **app ↔ backend của sản phẩm**.
3. Kết nối **backend ↔ store verification APIs/notification provider**.

Việc người dùng có Wi-Fi không đảm bảo cả ba tuyến đều hoạt động. Store purchase sheet có thể thành công trong khi backend đang timeout; backend có thể đã grant nhưng response không về app; store notifications có thể tới trễ. Vì vậy UI không được gộp mọi lỗi thành “Thanh toán thất bại”.

### 14.2. Phân biệt lỗi xác minh với lỗi không có quyền

| Trạng thái | Ý nghĩa | UI/entitlement |
|---|---|---|
| `VERIFIED_ACTIVE` | Backend có store evidence hợp lệ và entitlement đang hiệu lực | Bật Premium đúng hạn |
| `PURCHASE_PENDING` | Store chưa xác nhận thanh toán | Không grant; hiển thị đang chờ |
| `VERIFICATION_QUEUED` | Có evidence nhưng backend chưa check được store | Hiển thị đang xác minh; không khẳng định thất bại |
| `VERIFY_TRANSIENT_ERROR` | Store/Internet tạm lỗi | Retry khi có cơ hội, giữ last trusted state theo policy |
| `OWNER_CONFLICT` | Giao dịch hợp lệ nhưng liên kết app account khác | Không cấp thêm, hỗ trợ/chuyển tài khoản |
| `EXPIRED` | Store xác nhận hết kỳ hiệu lực | Dừng entitlement theo policy |
| `REVOKED_OR_REFUNDED` | Store xác nhận thu hồi/hoàn tiền | Thu hồi entitlement/điều chỉnh theo policy |
| `UNVERIFIED_EVIDENCE` | Chứng cứ không qua xác minh, sai product/app | Không cấp quyền, ghi lỗi có cấu trúc |
| `NO_PURCHASE_FOUND` | Query trong phạm vi store/account hiện tại không thấy giao dịch | Không tự kết luận mọi quyền backend đã bị mất |

Một người đã trả tiền không nên bị yêu cầu **mua lại ngay** chỉ vì backend tạm không kết nối. Hiển thị “Đang kiểm tra giao dịch, thử lại” và có đường Restore/Support; nếu backend đã grant, app có thể lấy snapshot sau.

### 14.3. Cache quyền offline có điều kiện

Ứng dụng hiện trường cần làm việc khi không có sóng. Nếu sản phẩm cho phép dùng Premium offline trong **một khoảng giới hạn**, cần lưu:

```text
OfflineEntitlementSnapshot {
  accountScope: test-A
  entitlementId: premium_access
  entitlementVersion: 42
  serverSignedOrAuthenticatedSnapshotRef: optional
  lastVerifiedAtUtc: server time
  effectiveUntilUtc: store-derived or policy date
  maxOfflineAgeSeconds: product policy
  capturedMonotonicTime: optional same-boot clock
}
```

Một quy tắc có thể là:

\[
\text{Cho phép offline}
=\text{đúng owner}
\land\text{đã verify trước đó}
\land\text{chưa hết kỳ/quyền}
\land\text{snapshot chưa vượt độ cũ cho phép}.
\]

**Ví dụ maxOfflineAgeSeconds=86400 (24 giờ) là chính sách giả định**, không phải điều khoản Apple/Google. Đồng hồ wall-clock có thể bị chỉnh; monotonic time không sống qua mọi reboot; sản phẩm cần thiết kế cách xử lý clock rollback/thiết bị bị sửa giờ, không biến offline lease thành bảo mật tuyệt đối. Với nội dung trả phí nhạy cảm hoặc account bị thu hồi, cân bằng UX offline và chống abuse theo business/security review.

### 14.4. Khi server đã refund nhưng client offline

App có thể vẫn có snapshot Premium active trong cache và không biết refund vừa xảy ra. Có hai lựa chọn tùy sản phẩm:

- Chỉ cho xem dữ liệu đã lưu, hạn chế hành động cần server-side Premium, và đồng bộ lại khi online.
- Cho dùng một **lease offline ngắn** đã công bố, chấp nhận rủi ro tạm có quyền khi chưa biết revocation.

Không nói “hỗ trợ offline ⇒ bảo đảm biết refund tức thì”. Nếu hệ thống cần chặn quyền ngay lập tức, hành động có tác dụng server phải **kiểm backend authorization mỗi lần**, không dựa vào cache.

### 14.5. Offline không thể hoàn tất purchase verification tùy tiện

Nếu người dùng vừa mua thành công nhưng không gửi được chứng cứ backend, UI có thể ghi **“Giao dịch được cửa hàng ghi nhận, đang xác minh quyền”**. Cần persist reference theo OS và retry. Đừng tự cấp vĩnh viễn một subscription khi chưa xác minh owner/state; cũng đừng xóa pending evidence chỉ vì user bấm Back hoặc app bị kill. Restore/query store khi online cung cấp đường phục hồi.

### 14.6. Dữ liệu người dùng sau khi mất Premium

Khi entitlement chuyển từ ACTIVE → EXPIRED/REVOKED:

- **Không xóa ghi chú, ảnh hay bản nháp cá nhân một cách bất ngờ.**
- Có thể dừng sync cloud hoặc upload lớn, giữ local read/export cơ bản theo product policy.
- Giải thích tính năng bị khóa và đường quản lý/khôi phục mua hàng.
- Nếu có dữ liệu server cần dọn theo retention, thực hiện theo hợp đồng và quyền riêng tư, không do một UI toggle cục bộ.
- Những tác vụ đang chạy có thể cần hủy hoặc finish an toàn, không để entitlement A ảnh hưởng B.

Một tính năng Premium mất quyền **không phải lý do xóa dữ liệu cá nhân chưa đồng bộ**.

## 15. Trải nghiệm khôi phục mua hàng và đối soát trên thiết bị

### 15.1. Các điểm nên trigger reconciliation

| Trigger | Android | iOS | Mục tiêu |
|---|---|---|---|
| Login thành công | Backend entitlement + Play query phù hợp | Backend entitlement + currentEntitlements | Khôi phục quyền của app account |
| App startup/resume | Query purchases theo policy và fetch server | Current entitlements + Transaction.updates listener | Bắt giao dịch đã thành công khi app không chạy |
| Purchase result | Collect purchase token, verify backend | Verified JWS, verify backend | Grant đúng một lần |
| User bấm Restore | Query Play purchases + backend | User-initiated AppStore.sync + backend | Cập nhật quyền từ store theo hành động user |
| Server push/notification | Không nhất thiết hiển thị, có thể trigger refresh | Notification server/foreground sync | Phản ánh renew/refund ở backend |
| App account switch | Cancel/fence requests; fetch B | Tương tự | Không rò entitlement A |
| Backend entitlement version đổi | Client fetch new snapshot | Client fetch new snapshot | Đồng bộ UI với store-derived server state |

Không có yêu cầu tự động gọi `AppStore.sync()` khi khởi động để “bắt buộc restore”; người dùng có thể gặp prompt Apple ID không mong muốn. Đối với Android, query purchases là cơ chế thích hợp để xem những giao dịch store hiện báo sở hữu; các API/latency phải tuân thủ Billing lifecycle.

### 15.2. State machine cho một nút “Khôi phục mua hàng”

```text
IDLE
 -> QUERYING_STORE
 -> VERIFYING_WITH_SERVER
 -> one of:
      RESTORED_ACTIVE
      ALREADY_ACTIVE
      NO_ELIGIBLE_PURCHASES
      PURCHASE_PENDING
      OWNER_CONFLICT
      EXPIRED_OR_REVOKED
      OFFLINE_RETRYABLE
      ERROR_REQUIRES_SUPPORT
```

Không kết thúc tại trạng thái “Restore request sent = success”. Nút Restore có thể trả **“Đã tìm thấy giao dịch nhưng cần xác minh thêm”**. Sau khi backend trả quyền hợp lệ, UI mới hiện Premium/giá trị đã khôi phục.

### 15.3. Ngôn ngữ UX minh bạch

| Dữ kiện | Thông điệp nên dùng | Không nên dùng |
|---|---|---|
| User vừa chạm Buy | “Đang mở cửa hàng để thanh toán” | “Đã thanh toán” |
| Store transaction PENDING | “Đang chờ xác nhận thanh toán” | “Tài khoản Premium đã kích hoạt” |
| Store purchased, backend chưa verify | “Đang xác minh giao dịch” | “Mua hàng thất bại” |
| Backend verified + owner linked | “Premium đã kích hoạt đến …” theo entitlement | “Premium vĩnh viễn” cho thuê bao |
| Có entitlement trước đó | “Quyền sử dụng đã được khôi phục” | “Bạn vừa bị tính phí lần nữa” |
| Restore không tìm thấy store transaction | “Chưa tìm thấy giao dịch phù hợp; kiểm tra tài khoản cửa hàng hoặc liên hệ hỗ trợ” | “Bạn chưa từng trả tiền” |
| Linked owner conflict | “Giao dịch đang gắn với một tài khoản ứng dụng khác” | Tiết lộ email/tên account A |
| Refund/revoke verified | “Quyền sử dụng đã thay đổi theo trạng thái giao dịch” | Xóa hết local data không thông báo |
| Verification service unavailable | “Chưa thể xác minh; thử lại sau” | “Store đã từ chối thanh toán” khi không có chứng cứ |

### 15.4. Khả năng truy cập và vòng đời UI

Một purchase flow có thể mở native purchase sheet, chuyển app ra ngoài rồi trở lại. UI phải:

- Không giữ purchase state **chỉ trong Activity/SwiftUI View** có thể bị destroy.
- Hiển thị progress theo state repository khi view được tạo lại.
- Có label cho TalkBack/VoiceOver, không dùng chỉ màu xanh/đỏ.
- Không bật hai purchase sheets do double tap hoặc việc app bị recreate.
- Cho người dùng xem **quản lý gói** qua đường store hợp lệ, không biến Restore thành hành động mua lại.
- Không giữ spinner vô hạn sau cancel/pending; có thông báo kết quả phù hợp.
- Khi user logout giữa verification, không dùng kết quả A để bật Premium cho B.

### 15.5. Không yêu cầu user trả tiền lần hai để chữa lỗi sync

Người dùng báo đã trả phí nhưng app chưa hiện Premium là một tình huống hỗ trợ khách hàng. Luồng xử lý:

1. Hỏi người dùng đăng nhập đúng app account và store account theo hướng dẫn không thu thập mật khẩu.
2. Thực hiện Restore/reconciliation.
3. Xem entitlement hiện hành và lịch sử verification đã giảm nhạy cảm.
4. Nếu store state hợp lệ mà owner conflict, dùng support transfer/merge policy có xác minh.
5. Không đề nghị người dùng “mua lại để khắc phục” khi chưa loại trừ receipt đã trả phí và trạng thái pending.

## 16. Bảo mật của một hệ thống phục hồi giao dịch

### 16.1. Threat model

| Rủi ro | Tình huống | Biện pháp |
|---|---|---|
| Client giả success | Hook Billing callback hoặc sửa preferences | Backend verify store, client chỉ gửi evidence |
| Replay purchase token/JWS | Gửi cùng chứng cứ nhiều lần | Unique transaction/effect ledger |
| Cross-account rebind | A đã mua, B dùng token để xin quyền | Owner binding, auth, support workflow |
| Cross-app token reuse | Token/bằng chứng thuộc package khác | Verify bundle/package/product/environment |
| Sandbox → Production | Gửi sandbox evidence vào production grants | Environment isolation, signed validation |
| Store webhook giả | Attacker POST giả refund/renew | Verify JWS/source/pubsub auth + query current state |
| Out-of-order server notification | Expired cũ đến sau renewal mới | Store current status, period/version reducer |
| Client clock rollback | Kéo dài offline Premium lease | Trusted server time/policy, bounded offline use |
| Leaked purchase token | Log/error/analytics lưu raw token | Encryption, redaction, retention |
| Duplicated credit grant | Webhook và callback đồng thời | DB unique fulfillment effect, transaction |
| Broken auth after logout | Response A được ghi cho B | Session-generation fencing |
| Refund not applied | App không mở lâu | Backend store notification + periodic reconciliation |

### 16.2. Chứng cứ signed phải được verify, không chỉ giải mã

Apple JWS có chữ ký; backend phải verify trust chain/expected app/env/product/transaction. Google Play purchase token phải được kiểm tra qua Google API hoặc cơ chế server-side chính thức tương ứng; chuỗi token xuất hiện trong request **không tự là bằng chứng thanh toán**. API response JSON do client tự tạo, local Boolean, app signature check hoặc screenshot receipt đều không đủ để grant server entitlement.

### 16.3. Giữ bí mật của backend

- **Không** nhúng Google Play service-account keys hoặc Apple App Store Server API private keys vào APK/IPA.
- Không gửi raw purchase token/JWS trong URL query hoặc client logs.
- Bảo vệ credentials qua secret manager/rotation và phân quyền backend tối thiểu.
- Ẩn account IDs/transaction references trong crash reports, analytics, email hỗ trợ không được xác thực.
- Kiểm dữ liệu của webhook và rate limit; không nhận các lệnh “grant Premium” không có verification.
- Lưu hash/opaque reference trong observability thay vì token thật; nếu cần raw token để query store, mã hóa và hạn chế truy cập.

### 16.4. Server endpoint cấp quyền không thể là public toggle

```http
POST /v1/me/entitlements/premium_access/activate HTTP/1.1
Authorization: Bearer REDACTED
Content-Type: application/json

{"isPremium":true}
```

**Ví dụ này là phản mẫu, không được triển khai như vậy.** Một endpoint cho client tự “activate” vì gửi true có thể bị gọi trực tiếp. API đúng nhận candidate evidence, thực hiện store verification và owner check; kết quả quyền được tính từ ledger, không từ lựa chọn Boolean của client.

### 16.5. Không để quyền của tài khoản cũ còn trong cache

Khi A logout và B login:

1. UI reset entitlement view về state của B; không dùng singleton `currentPremium=true` cũ.
2. Cache offline entitlement được phân vùng theo account/tenant.
3. Request A đang in flight bị cancel hoặc fence trước DB commit.
4. Store SDK có thể vẫn trả giao dịch của store account A; backend không tự gắn vào B.
5. Khi B có quyền hợp lệ độc lập, nó phải fetch snapshot B.
6. Khi A login lại, dùng quy trình xác minh A, không phụ thuộc token đang còn trong RAM.

Không trả về thông tin cá nhân tài khoản A trong lỗi của B; hệ thống có thể chỉ nói giao dịch đã liên kết với một tài khoản khác.

## 17. Observability: cửa hàng trả thành công không đồng nghĩa entitlement đúng

### 17.1. Cần đo từng điểm trên đường giao dịch

```text
Client:
  purchaseIntentId (opaque)
  productId, store, appVersion, OS
  purchaseSheetOpenedAt (optional)
  storeCallbackAt, storeResultClass
  candidatePersistedAt
  backendSubmitAt, backendResponseAt
  entitlementSnapshotVersion, lastFetchedAt
  restoreActionAt, restoreOutcomeClass

Backend:
  evidenceReceivedAt
  storeVerificationStartedAt/CompletedAt
  storeVerifiedState / errorClass
  ownerBindingResult
  uniqueFulfillmentEffectInserted? true/false
  entitlementProjectionVersion
  finalizationRequestedAt / confirmedAt
  storeServerEventReceivedAt
  lastStoreReconciliationAt
```

**Chỉ log đã giảm nhạy cảm:** store/provider class, opaque local event ID, app build, version, account partition đã được ẩn danh theo policy. Không log raw purchase tokens, signed JWS, Apple ID, email khách hàng hoặc nội dung báo cáo. Một store webhook có thể đến trong khi user đang offline; client không nên báo “mất quyền ngay lúc store event đến” nếu chỉ có client logs thiếu bằng chứng.

### 17.2. Metric và cách diễn giải

| Metric | Định nghĩa | Điều không suy ra |
|---|---|---|
| Purchase sheet conversion | Số verified purchases / số purchase intents đủ điều kiện đo | Mọi purchase đều được fulfill |
| Verify latency | Store verification completed – backend evidence received | Thời gian store sheet |
| Time to entitlement | Entitlement ledger commit – store PURCHASED event nếu timestamp đáng tin | Số giây user đã chờ trên UI |
| Restore success rate | Restore actions dẫn tới entitlement confirmed / tổng actions hợp lệ | Mọi user đều có mua hàng cũ |
| Pending age | Khoảng từ pending evidence tới khi store xác nhận/hủy | Tiền đã bị trừ và quyền đang có |
| Unfinalized purchased count | Số giao dịch cần ack/consume/finish chưa được xác nhận | Số user bị tính phí lần nữa |
| Double-grant incident | Một transaction effect được cấp >1 lần | Số webhook trùng |
| Entitlement mismatch rate | Client/backend/store state có chênh lệch theo phương pháp đo | Store luôn sai |
| Refund/revocation lag | Store effective event tới backend entitlement update | Client đã online, nhận update ngay |
| Verification backlog age p95 | Tuổi purchase candidates chưa verify | User không thể thao tác khác trên app |

Không dùng số callback purchase success làm mẫu số chính xác của doanh thu: giao dịch có thể pending/canceled/renew/refund, và subscription có nhiều kỳ. Báo cáo tài chính cần dữ liệu store/settlement chính thức theo policy, không lấy client analytics làm nguồn tính tiền.

### 17.3. Phân loại lỗi để support

| Error class | Có thể xuất phát từ | Hướng xử lý |
|---|---|---|
| `STORE_UNAVAILABLE` | Billing service/App Store network | Cho thử lại/query khi reconnect |
| `PURCHASE_PENDING` | Store chưa hoàn tất thanh toán | Chờ, không grant |
| `INVALID_EVIDENCE` | Sai token/JWS/signature | Không grant, security diagnostics |
| `STORE_API_TEMPORARY` | Rate limit/5xx/timeouts | Backoff, giữ evidence |
| `PRODUCT_MISMATCH` | Token thuộc product/package khác | Không grant, cấu hình kiểm tra |
| `OWNER_CONFLICT` | Transaction đã linked account khác | Support/recovery policy |
| `ALREADY_FULFILLED` | Duplicate request/event | Trả snapshot hiện có, không cấp lần nữa |
| `FINALIZATION_RETRY` | Ack/consume/finish chưa xong | Retry theo store contract |
| `VERIFIED_EXPIRED` | Hết thời hạn đã verify | Tắt entitlement nếu không có grant khác |
| `VERIFIED_REVOKED` | Refund/revocation hợp lệ | Tính lại entitlement, cập nhật UI |
| `LOCAL_CACHE_STALE` | Client offline/lâu không fetch | Dùng snapshot có giới hạn, refresh khi online |
| `AUTH_REQUIRED` | Token session app hết hạn | Đăng nhập lại, không dùng owner khác |

### 17.4. Hai lần gửi cùng bằng chứng không phải hai lần mua

Client có thể submit K1 lúc 09:02; backend commit grant, response bị mất, client retry lúc 09:03. Backend nhận **hai request**, nhưng ledger ghi **một transaction effect**. Với consumable 10 credits:

\[
\text{Credits từ K1 sau 1, 2, 4 retries}=\boxed{10},
\]

không phải 10, 20, 40 credits. Số request có thể tăng còn số effects **phải idempotent**. Backend nên trả entitlement/balance hiện tại cùng status `ALREADY_FULFILLED` thay vì báo lỗi khiến client gọi lại mãi.

### 17.5. Tính thời gian giữa các máy cần chú ý clock

Client wall-clock có thể sai giờ hoặc timezone; store purchase timestamp, webhook delivery và backend clock không đồng bộ hoàn toàn. Nếu tính độ trễ giữa client và server, ghi offset/nguồn timestamp; thời lượng thực của một coroutine/HTTP call đo bằng **monotonic clock trên cùng máy** khi có thể. Không dùng `Date.now()` sau đổi timezone để suy store đã mua lúc nào.

## 18. Policy thuần cho entitlement, kiểm thử trước khi nối SDK

### 18.1. Quy tắc tối thiểu cho một quyền

Đối với các verified grants đã được backend liên kết chính xác với account, logic đơn giản:

```text
for each grant of entitlement premium_access:
  require storeVerified == true
  require ownerScope == current account
  require revoked == false
  require now >= effectiveFrom
  require expiresAt is null OR now < expiresAt
  optionally include GRACE according to store/product policy
if any eligible grant remains:
  effective access ENABLED
else:
  DISABLED or VERIFYING depending on verification freshness
```

**Không áp một công thức này để thay thế toàn bộ subscription policies của store**; account hold, billing retry/grace, upgrades và family sharing cần mapping cụ thể theo provider. Nhưng unit tests có thể chặn lỗi cơ bản: cấp theo owner sai, cho expired grant và revoke nhầm quyền còn grant khác.

### 18.2. Kotlin: entitlement reducer minh họa

```kotlin
data class VerifiedGrant(
    val accountScope: String,
    val entitlementId: String,
    val verified: Boolean,
    val revoked: Boolean,
    val effectiveFromEpochSec: Long,
    val expiresAtEpochSec: Long? // null for non-expiring
)

fun hasConfirmedAccess(
    currentAccount: String,
    entitlementId: String,
    nowEpochSec: Long,
    grants: List<VerifiedGrant>
): Boolean = grants.any { grant ->
    grant.accountScope == currentAccount &&
        grant.entitlementId == entitlementId &&
        grant.verified &&
        !grant.revoked &&
        nowEpochSec >= grant.effectiveFromEpochSec &&
        (grant.expiresAtEpochSec == null ||
            nowEpochSec < grant.expiresAtEpochSec)
}
```

Lưu ý không truyền `currentAccount` từ một body request không xác thực; backend lấy từ authenticated session. `verified` phải là kết quả server verification, không do caller gửi true. `nowEpochSec` cần nguồn thời gian đáng tin cho quyết định server. Các grants trong cùng snapshot phải được lấy nhất quán từ database.

### 18.3. Unit tests Kotlin

```kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class EntitlementReducerTest {
    private val grant = VerifiedGrant(
        accountScope = "test-A",
        entitlementId = "premium_access",
        verified = true,
        revoked = false,
        effectiveFromEpochSec = 1_000L,
        expiresAtEpochSec = 2_000L
    )

    @Test
    fun paidAccountActiveInsidePeriod() {
        assertTrue(
            hasConfirmedAccess(
                "test-A", "premium_access", 1_500L, listOf(grant)
            )
        )
    }

    @Test
    fun wrongAccountNeverGetsPaidGrant() {
        assertFalse(
            hasConfirmedAccess(
                "test-B", "premium_access", 1_500L, listOf(grant)
            )
        )
    }

    @Test
    fun periodEndIsExclusive() {
        assertFalse(
            hasConfirmedAccess(
                "test-A", "premium_access", 2_000L, listOf(grant)
            )
        )
    }

    @Test
    fun refundedGrantDoesNotEnableAccess() {
        assertFalse(
            hasConfirmedAccess(
                "test-A", "premium_access", 1_500L,
                listOf(grant.copy(revoked = true))
            )
        )
    }

    @Test
    fun anotherValidSourceCanPreserveAccess() {
        val lifetimeGrant = grant.copy(
            expiresAtEpochSec = null,
            revoked = false
        )
        assertTrue(
            hasConfirmedAccess(
                "test-A", "premium_access", 3_000L,
                listOf(grant.copy(revoked = true), lifetimeGrant)
            )
        )
    }
}
```

Những unit tests này **chưa chạy**, không chứng minh BillingClient/StoreKit/APNs/RTDN thực tế. Chúng chỉ kiểm các bất biến trong reducer; product policy thực tế có thể có hơn một entitlement type, grace/hold và refund effective dates.

### 18.4. Swift: policy tương đương để hiển thị cache entitlement

```swift
import Foundation

struct ConfirmedGrant {
    let accountScope: String
    let entitlementId: String
    let verified: Bool
    let revoked: Bool
    let validFrom: Date
    let validUntil: Date?
}

func hasConfirmedAccess(
    accountScope: String,
    entitlementId: String,
    at now: Date,
    grants: [ConfirmedGrant]
) -> Bool {
    grants.contains { grant in
        grant.accountScope == accountScope &&
        grant.entitlementId == entitlementId &&
        grant.verified &&
        !grant.revoked &&
        now >= grant.validFrom &&
        (grant.validUntil == nil || now < grant.validUntil!)
    }
}
```

Code sử dụng `grant.validUntil!` phía sau điều kiện `nil` short-circuit; bản thật nên dùng optional binding để dễ review hơn và bổ sung actor/repository consistency. Không dùng local Swift function này làm điểm tin cậy cuối cho backend APIs: backend vẫn kiểm server-side authorization. Lúc offline, chỉ chạy reducer với snapshot **đã verify và còn trong offline lease policy**.

```swift
import XCTest

final class ConfirmedGrantPolicyTests: XCTestCase {
    func testWrongOwnerCannotUsePremium() {
        let grant = ConfirmedGrant(
            accountScope: "test-A",
            entitlementId: "premium_access",
            verified: true,
            revoked: false,
            validFrom: Date(timeIntervalSince1970: 1_000),
            validUntil: Date(timeIntervalSince1970: 2_000)
        )
        let enabled = hasConfirmedAccess(
            accountScope: "test-B",
            entitlementId: "premium_access",
            at: Date(timeIntervalSince1970: 1_500),
            grants: [grant]
        )
        XCTAssertFalse(enabled)
    }
}
```

### 18.5. Ledger uniqueness test không đủ nếu chỉ chạy sequential

Hai request verify đến đồng thời có thể cùng thấy “chưa có grant”, rồi cả hai insert. Test cần **transactional unique index/locking hoặc atomic upsert**, không chỉ unit fake map. Mô hình test:

```text
parallel 20 requests with same verified store K1
 -> verify result cached/rate-limited
 -> DB unique(store, transactionKey, effectKey) holds
 -> ledger effects for K1 == 1
 -> balance increment == 10 credits
 -> all callers obtain same current entitlement/balance
```

Đây là *invariant* cần kiểm bằng integration test với database thực, không phải benchmark hiệu năng. Nếu cùng lúc server nhận refund K1, reducer phải tính hiệu lực theo verified store event/period, không cho 20 request “grant” ghi đè refund mới hơn.

## 19. Chiến lược kiểm thử mua hàng khi nhiều hệ thống cùng tham gia

### 19.1. Bốn tầng test khác nhau

| Tầng | Ví dụ | Có thể chứng minh | Không chứng minh |
|---|---|---|---|
| **Unit** | Reducer, owner binding, expiry, UI state machine | Pure policy và dữ liệu giả đúng | Store thực đã charge hay refund |
| **Integration** | Fake Play/App Store verification, test DB, webhook replay, concurrency | Idempotency/transaction/restore API logic | Purchase sheet production/sandbox behavior |
| **Store sandbox + device** | Play test purchase/license testers; StoreKit Testing/Xcode sandbox/TestFlight theo setup | Purchase flow, pending/renew/refund thử, SDK callbacks | Production mọi user đều có cùng latency/trạng thái |
| **Controlled production observation** | Telemetry/monitoring hợp lệ với privacy | Phân phối lỗi, backlog, rate và regressions | Guarantee mọi giao dịch sau này không lỗi |

Test sandbox có thể có **thời gian subscription renewal/expiry được tăng tốc** hoặc khác môi trường thật; đừng lấy thời gian sandbox làm thời hạn thương mại production. API kiểm purchase/RTDN/ASSN cũng cần cấu hình sandbox/prod đúng và không dùng receipt giả thay test store evidence.

### 19.2. Test các điểm chết riêng lẻ

Một giao dịch vừa hoàn tất có thể chết ở:

1. Native purchase sheet chưa trả callback.
2. Listener nhận PURCHASED nhưng chưa persist token/JWS.
3. Persist evidence xong, chưa gửi backend.
4. Backend verify thành công nhưng transaction ledger chưa commit.
5. Ledger commit xong nhưng HTTP response mất.
6. App nhận backend confirmed nhưng chưa ack/consume/finish.
7. Store finalization thành công nhưng app không nhận result.
8. User mở lại app, store/query trả transaction và backend đã có grant.
9. Store refund sau khi client đã cache Premium.

Mỗi điểm cần chứng minh **không double grant**, **không bỏ paid purchase**, **không grant pending/unverified** và **không rò A→B**. Không đủ nếu chỉ có một test “nhấn Buy rồi màn hình chuyển Premium”.

### 19.3. Test owner-switch trên hai lớp

**Lớp client:** A logout lúc verify đang bay, B login, response A tới sau. UI B không được show Premium A; DB cache phải partition theo owner và kiểm session generation trước commit.

**Lớp backend:** B gửi cùng purchaseToken/JWS vốn đã linked A, backend không cấp thêm dù evidence valid. Việc backend trả một lỗi “đã linked account khác” phải giảm thông tin nhạy cảm và có support flow hợp lệ.

### 19.4. Định nghĩa PASS/FAIL/BLOCKED/N/A

- **PASS:** test đã thực thi trên đúng tầng, expected đúng, có log/DB/store evidence giảm nhạy cảm.
- **FAIL:** một invariant/contract bị vi phạm, ví dụ pending được grant, double credit hoặc RENEWED cũ ghi đè refund mới.
- **BLOCKED:** chưa có thiết bị, tài khoản sandbox, quyền API, webhook fixture hoặc môi trường để thử.
- **N/A:** tính năng không hỗ trợ loại sản phẩm/OS đó theo phạm vi đã xác định; ghi lý do.

**Không** biến test chỉ chạy fake BillingClient/StoreKit response thành PASS cho purchase sandbox thực. Đồng thời, “không có Store Server Notification trong một phút” không đủ để kết luận Apple/Google bug nếu hệ thống không hứa thời gian này.

### 19.5. Thiết bị và cấu hình test

| Mã môi trường | Mục đích | Cần ghi |
|---|---|---|
| `PUR-LAB-A1` | Android thiết bị thật với Play test purchase | Android API/target, Billing version, app package, test account |
| `PUR-LAB-A2` | Android sau kill/reinstall/account switch | Install state, login owner, Play account, mạng |
| `PUR-LAB-I1` | iPhone thật với StoreKit Sandbox/TestFlight phù hợp | iOS/Xcode/StoreKit version, product, sandbox account |
| `PUR-LAB-I2` | iOS StoreKit Testing trong Xcode | Test StoreKit configuration và giới hạn so sandbox |
| `PUR-LAB-S1` | Backend test DB + fake Google/Apple verification | Schema version, unique keys, concurrent callers |
| `PUR-LAB-S2` | Store notifications/RTDN pipeline test | Webhook signatures/source, dedupe, retry, queue |
| `PUR-LAB-O1` | Offline/reconnect/clock-change device run | Timestamps, network, actual entitlement snapshot |

Store sandbox và production có product configuration/phạm vi/chứng chỉ khác nhau. Không gửi test purchase token vào production backend rồi cấp entitlement production nếu policy không cho. Cần tránh dùng tài khoản cá nhân không được phép hoặc tạo charge thật để “test nhanh” mà không có quy trình kiểm soát.

## 20. Ma trận kiểm thử: Android Billing, Google Play và khôi phục

Danh sách ***TRX-01..TRX-96*** là **test plan**, không phải test đã thực thi. Mỗi row chỉ là expected/invariant cần xác minh; kết quả thật được ghi PASS/FAIL/BLOCKED/N/A với evidence thích hợp.

### 20.1. Android purchase flow và pending

| Mã | Tình huống / thao tác | Kết quả mong đợi | Tầng |
|---|---|---|---|
| **TRX-01** | Query `ProductDetails` cho `premium_monthly` | Sản phẩm/offer hợp lệ theo store, không hardcode giá tiền trong UI | Android SDK |
| **TRX-02** | User bấm Buy hai lần gần nhau | Không launch hai billing flows chồng nhau | UI |
| **TRX-03** | User hủy purchase sheet | Không grant; UI về trạng thái phù hợp | Android Billing |
| **TRX-04** | BillingClient chưa connected | Retry/connect an toàn; không báo “đã trả tiền” | Android lifecycle |
| **TRX-05** | PurchasesUpdatedListener nhận PURCHASED | Ghi candidate và gửi verify, không grant trực tiếp | Client domain |
| **TRX-06** | Listener nhận PENDING | Không grant/ack/consume; UI chờ | Payment state |
| **TRX-07** | Pending sau đó chuyển PURCHASED khi app đóng | Resume/query hoặc backend RTDN đưa giao dịch tới verification | Recovery |
| **TRX-08** | App bị kill trước purchase callback | Query purchases sau restart không bỏ transaction | Process death |
| **TRX-09** | App bị kill sau callback trước backend POST | Purchase evidence tìm lại/được persist | Crash window |
| **TRX-10** | Query `INAPP` và `SUBS` | Mọi loại đã bán được xử lý theo contract riêng | Restore |
| **TRX-11** | Query không trả consumable đã consume | Backend ledger vẫn bảo toàn credits | Consumable |
| **TRX-12** | Token đến hai lần qua callback và query | Ledger chỉ grant một lần | Idempotency |
| **TRX-13** | Token thuộc package/product khác | Backend reject không grant | Verification |
| **TRX-14** | Backend verify unavailable | UI VERIFYING/RETRY; không yêu cầu mua lại ngay | Network |
| **TRX-15** | PURCHASED verified non-consumable chưa ack | Finalize theo contract, theo dõi deadline | Acknowledge |
| **TRX-16** | PURCHASED pending chưa hoàn tất, app cố ack | Bị ngăn theo state machine | Safety |

### 20.2. Consume, Google API và RTDN

| Mã | Tình huống / thao tác | Kết quả mong đợi | Tầng |
|---|---|---|---|
| **TRX-17** | `export_credits_10` vừa verified | Grant 10 credits đúng một effect, sau đó consume phù hợp | Fulfillment |
| **TRX-18** | `consumeAsync` timeout sau ledger commit | Không cộng thêm credits khi retry | Idempotency |
| **TRX-19** | Consume thành công, user cài lại app | Balance khôi phục từ backend, không từ active purchases | Restore |
| **TRX-20** | Subscription gửi qua API nhưng token chưa PURCHASED | Không grant; chờ Play xác nhận | Server verify |
| **TRX-21** | Google Play Developer API báo active purchase đúng app | Store evidence/owner/period được verify | Server |
| **TRX-22** | API trả 429/5xx/timeout | Backoff, giữ candidate, không grant bừa | Resilience |
| **TRX-23** | RTDN đến trước client submit | Backend verify và có thể grant đúng owner theo linkage policy | RTDN |
| **TRX-24** | Client submit đến trước RTDN | Cùng reducer; RTDN không grant trùng | Concurrency |
| **TRX-25** | RTDN trùng cùng event | Dedupe, verify có kiểm soát, không nhân đôi effect | Webhook |
| **TRX-26** | RTDN không đến do outage | Active subscriptions được đối soát qua cơ chế khác | Recovery |
| **TRX-27** | RTDN báo renewal nhưng API mới thấy kỳ khác | Lấy current authoritative state, không tin delivery order | Ordering |
| **TRX-28** | Google Play báo refund/revoke | Entitlement điều chỉnh theo verified evidence và các grants khác | Refund |
| **TRX-29** | Upgrade/downgrade làm token/lineage đổi | Mapping policy theo subscription chain, không mất owner | Subscription |
| **TRX-30** | User tắt auto-renew nhưng kỳ hiện tại chưa hết | Không revoke sớm chỉ vì auto-renew off | Subscription |
| **TRX-31** | Grace/account hold theo cấu hình store | Quyền theo store/product policy, không Boolean cố định | Subscription |
| **TRX-32** | BillingClient đã close rồi app resume | Kết nối/lifecycle đúng, không leak Activity | Lifecycle |

### 20.3. iOS StoreKit 2: purchase, restore và finish

| Mã | Tình huống / thao tác | Kết quả mong đợi | Tầng |
|---|---|---|---|
| **TRX-33** | StoreKit products query trả product hợp lệ | UI dùng localized store metadata/offer đúng | StoreKit |
| **TRX-34** | `Product.purchase()` trả userCancelled | Không grant, không báo lỗi server thanh toán | StoreKit UX |
| **TRX-35** | Purchase result là pending (ví dụ approval cần đợi) | UI WAITING, không grant/finish bừa | StoreKit |
| **TRX-36** | Purchase success nhưng VerificationResult unverified | Không grant; ghi lỗi giảm nhạy cảm | Signature |
| **TRX-37** | Verified transaction có JWS hợp lệ | Gửi backend để verify app/owner/product; chưa tự bật server Premium | Backend flow |
| **TRX-38** | Backend timeout sau verified transaction | Durable retry/journal, UI VERIFYING | Offline |
| **TRX-39** | App crash sau purchase trước backend POST | Query StoreKit khi launch, không mất giao dịch | Crash |
| **TRX-40** | StoreKit Transaction.updates phát giao dịch mới | Listener xử lý độc lập purchase screen | StoreKit updates |
| **TRX-41** | Listener lặp lại một transaction | Backend effect idempotent, coordinator không cấp trùng | Idempotency |
| **TRX-42** | currentEntitlements trả non-consumable verified | Restore candidate đúng, backend owner check | Entitlement |
| **TRX-43** | currentEntitlements không có consumable đã finish | Credits vẫn từ backend ledger | Consumable |
| **TRX-44** | User nhấn Restore / AppStore.sync() | Đồng bộ store khi user action, backend verify và trả entitlement | Restore |
| **TRX-45** | User chưa có eligible purchase, bấm Restore | Trả “không tìm thấy”, không fake success | Restore UX |
| **TRX-46** | AppStore.sync() lỗi/cần đăng nhập | UI giải thích, không tạo purchase mới | StoreKit auth |
| **TRX-47** | Store transaction đã fulfill, chưa finish | Coordinator finish theo StoreKit contract, retry khi cần | Finalization |
| **TRX-48** | Transaction finish call result bị gián đoạn | App có path tìm lại/không double fulfill | Crash |

### 20.4. iOS App Store Server API/Notifications V2

| Mã | Tình huống / thao tác | Kết quả mong đợi | Tầng |
|---|---|---|---|
| **TRX-49** | Backend nhận signed notification V2 | Verify JWS/trust chain/topic/env/bundle đúng | Security |
| **TRX-50** | POST giả `REFUND` không có chữ ký | Reject, entitlement giữ theo store evidence | Security |
| **TRX-51** | Notification UUID trùng từ retry | Dedupe, không grant/refund hai lần | Webhook |
| **TRX-52** | Renewal notification đến trước client opens | Backend cập nhật period entitlement sau store verification | Server |
| **TRX-53** | Older EXPIRED notification đến sau new renewal | Không hạ ACTIVE dựa delivery order | Ordering |
| **TRX-54** | App Store API báo refund/revocation | Projection đổi theo policy, không xóa dữ liệu người dùng mù quáng | Revocation |
| **TRX-55** | Server notification bị drop | API/history/reconciliation phát hiện trạng thái mới | Recovery |
| **TRX-56** | Original transaction ID có nhiều renewals | Nhận diện lineage, không coi mỗi renewal là một lifetime product mới | Subscription |
| **TRX-57** | Subscription upgrade/downgrade trong group | Chỉ tính quyền hiện hành có hiệu lực theo store/policy | Entitlement |
| **TRX-58** | Family sharing/ownership khác theo product | Không tự gắn vào account B khi không có authorization policy | Owner |
| **TRX-59** | Sandbox transaction tới production endpoint | Environment isolation, không cấp production grant bừa | Environment |
| **TRX-60** | API verify tạm unavailable | Giữ retryable state, không mặc định refund | Resilience |
| **TRX-61** | App Store refund effective date sớm hơn expiry cũ | Entitlement cập nhật revocation/effective period đúng | Time semantics |
| **TRX-62** | Subscription renewal already verified, notification trùng | No duplicate period/credit extension | Idempotency |
| **TRX-63** | Current entitlement ở client khác backend snapshot | App request reconciliation, log discrepancy giảm nhạy cảm | Drift |
| **TRX-64** | User đăng nhập thiết bị iOS mới với backend entitlement | UI khôi phục quyền từ backend và/hoặc StoreKit query đúng scope | Cross-device |

### 20.5. Backend ledger, race và owner

| Mã | Tình huống / thao tác | Kết quả mong đợi | Tầng |
|---|---|---|---|
| **TRX-65** | Same token được submit 20 request đồng thời | DB unique/effect key; một fulfillment | DB concurrency |
| **TRX-66** | Backend verify nhưng crash trước ledger commit | Retry evidence an toàn, không mất quyền | Crash |
| **TRX-67** | Backend commit grant nhưng response client mất | Client fetch snapshot, không grant thêm | Retry |
| **TRX-68** | Same K1 gửi từ RTDN và client song song | Single reducer, no double-grant | Concurrency |
| **TRX-69** | Same verified K1 ban đầu linked A, B restore | OWNER_CONFLICT, không grant cho B | Authorization |
| **TRX-70** | B yêu cầu transfer quyền A bằng app body | Không tự transfer thiếu workflow bảo vệ | Security |
| **TRX-71** | Product ID đúng nhưng package/bundle khác | Reject transaction | Store verification |
| **TRX-72** | Evidence chính xác nhưng account auth hết hạn | Không dùng token B hoặc gán owner từ body | Auth |
| **TRX-73** | Ledger có subscription expired và non-consumable valid | Premium vẫn enabled từ grant non-consumable | Multi-source |
| **TRX-74** | One grant refunded, grant thứ hai còn hợp lệ | Projection tính lại, không revoke tất cả | Reducer |
| **TRX-75** | Credits purchase K1 10 lượt, webhook lặp 4 lần | Balance +10, không +40 | Consumable |
| **TRX-76** | Consumable đã consume rồi reinstall | Backend balance restore, store query không tự cộng lại | Persistence |
| **TRX-77** | Backend finalization enqueue thành công nhưng chưa thực thi | State FINALIZE_PENDING, không ghi FINALIZED giả | Workflow |
| **TRX-78** | Store finalization lỗi tạm | Retry có giới hạn theo contract, không double fulfill | Finalization |
| **TRX-79** | Refund và verification grant cạnh tranh | Version/period reducer không grant lại bị revoke | Race |
| **TRX-80** | Client submit giả `isPremium=true` | Endpoint không cho toggle entitlement trái store proof | API security |

### 20.6. Offline, giao diện, recovery và phát hành

| Mã | Tình huống / thao tác | Kết quả mong đợi | Tầng |
|---|---|---|---|
| **TRX-81** | App offline sau khi backend đã grant Premium | Snapshot được dùng chỉ trong offline lease đã định nghĩa | Offline |
| **TRX-82** | Offline lease vượt maxAge/expiry | App hạn chế quyền đúng policy, không gia hạn bằng clock sai | Offline security |
| **TRX-83** | Store refund khi app offline | Server state cập nhật; app reconcile khi online | Cross-system |
| **TRX-84** | User đổi giờ máy lùi 30 ngày | Không kéo entitlement vô hạn bằng wall-clock giả | Clock |
| **TRX-85** | Account A logout, B login trong khi purchase POST của A đang bay | Response A không cập nhật cache/quyền B | Session fencing |
| **TRX-86** | B trên cùng thiết bị với store account có purchase A | Restore flow xử lý owner conflict, không rò email A | Cross-account |
| **TRX-87** | Người dùng cài app lên máy mới và login đúng A | Server entitlement trả đúng snapshot, không bắt mua lại | Restore |
| **TRX-88** | Restore tìm thấy purchased nhưng backend không reachable | UI VERIFYING/RETRY, không báo mua mới thất bại | UX |
| **TRX-89** | User đã trả tiền, app không được quyền Premium vì lỗi local | Có self-recovery, support path, không yêu cầu mua lại mù | Recovery |
| **TRX-90** | User bấm Restore nhưng store không có purchases trong query scope | Không suy backend mọi quyền bằng false; fetch account snapshot | UX |
| **TRX-91** | Premium expired, người dùng còn local notes | Không xóa dữ liệu cá nhân; áp feature gating đúng | Data retention |
| **TRX-92** | TalkBack/VoiceOver và font lớn trên purchase/restore state | Status, nút, lỗi quyền đều truy cập được | Accessibility |
| **TRX-93** | Logs/analytics có raw purchase token hoặc JWS | Security test phát hiện/redact, retention phù hợp | Privacy |
| **TRX-94** | Fake store unit tests PASS nhưng chưa có sandbox thiết bị | Device test BLOCKED, không tự claim verified production | Evidence |
| **TRX-95** | Nâng Billing/StoreKit SDK hoặc target OS | Regression purchase, restore, tokens, finalization, notifications | Release |
| **TRX-96** | User A trả tiền, app bị kill, backend verified, mở lại 09:08 | Entitlement restored theo snapshot, không double charge/grant | End-to-end |

### 20.7. Mức ưu tiên chạy test

Nhóm kiểm thử an toàn tối thiểu trước release cần có:

- **Giao dịch và pending:** `TRX-01..16`, `TRX-33..48`.
- **Finalization và store notifications:** `TRX-17..32`, `TRX-49..64`.
- **Backend ledger/owner:** `TRX-65..80`; đây là nhóm có thể gây mất tiền/đơn vị tín dụng hay rò quyền.
- **Offline/restore/UX/release:** `TRX-81..96`.

Độ bao phủ cần được phân theo **loại sản phẩm thật sự bán**; nếu không bán consumables, các ca tiêu hao có thể đánh `N/A` kèm lý do, chứ không vì không chạy mà coi PASS. Nếu không có quyền App Store Server API hoặc Play test account, đánh `BLOCKED` và nêu môi trường thiếu.

### 20.8. Biên bản mẫu cho Android store purchase

```text
Case: TRX-08 / TRX-96
Run ID: purchase-lab-A-001
Android device / API / OEM / app build: [actual]
Play Billing Library version: [actual]
Store test account / product / offer: [sanitized]
App account: test-A
Purchase evidence identifier: [hashed reference, not raw token]

Store purchase state at crash: [PURCHASED/PENDING/UNKNOWN]
Process death method and time: [actual]
App reopened at: [actual]
QueryPurchases result: [sanitized]
Backend store verify result: [sanitized status]
Ledger unique effect count: [actual]
Finalization status: [actual]
Entitlement snapshot version/state: [actual]
UI after restore: [actual]

Expected:
  no double fulfillment, no false premium on pending;
  paid transaction recoverable after kill;
  owner binding correct; finalization pursued.
Result: PASS / FAIL / BLOCKED / N/A
Evidence: [store sandbox receipt class, backend DB,
           screenshots, sanitized logs]
```

### 20.9. Biên bản mẫu cho iOS StoreKit restore

```text
Case: TRX-44
Run ID: purchase-lab-I-001
iPhone model / iOS / StoreKit SDK / build: [actual]
StoreKit testing environment: [Xcode/Sandbox/TestFlight]
Store account scope: [non-sensitive, not Apple ID]
App account: test-A
User tapped Restore?: YES / NO
AppStore.sync() returned: [success/error]
Verified transaction records found: [count]
JWS verification on backend: [status, transaction ref hashed]
Owner binding check: [status]
Entitlement snapshot returned: [status/version]
Transaction finish state: [if relevant]

Expected:
  Restore is not a new purchase;
  only signed/verified and owner-authorized grants;
  consumables restored from backend ledger.
Result: PASS / FAIL / BLOCKED / N/A
Evidence: [sanitized StoreKit logs, server verification,
           current entitlement response, UI]
```

### 20.10. Biên bản race/concurrency của backend

```text
Case: TRX-65
Run ID: ledger-concurrency-001
Store: GOOGLE_PLAY / APP_STORE
Transaction key: hashed K1
Product: export_credits_10
Initial credit balance: 0
Parallel authenticated verification calls: 20
Provider verified response: purchased/valid
Unique fulfillment effects recorded: [actual]
Final credit balance: [actual]
Owner binding: test-A only

Expected:
  effects == 1
  final balance == 10
  all callers converge to same verified result
Result: PASS / FAIL / BLOCKED / N/A
Evidence: [DB query with unique key, test runner logs]
```

**Không đưa raw tokens/JWS vào bug tickets**. Với dữ liệu sandbox, vẫn dùng mã định danh giả hoặc hash nếu có thể; nếu cần debug evidence thật phải dùng kênh nội bộ đã bảo vệ, retention và quyền truy cập thích hợp.

## 21. Bài thực hành: ứng dụng bị đóng sau thanh toán và cần khôi phục quyền

### 21.1. Đề bài chung

Ứng dụng **Nhật ký hiện trường** có gói `premium_monthly`, sản phẩm không tiêu hao `offline_export_unlock` và gói tiêu hao `export_credits_10`. Người dùng `test-A` thực hiện mua sản phẩm qua store hợp lệ; backend có purchase ledger/entitlement và API xác minh. Hãy thiết kế một quy trình có thể:

- Khôi phục giao dịch đã thanh toán nhưng ứng dụng không kịp nhận/lưu callback.
- Không bật Premium khi giao dịch đang PENDING.
- Chặn cấp quyền của A cho B.
- Đối soát renewal/refund/revoke khi app offline.
- Giữ credits đúng **một lần** dù client/RTDN/Apple notifications gửi lại.
- Có nút **Khôi phục mua hàng** hợp lệ mà **không kích hoạt một purchase mới**.

Những tình huống phía dưới là **các nhánh độc lập**. Mã `TX-091` chỉ là ID nghiệp vụ do bài tập đặt; nó **không** đại diện chính xác token Google Play hoặc signed Apple transaction.

### 21.2. Nhánh A — Store đã thanh toán, app chết trước khi báo backend

**Đầu vào giả định**:

| Mốc | Thời điểm | Tình huống |
|---|---|---|
| `T0` | 09:00:00 | A bấm mua Premium |
| `T1` | 09:01:00 | Store xác nhận giao dịch đủ điều kiện, có bằng chứng hợp lệ |
| `T2` | 09:01:30 | App bị OS kill trước khi gửi evidence backend |
| `T3` | 09:04:00 | Backend nhận store notification giả định |
| `T4` | 09:04:30 | Backend xác minh store và commit entitlement cho A |
| `T5` | 09:08:00 | A mở lại app, đăng nhập đúng tài khoản |

Để backend có thể grant đúng A ở T4 dù client chưa submit token, **giả định trước T0** backend đã có **purchase intent/ownership correlation an toàn** để liên kết transaction từ store notification với A; nếu không thể chứng minh owner, backend phải để giao dịch ở trạng thái **VERIFIED_UNCLAIMED/HOLD** rồi chờ app gửi evidence/correlation và người dùng xác minh. RTDN/Apple notification **không tự cung cấp thông tin đủ để gắn một transaction bất kỳ vào tài khoản app mới**.

**Nhiệm vụ:** thiết kế app startup/recovery sao cho A thấy Premium sau T5 mà không bị tính phí lại hoặc gửi một lệnh mua mới. Nếu backend chưa xử lý event ở T4, app vẫn phải query store/signed transactions rồi gửi backend verify. Kiểm tra finalization: nếu store chưa ack/finish sau grant, coordinator phải tiếp tục theo contract.

### 21.3. Tự đối chiếu nhánh A

Ở 09:01:30, app process bị kill không thay đổi việc store đã ghi transaction. Ở 09:04:30, nếu backend có đủ ownership proof, verify store và ledger commit:

```text
Store transaction: PURCHASED / verified
Backend ledger: TX-091 → owner test-A, product premium_monthly
Entitlement: premium_access ACTIVE according to valid period
Finalization: DONE or RETRY_PENDING depending on actual store result
Client local cache: may still be unknown until user opens
```

Khi A mở app T5, client:

1. Kiểm auth/session của A.
2. Fetch server entitlement projection hiện hành.
3. Query StoreKit/Play nếu cần tìm transaction/finalize hoặc backend đang có chênh lệch.
4. Chỉ hiển thị Premium khi đã có quyền hợp lệ theo policy.
5. Không tạo purchase mới, không grant lần hai, không dùng local Boolean cũ.

**Phép tính minh họa:**

\[
T_4-T_1 = 09{:}04{:}30-09{:}01{:}00
=\boxed{3\ \text{phút}\ 30\ \text{giây}}.
\]

\[
T_5-T_1 = 09{:}08{:}00-09{:}01{:}00
=\boxed{7\ \text{phút}}.
\]

\[
T_5-T_4=09{:}08{:}00-09{:}04{:}30
=\boxed{3\ \text{phút}\ 30\ \text{giây}}.
\]

Các khoảng này **không phải SLA** cho Google Play/Apple/OS. Nếu backend chưa từng nhận notification, không được giả lập T3/T4 cho nhánh đó; app sẽ dùng đường client query rồi submit evidence khi T5.

### 21.4. Nhánh B — Thanh toán PENDING

Một **lượt độc lập** có thời điểm:

```text
09:00   User starts purchase
09:01   Store returns PENDING
09:08   User reopens app, purchase still PENDING
09:15   Store confirms PURCHASED, if payment eventually completes
09:15+  Backend verify and grant, then finalize as appropriate
```

Ở 09:08, UI đúng là **“Đang chờ cửa hàng xác nhận”**; chưa có Premium. Nếu 09:15 store đổi PURCHASED, backend verify account/product trước grant. Nếu pending bị hủy, **không grant**. **Không dùng việc user đã bấm Pay lúc 09:00 để bắt đầu kỳ Premium** khi store chưa xác nhận purchase.

### 21.5. Nhánh C — Backend đã grant nhưng client không nhận response

```text
09:01   Store PURCHASED
09:02   Client POST K1 evidence
09:02   Backend verifies and commits grant for A
09:02   HTTP response is dropped
09:03   Client retries same evidence K1
09:03   Backend sees K1 ALREADY_FULFILLED
09:03   Backend returns current entitlement snapshot
```

**Expected:** một ledger grant cho K1, không hai; finalization được theo dõi đến khi store xác nhận. Nếu client là iOS, `Transaction.finish()` được xử lý sau fulfillment/điều kiện bền vững tương ứng; nếu Android, acknowledge/consume theo product kind.

### 21.6. Nhánh D — Consumable và duplicate receipts

Một giao dịch **khác** thuộc `export_credits_10`, backend ledger initial balance = 3 lượt. Cùng store transaction `K2` được gửi 4 lần bởi client retry/webhook:

\[
\text{Final credits} = 3 + 10 = \boxed{13},
\]

**không** phải \(3+4\times10=43\). Nếu user đã dùng 2 credits sau khi grant, balance là 11; reinstall phải đọc backend balance 11, không cộng lại 10 từ một receipt cũ.

### 21.7. Nhánh E — Subscription renewal, cancel và refund

Ba tình huống **độc lập**:

1. User tắt auto-renew giữa kỳ đã trả: quyền có thể còn tới expiry đã verify; không revoke ngay vì UI Cancel clicked.
2. Store gia hạn kỳ mới trong lúc app offline: backend nhận notification hoặc scheduled reconciliation và cập nhật expiry; khi app mở, fetch projection mới.
3. Store hoàn tiền/thu hồi kỳ đang hoạt động: backend verify current store state rồi revoke/giảm quyền theo policy; **không** giữ local Premium vô hạn, không xóa ghi chú cá nhân.

**Tuyệt đối không** giả cả ba cùng xảy ra trên một chuỗi nếu chưa định nghĩa thứ tự và effective dates. Nếu renewal notification và refund notification đến sai thứ tự, reducer cần xét store status/current period chứ không áp theo arrival order.

### 21.8. Nhánh F — Store transaction A được B nhìn thấy

Sau khi A mua, A logout, B login trên cùng thiết bị và nhấn Restore. SDK store có thể vẫn trả các giao dịch của **store account hiện tại**. Backend đã linked K1 với A:

```text
App session: test-B
Evidence K1: store verifies PURCHASED
Ledger owner K1: test-A
Decision: OWNER_CONFLICT / SUPPORT_REVIEW
No new premium grant for B
No disclosure of test-A contact information
```

Nếu sản phẩm cho phép chuyển quyền, dùng **quy trình chuyển quyền có kiểm chứng** và điều khoản store phù hợp. Không để client tự đổi `ownerAccountId` rồi POST lại giao dịch để chiếm quyền.

### 21.9. Nhiệm vụ triển khai theo nhóm

1. Xây `PurchaseCoordinator` Android và iOS với state `PENDING/VERIFIED/RESTORING/ERROR`.
2. Xây backend endpoint nhận evidence an toàn, lấy owner từ authenticated token.
3. Tạo schema ledger với unique transaction/effect key và entitlement projection version.
4. Kết nối Google Play Developer API và Apple App Store Server API/verification theo môi trường test được cấp.
5. Tạo RTDN/App Store Server Notifications V2 endpoint có xác thực và queue reconciliation.
6. Viết 4 nhánh unit/integration race: duplicate, lost response, wrong account, stale renewal event.
7. Viết client query khi app foreground để khôi phục giao dịch bỏ lỡ callback.
8. Có nút Restore không kích hoạt purchase flow mới, hiển thị trạng thái từ backend.
9. Đối với consumables, dùng effect ledger + consume/finish đúng loại, khôi phục balance từ backend.
10. Test pending→purchased, user canceled, refund/revoke, expiry/grace với fixture store.
11. Kiểm product/package/bundle/environment/owner, bảo vệ token/JWS và log.
12. Test app bị kill giữa từng bước, reinstall và account A/B.
13. Ghi rõ điều kiện offline lease và không xóa dữ liệu người dùng khi entitlement hết.
14. Ghi test evidence theo từng tầng sandbox/device/backend, BLOCKED nếu thiếu môi trường.

### 21.10. Tiêu chí nghiệm thu

| Điều kiện | PASS khi |
|---|---|
| Purchase recovery | Store đã mua, app kill, mở lại lấy đúng entitlement |
| Pending protection | Không grant khi store chưa PURCHASED/verified |
| Server verification | Không tin Boolean/receipt text do client tự khai |
| Owner mapping | K1 của A không tự được cấp cho B |
| Consumable | Một K2 tạo đúng 10 credits kể cả retry 4 lần |
| Subscription | Renewal/cancel/refund tính đúng period, source và policy |
| Store finalization | Acknowledge/consume/finish được xử lý và retry đúng contract |
| Offline | Dùng last trusted snapshot có giới hạn, không Premium vô hạn |
| Privacy | Không log purchaseToken/JWS/Apple ID hoặc thông tin báo cáo |
| UI | Trạng thái VERIFYING/PENDING/RESTORED/CONFLICT rõ, không ép mua lại |
| Observability | Có store verification, ledger grant và client entitlement snapshot evidence |

## 22. Runbook xử lý giao dịch chưa có quyền

### 22.1. Mã lỗi và quyết định hỗ trợ

| Người dùng báo | Cần kiểm | Không nên làm |
|---|---|---|
| “Đã thanh toán nhưng chưa có Premium” | App account, store purchase candidate, backend ledger, verification/finalization | Đề nghị trả tiền lần nữa ngay |
| “Khôi phục mua hàng không thấy” | Đúng store account, product type, currentEntitlements/query scope, backend grants | Kết luận chưa từng mua chỉ vì list rỗng |
| “Gói bị hết hạn nhưng tôi vừa gia hạn” | Store current subscription status, RTDN/ASSN backlog, period key | Tự cộng ngày không có store proof |
| “Bị tính tiền nhưng hiển thị Pending” | Store API state, payment method processing, token, store support | Grant khi payment chưa hoàn tất |
| “Mua 10 lượt mà nhận 20” | Unique effect key, concurrent requests, ledger entries | Xóa ngẫu nhiên một bản ghi không có audit |
| “Đổi tài khoản bị mất Premium” | Account binding policy, transfer/support workflow, store ownership | Tự gửi token của A sang B |
| “Sau refund vẫn được Premium” | Store revocation evidence, backend projection, client offline lease | Giữ cache vĩnh viễn |
| “Không thể mở dữ liệu cũ sau hết hạn” | Feature gating, local notes retention, offline policy | Xóa local data để ép trả tiền |

### 22.2. Quy trình hỗ trợ có thể audit

1. Lấy **mã hỗ trợ giao dịch** do ứng dụng tạo, không yêu cầu khách gửi access token, purchase token hay Apple ID password.
2. Xác thực người gửi có quyền yêu cầu kiểm tra account.
3. Tra cứu transaction ledger theo reference đã hash/opaque, xem sản phẩm, store/environment, owner, verification state.
4. Nếu store API cần query lại, thực hiện phía backend với credential đúng và rate limit.
5. Nếu là pending, giải thích trạng thái và đường chờ/kiểm tra store.
6. Nếu verified nhưng chưa grant, chạy idempotent reconciliation và kiểm unique key.
7. Nếu owner conflict, dùng support workflow với chính sách bảo vệ tài khoản.
8. Nếu refund/expired, trình bày quyền hiện hành, không tiết lộ dữ liệu không thuộc user.
9. Ghi thay đổi có audit, không sửa trực tiếp entitlement Boolean không có store evidence hoặc quyền quản trị tương ứng.

### 22.3. Khi hệ thống store API bị lỗi

- Ghi tình trạng **verification degraded**, queue chứng cứ an toàn và giới hạn retry.
- Tách outage store API khỏi network client và outage database.
- Theo dõi các giao dịch sắp hết thời hạn finalization, tránh để ack/consume/finish quá muộn.
- Dùng circuit breaker/backoff/quota theo provider, không tạo request storm.
- Nếu support có thể cấp quyền thủ công, cần policy/audit/hạn sử dụng rõ; không biến thao tác support thành cách bỏ qua store verification đại trà.
- Sau khi API hồi phục, chạy reconciliation theo purchase ID/store scope; tránh đếm lại consumables.

## 23. Checklist review trước khi phát hành

### 23.1. Android / Google Play

- [ ] BillingClient lifecycle đúng Activity/Application scope, không leak UI.
- [ ] ProductDetails/offer và purchase flow dùng ID/metadata store thực, không hardcode giá sai.
- [ ] `PurchasesUpdatedListener` xử lý PURCHASED, PENDING, cancelled, errors riêng.
- [ ] Query purchases khi resume/restore phù hợp; không chỉ dựa callback một lần.
- [ ] Không grant Premium ngay trong client callback.
- [ ] Purchase token/package/product/subscription state được backend verify bằng Google Play API.
- [ ] Backend ownership correlation/obfuscated account mapping không lộ PII và không tin client owner ID.
- [ ] PENDING không được ack/consume/grant; khi chuyển PURCHASED mới xử lý.
- [ ] Acknowledge với quyền/loại sản phẩm hợp lệ và deadline theo store contract.
- [ ] Consume consumables chỉ sau durable fulfillment, chống double credits.
- [ ] RTDN được xác thực, idempotent và gọi current store API khi cần.
- [ ] Subscription renew/cancel/grace/hold/refund/upgrade có reducer/fixtures.
- [ ] App bị force-stop/process death/reinstall/account switch vẫn có đường recovery.
- [ ] Billing Library/Developer API version và Play Console product/test configs được ghi trong release report.

### 23.2. iOS / App Store

- [ ] StoreKit 2 deployment target/Xcode version và purchase product metadata được kiểm tra.
- [ ] `Product.purchase()` phân biệt verified/unverified/pending/userCancelled/error.
- [ ] Transaction verified JWS không tự là account entitlement.
- [ ] App xử lý `Transaction.currentEntitlements` và `Transaction.updates` với lifecycle phù hợp.
- [ ] `AppStore.sync()` được dùng khi user chủ động Restore, không làm phiền khi launch.
- [ ] Restore không gọi `purchase()` để “mua lại”.
- [ ] `Transaction.finish()` được điều phối sau xử lý/fulfillment bền, có retry nếu interrupted.
- [ ] Backend verify Apple JWS/trust chain/bundle ID/environment, đối chiếu transaction lineage.
- [ ] App Store Server Notifications V2 signedPayload được verify; không tin HTTP JSON thường.
- [ ] Server API subscription status/transaction history dùng khi notifications thiếu/sai thứ tự.
- [ ] Non-consumables/subscriptions/consumables có policy restore riêng.
- [ ] Refund/revoke/grace/upgrade trong sandbox và renewal semantics được test.
- [ ] iPhone thật, StoreKit Testing/Sandbox/TestFlight được ghi rõ tầng test.

### 23.3. Backend và bảo mật

- [ ] Mọi store transaction được ghi ledger với unique key đúng loại/store/environment/app.
- [ ] Grant/credits có idempotent fulfillment effect, chịu concurrent requests.
- [ ] Entitlement projection được tính từ verified grants/periods, không trực tiếp từ callback.
- [ ] Token/JWS/evidence được bảo vệ, không log hoặc đặt vào URL.
- [ ] Google/Apple server credentials giữ phía backend, rotate và phân quyền tối thiểu.
- [ ] Purchase evidence endpoint lấy owner từ auth, không tin account ID client gửi.
- [ ] Owner conflict A/B có đường support/transfer, không âm thầm gắn B.
- [ ] Notification RTDN/ASSN có signature/transport verification, dedupe và retry.
- [ ] Missing notifications được khôi phục qua on-demand/periodic store verification phù hợp quotas.
- [ ] Refund/revoke/expiry có effective date và reducer chống out-of-order.
- [ ] Server finalization retry được theo dõi, không mark done trước store receipt.
- [ ] Purchase grant có audit, versioning, traceability và retention privacy.
- [ ] API entitlement trả current snapshot đúng account và projection version.
- [ ] Backend feature authorization không chỉ tin local `isPremium`.

### 23.4. Offline và giao diện

- [ ] Pending, verifying, restored, active, expired, revoked, conflict có text rõ.
- [ ] Không cho user mua lại chỉ vì app crash/mất mạng trước verification.
- [ ] Restore button có trạng thái loading/error và dùng được với TalkBack/VoiceOver.
- [ ] App startup/resume tự phát hiện entitlement mismatch và tự reconcile phù hợp.
- [ ] Offline entitlement lease có giới hạn/thời hạn/clock policy rõ, không Premium mãi mãi.
- [ ] Mất entitlement không xóa dữ liệu người dùng chưa đồng bộ.
- [ ] Chuyển account A→B reset/fence cache/requests/permissions đúng owner.
- [ ] Client không tăng credits theo số callbacks/query results/webhook count.
- [ ] Store payment user cancel không được ghi như backend verification failure.
- [ ] Test trên thiết bị thật và backend sandbox; không claim PASS từ mock UI.
- [ ] 96 ca `TRX-01..TRX-96` có kết quả theo evidence hoặc BLOCKED/N/A có lý do.

## 24. Các hiểu nhầm thường gặp

| Nhận định | Điều sai | Cách suy luận đúng |
|---|---|---|
| “StoreKit trả verified nên mọi tài khoản đều Premium” | Chưa kiểm app account owner, product/server policy | Backend verify + bind đúng owner |
| “Google Play listener trả PURCHASED là đã đồng bộ backend” | Chưa verify, ledger, finalization | Purchase candidate ≠ entitlement commit |
| “Không có callback tức store chưa tính tiền” | App có thể bị kill hoặc delivery delayed | Query purchases/currentEntitlements |
| “Mua PENDING phải cấp quyền để user đỡ chờ” | Payment chưa xác nhận | Chờ PURCHASED, UI rõ |
| “Một store notification là một lần cộng credits” | Có thể duplicate/replay | Effect key unique và transaction |
| “Acknowledge tương đương verify server” | Hai trách nhiệm khác | Verify/grant đúng owner rồi finalize |
| “Consume luôn nên gọi trước khi lưu credits” | Crash sau consume làm mất fulfillment | Ledger commit trước, retry an toàn |
| “StoreKit finish cho thấy backend đã nhận tiền” | Finish là bước xử lý giao dịch phía app | Backend ledger/verification riêng |
| “Consumables khôi phục từ currentEntitlements” | Không có bảo đảm sau consume/finish | Backend balance/effects ledger |
| “AppStore.sync phải gọi mỗi khi mở app” | Có thể prompt user, không đúng UX | User-initiated Restore; query current state khi launch |
| “queryPurchasesAsync rỗng nghĩa entitlement backend phải xóa” | Product type/account/scope/consumed history khác | Reconcile store + backend policy |
| “Auto-renew off thì premium mất ngay” | Kỳ đã thanh toán có thể còn | Dựa expiry/state được verify |
| “RTDN/Apple notification là trạng thái cuối cùng” | Có thể trùng/trễ/thứ tự khác | Store current state và reducer |
| “Refund message cũ đến sau renewal phải revoke” | Arrival order không bằng effective order | Period/version/evidence |
| “Mỗi renewal là một lifetime purchase mới” | Một subscription có lineage và periods | Dùng original ID/token linkage |
| “Purchase token là mật khẩu user” | Token là bằng chứng/định danh store | Backend auth và owner riêng |
| “Client Boolean isPremium=true đủ để gọi API Premium” | Có thể bị sửa/hook | Backend enforce entitlement |
| “Mất mạng thì Premium kéo dài vô hạn” | Refund/expiry có thể đã xảy ra | Offline lease policy có giới hạn |
| “Đổi máy phải mua lại” | Backend/store có restore path | Query + verify existing entitlement |
| “Account B thấy purchase A thì chuyển quyền ngay” | Rò/cướp entitlement | Protected transfer/support policy |
| “App không còn Premium thì xóa local notes” | Mất quyền không đồng nghĩa xóa dữ liệu người dùng | Graceful feature gating/retention |
| “Sandbox renewal sau vài phút là production renewal” | Sandbox accelerated semantics | Phân rõ test vs production |
| “20 concurrent POST K1 tương đương 20 purchases” | Một evidence bị retry | DB unique effect và idempotency |
| “Server accepted evidence tức đã finish store transaction” | Finalization có thể pending | Theo dõi ack/consume/finish riêng |

## 25. Câu hỏi tự kiểm tra

1. Sự khác biệt giữa store transaction và entitlement backend là gì?
2. Vì sao một `PurchasesUpdatedListener` success không được tự bật Premium vĩnh viễn?
3. Restore khác mua mới và khác đồng bộ cache local như thế nào?
4. Những loại sản phẩm nào có đặc điểm khôi phục khác nhau và vì sao?
5. Tại sao `export_credits_10` cần backend ledger ngay cả khi store đã consume?
6. Khi store báo PENDING, app cần thực hiện/không thực hiện điều gì?
7. Sau khi user hủy purchase sheet, đâu là trạng thái UI hợp lý?
8. Google Play `queryPurchasesAsync` hữu ích khi nào?
9. Vì sao chỉ query purchases hiện hành không đủ để khôi phục consumables đã dùng?
10. Acknowledge/consume khác nhau ở đâu và tại sao phải làm đúng product type?
11. Bước verify của Google Play cần kiểm các thông tin nào?
12. RTDN từ Google là trigger hay snapshot entitlement hoàn chỉnh?
13. Trong StoreKit 2, khác biệt giữa verified và unverified transaction là gì?
14. Vai trò của `Transaction.currentEntitlements` là gì? Nó có chứa mọi consumable đã finish không?
15. Khi nào `Transaction.updates` phát sinh mà không có một purchase sheet hiện tại?
16. Vì sao `AppStore.sync()` nên gắn với nút Restore do người dùng bấm?
17. Khi nào ứng dụng cần gọi `Transaction.finish()` và điều gì xảy ra nếu app crash trước đó?
18. App Store Server Notifications V2 cần xác minh điều gì ngoài decode payload?
19. Original transaction ID khác transaction ID mới qua renewal thế nào?
20. Khi app A logout/B login, vì sao một store purchase hợp lệ chưa chắc thuộc B?
21. Backend xử lý owner conflict thế nào để không lộ thông tin A?
22. Vì sao client không được tự POST `isPremium=true` vào backend?
23. Ledger và entitlement projection khác nhau ở mục đích lưu trữ nào?
24. Unique fulfillment effect ngăn lỗi gì khi client retry và RTDN cùng lúc?
25. Một transaction K1 đã verify tạo 10 credits và client gửi 4 lần, phải cộng bao nhiêu?
26. Nếu account có non-consumable còn hợp lệ nhưng thuê bao bị refund, entitlement tổng có nhất thiết mất không?
27. Tại sao arrival order của notifications không quyết định trạng thái subscription?
28. Vì sao tắt auto-renew không nhất thiết chấm dứt quyền ngay?
29. Grace period/account hold cần mapping theo điều gì thay vì một Boolean cứng?
30. Với bằng chứng không thể verify do store API timeout, có nên coi giao dịch không hợp lệ không?
31. Offline entitlement lease cần những dữ liệu và giới hạn nào?
32. Tại sao user chỉnh giờ máy không được kéo dài Premium vô hạn?
33. Khi Premium bị thu hồi, ứng dụng nên bảo toàn dữ liệu người dùng ra sao?
34. Khi app bị kill sau store PURCHASED, đường phục hồi ở Android và iOS là gì?
35. Backend có thể grant lúc app đang ngủ bằng cách nào, và vì sao vẫn phải biết owner?
36. Trong fixture T1=09:01 và T4=09:04:30, thời gian tới backend verified là bao nhiêu?
37. Trong fixture T1=09:01 và T5=09:08, 7 phút có phải SLA của store không?
38. Nếu backend grant lúc 09:02 nhưng client mất HTTP response, retry cùng token phải trả gì?
39. Vì sao một test fake StoreKit PASS không tự chứng minh purchase sandbox/pass production?
40. Một bản release report cần phân biệt những bước nào đã verify trên store, backend và thiết bị?

**Kết luận:** khôi phục giao dịch là quá trình **tìm lại bằng chứng mua hợp lệ và nối lại quyền đúng tài khoản**, không phải tạo một lượt thanh toán mới. Google Play Billing và StoreKit 2 cung cấp giao dịch từ hệ điều hành/cửa hàng; Google Play Developer API, App Store Server API và notifications giúp backend xác minh trạng thái qua thời gian. **Purchase callback ≠ store verification ≠ backend entitlement ≠ store finalization ≠ UI đã cập nhật.** Một thiết kế đáng tin ghi ledger idempotent, bảo vệ owner, xử lý pending/renew/refund/revoke theo kỳ hiệu lực, có đường restore khi app bị kill hoặc đổi máy, và không xóa dữ liệu người dùng khi quyền Premium thay đổi. Với `TX-091`, dù ứng dụng chết sau thanh toán, người dùng A vẫn phải có đường lấy lại quyền khi có chứng cứ hợp lệ — **không bị tính tiền lần hai và không cấp nhầm quyền cho tài khoản B**.












