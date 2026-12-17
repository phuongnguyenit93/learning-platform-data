# Tích hợp thanh toán hoặc mua trong ứng dụng khi sản phẩm cần

## Bối cảnh, phạm vi và mục tiêu học tập

Ứng dụng **Kiểm Kê Nhanh** chạy trên Android và iOS. Công ty muốn cung cấp gói **Pro** mở chức năng xuất báo cáo nâng cao, bán một **gói lượt nhận dạng ảnh** trong ứng dụng và cho khách hàng doanh nghiệp đặt mua **giấy in tem nhãn** giao tận kho. Ba thứ đều có nút “Mua”, nhưng **không cùng loại thanh toán**. Nếu phát triển vội bằng cách mở một trang thanh toán thẻ cho mọi thứ, ứng dụng có thể vi phạm quy tắc phân phối của cửa hàng. Nếu chỉ dựa vào callback “purchase success” để mở Pro mãi mãi, khi giao dịch pending, bị hoàn tiền hoặc hết hạn đăng ký, hệ thống sẽ cấp quyền sai.

Bài thuộc chương **Tích hợp hệ điều hành**, module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS, SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng. Chủ đề cụ thể là **tích hợp thanh toán hoặc mua trong ứng dụng khi sản phẩm cần**; không mặc định mọi sản phẩm di động phải bán hàng. Các mã sản phẩm, giá trị, thời điểm và số dư bên dưới là ví dụ học tập, không phải sản phẩm hay giá thực.

Sau bài học, bạn sẽ:

1. Xác định **có cần thanh toán trong ứng dụng không**, phân loại **nội dung/tính năng số**, **hàng hóa/dịch vụ vật lý** và trường hợp đặc biệt; kiểm tra chính sách Apple/Google trước khi triển khai.
2. Phân biệt **cổng thanh toán (payment rail)**, **giao dịch cửa hàng**, **đơn hàng**, **quyền sử dụng (entitlement)**, **subscription**, **consumable credits**, **refund** và **payout**.
3. Thiết kế luồng Android bằng **Google Play Billing Library**: truy vấn `ProductDetails`/offers, mở giao diện mua, xử lý `PENDING/PURCHASED`, xác minh giao dịch, grant và acknowledge/consume.
4. Dùng **StoreKit 2** trên iOS: `Product.products(for:)`, `product.purchase()`, `VerificationResult`, `Transaction.updates`, `currentEntitlements`, `finish()` và đồng bộ/khôi phục mua hàng.
5. Dùng backend xác minh giao dịch với **Google Play Developer API / Real-time Developer Notifications (RTDN)** và **App Store Server API / Server Notifications V2**; xử lý retry, webhook đến trùng hoặc sai thứ tự.
6. Bảo vệ dữ liệu khi mất mạng, đổi thiết bị, đăng xuất/đổi tài khoản, Ask to Buy/pending purchase, thanh toán thành công nhưng callback thất lạc và khi hoàn tiền.
7. Viết unit/integration/sandbox/device tests, cung cấp UX minh bạch về giá, điều kiện gia hạn, quản lý thuê bao, lỗi và hỗ trợ khách hàng.

## 1. Trước khi gọi SDK: thanh toán cái gì, cho ai và ở đâu?

### 1.1. Bốn câu hỏi bắt buộc

1. **Đối tượng mua là gì?** Tính năng/nội dung tiêu thụ trong ứng dụng, hàng vật lý, dịch vụ ngoài đời, hay nghĩa vụ thanh toán một hóa đơn hiện có?
2. **Ứng dụng được phân phối ở đâu?** Google Play, Apple App Store, kênh doanh nghiệp/thiết bị quản lý riêng, hay một cơ chế phân phối khác?
3. **Người mua/nhận quyền là ai?** Tài khoản cửa hàng, tài khoản ứng dụng, thành viên tổ chức hay một thiết bị? Họ có thể dùng nhiều thiết bị không?
4. **Quyền sử dụng kéo dài bao lâu?** Mở khóa vĩnh viễn, lượt tiêu hao, thuê bao tự gia hạn, một lần giao hàng, hay quyền do tổ chức cấp?

Chỉ sau đó mới chọn SDK. **Tích hợp native payment không phải yêu cầu mặc định của ứng dụng**: một ứng dụng miễn phí, nội bộ hoặc chỉ cho nhân viên thao tác nghiệp vụ có thể **không cần màn mua hàng**.

### 1.2. Bảng phân loại cho Kiểm Kê Nhanh

| Nhu cầu | Bản chất | Hướng cần đánh giá | Điều cần tránh |
|---|---|---|---|
| Gói Pro mở chức năng xuất báo cáo **trong app** | Quyền dùng **tính năng số** | Google Play Billing / Apple In-App Purchase nếu phân phối qua các storefront tương ứng, trừ ngoại lệ/chương trình hợp lệ | Tự đổi sang web checkout chỉ để né cơ chế của store |
| 100 lượt OCR dùng trong app | **Consumable digital entitlement** | One-time in-app product + số dư server, thiết kế chống cộng lượt hai lần | Cộng tín dụng khi `PENDING` hoặc mỗi lần callback |
| Mở khóa tiện ích vĩnh viễn | **Non-consumable digital entitlement** | One-time non-consumable product, hỗ trợ khôi phục | Buộc người dùng mua lại khi cài lại app |
| Thuê bao nâng cao có giá trị liên tục | **Subscription** | Store subscription + lifecycle server-side | Coi `cancel auto-renew` là quyền hết ngay |
| Giấy in tem nhãn giao đến kho | **Hàng hóa vật lý** | Phương thức thanh toán cho hàng hóa thực tế theo chính sách; có thể là cổng thẻ/Apple Pay/Google Pay tùy phù hợp | Ép dùng Google Play Billing/Apple IAP cho hàng vật lý |
| Thuê xe giao hàng hoặc dịch vụ vận chuyển thực | **Dịch vụ thực hiện ngoài app** | Payment processor dành cho dịch vụ thực tế | Nhầm với digital subscription |
| Nhân viên đăng nhập để dùng giấy phép do doanh nghiệp sở hữu | Tính năng có thể được cấp bởi hợp đồng/doanh nghiệp | Kiểm tra hướng dẫn store, mô hình B2B/enterprise và hợp đồng cấp quyền | Tự kết luận mọi mô hình SaaS đều được dẫn khách sang web checkout trong app |
| Xem tồn kho và lập phiếu miễn phí | Không có giao dịch | **Không cần SDK thanh toán** | Thêm billing vì “ứng dụng di động nào cũng phải có” |

**Chính sách thay đổi theo storefront, quốc gia/khu vực, chương trình đăng ký, entitlement, loại ứng dụng và thời điểm phát hành.** Không dùng bảng làm giấy phép pháp lý cho một nút “Thanh toán ngoài” cụ thể. Trước khi triển khai hoặc phát hành, đối chiếu:

- [Google Play Payments Policy](https://support.google.com/googleplay/android-developer/answer/9858738)
- [Apple App Review Guidelines — mục 3.1 Payments](https://developer.apple.com/app-store/review/guidelines/)

Hai tài liệu trên phân biệt mua **digital goods/features** với hàng hóa/dịch vụ ngoài app và có những ngoại lệ, chương trình hoặc quyền đặc biệt ở các thị trường đủ điều kiện. Ví dụ, chính sách App Store có quy tắc riêng cho **liên kết đến phương thức thanh toán khác** và tình huống storefront Hoa Kỳ; **không áp dụng suy rộng ngoại lệ của một vùng cho mọi nước**. Cần xác minh **storefront thực**, điều khoản chương trình và cấu hình ứng dụng đang xuất bản, không suy từ địa chỉ IP người dùng hoặc giả một quy định cố định mãi mãi.

### 1.3. Apple Pay/Google Pay không đồng nghĩa StoreKit/Play Billing

| Công nghệ | Vai trò điển hình | Không tự làm |
|---|---|---|
| **Google Play Billing** | Mua sản phẩm số/đăng ký chịu quy tắc Play trong ứng dụng phân phối qua Play | Thu tiền giao hàng vật lý thông thường |
| **StoreKit In-App Purchase** | Giao dịch sản phẩm số do App Store quản lý | Là cổng thẻ tùy ý cho mọi dịch vụ ngoài đời |
| **Apple Pay** | Giao diện thanh toán bằng các phương thức được hỗ trợ, thường cùng payment processor | Tự tạo StoreKit entitlement/chu kỳ subscription App Store |
| **Google Pay API** | Giao diện thanh toán cho luồng bên ngoài Play Billing khi được phép | Thay Play Billing cho mọi hàng số |
| **Payment service provider (PSP)** | Xử lý phương thức thanh toán, webhook, refund và settlement theo hợp đồng PSP | Tự kiểm App Store/Play compliance |

Không thu thập và lưu **PAN/CVV đầy đủ** trong app/server nếu không có nhu cầu và tiêu chuẩn bảo mật tương ứng. Dùng SDK/hosted UI/tokenization của PSP thích hợp để giảm phạm vi xử lý dữ liệu thanh toán; tuân thủ các nghĩa vụ PCI, chống gian lận, thuế, hóa đơn, thanh toán và bảo vệ người tiêu dùng tùy phạm vi hoạt động. **Store billing cũng không miễn trách nhiệm minh bạch giá hoặc xử lý hỗ trợ người mua.**

### 1.4. Khi nào không nên tích hợp IAP ngay?

Nếu sản phẩm chưa chốt **quyền sẽ bán**, refund policy, có cho mua trên web hay không, cách nối tài khoản store với tài khoản app, hoặc không có backend/đối soát khi doanh thu đáng kể, hãy hoàn thiện **product entitlement contract** trước. Tích hợp nút mua sớm nhưng chưa biết khi nào phải thu hồi quyền sẽ tạo dữ liệu tiền bạc khó sửa.

## 2. Mô hình giao dịch: giao dịch, đơn hàng và entitlement khác nhau

### 2.1. Các thực thể độc lập

```text
StoreProduct:
    platform           PLAY | APP_STORE
    productID
    productType        CONSUMABLE | NON_CONSUMABLE | SUBSCRIPTION
    offer/basePlan?    eligibility, pricing phase ...

StoreTransaction:
    platform
    transactionID / purchaseToken
    storeAccountContext
    productID
    purchaseState / signedData
    environment        SANDBOX | PRODUCTION
    observedAt

AppAccount:
    accountID / tenantID
    activeSessionEpoch

Entitlement:
    accountID
    capability         PREMIUM_EXPORT | OCR_CREDITS | ...
    sourceTransactionID
    status             ACTIVE | PENDING | GRACE | ON_HOLD |
                       EXPIRED | REVOKED
    effectiveFrom?
    effectiveUntil?
    revision

PurchaseProcessing:
    storeTransactionID / token uniqueness
    verifiedAt?
    grantAppliedAt?
    acknowledgedOrConsumedAt?
    lastReconciliationAt?
```

**Giao dịch Store** trả lời “cửa hàng ghi nhận giao dịch nào?”. **Entitlement** trả lời “tài khoản app này được dùng khả năng nào tại thời điểm nào?”. Hai thứ không giống nhau: một subscription có nhiều renewals, một account có nhiều thiết bị và một giao dịch bị refund có thể phải thu hồi quyền sau khi đã cấp.

### 2.2. Bốn loại sản phẩm dễ nhầm

| Loại | Ví dụ | Cách quyền hoạt động |
|---|---|---|
| **Consumable** | 100 lượt OCR | Cộng một lần vào ledger sau xác minh, sử dụng thì trừ; không tự khôi phục số dư chỉ bằng lịch sử entitlement |
| **Non-consumable** | Mở khóa xuất PDF nâng cao vĩnh viễn | Quyền lâu dài theo policy, có thể khôi phục khi cài lại/đổi máy |
| **Auto-renewing subscription** | Gói Pro mỗi tháng | Quyền theo kỳ hạn, gia hạn, grace/hold, đổi gói, refund/revoke |
| **Non-renewing subscription** | Quyền truy cập sự kiện nội dung 30 ngày | Không tự gia hạn, cần tính thời điểm hết hạn/quyền theo hợp đồng |

Google Play và Apple đặt tên/cấu hình sản phẩm không hoàn toàn trùng nhau; ví dụ Google Play có **one-time products/subscriptions**, và one-time product có thể được **consume hoặc acknowledge** theo logic nghiệp vụ. Chọn loại sản phẩm tương ứng thay vì tạo riêng một sản phẩm mới cho mỗi lần người dùng bấm thanh toán.

### 2.3. Ví dụ: hai người khác nhau dùng cùng điện thoại

```text
08:00  Account A đăng nhập, bấm mua Pro.
08:01  Store purchase đang PENDING (chờ xác nhận ngoài app).
08:02  A đăng xuất; B đăng nhập.
08:10  Giao dịch của A chuyển sang PURCHASED khi app chạy lại.
```

Không được tự cấp Pro cho **B** chỉ vì B là tài khoản đang mở lúc callback đến. Cần **account attribution** tại thời điểm user khởi tạo mua (khi nền tảng hỗ trợ), session fence, server verification và quy trình xử lý purchase không có attribution hợp lệ. Một giao dịch cửa hàng không tự có quyền vượt mọi tài khoản backend.

### 2.4. Nguyên tắc cấp quyền

1. **Pending không phải paid:** không grant vật phẩm số có giá trị chỉ vì purchase sheet đã mở hoặc transaction đang chờ.
2. **Client success không đủ:** xác minh Store bằng kênh tin cậy trước khi cấp quyền quan trọng.
3. **Idempotent grant:** cùng token/transaction retry N lần chỉ cấp quyền logic **một lần**.
4. **Account-scoped:** một transaction không được liên kết với nhiều account trái policy.
5. **Revocable:** subscription hết hạn, refund hoặc vi phạm chính sách có thể đổi quyền.
6. **Recoverable:** mất callback/app bị kill không được làm mất quyền người đã thanh toán.
7. **Visible to user:** tách “Đang xác nhận thanh toán”, “Đã thanh toán — đang kích hoạt”, “Đã kích hoạt”, “Cần hỗ trợ” và “Hủy”.

### 2.5. Một luồng mẫu từ purchase đến entitlement

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant APP as Mobile app
    participant STORE as Google Play / App Store
    participant API as Backend verification
    participant DB as Entitlement DB
    U->>APP: Chọn gói Pro
    APP->>STORE: SDK purchase with current product/offer
    STORE-->>APP: Purchased / Pending / Cancelled
    alt Pending
        APP-->>U: Chờ hoàn tất, chưa cấp Pro
    else Purchased candidate
        APP->>API: Store proof + product + account scope
        API->>STORE: Verify transaction / status
        STORE-->>API: Trusted purchase state
        API->>DB: Transaction idempotent: grant entitlement
        DB-->>API: Entitlement revision
        API-->>APP: Verified entitlement snapshot
        APP-->>U: Pro active
        APP->>STORE: Acknowledge / consume / finish as appropriate
    end
```

**Vị trí của acknowledge/finish tùy platform và loại sản phẩm.** Backend nên xử lý và ghi nhận grant/ack progress bền vững để có thể retry, nhưng không mặc định Apple `finish()` giống Play `consume` hay mọi ack phải diễn ra từ client. Phần sau giải thích hợp đồng từng nền tảng.

## 3. Chuẩn bị danh mục sản phẩm trên hai cửa hàng

### 3.1. Product catalog là contract giữa ứng dụng, store và backend

Trước khi lập trình, lập bảng mapping:

| Capability | Android product ID | iOS product ID | Loại | Quyền ở backend |
|---|---|---|---|---|
| Xuất báo cáo nâng cao | `inventory_pro_monthly` | `inventory.pro.monthly` | Tự gia hạn | `PRO_EXPORT` theo subscription status |
| Mở khóa biểu đồ chuyên sâu lâu dài | `inventory_charts_lifetime` | `inventory.charts.lifetime` | Non-consumable | `ADVANCED_CHARTS` |
| 100 lượt OCR | `inventory_ocr_100` | `inventory.ocr.100` | Consumable | `OCR_CREDIT +100` mỗi verified transaction |

Các IDs trên chỉ minh họa; product IDs đã được sử dụng có thể có ràng buộc sửa/xóa theo cửa hàng. Giữ product catalog và entitlement mapping ở **backend** có version để tránh app cũ grant sai capability khi product/offer thay đổi.

### 3.2. Product ID không chứa giá

Không hardcode “99.000 đ/tháng” từ một ảnh thiết kế: mỗi store có thể trả **giá theo khu vực, tiền tệ, thuế/giá hiển thị, ưu đãi đủ điều kiện và các pricing phases**. Android lấy giá/offer hiển thị từ `ProductDetails`, iOS từ `Product.displayPrice`/subscription information. Backend không được tin giá client gửi như giá giao dịch đã thanh toán.

Ví dụ một gói subscription có **trial**, **giá ưu đãi kỳ đầu** rồi **giá chuẩn**: UI phải cho user hiểu **khi nào trả gì, chu kỳ, tự gia hạn, điều khoản và cách quản lý/hủy**, theo quy tắc storefront. Không chỉ hiện “Miễn phí 7 ngày” mà giấu giá sẽ thu tiếp.

### 3.3. Quản trị offer/eligibility

- **Google Play:** subscription có base plan và offers; một-time products cũng có các purchase options/offers theo cấu hình hiện hành. `queryProductDetailsAsync` có thể chỉ trả offers mà user đủ điều kiện. Khi mở billing flow phải dùng **offer token phù hợp ProductDetails mới đọc**.
- **Apple:** product metadata/eligible offers do StoreKit/App Store quản lý; introductory/promotional/offer code eligibility khác nhau, không tự ép tài khoản nào cũng được trial.
- **Backend:** biết capability cuối cùng, không giả một offer khuyến mãi riêng sẽ tạo một entitlement mới mỗi kỳ. Server tính subscription status theo các giao dịch/status mới nhất.

**Không tự phát minh giá hoặc product/offer ID** nếu store chưa trả metadata; hiển thị “Sản phẩm tạm thời chưa khả dụng”, cho user thử lại hoặc chọn lựa chọn khác, không mở cổng thẻ bên ngoài để né trạng thái lỗi của store.

### 3.4. Kiểm tra sản phẩm chưa hiển thị

Một product query có thể thất bại do app chưa cấu hình, product chưa active, bản build chưa đúng application ID/bundle ID, test account không có quyền, thiết bị không hỗ trợ, store unavailable hoặc offer không đủ điều kiện. Cần:

1. Kiểm product catalog trong Play Console/App Store Connect.
2. Kiểm app ID, package/bundle, ký, version code, release track/TestFlight/sandbox.
3. Kiểm tester/account, quốc gia/tiền tệ và offer eligibility.
4. Kiểm BillingResult/StoreKit errors và feature support, không log token bí mật.
5. Không đổi quyền dùng thử từ backend thành paid entitlement chỉ để vượt product query error.

## 4. Android: kiến trúc Google Play Billing

### 4.1. Chuỗi thực thi chuẩn

```text
App opens paywall -> BillingClient connection
    -> queryProductDetailsAsync(PRODUCTS/SUBS)
    -> show localized price, eligibility, terms
    -> user taps Buy
    -> launchBillingFlow(Activity, offer token)
    -> onPurchasesUpdated OR later queryPurchasesAsync
    -> PENDING? show waiting, no entitlement
    -> PURCHASED? send purchaseToken to backend
    -> backend verifies with Google Play Developer API
    -> idempotent entitlement grant
    -> acknowledge non-consumable/subscription
       or consume consumable after durable fulfillment
    -> resume/reconcile at next app start or RTDN
```

Play purchase events có thể hoàn thành **ngoài phiên app đang mở**: family approval, mua trên thiết bị khác, pending purchase chuyển trạng thái, chương trình khuyến mãi. Vì vậy không được xử lý chỉ trong callback ngay sau `launchBillingFlow()`. Cần query purchases lúc phù hợp trong lifecycle, kết hợp **RTDN + server API**.

### 4.2. Thư viện và phiên bản

Google Play Billing Library được cập nhật theo thời gian; các ví dụ dưới đây dựa vào **mẫu API của Billing Library 8.x** đã được mô tả trong tài liệu chính thức. Khi dùng phiên bản khác, đọc migration guide và khóa dependency phù hợp:

```kotlin
// build.gradle.kts (module app) — phiên bản chỉ là ví dụ,
// chọn số version mới phù hợp policy/release target lúc triển khai.
dependencies {
    implementation("com.android.billingclient:billing:8.0.0")
}
```

Không ép dùng đúng 8.0.0 trong mọi dự án; theo thời gian Google Play có thể đặt **yêu cầu tối thiểu về Billing Library cho bản cập nhật ứng dụng**. Các API cần được biên dịch/test với version thực chọn, không pha code `enablePendingPurchases()` cũ và API mới tùy tiện.

### 4.3. Kotlin: kết nối, cho phép pending purchases

```kotlin
import android.content.Context
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.BillingClientStateListener
import com.android.billingclient.api.BillingResult
import com.android.billingclient.api.PendingPurchasesParams
import com.android.billingclient.api.PurchasesUpdatedListener

class PlayBillingGateway(
    context: Context,
    private val onPurchaseObserved:
        (com.android.billingclient.api.Purchase) -> Unit,
    private val onBillingError: (Int) -> Unit
) : PurchasesUpdatedListener {

    val client: BillingClient = BillingClient
        .newBuilder(context.applicationContext)
        .setListener(this)
        .enablePendingPurchases(
            PendingPurchasesParams.newBuilder()
                .enableOneTimeProducts()
                .build()
        )
        .enableAutoServiceReconnection()
        .build()

    fun start() {
        client.startConnection(
            object : BillingClientStateListener {
                override fun onBillingSetupFinished(
                    result: BillingResult
                ) {
                    if (result.responseCode ==
                        BillingClient.BillingResponseCode.OK
                    ) {
                        // Notify product/catalog repository that
                        // BillingClient can now query.
                    } else {
                        onBillingError(result.responseCode)
                    }
                }

                override fun onBillingServiceDisconnected() {
                    // With auto service reconnection enabled,
                    // do not spin a manual reconnect loop.
                }
            }
        )
    }

    override fun onPurchasesUpdated(
        result: BillingResult,
        purchases: MutableList<com.android.billingclient.api.Purchase>?
    ) {
        when (result.responseCode) {
            BillingClient.BillingResponseCode.OK ->
                purchases.orEmpty().forEach(onPurchaseObserved)
            BillingClient.BillingResponseCode.USER_CANCELED ->
                Unit // Không tạo giao dịch giả.
            else -> onBillingError(result.responseCode)
        }
    }

    fun close() {
        client.endConnection()
    }
}
```

**Giới hạn ví dụ:**

- Cần quản lý owner/lifecycle của BillingClient ở tầng application/repository, tránh tạo nhiều kết nối vì mỗi Compose recomposition.
- `enableAutoServiceReconnection()` là khả năng của Billing Library đời mới; không chạy vòng lặp reconnect riêng đồng thời với nó.
- `onPurchasesUpdated` là một **nguồn phát hiện**, không phải chứng nhận thanh toán hợp lệ; callback có thể lặp hoặc app không chạy khi giao dịch hoàn thành.
- Khi account A logout rồi B login, `onPurchaseObserved` không được lấy “current account B” để tự grant giao dịch bắt đầu từ A; account attribution được giải quyết ở backend.
- Code hiển thị imports/API để học; cấu hình Dependency Injection, logging, lifecycle và background retry cần bổ sung ở ứng dụng thật.

### 4.4. Query product details và offers

```kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.QueryProductDetailsParams

fun querySubscriptionProduct(
    billing: BillingClient,
    productId: String,
    onResult: (List<com.android.billingclient.api.ProductDetails>)
        -> Unit
) {
    val product = QueryProductDetailsParams.Product
        .newBuilder()
        .setProductId(productId)
        .setProductType(BillingClient.ProductType.SUBS)
        .build()

    val query = QueryProductDetailsParams.newBuilder()
        .setProductList(listOf(product))
        .build()

    billing.queryProductDetailsAsync(query) { result, response ->
        if (result.responseCode ==
            BillingClient.BillingResponseCode.OK
        ) {
            onResult(response.productDetailsList)
            // Billing Library 8.x còn báo unfetched products
            // trong response.unfetchedProductList nếu cần
            // giải thích loại sản phẩm không trả về.
        } else {
            onResult(emptyList())
        }
    }
}
```

Với sản phẩm mua một lần, dùng `BillingClient.ProductType.INAPP`. **Không cache `ProductDetails` trong nhiều ngày** rồi mở billing flow vì offers/eligibility/price có thể thay đổi; query/refresh khi user mở paywall. Nếu `productDetailsList` rỗng, không tự điền price mặc định và không tự phát entitlement.

### 4.5. Kotlin: mở giao diện mua với offer token phù hợp

```kotlin
import android.app.Activity
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.BillingFlowParams
import com.android.billingclient.api.ProductDetails

fun launchStorePurchase(
    activity: Activity,
    billing: BillingClient,
    productDetails: ProductDetails,
    selectedEligibleOfferToken: String
): Int {
    val item = BillingFlowParams.ProductDetailsParams
        .newBuilder()
        .setProductDetails(productDetails)
        .setOfferToken(selectedEligibleOfferToken)
        .build()
    val flow = BillingFlowParams.newBuilder()
        .setProductDetailsParamsList(listOf(item))
        .build()

    return billing.launchBillingFlow(
        activity,
        flow
    ).responseCode
}
```

`selectedEligibleOfferToken` phải đến từ **offer thực tế trả bởi ProductDetails** cho đúng product/user/plan: với subscription từ `subscriptionOfferDetails`, với one-time product từ các lựa chọn mua được trả về theo API/version tương ứng. Không dùng hardcoded token trong build, không lấy token của account khác. Với offer thay đổi/không còn hợp lệ, hiển thị để user chọn lại và query dữ liệu mới.

**Quan trọng:** `launchBillingFlow()` trả `OK` nghĩa **đã khởi chạy UI mua**, không có nghĩa server đã thu tiền hay user được cấp Pro. Chỉ kết quả `PURCHASED` sau xác minh và xử lý entitlement mới thay đổi quyền.

### 4.6. PENDING, PURCHASED, cancellation

```kotlin
import com.android.billingclient.api.Purchase

enum class PlayPurchaseCandidate {
    PENDING,
    NEEDS_SERVER_VERIFICATION,
    UNSUPPORTED_STATE
}

fun classifyPlayPurchase(
    purchase: Purchase
): PlayPurchaseCandidate = when (purchase.purchaseState) {
    Purchase.PurchaseState.PENDING ->
        PlayPurchaseCandidate.PENDING
    Purchase.PurchaseState.PURCHASED ->
        PlayPurchaseCandidate.NEEDS_SERVER_VERIFICATION
    else -> PlayPurchaseCandidate.UNSUPPORTED_STATE
}
```

Nếu `PENDING`, user có thể cần hoàn tất một bước bên ngoài app hoặc chờ duyệt. Không cấp OCR credits hay gói Pro. Nếu `PURCHASED`, **chỉ là ứng viên cần xác minh**, không grant trực tiếp từ một callback client có thể bị sửa trên thiết bị.

Khi user bấm cancel trên purchase sheet, đó có thể là `USER_CANCELED`. Không ghi “Thanh toán thất bại” như thể ngân hàng từ chối, không tạo entitlement và không liên tục tự mở sheet lại. Cho user tự chọn thử lại sau.

### 4.7. Query purchases để phục hồi giao dịch

```kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.QueryPurchasesParams
import com.android.billingclient.api.Purchase

fun refreshOwnedSubscriptions(
    billing: BillingClient,
    onCandidates: (List<Purchase>) -> Unit
) {
    val query = QueryPurchasesParams.newBuilder()
        .setProductType(BillingClient.ProductType.SUBS)
        .build()

    billing.queryPurchasesAsync(query) { result, purchases ->
        if (result.responseCode ==
            BillingClient.BillingResponseCode.OK
        ) {
            onCandidates(purchases)
        }
    }
}
```

Tương tự có thể query `INAPP`. Thời điểm thích hợp gồm app start/foreground sau khi billing sẵn sàng, login/restore flow và sau lỗi mạng tùy khả năng. **Đừng giả một lần query trả được mọi lịch sử giao dịch đã hết hạn hoặc những loại giao dịch đặc biệt**; server side API/RTDN và order history/entitlement ledger vẫn cần thiết. Không grant “gói Pro” chỉ vì `queryPurchasesAsync` trả một record mà chưa kiểm trạng thái mới nhất ở server.

### 4.8. Quy tắc acknowledge và consume

Sau khi Google Play xác minh và hệ thống **đã cấp quyền đúng người**:

| Sản phẩm | Xử lý thường gặp | Không làm |
|---|---|---|
| Non-consumable one-time | Acknowledge một lần nếu chưa acknowledged | Consume để người dùng mua lại một unlock vĩnh viễn |
| Auto-renewing subscription (mua đầu) | Acknowledge purchase ban đầu theo contract | Acknowledge mọi renewal như một purchase mới |
| Consumable credit pack | Consume sau fulfillment/ledger idempotent và theo contract | Consume trước khi biết có cấp credits bền vững hay không |

Google Play khuyến nghị **server-side acknowledge/consume** khi có backend đáng tin; với client-only flow, dùng `acknowledgePurchase()` hoặc `consumeAsync()` tương ứng. **Consume cũng hoàn thành yêu cầu acknowledge** cho consumable, đồng thời cho phép mua lại loại sản phẩm đó. Không chạy cả hai đường ack/consume một cách thiếu phối hợp.

**Đừng dựa vào cửa sổ tự hoàn tiền khi không acknowledge** để xử lý lỗi giao hàng. Nếu verification/eligibility/fulfillment thất bại, xử lý rejection/refund/revocation bằng API và chính sách chính thức tương ứng, đồng thời hiển thị đường hỗ trợ. Thời hạn acknowledge, phiên bản API và chi tiết luật refund cần đối chiếu từ tài liệu hiện hành trước phát hành.

### 4.9. Backend nhận purchase token thay vì tin client

```text
POST /api/billing/play/verify
Authorized app account = A
Body:
    productID = inventory_pro_monthly
    purchaseToken = opaque token from Play purchase
    clientPurchaseState = PURCHASED  // chỉ tham khảo

Backend:
    look up token via Google Play Developer API
    validate packageName, product ID, state, environment
    associate token to authorized account A (or safe recovery)
    unique token/idempotent grant
    persist entitlement and reconciliation state
    schedule/perform correct acknowledgement
    return canonical entitlement snapshot
```

**Không đưa service account credentials của Google Play Developer API vào APK.** Chúng chỉ nằm ở backend có quyền giới hạn. Token là bằng chứng/khóa nhạy cảm; tránh log hoặc gửi cho third parties không liên quan, mã hóa/lưu bảo mật khi cần.

## 5. iOS: StoreKit 2 và vòng đời giao dịch

### 5.1. StoreKit 2 là SDK mua trong App Store

StoreKit 2 cung cấp các API async/await, `Product`, `Transaction` và kết quả đã được **xác minh bằng chữ ký** qua `VerificationResult`. Khi cần entitlement sử dụng giữa nhiều thiết bị và tài khoản ứng dụng, nên có backend riêng nhận **signed transaction information (JWS)**, xác minh độc lập bằng App Store Server Library/API hoặc giải pháp tương đương.

```text
Product.products(for: IDs)
    -> Product.displayPrice / subscriptions
    -> product.purchase(options:)
         .userCancelled -> không grant
         .pending       -> chưa grant, lắng nghe updates
         .success(VerificationResult<Transaction>)
              .unverified -> không grant
              .verified   -> gửi signed JWS về backend
                               -> kiểm transaction/account
                               -> idempotent entitlement grant
                               -> transaction.finish()

App launch/active:
    observe Transaction.updates
    reconcile Transaction.currentEntitlements
    support AppStore.sync() for explicit restore/sync flow
```

**Lưu ý:** Apple Store account và app account **khác nhau**. Một Apple ID có thể mua sản phẩm khi user đang đăng nhập app A rồi sau đó thiết bị đăng nhập app B. Server phải áp dụng purchase-to-account association/transfer policy; đừng tự đổi quyền từ A sang B chỉ vì `Transaction.currentEntitlements` phát lại giao dịch.

### 5.2. Swift: tải sản phẩm và hiển thị giá đúng store

```swift
import Foundation
import StoreKit

struct IOSProductCatalog {
    static let subscription = "inventory.pro.monthly"
    static let chartUnlock = "inventory.charts.lifetime"
    static let ocrCredits = "inventory.ocr.100"
}

func loadStoreProducts() async throws -> [Product] {
    let ids = [
        IOSProductCatalog.subscription,
        IOSProductCatalog.chartUnlock,
        IOSProductCatalog.ocrCredits
    ]
    return try await Product.products(for: ids)
}

// Trong UI, dùng product.displayName, description
// và product.displayPrice / subscription offer information
// để hiển thị theo metadata của App Store.
```

Nếu `Product.products(for:)` trả ít sản phẩm hơn danh sách yêu cầu, **không tự thay thế bằng một productID/giá giả**. Kiểm App Store Connect configuration, bundle ID, availability, sandbox account và sản phẩm đang ở trạng thái thích hợp. Một số sản phẩm không hỗ trợ ở một storefront/thiết bị; UI phải có nhánh “tạm chưa khả dụng” thay vì dẫn sang payment flow khác không được phép.

### 5.3. Swift: phân biệt success, pending và user cancellation

Ví dụ dưới dùng protocol backend của ứng dụng để không coi transaction trả về từ thiết bị là nguồn sự thật duy nhất của **quyền Pro đa thiết bị**.

```swift
import Foundation
import StoreKit

enum IOSPurchaseOutcome {
    case activated
    case pending
    case cancelledByUser
    case requiresVerification
}

struct VerifiedPurchaseGrant {
    let accountID: String
    let capability: String
    let isActive: Bool
}

protocol PurchaseVerificationAPI {
    // Backend phải verify JWS, bundle/environment/product,
    // associate transaction với account và grant idempotently.
    func verifyAndGrant(
        signedTransaction: String,
        requestedAccount: String
    ) async throws -> VerifiedPurchaseGrant
}

func purchaseIOSProduct(
    _ product: Product,
    appAccountID: String,
    backend: any PurchaseVerificationAPI
) async throws -> IOSPurchaseOutcome {
    let result = try await product.purchase()

    switch result {
    case .success(let verification):
        guard case .verified(let transaction) = verification else {
            return .requiresVerification
        }

        let grant = try await backend.verifyAndGrant(
            signedTransaction: transaction.jwsRepresentation,
            requestedAccount: appAccountID
        )
        guard grant.accountID == appAccountID,
              grant.isActive else {
            return .requiresVerification
        }

        // Chỉ finish sau khi ứng dụng ghi nhận/deliver
        // và việc xử lý giao dịch đã bền vững, đúng account.
        await transaction.finish()
        return .activated

    case .pending:
        return .pending

    case .userCancelled:
        return .cancelledByUser

    @unknown default:
        return .requiresVerification
    }
}
```

**Không xử lý `.unverified` như success.** `.pending` có thể cần Ask to Buy/Strong Customer Authentication; StoreKit sẽ phát giao dịch nếu nó hoàn tất trong tương lai qua `Transaction.updates`. `.userCancelled` không phải lỗi backend hoặc thẻ.

**Phạm vi của ví dụ:** Đây là một hàm hướng dẫn purchase một sản phẩm, chưa có `AppAccountToken`, mã hóa dữ liệu local, transaction retry queue, main-actor UI state, kiểm multiple accounts hoặc restoration. Trong một app nhiều người dùng, có thể truyền **UUID ổn định/ẩn danh đại diện account** qua StoreKit purchase options khi API/platform hỗ trợ, rồi backend kiểm attribution. Không dùng UUID chứa PII, không tin metadata client tự nhận dạng như giấy phép chuyển transaction sang account khác.

### 5.4. Swift: nghe transaction updates từ sớm

Không đợi user bấm “Mua” mới quan tâm giao dịch. Một purchase pending có thể được duyệt trong lúc app không hiển thị. `Transaction.updates` giúp nhận các giao dịch hoặc thay đổi mà StoreKit phát khi app đang chạy.

```swift
import Foundation
import StoreKit

final class StoreTransactionObserver {
    private var listener: Task<Void, Never>?
    private let onVerifiedTransaction:
        (Transaction) async -> Void

    init(
        onVerifiedTransaction:
            @escaping (Transaction) async -> Void
    ) {
        self.onVerifiedTransaction = onVerifiedTransaction
    }

    func start() {
        guard listener == nil else { return }
        let callback = onVerifiedTransaction
        listener = Task {
            for await result in Transaction.updates {
                if Task.isCancelled { break }

                switch result {
                case .verified(let transaction):
                    await callback(transaction)
                    // Callback xử lý backend/durable state;
                    // không tự finish khi chưa deliver.
                case .unverified:
                    // Telemetry tối thiểu; không cấp quyền.
                    break
                }
            }
        }
    }

    func stop() {
        listener?.cancel()
        listener = nil
    }
}
```

Trong production, đặt owner trong một app-level coordinator/actor có lifetime rõ; xử lý concurrency isolation theo Swift/compiler version, đăng ký listener sớm theo hướng dẫn Apple, không giữ hai observers không cần thiết và không phụ thuộc callback khi process không chạy. Khi app khởi động lại, còn cần đọc **current entitlements/unfinished transactions** và đối soát backend.

### 5.5. currentEntitlements không phải toàn bộ lịch sử mua hàng

```swift
import Foundation
import StoreKit

func refreshEntitlementCandidates(
    onVerified: (Transaction) async -> Void
) async {
    for await result in Transaction.currentEntitlements {
        if case .verified(let transaction) = result {
            await onVerified(transaction)
        }
    }
}
```

Apple nêu rõ `Transaction.currentEntitlements` bao gồm những giao dịch **đang mang quyền** như non-consumables và subscriptions đủ điều kiện, **không phải danh sách mọi consumable đã tiêu thụ/đã finish**. Với non-renewing subscriptions, app cần tự xét thời hạn theo nghiệp vụ; một transaction có mặt trong sequence không bảo đảm quyền đó còn hiệu lực ở mọi thời điểm.

**Tuyệt đối không tái cộng 100 OCR credits mỗi lần lặp currentEntitlements hoặc khởi động app.** Consumables cần **transaction ledger và số dư backend idempotent**; nếu có unfinished transactions thì đối soát theo transaction ID. `Transaction.all`/`Transaction.unfinished` có semantics riêng; không dùng bừa làm quyền được cộng thêm khi app reopen.

### 5.6. Khôi phục và đồng bộ mua hàng

Với non-consumable/subscription, app nên có luồng **“Khôi phục giao dịch”** hoặc “Đồng bộ giao dịch” dễ tìm khi cần. Trên StoreKit 2, có thể gọi `AppStore.sync()` theo user action:

```swift
import StoreKit

func restorePurchasesAfterUserAction(
    onVerified: (Transaction) async -> Void
) async throws {
    try await AppStore.sync()
    await refreshEntitlementCandidates(onVerified: onVerified)
}
```

`AppStore.sync()` có thể yêu cầu thao tác với tài khoản Apple; **không gọi lặp vô điều kiện khi mở mọi màn**. Sau sync, app vẫn cần backend mapping tới đúng account ứng dụng. Người dùng có thể mua trước khi tạo app account hoặc mua từ một thiết bị khác; chuẩn bị UX minh bạch khi transaction đã liên kết với account khác.

### 5.7. Finish transaction không là revoke/refund

`await transaction.finish()` báo cho StoreKit rằng app đã **hoàn tất việc xử lý/deliver** một giao dịch; nó không xóa lịch sử mua, không tự refund và không biến entitlement hết hạn. Không finish một transaction chưa xác minh hoặc chưa được fulfil đúng policy, để có thể xử lý lại. Nhưng cũng **không bỏ quên finish mãi** sau khi đã deliver: giao dịch unfinished có thể tiếp tục được hệ thống phát lại.

Với sản phẩm đã có grant bền vững nhưng callback đến trùng, xử lý idempotent rồi finish khi hợp lệ. Với backend tạm mất mạng, giữ trạng thái “Đã ghi nhận — đang xác minh/kích hoạt” và retry theo policy; không cộng credits bừa chỉ để UI hết spinner.

### 5.8. StoreKit 2 và hỗ trợ phiên bản iOS

StoreKit 2 có các API hiện đại cho hệ iOS hỗ trợ; nếu deployment target rất cũ phải xem StoreKit 1/khả năng tương thích, không sao chép cú pháp Swift concurrency vào target không hỗ trợ. SwiftUI có thể dùng các StoreKit views trên bản iOS phù hợp, nhưng **view có nút mua sẵn không thay thế backend entitlement verification và subscription lifecycle management**.

### 5.9. Đối chiếu tài liệu StoreKit trước khi triển khai

Các API và semantics cốt lõi được mô tả trong:

- [Apple StoreKit Transaction](https://developer.apple.com/documentation/storekit/transaction)
- [Transaction.currentEntitlements](https://developer.apple.com/documentation/storekit/transaction/currententitlements)
- [Product.PurchaseResult.pending](https://developer.apple.com/documentation/storekit/product/purchaseresult/pending)
- [App Store Server Notifications](https://developer.apple.com/documentation/appstoreservernotifications/receiving-app-store-server-notifications)

Không suy rằng `StoreKit.VerificationResult.verified` một mình đã giải quyết **account mapping, giới hạn số lần consumable, API authorization và entitlement server-side**. Verification đảm bảo kết quả giao dịch được StoreKit xác minh trên thiết bị, nhưng sản phẩm nhiều tài khoản còn có các chính sách ràng buộc riêng.

## 6. Backend: xác minh với cửa hàng rồi cấp quyền một cách idempotent

### 6.1. Server là nguồn sự thật của entitlement

Trong ứng dụng có nhiều thiết bị/tài khoản, server không chỉ nhận câu “client báo paid”. Nó phải liên hệ giao dịch với:

- **Store**: Google Play hoặc App Store, ứng dụng/package/bundle đúng.
- **Environment**: sandbox/test/production, không trộn các giao dịch thử nghiệm với thu tiền thật.
- **Product/offer**: product ID và loại entitlement được phép.
- **Transaction identity**: purchase token hoặc signed transaction/transaction ID, và chuỗi subscription.
- **App account**: tài khoản đã khởi tạo mua hoặc được liên kết một cách hợp lệ; không tự lấy account currently active trên thiết bị khác.
- **State/lifecycle**: pending, purchased, active, grace, hold, expired, refunded/revoked.
- **Idempotency**: đã grant/consume/ack lần nào, cần retry hay reconciliation chưa.

Việc xác minh có thể được gọi qua app khi có purchase result hoặc qua server notifications. Hai nguồn thông tin này có thể **đến trùng hoặc khác thứ tự**; entitlement update phải dùng provider state/version/time và unique business identity, không chỉ update “last callback wins”.

### 6.2. Model dữ liệu gợi ý

```text
PaymentProduct:
    platform
    storeProductID
    capability
    productKind
    catalogVersion

StorePurchase:
    platform
    environment
    storeTransactionID?       // Apple transaction ID
    originalTransactionID?    // Apple subscription chain
    purchaseToken?            // Google Play
    linkedPurchaseToken?      // Google subscription transitions
    storeProductID
    appAccountID?
    purchaseStatus
    lastStoreVerifiedAt
    sourceRevision / eventTime

Entitlement:
    appAccountID
    capability
    status
    validFromUTC?
    validUntilUTC?
    sourcePurchaseRef
    lastStoreCheckedAt
    entitlementRevision

CreditLedger:
    accountID
    ledgerEntryID
    sourceTransactionRef
    deltaCredits
    balanceAfter
    createdAt

Fulfillment:
    storeTransactionRef
    accountID
    productID
    grantStatus
    acknowledgeOrFinishStatus
    retryCount
    lastErrorClass

StoreWebhookInbox:
    provider
    notificationUUID / deliveryID
    verifiedPayloadHash
    receivedAt
    processingState
```

**Không dùng cùng một `transactionID` có thể trùng giữa sandbox và production làm khóa duy nhất toàn DB.** Unique key phải gồm store/environment/app/package hoặc các trường đảm bảo identity theo contract của provider. Với Google Play, purchase token là bí mật tham chiếu, không phơi ra public API/logs. Với Apple subscription, `originalTransactionID` giúp liên kết chuỗi renewals; **mỗi renewal có giao dịch mới và thời hạn mới**, không cộng số entitlement như consumable.

### 6.3. Quy trình xác minh Google Play

```text
Client:
    Purchase.purchaseState == PURCHASED
    POST token/productID + authenticated account to backend

Backend:
    Google Play Developer API verify token
    check packageName, product, purchase state, ownership
    cross-check account attribution / existing binding
    decide entitlement by store-backed state
    in DB transaction:
        insert verified purchase IF NOT EXISTS
        apply grant IF NOT ALREADY APPLIED
        mark ack/consume needed
    perform acknowledge/consume with retry as allowed
    expose canonical entitlement snapshot to client

Later:
    RTDN -> verify resource via Developer API again
    update renewal, refund, revoke, hold, expiry
```

**RTDN là tín hiệu về thay đổi**, không thay kết quả query API xác minh. Nội dung RTDN có thể đến trễ hoặc lặp; server phải xác thực nguồn/route, đọc tài nguyên Play đúng app/token và áp dụng cập nhật idempotent. Không chỉ dựa vào một notification type rồi tự thay expiry không kiểm tra dữ liệu hiện hành.

### 6.4. Quy trình xác minh App Store

```text
Client:
    StoreKit VerificationResult.verified(transaction)
    POST transaction.jwsRepresentation + authenticated account

Backend:
    validate JWS signature/certificate chain or trusted
        App Store Server Library/API semantics
    verify bundleId/appAppleId where applicable,
        productId, environment, transaction data
    check account attribution / existing transaction binding
    upsert store purchase/subscription lifecycle
    grant or revoke entitlement idempotently
    return canonical account entitlement

Later:
    App Store Server Notifications V2 signedPayload
    verify signed notification and signed nested data
    reconcile subscription/transaction with App Store Server API
    apply update if newer
```

Không chỉ `Base64URL.decode(JWS)` rồi đọc JSON: **decode không phải verification**. JWS validation cần kiểm **chữ ký, trust chain, environment, bundle ID/app context và nghiệp vụ**; dùng App Store Server Library/trusted verification thay vì tự bỏ qua chữ ký. Các notification V2 có `signedPayload` và signed transaction/renewal info theo loại event.

### 6.5. Server-side APIs phải ở backend

| Bí mật/định danh | Vị trí phù hợp | Không đặt |
|---|---|---|
| Google Play Developer API credential | Server secret manager/secure workload identity | APK, JS bundle, public repo |
| App Store API signing key / private key | Backend secret manager có rotation | IPA, local storage người dùng |
| Purchase token/JWS | Truyền qua HTTPS, lưu tối thiểu phục vụ verification | Crash logs, analytics, URL query logs |
| App account token/map | Backend account ledger, identifier không phải PII | Tin mã nhận từ thiết bị là authorization |
| PSP webhook signing secret (với hàng vật lý) | Backend webhook verifier | App client |

Ngay cả với “client-only app”, người phát triển vẫn phải xử lý những rủi ro giả giao dịch, restore, refund và chuyển thiết bị; với digital assets có giá trị hoặc B2B rights, **backend verification/idempotent entitlement** thường là thiết kế phù hợp hơn.

### 6.6. Backend idempotency cho credits

Giả sử `100 OCR credits` là một consumable. Server nhận cùng proof ba lần do app retry:

```text
Transaction T-500: SKU OCR_100
Attempt 1 -> verified -> INSERT ledger +100
Attempt 2 -> verified -> unique key conflict -> delta +0
Attempt 3 -> verified -> unique key conflict -> delta +0

Correct balance increase = +100, not +300.
```

Một thiết kế SQL khái niệm:

```sql
-- Cần key bao gồm store/environment/transaction scope.
CREATE TABLE credit_grants (
    store TEXT NOT NULL,
    environment TEXT NOT NULL,
    store_transaction_key TEXT NOT NULL,
    account_id TEXT NOT NULL,
    credits INTEGER NOT NULL,
    PRIMARY KEY (store, environment, store_transaction_key)
);

-- Trong DB transaction:
-- 1. INSERT verified transaction/grant IF ABSENT.
-- 2. Chỉ nếu insert thực sự mới thì cộng credits/ledger.
-- 3. COMMIT cả grant row và thay đổi balance cùng lúc.
```

Không viết “insert grant một nơi → tăng số dư ở nơi khác → commit riêng” vì process death có thể cộng credits **hai lần hoặc không lần nào**. Với credit spend, tiếp tục dùng transaction/idempotency key riêng cho từng lần sử dụng, không cho race làm âm balance vượt policy.

### 6.7. Purchase-to-account binding và tài khoản chia sẻ thiết bị

Một store purchase có thể không luôn gắn sẵn một app account: người dùng có thể mua khi chưa đăng nhập, purchase ngoài app, restore từ thiết bị khác. Quy tắc:

1. Khi user mua trong app và đã đăng nhập A, ghi một **purchase intent** có account A/session/offer, và dùng attribution metadata của nền tảng nếu phù hợp.
2. Server verify proof rồi chỉ liên kết với A nếu hợp lệ, transaction chưa ràng buộc trái chính sách.
3. Nếu result đến khi B đang active, **không tự cấp cho B**. Có thể giữ trạng thái “Cần khôi phục/đăng nhập đúng tài khoản”.
4. Nếu giao dịch đã liên kết với A, mở Pro trên B đòi policy transfer/family sharing/ownership rõ; không cho B tự claim cùng token.
5. Nếu user được **Family Sharing** quyền Apple theo product support, entitlement và thu hồi theo semantics Apple, không coi đó là giao dịch mới để cộng consumables.

Không dùng `appAccountToken`/`obfuscatedAccountId` làm bằng chứng đủ để vượt server authentication: các thông tin này hỗ trợ attribution/chống gian lận, không thay kiểm quyền hiện tại.

### 6.8. State machine cho entitlement

```mermaid
stateDiagram-v2
    [*] --> NONE
    NONE --> PENDING: Store awaiting approval/payment
    NONE --> VERIFYING: Purchase reported
    PENDING --> VERIFYING: Store later confirms purchase
    PENDING --> NONE: Canceled/declined
    VERIFYING --> ACTIVE: Verified + fulfillment committed
    VERIFYING --> NEEDS_ATTENTION: Verification/eligibility failed
    ACTIVE --> GRACE: Renewal payment issue, grace allowed
    GRACE --> ACTIVE: Recovery
    GRACE --> ON_HOLD: Grace ends without payment
    ACTIVE --> EXPIRED: Valid period ends
    ON_HOLD --> ACTIVE: Store-backed recovery
    ACTIVE --> REVOKED: Refund/revocation
    GRACE --> REVOKED: Refund/revocation
    EXPIRED --> ACTIVE: New valid purchase/renewal
    NEEDS_ATTENTION --> VERIFYING: User/support retries with evidence
```

Đây là **mô hình domain minh họa**, không phải một enum chuẩn chung Google Play/Apple. Một sự kiện “cancel subscription” thường có nghĩa **tắt tự gia hạn**; nếu kỳ đã trả tiền vẫn còn hiệu lực, entitlement có thể vẫn **ACTIVE đến hết kỳ**, không tự chuyển `REVOKED`. Mỗi nền tảng có thêm pause, billing retry, grace, refund và trạng thái khác; adapter phải map từ trạng thái provider thật.

### 6.9. Webhook và client có thể báo cùng một transaction

```text
T0: Client verifies T-500 and backend grants +100.
T1: Google RTDN / Apple Server Notification arrives for T-500.
T2: App restarts and retries verification T-500.

Correct:
    Three observations, one verified logical grant.
    Transaction ledger stays one row.
    Credits increase only once.
```

Không dùng biến RAM `alreadyProcessed=true` để dedup vì server restart/worker retry sẽ mất trạng thái. Backend cần **unique index + transaction** và log sự kiện tối thiểu phù hợp privacy. Các webhook không đảm bảo thứ tự; khi cần, query provider state mới nhất để tránh việc một “active” event cũ ghi đè “refunded” mới.

## 7. Đăng ký định kỳ: mua, gia hạn, hủy, grace và refund

### 7.1. Subscription không chỉ có boolean `isPremium`

Một thuê bao có:

- **Kỳ thanh toán** và thời điểm hiệu lực/hết hạn.
- **Ý định tự gia hạn** (bật/tắt), đôi khi không trùng với quyền hiện tại.
- **Gia hạn thành công**, **thanh toán thất bại**, **billing retry**, **grace period**, **on hold**, **pause** hoặc **expire**, tùy store.
- **Upgrade/downgrade/crossgrade** và sự thay đổi giá, base plan hoặc subscription group.
- **Refund, revoke** hoặc yêu cầu hỗ trợ liên quan transaction.
- **Quyền theo account** có thể được dùng trên nhiều thiết bị, nhưng phải đúng chính sách liên kết.

| Trạng thái người dùng thấy | Ý nghĩa chính | Quyền Pro? |
|---|---|---|
| `PENDING` | Chưa hoàn tất việc mua/duyệt | **Không** grant |
| `ACTIVE` | Có gói hợp lệ | Có theo capability |
| `CANCELLED_AUTORENEW_BUT_ACTIVE` | Đã tắt gia hạn, kỳ đã trả tiền chưa hết | **Thường còn** đến cuối kỳ |
| `GRACE` | Gia hạn có vấn đề nhưng store cho thời gian duy trì quyền | Theo xác minh/cấu hình provider |
| `ON_HOLD` | Provider tạm giữ quyền do thanh toán | Thường không cấp Pro nếu store xác nhận hold |
| `EXPIRED` | Không còn kỳ hợp lệ | Không còn Pro |
| `REVOKED` | Store thu hồi/hoàn tiền và loại quyền | Thu hồi theo sự kiện/state có hiệu lực |
| `UNKNOWN_OFFLINE` | Client chưa thể xác minh mới | Không tự suy active vĩnh viễn |

**Không tự tính toàn bộ trạng thái thuê bao bằng `purchaseDate + 30 ngày`**: một tháng khác 30 ngày; cửa hàng quản lý kỳ hạn, trial, grace, upgrade, bảo lưu và thay đổi lịch. Đọc **expiry/status từ provider**. Trong bài thực hành có phép tính ngày nhưng là giả định độc lập, không phải thuật toán thật.

### 7.2. Hủy gia hạn khác thu hồi quyền

```text
01/12  Purchase monthly Pro, provider says active until 01/01.
15/12  User turns OFF auto-renew in store settings.

Correct:
    renewalIntent = OFF
    currentEntitlement = ACTIVE until provider-backed expiry
    UI: "Gia hạn đã tắt; quyền còn đến 01/01".

Wrong:
    set isPremium = false immediately at cancellation.
```

Các ngày là ví dụ, không tính lịch của gói thật. Nếu có **refund/revoke**, trạng thái có thể thay đổi trước expiry. Không cố ngăn user mở trang quản lý subscription trong store; chỉ dẫn phải rõ, không khiến user nghĩ bấm “Xóa tài khoản” là đã tự hủy phí thuê bao.

### 7.3. Subscription upgrades và replacements

Trên Play, một subscription có thể được **thay thế/chuyển plan** và liên kết purchase tokens theo contract API. Trên App Store, thay đổi giữa sản phẩm trong **subscription group** có quy tắc hiệu lực và pricing riêng. Đừng xử lý như hai gói hoàn toàn độc lập và cấp **hai lần Pro** hoặc làm mất số ngày còn lại.

Backend cần:

1. Xác định **subscription identity/lineage** của provider.
2. Lấy hiệu lực/thời hạn và trạng thái mới nhất từ provider.
3. Chuyển entitlement theo product-to-capability mapping.
4. Không dùng ngày giờ client để quyết định proration, billing date hay refund amount.
5. Cập nhật UI khi provider xác nhận; status cũ đến muộn không được rollback gói mới.

### 7.4. Hủy tại store nhưng account vẫn còn

Một user có thể xóa app mà subscription tiếp tục được gia hạn đến khi user quản lý trong storefront; app không được gợi ý “Gỡ ứng dụng = đã hủy thuê bao”. Cung cấp đường quản lý subscription hợp lệ và phần trợ giúp rõ ràng, kèm khả năng đồng bộ trạng thái từ server sau khi user cài lại.

### 7.5. Grace period là quyền có điều kiện, không phải miễn phí vĩnh viễn

Khi provider báo **grace period** và chính sách sản phẩm cho phép, có thể tiếp tục phục vụ Pro trong thời hạn grace. Khi chuyển **ON_HOLD/EXPIRED**, cập nhật quyền theo trạng thái mới nhất; tránh “mất Pro” khi app offline một ngày chỉ do local timestamp tự suy đoán.

Ngược lại, **không để một snapshot ACTIVE lưu từ nhiều tháng trước trở thành quyền vĩnh viễn** khi thiết bị không có mạng. Thiết kế offline policy với tuổi cache/lastVerifiedAt và mức rủi ro, hiển thị trạng thái “đang đồng bộ giấy phép” khi phù hợp.

### 7.6. Refund/revoke và quyền đã sử dụng

Với non-consumable, refund có thể khiến entitlement không còn hợp lệ. Với credits đã nạp rồi một phần đã tiêu, refund đòi **chính sách số dư**: đóng băng khoản còn lại, ghi negative adjustment, xử lý abuse hoặc hỗ trợ thủ công, tùy product/Store policy. Đừng tự trừ lại một khoản rồi âm quỹ tùy ý nếu gây mất dữ liệu nghiệp vụ của khách hàng.

```text
T-500 verified consumable +100 OCR credits
User spent 30 credits in legitimate operations
Later T-500 is refunded/revoked

Need:
    preserve audit ledger
    mark refundable grant reversed according to policy
    decide remaining/negative credits with business rules
    never erase prior completed OCR jobs to hide history
```

Không coi refund notification V2/RTDN là một event đủ để **xóa tài liệu** của user mà không có retention/data handling policy. Thông báo payment và quyền dùng tính năng là hai lớp, còn dữ liệu đã tạo có thể có chính sách giữ/xuất riêng.

### 7.7. Server events mới có thể đến trước events cũ

```text
Server receives:
    12:05 REFUND for transaction T-500
    12:06 delayed PURCHASED event generated earlier

Wrong:
    last callback wins -> entitlement ACTIVE again.

Correct:
    verify current provider state / version
    keep REVOKED if refund is effective and authoritative
    idempotently reconcile provider history.
```

Với renewal, linked tokens/transaction IDs thay đổi giữa các kỳ; không dùng một số `transactionID` của kỳ cũ để chặn mọi sự kiện tương lai. Tách **dedup event delivery** với **áp dụng trạng thái subscription hiện tại**.

## 8. Thanh toán hàng vật lý hoặc dịch vụ ngoài ứng dụng

### 8.1. Cổng thanh toán bên ngoài store có một luồng khác

Với **giấy in tem nhãn giao tới kho**, người dùng đặt một **đơn hàng vật lý**. Nếu chính sách phân phối cho phép/đòi sử dụng phương thức khác Store IAP, luồng thường gồm:

```mermaid
sequenceDiagram
    actor U as Người mua
    participant APP as Mobile app
    participant API as Merchant backend
    participant PSP as Payment processor
    participant DB as Order DB
    U->>APP: Chọn giấy in + địa chỉ nhận
    APP->>API: Create order intent
    API->>DB: Persist order and amount
    API->>PSP: Create payment intent/session
    PSP-->>API: Opaque client/payment session token
    API-->>APP: Payment session (no card secret)
    APP->>PSP: Native/hosted payment UI
    PSP-->>APP: UI completed or pending
    PSP-->>API: Signed webhook payment status
    API->>PSP: Verify/status lookup as needed
    API->>DB: Idempotent order paid transition
    API-->>APP: Canonical order state
    APP-->>U: Order confirmed / processing
```

**Client UI “Thanh toán xong” không phải server verified paid.** PSP webhook có thể đến trễ/trùng, 3-D Secure/Strong Customer Authentication có thể đòi app-to-browser return và pending. Đơn hàng phải có **orderId, amount/currency server-controlled, fulfillment status** và PSP idempotency key, không tin tổng tiền trong JSON từ client.

### 8.2. Apple Pay/Google Pay và PSP

Nền tảng thanh toán di động có thể cung cấp tokenized payment data hoặc payment sheet, sau đó PSP xử lý theo hợp đồng. App không tự lưu số thẻ/cvv vào SQLite hoặc upload crash log. Việc tích hợp **Apple Pay/Google Pay cho hàng vật lý** là một luồng khác với **App Store IAP/Google Play Billing cho hàng số**.

Với Android/iOS, chọn processor hoạt động trong **thị trường phát hành**, hỗ trợ các payment methods, 3DS, refund, chargeback và tax/invoice tương ứng. Tránh cam kết “có hỗ trợ Apple Pay/Google Pay ở mọi quốc gia/thiết bị”; availability tùy nhà phát hành, cấu hình, loại thẻ và PSP.

### 8.3. Đơn hàng vật lý có trạng thái fulfillment riêng

```text
CREATED -> PAYMENT_PENDING -> PAID -> PACKING
                             -> SHIPPED -> DELIVERED
           PAYMENT_FAILED
           REFUNDED / CHARGEBACK / CANCELED
```

Payment `PAID` không tự đồng nghĩa “đơn đã giao”. Với hàng hóa/dịch vụ thực, có quy trình inventory reservation, phát hành hóa đơn, hoàn tiền, giao hàng và hỗ trợ. **Không đưa `PAID` của giấy in thành entitlement PRO_EXPORT** chỉ vì cùng màn hình account.

### 8.4. WebView và deep link cần phòng vệ

Nếu PSP dùng **hosted payment page** hoặc bank redirect:

- Dùng HTTPS và SDK/redirect pattern được PSP hỗ trợ, không tạo WebView tự thu card details bừa bãi.
- Dùng return URL/deep link với state/nonce/PKCE-like binding theo protocol cần thiết; không tin một URL có query `success=true` là bằng chứng đã trả tiền.
- Dùng orderId và backend webhook/status API để xác minh.
- App có thể bị kill khi chuyển sang browser/bank app; khi mở lại phải **resume từ orderId**, không tạo đơn hàng thứ hai.
- Không nhét PSP secret key vào app và không lộ payment session token trong analytics.

### 8.5. B2B billing và external purchase exceptions

Một doanh nghiệp có thể trả phí trực tiếp cho hợp đồng phần mềm, sau đó nhân viên đăng nhập vào app để dùng quyền được cấp. Nhưng việc **cho phép nhúng CTA dẫn đến web checkout**, cung cấp mã thanh toán ngoài hoặc hiển thị giá bên ngoài phụ thuộc **Store policy, phân loại app, storefront, entitlement, chương trình và hợp đồng**. **Không lấy “B2B” làm ngoại lệ tự động cho mọi digital IAP**. Nếu mô hình sản phẩm chưa chắc, cần review các quy tắc đang có hiệu lực và thiết kế UI theo từng storefront.

### 8.6. Khi ứng dụng dùng đồng thời cả hai loại

Một app có thể có:

- **Digital Pro subscription** thông qua Play Billing/StoreKit theo chính sách tương ứng.
- **Physical delivery order** qua PSP được phép.

Nên tách modules:

```text
DigitalPurchaseService:
    StoreProduct, PurchaseProof, StoreEntitlement
    PlayBillingAdapter / StoreKitAdapter

PhysicalCheckoutService:
    Cart, ShipmentOrder, PaymentIntent
    PSPAdapter, PaymentWebhook, Fulfillment

Shared:
    App account authorization
    Secure networking
    Idempotency and recovery patterns
    Support/refund UX
```

Đừng dùng cùng một biến `isPaid` cho cả quyền xuất báo cáo và đơn hàng tem nhãn, vì hai thứ có lifecycle/fulfillment khác hẳn.

## 9. Kết nối mạng, vòng đời ứng dụng và khôi phục sau lỗi

### 9.1. Mười thời điểm app có thể bị đóng hoặc mất mạng

| Thời điểm | Dữ liệu còn lại | Recovery đúng |
|---|---|---|
| Trước khi mở store UI | Chưa có transaction | User tự thử lại |
| Store sheet đang mở | Store quản lý UI; app có thể ngắt | Query transaction/purchases khi app hoạt động lại |
| User chọn thanh toán, state `PENDING` | Giao dịch chưa hoàn thành | Hiển thị pending, không grant |
| Store báo `PURCHASED`, client chưa gửi backend | Store đã ghi giao dịch | Query purchase/transaction và retry verify |
| Client gửi proof, backend đang verify | Outcome chưa rõ với client | Retry same token/transaction proof |
| Backend grant đã commit, response mất | Entitlement ở server đã có | Query canonical entitlement, không grant lại |
| Backend grant có rồi, Play ack chưa xong | Purchase cần ack/consume | Durable ack retry đúng một giao dịch |
| iOS verified/granted, `finish()` chưa gọi | StoreKit có thể phát lại unfinished transaction | Idempotent process rồi finish |
| Subscription renewal/refund khi app đóng | Server notification/API có thể cập nhật | Reconcile entitlement ở lần login/foreground |
| Order vật lý PSP paid, app không nhận deep link | PSP/merchant server lưu order | Reopen orderId, kiểm trạng thái server |

**Nguyên tắc:** mọi checkpoint quan trọng phải có **nguồn bền vững để khôi phục**, không chỉ biến `purchaseSucceeded = true` trong ViewModel. App process death không được buộc người dùng trả tiền lại chỉ để có quyền đã mua.

### 9.2. Offline entitlement: không mặc định khóa hết, cũng không mở vĩnh viễn

Đối với Pro subscription cần quyền hoạt động khi kiểm kê tại kho không có mạng:

```text
EntitlementCache:
    appAccountID = A
    capability = PRO_EXPORT
    verifiedState = ACTIVE
    verifiedUntilUtc = authoritative store-backed expiry
    lastServerVerifiedAtUtc
    localCacheIssuedAt
    policyVersion
```

App có thể cho một số tính năng offline hoạt động theo **cache đã xác minh còn thời hạn**, nhưng phải có **policy cửa sổ offline**, clock skew/rollback protection và mức rủi ro. Không lấy wall clock của thiết bị làm nguồn chống gian lận duy nhất; không tạo vĩnh viễn quyền thuê bao từ cache trước khi refund. Những thao tác trả phí có hậu quả server-side nên được backend authorization tại thời điểm xử lý khi có mạng.

Nếu cache hết hạn mà vẫn offline, UX có thể là “Không thể xác minh gói lúc này — dữ liệu nháp vẫn được giữ”, không tự xóa phiếu hoặc gợi ý user mua lại. Quyền dùng UI trong kho khác với quyền thực hiện mutation phía server.

### 9.3. Store UI có thể hoàn tất sau khi user logout

```text
10:00 A login, begins buying OCR credits.
10:01 Purchase PENDING / external approval.
10:02 A logout, B login.
10:15 Play/StoreKit reports completion.
```

App cần ràng buộc giao dịch với A **khi hợp lệ** hoặc đưa vào pending attribution queue để user đăng nhập/tìm hỗ trợ. **Không grant B chỉ vì “currentAccount == B”**. Nếu backend từ chối bind A vì account không còn tồn tại, trạng thái fulfillment phải được xử lý theo Store policy, hỗ trợ refund/customer support; không âm thầm acknowledge/finish khi chưa deliver đúng.

### 9.4. Android và iOS không được coi background worker là payment authority

WorkManager/BackgroundTasks có thể được dùng để **retry verification, đồng bộ entitlement hoặc hậu xử lý** khi điều kiện cho phép, nhưng:

- Không chạy vô hạn, không đảm bảo được đánh thức vào đúng thời điểm subscription renew.
- Không tự tạo purchase mới khi app chuyển nền.
- Không tự thay store authorization/payment UI.
- Không xử lý refund bằng một local timer duy nhất.
- Không trả lời “đã thu tiền” từ trạng thái của worker; cần Store/PSP evidence.

Với subscription lifecycle, **server notifications** (Play RTDN, Apple V2) và API verification giúp backend xử lý trong lúc thiết bị offline. Background jobs ở client là lớp hỗ trợ, không thay backend.

### 9.5. Một tài khoản có nhiều thiết bị

Nếu Pro được liên kết với **app account A**:

1. Thiết bị D1 mua gói trên Android, backend xác minh và cấp A.
2. Thiết bị D2 (iOS) đăng nhập A, hỏi backend có Pro không.
3. Backend kiểm entitlement A, app iOS không ép mua lại nếu product policy cho quyền cross-platform.
4. Mỗi store subscription vẫn có quy tắc riêng về cancel/refund/management; **đừng giả mua trên Play có thể được khôi phục bằng StoreKit**.
5. Nếu user mua **hai gói** trên hai storefront, giải quyết double subscription bằng UX/policy hợp lệ (giải thích/hỗ trợ hủy một gói), không giả app có quyền refund gói của store khác.

Đây là ví dụ **server entitlement chia sẻ giữa nền tảng khi sản phẩm/Store policy cho phép**, không có nghĩa Apple/Google chuyển tiền/hóa đơn/transaction cho nhau.

### 9.6. Thay đổi account A/B và mua lại cùng SKU

Một user có thể đăng nhập app B trên thiết bị mà store account vẫn là Apple ID/Google Play account từng mua cho A. Nếu B bấm “Mua Pro”:

- Truy vấn trạng thái mua trên store, xác định giao dịch đã sở hữu.
- Không vô điều kiện bind lại cùng transaction sang B.
- Hiển thị hướng dẫn “Giao dịch đã liên kết với tài khoản khác” khi đúng policy, hoặc luồng transfer có xác minh quyền.
- Nếu chuyển quyền giữa accounts được phép, cần audit/revoke ở A và grant ở B theo một transaction nghiệp vụ, tránh cả hai đồng thời dùng cùng một license trái policy.
- Không tiết lộ email/tên đầy đủ của A trong thông báo gửi tới B.

### 9.7. Customer support và receipt lookup

Hỗ trợ khách hàng nên tra được:

```text
App account = A
Store platform = PLAY / APP_STORE
Opaque transaction reference
Product ID
Store purchase status and environment
Entitlement state / last verified time
Grant/ack/finish/reconciliation audit
Last safe error class
```

Không yêu cầu user gửi **ảnh chụp token, API secret, số thẻ/cvv hoặc tài khoản Store password** qua chat. Khi cần hỗ trợ refund, hướng dẫn đường chính thức/PSP và xử lý theo account/authorization. Dữ liệu hóa đơn và lịch sử mua cần retention/access control theo pháp luật, không log public.

## 10. Bảo mật, gian lận và tính toàn vẹn

### 10.1. Threat model tối thiểu

| Đe dọa | Hậu quả | Phòng vệ |
|---|---|---|
| Client sửa `isPremium=true` | Mở tính năng trả phí trái phép | Backend entitlement checks cho API/value |
| Client giả HTTP `purchaseSucceeded` | Grant dù chưa trả tiền | Store verification server-side |
| Replay cùng purchase token | Cộng credits nhiều lần | Unique transaction grant + ledger atomic |
| Dùng token mua của account A dưới B | Chuyển quyền trái phép | Purchase-to-account binding/transfer policy |
| Webhook giả mạo | Hoàn tiền/renewal giả | Verify signature/source/API lookup |
| Webhook đến sai thứ tự | Revoked → Active sai | Reconcile provider current state/version |
| Secret bị nhúng vào APK/IPA | Người khác gọi privileged API | Secrets server-side, rotate/audit |
| PSP redirect `success=true` giả | Đơn hàng chưa paid mà ship | PSP signed webhook/status query |
| Client sửa giá/tiền tệ | Thu sai tiền hoặc discount giả | Store/merchant backend price authority |
| Debug log chứa token/JWS/card data | Rò thông tin nhạy cảm | Redact và hạn chế retention |
| Refund sau khi cấp credits | Abuse/balance sai | Ledger adjustment + policy xử lý |
| Thiết bị đặt clock về quá khứ | Offline cache Pro sống lâu | Server-backed expiry, clock policy |

### 10.2. Tài khoản, phiên và định danh thiết bị

Đăng nhập ứng dụng không chứng minh **store account** của thiết bị thuộc cùng người. Store có thể chuyển account trong OS, còn app account có thể đổi trên UI. Backend phải quản lý:

- Identity của app account được xác thực tại API verification.
- Mapping giao dịch store tới account (hoặc tổ chức) đã xác nhận.
- Một giao dịch được grant chưa; refund/revoke chuyển entitlement ra sao.
- Lịch sử thay đổi mapping/transfer.
- Session/current-account fencing trước khi cập nhật UI từ callback đến muộn.

Không để purchase callback A ghi entitlement snapshot vào repository/DB có key `currentUser` nếu `currentUser` đã là B. Dùng **account ID từ request owner + kết quả backend có authorization**, không chọn quyền theo màn đang mở khi response tới.

### 10.3. Idempotency phải ở database, không ở UI

```text
T-101 completed
Client callback #1 -> verify -> grant PRO once
Webhook #2         -> verify -> no second grant
App restart #3     -> query current purchases -> no second grant
Support retry #4   -> same result
```

Không dùng mã đơn hàng/transaction reference dự đoán được làm secret đăng nhập. Idempotency và authorization là hai khái niệm: **có transaction ID hợp lệ chưa chắc người đang gọi được quyền xem/claim nó**.

### 10.4. Mức an toàn khi không có backend

Với một ứng dụng cá nhân thật đơn giản, StoreKit 2 cung cấp xác minh giao dịch trên thiết bị, Play Billing có thể acknowledge/consume client-side. Nhưng nếu ứng dụng liên kết quyền với account/đơn vị doanh nghiệp, cần đối soát refund qua nhiều thiết bị và có consumable credits giá trị, mô hình client-only dễ gặp **fraud, lost restore và duplicate grant**. Hãy nêu rõ các giới hạn nếu chọn giải pháp tối giản; không quảng cáo “bảo đảm chống gian lận” khi chỉ lưu `premium=true` trong SharedPreferences/UserDefaults.

### 10.5. Privacy và consent

Chỉ lưu thông tin cần thiết cho verification, support, fraud prevention và nghĩa vụ pháp lý. Tránh:

- Gắn thông tin thẻ hoặc địa chỉ billing vào analytics chung.
- Gửi full JWS/purchase token trong URL query, crash reporter hoặc screenshots.
- Lưu tên, email cửa hàng bên ngoài với account trong plaintext không cần thiết.
- Dùng fingerprint thiết bị trái chính sách để “chống chia sẻ Pro”.
- Lộ dữ liệu thanh toán của A trên màn B sau account switch.

Nếu sản phẩm đòi xóa tài khoản, cần quy trình cho **entitlement, order history, active subscription và retention bắt buộc**; **xóa app account không tự hủy một subscription tại Apple/Google**, và xóa lịch sử máy chủ có thể bị giới hạn bởi nghĩa vụ kế toán/audit.

## 11. UX: màn mua phải rõ ràng kể cả khi xảy ra lỗi

### 11.1. Bốn trạng thái độc lập trong UI

| Trạng thái | Gợi ý hiển thị | Không nên nói |
|---|---|---|
| `AVAILABLE` | “Gói Pro — giá và chu kỳ theo cửa hàng” | Giá hardcode không khớp checkout |
| `STORE_PENDING` | “Đang chờ hoàn tất/duyệt thanh toán” | “Đã mua thành công” |
| `VERIFYING` | “Cửa hàng đã ghi nhận, đang kích hoạt quyền” | “Phải mua lại” |
| `ACTIVE` | “Pro đang hoạt động; quản lý gói” | “Vĩnh viễn” nếu là subscription |
| `CANCELLED_AUTORENEW` | “Đã tắt gia hạn; còn hiệu lực đến …” | “Mất quyền ngay” |
| `ON_HOLD/EXPIRED` | “Gói tạm không hoạt động/hết hạn; xem hướng dẫn” | Tự tạo lỗi “đã bị khóa tài khoản” |
| `REFUNDED/REVOKED` | “Giao dịch đã bị thu hồi, liên hệ hỗ trợ nếu cần” | Tiếp tục quảng cáo active không đúng |
| `UNKNOWN_OFFLINE` | “Chưa thể kiểm tra gói mới nhất” | “Thanh toán thất bại” |

### 11.2. Một màn paywall minh họa

```text
┌────────────────────────────────────────────────────┐
│ Kiểm Kê Nhanh Pro                                 │
│                                                    │
│ • Xuất báo cáo tổng hợp nâng cao                  │
│ • Lưu nhiều mẫu báo cáo cá nhân                   │
│                                                    │
│ Gói tháng: [Giá và chu kỳ do store trả về]        │
│ Gia hạn tự động theo điều khoản được hiển thị.   │
│                                                    │
│ [Mua bằng cửa hàng]                                │
│ [Khôi phục giao dịch] [Quản lý gói]                │
│                                                    │
│ Điều khoản · Chính sách riêng tư · Hỗ trợ         │
└────────────────────────────────────────────────────┘
```

Đối với trial/phí ưu đãi, UI cần hiển thị **mốc chuyển giá/chu kỳ, điều kiện hủy và khả năng quản lý** theo chính sách cửa hàng. Không dùng dark patterns như ẩn nút hủy/restore hoặc thay nội dung sau khi user bấm.

### 11.3. User cancel là kết quả hợp lệ

User chọn không mua hoặc đóng cửa sổ thanh toán → trả về trang trước, không tạo đơn hàng digital paid, không tự động mở lại sheet. Có thể giữ trạng thái catalog/offer. Không đẩy 5 modal lỗi liên tiếp hoặc ngắt chức năng miễn phí chỉ vì user hủy.

### 11.4. “Restore” không cấp thêm credits

Với non-consumable và subscriptions, khôi phục quyền sau reinstall là cần thiết. Với **consumable**, server ledger quyết định số dư còn lại; không cộng lại toàn bộ số credits đã mua chỉ vì user bấm restore. Nếu consumable không đồng bộ giữa thiết bị do chính sách sản phẩm, phải nói rõ từ trước, không tự giả một StoreKit currentEntitlements sequence sẽ trả lại mọi consumable đã finish.

### 11.5. Subscription management cần đúng store

Một gói mua trên Google Play được quản lý trong Play theo luồng được hỗ trợ; gói mua trên App Store quản lý ở Apple. Không tự mở Play subscription settings cho user mua bằng Apple. Màn quản lý chỉ dẫn **nguồn thanh toán** và **tình trạng hiệu lực** từ backend; nếu đã có nhiều subscription trên hai storefront, tránh hiển thị một nút “Hủy tất cả” không thể thực thi.

### 11.6. Accessibility và bản địa hóa

- Tên gói, giá và kỳ hạn có thể đọc bằng TalkBack/VoiceOver và font lớn.
- CTA “Mua”, “Khôi phục”, “Quản lý” không chỉ phân biệt bằng màu.
- Giá dùng locale/currency của store, không tự nối chuỗi kiểu `"$" + 999` cho mọi vùng.
- State pending/verified/active được trình bày bằng chữ, không chỉ spinner.
- Nếu purchase sheet đóng rồi entitlement được xác nhận sau, thông báo trạng thái nhất quán, tránh âm báo/notification trùng.
- User có quyền tiếp tục sử dụng các chức năng miễn phí khi billing service unavailable, trừ khi nghiệp vụ hợp lệ thật sự đòi giấy phép.

## 12. Ma trận kiểm thử tích hợp thanh toán

Nên có **unit tests** cho product mapping/entitlement reducer/idempotency, **integration tests** với mock store verification và database, **store sandbox/license testers**, và **device/release tests** theo gói thật. Một test mua thành công một lần không đủ: pending approval, account switching, refunds, offline, lifecycle và webhook retries mới là các lỗi thường gặp.

### 12.1. Chọn phương thức thanh toán và chính sách

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| PAY-001 | Gói Pro unlock tính năng số trong Play-distributed app | Chọn flow phù hợp Play policy hiện hành |
| PAY-002 | Gói Pro unlock tính năng số trong App Store app | Chọn StoreKit/IAP hoặc ngoại lệ hợp lệ |
| PAY-003 | Đặt mua giấy in vật lý giao ngoài app | Không dùng digital IAP như payment rail tùy ý |
| PAY-004 | Thanh toán dịch vụ vận chuyển thực | Dùng payment flow tương thích loại dịch vụ và store policy |
| PAY-005 | Enterprise SaaS chưa có chương trình ngoại lệ | Không giả B2B luôn cho nút web checkout |
| PAY-006 | Storefront/region đổi | Re-evaluate policy, offers và permitted CTA |
| PAY-007 | App chỉ có chức năng miễn phí | Không bật billing SDK vô lý |
| PAY-008 | Sản phẩm chưa cấu hình trong console | Không hiện nút mua với giá/offer tự nghĩ |

### 12.2. Product catalog, prices và offers

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| PAY-009 | Android query `ProductDetails` subscription | Hiển thị offers đủ điều kiện từ Play |
| PAY-010 | Android one-time purchase có nhiều eligible options | Chọn đúng offer token/product |
| PAY-011 | ProductDetails cũ được cache lâu | Refresh trước flow, xử lý offer invalid |
| PAY-012 | Một product chưa trả về trong query | UI giải thích chưa khả dụng, không auto-charge |
| PAY-013 | iOS `Product.products(for:)` trả ít IDs | Không hardcode giá/bỏ verification |
| PAY-014 | Trial chỉ dành cho user mới | Không áp dụng trial cho account không eligible |
| PAY-015 | Giá tiền tệ khác giữa storefronts | Dùng metadata store, không hardcode |
| PAY-016 | Product ID bị đổi trong app version mới | Backend catalog mapping có version, không grant sai |

### 12.3. Android Play Billing

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| PAY-017 | BillingClient không kết nối | UI retry/availability, không giả purchase success |
| PAY-018 | Billing Library 8+ auto reconnect | Không đồng thời chạy reconnect loop không cần |
| PAY-019 | `launchBillingFlow` trả OK | Chỉ đánh dấu UI flow launched, chưa grant |
| PAY-020 | User cancel purchase sheet | Không tạo entitlement |
| PAY-021 | Purchase `PENDING` | Không grant Pro/credits |
| PAY-022 | PENDING chuyển PURCHASED khi app không chạy | Query purchases/RTDN phục hồi |
| PAY-023 | PURCHASED callback trùng ba lần | Chỉ một verified grant |
| PAY-024 | Client purchase token không khớp product ID | Backend reject |
| PAY-025 | Purchase không thuộc package/app hiện tại | Backend reject |
| PAY-026 | Non-consumable đã grant | Acknowledge đúng, không consume sai |
| PAY-027 | Consumable được consume | Ledger đã cộng một lần và có khả năng repurchase |
| PAY-028 | Subscription renewal đến sau mua ban đầu | Cập nhật lifecycle, không grant thêm quyền duplicate |
| PAY-029 | App resume sau process death | Query/verify những purchases chưa xử lý |
| PAY-030 | Play service unavailable/thiết bị không hỗ trợ feature | Graceful fallback theo product policy |

### 12.4. iOS StoreKit 2

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| PAY-031 | `product.purchase()` trả `.userCancelled` | Không grant hoặc báo card failed |
| PAY-032 | `.pending` do Ask to Buy | Không grant trước khi StoreKit xác nhận |
| PAY-033 | `.pending` hoàn tất sau app restart | `Transaction.updates`/reconciliation bắt được |
| PAY-034 | `.success(.unverified)` | Không mở quyền |
| PAY-035 | `.success(.verified)` | Backend verify app/account trước grant |
| PAY-036 | Backend đã grant nhưng `finish()` chưa chạy | Recovery idempotent rồi finish |
| PAY-037 | `currentEntitlements` có non-consumable | Restore entitlement đúng account |
| PAY-038 | iOS consumable đã finish | Không cộng lại từ currentEntitlements |
| PAY-039 | `AppStore.sync()` do user yêu cầu | Reconcile mà không mở auto purchase sheet |
| PAY-040 | Sandbox transaction bị dùng dưới production | Reject environment mismatch |
| PAY-041 | Apple subscription đổi renewal status | Reconcile state from verified data |
| PAY-042 | StoreKit transaction của A đến khi B active | Không grant B |

### 12.5. Backend idempotency và store notifications

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| PAY-043 | Client verify và webhook cùng một transaction | Một logical grant |
| PAY-044 | Google RTDN gửi lại event | Unique inbox + API lookup, không double grant |
| PAY-045 | Apple Notifications V2 duplicate signedPayload | Verify JWS, idempotent processing |
| PAY-046 | Giả mạo webhook refund | Không thay entitlement khi chưa verify |
| PAY-047 | Store event active đến sau refund | Không rollback state về active |
| PAY-048 | Same transaction proof gửi dưới account khác | Server account binding kiểm, không cấp cả hai |
| PAY-049 | Credit grant +100 rồi request retry 4 lần | Tăng đúng 100, không 400 |
| PAY-050 | DB crash giữa grant và balance update | Transaction atomic, không lệch số dư |
| PAY-051 | One verified purchase có repeated API requests | Trả canonical entitlement snapshot |
| PAY-052 | Developer API timeout sau callback PURCHASED | Giữ VERIFYING, retry/reconcile |
| PAY-053 | Entitlement đã grant nhưng response client mất | Client query lại, không mua lần nữa |
| PAY-054 | Secret API key bị đưa vào mobile build | Security test từ chối release |

### 12.6. Subscription lifecycle

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| PAY-055 | User tắt auto-renew giữa kỳ | Giữ quyền đến verified expiry nếu chưa revoke |
| PAY-056 | Renewal thành công | Effective period cập nhật từ provider |
| PAY-057 | Renewal failed và provider cho grace | Quyền theo grace verified |
| PAY-058 | Subscription on hold | Không cho Pro nếu store xác nhận hết quyền |
| PAY-059 | Subscription expired | Tắt Pro theo thời hạn verified |
| PAY-060 | Refund revokes purchase trước expiry | Revoke entitlement đúng thời điểm |
| PAY-061 | Upgrade/downgrade plan | Không double Pro, lineage/version đúng |
| PAY-062 | App offline trước khi store refund | Cache có giới hạn, online reconcile |
| PAY-063 | Trial chuyển sang billing period | UI terms/prices đúng offers |
| PAY-064 | User gỡ app | Không hứa subscription tự hủy |

### 12.7. Consumables, credits và account switch

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| PAY-065 | T-500 +100 credits verify lần một | Balance +100 và ledger row |
| PAY-066 | T-500 callback ba lần | Chỉ +100 |
| PAY-067 | Hai purchases thật T-500/T-501 | Đúng +200 nếu mỗi gói +100 |
| PAY-068 | Spend credits hai requests cùng ID | Chỉ trừ một lần |
| PAY-069 | Account A mua, callback sau B login | Không gắn credits cho B |
| PAY-070 | A login lại cùng tài khoản | Đối soát đúng purchase owner |
| PAY-071 | Refund credit pack đã dùng một phần | Ledger adjustment/support policy |
| PAY-072 | Non-consumable restore trên máy mới | Không bắt mua lại nếu ownership verified |

### 12.8. Hàng hóa vật lý, PSP và security

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| PAY-073 | PaymentIntent tạo từ giá user gửi | Server override bằng cart/order authoritative |
| PAY-074 | PSP UI returns success nhưng webhook chưa đến | Order PAYMENT_VERIFYING, chưa ship |
| PAY-075 | PSP webhook signed valid và amount match | Idempotent order PAID |
| PAY-076 | PSP webhook duplicate | Không ship/thu tiền hai lần |
| PAY-077 | Deep link `success=true` giả mạo | Không mark order paid |
| PAY-078 | App bị kill sau bank redirect | Resume orderId và verify backend |
| PAY-079 | User refund hàng vật lý | Order/fulfillment refund policy riêng Pro |
| PAY-080 | Client log thẻ/JWS/purchaseToken | Security test phát hiện và che dữ liệu |

### 12.9. Multi-device, UX và vận hành

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| PAY-081 | A mua Pro trên Android, dùng iOS cùng app account | Backend entitlement share theo policy |
| PAY-082 | App account B không có quyền nhưng chung store account | Không tự claim A purchase |
| PAY-083 | User có subscriptions trên hai storefronts | UX quản lý rõ nguồn mua |
| PAY-084 | Paywall không hiện renewal price sau trial | Release QA bắt lỗi minh bạch |
| PAY-085 | User cancel purchase | Không bị nài mua lại liên tục |
| PAY-086 | Accessibility large font/VoiceOver/TalkBack | Giá, kỳ hạn và CTA đọc được |
| PAY-087 | Support tra một transaction ID | Không lộ account/token người khác |
| PAY-088 | Ngắt mạng giữa grant và ack/finish | Durable retry, không double grant |
| PAY-089 | Store sandbox refund/renewal giả lập | Backend lifecycle test đúng |
| PAY-090 | Version app mới nhưng entitlement cache cũ | Catalog/schema migration không grant sai |

## 13. Unit tests cho grant idempotency và subscription state

### 13.1. Kotlin: pure reducer của purchase proof

Để test trên JVM mà không cần dịch vụ Google Play thật, tách quy tắc nghiệp vụ khỏi `Purchase` object của SDK:

```kotlin
enum class StorePurchaseState {
    PENDING,
    PURCHASED,
    CANCELLED,
    REFUNDED
}

data class VerifiedStoreProof(
    val transactionKey: String,
    val accountId: String,
    val productId: String,
    val state: StorePurchaseState,
    val verifiedByServer: Boolean
)

sealed interface GrantDecision {
    data object Wait : GrantDecision
    data object Reject : GrantDecision
    data object AlreadyApplied : GrantDecision
    data class Grant(val productId: String) : GrantDecision
}

fun decideGrant(
    proof: VerifiedStoreProof,
    requestedAccount: String,
    alreadyGrantedTransactions: Set<String>
): GrantDecision {
    if (!proof.verifiedByServer ||
        proof.accountId != requestedAccount
    ) return GrantDecision.Reject

    if (proof.state == StorePurchaseState.PENDING) {
        return GrantDecision.Wait
    }
    if (proof.state != StorePurchaseState.PURCHASED) {
        return GrantDecision.Reject
    }
    if (proof.transactionKey in alreadyGrantedTransactions) {
        return GrantDecision.AlreadyApplied
    }
    return GrantDecision.Grant(proof.productId)
}
```

`alreadyGrantedTransactions` trong ví dụ là snapshot để kiểm thuật toán; **production phải thực hiện check + insert + entitlement grant atomically trong backend DB**, không dựa vào một `Set` truyền từ app. Hàm này không chứa logic refund/grace/renewal đầy đủ; chúng là transitions có transaction/status mới được xử lý riêng.

### 13.2. Kotlin JUnit tests

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class PurchaseGrantTests {
    private fun proof(
        state: StorePurchaseState,
        account: String = "A"
    ) = VerifiedStoreProof(
        transactionKey = "PLAY:PROD:T-500",
        accountId = account,
        productId = "inventory_ocr_100",
        state = state,
        verifiedByServer = true
    )

    @Test
    fun pendingDoesNotGrant() {
        assertEquals(
            GrantDecision.Wait,
            decideGrant(proof(StorePurchaseState.PENDING), "A", emptySet())
        )
    }

    @Test
    fun repeatProofDoesNotGrantTwice() {
        assertEquals(
            GrantDecision.AlreadyApplied,
            decideGrant(
                proof(StorePurchaseState.PURCHASED),
                "A",
                setOf("PLAY:PROD:T-500")
            )
        )
    }

    @Test
    fun accountBMayNotClaimAccountAPurchase() {
        assertEquals(
            GrantDecision.Reject,
            decideGrant(
                proof(StorePurchaseState.PURCHASED),
                "B",
                emptySet()
            )
        )
    }
}
```

### 13.3. Swift: pure state mapping test

```swift
import XCTest

enum EntitlementStatus: Equatable {
    case pending
    case active
    case revoked
}

struct PurchaseSnapshot {
    let accountID: String
    let verified: Bool
    let refunded: Bool
    let pending: Bool
}

func entitlementDecision(
    _ purchase: PurchaseSnapshot,
    signedInAccount: String
) -> EntitlementStatus? {
    guard purchase.verified,
          purchase.accountID == signedInAccount else {
        return nil
    }
    if purchase.refunded { return .revoked }
    if purchase.pending { return .pending }
    return .active
}

final class EntitlementRulesTests: XCTestCase {
    func testRefundedPurchaseRevokes() {
        let snapshot = PurchaseSnapshot(
            accountID: "A", verified: true,
            refunded: true, pending: false
        )
        XCTAssertEqual(
            entitlementDecision(snapshot, signedInAccount: "A"),
            .revoked
        )
    }

    func testCrossAccountPurchaseDoesNotGrant() {
        let snapshot = PurchaseSnapshot(
            accountID: "A", verified: true,
            refunded: false, pending: false
        )
        XCTAssertNil(
            entitlementDecision(snapshot, signedInAccount: "B")
        )
    }
}
```

Hàm Swift trên **không map đầy đủ subscription states từ Apple**: “pending/refunded” chỉ là boolean đơn giản cho unit test. Backend thật phải dựa vào **verified StoreKit/App Store Server API status**, effective dates và server transaction lineage.

### 13.4. Integration test: backend grant và ack mất kết nối

```text
Arrange:
    App account A
    Play token T-500 -> VERIFIED PURCHASED OCR_100
    Backend ledger has no T-500 grant

Act:
    Backend commits grant +100 credits
    Network drops before client receives response
    Play acknowledge/consume request gets timed out
    Client and RTDN both retry same T-500

Assert:
    Credit ledger has exactly one +100 grant
    No account B credit mutation
    Ack/consume workflow retry is idempotent
    User eventually sees canonical balance +100
```

### 13.5. Integration test: iOS Ask to Buy rồi đổi account

```text
Arrange:
    A begins StoreKit purchase; outcome .pending.
    Record user purchase intent for A.

Act:
    A logs out, B logs in.
    StoreKit Transaction.updates later yields verified transaction.

Assert:
    No Pro/credits are silently granted to B.
    Backend verifies signed JWS.
    Reconcile with A after authorization or support policy.
    Transaction finish only after allowed durable processing.
```

### 13.6. Integration test: webhook arrives out of order

```text
Arrange:
    Subscription for A is ACTIVE until store expiry.
    Store issues effective REVOKED/refund status.

Act:
    Verified refund notification arrives and is applied.
    Delayed old ACTIVE notification arrives afterward.

Assert:
    Reconciliation uses current provider state/version.
    Entitlement remains revoked unless a NEW valid purchase
        is independently verified.
    No "premium" UI flicker to active due to callback order.
```

## 14. Bài thực hành: Kiểm Kê Nhanh bắt đầu thu phí

### 14.1. Bối cảnh, dữ liệu và các quy tắc chung

Nhóm phát triển đang chuẩn bị phát hành Kiểm Kê Nhanh trên Android/Google Play và iOS/App Store. Sản phẩm có ba ý định kinh doanh:

1. Gói **Pro** mở thêm chức năng xuất báo cáo trong ứng dụng, bán theo tháng.
2. Gói **100 lượt OCR** dùng để đọc ảnh hóa đơn/tài liệu trong ứng dụng.
3. Đơn hàng **giấy in tem nhãn** giao tới kho.

Backend có `AppAccount`, `PurchaseVerification`, `Entitlement`, `CreditLedger` và `Order`. Số lần callback, ngày giờ và trạng thái đều là **dữ kiện giả định của bài học**, không phải chu kỳ tính tiền thật từ Store.

**Quy tắc áp dụng toàn bài:**

- Một store transaction có **ID/key duy nhất**; retry cùng transaction không được grant hai lần.
- Store callback `PURCHASED` hoặc StoreKit `.verified` vẫn cần bước backend/business verification để cấp entitlement account-scoped.
- `PENDING` không grant.
- Refund/revoke phải được áp dụng khi verified provider state thực sự có hiệu lực.
- Một giao dịch do A bắt đầu không được cấp cho B chỉ vì B đăng nhập lúc callback đến.
- Đối với hàng vật lý, order `PAID` chỉ được xác nhận từ server PSP webhook/status, không tin cờ `success=true` trong deep link.
- Mỗi nhánh A–F **độc lập**, không cộng số dư hoặc trạng thái giữa các nhánh.

### 14.2. Nhánh A — Chọn đúng rail cho sáu nhu cầu

Nhân viên đề xuất sáu nút trong ứng dụng, đều chạy trên hai storefront:

| Mã nhu cầu | Mô tả |
|---|---|
| A1 | Mở quyền xuất báo cáo nâng cao trong app trong 1 tháng |
| A2 | Mua thêm 100 lượt OCR xử lý ảnh ngay trong app |
| A3 | Mở khóa biểu đồ thống kê mãi mãi |
| A4 | Mua 2 cuộn giấy in tem nhãn và giao đến kho |
| A5 | Đặt xe vận chuyển hàng thật từ kho A tới kho B |
| A6 | Mở màn xem tồn kho miễn phí, không mua gì |

Câu hỏi:

1. Có bao nhiêu nhu cầu là **digital paid features/consumables/subscriptions**?
2. Có bao nhiêu nhu cầu là **hàng hóa/dịch vụ vật lý ngoài app**?
3. Có bao nhiêu nhu cầu **không cần payment SDK**?
4. A1/A2/A3 phù hợp với loại sản phẩm entitlement nào?
5. Với A4/A5, vì sao không nên dùng StoreKit IAP/Play Billing chỉ vì người dùng đang ở mobile app?
6. Nếu app phát hành tại thị trường có chương trình thanh toán thay thế, có được tự bỏ qua điều khoản/chứng nhận và mở web checkout cho A1 không?

### 14.3. Nhánh B — Mười bốn lần callback, bốn token

Một Android tester có **số dư OCR ban đầu là 20 credits**, đến từ các giao dịch hợp lệ **khác**. Trong đợt test mới, hệ thống quan sát **14 callbacks**, chia thành bốn purchase tokens:

| Token | SKU | Số callback | Store-backed state cuối | Ledger trong phạm vi đợt test |
|---|---|---:|---|---|
| T1 | OCR_100 | 4 | VERIFIED PURCHASED | Chưa grant, cần +100 một lần |
| T2 | OCR_100 | 3 | PENDING | Chưa grant |
| T3 | OCR_100 | 2 | VERIFIED PURCHASED | Chưa grant, cần +100 một lần |
| T4 | OCR_100 | 5 | VERIFIED REVOKED/REFUNDED | Refund của T4 đã được đối soát và điều chỉnh **trước khi đợt test bắt đầu**, không có grant/adjustment mới trong đợt này |

Các callbacks trong mỗi token có **cùng token và cùng store-backed trạng thái cuối**, không có token mới khác. T1 và T3 là **hai giao dịch mua thật khác nhau**; T2 đang chờ, T4 đã bị thu hồi. Backend dùng unique `(store,environment,purchaseToken)` và grant ledger atomic.

Câu hỏi:

1. Có bao nhiêu **unique purchase tokens**?
2. Có bao nhiêu **callback occurrences lặp** vượt quá số unique tokens?
3. Có bao nhiêu token được grant **credits mới trong đợt test**?
4. Tổng số credits phải cộng mới là bao nhiêu?
5. Số dư cuối của đợt test là bao nhiêu credits?
6. Có được `consume/acknowledge` T2 đang PENDING hoặc cấp credits trước verify không?
7. Nếu callback T1 đến từ app rồi RTDN phát lại T1, idempotency cần đặt ở đâu?

### 14.4. Nhánh C — Đã hủy gia hạn nhưng còn quyền, rồi refund

Nhánh này có **hai tình huống C1 và C2 độc lập**, không nối chúng thành cùng một lịch sử:

**C1 — Subscription lifecycle bình thường:**

```text
2026-12-01 00:00 UTC: Purchase Pro monthly ACTIVE.
Provider verified current paid period end:
    2027-01-01 00:00 UTC.

2026-12-15 12:00 UTC: User turns OFF auto-renew.
No refund or revoke in this scenario.

2027-01-01 00:00 UTC: Renewal payment has a problem.
Provider verifies GRACE until
    2027-01-04 00:00 UTC (exclusive).

2027-01-04 00:00 UTC: Provider reports ON_HOLD.
```

**C2 — Refund riêng:** Trên một subscription khác, kỳ đã trả tiền ban đầu cũng có expiry `2027-01-01 00:00 UTC`, nhưng store xác nhận **REVOKED do refund có hiệu lực lúc `2026-12-20 09:00 UTC`**. Không có gia hạn/grace trong C2.

Câu hỏi:

1. C1: Ngay sau khi tắt auto-renew lúc 15/12, user còn Pro không? Vì sao?
2. C1: Lúc 02/01 12:00 UTC, verified GRACE còn hiệu lực; app nên dùng trạng thái nào?
3. C1: Lúc 04/01 12:00 UTC, provider ON_HOLD; còn cấp Pro không?
4. C2: Tại 20/12 12:00 UTC, có giữ Pro vì paid expiry đến 01/01 không?
5. Vì sao không thể tự tính subscription expiry bằng `Date.now + 30*24h`?
6. Nếu một callback ACTIVE cũ đến sau một callback REFUND đã xác minh, app có được chuyển lại ACTIVE không?

### 14.5. Nhánh D — Giao dịch pending của A, callback đến dưới B

```text
10:00 Account A/G11 starts purchase Pro monthly.
10:01 Store returns PENDING; app records intent owned by A.
10:02 A logs out, B/G12 logs in.
10:10 Store reports purchase success (verified candidate).
10:11 Backend detects transaction not yet linked to B.
10:20 A logs in again as A/G13.
```

Giả định server có thể xác minh transaction với Store và xác nhận giao dịch không bị hoàn tiền, nhưng attribution đến A vẫn cần kiểm tra đúng contract.

Câu hỏi:

1. Lúc 10:01 có được cấp Pro cho A không?
2. Lúc 10:10 callback có được cấp Pro cho B không?
3. Có nên `finish/acknowledge` ngay khi app chưa biết giao dịch thuộc đúng app account nào hoặc chưa fulfillment không?
4. A/G13 đăng nhập lại: làm thế nào để khôi phục giao dịch mà không yêu cầu mua lại?
5. Nếu token đã liên kết hợp lệ với A, B muốn dùng Pro cần quy trình gì?
6. Nếu app bị kill giữa store success và backend verification, recovery bắt đầu ở đâu?

### 14.6. Nhánh E — PSP nhận tiền, ứng dụng mất kết nối

Khách hàng A đặt **một đơn hàng giấy in tem nhãn** có orderId `O-900`. Merchant backend tạo payment intent cho **đúng 1 đơn**, amount do backend quản lý. PSP gửi **3 webhook callbacks lặp cho cùng payment intent**; callback đầu báo PAID hợp lệ, hai callback sau là retry. App **đã bị OS đóng** sau khi chuyển sang ngân hàng, và khi user mở lại deep link chứa `success=true`.

Giả định sản phẩm chỉ được gửi hàng khi backend đã verify được PSP payment intent **đúng amount/currency/orderID**.

Câu hỏi:

1. Có bao nhiêu **logical payment intents/orders**?
2. Có bao nhiêu webhook callback occurrences trùng?
3. Có bao nhiêu lần chuyển order `O-900` từ PAYMENT_PENDING sang PAID?
4. Deep link `success=true` có đủ để ship hàng không?
5. Khi app mở lại, cần khôi phục trạng thái từ đâu?
6. Nếu PSP callback báo refund sau khi hàng đã được đóng gói, entitlement Pro có bị ảnh hưởng không?

### 14.7. Nhánh F — Ledger OCR: mua, dùng, retry

Một ca **độc lập với nhánh B** có số dư OCR ban đầu **40 credits**. Server xác minh:

```text
T-600: purchase OCR_100 -> +100 credits
T-601: purchase OCR_100 -> +100 credits
T-600: same purchase token retried 3 more times -> +0

OCR operation U-77: spend 30 credits -> -30
U-77: duplicate retry of same operation ID -> 0 more

OCR operation U-78: spend 25 credits -> -25
No refund/revoke in this branch.
```

Câu hỏi:

1. Có bao nhiêu **unique credit purchase transactions**?
2. Tổng credits nạp mới từ hai giao dịch là bao nhiêu?
3. Tổng credits tiêu hao hợp lệ là bao nhiêu?
4. Số dư cuối là bao nhiêu?
5. Nếu API `grantCredits(T-600)` được gọi bốn lần, tại sao chỉ có một ledger grant?
6. Để tránh race hai lượt OCR cùng trừ số dư, cần đặt điều kiện nào trong DB?
7. Nếu sau đó T-600 bị refund, có được xóa tất cả các OCR jobs đã hoàn tất để “hoàn tác” không?

### 14.8. Sản phẩm cần nộp

Nhóm học viên viết thiết kế gồm:

1. **Bảng quyết định phương thức thanh toán** theo digital/physical và storefront.
2. Mapping **store product → capability** cho Pro, charts, OCR credits.
3. Sơ đồ Play Billing có `PENDING/PURCHASED`, backend verify và acknowledge/consume.
4. Sơ đồ StoreKit 2 có `purchase()`, `Transaction.updates`, `currentEntitlements`, restore và finish.
5. Data model backend có transaction uniqueness, entitlement, ledger, webhook inbox, trạng thái refund.
6. Luồng PSP orderId/payment intent/signed webhook cho giấy in vật lý.
7. Chính sách account A/B, khôi phục sau process death và entitlement offline.
8. Đáp án có phép tính cho nhánh B, E, F và nêu rõ C1/C2 độc lập.
9. **Ba unit tests, ba integration tests, tám sandbox/device tests**, tối thiểu có một pending, một refund, một duplicate purchase token, một account switch và một network timeout sau backend grant.

## 15. Đáp án và hướng dẫn tự đối chiếu

### 15.1. Nhánh A — Phân loại sáu nhu cầu

```text
A1 Pro monthly feature      -> digital subscription
A2 OCR 100 credits          -> digital consumable
A3 Advanced charts forever  -> digital non-consumable
A4 Label paper shipped      -> physical goods
A5 Physical transport       -> physical service
A6 Free inventory viewer    -> no payment

Digital paid needs = 3
Physical goods/services = 2
No payment = 1
Total = 3 + 2 + 1 = 6.
```

Đối với A1/A2/A3 trên hai storefront, cần xem **Play Billing/App Store IAP** và ngoại lệ hợp pháp của chính sách mới nhất; **không tự dùng external PSP để thu mọi hàng số**. Với A4/A5, chọn thanh toán hàng/dịch vụ thực tế qua cơ chế được phép (PSP, Apple Pay/Google Pay phù hợp, v.v.), không nhầm entitlement số với đơn hàng giao nhận.

Nếu storefront có **chương trình thanh toán thay thế hoặc quyền external purchase link**, developer vẫn phải **đáp ứng điều kiện vùng, đăng ký/entitlement, báo cáo và terms của chương trình**. Không chỉ thấy chương trình tồn tại rồi tự bật nút web checkout cho mọi user.

### 15.2. Nhánh B — 14 callbacks, 4 token, cộng 200 credits

```text
Callbacks:
    T1 = 4
    T2 = 3
    T3 = 2
    T4 = 5
    TOTAL = 4 + 3 + 2 + 5 = 14

Unique tokens = 4
Repeated callback occurrences = 14 - 4 = 10

New legitimate grants:
    T1 VERIFIED PURCHASED -> +100 once
    T2 PENDING            -> +0
    T3 VERIFIED PURCHASED -> +100 once
    T4 REVOKED            -> +0 (refund handled before test)

New credits = 100 + 100 = 200
Initial balance from unrelated credits = 20
Final balance = 20 + 200 = 220
```

**Không consume/acknowledge T2 PENDING** như một giao dịch đã giao hàng; chờ provider chuyển sang `PURCHASED` và thực hiện verification/fulfillment trước. Với T1/T3, backend dùng **unique purchase token + grant ledger trong transaction**, nên callback/RTDN lặp không tăng credits. Vì T4 refund đã được điều chỉnh **trước đợt test**, không trừ tiếp T4 một lần nữa.

Điểm quan trọng: “10 callbacks lặp” **không đồng nghĩa có 10 giao dịch gian lận**; có thể chỉ là delivery retries. Đơn vị tính credits là **verified logical purchase**, không phải số callbacks.

### 15.3. Nhánh C — C1 và C2 không cộng chung lịch sử

**C1:**

| Thời điểm | Thông tin store-backed | Quyền Pro theo policy |
|---|---|---|
| 15/12/2026 sau khi tắt auto-renew | Paid period còn đến 01/01/2027, không refund | **ACTIVE**, chưa mất quyền ngay |
| 02/01/2027 12:00 UTC | Verified GRACE còn hiệu lực đến 04/01/2027 00:00 UTC (exclusive) | **GRACE**, vẫn cấp theo chính sách provider |
| 04/01/2027 12:00 UTC | Provider ON_HOLD | **Không cấp Pro** khi trạng thái hold không có quyền |

**C2:** Store xác nhận refund/revocation có hiệu lực **20/12/2026 09:00 UTC**, nên tại **20/12 12:00 UTC** entitlement **REVOKED**, dù kỳ ghi trên sản phẩm ban đầu hết hạn **01/01/2027**. Không trộn C2 với C1 hoặc tự xem C2 có grace period như C1.

Không tính expiry bằng `Date.now + 30*24h` vì **mỗi kỳ tháng có độ dài khác nhau**, Store quyết định chu kỳ, trial, grace và đổi gói. Một callback ACTIVE cũ đến sau REFUND không được làm quyền sống lại; cần reconcile provider current state/transaction lineage.

### 15.4. Nhánh D — Purchase pending đến muộn không thuộc B

- **10:01:** A/G11 có `PENDING` → chưa grant Pro.
- **10:10:** Purchase candidate hoàn thành lúc B/G12 active → **không tự grant B**.
- Chưa có durable fulfillment/account attribution → **không coi callback là đã hoàn tất giao quyền** hoặc tự finish/acknowledge sai. Cần tuân deadlines/chi tiết store và xử lý trạng thái cần xác minh đúng.
- **10:20:** A/G13 đăng nhập, app có thể query current transactions/purchases, backend verify proof, kiểm attribution và **grant cho đúng A** nếu đủ điều kiện; không bắt mua lần nữa vì đã có giao dịch.
- B muốn sử dụng quyền của A cần một **transfer/sharing policy được phép và xác thực riêng**, không dùng token A để tự claim.
- Nếu app bị kill, recovery bắt đầu bằng **Store transactions/purchases + backend verification/entitlement ledger**, không trông chờ ViewModel RAM.

Lưu ý: account A/G13 là **phiên mới** nên phải xác thực quyền với backend, nhưng **không đồng nghĩa mất quyền sở hữu giao dịch** đã được liên kết với account A. Tách session epoch khỏi account entitlement.

### 15.5. Nhánh E — Ba webhook không phải ba lần thanh toán

```text
Logical merchant order = O-900 = 1
Logical PSP payment intent = 1
Webhook callback attempts = 3
Duplicate callback occurrences = 3 - 1 = 2
Successful order PAID transition = 1
```

Sau callback hợp lệ đầu tiên, order chuyển sang PAID **một lần trong backend transaction**. Các retries cùng payment intent không ship hai lần hoặc tạo order mới. `success=true` trong deep link chỉ là tín hiệu **UI trở về**, không đủ để giao giấy in: phải kiểm PSP-signed webhook/status, đúng merchant/order/amount/currency và authorization.

Khi app mở lại, tải **order O-900 từ merchant backend**, không tạo payment intent thứ hai vì app trước đó bị kill. Một refund của **đơn giấy in vật lý** ảnh hưởng order/fulfillment/đền bù theo PSP policy, **không thu hồi Pro entitlement** vì đây là hai product/payment rails khác nhau.

### 15.6. Nhánh F — Ledger có hai grant và hai spend operations

```text
Starting OCR credits = 40

T-600 = +100
T-601 = +100
T-600 retried three additional times = +0

Total new credits = +200
U-77 spend 30 = -30
U-77 duplicate retry = 0 more
U-78 spend 25 = -25

Total legitimate spend = 30 + 25 = 55
Final balance = 40 + 200 - 55 = 185

Distinct purchase transactions = 2
Distinct spend operations = 2
```

Backend unique `(store,environment,transactionID)` cho grant và unique `(account,spendOperationID)` cho spend. Mỗi spend phải kiểm **balance >= cost** trong DB transaction/concurrency control và ghi ledger delta/balance atomically để hai requests đồng thời không tiêu quá số dư. Retry U-77 không được trừ thêm 30.

Nếu T-600 sau này refund, cần **một adjustment/repayment policy** dựa trên provider state và audit ledger, không tự xóa mọi kết quả OCR jobs đã hoàn tất hoặc âm thầm giả như chưa sử dụng.

### 15.7. Tự kiểm tra các ý dễ nhầm

1. Google Play `launchBillingFlow() == OK` có nghĩa user đã trả tiền chưa? **Chưa**.
2. `Purchase.PENDING` có được grant consumable? **Không**.
3. StoreKit `.verified` đủ để bind transaction từ A sang B? **Không**.
4. `Transaction.currentEntitlements` có trả tất cả consumables đã finish để cộng lại? **Không**.
5. Tắt auto-renew có làm Pro hết ngay trong kỳ đã trả tiền? **Không mặc định**.
6. Play `consume` giống Apple `finish()` không? **Không**: semantics khác.
7. Webhook mất ACK nhưng server đã grant một lần thì retry có cộng lại không? **Không**.
8. Google/Apple purchase trên một platform có tự “restore” bằng SDK của platform khác không? **Không**; cần backend entitlement chia sẻ theo policy.
9. Apple Pay/Google Pay có tự thay digital IAP của app trên store không? **Không mặc định**.
10. Đã có Store transaction/PSP payment record thì app phải làm gì sau reinstall? **Reconcile trạng thái từ store/backend**, không bắt user mua lại nếu có quyền hợp lệ.

### 15.8. Bộ bài test tối thiểu nên nộp

**Unit tests:**

1. `PENDING` → Wait, `PURCHASED+VERIFIED` → Grant candidate, `REFUNDED` → no new grant.
2. Same transaction token repeated → unique grant/ledger.
3. Account A purchase proof presented under B → reject until authorized transfer.

**Integration tests:**

1. Play client callback, RTDN và retries cùng token đua nhau, DB grant một lần.
2. iOS Ask to Buy hoàn tất khi B active, transaction không bị bind sai.
3. PSP order paid webhook retry + app killed, order PAID một lần và hàng giao tối đa theo fulfillment policy.

**Sandbox/device tests:**

1. Android Play license tester mua/cancel one-time non-consumable.
2. Android pending purchase rồi hoàn tất sau khi app không chạy.
3. Android subscription grace/hold/revoke với RTDN/API state.
4. iOS StoreKit sandbox/TestFlight Ask to Buy pending/approved.
5. iOS restore non-consumable sau reinstall, đúng account.
6. iOS subscription renewal/refund qua App Store Server Notifications V2.
7. Multi-device Android+iOS cùng app account, server entitlement consistent.
8. Offline/process death giữa store success, backend grant và acknowledgement/finish.

## 16. Anti-patterns và cách sửa

| Sai lầm | Rủi ro | Cách thay thế |
|---|---|---|
| Bán hàng số qua web checkout mà không kiểm store policy | App review/release/payment compliance risk | Xác định loại sản phẩm + storefront + chương trình |
| Dùng StoreKit/Play Billing cho giấy in giao đến kho | Sai bản chất hàng/dịch vụ vật lý | PSP/payment flow phù hợp chính sách |
| Coi Apple Pay/Google Pay là StoreKit/Play Billing | Sai chứng cứ entitlement | Tách PSP orders và digital store purchases |
| Hardcode giá trong paywall | Giá/tiền tệ khác checkout | Lấy store product/offer display price |
| Giấu giá sau trial và điều kiện gia hạn | Không minh bạch thuê bao | Hiển thị terms đúng store metadata |
| Product query rỗng → tự grant Pro | Cấp quyền khi chưa mua | UI unavailable, kiểm cấu hình |
| Cache ProductDetails rất lâu | Offer token/eligibility lỗi thời | Refresh khi cần mở billing flow |
| Play `launchBillingFlow()` trả OK → `isPremium=true` | Mới mở sheet, chưa thu tiền | Chờ PURCHASED + backend verification |
| Cấp credits cho Play `PENDING` | User chưa hoàn tất mua | Chờ PURCHASED |
| StoreKit `.pending` → finish/grant | Ask to Buy chưa chấp thuận | Lắng nghe Transaction.updates |
| StoreKit `.unverified` được coi là paid | Dữ liệu giao dịch không qua verification | Không grant; báo lỗi/đối soát |
| Client gửi `paid=true` cho backend | Có thể sửa request | Verify token/JWS với store |
| Nhúng Developer API/PSP secret vào APK/IPA | Lộ bí mật tài khoản merchant | Chỉ backend lưu secrets |
| Cho Store callback hiện tại tự bind với current app account | A mua, B login rồi B được quyền | Account-scoped purchase attribution |
| Dùng purchase token như mật khẩu đăng nhập | Replay/chiếm quyền | Authentication riêng; token chỉ là proof candidate |
| Dùng Set RAM để dedup grants | Process restart cấp lại | DB unique + atomic ledger |
| Webhook client/store đều grant độc lập | Double credits | Một entitlement service có idempotency |
| Một consumable callback +100 mỗi lần | 3 retries → +300 sai | Unique verified transaction + ledger once |
| Play consume trước khi fulfillment bền vững | Giao dịch bị consume, credits có thể mất | Verify, durable grant rồi consume theo contract |
| Không acknowledge Play sau grant | Purchase xử lý không hoàn tất với store | Durable acknowledge/consume workflow |
| Coi Apple `finish()` giống Play consume | Sai semantics | Tách platform-specific fulfillment |
| `Transaction.currentEntitlements` dùng để cộng lại consumables | Khôi phục sai số dư | Server consumable ledger |
| Không nghe `Transaction.updates` | Mất Ask to Buy/renewal callbacks khi app chạy | App-level transaction observer |
| Chỉ xử lý purchase trong nút mua | App bị kill/duyệt ngoài app thì mất | Query purchases + server notifications |
| Backend grant xong response mất → user mua lần nữa | Trùng chi phí/complaint | Entitlement reconciliation |
| Refund webhook đến trước old PURCHASED → bật lại Pro | Revoked state bị rollback | Verify current store state/version |
| Tắt auto-renew → revoke ngay | Người dùng mất kỳ đã trả phí | Provider-backed effectiveUntil |
| Lấy `Date.now + 30 days` làm subscription expiry | Sai kỳ/trial/grace/upgrades | Store expiry/status authority |
| `isPremium` lưu SharedPreferences/UserDefaults làm source of truth | Dễ giả, không cross-device | Server entitlement + bounded offline cache |
| Mua A, gọi restore ở B rồi tự chuyển license | Chuyển quyền trái policy | Binding/transfer flow rõ và authorized |
| Xóa app/account thì nghĩ subscription tự hủy | Phát sinh phí ngoài dự kiến | Hướng dẫn quản lý ở store |
| Offline có cache ACTIVE mãi mãi | Refund rồi vẫn Pro vô hạn | Expiry/lastVerified/policy |
| Offline hết cache thì xóa mọi form | Mất dữ liệu người dùng | Giữ nháp; khóa capability phù hợp |
| Webhook chỉ Base64 decode JWS, bỏ signature | Có thể nhận sự kiện giả | Verify JWS/trust/bundle/environment |
| Không kiểm sandbox/production | Test purchase thành paid entitlement thật | Store environment key/check |
| Không kiểm app package/bundle/product ID | Proof từ app khác được grant | Validate provider-app identity |
| Dùng cùng unique key cho renewals khác nhau | Lỡ quyền gia hạn | Subscription lineage + per-period transaction |
| Refund credits đã dùng bằng xóa OCR history | Mất audit/nghiệp vụ | Adjustment ledger + support policy |
| PSP deep link `success=true` → ship | Link có thể giả hoặc callback đến muộn | Signed PSP webhook/status |
| Client tự quyết định amount/currency order | Giá bị sửa | Merchant backend authoritative pricing |
| PSP webhook duplicate → tạo 2 lệnh giao hàng | Double fulfillment | Order state/idempotent fulfillment |
| Lưu thẻ/CVV trong app local | Rủi ro bảo mật nghiêm trọng | Hosted UI/tokenization/PSP SDK |
| Log full purchase token/JWS và account email | Rò quyền/PII | Redact, retention, secure logs |
| Không có Restore/Manage Subscription | Người mua không lấy lại quyền hoặc hủy được | UX quản lý/khôi phục rõ |
| Tin app chạy background đúng lúc renew | Entitlement stale/mất cập nhật | Backend notifications/API reconciliation |
| Không test account switch | B có thể nhận purchase A | Owner scope/epoch guard |
| Không test refund/revoke | Pro vẫn active sau hoàn tiền | Sandbox server notification tests |
| Không kiểm accessibility/locale | Giá sai/trial không đọc được | TalkBack/VoiceOver + store localization |

### 16.1. Sáu phân biệt cần thuộc

1. **Purchase sheet started ≠ purchase paid.**
2. **Purchase verified ≠ entitlement granted đúng app account** nếu chưa hoàn tất business checks.
3. **Acknowledge/consume/finish ≠ refund/revoke** và semantics khác nhau giữa stores.
4. **Auto-renew off ≠ quyền dùng hết ngay.**
5. **Webhook accepted ≠ người dùng đã được cấp quyền**, nếu DB fulfillment chưa commit.
6. **Digital Store purchase ≠ merchant order physical goods**.

## 17. Checklist triển khai và phát hành

### 17.1. Product/policy

1. [ ] Xác định có cần bán/mua trong app hay không.
2. [ ] Phân loại digital consumable/non-consumable/subscription và physical goods/services.
3. [ ] Kiểm Google Play Payments Policy theo app distribution/storefront.
4. [ ] Kiểm App Review Guidelines 3.1 và các quyền/thị trường external payment tương ứng.
5. [ ] Không lấy ngoại lệ ở một khu vực làm quy tắc toàn cầu.
6. [ ] Ghi rõ product catalog IDs, capability và mapping backend có version.
7. [ ] Kiểm trial/offer eligibility, pricing phases, currency và điều khoản người dùng.

### 17.2. Android

8. [ ] Billing Library version phù hợp chính sách/target SDK hiện tại.
9. [ ] Khởi tạo BillingClient một lần theo owner phù hợp, pending purchases/reconnection đúng API.
10. [ ] Query ProductDetails/eligible offers, xử lý product không khả dụng.
11. [ ] Không hardcode offer token/price; launch flow trên main thread.
12. [ ] Phân biệt `USER_CANCELED`, `PENDING`, `PURCHASED`.
13. [ ] Verify purchase với Google Play Developer API qua backend.
14. [ ] Có `queryPurchasesAsync` và RTDN/server reconciliation.
15. [ ] Non-consumable/initial subscription acknowledge đúng; consumable consume đúng sau grant.
16. [ ] Không retry 403/invalid product vô hạn; xử lý disconnect theo library version.

### 17.3. iOS

17. [ ] App Store Connect product types/IDs/availability phù hợp bundle ID.
18. [ ] `Product.products(for:)`, `displayPrice` và terms từ StoreKit.
19. [ ] `product.purchase()` phân biệt success, pending và userCancelled.
20. [ ] Chỉ xử lý `VerificationResult.verified` và xác minh backend khi cần.
21. [ ] App-level `Transaction.updates` listener, không mất pending approvals.
22. [ ] Khôi phục quyền từ `currentEntitlements` và những sources thích hợp.
23. [ ] Consumables có ledger riêng, không tự grant lại từ currentEntitlements.
24. [ ] `AppStore.sync()` dùng đúng ý định của người dùng.
25. [ ] `finish()` sau durable processing, có recovery khi callback trùng.
26. [ ] Apple Server Notifications V2/JWS verified, không tin payload chỉ decode.

### 17.4. Backend và subscription

27. [ ] Giao dịch xác minh đúng store/environment/package/bundle/product.
28. [ ] Account attribution/transfer policy rõ, không grant sai khi logout/login.
29. [ ] Unique purchase/transaction key có store và environment scope.
30. [ ] Grant consumable ledger atomically, spend có idempotency và balance checks.
31. [ ] Retry verification/ack/finish không cấp quyền trùng.
32. [ ] Xử lý cancellation, grace, on hold, expiry và refund đúng provider state.
33. [ ] Subscription lineage, plan upgrade/downgrade và renewal không double grant.
34. [ ] Server notifications/webhooks verified, idempotent, chịu sai thứ tự.
35. [ ] Có entitlement endpoint để app query khi install/relaunch/đổi thiết bị.
36. [ ] Offline entitlement cache có policy rõ, không sống vĩnh viễn.
37. [ ] Refund/credit adjustment có audit, không tự xóa dữ liệu nghiệp vụ.

### 17.5. Hàng vật lý và vận hành

38. [ ] Order amount/currency do merchant backend tính và kiểm.
39. [ ] PSP payment intent/tokenization, không lưu PAN/CVV.
40. [ ] PSP webhook signature/status verification, no trust in deep link `success=true`.
41. [ ] Một order không ship hai lần do webhook retry.
42. [ ] Hỗ trợ refund/chargeback/tax/invoice theo thị trường.
43. [ ] Không trộn trạng thái merchant order PAID với Pro entitlement.
44. [ ] Có customer support flow an toàn, không yêu cầu người dùng gửi token/thẻ.
45. [ ] Secrets server-side và rotation/least privilege.
46. [ ] Xử lý dữ liệu cá nhân và retention theo policy.

### 17.6. Kiểm thử và release

47. [ ] Unit tests: pending, refund, account mismatch, duplicate grant.
48. [ ] Integration tests: client+webhook retries, DB crash, idempotent balance.
49. [ ] Play license tester/internal testing: purchases/subscriptions/renewals/pending.
50. [ ] StoreKit local configuration + Apple sandbox/TestFlight: purchases, Ask to Buy, restore.
51. [ ] Test refund/revoke/server notifications ở cả hai stores.
52. [ ] Test app kill, offline, return từ store/bank app, multiple devices và account switch.
53. [ ] Test pricing/terms/restore/manage flows trên các locale/thiết bị.
54. [ ] Test TalkBack/VoiceOver/Dynamic Type và offline support messages.
55. [ ] Rà soát chính sách cửa hàng, SDK release notes và payment security trước submit.
56. [ ] Theo dõi production: failed verification, pending duration, ack backlog, refund, double charge, entitlement mismatch, không log secret.

## 18. Tài liệu tham khảo và điểm kiểm tra theo phiên bản

Những trang dưới đây là **đầu mối tài liệu chính thức**. Chính sách store, hướng dẫn thanh toán thay thế, điều kiện đủ của từng chương trình và thư viện có thể thay đổi sau khi bài được viết. Khi phát hành, đọc phiên bản mới nhất cho **quốc gia/storefront, kênh phân phối và SDK thực tế**, không lấy ví dụ học tập làm một cam kết compliance.

| Nội dung | Nguồn |
|---|---|
| Quy định thanh toán Google Play | [Google Play Payments Policy](https://support.google.com/googleplay/android-developer/answer/9858738) |
| Tích hợp BillingClient, ProductDetails, purchase/ack/consume | [Google Play Billing — Integrate](https://developer.android.com/google/play/billing/integrate) |
| Quản lý subscription Google | [Google Play Billing — subscriptions](https://developer.android.com/google/play/billing/subscriptions) |
| Test Billing Library | [Google Play Billing — test](https://developer.android.com/google/play/billing/test) |
| App Store và các ngoại lệ thanh toán | [App Review Guidelines — Payments](https://developer.apple.com/app-store/review/guidelines/) |
| StoreKit 2 transactions, finish/updates | [StoreKit Transaction](https://developer.apple.com/documentation/storekit/transaction) |
| StoreKit currentEntitlements | [Transaction.currentEntitlements](https://developer.apple.com/documentation/storekit/transaction/currententitlements) |
| Product.purchase pending | [Product.PurchaseResult.pending](https://developer.apple.com/documentation/storekit/product/purchaseresult/pending) |
| Nhận và xác minh Apple server notifications | [App Store Server Notifications V2](https://developer.apple.com/documentation/appstoreservernotifications/receiving-app-store-server-notifications) |
| Cấu hình sandbox URL | [App Store Connect — server URLs](https://developer.apple.com/help/app-store-connect/configure-in-app-purchase-settings/enter-server-urls-for-app-store-server-notifications) |

Các mẫu mã cho Play Billing 8.x/StoreKit 2 và các API server chỉ minh họa **rộng về kiến trúc**. Một sản phẩm thật cần xác định bản Android Gradle dependency, Play Developer API permissions, phiên bản Kotlin/AndroidX, bundle ID/capabilities, iOS deployment target, StoreKit product configurations, App Store Server Library và PSP version; **không thể copy một tệp mẫu rồi tự động có checkout hợp lệ và sổ kế toán chính xác**.

## 19. Tổng kết

Việc tích hợp thanh toán **chỉ nên thực hiện khi sản phẩm thật sự cần thu phí**, và bước đầu là phân loại **hàng số trong app, dịch vụ/hàng thực tế ngoài app, hoặc quyền do tổ chức cấp**, đồng thời xem chính sách phân phối phù hợp. Google Play Billing và StoreKit 2 quản lý giao dịch cửa hàng cho các loại nội dung/tính năng chịu IAP; Apple Pay/Google Pay/PSP giải quyết các bài toán thanh toán khác khi được phép. Một nút “Mua” không được phép che giấu sự khác nhau đó.

Với sản phẩm số, **cửa hàng là nguồn xác minh giao dịch, backend là nơi quản lý quyền sử dụng theo app account**, còn app hiển thị trạng thái rõ cho người dùng. Phải phân biệt `PENDING` với `PURCHASED`, `verified` với `granted`, `cancel auto-renew` với `revoked`, `upload đã gửi` với `order đã thanh toán`. Một transaction được quan sát nhiều lần vẫn chỉ được **fulfill đúng một lần về mặt nghiệp vụ**, trong khi subscription có thể có nhiều kỳ thanh toán được nối bởi cùng quyền Pro.

**Điểm cần nhớ:** **Thanh toán thành công không tự đồng nghĩa app đã cấp quyền đúng người; callback lặp không được cộng tiền/lượt nhiều lần; và hủy gia hạn không tự đồng nghĩa mất quyền ngay.** Xác minh ở phía tin cậy, dùng idempotency/entitlement ledger, phục hồi sau lỗi, tôn trọng quy tắc cửa hàng và kiểm thử cả refund, offline, account switch trước khi phát hành.









