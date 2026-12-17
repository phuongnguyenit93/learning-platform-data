# Thực hiện acknowledge hoặc consume trên Android và finish giao dịch trên iOS sau khi xác minh, cấp quyền bền vững

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích **vì sao xác minh giao dịch, cấp quyền lợi, lưu quyền bền vững và báo hoàn tất cho cửa hàng** là những việc khác nhau, phải có thứ tự và khả năng phục hồi.
- Phân biệt **Google Play acknowledge**, **Google Play consume** và **StoreKit 2 Transaction.finish()**: mục đích, đối tượng áp dụng, thời điểm gọi và hệ quả nếu bỏ qua.
- Xử lý Android `Purchase.PurchaseState.PENDING` và iOS `Product.PurchaseResult.pending` mà **không cấp quyền sớm**, không nhầm với user cancel hay lỗi network.
- Dùng backend tin cậy để xác minh `purchaseToken` qua **Google Play Developer API**; dùng StoreKit 2 `VerificationResult`/JWS và **App Store Server API/Notifications V2** để kiểm trạng thái Apple phù hợp.
- Xây dựng **purchase ledger**, **entitlement ledger** và **outbox** có unique keys, transaction DB, idempotency, retry/backoff và chống mất quyền khi app/process chết.
- Thiết kế cấp **non-consumable**, **consumable credit** và **subscription entitlement** khác nhau; không coi consume như thao tác “dùng hết quyền” theo nghĩa người dùng.
- Nhận diện khác biệt giữa **mua lần đầu, renewal, nâng/hạ gói, grace period, account hold, refund, revoke và restore**, không chỉ nhìn một Boolean `isPremium`.
- Tổ chức Android BillingClient/Kotlin và iOS StoreKit 2/Swift theo mô hình **client phát hiện giao dịch → backend xác minh/cấp bền vững → store completion**.
- Viết test cho crash ở mọi điểm ngắt: trước/sau DB commit, trước/sau acknowledge/consume/finish, delivery lặp, hai thiết bị, đổi tài khoản và thông báo refund muộn.
- Kiểm nghiệm đúng sandbox/license tester, test server notifications, đối chiếu purchase lifecycle và có dashboard cho giao dịch **đã cấp quyền nhưng chưa hoàn tất store**.

## 1. Bối cảnh: ba loại hàng hóa trong ứng dụng Field Inspection

Trong học phần **MOBILE_APPLICATION_DEVELOPMENT**, ta xét ứng dụng Android/iOS giả định **Field Inspection**, phục vụ kỹ thuật viên quản lý phiếu kiểm tra thiết bị, ảnh hiện trường, lưu offline và đồng bộ. Sản phẩm có ba quyền lợi số **giả định** để minh họa vòng đời giao dịch; đây không phải catalog thực, bảng giá, hay khẳng định hình thức thanh toán đó luôn phù hợp mọi điều khoản store/loại khách hàng.

| Mã sản phẩm minh họa | Loại business | Quyền người mua được nhận | Lưu ý |
| --- | --- | --- | --- |
| `inspection_pro_lifetime` | Non-consumable | Mở khóa bộ báo cáo nâng cao vĩnh viễn khi còn quyền | Không consume trên Google Play |
| `photo_export_10` | Consumable | Cộng 10 lượt xuất ảnh vào ví/tài khoản | Chỉ grant đúng một lần mỗi giao dịch |
| `field_team_monthly` | Auto-renewable subscription | Mở khóa tính năng nhóm khi còn thời hạn/trạng thái cho phép | Renewal, grace, hold, refund thay đổi quyền |

Các mã product ở hai cửa hàng có thể được tạo riêng nhưng ánh xạ về **business benefit** chung. Team phải rà **Google Play Payments policy, Apple App Review Guidelines và các ngoại lệ theo khu vực/loại hàng hóa** trước khi triển khai mua bán, không tự giả rằng bất kỳ sản phẩm/dịch vụ nào cũng được hoặc buộc phải bán bằng IAP.

### 1.1. Dữ liệu tình huống độc lập

Ba giao dịch giả định:

~~~text
G-P1: Android, non-consumable, token=T-ANDROID-001,
      product=inspection_pro_lifetime, state=PURCHASED.

G-P2: Android, consumable, token=T-ANDROID-002,
      product=photo_export_10, state=PURCHASED.

A-T1: iOS StoreKit 2, transactionID=900001,
      product=field_team_monthly, verification=.verified.
~~~

**Tất cả IDs và tokens trên là synthetic.** Token/transaction IDs thật phải được xử lý như identifiers có giá trị bảo mật, không log toàn bộ hoặc nhúng vào tài liệu công khai. Các ca học tập **độc lập** nếu không nói rõ có liên hệ.

### 1.2. Thứ tự xử lý cốt lõi

~~~text
Store reports candidate transaction
  -> Verify with trusted store evidence
  -> Check product, app identity, environment, user ownership
  -> Decide eligible benefit / quantity / subscription period
  -> Commit durable purchase + entitlement ledger once
  -> Make benefit available to current authorized user
  -> Notify store purchase processed:
       Android non-consumable/subscription: acknowledge
       Android consumable: consume (also acknowledges)
       iOS verified StoreKit transaction: finish
  -> Reconcile later refunds, renewals and state changes
~~~

Mỗi mũi tên có thể gặp timeout hoặc crash. **Thiết kế đúng không đòi mọi bước phải thành công trong cùng một lần mở ứng dụng**; nó đòi lưu đủ bằng chứng bền vững để retry mà không cấp trùng và không quên hoàn tất store.

### 1.3. Bốn câu hỏi phải trả lời cho từng giao dịch

1. **Giao dịch có thực và đã hoàn tất thanh toán chưa?** Trạng thái PENDING không giống PURCHASED.
2. **Giao dịch dành cho app, môi trường, product và tài khoản nào?** Không tin dữ liệu product/price do client tự khai.
3. **Quyền lợi đã được cấp và ghi bền vững chưa?** Nếu backend chết sau trả 200, còn truy vết được không?
4. **Store đã được thông báo xử lý xong chưa?** Nếu chưa, hệ thống nào retry trước thời hạn hoặc khi app mở lại?

### 1.4. Yêu cầu nghiệm thu xuyên suốt

- Không cấp `inspection_pro_lifetime` khi Google Play chỉ trả **PENDING**.
- `photo_export_10` được cộng **đúng 10 lượt, một lần cho một purchase token**, kể cả khi FCM/RTDN/client gửi thông tin lặp.
- Android non-consumable/subscription được **acknowledge** sau cấp quyền; consumable được **consume** sau ghi bền vững, không gọi cả hai một cách tùy tiện.
- iOS **chỉ finish transaction đã verified** sau khi entitlement được cấp và lưu bền vững theo mô hình đã chọn.
- Store completion thất bại không làm mất purchase ledger; retry idempotently và có alert/triage.
- Refund/revoke/expiry làm entitlement được tính lại theo thông tin store đáng tin cậy; không dùng trạng thái “đã acknowledge” làm bằng chứng sở hữu vĩnh viễn.
- App chưa mở lại nhiều ngày vẫn có con đường backend nhận/reconcile giao dịch Android; iOS server notifications giúp cập nhật quyền server dù app offline, còn việc `finish()` trên thiết bị cần được phục hồi khi app hoạt động.

## 2. Từ “đã thanh toán” đến “được quyền dùng”: năm lớp khác nhau

### 2.1. Năm lớp trạng thái

| Lớp | Ai sở hữu nguồn tin? | Ví dụ |
| --- | --- | --- |
| **Store transaction** | Google Play / App Store | PURCHASED, verified transaction, renewal |
| **Verification** | Server/client validator dựa bằng chứng store | Purchase hợp lệ cho đúng app/product/environment |
| **Purchase ledger** | Backend của sản phẩm | Ghi nhận một token/transaction duy nhất |
| **Entitlement** | Backend/domain policy | U7 có Pro, 10 credits, active subscription |
| **Store completion** | Billing/StoreKit API | Android ACK/consume; iOS finish |

Không gộp tất cả thành một field `purchaseSuccess=true`. Một store transaction đã PURCHASED nhưng **backend chưa ghi quyền** không được coi đã hoàn tất delivery; một ACK thành công nhưng **quyền chưa cấp** là lỗi có thể khiến khách mất quyền lợi.

### 2.2. Ba công việc store completion không giống nhau

| Thao tác | Nền tảng | Áp dụng | Ý nghĩa chính |
| --- | --- | --- | --- |
| **Acknowledge** | Google Play | Non-consumable, subscription purchases cần ACK | Xác nhận app đã xử lý/trao quyền, tránh tự refund vì chưa ACK |
| **Consume** | Google Play | Consumable one-time product | Báo giao hàng đã xử lý **và** cho phép mua lại cùng product |
| **finish()** | StoreKit 2 | Transaction sau khi app đã cung cấp quyền lợi/dịch vụ | Báo StoreKit workflow của transaction đã hoàn tất |

**Consume trên Google Play cũng thực hiện yêu cầu acknowledgment.** Không consume non-consumable hoặc subscription. **StoreKit 2 không có API tương đương “consume purchase token” để làm một sản phẩm repurchasable**; consumable Apple được quyết định bởi product type và delivery logic.

### 2.3. Acknowledge ≠ cấp quyền

Sau Google Play ACK:

~~~text
Google Play knows the purchase was processed.
But Google Play does not create our user's cloud entitlement row.
~~~

App phải tự ghi durable entitlement vào backend/repository đúng account. ACK **không mở khóa tự động** dữ liệu trả phí trên mọi thiết bị, và cũng không có nghĩa subscription sẽ active mãi mãi.

### 2.4. Consume ≠ trừ credits người dùng

Google Play consume là thao tác **đóng vòng đời mua của một consumable token và cho phép mua lại**. Nó **không** đồng nghĩa trừ 10 credits khi user sử dụng tính năng xuất ảnh. Ứng dụng cần hai ledgers khác nhau:

~~~text
Purchase credit grant:
  +10 credits once for T-ANDROID-002.

Business usage:
  -1 credit each authorized export (separate command).
~~~

Nếu trộn consume với logic “dùng một credit”, ứng dụng có thể làm mất quyền/làm cho user không mua lại được đúng cách.

### 2.5. finish() ≠ “xác thực chữ ký”

Trên Apple, `VerificationResult.verified(transaction)` là **kết quả kiểm chứng**; `await transaction.finish()` là **bước xác nhận đã giao quyền lợi**. Gọi finish không biến một transaction unverified thành verified, không hủy subscription, không thay server receipt/JWS verification, và không phải phương thức để refund.

### 2.6. Entitlement ≠ một dòng “đã mua” bất biến

Với subscription:

~~~text
Purchase completed.
First billing period active.
Renewal succeeds -> period extends.
Renewal fails -> grace/hold according to store and policy.
Refund/revoke -> access may be withdrawn.
~~~

Do đó backend phải có **validity window, product/plan, store status/revocation**, không dùng `isPremium = true` vĩnh viễn kể từ lần mua đầu.

## 3. Chọn kiến trúc client/server và nơi hoàn tất giao dịch

### 3.1. Mô hình khuyến nghị khi sản phẩm có backend

~~~mermaid
flowchart TD
    USER["User starts purchase"] --> OS["Google Play Billing / StoreKit 2"]
    OS --> APP["Native app purchase callback or listener"]
    APP --> SERVER["Trusted backend verify request"]
    OS --> NOTIFY["Store server notification / API state"]
    NOTIFY --> SERVER
    SERVER --> VALID{"Verified and eligible?"}
    VALID -->|No| REJECT["Pending / reject / investigate; no entitlement"]
    VALID -->|Yes| DB[("Purchase + entitlement ledger transaction")]
    DB --> ACK["Durable completion job/state"]
    ACK --> PLAY["Android acknowledge / consume via Play API"]
    ACK --> IOS["iOS app receives persisted grant, finish()"]
    DB --> READ["Account-based entitlement API"]
    READ --> APP
    PLAY --> MON["Retry / reconciliation / metrics"]
    IOS --> MON
~~~

Lưu ý: Trên Android có **backend Play Developer API** để acknowledge/consume độc lập với client. Trên StoreKit 2, thao tác `Transaction.finish()` thuộc transaction trên thiết bị; backend vẫn có thể xác minh JWS, cập nhật entitlement và nhận App Store Server Notifications V2. Không tự giả server có một REST endpoint Apple “finish giao dịch” tương đương.

### 3.2. Client-only có thể chạy nhưng rủi ro khác

Ứng dụng không có backend có thể thực hiện `BillingClient.acknowledgePurchase`/`consumeAsync` và kiểm giao dịch StoreKit 2 trên thiết bị, cấp quyền local và persist phù hợp. Tuy nhiên:

- Ít khả năng đối chiếu nhiều thiết bị/tài khoản.
- Khó bảo vệ consumable credits dùng ở cloud khi device offline.
- Không có server worker tự retry Android nếu app không quay lại.
- Khó phản ứng kịp refund/revocation nếu chỉ kiểm khi app mở.
- Độ tin cậy khi app bị xóa/reinstall kém đối với dữ liệu consumable đã giao.

**Bài này tập trung phương án backend-ledger**, vì mục tiêu là **cấp quyền bền vững**. Client-only được đề cập như fallback kiến trúc có giới hạn, không phải một code path đồng thời với backend completion.

### 3.3. Quyết định một nơi sở hữu acknowledge/consume

Nếu backend đã được giao trách nhiệm thực hiện Play ACK/consume, **client không nên tự đua gọi cùng thao tác ngay sau callback**, bởi hai bên có thể gặp token đã được xử lý và tạo race khó chẩn đoán. Dùng một owner, idempotent state machine và kiểm trạng thái store khi retry. Nếu chọn client-only, giữ client làm owner.

### 3.4. Client không có quyền tự khai “purchase valid”

Sai:

~~~json
{
  "productId": "field_team_monthly",
  "paid": true,
  "premiumUntil": "2099-01-01"
}
~~~

Backend không được tạo entitlement chỉ vì JSON từ app nói `paid=true`. Phải nhận bằng chứng mà store cung cấp (Google purchase token hoặc Apple signed JWS), truy vấn/verify với authority phù hợp và **tự tính product, state, expiry, owner**.

### 3.5. Vòng đời quyền không phụ thuộc màn paywall

Giao dịch có thể phát sinh/cập nhật khi:

- App đang ở màn khác.
- App vừa bị OS khởi động lại.
- Người dùng hoàn tất pending payment sau vài giờ.
- Subscription gia hạn ở server khi app không chạy.
- Người dùng mua trên thiết bị khác hoặc ngoài app theo store support.
- Refund, revoke hoặc account hold.

Không gắn toàn bộ logic xử lý vào callback của một nút “Mua ngay” mà không có listener/reconciliation.

## 4. Android: vòng đời trạng thái PURCHASED, PENDING và canceled

### 4.1. Những trạng thái nào cho phép grant?

| Trạng thái Play Billing | Có cấp quyền ngay? | Có ACK/consume ngay? | Hướng xử lý |
| --- | --- | --- | --- |
| `Purchase.PurchaseState.PENDING` | **Không** | **Không** | Lưu candidate Pending, chờ cửa hàng xác nhận |
| `Purchase.PurchaseState.PURCHASED` | Chỉ sau verify và durable grant | Có, sau grant | Chuyển vào backend validation/ledger/completion |
| Không hoàn thành/hủy purchase flow | Không | Không | Hiển thị canceled/error theo response |
| Purchase đã được ACK | Không cấp lại nếu cùng token | Không ACK trùng | Reconcile entitlement, đánh dấu completion đã được xử lý |
| Purchase bị refund/revoked/voided | Thu hồi/điều chỉnh theo policy | Không ACK như giao dịch mới | Xử lý notification + API state |

`BillingResponseCode.USER_CANCELED` là phản hồi từ flow, **không phải** một purchase đã PURCHASED. Nếu user hủy khi đang trả tiền, không tạo entitlement hoặc tự “gỡ” một quyền đã được cấp hợp lệ từ giao dịch khác.

### 4.2. Pending payment có thể hoàn tất khi app không chạy

~~~text
T0: User chọn phương thức thanh toán chậm.
T1: Billing callback reports PENDING.
T2: App bị kết thúc.
T3: Payment hoàn tất ngoài ứng dụng.
T4: Play state trở thành PURCHASED.
T5: Backend RTDN hoặc app query phát hiện.
T6: Verify -> durable grant -> acknowledge/consume.
~~~

Không đợi callback của màn paywall T0 mãi mãi. Theo Google, **cửa sổ 3 ngày cần acknowledge bắt đầu khi chuyển sang PURCHASED**, không tính thời gian còn PENDING.

### 4.3. Android BillingClient cần nhiều điểm phát hiện giao dịch

- `PurchasesUpdatedListener` khi người dùng mua trong flow và app nhận callback.
- `queryPurchasesAsync()` khi kết nối lại hoặc app trở lại trạng thái có thể sync.
- **Real-time Developer Notifications (RTDN)** khi Google Play thông báo backend về trạng thái mới.
- Backend Play Developer API reconciliation khi RTDN đến trễ, sai thứ tự hoặc mất.
- Với một số **out-of-app/cross-sell purchase** mà client không thấy trong `queryPurchasesAsync()`, cần backend xử lý qua RTDN/Play Developer API theo hướng dẫn mới của Google.

**Không xem mỗi nguồn là một giao dịch khác nhau**. Chúng có thể cùng báo một purchase token; dùng idempotency ở ledger.

### 4.4. Thời hạn acknowledge production và test

Theo hướng dẫn Google Play đang áp dụng:

- Với giao dịch cần acknowledge, **thường phải xử lý trong 3 ngày kể từ trạng thái PURCHASED**, nếu không store có thể tự hoàn tiền/thu hồi.
- Đối với **license testers**, cửa sổ hoàn tiền vì chưa acknowledge được rút xuống **vài phút**; tài liệu test one-time product nêu **3 phút**, tài liệu test subscriptions có mốc acknowledgment rút ngắn riêng. Luôn kiểm tài liệu test cho **loại purchase và phiên bản** đang sử dụng.
- Không lợi dụng “còn 3 ngày” để trì hoãn cấp quyền. Hãy xử lý ngay sau xác minh/cấp bền vững, theo dõi SLA và có worker retry.

**Không ACK giao dịch bị từ chối vì verify/fraud/fulfillment**. Google hướng dẫn xử lý refund/revoke chủ động qua API phù hợp thay vì cố đợi cửa sổ ACK hết; công việc này cần permission, audit và chính sách hỗ trợ khách hàng.

### 4.5. Acknowledge subscription chỉ khi cần

Các lần mua subscription mới/tạo purchase token cần ACK theo trạng thái API; **renewals thông thường không cần ACK lại**. Các tình huống đổi gói, mua lại hoặc deferred replacement cần xem **token mới, thời điểm hiệu lực, line items và acknowledgement state** theo API phiên bản đang dùng; đừng áp quy tắc “mỗi RTDN renewal phải ACK”.

### 4.6. Xác minh source of truth ở backend

Client `Purchase.purchaseState` và `Purchase.isAcknowledged` là **tín hiệu** để gửi candidate, không là nguồn duy nhất để backend cấp quyền. Trên server, query Google Play Developer API theo token và package, kiểm:

- Store có purchase hợp lệ và trạng thái đã hoàn tất.
- `productId`/product lines và quantity do store trả, không do UI khai.
- `packageName` và app identity kỳ vọng.
- Thời điểm, expiry, cancellation/refund, acknowledgement/consumption state.
- Account association hoặc obfuscated account ID khi có/được thiết lập đúng; fallback restore với quy tắc ownership.
- Token chưa từng bị gắn cho một account khác không được phép.

### 4.7. Không dùng orderId làm khóa duy nhất

Google nhắc rõ **không phải mọi purchase đều có orderId**. Dùng **purchase token** làm idempotency key và giữ mapping theo `store + environment + package/product context`. Không chấp nhận một token được submit bởi hai người dùng rồi cấp entitlement gấp đôi.

## 5. Android: acknowledge cho non-consumable và subscription

### 5.1. Luồng G-P1

~~~mermaid
sequenceDiagram
    participant A as Android App
    participant B as Backend
    participant DB as Durable Database
    participant P as Google Play API
    A->>B: Submit candidate token T-ANDROID-001
    B->>P: Query purchase by package/token
    P-->>B: PURCHASED, expected product, not revoked
    B->>DB: Atomic ledger + entitlement grant + completion job
    DB-->>B: Commit success
    B-->>A: Access granted, delivery recorded
    B->>P: Acknowledge purchase if unacknowledged
    P-->>B: Success / already acknowledged / retryable error
    B->>DB: Mark completion observed or retry scheduled
~~~

Luồng này có **commit quyền trước ACK**. Nếu app chết ngay sau khi user thấy purchase success, backend vẫn có job ACK. Nếu backend crash sau commit nhưng trước Play call, outbox vẫn còn; nếu response ACK bị mất, worker query lại state để xử lý idempotent.

### 5.2. Non-consumable

Một lần mua `inspection_pro_lifetime` trao một entitlement dài hạn. Sau khi backend xác minh token:

1. Tạo purchase ledger record nếu token chưa tồn tại.
2. Ghi/ensure entitlement `report_pro` cho account đúng.
3. Commit trong transaction DB.
4. Ghi task `play_acknowledge` với key duy nhất.
5. Worker gọi Play Developer API nếu ACK state chưa complete.
6. Khi user mở app khác thiết bị, đọc entitlement từ backend hoặc restore từ store.

**Không gọi consume** cho non-consumable chỉ vì muốn “dọn token”; điều đó có thể khiến store cho mua lại sản phẩm vốn chỉ nên sở hữu một lần.

### 5.3. Subscription lần mua đầu

Một subscription `field_team_monthly` có:

~~~text
purchaseToken
subscription/basePlan/offer
subscriptionState
lineItems / expiryTime
acknowledgementState
linkedPurchaseToken when applicable
~~~

Backend verify **trạng thái quyền tại hiện tại**, bao gồm thời hạn/trạng thái gia hạn. Sau đó ghi entitlement time-bounded theo policy, enqueue ACK nếu giao dịch/token yêu cầu. Không gắn quyền vĩnh viễn cho user chỉ vì ACK một kỳ đầu thành công.

### 5.4. Google Play Developer API phía server

Theo kiểu product:

| Sản phẩm | Query kiểm chứng hiện hành | Store completion |
| --- | --- | --- |
| One-time non-consumable | Product purchase API, ưu tiên phiên bản V2 nếu phù hợp | `purchases.products.acknowledge` |
| One-time consumable | Product purchase API, kiểm consumption state | `purchases.products.consume` |
| Subscription | `purchases.subscriptionsv2.get` cho trạng thái/các line items hiện hành | `purchases.subscriptions.acknowledge` khi required |

**Lưu ý naming/version:** Google có API products V2 phục vụ trạng thái chi tiết trong khi phương thức acknowledge/consume có đường endpoint `purchases.products.*`. Không tự suy rằng endpoint kiểm chứng V2 và endpoint completion V2 có cùng tên. Kiểm API reference mới nhất trong dự án.

### 5.5. Không gọi ACK trước grant bền vững

Phản ví dụ:

~~~text
Play reports PURCHASED.
Backend calls acknowledge -> success.
Backend crashes before insert entitlement.
User sees "paid" but account has no Pro.
~~~

Đây là lỗi không thể giải bằng việc chờ store gửi lại một purchase chưa ACK (vì nó **đã được ACK**). Có thể khôi phục bằng reconciliation purchase history, nhưng thiết kế đúng là **ghi durable grant + completion job trước ACK**.

### 5.6. Thao tác ACK phải retry đúng cách

~~~text
Job key: play:ack:T-ANDROID-001
State: READY -> IN_FLIGHT -> COMPLETED
Failure temporary: RETRY_AT timestamp with backoff
Already acknowledged: reconcile -> COMPLETED
Token invalid/refunded: investigate/reconcile; no repeated blind calls
~~~

Không coi timeout Play API là “chắc chắn ACK thất bại”: request có thể đã tới store nhưng response mất. Query acknowledgement state trước hoặc sau khi retry, thay vì gọi liên tục và tạo cảnh báo giả.

### 5.7. ACK không bảo vệ khỏi refund hoặc revoke về sau

User có thể yêu cầu hoàn tiền/chargeback hoặc subscription hết hạn. Backend phải lắng nghe **RTDN/Voided Purchases** và query trạng thái store để điều chỉnh quyền. Không suy `acknowledgementState=ACKNOWLEDGED` → `entitlement=ACTIVE forever`.

## 6. Android: consume cho consumable và chống cấp credits hai lần

### 6.1. Đúng loại hàng hóa

`photo_export_10` là consumable: mỗi giao dịch được mua hợp lệ trao **10 export credits**; user có thể mua lại sau khi giao dịch trước được store ghi nhận đã consume. Đừng nhầm với:

- User dùng một lượt export sau khi đã mua.
- User hủy subscription.
- User restore non-consumable.
- User nhận voucher từ hệ thống doanh nghiệp.

Đây là các command/domain changes khác, không phải `BillingClient.consumeAsync`.

### 6.2. Luồng G-P2 và transaction DB

~~~text
T-ANDROID-002 verified PURCHASED for photo_export_10.
BEGIN DB TRANSACTION
  INSERT purchase(store, token, account, product, kind=consumable)
      ON CONFLICT DO NOTHING
  IF inserted:
      INSERT credit_ledger(+10, originToken=T-ANDROID-002)
      UPDATE credit_account with +10 exactly once
      INSERT completion_job(consume, T-ANDROID-002)
COMMIT
Call Play consume API from completion worker.
~~~

Nếu hai requests cùng token đến gần nhau từ app và RTDN, **unique constraint + DB transaction** bảo đảm chỉ một credit grant; một process-local mutex không bảo vệ nhiều backend instances.

### 6.3. Đừng consume trước khi ghi credits bền vững

Sai:

~~~text
T0: consume(T-ANDROID-002) succeeds.
T1: app/backend crashes.
T2: credits were not written anywhere durable.
T3: query owned purchases may not list consumed purchase as active.
~~~

User đã trả tiền nhưng không nhận credits, trong khi khả năng tìm lại token từ client hạn chế hơn. Nếu ledger đã commit trước T0, hệ thống vẫn có bằng chứng và credits sau crash.

### 6.4. Một lần consume, một lần grant

Mô hình đúng khi có retry:

~~~text
Client A submits token -> backend grants +10, commits.
RTDN submits same token -> unique constraint, no +10 again.
Worker consumes token -> store confirms.
Worker restarts -> sees completed job, no new grant.
User buys same product again -> new store token -> new +10.
~~~

**Cùng productId không có nghĩa cùng purchase**. Mỗi lần mua lại hợp lệ có token/transaction riêng; ngược lại cùng token được gửi 20 lần chỉ tương ứng một lần grant.

### 6.5. Consume đã ACK

Google Play quy định **consume hoàn thành yêu cầu acknowledgment** cho one-time consumable. Vì thế:

~~~text
Consumable:
  verify -> durable grant -> consume
~~~

không thiết kế thành:

~~~text
Consumable:
  verify -> durable grant -> acknowledge -> consume
~~~

một cách mặc định. Một call completion do backend điều phối là đủ và phản ánh đúng lifecycle của sản phẩm. Nếu state đã consumed từ trước, cần kiểm ledger để chắc quyền đã cấp; **consumed** không nên tự bị coi là lỗi khiến cấp thêm.

### 6.6. Client-only consumeAsync

Trong app không có server, có thể gọi `BillingClient.consumeAsync(ConsumeParams, ConsumeResponseListener)` sau xác minh phù hợp và ghi quyền local bền vững. Nhưng dùng một lần callback `onConsumeResponse` thành công để cộng credits trực tiếp vào memory sẽ không đạt yêu cầu durable; data phải chống lặp qua restart/restore theo rủi ro product.

### 6.7. Refund một consumable đã được sử dụng

Khi user đã dùng 8/10 credits rồi refund toàn bộ giao dịch, không được âm thầm trừ 10 vào tài khoản và tạo số dư âm không kiểm soát nếu business chưa có policy. Cần quyết định:

- Thu hồi credits **chưa dùng** phát sinh từ token đó khi có thể truy vết.
- Nếu đã dùng credits, ghi risk/audit/dispute theo policy.
- Cân nhắc tài khoản gian lận/abuse, không tự thu hồi các quyền đã mua bằng token khác.
- Thông báo cho user minh bạch, tránh xử phạt lặp do RTDN trùng.

Thời điểm refund và xử lý credits tiêu thụ là chính sách sản phẩm, không phải `consumeAsync` tự làm thay.

## 7. Android: Kotlin client chỉ phát hiện và chuyển giao candidate

### 7.1. Vai trò tối thiểu của client trong kiến trúc có backend

Client:

1. Kết nối BillingClient đúng lifecycle.
2. Khi mở paywall, query ProductDetails và khởi chạy flow theo SDK hiện hành.
3. Lắng nghe PurchasesUpdatedListener.
4. Nếu PENDING, hiển thị đang chờ thanh toán và không cấp quyền.
5. Nếu PURCHASED, gửi token qua authenticated endpoint tới backend.
6. Re-query purchases khi app khởi động/kết nối lại và nhận đồng bộ quyền từ server.
7. Không tự gọi acknowledge/consume nếu server đã là owner.

### 7.2. Kotlin callback tối giản

~~~kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.BillingResult
import com.android.billingclient.api.Purchase
import com.android.billingclient.api.PurchasesUpdatedListener

interface PurchaseCandidateSink {
    fun submitPurchasedToken(token: String)
    fun notePendingPurchase()
    fun notePurchaseCanceled()
    fun noteBillingError(responseCode: Int)
}

fun createPurchaseListener(
    sink: PurchaseCandidateSink
): PurchasesUpdatedListener =
    PurchasesUpdatedListener { result: BillingResult,
                               purchases: List<Purchase>? ->
        when (result.responseCode) {
            BillingClient.BillingResponseCode.OK -> {
                for (purchase in purchases.orEmpty()) {
                    when (purchase.purchaseState) {
                        Purchase.PurchaseState.PURCHASED ->
                            sink.submitPurchasedToken(
                                purchase.purchaseToken
                            )

                        Purchase.PurchaseState.PENDING ->
                            sink.notePendingPurchase()

                        else -> Unit
                    }
                }
            }

            BillingClient.BillingResponseCode.USER_CANCELED ->
                sink.notePurchaseCanceled()

            else -> sink.noteBillingError(result.responseCode)
        }
    }
~~~

**Đây chỉ là adapter phát hiện trạng thái**, chưa phải một màn BillingClient hoàn chỉnh. `PurchaseCandidateSink.submitPurchasedToken` phải enqueue một công việc gửi bằng **TLS + app authentication**, lưu queue phù hợp nếu mạng mất, không log token, và không tự cấp credits tại callback. Đừng tạo một coroutine scope không có lifecycle rồi để nó chết mất candidate.

### 7.3. Không dùng ProductDetails từ client làm chứng cứ giá trị

Client biết sản phẩm nào đang hiển thị, nhưng backend phải đối chiếu product ID, quantity, package, state và offer/base plan với **store response**. Không để client gửi:

~~~json
{
  "purchaseToken": "T-ANDROID-002",
  "quantity": 1000000,
  "grantCredits": 10000000
}
~~~

rồi trực tiếp cộng số lượng client khai. Nếu có multi-quantity, dùng quantity được xác minh từ store và rule tính benefit của catalog trên backend.

### 7.4. Query lại owned purchases

Định kỳ theo lifecycle phù hợp, app nên query cả loại product được dùng (INAPP/SUBS) qua `BillingClient.queryPurchasesAsync(...)` đúng API version. Đừng coi query thành công nhưng danh sách rỗng nghĩa là mọi quyền cloud phải bị xóa lập tức; entitlement server có thể đến từ loại purchase/cross-sell/renewal chưa hiện ở local client. Sử dụng backend sync/reconciliation và chính sách stale data.

### 7.5. Worker retry không lưu token tùy tiện

Purchase token có thể tồn tại trong client logs, WorkManager Data hoặc local database nếu lập trình bất cẩn. Lưu ứng viên ở vùng riêng với retention/encryption và **account binding**, truyền lên server khi mạng có, xóa local sensitive payload theo policy khi đã ghi bền vững ở backend. WorkManager có thể chạy trì hoãn và không thay deadline server-side.

### 7.6. Khi client-only thực sự là lựa chọn

Trong nhánh khác không có server:

~~~kotlin
import com.android.billingclient.api.AcknowledgePurchaseParams

val params = AcknowledgePurchaseParams.newBuilder()
    .setPurchaseToken(purchaseToken)
    .build()

// Chỉ áp dụng cho one-time non-consumable/subscription
// đã verify, cấp quyền local bền vững và chưa acknowledged:
// billingClient.acknowledgePurchase(params) { billingResult -> ... }
~~~

Với consumable, client-only dùng `ConsumeParams`/`consumeAsync` thay vì API acknowledge, **sau khi đã cấp entitlement bền vững**. Đoạn code trên là ví dụ minh họa tham số, không chạy trong nhánh backend-owned ACK của phần 5. Không bật đồng thời hai owner.

## 8. Purchase ledger: một sự thật về mọi giao dịch

### 8.1. Thiết kế schema tối thiểu

~~~sql
CREATE TABLE store_purchases (
    id BIGINT PRIMARY KEY,
    store VARCHAR(20) NOT NULL,
    environment VARCHAR(30) NOT NULL,
    app_identity VARCHAR(200) NOT NULL,
    store_purchase_key_digest CHAR(64) NOT NULL,
    evidence_storage_ref VARCHAR(500) NULL,
    owner_account_id VARCHAR(100) NOT NULL,
    product_id VARCHAR(200) NOT NULL,
    purchase_type VARCHAR(30) NOT NULL,
    store_state VARCHAR(60) NOT NULL,
    verified_at TIMESTAMP NOT NULL,
    store_effective_at TIMESTAMP NULL,
    store_expires_at TIMESTAMP NULL,
    revoked_at TIMESTAMP NULL,
    completion_status VARCHAR(40) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    UNIQUE (
        store, environment, app_identity,
        store_purchase_key_digest
    )
);
~~~

**Schema là ví dụ kiến trúc**, không phải DDL dành cho một RDBMS cụ thể; production nên dùng UUID/identity sequence, types/timezones chuẩn, encryption/access controls, indexes và constraints phù hợp. Cột `store_purchase_key_digest` minh họa một **HMAC-SHA256 dạng 64 chữ số hex** tính từ store purchase identity bằng secret phía server. Điều đó giúp tra trùng mà không đặt full purchase token/JWS trực tiếp trong cột unique/index; `evidence_storage_ref` có thể trỏ tới bằng chứng hoặc purchase token **được mã hóa với giới hạn quyền truy cập** khi backend còn cần gọi store API. Cần có kế hoạch key rotation/khóa HMAC và retention riêng. Định danh gốc để tính digest:

- Google Play: purchase token hoặc khóa bền vững dựa token.
- Apple: **transaction ID** cho từng lần mua/renewal/consumable delivery; lưu **original transaction ID** riêng để nhóm một subscription chain.

Không dùng **Apple originalTransactionId làm unique key cho mọi kỳ renewal**, vì nhiều renewals có thể chung original transaction ID nhưng cần xử lý từng kỳ/state riêng. Với Google cũng cần hiểu token mới/linked token của subscription replacement.

### 8.2. Entitlement ledger tách quyền và sự kiện

~~~sql
CREATE TABLE entitlement_events (
    id BIGINT PRIMARY KEY,
    account_id VARCHAR(100) NOT NULL,
    benefit_code VARCHAR(100) NOT NULL,
    origin_purchase_id BIGINT NOT NULL,
    event_type VARCHAR(30) NOT NULL,
    units INTEGER NULL,
    effective_at TIMESTAMP NOT NULL,
    expires_at TIMESTAMP NULL,
    created_at TIMESTAMP NOT NULL,
    UNIQUE (origin_purchase_id, benefit_code, event_type)
);
~~~

Khóa unique ở đây chỉ minh họa event type ở mức purchase. Với subscription có nhiều kỳ hoặc nhiều phiên thay đổi quyền, production cần **version/period/event occurrence key** để không chặn những renewals hợp lệ, đồng thời chống lặp cùng renewal. Đừng áp schema này nguyên xi nếu một purchase có thể sinh nhiều entitlement adjustments cho cùng benefit.

### 8.3. Entitlement materialized view

~~~text
Entitlement: report_pro
  owner=U7
  status=ACTIVE
  derivedFrom=store_purchases G-P1
  lastReconciledAt=...

Credits: photo_export
  owner=U7
  balance=12
  movements:
    +10 purchase G-P2
    +5 other eligible purchase
    -3 export usage
~~~

View nhanh có thể dùng để render paywall/offline state, nhưng **ledger gốc là bằng chứng replay/rebuild**. Với credits, balance nên được cập nhật atomically cùng ledger movement; không để client tự tăng balance khi UI nhận callback.

### 8.4. Tại sao cần transaction DB

Nếu:

~~~text
INSERT store_purchases succeeds.
Process dies before INSERT credit_ledger(+10).
~~~

thì một retry chỉ nhìn purchase tồn tại có thể **bỏ qua cấp credits**, khiến khách thiếu hàng. Giải quyết bằng **cùng DB transaction** cho purchase row, grant movement và outbox job; hoặc một state machine nhiều phase nhưng luôn có phép kiểm/retry không thể bỏ qua unfinished grant.

### 8.5. Unique key và concurrency

Hai backend workers nhận cùng token:

~~~text
Worker 1: verify token.
Worker 2: verify token.
Both want grant +10.
~~~

Unique constraint đảm bảo chỉ một record purchase mới được tạo, nhưng phải đảm bảo **chỉ worker thắng quyền ghi** tạo credit movement. Một `SELECT exists` ngoài transaction rồi `INSERT` sau đó không đủ vì cả hai có thể đọc “chưa tồn tại” cùng lúc.

### 8.6. Owner binding và chuyển tài khoản

Khi G-P1 được ghi cho U7:

~~~text
store = GOOGLE_PLAY
purchase_key = T-ANDROID-001
owner = U7
~~~

User U8 đăng nhập cùng thiết bị và submit lại token. Backend cần:

- Kiểm purchase đã thuộc U7.
- Từ chối cấp quyền thứ hai cho U8 theo policy.
- Nếu sản phẩm hỗ trợ transfer/account recovery, làm **quy trình đã xác thực riêng**, có audit và bảo vệ khỏi gian lận.
- Không dùng `orderId`/device ID làm bằng chứng U8 sở hữu purchase.

### 8.7. Reconciliation phải có khả năng sửa thiếu quyền

Nếu dữ liệu cũ đã ACK nhưng ledger thiếu do lỗi phiên bản trước, reconciliation có thể query lịch sử/token/evidence phù hợp và **khôi phục entitlement đúng** với unique key. Tuy nhiên không lấy một token chưa verify từ client làm quyền bền vững rồi “fix sau”.

## 9. Completion outbox: chống mất ACK/consume/finish

### 9.1. Outbox cho Google Play

~~~sql
CREATE TABLE store_completion_jobs (
    id BIGINT PRIMARY KEY,
    purchase_id BIGINT NOT NULL,
    operation VARCHAR(25) NOT NULL,
    status VARCHAR(25) NOT NULL,
    attempts INTEGER NOT NULL,
    next_attempt_at TIMESTAMP NOT NULL,
    last_result_code VARCHAR(80) NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    UNIQUE (purchase_id, operation)
);
~~~

Hệ thống ghi completion job **cùng transaction DB với entitlement grant**. Worker chỉ chạy sau commit, xử lý timeout/retryable lỗi, kiểm store status và ghi completion outcome. Không xóa job khi mới gửi request HTTP mà chưa biết store state.

### 9.2. State machine completion

~~~mermaid
stateDiagram-v2
    [*] --> Candidate
    Candidate --> PendingPayment: Store pending
    Candidate --> Rejected: Invalid / not eligible
    Candidate --> Verified: Store confirms purchase
    PendingPayment --> Verified: Later completed
    PendingPayment --> Rejected: Later canceled
    Verified --> GrantCommitted: Atomic ledger grant
    GrantCommitted --> CompletionPending: Outbox job durable
    CompletionPending --> InFlight: Store call
    InFlight --> CompletionObserved: Success / already complete
    InFlight --> Retry: Timeout / transient failure
    Retry --> InFlight: Due and still eligible
    InFlight --> Investigate: Store revoked / hard mismatch
    CompletionObserved --> [*]
    Investigate --> [*]
    Rejected --> [*]
~~~

**GrantCommitted và CompletionPending** có thể nằm trong cùng DB transaction dù sơ đồ vẽ tách để giải thích. Với iOS, trạng thái completion phía client cần sync/recovery riêng; backend không gọi `Transaction.finish()` thay app.

### 9.3. Lease, retry và trùng workers

Worker pool:

1. Claim job bằng DB lease/transaction để tránh nhiều workers cùng xử lý vô hạn.
2. Đọc purchase ledger, xác minh grant đã commit.
3. Query store state nếu kết quả trước chưa rõ hoặc đã quá hạn.
4. Gọi đúng `acknowledge` hoặc `consume` khi còn cần.
5. Ghi trạng thái store completion đã quan sát.
6. Nếu lỗi transient, đặt exponential backoff có jitter và retry window phù hợp.
7. Nếu state refund/revoked/mismatch, đưa vào reconciliation và hỗ trợ khách hàng.

Lease chỉ giảm concurrent calls; **idempotency vẫn cần thiết** vì worker có thể chết sau khi gọi store nhưng trước khi lưu kết quả.

### 9.4. Worker không được retry mù một mã lỗi vĩnh viễn

| Kết quả | Hành vi phù hợp |
| --- | --- |
| Timeout/network error | Retry/backoff; query trạng thái store khi có thể |
| 5xx/throttled | Retry theo rate limits/backoff |
| Already acknowledged/consumed | Nếu ledger đúng, đánh dấu completed |
| Wrong package/token/product | Stop; investigate security/mapping |
| Refunded/revoked | Recompute entitlement, xử lý refund audit |
| Deadline gần hết | Escalate/on-call support, không lặp liên tục |

### 9.5. Alert công việc chưa hoàn tất

Những metrics thiết yếu:

~~~text
VerifiedButNotGranted count
GrantedButNotAcknowledged count
GrantedButNotConsumed count
UnfinishedStoreKitTransactions observed
oldestCompletionJobAge
jobsNearAckDeadline
retryAttempts by error class
crossAccountTokenConflicts
~~~

Không đẩy raw token/receipt/JWS vào metrics label. Sử dụng **redacted correlation ID** để hỗ trợ khách, giữ bản gốc trong kho nhạy cảm có access controls.

### 9.6. Khi backend trả 200 trước store completion

Nếu entitlement đã commit, server có thể trả:

~~~json
{
  "purchaseStatus": "DELIVERED",
  "entitlement": "ACTIVE",
  "storeCompletion": "PENDING"
}
~~~

UI có thể cho dùng benefit sau khi server đã xác nhận quyền, còn backend tiếp tục ACK/consume. Không đưa tình trạng completion pending thành “giao dịch thất bại” khi delivery đã thành công; nhưng hệ thống phải chủ động hoàn thành trước thời hạn để tránh tự refund/revocation.

### 9.7. Thời gian hết hạn xử lý

Worker nên có deadline từ store purchase state (chẳng hạn mốc 3 ngày production theo quy định hiện hành) nhưng **không đợi sát deadline mới chạy**. Lỗi kéo dài cần alert và action support; nếu store đã refund do thiếu ACK, không được tiếp tục coi entitlement active chỉ vì từng commit grant trước đó.

## 10. iOS: StoreKit 2 VerificationResult và nguồn giao dịch

### 10.1. Từ Product.purchase() đến Transaction

Trong StoreKit 2, `Product.purchase()` có thể trả các nhánh:

| Kết quả | Ý nghĩa | Hành vi app |
| --- | --- | --- |
| `.success(.verified(transaction))` | StoreKit đã kiểm chứng transaction trên thiết bị | Chuyển JWS/backend verify + durable delivery, sau đó finish |
| `.success(.unverified(_, error))` | Không vượt kiểm chứng tự động | Không cấp quyền dựa vào transaction; xử lý an toàn/triage |
| `.pending` | Cần hành động bên ngoài, ví dụ Ask to Buy | Chưa cấp/finish; chờ update |
| `.userCancelled` | Người dùng hủy flow | Không cấp/finish giao dịch mới |
| Throw/error | Lỗi flow/API | Hiển thị theo lỗi, không đánh dấu purchase success |

Khi `.pending` sau đó được approved, StoreKit có thể phát transaction qua `Transaction.updates`. Vì vậy không thể chỉ nghe kết quả trực tiếp từ nút Purchase.

### 10.2. Verified cục bộ và server verification

`VerificationResult.verified` cho biết StoreKit đã xác minh chữ ký/trạng thái transaction ở cấp framework. Với **quyền cloud dùng nhiều thiết bị**, backend vẫn nên:

- Nhận `transaction.jwsRepresentation` qua authenticated HTTPS.
- Verify **Apple JWS signature/certificate chain, bundle ID/app identity, environment, product, transaction identity** bằng App Store Server Library/API phù hợp.
- Kiểm thuộc tính ngày mua, `expirationDate`/`revocationDate`, offer/subscription ownership khi liên quan.
- Bind transaction với một account nội bộ đúng policy (ví dụ `appAccountToken` khi được thiết lập).
- Commit ledger/entitlement idempotently và trả kết quả delivery đã ghi.

**Không tự parse base64 JSON rồi coi payload là verified**. JWS phải được cryptographically verified bằng thư viện/chain tin cậy, không chỉ decode.

### 10.3. StoreKit 2 khác receipt validation của StoreKit 1

StoreKit 2 chủ yếu cung cấp **signed transactions/JWS**, `Transaction.currentEntitlements`, `updates` và `finish()`. StoreKit 1 có `SKPaymentQueue`, `SKPaymentTransaction` và receipt-based legacy API. Bài này tập trung **StoreKit 2**; không copy nguyên flow `finishTransaction(_:)` của StoreKit 1 rồi gọi nó trong code chỉ dùng StoreKit 2.

### 10.4. Các nguồn giao dịch cần theo dõi

| Nguồn StoreKit 2 | Tác dụng |
| --- | --- |
| `Product.purchase()` | Giao dịch từ flow người dùng vừa kích hoạt |
| `Transaction.updates` | Giao dịch/cập nhật khi app đang hoạt động, bao gồm ngoài flow trực tiếp |
| `Transaction.unfinished` | Giao dịch chưa được app gọi `finish()`; hỗ trợ phục hồi |
| `Transaction.currentEntitlements` | Xác định quyền sở hữu hiện hành cho các loại phù hợp, như non-consumable/active subscriptions |
| `Transaction.all` | Lịch sử được StoreKit hỗ trợ, tùy loại/môi trường và chính sách |
| App Store Server Notifications V2 | Backend nhận biến động store độc lập với app có đang mở hay không |

**Consumable đã finish không mặc định có trong currentEntitlements.** Việc cấp consumable credit nên dựa trên **durable purchase ledger**; đừng kỳ vọng đọc `currentEntitlements` sau reinstall sẽ trả lại mọi consumable đã trao.

### 10.5. Verified không tự có nghĩa active forever

Một transaction có thể đã được ký hợp lệ nhưng sau đó bị refund/revoke hoặc subscription hết thời hạn. Kiểm thời gian/trạng thái store đáng tin:

~~~text
transaction verified: yes
product: field_team_monthly
expirationDate: past
revocationDate: nil
current entitlement: may not be active
~~~

**Chữ ký hợp lệ không làm subscription đang hết hạn thành active.** Backend và client phải tính hiệu lực theo renewal/subscription state hiện hành, không chỉ sự tồn tại của transaction trong history.

## 11. iOS: finish sau khi cấp quyền bền vững

### 11.1. finish thông báo điều gì cho StoreKit?

`await transaction.finish()` cho StoreKit biết ứng dụng đã **cung cấp nội dung hoặc cho phép sử dụng dịch vụ** tương ứng transaction. Với các nội dung cần download/on-demand, Apple yêu cầu chưa finish cho tới khi nội dung đã được giao theo nghĩa nghiệp vụ.

Mẫu thứ tự cho quyền cloud:

~~~text
StoreKit delivers .verified(transaction)
   -> backend verifies signed JWS and ownership
   -> backend commits entitlement/credit ledger
   -> app confirms grant is durable and usable
   -> await transaction.finish()
   -> app updates local completion state/observability
~~~

Không viết `defer { finish() }` ngay ở đầu handler: nếu server verify timeout hoặc grant chưa commit, `finish()` có thể được gọi quá sớm.

### 11.2. Khi app chết giữa grant và finish

~~~text
T0: .verified transaction 900001.
T1: backend commits entitlement.
T2: iOS app crashes before transaction.finish().
T3: app restarts.
T4: Transaction.unfinished yields 900001.
T5: backend idempotent verify returns AlreadyGranted.
T6: app calls finish(); no second entitlement grant.
~~~

Đây là trường hợp **expected recovery**, không phải duplicate payment. `Transaction.unfinished` rất quan trọng khi app bị crash/logout hoặc callback không chạy tới cuối.

### 11.3. Nếu finish thành công nhưng app chết trước ghi log

~~~text
T0: backend grant durable.
T1: finish() completed.
T2: app crashes before local "finished" marker.
~~~

Sau restart transaction có thể **không còn trong unfinished sequence**. Điều này không gây mất quyền vì entitlement đã commit ở backend. Không tạo một bản grant mới chỉ vì local marker trống; reconcile bằng JWS/ledger/entitlements, không dựa duy nhất state UI.

### 11.4. Đừng finish unverified như thể đã giao

Nếu StoreKit trả `.unverified`:

- Không cấp entitlement bằng dữ liệu transaction chưa verified.
- Không gửi dữ liệu untrusted tới endpoint “grant” và bỏ kiểm JWS.
- Ghi lỗi tối thiểu; cung cấp thông điệp hỗ trợ/khôi phục.
- Xử lý việc kết thúc hoặc theo dõi transaction theo **StoreKit API/version policy** thích hợp, không dùng một blanket `finish()` trước delivery.

Điểm cốt lõi: **đừng nói đã giao quyền lợi khi chưa có bằng chứng**. Những giao dịch nghi ngờ cần triage riêng thay vì treo UI mua hàng mãi mãi mà không thông tin.

### 11.5. Finish không thay việc theo dõi renewal

Transaction 900001 được finish không có nghĩa subscription sẽ gia hạn tự động thành công trong các kỳ sau. App Store phát signed transactions/notifications khi renewal/refund/status change; backend phải cập nhật **expiry/status**, còn StoreKit 2 listener sẽ xử lý những transactions mới khi nhận được.

### 11.6. Apple không có điều kiện “3 ngày ACK giống Play”

Không áp cửa sổ 3 ngày của Google Play lên `StoreKit 2 Transaction.finish()`. Hai cơ chế có semantics khác nhau; hoàn tất StoreKit ngay **sau delivery** và bảo đảm recovery cho unfinished transactions. Không suy “chưa finish sẽ tự refund sau 3 ngày” nếu không có điều khoản Apple cụ thể tương ứng.

## 12. Swift: StoreKit 2 coordinator xử lý purchase, updates và unfinished

### 12.1. Backend contract cho delivery

~~~swift
import Foundation
import StoreKit

struct DurableDeliveryReceipt: Sendable {
    let appleTransactionID: String
    let entitlementCommitted: Bool
}

protocol StorePurchaseDelivering: Sendable {
    func verifyAndPersist(jws: String) async throws
        -> DurableDeliveryReceipt
}
~~~

**Implementation của protocol phải gọi authenticated HTTPS tới backend**, nơi Apple JWS được verify, account identity được gắn chặt, quyền được commit và server trả receipt có thể kiểm. `DurableDeliveryReceipt` là contract nội bộ giả định, không phải Apple API. Không tin một Boolean reply đến từ website tùy ý, và không nhầm với signed JWS của Apple.

### 12.2. Swift coordinator minh họa

~~~swift
import Foundation
import StoreKit
import Combine

@MainActor
final class StorePurchaseCoordinator: ObservableObject {
    @Published private(set) var statusText = ""

    private let delivery: any StorePurchaseDelivering
    private var updateTask: Task<Void, Never>?
    private var inFlight = Set<UInt64>()

    init(delivery: any StorePurchaseDelivering) {
        self.delivery = delivery
    }

    func startListening() {
        guard updateTask == nil else { return }
        updateTask = Task { [weak self] in
            for await result in Transaction.updates {
                guard let self else { return }
                await self.processVerifiedCandidate(result)
            }
        }
    }

    func recoverUnfinished() async {
        for await result in Transaction.unfinished {
            await processVerifiedCandidate(result)
        }
    }

    func purchase(_ product: Product) async {
        do {
            let result = try await product.purchase()
            switch result {
            case .success(let verification):
                await processVerifiedCandidate(verification)
            case .pending:
                statusText = "Thanh toán đang chờ xác nhận."
            case .userCancelled:
                statusText = "Đã hủy thao tác mua."
            @unknown default:
                statusText = "Chưa thể xác định kết quả mua."
            }
        } catch {
            statusText = "Chưa thể hoàn tất giao dịch."
        }
    }

    private func processVerifiedCandidate(
        _ result: VerificationResult<Transaction>
    ) async {
        guard case .verified(let transaction) = result else {
            statusText = "Chưa xác minh được giao dịch."
            return
        }

        // Không chạy song song 2 lần cùng transaction trong 1 coordinator.
        guard inFlight.insert(transaction.id).inserted else {
            return
        }
        defer { inFlight.remove(transaction.id) }

        do {
            let receipt = try await delivery.verifyAndPersist(
                jws: transaction.jwsRepresentation
            )
            guard receipt.entitlementCommitted,
                  receipt.appleTransactionID == String(transaction.id)
            else {
                statusText = "Đang xác nhận quyền lợi."
                return
            }

            // Backend đã commit quyền; UI có thể sử dụng benefit
            // từ account entitlement, không phải chờ finish() mới cấp.
            statusText = "Đã kích hoạt quyền lợi, đang hoàn tất giao dịch."
            // Lúc này mới hoàn tất StoreKit.
            await transaction.finish()
            statusText = "Quyền lợi đã được kích hoạt."
        } catch {
            // Giữ transaction chưa finish; thử lại khi mạng/app khôi phục.
            statusText = "Đang xử lý giao dịch, vui lòng thử lại."
        }
    }

    func stopListening() {
        updateTask?.cancel()
        updateTask = nil
    }
}
~~~

Đoạn mã là **skeleton có thể đưa vào dự án StoreKit 2 trên iOS 15+**, không là implementation production hoàn chỉnh. Cần kết nối `startListening()` sớm khi app khởi tạo, chạy `recoverUnfinished()` sau khi session phù hợp sẵn, xử lý cảnh báo/network/retry và đảm bảo `StorePurchaseDelivering` được thực hiện an toàn. Không dừng listener chỉ vì màn paywall bị đóng.

### 12.3. Vì sao cần inFlight Set dù backend idempotent?

`purchase()` và `Transaction.updates` có thể đưa cùng transaction tới handler. Một `Set<UInt64>` trên MainActor tránh gọi backend/`finish()` cùng lúc trong **một app process**. Nhưng nó **không thay** unique constraint backend, vì hai thiết bị hay server workers vẫn xử lý cùng transaction.

### 12.4. Đừng chỉ giữ coordinator trong một View tạm thời

Nếu `StorePurchaseCoordinator` được tạo mỗi lần paywall appear, listener có thể bị hủy khi user thoát màn và miss transactions. Owner phù hợp thường là **app/session-scoped purchase service** được khởi tạo sớm và sống qua các màn. Khi account đổi, session binding/retry cần được xử lý để không cấp transaction user A cho user B.

### 12.5. Nếu backend đang offline

~~~text
StoreKit .verified transaction 900001
App sends signed JWS -> backend unavailable
No durable account grant yet
App does not finish()
App shows pending delivery state
Later Transaction.unfinished/retry -> backend grant -> finish
~~~

Với sản phẩm hoàn toàn local không có backend, có thể **verify và ghi quyền local bền vững** rồi finish theo thiết kế tương ứng. Nhưng nếu sản phẩm cloud cần account balance/đồng bộ nhiều thiết bị, **không tự ghi một Boolean unlock tạm rồi finish** mà không có durable server ledger.

### 12.6. Đừng giả receipt server là Apple API

Backend response ở ví dụ có trường `entitlementCommitted` vì ứng dụng tự thiết kế. Điều kiện an toàn thực tế còn cần auth/session, transaction identity, environment, account binding và server consistency. Nếu backend trả 200 mà transaction ledger chưa commit (ví dụ queue async), **chưa đủ điều kiện gọi finish** cho business contract yêu cầu durable delivery.

## 13. StoreKit 2: currentEntitlements, restore và consumable không tự khôi phục

### 13.1. currentEntitlements dùng để làm gì?

StoreKit 2 cung cấp `Transaction.currentEntitlements` để truy xuất những giao dịch hiện đang đem lại quyền phù hợp như non-consumable và subscriptions đang có hiệu lực. App nên reconcile tại thời điểm khởi tạo, sau những thay đổi quan trọng và khi user chủ động yêu cầu khôi phục.

~~~swift
import StoreKit

func collectVerifiedEntitledTransactions() async -> [Transaction] {
    var items: [Transaction] = []
    for await result in Transaction.currentEntitlements {
        guard case .verified(let transaction) = result else {
            continue
        }
        // App/backend sẽ tiếp tục kiểm product, expiry, revoke,
        // account mapping và current subscription status.
        items.append(transaction)
    }
    return items
}
~~~

Mã trên chỉ **thu thập verified transactions**, không cấp quyền và không tự gọi `finish()` cho mọi item. `currentEntitlements` không là danh sách consumable đã finish; quy trình tín dụng phải dựa vào ledger của chính ứng dụng.

### 13.2. Restoring non-consumable

Một khách có thể mua `inspection_pro_lifetime` trên iPhone, cài lại app và muốn mở quyền trên iPad. Luồng:

~~~text
User authenticates internal account U7.
App fetches U7 entitlements from backend.
If needed, StoreKit currentEntitlements/sync provides evidence.
Backend verifies transaction ownership and reconciles ledger.
App unlocks Pro if store evidence and account policy allow.
~~~

Không yêu cầu user trả tiền lần hai chỉ vì local preference `hasPro` đã mất sau reinstall.

### 13.3. AppStore.sync không nên gọi vô cớ mỗi lần mở

Apple cung cấp `AppStore.sync()` để đồng bộ giao dịch khi người dùng **chủ động yêu cầu** hoặc trong các tình huống recovery thích hợp. Không gọi `sync()` mọi lần app launch một cách mù quáng; nó có thể gây UI xác thực không cần thiết. Với app subscription, ưu tiên theo dõi `Transaction.currentEntitlements`/`updates` và backend status, thêm nút **Khôi phục mua hàng** khi cần.

### 13.4. Consumable không phục hồi giống non-consumable

User đã mua 10 credits rồi dùng 3, cài lại app:

~~~text
purchase transaction: may already be finished
currentEntitlements: does not list finished consumable
backend credits balance: 7
~~~

Nếu credits gắn account và server ledger được thiết kế đúng, đăng nhập U7 có thể trả lại **balance=7**. Nếu app chỉ lưu credits trong local UserDefaults mà không có backend, việc cài lại có thể mất thông tin; cần giải thích giới hạn trước khi bán sản phẩm có giá trị.

### 13.5. Store account khác internal account

Một Apple ID có thể được dùng trên thiết bị có hai tài khoản nội bộ. Cần policy entitlement ownership và account recovery/transfer phù hợp:

- Không cấp cùng một consumable transaction cho U7 và U8.
- Không dùng IDFV/device ID để định danh user trả tiền xuyên thiết bị.
- Không từ chối một restore hợp lệ chỉ vì user đổi thiết bị; có hỗ trợ xử lý tài khoản.
- Khi có Family Sharing hoặc loại entitlement khác, đối chiếu API/type và policy riêng.

### 13.6. Server và client đều có thể quan sát sự kiện

Nếu StoreKit callback submit signed transaction và App Store Server Notification cũng báo cùng transaction:

~~~text
client transaction 900001 -> backend
server signed event 900001 -> backend
~~~

Backend phải dedup theo **Apple transaction ID + app/environment**; không tạo 2 grants cho một consumable. `originalTransactionId` dùng gom subscription chain, không thay ID của từng event có thể cấp quyền.

## 14. App Store Server Notifications V2 và App Store Server API

### 14.1. Server notifications không phải giao dịch tự động hợp lệ

Apple gửi notification bodies chứa `signedPayload` dạng JWS. Backend:

1. Kiểm HTTPS transport và nhận request theo server webhook contract.
2. **Verify JWS cryptographically**, không chỉ tin JSON body.
3. Kiểm notification type/subtype, bundle ID, environment, transaction/original IDs.
4. Verify signed transaction/renewal info payloads bên trong khi cần.
5. Idempotently ghi event occurrence vào inbox.
6. Fetch App Store Server API/current state khi có thiếu dữ kiện, ordering ambiguity hoặc reconciliation.
7. Tính lại entitlement và commit.
8. Trả HTTP response theo contract khi đã nhận/xử lý an toàn.

Không tự coi mọi webhook HTTP POST có field `type=DID_RENEW` là đáng tin. Endpoint public có thể bị gọi bởi người ngoài.

### 14.2. Event không nhất thiết đến đúng thứ tự

~~~text
Event A: subscription renewed to 2027-02-15.
Event B: older renewal to 2027-01-15.
Arrival order: A then B.
~~~

Không ghi đè expiry từ tháng 2 xuống tháng 1 chỉ vì event B đến sau. Dùng store-signed transaction dates, transaction/order identity, event version/notification UUID và **source-of-truth status query** để reconcile.

### 14.3. Server delivery không tự finish giao dịch trên thiết bị

App Store Server Notifications V2 giúp **backend cập nhật entitlement** khi app offline. Nhưng `Transaction.finish()` vẫn cần được thực hiện bởi StoreKit transaction processing trong app theo workflow. Một webhook báo DID_RENEW hoặc SUBSCRIBED **không tương đương** gọi `finish()` trên iPhone.

### 14.4. Ngăn webhook replay

~~~text
Notification UUID + signed payload
  -> verify signature
  -> dedup notification UUID
  -> extract transaction ID
  -> verify/update purchase ledger
  -> idempotently recompute entitlement
~~~

Dedup webhook ID tránh xử lý cùng notification lặp; dedup transaction ID tránh cộng consumable credit hai lần. **Hai khóa này giải quyết vấn đề khác nhau**: nhiều notifications khác nhau có thể cập nhật một subscription chain.

### 14.5. Recover missed notifications

App Store Server API hỗ trợ các API lấy trạng thái/history/notification history phù hợp. Backend nên có reconciliation jobs, đặc biệt khi:

- Webhook endpoint downtime.
- Chữ ký có cấu hình sai hoặc đổi certificate/keys.
- Event đến không đúng thứ tự.
- Không thấy renewal nhưng subscription đã tới expiry.
- User gửi yêu cầu restore/complaint sau nhiều ngày.

Không suy từ “chưa nhận notification hoàn tiền” rằng không có refund. Sự thật phải được kiểm lại qua store API/transaction evidence.

### 14.6. Hạn chế ghi JWS

`signedPayload` và signed transactions chứa identifiers có thể liên kết tới người dùng/mua hàng. Bảo vệ tại API, DB và logs; chỉ giữ dữ liệu cần để audit/reconcile theo retention policy. Tránh đưa full payload vào error monitoring công khai hoặc support ticket không hạn chế.

## 15. Subscription: quyền thay đổi theo thời gian, ACK không phải gia hạn

### 15.1. Ma trận policy tham khảo

| Store status / trường hợp | Entitlement đề xuất | Store completion |
| --- | --- | --- |
| New purchase completed, verified, currently active | ACTIVE theo expiry | ACK nếu Google token yêu cầu; iOS finish sau grant |
| Purchase PENDING / Apple pending approval | PENDING, không dùng benefit | Không completion như đã giao |
| Renewal thành công | EXTEND end date theo verified store status | Google renewal thông thường không ACK lại; iOS xử lý transaction mới theo StoreKit workflow |
| Grace period | Truy cập theo store policy và product contract | Không suy từ trạng thái cũ |
| Account hold / billing retry ngoài grace | Thường hạn chế quyền theo store state | Không tự tạo ACK cho subscription event cũ |
| User tắt auto-renew nhưng kỳ còn hiệu lực | Vẫn ACTIVE tới expiry hợp lệ | Không thu hồi ngay chỉ vì cancel renewal |
| Subscription expired | INACTIVE nếu không có quyền khác | Reconcile |
| Refunded/revoked | REVOKED/INACTIVE theo hiệu lực | Không cấp lại bởi stale candidate |

Đây là **ma trận định hướng**, không phải cách ánh xạ mọi store statuses 1:1. Google và Apple có các trường hợp grace/billing retry/paused/replacement/family sharing đặc thù; hãy dùng **status API và thời điểm hiệu lực của store hiện hành** rồi áp business policy được review.

### 15.2. Google Play SubscriptionV2

Backend nên query `purchases.subscriptionsv2.get` khi nhận RTDN và khi reconcile, xem:

- `subscriptionState`.
- `lineItems` và `expiryTime`.
- `acknowledgementState`.
- `linkedPurchaseToken` cho replacement khi có.
- Base plan/offer/auto-renew behavior/status liên quan.
- Trạng thái payment retry/grace/hold/cancelled theo tài liệu.

Không chỉ đọc purchase token rồi cộng `+30 ngày` mỗi RTDN: subscription kỳ tháng có độ dài calendar khác nhau, có promotions, deferred replacements và renewal timestamps từ store.

### 15.3. Cancel auto-renew không luôn đồng nghĩa hết quyền ngay

~~~text
T0: subscription valid until 2027-01-15.
T1: user cancels renewal on 2027-01-05.
T2: current paid period still valid until 2027-01-15.
~~~

Ở T1 backend thường nên ghi **auto-renew disabled/cancel scheduled**, nhưng không tự vô hiệu hóa access trước expiry nếu store chưa revoke/refund. Hành vi cụ thể phụ thuộc refund/status.

### 15.4. Grace period và account hold

Nếu renewal payment thất bại:

- Store có thể tiếp tục cho quyền trong **grace period** theo cấu hình và policy.
- Sau grace, account hold/billing retry có thể cần hạn chế quyền.
- Khi thanh toán được khôi phục, store sẽ cập nhật trạng thái/expiry.
- Backend phải theo dõi RTDN/StoreKit server notifications và reconcile.

Không dùng một cron local trên điện thoại `expiryDate < now` rồi xóa entitlement cloud tức thì trong khi store đã gia hạn thành công mà app chưa nhận callback.

### 15.5. Đổi gói và linked token

Nâng/hạ gói Google Play có thể sinh token mới và `linkedPurchaseToken`. Backend cần:

1. Verify **cả current state lẫn quan hệ với previous purchase**.
2. Tính effective entitlement đúng theo replacement mode và thời điểm của store.
3. Tránh giữ đồng thời hai tier quyền trái business policy.
4. Không cấp subscription ở deferred replacement trước thời điểm store áp plan mới.
5. ACK token mới khi API xác nhận cần, không ACK blind từng renewal.

Với Apple, liên hệ giữa original transaction ID và từng renewal/upgrade/downgrade cần theo App Store subscription group/status logic, không chỉ lấy product ID và “bật Pro”.

### 15.6. Thời gian phải là instant từ store

Lưu expiry bằng UTC instant cùng source, không cộng “một tháng” theo 30 ngày hoặc dựa hoàn toàn vào clock thiết bị có thể sửa. Khi render, format theo timezone/locale user; **quyền thực tế** dựa vào server/store time đáng tin, có cache grace chính sách khi offline.

## 16. Refund, revoke, chargeback và quyền đã cấp

### 16.1. Completion thành công không chống refund

~~~text
Purchase verified and granted.
ACK/consume/finish succeeded.
Two days later store refunds or revokes transaction.
~~~

Backend phải xử lý **một sự kiện quyền mới**: entitlement có thể cần bị revoke, credits chưa dùng có thể cần điều chỉnh hoặc account bị flag theo policy. Đừng xóa purchase row gốc; ghi **reversal/adjustment ledger** có audit và idempotency.

### 16.2. Android

Nguồn tín hiệu:

- RTDN của subscription hoặc one-time product tùy cấu hình.
- Voided Purchases API và refund/cancel notifications.
- `purchases.subscriptionsv2.get` / product purchase state API.
- Refund/revoke do app developer thực hiện từ server hoặc Google Play.

**Không mặc định mọi order refunded đều tương đương entitlement revoked ngay lập tức** nếu API/action có semantics riêng: cần kiểm trạng thái revoke thực và business policy. Theo tài liệu Google, `orders.refund` với `revoke=true` thực hiện cả refund và thu hồi, còn không có revoke có thể không phát same entitlement state.

### 16.3. Apple

Backend xác minh **App Store Server Notifications V2** liên quan refund/revoke và trạng thái hiện hành của transaction/subscription. `revocationDate`/transaction status và dữ liệu server API giúp xác định quyền không còn hợp lệ.

Với non-consumable được family-shared, quyền có thể thay đổi do family sharing access; cần xử lý source/type đúng, không coi refund là nguyên nhân duy nhất.

### 16.4. Reversal là command riêng, không xóa lịch sử

~~~text
PurchaseLedger:
  transaction 900001: purchased and delivered

EntitlementLedger:
  grant Pro for 900001
  later revoke based on verified store revocation

Audit:
  reason code, store effective time, reconciliation event
~~~

Không chỉnh sửa ngược row grant cũ rồi làm mất dấu vết đã từng cấp quyền; khi cần hỗ trợ khách, timeline giúp hiểu chuyện gì xảy ra.

### 16.5. Nếu notification refund đến trước purchase callback

Một hệ thống có thể nhận store refund event và sau đó nhận candidate cũ từ device. Backend **không được grant lại chỉ vì candidate PURCHASED từng tồn tại**. Cần query store source-of-truth hiện hành hoặc áp state/version precedence thích hợp.

### 16.6. Khi đã tiêu consumable credits

Nếu 10 credits đã mua, 8 đã dùng và store refund:

- Tính remaining credits theo ledger, không đơn giản `balance -= 10` không kiểm nguồn.
- Định nghĩa policy xử lý phần đã sử dụng và các grants khác.
- Không dùng retry refund notification để trừ tiếp lần hai.
- Có thông báo/giải quyết tranh chấp theo quy định phù hợp.

### 16.7. Đừng để UI nói “đã hoàn tiền” trước store

User nhấn nút yêu cầu refund chỉ bắt đầu flow; refund final do store/merchant policy quyết định. App nên hiển thị yêu cầu đã gửi hoặc trạng thái đang xem xét nếu đó là sự thật, không tự revoke hoặc trả tiền chỉ vì user bấm một button.

## 17. Account binding: store account không phải tự động là app account

### 17.1. Mối quan hệ nhiều tài khoản

~~~text
Google Play account P-A used on Android phone.
Field Inspection internal account U7 logged in at purchase time.
Later U7 logs out; U8 logs in on same device.
Billing query still returns a store purchase token.
~~~

Không cấp quyền G-P1 lần nữa cho U8 chỉ vì device đang đăng nhập U8 và Google Play vẫn có cùng purchase. Backend purchase ledger đã gắn token với U7; U8 cần flow khôi phục/chuyển quyền nếu sản phẩm hỗ trợ.

### 17.2. Android obfuscated identifiers

Google Play Billing hỗ trợ set **obfuscated account/profile identifiers** trong billing flow khi phù hợp. Chúng có thể giúp liên kết mua hàng với internal account nhưng:

- Không truyền email/PII nguyên văn hoặc secret không được bảo vệ.
- Không dùng giá trị client gửi như chứng thực độc lập.
- Một số giao dịch ngoài app không có obfuscated ID.
- Nếu account đã chuyển, backend vẫn cần xử lý ownership/recovery theo policy.

**Token là bằng chứng giao dịch cần xác minh, không phải password của account**. Store và internal login có thể là hai danh tính khác nhau.

### 17.3. Apple appAccountToken

StoreKit 2 hỗ trợ `appAccountToken` (UUID) khi bắt đầu purchase, giúp liên hệ transaction với user account nội bộ của app. Đây là **hint đã được store gắn vào transaction**, nhưng cần chống giả/đổi quyền và kiểm ownership trên backend. Không dùng email hoặc tên thật làm token vì lý do riêng tư; quản lý mapping UUID–account qua hệ thống có authentication.

### 17.4. Ngăn double grant khi hai users claim một token

~~~text
Request R1: U7 submits token T.
Request R2: U8 submits token T.
Both server requests run concurrently.
~~~

Unique purchase key ở database phải thắng: token chỉ được gắn một account theo policy. R2 nhận `OWNERSHIP_CONFLICT`/support flow, không thêm một row entitlement U8 hoặc chuyển purchase sang U8 vì request đến sau.

### 17.5. Logout trong lúc xác minh

~~~text
T0: Purchase initiated under U7.
T1: Store reports candidate.
T2: U7 logs out, U8 logs in.
T3: Backend verify response returns.
~~~

Client **không render entitlement U7 trong UI U8** và không gửi token mới bằng session U8 mà giả là purchase của U8. Backend giữ account binding từ operation/receipt; app session coordinator cần generation/account check. Nếu cần khôi phục, có màn “Giao dịch đang chờ xử lý cho tài khoản khác” an toàn, không lộ chi tiết U7.

### 17.6. Không gắn entitlement vào device ID

Một user có nhiều điện thoại, mỗi thiết bị có ID riêng; một máy có thể được dùng bởi nhiều user. Entitlement cho quyền cloud phải gắn **internal account hoặc tổ chức theo contract**, không mặc định gắn Android ID/IDFV rồi coi đó là bằng chứng người đã thanh toán.

### 17.7. Hỗ trợ transfer/restore phải chống lạm dụng

Khi người mua mất tài khoản cũ:

- Hỗ trợ xác minh sở hữu bằng store evidence/API và security review.
- Không tiết lộ full token cho nhân viên support trong ticket.
- Ghi audit transfer và nguyên nhân.
- Có thể revoke entitlement cũ/transfer theo business policy, không double credit.
- Cân nhắc quyền liên quan gia đình/nhóm, tranh chấp và điều khoản nền tảng.

## 18. Mất mạng và chế độ offline khi vừa mua

### 18.1. Hai trạng thái offline hoàn toàn khác nhau

| Trường hợp | Quyền đã được cấp từ trước? | Hành vi |
| --- | --- | --- |
| User đã có Pro, có cache entitlement hợp lệ | Có bằng chứng grant trước đó | Có thể cho dùng offline theo TTL/policy |
| User vừa mua mới nhưng backend verify chưa xong | Chưa có durable grant | Không tự cấp Pro chỉ vì có purchase callback |

Offline-first của ứng dụng không cho phép biến **một candidate chưa verified** thành quyền trả phí không giới hạn.

### 18.2. Android pending client queue

Nếu BillingClient báo PURCHASED nhưng backend mất mạng:

~~~text
Device:
  received token T, PURCHASED candidate
  local queue = WAITING_FOR_NETWORK
  UI = "Đang xác nhận giao dịch"

Backend:
  may also receive RTDN
  if verification succeeds: ledger grant + ACK/consume
~~~

Không cho user chờ spinner vô hạn. UI có thể cho xem status và hướng dẫn thử lại/support, trong khi backend/app tự retry. Nếu backend đã nhận qua RTDN thì khi mạng có, app fetch account entitlement thay vì tạo thêm grant.

### 18.3. iOS unfinished transaction

Nếu StoreKit `.verified` nhưng backend không truy cập được:

~~~text
Do not call finish yet for backend-managed benefit.
Show "Đang xác nhận quyền lợi".
Keep purchase recovery active.
On next launch/listener: Transaction.unfinished.
Backend commits -> app finish.
~~~

Lưu ý: nếu app được thiết kế **thuần local với entitlement local bền vững**, nó có thể grant và finish offline; đó là một kiến trúc khác. Không làm nửa local/nửa server rồi khiến hai nguồn sự thật mâu thuẫn.

### 18.4. Đừng lưu purchase token/JWS trong plaintext settings

Nếu cần retry sau process death, lưu credential-sensitive candidate trong **protected app storage** với account binding/retention/clear policy, dùng HTTPS và các biện pháp transport bổ sung theo threat model, không đưa vào WorkManager diagnostics hoặc crash logs. Ưu tiên để backend nhận và giữ bằng chứng càng sớm càng tốt, tránh phụ thuộc queue của một app có thể bị gỡ cài đặt.

### 18.5. Server grant thành công nhưng client không nhận response

~~~text
T0: backend commits +10 credits.
T1: network drops before HTTP 200 reaches app.
T2: app retries same token.
T3: backend returns "AlreadyGranted" and current balance.
~~~

Đây phải là outcome **thành công idempotent**, không cộng thêm 10, không báo “Thanh toán lỗi, hãy mua lại”. Dùng một idempotency key ổn định từ store transaction.

### 18.6. Độ mới quyền offline

Nếu subscription được cache ACTIVE tới ngày T, app offline sau T, product cần rule:

- Có cho dùng trong khoảng offline grace ngắn không?
- Quyền nào đòi online kiểm mới (ví dụ truy cập cloud)?
- Khi reconnect, cách thu hồi nếu server trả REVOKED?
- UI nên nói “Chưa xác minh quyền thuê bao mới nhất” thay vì giả store không thể revoke.

Không tự nới entitlement đến năm 2099 để “user không mất trải nghiệm”. Quy tắc offline phải được review cùng rủi ro chargeback và hợp đồng dịch vụ.

## 19. Ranh giới giữa store transaction và hành động sử dụng sản phẩm

### 19.1. Purchase unlock khác permission OS

Người dùng có Pro report/export credits không có nghĩa được cấp **camera, location, contacts hoặc background access**. Mỗi permission Android/iOS vẫn phải xin theo nhu cầu tính năng, tuân thủ OS privacy policy.

### 19.2. Credits phải được trừ bằng một command riêng

Ví dụ xuất ảnh:

~~~text
User has 10 photo export credits.
User requests export action EXPORT-801.
Backend checks current entitlement/balance + asset ownership.
Backend commits -1 credit and export job atomically.
Retry EXPORT-801 cannot spend another credit.
~~~

Nếu app retry export 3 lần sau timeout, không trừ 3 credits cho **cùng một yêu cầu**. `purchaseToken` của giao dịch mua và `exportCommandId` của sử dụng credits cần khóa idempotency **khác nhau**.

### 19.3. Subscription quyền theo tổ chức/team

`field_team_monthly` có thể mua cho một user hoặc tenant/team theo product contract. Backend phải xác định ai được sử dụng quyền:

- Cá nhân mua nhưng team được dùng theo seat allocation?
- Người mua rời team thì quyền thuộc ai?
- Team đổi owner thì subscription entitlement có chuyển không?
- Mua trên iOS và Android có được cross-platform entitlement không?

Chọn policy rõ và tuân theo điều khoản store. Không suy từ Google/Apple store account rằng mọi user của một công ty được cấp cùng subscription.

### 19.4. Cross-platform benefit mapping

~~~text
Play product ID: field_team_monthly_android
App Store product ID: field_team_monthly_ios
Business benefit: team_features_subscription
~~~

Client Android/iOS có thể dùng **một entitlement API backend** để kiểm quyền cloud, nhưng purchase tokens/transaction IDs và store lifecycle vẫn được kiểm riêng từng platform. Tránh trộn Google token vào Apple verifier hoặc ngược lại.

### 19.5. Bán hàng ngoài store và policy khu vực

Không kết luận ngay rằng **mọi digital feature bắt buộc/được phép bán bằng một IAP ở mọi quốc gia**. Google/Apple policies về external payments, alternative billing, storefront/region, business-to-business và entitlement có thể thay đổi. Bài tập này dạy **xử lý completion khi sử dụng Play Billing/StoreKit**, không thay legal/store policy review.

## 20. Backend verify endpoint: contract idempotent và an toàn

### 20.1. Tách hai loại request

~~~http
POST /v1/purchases/google/verify
Authorization: Bearer <app-session>
Content-Type: application/json

{"purchaseToken": "T-ANDROID-001"}
~~~

~~~http
POST /v1/purchases/apple/verify
Authorization: Bearer <app-session>
Content-Type: application/json

{"signedTransactionJws": "<signed-JWS-from-StoreKit>"}
~~~

Đây là **HTTP contract giả định**. Phải sử dụng authenticated TLS, rate limits, request size bounds, proper error responses và không log bearer/JWS/token. Backend không nhận `grantCredits`, `isPremium`, `pricePaid` làm sự thật chỉ từ client.

### 20.2. Response không nói dối

~~~json
{
  "purchaseRecorded": true,
  "entitlementCommitted": true,
  "entitlementCode": "report_pro",
  "completion": "STORE_PENDING",
  "alreadyProcessed": false
}
~~~

Một retry có thể trả:

~~~json
{
  "purchaseRecorded": true,
  "entitlementCommitted": true,
  "entitlementCode": "report_pro",
  "completion": "STORE_COMPLETED",
  "alreadyProcessed": true
}
~~~

`alreadyProcessed=true` không có nghĩa user mua hai lần; đó là kết quả idempotent khi cùng purchase token/transaction ID đã được ghi. Với Apple, response dùng đúng transaction ID tương ứng để client biết có thể gọi `finish()`.

### 20.3. Trả trạng thái khác nhau cho những lỗi khác nhau

| Trường hợp | Response nội bộ đề xuất | Có cấp quyền? |
| --- | --- | --- |
| Token/JWS malformed | INVALID_EVIDENCE | Không |
| Store verify timeout | RETRYABLE_VERIFICATION | Không cho grant mới |
| Store PENDING | PAYMENT_PENDING | Không |
| Product không thuộc catalog | PRODUCT_MISMATCH | Không |
| Token đã thuộc U7, caller U8 | OWNERSHIP_CONFLICT | Không cấp cho U8 |
| Verified và grant mới commit | DELIVERED | Có |
| Verified, ledger đã có | ALREADY_DELIVERED | Không cộng lần nữa |
| Transaction đã refund/revoke | REVOKED | Không tái cấp |

Không đưa raw store error stack hoặc token vào response tới client. UI có thể chuyển technical codes thành thông điệp thân thiện và hỗ trợ theo mã yêu cầu.

### 20.4. Không cho API response đi trước DB commit

Sai:

~~~text
HTTP 200 says "entitlementCommitted=true".
Background queue may or may not insert entitlement later.
~~~

Nếu contract bảo đảm durable grant, chỉ trả `entitlementCommitted=true` khi DB transaction đã commit hoặc nguồn lưu bền vững theo thiết kế thật đã xác nhận. Nếu hệ thống cần workflow bất đồng bộ, trả `PROCESSING` cho tới khi trạng thái grant có thể kiểm chứng.

### 20.5. Lock một token không phải lock cả tài khoản

Khi hai valid purchases của cùng U7 đến gần nhau, backend không nên chặn vô hạn toàn bộ ví credits. Unique key theo **store purchase identity**, DB isolation cho balance updates và optimistic/pessimistic concurrency theo model giúp xử lý đúng. Lock granular per token hoặc per credits account khi cần, nhưng không “chặn mọi yêu cầu mua khác” theo một biến global.

### 20.6. Replay từ người khác

Nếu người dùng U8 gửi purchase token của U7 nhiều lần, API không grant U8, không lộ thông tin chi tiết của U7, và rate limit/flag abuse. Không coi token possession đủ để chuyển ownership; token phải được store verify và đối chiếu account mapping.

### 20.7. Không dùng một endpoint “markPaid” cho mọi platform

Google và Apple trả trạng thái, ID, renewal history và refund semantics khác nhau. Mỗi adapter verifier phải có tests riêng, sau đó cùng chuyển thành **normalized verified purchase event** cho domain ledger, không trộn raw state strings rồi cấp quyền nhầm.

## 21. Xác minh và chuẩn hóa dữ liệu trước khi commit

### 21.1. VerifiedPurchase là kiểu dữ liệu nội bộ

~~~text
VerifiedPurchase:
  store: GOOGLE_PLAY | APP_STORE
  environment: TEST | SANDBOX | PRODUCTION
  appIdentity: packageName or bundleId
  storeTransactionKey: purchaseToken or transactionId
  originalTransactionKey: optional subscription chain identity
  productId: store-authoritative value
  productType: consumable | non_consumable | subscription
  quantity: store-authoritative integer
  purchaseEffectiveAt: store time
  entitlementExpiresAt: optional store time
  revokedAt: optional store time
  verifiedStatus: completed | pending | revoked
  accountBinding: validated mapping
~~~

Không tạo `VerifiedPurchase` bằng việc ép JSON client thành object; chỉ factory/verifier đã kiểm store authority mới được tạo type này. Khi có bất kỳ trường không phù hợp, trả reason code và không cấp quyền.

### 21.2. Google Play verifier

Một server adapter thực hiện:

~~~text
Input authenticated caller + purchaseToken.
Fetch store purchase using configured package/developer credentials.
Check purchaseState == PURCHASED for a new grant.
Check product ID(s), quantity, package, expiry/void state.
Check ownership and previous ledger mapping.
Map to product catalog and benefit rule.
Return VerifiedPurchase or Pending/Rejected.
~~~

**Purchase token không phải input tùy ý để query mọi app**. Backend phải dùng package/config đang sở hữu, kiểm kết quả trùng app được phép và giới hạn rate. Nếu store trả `PENDING` thì tạo pending record (không phát credits) hoặc đợi, không cố ACK.

### 21.3. Apple verifier

Một server adapter thực hiện:

~~~text
Input authenticated caller + StoreKit transaction.jwsRepresentation.
Verify JWS using trusted Apple library/chain.
Check bundleId, environment, transactionId and productId.
Check expiration/revocation and subscription state.
Check appAccountToken/account ownership mapping if applicable.
Map verified transaction to benefit rules.
Return VerifiedPurchase or Rejected/Pending-state result.
~~~

Không tự giải mã JWS rồi tin `bundleId` được viết trong payload nếu chưa xác minh chữ ký và chain. Các sản phẩm Apple được ký cũng phải đối chiếu **catalog của app**, không cấp quyền “Pro” cho một product ID bất kỳ được ký ở một ứng dụng khác.

### 21.4. Normalize không xóa mất khác biệt platform

Store adapters có thể đưa ra `VerifiedPurchase` chung, nhưng cần giữ:

- Google purchase token, ack/consumption state.
- Apple transaction ID, original transaction ID, revocation/renewal data.
- Link token/offer/base plan hoặc subscription group.
- Store-specific completion action.

Nếu normalize thành `bool success`, domain không còn biết nên consume, acknowledge, finish hay không làm gì.

### 21.5. Đừng cho client chọn loại hàng hóa

Một attacker có thể gửi token `photo_export_10` nhưng request `kind=subscription, months=12`. Backend phải **tự map product ID từ store response** tới catalog/versioned benefit. Tên product trên UI, bảng giá hoặc offer token từ client không có quyền quyết định grant.

### 21.6. Price/locale/discount không là bằng chứng entitlement

User thấy giá tiền theo locale/offer có thể khác nhau. Việc cấp `+10 credits` hay subscription period cần dựa vào product entitlement rules và store-authoritative purchase status, không lấy số tiền hiển thị hoặc client currency đổi thành số đơn vị quyền tùy ý.

### 21.7. Server credential và Apple certificates

Google Play Developer API cần service account/permission phù hợp, App Store Server API dùng credentials/keys phù hợp. Không nhúng **server API keys/private keys** vào ứng dụng Android APK/iOS IPA. Rotate keys, hạn chế scope, giám sát request và lưu secrets trong server secret manager, không đưa vào Markdown hoặc logs.

## 22. Phục hồi ở từng điểm crash

### 22.1. Mười điểm ngắt cần giả lập

| Điểm crash | Điều có thể đã xảy ra | Cách phục hồi |
| --- | --- | --- |
| C1 trước store trả PURCHASED | Chưa có giao dịch hoàn tất | Query/updates, không grant |
| C2 sau PURCHASED, trước backend nhận token/JWS | Store có giao dịch | Client retry + RTDN/server notifications khi có |
| C3 sau server verify, trước DB transaction | Chưa có durable grant | Retry verify và ghi ledger |
| C4 sau insert purchase, trước insert credits | Nếu dùng transaction DB chưa commit | Rollback toàn bộ; retry transaction |
| C5 sau DB commit, trước HTTP response | Quyền đã có | Client retry, trả ALREADY_DELIVERED |
| C6 sau DB commit, trước Play ACK/consume | Completion job có trong outbox | Backend worker thực hiện |
| C7 sau Play API thành công, trước ghi job completed | Store có thể đã complete | Query store state, mark completed |
| C8 sau StoreKit server grant, trước finish() | Apple transaction unfinished | `Transaction.unfinished`, backend dedup, finish |
| C9 sau StoreKit finish(), trước local success UI | Quyền đã cấp | UI đọc entitlement; không grant lại |
| C10 sau refund event, trước entitlement revoke commit | Store đã đổi | Webhook retry + status reconciliation |

**Điểm C4** chỉ an toàn nếu ledger/grant/outbox được commit trong **cùng DB transaction** hoặc state machine có khả năng chạy bù đầy đủ. Không dùng hai database độc lập không có idempotent recovery mà vẫn tự gọi “atomic”.

### 22.2. Test crash không cần chờ process thật chết

Ở unit/integration, tiêm `FailPoint`:

~~~text
afterStoreVerification
beforePurchaseInsert
afterPurchaseInsert
beforeCreditMovement
afterCommitBeforeResponse
afterPlayCallBeforeCompletionSave
afterBackendGrantBeforeStoreKitFinish
~~~

Sau mỗi failpoint, khởi tạo worker/app state mới, replay cùng purchase và assert ledger totals, entitlement và completion status. Nhờ đó không chỉ nhìn “không crash” mà thật sự đo bất biến.

### 22.3. Bất biến chống mất/nhân quyền

~~~text
For each eligible Google consumable purchaseToken:
  SUM(credit grants from token) == verified quantity * unitsPerItem.

For each eligible Apple consumable transactionId:
  grant count == 1 per supported transaction occurrence.

For each non-consumable purchase:
  account has at most one active entitlement per benefit
  subject to ownership/revocation policy.

For each new purchase requiring completion:
  durable grant exists before observed store completion.
~~~

Trong môi trường có refund/reversal, tính cả adjustments để phân biệt gross grants, net credits và trạng thái hiện tại.

### 22.4. Crash trong quá trình restore

Restore có thể phát lại nhiều giao dịch đã được xử lý. Đừng reset ledger rồi cộng lại credits vì “người dùng bấm Restore”. Store history là **bằng chứng để reconcile**, còn consumable credit history phải được account ledger lưu bền vững.

### 22.5. Hai thiết bị cùng hoàn tất một giao dịch

Nếu iPhone A và iPad B đều nhận transaction 900001:

- Cả hai có thể gửi JWS tới server.
- Unique transaction ID chỉ cho một entitlement grant.
- Server phản hồi AlreadyDelivered cho request thứ hai.
- Mỗi client xử lý `finish()` trên transaction mà StoreKit giao theo semantics của OS và không ảnh hưởng double grant backend.

Đừng dùng process-local `Set` của Swift để bảo vệ hai thiết bị; nó chỉ bảo vệ trong cùng một app instance.

### 22.6. Exactly-once là hiệu ứng nghiệp vụ, không phải delivery

Webhook, client callback và retry đều có thể đến **at least once**, chậm hoặc sai thứ tự. “Chỉ cộng +10 đúng một lần” là **business exactly-once effect** đạt nhờ unique DB constraints/idempotent updates/reconciliation, không phải vì Google/Apple cam kết mỗi event chỉ phát đúng một lần.

## 23. Reconciliation chủ động: khi các bên không đồng ý về trạng thái

### 23.1. Ba nguồn dữ liệu có thể lệch nhau

~~~text
Google/Apple store: PURCHASED, active.
Backend ledger: missing.
Client UI: paywall locked.
~~~

hoặc:

~~~text
Store: refunded, entitlement revoked.
Backend ledger: active from yesterday.
Client UI: unlocked from cached state.
~~~

Một hệ thống tốt phải phát hiện và **sửa** các trạng thái lệch này, không mặc định client/ledger/store luôn nhất quán ngay lập tức.

### 23.2. Thứ tự tin cậy

| Dữ liệu | Quyết định điều gì? |
| --- | --- |
| Store-verified purchase and current status | Giao dịch thật, product, thời hạn, refund/revoke |
| Backend purchase/entitlement ledger | Lịch sử grant/reversal, owner, credits đã sử dụng |
| Client cached entitlement | UX offline/cập nhật tạm thời theo policy |
| UI purchase callback / success screen | Tín hiệu cần xử lý, không là nguồn sự thật |

Không được chỉ dựa vào store “đã paid” để tính credits **đã sử dụng**; đó là domain state backend. Ngược lại, backend `hasPro=true` cũ không thể phủ nhận store đã revoked nếu quyền thực sự bị thu hồi.

### 23.3. Reconciliation worker

Một vòng xử lý:

1. Chọn những purchases **mới/pending completion/bất thường/gần expiry**.
2. Query store status với rate limits và bảo mật.
3. Normalize verified store events và version.
4. Tính entitlement state cần có từ current verified source + ledger.
5. Ghi adjustment nếu thiếu/sai, chống replay.
6. Đảm bảo completion jobs của Play đã được tạo/chạy nếu cần.
7. Mark reconciliation checkpoint và đo lag.
8. Report những mismatches không tự sửa an toàn, đưa support xử lý.

### 23.4. Subscription không chỉ reconcile ở expiry

Gia hạn có thể được báo bằng RTDN/App Store Server Notifications **trước khi** cron ở expiry chạy. Khi nhận notification, query store current state để update kịp thời. Cron nên là safety net, không thay webhook và cũng không giả mọi notification sẽ được gửi đúng thời điểm.

### 23.5. Out-of-order refund/renewal

~~~text
T1 new renewal extends until March.
T2 old renewal notification arrives.
T3 refund of earlier period arrives.
~~~

Cần xét **effective dates, transaction identity, current subscription state**; refund một kỳ cũ không nhất thiết đồng nghĩa tất cả các kỳ mới còn hiệu lực phải bị thu hồi, và notification cũ không được ghi đè end date mới. Chọn policy cụ thể theo store API, không chỉ so timestamp khi server nhận.

### 23.6. Tự động sửa với giới hạn

Hệ thống có thể tự:

- Tạo thiếu completion job cho purchase đã grant.
- Khôi phục entitlement cho purchase verify hợp lệ bị thiếu.
- Ngừng entitlement khi store đã revoked và policy rõ.
- Đánh dấu duplicate webhook là no-op.

Nhưng **ownership conflict, gian lận có chủ đích, chargeback disputed** có thể cần support/security review thay vì tự chuyển quyền.

### 23.7. Reconciliation không được xoá dấu vết

Ghi `reconcile_run_id`, lý do, store evidence reference và affected entitlements. Đừng sửa ledger bằng một lệnh SQL thủ công không audit để “balance khớp”. Nếu phải điều chỉnh, tạo adjustment event có idempotency key.

## 24. UX: từ Paywall đến “quyền đã sẵn sàng”

### 24.1. Trạng thái ứng dụng nên hiển thị

| UI State | Khi nào? | Nội dung gợi ý |
| --- | --- | --- |
| `Idle` | Chưa bắt đầu mua | Nút Mua, giá/điều khoản thật từ store |
| `Purchasing` | OS flow đang xử lý | Không nhấn mua chồng |
| `PaymentPending` | Play PENDING/Apple pending | “Thanh toán đang chờ xác nhận” |
| `Verifying` | Store reported completed, backend đang verify | “Đang xác nhận giao dịch” |
| `GrantCommitted` | Backend quyền đã được ghi | “Đã kích hoạt quyền lợi” |
| `CompletionRetrying` | Quyền đã grant, Play ACK/consume job chờ | Không buộc user mua lại; internal status |
| `Rejected` | Không hợp lệ/revoked/cannot fulfill | Giải thích/kênh hỗ trợ/khôi phục |

Không hiển thị giá hoặc kỳ hạn bằng số do client tự cấu hình khi store cung cấp localized ProductDetails/Product pricing. Điều khoản hủy/renewal phải rõ theo platform/product rules.

### 24.2. Tránh double purchase taps

Khi user bấm “Mua” hai lần trong 100 ms, UI cần khóa flow hoặc đảm bảo một billing launch phù hợp, nhưng **không dùng UI debounce như idempotency server**. Giao dịch store hợp lệ từ hai lần mua khác nhau phải được xử lý theo loại sản phẩm, trong khi cùng transaction retry chỉ grant một lần.

### 24.3. “Bạn đã thanh toán” khác “quyền sẵn sàng”

Tại trạng thái Play PURCHASED nhưng backend timeout:

~~~text
"Cửa hàng đã báo giao dịch hoàn tất.
 Chúng tôi đang xác minh để kích hoạt quyền lợi.
 Bạn không cần mua lại. Mở lại ứng dụng để kiểm tra."
~~~

Không nói “Thanh toán thất bại, hãy mua lại” nếu store đã có giao dịch; có nguy cơ double-charge hoặc user mất quyền.

### 24.4. Restore purchases

Cho phép user tìm lại non-consumables/subscriptions trong Settings theo hướng dẫn platform, không bắt tạo purchase mới. Với credits consumable, nên lấy từ backend account balance; không hứa StoreKit/Play restore sẽ trả lại tất cả giao dịch consumable đã finish/consume.

### 24.5. UI offline entitlement

Nếu account đã có quyền đã verify trước đó, cache có thể dùng cho một số tính năng offline theo policy; nhưng chức năng cloud/API vẫn kiểm entitlement ở server. Nếu user đang online và store đã revoked, không tự tiếp tục cho truy cập vô hạn chỉ vì UI cached `ACTIVE`.

### 24.6. Error state accessible

Một lỗi payment cần text rõ, không chỉ toast biến mất:

- “Thanh toán đang chờ” không phải lỗi.
- “Không thể xác minh lúc này” có nút thử lại và kênh hỗ trợ.
- “Quyền lợi đã kích hoạt” có link tới tính năng vừa mở.
- “Giao dịch đã thuộc tài khoản khác” có quy trình hỗ trợ, không lộ tên account kia.
- VoiceOver/TalkBack có thông báo trạng thái phù hợp, không phát âm “đã mua” trước delivery.

### 24.7. Không đưa purchaseToken vào support email

App có thể tạo **support request ID** từ backend để kiểm ledger; không khuyến khích người dùng copy JWS, purchase token, auth session hoặc screenshot lộ dữ liệu thanh toán. Nếu support cần order info, hướng dẫn chính sách xác minh danh tính/receipt phù hợp.

## 25. Telemetry, SLO và bảo vệ dữ liệu giao dịch

### 25.1. Những mốc có bằng chứng

| Event | Bằng chứng | Không có nghĩa |
| --- | --- | --- |
| `PurchaseStarted` | User/SDK flow | Store đã thu tiền |
| `StorePending` | Store reports pending | Cấp quyền hợp lệ |
| `StorePurchasedCandidate` | SDK/RTDN event | Backend đã verify |
| `VerificationSucceeded` | Trusted verifier result | Đã commit entitlement |
| `EntitlementCommitted` | DB transaction committed | Store completion đã xong |
| `PlayAckObserved` | Play API/store state | Subscription active forever |
| `PlayConsumeObserved` | Play API/store state | Credits đã được user dùng hết |
| `StoreKitFinishObserved` | App instrumentation | User sẽ không refund |
| `RefundReconciled` | Verified store state + DB adjustment | Xóa được mọi nghiệp vụ đã dùng |

Không gộp các event thành `payment_success` mà không rõ giai đoạn. Một dashboard đúng cần thấy được purchase stuck ở đâu.

### 25.2. Những chỉ số nên theo dõi

- `purchases_pending_count` và pending age buckets.
- `verification_failure_rate` theo store, reason class, app version.
- `verified_not_granted_count` và oldest age.
- `grant_committed_but_ack_pending`, `consume_pending` và jobs near deadline.
- `storekit_unfinished_count` được quan sát từ active clients (không giả đo mọi thiết bị).
- `duplicate_token_attempts` và account binding conflicts.
- `credit_grants_minus_refunds` theo business ledger, không lộ user.
- `subscription_reconciliation_lag` và stale entitlement counts.
- `refund/revoke_processed_latency` và support incident count.

### 25.3. Chọn SLO phù hợp

Ví dụ **mục tiêu nội bộ giả định**, không phải SLA được Google/Apple bảo đảm:

~~~text
95% valid purchases granted within 30 seconds after store confirms.
99.9% Play completion jobs attempted within 5 minutes of grant.
0 duplicate consumable credit grants per purchase key.
All detected revocations reconciled within product-defined window.
~~~

SLO cần đo từ các timestamp có bằng chứng, không dùng thời gian app callback như thời điểm thanh toán thành công tuyệt đối. Nếu store API/network outage, nên báo ảnh hưởng và kích hoạt support/reconciliation.

### 25.4. Không log dữ liệu nhạy cảm

Không đưa vào log thường:

- Full Google purchase token.
- Full Apple JWS/receipt.
- App Store private key, Google service account credentials.
- Full user email/PII hoặc payment method.
- Billing order details không cần thiết.

Có thể log **store type, environment, state transition, redacted purchase correlation ID, reason code, duration bucket**, với access controls và retention policy.

### 25.5. Tách lỗi hệ thống và lỗi khách hàng

| Failure class | Hệ quả | Ai hành động? |
| --- | --- | --- |
| Pending payment | Chưa cấp quyền | User/store chờ hoàn tất |
| Backend verify timeout | Chưa thể xác minh | Backend retry/monitor |
| Purchase invalid/fraud | Không cấp; có thể refund/revoke | Security/support theo policy |
| Grant DB unavailable | Chưa có durable delivery | Backend retry/incident |
| Play ACK/consume 5xx | Đã cấp, store completion pending | Completion worker/ops |
| StoreKit unfinished | Đã/đang cấp, client chưa finish | App recovery |
| Entitlement stale after refund | Có nguy cơ cấp quyền sai | Reconciliation/ops |

Đừng hiện lỗi Play API nội bộ chi tiết (HTTP codes, token) cho người dùng như thể họ tự sửa được; dùng thông điệp phù hợp và đường hỗ trợ.

## 26. Kiểm thử sandbox/test stores và giới hạn chứng cứ

### 26.1. Tầng kiểm thử

| Tier | Chứng minh | Không thể tự chứng minh |
| --- | --- | --- |
| Pure unit | State machine, normalization, ledger idempotency, replay | Google/Apple thực chấp nhận completion |
| Backend integration | DB transaction, outbox, optimistic concurrency, webhook verifier mock | Store sản xuất hoạt động |
| Android license tester | Play Billing, pending, ACK/consume, renewals test | Mọi production device/plan |
| StoreKit Testing in Xcode | StoreKit flow, pending/Ask to Buy mô phỏng, Swift callbacks | App Store production receipt/Server Notifications end-to-end |
| Apple Sandbox/TestFlight | StoreKit sandbox transactions, server notifications môi trường test | Mọi production edge case |
| Signed release controlled test | Product configuration/credentials/callback trên build gần production | Financial correctness khi chưa chạy refund/reconciliation |

### 26.2. Android Play Billing Lab

Google có **license testers**, test payment instruments, **Play Billing Lab** và test subscriptions với thời gian gia hạn ngắn. Test tối thiểu:

- Approved one-time purchase.
- Declined purchase.
- Slow card PENDING → PURCHASED.
- Slow card PENDING → canceled.
- Non-consumable owned purchase không mua lại như consumable.
- Consumable consume → mua lại.
- Grant được commit nhưng ACK/consume job timeout.
- Subscription initial purchase, renewal, grace, hold, recover và cancel.
- Token mismatch, duplicate notification, refund/chargeback và voided purchase.

Thời gian test (các mốc vài phút) **không giống production**; không áp sleep/minute giả định vào production scheduler. Kiểm tài liệu Google theo loại purchase vì mốc acknowledgment test thay đổi theo test mode.

### 26.3. Apple StoreKit Testing và Sandbox

Test tối thiểu:

- `.success(.verified)` → backend grant → `finish()`.
- `.pending` / Ask to Buy → chưa grant, sau approval nhận `Transaction.updates`.
- `.userCancelled` không có grant.
- `.unverified` bị từ chối.
- Backend timeout → transaction unfinished.
- App restart → `Transaction.unfinished` → grant idempotent → finish.
- Restore non-consumable và subscription hiện hành.
- Consumable transaction lặp không cấp credits hai lần.
- Renewal/refund/revocation qua App Store Server Notifications V2.
- Multi-device, account switch và JWS environment mismatch.

StoreKit Testing local không thay kiểm signed JWS/backend production verifier đầy đủ. TestFlight và Sandbox có payment test semantics riêng; không có nghĩa một refund thật đã xảy ra trong môi trường production.

### 26.4. Fake clock và purchase state

~~~text
Given:
  store token T-ANDROID-001 = PENDING at T0.
When:
  fake clock moves past 3 days without PURCHASED.
Expect:
  no grant, no ACK; window hasn't started.

When:
  state becomes PURCHASED at T1.
Expect:
  verify + commit grant + ACK job immediately.
~~~

Đây là unit test logic, **không chứng minh Play refund engine**. Muốn kiểm auto-refund license tester cần môi trường Play test phù hợp với quy định test hiện hành.

### 26.5. Test crash và concurrent requests

Chạy đồng thời client purchase callback, RTDN và retry same token:

~~~text
3 requests with same Google purchase token.
2 backend workers.
1 DB forced crash after insert but before commit.
1 Play consume response timeout.
~~~

Expected: cuối cùng **một** credit movement +10 cho token, outbox completion được xử lý/reconciled, không có duplicate grant. Nếu DB crash trước commit, retry tự tạo bản grant; nếu crash sau commit, retry nhận AlreadyDelivered.

### 26.6. Signed builds, cấu hình môi trường

Không hardcode production product keys/store credentials trong test. Ghi:

~~~text
Build/commit and app package/bundle ID
Signing/entitlements/Play installation source
Google Play or Apple Sandbox environment
Test product IDs and eligible tester account
Backend environment
Verification API and webhook state
Purchase/entitlement ledger evidence (sanitized)
Completion observed by store
PASS/FAIL/NOT_RUN/BLOCKED
~~~

Không chụp giao dịch người thật hoặc log full tokens/JWS làm evidence công khai.

### 26.7. Khi không đủ tài khoản test hoặc store setup

Nếu chưa có Play Console products, license tester, App Store Connect settings hay sandbox backend, có thể hoàn thành **unit/contract tests** nhưng phải đánh dấu **NOT_RUN/BLOCKED** cho store E2E. Không dùng “fake SDK trả OK” làm chứng cứ Google đã acknowledge hoặc Apple đã finish giao dịch thật.

## 27. Ma trận 80 ca kiểm thử nghiệm thu

Mọi mã product, purchase token, transaction ID trong các bảng là **fixture giả định**. Khi nghiệm thu, từng case phải có tier, store environment, trạng thái ban đầu, điểm quan sát, assertions và PASS/FAIL/NOT_RUN/BLOCKED. Các hàng sau là **đặc tả test**, không phải tuyên bố đã chạy trên cửa hàng thật.

### 27.1. Trạng thái và verification

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| IAP-01 | Play trả `PENDING` | Không grant, không ACK/consume |
| IAP-02 | Play PENDING sau đó thành PURCHASED | Verify rồi grant/complete từ lúc PURCHASED |
| IAP-03 | Play PENDING sau đó canceled | Không grant, không ACK |
| IAP-04 | User hủy Play purchase UI | Không tạo fake transaction/entitlement |
| IAP-05 | Play PURCHASED nhưng backend verify timeout | Không grant mới khi chưa verify; retry an toàn |
| IAP-06 | Token thuộc package khác | Reject trước grant |
| IAP-07 | Product ID từ client khác store response | Store/catalog quyết định entitlement |
| IAP-08 | Client khai quantity=1000, store quantity=1 | Không grant 1000 units |
| IAP-09 | Token đã thuộc account U7, U8 submit | Không double grant hoặc chuyển owner âm thầm |
| IAP-10 | Apple `.pending` Ask to Buy | Không grant/finish; chờ approved transaction |
| IAP-11 | Apple `.unverified` JWS | Không grant/finish như successful delivery |
| IAP-12 | Apple `.verified` nhưng bundle/environment sai backend | Backend reject, không grant |

### 27.2. Android acknowledge và consume

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| IAP-13 | G-P1 non-consumable verified | Durable Pro grant trước ACK |
| IAP-14 | G-P1 ACK success | Completion job chuyển completed, quyền không grant lại |
| IAP-15 | G-P1 ACK timeout sau server grant | Ledger vẫn có Pro; worker retry/reconcile |
| IAP-16 | ACK store thành công nhưng response bị mất | Query thấy acknowledged, không báo false permanent failure |
| IAP-17 | G-P2 consumable verified | +10 credits đúng một lần trước consume |
| IAP-18 | G-P2 consume success | Store cho repurchase cùng product khi hợp lệ |
| IAP-19 | G-P2 consume timeout | Không cộng +10 lần hai, worker reconcile |
| IAP-20 | G-P2 đã consumed từ trước | Không consume/credit lại mù; đối chiếu ledger |
| IAP-21 | App gọi consume cho non-consumable | Test fail/policy chặn |
| IAP-22 | App gọi acknowledge thay consume cho consumable | Detect sai completion path |
| IAP-23 | Initial subscription token cần ACK | ACK sau durable active grant |
| IAP-24 | Normal subscription renewal không có token mới cần ACK | Không gọi ACK mới vô cớ |

### 27.3. iOS finish và khôi phục giao dịch

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| IAP-25 | `Product.purchase()` success verified | JWS verify + durable grant trước finish |
| IAP-26 | App StoreKit transaction unverified | Không cấp benefit từ dữ liệu không tin |
| IAP-27 | StoreKit pending Ask to Buy rồi approved | `Transaction.updates` xử lý giao dịch sau approval |
| IAP-28 | User cancelled StoreKit purchase | Không grant/finish transaction không tồn tại |
| IAP-29 | Backend verify timeout | Transaction chưa finish, UI báo đang xử lý |
| IAP-30 | Backend commit rồi app crash trước finish | `Transaction.unfinished` phục hồi, grant không lặp |
| IAP-31 | App finish rồi crash trước success UI | Quyền vẫn ở ledger, không grant mới |
| IAP-32 | `purchase()` và `updates` cùng transaction | Local inFlight + server idempotency, một grant |
| IAP-33 | StoreKit callback trong lúc paywall đóng | App-scoped listener vẫn xử lý |
| IAP-34 | Reinstall, non-consumable có current entitlement | Restore quyền qua verify/ledger |
| IAP-35 | Consumable đã finish trước reinstall | Credits theo backend balance, không tự phục hồi từ currentEntitlements |
| IAP-36 | AppStore.sync user chủ động chọn | Sync/restore theo policy, không tự gọi trong mọi launch |

### 27.4. Ledger, DB crash và concurrency

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| IAP-37 | 2 workers cùng mua G-P2 token | Unique constraint tạo một purchase grant |
| IAP-38 | Crash sau purchase insert nhưng trước DB commit | Rollback, retry grant đầy đủ |
| IAP-39 | Crash sau commit nhưng trước server HTTP response | Retry trả AlreadyDelivered, không +10 thêm |
| IAP-40 | Crash sau grant trước Play consume job | Durable outbox vẫn tồn tại và chạy |
| IAP-41 | Crash sau Play consume trước lưu completed | Query store đã consumed, không cộng trùng |
| IAP-42 | 2 backend instances cùng claim completion job | Lease/unique behavior, không grant/complete sai |
| IAP-43 | Một token submit 30 lần | Credit grant count=1 |
| IAP-44 | Hai token khác nhau cùng product | Hai legitimate credit grants đúng |
| IAP-45 | Apple 2 devices submit transaction 900001 | Một purchase ledger row, một benefit grant |
| IAP-46 | Apple originalTransactionID có 3 renewal transaction IDs | Không dedup mất các kỳ renewal hợp lệ |
| IAP-47 | Read model đã ACTIVE nhưng grant transaction chưa commit | API không trả entitlementCommitted=true |
| IAP-48 | DB crash trong credit usage EXPORT-801 | Retry không trừ credit hai lần |

### 27.5. Subscription, refund và revoke

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| IAP-49 | Play initial subscription PURCHASED | Entitlement theo store expiry, ACK khi cần |
| IAP-50 | Play renewal thành công | Update expiry theo store, không cộng 30 ngày tự suy |
| IAP-51 | Play grace period | Access theo store state + product policy |
| IAP-52 | Play account hold | Không cho quyền trái policy, UI hỗ trợ khôi phục |
| IAP-53 | User tắt auto-renew nhưng kỳ vẫn valid | Không revoke sớm nếu store chưa hết quyền |
| IAP-54 | Plan change có linkedPurchaseToken | Map đúng owner/entitlement; ACK token mới nếu cần |
| IAP-55 | Deferred replacement chưa tới effective time | Không bật tier mới trước hiệu lực |
| IAP-56 | Apple renewal event đến muộn | Status/expiry hiện hành thắng theo source of truth |
| IAP-57 | Apple refund/revocation đã ký hợp lệ | Reconcile revoke/adjustment một lần |
| IAP-58 | Google Voided Purchase đến lặp | Không tạo hai reversal cho một event |
| IAP-59 | Store refunded nhưng client candidate cũ PURCHASED | Không cấp lại quyền đã revoked |
| IAP-60 | Consumable refund sau khi dùng 8/10 credits | Áp policy reversal minh bạch, không double-negative balance |

### 27.6. Offline, account ownership và nhiều thiết bị

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| IAP-61 | Play PURCHASED khi backend offline | Không grant chưa verify; client queue hoặc RTDN cứu |
| IAP-62 | iOS verified nhưng backend offline | Chưa finish trong mô hình cloud; recover unfinished |
| IAP-63 | Offline với Pro entitlement đã cache hợp lệ | Dùng offline theo policy, không vượt TTL |
| IAP-64 | Offline hết TTL, subscription chưa kiểm mới | UI có trạng thái chưa xác minh, không tự gia hạn |
| IAP-65 | Client rớt mạng sau backend commit credits | Retry same token trả AlreadyDelivered |
| IAP-66 | U7 logout, U8 login trong lúc verify | Không render grant U7 vào U8 |
| IAP-67 | U8 submit lại token đã thuộc U7 | Ownership conflict, không chuyển account |
| IAP-68 | User mua trên Android rồi xem trên iPad cùng internal account | Backend entitlement mapping hợp lệ, không giả Apple đã mua |
| IAP-69 | User reinstall trên thiết bị mới | Non-consumable/subscription restore; credits từ server ledger |
| IAP-70 | Two purchases đồng thời khác tokens | Không chặn hoặc mất grant hợp lệ |
| IAP-71 | RTDN/subscription webhook đến trước client callback | Server xử lý khi có đủ identity, idempotent khi client đến |
| IAP-72 | Webhook refund đến sai thứ tự với renewal | Reconciliation xử lý đúng effective store state |

### 27.7. Security, metrics và store E2E

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| IAP-73 | Client khai `grantCredits=1000000` | Backend bỏ client quantity, dùng verified catalog/store |
| IAP-74 | Apple JWS chỉ base64 decode, chưa verify signature | Không cấp entitlement |
| IAP-75 | Webhook giả có `type=SUBSCRIBED` | Reject nếu không có valid store signed evidence |
| IAP-76 | App APK/IPA bị trích xuất | Không có server API secrets/private signing keys |
| IAP-77 | Logs, metrics, support ticket | Không có raw purchase token/JWS/account secrets |
| IAP-78 | Completion jobs gần ACK deadline | Có metrics/alert/worker retry có kiểm soát |
| IAP-79 | Test Google Play license tester/Apple Sandbox | Assertions store status và entitlement có evidence |
| IAP-80 | Store sandbox/hardware test chưa chạy | Báo NOT_RUN/BLOCKED, không ghi PASS giả |

### 27.8. Một ca Given–When–Expect đầy đủ

~~~text
Case: IAP-39
Given:
  Google Play token T-ANDROID-002 for photo_export_10.
  Store verified: PURCHASED, quantity 1, account U7.
  Backend has no prior purchase/credit ledger for token.
When:
  Backend transaction inserts purchase row, +10 credit movement,
  updates balance, inserts consume completion job, then COMMIT.
  HTTP response to Android is lost due to simulated network failure.
  Android retries same token.
Expect:
  Exactly one purchase row and +10 credits movement.
  Backend returns ALREADY_DELIVERED, no second +10.
  Consume completion job exists and executes/reconciles once.
  User is not told to purchase again.
  No full token/JWS appears in logs.
Evidence:
  DB assertions, HTTP fake, worker trace, UI state.
Tier:
  backend integration + client contract.
Store real:
  NOT_RUN until Play license test verifies consume semantics.
~~~

### 27.9. Một test chỉ có ý nghĩa trong phạm vi của nó

Nếu fake Google Play service trả `acknowledged=true` và unit test PASS, nó chỉ chứng minh worker logic đã phản ứng đúng với fake. Nó **không chứng minh** Play production thực nhận ACK. Tương tự fake StoreKit `.verified` không chứng minh backend đã verify JWS/certificate chain thật. Cần test theo tầng và **để trống những kết luận chưa có chứng cứ**.

## 28. Những sai lầm thường gặp

**“User nhấn mua là có thể cấp quyền.”** Sai. Purchase flow đã bắt đầu chưa chứng minh store completed.

**“Android PENDING là PURCHASED nhưng chờ UI cập nhật.”** Sai. Không cấp/ACK/consume trước khi store xác nhận PURCHASED.

**“iOS .pending đã có transaction để finish.”** Không. `.pending` có thể đòi Ask to Buy/approval; chờ `Transaction.updates` và verified transaction.

**“StoreKit .verified nghĩa là subscription active mãi.”** Sai. Cần expiration/revocation/subscription status.

**“Đã verify giao dịch thì chắc quyền đã ghi vào DB.”** Sai. Verification và durable grant là hai bước khác nhau.

**“Acknowledge trên Android tự mở Pro trên app.”** Sai. Nó báo store đã xử lý, không tạo backend entitlement.

**“Consume trên Play nghĩa là đã sử dụng hết credits.”** Sai. Store consumption và business credit usage độc lập.

**“Consumable cần acknowledge rồi mới consume trong mọi trường hợp.”** Không. Google Play consume đã thực hiện acknowledgment requirement.

**“Non-consumable nên consume để dọn purchase token.”** Sai. Không biến one-time lifetime unlock thành repurchasable consumable.

**“Subscription renewal nào cũng cần acknowledge.”** Sai. Normal renewals không cần ACK lại; token mới/plan change có quy tắc riêng.

**“Cứ ACK transaction Google Play khi client báo PURCHASED rồi tính quyền sau.”** Nguy hiểm; backend crash có thể làm mất grant sau khi store đã ACK.

**“Cứ consume trước cho user mua lại nhanh, rồi ghi credits sau.”** Nguy hiểm; crash có thể mất token/delivery.

**“StoreKit finish() là bước xác minh JWS.”** Sai. Finish chỉ báo đã cung cấp content/service.

**“StoreKit finish() phải gọi trong defer bất kể backend grant ra sao.”** Sai với backend-managed entitlement: có thể finish trước delivery.

**“Apple finish() giống Google acknowledge trong mọi chi tiết, kể cả deadline 3 ngày.”** Sai. Semantics và API khác; không áp SLA Play lên StoreKit.

**“Có App Store Server Notification nghĩa là iOS đã gọi finish().”** Sai. Server notification cập nhật backend; finish là thao tác StoreKit transaction trên thiết bị.

**“Nếu client không mở lại, backend Google Play không có cách ACK.”** Không. Play Developer API + RTDN/outbox cho phép backend xử lý độc lập.

**“Google Play purchase token có thể dùng làm order ID duy nhất cho toàn bộ hóa đơn.”** Sai mục đích. Token là purchase identity/idempotency key theo store context; orderId có semantics khác và không luôn có.

**“Dùng orderId làm primary key là an toàn.”** Google cảnh báo có purchases không có orderId; dùng purchaseToken cho purchase idempotency.

**“ProductId là unique key đủ cho credits.”** Sai. User có thể mua consumable nhiều lần, mỗi purchase token mới đều phải grant.

**“Có thể kiểm trùng bằng một Boolean in-memory.”** Sai. Restart, nhiều backend workers/thiết bị có thể chạy song song.

**“SELECT token chưa tồn tại rồi INSERT riêng là atomic.”** Không. Hai workers cùng đọc trước khi insert; cần unique constraint + transaction.

**“Purchase row đã ghi thì chắc credit movement đã ghi.”** Không nếu hai thao tác DB không cùng transaction/recovery state.

**“Nếu HTTP response đã gửi nhưng DB chưa commit vẫn có thể nói Delivered.”** Không. Phải đợi durable commit.

**“Timeout của ACK nghĩa là Google chắc chắn không nhận.”** Không. Response có thể mất sau khi store đã xử lý; phải query/reconcile state.

**“Một store webhook đến hai lần là hai giao dịch.”** Sai. Dedupe notification ID và transaction identity.

**“Các webhooks luôn đến đúng thứ tự.”** Không. Cần state version/effective time/current store API.

**“Apple originalTransactionId phải unique cho từng renewal.”** Không. Nó gắn nhiều transactions cùng subscription chain; từng transaction có ID riêng.

**“Một purchase token được gửi từ U8 thì tự chuyển quyền từ U7.”** Sai. Đây có thể là account conflict/fraud; cần recovery flow có xác thực.

**“Android obfuscatedAccountId là password đủ chứng minh người mua.”** Không. Nó hỗ trợ mapping, không thay account authentication.

**“Apple appAccountToken phải chứa email user.”** Không. Nên là UUID/mapping không lộ PII theo contract.

**“Một purchase được store verified trên iPhone có thể grant cho mọi internal accounts cùng máy.”** Sai. Entitlement ownership cần policy.

**“Store PurchaseState.PURCHASED thì backend không cần hỏi Google.”** Sai với kiến trúc có backend; client callback không phải server authority.

**“JWS có thể decode Base64 mà không kiểm signature.”** Sai. Payload không được coi tin cậy trước cryptographic verification.

**“App đã gửi verified JWS lên server nên có thể trust mọi field trong request.”** Không. Backend phải check bundle/environment/product/transaction/account mapping.

**“Ứng dụng có thể nhúng service account private key trong APK để tự query Developer API.”** Không. Server credentials phải ở backend.

**“Dùng local UserDefaults/SharedPreferences isPremium=true là bền vững cho cloud.”** Không. Có thể bị xóa/reinstall/đổi account hoặc sửa trái phép; cần server-backed entitlement.

**“currentEntitlements luôn chứa tất cả Apple consumables đã finish.”** Sai. Consumable credit cần app/backend ledger.

**“AppStore.sync nên được gọi ở mọi lần mở để chắc chắn.”** Không. Có thể gây prompts không cần thiết; dùng theo hướng dẫn restore flow.

**“Refund không cần xử lý vì đã ACK/finish.”** Sai. Refund/revoke có thể làm entitlement thay đổi về sau.

**“Cancel subscription tức là thu hồi ngay lập tức kỳ đã trả phí.”** Không mặc định. Kiểm expiry/store status.

**“Account hold nên vẫn cho Pro vĩnh viễn vì người dùng từng trả tiền.”** Sai. Phải áp current store/billing recovery policy.

**“Cứ cộng 30 ngày vào expiry khi thấy renewal của gói tháng.”** Không. Phải dùng store expiration/effective time.

**“Deferred upgrade có thể cấp tier mới ngay khi nhận notification request.”** Không. Chờ effective entitlement theo replacement status.

**“Một refund consumable luôn có thể trừ 10 vào balance dù user đã dùng 8 credits.”** Không có policy thì có thể tạo số âm/thu hồi nhầm quyền từ purchase khác.

**“Thanh toán thất bại, mua lại ngay” sau verify timeout là thông báo đúng.** Không. Store có thể đã thu tiền; UI phải báo đang xác nhận và retry.

**“Một test mock trả OK đủ chứng minh Play ACK hoặc StoreKit finish production.”** Không. Phải có store sandbox/license tester/signed build evidence đúng tầng.

**“ACK timeout trong test không cần quan sát worker nữa.”** Sai. Đây chính là trường hợp cần outbox retry/metrics.

**“Full purchase token/JWS đưa vào logs để debug là bình thường.”** Không. Đây là evidence nhạy cảm, cần redaction/access controls.

**“Nếu refund event đến sau purchase callback thì callback cuối cùng thắng.”** Không. Phải dựa current verified store state, không arrival order.

**“Người dùng mua trên Android thì Apple receipt cũng tồn tại cho cùng entitlement.”** Không. Cross-platform benefit có thể chung account nhưng receipts/tokens của hai cửa hàng tách biệt.

**“Đã unlock Pro thì không cần đối chiếu store khi app mở lại.”** Không. Refund, expiry và account state có thể đổi.

**“Không crash là đủ chứng minh không cấp credits trùng.”** Không. Assert database sums, unique purchase keys, outbox states và store completion evidence.

## 29. Quy trình triển khai và checklist trước phát hành

### 29.1. Quy trình 20 bước

1. **Xác định loại product và entitlement**: non-consumable, consumable, subscription; phân biệt mã sản phẩm Android/iOS.
2. **Rà điều khoản store và product catalog** theo môi trường/loại khách hàng/vùng địa lý.
3. **Thiết kế server-owned account entitlement** và chính sách restore/transfer, tránh cấp sai user.
4. **Chọn một owner cho Play completion** (backend hoặc client-only), không cho hai phía chạy đua.
5. **Tạo purchase ledger** có unique store transaction key, app identity và environment.
6. **Tạo entitlement/credit ledger** với idempotent grant/reversal và thời điểm hiệu lực.
7. **Tạo completion outbox** commit cùng grant; worker retry/backoff/monitor.
8. **Viết Google Play verifier** qua Developer API cho one-time/subscriptions, check PENDING/PURCHASED.
9. **Viết Apple JWS verifier** dùng thư viện/chain tin cậy và check bundle/environment.
10. **Định nghĩa verified product → benefit mapping**, không tin client quantity/price.
11. **Tích hợp BillingClient callback/query** chỉ phát candidate/nhận backend entitlement.
12. **Tích hợp StoreKit 2 purchase/updates/unfinished/currentEntitlements** theo app-scoped service.
13. **Giữ đúng thứ tự grant-before-ACK/consume/finish**, trả receipt khi durable.
14. **Thêm RTDN và App Store Server Notifications V2** với signature/ID validation.
15. **Tính subscription state** từ store expiry/grace/hold/renewal/upgrade/revocation.
16. **Thiết kế UI pending/verification/ready/error/restore**, không bảo user mua lại khi timeout.
17. **Thiết kế offline/cache policy** và xử lý logout/cross-account purchase.
18. **Chạy crash injection và concurrent duplicate tests** cho mọi điểm ngắt.
19. **Chạy Play license tester/StoreKit sandbox/physical signed builds**, refund/renewal tests.
20. **Thiết lập reconciliation, completion deadline alerts, support workflow và rollout monitoring**.

### 29.2. Checklist verify và durable grant

- [ ] Không grant khi Play PENDING hoặc Apple pending/unverified.
- [ ] Server kiểm package/bundle ID, product ID, environment, current status.
- [ ] Store evidence được verify, không chỉ decode payload client.
- [ ] Owner internal account/tenant được ràng buộc hợp lệ.
- [ ] Purchase key unique ở DB, không chỉ local mutex.
- [ ] Credits grant + purchase row + outbox commit cùng transaction.
- [ ] Non-consumable grant không bị nhân qua retry/reinstall.
- [ ] Subscription có expiry/state, không dùng isPremium forever.
- [ ] Grant chỉ được báo complete sau DB commit.
- [ ] Server idempotent khi hai thiết bị cùng submit token/transaction ID.

### 29.3. Checklist Android

- [ ] Billing Library version tương thích Play policies và target SDK.
- [ ] `PurchasesUpdatedListener` xử lý PURCHASED/PENDING/cancel đúng.
- [ ] `queryPurchasesAsync` và backend RTDN/reconciliation không bị quên.
- [ ] Play purchase token được verify qua đúng package/Developer API.
- [ ] Non-consumable và subscription cần ACK được acknowledge sau grant.
- [ ] Consumable được consume sau grant; consume cũng ACK.
- [ ] Không consume non-consumable/subscription.
- [ ] Không ACK pending hoặc unverified.
- [ ] Renewal bình thường không ACK lại.
- [ ] Completion job retry/backoff, alarm trước 3-day production window.
- [ ] License tester pending/refund/consume/repurchase cases có evidence.
- [ ] Out-of-app/cross-sell purchase nếu áp dụng có backend path.

### 29.4. Checklist iOS

- [ ] StoreKit 2 purchase result branches đầy đủ.
- [ ] `VerificationResult.verified` và JWS backend verification không bị trộn.
- [ ] App-scoped `Transaction.updates` listener khởi tạo sớm.
- [ ] `Transaction.unfinished` recovery sau crash/login.
- [ ] `Transaction.currentEntitlements` dùng đúng loại product, không kỳ vọng consumables đã finish.
- [ ] `finish()` chỉ sau khi durable delivery confirmed.
- [ ] AppStore.sync/restore UI theo user intent và Apple guidance.
- [ ] Server Notifications V2 signature validation/dedup/reconciliation.
- [ ] Transaction ID + original ID được lưu đúng semantics.
- [ ] Revocation/expiration và account binding được kiểm.
- [ ] StoreKit Testing/Sandbox/TestFlight signed configuration đã nghiệm thu.

### 29.5. Checklist security, support và privacy

- [ ] Server credentials không nằm trong mobile binary.
- [ ] Purchase tokens/JWS không nằm trong logs/analytics/support ảnh public.
- [ ] Hành vi khi U8 submit purchase của U7 có policy và test.
- [ ] Không lộ thông tin tài khoản cũ sau logout/switch.
- [ ] Không lấy device ID làm chủ sở hữu quyền cloud.
- [ ] Không tự cộng quantity/credits từ request của client.
- [ ] Refund/revoke có reversal audit và chống replay.
- [ ] Có quy trình xử lý user bị charge nhưng chưa nhận quyền.
- [ ] Không yêu cầu user mua lại ngay khi verify timeout.
- [ ] Store/app status có support request ID được che dữ liệu.

### 29.6. Checklist vận hành/reliability

- [ ] Outbox jobs không biến mất khi process crash.
- [ ] Worker claim lease, có retryable/permanent error classes.
- [ ] Play completion state được query khi response mất.
- [ ] Apple unfinished transactions được scan khi app trở lại.
- [ ] RTDN/App Store Server Notifications không bị coi là exactly-once/in-order.
- [ ] Reconciliation worker query store current state.
- [ ] Alert cho granted-but-not-completed jobs gần deadline.
- [ ] Dashboard phân biệt store purchase, backend grant và completion.
- [ ] Unit/integration/store E2E có test IDs và bằng chứng riêng.
- [ ] Test chưa chạy được đánh NOT_RUN/BLOCKED, không tự PASS.

### 29.7. Tiêu chí nghiệm thu cuối

~~~text
Verified:
  Valid store evidence, right app/product/environment/owner.

Granted:
  Durable transaction record and entitlement exactly once.

Completed:
  Android ack/consume, iOS finish after delivery.

Resilient:
  Crash, timeouts, duplicates and multi-device retries recover.

Reconciled:
  Subscription renewals, refunds, revocations and restorations.

Private:
  Token/JWS/credentials not exposed.

Evidence:
  Server database + store state + client UX, tested separately.
~~~

**Một entitlement active nhưng store completion chưa xong là công việc chưa được khép lại**. Một store completion thành công nhưng entitlement chưa durable là lỗi giao hàng. Release phải có khả năng quan sát và giải quyết **cả hai chiều lệch**.

## 30. Bài tập thực hành

Các bài tập **độc lập** và đều sử dụng dữ liệu synthetic. Nếu đề không cho một trường store status cần thiết, hãy nêu “cần verify với store” thay vì tự giả trạng thái. Không cộng dồn tài khoản/credits từ bài trước sang bài sau.

### Bài tập 1 — Phân loại sản phẩm và completion

Ba sản phẩm: `inspection_pro_lifetime` là one-time non-consumable; `photo_export_10` là one-time consumable; `field_team_monthly` là auto-renewable subscription. Với mỗi sản phẩm, chọn completion phù hợp trên **Google Play** và **StoreKit 2**. Giải thích vì sao Android consume không là thao tác trừ credits và Apple finish không là Google consume.

### Bài tập 2 — Pending payment

Thời điểm UTC độc lập:

| Mốc | Store state |
| --- | --- |
| 15/12/2026 08:00 | Play PENDING |
| 17/12/2026 08:00 | Vẫn PENDING |
| 17/12/2026 09:00 | Chuyển PURCHASED |

Khi nào được bắt đầu verify/grant/ACK? Mốc 3-day production acknowledgment window tính từ khi nào theo tài liệu Google hiện hành? Có được cộng quyền vào ngày 15 vì user đã nhìn thấy purchase UI không?

### Bài tập 3 — Acknowledge bị mất response

G-P1 đã PURCHASED, backend verify và commit `report_pro` entitlement cho U7. Google Play acknowledge thành công nhưng mạng đứt trước khi worker nhận response. Worker nên ghi completion FAILED vĩnh viễn hay query trạng thái để đánh dấu completed? Có cần cấp Pro lần hai?

### Bài tập 4 — Consumable consume quá sớm

G-P2 mua `photo_export_10` bằng token T-ANDROID-002. Developer gọi consume **trước**, app crash ngay sau đó, chưa có credit ledger row. Giải thích rủi ro mất quyền lợi. Thiết kế lại thứ tự với DB transaction và outbox. Khi store báo consumed mà ledger thiếu, hệ thống cần đối chiếu gì?

### Bài tập 5 — Tổng credits sau callback lặp

Dữ liệu độc lập: balance ban đầu **4**. Token T-1 của `photo_export_10` là giao dịch PURCHASED hợp lệ quantity=1, được client/RTDN/retry submit **3 lần**. Token T-2 là **giao dịch mua mới khác token**, cùng product, quantity=1. Không có credits được sử dụng/refund trong bài.

Tính balance cuối và số credit-grant movements. Vì sao dedup theo productId làm sai và dedup theo purchaseToken là phù hợp?

### Bài tập 6 — Multi-quantity và client khai gian

Store verified `photo_export_10` với **quantity=2**, client tự gửi `grantCredits=10000`. Catalog định nghĩa **10 credits cho một đơn vị**. Backend cộng bao nhiêu credits và lấy quantity từ đâu? Nếu store API không cung cấp một trường quantity phù hợp cho product type/version đang dùng, cần làm gì thay vì đoán?

### Bài tập 7 — Apple StoreKit .pending

User thực hiện Ask to Buy lúc **T0** và `Product.purchase()` trả `.pending`. App đóng, phụ huynh approve lúc **T2**, user mở lại app ở **T3**. Trong khoảng chưa approved có được grant/finish không? Tại T3 app xử lý bằng những transaction sources nào, theo thứ tự nào?

### Bài tập 8 — StoreKit finish sau backend commit

Transaction Apple **900001** đã `.verified`. Backend xác minh JWS và commit quyền lúc **10:00:00**; iPhone crash **10:00:01** trước `finish()`, khởi động lại **10:05**. Mô tả phục hồi với `Transaction.unfinished` và backend `ALREADY_DELIVERED`. Có được cấp lại quyền vì app vừa restart không?

### Bài tập 9 — Verified cục bộ nhưng server reject

Một transaction trả `.verified` ở StoreKit, nhưng backend phát hiện **bundleId/environment không thuộc app production**. App có được gọi `finish()` ngay và hiển thị “Pro activated” không? Cần phân biệt lỗi môi trường sandbox và dấu hiệu sai app ra sao?

### Bài tập 10 — Restore sau reinstall

User U7 mua `inspection_pro_lifetime` và 10 credits trên iPhone, dùng 3 credits, sau đó reinstall. `Transaction.currentEntitlements` có non-consumable hợp lệ, consumable đã finish và **backend credit ledger ghi +10, -3**. Ứng dụng khôi phục những quyền gì, số dư bao nhiêu và dùng nguồn nào?

### Bài tập 11 — Subscription renewal không cần ACK lại

Một Google Play subscription ban đầu có token T-OLD, đã ACK và có expiry 15/01/2027. Store thông báo **normal renewal thành công** và expiry mới là **15/02/2027**, token liên quan không cần acknowledgment mới. Backend nên thay đổi gì? Tại sao không gọi ACK mỗi khi nhận RTDN renewal và không cộng cứng 30 ngày?

### Bài tập 12 — Cancel renewal nhưng vẫn còn kỳ trả phí

User hủy auto-renew ngày **05/01/2027**, subscription trên store còn hiệu lực đến **15/01/2027** và không bị refund/revoke. Theo policy thông thường, ứng dụng có nên khóa Pro ngay lúc hủy không? Đến khi nào cần reconcile tiếp? Điều gì khác nếu store thông báo revoke ngay?

### Bài tập 13 — Subscription upgrade deferred

User có gói Basic còn hiệu lực, đặt **deferred replacement sang Pro** ở kỳ tới. Store chỉ cho Pro có hiệu lực từ **01/02/2027**. App nhận notification yêu cầu đổi gói từ **20/01/2027**. Có được cấp Pro ngay ngày 20/1? Backend kiểm những fields/quan hệ token nào để định thời điểm cấp?

### Bài tập 14 — Refund sau khi đã dùng credits

Tình huống độc lập: token T-R mua 10 credits, user dùng 8, còn 2. Store xác minh refund/revoke của T-R; không có token mua khác. Nếu policy chỉ thu hồi **credits chưa dùng** và đưa phần đã dùng vào dispute/audit, số dư mới là bao nhiêu? Vì sao không đơn giản trừ 10 rồi gửi số dư âm -8 cho user?

### Bài tập 15 — Hai backend workers và unique key

Hai workers đồng thời nhận cùng Google token T-ANDROID-002. Cả hai cùng query Google thành công và cùng thấy `PURCHASED`; mỗi worker muốn tạo `+10 credits`. Hãy viết pseudocode transaction sử dụng **unique(store,environment,app,token)**, credit movement keyed by origin token và completion outbox. Vì sao chỉ dùng mutex trong một process không đủ?

### Bài tập 16 — RTDN/Webhook đến sai thứ tự

Backend nhận một renewal đã xác minh cho kỳ subscription đến **15/03/2027**, rồi nhận notification cũ của kỳ đến **15/02/2027**. Có được ghi đè expiry về tháng 2 vì notification tháng 2 đến sau không? Hãy đề xuất version/effective time và cách query current store state.

### Bài tập 17 — JWS giả và client-supplied price

Client gửi JSON với `isPremium=true`, `pricePaid=99.99` và một chuỗi JWS do chính client tự tạo, signature không hợp lệ. Backend cần từ chối ở bước nào? Có được giải mã payload để “lấy productId rồi grant tạm” không? Log gì cho an toàn?

### Bài tập 18 — Mất HTTP response sau commit

Backend verify T-ANDROID-002, commit +10 credits và outbox consume, nhưng HTTP 200 bị mất trên đường về máy Android. App retry **đúng token**. Backend nên trả gì? User nên thấy thông điệp nào? Nếu completion worker consume thành công trong lúc đó có làm thay đổi số credits không?

### Bài tập 19 — Đọc dashboard

Báo cáo giả định gồm **1.000 purchase candidates**, **850 verification success**, **830 durable entitlement grants**, **800 Play completions observed**, **20 verification pending**, và 30 completion jobs đang retry. Mỗi chỉ số có thể có mẫu số/đối tượng khác nhau, nên không giả các nhóm tạo thành một phép trừ chính xác.

1. Có được nói 850 users đã nhận quyền lợi không?
2. Tỉ lệ `830/850` bằng bao nhiêu %, nó chỉ mô tả gì?
3. Có được nói 800 purchase completions đồng nghĩa 800 active subscriptions không?
4. Những cảnh báo reconciliation/ownership/near-deadline nào cần có?

### Bài tập 20 — Kế hoạch kiểm thử đầy đủ

Thiết kế **ít nhất 12 ca Given–When–Expect**, bao gồm:

- Play PENDING → PURCHASED, canceled và cửa sổ ACK.
- Android non-consumable ACK, consumable consume/repurchase.
- Play ACK timeout sau grant, consume thành công nhưng response mất.
- Apple verified/pending/unverified và `Transaction.finish()`.
- iOS app crash sau grant trước finish; `Transaction.unfinished`.
- Apple consumable restore sau reinstall và backend balance.
- Purchase token/Apple transaction ID lặp do nhiều sources.
- DB crash ở giữa grant/outbox, 2 backend workers.
- Subscription initial/renewal/grace/hold/cancel/upgrade.
- Refund/revoke đến muộn.
- Đổi internal account và token ownership.
- Store secrets/log privacy và signed license tester/sandbox evidence.

Với mỗi ca phải ghi **tier, store environment, fixture/owner, trạng thái đầu-cuối, DB assertion, completion outcome, UI message, PASS/FAIL/NOT_RUN**. Không đưa tokens/receipt thật vào đề kiểm thử công khai.

## 31. Gợi ý tự đối chiếu 20 bài tập

<details>
<summary>Mở đáp án và tiêu chí chấm</summary>

**Bài 1 — Loại sản phẩm và completion.** Google Play: non-consumable và subscription cần ACK khi token/state yêu cầu; consumable dùng **consume** sau grant, cũng đáp ứng ACK. StoreKit 2 dùng **finish()** cho transaction đã verified sau khi delivery được hoàn thành, không có “consume token” giống Play. Credit usage là command nghiệp vụ khác store completion.

**Bài 2 — Pending.** Không grant/ACK tại hai mốc PENDING. Sau **09:00 UTC ngày 17/12/2026** store chuyển PURCHASED thì mới thực hiện backend verification, durable grant và ACK khi cần. Cửa sổ 3 ngày production tính từ thời điểm PURCHASED, nên theo dữ kiện mốc ước lượng sẽ là **09:00 UTC ngày 20/12/2026** nếu không có quy tắc khác áp dụng. Không lợi dụng deadline để đợi; xử lý ngay. UI paywall không thay store proof.

**Bài 3 — ACK response mất.** Ledger Pro U7 đã commit nên không grant thêm. Worker query Google Play current acknowledgement state; nếu store báo acknowledged, mark job Completed. Nếu chưa ACK và purchase vẫn hợp lệ, retry theo policy/backoff. Timeout không là bằng chứng thất bại vĩnh viễn.

**Bài 4 — Consume quá sớm.** Vì consume có thể làm purchase không còn hiện như owned purchase active, crash trước ledger dễ khiến user không nhận credits. Đúng: verify token, DB transaction ghi purchase + credit movement + completion outbox rồi commit; worker mới consume. Nếu thấy consumed mà ledger thiếu, đưa vào reconciliation/support với store evidence và kiểm tránh cấp trùng, không tự cộng dựa vào client raw claim.

**Bài 5 — Credits.** T-1 hợp lệ một lần cộng 10; hai bản submit lặp là no-op. T-2 token mới cộng thêm 10. Balance = **4 + 10 + 10 = 24**; số **credit grant movements là 2**. Dedup theo productId sẽ loại nhầm T-2, dedup theo raw callback occurrence sẽ cấp T-1 ba lần.

**Bài 6 — Quantity.** Store xác minh quantity=2, catalog=10/unit → **20 credits** một lần cho purchase key. Bỏ request client `grantCredits=10000`. Nếu verifier không lấy được quantity đáng tin, **không đoán** và không cấp theo client; dùng API/version có dữ liệu chuẩn hoặc đưa vào trạng thái xử lý/support.

**Bài 7 — Ask to Buy.** T0 .pending chưa có verified completed transaction để deliver/finish. Sau approval, dùng `Transaction.updates` listener, startup `Transaction.unfinished` và current entitlement/reconciliation phù hợp; verify transaction/JWS, account mapping, backend durable grant rồi finish. Không giả user phải giữ màn Purchase mở tới T2.

**Bài 8 — Crash trước finish.** Backend đã commit transaction 900001. Tại 10:05 `Transaction.unfinished` cung cấp giao dịch chưa finish; app gửi signed JWS, backend unique transaction key trả ALREADY_DELIVERED, app gọi `await transaction.finish()`. Không grant thêm. Transaction listener có thể được nhận lặp, nhưng ledger không đổi.

**Bài 9 — Local verified nhưng server mismatch.** Không gọi finish như đã giao Pro và không báo active khi backend chưa commit. Kiểm bundle/environment, catalog, JWS chain và bản build. Nếu sandbox receipt đi nhầm production verifier, sửa endpoint/config test; nếu identity không phù hợp, reject/triage và không unlock.

**Bài 10 — Restore.** Non-consumable được verify/khôi phục từ StoreKit current entitlement + backend ownership ledger, mở Pro cho U7. Consumable balance lấy từ backend movements: **10 - 3 = 7 credits**. Finished consumables không mặc định xuất hiện trong `Transaction.currentEntitlements`; không cộng +10 lần nữa khi restore.

**Bài 11 — Renewal.** Trạng thái store cho expiry **15/02/2027** được cập nhật bền vững trong entitlement/subscription ledger; normal renewal không ACK lần nữa khi không có token/state yêu cầu. Không cộng 30 ngày vì calendar month/offer/grace/replacement khác nhau; dựa `expiryTime` verified.

**Bài 12 — Cancel.** Trong trường hợp store xác nhận quyền đã trả phí còn hiệu lực và không có revoke/refund, giữ access tới **15/01/2027** theo product policy. Đến/đi qua mốc cần reconcile expiry và các events mới. Nếu revoke ngay, áp thời điểm revoked/store state, không giả duy trì tới paid period end.

**Bài 13 — Deferred.** Không cấp Pro ngày 20/01 khi store nói chỉ có hiệu lực từ **01/02/2027**. Backend kiểm `linkedPurchaseToken`/replacement mode, subscription line items, current expiry, product/offer và effective entitlement. Không dùng thời điểm nhận notification làm thời điểm kích hoạt tier mới.

**Bài 14 — Refund consumable.** Theo policy chỉ thu hồi credits chưa dùng từ token này, số dư từ **2 → 0**. Phần **8 đã sử dụng** ghi dispute/risk/audit, không tự tạo -8 balance nếu chưa có chính sách. Reversal keyed theo store refund event/token để không trừ 2 lần.

**Bài 15 — Concurrent grant.** Mở DB transaction, `INSERT purchase UNIQUE(store,environment,app,token) ON CONFLICT DO NOTHING`. Chỉ request tạo purchase record mới được insert credit movement `+10` và outbox consume job; tất cả commit cùng transaction. Request trùng kiểm owner và trả ALREADY_DELIVERED, không tạo movement mới. Mutex chỉ bảo vệ workers cùng process, không bảo vệ scale-out/process restart; cần unique DB constraints và atomic conditional inserts.

**Bài 16 — Webhook sai thứ tự.** Không hạ expiry từ **15/03** xuống **15/02** chỉ vì event cũ tới sau. Dedupe event occurrence, kiểm transaction identity/effective time và query current store subscription state nếu cần. Chỉ ghi thay đổi phù hợp thứ tự nguồn đã xác minh và business policy, không theo HTTP arrival time.

**Bài 17 — JWS giả.** Reject tại bước **cryptographic signature verification** trước khi tạo VerifiedPurchase. Không giải mã Base64 làm bằng chứng hoặc cấp tạm từ `isPremium`/`pricePaid` client. Log reason=INVALID_SIGNATURE, request correlation ID redacted, store/environment, không log toàn JWS/token.

**Bài 18 — Response mất.** Backend query ledger thấy same token đã grant +10, trả **ALREADY_DELIVERED** và số dư hiện hành, không cộng thêm. UI “Quyền lợi đã được kích hoạt”; nếu cần load lại balance. Consume thành công chỉ thay store completion/repurchase eligibility, **không trừ hoặc cộng credits**.

**Bài 19 — Dashboard.** Không: 850 là verified results, chưa chắc 850 grants. `830/850 ≈ 97,65%` là tỷ lệ durable grants trên verified successes **nếu các mẫu số tương ứng cùng cohort/thời gian**, không chứng minh đúng 20 bị mất. 800 Play completions có thể gồm consumables/non-consumables/subscriptions và không tương đương 800 active subscriptions. Cần theo dõi stuck verification/grant, completion jobs near deadline, ownership conflicts, refund lag và đối chiếu định nghĩa từng metric.

**Bài 20 — Kế hoạch.** Mỗi case phải ghi Given/When/Expect, tier, app build, product/store env, session ownership, DB key/movement assertions, Play/StoreKit completion state và UI. Tối thiểu phải có các ca PENDING, verify mismatch, ACK/consume đúng loại, StoreKit unfinished, crash trước/sau commit, duplicate callbacks/RTDN, account switch, subscription renew/refund, restore, privacy và store sandbox. **Fake passes không chứng minh store production completion**, ghi NOT_RUN/BLOCKED nếu thiếu môi trường thực.

</details>

## 32. Tài liệu chính thức và đối chiếu khi cập nhật SDK/store policy

Những quy định về purchase acknowledgment, Google Play Billing Library, subscription plans, App Store Server APIs và test environments **có thể thay đổi theo phiên bản/market**. Các đường dẫn sau là nguồn chính thức nên kiểm trước khi triển khai production. Mã sample trong bài mang tính **đào tạo**, chưa chạy build hoặc test store thật.

### 32.1. Google Play Billing

1. **Integrate the Google Play Billing Library:** https://developer.android.com/google/play/billing/integrate
2. **Fight fraud and abuse:** https://developer.android.com/google/play/billing/security
3. **One-time purchase lifecycle:** https://developer.android.com/google/play/billing/lifecycle/one-time
4. **Subscription lifecycle:** https://developer.android.com/google/play/billing/lifecycle/subscriptions
5. **About subscriptions and plan changes:** https://developer.android.com/google/play/billing/subscriptions
6. **Billing Library release notes:** https://developer.android.com/google/play/billing/release-notes
7. **Test billing integration:** https://developer.android.com/google/play/billing/test
8. **Test one-time products:** https://developer.android.com/google/play/billing/test/one-time
9. **Test subscriptions:** https://developer.android.com/google/play/billing/test/subscriptions
10. **Google Play Developer API overview:** https://developers.google.com/android-publisher

Đặc biệt, tài liệu tích hợp Play Billing quy định: **verify purchase → grant entitlement → notify user → acknowledge/consume theo product**. Với consumables, `consume` cũng thực hiện acknowledgment; backend được khuyến nghị để giảm rủi ro mạng/client và bảo đảm completion không phụ thuộc việc user mở app lại.

### 32.2. Google Play Developer API cụ thể

1. **Products get:** https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.products/get
2. **Products acknowledge:** https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.products/acknowledge
3. **Products consume:** https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.products/consume
4. **Subscriptions V2 get:** https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.subscriptionsv2/get
5. **Subscriptions acknowledge:** https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.subscriptions/acknowledge
6. **Voided Purchases list:** https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.voidedpurchases/list

Đối chiếu phiên bản API/method đang dùng: **tên resource trả trạng thái V2 không có nghĩa method completion có cùng tên V2**. Đừng paste request mẫu vào production khi chưa kiểm Play Developer API credentials, permission, package ID và store response schema.

### 32.3. StoreKit 2 và App Store Server APIs

1. **StoreKit framework:** https://developer.apple.com/documentation/storekit
2. **Transaction:** https://developer.apple.com/documentation/storekit/transaction
3. **VerificationResult:** https://developer.apple.com/documentation/storekit/verificationresult
4. **Transaction.finish():** https://developer.apple.com/documentation/storekit/transaction/finish()
5. **Transaction.unfinished:** https://developer.apple.com/documentation/storekit/transaction/unfinished
6. **Transaction.currentEntitlements:** https://developer.apple.com/documentation/storekit/transaction/currententitlements
7. **Product.PurchaseResult:** https://developer.apple.com/documentation/storekit/product/purchaseresult
8. **App Store Server Notifications V2:** https://developer.apple.com/documentation/appstoreservernotifications/app-store-server-notifications-v2
9. **Receiving App Store Server Notifications:** https://developer.apple.com/documentation/appstoreservernotifications/receiving-app-store-server-notifications
10. **App Store Server API:** https://developer.apple.com/documentation/appstoreserverapi
11. **Get started with In-App Purchases using StoreKit views:** https://developer.apple.com/documentation/storekit/getting-started-with-in-app-purchases-using-storekit-views

Apple nêu rõ `finish()` dùng **sau khi ứng dụng đã cung cấp nội dung hoặc kích hoạt dịch vụ**. StoreKit 2 có `Transaction.unfinished` để khôi phục giao dịch chưa hoàn tất và `Transaction.currentEntitlements` để kiểm tra quyền hiện hành cho product types thích hợp; **không suy consumable đã finish phải xuất hiện trong currentEntitlements**.

### 32.4. Privacy và chính sách bán hàng

1. **Google Play Payments policy:** https://support.google.com/googleplay/android-developer/answer/9858738
2. **Apple App Review Guidelines:** https://developer.apple.com/app-store/review/guidelines/
3. **Apple In-App Purchase overview:** https://developer.apple.com/in-app-purchase/
4. **Apple StoreKit testing documentation:** https://developer.apple.com/documentation/storekit
5. **Google Play Billing security guidance:** https://developer.android.com/google/play/billing/security

Nội dung ở đây không phải tư vấn pháp lý hoặc quy định cố định cho mọi storefront. Nếu sản phẩm dùng alternative billing, external purchase links, enterprise/physical goods, subscriptions theo khu vực hoặc benefit chia sẻ giữa nền tảng, cần **kiểm policy và pháp lý theo thời điểm phát hành**.

### 32.5. Câu hỏi review chuyên môn trước release

- Loại nào cần **ACK**, loại nào cần **consume**, loại nào phải **finish**?
- Với mỗi loại, quyền được commit **trước** completion và có recovery không?
- Đã xử lý **pending/Ask to Buy** và canceled đúng chưa?
- Có DB unique key cho Google purchase token và Apple transaction ID không?
- Có lưu **originalTransactionId** riêng để theo dõi subscription chain không?
- Client callback, RTDN, StoreKit updates, App Store Server Notifications có dedup chung không?
- Google backend có thể ACK/consume nếu user không mở app trong nhiều ngày không?
- StoreKit 2 có scan unfinished sau restart mà không double grant không?
- Subscription expiry/grace/hold/refund/upgrade có dùng current store data không?
- Khi U8 đăng nhập trên máy từng có mua hàng của U7, entitlement có bị gắn sai không?
- Dashboard có phát hiện **GrantedButNotCompleted** trước deadline không?
- Đã chạy store sandbox/license tester đúng tier và bảo vệ token/JWS trong logs chưa?

## Tổng kết

**Acknowledge, consume và finish đều là bước thông báo với cửa hàng rằng ứng dụng đã xử lý giao dịch**, nhưng chúng **không đồng nghĩa**, không thay verification và không tự tạo quyền lợi bền vững cho người dùng. Trên **Android**, non-consumable và những lần mua subscription cần ACK phải được **acknowledge** sau khi grant; consumable phải được **consume** sau khi quyền đã được ghi, và **consume đã đáp ứng yêu cầu acknowledgment**. Google Play có cửa sổ xử lý ACK từ khi mua thành PURCHASED; giao dịch PENDING không được cấp quyền sớm. Với kiến trúc có backend, Play Developer API và RTDN giúp xử lý completion ngay cả khi app không mở lại.

Trên **iOS**, StoreKit 2 cung cấp `VerificationResult.verified`, signed transaction JWS, `Transaction.updates` và `Transaction.unfinished`; **`Transaction.finish()` phải diễn ra sau khi ứng dụng đã giao quyền lợi**. App Store Server Notifications V2 giúp backend giữ trạng thái subscription/refund mới nhất, nhưng không thay việc xử lý `finish()` trong app. `Transaction.currentEntitlements` phục vụ việc kiểm quyền hiện hành cho các product phù hợp; **consumable credits cần ledger riêng** để khôi phục sau restart/reinstall và tránh grant lặp.

Thứ tự đáng tin cậy là **store verification → xác định đúng product/account → durable purchase + entitlement ledger commit → store completion → reconciliation liên tục**. Các công đoạn phải chịu được network timeout, process death, callback/webhook lặp, account switch, renewal sai thứ tự và refund muộn. Một hệ thống thanh toán mobile đúng không chỉ có paywall hiển thị “thành công”: nó chứng minh được **mỗi giao dịch hợp lệ tạo đúng quyền lợi, quyền không mất khi crash, cửa hàng được báo hoàn tất đúng loại và những quyền không còn hợp lệ được xử lý minh bạch**.
