# Thiết kế danh mục sản phẩm tiêu hao, mua một lần và thuê bao với định danh tương ứng trên hai cửa hàng

## 1. Bài toán: một quyền lợi, hai mô hình sản phẩm cửa hàng

Một ứng dụng Android/iOS có thể bán **tín dụng số dùng dần (consumable)**, **gói mở khóa vĩnh viễn (non-consumable)** và **thuê bao định kỳ (subscription)**. Thách thức không dừng ở việc tạo ba hàng trên paywall: **Google Play Billing** và **Apple StoreKit** có mô hình định danh, nhóm gói, kỳ hạn, ưu đãi, giao dịch và xác minh khác nhau. Nếu cùng một SKU nghiệp vụ được đối chiếu sai, người dùng có thể mua gói năm nhưng được cấp quyền một tháng, được cộng tín dụng hai lần, hoặc mất quyền trên thiết bị khác.

Bài **“Thiết kế danh mục sản phẩm tiêu hao, mua một lần và thuê bao với định danh tương ứng trên hai cửa hàng”** thuộc chương **“Mua hàng và thuê bao”** của module **MOBILE_APPLICATION_DEVELOPMENT**. Bối cảnh module là phát triển ứng dụng trên Android và iOS bằng SDK gốc, vòng đời ứng dụng, bảo mật, lưu trữ ngoại tuyến và tác vụ nền; nội dung này tập trung **thiết kế catalog và ánh xạ sản phẩm**, đồng thời giới thiệu tối thiểu đường mua/verify/grant cần thiết để catalogue vận hành đúng.

Ví dụ xuyên suốt: **PocketLab**, một ứng dụng học và thực hành kỹ thuật trên Android/iOS, muốn có ba quyền lợi số:

- **Gói 20 lượt phân tích bài tập** — mua nhiều lần, mỗi lượt sẽ được tiêu hao khi người dùng thực hiện một tác vụ (consumable).
- **Bộ công cụ ngoại tuyến** — trả tiền một lần để mở các tính năng offline không có hạn dùng theo sản phẩm (non-consumable).
- **PocketLab Pro** — quyền truy cập thư viện bài thực hành/cloud sync khi thuê bao còn hiệu lực, có gói **tháng** và **năm**.

Tài khoản **A** là người mua trên thiết bị dùng chung, **B** đăng nhập sau và không mặc nhiên được kế thừa 20 lượt phân tích hoặc Pro của A. Mỗi lợi ích phải có **chứng từ mua hợp lệ**, được đối chiếu với danh mục và account theo chính sách server. Các chuỗi `pocketlab.*`, `com.example.pocketlab.*`, `purchase-01`, `tx-01`, `A`/`B` và ví dụ thời gian/giá trong bài là **fixture giả định**, không phải product ID đã được đăng ký hoặc có thể mua ngoài đời.

### Mục tiêu học tập

Sau bài này người học có thể:

1. Phân biệt consumable, non-consumable, auto-renewing và non-renewing subscription, cũng như tiền vật lý/dịch vụ bên ngoài app.
2. Thiết kế **business SKU/entitlement ID ổn định** độc lập Google Play product ID và Apple product ID.
3. Ánh xạ đúng **Play `INAPP`/`SUBS`**, purchase options/offers của one-time product và **subscription product → basePlanId → offerId/offerToken**.
4. Ánh xạ **StoreKit consumable/nonConsumable/autoRenewable/nonRenewable**, **mỗi sản phẩm tháng/năm có product ID riêng** trong Apple subscription group phù hợp.
5. Biết **store product IDs có thể khác nhau**, không dùng tên, giá, kỳ hạn hoặc chuỗi offer token để suy ra quyền lợi.
6. Xây catalog schema có trạng thái, phiên bản, locale/region, môi trường, kênh phân phối và mapping nhất quán.
7. Hiển thị **giá/ưu đãi từ store metadata hiện hành**, tránh hardcode hoặc đưa người dùng vào gói không đủ điều kiện.
8. Biết ranh giới verify/acknowledge/consume/finish, restore, refund/revoke, pending, trial, grace và account A/B.
9. Viết Kotlin/Swift models và test mapping thuần; biết các bài test SDK/device cần thiết.
10. Hoàn thành bảng catalog, bài thực hành và ma trận lỗi/kỳ vọng trước khi phát hành.

**Lưu ý cập nhật:** các tài liệu Google Play Billing, App Store Connect, StoreKit và chính sách thanh toán theo vùng có thể thay đổi. Nội dung đối chiếu nguồn chính thức được khảo sát theo tài liệu hiện hành **tháng 12/2026**, không thay cho việc kiểm tra policy/SDK version tại thời điểm submit app.

## 2. Bốn loại sản phẩm, ba mô hình quyền lợi cốt lõi

| Câu hỏi | Consumable — tiêu hao | Non-consumable — mua một lần | Auto-renewable subscription — thuê bao tự gia hạn | Non-renewing subscription — thuê bao không tự gia hạn |
| --- | --- | --- | --- | --- |
| Ví dụ | 20 lượt phân tích bài tập | Công cụ ngoại tuyến mở khóa vĩnh viễn | Pro tháng/năm | Vé truy cập nội dung 30 ngày, không tự gia hạn |
| Người dùng có thể mua lại? | **Có**, sau khi lượt mua được xử lý theo store | Thông thường **không** mua lại cùng quyền sở hữu trong cùng store account | Có thể gia hạn/chuyển gói theo store contract | Có thể mua thêm kỳ hạn theo nghiệp vụ |
| Có số dư tiêu hao? | Có, app/server quản lý **ledger** | Không | Không phải `credits` trừ khi sản phẩm có quyền lợi phụ thiết kế rõ | Quyền truy cập theo thời gian |
| Khi nào kết thúc? | Khi tiêu dùng đủ lượt, không tự đặt expiration trái chính sách | Thông thường không hết hạn theo thời gian | Khi state/expiry/grace/revoke cho phép hoặc không cho phép | App/server quản lý kỳ hiệu lực |
| Google Play | **One-time product** `INAPP`, app consume sau grant | **One-time product** `INAPP`, app acknowledge | **Subscription** `SUBS`, base plans/offers | Có thể là **prepaid subscription plan** hoặc mô hình được phép khác, không 1:1 |
| Apple StoreKit | `.consumable` | `.nonConsumable` | `.autoRenewable` trong subscription group | `.nonRenewable` |
| Restore mặc định | Store không cung cấp cùng một current entitlement tiêu hao đã finish | Dựa vào store ownership/verified transactions | Dựa vào subscription status và store transactions | App cần quản lý kỳ hạn và sync giữa thiết bị |

**Một lần trả tiền không luôn đồng nghĩa “non-consumable”.** Mỗi lần mua 20 lượt là **one-time transaction** nhưng **quyền lợi consumable**, khác mở khóa ngoại tuyến vĩnh viễn. Tương tự “trả một lần cho 30 ngày” là mô hình hạn dùng, không tự biến thành permanent unlock.

### 2.1. Không lẫn sản phẩm số với hàng hóa vật lý

PocketLab bán quyền sử dụng nội dung/dịch vụ **trong app** nên ví dụ phù hợp nghiên cứu IAP/Play Billing. Nếu ứng dụng giao hàng bán **đồ ăn, áo, vé dịch vụ vật lý hoặc chuyến xe tiêu thụ ngoài app**, dùng chính sách và phương thức thanh toán phù hợp **hàng hóa/dịch vụ thực**, không ép chúng thành IAP vì có màn thanh toán trên điện thoại.

Apple [App Review Guidelines `3.1](https://developer.apple.com/app-store/review/guidelines/) và Google Play [Payments Policy](https://support.google.com/googleplay/android-developer/answer/9858738) có **ngoại lệ và chương trình khác nhau theo khu vực, loại app, phân phối và thời điểm**. Đừng mã hóa một luật “mọi ứng dụng trên toàn thế giới chỉ được dùng một cổng” hoặc coi việc có ngoại lệ ở một thị trường tự áp dụng cho tất cả.

### 2.2. Một quyền lợi có thể có các cách mua khác nhau

Người dùng A muốn **Pro**. Trên Play, A có thể chọn `month-auto`, `year-auto` hoặc một offer đủ điều kiện dưới **cùng product ID** `pocketlab.pro`. Trên App Store, hai kỳ hạn thường là **hai auto-renewable subscription product IDs** cùng một **subscription group**, có thể cùng service level. Cả hai đều được backend quy về **entitlement `pro_access`** nhưng thông tin kỳ hạn, gia hạn, ngày hết hạn, thử miễn phí và refund phải giữ đúng **nguồn store**.

## 3. Tách bốn tầng ID: business SKU, store locator, giao dịch và quyền lợi

Không nên có một biến `sku` vừa là product ID, vừa là offer token, vừa là transaction ID, lại vừa là quyền truy cập.

~~~mermaid
flowchart TD
    A["Business catalog / canonical SKU"]
    A --> B["Entitlement kind + scope + rule"]
    A --> C["Google Play locator"]
    A --> D["Apple App Store locator"]
    C --> E["Play productId / productType"]
    E --> F["basePlanId / offerId (SUBS)"]
    E --> G["purchase option / offer (INAPP)"]
    D --> H["Apple productId / StoreKit ProductType"]
    H --> I["subscriptionGroup + level (auto-renew)"]
    C --> J["Purchase evidence: purchaseToken"]
    D --> K["Purchase evidence: transactionId / originalTransactionId / JWS"]
    J --> L["Verification + account binding"]
    K --> L
    L --> M["Entitlement ledger / balance / subscription state"]
~~~

| Tầng | Ví dụ | Ai quản lý? | Có nên là khoá định tuyến duy nhất? |
| --- | --- | --- | --- |
| **Canonical SKU** | `credits_20`, `offline_toolkit`, `pro_access` | Product/backend | Có, để biết người dùng định mua gì, **không chứng minh đã trả tiền** |
| **Entitlement key** | `analysis_credit_balance`, `offline_tools`, `pro_membership` | Domain/backend | Dùng khi cấp quyền, gắn đúng account |
| **Play product ID** | `pocketlab.credits20`, `pocketlab.pro` | Play Console | Chỉ hợp lệ trong package/store config |
| **Play basePlanId** | `month-auto`, `year-auto` | Play subscription catalog | Cần cùng `productId` để xác định kỳ hạn |
| **Play offer ID / offer token** | `intro-trial`/token SDK | Play Console/SDK | Offer token **không phải primary key bền vững** |
| **Apple product ID** | `com.example.pocketlab.pro.month` | App Store Connect | Dùng StoreKit query/purchase, không tự nói entitlement |
| **Apple subscription group/level** | `PocketLab Pro Group`, level 1 | App Store Connect | Quyết định chuyển đổi trong **nhóm Apple**, không map 1:1 sang basePlanId Play |
| **Purchase token/transaction ID** | Opaque evidence | Store | Dùng verify/idempotency, **không** coi là SKU |
| **App account ID** | `acct-A` | Auth backend | Scope entitlement; không giống Google/Apple store account |
| **Entitlement record** | `pro_membership activeUntil T` | Verified server state | Nguồn quyền truy cập trong app, cập nhật theo store events |

**Câu hỏi thiết kế cốt lõi:** “Người dùng được hưởng lợi ích gì?” trả bằng **entitlement**, “mua thế nào và tại cửa hàng nào?” trả bằng **store locator**, “đã trả tiền hợp lệ chưa?” trả bằng **verified purchase evidence**, “ai nhận quyền?” trả bằng **account-bound grant**.

## 4. Bảng ánh xạ mẫu: cùng lợi ích, ID khác nhau trên Android và iOS

**Bảng giả định chính của PocketLab** — các ID chỉ để học cách map, chưa đăng ký trên store:

| Canonical SKU | Entitlement | Google Play | Apple App Store | Quy tắc |
| --- | --- | --- | --- | --- |
| `credits_20` | `analysis_credit_balance += 20` **một lần mỗi giao dịch hợp lệ** | `INAPP` / `pocketlab.credits20` / buy option | `.consumable` / `com.example.pocketlab.credits20` | Mua lặp lại, không auto restore bằng currentEntitlements |
| `offline_toolkit` | `offline_tools=true` | `INAPP` / `pocketlab.offline_toolkit` / buy option, **không consume** | `.nonConsumable` / `com.example.pocketlab.offline_toolkit` | Quyền vĩnh viễn trừ refund/revoke/quy tắc store |
| `pro_access / monthly` | `pro_membership` cho chu kỳ tháng | `SUBS` / `pocketlab.pro` / `month-auto` | `.autoRenewable` / `com.example.pocketlab.pro.month`; group `pocketlab_pro` | Cùng entitlement, **khác cách nhận diện plan** |
| `pro_access / yearly` | `pro_membership` cho chu kỳ năm | `SUBS` / `pocketlab.pro` / `year-auto` | `.autoRenewable` / `com.example.pocketlab.pro.year`; cùng group | Không dùng chung product ID Apple cho hai gói |

**Trên Play:** cả monthly và yearly **cùng** `pocketlab.pro`, phân biệt bằng **basePlanId** và offer được chọn. **Trên Apple:** monthly và yearly là **hai product ID**; có thể đặt cùng subscription group ở cùng level vì cùng quyền lợi và khác kỳ hạn, để StoreKit quyết định quy tắc đổi gói tương ứng. Không thể chỉ sao chép một danh sách product IDs từ Android sang iOS và mong SDK hai bên suy được tháng/năm.

### 4.1. Nếu muốn đặt cùng chuỗi product ID trên hai cửa hàng?

Có thể cố chọn cùng chuỗi nếu cả hai store chấp nhận format/namespace, nhưng **không bắt buộc và không nên dùng như contract ứng dụng**. ID vẫn được phân biệt bằng `store + app/package/bundle ID + environment`. Vì app có thể có nhiều ứng dụng, thay đổi package hoặc tách iOS/macOS products, cách bền vững là **mapping explicit** từ business SKU sang store-specific locator.

### 4.2. Quy ước xem xét dữ liệu mẫu

Mỗi branch của ví dụ là **độc lập** nếu không nói ngược lại:
- Mua **1 gói credits_20** → cộng **20 lượt** khi store chứng thực.
- Mua **2 giao dịch credits_20 khác nhau** → tổng **40 lượt** nếu chưa dùng, không phải 20 vì cùng product ID.
- Store gửi **hai callbacks cho cùng transaction** → chỉ cộng **20 lượt một lần**.
- A mua gói Pro tháng trên iOS, B đăng nhập cùng thiết bị → B không tự được cấp Pro.
- A mua gói Pro năm trên Play rồi đăng nhập cùng backend account A ở iPhone → có thể dùng quyền đã xác thực trên backend **nếu** mô hình đa nền tảng/điều khoản cho phép; không phải store Apple tự “restore” Play purchase.

## 5. Google Play: `INAPP` và `SUBS` là hai loại truy vấn, không phải ba lớp tiêu hao/không tiêu hao/thuê bao

Trong Play Billing Library, hai `BillingClient.ProductType` thường dùng:

| `ProductType` | Mô hình Play | Quyết định tiêu hao ở đâu? |
| --- | --- | --- |
| `INAPP` | One-time products, có purchase options/offers; áp dụng cho consumable và permanent unlock | **Ứng dụng/backend** quyết định consume hay acknowledge theo quyền lợi |
| `SUBS` | Subscription product, có base plans/offers | Cửa hàng quản lý kỳ hạn/gia hạn; backend xác định entitlement theo subscription state |

Điểm khác Apple: `INAPP` không tách enum `CONSUMABLE` và `NON_CONSUMABLE`. **Cùng product type INAPP** nhưng `credits_20` phải được **consume đúng thời điểm** để mua lại, còn `offline_toolkit` nên **acknowledge, không consume**, giữ khả năng truy vấn quyền sở hữu.

Google hiện gọi `INAPP` là **one-time products** trong Console/APIs, và mô hình mới có **nhiều purchase options** cho cùng product. Tài liệu chính thức: [Manage product catalog](https://developer.android.com/google/play/billing/manage-catalog), [One-time products](https://developer.android.com/google/play/billing/one-time-products), [Integrate Play Billing](https://developer.android.com/google/play/billing/integrate).

### 5.1. Hai lỗi phân loại dễ gặp

- Đưa `credits_20` vào `SUBS` vì “người dùng có thể mua lại mỗi tháng”: sai mô hình nếu sản phẩm là **20 lượt tiêu hao mỗi lần mua**, không phải thuê bao truy cập định kỳ.
- Đưa `pro_access` vào `INAPP` và lưu `isPro=true` vĩnh viễn: sai nếu quyền lợi chỉ có trong chu kỳ tháng/năm.

### 5.2. Ngoại lệ: access có thời hạn mà không tự gia hạn

Play hỗ trợ **prepaid subscription base plans** (không tự động gia hạn) và one-time **rent purchase options** có thời hạn theo sản phẩm. Đây là các mô hình khác nhau về hủy, top-up, thời gian sử dụng, quyền lợi và storefront support. Không tự coi Apple `.nonRenewable` là Play `SUBS auto-renew` hoặc Play `INAPP rent` mà không có thiết kế nghiệp vụ/verification cụ thể.

## 6. Google Play 2026: one-time product có nhiều purchase options và offers

Mô hình Play một lần đã mở rộng: một `INAPP` product có thể có **buy** hoặc **rent** purchase options và các offers tương ứng, thay vì một price duy nhất cho một ID. Với PocketLab, `credits_20` và `offline_toolkit` mặc định dùng **buy**; không thêm rent chỉ vì API cho phép.

| Thành phần | Ý nghĩa | Ví dụ giả định | Mapping đúng |
| --- | --- | --- | --- |
| `productId` | Một one-time product trên Play | `pocketlab.offline_toolkit` | Store locator ổn định |
| **Buy purchase option** | Mua một lần, quyền lợi theo model sản phẩm | `buy-standard` | Offline toolkit vĩnh viễn |
| **Rent purchase option** | Quyền truy cập tạm thời, có thời hạn theo cấu hình | `rent-7d` | Không map thành permanent unlock |
| **Pre-order offer** | Offer đặt trước cho buy option nếu đủ điều kiện | `preorder` | Đợi trạng thái hoàn thành mới grant |
| **Discount offer** | Giá ưu đãi khi đủ điều kiện | `launch-discount` | Cùng underlying entitlement |
| **Offer token** | Opaque token SDK dùng khi launch billing flow | Không hardcode giá trị | Chỉ lấy từ `ProductDetails` mới được query |

**Quan trọng với Play Billing Library 8+:** nếu đã cấu hình nhiều purchase options/offers, nên dùng `getOneTimePurchaseOfferDetailsList()` để thấy các offer người dùng **đủ điều kiện**, thay vì API tương thích `getOneTimePurchaseOfferDetails()` có thể chỉ trả một option cũ. Nếu mã UI muốn bán `rent-7d` nhưng lại gửi offer token của `buy-standard`, sản phẩm được mua sẽ mang nghĩa khác với nội dung người dùng nhìn thấy.

### 6.1. Không lưu offer token làm SKU

Offer token là **giá trị được SDK cung cấp lúc query**, để truyền vào `BillingFlowParams.ProductDetailsParams` khi bắt đầu mua. Nó không phải ID catalog bền vững, không phải bằng chứng đã mua và không nên copy từ một tài khoản khác. Một offer có thể không đủ điều kiện ở vùng/phiên người dùng; phải quyết định dựa vào **offers hiện được trả về**.

### 6.2. Các bản SDK cũ cần có kế hoạch nâng cấp

`querySkuDetailsAsync()` là API đời cũ, **không hỗ trợ** mô hình nhiều purchase options/offers mới; dùng `queryProductDetailsAsync()` với Play Billing version phù hợp. Không dựa vào tài liệu code của version 6/7 để kết luận offer list của version 8+ sẽ có cùng API/signature. Tài liệu: [Multiple purchase options and offers](https://developer.android.com/google/play/billing/one-time-product-multi-purchase-options-offers), [Billing Library release notes](https://developer.android.com/google/play/billing/release-notes).

## 7. Google Play thuê bao: `subscription product → base plan → offer`

Trên Play, subscription product mô tả **quyền lợi chung**; base plan xác định cách tính phí/kỳ hạn; offer điều chỉnh giá/điều kiện tham gia.

~~~text
Google Play (fixture)
  productId: pocketlab.pro             ProductType.SUBS
    basePlanId: month-auto             Auto-renew, monthly
      offerId: new-user-trial          Khi đủ điều kiện
      offerId: return-discount         Khi đủ điều kiện
    basePlanId: year-auto              Auto-renew, yearly
      offerId: annual-intro            Khi đủ điều kiện
    [optional] basePlanId: month-prepaid
      Không tự gia hạn; top-up theo contract

Business:
  entitlement = pro_membership
  planTerm = derived from verified subscription/line item
  status = derived from Play current subscription state
~~~

**Không tạo hai subscription products “pocketlab.pro.month” và “pocketlab.pro.year” chỉ vì Apple có hai product IDs.** Play có thể làm cách đó trong một số thiết kế catalog, nhưng với hai kỳ hạn cùng entitlement, mô hình **một subscription product + hai base plans** thường phù hợp hơn và tận dụng quản lý offers/plan transitions trên Play.

### 7.1. Khác biệt giữa basePlanId, offerId và offerToken

| Trường | Ai đặt/cấp | Dùng để làm gì? | Cần lưu ở đâu? |
| --- | --- | --- | --- |
| `productId` | Nhà phát triển qua Play Console | Xác định subscription | Store catalog mapping/backend |
| `basePlanId` | Nhà phát triển | Xác định kế hoạch thanh toán/thời hạn | Plan mapping/backend |
| `offerId` | Nhà phát triển | Nhận diện ưu đãi cấu hình nếu có | Offer mapping/analytics |
| `offerToken` | Billing SDK trả với offer **eligible** | Tham số `launchBillingFlow` | Transient, không dùng làm khoá catalog lâu dài |
| `purchaseToken` | Play sau mua | Evidence để server verify/ack | Bảo vệ ở backend, uniqueness/idempotency |
| `expiryTime`/subscription state | Google Developer API | Quyền truy cập còn hiệu lực? | Server entitlement projection |
| `orderId` | Store khi có | Đối chiếu order/report | Không dùng làm primary dedup key thay `purchaseToken` |

**Base plan tháng/năm không đơn thuần là “price label”**: kỳ gia hạn, eligibility, proration/replacement, trial và prepaid khác nhau. Backend không nên suy thời hạn bằng cách lấy `purchaseTime + 30×24h`. Cần dùng thông tin được store xác nhận.

### 7.2. Hỗ trợ các kiểu subscriptions phức tạp

Play hiện có prepaid, installment, add-ons và transition plans trong các điều kiện/quốc gia/SDK tương ứng. **Không tự tạo “cross-store equivalent”** nếu Apple chưa có mô hình tương tự hoặc sản phẩm không yêu cầu. Với MVP PocketLab chỉ chọn **auto-renew monthly/yearly**, rồi định nghĩa capability flags để mở rộng catalog sau.

Tài liệu: [About subscriptions](https://developer.android.com/google/play/billing/subscriptions), [Subscription lifecycle](https://developer.android.com/google/play/billing/lifecycle/subscriptions).

## 8. Apple StoreKit: bốn product types và product ID riêng từng lựa chọn

Apple StoreKit `Product.ProductType` nêu bốn nhóm truyền thống:

| StoreKit `Product.ProductType` | Ý nghĩa | PocketLab |
| --- | --- | --- |
| `.consumable` | Nội dung tiêu hao, có thể mua nhiều lần | `com.example.pocketlab.credits20` |
| `.nonConsumable` | Quyền sở hữu không tiêu hao/hết hạn theo thời gian | `com.example.pocketlab.offline_toolkit` |
| `.autoRenewable` | Thuê bao tự động gia hạn; thuộc group | `com.example.pocketlab.pro.month` và `.year` |
| `.nonRenewable` | Thuê bao không tự gia hạn; app quản lý quyền theo kỳ | Gói 30 ngày riêng nếu sau này có |

**Đây là bốn loại StoreKit cần học**, không đồng nghĩa Google Play có bốn `ProductType` tương ứng. Apple có thể mở rộng sản phẩm, advanced commerce hoặc API beta mới theo OS; bài dùng bộ loại phổ biến cho catalog ba quyền lợi của PocketLab.

### 8.1. Vì sao StoreKit monthly/yearly thường là hai products?

StoreKit tìm sản phẩm bằng **`Product.id`** đã đăng ký trên App Store Connect. Với một quyền Pro có lựa chọn tháng và năm trong cùng group, tạo:
- `com.example.pocketlab.pro.month` — duration 1 month, auto-renewable.
- `com.example.pocketlab.pro.year` — duration 1 year, auto-renewable.

Hai products có thể cùng **subscription group** `PocketLab Pro`, cùng **service level** nếu nội dung được cấp giống nhau. Apple quản lý quy tắc chuyển nhóm/đổi kỳ, thông tin kỳ hạn, offer và quyền hiện hành. Không trông cậy một Apple product ID `pro` để quyết định cả tháng/năm nhờ một trường Google `basePlanId` vì Apple không dùng mô hình đó.

### 8.2. Non-renewing ≠ Apple auto-renewable bị tắt cờ

Nếu sản phẩm `course_30day_pass` là `.nonRenewable`, **ứng dụng/backend chịu trách nhiệm** tính kỳ hạn, đồng bộ quyền giữa thiết bị và nhắc mua tiếp. Không có cùng subscription group/automatic billing lifecycle như auto-renewable. Không coi `.nonRenewable` là “trial” của auto-renewable và cũng không vội gán nó vào `.nonConsumable` chỉ vì người dùng trả một lần.

Nguồn: [StoreKit Product.ProductType](https://developer.apple.com/documentation/storekit/product/producttype), [Handling subscriptions billing](https://developer.apple.com/documentation/storekit/handling-subscriptions-billing).

## 9. Apple subscription group và level: khác Play base plan

Apple yêu cầu auto-renewable subscriptions nằm trong **subscription group**. Nhóm là nơi người dùng chọn/chuyển **một subscription sản phẩm trong group tại một thời điểm** theo quy tắc StoreKit.

| Thuộc tính Apple | Vai trò | Cách dùng đúng |
| --- | --- | --- |
| Subscription group | Tập products cùng họ quyền lợi; cơ chế chuyển gói | Pro tháng/năm cùng group |
| Subscription product ID | Một sản phẩm có giá/kỳ hạn cụ thể | Hai IDs `pro.month`, `pro.year` |
| Subscription level | Thứ bậc quyền lợi; quyết định upgrade/downgrade/crossgrade | Pro tháng/năm có thể cùng level |
| Duration | 1 tuần, 1 tháng, 2/3/6 tháng, 1 năm... theo cấu hình hỗ trợ | Lấy từ store product, không suy chuỗi ID |
| Introductory/promotional offer | Điều kiện/giá ưu đãi theo Apple | Kiểm tra eligibility, không tự mặc định trial |
| Original transaction ID | Liên kết lịch sử một subscription theo Apple | Server store-specific verification/reconciliation |
| Product ID | Khóa truy vấn StoreKit | Store catalog, **không là business entitlement** |

Khi nhiều sản phẩm khác quyền lợi nằm trong cùng group, **levels** xác định upgrade, downgrade hoặc crossgrade. **Nếu Pro và Basic cùng thuộc một nhóm** nhưng Pro nhiều tính năng hơn, Pro đặt level ưu tiên cao hơn theo Apple. Nếu cùng quyền lợi Pro khác kỳ hạn, thường cùng level. Thời điểm chuyển và khoản tính/hoàn trả có quy tắc của store; không tự tính proration trên client bằng giá hiển thị.

Nguồn: [Apple auto-renewable subscription information](https://developer.apple.com/help/app-store-connect/reference/in-app-purchases-and-subscriptions/auto-renewable-subscription-information/), [Apple Auto-renewable Subscriptions](https://developer.apple.com/app-store/subscriptions/).

### 9.1. Hai nhóm riêng có thể tạo quyền mua song song ngoài ý muốn

Nếu đặt `pro.month` vào group A và `pro.year` vào group B không có lý do, người dùng Apple có thể mua **hai thuê bao độc lập** thay vì chuyển gói trong một group. Cần thiết kế nhóm **trước khi tạo sản phẩm** và test cùng Apple Account. Backend vẫn phải reconciliation trạng thái trong trường hợp lịch sử nhóm/plan đã thay đổi.

## 10. Quy tắc đặt định danh: ổn định, có namespace, không khóa vào giá

### 10.1. Bộ tên đề xuất cho ví dụ

~~~text
Canonical business SKUs (backend):
  credits_20
  offline_toolkit
  pro_access

Google Play package: com.example.pocketlab
  productId: pocketlab.credits20         INAPP
  productId: pocketlab.offline_toolkit   INAPP
  productId: pocketlab.pro               SUBS
    basePlanId: month-auto
    basePlanId: year-auto

Apple bundle: com.example.pocketlab
  productId: com.example.pocketlab.credits20
  productId: com.example.pocketlab.offline_toolkit
  productId: com.example.pocketlab.pro.month
  productId: com.example.pocketlab.pro.year
  subscription group: pocketlab_pro     (internal catalog key)
~~~

**Nguyên tắc:**

1. **Canonical SKU là contract nghiệp vụ**: tên mô tả quyền lợi ổn định, không gắn nhãn “120.000đ”, “trial7d”, “promo50” vào một SKU.
2. **Store ID là định danh sản phẩm được tạo trong Console**: chọn namespace, ký tự hợp lệ, chiều dài và tính bất biến theo store; không thay ID chỉ vì đổi title/price.
3. **App ID/package/bundle và environment** là thành phần lookup: cùng `productId` ở app khác không tự có cùng quyền lợi.
4. **Kỳ hạn/billing model** là metadata/plan, không suy đơn thuần từ hậu tố chuỗi `.year`; hậu tố giúp đọc nhưng server vẫn map explicit.
5. **OfferId/promo** không nên bị biến thành SKU entitlement mới, trừ khi quyền lợi thực sự khác.
6. **Giá không nằm trong key** vì store có local price theo vùng, thuế, chương trình/giảm giá và thay đổi theo thời gian.
7. **Định danh đã phát hành phải có migration/retirement plan**, không xóa/rename để tái dùng bừa bãi.
8. **Không đưa accountId, PII, access token hoặc client secret** vào product ID/offer ID.
9. **Cố định mapping bằng review và test**, không để mobile build tự đoán ID từ tên UI.
10. **Catalog mapping có thể version hóa độc lập** nhưng thay quyền lợi đã bán phải tuân thủ quyền lợi người dùng, store approval và chính sách hậu mãi.

### 10.2. Apple Product ID có tính bất biến thực tế

App Store Connect ghi rõ **Product ID không thể sửa sau khi lưu**, và một ID đã cấp không được tái dùng cho sản phẩm khác trong cùng app ngay cả khi xóa bản cũ. Một số thuộc tính như purchase type cũng không được sửa sau tạo. Vì vậy **chốt taxonomy và ID trước khi submit**; đổi consumable thành non-consumable bằng cách sửa metadata là sai hướng — thường cần sản phẩm mới và kế hoạch migration. Nguồn: [App Store Connect IAP information](https://developer.apple.com/help/app-store-connect/reference/in-app-purchases-and-subscriptions/in-app-purchase-information/), [View/edit IAP information](https://developer.apple.com/help/app-store-connect/manage-in-app-purchases/view-and-edit-in-app-purchase-information).

## 11. Catalog gồm cả metadata, eligibility, availability — không chỉ ID

Một **ID tồn tại trong store** chưa đủ để hiển thị nút “Mua”:

- Product đã tạo đúng project/app, đầy đủ metadata, bản dịch, review status và availability quốc gia/vùng.
- Subscription group/base plans đã active, vùng và payment profile hợp lệ.
- Offer có **eligibility** đúng với user/session/storefront; không gắn trial bừa cho mọi người.
- Localized name/description/price/period khớp store **ở thời điểm mua**.
- Client/SDK support những purchase options/offer types đang sử dụng.
- Store response có thể thiếu một số sản phẩm (`unfetchedProductList`/`Product.products(for:)` trả tập con), không được hiển thị “giá 0đ” rồi bán ID chưa lấy được.
- App cần policy fallback: hide product hoặc hiển thị “Sản phẩm chưa sẵn sàng”; **không tự chuyển sang sản phẩm có quyền lợi khác** để “cứ mua được”.
- Kế hoạch rollout/remote config và App Review/Play testing phải nhất quán.

### 11.1. Giá từ cửa hàng, không cố định trong app

Apple StoreKit cung cấp `Product.displayPrice` (đã format theo storefront). Google Play `ProductDetails` cung cấp pricing detail/offer price theo cấu trúc tương ứng. Backend có thể giữ **giá tham khảo phục vụ analytics** nhưng **không coi số đó là giá cuối người dùng sẽ thấy trên Play/App Store**. Tại thời điểm purchase, phải launch với **đúng `ProductDetails`/`Product` và offer đã hiển thị**, không lấy một price hardcode từ JSON riêng.

Ví dụ cùng entitlement Pro có thể có mức giá khác giữa VN và US, tháng/năm, người đủ hoặc không đủ điều kiện trial; **không lấy tỷ giá nhân một giá gốc** để tự tạo display price.

### 11.2. Quy định mua/khôi phục theo vùng

Apple/Google có quy định khác nhau về in-app digital goods, ngoại lệ của reader/enterprise/multi-platform, external purchase links và alternative billing theo **storefront/country, entitlement/đăng ký chương trình và thời điểm**. Bài giả định bán digital features qua IAP/Play Billing mặc định, **không khẳng định mọi quốc gia buộc cùng một cách thanh toán**. Cần legal/product review riêng trước khi mở external links; **không thay store billing bằng WebView credit card** chỉ vì SDK truy vấn catalog thất bại.
## 12. Backend catalog schema: SKU, store locator, plan và entitlement riêng

Một catalog đủ dùng cần ít nhất ba nhóm dữ liệu:

1. **Business products** mô tả lợi ích và luật sử dụng: `credits_20`, `offline_toolkit`, `pro_access`.
2. **Store variants** ánh xạ một quyền lợi/kỳ hạn sang `productId`, `productType`, `basePlanId` và môi trường/nền tảng.
3. **Verified purchases / entitlement ledger** ghi giao dịch thật, chủ sở hữu, biến động số dư và trạng thái thuê bao. **Không trộn dữ liệu mua thật vào bảng marketing catalog**.

Ví dụ schema SQL ở mức khái niệm, không phụ thuộc vendor:

~~~sql
CREATE TABLE catalog_products (
    sku TEXT PRIMARY KEY,
    entitlement_key TEXT NOT NULL,
    entitlement_kind TEXT NOT NULL,
    catalog_status TEXT NOT NULL,
    policy_version INTEGER NOT NULL
);

CREATE TABLE catalog_store_variants (
    variant_key TEXT PRIMARY KEY,
    sku TEXT NOT NULL REFERENCES catalog_products(sku),
    store TEXT NOT NULL,             -- PLAY or APP_STORE
    app_namespace TEXT NOT NULL,     -- package/bundle ID
    environment TEXT NOT NULL,       -- prod / test
    store_product_id TEXT NOT NULL,
    store_product_type TEXT NOT NULL,
    plan_key TEXT,                   -- monthly/yearly for domain
    play_base_plan_id TEXT,
    apple_subscription_group TEXT,
    billing_model TEXT NOT NULL,
    variant_status TEXT NOT NULL,
    effective_from TIMESTAMP,
    retired_at TIMESTAMP
);

CREATE TABLE purchase_evidence (
    evidence_id TEXT PRIMARY KEY,
    store TEXT NOT NULL,
    app_namespace TEXT NOT NULL,
    environment TEXT NOT NULL,
    store_transaction_key TEXT NOT NULL,
    variant_key TEXT NOT NULL,
    bound_account_id TEXT,
    verification_status TEXT NOT NULL,
    raw_evidence_encrypted BLOB,
    last_verified_at TIMESTAMP,
    UNIQUE (
        store, app_namespace, environment,
        store_transaction_key
    )
);

CREATE TABLE entitlement_grants (
    grant_id TEXT PRIMARY KEY,
    evidence_id TEXT NOT NULL,
    account_id TEXT NOT NULL,
    entitlement_key TEXT NOT NULL,
    status TEXT NOT NULL,
    effective_at TIMESTAMP,
    expires_at TIMESTAMP
);

CREATE TABLE credit_ledger (
    ledger_entry_id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL,
    evidence_id TEXT,
    operation_id TEXT NOT NULL UNIQUE,
    delta_credits INTEGER NOT NULL, -- +20 purchased, -1 used
    created_at TIMESTAMP NOT NULL
);
~~~

**Đây là sơ đồ để hiểu các thực thể**, không phải migration production đầy đủ. Cần thêm indexes, FK/unique constraints theo DB, bảng store offers/price history, tenant isolation, policy enforcement, encrypted token rotation, concurrency control và cách xử lý store transaction IDs của subscription renewals. `store_transaction_key` cần được tạo bằng **định danh store phù hợp**: Play purchase token cho purchase record (một số renewal/upgrade có chuỗi token liên quan), Apple transaction ID cho giao dịch và `originalTransactionId` để nhóm một vòng đời subscription. Không giả Play `orderId` luôn tồn tại hay là khóa dedup thích hợp.

### 12.1. Store variant phải ánh xạ đúng plan

| variant_key (internal) | SKU | store | productId | plan/basePlanId | billingModel |
| --- | --- | --- | --- | --- | --- |
| `play_credits_20` | `credits_20` | PLAY | `pocketlab.credits20` | null | CONSUMABLE_BUY |
| `apple_credits_20` | `credits_20` | APP_STORE | `com.example.pocketlab.credits20` | null | CONSUMABLE |
| `play_offline` | `offline_toolkit` | PLAY | `pocketlab.offline_toolkit` | null | PERMANENT_BUY |
| `apple_offline` | `offline_toolkit` | APP_STORE | `com.example.pocketlab.offline_toolkit` | null | NON_CONSUMABLE |
| `play_pro_month` | `pro_access` | PLAY | `pocketlab.pro` | `month-auto` | AUTO_RENEW |
| `play_pro_year` | `pro_access` | PLAY | `pocketlab.pro` | `year-auto` | AUTO_RENEW |
| `apple_pro_month` | `pro_access` | APP_STORE | `com.example.pocketlab.pro.month` | `monthly` (internal) | AUTO_RENEW |
| `apple_pro_year` | `pro_access` | APP_STORE | `com.example.pocketlab.pro.year` | `yearly` (internal) | AUTO_RENEW |

**Một Play product ID có thể xuất hiện hai lần trong variant table** vì khác base plan. **Một Apple product ID tương ứng một sản phẩm**; ở hai dòng Apple, `plan_key` là **khóa nội bộ** để UI grouping, không phải `basePlanId` của Apple.

### 12.2. Mối quan hệ và uniqueness

- `catalog_products.sku` unique ở backend theo domain.
- `catalog_store_variants.variant_key` unique, không reuse sau retirement.
- Có unique compound index cho `store + appNamespace + environment + productId + COALESCE(basePlanId,'')`, theo DB và loại store; với nhiều purchase options có thể cần bảng con.
- `purchase_evidence` không cấp quyền chỉ vì client POST một chuỗi purchaseToken; phải verify với store trước.
- `entitlement_grants` dùng unique (evidence, account, grant category) khi appropriate để chống cấp trùng.
- `credit_ledger.operation_id` idempotent cho từng biến động; **một giao dịch purchase chỉ có một dòng +20**.
- Với subscriptions, renewal là giao dịch/sự kiện mới trong vòng đời được nhóm theo purchase-chain/originalTransactionId; không dùng `sku` làm evidence key.
- Store secret và private keys nằm trong cấu hình backend/secret manager, **không trong app hoặc catalog public**.

## 13. Catalog API và hợp đồng điều hướng paywall

Backend có thể trả **product definitions** (chưa có giá) để mobile biết SKU nào được phép hiển thị; mobile query giá và eligibility qua store native. Một response minh họa:

~~~json
{
  "catalogVersion": 12,
  "items": [
    {
      "sku": "credits_20",
      "entitlement": "analysis_credit_balance",
      "grant": { "kind": "credit", "amount": 20 },
      "variants": {
        "play": [
          { "type": "INAPP", "productId": "pocketlab.credits20" }
        ],
        "appStore": [
          {
            "type": "consumable",
            "productId": "com.example.pocketlab.credits20"
          }
        ]
      }
    },
    {
      "sku": "offline_toolkit",
      "entitlement": "offline_tools",
      "grant": { "kind": "permanent" },
      "variants": {
        "play": [
          { "type": "INAPP", "productId": "pocketlab.offline_toolkit" }
        ],
        "appStore": [
          {
            "type": "nonConsumable",
            "productId": "com.example.pocketlab.offline_toolkit"
          }
        ]
      }
    },
    {
      "sku": "pro_access",
      "entitlement": "pro_membership",
      "variants": {
        "play": [
          {
            "type": "SUBS",
            "productId": "pocketlab.pro",
            "basePlanIds": ["month-auto", "year-auto"]
          }
        ],
        "appStore": [
          {
            "type": "autoRenewable",
            "productIds": [
              "com.example.pocketlab.pro.month",
              "com.example.pocketlab.pro.year"
            ],
            "subscriptionGroup": "pocketlab_pro"
          }
        ]
      }
    }
  ]
}
~~~

**Đây là response nội bộ giả định**, không phải định dạng Play Billing hoặc StoreKit API. Nó không chứa giá, eligibility, offer token hoặc bí mật người dùng. Bởi product details/offer availability có thể khác theo **storefront, Google/Apple account, app version và thiết bị**, client chỉ bật nút purchase khi đã lấy được **store metadata hợp lệ**.

### 13.1. Contract khi chọn product trên màn bán

~~~text
User selects:
  sku = pro_access
  planKey = yearly
  platform = android
  appNamespace = com.example.pocketlab

Catalog resolves:
  store = PLAY
  productType = SUBS
  productId = pocketlab.pro
  basePlanId = year-auto

Store query:
  Find ProductDetails for pocketlab.pro
  Find eligible subscriptionOfferDetails with basePlanId year-auto
  Choose permitted offer based on displayed terms
  Capture current offerToken (transient)

Purchase flow:
  Pass matching ProductDetails + offerToken
  Attach opaque account correlation if supported
  Wait for PURCHASED + backend verification
  Grant pro_membership according to verified state
~~~

**Nếu `year-auto` không có eligible offer cho account đó**, app không được lén dùng `month-auto` chỉ để hoàn tất giao dịch. Phải hiển thị trạng thái không khả dụng, hoặc cho người dùng **chủ động chọn** một gói thay thế với kỳ hạn/giá được store xác nhận.

## 14. Kotlin thuần: catalog model và resolver không phụ thuộc Play Billing

Trước khi nối vào Google SDK, tạo mô hình thuần để kiểm tra mapping. Ví dụ Kotlin 1.9+:

~~~kotlin
enum class Store {
    GOOGLE_PLAY,
    APP_STORE
}

enum class GrantKind {
    CONSUMABLE_CREDIT,
    NON_CONSUMABLE,
    SUBSCRIPTION
}

data class StoreVariant(
    val variantKey: String,
    val sku: String,
    val store: Store,
    val storeProductId: String,
    val storeProductType: String,
    val planKey: String? = null,
    val playBasePlanId: String? = null,
    val appleSubscriptionGroup: String? = null,
    val grantKind: GrantKind
)

sealed interface CatalogSelection {
    data class Available(val variant: StoreVariant) : CatalogSelection
    data object NotFound : CatalogSelection
    data object Ambiguous : CatalogSelection
}

fun selectVariant(
    variants: List<StoreVariant>,
    sku: String,
    store: Store,
    planKey: String?
): CatalogSelection {
    val matches = variants.filter {
        it.sku == sku &&
        it.store == store &&
        it.planKey == planKey
    }

    return when (matches.size) {
        0 -> CatalogSelection.NotFound
        1 -> CatalogSelection.Available(matches.single())
        else -> CatalogSelection.Ambiguous
    }
}

fun catalogFixture(): List<StoreVariant> = listOf(
    StoreVariant(
        "play_credits_20", "credits_20",
        Store.GOOGLE_PLAY, "pocketlab.credits20",
        "INAPP", grantKind = GrantKind.CONSUMABLE_CREDIT
    ),
    StoreVariant(
        "apple_credits_20", "credits_20",
        Store.APP_STORE, "com.example.pocketlab.credits20",
        "consumable", grantKind = GrantKind.CONSUMABLE_CREDIT
    ),
    StoreVariant(
        "play_offline", "offline_toolkit",
        Store.GOOGLE_PLAY, "pocketlab.offline_toolkit",
        "INAPP", grantKind = GrantKind.NON_CONSUMABLE
    ),
    StoreVariant(
        "apple_offline", "offline_toolkit",
        Store.APP_STORE, "com.example.pocketlab.offline_toolkit",
        "nonConsumable", grantKind = GrantKind.NON_CONSUMABLE
    ),
    StoreVariant(
        "play_pro_month", "pro_access",
        Store.GOOGLE_PLAY, "pocketlab.pro", "SUBS",
        "monthly", "month-auto",
        grantKind = GrantKind.SUBSCRIPTION
    ),
    StoreVariant(
        "play_pro_year", "pro_access",
        Store.GOOGLE_PLAY, "pocketlab.pro", "SUBS",
        "yearly", "year-auto",
        grantKind = GrantKind.SUBSCRIPTION
    ),
    StoreVariant(
        "apple_pro_month", "pro_access",
        Store.APP_STORE, "com.example.pocketlab.pro.month",
        "autoRenewable", "monthly",
        appleSubscriptionGroup = "pocketlab_pro",
        grantKind = GrantKind.SUBSCRIPTION
    ),
    StoreVariant(
        "apple_pro_year", "pro_access",
        Store.APP_STORE, "com.example.pocketlab.pro.year",
        "autoRenewable", "yearly",
        appleSubscriptionGroup = "pocketlab_pro",
        grantKind = GrantKind.SUBSCRIPTION
    )
)
~~~

**Đây là code mapping thuần**, không gọi thanh toán hoặc chứng thực. `CatalogSelection.Available` chỉ nghĩa **có bản đồ SKU**, không có nghĩa product đang bán ở vùng đó hoặc user đủ điều kiện offer. `Ambiguous` phải được coi là **lỗi dữ liệu catalog**, không lấy dòng đầu ngẫu nhiên.

### 14.1. Kiểm tra semantic sau resolver

Ngay cả khi `selectVariant` trả Available, adapter phải assert:

~~~text
If store == PLAY and grantKind is CONSUMABLE/NON_CONSUMABLE:
    productType must be INAPP
If store == PLAY and grantKind is SUBSCRIPTION:
    productType must be SUBS
    playBasePlanId must exist for selected plan

If store == APP_STORE and grantKind == CONSUMABLE:
    type must be consumable
If store == APP_STORE and grantKind == NON_CONSUMABLE:
    type must be nonConsumable
If store == APP_STORE and grantKind == SUBSCRIPTION:
    type must be autoRenewable (for this PocketLab MVP)
    group must match PocketLab Pro group

Do not treat mismatches as "no price"; fail catalog validation.
~~~

Những assertion trên là quy tắc **MVP auto-renew**; nếu thêm prepaid/non-renewing trong tương lai, cần mở rộng schema theo business rules thay vì thay lén mapping.

## 15. Android Play Billing Library 8+: truy vấn metadata hai loại product

Với Play Billing Client **đã kết nối** và phiên bản hỗ trợ signature hiện hành, Kotlin truy vấn cả `INAPP` và `SUBS` bằng `queryProductDetailsAsync()`.

~~~kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.BillingResult
import com.android.billingclient.api.ProductDetails
import com.android.billingclient.api.QueryProductDetailsParams
import com.android.billingclient.api.QueryProductDetailsResult

private fun queryItem(
    id: String,
    type: String
): QueryProductDetailsParams.Product =
    QueryProductDetailsParams.Product.newBuilder()
        .setProductId(id)
        .setProductType(type)
        .build()

fun queryPocketLabCatalog(
    billingClient: BillingClient,
    onResponse: (
        BillingResult,
        QueryProductDetailsResult
    ) -> Unit
) {
    val products = listOf(
        queryItem(
            "pocketlab.credits20",
            BillingClient.ProductType.INAPP
        ),
        queryItem(
            "pocketlab.offline_toolkit",
            BillingClient.ProductType.INAPP
        ),
        queryItem(
            "pocketlab.pro",
            BillingClient.ProductType.SUBS
        )
    )

    val params = QueryProductDetailsParams.newBuilder()
        .setProductList(products)
        .build()

    billingClient.queryProductDetailsAsync(params) {
        billingResult, productResult ->
        onResponse(billingResult, productResult)
    }
}
~~~

**Lưu ý version:** snippet minh họa signature `QueryProductDetailsResult` của Play Billing 8+, không phải code tự kết nối `BillingClient`. Production cần dependency đúng version, BillingClient lifecycle, retry/service disconnect handling, UI thread và eligibility/device support. Bản Play cũ có callback type/response khác; đọc [Play Billing release notes](https://developer.android.com/google/play/billing/release-notes) trước khi dùng.

### 15.1. Xử lý tập trả về thiếu sản phẩm

~~~kotlin
fun inspectCatalogResponse(
    result: QueryProductDetailsResult
) {
    val available: List<ProductDetails> =
        result.productDetailsList

    val unfetched = result.unfetchedProductList
    // Unfetched có product-level reason/status.
    // UI chỉ bật mua khi có ProductDetails hợp lệ.
    // Đừng thay SKU chưa fetch được bằng một SKU khác.

    available.forEach { details ->
        when (details.productType) {
            BillingClient.ProductType.INAPP -> {
                val offers = details.oneTimePurchaseOfferDetailsList
                // Play Billing 8+: có thể có nhiều buy/rent
                // options + offers đủ điều kiện.
                // Lọc purchase option "buy" tương ứng catalog.
                // Không hardcode offerToken.
            }
            BillingClient.ProductType.SUBS -> {
                val offers = details.subscriptionOfferDetails
                // Lọc basePlanId theo lựa chọn monthly/yearly,
                // rồi lọc eligible offer + pricing phases.
            }
        }
    }

    if (unfetched.isNotEmpty()) {
        // Log loại lỗi/status đã sanitize.
        // Không log Google account hay purchase tokens.
    }
}
~~~

**Đây là hàm kiểm tra kết quả**, không phải code hiển thị giá/mua hoàn chỉnh. Không tự chọn `offers.first()`: offer đầu có thể là trial chỉ dành cho một người, rent thay vì buy hoặc `month-auto` thay vì `year-auto`. Cần match **canonical SKU + planKey + eligible store offer**.

### 15.2. Vì sao không hardcode giá ở Kotlin?

`ProductDetails` cung cấp `formattedPrice`/pricing phases theo offer và vùng/currency. App phải lấy **chuỗi đã format từ store** cho lựa chọn người dùng và truyền đúng `offerToken`. Nếu product không returned, nút mua phải disabled/hiển thị lỗi có thể retry, không thay bằng bảng giá tự viết để người dùng bấm thanh toán cho một sản phẩm khác.

## 16. Android: lựa chọn offer token và bắt đầu luồng mua (minh họa)

Sau khi user chọn **Pro năm**, adapter đã tìm được `ProductDetails` của `pocketlab.pro` cùng một `subscriptionOfferDetails` có `basePlanId=year-auto`, phù hợp eligibility và offer hiển thị. Khi đó mới chuẩn bị `BillingFlowParams`:

~~~kotlin
import android.app.Activity
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.BillingFlowParams
import com.android.billingclient.api.ProductDetails

fun startChosenPlayPurchase(
    activity: Activity,
    billingClient: BillingClient,
    product: ProductDetails,
    selectedEligibleOfferToken: String,
    obfuscatedAccountId: String
) {
    // PRECONDITION: product+offer đã được query từ SDK hiện
    // hành, match SKU/plan trên màn và account app còn đúng.
    require(selectedEligibleOfferToken.isNotBlank())
    require(obfuscatedAccountId.isNotBlank())

    val chosen = BillingFlowParams.ProductDetailsParams
        .newBuilder()
        .setProductDetails(product)
        .setOfferToken(selectedEligibleOfferToken)
        .build()

    val params = BillingFlowParams.newBuilder()
        .setProductDetailsParamsList(listOf(chosen))
        .setObfuscatedAccountId(obfuscatedAccountId)
        .build()

    val result = billingClient.launchBillingFlow(
        activity, params
    )

    // result chỉ là kết quả khởi chạy billing UI.
    // Không cộng credits/mở Pro ở đây.
    // Chờ PurchasesUpdatedListener / queryPurchasesAsync,
    // rồi gửi purchaseToken tới backend để verify.
}
~~~

**Cảnh báo giới hạn code:** `obfuscatedAccountId` phải là **opaque, không có PII**, được tạo theo quy định Play (không gửi email/username rõ); không tự dùng `accountId` dưới dạng raw. `selectedEligibleOfferToken` phải đến từ offer của **đúng ProductDetails**, không lấy một token đã lưu cứng từ lần mở app trước. Với các phiên bản hoặc sản phẩm chỉ hỗ trợ legacy purchase options, phải kiểm tra adapter theo API thực. Nếu user đổi app account A→B giữa khi mở paywall và bấm mua, hãy **dừng/refresh account binding**, không âm thầm cấp quyền cho B vì Activity hiện đang là B.

### 16.1. Khi nào giao dịch thực sự được cấp quyền?

1. Billing UI trả purchase result/callback (có thể pending/canceled).
2. Client/backend gửi `purchaseToken` và context mua (store, package, SKU/variant).
3. Backend gọi Google Play Developer API, verify product, purchase state và account binding.
4. Chỉ `PURCHASED`/state hợp lệ mới được grant; `PENDING` **chưa**.
5. Cấp entitlement/ghi credit ledger **idempotent**.
6. **Consume** Play consumable để mua lại; **acknowledge** Play non-consumable và subscription initial theo yêu cầu. Không mặc định consume mọi `INAPP`.
7. Khi callback lặp lại, backend trả bản grant cũ, không cộng 20 credits lần nữa.

Theo [Play Billing integration](https://developer.android.com/google/play/billing/integrate), các purchases yêu cầu acknowledge trong thời hạn phù hợp (thường **3 ngày** với mua mới; prepaid plans ngắn có hạn khác), nếu không có thể bị refund/revoke. Không cố delay acknowledge tới khi user dùng hết credits: **consume là xác nhận đã xử lý purchase**, còn `-1` lượt là debit **trong ledger app** khi user sử dụng dịch vụ.

## 17. iOS StoreKit 2: query chính xác các product IDs

Với iOS/macOS/SDK phù hợp, `Product.products(for:)` tải metadata sản phẩm đã cấu hình trong App Store Connect (hoặc StoreKit test). StoreKit trả subset nếu một ID không khả dụng; phải so với catalog, không suy tất cả ID luôn thành công.

~~~swift
import StoreKit

struct PocketLabProductIDs {
    static let credits20 =
        "com.example.pocketlab.credits20"
    static let offlineTools =
        "com.example.pocketlab.offline_toolkit"
    static let proMonth =
        "com.example.pocketlab.pro.month"
    static let proYear =
        "com.example.pocketlab.pro.year"

    static let all: Set<String> = [
        credits20, offlineTools, proMonth, proYear
    ]
}

struct StoreProductViewModel {
    let id: String
    let displayName: String
    let displayPrice: String
    let type: Product.ProductType
}

func loadAppleProducts() async throws
    -> [StoreProductViewModel] {

    let products = try await Product.products(
        for: PocketLabProductIDs.all
    )

    return products.map {
        StoreProductViewModel(
            id: $0.id,
            displayName: $0.displayName,
            displayPrice: $0.displayPrice,
            type: $0.type
        )
    }
}
~~~

**Đây là code tìm sản phẩm/hiển thị**, không tự grant entitlements. Trong production phải:
- Compare returned `id/type` với catalog version và entitlement mapping.
- Sắp xếp theo planKey/UX, **không** theo thứ tự mảng StoreKit trả về.
- Kiểm tra thiếu `pro.year`, non-consumable bị cấu hình sai type hoặc subscription group không khớp qua App Store Connect/testing.
- Dùng `displayPrice` của Apple theo storefront; không hardcode VND/USD.
- Lưu `Product` object hoặc query lại phù hợp trước purchase; không tạo object giả từ JSON backend.
- Xử lý network/storefront errors và dùng StoreKit Testing/Sandbox, không hiển thị giá 0 khi query fail.

### 17.1. Vì sao cần cả catalog model và StoreKit Product?

Catalog backend trả “SKU Pro năm nên tìm ID `...pro.year`” nhưng **không ký thông tin giá/điều kiện của Apple**. StoreKit `Product` mới là API client cung cấp giá, period, group/offer eligibility và purchase UI. App cần **giao đúng hai tầng**, không lấy một trong hai thay thế hoàn toàn tầng kia.

## 18. Swift StoreKit 2: mua, transaction verified và hoàn tất giao dịch

Snippet sau thể hiện **điểm giao** giữa StoreKit và backend, không triển khai network/auth thật. `BackendReceipt` và `PurchasesAPI` là kiểu do app phải định nghĩa.

~~~swift
import Foundation
import StoreKit

struct BackendReceipt {
    let entitlementApplied: Bool
    let accountKey: String
}

protocol PurchasesAPI {
    func verifyAndGrant(
        signedTransaction: String,
        expectedAccount: String
    ) async throws -> BackendReceipt
}

func buyAppleProduct(
    product: Product,
    expectedAccount: String,
    accountToken: UUID,
    api: PurchasesAPI
) async throws -> String {

    let purchaseResult = try await product.purchase(
        options: [.appAccountToken(accountToken)]
    )

    switch purchaseResult {
    case .success(let verification):
        guard case .verified(let transaction) = verification
        else {
            return "UNVERIFIED"
        }

        // Chứng cứ JWS tới backend; backend xác thực Apple
        // signature, bundle/env/product/account+originalTxn.
        // Nếu backend thất bại, KHÔNG finish như đã giao.
        let ack = try await api.verifyAndGrant(
            signedTransaction: verification.jwsRepresentation,
            expectedAccount: expectedAccount
        )

        guard ack.entitlementApplied,
              ack.accountKey == expectedAccount
        else { return "NEEDS_REVIEW" }

        await transaction.finish()
        return "GRANTED"

    case .pending:
        return "PENDING" // Ask to Buy / approval chưa xong

    case .userCancelled:
        return "CANCELLED"

    @unknown default:
        return "UNKNOWN"
    }
}
~~~

**Giới hạn**: `expectedAccount` phải lấy từ session server-authenticated đã được **capture** trước purchase và kiểm tra vẫn hợp lệ khi response về; backend không được tin tên account client khai. `accountToken` là UUID **ổn định theo app account và quản lý ở server**, không lấy ngẫu nhiên mỗi lần mua hoặc dùng email dạng String. Nếu StoreKit báo `.verified` trên thiết bị, backend vẫn cần kiểm tra **JWS/signature/bundle/environment/product ownership và trạng thái giao dịch**, thực hiện grant idempotent trước khi client `finish()`. Nếu backend offline, giữ pending transaction/reconciliation; không tự finish rồi mất 20 lượt. Với Apple `Transaction.updates` và `Transaction.unfinished`, app phải nghe/khôi phục giao dịch đến muộn ngoài nút mua hiện tại.

### 18.1. StoreKit finish khác Play consume/acknowledge

| Nền tảng | Hành động sau grant | Mục đích |
| --- | --- | --- |
| Play consumable | `consume` / server `products.consume` | Xác nhận xử lý, cho phép mua sản phẩm lại |
| Play non-consumable | `acknowledge` / server `products.acknowledge` | Xác nhận đã giao quyền, **không consume** |
| Play initial subscription | `acknowledge` theo contract | Xác nhận mua mới; renewal không ack lại như mua mới |
| Apple StoreKit 2 | `transaction.finish()` sau khi đã giao/ghi nhận bền vững | Thông báo xử lý giao dịch đã hoàn tất, không đồng nghĩa “xóa quyền” |
| Apple subscription renewal | Server notifications + transaction/renewal state | Gia hạn/giữ/tước entitlement theo store |
| Both | Backend idempotent grant/ledger | Ngăn cấp trùng ở nhiều callback/thiết bị |

**Không gom tất cả thành `markPurchased=true`** sau SDK success. Catalog thiết kế tốt phải biết **entitlementKind** để backend chọn đúng grant/ack flow.

## 19. Backend verification và credit ledger: giao dịch là chứng cứ, không là quyền ngay lập tức

Một flow dùng chung hai store:

~~~mermaid
sequenceDiagram
    participant U as User A
    participant APP as Android/iOS client
    participant STORE as Google Play/App Store
    participant API as Purchase backend
    participant DB as Entitlement ledger

    U->>APP: Chọn canonical SKU + plan
    APP->>STORE: Query eligible product/offer metadata
    STORE-->>APP: ProductDetails / Product
    U->>APP: Confirm native purchase UI
    APP->>STORE: Purchase product + chosen offer
    STORE-->>APP: purchaseToken / verified transaction
    APP->>API: Evidence + captured account context
    API->>STORE: Verify current purchase state
    STORE-->>API: Verified store data
    API->>DB: Transaction: unique evidence + grant
    DB-->>API: Grant committed once
    API->>STORE: Consume/acknowledge if Play; client finishes StoreKit
    API-->>APP: Entitlement projection
    APP-->>U: 20 credits / offline unlock / Pro active
~~~

**Mỗi mũi tên có thể fail hoặc retry.** Trong thực tế, server không “verify với Apple” bằng cách tin payload client; cần xác thực JWS bằng App Store Server Library/API theo Apple, còn Play bằng Developer API `purchases.products.get`/`productsv2.getproductpurchasev2` hoặc `purchases.subscriptionsv2.get` theo trường hợp. Lỗi mạng sau store charge **không được dẫn tới thu phí thêm**: phục hồi/reconcile cùng evidence ID thay vì bắt user bấm mua lại.

### 19.1. Exactly-once grant qua nhiều callbacks

Tình huống `credits_20`:
- `purchase-01` có Play `purchaseToken=T1` hoặc Apple `transactionId=TX1`.
- Lần callback đầu verify, DB transaction ghi `grantKey=T1/TX1` và `credit_ledger:+20` cho A.
- Callback thứ hai cùng evidence đến do app resume/retry/server notification → **không ghi thêm +20**.
- A dùng một lượt `op-use-1` → ghi `-1`, balance **19**.
- Một request sử dụng `op-use-1` gửi lại → **không trừ lần hai**.
- A mua lại `purchase-02` với **evidence mới T2/TX2** → ghi **+20 mới**; nếu chưa dùng thêm thì balance **39**.

**Tính toán giả định:** bắt đầu 0, +20 −1 +20 = **39 credits**. Tránh dùng cùng một `operationId` cho hai purchase độc lập; ngược lại, một transaction được backend nhận ba lần vẫn là **một grant**.

### 19.2. Tín dụng mua bằng Apple IAP không nên tự hết hạn

Apple App Review Guidelines `3.1.1 nêu **credits/in-app currencies mua qua IAP không được hết hạn** theo thời gian. Nếu business muốn “20 lượt sử dụng trong 30 ngày”, phải đánh giá lại mô hình sản phẩm và chính sách, không âm thầm xóa số dư `credits_20` mỗi tháng. Ở ví dụ này credits chỉ **giảm khi dùng**, và backend giữ ledger để khôi phục theo app account đã liên kết hợp lệ. Không tuyên bố Apple tự restore **consumable đã finish** qua `Transaction.currentEntitlements`; đó là việc app server phải hỗ trợ nếu thiết kế nhiều thiết bị.

### 19.3. Refund, revoke và điều chỉnh số dư

Nếu store refund giao dịch cấp 20 lượt sau khi người dùng đã dùng 6, không thể chỉ xóa một row `grant` mà quên 6 lượt đã tiêu. Cần **compensating ledger entries** và policy xử lý balance âm/dispute/fraud, không âm thầm thu tiền lần hai. Với permanent unlock và subscription, revoke/hết hạn cập nhật entitlement state, nhưng không xóa nội dung người dùng tự tạo (ví dụ ghi chú offline) nếu không có quy tắc retention minh bạch.

## 20. Khôi phục, nhiều thiết bị, tài khoản A/B và ranh giới store account

**Một store account không phải một app account.** Một Apple Account/Google Play account có thể mua sản phẩm khi app đang đăng nhập A, rồi điện thoại đó được B sử dụng.

| Tình huống | Điều cần làm | Không được |
| --- | --- | --- |
| A mua offline toolkit trên iPhone, cài lại iPhone với cùng Apple Account | Kiểm tra StoreKit verified transaction và khôi phục entitlement theo **owner app account hợp lệ** | Cấp ngay cho B chỉ vì StoreKit thấy quyền |
| A mua Pro năm trên Play, đăng nhập A trên iOS | Backend A có thể cấp Pro cross-platform theo policy (nếu được phép) | Đòi StoreKit iOS “restore Play purchase” |
| A mua 20 credits, dùng 5, đổi thiết bị | Backend ledger của A có **15**, không dùng Apple `currentEntitlements` để suy credits | Cộng lại 20 vì mới cài app |
| A logout, B login trên cùng điện thoại | Purge/scope UI cache, re-read entitlements của B | Hiển thị Pro và credits của A |
| B cố claim purchaseToken/transactionId đã bind A | Trả conflict/ownership review, không auto transfer | Cấp quyền cho B vì client gửi evidence hợp lệ |
| Family Sharing hoặc store-sharing scheme có hỗ trợ | Xử lý theo **store type/eligibility** và chính sách account | Cho mọi loại consumable đi qua sharing |
| Apple `.nonRenewable` đã qua thời hạn app-defined | Dựa vào server expiration, không dùng mỗi currentEntitlements | Xem transaction có trong lịch sử = active vĩnh viễn |

**Một purchase có thể được store trả về khi B active dù đã mua bởi A**, vì store account vẫn là của chủ thiết bị. Server phải có policy **claim/transfer/restore** rõ ràng, kiểm tra link chủ sở hữu trước khi cấp entitlement. Nếu có tranh chấp, yêu cầu người dùng đăng nhập đúng account hoặc liên hệ hỗ trợ; không chuyển tự động để tránh abuse/chiếm quyền.

### 20.1. App-account correlation trên hai store

- **Play:** `BillingFlowParams.Builder.setObfuscatedAccountId(...)` nhận ID opaque đã xử lý theo yêu cầu Google; khi backend verify, so external account identifiers (nếu có) với account được phép. Nó **không** thay authenticated session/Developer API verification.
- **Apple:** `Product.PurchaseOption.appAccountToken(UUID)` cho Apple gắn UUID của app account vào resulting transaction. Dùng UUID do backend tạo/quản lý, **không coi nó là bí mật hoặc là auth credential**.
- Với purchases ngoài app, gift/promo/redeem hoặc restore, một trong các identifiers này có thể không có; server cần luồng manual linking/review đúng policy.
- Không ghi raw Google/Apple store account email, token ID hoặc signed transaction lên analytics hoặc log public.
- Khi A logout giữa purchase flow, giữ **request bound to A**; không tùy tiện cấp cho B vì người đang bấm màn hình lúc callback quay lại là B.

### 20.2. StoreKit currentEntitlements không chứa consumable đã finish

Apple `Transaction.currentEntitlements` trả non-consumables và các subscriptions phù hợp; **finished consumables không nằm trong currentEntitlements**. Non-renewing subscription transactions có thể xuất hiện ngay cả khi kỳ app-defined đã kết thúc, nên phải kiểm tra **expiry trong backend**. Với Google Play, `queryPurchasesAsync` không cung cấp một lịch sử đầy đủ của tất cả **consumables đã consume**; server ledger là nguồn đối chiếu.

Tài liệu: [Apple Transaction.currentEntitlements](https://developer.apple.com/documentation/storekit/transaction/currententitlements), [Google Play Billing security](https://developer.android.com/google/play/billing/security).

## 21. Thuê bao: state của store thay đổi, SKU nghiệp vụ không đổi

Mỗi subscription có **vòng đời**, không chỉ hai giá trị Boolean `isSubscribed=true/false`. Catalog nên giữ SKU/plan mapping ổn định, nhưng **entitlement projection** thay đổi theo verification.

| Trạng thái/biến cố | Play / Apple có thể diễn đạt khác | Cách hiển thị/truy cập |
| --- | --- | --- |
| Đăng ký mua mới | Purchased/verified + active, initial ack/finish | Pro active khi đã verify và grant |
| Trial/intro | Offer phase với điều kiện eligible | Hiển thị rõ giá sau trial và kỳ gia hạn |
| Renewal thành công | Renewed transaction, expiry mới | Kéo dài Pro theo store state |
| Grace period | Store đang thu lại tiền, vẫn cấp quyền theo policy store | Thường vẫn cho quyền trong grace hợp lệ |
| Account hold/billing retry ngoài grace | Trạng thái không còn quyền theo source of truth | Hạn chế Pro nếu store/policy quy định |
| Người dùng hủy auto-renew | Có thể **còn quyền đến hết kỳ** | Không tước Pro ngay chỉ vì tắt gia hạn |
| Upgrade/downgrade/crossgrade | Thời điểm hiệu lực do store/replacement mode | Đổi plan/benefits theo verified effective time |
| Pause/resume/prepaid top-up | Tính năng theo platform/plan | Map chính xác, không suy luôn có |
| Refund/revocation | Store event hoặc server reconcile | Revoke/compensate theo transaction |
| Expired | Past expiry không còn grace hợp lệ | Pro inactive; dữ liệu user vẫn được bảo vệ |

### 21.1. Đừng tự cộng 30 ngày hay 365 ngày

Thời hạn calendar month khác 30 ngày cố định, năm nhuận và chuyển gói có quy tắc StoreKit/Play. Backend dùng **store-provided expiry, renewal state, transaction history và server notifications**, không cộng millis vào purchase time để suy kỳ hạn. Với một subscription non-renewing do app tự quản, tính thời hạn theo contract, timezone/calendar và idempotent top-ups, nhưng **đó là model khác**.

### 21.2. Nguồn cập nhật server

- **Google:** Real-time Developer Notifications (RTDN) cho biến cố, **gọi `purchases.subscriptionsv2.get`** để lấy trạng thái mới; RTDN là tín hiệu, không là full truth. [Subscription lifecycle](https://developer.android.com/google/play/billing/lifecycle/subscriptions).
- **Apple:** App Store Server Notifications V2, App Store Server API và verified StoreKit transactions; de-duplicate notification/transaction và cập nhật dựa trên signed state. [App Store Server Notifications](https://developer.apple.com/documentation/appstoreservernotifications), [StoreKit Transaction](https://developer.apple.com/documentation/storekit/transaction).
- **App:** khi mở lại/pull-to-refresh/restoring account, reconcile với backend entitlement state; offline cached status có thể cũ, UI nêu rõ khi cần kiểm tra.
- **Không** dựa duy nhất vào một callback `onPurchasesUpdated` hoặc `product.purchase()`, vì renewal/refund có thể xảy ra khi app đã đóng.

## 22. Catalog versioning, retire sản phẩm và migration an toàn

**Product IDs đã bán không nên bị “đổi tên cho đẹp”**. Một phiên bản app cũ, giao dịch cần restore hoặc server event đến muộn có thể vẫn tham chiếu ID cũ. Khi kinh doanh muốn đổi quyền lợi, kỳ hạn hoặc cấu trúc catalog, phải có **versioned mapping** và kế hoạch giữ quyền của khách đã mua.

### 22.1. Vòng đời một product mapping

~~~text
DRAFT
  -> CONFIGURED_IN_STORE
  -> TESTABLE
  -> REVIEW_READY
  -> FOR_SALE
  -> NO_NEW_PURCHASES
  -> RETIRED_FOR_SALE
  -> RETAIN_FOR_VERIFICATION_AND_RESTORE

Không mặc định:
  RETIRED_FOR_SALE -> XÓA ENTITLEMENT ĐÃ MUA
~~~

**Retire for sale** khác **revoke entitlement**. Nếu PocketLab ngừng bán `offline_toolkit` mới, người mua đã được cấp non-consumable hợp lệ vẫn phải có cơ chế truy cập/khôi phục theo contract và chính sách store; không biến product ID cũ thành một gói tín dụng mới chỉ vì ID đẹp.

### 22.2. Thay đổi cụ thể nên thực hiện thế nào?

| Thay đổi | Khuyến nghị | Lý do |
| --- | --- | --- |
| Đổi tên hiển thị/bản dịch | Sửa store metadata được phép; giữ ID | Business SKU/entitlement không đổi |
| Đổi giá | Dùng cơ chế giá Store Console/Connect, consent/notice nếu cần | Không đổi product ID chỉ để đổi giá |
| Thêm ưu đãi Pro năm | Thêm offer cho base plan Play / offer Apple nếu đủ điều kiện | Không tạo entitlement khác |
| Thêm Pro Basic với ít tính năng hơn | SKU/entitlement riêng và levels/groups phù hợp | Quyền lợi khác thực chất |
| Mở bán yearly song song monthly | Thêm `year-auto` Play / Apple `...pro.year` trong cùng group | Đúng mô hình nền tảng |
| Chuyển consumable 20 lượt thành 30 lượt | **Tạo SKU/product mới** hoặc xác định rõ policy/version và quyền người mua cũ | Không thay âm thầm lượng nhận cho historical purchases |
| Chuyển offline toolkit thành thuê bao | Sản phẩm mới + migration/opt-in/quyền cũ | Không thu lại quyền vĩnh viễn đã bán |
| Ngừng bán trên một quốc gia | Đổi availability trên store và UI, giữ restore/verify | Không xóa bằng database |
| Tách Android package hoặc iOS bundle | Catalog mapping/entitlement linking theo app namespace và store policy | Store ID không tự chuyển sở hữu |
| Đổi Google Play Billing 7→8+ | Nâng query/product offer selection & test missing/offers | One-time options mới khác model cũ |

### 22.3. Giữ tương thích nhiều app versions

Khi app v1 biết `credits_20` và app v2 bán thêm `credits_50`, backend có thể trả catalog theo `minClientVersion`, feature flags và store metadata availability. App v1 không nên parse `credits_50` thành `credits_20`, cũng không tự mất quyền Pro. Backend **vẫn nhận verify/restore của product ID lịch sử** mặc dù không hiển thị nút mua mới; đây là dữ liệu kế toán/quyền, không chỉ một danh sách card paywall.

### 22.4. Chuyển gói tháng↔năm

Play thay đổi base plan/offer trong cùng subscription product có cách lập replacement mode/proration theo contract. Apple chuyển từ `pro.month` sang `pro.year` trong cùng subscription group có timing khác nhau theo level/duration. Backend **không cấp hai Pro độc lập** chỉ vì thấy hai product IDs lịch sử; phải reconcile store state, current entitlement và effective plan. Đừng tính hoàn tiền hoặc thời gian còn lại bằng công thức local tự chế.

## 23. Paywall: bán đúng quyền, giá đúng vùng và minh bạch về gia hạn

Catalog phải dẫn tới UI không gây hiểu nhầm, gồm:

- **Consumable:** nói rõ “20 lượt phân tích”, khi nào trừ lượt và còn bao nhiêu; tránh gọi là “truy cập Pro” nếu chỉ là credits.
- **Non-consumable:** nêu “Mua một lần, mở khóa bộ công cụ ngoại tuyến” và điều kiện account/restore, không dùng ngôn ngữ “mỗi tháng”.
- **Subscription:** nêu quyền Pro, tháng/năm, tổng giá/chu kỳ tính phí, trial/promotional period nếu đủ điều kiện, sau trial sẽ thu bao nhiêu và cách hủy/quản lý.
- **Subscription renewal:** nói rõ tự gia hạn hay prepaid, cách hủy và rằng hủy auto-renew **không nhất thiết chấm dứt quyền ngay**.
- **Lựa chọn đã được store trả về:** không hiển thị một gói không có eligible offer cho tài khoản đó như thể luôn mua được.
- **Mua lại / restore:** có đường dễ hiểu để khôi phục quyền non-consumable/subscription, đồng thời giải thích credits đã tiêu dùng không tự quay về.
- **Accessibility:** VoiceOver/TalkBack đọc rõ “Pro năm” và “Pro tháng”, không chỉ khác nhau bằng màu/chữ nhỏ; có labels cho giá, điều kiện trial và trạng thái xử lý.
- **Ngôn ngữ/tiền tệ:** giá dùng `formattedPrice`/`displayPrice` từ store, không convert theo tỷ giá hoặc cộng VAT bằng số giả.
- **Quyền riêng tư:** không đưa Google Play account ID/Apple Account email, purchase token, orderId hoặc raw receipt vào analytics/screenshots/log public.

### 23.1. Những trạng thái phải có trên paywall

| Trạng thái | UI đúng | Không nên |
| --- | --- | --- |
| `LoadingCatalog` | Skeleton/loading, chưa bật mua | Hiện giá hardcode |
| `ProductUnavailable` | Nút disabled / thử lại | Mua SKU khác tự động |
| `OfferNotEligible` | Ẩn offer hoặc thông báo rõ, dùng option hợp lệ | Hiện trial rồi thu giá chuẩn bất ngờ |
| `LaunchingStoreUI` | Ngăn double taps | Launch nhiều billing flows song song |
| `PurchasePending` | “Đang chờ xác nhận thanh toán” | Grant Pro ngay |
| `Verifying` | “Đang xác minh quyền mua” | Hiện success khi server chưa commit |
| `Granted` | Nêu quyền thực sự đã nhận | Dùng chung thông điệp “20 credits” cho Pro |
| `Cancelled` | Trở lại paywall, không tự retry mua | Nhận là lỗi hoặc tự mở mua lại |
| `NeedsRestore/Support` | Cho khôi phục/liên hệ hỗ trợ | Gắn purchase của A sang B vì cùng thiết bị |

### 23.2. Quy tắc trial, intro và ưu đãi

Có thể có `new-user-trial` trên Play và introductory offer trên Apple, nhưng **eligibility do store quyết định theo tài khoản/nhóm/chính sách**, không phải Boolean `isNewUser` từ backend đủ để miễn phí. Sản phẩm trial vẫn **là subscription**, không phải một `INAPP` mới tên `free_trial`. Khi hiển thị, so giá, duration, price phases và điều kiện từ store theo đúng lựa chọn; Apple/Google có thể khác cách tính gói thử. Đừng dùng một mức giá sale của test account để quảng cáo cho mọi người.

### 23.3. Đường quản lý thuê bao

- Với Play, cung cấp entry tới **Play subscriptions center**, có thể deep-link tới subscription cụ thể theo package/productId khi hợp lệ.
- Với Apple, cung cấp cách **quản lý thuê bao** theo Apple subscription management UI/StoreKit controls thích hợp.
- Không tạo nút “Hủy” trong app rồi chỉ đặt `isPro=false` mà store vẫn tiếp tục gia hạn; cancel/management là tác vụ của store hoặc API được cho phép.
- Nếu user cancel và còn paid period, hiển thị entitlement active-until theo verified state.
- Nếu store price tăng cần consent, tuân thủ flow của store, không tự bắt user đồng ý qua màn dialog nội bộ rồi coi là đồng ý với store.

## 24. Kotlin: kiểm tra tính hợp lệ catalog và JUnit

Hàm `selectVariant` ở mục 14 giải quyết mapping, nhưng một dataset sai có thể ánh xạ `credits_20` tới `SUBS` hoặc Pro năm tới base plan rỗng. Thêm validation thuần, độc lập Play Billing:

~~~kotlin
enum class CatalogIssue {
    EMPTY_STORE_PRODUCT_ID,
    PLAY_TYPE_MISMATCH,
    PLAY_SUBS_BASE_PLAN_MISSING,
    APPLE_TYPE_MISMATCH,
    APPLE_SUBS_GROUP_MISSING
}

fun validateStoreVariant(
    v: StoreVariant
): Set<CatalogIssue> {
    val issues = mutableSetOf<CatalogIssue>()

    if (v.storeProductId.isBlank()) {
        issues += CatalogIssue.EMPTY_STORE_PRODUCT_ID
    }

    when (v.store) {
        Store.GOOGLE_PLAY -> {
            if (v.grantKind == GrantKind.SUBSCRIPTION) {
                if (v.storeProductType != "SUBS") {
                    issues += CatalogIssue.PLAY_TYPE_MISMATCH
                }
                if (v.playBasePlanId.isNullOrBlank()) {
                    issues += CatalogIssue.PLAY_SUBS_BASE_PLAN_MISSING
                }
            } else if (v.storeProductType != "INAPP") {
                issues += CatalogIssue.PLAY_TYPE_MISMATCH
            }
        }
        Store.APP_STORE -> {
            val expectedType = when (v.grantKind) {
                GrantKind.CONSUMABLE_CREDIT -> "consumable"
                GrantKind.NON_CONSUMABLE -> "nonConsumable"
                GrantKind.SUBSCRIPTION -> "autoRenewable"
            }
            if (v.storeProductType != expectedType) {
                issues += CatalogIssue.APPLE_TYPE_MISMATCH
            }
            if (v.grantKind == GrantKind.SUBSCRIPTION &&
                v.appleSubscriptionGroup.isNullOrBlank()
            ) {
                issues += CatalogIssue.APPLE_SUBS_GROUP_MISSING
            }
        }
    }
    return issues
}
~~~

**Phạm vi của hàm:** đây là **policy MVP PocketLab**, không phải tất cả các loại sản phẩm có thể có năm 2026. `.nonRenewable` Apple và prepaid/rent Play chưa có trong fixture; phải mở rộng loại/domain nếu muốn dùng, **không** coi là lỗi chung của store. Hàm không kiểm tra product ID đã thực sự có trong Console/Connect, không xác minh quyền account hoặc giá.

### 24.1. JUnit: bộ test mapping quan trọng

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class CrossStoreCatalogTest {
    private val variants = catalogFixture()

    @Test fun allFixtureVariantsPassShapeValidation() {
        assertTrue(
            variants.all { validateStoreVariant(it).isEmpty() }
        )
    }

    @Test fun playProPlansShareProductButNotBasePlan() {
        val month = selectVariant(
            variants, "pro_access", Store.GOOGLE_PLAY,
            "monthly"
        ) as CatalogSelection.Available
        val year = selectVariant(
            variants, "pro_access", Store.GOOGLE_PLAY,
            "yearly"
        ) as CatalogSelection.Available

        assertEquals(
            month.variant.storeProductId,
            year.variant.storeProductId
        )
        assertEquals("month-auto", month.variant.playBasePlanId)
        assertEquals("year-auto", year.variant.playBasePlanId)
    }

    @Test fun appleProPlansHaveSeparateIdsAndSameGroup() {
        val month = selectVariant(
            variants, "pro_access", Store.APP_STORE, "monthly"
        ) as CatalogSelection.Available
        val year = selectVariant(
            variants, "pro_access", Store.APP_STORE, "yearly"
        ) as CatalogSelection.Available

        assertTrue(
            month.variant.storeProductId !=
                year.variant.storeProductId
        )
        assertEquals(
            month.variant.appleSubscriptionGroup,
            year.variant.appleSubscriptionGroup
        )
    }

    @Test fun playConsumableAndNonConsumableBothUseInapp() {
        val credits = selectVariant(
            variants, "credits_20", Store.GOOGLE_PLAY, null
        ) as CatalogSelection.Available
        val offline = selectVariant(
            variants, "offline_toolkit", Store.GOOGLE_PLAY, null
        ) as CatalogSelection.Available

        assertEquals("INAPP", credits.variant.storeProductType)
        assertEquals("INAPP", offline.variant.storeProductType)
        assertEquals(
            GrantKind.CONSUMABLE_CREDIT,
            credits.variant.grantKind
        )
        assertEquals(
            GrantKind.NON_CONSUMABLE,
            offline.variant.grantKind
        )
    }

    @Test fun appleTypesAreNotPlayTypes() {
        val wrong = StoreVariant(
            variantKey = "wrong-apple",
            sku = "credits_20",
            store = Store.APP_STORE,
            storeProductId = "com.example.pocketlab.credits20",
            storeProductType = "INAPP",
            grantKind = GrantKind.CONSUMABLE_CREDIT
        )
        assertTrue(
            CatalogIssue.APPLE_TYPE_MISMATCH in
                validateStoreVariant(wrong)
        )
    }

    @Test fun missingPlaySubscriptionBasePlanIsRejected() {
        val wrong = StoreVariant(
            variantKey = "wrong-play",
            sku = "pro_access",
            store = Store.GOOGLE_PLAY,
            storeProductId = "pocketlab.pro",
            storeProductType = "SUBS",
            planKey = "yearly",
            playBasePlanId = null,
            grantKind = GrantKind.SUBSCRIPTION
        )
        assertTrue(
            CatalogIssue.PLAY_SUBS_BASE_PLAN_MISSING in
                validateStoreVariant(wrong)
        )
    }

    @Test fun missingPlanReturnsNotFoundNotWrongPlan() {
        assertEquals(
            CatalogSelection.NotFound,
            selectVariant(
                variants, "pro_access",
                Store.GOOGLE_PLAY, "weekly"
            )
        )
    }

    @Test fun duplicateMappingIsAmbiguous() {
        val duplicated = variants + variants.first()
        assertEquals(
            CatalogSelection.Ambiguous,
            selectVariant(
                duplicated, "credits_20",
                Store.GOOGLE_PLAY, null
            )
        )
    }
}
~~~

### 24.2. Điều test này **không** chứng minh

8 unit tests trên chỉ xác định **logical catalog**, chưa kiểm tra Console product availability, Android BillingClient connection, Google license tester, Android Billing 8 one-time offers, real purchaseToken, pending payment, server developer API, Apple StoreKit receipts hoặc App Review. **Đừng xem “all tests green” là đã bán được product**. Cần integration/sandbox/device tests và store configuration review.

## 25. Swift: mô hình mapping thuần và XCTest

Swift StoreKit nhận **product ID riêng** cho từng kỳ Pro. Tạo bảng hằng hợp lệ cho app và test độc lập StoreKit; so sánh với JSON catalog backend ở integration layer.

~~~swift
import Foundation

enum AppleGrantKind: Equatable {
    case consumable
    case nonConsumable
    case autoRenewable
}

struct AppleCatalogVariant: Equatable {
    let sku: String
    let planKey: String?
    let productId: String
    let type: AppleGrantKind
    let subscriptionGroup: String?
}

enum AppleCatalogResolution: Equatable {
    case found(AppleCatalogVariant)
    case notFound
    case ambiguous
}

func resolveAppleVariant(
    _ items: [AppleCatalogVariant],
    sku: String,
    planKey: String?
) -> AppleCatalogResolution {
    let matches = items.filter {
        $0.sku == sku && $0.planKey == planKey
    }
    switch matches.count {
    case 0: return .notFound
    case 1: return .found(matches[0])
    default: return .ambiguous
    }
}

let pocketLabAppleVariants: [AppleCatalogVariant] = [
    .init(
        sku: "credits_20", planKey: nil,
        productId: "com.example.pocketlab.credits20",
        type: .consumable, subscriptionGroup: nil
    ),
    .init(
        sku: "offline_toolkit", planKey: nil,
        productId: "com.example.pocketlab.offline_toolkit",
        type: .nonConsumable, subscriptionGroup: nil
    ),
    .init(
        sku: "pro_access", planKey: "monthly",
        productId: "com.example.pocketlab.pro.month",
        type: .autoRenewable,
        subscriptionGroup: "pocketlab_pro"
    ),
    .init(
        sku: "pro_access", planKey: "yearly",
        productId: "com.example.pocketlab.pro.year",
        type: .autoRenewable,
        subscriptionGroup: "pocketlab_pro"
    )
]
~~~

~~~swift
import XCTest

final class AppleCatalogMappingTests: XCTestCase {
    private let items = pocketLabAppleVariants

    func testCreditsAreConsumableNotSubscription() {
        guard case .found(let credits) = resolveAppleVariant(
            items, sku: "credits_20", planKey: nil
        ) else { return XCTFail("Missing credits") }
        XCTAssertEqual(credits.type, .consumable)
    }

    func testProMonthAndYearHaveDifferentProductIDs() {
        guard
            case .found(let month) = resolveAppleVariant(
                items, sku: "pro_access", planKey: "monthly"
            ),
            case .found(let year) = resolveAppleVariant(
                items, sku: "pro_access", planKey: "yearly"
            )
        else { return XCTFail("Missing Pro plans") }

        XCTAssertNotEqual(month.productId, year.productId)
        XCTAssertEqual(
            month.subscriptionGroup, year.subscriptionGroup
        )
    }

    func testUnknownPlanMustNotBecomeMonthly() {
        XCTAssertEqual(
            resolveAppleVariant(
                items, sku: "pro_access", planKey: "weekly"
            ),
            .notFound
        )
    }

    func testDuplicateCatalogRowIsAmbiguous() {
        XCTAssertEqual(
            resolveAppleVariant(
                items + [items[0]],
                sku: "credits_20", planKey: nil
            ),
            .ambiguous
        )
    }

    func testOfflineUnlockIsNonConsumable() {
        guard case .found(let offline) = resolveAppleVariant(
            items, sku: "offline_toolkit", planKey: nil
        ) else { return XCTFail("Missing offline tools") }
        XCTAssertEqual(offline.type, .nonConsumable)
    }
}
~~~

**Giới hạn:** Swift test không yêu cầu StoreKit thật, nên chưa biết `Product.products(for:)` có trả ID hay đúng type/price hay không. Các mapping là fixture; app sản xuất có thể fetch mapping versioned từ backend, nhưng **kết quả phải được validate** trước khi điều hướng đến StoreKit. Hãy dùng StoreKit Configuration/Xcode StoreKit Test, sandbox account và thiết bị thật cho bước tiếp theo.

## 26. Kiểm thử tích hợp hai cửa hàng: không dùng một môi trường để suy ra môi trường kia

### 26.1. Google Play

- Tạo **INAPP** products `credits_20`/`offline_toolkit`, **SUBS** `pocketlab.pro` với `month-auto`/`year-auto` đúng package.
- Test dùng **Play license testers/internal testing**, tài khoản/khu vực có payment profile và product eligibility phù hợp; một build sideload không đầy đủ hoặc product chưa active có thể trả unavailable.
- Xác minh `queryProductDetailsAsync()` trả đúng type và Plan/offer, và product-level `unfetchedProductList` báo lỗi riêng khi một ID không có.
- Test **one-time buy option** của Play Billing 8+ cùng `getOneTimePurchaseOfferDetailsList()`; nếu thêm discount/rent phải chứng minh user chọn đúng offer token.
- Test `PENDING` chưa grant, `PURCHASED` mới verify, consume credits cho mua lại và acknowledge permanent/subscription initial.
- Xác minh Google Developer API/RTDN cập nhật dù app không chạy; xử lý duplicate notification và network loss.
- Test upgrade/downgrade cùng `pocketlab.pro` trên hai base plans và verify expiry state, không tự cộng số ngày.
- Test một Google Play account X nhưng app account A/B khác; chặn takeover/auto transfer.
- Test refund/voided purchase và compensating ledger, không xóa user notes vô cớ.
- Ghi SDK version (đặc biệt model PBL8), Play Store version, package, region, subscription config; không log purchase tokens thật.

### 26.2. Apple App Store

- Dùng **StoreKit Configuration** và **Xcode StoreKit Testing** để xác minh mapping trên simulator/local.
- Dùng **Sandbox Apple Account**/TestFlight với App Store Connect IDs đã khai để xác minh real sandbox behavior, product approval/availability và subscription groups.
- Test `Product.products(for:)` trả bốn IDs đúng types và giá được localize; thiếu một ID không làm app tự bán lựa chọn khác.
- Test consumable mua nhiều lần, `finish()` sau khi entitlement grant bền vững, rồi cài lại app và đối chiếu credits qua backend ledger.
- Test non-consumable restore, currentEntitlements, app account X/A/B ownership và refund/revocation.
- Test auto-renew subscription tháng↔năm trong **một group**, trial eligibility, renewal, grace/billing retry và expiry.
- Test Ask to Buy/pending transaction; không grant từ `.pending`.
- Test App Store Server Notifications V2 bị duplicate/reorder, backend reconcile verified state.
- Test `appAccountToken` UUID đúng app account, không dùng một UUID khác ở mỗi lần bấm mua.
- Sandbox có gia tốc subscription renewal và thời điểm/cấu hình đặc biệt; không lấy giờ sandbox làm SLA production.

### 26.3. Ma trận bản build và môi trường

| Build/store source | Catalog environment | Purchase evidence | Được xem là tiền thật không? |
| --- | --- | --- | --- |
| Unit tests/fake adapter | Test fixture | Synthetic IDs/transactions | Không |
| Local StoreKit config | Xcode local testing | StoreKit test transactions | Không |
| Apple sandbox/TestFlight | App Store sandbox | Sandbox transactions | Không, theo cấu hình test |
| Play license tester/internal test | Play test setup | Play test purchases | Theo test/payment configuration; kiểm tra tester policy |
| Production App Store | Apple production | Real Apple transactions | Có, nếu user trả tiền |
| Production Google Play | Play production | Real Play purchases | Có, nếu user trả tiền |

**Không trộn sandbox/prod vào cùng một evidence dedup namespace.** Nếu client gửi signed transaction sandbox lên production backend, hãy validate `environment`/bundle/product và route sang test verifier đúng hoặc từ chối theo policy. Không hardcode secret Apple/Google trong code mẫu hoặc app.

## 27. Ma trận 45 ca kiểm thử danh mục, mua và khôi phục đa cửa hàng

Mỗi ca **độc lập**, trừ khi chỉ rõ cùng một timeline. Fixture PocketLab: `credits_20` cấp **20 lượt**, `offline_toolkit` mở quyền lâu dài, `pro_access` có monthly/yearly. Play: `pocketlab.pro` + base plans `month-auto`/`year-auto`; Apple: `...pro.month`/`...pro.year` trong cùng group. A/B là hai **app accounts khác nhau** trên cùng thiết bị; store accounts có thể trùng nhưng không tự cấp quyền cho B. Giá, trial và ngày hết hạn ở các ca do test store cung cấp, **không phải số tiền/kỳ hạn thực tế đã thu**.

| ID | Điều kiện / thao tác độc lập | Kỳ vọng |
| --- | --- | --- |
| PC-01 | Query `credits_20` Google Play | `INAPP` product ID `pocketlab.credits20` |
| PC-02 | Query `offline_toolkit` Google Play | `INAPP` nhưng **non-consumable grant**, không consume |
| PC-03 | Query `pro_access` Google Play | `SUBS` product ID `pocketlab.pro` |
| PC-04 | Play monthly và yearly | **Cùng** productId, khác `basePlanId` |
| PC-05 | Play annual option chỉ có offer không eligible | Không hiển thị trial/không launch offer đã thiếu |
| PC-06 | Play `getOneTimePurchaseOfferDetailsList()` có buy và rent | Chọn **buy** cho permanent unlock; không lấy nhầm rent |
| PC-07 | Code cũ `querySkuDetailsAsync` gặp multi-option mới | Nhận diện cần migrate PBL8+; không giả đủ eligible offers |
| PC-08 | Query Apple `credits_20` | StoreKit `.consumable`, ID Apple riêng |
| PC-09 | Query Apple `offline_toolkit` | StoreKit `.nonConsumable`, ID Apple riêng |
| PC-10 | Query Apple Pro tháng | `.autoRenewable` ID `...pro.month` |
| PC-11 | Query Apple Pro năm | `.autoRenewable` ID `...pro.year` |
| PC-12 | Apple Pro tháng và năm | Khác product IDs, **cùng subscription group** |
| PC-13 | Apple Pro cùng benefits khác duration | Có thể cùng level trong group; xét conversion contract |
| PC-14 | Apple Pro bị tạo hai groups riêng | Test catalog/review phát hiện nguy cơ hai subscriptions song song |
| PC-15 | Apple `.nonRenewable` 30 ngày | App phải tính expiry, không xem currentEntitlements = vĩnh viễn |
| PC-16 | Catalog Play Pro yearly thiếu basePlanId | Validation reject, không mua monthly thay thế |
| PC-17 | Catalog Apple credits gán type `INAPP` | Validation mismatch; không coi đó là StoreKit type |
| PC-18 | Hai dòng cùng sku/store/plan nhưng khác target | Resolver Ambiguous; fail-fast |
| PC-19 | App chọn SKU không được catalog định nghĩa | NotFound; không build ID bằng string concatenation |
| PC-20 | Store trả thiếu ProductDetails hoặc Product | Disable nút tương ứng, không hiện giá giả |
| PC-21 | Storefront VN/US có giá khác | Dùng store localized display price, không convert cứng |
| PC-22 | Discount chỉ eligible cho tester A | Không hứa B được cùng giá/offer |
| PC-23 | Người dùng đổi A→B giữa paywall và purchase callback | Receipt bind đúng owner/epoch, không grant B tự động |
| PC-24 | Play `PENDING` vì thanh toán chưa hoàn tất | Chưa grant credits/Pro |
| PC-25 | Apple `.pending` (Ask to Buy) | Chưa grant, nghe transaction update |
| PC-26 | Play credits purchase T1 được verify | Grant +20 **một lần** cho owner hợp lệ |
| PC-27 | Play callback T1 lặp hai lần | Credit ledger vẫn chỉ +20 |
| PC-28 | Play tiêu thụ T1 trên store sau grant | Product có thể mua tiếp; **không** trừ số dư app |
| PC-29 | User dùng 1 credit với operationId `use-1` gửi lại | Ledger -1 đúng một lần |
| PC-30 | Play offline toolkit bị consume nhầm | Test FAIL; chỉ acknowledge, giữ quyền sở hữu |
| PC-31 | Play initial subscription chưa acknowledge | Backend phải xử lý đúng hạn theo store policy |
| PC-32 | Play subscription renewal sau initial ack | Update state/expiry, không ack như mua mới |
| PC-33 | Apple verified transaction TX1 đã cấp quyền và finish | Callback lại TX1 không grant lần hai |
| PC-34 | Apple non-consumable được restore | Grant/check owner khi verified, không mua lại ngay |
| PC-35 | Apple consumable đã finish, user reinstall | Khôi phục balance từ backend ledger, không tự +20 từ currentEntitlements |
| PC-36 | A mua Play Pro, đăng nhập A trên iOS | Backend có thể cung cấp cross-platform entitlement theo policy, không là StoreKit restore |
| PC-37 | B login với cùng Apple/Google store account của A | Không auto chuyển credits/offline/Pro sang B |
| PC-38 | Provider refund permanent unlock | Reconcile, revoke theo rules; không xóa file user vô cớ |
| PC-39 | Provider refund consumable đã tiêu một phần | Compensating ledger và policy balance âm/dispute |
| PC-40 | Subscription user tắt auto-renew nhưng paid period còn | Giữ Pro đến expiry hợp lệ, không revoke tức thì |
| PC-41 | Subscription grace period được store công nhận | Giữ quyền theo grace contract, theo dõi thay đổi |
| PC-42 | Subscription account hold/expired | Thu hồi Pro theo verified store state, không dựa cache |
| PC-43 | Google RTDN/App Store notification lặp hoặc đến sai thứ tự | Idempotent và query authoritative current state |
| PC-44 | Sandbox transaction gửi nhầm production verifier | Kiểm tra environment/app namespace, không grant prod |
| PC-45 | TalkBack/VoiceOver, Pro tháng/năm/trial, một item không available | Paywall thông báo rõ kỳ hạn/giá/lỗi, không tự mua sai SKU |

### 27.1. Lưu bằng chứng gì để kết luận PASS?

- App package/bundle ID, Android Play Billing version, iOS StoreKit/SDK, store config và vùng.
- `catalogVersion`, canonical SKU/variantKey, `storeProductId`, `basePlanId`, `targetType` hoặc Apple product type/group; **không log raw purchaseToken/JWS**.
- Store metadata có/không, pricing/offer eligibility snapshot đã redact, product-level unfetched status.
- Purchase state `PENDING/PURCHASED/verified/unverified` và backend verification outcome.
- Account A/B, tenant/test account opaque, app account epoch khi purchase được tạo và khi callback tới.
- Backend uniqueness key của evidence (hash/opaque), grant count, credit ledger deltas, current balance.
- Consume/acknowledge/finish outcome và retry behavior khi mạng mất.
- Subscription state, expiry/renewal source, store notification dedup, refund/revoke.
- Accessibility screen labels, vùng và language để bảo đảm giá/kỳ hạn không mập mờ.
- Kết quả **PASS / FAIL / BLOCKED / NOT_APPLICABLE** kèm bằng chứng. Nếu môi trường chưa bật product/không có tester đủ điều kiện offer, ghi BLOCKED thay vì tự nhận PASS.

### 27.2. Test pairwise, không chỉ “happy path”

Cần tối thiểu kết hợp: **hai platform × ba entitlement types × logged-in A/B × store returns success/pending/unavailable × online/offline**. Không cần thực hiện tổ hợp đầy đủ 2×3×2×3×2=72 nếu tập device/time hạn chế; có thể **pairwise** cho logic cơ bản rồi chọn riêng các ca có rủi ro cao (consume double, account B takeover, expired subscription, catalog mismatch). Không lấy một kết quả StoreKit simulator để khẳng định Play license tester cũng thành công.

## 28. Bài thực hành: thiết kế catalog PocketLab cho Android và iOS

### 28.1. Bộ dữ liệu của bài

**PocketLab** bán nội dung/tính năng số trong app, không bán hàng hóa vật lý.

| SKU | Giá trị nghiệp vụ | Quyền lợi |
| --- | --- | --- |
| `credits_20` | Mỗi purchase hợp lệ cộng đúng **20 lượt** | Có thể mua nhiều lần; dùng một lượt thì ledger ghi `-1` |
| `offline_toolkit` | Mở khóa bộ công cụ ngoại tuyến | Non-consumable, giữ quyền theo store/policy trừ refund/revoke |
| `pro_access` | Truy cập Pro cloud sync/thư viện trong kỳ còn hiệu lực | Auto-renewable, lựa chọn tháng hoặc năm |

**Cấu hình Google Play giả định:**
- Android package: `com.example.pocketlab`.
- `credits_20` → `INAPP` `pocketlab.credits20`, buy purchase option.
- `offline_toolkit` → `INAPP` `pocketlab.offline_toolkit`, buy purchase option, **không consume**.
- `pro_access` → `SUBS` `pocketlab.pro`, base plans `month-auto` và `year-auto`.
- Offer `new-user-trial` giả định chỉ tồn tại dưới `month-auto` **khi store báo user đủ điều kiện**, không là SKU mới.
- Không bán rent/prepaid trong MVP; nếu thêm cần mở rộng model.

**Cấu hình Apple giả định:**
- iOS bundle: `com.example.pocketlab`.
- `credits_20` → `.consumable` `com.example.pocketlab.credits20`.
- `offline_toolkit` → `.nonConsumable` `com.example.pocketlab.offline_toolkit`.
- Pro tháng → `.autoRenewable` `com.example.pocketlab.pro.month`.
- Pro năm → `.autoRenewable` `com.example.pocketlab.pro.year`.
- Hai Pro products cùng subscription group `pocketlab_pro`, cùng service level theo design; **giá do StoreKit trả về**.

**Account và giao dịch giả định:**
- A dùng app account `acct-A`; B dùng `acct-B` trên cùng thiết bị.
- A có một Apple Account và/hoặc Google Play account X; hai store accounts không tự bằng app account.
- Giao dịch mua credits đầu tiên: `purchase-01`, evidence `T1/TX1`.
- Nếu có giao dịch credits thứ hai độc lập: `purchase-02`, evidence `T2/TX2`.
- Giao dịch có thể gửi nhiều callbacks; same evidence phải **grant một lần**.
- Mọi lần sử dụng credits có operation ID độc lập; server ledger là nguồn sự thật cho số dư.
- Định danh, thời điểm, tài khoản, store IDs chỉ dùng trong bài, **không là giao dịch thật**.

### 28.2. Hai mươi nhánh tình huống độc lập

Mỗi nhánh sau có **dữ kiện của riêng nó**; không ghép thành một chuỗi duy nhất trừ nhánh explicitly ghi các bước.

| Nhánh | Đầu vào giả định | Cần quyết định |
| --- | --- | --- |
| **P01 — Loại** | Mua 20 lượt phân tích | Consumable hay non-consumable? |
| **P02 — One-time** | Mua offline toolkit vĩnh viễn | Loại Play/Apple và consume/ack ra sao? |
| **P03 — Pro Play tháng** | User chọn monthly | Product ID/basePlanId nào? |
| **P04 — Pro Play năm** | User chọn yearly | Product ID/basePlanId nào? |
| **P05 — Pro Apple tháng** | User chọn monthly | StoreKit Product.id nào? |
| **P06 — Pro Apple năm** | User chọn yearly | StoreKit Product.id nào? |
| **P07 — Group** | Pro tháng/năm cùng quyền | Apple group/level nên thế nào? |
| **P08 — Offer** | Play month trial chỉ eligible cho A | B có được tự dùng offer token của A không? |
| **P09 — Missing** | Play year-auto không returned | App có được tự mua month-auto không? |
| **P10 — Retry grant** | Same purchase evidence T1 callback 3 lần, A chưa dùng credits | Balance là bao nhiêu? |
| **P11 — Ledger** | A bắt đầu 0, purchase-01 +20, dùng 3 lượt bằng operation khác nhau, purchase-02 +20 | Balance là bao nhiêu? |
| **P12 — Duplicate use** | Operation `use-1` trừ một lượt, request retry 2 lần | Tổng trừ mấy lượt? |
| **P13 — Pending** | Google PENDING hoặc Apple .pending | Có grant ngay không? |
| **P14 — Account switch** | A mua offline toolkit, B login cùng device | Có cấp quyền offline cho B không? |
| **P15 — Store same, app different** | A mua Pro, B dùng cùng Apple Account | Có tự cấp Pro B không? |
| **P16 — Cross-platform** | A mua Pro trên Play, login A trên iOS | Restore StoreKit hay backend entitlement? |
| **P17 — Renewal** | A hủy tự gia hạn, paid period chưa hết | Có tắt Pro tức thì không? |
| **P18 — Non-renewing** | Quyền xem khóa 30 ngày không tự gia hạn | `.nonRenewable` Apple có giống Play auto-renew base plan không? |
| **P19 — Refund** | A được refund credits đã dùng 6 lượt | Backend xử lý ledger/entitlement ra sao? |
| **P20 — Availability** | Product chưa approved/available ở region B | UI hiển thị và xử lý thế nào? |

### 28.3. Nhiệm vụ người học

1. Tạo bảng `catalog_products` với **ba canonical SKUs** và ba entitlement kinds.
2. Vẽ schema `store_variants` cho **tám variants** theo bảng ở mục 12.1; kiểm tra Play tháng/năm cùng product ID.
3. Giải thích bằng một câu vì sao **hai Play INAPP products** không có cùng consume semantics.
4. Khai báo `month-auto` và `year-auto` trên Play và hai Apple auto-renewable IDs trong cùng group; nêu nơi cấu hình offer.
5. Viết API catalog JSON hoặc Kotlin data class như mục 13/14, có variant status, environment, planKey và store locator.
6. Dùng `selectVariant` cho Pro năm trên Play và Apple; nếu returns 0 hoặc 2 bản ghi, phải trả gì?
7. Thiết kế paywall hiển thị đúng quyền lợi, giá/kỳ hạn từ store, trial chỉ khi eligible và đường restore/manage subscription.
8. Viết Kotlin `queryProductDetailsAsync`, lọc `year-auto`, phân biệt `oneTimePurchaseOfferDetailsList` với `subscriptionOfferDetails`.
9. Viết Swift `Product.products(for:)` và so returned `Product.type`/`Product.id` với catalog.
10. Nêu cách capture account ID/obfuscatedAccountId (Play) và appAccountToken UUID (Apple), không dùng secret trên client.
11. Lập transaction server: verify evidence, check owner, idempotent grant và consume/acknowledge/finish.
12. Với P10–P12, tính số dư và chỉ rõ khoá chống duplicate purchase/use.
13. Với P14/P15, thiết kế guard A/B và chính sách claim/restore có conflict rõ.
14. Với P16, phân biệt store restore với cross-platform backend account entitlement.
15. Với P17/P18, mô tả vòng đời hủy gia hạn và non-renewing subscription.
16. Với P19, đề xuất compensating ledger entry khi refund sau khi dùng hết/một phần.
17. Chọn ít nhất **20 ca PC-01…PC-45** làm test plan có SDK/storefront/locale, setup, expected, evidence, PASS/FAIL/BLOCKED.
18. Lập bảng release check khi thêm một `credits_50` mới mà không sửa hoặc tái sử dụng `credits_20`.
19. Liệt kê năm tình huống product query fail mà **không** nên hiển thị giá hardcode.
20. Giải thích vì sao mua subscription tháng không đồng nghĩa cộng đúng 30 ngày và vì sao Apple credits mua qua IAP không được tự hết hạn.

### 28.4. Hướng tự đối chiếu (tách khỏi đề)

| Nhánh | Đáp án định hướng |
| --- | --- |
| P01 | Consumable: +20 vào ledger mỗi verified transaction, có thể mua lại |
| P02 | Play `INAPP` non-consumable **ack**; Apple `.nonConsumable`, không consume |
| P03 | Play `pocketlab.pro` + `month-auto` |
| P04 | Play `pocketlab.pro` + `year-auto` |
| P05 | Apple `com.example.pocketlab.pro.month` |
| P06 | Apple `com.example.pocketlab.pro.year` |
| P07 | Cùng subscription group, có thể cùng level vì cùng quyền |
| P08 | Không; chỉ chọn offer token user/SDK báo eligible hiện tại |
| P09 | Không được silent fallback; cho user chọn gói hợp lệ khác sau khi hiện điều khoản |
| P10 | **20 credits**, không phải 60; T1 chỉ một grant |
| P11 | **37 credits** = 0 + 20 − 3 + 20 |
| P12 | **1 lượt trừ**, nhờ `operation_id` idempotent |
| P13 | Không, đợi hoàn tất/verify |
| P14 | Không; app owner binding của A không tự sang B |
| P15 | Không; store account chưa quyết định owner app account |
| P16 | Backend entitlement của A nếu policy cho phép, **không là StoreKit restore Play purchase** |
| P17 | Thường giữ Pro đến verified expiry nếu paid period còn |
| P18 | Không; Apple non-renewing app quản kỳ hạn, Play prepaid/rent có contract riêng |
| P19 | Refund/revoke chính xác evidence, bù ledger và áp policy số dư, không grant trùng |
| P20 | Disabled/unavailable/try again; không hardcode price hoặc tự chuyển SKU |

**Tiêu chí đạt:** có **3 SKU nghiệp vụ, 8 store variants, 2 Play base plans và 2 Apple subscription product IDs** cho Pro; phân biệt consume vs ack vs finish; server account binding/idempotency chính xác; số dư và kỳ thuê bao không bị sửa từ dữ liệu client tự khai.

## 29. Sai lầm phổ biến và checklist phát hành

### 29.1. Ba mươi lỗi thiết kế hay gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Product ID cửa hàng chính là quyền lợi | Khó đa nền tảng, dễ sai plan | Canonical SKU + entitlement riêng |
| Dùng cùng một product ID bắt buộc cho hai cửa hàng | Không chịu khác biệt model | Mapping explicit theo store |
| Google `INAPP` nghĩa luôn consumable | Consume nhầm lifetime unlock | Entitlement kind quyết định flow |
| Google non-consumable vẫn gọi consume | User có thể mua lại/restore sai | Acknowledge, không consume |
| Google consumable không consume sau grant | Không thể mua tiếp theo logic store | Consume sau verify+grant |
| Google Pro năm và tháng phân biệt chỉ giá | Chọn nhầm kỳ | BasePlanId/offer đúng |
| Apple monthly/yearly là một Product.id | Không chọn đúng product | Hai Apple products cùng group |
| Apple Pro tháng/năm vào hai group tùy tiện | Hai subscription song song | Cấu hình group/level phù hợp |
| Apple credits đã finish nằm trong currentEntitlements | Restore số dư sai | Backend ledger |
| Apple non-renewing có transaction là active mãi | Không hết hạn đúng | App/server expiry |
| Dùng `offerToken` làm primary key catalog | Token thay theo eligibility/session | Offer ID/base plan mapping |
| Cố mua offer `first()` không match plan | User chọn năm, bị mua tháng | Match SKU+plan+eligible offer |
| Store trả thiếu ID thì tự tính giá | Giá sai, sai điều khoản | Disable và retry |
| Dùng tỷ giá để tính display price | Chênh tiền với store UI | Store localized price |
| Dùng product ID cũ cho quyền lợi mới | Restore/conflict | Product mới + migration |
| Trả success khi billing UI chỉ vừa mở | Chưa mua | Verify purchase evidence |
| `PENDING` cũng cấp quyền | Gian lận/lỗi accounting | Chỉ grant khi PURCHASED/verified |
| Callback lặp cộng credits hai lần | Double credit | Unique evidence ledger |
| User dùng một credit request retry trừ 2 lần | Mất số dư | Unique use operation |
| Gửi purchaseToken raw lên analytics | Lộ dữ liệu giao dịch | Encrypted backend, redacted logs |
| Dùng Google `orderId` làm khóa dedup duy nhất | Có purchase không có orderId | purchaseToken / store evidence |
| A mua, B active lúc callback → grant B | Trộn account/chiếm quyền | Capture owner + authenticated bind |
| Store account = app account | Restore sai người | Explicit claim/owner policy |
| Restore Apple để tìm Google Play purchase | Không có cơ sở | Backend cross-platform mapping |
| Tự cộng 30 ngày cho subscription month | Sai calendar/store | Verified expiry |
| Hủy auto-renew = mất quyền ngay | Tước quyền đã trả tiền | Giữ đến expiry hợp lệ |
| Chỉ nghe client callback, bỏ RTDN/ASN | Mất renew/refund khi app đóng | Server notifications + verify |
| Apple IAP credits hết hạn sau 30 ngày | Có thể vi phạm App Review | Non-expiring purchased credits |
| Mua digital goods qua WebView bên ngoài bất kể vùng | Có thể vi phạm store policy | Review chính sách/exception từng region |
| Unit tests xanh ⇒ đã thanh toán được | Chưa cấu hình Console/Sandbox | Device + store integration tests |

### 29.2. Checklist catalog và kỹ thuật

- [ ] Ba loại quyền lợi được định nghĩa bằng **business SKU** rõ ràng, có owner/account scope.
- [ ] Phân biệt Play `INAPP`/`SUBS` và StoreKit `.consumable`/`.nonConsumable`/`.autoRenewable`/`.nonRenewable`.
- [ ] Play INAPP có rule consumable hay permanent riêng; không consume mọi INAPP.
- [ ] Đã xác nhận sản phẩm one-time mới của Play dùng buy/rent/options/offers nếu có, Billing Library version phù hợp.
- [ ] Play Pro có product ID và basePlanId month/year đúng, offer tokens chỉ lấy từ eligible ProductDetails.
- [ ] Apple Pro tháng/năm là hai product IDs đúng App Store Connect subscription group/levels.
- [ ] Canonical SKU không chứa giá/trial/customer PII, không suy entitlement từ string ID.
- [ ] Store ID chính xác theo package/bundle, environment, platform, catalog version.
- [ ] Product IDs/offer configuration đã được review trước phát hành và có rollback/retirement plan.
- [ ] App trả về trạng thái thiếu/unfetched product đúng, không show giá tự viết.
- [ ] Prices, duration, introductory phases và terms từ store; UX accessible và localizable.
- [ ] Có đường restore non-consumable/subscription và manage/cancel subscription theo store.
- [ ] Android `queryProductDetailsAsync` với correct ProductType, Play Billing Client lifecycle và version.
- [ ] Apple `Product.products(for:)` trả đúng ID/type, phân biệt missing/disabled products.
- [ ] Backend verify Play purchaseToken hoặc Apple JWS qua trusted source trước grant.
- [ ] Chỉ `PURCHASED`/verified/eligible mới grant; pending/cancel/unverified không grant.
- [ ] Purchase grant và debit credits đều idempotent theo evidence/operation ID.
- [ ] Play tiêu hao/acknowledge đúng loại và thời hạn; StoreKit `finish()` sau durable grant.
- [ ] Apple purchased credits không tự hết hạn theo thời gian; ledger hỗ trợ nhiều thiết bị nếu sản phẩm cần.
- [ ] Non-consumable/permanent unlock có restore/revocation rule rõ.
- [ ] Subscription expiry/grace/account hold/upgrade/downgrade/refund dùng verified store data, không Boolean cache.
- [ ] Google RTDN và Apple Server Notifications V2 được xử lý idempotent, verify current truth.
- [ ] Account A/B và store account khác nhau có ownership/restore policy; không tự transfer.
- [ ] Sandbox, test, production không trộn evidence/price/config hoặc provider credentials.
- [ ] Không hardcode Apple/Google private keys, API server secret vào client.
- [ ] Có test JUnit/XCTest cho SKU mapping và integration tests cho store/account/ledger.
- [ ] Có Play license tester và Apple StoreKit local/Sandbox/TestFlight đúng scope.
- [ ] Đã test language/region/price/trial eligibility/unfetched items và accessibility.
- [ ] Bản release review kiểm tra Apple/Google Payments policy theo ngày, storefront và chương trình.
- [ ] Giữ quyền đã mua khi retire product; không xóa bản ghi quá khứ tùy tiện.

### 29.3. Các chỉ số quan sát có ích, không thu thập dư dữ liệu

- **Catalog query success rate** theo `store/SDK/variantKey`, không theo Apple/Google account ID.
- **Unfetched/missing products** theo app version, region và loại lỗi đã làm mờ định danh.
- **Paywall selection → native purchase UI launched → purchase verified → entitlement granted**, phân biệt từng bước.
- **Grant dedup count**, **credit ledger reconciliation**, **ack/consume/finish delay**.
- **Subscription lifecycle reconciliation latency**, **refund/revoke race**, **ownership conflicts A/B**.
- **Support restore failure rate** và người dùng bị stuck sau pending/unavailable.
- **Localized price mismatch/offer eligibility mismatch** theo store config/version, không tự log token hay receipt.
- **Giới hạn retention** và role access cho mọi telemetry; không ghi raw purchaseToken/JWS, card details hoặc personal financial identifiers.

## 30. Nguồn chính thức, ôn tập và kết luận

### 30.1. Google Play — catalog, Billing Library và entitlement

- [Manage your product catalog](https://developer.android.com/google/play/billing/manage-catalog): one-time products, subscriptions, base plans/offers.
- [One-time products](https://developer.android.com/google/play/billing/one-time-products): consumable/non-consumable và một lần thanh toán.
- [Multiple purchase options and offers for one-time products](https://developer.android.com/google/play/billing/one-time-product-multi-purchase-options-offers): buy/rent, discount, offer token, `getOneTimePurchaseOfferDetailsList()`.
- [About subscriptions](https://developer.android.com/google/play/billing/subscriptions): product/base plans/offers, prepaid, subscription options.
- [Subscription lifecycle](https://developer.android.com/google/play/billing/lifecycle/subscriptions): renewals, grace, hold, cancel, RTDN và `purchases.subscriptionsv2.get`.
- [Integrate the Google Play Billing Library](https://developer.android.com/google/play/billing/integrate): `queryProductDetailsAsync`, purchases, consume, acknowledge, pending.
- [Google Play Billing release notes](https://developer.android.com/google/play/billing/release-notes): PBL8+ callback signature/unfetched products và phiên bản API.
- [QueryProductDetailsResult](https://developer.android.com/reference/com/android/billingclient/api/QueryProductDetailsResult): `productDetailsList` và `unfetchedProductList`.
- [Security and fraud prevention](https://developer.android.com/google/play/billing/security): verify purchaseToken, obfuscated identifiers, backend grants.
- [Server backend and Real-time developer notifications](https://developer.android.com/google/play/billing/backend): event lifecycle và verification server.
- [One-time purchase lifecycle](https://developer.android.com/google/play/billing/lifecycle/one-time): grant/consume/acknowledge, pending state.
- [Google Play Payments Policy](https://support.google.com/googleplay/android-developer/answer/9858738): digital goods, physical goods, khu vực và alternative billing.

### 30.2. Apple — product types, subscriptions và StoreKit 2

- [StoreKit Product types](https://developer.apple.com/documentation/storekit/product/producttype): `consumable`, `nonConsumable`, `autoRenewable`, `nonRenewable`.
- [Get started with Apple In-App Purchase using StoreKit views](https://developer.apple.com/documentation/storekit/getting-started-with-in-app-purchases-using-storekit-views): product IDs, sample paywall, StoreKit Testing.
- [StoreKit Product](https://developer.apple.com/documentation/storekit/product): `Product.products(for:)`, `displayPrice`, type và eligible offers.
- [Transaction](https://developer.apple.com/documentation/storekit/transaction): verified JWS, updates, finish và current entitlements.
- [Transaction.currentEntitlements](https://developer.apple.com/documentation/storekit/transaction/currententitlements): non-consumable/subscription, không có finished consumables.
- [PurchaseOption.appAccountToken](https://developer.apple.com/documentation/storekit/product/purchaseoption/appaccounttoken%28_%3A%29): UUID correlation của app account.
- [App Store Connect — In-App Purchase information](https://developer.apple.com/help/app-store-connect/reference/in-app-purchases-and-subscriptions/in-app-purchase-information/): Product ID, tính bất biến/metadata.
- [Create consumable or non-consumable In-App Purchases](https://developer.apple.com/help/app-store-connect/manage-in-app-purchases/create-consumable-or-non-consumable-in-app-purchases/): tạo product type và ID.
- [Auto-renewable subscription information](https://developer.apple.com/help/app-store-connect/reference/in-app-purchases-and-subscriptions/auto-renewable-subscription-information/): group, level, kỳ hạn, offer.
- [Apple Auto-renewable subscriptions](https://developer.apple.com/app-store/subscriptions/): subscription group, manage/cancel và trải nghiệm người dùng.
- [Handling subscriptions billing](https://developer.apple.com/documentation/storekit/handling-subscriptions-billing): thay đổi gói, hiệu lực và non-renewing.
- [App Store Server Notifications](https://developer.apple.com/documentation/appstoreservernotifications): sự kiện subscription/refund cập nhật backend.
- [App Review Guidelines, `3.1](https://developer.apple.com/app-store/review/guidelines/): IAP digital goods, purchased credits không hết hạn, subscription terms, các ngoại lệ theo vùng.
- [Apple In-App Purchase design guidance](https://developer.apple.com/design/human-interface-guidelines/apple-in-app-purchase): paywall, giá, quyền truy cập và UX.

### 30.3. Câu hỏi tự đánh giá

1. Vì sao `credits_20` và `offline_toolkit` đều là `INAPP` trên Play mà một sản phẩm phải consume, một sản phẩm không?
2. Với Play Pro tháng/năm, phần nào chung và phần nào khác: `productId`, `basePlanId`, `offerToken`?
3. Với Apple Pro tháng/năm, vì sao thường dùng hai product IDs trong cùng subscription group?
4. Apple `nonRenewable` có tự quản lý auto-renew/crossgrade như `autoRenewable` không?
5. Tại sao một discount offer không được thêm làm SKU entitlement mới nếu quyền lợi không đổi?
6. `ProductDetails`/`Product` từ store làm gì mà JSON catalog backend không thay được?
7. Nếu một product không available, có được tự hiện giá hôm qua rồi bắt user bấm mua không?
8. Một purchase token/transaction ID gửi lặp lại ba lần sẽ cộng bao nhiêu credits?
9. `consume` Play consumable có đồng nghĩa trừ một lượt mà người dùng đã dùng không?
10. `finish()` Apple có làm người dùng mất non-consumable đã mua không?
11. Store account X và app account B có mặc nhiên là cùng chủ quyền lợi của A không?
12. Hủy auto-renew có luôn nghĩa quyền Pro bị tắt tức thì không?
13. Vì sao subscription tháng không thể mặc định hết hạn sau đúng 30 ngày?
14. Finished Apple consumables có nằm trong `Transaction.currentEntitlements` không?
15. Ai có quyền quyết định khôi phục Pro đã mua ở Play trên iOS: StoreKit hay backend account entitlement?
16. Vì sao phải giữ product ID cũ khi retire for sale?
17. App dùng Apple/Google IDs làm tên chính của business SKU có bất lợi gì?
18. Một lần provider nhận receipt/notification có phải chứng minh đã hoàn tất grant cho user chưa?

**Gợi ý trả lời ngắn:** (1) cùng Play type, khác business consume/ack semantics; (2) cùng product, khác base plan/eligible offer token; (3) StoreKit group với product IDs riêng; (4) không; (5) offer thay giá/eligibility, không thay entitlement; (6) giá/eligibility/verified store object; (7) không; (8) chỉ +20; (9) không, debit app ledger riêng; (10) không; (11) không, cần account binding; (12) không, paid period có thể còn; (13) calendar/store time; (14) không; (15) backend sau store verification và chính sách; (16) restore/lịch sử; (17) khóa vào vendor/model và khó migrate; (18) không, cần verified evidence và durable grant.

**Kết luận:** catalog mua hàng đa nền tảng tốt bắt đầu bằng **canonical SKU và entitlement**, rồi ánh xạ có kiểm soát sang **Google Play `INAPP`/`SUBS`, purchase options/base plans/offers** và **Apple StoreKit product IDs/subscription groups**. Consumable cần ledger chống cộng trùng; non-consumable cần restore vững; subscription cần trạng thái và kỳ hạn được store xác nhận. **Giá hiển thị lấy từ store, giao dịch được backend xác minh và quyền lợi gắn đúng tài khoản** — kể cả khi A/B cùng dùng thiết bị hoặc người mua chuyển giữa Android và iOS. Thiết kế đúng các lớp này trước khi tích hợp nút “Mua” sẽ tránh phần lớn lỗi sai SKU, sai kỳ hạn, sai số dư và mất quyền sau khôi phục.

