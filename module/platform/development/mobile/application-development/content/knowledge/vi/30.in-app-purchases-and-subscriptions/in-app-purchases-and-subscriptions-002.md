# Xử lý luồng mua đang chờ, bị hủy hoặc hoàn tất mà không cấp quyền chỉ dựa vào phản hồi giao diện

Ứng dụng **FieldNotes** cho kỹ thuật viên ghi phiếu offline trên Android và iOS. Gói **FieldNotes Pro** mở tính năng xuất báo cáo nâng cao và đồng bộ nhiều thiết bị. Một người dùng nhấn **Mua Pro**, cửa sổ Google Play hoặc App Store đóng lại và ứng dụng nhận callback. Nếu client coi “cửa sổ đã đóng”, “mã phản hồi OK” hoặc “màn hình thanh toán hiện dấu tích” là bằng chứng đủ để mở Pro, ứng dụng có thể cấp quyền sai cho giao dịch **đang chờ**, **bị hủy**, **không xác minh được**, **đã được hoàn tiền** hoặc **thuộc tài khoản khác**.

**Luận điểm cốt lõi:** **phản hồi giao diện và purchase callback là tín hiệu để kiểm tra**, không phải một bản ghi quyền sử dụng cuối cùng. Quyền Pro phải xuất phát từ một **giao dịch được cửa hàng xác thực**, **đúng sản phẩm**, **đúng ứng dụng và người hưởng quyền**, còn hiệu lực theo quy tắc sản phẩm, được xử lý **idempotent** và được đối soát khi offline/restart/renewal/refund.

Bài thuộc chương **Mua hàng và thuê bao** trong module **MOBILE_APPLICATION_DEVELOPMENT**, hướng tới thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK native, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, công việc nền và lựa chọn đa nền tảng. Ví dụ dùng Google Play Billing trên Android và **StoreKit 2** trên iOS, đồng thời giới thiệu server Google Play Developer API, App Store Server API và server notifications. Mọi ID, giá, thời gian trong bài tập đều là dữ liệu giả định để học; không phải các mức giá niêm yết thật.

**Lưu ý phiên bản:** cửa hàng, chính sách thanh toán, Billing Library, StoreKit và server API có thể thay đổi theo thời gian. Mã mẫu mô tả contract và điểm kiểm soát; trước phát hành cần đối chiếu **SDK/target OS/store policies đang áp dụng**. Khi một callback của SDK chưa được kiểm qua compiler và thiết bị thử nghiệm, không xem bản mẫu là code production đã xác thực.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **kết quả mở màn hình mua**, **trạng thái giao dịch của store**, **trạng thái xác minh server** và **quyền sử dụng (entitlement)**.
2. Giải thích vì sao **OK / success UI / userCancelled / pending** không thể thay việc kiểm tra giao dịch thực và lịch sử quyền sử dụng.
3. Vẽ state machine cho **Idle, Purchasing, Pending, VerificationNeeded, Active, Failed, Cancelled, Expired, Revoked**, không gộp chúng thành một boolean.
4. Tích hợp **BillingClient** với product details/offer token, listener, **queryPurchasesAsync**, purchase token, acknowledgement và consumption ở mức phù hợp.
5. Không cấp quyền khi Google Play báo **PENDING**, và biết cách cập nhật trạng thái sau khi giao dịch được duyệt lúc app không chạy.
6. Phân biệt **USER_CANCELED**, network/service error, launchBillingFlow OK, purchase state PURCHASED và successful server verification trên Android.
7. Áp dụng **StoreKit 2 Product.purchase** với các kết quả **success**, **pending**, **userCancelled**, **unverified** và lỗi.
8. Dùng **Transaction.updates**, **Transaction.currentEntitlements**, verification và **finish** đúng thời điểm để không bỏ sót Ask to Buy hoặc giao dịch hoàn tất sau restart.
9. Thiết kế backend xác minh Google Play purchase token qua Developer API, và iOS signed transaction/JWS qua App Store server APIs.
10. Xử lý **subscription renewals, grace period, account hold, expiration, refund/revocation, cancel auto-renew** mà không tước/cấp quyền sai.
11. Dùng **transaction identity/idempotency** để tránh cấp Pro hai lần, ghi nhận quyền cho tài khoản sai hoặc phát quà nhiều lần từ retry.
12. Thiết kế **restore/reconcile** trên đa thiết bị, offline-first, app/account switch và store notifications đến muộn hoặc trùng.
13. Đặt **UX đúng trạng thái**: đang chờ, user tự hủy, cần xác minh, đã kích hoạt, mất quyền, khôi phục thất bại và nút hỗ trợ.
14. Thiết lập monitoring và test matrix cho callback mất, server outage, pending lâu, payment error, đổi gói, refund, reinstall và store sandbox.
15. Hoàn thành bài tập FieldNotes có dữ kiện và đáp án để phân biệt các bước **mua → xác minh → cấp quyền → acknowledge/finish**.

## 2. Vì sao không được cấp quyền chỉ từ phản hồi giao diện?

| Tín hiệu nhìn thấy | Nó xác nhận điều gì? | Nó **không** xác nhận điều gì? |
|---|---|---|
| User nhấn nút Mua | Có ý định thử mua | Không có giao dịch |
| Cửa sổ Billing/App Store mở | OS nhận yêu cầu hiển thị flow | Không thanh toán xong |
| **launchBillingFlow trả OK** | Play Billing chấp nhận bắt đầu UI flow | Không có quyền Pro |
| **onPurchasesUpdated được gọi** | SDK có thông tin/trạng thái cần xử lý | Không tự bảo đảm còn hiệu lực/đúng account |
| **Purchase state PENDING** | Giao dịch đang chờ hoàn tất | Không được cấp quyền |
| **StoreKit .pending** | Cần phê duyệt/thao tác bổ sung | Không phải verified purchase |
| **StoreKit .userCancelled** | Luồng mua đó bị user hủy theo SDK | Không có nghĩa quyền Pro cũ bị hủy |
| **StoreKit .success(.verified)** | StoreKit xác minh JWS trên thiết bị và có transaction | Cần kiểm product, account, expiry/revocation và backend policy |
| **Store API nhận request xác minh** | Backend đang điều tra transaction | Không tự chứng minh quyền hợp lệ |
| **Backend EntitlementActive** | Có bản ghi quyền được tạo theo store evidence và policy | Không tự chứng minh tiền chưa bao giờ được refund về sau |
| **Acknowledge/finish thành công** | Store được báo đã xử lý transaction | Không thay quyền đọc và dữ liệu nghiệp vụ |
| **User hủy tự gia hạn** | Dừng tự gia hạn theo thời điểm store quy định | Không đồng nghĩa mất quyền ngay lập tức |
| **Store push notification nhận được** | Có tín hiệu state có thể thay đổi | Không đủ để tính entitlement nếu chưa đối soát |

### 2.1. Một tình huống sai khó phát hiện

~~~text
T0 User mở paywall và chọn gói Pro.
T1 Google Play hiển thị thanh toán tại cửa hàng tiện lợi.
T2 Google Play trả PurchaseState.PENDING.
T3 UI client hiện "Hoàn thành!" vì cửa sổ thanh toán đóng.
T4 Client set isPro=true trong SharedPreferences.
T5 User chưa thanh toán; app đã mở Pro.
T6 Pending transaction bị hủy hoặc hết hạn.
T7 Người dùng vẫn có Pro offline vì boolean không được đối soát.
~~~

**Sai ở T3–T4:** Pending không phải Paid. Chỉ khi store cập nhật sang **PURCHASED**, transaction được xác minh và policy cấp quyền thành công mới mở Pro. Với iOS **Ask to Buy**, người giám hộ có thể duyệt sau nhiều giờ/ngày; StoreKit .pending cũng chưa cấp quyền.

### 2.2. Ngay cả trạng thái “success” cũng cần điều kiện

Một transaction có thể:
- thuộc **product khác** (ví dụ gói cơ bản thay vì Pro);
- thuộc **app/bundle/package khác** hoặc môi trường sandbox;
- đã **được cấp trước đó** theo transaction ID, nên không được cấp lặp quà;
- được mua bởi **store account** hiện tại nhưng app đang login **account khác**;
- đã **expired/revoked/refunded** ở thời điểm kiểm;
- chỉ cho quyền trong **khoảng thời gian cụ thể**, không phải vĩnh viễn;
- có chữ ký JWS/response lỗi hoặc chưa được server xác nhận.

Do đó “success” là thời điểm **bắt đầu xử lý bằng chứng giao dịch**, không phải nút chuyển toàn hệ thống sang Pro.

## 3. Tách ba state machines: UI, store transaction và entitlement

Một boolean duy nhất như **isSubscribed** không đủ mô tả ba đối tượng khác nhau.

### 3.1. UI flow state

~~~text
Idle
  -> LoadingProducts
    -> ReadyToPurchase
      -> PurchaseSheetOpen
        -> FlowCancelled
        -> FlowPending
        -> FlowFailed
        -> FlowReturnedTransaction
            -> WaitingForVerification
              -> Granted
              -> VerificationDelayed
              -> VerificationRejected
~~~

**FlowCancelled** chỉ mô tả phiên mua vừa được user hủy; nếu user đã có Pro từ lần trước, app vẫn có thể **EntitlementActive**. UI trở lại paywall không tự làm server revoke quyền.

### 3.2. Store purchase state

~~~text
Android Google Play:
  UNSPECIFIED_STATE / no purchase
  PENDING
  PURCHASED

Store API/server còn cho:
  invalid/cancelled/refunded/expired/renewed/held...
  qua purchase-token/subscription-state, event và thời điểm.

Apple StoreKit:
  purchase result: success(verified/unverified), pending,
                   userCancelled, throws(error)
  transaction/entitlement: expirationDate, revocationDate,
                           renewal information, signed data.
~~~

Không ép **Android PENDING** và **Apple .pending** vào một giả định timeline giống nhau. Cả hai yêu cầu **không cấp quyền ngay**, nhưng trạng thái có thể được hệ thống/cửa hàng hoàn tất sau khi người dùng đóng app.

### 3.3. Entitlement state được phục vụ bởi backend

| State domain | Ý nghĩa | UI/feature |
|---|---|---|
| **None** | Chưa có bằng chứng quyền | Khóa Pro, có paywall |
| **VerificationNeeded** | Có store evidence nhưng chưa xác thực xong | Không cấp mới; cho retry/restore |
| **PendingPayment** | Cửa hàng báo đang chờ | Không cấp quyền mới; nói rõ đang chờ |
| **Active** | Store evidence hợp lệ, trong kỳ hiệu lực | Pro được mở |
| **Grace** | Subscription payment issue nhưng policy/store vẫn cho quyền trong grace | Pro có thể tiếp tục theo policy |
| **BillingRetry / OnHold** | Không thu tiền thành công, cửa hàng tạm hạn chế theo rule | Không cấp mới; entitlement tùy verified store state |
| **Expired** | Đã qua thời gian hiệu lực và không có grace hợp lệ | Không truy cập chức năng Pro mới |
| **Revoked** | Store hoàn tiền/revoke hoặc fraud policy xác nhận | Ngừng quyền tương ứng |
| **UnknownOffline** | Không thể kiểm store/server mới | Dùng offline cache có giới hạn phù hợp, không cấp quyền mới từ UI |
| **AccountMismatch** | Giao dịch không thể gắn an toàn với app account | Không tự chuyển entitlement; hỗ trợ khôi phục |

### 3.4. Sơ đồ nguồn sự thật

~~~mermaid
flowchart TD
    USER["User chọn Mua / Khôi phục"] --> UI["Native Billing / StoreKit UI"]
    UI --> EVIDENCE["Store transaction evidence"]
    EVIDENCE --> VERIFY["Backend verification + product/account checks"]
    VERIFY --> DB["Durable entitlement ledger"]
    DB --> APP["App entitlement API / local cache"]
    DB --> ACK["Acknowledge / consume / finish policy"]
    STORE["Play RTDN / App Store Server Notifications"] --> RECON["Server reconcile with store API"]
    RECON --> DB
    APP --> FEATURES["Gate Pro features"]
~~~

**Không có cạnh UI → Gate Pro**. Tín hiệu UI không thể bỏ qua backend verification. Ứng dụng có thể trình bày **đang xác minh/không có mạng** nhưng không tạo entitlement mới bằng một boolean client tùy ý.

## 4. FieldNotes: mô hình sản phẩm và quyền sử dụng

Để học cách thiết kế, giả sử FieldNotes có:

| Product giả định | Platform representation | Entitlement |
|---|---|---|
| **Pro Monthly** | Google Play subscription / App Store auto-renewable subscription | Quyền Pro trong kỳ còn hiệu lực |
| **Pro Annual** | Subscription base plan/offer hoặc product trong cùng group theo store | Quyền Pro, thời gian hiệu lực theo store |
| **PDF Export Pack** | One-time consumable credits | Tăng credits đúng một lần cho mỗi transaction hợp lệ |
| **Offline Pro Unlock** | One-time non-consumable (nếu product policy cho phép) | Quyền vĩnh viễn trừ revocation/refund |
| **Free** | Không có store transaction | Quyền mặc định, không cần mua |

Các tên và ID trong bài tập là ví dụ học tập; sản phẩm thật phải được định nghĩa nhất quán trong Google Play Console và App Store Connect cùng điều khoản/loại sản phẩm phù hợp. **Không tự suy một App Store subscription là cùng SKU Google Play**, vì store identity, giá và trạng thái renewal khác nhau.

### 4.1. Phân biệt sản phẩm và entitlement

Một product **pro_monthly** và **pro_annual** có thể cấp **cùng entitlement PRO**, nhưng có **hai nguồn giao dịch/lifetime** khác nhau. Một user có thể mua trên Android rồi đăng nhập iPhone: nếu dịch vụ cho phép quyền truy cập account-based trên nhiều nền tảng theo store rules, backend có thể cho Pro trên iPhone bằng server entitlement, **không giả iOS có App Store transaction tương ứng**.

### 4.2. Consumable không phải subscription

**PDF Export Pack** có thể cấp 5 lượt xuất sau purchase đã verified. Nếu callback được xử lý hai lần, **không cấp 10 lượt**. Backend phải có khóa idempotency theo purchase token/transaction ID và **ledger credits**, khác với subscription chỉ kiểm thời hạn Active.

### 4.3. Mua không gắn nhầm user

Khi User A mở Billing UI nhưng logout rồi User B login trước callback, hệ thống không được gắn Pro cho B chỉ vì callback đến trong session B. Lưu **purchaseAttemptId, expectedAccount, product, platform** khi bắt đầu, rồi server xác thực account binding và store evidence; nếu không có bằng chứng đủ, trạng thái **NeedsAccountResolution** thay vì tự chuyển quyền.

### 4.4. Chính sách trial, offer và giá

Giá/chu kỳ/ưu đãi phải được hiển thị từ **ProductDetails / StoreKit Product** và eligibility hiện thời. Không hardcode giá nội địa, không suy trial luôn được dùng trên nhiều tài khoản mới, không coi lược đồ giá/thuế giữa Play và Apple như nhau. Quyền sản phẩm dựa vào **transaction đã xác minh**, không dựa vào UI người dùng thấy “Free trial”.

## 5. Một contract giao dịch end-to-end

~~~text
1. App tải danh mục sản phẩm từ store.
2. User chọn product/offer phù hợp.
3. App gọi UI mua native.
4. Store trả pending/cancel/error/transaction evidence.
5. App ghi evidence và gửi về backend đã xác thực.
6. Backend hỏi store/verify signed JWS, kiểm đúng SKU, app, account.
7. Backend upsert transaction và entitlement trong DB idempotent.
8. Backend sắp xếp acknowledgement/consumption/finish đúng policy.
9. App fetch entitlement state từ backend, cập nhật local cache.
10. App mở quyền Pro nếu Active/Grace hợp lệ; nếu Pending giữ Free.
11. Store notification/renewal/refund sau này kích hoạt reconcile.
12. App khởi động/reconnect/restore cũng reconcile khi cần.
~~~

### 5.1. Các mức xác nhận không được trộn

- **Purchase UI response:** đang mua/chờ/hủy/lỗi.
- **Store evidence:** transaction/token được cửa hàng cấp.
- **Verification:** Store API/JWS có thể chứng thực giao dịch.
- **Entitlement write:** backend lưu bản ghi quyền idempotent đúng tài khoản.
- **Store lifecycle completion:** Google Play acknowledge/consume; StoreKit finish.
- **Feature access:** app nhận entitlement hợp lệ từ backend, có chính sách offline rõ.
- **Renewal/refund:** cập nhật trạng thái quyền trong tương lai.

### 5.2. Failure isolation

Nếu bước 6 bị timeout, **không tự cấp quyền mới**; giữ VerificationNeeded và retry. Nếu bước 8 ack lỗi tạm sau khi bước 7 đã commit, **không mất quyền vừa xác minh ngay**; retry ack đúng hạn và đối soát trạng thái. Nếu server trả expired/revoked, UI phải cập nhật theo verified evidence, không dựa local boolean cũ vô hạn.

### 5.3. Điều không được tạo từ dữ kiện thiếu

Không có server ACK hay phản hồi API đầy đủ → không tuyên bố verified. Không biết store notification có được giao → không tự kết luận đã refund. Không có giá/eligibility theo region → không tự bịa giá sản phẩm. Trong test, phải tách rõ **giả định đề bài** với **kết quả cửa hàng thực**.

## 6. Android: thiết lập Google Play Billing theo đúng nguồn dữ liệu

Ứng dụng phân phối qua Google Play có thể dùng **Google Play Billing Library (BillingClient)** cho sản phẩm kỹ thuật số trong phạm vi chính sách áp dụng. Play Console quản lý **one-time products, subscriptions, base plans và offers**; client truy vấn danh mục thay vì tự tạo product price. Quy tắc dùng phương thức thanh toán ngoài, lựa chọn billing thay thế hoặc external offers có điều kiện khu vực/chính sách; **không thiết kế đường lách** màn hình Play Billing khi chưa được phép.

### 6.1. Chuỗi tích hợp có kiểm soát

1. Tạo app/package name và product IDs đúng trong Play Console của đúng môi trường.
2. Tạo subscription/base plans/offers và kiểm trạng thái active, quốc gia, eligibility/test accounts.
3. Thêm **Play Billing Library version phù hợp yêu cầu Play Console tại thời điểm release**.
4. Khởi tạo BillingClient với **PurchasesUpdatedListener** và enable pending purchases theo SDK.
5. Kết nối Billing service, xử lý DISCONNECTED/SERVICE_UNAVAILABLE, reconnect khi cần.
6. QueryProductDetailsAsync cho INAPP và SUBS theo support của SDK; giá/offer token lấy từ response thật.
7. User xác nhận mua rồi mới gọi launchBillingFlow.
8. Phân biệt **BillingResult OK khi launch** với **PurchaseState.PURCHASED**.
9. Kiểm mọi purchases trong listener và **queryPurchasesAsync khi khởi động/resume/reconnect**.
10. Gửi token/store evidence lên authenticated backend để verify.
11. Grant entitlement qua server ledger rồi acknowledge/consume hợp lệ.
12. Reconcile qua **Google Play Developer API + Real-time Developer Notifications (RTDN)**.

### 6.2. BillingClient skeleton

~~~kotlin
import android.content.Context
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.PurchasesUpdatedListener
import com.android.billingclient.api.PendingPurchasesParams

fun makeBillingClient(
    context: Context,
    listener: PurchasesUpdatedListener
): BillingClient {
    return BillingClient.newBuilder(context)
        .setListener(listener)
        .enablePendingPurchases(
            PendingPurchasesParams.newBuilder()
                .enableOneTimeProducts()
                .build()
        )
        .build()
}
~~~

**Đoạn skeleton cho Billing Library có PendingPurchasesParams**; phiên bản library cụ thể có thể khác API overload/requirements. Trên SDK hỗ trợ các loại pending subscriptions/prepaid khác, phải bật/cấu hình đúng loại theo tài liệu tương ứng. Đây không phải một BillingClient production đã startConnection, xử lý reconnect, logging/redaction hoặc lifecycle.

### 6.3. Lấy giá và offer token từ store

~~~text
App asks ProductDetails for:
  pro_monthly (SUBS)
  pdf_export_pack (INAPP)

Response may include:
  title, description, price phases/currency
  subscription base plan + eligible offer details
  product details offer token
  availability/error/unfetched products

UI:
  Show localized price and terms from store.
  Choose only an eligible offer token returned for product.
  Confirm account and user intent before launch.
~~~

Không dùng hardcoded **49.000 đồng** trên paywall nếu Play trả currency/price khác. Một offer token lấy nhiều giờ trước có thể không còn hợp lệ; re-query khi cần theo SDK. Với sản phẩm không có details/offer phù hợp, UI nói **Không thể tải thông tin mua**, không tự tạo transaction giả.

### 6.4. Launch billing flow chưa xác nhận charge

~~~kotlin
// Pseudocode Kotlin cấp trách nhiệm:
val result = billingClient.launchBillingFlow(
    activity,
    billingFlowParams // tạo từ ProductDetails/offer token hợp lệ
)

if (result.responseCode == BillingClient.BillingResponseCode.OK) {
    uiState = "PurchaseSheetLaunched"
    // Không được set isPro=true ở đây.
} else {
    uiState = "CouldNotLaunchPurchase"
    // Không tự kết luận user không có subscription cũ.
}
~~~

Ví dụ để **billingFlowParams** là placeholder vì cách build khác theo ProductDetails/subscription/offers và library version. Việc App Activity có thể chết/chuyển phiên trong khi sheet mở cần owner lifecycle riêng; không nắm UI state làm nguồn sự thật của entitlement.

### 6.5. Mã phản hồi BillingResult và trạng thái Purchase là hai chiều

**BillingResponseCode.OK** cho biết thao tác SDK hiện tại thành công, **không luôn là thanh toán thành công**. Phân biệt:
- OK từ startConnection/query: kết nối/truy vấn hoạt động.
- OK từ launchBillingFlow: UI flow được mở.
- OK trong onPurchasesUpdated cùng purchases: **cần kiểm từng purchaseState**.
- PURCHASED: cửa hàng đánh dấu mua hoàn tất **ở tầng SDK**, nhưng vẫn cần backend verification/account/product và acknowledge/consume.
- PENDING: người dùng chưa hoàn thành payment/approval, **không cấp mới**.
- USER_CANCELED: người dùng dừng flow, **không tự revoke** quyền đang có.

## 7. Android: onPurchasesUpdated và queryPurchasesAsync

**PurchasesUpdatedListener** nhận thông tin khi có thay đổi trong một số bối cảnh flow, nhưng **không bảo đảm mọi sự kiện khi app không chạy**. Có thể có transaction **PENDING hôm trước chuyển PURCHASED hôm nay**, app bị kill hoặc callback mất. Vì vậy **queryPurchasesAsync** khi app start/resume/reconnect là thiết yếu.

### 7.1. Listener chỉ chuyển evidence vào processing layer

~~~kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.BillingResult
import com.android.billingclient.api.Purchase
import com.android.billingclient.api.PurchasesUpdatedListener

class FieldPurchaseListener(
    private val processor: PurchaseProcessor
) : PurchasesUpdatedListener {

    override fun onPurchasesUpdated(
        result: BillingResult,
        purchases: MutableList<Purchase>?
    ) {
        when (result.responseCode) {
            BillingClient.BillingResponseCode.OK -> {
                purchases.orEmpty().forEach { purchase ->
                    when (purchase.purchaseState) {
                        Purchase.PurchaseState.PURCHASED ->
                            processor.onPurchasedEvidence(purchase)
                        Purchase.PurchaseState.PENDING ->
                            processor.onPendingEvidence(purchase)
                        else ->
                            processor.onUnknownEvidence(purchase)
                    }
                }
            }

            BillingClient.BillingResponseCode.USER_CANCELED -> {
                processor.onFlowCancelled()
            }

            else -> {
                processor.onFlowError(result.responseCode)
            }
        }
    }
}
~~~

**PurchaseProcessor là domain abstraction chưa định nghĩa**, không phải implementation production. Chú ý Billing Library version có thể khai kiểu danh sách Kotlin khác (List vs MutableList, Java interop), hãy khớp signature với compiler. Hàm **onPurchasedEvidence** phải queue backend verification, không tự mở Pro. **onFlowCancelled** không được thay đổi entitlement cũ.

### 7.2. Query khi app trở lại

~~~kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.QueryPurchasesParams

fun queryActiveStorePurchases(
    client: BillingClient,
    productType: String,
    processor: PurchaseProcessor
) {
    val params = QueryPurchasesParams.newBuilder()
        .setProductType(productType)
        .build()

    client.queryPurchasesAsync(params) { result, purchases ->
        if (result.responseCode !=
            BillingClient.BillingResponseCode.OK
        ) {
            processor.onQueryUnavailable(result.responseCode)
            return@queryPurchasesAsync
        }

        purchases.forEach { purchase ->
            processor.onStorePurchaseObserved(purchase)
        }
    }
}

// Gọi riêng theo loại:
queryActiveStorePurchases(
    billingClient,
    BillingClient.ProductType.INAPP,
    processor
)
queryActiveStorePurchases(
    billingClient,
    BillingClient.ProductType.SUBS,
    processor
)
~~~

**QueryPurchasesParams và API signatures** cần kiểm đúng dependency version. **processor** và **billingClient** là instance do app owner cung cấp. Query purchases trả về các purchases mà SDK hỗ trợ; không xem **danh sách rỗng** là bằng chứng tuyệt đối “không còn entitlement” nếu vừa offline, Billing service lỗi hoặc subscription state cần server reconciliation.

### 7.3. Tại sao phải query cả INAPP và SUBS?

- **Non-consumable** có thể vẫn thuộc sở hữu, cần restore khi reinstall.
- **Subscriptions** có thể được cập nhật khi app không chạy; server store API mới cho trạng thái vòng đời chi tiết.
- **Consumables** đã consume có thể không còn trong current purchases, nên cần **backend ledger đã verified** để tránh cấp credits lặp.
- Query một loại không cho phép suy trạng thái loại còn lại.

### 7.4. Hai đường kích hoạt xử lý phải idempotent

~~~text
T0 Play purchase P1 = PURCHASED.
T1 onPurchasesUpdated calls Process(P1).
T2 Activity recreated.
T3 queryPurchasesAsync returns P1 again.
T4 App calls Process(P1) again.

Backend:
  Same purchaseToken/version -> same entitlement grant.
  Không cấp Pro hai lần, không cộng credits lần hai.
~~~

Listener + query + RTDN có thể đều thông báo cùng purchase token. **Đó là kịch bản bình thường**, không phải lý do tắt reconciliation. Idempotency nằm ở entitlement ledger.

## 8. Android PENDING: chờ tiền/duyệt, không cấp quyền

Google Play cho phép một số hình thức thanh toán cần hoàn tất sau (ví dụ cash-based methods trong khu vực hỗ trợ). Khi **Purchase.PurchaseState.PENDING**, giao dịch **chưa phải quyền sử dụng**. Người dùng có thể thanh toán sau, đổi quyết định hoặc giao dịch hết hạn/tự hủy; backend phải đối soát trạng thái hiện tại.

### 8.1. Luồng pending đúng

~~~mermaid
sequenceDiagram
    participant U as User
    participant App as FieldNotes Android
    participant Play as Google Play
    participant S as Backend
    U->>App: Chọn Mua Pro
    App->>Play: launchBillingFlow
    Play-->>App: Purchase P1 PENDING
    App-->>U: "Thanh toán đang chờ"
    App->>S: Register pending evidence
    Note over S: Không grant Pro
    U->>Play: Hoàn tất thanh toán sau
    Play-->>App: PURCHASED nếu app nhận callback
    Play->>S: RTDN nếu được cấu hình
    S->>Play: Verify token/current state
    Play-->>S: Valid PURCHASED evidence
    S->>S: Idempotent entitlement grant
    S-->>App: Entitlement Active
    S->>Play: Acknowledge theo policy
~~~

Backend cần xử lý khi RTDN đến trước listener hoặc app không nhận callback cho tới lần mở sau. **Đừng acknowledge/consume purchase còn PENDING**. Với các giao dịch mới hoàn tất sau pending, thời hạn acknowledge của Play được tính từ **lúc chuyển sang PURCHASED**, không từ lúc bước vào pending, theo hướng dẫn Play phù hợp.

### 8.2. UX pending cần nói thật

- **“Thanh toán đang chờ hoàn tất trong Google Play.”**
- **“Các chức năng Pro chưa được mở từ giao dịch này.”**
- **“Bạn có thể đóng ứng dụng; chúng tôi sẽ kiểm tra lại khi có cập nhật.”**
- **“Nếu đã trả tiền mà chưa thấy quyền, chọn Khôi phục/Đồng bộ giao dịch.”**

Không hiển thị “Mua thành công!” hoặc đổi isPro=true chỉ vì sheet đóng. Không mở Billing UI liên tục khi người dùng có pending cùng sản phẩm.

### 8.3. Pending không làm mất entitlement cũ

User đã có **Pro Annual** còn hạn và thử mua **PDF Export Pack** bị pending: vẫn giữ Pro Annual. Một pending upgrade không tự revoke gói hiện tại khi store chưa chuyển quyền. Bản ghi entitlement verified hiện tại mới quyết định tính năng, không phải state của **purchase attempt mới nhất**.

### 8.4. Backend lưu trạng thái, không cấp quyền

~~~text
purchase_evidence:
  platform = google_play
  tokenFingerprint = H(P1)
  productId = pro_monthly
  observedStoreState = PENDING
  verification = NOT_GRANTABLE
  accountScope = USER-A

entitlement:
  Không tạo Active từ PENDING.
~~~

Pending có thể cần giới hạn retention/support, nhưng không tự đánh dấu “user đã hủy” nếu chưa có chứng cứ cuối. Không log full purchase token trong analytics.

## 9. Android: user cancel, lỗi và flow bị ngắt

### 9.1. USER_CANCELED là kết quả của lần mua này

Nếu **BillingResponseCode.USER_CANCELED**, UI trở về paywall với thông báo trung tính “Bạn đã hủy thao tác mua”. **Không** tự ghi refund, không khóa quyền Pro cũ và không kết luận người dùng hủy auto-renew của subscription đã mua trước đó.

### 9.2. SERVICE_DISCONNECTED hoặc SERVICE_UNAVAILABLE

Nếu Play Billing tạm lỗi:
- UI báo chưa thể hoàn tất/kiểm mua, có retry theo ngữ cảnh;
- reconnect Billing service, query purchases khi hợp lệ;
- backend giữ verified entitlement cũ theo expiry/policy;
- không tự tạo purchase success giả từ cached UI state;
- không spam store flow hoặc request permissions không cần.

### 9.3. Timeout khi sheet đóng là trạng thái chưa biết

App có thể chết trước callback dù giao dịch đã hoàn tất. Nếu lần khởi động sau chỉ đọc purchaseInProgress=false rồi khóa Pro mãi, sai. Ngược lại không thấy callback mà gán purchased=true cũng sai. **queryPurchasesAsync + backend reconciliation** là hai đường phục hồi.

### 9.4. Một UI cancel không phải hoàn tiền

~~~text
User mở mua PDF pack -> nhấn Back:
  USER_CANCELED.
  Không phát sinh pack mới.

User đã có Pro Monthly cũ:
  Vẫn Active tới thời điểm entitlement verified hết hạn.

User tắt auto-renew trong Google Play:
  Không phải USER_CANCELED của purchase UI mới.
  Có thể còn quyền tới expiry.

User được refund/revoked:
  Store API/notifications và backend phải cập nhật quyền.
~~~

### 9.5. Hạn chế tiết lộ dữ liệu thanh toán

Không đưa raw purchase token, email Play account hoặc toàn bộ BillingResult debug message vào snackbar/log mở rộng. UI cung cấp error category an toàn và **support reference ID**. App không tự thu số thẻ, CVV/OTP cho một Play Billing purchase flow.

## 10. Android: xác minh purchase token qua backend

**Purchase.purchaseToken** là tham chiếu cần thiết để backend hỏi Google Play Developer API; không phải chứng chỉ người dùng đã thanh toán chỉ vì client gửi được token. Backend kiểm **packageName, productId, purchaseState/subscriptionState, expiry, refund/revocation, account binding** và trạng thái entitlement theo loại sản phẩm.

### 10.1. API xác minh minh họa

~~~text
POST /me/store-purchases/verify
Authorization: Bearer APP_ACCOUNT_ACCESS_TOKEN

Body:
  store           : google_play
  packageName     : com.example.fieldnotes
  productId       : pro_monthly
  purchaseToken   : <PLAY_PURCHASE_TOKEN>
  purchaseAttemptId: <OPAQUE_ATTEMPT_ID>

Backend:
  Authenticate user from bearer, never trust userId in body.
  Validate shape and rate-limit.
  Call Google Play Developer API with backend credentials.
  Compare actual package/product/state with expected.
  Resolve linked/replacement tokens where relevant.
  Enforce account binding and revocation policy.
  Upsert transaction and entitlement idempotently.
  Return canonical entitlement state.
~~~

**Play Developer API credentials chỉ ở backend**, không nhúng service-account JSON vào APK. Backend phải được cấu hình API access, store app credentials và IAM phù hợp.

### 10.2. API và bằng chứng theo sản phẩm

| Loại | Store API định hướng | Điều phải xem |
|---|---|---|
| One-time INAPP | purchases.products.get hoặc API thay thế hiện hành | purchaseState, acknowledgement/consumption, voided/refund |
| Auto-renewable subscription | **purchases.subscriptionsv2.get** ở phiên bản hỗ trợ | subscriptionState, lineItems/expiry, linkedPurchaseToken |
| Consumable credit pack | One-time token + consume flow | Grant credits idempotent theo token |
| Subscription upgrade/downgrade | Subscription token chain | Replacement/time overlap, expiry, entitlement |
| Voided/refunded transactions | Voided Purchases API/RTDN và state store | Quyền đã cấp có thể cần thu hồi |

**Không suy subscriptionState chỉ có Active/Expired**. Grace period, account hold, pause, cancel renewal, prepaid/offer hoặc replacement có thể yêu cầu policy riêng theo API.

### 10.3. Không dùng orderId làm khóa duy nhất

Purchase token có nghĩa định danh quan trọng trên Play, nhưng renewal/replacement và linked tokens cần chain model. Dùng composite identity **store + app/package + purchaseToken** cùng thông tin product/line item và policy. Order ID có thể thay đổi qua các kỳ; không dựa vào orderId do client tự gửi như chữ ký mua hàng.

### 10.4. Xác minh account ownership

Play account và FieldNotes app account là hai danh tính khác nhau. **ObfuscatedAccountId/profileId** trong flow (theo API hỗ trợ) có thể giúp mapping/fraud detection, nhưng **không thay login/session**. Nếu token đã bind User A, User B không được nhận Pro chỉ vì gửi lại token đó. Nếu doanh nghiệp cho transfer quyền, cần flow support rõ và audit, không chuyển ngầm.

### 10.5. Server verify lỗi tạm không là invalid token

Timeout/5xx/quota/credentials lỗi khi gọi Developer API → **VerificationNeeded, retry**; không coi là store rejected, không xóa entitlement cũ còn hạn. Chỉ grant/revoke khi có bằng chứng verified hoặc chính sách expiration rõ.

## 11. Android: acknowledge, consume và thứ tự cấp quyền

**Acknowledge** thông báo với Google Play rằng app đã xử lý giao dịch đủ điều kiện. **Consume** áp dụng cho consumable để người dùng có thể mua lại cùng one-time item; nó cũng liên quan acknowledgment semantics theo API. Cả hai **không phải** bằng chứng quyền được cấp nếu backend chưa xác minh.

### 11.1. Ba loại sản phẩm có đường xử lý khác

| Loại | Khi được cấp entitlement | Hoàn tất store lifecycle |
|---|---|---|
| **Non-consumable** | Server verify PURCHASED và grant quyền idempotent | Acknowledge nếu chưa được acknowledge |
| **Auto-renewable subscription** | Server verify state/line item/expiry, cấp Pro trong kỳ | Acknowledge giao dịch cần ack; renewal không tự suy cùng yêu cầu |
| **Consumable export pack** | Server verify PURCHASED, ghi credit grant một lần | Consume hợp lệ để item có thể mua lại |

Đừng consume non-consumable để reset quyền hoặc acknowledge purchase PENDING. Đừng cấp credits **mỗi lần queryPurchasesAsync** thấy cùng token. Sau consume, item có thể không còn trong current inventory, nên **ledger backend** phải giữ bằng chứng credits đã cấp.

### 11.2. Thời hạn acknowledge

Google Play yêu cầu **purchase đủ điều kiện được acknowledge trong thời hạn do Play đặt**; hướng dẫn phổ biến cho purchase mới là **3 ngày sau khi chuyển PURCHASED** (không tính từ lúc PENDING), nếu không có thể bị refund/revoke. Cần kiểm quy tắc **đang áp dụng cho SDK/loại sản phẩm**; không áp máy móc cho mọi subscription renewal/prepaid case.

- Backend đã verified/granted nhưng ack bị 503 → retry **trước hạn**, có monitoring.
- Nếu app offline, có thể ack bằng Developer API ở backend khi API/role phù hợp.
- Purchase còn PENDING → **không ack/consume sớm**.
- Ack response timeout → đối soát trạng thái trước khi retry dồn dập.

### 11.3. Kotlin acknowledge minh họa

~~~kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.AcknowledgePurchaseParams

fun acknowledgeAfterServerGrant(
    billingClient: BillingClient,
    purchaseToken: String,
    onResult: (Int) -> Unit
) {
    val params = AcknowledgePurchaseParams.newBuilder()
        .setPurchaseToken(purchaseToken)
        .build()

    billingClient.acknowledgePurchase(params) { billingResult ->
        onResult(billingResult.responseCode)
    }
}
~~~

Hàm **chỉ được gọi sau khi** backend verify PURCHASED và ghi entitlement durable; trước khi gọi cần kiểm purchase đã acknowledged hay chưa. Nếu backend ack bằng server API thay client, chọn một **owner có trách nhiệm rõ**, có retries và observability. Snippet chưa xử lý mọi lỗi/reconnect hoặc queue.

### 11.4. Consumable: cấp một lần dù callback lặp

~~~text
T0 User mua PDF Pack, token C1 = PURCHASED.
T1 App gửi C1 lên backend.
T2 Backend verify C1.
T3 DB unique(platform, C1) -> grant +5 credits.
T4 Server/client consume C1 khi phù hợp.
T5 App restart, retry C1 hoặc server nhận event trùng.
T6 DB thấy C1 đã fulfilled -> +0 credits.
~~~

Nếu consume **trước** khi durable fulfillment, app có thể mất cơ sở phục hồi khi DB commit lỗi. Nếu chỉ grant mà không consume, người dùng có thể bị chặn mua lại pack. Tách **verified purchase, credit grant, consumption status, retry**.

### 11.5. Acknowledged không đồng nghĩa Active mãi

Một purchase đã acknowledge nhưng sau đó refund/revoke không còn là quyền. Một giao dịch vừa verified/granted nhưng ack lỗi tạm có thể vẫn được phục vụ theo thời điểm chính sách; phải retry ack sớm và đối soát rủi ro refund tự động. **Không dùng một boolean acknowledged làm entitlement**.

## 12. Android subscriptions: gia hạn, hủy tự động và giai đoạn giữa kỳ

Subscription là quyền có thời hạn, không phải một purchase hoàn tất rồi tồn tại vĩnh viễn. Quyền Pro dựa **store subscription state hiện tại + paid/grace access window + product policy**; có thể đổi khi app không chạy.

### 12.1. Phân biệt trạng thái

| Tình huống | Có thể còn Pro? | Nguyên tắc |
|---|---|---|
| **Mua mới PURCHASED/Active** | Có sau verify/grant | Theo expiry/line item |
| **User tắt auto-renew** | **Thường còn** tới hết kỳ đã trả tiền | Không revoke tức thì từ cancel flag |
| **Gia hạn thành công** | Tiếp tục/kéo dài | Cập nhật store expiry |
| **Grace period** | Theo policy/store, thường còn trong grace | Kiểm state và entitlement window |
| **Account hold** | Thường tạm mất quyền | Không giữ từ stale client cache |
| **Subscription paused** | Theo phase và store policy | Không dùng một rule cho mọi thời điểm |
| **Expired** | Không Pro kỳ tiếp | Không xóa ghi chú user |
| **Refund/revoked** | Thu hồi quyền tương ứng | Dựa store evidence |
| **Upgrade/downgrade** | Tùy replacement mode/time | Tránh double-grant/expiry |
| **Prepaid top-up** | Theo expiry/top-up | Không giả mọi gói auto-renew |

### 12.2. Đổi gói có token chain

Google Play subscription replacement có thể có **linkedPurchaseToken** và replacement behavior. Khi có token mới:
1. verify token mới với Developer API;
2. xác nhận account binding và chain token cũ;
3. áp entitlement/expiry đúng store effective time;
4. tránh cộng hai lần thời hạn từ hai tokens cho cùng PRO;
5. không revoke gói cũ sớm nếu replacement chưa hiệu lực;
6. bỏ qua event token cũ đến muộn nếu current state đã supersede.

### 12.3. Hủy auto-renew không xóa dữ liệu

Nếu user tắt tự gia hạn, UI có thể hiển thị **“Pro còn hiệu lực đến ngày X”** khi X lấy từ store evidence. Khi Expired, có thể khóa feature Pro mới nhưng không tự xóa ghi chú/attachments. Dữ liệu và account deletion có policy khác.

### 12.4. Gia hạn không cần user mở paywall

Store có thể renew lúc app không chạy. Backend phải cập nhật expiry bằng notifications/periodic reconciliation; không yêu cầu user nhấn Mua lại mỗi kỳ. Một renewal không tự chứng minh cần gửi UI popup “Mua thành công” khi người dùng không yêu cầu.

## 13. Android RTDN: Play notification không thay xác minh trạng thái hiện tại

**Real-time Developer Notifications (RTDN)** được chuyển qua **Google Cloud Pub/Sub** tới backend theo cấu hình. Event là tín hiệu subscription/one-time purchase/voided state có thay đổi; server nên **lấy trạng thái mới từ Google Play Developer API**, không dùng một RTDN đơn lẻ làm quyết định cấp/thu hồi quyền vĩnh viễn.

### 13.1. Đường nhận RTDN

~~~mermaid
sequenceDiagram
    participant Play as Google Play
    participant PubSub as Cloud Pub/Sub
    participant Receiver as Backend RTDN receiver
    participant API as Play Developer API
    participant DB as Entitlement ledger
    Play->>PubSub: State-change event
    PubSub->>Receiver: Message may redeliver
    Receiver->>Receiver: Authenticate source, parse and dedupe
    Receiver->>API: Fetch current purchase/subscription
    API-->>Receiver: Verified current state
    Receiver->>DB: Transactional idempotent upsert
    Receiver-->>PubSub: Ack message after durable processing
~~~

Phải xác thực **Pub/Sub subscription/receiver** (OIDC/IAM/network security tùy push/pull mode). Không chấp nhận JSON RTDN từ một anonymous HTTP client để grant Pro. **Ack Pub/Sub message khác acknowledge Google Play purchase**.

### 13.2. Event trùng/muộn/out-of-order

~~~text
10:00 Play phát renewal event, expiry mới.
10:01 Play phát cancellation auto-renew event.
10:02 Server nhận cancellation trước renewal.
10:03 Server fetch current state và expiry từ Play.
10:04 Server nhận renewal muộn, fetch lại current state.

Không:
  Cộng expiry theo số event arrival.
  Xóa quyền tức thì khi thấy cancel auto-renew.
~~~

Lưu notification ID/provider metadata, purchase token fingerprint, last verified store state/time. Nếu Play API timeout, queue retry **không ghi quyền từ event body chưa xác minh**. Đừng để một event cũ overwrite snapshot mới hơn của store.

### 13.3. RTDN mất thì vẫn cần reconcile

RTDN có thể lỗi do Pub/Sub/project, credentials, network, queue hoặc vận hành. Dùng **periodic reconciliation** cho subscriptions gần expiry/pending lâu và quan sát từ **queryPurchasesAsync** khi app start/resume. Không biến thiếu RTDN thành Pro vĩnh viễn.

### 13.4. Refund/voided purchases

Refund/revocation xử lý dựa Google Play Developer API, RTDN/Voided Purchases khi phù hợp và current store state. Với consumables đã cấp 5 credits, có thể reverse unused credits hoặc mở support review nếu credits đã được dùng; không tự xóa báo cáo user đã tạo nếu product policy không cho phép.

### 13.5. Backoff và provider outage

Nếu RTDN message đến nhưng Google API đang 503, backend không nên ack rồi quên sự kiện. Cần durable retry queue, dead-letter/replay và reconcile theo token. Nếu có duplicate Pub/Sub deliveries, entitlement upsert phải idempotent. Nếu lỗi cấu hình Play service account, báo vận hành, không bắt user mua lại.

## 14. Android: restore, reinstall, offline và account switch

### 14.1. Khôi phục không phải mở sheet mua lại

User chọn **Khôi phục mua hàng** → app query purchases từ Play account đang active, gửi purchase evidence lên backend và fetch canonical entitlement. Với consumables đã consume, backend ledger giữ credits còn lại; current purchases inventory không phải sổ cái credits.

### 14.2. Reinstall và token lifecycle

Sau reinstall:
1. user đăng nhập đúng FieldNotes account;
2. app query purchases từ Play nếu Play service available;
3. backend verify token/app/product bằng Developer API;
4. reconcile ownership và server ledger;
5. trả Active/Expired/NeedsSupport rõ;
6. tránh đề nghị mua lại nếu đã có quyền hợp lệ.

Nếu user đổi Google Play account trên thiết bị nhưng vẫn đăng nhập một FieldNotes account, store inventory có thể khác. Backend có thể có verified account-based entitlement từ trước; không tự cho rằng người dùng đã mất mọi quyền hoặc được cấp mới từ local booleans.

### 14.3. Offline không tạo quyền mới

Nếu user bấm Mua rồi mất mạng:
- không set Pro Active chỉ vì UI đã đóng;
- giữ pending verification context/attempt ID an toàn;
- retry query/verify khi online;
- quyền Pro **đã verified từ trước** có thể được cache offline trong **thời hạn bounded** tùy business contract;
- khi server/verified store evidence chứng minh Expired/Revoked, cập nhật entitlement;
- không giữ Active vĩnh viễn vì user có thể ngắt mạng để tránh kiểm hết hạn.

### 14.4. License testers và pending instruments

Google Play có môi trường **internal testing/license testers và test payment instruments** theo điều kiện hiện hành. Test pending→purchased sau khi app killed, canceled, duplicate listener/query, refunds, ack deadline và backend 503. Không giả một screenshot “Paid” có giá trị như Developer API verification.

### 14.5. Android thiếu Play services

Android AOSP hoặc phân phối từ store khác có thể không dùng Google Play Billing được. Domain entitlement cần một **provider adapter** khác nếu phát hành ở đó và đáp ứng terms/policy của store tương ứng. **Không coi BillingClient là API nền tảng có sẵn trên mọi Android**.

## 15. iOS: StoreKit 2 trả ba hướng mua quan trọng

Với iOS/iPadOS phiên bản hỗ trợ, **StoreKit 2** cung cấp API async/await để lấy **Product**, gọi **purchase()**, kiểm **VerificationResult<Transaction>** và theo dõi **Transaction.updates**. Giao dịch hợp lệ có chữ ký từ App Store, nhưng app vẫn cần account/product/expiry/revocation policy, và thường cần backend verification để dùng entitlement đa thiết bị.

### 15.1. Trước khi mua

1. Tạo In-App Purchase/subscription trong **App Store Connect** với product IDs/group/availability phù hợp.
2. Kết nối In-App Purchase capability/StoreKit config đúng target.
3. Dùng **Product.products(for:)** lấy thông tin sản phẩm/giá đã localized.
4. Hiển thị giá, kỳ hạn, trial/introductory terms, auto-renew và điều kiện hủy đúng yêu cầu store.
5. Chỉ mở purchase UI theo user action.
6. Gắn **appAccountToken** (UUID) nếu feature hỗ trợ để giúp liên kết đúng account.
7. Khởi tạo **Transaction.updates observer** từ lúc app khởi động để nhận giao dịch ngoài trực tiếp UI flow.
8. Khi app start/restore, kiểm **currentEntitlements** và backend account state, không chỉ nhớ booleans.

### 15.2. StoreKit Product.purchase trả gì?

| Kết quả StoreKit 2 | Nghĩa | Hành vi đúng |
|---|---|---|
| **.success(.verified(transaction))** | StoreKit xác minh signed transaction tại thiết bị | Gửi evidence để backend verify/grant; kiểm expiry/revocation/product/account; finish đúng policy |
| **.success(.unverified(transaction, error))** | Không vượt qua xác minh thiết bị | **Không cấp quyền**; log an toàn, hỗ trợ/điều tra |
| **.pending** | Đang chờ Ask to Buy/SCA/flow chưa hoàn tất | Không cấp mới, quan sát Transaction.updates |
| **.userCancelled** | User hủy lần mua này | Không mở Pro mới, **không revoke Pro cũ** |
| **throws(error)** | Lỗi thao tác StoreKit | Phân loại retryable/permanent, không đoán đã trả tiền |
| **@unknown default** | SDK thêm trường hợp mới | Fallback an toàn, không tự cấp quyền |

### 15.3. Swift purchase skeleton có tách UI và entitlement

~~~swift
import StoreKit
import Foundation

enum PurchasePresentationState {
    case pending
    case userCancelled
    case waitingForVerification
    case failed
}

func purchasePro(
    product: Product,
    report: @escaping (PurchasePresentationState) -> Void
) async {
    do {
        let result = try await product.purchase()

        switch result {
        case .success(let verificationResult):
            switch verificationResult {
            case .verified(let transaction):
                // Giao signed transaction evidence cho
                // app-level verification/sync coordinator.
                // KHÔNG bật Pro từ UI state.
                await PurchaseEvidenceCoordinator.shared
                    .enqueueVerifiedTransaction(transaction)
                report(.waitingForVerification)

            case .unverified(_, _):
                // Không cung cấp entitlement.
                report(.failed)
            }

        case .pending:
            report(.pending)

        case .userCancelled:
            report(.userCancelled)

        @unknown default:
            report(.failed)
        }
    } catch {
        report(.failed)
    }
}
~~~

**PurchaseEvidenceCoordinator là abstraction giả định**, chưa được khai báo, và example cần chỉnh actor isolation/SDK trong dự án thật. Callback report phải được dispatch lên MainActor khi cập nhật SwiftUI. Hàm intentionally **không gọi transaction.finish() ngay tại giao diện**, vì việc hoàn tất StoreKit cần phối hợp với durable fulfillment và backend; phần sau mô tả policy.

### 15.4. .success không nhất thiết chỉ có một trạng thái Active

Một verified transaction có thể đi kèm **expirationDate/revocationDate** cần được xem xét. Transaction có thể cũ, đã bị refund hoặc đã gắn account khác; productId phải map đúng entitlement. **Không set isPro=true chỉ vì switch case .success**.

### 15.5. Một thử nghiệm sai

~~~text
User chọn Pro.
StoreKit trả .pending vì Ask to Buy.
App show toast "Mua thành công" và set isPro=true.
Người giám hộ từ chối sau đó.

Sai:
  .pending không tạo transaction verified.
  Không có entitlement mới.
~~~

Bài học từ cả Android/iOS là như nhau: **pending là chờ, không phải paid**, dù nguồn chờ/approval và đường callback nền khác nhau.

## 16. iOS pending Ask to Buy: giao dịch có thể hoàn tất khi app đã đóng

Với **Ask to Buy** trong Family Sharing hoặc một số yêu cầu xác thực thanh toán khác, StoreKit có thể trả **.pending**. Người dùng có thể rời app, người có quyền phê duyệt xử lý sau; không giả một lần gọi purchase() duy nhất sẽ nhận đầy đủ outcome.

### 16.1. Tách hai thông điệp

- Lúc .pending: **“Yêu cầu mua đang chờ phê duyệt hoặc hoàn tất.”**
- Khi thực sự có verified transaction và entitlement backend Active: **“Đã kích hoạt Pro.”**

Nếu request bị từ chối/không hoàn tất, giữ Free; không tự đánh dấu “refund” vì chưa có purchased entitlement. Nếu user đã có gói Pro khác còn hạn, giữ quyền cũ.

### 16.2. Transaction.updates chạy ở app-level

~~~swift
import StoreKit

final class StoreTransactionObserver {
    private var task: Task<Void, Never>?

    func start() {
        guard task == nil else { return }

        task = Task {
            for await result in Transaction.updates {
                switch result {
                case .verified(let transaction):
                    await PurchaseEvidenceCoordinator.shared
                        .enqueueVerifiedTransaction(transaction)

                case .unverified(_, _):
                    // Không grant; ghi error category đã redacted.
                    break
                }
            }
        }
    }

    func stop() {
        task?.cancel()
        task = nil
    }
}
~~~

Mã minh họa **một observer owner**; cần tạo ở app startup và giữ suốt session/lifecycle phù hợp, đồng thời kiểm currentEntitlements. Các actor/scope policy phải được cụ thể hóa; ví dụ không xử lý appAccountToken, cancellation cascade hoặc unfinished transactions. **Không tạo một Transaction.updates Task mới ở mỗi SwiftUI View.onAppear** rồi xử lý giao dịch hai lần.

### 16.3. App mở lại: check currentEntitlements và unfinished transactions

~~~swift
import StoreKit

func refreshCurrentStoreEntitlements(
    onVerified: @escaping (Transaction) async -> Void
) async {
    for await result in Transaction.currentEntitlements {
        switch result {
        case .verified(let transaction):
            await onVerified(transaction)

        case .unverified(_, _):
            // Không grant.
            break
        }
    }
}
~~~

**currentEntitlements** là các entitlement mà StoreKit coi còn hiện hành theo semantics của API (bao gồm một số tình huống grace/access có điều kiện). **Không** dùng nó như lịch sử đầy đủ mọi consumable đã finish; để khôi phục consumable credits cần backend ledger. Với transaction mới chưa finish, cũng cân nhắc **Transaction.unfinished** và observer theo API chính thức để không bỏ sót fulfillment cần xử lý.

### 16.4. Nếu user thay đổi account trước khi được duyệt

~~~text
T0 User A chọn Pro, StoreKit trả .pending.
T1 A logout, B login cùng iPhone.
T2 Người giám hộ duyệt yêu cầu mua của A.
T3 Transaction.updates phát verified transaction.
T4 App đang chạy trong session B.

ĐÚNG:
  Kiểm appAccountToken/account ownership khi có.
  Backend liên kết với đúng user hoặc chuyển NeedsResolution.
  Không cấp Pro cho B chỉ vì callback tới khi B đang login.

SAI:
  Set isProForCurrentUser=true ở T3.
~~~

Nếu business không thể tự chứng minh transaction thuộc A hay B, yêu cầu user đăng nhập đúng account hoặc hỗ trợ restore/account binding có kiểm soát. **StoreKit verification không thay app-account authorization**.

### 16.5. UserCanceled không xóa purchase khác

Một người dùng đã có Pro Annual, mở mua PDF Pack, bấm hủy: StoreKit **.userCancelled** chỉ nói **flow Pack** đã bị hủy. Không đổi subscription Annual thành Expired, không xóa unlocks cũ, không tự tạo refund.

## 17. iOS: verified transaction, entitlement và finish()

### 17.1. Các thuộc tính quan trọng

| StoreKit transaction | Tại sao cần kiểm |
|---|---|
| **transaction.id** | Định danh transaction/renewal cụ thể |
| **originalID** | Liên kết một subscription chain |
| **productID** | Map đúng product/entitlement |
| **expirationDate** | Quyền có thời hạn và có thể gia hạn |
| **revocationDate** | Refund/revoke có thể tước quyền |
| **appAccountToken** | Gợi ý ràng buộc account đã cung cấp lúc mua |
| **jwsRepresentation** | Signed transaction data có thể gửi để backend xác minh |
| **ownershipType** | Phân biệt mua trực tiếp/Family Sharing khi phù hợp |
| **environment** | Sandbox/production theo SDK |
| **purchaseDate** | Thời điểm transaction, không phải expiry |

Server có thể dùng **App Store Server API** và Apple-signed transaction JWS để kiểm nguồn, bundle ID, product, environment, subscription group, expiry/revocation và các trường liên quan. Client .verified chỉ là **một lớp bảo vệ**, không bỏ authorization của backend.

### 17.2. Không tự tin mọi verified transaction là mới

Transaction.updates có thể phát lại transaction khi chưa finish; currentEntitlements cũng tìm thấy cùng subscription. Một app có thể query server restore nhiều lần. **Idempotency theo environment + bundle/app + transactionId**, gắn originalTransactionId/renewal chain, ngăn duplicate grant/credits.

### 17.3. Khi nào gọi finish?

**Transaction.finish()** thông báo StoreKit ứng dụng đã hoàn tất xử lý giao dịch. Một chiến lược bảo thủ cho quyền có giá trị:
1. local StoreKit verification là .verified;
2. gửi signed evidence lên backend hoặc lưu durable fulfillment intent để retry nếu offline;
3. backend verify, grant entitlement/credits idempotent và trả acknowledgement;
4. client gọi **await transaction.finish()** khi đã đảm bảo fulfillment bền vững;
5. nếu backend tạm unavailable, giữ trạng thái **VerificationNeeded** và retry; không bật Pro chỉ từ UI.

Cần đối chiếu StoreKit guidelines về **thời điểm finish đúng để không để transaction dang dở quá lâu**; nếu product chọn finish sau khi enqueue durable local evidence, phải có cơ chế chắc chắn không mất fulfillment khi app xoá/cài lại, hoặc backend đã nhận bản ghi. Không finish một transaction chưa được delivered cho user theo chính sách ứng dụng.

### 17.4. Finish idempotent/duplicate updates

~~~text
StoreKit verifies transaction T-500.
App/backend grants Pro via unique transaction ID.
App crashes before finish().
Next launch, unfinished/updates returns T-500.
Backend sees T-500 already granted -> no double grant.
App retries finish().
~~~

Nếu app finish trước khi durable grant và backend mãi không nhận, user có thể bị mắc kẹt dù đã thanh toán. Nếu app không finish dù đã grant, update có thể phát lại; **có thể xử lý bằng idempotency** chứ không phá quyền.

### 17.5. Không gọi finish cho .pending hoặc .userCancelled

**.pending** chưa có transaction được verified để finish theo purchase result. **.userCancelled** cũng không cho transaction mới cần fulfill. **.unverified** không được cấp quyền; xử lý diagnostic, không tự bypass verification bằng một finish giả. Với transaction verified nhưng account mismatched, cần policy resolution an toàn thay vì âm thầm grant/finish như đã giao đúng user.

### 17.6. Refunded và revoked transaction

Một transaction đã verified ở T0 có thể bị **revoked** ở T1; Apple-signed revocation/renewal info và App Store Server Notifications phải cập nhật entitlement backend. **Client local receipt/verified JWS lịch sử không đủ duy trì Pro vĩnh viễn**. Khi refund, UI thông báo phù hợp và không xoá notes user vô cớ.

## 18. App Store Server API và Notifications V2: quyền ở backend

Để dùng Pro trên nhiều thiết bị/account và xử lý renewals/refunds khi iPhone không mở, backend nên đối soát **Apple-signed transaction JWS** với **App Store Server API** và **App Store Server Notifications V2** theo API hiện hành. Đừng dựa vào screenshot, callback client hoặc chuỗi transaction ID do user tự gõ.

### 18.1. Client gửi bằng chứng, không gửi kết luận

~~~text
POST /me/store-purchases/verify
Authorization: Bearer FIELDNOTES_ACCESS_TOKEN

Body:
  store           : app_store
  bundleId        : com.example.fieldnotes
  signedTransactionInfo: <APPLE_SIGNED_JWS>
  purchaseAttemptId: <OPAQUE_ATTEMPT_ID>

Backend:
  Authenticate FieldNotes account.
  Verify JWS signature/certificate chain against Apple roots,
    environment, bundle ID, productID, transaction IDs.
  Check expiry/revocation and account binding.
  Optionally fetch current history/status via App Store Server API.
  Upsert transaction and entitlement idempotently.
  Return canonical state.
~~~

Một chữ ký hợp lệ trên JWS **không có nghĩa** payload thuộc đúng **bundle/environment/user/product**; mọi claims quan trọng vẫn phải được đối chiếu. Thư viện server chính thức của Apple (theo ngôn ngữ được hỗ trợ) giảm rủi ro tự viết verifier/JWS certificate-chain validation sai.

### 18.2. APNs không phải App Store Server Notifications

- **APNs:** push tới thiết bị/app cho notification thông thường.
- **App Store Server Notifications V2:** HTTPS notifications Apple gửi tới **backend của nhà phát triển** về lifecycle in-app purchases/subscriptions.
- **StoreKit Transaction.updates:** stream giao dịch quan sát trên thiết bị.
- **App Store Server API:** backend query/verify transaction/subscription history/status.

Đừng nghe APNs push rồi coi đó là giao dịch thanh toán đã verified. Không cần user bật notification permission để backend nhận App Store Server Notifications.

### 18.3. Webhook V2 có signedPayload

~~~text
POST /webhooks/app-store-server-notifications

Payload:
  signedPayload: <APPLE_JWS>

Server:
  Verify signedPayload (signature, environment, bundle, source).
  Parse notificationType/subtype và signedTransactionInfo
    hoặc signedRenewalInfo theo loại notification.
  Verify nested signed JWS nếu hiện diện.
  Store unique notificationUUID/metadata and enqueue reconcile.
  Fetch current transaction/subscription status if needed.
  Upsert entitlement ledger idempotently.
  Respond according to delivery/retry contract.
~~~

Không tin mỗi JSON notificationType từ một HTTPS request không được verify. Webhook có thể **retry, đến trễ hoặc out-of-order**; một DID_RENEW notification cũ không được ghi đè một REFUND/current revoked state mới. Fetch current status khi cần, và ghi source observation version/time.

### 18.4. Các nhóm sự kiện cần đối soát

| Sự kiện/điều kiện | Nguy cơ nếu chỉ dùng UI |
|---|---|
| **SUBSCRIBED / DID_RENEW** | Không kéo dài expiry khi app không chạy |
| **DID_FAIL_TO_RENEW / GRACE_PERIOD_EXPIRED** | Giữ Pro quá hạn hoặc revoke sớm trong grace |
| **EXPIRED** | Giữ isPro=true vô hạn |
| **DID_CHANGE_RENEWAL_STATUS** | Coi cancel auto-renew là mất quyền ngay |
| **REFUND / REVOKE** | Không thu hồi entitlement sau refund |
| **Offer/trial/upgrade changes** | Gán entitlement sai product/time |
| **Family sharing change** | Giữ quyền khi family access bị revoke |
| **Notification dropped** | Bỏ sót lifecycle nếu không periodic reconcile |

Tên notification/subtype và payload chính xác cần kiểm theo App Store Server Notifications V2 docs tương ứng; bảng là **nhóm tình huống học thuật**, không phải enum exhaustively cập nhật mọi phiên bản.

### 18.5. Apple credential và môi trường

Server App Store API thường dùng **App Store Connect API key**, issuer/key ID, private key và JWT/token do backend tạo; đó là **credential khác** với APNs push key và khác appAccountToken. Không nhúng private keys vào IPA/Flutter bundle, không log signed JWS trọn vẹn ngoài vùng bảo mật cần thiết. Cần tách Sandbox/Production, app bundle IDs, app Apple account và store environment.

## 19. iOS restore, renewal, grace, expired và offline

### 19.1. Restore flow người dùng chủ động

Có thể cung cấp nút **Khôi phục mua hàng**:
1. user đăng nhập FieldNotes account;
2. app fetch current StoreKit entitlements và đối soát backend;
3. nếu hợp lý, gọi **AppStore.sync()** khi user chủ động yêu cầu đồng bộ với App Store, có thể cần xác thực;
4. backend verify giao dịch, đối chiếu account binding và group/expiry;
5. UI báo Active/Expired/Pending/NeedsSupport chính xác.

Đừng gọi AppStore.sync() trên mọi lần render hoặc mỗi lần mở paywall; có thể gây prompt không cần thiết. Trên thiết bị không có account mua tương ứng, restore không tự cấp entitlement.

### 19.2. Subscription cancel auto-renew

Người dùng tắt tự gia hạn ở Settings/App Store nhưng **gói hiện tại thường vẫn có hiệu lực tới expirationDate đã mua**, nếu không bị revoke. UI có thể nói “Tự gia hạn đã tắt; Pro còn đến ...” khi server xác minh thời hạn. Không biến cancellation flag thành “transaction userCancelled” của lần mở sheet mua.

### 19.3. Grace period/billing retry

Store có thể cho **Billing Grace Period** trong một số cấu hình, hoặc **billing retry** mà quyền truy cập khác nhau. Dùng **current verified state/renewal info và server policy** để quyết định có tiếp tục mở Pro trong grace hay không. Đừng chỉ so now > expirationDate rồi revoke ngay nếu store cung cấp grace còn hiệu lực; ngược lại cũng đừng cho truy cập toàn bộ billing retry period khi store không cấp quyền.

### 19.4. Upgrade/downgrade và subscription group

Một subscription group có thể có nhiều mức/tier. User nâng từ Pro Monthly sang Pro Annual; cần:
- kiểm **productID và subscription group**;
- xử lý old/new transaction cùng **originalTransactionId** hoặc group lineage;
- dùng effective date/store policy thay cộng hai khoản thời gian;
- không duplicate entitlement PRO vì hai transaction đều tồn tại trong history;
- đối soát notification tới muộn và current status.

### 19.5. Offline entitlement cache

App có thể lưu entitlement **đã được backend/store verified trước đó** và cho truy cập offline trong một **bounded window/expiry policy** để kỹ thuật viên tiếp tục đọc ghi chú. Nhưng một **purchase vừa chạm UI success khi offline** không được cấp mới nếu chưa có policy verification hợp lệ. Khi online, reconcile expired/refunded và cập nhật UI theo server; không chặn đọc dữ liệu cá nhân một cách phá hoại.

### 19.6. Apple Family Sharing

Non-consumables/subscriptions có thể có Family Sharing theo cấu hình sản phẩm và rules. StoreKit có ownershipType và revocation semantics khác direct purchase. App không được gắn Family Shared transaction cho mọi account FieldNotes tùy ý; quyền sử dụng dựa store evidence, group/product policy và account binding. Khi share bị thu hồi, cần reconcile thay vì giữ Pro mãi.

## 20. So sánh Android và iOS cho cùng một lần mua

| Khía cạnh | Android Google Play Billing | iOS StoreKit 2 |
|---|---|---|
| **Mở màn mua** | BillingClient.launchBillingFlow | Product.purchase() |
| **UI cancel** | BillingResponseCode.USER_CANCELED | PurchaseResult.userCancelled |
| **Đang chờ** | PurchaseState.PENDING | PurchaseResult.pending |
| **Đã hoàn tất theo store** | PurchaseState.PURCHASED | success(verified Transaction) |
| **Bằng chứng** | purchaseToken, productIds và store API | transaction JWS, productID/originalID |
| **Server verification** | Google Play Developer API | Apple JWS/App Store Server API |
| **Xử lý khi app không chạy** | RTDN Pub/Sub + query purchases | Server Notifications V2 + Transaction.updates/currentEntitlements |
| **Hoàn tất xử lý store** | acknowledge/consume | Transaction.finish() |
| **Restore** | queryPurchasesAsync + backend ledger | currentEntitlements/AppStore.sync khi cần |
| **Renewal/cancel/hold** | SubscriptionPurchaseV2 state/expiry | Renewal info/server notifications/transaction status |
| **Refund/revoke** | Voided/Developer API/RTDN | revocationDate/server notifications |
| **Consumable** | Consume cho phép mua lại | Grant idempotent rồi finish theo product |
| **Account binding** | App account + purchase token/obfuscatedAccountId | App account + appAccountToken/transaction chain |
| **Hết mạng** | Query/verify retry, cached verified entitlement có giới hạn | Observer/sync retry, cached verified entitlement có giới hạn |
| **Nguồn quyền cuối** | Backend verified ledger | Backend verified ledger |

### 20.1. Không ánh xạ 1–1 mọi sự kiện

Android **PENDING** và Apple **.pending** đều cấm grant mới, nhưng nguyên nhân/giải quyết khác. Google Play **acknowledge** và StoreKit **finish** đều cần xử lý đúng lifecycle, nhưng **không giống API và deadline**. RTDN và App Store Notifications đều có thể gửi nhiều lần, nhưng server verification flow và signed evidence khác nhau. Shared domain state machine có thể dùng chung; native/store adapters phải giữ riêng.

### 20.2. UI “Hoàn tất mua” không là entitlement record

Một native purchase sheet đã đóng hoặc client nhận success verification không phải chứng chỉ **account đúng, period còn hiệu lực và refund chưa xảy ra**. Trên cả hai nền tảng, server tính **Active/Grace/Expired/Revoked** và app gate theo status đã xác minh; local cache chỉ là **mirror có giới hạn**, không là nguồn quyền bất biến.

### 20.3. Lý do cần support reference thay screenshot

Một user báo đã thanh toán nhưng app chưa mở Pro. Support cần purchase attempt ID/order reference **được redacted**, account, product, environment, store API state, entitlement ledger, ack/finish status và webhook delivery. Screenshot “thành công” có thể giúp điều tra UX, **không thay verification**.

## 21. Backend: entitlement ledger và purchase attempts

Backend không nên dùng **users.isPro = true** làm bằng chứng duy nhất. Cần tách **purchase intent**, **store evidence**, **verification**, **durable fulfillment**, **entitlement periods**, **completion job** và **reconciliation**.

### 21.1. Schema khái niệm

~~~text
purchase_attempts
  attempt_id
  account_id
  platform
  expected_product
  started_at
  ui_state              SHEET_OPEN/PENDING/CANCELLED/UNKNOWN
  last_observed_at

store_transactions
  store_tx_key           unique(store, app, env, token-or-tx-id)
  account_id             bound user or NeedsResolution
  product_id
  encrypted_evidence_ref
  store_state
  verified_at
  purchase_at
  effective_start
  expiry_at
  revoked_at
  original_transaction_key / linked_token_key
  verification_version

entitlement_periods
  account_id
  entitlement_key        PRO / PDF_CREDITS
  source_tx_key
  start_at
  end_at
  state                  ACTIVE/GRACE/EXPIRED/REVOKED
  updated_at

consumable_credit_ledger
  credit_event_id
  account_id
  source_tx_key          UNIQUE per purchased pack grant
  delta                  +5 or adjustment
  reason
  created_at

store_completion_jobs
  store_tx_key
  completion_type        ACK / CONSUME / STOREKIT_FINISH
  status
  next_attempt_at
  last_error_class

store_reconciliation_jobs
  store_tx_key
  reason
  next_attempt_at
  attempts
~~~

Đây là **mô hình dữ liệu tham khảo**, không phải migration SQL hoàn chỉnh. StoreKit finish nằm ở client; backend có thể lưu **finish instruction/status**, không giả server đã gọi trực tiếp Transaction.finish() thay thiết bị.

### 21.2. Unique identity phải có môi trường và app

Không merge sandbox và production theo transaction ID trần. Key cần đủ **store, bundle/package, environment, transaction ID hoặc purchase token**. Subscription có renewal chain; một **original transaction ID** có thể gắn nhiều renewal transactions. Ledger phải giữ đủ identity để không cấp duplicate consumable grants và không bỏ mất expiry mới.

### 21.3. Entitlement là phép chiếu của evidence

~~~text
Verified store transactions
  + product mapping
  + renewal/replacement chain
  + effective period
  + refund/revocation
  + grace/store policy
  + account binding
  -> canonical entitlement PRO
~~~

Một user có thể có **hai nguồn Pro hợp lệ** trên hai store nếu business/store terms cho phép. Pro Active nếu **ít nhất một nguồn Active còn hiệu lực**; khi một nguồn revoked, không tắt Pro từ nguồn khác đang Active. Backend cần tính lại quyền từ mọi source, không last-event-wins.

### 21.4. Account binding và chuyển quyền

Một purchase token hoặc StoreKit JWS không được tự áp vào bất kỳ account vừa login lúc callback đến. Ghi **purchaseAttempt.account**, appAccountToken hoặc obfuscatedAccountId khi hỗ trợ, rồi verify server. Nếu token P1 đã gắn A và B gửi lại, trả **AccountMismatch/NeedsSupport**; không tiết lộ thông tin tài khoản A.

### 21.5. Thời hạn phải từ store

Không cộng “30 ngày Pro” theo giờ thiết bị mỗi khi callback success. Device clock có thể sai; chu kỳ trial/renewal/upgrade lấy theo **verified store expiry/effective dates**, lưu UTC và format theo locale cho UI. Không tự cộng calendar month khi store đã có expiryTime.

## 22. Xử lý trùng bằng idempotency, không dựa callback exactly once

Google Play listener/query/RTDN và StoreKit purchase result/updates/currentEntitlements/server notifications có thể nhắc **cùng transaction nhiều lần**. Không tạo được atomic distributed transaction giữa store, app và backend DB; dùng **at-least-once observation + idempotent fulfillment**.

### 22.1. Một giao dịch được phát hiện ba lần

~~~text
T0 Android token P1 PURCHASED.
T1 Client gửi P1; backend verify/grant PRO.
T2 Backend response timeout nhưng DB đã commit.
T3 Client retry P1.
T4 RTDN P1 đến server.
T5 Scheduled reconcile hỏi lại P1.

Store observations: 3+
Unique transaction: 1.
Grant PRO từ P1: 1.
DB updates: idempotent, không duplicate.
~~~

### 22.2. Pseudocode DB transaction

~~~sql
-- Pseudocode: điều chỉnh dialect và schema trước khi chạy.
-- Chỉ chạy sau khi store verification + account binding PASS.
BEGIN;

INSERT INTO verified_store_transactions (
    store_tx_key, account_id, product_id, expiry_at
) VALUES (
    :tx_key, :account, :product, :expiry
)
ON CONFLICT (store_tx_key) DO UPDATE
SET expiry_at = EXCLUDED.expiry_at;

-- Khi store_tx_key đã thuộc account khác:
-- Reject/quarantine trước lệnh grant dưới đây.

INSERT INTO entitlement_grants (
    source_tx_key, account_id, entitlement_key
) VALUES (
    :tx_key, :account, 'PRO'
)
ON CONFLICT (source_tx_key, entitlement_key) DO NOTHING;

INSERT INTO completion_jobs (
    source_tx_key, completion_kind, job_state
) VALUES (
    :tx_key, :completion_kind, 'PENDING'
)
ON CONFLICT (source_tx_key, completion_kind) DO NOTHING;

COMMIT;
~~~

**Chỉ minh họa idempotency**, không là SQL production: cần kiểm account binding, tránh event cũ ghi đè expiry mới, phân biệt consumable/subscription/grace/refund và xử lý source revoked. Transaction đã verified mới được đi vào grant; không dùng phép upsert thô từ callback để bỏ qua kiểm tra store.

### 22.3. Ledger cho consumable credits

Một PDF Pack verified cấp **+5 credits** bằng unique source transaction ID. User xuất 2 lần tạo hai operationIDs debit **-1 mỗi lần**. Callback purchase lặp **+0 thêm**. Nếu refund, policy có thể reverse unused credits hoặc hỗ trợ review khi đã tiêu dùng; không tự nhân thêm quà từ provider retry.

### 22.4. Không tắt Pro khi một trong hai source bị refund

Ví dụ User A có Play Monthly Active đến ngày 20 và App Store Annual Active đến ngày 30. Refund Play ngày 10 **không tắt** Pro vẫn được Apple Annual cấp. Entitlement là union sources verified, không phải một boolean bị set theo event gần nhất.

### 22.5. Grant thành công nhưng ack/finish chưa xong

Sau DB commit, completion job có thể lỗi vì store network:
- retry **đúng transaction** và theo deadline;
- không grant lại khi retry;
- StoreKit unfinished có thể phát lại sau restart;
- nếu Google Play refund do chưa ack hợp lệ, reconciliation sẽ cập nhật;
- monitor deadline/error category để không bỏ sót giao dịch đã trả tiền.

### 22.6. Refund đến trước purchase callback

Một server notification REFUND có thể đến trước khi client gửi JWS PURCHASED cũ. Backend phải đối soát **current store state** và không cấp lại từ historical purchase evidence. Lưu verification timestamp, store state version và transition policy; không lấy thứ tự HTTP requests làm thứ tự sự thật.

## 23. Đa thiết bị, cross-platform và account binding

### 23.1. Bốn danh tính khác nhau

- **Google Play account** sở hữu Play purchase.
- **Apple account** sở hữu App Store purchase.
- **FieldNotes app account** là danh tính nghiệp vụ backend.
- **Device installation** là phiên cài app, có thể bị xóa/cài lại.

Không dùng purchase token/JWS như JWT đăng nhập. Một transaction được store ký hợp lệ **không** tự giải quyết ai hưởng Pro trong FieldNotes.

### 23.2. Cross-platform access nếu chính sách cho phép

Với account-based service được mua hợp lệ và **store rules/terms cho phép**, backend có thể trả entitlement PRO cho cùng FieldNotes account trên Android và iOS. Nhưng:
- không tự tạo App Store transaction từ một purchase Play;
- không gộp receipts của hai store thành một transaction;
- không hiện external purchase link có thể vi phạm store policy;
- restore/paywall phải giải thích mua ở store nào;
- không cấp Pro của A cho B chỉ vì dùng chung điện thoại.

### 23.3. Mua trùng ở hai cửa hàng

Nếu user đã có Play Monthly và tiếp tục mua Apple Annual, có thể có **hai subscription billing nguồn khác nhau**. Backend tính quyền từ cả hai, nhưng hủy/hoàn tiền phải qua store gốc. UI có thể cảnh báo nguy cơ trả phí trùng theo quyền truy cập đang có; không âm thầm hủy thay user.

### 23.4. Family Sharing và chuyển quyền

Apple Family Sharing, Play family policies và chuyển quyền giữa account FieldNotes có điều kiện khác nhau. Không tạo chính sách “gia đình dùng chung” chỉ từ email giống họ hoặc thiết bị. Nếu cần transfer, có quy trình xác thực, audit, chống replay receipt và tuân thủ store rules.

### 23.5. Logout khi sheet vẫn mở

~~~text
T0 A mở mua Pro, attempt A-1.
T1 Store sheet vẫn mở.
T2 A logout; B login.
T3 Store trả PURCHASED/verified transaction.
T4 Backend nhận evidence kèm attempt A-1.
T5 Verify store + account binding.
T6 Grant cho A nếu đủ điều kiện, KHÔNG grant cho B.
T7 App session B fetch entitlement riêng của B.
~~~

Nếu chưa chứng minh account owner, trả **NeedsResolution** và hướng dẫn đăng nhập đúng account/support, không cấp cho account hiện tại theo cảm tính.

## 24. Offline-first và UI nói đúng trạng thái

### 24.1. Bảng UI state

| UI state | Thông điệp | Mở Pro mới? |
|---|---|---|
| **Idle** | “Chọn gói phù hợp” | Không |
| **SheetOpened** | “Đang xử lý trong cửa hàng” | Không |
| **PendingPayment** | “Thanh toán hoặc duyệt đang chờ” | **Không** |
| **UserCancelled** | “Bạn đã hủy lần mua này” | Không cấp mới; giữ quyền cũ |
| **VerificationNeeded** | “Đang xác minh giao dịch” | Không cấp mới |
| **VerifiedActive** | “Pro đã được kích hoạt” | **Có** theo backend |
| **VerificationUnavailable** | “Chưa thể kiểm tra, thử lại khi có mạng” | Không cấp mới |
| **AccountMismatch** | “Đăng nhập tài khoản đã mua để khôi phục” | Không gắn sang B |
| **Expired** | “Pro đã hết hạn” | Không cho tính năng Pro mới |
| **Grace** | “Gia hạn thanh toán đang được xử lý” | Theo verified store grace |
| **Revoked** | “Quyền mua này không còn hiệu lực” | Không cấp từ transaction này |
| **RestoreNoResults** | “Chưa tìm thấy giao dịch phù hợp” | Không tự tạo purchase |

### 24.2. Verify server lỗi không phải user cancel

Một Google/Apple API 503 khác việc user nhấn Back. UI cung cấp **Thử lại, Xem trạng thái, Khôi phục, Liên hệ hỗ trợ**, không ép mua lần hai. Nếu app có store evidence nhưng backend offline, giữ **VerificationNeeded** và durable retry, không hiển thị “Bạn chưa mua” như một sự thật cuối.

### 24.3. Offline cache phải bounded

Một user có PRO **đã verified từ trước** có thể dùng offline trong một window hợp lệ tùy product policy. Cache cần account, source, expiry, issuedAt, verification provenance và thời gian refresh. Không dựa vào device clock để gia hạn mãi; không để cache của A bật Pro cho B; không cấp quyền mới từ purchase sheet khi verification chưa có.

### 24.4. Khả năng hỗ trợ và accessibility

Thông điệp pending/cancel/failed/active phải có text/VoiceOver/TalkBack semantics, không chỉ spinner/màu. Paywall hiển thị giá, kỳ hạn, auto-renew/trial disclosures theo store. Nút **Khôi phục mua hàng** và liên kết quản lý subscription dễ tìm; error có Support ID đã redacted.

### 24.5. Đừng bắt user mua lại vì timeout

Khi user báo đã trả tiền nhưng app chưa mở Pro, ưu tiên **requery/reconcile**, không tự mở sheet mua khác. Có nút **“Tôi đã mua”/“Khôi phục”**. Refund không do app tự hứa chỉ vì backend chưa verify được; xử lý theo store policy và support.

## 25. Security, privacy và chính sách thanh toán

### 25.1. Threat model

| Nguy cơ | Biện pháp |
|---|---|
| Client tự đặt isPro=true | Backend verified entitlement, server-side access control |
| Replay Play token | Unique transaction ID và account binding |
| Replay StoreKit signed JWS | Verify signature, bundle/env/product/revocation |
| PENDING bị gán PAID | Verify store current state |
| Fake RTDN/App Store webhook | Google Pub/Sub source auth/Apple JWS verification |
| Webhook trễ/trùng | Current-state fetch, versioned ledger |
| Sandbox receipt dùng production | Tách store environment và keys |
| Account switch trong purchase | PurchaseAttempt ID/appAccountToken/obfuscated account hints |
| Play/Apple credentials lộ trong app | Backend secrets manager và IAM least privilege |
| Device time bị sửa | Store/server timestamps, bounded offline |
| Offline mãi để giữ Pro | Expiry/refresh window rõ |
| Refund sau khi dùng credits | Ledger adjustments/audit, không double-grant |

### 25.2. Không nhúng server secrets trong ứng dụng

Google Play Developer API service-account credentials và App Store Connect API key/JWT signer chỉ ở backend. Purchase tokens/JWS từ device cũng là **dữ liệu nhạy cảm**, không log thô trên crash analytics, gửi vào URL query hoặc dán công khai lên support ticket. Server mã hóa/giới hạn access, có key rotation và data retention.

### 25.3. Store policy phụ thuộc thị trường và thời điểm

Các quy tắc Google Play/App Store cho **digital goods**, payment alternatives, external offers/linking, trial disclosure, cancellation, refund và loại sản phẩm miễn trừ có thể thay đổi theo **store program, region, product và thời điểm**. Khi phát hành phải kiểm policies hiện hành; không dùng payment web flow để lách native Billing/StoreKit chỉ vì SDK khó xử lý pending.

### 25.4. Privacy của dữ liệu mua

Purchase token, transaction ID, originalTransactionId, appAccountToken và lịch sử gói có thể liên kết tới người dùng. Cần purpose/retention, logging redaction và account ACL. Support chỉ nhận reference đã hash/ẩn, không cần thẻ ngân hàng hoặc raw signed transaction.

### 25.5. Store cancellation và account deletion không phải một tác vụ

App có thể cung cấp đường **Quản lý thuê bao** tới store theo OS/policy. Đăng xuất/xóa account FieldNotes **không nhất thiết hủy auto-renew** ở Google/Apple; phải nói rõ cho user và hướng dẫn quyền quản lý phù hợp. Ngược lại, user hủy auto-renew **không tự xóa dữ liệu** hoặc logout khỏi ứng dụng.

## 26. Ma trận kiểm thử mua hàng và entitlement

Các bảng là **test plan**, không phải kết quả đã chạy. Một test PASS cần **build/app ID, Billing Library hoặc StoreKit version, sản phẩm/test store account, backend environment, steps, Expected, Observed và evidence**. Một fake callback UNIT PASS **không chứng minh tiền thật đã được thu hoặc cửa hàng đã gửi notification**.

### 26.1. Google Play Billing — 20 ca

| ID | Tình huống | Expected |
|---|---|---|
| **A01** | launchBillingFlow trả OK | Chỉ coi UI sheet được mở, không grant Pro |
| **A02** | BillingResult.USER_CANCELED | Không tạo quyền mới, giữ entitlement cũ |
| **A03** | PENDING qua payment method được hỗ trợ | Không grant/ack, UI chờ |
| **A04** | PENDING sau đó PURCHASED khi app đóng | RTDN/query + server verify rồi grant |
| **A05** | PENDING hết hạn/tự hủy | Không grant, cập nhật UI theo verified state |
| **A06** | onPurchasesUpdated nhận PURCHASED | Queue verification, không bật local isPro |
| **A07** | onPurchasesUpdated + query cùng token | Một entitlement grant |
| **A08** | App kill sau thanh toán trước callback | Query purchases + server reconcile phục hồi |
| **A09** | Query trả lỗi SERVICE_UNAVAILABLE | VerificationUnavailable, không revoke tùy tiện |
| **A10** | ProductDetails/offer token lỗi hoặc unavailable | Không tự bịa giá hoặc product |
| **A11** | Server verify token PENDING | Không grant dù client cố gọi |
| **A12** | Token của package/product khác | Reject, không bind account |
| **A13** | Token đã bind User A, B replay | AccountMismatch, không grant B |
| **A14** | Non-consumable verified PURCHASED chưa ack | Grant idempotent, ack đúng deadline |
| **A15** | Ack sau grant bị 503 | Retry/monitor, không double grant |
| **A16** | Consumable C1 callback 3 lần | +credits đúng một lần, consume theo policy |
| **A17** | Subscription cancel auto-renew còn paid period | Pro còn tới expiry nếu không revoked |
| **A18** | Subscription hold/grace/expired | Access theo current store state/policy |
| **A19** | RTDN duplicate/out-of-order | Fetch current Play state, idempotent |
| **A20** | Refund/voided purchase | Reconcile/revoke đúng nguồn, không xóa source khác |

### 26.2. StoreKit 2 / App Store — 20 ca

| ID | Tình huống | Expected |
|---|---|---|
| **I01** | Product.products trả list không có product | UI unavailable, không tự định giá |
| **I02** | Product.purchase trả .userCancelled | Không tạo mới, giữ entitlement cũ |
| **I03** | Product.purchase trả .pending (Ask to Buy) | Không grant, theo dõi updates |
| **I04** | Ask to Buy được duyệt sau khi app tắt | Transaction.updates/currentEntitlements phục hồi |
| **I05** | User A pending, B login trước approval | Không grant B |
| **I06** | .success(.unverified) | Không cấp, log an toàn và support |
| **I07** | .success(.verified) | Backend verify bundle/env/product/account |
| **I08** | Verified transaction đã expired | Không tự Active từ success |
| **I09** | Verified transaction có revocationDate | Không grant source đã revoked |
| **I10** | Transaction.updates + purchase() cùng T1 | Một ledger grant |
| **I11** | App chết sau grant trước finish() | Reprocess/finish an toàn, không double grant |
| **I12** | Backend 503 khi verify signed JWS | VerificationNeeded/retry, không Active từ UI |
| **I13** | currentEntitlements không chứa consumable đã finish | Credits lấy từ backend ledger |
| **I14** | AppStore.sync user bấm Restore | Sync theo store account; không tự cấp khi mismatch |
| **I15** | User hủy auto-renew, paid period còn hạn | Vẫn có Pro theo verified expiry |
| **I16** | Grace/billing retry/expired | Quyền theo store state, không chỉ app wall clock |
| **I17** | App Store Server Notification V2 bị gửi lại | Verify JWS, dedupe/reconcile |
| **I18** | Apple REFUND đến trước old purchase callback | Current state thắng, không re-grant |
| **I19** | Family Sharing access bị revoke | Thu hồi source/đối soát |
| **I20** | Sandbox JWS đi vào production verifier | Reject/quarantine env mismatch |

### 26.3. Backend, quyền sử dụng và UX — 20 ca

| ID | Tình huống | Expected |
|---|---|---|
| **B01** | Client tự gửi isPro=true | Backend không chấp nhận làm quyền |
| **B02** | Google purchase token sai product | Không grant Pro sai SKU |
| **B03** | Store verification timeout sau khi DB commit | Retry idempotent, không grant hai lần |
| **B04** | RTDN và client cùng token đến đồng thời | Unique transaction/entitlement grant |
| **B05** | Subscription renewed khi app không chạy | Server cập nhật expiry qua store |
| **B06** | Cancel auto-renew trước paid expiry | Không revoke ngay |
| **B07** | Refund một trong hai nguồn Pro | Source kia vẫn cấp Pro nếu còn hạn |
| **B08** | User đổi store account, giữ app account | Restore theo binding/policy, không suy mất hết |
| **B09** | User A logout B login lúc purchase pending | Không giao A entitlement cho B |
| **B10** | Consumable pack +5, callback ba lần | +5 một lần, không +15 |
| **B11** | User tiêu 2/5 credits rồi refund | Áp adjustment/review có audit |
| **B12** | Google ack deadline sắp hết, worker lỗi | Alert/retry, không chờ UI app mở |
| **B13** | StoreKit transaction unverified | Không skip verification vì user gửi screenshot |
| **B14** | App offline trong lúc mua mới | Không Active mới từ sheet; retry verify |
| **B15** | Pro đã verified và user offline | Cache bounded, không mở cho account B |
| **B16** | Server API nói Expired, local isPro=true | Server/current evidence thắng |
| **B17** | Fake webhook gửi REFUND không chữ ký | Không revoke từ request giả |
| **B18** | Token/JWS xuất hiện raw trong crash analytics | Security test block release |
| **B19** | UI support khi purchase state unknown | Có Retry/Restore/support ID, không ép mua lại |
| **B20** | Accessibility/localized paywall | Giá/chu kỳ/trial/status dễ đọc, không dark pattern |

**Tổng 60 ca:** A01–A20, I01–I20, B01–B20. Không đổi expected giữa Android và iOS: **Google Play acknowledge/consume khác StoreKit finish**, **Play PENDING khác Ask to Buy**, và mỗi provider có notification/verification API riêng.

### 26.4. Mẫu hồ sơ test

~~~text
TEST_ID            : PURCHASE-A04
APP_BUILD          : [Android package/build]
BILLING_SDK        : [version]
PLAY_ACCOUNT       : [test account alias only]
APP_ACCOUNT        : USER-A
PRODUCT            : pro_monthly
PURCHASE_TOKEN     : [fingerprint, không ghi raw]
EVENT_1            : PENDING
APP_STATE          : process terminated
EVENT_2            : store later PURCHASED
BACKEND_VERIFICATION: [recorded current store status]
EXPECTED           : no Pro before PURCHASED; one grant after verify
OBSERVED           : [điền khi chạy]
EVIDENCE           : redacted server ledger, query, UI capture
STATUS             : NOT_RUN
~~~

### 26.5. Kiểm thử từng tầng

- **Unit:** state transitions, UI text, idempotency, account mismatch, expiry, credit grants.
- **Android integration:** BillingClient callbacks/query/ack/consume với test purchases, reconnect, process death.
- **iOS StoreKit Testing:** Xcode StoreKit configuration, Sandbox/TestFlight, Ask to Buy, Transaction.updates/finish.
- **Server integration:** Play API, Apple JWS verifier, Pub/Sub/App Store Notification V2 signatures, retries, ledger constraints.
- **Hardware/store lifecycle:** app background/killed, mạng mất, checkout thực trong môi trường test, refund/renewal/offer behavior.
- **Security:** tokens/JWS replay, forged webhook, cross-account binding, sandbox/prod isolation, logging.
- **Accessibility:** pending/cancel/success/restore readable với VoiceOver/TalkBack và ngôn ngữ local.

**Không test thanh toán bằng cách tự tạo purchase token/JWS giả rồi coi store đã trả tiền**. Các fake events giúp kiểm logic nhưng không là evidence store acceptance.

## 27. Bài tập FieldNotes: pending, hủy và hoàn tất nhưng chưa được cấp quyền

### 27.1. Dữ kiện chung của bài thực hành

FieldNotes dùng subscription **PRO** và consumable **PDF_EXPORT_PACK** (mỗi pack **+5 credits**). Backend đã có **Google Play Developer API và App Store Server API/JWS verification** cho môi trường thử nghiệm. Mọi ID, ngày giờ, trạng thái dưới đây là **fixture**, không phải mua hàng thật.

**Quy tắc sản phẩm được cho trước:**
1. Store purchase state **PENDING** hoặc StoreKit **.pending** **không cấp quyền**.
2. Android PURCHASED/StoreKit .verified là **bằng chứng cần gửi backend**, chưa mở quyền chỉ từ callback UI.
3. Backend kiểm đúng store, product, app, environment, account binding, expiry/revocation, idempotency.
4. Chỉ **sau verified + ledger commit** mới cấp Pro/credits.
5. Google Play purchase cần acknowledge/consume đúng contract, iOS verified transaction được finish sau durable fulfillment.
6. Server ACK/entitlement ledger là nguồn quyền; Store UI không là read receipt hay user account mapping.
7. **Ba ca A/B/C độc lập**: không cộng dồn account, token, credits, dates của ca khác.
8. Một transaction consumable đã verified có unique source key, cấp **+5 credits đúng một lần** dù callback/restore lặp.
9. Subscription cancel auto-renew **không tự tước quyền đã trả tiền còn hạn**, refund/revocation được xử lý theo evidence.
10. Bất kể có Pro hay không, user vẫn được xem/sửa các phiếu Free offline mà product cam kết.

### 27.2. Ca A — Google Play PENDING trở thành PURCHASED khi app đóng

User **USER-A** chưa có Pro, chọn **pro_monthly** trên Android. Store dùng token **PLAY-P100**. Timeline đã cho (cùng ngày và timezone):

~~~text
09:00 User chọn Mua Pro, Google Play trả PENDING.
09:02 App đóng; local UI state không còn active.
09:30 User hoàn tất thanh toán.
      Google Play thay trạng thái PLAY-P100 thành PURCHASED.
09:35 Backend nhận RTDN, hỏi Developer API.
      Developer API xác minh đúng package/product/USER-A,
      PURCHASED và grant PRO trong ledger.
09:36 Backend thử acknowledge PLAY-P100, bị 503 tạm.
10:10 Retry acknowledge thành công.
10:15 USER-A mở lại FieldNotes.
      queryPurchasesAsync trả PLAY-P100 PURCHASED.
      App gửi token lên backend lần nữa.
      Backend kiểm unique transaction, không grant lại.
~~~

Giả sử quyền Pro theo product vẫn còn hiệu lực ở 10:15. Không có refund, account switch hay giao dịch thứ hai. **Cả hai API responses của server verify và ack đã nêu là facts của đề**, không phải do UI suy đoán.

**Câu hỏi A:**
1. Lúc 09:00 có được mở Pro không?
2. Lúc 09:35 server có được grant không, vì sao?
3. 09:36 ack lỗi 503 có buộc thu hồi quyền vừa grant ngay không?
4. Có bao nhiêu **unique purchased tokens** và bao nhiêu **entitlement grants** sau 10:15?
5. Có bao nhiêu **acknowledge attempts** được nêu và thời gian từ PURCHASED đến ack success?
6. Query ở 10:15 có tạo thêm tháng Pro hoặc gói mới không?
7. Nếu RTDN bị mất, đường nào vẫn giúp app phục hồi quyền?
8. Có thể coi USER-A nhấn “Mua thành công” ở 09:00 là bằng chứng paid không?

### 27.3. Ca B — StoreKit Ask to Buy được duyệt sau khi đổi tài khoản

Đây là ca **độc lập**. Trên iPhone của **USER-A**, một subscription **PRO_ANNUAL** đã được backend verified Active, expiry theo store là **2027-01-31**. USER-A thử mua **PDF_EXPORT_PACK**, StoreKit trả **.pending** do Ask to Buy. Timeline:

~~~text
10:00 USER-A bắt đầu mua PDF_EXPORT_PACK.
      StoreKit returns .pending.
10:30 USER-A logout, USER-B login trên cùng iPhone.
11:00 Ask to Buy được duyệt.
      App Store transaction T-501 cho PDF_EXPORT_PACK
      là verified, có app-account binding thuộc USER-A.
11:05 Transaction.updates quan sát T-501 khi B đang login.
11:06 Backend xác minh JWS, product và account binding.
      Backend grant +5 credits cho USER-A, 0 cho USER-B.
11:10 Transaction.updates hoặc restore xử lý lại T-501.
      Ledger unique key chặn duplicate grant.
11:11 App finish T-501 sau durable fulfillment.
~~~

Giả sử transaction không bị refund, Apple verification đúng bundle/environment, và **USER-B không có subscription/credits riêng**. Một lần mua khác không liên quan của USER-A đã bị user **.userCancelled**, không có transaction mới từ lần đó.

**Câu hỏi B:**
1. USER-A có bị mất Pro Annual khi PDF Pack .pending không?
2. 10:00 có được cộng 5 credits không?
3. 11:05 app đang login B, có được tự cộng credits cho B không?
4. 11:06 A được cộng bao nhiêu credits; 11:10 callback lặp cộng thêm bao nhiêu?
5. Tổng số unique StoreKit transactions trong case liên quan pack?
6. Khi nào hợp lý để finish transaction T-501?
7. UserCancelled lần mua khác có làm Pro Annual của A hết hạn không?
8. Nếu B tự gửi JWS T-501 lên backend, response entitlement phải như thế nào?

### 27.4. Ca C — hủy tự gia hạn, hoàn tiền một nguồn, quyền nguồn còn lại

Ca này **độc lập**. Tài khoản **USER-C** được product/store terms cho phép hưởng cùng entitlement **PRO** từ hai cửa hàng. Có hai subscriptions đã verified, không còn nguồn Pro nào khác:

| Source | Trạng thái verified | Expiry theo store | Thay đổi |
|---|---|---|---|
| **PLAY-ANNUAL-C** | Active purchased period | **2027-02-01** | Auto-renew tắt ngày **2026-12-15** |
| **APPLE-MONTHLY-C** | Active trước refund | **2026-12-31** | Apple refund/revoke ngày **2026-12-20** |

Ngày đánh giá của đề là **2026-12-22**. Giả định refund Apple đã được backend xác minh và **không có chargeback/refund Play**. Ngoài ra USER-C mua một **PDF_EXPORT_PACK** riêng qua Play, token **PLAY-CREDIT-9**, backend verified PURCHASED và đã cấp **+5 credits** một lần. Sau đó có **3 deliveries** của cùng token (listener, query, RTDN), và USER-C đã dùng **2 credits** tạo hai báo cáo.

**Câu hỏi C:**
1. Đến 2026-12-22 PRO có Active không? Nguồn nào cấp?
2. Việc tắt auto-renew của Play ngày 2026-12-15 có tắt Pro ngay không?
3. Apple refund một nguồn có tắt Pro dù Play Annual còn hạn không?
4. Nếu không có purchase/renewal mới, từ sau expiry **2027-02-01** entitlement Pro thế nào?
5. Ba lần xử lý token PLAY-CREDIT-9 có được cấp 15 credits không?
6. Sau hai lần tiêu credits, số credits còn là bao nhiêu?
7. Nếu server nhận lại Apple REFUND sau RTDN Play, có được ghi một boolean isPro=false không?
8. Ngày giờ trên thiết bị USER-C sai lệch 2 ngày có được dùng để đổi expiry verified không?

### 27.5. Bài nộp kỹ thuật

Ngoài trả lời ba ca:
1. Vẽ ba state machines riêng **UI / store / entitlement**.
2. Phân biệt Android launchBillingFlow OK, PENDING, PURCHASED và USER_CANCELED.
3. Phân biệt StoreKit success verified/unverified, pending, userCancelled và throws.
4. Viết pseudocode Android BillingClient listener + queryPurchasesAsync khi app start/resume.
5. Viết pseudocode StoreKit purchase + Transaction.updates + currentEntitlements.
6. Thiết kế server verify Google Play token và signed StoreKit JWS.
7. Phân biệt acknowledge/consume và Transaction.finish.
8. Viết schema token/transaction ledger + unique constraints.
9. Xử lý payment completed khi app terminated.
10. Thiết kế recovery khi backend verify thành công nhưng response timeout.
11. Tách user cancel purchase với cancel subscription renewal.
12. Phân biệt Grace/OnHold/Expired/Revoked với một boolean.
13. Tính unique grants, acknowledge attempts và duration Ca A.
14. Tính credits và account binding Ca B.
15. Tính union entitlements/credits Ca C.
16. Chọn **12 test cases** ở mục 26 có Expected/Observed/evidence.
17. Thiết kế offline cache có bounded expiry.
18. Nêu server notification verification/reconciliation và duplicate delivery.
19. Viết UX strings cho Pending/VerificationUnavailable/Restore/Active.
20. Viết 10 release gates về server grant/account/credit/refund/billing policies.

## 28. Đáp án tự đối chiếu và phân tích số học

### 28.1. Ca A: không cấp trước PURCHASED

- **09:00:** token ở **PENDING** → **0 quyền Pro mới**.
- **09:30:** store chuyển PURCHASED, nhưng app đang tắt; server cần evidence hợp lệ.
- **09:35:** backend đã verify current state, product, package, account và commit grant → **Pro Active** theo đề.
- **09:36:** acknowledge 503 là lỗi tạm của thao tác completion, không làm rollback grant verified ngay; cần retry/monitor.
- **10:10:** acknowledge success sau **40 phút** kể từ PURCHASED (09:30 đến 10:10).
- **10:15:** queryPurchasesAsync thấy token lần nữa, idempotency trả đúng entitlement; **không thêm gói/thời hạn**.

| Chỉ tiêu | Đáp án |
|---|---:|
| **Unique purchased tokens** | **1** (PLAY-P100) |
| **Durable Pro grants** | **1** |
| **Acknowledge attempts được nêu** | **2** (503 rồi success) |
| **Elapsed purchase→ack success** | **40 phút** |
| **Grant từ PENDING lúc 09:00** | **0** |
| **Duplicate grant ở 10:15** | **0** |

Nếu RTDN không đến, app vẫn có **queryPurchasesAsync khi mở** và backend verify, hoặc periodic reconciliation nếu backend lưu pending token. Không bịa trạng thái đã thanh toán từ sheet đóng.

### 28.2. Ca B: giao dịch thuộc USER-A không chuyển qua USER-B

USER-A có **PRO_ANNUAL Active đến 2027-01-31** từ nguồn verified, nên PDF Pack .pending **không làm mất Pro**. Tại 10:00 chưa có transaction verified cấp credits → **0 pack credits mới**.

At 11:05 transaction T-501 verified nhưng app session đang là **B**: không grant B. Backend ở 11:06 đối chiếu app-account binding và cấp **+5 credits cho A**, **0 cho B**. 11:10 nhận cùng transaction lần nữa → **+0 credits mới**, không +10. Chỉ **một unique StoreKit transaction T-501** liên quan pack. Sau durable fulfillment, transaction được finish ở 11:11 theo đề. .userCancelled từ một flow khác không revoke Annual.

| Chỉ tiêu | Đáp án |
|---|---:|
| **A Pro Annual Active** | **Có** |
| **Credit grant lúc .pending** | **0** |
| **A pack credits verified** | **5** |
| **B pack credits** | **0** |
| **Duplicate extra credit** | **0** |
| **Unique pack transaction** | **1** |
| **Annual expiry A** | **2027-01-31** |

Nếu B replay JWS của A, server trả **AccountMismatch/NeedsSupport** thay vì chuyển credits sang B. Nếu appAccountToken không đủ bằng chứng, phải gắn qua authenticated purchase attempt/account policy và yêu cầu support, không đoán.

### 28.3. Ca C: entitlement là union các nguồn còn hạn

Ngày **2026-12-22**, Apple monthly đã refund/revoke ngày 20, nhưng **Play Annual vẫn Active tới 2027-02-01**. Việc Play auto-renew tắt từ 15/12 không tước quyền của paid period. Vì vậy USER-C **vẫn Pro Active từ PLAY-ANNUAL-C**.

Từ sau expiry **2027-02-01**, nếu không có nguồn Pro Active/grace hợp lệ hoặc renewal mới, Pro trở **Expired** theo store effective boundary. Không dùng giờ thiết bị sai 2 ngày để sửa expiry.

PDF pack PLAY-CREDIT-9 được verified/fulfilled một lần: **+5 credits**, dù có **3 deliveries**. User tiêu **2 credits** → **3 credits còn lại**.

| Chỉ tiêu | Đáp án |
|---|---:|
| **Pro Active ngày 2026-12-22** | **Có** |
| **Nguồn còn Active** | **Play Annual** |
| **Nguồn Apple đã refund** | **Không cấp quyền** |
| **Đổi auto-renew sang Off** | **Không revoke paid period** |
| **Credit grants của PLAY-CREDIT-9** | **1** |
| **Total earned credits từ token** | **5** |
| **Spent credits** | **2** |
| **Remaining credits** | **3** |

Một Apple REFUND đến muộn chỉ revoke **source Apple**, không đặt isPro=false cho cả user nếu vẫn có Play Annual Active. Không tự kết luận mất notes/attachments khi hết Pro.

### 28.4. Tổng kết ba ca độc lập

~~~text
Ca A:
  PENDING -> no grant.
  Purchased + verified -> one Pro grant.
  Ack failed 503 -> retry.
  Ack success 40 minutes after PURCHASED.
  Duplicate query -> zero extra grants.

Ca B:
  Existing Annual Pro remains Active.
  Ask to Buy pending -> zero new credits.
  One verified T-501 -> A +5, B +0.
  Duplicate update -> +0.
  Finish after durable fulfillment.

Ca C:
  Apple source refunded.
  Play Annual paid period still Active.
  Pro remains Active on 2026-12-22.
  One Pack token, 3 observations -> 5 credits once.
  Two exports -> 3 credits remaining.
~~~

### 28.5. Thang đánh giá

| Nhóm | Trọng số | Điều kiện đạt |
|---|---:|---|
| **Đúng trạng thái pending/cancel/success** | 25% | Không grant từ UI/PENDING; không revoke vì cancel flow |
| **Server verification và account binding** | 20% | Token/JWS verified đúng app/account/product |
| **Idempotency và lifecycle completion** | 20% | Một grant, ack/finish đúng transaction |
| **Bài toán phép tính/expiry/credits** | 15% | 40 phút, 5 credits và union nguồn chính xác |
| **Subscriptions/refunds/offline** | 10% | Không tắt quyền sớm/giữ quá hạn |
| **Test, UX, security** | 10% | Có Expected/Observed, không lộ raw tokens |

Tổng **100%**. Không đạt nếu dùng **BillingResult.OK hoặc StoreKit .pending để cấp Pro**, gắn giao dịch của User A cho B, hoặc cộng +5 credits mỗi lần nhận callback trùng.

## 29. Anti-patterns thường gặp trong purchase flow

1. **Bật Pro khi launchBillingFlow trả OK**, nhầm mở sheet với trả tiền.
2. **Bật Pro khi Google Play báo PENDING**, bỏ qua phương thức thanh toán chậm.
3. **Bật Pro khi StoreKit trả .pending**, bỏ qua Ask to Buy.
4. **Set isPro=true sau khi purchase sheet đóng**, không kiểm store evidence.
5. **Coi USER_CANCELED là lỗi thanh toán gian lận**, hiển thị cảnh báo quá mức.
6. **Xóa entitlement cũ khi user hủy một purchase flow mới**.
7. **Đồng nhất hủy auto-renew với refund ngay lập tức**.
8. **Coi Apple .success(.unverified) như verified** vì UI đã hiện dấu tích.
9. **Coi StoreKit verified local là quyền server cho mọi app account**.
10. **Nhận purchase token Android bất kỳ rồi cấp Pro**, không gọi Developer API.
11. **Verify đúng token nhưng bỏ packageName/productId**, cấp sai sản phẩm.
12. **Không kiểm sandbox/production** và trộn transaction IDs giữa môi trường.
13. **Không kiểm appAccountToken/account binding**, cấp quyền cho session hiện tại dù khác người mua.
14. **Sử dụng obfuscatedAccountId như JWT đăng nhập** dù nó chỉ là hint liên kết.
15. **Gắn cùng token với nhiều account** vì người dùng chia sẻ thiết bị.
16. **Không xử lý duplicate onPurchasesUpdated + queryPurchasesAsync**, cấp hai lần.
17. **Không quan sát Transaction.updates**, bỏ lỡ Ask to Buy hoàn tất sau restart.
18. **Tạo nhiều Transaction.updates Tasks trong mỗi SwiftUI View**, double processing.
19. **Chỉ dùng onPurchasesUpdated, không query purchases khi app start/resume**.
20. **Coi Play RTDN body là store state cuối**, không hỏi Developer API.
21. **Coi App Store Server Notification type là quyền cuối**, không verify signedPayload.
22. **Cho HTTP webhook vô danh tự revoke/grant entitlement**, không xác minh nguồn.
23. **Ghi trạng thái theo event đến cuối cùng**, bị event cũ overwrite refund mới.
24. **Thêm 30 ngày theo device clock khi thấy success**, không dùng store expiry.
25. **Coi subscription cancel auto-renew là expired ngay**, tước paid period.
26. **Coi billing retry luôn còn Pro**, không kiểm grace/hold/expiry state.
27. **Coi account hold như grace Active** trong mọi cấu hình.
28. **Giữ isPro=true trong local preferences vĩnh viễn**, bỏ refund/revoke.
29. **Gọi acknowledge cho purchase PENDING**, sai thời điểm.
30. **Không acknowledge purchase đã granted đúng hạn**, có nguy cơ refund/revoke.
31. **Coi acknowledge success là quyền vĩnh viễn**, bỏ lifecycle subscription.
32. **Consume PDF credits trước khi backend durable grant**, có thể mất fulfilment.
33. **Cấp credits lại sau consume** khi client query hoặc restore lặp.
34. **Không finish StoreKit transaction sau fulfillment**, tạo nhiều unfinished events không được xử lý.
35. **Finish trước khi có đường phục hồi durable fulfillment**, user có thể mất quyền.
36. **Không phân biệt StoreKit finish với Google Play acknowledge/consume**.
37. **Đếm một subscription renewal thành một consumable credit pack**, sai entitlement.
38. **Tạo Pro hai lần từ upgrade linked tokens**, không xử lý replacement chain.
39. **Coi một refund source là đủ set isPro=false cho account có source khác Active**.
40. **Không xử lý consumable refund/void**, giữ credits không có policy/audit.
41. **Coi UI screenshot “Paid” là bằng chứng đủ để cấp quyền**.
42. **Ép user mua lại ngay khi backend 503**, không restore/reverify.
43. **Bắt người dùng bật notifications** mới nhận được server subscription update.
44. **Đưa Play Developer service account/Apple API .p8 vào mobile app**, lộ secrets.
45. **Log raw purchase token, signed JWS hoặc store account identity** vào analytics.
46. **Dùng local wall-clock sai để kéo dài offline license**, không bounded cache.
47. **Coi AppStore.sync là lệnh phải gọi mỗi khi mở app**, gây prompt không cần.
48. **Không test sandbox, pending, refund, app kill và account switch**, chỉ thử một successful payment.
49. **Viết PASS cho test fake response chưa chạy trên store test account**, nhầm evidence.
50. **Không có cách Restore/Support khi người dùng đã trả tiền nhưng Pro chưa kích hoạt**, làm tăng mua trùng.

## 30. Checklist trước khi phát hành

### 30.1. Sản phẩm, giá và người dùng

- [ ] Product IDs/types/entitlements được map rõ ở Google Play Console và App Store Connect.
- [ ] Giá, chu kỳ, trial/intro offers lấy từ ProductDetails/StoreKit Product đúng vùng.
- [ ] UI nêu recurring charge, cancellation và eligibility theo store rules.
- [ ] Có user action rõ trước khi mở native purchase sheet.
- [ ] Đã phân biệt Pro subscription, non-consumable và PDF credit consumable.
- [ ] Có nút Restore/Đồng bộ giao dịch và kênh hỗ trợ.
- [ ] Không gắn app account sai khi user đổi phiên trong purchase flow.
- [ ] Không ép user mua lại do timeout hoặc server 503.
- [ ] Không tự thu thông tin thẻ/OTP ngoài store billing nếu không có policy phù hợp.
- [ ] Free features và dữ liệu người dùng vẫn được bảo toàn khi Pro hết hạn.

### 30.2. Android Play Billing

- [ ] Billing Library version đáp ứng Play Console policy tại thời điểm release.
- [ ] BillingClient lifecycle/connect/reconnect được quản lý đúng.
- [ ] ProductDetails/offer tokens lấy từ store, kiểm availability/eligibility.
- [ ] launchBillingFlow OK **không grant**.
- [ ] onPurchasesUpdated tách PENDING/PURCHASED/USER_CANCELED/error.
- [ ] queryPurchasesAsync cho INAPP/SUBS lúc app start/resume/reconnect phù hợp.
- [ ] PENDING không grant/ack/consume.
- [ ] PURCHASED evidence được gửi backend verify.
- [ ] Backend kiểm packageName, productId, store state, account, expiry.
- [ ] Subscription state có grace/hold/expired/refund/linked tokens.
- [ ] Acknowledge/consume có owner và retries đúng deadline.
- [ ] Consumable credits có unique source transaction grant.
- [ ] RTDN Pub/Sub receiver được bảo vệ và dedupe.
- [ ] RTDN trigger current-state Developer API query, không tự quyết quyền.
- [ ] Refund/voided purchase có reconciliation và adjustment policy.
- [ ] Reinstall/Play account change có restore/error UX đúng.
- [ ] Không giữ entitlement theo local boolean vĩnh viễn.

### 30.3. iOS StoreKit 2

- [ ] App Store Connect products/subscription group/capabilities đúng app.
- [ ] Product.products trả localized prices/terms và unavailable state có fallback.
- [ ] Product.purchase tách success verified/unverified, pending, userCancelled, error.
- [ ] Ask to Buy pending không grant.
- [ ] Transaction.updates observer chạy ở app scope, không tạo nhiều Task trùng.
- [ ] currentEntitlements và unfinished transactions được xử lý khi cần.
- [ ] StoreKit transaction.productID/expiry/revocation/environment được kiểm.
- [ ] appAccountToken/account binding chống grant cho user đang login sai.
- [ ] Signed JWS được backend verify chữ ký và bundle/product/environment.
- [ ] Transaction.finish sau durable fulfillment với retry recovery phù hợp.
- [ ] App Store Server Notifications V2 verify signedPayload/nested evidence.
- [ ] Apple API/notifications đối soát renewal/grace/refund/revoke.
- [ ] AppStore.sync chỉ theo user-initiated restore khi phù hợp.
- [ ] Sandbox/production/TestFlight/Xcode StoreKit tests không bị trộn credentials.
- [ ] Không coi auto-renew off hoặc userCancelled là mất Pro cũ ngay.
- [ ] Không gọi .verified từ test local là lời hứa server entitlement luôn Active.

### 30.4. Backend, ledger và bảo mật

- [ ] Store credentials chỉ ở backend với IAM/key rotation/secrets management.
- [ ] Identity duy nhất gồm store, app, environment, transaction/token ID.
- [ ] Backend verify current store evidence, không tin client product/account claims.
- [ ] Account binding kiểm từ authenticated session và purchase attempt/hints.
- [ ] DB unique grant tránh double-credits và duplicate entitlement periods.
- [ ] Backend status có Pending/Active/Grace/Expired/Revoked/NeedsVerification.
- [ ] Event đến trùng/muộn/out-of-order không overwrite current verified state.
- [ ] Entitlement từ nhiều nguồn được tính hợp nhất, không last-event-wins.
- [ ] Ack/consume/finish statuses và deadlines có retry/alert.
- [ ] Consumable credit adjustments/refund và đã tiêu dùng có audit policy.
- [ ] Offline cache có expiry/owner/source, không cấp mới từ UI.
- [ ] Raw purchase tokens/JWS/user payment details được redacted.
- [ ] Webhooks xác minh source trước grant/revoke.
- [ ] Restore/account transfer có fraud guard, không lộ data account khác.
- [ ] Backend gate PRO APIs, không chỉ kiểm isPro trên client.
- [ ] Có periodic reconciliation nếu RTDN/server notification bị mất.

### 30.5. Test evidence và release gates

- [ ] Có test report theo build, SDK, store account/environment, expected/observed/evidence.
- [ ] Test pending sau app kill rồi được duyệt, cả Play và StoreKit.
- [ ] Test user cancel với entitlement cũ còn active.
- [ ] Test unknown outcome/server 503/timeout sau DB commit.
- [ ] Test purchase replay, account switch, duplicate listener/webhook.
- [ ] Test ack/consume/finish retries và deadline phù hợp store.
- [ ] Test renewals, grace, hold, cancel auto-renew, expiry, refunds.
- [ ] Test subscription replacement/upgrade linked tokens.
- [ ] Test restored entitlement sau reinstall và đa thiết bị.
- [ ] Test VoiceOver/TalkBack, giá/terms và pending messages.
- [ ] **Chặn release** nếu BillingResult.OK/.pending bật Pro.
- [ ] **Chặn release** nếu .unverified/JWS chưa verify vẫn grant.
- [ ] **Chặn release** nếu giao dịch A có thể cấp quyền cho B.
- [ ] **Chặn release** nếu duplicate callbacks cấp credits/Pro lặp.
- [ ] **Chặn release** nếu current refunded/expired state bị ghi đè bởi evidence cũ.
- [ ] **Chặn release** nếu không có quy trình acknowledge/finish bền vững.
- [ ] **Chặn release** nếu không có restore/reconciliation khi callback không đến.
- [ ] **Chặn release** nếu credentials backend lộ trong mobile binary.
- [ ] **Chặn release** nếu chính sách store/paywall/disclosure chưa được đối chiếu.
- [ ] **Chặn release** nếu subscription mất hiệu lực làm app xóa dữ liệu user không có lý do.

## 31. Nguồn chính thức và quy trình kiểm lại phiên bản

Tài liệu dưới đây là nguồn để đối chiếu API, backend state và chính sách cửa hàng. Các liên kết **không phải bằng chứng** bài mẫu FieldNotes đã được chạy end-to-end; khi triển khai phải kiểm version thực của **Billing Library, Google Play Developer API, StoreKit, App Store Server API, iOS deployment target và store policy**.

### 31.1. Google Play Billing / Android

- [Google Play Billing integration guide — Android Developers](https://developer.android.com/google/play/billing/integrate)
- [Google Play Billing Library release notes](https://developer.android.com/google/play/billing/release-notes)
- [One-time products lifecycle — Google Play Billing](https://developer.android.com/google/play/billing/lifecycle/one-time-products)
- [Subscription lifecycle — Google Play Billing](https://developer.android.com/google/play/billing/lifecycle/subscriptions)
- [Google Play Billing subscriptions](https://developer.android.com/google/play/billing/subscriptions)
- [Real-time Developer Notifications overview](https://developer.android.com/google/play/billing/rtdn-reference)
- [Google Play Billing testing](https://developer.android.com/google/play/billing/test)
- [BillingClient API reference](https://developer.android.com/reference/com/android/billingclient/api/BillingClient)
- [Purchase API reference](https://developer.android.com/reference/com/android/billingclient/api/Purchase)
- [Google Play Developer API](https://developers.google.com/android-publisher/api-ref/rest)
- [purchases.subscriptionsv2.get API reference](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.subscriptionsv2/get)
- [Voided Purchases API](https://developers.google.com/android-publisher/voided-purchases)
- [Google Play payments policy](https://support.google.com/googleplay/android-developer/answer/9858738)

### 31.2. Apple StoreKit 2 và App Store server

- [In-App Purchase overview — Apple Developer](https://developer.apple.com/in-app-purchase/)
- [StoreKit framework](https://developer.apple.com/documentation/storekit)
- [Product — StoreKit](https://developer.apple.com/documentation/storekit/product)
- [Transaction — StoreKit](https://developer.apple.com/documentation/storekit/transaction)
- [Transaction.updates](https://developer.apple.com/documentation/storekit/transaction/updates)
- [Transaction.currentEntitlements](https://developer.apple.com/documentation/storekit/transaction/currententitlements)
- [StoreKit testing in Xcode](https://developer.apple.com/documentation/xcode/setting-up-storekit-testing-in-xcode)
- [Testing In-App Purchases with Sandbox](https://developer.apple.com/documentation/storekit/testing-in-app-purchases-with-sandbox)
- [App Store Server API](https://developer.apple.com/documentation/appstoreserverapi)
- [App Store Server Notifications](https://developer.apple.com/documentation/appstoreservernotifications)
- [App Store Server Library](https://github.com/apple/app-store-server-library-swift)
- [App Store Review Guidelines: In-App Purchase](https://developer.apple.com/app-store/review/guidelines/#in-app-purchase)
- [Apple App Store subscription guidance](https://developer.apple.com/app-store/subscriptions/)

### 31.3. Quy trình cập nhật khi SDK hoặc policy đổi

1. Xác định target Android và **Play Billing Library version/Play Console deadline** tại thời điểm release; điều chỉnh PendingPurchasesParams, ProductDetails/query callbacks theo compiler.
2. Kiểm lại Play policies cho digital goods, base plans/offers và các chương trình thanh toán theo quốc gia.
3. Kiểm Developer API subscription state/lineItems/expiryTime, refund/voided responses và acknowledgment rules.
4. Test Google Play Pending→Purchased sau process death, app resume, RTDN mất hoặc duplicate.
5. Xác định iOS deployment target/StoreKit 2 API availability, StoreKit Testing, Sandbox/TestFlight/Production paths.
6. Kiểm Product.purchase result cases, Transaction.updates, currentEntitlements, unfinished và finish behavior trong SDK thật.
7. Xác minh App Store signed transaction/JWS verification, Server API và Notifications V2 schema/signature; không tin payload giả.
8. So policy appAccountToken/obfuscatedAccountId với account binding, privacy và hỗ trợ chuyển account.
9. Rà grace/hold/cancel auto-renew/expired/refund và giao dịch hai cửa hàng trong entitlement ledger.
10. Rà store UX disclosures, pricing, restoration, support flow và accessibility.
11. Ghi bản chạy test có Expected/Observed, account test alias, store response đã redacted và unique transaction count.
12. Giữ hồ sơ version/known limitations để không suy sandbox success bảo đảm production.

### 31.4. Những câu phải tự trả lời trước khi triển khai

- Giao dịch **PENDING** có tự biến thành PRO không? **Không.**
- User nhấn Cancel mua pack có làm mất gói Pro cũ không? **Không.**
- BillingResult.OK khi mở sheet có chứng minh thanh toán thành công không? **Không.**
- StoreKit .success(.verified) có đủ để grant Pro cho **bất kỳ account đang login** không? **Không.**
- Callback mất khi app tắt có làm mất quyền mua hợp lệ mãi mãi không? **Không nếu có restore/reconciliation.**
- Token/JWS giống nhau xử lý ba lần có cấp credits ba lần không? **Không nếu ledger unique và idempotent.**
- Refund của một subscription có xóa mọi entitlement từ cửa hàng khác không? **Không, phải tính quyền từ từng source.**
- Acknowledge/finish có thể bị bỏ qua vì backend đã grant không? **Không, phải hoàn tất đúng store contract.**
- Backend verify API tạm lỗi có cho phép app tự bật Pro từ UI spinner không? **Không.**
- Offline có cho phép một bản quyền **đã verified trước đó** dùng tiếp trong bounded window không? **Có thể, theo product policy và expiry**, không tạo quyền mua mới.

**Kết luận:** Một luồng mua **đang chờ, bị hủy hoặc hoàn tất** cần được giải thích bằng **ba lớp trạng thái riêng: UI, store transaction và backend entitlement**. Trên Android, xử lý **PENDING/PURCHASED/USER_CANCELED, queryPurchasesAsync, purchase token verification, acknowledge/consume và RTDN**. Trên iOS, xử lý **StoreKit .pending/.userCancelled/.success verified/unverified, Transaction.updates/currentEntitlements, finish và App Store Server Notifications**. Ở cả hai nền tảng, quyền Pro phải được **xác minh đúng store/app/product/account, lưu idempotent, đối soát renewal/refund, bảo vệ khi mất mạng hoặc đổi tài khoản**, và **tuyệt đối không được cấp chỉ vì màn hình thanh toán trông như đã thành công**. Đó là tiêu chí cốt lõi trước khi phát hành.
