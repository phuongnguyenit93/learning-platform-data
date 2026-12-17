# Khôi phục quyền mua sau cài lại hoặc đổi thiết bị và xử lý khác biệt giữa tài khoản ứng dụng với tài khoản cửa hàng

> **Chương:** Mua hàng và thuê bao  
> **Học phần:** `MOBILE_APPLICATION_DEVELOPMENT` — thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS; sử dụng SDK gốc, quản lý vòng đời và quyền truy cập, dữ liệu ngoại tuyến, công việc nền và đánh giá khi nào nên dùng giải pháp đa nền tảng.  
> **Phạm vi:** Khôi phục quyền truy cập sau cài lại/đổi máy, đối chiếu **Apple Account/Google Play account** với **tài khoản riêng của ứng dụng**, xử lý lỗi xác thực, hoàn tiền, gia hạn và quy tắc liên kết an toàn. Ví dụ, số tiền, mã tài khoản và thời điểm là dữ liệu học tập giả định.

## Mục tiêu học tập

Hoàn thành bài này, người học cần có khả năng:

1. Phân biệt **giao dịch do App Store/Google Play xác nhận**, **quyền hưởng sản phẩm (entitlement)**, **tài khoản ứng dụng** và **thiết bị**, không coi các đối tượng này là một.
2. Thiết kế quy trình tự khôi phục khi cài lại/mở trên thiết bị mới, biết lúc nào cần thao tác **Khôi phục giao dịch mua** và lúc nào cần **đăng nhập đúng tài khoản**.
3. Dùng **StoreKit 2 `Transaction.currentEntitlements`**, `Transaction.updates`, giao dịch `.verified` và `AppStore.sync()` đúng điều kiện, không gọi sync liên tục ở startup.
4. Dùng **Play Billing Library 9.x** `BillingClient.queryPurchasesAsync()` cho `INAPP` và `SUBS`, xác định `PURCHASED`/`PENDING`, xử lý `BillingResult` và kiểm tra trạng thái thuê bao qua backend.
5. Xây dựng backend đối chiếu **Apple transaction/original transaction ID** và **Google Play purchase token**, xác minh bằng API/định dạng chữ ký thích hợp, chống cấp quyền hai lần hoặc chuyển quyền trái phép.
6. Áp dụng định danh liên kết an toàn như **StoreKit `appAccountToken`** và **Google Play obfuscated account/profile ID**, hiểu đó là gợi ý tương quan chứ không phải xác thực danh tính thay cho backend.
7. Xử lý khi tài khoản app A/B khác với tài khoản cửa hàng X/Y, khi đổi máy cùng/chuyển hệ điều hành, khi mua bằng account cửa hàng dùng chung hoặc có Family Sharing.
8. Phân biệt **non-consumable, consumable, subscription tự gia hạn, non-renewing/prepaid**, hiểu vì sao không thể “khôi phục xu đã tiêu” như một quyền vĩnh viễn từ store query.
9. Phân biệt **subscription đang hiệu lực, hủy gia hạn nhưng chưa hết hạn, grace, account hold, pause, expired, refunded/revoked**, không khóa hoặc mở premium chỉ bằng một cờ UI.
10. Tạo UI rõ ràng cho *đã khôi phục*, *không tìm thấy giao dịch*, *đang kiểm tra*, *đã liên kết account khác*, *store account không khớp*, *cần mạng* và *không thể tự chuyển quyền*.
11. Thiết kế thử nghiệm sandbox/Play license testers, nhiều tài khoản và thiết bị, webhook/notification đến trễ, offline, hoàn tiền, quyền truy cập chéo.
12. Giải bài thực hành có số liệu, phân loại bằng chứng và quyết định entitlement theo policy, không coi nút Restore là một thao tác mua mới.

## 1. Tình huống mở đầu: đã trả tiền nhưng điện thoại mới báo chưa có Premium

Người dùng đã mua gói **Premium Tháng** qua **Google Play** trên Android cũ, sau đó cài ứng dụng trên Android mới. Trong ứng dụng, họ lại đăng nhập tài khoản **member-B**, dù giao dịch từng được liên kết với **member-A**. Google Play ở máy mới vẫn đăng nhập tài khoản cửa hàng **play-X** — tài khoản đã trả tiền.

Ứng dụng có thể **nhìn thấy giao dịch ở cửa hàng X**, nhưng backend của dịch vụ đã ràng buộc giao dịch đó với **member-A**. Nếu tự cấp Premium cho member-B chỉ vì Play trả về token, một giao dịch có thể bị sử dụng cho nhiều người hoặc làm lộ dữ liệu/đặc quyền A.

Tình huống tương tự trên iOS: người mua dùng **Apple Account store-X** nhưng lại đăng nhập ứng dụng bằng **member-B**, trong khi subscription đã được liên kết với **member-A**.

Các câu khẳng định sai thường gặp:

- “Đăng nhập đúng Apple ID/Google account thì chắc tự lấy được tất cả nội dung của tài khoản ứng dụng cũ.”
- “Thấy giao dịch đã mua là được cấp Premium cho người đang mở app, bất kể owner backend.”
- “Bấm Restore là mua lại một lần nữa.”
- “Xóa và cài lại app sẽ xóa quyền đã mua vĩnh viễn.”
- “Đã hủy gia hạn thì phải khóa Premium ngay lập tức.”
- “Một giao dịch trên iPhone chắc tự xuất hiện trong `queryPurchasesAsync()` ở Android.”
- “User nhấn Finish/acknowledge nên giao dịch được xác minh là hợp lệ.”

**Mục tiêu:** xác định *đã trả tiền cho sản phẩm nào*, *hiện còn quyền gì*, *quyền đó thuộc account app nào*, và *người dùng có thể khôi phục hợp lệ bằng con đường nào*.

## 2. Bốn lớp danh tính và hai nguồn sự thật

~~~mermaid
flowchart TD
    S["Store account\nApple Account / Google Play"] --> P["Store transaction\nApple transaction ID / Play purchase token"]
    P --> V["Backend verification\nStore server API + integrity checks"]
    A["App account\nmember-A hoặc member-B"] --> L["Ownership / claim policy\nEntitlement ledger"]
    V --> L
    L --> E["Server-authorized entitlement"]
    E --> C["Device client A/B\nPremium UI + offline cache"]
    D["Installation / device ID"] --> C
~~~

| Lớp | Ai sở hữu? | Định danh ví dụ | Điều **không** chứng minh |
|---|---|---|---|
| **Store account** | Apple/Google | Apple Account hoặc Google Play account | App account hiện đang đăng nhập |
| **Store transaction** | App Store/Google Play | `originalTransactionId`, `purchaseToken` | Owner backend của dịch vụ |
| **App account** | Dịch vụ của ứng dụng | `member-A`, `member-B` | Tự động là người đã thanh toán trên store |
| **Installation/device** | Thiết bị và app | Install ID, cache/keychain/Keystore | Ownership hoặc quyền mua hợp lệ |

**Store là nguồn sự thật về giao dịch và trạng thái tính phí trong phạm vi kênh bán. Backend entitlement ledger là nguồn sự thật về phân quyền truy cập theo app account**, được cập nhật dựa trên bằng chứng store và chính sách sản phẩm. Hai hệ thống phải đối chiếu, không tự tin mù quáng vào cache.

### Một người, nhiều danh tính là hợp lệ

Người dùng có thể đăng nhập ứng dụng bằng email công việc, mua subscription bằng Apple Account cá nhân, rồi dùng Google account khác để tải app. **Không nên bắt email hai hệ thống phải giống nhau**, không giả có API công khai trả địa chỉ email Apple Account/Google Play cho developer để so khớp.

## 3. Khôi phục (restore) không phải là mua mới

**Restore** là việc tìm lại bằng chứng về giao dịch/quyền đã mua và cập nhật entitlement tương ứng **mà không tạo giao dịch thanh toán mới**.

| Hành động | Mục đích | Có thể phát sinh thanh toán mới? |
|---|---|---|
| Đọc `Transaction.currentEntitlements` | Liệt kê entitlement StoreKit hiện hành | Không |
| Gọi `AppStore.sync()` khi user yêu cầu | Buộc StoreKit đồng bộ transaction/status | Không phải purchase flow |
| Gọi `queryPurchasesAsync` | Đọc giao dịch Play hiện đang sở hữu theo loại | Không |
| Gọi API backend `/entitlements/me` | Đọc quyền đã được backend xác nhận | Không |
| Bắt đầu `Product.purchase()` / `launchBillingFlow` | Khởi tạo giao dịch mua | **Có** |
| Google Play Subscription **RESTORE** management action | Quản lý/khôi phục subscription theo trường hợp Play hỗ trợ | Theo UI/contract của Play, không đồng nhất với restore inventory |
| Chuyển quyền từ member-A sang member-B | Thay đổi owner trong backend theo policy | Không nên gắn với purchase flow; cần xác minh/ủy quyền riêng |

**Tên nút Restore cần rõ nghĩa.** Người dùng bấm khôi phục nên được hệ thống cho biết đang tìm quyền đã mua, không bất ngờ thấy paywall hoặc purchase confirmation.

## 4. Quyền mua nào có thể tìm lại từ cửa hàng?

| Loại sản phẩm | Apple / StoreKit 2 | Google Play Billing | Quy tắc backend |
|---|---|---|---|
| Non-consumable (mở khóa vĩnh viễn) | Có trong `currentEntitlements` khi hợp lệ, không revoked | Mua một lần **chưa consume** thường nằm trong owned `INAPP` | Mở quyền theo ownership, tránh cấp trùng |
| Consumable (coin/credit) | **Không** nằm trong `currentEntitlements` sau khi được tiêu thụ/finish | Đã **consume** không còn trong `queryPurchasesAsync` | Số dư do **server ledger** lưu, có idempotency |
| Subscription auto-renew | Active/grace có entitlement; đọc renewal/status khi cần | Truy vấn `SUBS`, verify qua `subscriptionsv2.get` | Cho quyền theo trạng thái thực và expiry |
| Subscription non-renewing / prepaid | StoreKit có lịch sử/giao dịch nhưng app chịu trách nhiệm diễn giải thời hạn; Apple có các đặc thù loại sản phẩm | Prepaid plan theo Play lifecycle | Dựa vào contract sản phẩm, thời hạn và server |
| Canceled nhưng vẫn còn thời hạn | Có thể vẫn có quyền đến expiry | Thường vẫn có quyền đến expiry | **Không** khóa ngay nếu access vẫn hợp lệ |
| Revoked/refunded | Không còn trong current entitlements tương ứng | Voided/revoked phải cập nhật backend | Thu hồi đúng scope, xử lý nếu đã dùng benefit |

**Không lấy “không thấy item trong query” làm chứng minh tuyệt đối giao dịch chưa từng tồn tại.** Sản phẩm consumable đã consume, transaction ở cửa hàng khác, account khác, query lỗi, cài đặt store khác, expired/paused hoặc dữ liệu chưa đồng bộ đều có thể khiến query rỗng.

## 5. Những trường hợp cài lại và đổi thiết bị

| Người dùng làm gì | Tín hiệu nên kiểm tra | Cách ứng xử |
|---|---|---|
| Xóa app rồi cài lại trên cùng iPhone + cùng Apple Account | StoreKit current entitlements, backend | Tự đối chiếu; nút Restore là fallback do user gọi |
| Sang iPhone mới, cùng Apple Account | StoreKit entitlements, app login | Cấp lại quyền khi owner app hợp lệ |
| Android cũ → Android mới, cùng Play account | `queryPurchasesAsync` sau BillingClient ready, backend | Verify token và linked app account |
| Mua trên iOS, chuyển sang Android | Không kỳ vọng Play query chứa Apple transaction | Đăng nhập cùng app account; backend cross-platform policy |
| Mua trên Android, chuyển sang iOS | Không kỳ vọng StoreKit chứa Play purchase | Đăng nhập cùng app account; backend cross-platform policy |
| Cùng store account, khác app account | Store chứng minh purchase, backend chứng minh owner | Không âm thầm chuyển quyền |
| Cùng app account, khác store account | Backend có thể đã có entitlement từ purchase trước đó | Xem policy nền tảng và nguồn mua |
| App chưa login, store có giao dịch | Có transaction, **chưa có app account owner** | Chọn/login app account rồi claim an toàn |
| Offline khi cài lại | Store query/verify có thể chưa hoàn thành | Hiển thị chưa xác minh, retry phù hợp, không báo mất quyền vĩnh viễn |

**Đổi thiết bị không có nghĩa đổi owner.** Việc chuyển hệ điều hành thường là **cross-platform access qua tài khoản app/backend**, không phải Apple/Google chuyển hóa giao dịch của nhau.

## 6. Những trạng thái UI cần phân biệt

~~~text
CHECKING_STORE           Đang kiểm tra giao dịch tại cửa hàng
VERIFYING_SERVER         Đang xác minh quyền với dịch vụ
RESTORED                 Đã khôi phục quyền dùng
ALREADY_ACTIVE           Tài khoản này đã có quyền, không cần khôi phục
NO_STORE_PURCHASE_FOUND  Không tìm thấy giao dịch phù hợp ở cửa hàng đang dùng
PENDING_PAYMENT          Thanh toán chưa hoàn tất
STORE_ACCOUNT_MISMATCH   Có thể đang dùng tài khoản cửa hàng khác
OWNED_BY_OTHER_APP_USER  Giao dịch đã được liên kết với một tài khoản ứng dụng khác
NEEDS_APP_LOGIN          Cần đăng nhập vào tài khoản ứng dụng đã dùng
NEEDS_REVIEW             Cần bộ phận hỗ trợ/verify ownership
REVOKED_OR_EXPIRED       Quyền không còn hiệu lực theo xác nhận
NETWORK_UNAVAILABLE      Chưa thể xác minh lúc này
ERROR_RETRYABLE          Có lỗi tạm thời, giữ trạng thái quyền hiện có theo policy
~~~

**Mọi lời nhắn cần dựa trên bằng chứng.** Ví dụ store trả empty `queryPurchasesAsync()` không tự chứng minh đang dùng sai Google account; nói **“Không tìm thấy giao dịch trên tài khoản cửa hàng hiện dùng; hãy kiểm tra tài khoản mua trước đó”**, không quy chụp.

## 7. Quy trình restore end-to-end: thứ tự ưu tiên

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant App as Android/iOS app
    participant Store as App Store/Google Play
    participant API as Entitlement backend
    U->>App: Cài lại/đăng nhập member-A
    App->>API: GET /me/entitlements
    API-->>App: Server entitlement projection
    App->>Store: Query current owned transactions
    Store-->>App: Signed tx / purchase tokens
    App->>API: Verify/claim candidates (idempotent)
    API->>Store: Verify status, product, owner, expiry
    Store-->>API: Authoritative store response
    API->>API: Ownership check + ledger transaction
    alt Owner matches and valid
        API-->>App: Entitled + entitlement revision
        App-->>U: Đã khôi phục Premium
    else Owner differs
        API-->>App: Conflict / needs login or review
        App-->>U: Đã liên kết tài khoản ứng dụng khác
    else No valid purchase or unknown
        API-->>App: No eligible / retryable
        App-->>U: Không thấy giao dịch / thử lại
    end
~~~

### Luồng không nên có

~~~text
Store query trả một Purchase / Transaction
→ App lập tức đặt isPremium=true cho user hiện tại
→ Ghi backend owner=B, ghi đè owner=A
~~~

Điều này biến **nắm được bằng chứng purchase token** thành quyền chuyển sở hữu tài khoản; rủi ro gian lận và tranh chấp cao.

## 8. Backend entitlement ledger là nền tảng khôi phục xuyên thiết bị

Schema minh họa:

~~~text
PurchaseEvidence
  store              APPLE | GOOGLE
  environment        SANDBOX | PRODUCTION
  productId
  appleOriginalTxId?        // stable subscription lineage
  appleTransactionId?       // từng renewal/event
  googlePurchaseTokenHash?  // lookup token; raw token vault separately
  googleLinkedTokenHash?
  appAccountClaimToken?     // UUID/obfuscated ID, nếu có
  verifiedAt
  storeStatus
  expiresAt?
  revokedAt?

Entitlement
  appAccountId
  featureKey          PREMIUM
  sourcePurchaseKey   stable purchase lineage
  accessState         ACTIVE | GRACE | SUSPENDED | EXPIRED | REVOKED
  accessUntil?
  entitlementRevision
  ownerBoundAt
  lastVerifiedAt
  claimPolicyVersion
~~~

**Mẫu dữ liệu, không phải schema do store cung cấp.** Token Google là bí mật chứng minh purchase; giữ raw token trong kho có ACL/mã hóa để server gọi Google Developer API, dùng hash/HMAC ổn định để index/dedup; không log raw. Apple signed transactions cần bảo vệ dữ liệu, kiểm chữ ký/chain và package/bundle/environment.

### Ràng buộc tính duy nhất

- Một **Google purchase token** không được được gán entitlement độc lập cho hai app accounts, trừ business policy có mô hình family/seats hợp lệ riêng.
- Một **Apple original transaction lineage** (theo loại/subscription và quy tắc Family Sharing) không được tự gán sang nhiều app accounts chỉ do cùng Apple Account thấy nó.
- Renewals/replacements có thể sinh IDs/tokens mới; cần liên kết theo lineage chứ không tạo một subscription “đã mua thêm” cho mỗi renewal.
- Backend phải có unique constraints, transaction và kiểm tra concurrent claim, không chỉ boolean `isAlreadyClaimed` trước INSERT.

## 9. Entitlement projection, expiry và cache

`GET /me/entitlements` nên trả trạng thái có nguồn và thời hạn:

~~~json
{
  "appAccountId": "member-A",
  "feature": "PREMIUM",
  "access": "ACTIVE",
  "source": "GOOGLE",
  "plan": "premium_monthly",
  "verifiedAt": "2026-12-15T01:00:00Z",
  "accessUntil": "2027-01-15T00:00:00Z",
  "entitlementRevision": 41
}
~~~

**Fixture**: Đây là dữ liệu minh họa, không khẳng định gói thật có 31 ngày hoặc mọi subscription có expiration bằng một trường duy nhất. Backend phải dùng line items/renewal info và quy tắc truy cập của sản phẩm.

Không lưu `isPremium=true` vĩnh viễn trong SharedPreferences/UserDefaults và khôi phục khi cài mới mà không đối chiếu. **Cache** có thể giúp UX khi offline trong khoảng cho phép nhưng cần TTL, owner, product, last-verification, event generation và policy giới hạn rủi ro.

## 10. Mua hàng và quyền sử dụng khác nhau như thế nào?

| Tầng | Ai quyết định | Ví dụ |
|---|---|---|
| **Purchase intent** | Người dùng bấm mua | Chưa có giao dịch |
| **Store purchase completed** | Apple/Google xử lý thanh toán | Store phát verified transaction / PURCHASED |
| **Backend verified** | Server kiểm API/chữ ký, product/environment/ownership | Có bằng chứng có thể tin |
| **Entitlement active** | Business policy dựa evidence + owner | member-A được PREMIUM |
| **Client unlocked** | UI đọc backend/current valid projection | Hiện tính năng Premium |
| **Renewed / grace / canceled / expired** | Store lifecycle + backend policy | Quyền tiếp tục hoặc kết thúc |
| **Refund / revoke** | Store/server events | Thu hồi khi cần, không giữ quyền cũ |

**“Restore thành công” nên có nghĩa backend đã xác nhận quyền hợp lệ cho account phù hợp**, không chỉ query store trả HTTP OK hoặc cache đã có product ID.

## 11. StoreKit 2 và Google Play khác nhau ngay từ nguồn bằng chứng

- **Apple:** `Transaction.currentEntitlements` là sequence của transaction cho những entitlement StoreKit đang có; giao dịch hoàn tiền/revoke không xuất hiện trong đó; consumable không xuất hiện trong current entitlements; `AppStore.sync()` là hành động user-triggered ngoại lệ.
- **Google Play:** `BillingClient.queryPurchasesAsync` trả các owned purchases cho loại `INAPP` hoặc `SUBS` theo Play account được liên kết với dịch vụ trên thiết bị; đã consume không còn; subscriptions suspended/hold có semantics riêng và hỗ trợ query bằng tham số trên phiên bản phù hợp.
- **Cả hai:** backend phải kiểm purchase/lineage/status và account binding, lắng nghe cập nhật server-side bất kể người dùng có mở app hay không.
- **Cả hai:** bản cài mới và cache bị xóa không phải sự kiện revoke; đổi app account có thể khiến giao dịch không được sử dụng ngay dù store query vẫn thấy.

Các API thay đổi theo phiên bản. Tính đến **15/12/2026**, Google Play Billing Library có **9.2.1** (phát hành 08/12/2026); ví dụ sau ưu tiên đường API hiện đại. Trên Apple dùng StoreKit 2 và server APIs, không đề xuất API receipt verification cũ như đường duy nhất.

## 12. iOS: quy trình khôi phục chuẩn với StoreKit 2

Ở iOS 15+ (StoreKit 2), giao dịch từ App Store sẵn có cho ứng dụng sau khi cài mới và đăng nhập Apple Account phù hợp. Quy trình thường là:

1. User mở app và đăng nhập `member-A`.
2. App lấy `/me/entitlements` từ backend (nếu có mạng), hiển thị đang kiểm tra khi cần.
3. App duyệt `Transaction.currentEntitlements` và chỉ xử lý các `.verified`.
4. App gửi **bằng chứng signed transaction / identifiers** đến backend để đối chiếu với Store/App Store Server APIs.
5. Backend kiểm bundle ID, product ID, environment, expiry, revocation và owner/appAccountToken.
6. Nếu cùng owner và còn entitlement, trả active và UI hiển thị “Đã khôi phục”.
7. Nếu không thấy giao dịch nhưng user vẫn tin đã mua, cung cấp **Restore Purchases** chủ động gọi `AppStore.sync()`.
8. Lắng nghe `Transaction.updates` trong suốt lúc app đang hoạt động để xử lý renewals/revocations/purchases bên ngoài app.

**Không gọi `AppStore.sync()` tự động ở mỗi launch/onAppear**, vì có thể hiển thị prompt đăng nhập App Store khiến user bất ngờ. StoreKit đã chủ động đồng bộ thông tin cho các trường hợp thông thường.

## 13. Swift: duyệt giao dịch đang cho quyền

~~~swift
import Foundation
import StoreKit

struct PurchaseCandidate: Sendable {
    let transactionId: UInt64
    let originalTransactionId: UInt64
    let productId: String
    let appAccountToken: UUID?
    let signedTransaction: String
}

enum EntitlementScan {
    case candidates([PurchaseCandidate])
    case noCurrentEntitlement
    case unverifiedObserved
}

// Gửi result tới service backend thực trong project.
// Không cấp premium trong hàm này.
func scanAppleCurrentEntitlements() async -> EntitlementScan {
    var candidates: [PurchaseCandidate] = []
    var hadUnverified = false

    for await result in Transaction.currentEntitlements {
        switch result {
        case .verified(let tx):
            candidates.append(
                PurchaseCandidate(
                    transactionId: tx.id,
                    originalTransactionId: tx.originalID,
                    productId: tx.productID,
                    appAccountToken: tx.appAccountToken,
                    signedTransaction: tx.jwsRepresentation
                )
            )

        case .unverified:
            hadUnverified = true
        }
    }

    if !candidates.isEmpty {
        return .candidates(candidates)
    }
    return hadUnverified
        ? .unverifiedObserved
        : .noCurrentEntitlement
}
~~~

**Điều kiện:** `jwsRepresentation` là dạng signed JWS từ StoreKit 2; project thật phải xác minh server-side và đảm bảo API availability/Xcode hỗ trợ. `scanAppleCurrentEntitlements()` chỉ **thu thập candidate**, không viết `isPremium=true` vào DB. Nếu có nhiều sản phẩm, backend cần product mapping và subscription-group rules riêng. Khi có ít nhất một `.unverified` cùng các verified candidates, code ví dụ ưu tiên trả candidates và không xuất báo cáo unverified riêng — production nên trả cả hai tập kết quả để diagnostics.

### Vì sao không chỉ tin `.verified`?

`.verified` xác nhận StoreKit đã kiểm transaction trên thiết bị, nhưng **chưa** giải quyết việc transaction thuộc app account A hay B, quyền backend đã bị revoke vì fraud/dispute hay quota/mô hình licensing riêng của dịch vụ. StoreKit verification và backend authorization là **hai tầng khác nhau**.

## 14. Swift: nút Restore Purchases dùng `AppStore.sync()`

~~~swift
import StoreKit

enum RestoreActionResult {
    case foundCandidates([PurchaseCandidate])
    case noCurrentEntitlement
    case needsVerification
    case syncFailed
}

func restoreApplePurchasesOnUserTap() async
    -> RestoreActionResult {
    do {
        // Chỉ gọi trong tương tác rõ ràng của người dùng.
        try await AppStore.sync()
    } catch {
        return .syncFailed
    }

    switch await scanAppleCurrentEntitlements() {
    case .candidates(let values):
        // Sau đó gọi backend verify/claim.
        return .foundCandidates(values)
    case .noCurrentEntitlement:
        return .noCurrentEntitlement
    case .unverifiedObserved:
        return .needsVerification
    }
}
~~~

**Lời nhắn UI đúng:** “Đã đồng bộ giao dịch với App Store; đang xác minh quyền sử dụng.” Chỉ nói **“Đã khôi phục Premium”** khi backend đã xác minh đúng app account và trả entitlement hợp lệ. Nếu store không thấy giao dịch, giải thích khả năng Apple Account mua hàng khác, Family Sharing/product eligibility, canceled/expired/refunded hoặc giao dịch đang pending — không kết luận user nói sai.

### Cần nút Restore dù tự khôi phục được không?

**Có.** Apple khuyên có cơ chế cho người dùng chủ động restore. Trong sử dụng thông thường, app dùng `currentEntitlements`; nút Restore dành cho lúc user nhận thấy thiếu quyền, khởi tạo `sync()` có xác nhận credentials theo hệ thống. Điều này vừa đảm bảo UX tự động vừa tuân ý định người dùng.

## 15. Swift: lắng nghe transaction changes

~~~swift
import StoreKit

final class ApplePurchaseObserver {
    private var updateTask: Task<Void, Never>?

    func start(
        onVerifiedTransaction: @escaping @Sendable (
            Transaction
        ) async -> Bool
    ) {
        guard updateTask == nil else { return }

        updateTask = Task {
            for await result in Transaction.updates {
                if Task.isCancelled { return }

                guard case .verified(let tx) = result
                else {
                    // Unverified không được cấp quyền.
                    continue
                }

                // Chỉ finish khi policy fulfillment đã xử lý
                // theo cách chắc chắn và idempotent.
                let handled = await onVerifiedTransaction(tx)
                if handled {
                    await tx.finish()
                }
            }
        }
    }

    func stop() {
        updateTask?.cancel()
        updateTask = nil
    }
}
~~~

**Tích hợp:** tạo observer do app/DI owner giữ, bắt đầu sớm trong lifecycle, tránh tạo Task mới mỗi lần SwiftUI View vẽ. `onVerifiedTransaction` đại diện cho quá trình gửi JWS lên backend, kiểm ownership, persist entitlement hoặc xử lý terminal reject theo policy. Giá trị `Bool` là *“đã xử lý an toàn”*, **không mặc định đồng nghĩa cấp Premium**; với reject/fraud cần có refund/revoke handling riêng và quyết định `finish()` theo hướng dẫn StoreKit.

### Tình huống missed listener

Transaction có thể phát sinh khi app không chạy. Vì vậy lúc startup/foreground **còn phải đọc `currentEntitlements`**; listener chỉ bổ sung updates. Với consumables chưa được finish, tham khảo `Transaction.unfinished` và fulfillment ledger.

## 16. `transaction.id`, `originalID` và `appAccountToken` khác nhau

| Trường StoreKit 2 | Mục đích | Rủi ro nếu dùng sai |
|---|---|---|
| `transaction.id` | Nhận dạng một transaction event/purchase/renewal | Mỗi renewal bị tính là gói mua mới |
| `transaction.originalID` | Nhận dạng lineage giao dịch gốc, thường ổn định qua renewals | Nếu bỏ qua có thể không nối đúng history |
| `transaction.productID` | Product đã mua | Product ID không chứng minh ai mua |
| `transaction.appAccountToken` | UUID do app cung cấp để liên hệ tài khoản app | Có thể `nil`, không phải secret/password |
| `revocationDate`, `revocationReason` | Giao dịch bị thu hồi/refund theo Apple | Cấp quyền sau refund |
| `expirationDate`/renewal status | Thời hạn/lifecycle | Khóa ngay khi user tắt auto-renew |
| `ownershipType` | Mua trực tiếp/Family Shared theo khả năng API | Gắn quyền chia sẻ như purchase owner |
| `environment`/`appBundleID` | Sandbox/production và định danh app | Cấp quyền từ bundle/test không hợp lệ |

**Apple `originalID` có thể khác `id` ở restore/renewal**; backend không được dùng mỗi `transaction.id` để tính **số subscription đang active**. Ngược lại, dùng mỗi `originalID` để bỏ qua toàn bộ renewal/status updates cũng sai, vì entitlement có thể đổi hạn, trial, refund và revoke.

## 17. Gắn giao dịch Apple với tài khoản ứng dụng bằng `appAccountToken`

App có thể tạo một **UUID ổn định cho mỗi app account** (không phải email thô) rồi gửi qua `Product.PurchaseOption.appAccountToken(token)` khi purchase. Apple trả token đó trong transaction/renewal info để backend đối chiếu.

~~~swift
import Foundation
import StoreKit

func purchaseForAppAccount(
    product: Product,
    accountToken: UUID
) async throws -> Product.PurchaseResult {
    // CHỈ gọi theo lựa chọn mua mới của user,
    // không gọi từ nút Restore.
    try await product.purchase(
        options: [.appAccountToken(accountToken)]
    )
}
~~~

`accountToken` không nên đổi mỗi lần app khởi chạy, cũng không được đoán từ email bằng hash công khai. Backend tạo/map UUID ngẫu nhiên theo account, giữ mapping nội bộ có kiểm soát.

### `appAccountToken` có phải chứng cứ quyền sở hữu?

**Không độc lập.** Nó là **correlation hint từ lần bắt đầu mua**; cần xác minh signed transaction và lịch sử claim ở backend. Transaction mua ngoài ứng dụng hoặc giao dịch cũ có thể không có token. Apple có endpoint **Set App Account Token** cho các use case hợp lệ, nhưng **không nên dùng endpoint này để tự động chuyển một subscription đã ràng buộc sang account khác khi có tranh chấp**.

### Ví dụ conflict

~~~text
Apple currentEntitlement:
  originalID   = 70001
  productID    = premium_monthly
  appAccountToken → member-A

Người dùng đang đăng nhập member-B.
Kết luận:
  Có bằng chứng store về giao dịch Apple.
  Chưa có phép cấp quyền cho member-B.
  Hiển thị hướng đăng nhập member-A hoặc liên hệ hỗ trợ
  qua quy trình xác minh/chuyển owner hợp lệ.
~~~

Không hiển thị email/ID thật của member-A cho member-B nếu B không được xác thực là cùng chủ sở hữu.

## 18. App Store Server API và Notifications V2

Một ứng dụng có backend nên sử dụng server-side data để duy trì entitlement ngay cả khi người dùng không mở app:

- **App Store Server API**: tra transaction history, subscription status hoặc các endpoint hợp lệ theo quyền API.
- **App Store Server Notifications V2**: các thông báo lifecycle như DID_RENEW, EXPIRED, DID_FAIL_TO_RENEW, REFUND, REVOKE, GRACE_PERIOD_EXPIRED tùy subtype và cấu hình.
- **JWS verification**: xác minh chữ ký, certificate chain, bundle/application, environment, product, timestamp và transaction lineage; không tự tin payload chưa xác minh.
- **Idempotency**: notificationId/transactionId có thể đến lặp; status phải derived từ provider authoritative query/sequence, không phụ thuộc thứ tự nhận webhook.
- **Reconciliation**: định kỳ/quy trình vận hành đối chiếu backend với Apple vì notifications có thể đến trễ/thiếu, và account có thể thao tác qua App Store Settings.

**Notification server-side là tín hiệu cần xác minh**, không phải lý do đơn thuần cho UI bật/tắt Premium. Một DID_CHANGE_RENEWAL_STATUS có thể chỉ báo user tắt auto-renew mà **quyền truy cập vẫn còn đến expiry**.

## 19. iOS Family Sharing và quyền mua được chia sẻ

Apple có thể cho phép **Family Sharing** đối với non-consumables/auto-renewable subscriptions khi developer bật và sản phẩm đủ điều kiện.

- Người được chia sẻ có thể thấy entitlement ở StoreKit theo khả năng hỗ trợ mà không phải purchaser gốc.
- `ownershipType` giúp phân biệt purchased và familyShared theo API.
- Purchaser có thể dừng chia sẻ, rời gia đình hoặc revoke; access của thành viên thay đổi.
- **Không ép family member vào tài khoản app của người mua**, vì đó là hai người khác nhau và có quyền riêng tư riêng.
- Entitlement được chia sẻ có thể hợp lệ **cho thành viên cụ thể** nhưng không đồng nghĩa backend có thể chuyển subscription lineage của purchaser sang member đó.
- Xử lý share-entitlement như **grant có nguồn chia sẻ**, gắn với app account của người được chia sẻ và lifecycle; không coi là owner trực tiếp của purchase.

**Quy tắc xử lý:** backend xác minh nguồn/ownership type, cấp quyền theo chính sách hỗ trợ Family Sharing và thu hồi khi evidence sharing không còn hợp lệ. Nếu app không hỗ trợ Family Sharing hoặc product không bật tính năng, không tự bịa quyền chia sẻ.

## 20. iOS consumables và non-renewing subscription không tự restore như auto-renew

`currentEntitlements` **không gồm consumables đã tiêu**. Nếu user mua 100 credits, xóa app rồi cài lại:

- Apple không cung cấp “số credit đã dùng còn bao nhiêu” qua `currentEntitlements`.
- Server phải có **idempotent credit ledger**: purchase tx credited một lần, debit theo lượt sử dụng, balance hiện hành.
- Khôi phục là **đăng nhập app account và đọc server ledger**, không tạo thêm 100 credit từ mỗi lần quét transaction history.
- Với consumable còn unfinished, xử lý fulfillment pending và `.finish()` theo contract, tránh cộng credit trùng khi app crash.
- Non-renewing subscription đòi ứng dụng/server quản lý expiration entitlement; `currentEntitlements` có thể chứa transaction đã hết quyền theo lịch riêng, nên không cấp access vô hạn chỉ vì transaction xuất hiện.

~~~text
Purchase transaction T1 mua 100 credit → ledger +100.
Đã dùng 35 credit → ledger -35.
Xóa app / cài mới → login member-A → balance 65.

Sai:
  Store transaction T1 còn thấy trong history
  → cộng thêm 100 → balance 165.
Đúng:
  Unique(tx T1) đã credited → không cộng lại.
~~~

## 21. Apple Account khác app account: bốn trường hợp

| Apple Account | App account | Store evidence | Quyết định |
|---|---|---|---|
| store-X | member-A | `originalID` đã gắn A, còn active | Restore A |
| store-X | member-B | `originalID` đã gắn A | Conflict, không tự grant B |
| store-Y | member-A | Store query không thấy X; backend A đã có entitlement hợp lệ | Có thể mở qua backend A theo policy và revalidation |
| store-Y | member-B | Không có matching store evidence/owner | Không grant; hướng dẫn kiểm đúng accounts |

**Đừng hiển thị tên/email của Apple Account hiện tại** nếu SDK không cung cấp quyền đó. Người dùng có thể kiểm tài khoản mua hàng trong cài đặt Apple ID/Media & Purchases; ứng dụng chỉ nên giải thích con đường kiểm tra, không đoán họ đang dùng email nào.

### Nếu Apple Account được dùng chung bởi nhiều người?

Một Apple Account không nên được mặc định là một app account chung. Backend owner/Family Sharing policy quyết định quyền. Nếu hai người đăng nhập một store account nhưng có hai app accounts riêng, **không tự cho cả hai quyền Premium** chỉ vì store query nhìn thấy một purchase, trừ cơ chế chia sẻ/seats đã được thiết kế và cấp phép.

## 22. Quy trình khôi phục iOS nên có hai tầng

~~~text
Automatic at launch/login:
  1. GET backend /me/entitlements.
  2. Scan StoreKit currentEntitlements.
  3. Verify/claim eligible candidates at backend.
  4. Render active/needs-review/unavailable.

Manual "Khôi phục giao dịch":
  1. Explicit user tap.
  2. AppStore.sync() (system may prompt Apple Account auth).
  3. Scan currentEntitlements / relevant history.
  4. Backend verification and owner check.
  5. Explain outcome honestly, no purchase flow.
~~~

Ở cả hai tầng, nếu app chưa login mà store có transaction thì hướng dẫn người dùng đăng nhập **tài khoản app** đã dùng với mua hàng. Không bắt user mua lại khi còn tranh chấp ownership; cho đường hỗ trợ tra soát hợp lệ và thông tin nhận dạng giao dịch tối thiểu.

## 23. iOS restoration UX mẫu

~~~text
[Khôi phục giao dịch mua]

Chúng tôi sẽ kiểm tra các giao dịch còn hiệu lực
trên App Store và liên kết chúng với tài khoản
ứng dụng bạn đang sử dụng.

Bạn có thể cần xác nhận Apple Account.
Thao tác khôi phục không tạo đơn mua mới.

[Khôi phục] [Để sau]
~~~

Khi owner mismatch:

~~~text
"Giao dịch này đã được liên kết với một tài khoản
ứng dụng khác. Để bảo vệ quyền mua, chúng tôi chưa
thể chuyển quyền tự động. Hãy đăng nhập vào tài
khoản ứng dụng từng sử dụng, hoặc liên hệ hỗ trợ
để xác minh."
~~~

Không đưa trực tiếp email/username của chủ owner khác vào thông báo khi chưa có quyền.

## 24. iOS lỗi thường gặp khi restore

| Hiện tượng | Nguyên nhân có thể | Xử lý |
|---|---|---|
| `currentEntitlements` trống | Sai Apple Account, không có current purchase, revoked/expired, consumable, query chưa đồng bộ | Giải thích và cho manual sync khi user chủ động |
| `.unverified` | Verification failure | Không grant; lưu mã lỗi an toàn, retry/support |
| `AppStore.sync()` lỗi hoặc user hủy prompt | Network/auth/cancel | Không báo mất tiền hoặc mua thất bại |
| Store có transaction, backend 409 | Đã liên kết app account khác | Login đúng owner hoặc support |
| Store có transaction nhưng product ID không nhận diện | Config/environment/product mapping mismatch | Không grant, sửa mapping |
| Transaction familyShared | Có thể hợp lệ nhưng owner khác purchaser | Áp Family Sharing rules, không chiếm quyền |
| User refund nhưng cache vẫn active | Backend chưa nhận lifecycle update hoặc app offline | Revalidate và revoke đúng |
| Transaction pending approval | Thanh toán chưa xác nhận | Chờ; không tự grant |
| App restore sau iOS chuyển sang Android | Không có Apple transaction ở Google Play | Backend account cross-platform nếu được phép |

**Không dùng email Apple Account người dùng nhập vào app làm evidence**; nó có thể bị gõ sai và không chứng minh đang đăng nhập store account đó.

## 25. Android: hiểu `BillingClient` là truy vấn tài khoản Play hiện hành

Một thiết bị Android có thể chứa nhiều Google accounts. `BillingClient` truy vấn những giao dịch Google Play cho ứng dụng theo bối cảnh Play hiện hành và các quy tắc của dịch vụ; **nó không cung cấp cho app một lời khẳng định định danh “người mua là email X”**. App account `member-A` là danh tính do backend quản lý riêng.

Các tình huống phục hồi:

- Cài lại nhưng còn dùng **Play account đã mua** → active subscription/non-consumable chưa consume có thể hiện trong `queryPurchasesAsync`.
- Dùng **Play account khác** → query có thể rỗng, dù user thực sự từng mua bằng account cũ.
- Giao dịch consumable đã consume → không xuất hiện trong current owned inventory; server ledger của app account mới là nguồn khôi phục số dư.
- Subscription **suspended** do pause/hold → mặc định query active có thể không hiển thị; cần `includeSuspendedSubscriptions(true)` để chẩn đoán trên version hỗ trợ, nhưng **không** tự grant.
- App account hiện hành khác owner gốc → backend có thể từ chối grant dù Play trả purchase token.

Google Play **không thể giúp bạn quyết định việc chuyển entitlement từ app account A sang B** nếu business policy chưa xác định. Không dựa vào email người dùng nhập để bypass.

## 26. Play Billing Library 9.2.1: tạo BillingClient đúng phiên bản

Tính đến 15/12/2026, Google công bố Play Billing Library **9.2.1** phát hành 08/12/2026; các API cũ như `queryPurchaseHistoryAsync()` không còn là đường khôi phục đang được khuyến nghị. Ví dụ Gradle chỉ nêu một dependency:

~~~kotlin
dependencies {
    implementation("com.android.billingclient:billing:9.2.1")
}
~~~

**Build thực phải đối chiếu Gradle/Kotlin/compileSdk và versions phù hợp dự án**, không tự suy phần mềm đang dùng đã cập nhật.

### Khởi tạo

~~~kotlin
import android.content.Context
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.PendingPurchasesParams
import com.android.billingclient.api.PurchasesUpdatedListener

fun createPlayBillingClient(
    context: Context,
    listener: PurchasesUpdatedListener
): BillingClient = BillingClient.newBuilder(context)
    .setListener(listener)
    .enablePendingPurchases(
        PendingPurchasesParams.newBuilder()
            .enableOneTimeProducts()
            .build()
    )
    .enableAutoServiceReconnection()
    .build()
~~~

`enableAutoServiceReconnection()` hỗ trợ tự kết nối lại khi gọi API cần thiết, **không bảo đảm store query sẽ thành công**. Project phải quản lý lifecycle của `BillingClient`, một instance hoạt động phù hợp, callback, `endConnection()` khi không dùng và lỗi dịch vụ. Với các loại prepaid pending plans, kiểm thêm cấu hình pending purchases tương ứng.

### Khi nào query?

- Sau khi `onBillingSetupFinished` trả `BillingResponseCode.OK`.
- Khi app vào foreground (`onResume`) và cần reconcile.
- Sau khi hoàn tất payment pending hoặc purchase/management action ngoài app.
- Khi người dùng bấm **Khôi phục quyền đã mua**.
- Sau user switch app account, nhưng phải đi qua backend owner guard.

Không chạy query lặp mỗi vài giây để “chờ Premium”, và không dùng mỗi callback `onPurchasesUpdated()` — app có thể bị kill lúc purchase hoàn thành.

## 27. Kotlin: truy vấn `SUBS` và `INAPP` khi restore

~~~kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.BillingResult
import com.android.billingclient.api.Purchase
import com.android.billingclient.api.QueryPurchasesParams

data class PlayInventory(
    val subscriptions: List<Purchase>,
    val oneTimeProducts: List<Purchase>
)

sealed interface PlayQueryOutcome {
    data class Success(val inventory: PlayInventory)
        : PlayQueryOutcome
    data class Failed(
        val productType: String,
        val responseCode: Int
    ) : PlayQueryOutcome
}

fun queryPlayCurrentPurchases(
    billingClient: BillingClient,
    onResult: (PlayQueryOutcome) -> Unit
) {
    val subs = QueryPurchasesParams.newBuilder()
        .setProductType(BillingClient.ProductType.SUBS)
        .build()

    billingClient.queryPurchasesAsync(subs) {
            billingResult: BillingResult,
            subscriptions: List<Purchase> ->

        if (billingResult.responseCode !=
            BillingClient.BillingResponseCode.OK) {
            onResult(
                PlayQueryOutcome.Failed(
                    BillingClient.ProductType.SUBS,
                    billingResult.responseCode
                )
            )
            return@queryPurchasesAsync
        }

        val inapp = QueryPurchasesParams.newBuilder()
            .setProductType(BillingClient.ProductType.INAPP)
            .build()

        billingClient.queryPurchasesAsync(inapp) {
                oneTimeResult, oneTimePurchases ->

            if (oneTimeResult.responseCode !=
                BillingClient.BillingResponseCode.OK) {
                onResult(
                    PlayQueryOutcome.Failed(
                        BillingClient.ProductType.INAPP,
                        oneTimeResult.responseCode
                    )
                )
                return@queryPurchasesAsync
            }

            onResult(
                PlayQueryOutcome.Success(
                    PlayInventory(
                        subscriptions,
                        oneTimePurchases
                    )
                )
            )
        }
    }
}
~~~

**Điều kiện:** `BillingClient` đã được thiết lập hoặc có auto-reconnect phù hợp; callback thường đến asynchronously. Production cần chống double request, account generation guard, timeout/retry, cancellation lifecycle và backend verify. Nếu một trong hai query lỗi, không kết luận **“không có giao dịch nào”**. Code này **chỉ thu thập purchase candidates**, chưa cấp Premium.

### Đọc các sản phẩm đúng API 9.2.1

~~~kotlin
fun productIds(purchase: Purchase): List<String> =
    purchase.productsList.map { it.productId }
~~~

Với phiên bản mới, `Purchase.getProductsList()` và `Purchase.Product.getProductId()/getQuantity()/isAutoRenewing()` thay cách dùng `purchase.products`/`purchase.quantity`/`purchase.isAutoRenewing` đã deprecated. Không lấy số lượng subscription/entitlement chỉ từ `purchase.getProducts()` cũ khi tích hợp phiên bản mới.

## 28. Kotlin: tách PENDING, SUSPENDED và PURCHASED

~~~kotlin
import com.android.billingclient.api.Purchase

enum class PlayCandidateState {
    ELIGIBLE_TO_VERIFY,
    PAYMENT_PENDING,
    SUSPENDED_NEEDS_ACTION,
    UNKNOWN_STATE
}

fun classifyPlayCandidate(
    purchase: Purchase
): PlayCandidateState {
    if (purchase.isSuspended) {
        return PlayCandidateState.SUSPENDED_NEEDS_ACTION
    }

    return when (purchase.purchaseState) {
        Purchase.PurchaseState.PURCHASED ->
            PlayCandidateState.ELIGIBLE_TO_VERIFY
        Purchase.PurchaseState.PENDING ->
            PlayCandidateState.PAYMENT_PENDING
        else ->
            PlayCandidateState.UNKNOWN_STATE
    }
}
~~~

**`ELIGIBLE_TO_VERIFY` không phải `PREMIUM_ACTIVE`.** Chỉ khi backend đã kiểm purchaseToken qua Play Developer API, product/package, expiry/line items, linked token và owner, mới đưa entitlement vào trạng thái phù hợp.

### Suspended subscriptions

Trong Play Billing 8.1+ và 9.x, app có thể query suspended subscriptions:

~~~kotlin
val params = QueryPurchasesParams.newBuilder()
    .setProductType(BillingClient.ProductType.SUBS)
    .includeSuspendedSubscriptions(true)
    .build()
~~~

`purchase.isSuspended == true` thường đòi user giải quyết thanh toán hoặc chờ resume. **Không cấp quyền Premium từ purchase này chỉ vì nó hiện trong danh sách**. Backend `subscriptionsv2.get` vẫn quyết định state authoritative.

## 29. Quy trình Android restore không tạo billing flow mới

~~~mermaid
sequenceDiagram
    participant U as User
    participant App as Android app member-A
    participant Play as Google Play Billing
    participant BE as Backend
    U->>App: Mở app sau cài mới / Restore
    App->>BE: GET /me/entitlements
    App->>Play: queryPurchasesAsync SUBS + INAPP
    Play-->>App: Owned purchases, tokens, states
    App->>BE: POST /purchases/google/verify (token)
    BE->>Play: subscriptionsv2.get / products.get
    Play-->>BE: Active/pending/expired + ownership hints
    BE->>BE: Check owner + lineage + idempotency
    alt Valid owner
      BE-->>App: PREMIUM active + revision
      App-->>U: Đã khôi phục
    else Token already owned by B
      BE-->>App: 409 linked-other-account
      App-->>U: Đăng nhập account cũ / support
    else Store query empty or purchase invalid
      App-->>U: Chưa tìm thấy / chưa đủ điều kiện
    end
~~~

**Nút Restore trong app này chỉ query những giao dịch đang sở hữu rồi đối chiếu server**, không gọi `launchBillingFlow()` để mua lại. Nếu người dùng thật sự không còn quyền, app có thể giới thiệu gói mua mới trong luồng rõ ràng, nhưng không làm nó thay cho restore.

## 30. Android: `purchaseToken`, `orderId` và linked token

| Định danh | Dùng đúng | Lỗi thường gặp |
|---|---|---|
| `purchase.purchaseToken` | Primary proof/lookup key tới Google Play Developer API; globally unique theo guidance | Log raw hoặc dùng token đã tồn tại để grant account khác |
| `purchase.orderId` | Tham chiếu hóa đơn/order khi có | Dùng làm unique key; có giao dịch không có orderId |
| `purchase.productsList` | Product IDs/quantities/renew flags phiên bản 9.2.1 | Dùng product ID duy nhất để chứng minh sở hữu |
| `purchase.accountIdentifiers` | Obfuscated account/profile IDs khi app đã set từ trước | Tự coi là thông tin định danh email |
| `subscriptionsv2.linkedPurchaseToken` | Liên kết purchase token cũ khi upgrade/downgrade/resubscribe | Giữ quyền cả token cũ và mới cho hai app accounts |
| `isAcknowledged` | Store đã nhận thông báo fulfillment | Coi acknowledge là verification hoặc payment completed |
| `purchaseState` | PENDING/PURCHASED tại client | Bỏ qua server authoritative expiry/revoke |

Google khuyến nghị **purchase token** là key để chống cấp quyền trùng, không dùng `orderId` làm primary key bởi một số purchases không có order ID, và order ID subscription có thể không phản ánh từng renewal.

### `linkedPurchaseToken` không phải chia sẻ quyền

Khi người dùng đổi gói, backend phải liên kết token mới và cũ, quyết định entitlement theo line items/thời điểm chuyển gói và **không để token cũ tiếp tục cấp một entitlement riêng** nếu đã bị thay thế. Mối quan hệ này cũng hữu ích để giải thích vì sao tài khoản app A vẫn là owner sau khi subscription token thay đổi.

## 31. Android: gắn app account bằng obfuscated ID

Khi user mua mới (không phải restore), app có thể đặt:

~~~kotlin
import com.android.billingclient.api.BillingFlowParams

fun withAccountHint(
    builder: BillingFlowParams.Builder,
    obfuscatedAccountId: String
): BillingFlowParams.Builder =
    builder.setObfuscatedAccountId(obfuscatedAccountId)
~~~

**Chú ý:** parameter phải là **chuỗi đã obfuscate ≤64 ký tự**, không dùng email/số điện thoại/PID rõ. Google Play có thể trả `Purchase.accountIdentifiers?.obfuscatedAccountId` nếu đã được gửi lúc khởi tạo mua.

- Gắn hint trong giao dịch mới giúp server correlate account khi thiết bị mất context lúc billing flow hoàn tất.
- Không phải mọi giao dịch cũ có hint; không có không phải bằng chứng gian lận.
- Có hint khác account đang login là tín hiệu để **điều tra conflict**, không tự động xóa/migrate entitlement cũ.
- Không dùng một hash unsalted của email mà dễ reverse; backend có thể dùng HMAC/opaque stable ID với secret được giữ server-side, không log raw PII.
- Nếu account có nhiều profile/seat, `setObfuscatedProfileId` có thể giúp correlation, nhưng profile ID cũng không tạo quyền chuyển account.

### Android package name và Play account

`Purchase.packageName`, product IDs và Play Developer API response phải khớp package/product được phép. Một purchase token từ app giả/khác package không được cấp Premium dù token có định dạng giống giao dịch thật.

## 32. Backend verify Google Play và acknowledge/consume

Quy trình server cho `PENDING → PURCHASED`:

1. Nhận token qua authenticated app session, không ghi token vào analytics.
2. Verify bằng **Google Play Developer API**: `purchases.subscriptionsv2.get` với subscription, hoặc `purchases.products.get` với one-time products (và API tương ứng theo product/phase).
3. Đối chiếu package, product, purchaseState, line items, expiry, ownership hint, linked token và void/revoke state.
4. Kiểm backend unique token/lineage, account owner và policy.
5. Atomically cấp entitlement hoặc credit một lần; ghi event/audit revision.
6. Sau fulfillment hợp lệ, **acknowledge** một non-consumable/subscription purchase mới hoặc **consume** consumable theo hướng dẫn store.
7. Theo dõi lifecycle qua RTDN và reconciliation; thông báo kết quả cho client.

**Không cấp entitlement khi `PurchaseState.PENDING`.** Với payment pending, chờ hoàn tất; acknowledge window bắt đầu khi chuyển PURCHASED theo guidance. Mua mới thường phải được acknowledge trong thời hạn Google Play yêu cầu để tránh auto-refund (tài liệu thường nêu ba ngày), nên ưu tiên server-side ack sau khi xử lý hợp lệ; **không** acknowledge cả những trường hợp backend từ chối.

### Acknowledge không phải restore

Một purchase đã được backend xử lý và acknowledged **không cần acknowledge thêm** mỗi lần cài lại. Acknowledge là báo store rằng đã fulfillment, không là “đánh dấu người dùng hiện tại đã sở hữu”.

### Consumables

Với 100 coins:
- Server verify token `p-coin-01` và tăng balance **một lần**.
- Server consume để cho phép mua lại sản phẩm tiêu hao.
- Mở app ở điện thoại mới → login cùng app account → đọc balance ledger.
- Không thể quét các consumed purchases từ `queryPurchasesAsync` để tự tái cộng coins.

## 33. Play Billing 9.2.1: “RESTORE” trong Subscription Management là nghĩa khác

**Tài liệu Google Play cập nhật 11/12/2026**: phiên bản 9.2.1+ có `getAvailableSubscriptionManagementActions()` và `launchSubscriptionManagementActionFlow()` cho một subscription cụ thể, với các action như `CANCEL`, `RESTORE`, `CONFIRM_PRICE_STEP_UP` khi thiết bị/plan hỗ trợ.

- **Action RESTORE ở đây:** **hoàn tác việc hủy auto-renew khi subscription chưa hết hạn**.
- **Không có nghĩa:** khôi phục inventory cho người dùng sau cài lại hoặc chuyển quyền purchase sang app account khác.
- Nếu subscription **đã hết hạn**, Play không thể “restore cancellation” bằng action này; người dùng cần một **purchase flow mới** nếu muốn đăng ký lại.
- Sử dụng action được Play cung cấp trong `purchase.availableSubscriptionManagementActions` thay vì luôn hiện nút RESTORE.
- Khi action hoàn tất, Play phát callback/RTDN, backend verify latest state; token **giữ nguyên** cho các management actions, không tự grant hoặc acknowledge lại vì một action.
- Một số form factors/Play Store versions không hỗ trợ in-app dialog; deep link tới Play subscriptions center là fallback.

### Vì sao UX dễ nhầm?

App có thể có **hai nút** nhưng tên nên khác nhau:

~~~text
[Khôi phục quyền đã mua]
  Query purchases sau cài lại.
  Chỉ liên kết quyền vào tài khoản app hợp lệ.

[Bật lại gia hạn thuê bao] (chỉ khi Play cho RESTORE)
  Hoàn tác trạng thái "đã hủy gia hạn" của thuê bao
  còn hiệu lực qua dialog Google Play.
~~~

**Đây là một điểm đặc biệt của phiên bản Play Billing mới**. Đừng tự thay nút khôi phục inventory bằng action quản lý thuê bao.

## 34. Google Play RTDN và subscription state

`Real-time Developer Notifications (RTDN)` gửi backend sự kiện về renew/cancel/on hold/recover/expire/revoke. Mỗi RTDN cần:

1. Xác thực/kiểm nguồn message theo contract Pub/Sub và quyền.
2. Extract token/product/type, không log raw public.
3. Gọi `purchases.subscriptionsv2.get` để lấy **trạng thái hiện hành**, không cập nhật entitlement chỉ vì notification type.
4. Giải quyết lineage/owner và product entitlements.
5. Update server ledger theo transaction/revision/idempotency.
6. Cấp/thu hồi access phù hợp, reconcile sau event trễ hoặc mất.

~~~text
RTDN SUBSCRIPTION_CANCELED
  → subscription có thể còn hiệu lực đến expiry
  → chưa chắc phải revoke Premium ngay.

RTDN SUBSCRIPTION_ON_HOLD
  → subscription đã qua grace, chưa còn entitlement
  → khóa benefit theo policy và hướng xử lý thanh toán.

RTDN SUBSCRIPTION_RECOVERED
  → lấy trạng thái mới từ Developer API
  → có thể khôi phục entitlement sau hold.

RTDN SUBSCRIPTION_EXPIRED
  → xác minh expiry, thu hồi access.
~~~

**Không map RTDN type trực tiếp sang `isPremium` mà bỏ qua phiên bản dữ liệu hiện tại**; notifications có thể đến out-of-order.

## 35. Android subscription grace, account hold, pause và cancel

| Trạng thái | Hướng access thông thường | Gợi ý UI |
|---|---|---|
| `ACTIVE` | Có quyền nếu backend owner hợp lệ | “Premium đang hoạt động” |
| `IN_GRACE_PERIOD` | Có quyền trong grace theo Play policy | “Có vấn đề thanh toán; quyền vẫn tạm có, cập nhật phương thức” |
| `ON_HOLD` | **Không có quyền Premium** trong hold | “Cần xử lý thanh toán để tiếp tục” |
| `PAUSED` | Không access trong thời gian pause | “Đang tạm dừng; xem cách tiếp tục” |
| `CANCELED` nhưng expiry ở tương lai | Vẫn giữ quyền đến expiry | “Sẽ hết quyền vào ngày …” |
| `EXPIRED` | Hết quyền, cần mới/khôi phục theo các luồng hợp lệ | “Gói đã hết hạn” |
| `REVOKED/REFUNDED` | Thu hồi theo evidence/contract | “Giao dịch đã được hoàn/thu hồi” |
| `PENDING` | Chưa grant | “Thanh toán đang chờ hoàn tất” |

**Google Play `queryPurchasesAsync` không thay thế API lifecycle phía server.** Đặc biệt `IN_GRACE_PERIOD` có thể hiện như owned; `ON_HOLD`/`PAUSED` cần kiểm suspended state nếu query/include đúng. Store query rỗng có thể không đủ để nói người dùng đã bị chấm dứt hoàn toàn.

## 36. Android account X/Y: không có API trả email người mua

Khi app account `member-B` nhưng Play query trả token gắn với `member-A`:

- Chứng minh **Play store đã trả một purchase candidate** trong context query.
- Backend nhận ra token đã được gán A.
- Backend **không cấp B** và không gỡ A tự động.
- UI có thể nói **“Giao dịch đã được liên kết với tài khoản ứng dụng khác”** mà không lộ email/ID của A.
- Cho user đổi sang account app từng mua, hoặc tạo ticket support theo quy trình xác minh.
- Nếu có quy tắc family/multi-seat/corporate license, dùng cơ chế cấp quyền phụ rõ ràng, không chuyển owner token.

Nếu Play query không trả token, **không thể tự kết luận** Play account hiện tại không phải X; có thể do subscription expired/suspended, consumable consumed, network/service error hay purchase thuộc Android package khác.

## 37. Android thử mua lại khi đã sở hữu

Một user thấy paywall sau cài mới rồi bấm “Mua” trong khi Google Play account vẫn sở hữu non-consumable/active subscription:

- Play có thể trả `ITEM_ALREADY_OWNED`, hoặc hiển thị trạng thái sản phẩm/sở hữu theo luồng SDK.
- **Không tự thử mua liên tục**, cũng không tắt kiểm owner backend.
- Trigger `queryPurchasesAsync` và backend reconciliation, rồi hiển thị “Bạn đã có giao dịch này; đang xác minh tài khoản ứng dụng”.
- Nếu subscription đã hết hạn, một luồng mua lại có thể hợp lệ với các điều kiện offer/price mới; cần thông báo giá/chu kỳ trước purchase.
- Nếu `ITEM_ALREADY_OWNED` nhưng token thuộc member-A trong khi user đang B, lỗi là **account association conflict**, không phải bug thanh toán.

### Đừng chuyển store account tự động

Android app có thể mở hướng dẫn để user kiểm tài khoản Google Play trong Play Store, nhưng không nên tự tuyên danh sách email của các Play accounts hoặc ép user thay đổi OS account để “sửa” mà không có bằng chứng.

## 38. Ma trận Apple vs Google Play: cùng mục tiêu, API khác nhau

| Công việc | Apple StoreKit 2 | Google Play Billing 9.x |
|---|---|---|
| Tự restore sau cài lại | `Transaction.currentEntitlements` | `queryPurchasesAsync(INAPP/SUBS)` |
| User chủ động yêu cầu sync lại | `AppStore.sync()` | Query lại inventory + backend verification |
| Subscription quản lý hủy/bật lại gia hạn | `AppStore.showManageSubscriptions(in:)` hoặc Settings theo API | 9.2.1 `SubscriptionManagementAction` khi available / Play subscriptions center |
| Proof chính | Signed JWS, original tx/transaction IDs | Purchase token + Play Developer API |
| Correlation app account | `appAccountToken` UUID | `obfuscatedAccountId/ProfileId` |
| Lifecycle server | App Store Server Notifications V2, status/history | RTDN + `subscriptionsv2.get` |
| Consumable đã sử dụng | Không trong current entitlements | Không trong owned query sau consume |
| Family / sharing | Family Sharing cho eligible products | Không có mapping tự động 1:1 với Apple family |
| Unknown ownership | Backend conflict, không tự chuyển | Backend conflict, không tự chuyển |
| Cửa hàng khác hệ điều hành | Không truy vấn token Google | Không truy vấn Apple original tx |

**UX có thể thống nhất, nhưng việc xác minh và restore APIs phải native theo store.** Một tầng cross-platform đơn giản có thể trả `RestoreResult` thống nhất, còn SDK/store logic vẫn riêng.

## 39. Chuyển từ Android sang iOS hoặc từ iOS sang Android

Khi sản phẩm có tài khoản dịch vụ và backend chung, một entitlement có thể cho phép truy cập tính năng trên nhiều hệ điều hành theo **policy sản phẩm và quy tắc phân phối của từng store**.

~~~text
Android / Play-X:
  Mua premium_monthly → token P-001
  Backend gắn P-001 → member-A → PREMIUM active.

iPhone mới / Apple Account Y:
  StoreKit.currentEntitlements không thấy P-001
  (vì P-001 là giao dịch Google Play).

Đúng:
  Đăng nhập app member-A.
  Backend /me/entitlements = PREMIUM active từ GOOGLE.
  Nếu chính sách và quy tắc store cho phép,
  iOS UI mở premium theo server entitlement.

Sai:
  Đòi iPhone AppStore.sync() để "tìm" P-001.
  Bắt mua gói Apple thứ hai khi account A đã có
  quyền hợp lệ và sản phẩm cho phép cross-platform.
~~~

**Không có API public để “chuyển một Google purchase token thành Apple original transaction ID”.** Hai nền tảng thu tiền và quản lý hóa đơn riêng. Cross-platform **access** khác với chuyển **nguồn thanh toán**, và một tài khoản app có thể giữ entitlement được cấp từ nhiều store.

### Chính sách bắt buộc kiểm tra

- Các ứng dụng bán nội dung/chức năng kỹ thuật số qua store phải tuân quy định hiện hành về in-app purchase, sản phẩm đủ điều kiện và các ngoại lệ theo **storefront/loại ứng dụng**.
- Apple App Review Guidelines có mục **3.1.3(b) Multiplatform Services** về việc cho truy cập nội dung mua ở nền tảng khác, kèm điều kiện tương ứng.
- Google Play có các chương trình/ngoại lệ về payments khác nhau theo thị trường; không tự suy một điều khoản Apple cho phép một UI external payment trên Android, hoặc ngược lại.
- Một số consumables/multi-platform games có quy định riêng; backend nên ghi rõ thứ gì dùng chung, thứ gì chỉ dùng ở nguồn mua.
- Nếu doanh nghiệp không cho cross-platform entitlement, phải giải thích rõ **trước khi mua** và lúc restore, không dùng kỹ thuật để ép mua gấp đôi một cách gây hiểu lầm.

## 40. Ma trận tình huống app account A/B vs store X/Y

Giả định backend đã gắn một subscription **S1** vào `member-A`. `member-B` là app account riêng. `store-X` là store account đã mua; `store-Y` là account cửa hàng khác.

| App account | Store account hiện hành | Bằng chứng store/backend | Kết quả an toàn |
|---|---|---|---|
| A | X | Store thấy S1, backend owner A, active | Khôi phục A |
| B | X | Store thấy S1, backend owner A | **Conflict**, không grant B |
| A | Y | Store không thấy S1, backend A có active hợp lệ | Cho A theo server/cross-platform policy |
| B | Y | Không thấy giao dịch/entitlement B | Không grant; có thể login A |
| Chưa login | X | Store thấy S1, owner A | Yêu cầu login account A, không tự tạo owner |
| A | X | Store cho S1 nhưng backend báo revoked/expired mới hơn | Reconcile server/store, không unlock mù |
| B | Y | Store Y có purchase mới S2 chưa claim | Verify S2 và claim vào B nếu policy hợp lệ |
| B | X | S1 thuộc A nhưng B tự nhận là người mua | **Không chuyển tự động**; support/reauth |
| A trên iOS | StoreKit Y trống nhưng backend A có Google entitlement | Cross-platform entitlement nếu cho phép | Không buộc có Apple purchase |
| A trên Android | Play Y trống nhưng backend A có Apple entitlement | Cross-platform entitlement nếu cho phép | Không buộc có Play purchase |

**Quan trọng:** việc B dùng cùng store X không chứng minh B là A. Vài thành viên gia đình, nhân viên dùng chung máy hoặc một tài khoản store chung có thể khiến store inventory bị nhìn thấy từ phiên app account khác.

## 41. Chọn policy chuyển quyền và ngăn tranh chấp

Có ba policy triển khai phổ biến; cần chọn rõ và giải thích cho người dùng:

| Policy | Mô tả | Hệ quả |
|---|---|---|
| **Không chuyển tự động (mặc định an toàn)** | Purchase lineage gắn owner app ban đầu | Khôi phục bằng login owner; B nhận conflict |
| **Hỗ trợ chuyển có xác minh** | Support xác minh kiểm soát cả A và B, giao dịch, bảo mật, điều kiện store | Revoke owner cũ và grant owner mới atomically, lưu audit |
| **Family/seats cấp quyền phụ** | Purchase owner giữ nguyên; thêm grants cho accounts khác theo license/Family Sharing | Không dùng cùng store token làm hai purchases độc lập |

### Quy trình support transfer (minh họa, không phải API store)

1. User xác thực đang kiểm soát **tài khoản app A** hoặc cung cấp bằng chứng thay thế được policy chấp nhận.
2. User xác thực **tài khoản app B** đích.
3. Backend xác minh store evidence/lineage S1 qua API, trạng thái hiện tại, refund/revoke và fraud flags.
4. Kiểm điều khoản sản phẩm: loại quyền có được chuyển hay không? Có seats/family/rate limits không?
5. Check pending renewals/plan changes, active sessions của A, khả năng sử dụng song song.
6. Transaction backend: **thu hồi grant A**, tạo grant B, tăng entitlement revision và ghi transfer audit.
7. Thông báo A và B theo quyền, làm mới tokens/session state, invalid offline cache.
8. Nếu store metadata correlation cần cập nhật và API cho phép, cập nhật qua con đường chính thức sau khi ownership hợp lệ.
9. Không đưa mật khẩu Apple/Google, raw payment card hoặc mã OTP của người khác cho support.

**Không dùng “chụp hóa đơn là được chuyển mọi thứ”** như luật chung. Hóa đơn có thể bị chia sẻ, photo có thể sửa, Family Shared không phải purchaser, và store transaction hiện tại có thể đã bị revoke.

## 42. Backend idempotency: một purchase không thể claim hai lần vì race

Hai điện thoại có thể đồng thời gửi cùng token trong hai phiên:

~~~text
T0: member-A gửi verify(token=P-001).
T1: member-B gửi verify(token=P-001).
T2: Nếu server check-then-insert không khóa:
      cả hai thấy token chưa tồn tại
      cả hai được grant PREMIUM.
~~~

Cần unique constraint và atomic claim:

~~~text
BEGIN TRANSACTION
  evidence = verify_from_store(P-001)   // API nằm ngoài DB TX thật
  IF evidence.invalid: reject

  INSERT PurchaseOwnership(store, stablePurchaseKey, ownerAppAccountId)
    ON CONFLICT:
      IF same owner: idempotent success
      ELSE: conflict, DO NOT transfer

  UPSERT Entitlement(account, feature, sourceKey, status)
  ENQUEUE audit/event
COMMIT
~~~

**Không thực hiện HTTP gọi Google/Apple bên trong một DB transaction dài.** Đầu tiên xác minh evidence có expiry, sau đó DB transaction ngắn với unique key/compare-and-set. Vì store state có thể đổi giữa verify và commit, cần các lần **reconciliation** sau và cơ chế revoke cập nhật.

### Apple `originalID` và Google `linkedPurchaseToken`

- Apple original transaction lineage giúp nối renewal, nhưng Family Sharing/transfer policies có thể yêu cầu grants phụ và kiểm tra khác.
- Google token khi replace/upgrade có `linkedPurchaseToken`: chuyển lineage đúng owner, không để token mới bị claim bởi B nếu token cũ thuộc A.
- Server nhận cùng event nhiều lần không được cộng Premium time/credit trùng.

## 43. Thu hồi, hoàn tiền và thay đổi lifecycle sau restore

“Restore đã thành công sáng nay” không có nghĩa quyền phải tồn tại mãi nếu store refund/revoke/cancel/expire sau đó.

~~~mermaid
stateDiagram-v2
    [*] --> UNKNOWN
    UNKNOWN --> PENDING
    PENDING --> ACTIVE
    ACTIVE --> GRACE
    GRACE --> ACTIVE
    GRACE --> ON_HOLD
    ON_HOLD --> ACTIVE
    ON_HOLD --> EXPIRED
    ACTIVE --> CANCELLED_BUT_ACTIVE
    CANCELLED_BUT_ACTIVE --> EXPIRED
    ACTIVE --> PAUSED
    PAUSED --> ACTIVE
    ACTIVE --> REVOKED
    CANCELLED_BUT_ACTIVE --> REVOKED
    EXPIRED --> [*]
    REVOKED --> [*]
~~~

Đây là **state machine khái niệm**; Apple/Google có enums/lifecycle khác nhau. `CANCELLED_BUT_ACTIVE` là business abstraction cho “đã tắt auto-renew nhưng entitlement vẫn còn tới expiry”.

### Thứ tự event có thể sai

Webhook `EXPIRED` có thể đến muộn sau `RECOVERED`. Backend nên lấy trạng thái mới từ Store API, có revision/lastVerifiedAt và xử lý event idempotent, không chỉ áp `lastWebhookWins`.

### Refund không luôn giống cancellation

- User tắt auto-renew và còn thời hạn → thường vẫn có quyền cho tới expiry.
- Refund/revoke được store xác nhận → quyền có thể bị thu hồi sớm theo hiệu lực.
- Google product/order refund mà **không revoke** có semantics khác refund-with-revoke; không tự coi mọi refund API call đã làm entitlement biến mất nếu Google chưa báo revoke.
- Apple revoked transaction không còn trong `currentEntitlements` theo StoreKit; backend cần xử lý App Store Server Notifications và API.

## 44. Mất mạng khi cài lại: không hứa online verification tức thì

Trường hợp cài lại/offline có thể không có cache:

| Tình huống | Chính sách hiển thị phù hợp |
|---|---|
| Cài lại và offline, chưa có entitlement local | “Chưa thể kiểm tra quyền mua. Kết nối mạng để khôi phục.” |
| Máy cũ có server-backed access cache còn hạn theo policy | Có thể cho dùng tạm nếu thiết kế hỗ trợ, không hứa vĩnh viễn |
| App B đăng nhập, cache Premium của A vẫn nằm trên thiết bị | Xóa/cô lập cache A, không dùng cho B |
| Store query trả SERVICE_UNAVAILABLE | Retry backoff; không coi giao dịch đã mất |
| Backend API timeout sau khi store query thấy token | Chờ xác minh; không tự grant B |
| Client được server cấp access, response thất lạc | Khi app online, GET `/me/entitlements` idempotent |
| Offline nhiều ngày, subscription expiry/revoke chưa biết | Policy grace offline rõ hạn, không giữ quyền vô thời hạn |
| Người dùng chuyển máy nhưng offline | Không có dữ liệu local cũ, cần server/store khi mạng có |

### Không hỏi thông tin mật để “khôi phục”

Không yêu cầu user gửi mật khẩu Apple/Google, seed MFA, mã OTP, full payment card hay raw purchaseToken qua chat. Nếu cần hỗ trợ, dùng đối chiếu server IDs, thời điểm/loại giao dịch không nhạy cảm và quy trình xác minh danh tính hợp lệ.

## 45. Thiết kế UI/UX theo nguyên nhân thay vì một nút duy nhất

| Bằng chứng | Tiêu đề gợi ý | Hành động |
|---|---|---|
| Backend xác nhận Premium của account hiện hành | “Premium đang hoạt động” | Vào Premium |
| Store thấy valid purchase, backend verify đang chạy | “Đang xác minh quyền đã mua” | Chờ/Thử lại |
| Store thấy purchase, backend gắn owner khác | “Giao dịch liên kết tài khoản ứng dụng khác” | Đổi app account/Hỗ trợ |
| Store query rỗng, request thành công | “Chưa tìm thấy giao dịch trên cửa hàng hiện dùng” | Kiểm tài khoản mua trước đây |
| `AppStore.sync()` user cancel | “Chưa đồng bộ từ App Store” | Thử lại khi muốn |
| Store query lỗi mạng | “Không thể kiểm tra lúc này” | Kết nối/Thử lại |
| Google PENDING | “Thanh toán đang xử lý” | Xem trạng thái sau |
| Google ON_HOLD | “Cần cập nhật thanh toán” | Mở quản lý thuê bao |
| Grace period | “Premium tạm còn hiệu lực” | Hướng cập nhật thanh toán |
| Canceled but active | “Premium dùng được đến …” | Xem thông tin kỳ hạn |
| Refunded/revoked | “Giao dịch đã được thu hồi” | Xem thông tin/hỗ trợ |
| Consumable đã mua trước kia | “Đang tải số dư tài khoản” | Đăng nhập owner, sync ledger |

### Không tiết lộ tài khoản khác

Khi backend trả `OWNED_BY_OTHER_APP_USER`, UI **không** nên nói “Giao dịch của someone@example.com” với người đang dùng B. Câu trung tính: **“Giao dịch này đã liên kết tài khoản khác; hãy đăng nhập tài khoản từng mua hoặc dùng quy trình hỗ trợ.”**

### Nút Restore cần đứng cạnh lịch sử mua?

Trên iOS nên có nút cho user chủ động yêu cầu sync. Trên Android, nút cùng tên có thể chạy query inventory; nếu người dùng muốn **bật lại gia hạn**, một action khác chỉ hiện khi available. Phân biệt giúp tránh mua lại ngoài ý muốn.

## 46. Runbook support cho lỗi “Tôi đã mua nhưng không có Premium”

~~~mermaid
flowchart TD
    A["User phản ánh Premium biến mất"] --> B{"Đã login đúng app account?"}
    B -->|"Không chắc"| C["Hướng login account từng dùng, không hỏi mật khẩu"]
    B -->|"Có"| D{"Backend account có entitlement?"}
    D -->|"Có"| E["Kiểm status/expiry, client cache/session"]
    D -->|"Không"| F{"Store query thành công?"}
    F -->|"Không"| G["Network/Billing service/StoreKit sync"]
    F -->|"Có, empty"| H["Kiểm store account, loại sản phẩm, expired/consumed"]
    F -->|"Có token/JWS"| I{"Server verify success?"}
    I -->|"Không"| J["Product/package/env/revoke/pending"]
    I -->|"Có"| K{"Owner đã gắn account khác?"}
    K -->|"Có"| L["Conflict: login owner hoặc support review"]
    K -->|"Không"| M["Claim atomic, refresh entitlement"]
    M --> N["Ghi outcome, không tự tạo purchase mới"]
~~~

### Hồ sơ điều tra tối thiểu

- Store: Apple/Google, sandbox/production, package/bundle và product ID.
- App account ID đã pseudonymize, installation session generation.
- `originalTransactionId` / purchase token hash hoặc internal purchase key, không raw token ở ticket hỗ trợ.
- Store verification response class, `verifiedAt`, entitlement revision và owner binding result.
- Lifecycle: active/grace/cancelled/on-hold/expired/refunded/revoked.
- Người dùng đã làm gì: cài lại, đổi máy cùng OS, chuyển hệ điều hành, app account A→B, store account X→Y.
- Thời điểm user thao tác và request ID, có privacy/access controls.

**Không suy từ một câu “không thấy Premium” rằng store đã mất tiền**. Có thể server policy owner mismatch hoặc cache cũ, và mỗi nguyên nhân có cách xử lý khác nhau.

## 47. Ma trận 80 ca kiểm thử khôi phục quyền mua và account conflict

Đây là **test plan**, chưa phải kết quả thực thi. Mỗi ca ghi **NOT RUN** trước khi test, kèm OS version, store environment, app account, store account bằng tên giả, product, owned evidence, backend outcome và expected UI. Không dùng giao dịch thật hoặc PII của user khi có thể dùng sandbox/license testers.

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| IP-01 | Cài lại iOS, cùng Apple Account, cùng app account | `currentEntitlements` + backend khôi phục |
| IP-02 | Sang iPhone mới, Apple Account khác | Query có thể trống, không tự nói lost forever |
| IP-03 | Sang Android mới, cùng Play account và app account | Query SUBS/INAPP và server verify |
| IP-04 | Android mới dùng Play account khác | Không tuyên purchase cũ không tồn tại |
| IP-05 | iOS mới nhưng app chưa login | Candidate có thể có, chưa grant app account |
| IP-06 | Android mới nhưng app chưa login | Candidate có thể có, chưa grant |
| IP-07 | Apple currentEntitlements trả non-consumable hợp lệ | Verified + owner match → grant |
| IP-08 | Apple refunded/revoked item | Không grant revoked |
| IP-09 | Apple auto-renew active | Theo server status, owner |
| IP-10 | Apple non-renewing đã hết quyền | Không grant vô hạn chỉ vì có transaction |
| IP-11 | Apple consumable đã finish | Không trông chờ currentEntitlements |
| IP-12 | Consumable 100 credits đã dùng 35 | Backend balance 65, không cộng thêm |
| IP-13 | StoreKit transaction `.unverified` | Không grant, hiển thị needs verify |
| IP-14 | StoreKit `.verified` nhưng backend owner khác | Conflict, không grant B |
| IP-15 | User nhấn Restore trên iOS | `AppStore.sync()` chỉ khi explicit tap |
| IP-16 | iOS app launch không user tap | Không tự gọi sync liên tục |
| IP-17 | User cancel AppStore.sync auth prompt | Không báo payment canceled/lost |
| IP-18 | StoreKit `Transaction.updates` có renewal | Process idempotent, refresh ledger |
| IP-19 | App không chạy khi renewal | Server notifications + startup scan |
| IP-20 | Apple `originalID` qua nhiều renewals | Một lineage, không nhiều subscriptions |
| IP-21 | `transaction.id` mới sau renewal | Không cấp 2 quyền dùng độc lập |
| IP-22 | `appAccountToken` null ở purchase cũ | Không tự coi fraud |
| IP-23 | `appAccountToken` thuộc A nhưng current B | Không tự đổi UUID/owner |
| IP-24 | Apple Family Shared eligible | Grant theo policy shared, không chiếm purchase owner |
| IP-25 | Family member bị loại quyền sharing | Thu hồi grant chia sẻ đúng người |
| IP-26 | App Store sandbox transaction vào production | Environment guard reject |
| IP-27 | Apple bundleID/productID không khớp | Reject, không grant |
| IP-28 | Apple refund event đến trễ | Reconcile Store API/ledger, không theo thứ tự mù |
| IP-29 | App Store server notification duplicate | Idempotent processing |
| IP-30 | iOS login A rồi logout/login B | Không giữ Premium cache A ở B |
| IP-31 | Google PBL 9.2.1 BillingClient setup OK | Query khi connected/ready |
| IP-32 | Google Billing service disconnected | Retry/reconnect, không báo no purchase |
| IP-33 | Android SUBS query OK, INAPP query lỗi | Không coi overall empty |
| IP-34 | Android query cả INAPP và SUBS | Mọi loại candidate được phân biệt |
| IP-35 | Purchase state `PENDING` | Không grant/acknowledge |
| IP-36 | Pending chuyển PURCHASED khi app đóng | Query foreground/RTDN, verify grant |
| IP-37 | `PURCHASED` nhưng token invalid | Backend reject |
| IP-38 | Token cùng owner A được query lần hai | Idempotent, không grant trùng |
| IP-39 | Token A query lúc app B login | Conflict 409, không grant B |
| IP-40 | Cùng token A/B claim concurrent | DB unique owner guard |
| IP-41 | Google `obfuscatedAccountId` đúng A | Dùng correlation, vẫn verify |
| IP-42 | Google `obfuscatedAccountId` thiếu | Có thể recover bằng verified backend history |
| IP-43 | Gửi raw email vào obfuscated ID | Security QA reject |
| IP-44 | Google token đã consume | Không mong trong owned query |
| IP-45 | One-time coin purchase quantity >1 | Grant theo quantity một lần |
| IP-46 | Google `orderId=null` | Dùng purchaseToken thay orderId |
| IP-47 | Google subscription renew cùng lineage | Không tạo account grant mới |
| IP-48 | Upgrade plan có linkedPurchaseToken | Thu hồi token cũ theo policy |
| IP-49 | B claim new token liên kết old token của A | Không lách owner qua upgrade |
| IP-50 | Google subscription active → cancel auto-renew | Giữ access tới expiry |
| IP-51 | Google grace period | Giữ access theo policy |
| IP-52 | Google account hold | Chặn benefit và hướng thanh toán |
| IP-53 | Google subscription pause đã có hiệu lực | Không grant khi suspended |
| IP-54 | Query `includeSuspendedSubscriptions(true)` | Thấy suspended nhưng không mở premium |
| IP-55 | Google subscription expired | Không dùng token cũ để grant |
| IP-56 | Google refund with revoke | Thu hồi entitlement |
| IP-57 | Refund without revoke theo API | Không giả store đã revoke, reconcile |
| IP-58 | Google RTDN duplicate/late | Query `subscriptionsv2.get` |
| IP-59 | Google subscription action RESTORE khi cancelled-active | Bật lại auto-renew theo Play UI |
| IP-60 | Nhầm action RESTORE với restore after reinstall | UX test phát hiện sai semantic |
| IP-61 | Google RESTORE action khi subscription expired | Không show action; purchase flow riêng |
| IP-62 | Management action không available | Không hiện nút, link Play Center |
| IP-63 | Management action thành công, token không đổi | Không acknowledge/grant lại |
| IP-64 | Google `ITEM_ALREADY_OWNED` khi mua lại | Query/verify, không loop purchase |
| IP-65 | iOS purchase Apple, login cùng app account trên Android | Backend cross-platform access nếu được phép |
| IP-66 | Android purchase Play, login cùng app account trên iOS | Backend cross-platform access nếu được phép |
| IP-67 | Play token được gửi nhầm tới StoreKit restore | Không có API tương đương, không giả conversion |
| IP-68 | App account A, store Y không chứa purchase X | Backend có thể vẫn có A entitlement |
| IP-69 | App account B, store X có purchase thuộc A | Không cấp B |
| IP-70 | User B thử xem email owner A trong error UI | Không lộ |
| IP-71 | Support transfer không xác thực 2 accounts | Không thực hiện |
| IP-72 | Support transfer hợp lệ, atomic A→B | Revoke A + grant B + audit |
| IP-73 | Shared family/seats grants | Không biến thành hai purchase owners |
| IP-74 | Logout A, late verify callback đến phiên B | Session generation guard |
| IP-75 | Offline sau reinstall không có evidence | Không grant mới mù, hướng reconnect |
| IP-76 | Offline cache Premium của A trong app B | Không leak |
| IP-77 | Apple/Google token/JWS ghi crash log | Security QA phát hiện và loại |
| IP-78 | TalkBack/VoiceOver ở màn hình Restore | Text/status/actions accessible |
| IP-79 | Provider API timeout nhưng backend đã claim | Reconcile GET `/me/entitlements`, không grant hai lần |
| IP-80 | Không chạy sandbox/device test thật | Báo NOT RUN, không tự tuyên PASS |

### Cách thực hiện

- **Unit:** ownership state machine, one-token-one-owner, pending vs purchased, cancellation vs expiry, consumable idempotency, UI copy.
- **Integration:** fake StoreKit/Play Billing, backend conflict 409, verify timeout, concurrent claims, late RTDN/App Store Server Notification.
- **Apple test:** StoreKit Testing/Xcode, Sandbox/TestFlight theo hướng dẫn Apple, Family Sharing khi có môi trường phù hợp, currentEntitlements/sync/renew/revoke.
- **Google Play test:** license testers, Play Billing Lab/test purchases, PENDING→PURCHASED, Billing 9.2.1 management actions, subscriptions/grace/hold/pause.
- **Thiết bị/account:** A/B logins, X/Y store accounts, cài lại, đổi máy, logout, tắt mạng, đổi OS.
- **Privacy:** không tiết lộ account owner khác, không log token/JWS/địa chỉ thanh toán, deep link được authorization.

**Không thao tác tạo purchase/refund thực của người dùng chỉ để thử restore**. Dùng test environments và test accounts theo chính sách store.

## 48. Bài thực hành: member-A/B và store-X/Y trên nhiều thiết bị

### 48.1. Fixture và giả định cố định

Đây là **một tình huống giả lập tự chứa**, không phải dữ liệu thật. Tất cả mốc thời gian dưới đây xảy ra **15/12/2026, UTC+7**. Không có purchases/refunds/renewals khác ngoài sự kiện được nêu.

**Tài khoản ứng dụng:**
- `member-A`: chủ sở hữu giao dịch lịch sử, được backend cấp Premium và gói công cụ.
- `member-B`: một người dùng khác, không được phép đọc dữ liệu/tính năng riêng của A nếu chưa tự có quyền hợp lệ.

**Tài khoản cửa hàng và thiết bị:**
- Android D1: Google Play account **play-X** (đã mua từ trước), ban đầu đăng nhập app **member-A**.
- Android D2: Play account **play-Y**, app **member-A** khi nêu.
- iPhone I1: Apple Account **apple-X**, app **member-A**.
- iPhone I2: Apple Account **apple-Y**, app **member-B**.
- Các store accounts X/Y là tên giả của từng store; `play-X` không liên quan `apple-X` dù cùng ký hiệu X.

**Giao dịch đã tồn tại từ trước T0:**

| Purchase source | Identity | Product | Backend owner | Trạng thái |
|---|---|---|---|---|
| Google Play / play-X | token `gp-101` | `premium_monthly` | member-A | ACTIVE, paid access until **15/01/2027 00:00 UTC** |
| Apple / apple-X | original tx `ap-501` | `pro_toolkit` non-consumable | member-A | ACTIVE đến khi có revoke |
| Google Play / play-X | token `gp-coin-301` | 200 coins consumable | member-A | Đã consume, backend credited 200 và spent 70, balance **130** |

**Backend rules trong fixture:**

1. `gp-101` là subscription lineage **chỉ gắn member-A**, không thể cấp member-B bằng một thao tác restore; backend có unique ownership check.
2. `ap-501` gắn member-A; Apple Account apple-X có thể thấy trong `currentEntitlements` trước khi refund. `pro_toolkit` là quyền riêng với Premium.
3. `gp-coin-301` đã consume, không có trong owned query; backend ledger có balance 130 thuộc member-A.
4. **Premium được dùng cross-platform trên cùng app account** theo chính sách giả định của sản phẩm và các điều kiện store đã được đáp ứng; một Play subscription không xuất hiện trong StoreKit inventory.
5. Store API verification/ownership được backend thực hiện đúng và idempotent; nếu backend trả lỗi conflict cho một token đã thuộc owner khác, nó **không cấp entitlement** cho requester.
6. `gp-202` sẽ xuất hiện ở timeline như một purchase **one-time BASIC_ADDON** hoàn toàn mới cho member-B từ play-Y; nó **không cấp PREMIUM**.
7. `ap-501` sẽ bị Apple refund/revoke trong timeline, nên quyền TOOLKIT của A bị thu hồi, nhưng **không liên quan** Premium Play của A.
8. Tất cả app sessions/request callbacks trong timeline được ghi chính xác; không có giao dịch ẩn hoặc kết quả ngầm.

### 48.2. Timeline T0–T22

| Mốc | Giờ | Sự kiện |
|---|---|---|
| T0 | 08:00 | Backend đã có member-A: **PREMIUM_ACTIVE** từ `gp-101`, **TOOLKIT_ACTIVE** từ `ap-501`, coins balance **130**. member-B chưa có quyền nào. |
| T1 | 08:02 | Android D1 cài lại app; app member-A, Play play-X; app fetch `/me/entitlements`, thấy Premium và Toolkit/coins của A theo backend. |
| T2 | 08:03 | D1 `queryPurchasesAsync(SUBS)` thấy `gp-101` PURCHASED; `INAPP` **không thấy** consumable đã consume `gp-coin-301`. |
| T3 | 08:04 | Backend xác minh `gp-101` vẫn valid và đã gắn A; xử lý restore **idempotent**, Premium A vẫn một grant. |
| T4 | 08:08 | Android D1 member-A logout, member-B login, vẫn dùng Play **play-X**. Backend B không có Premium. |
| T5 | 08:09 | D1 query thấy `gp-101` qua play-X nhưng member-B gửi claim; backend trả **409 OWNED_BY_OTHER_APP_ACCOUNT**. Không grant Premium B, không lộ email owner A. |
| T6 | 08:12 | Android D2 dùng Play **play-Y**, app **member-A**. `queryPurchasesAsync` không thấy `gp-101`; backend A vẫn xác nhận Premium active nên A có quyền theo cross-device policy. |
| T7 | 08:15 | iPhone I1 Apple **apple-X**, app **member-A**; `Transaction.currentEntitlements` thấy `ap-501` TOOLKIT; backend A xác minh và giữ Toolkit active. |
| T8 | 08:16 | I1 StoreKit **không có** Play token `gp-101`, nhưng backend member-A trả Premium valid; I1 cho A dùng Premium theo cross-platform policy. |
| T9 | 08:20 | iPhone I2 Apple **apple-Y**, app **member-B**. `currentEntitlements` trống; backend B chưa có quyền, không grant. |
| T10 | 08:25 | member-A trên I1 bấm nút **Khôi phục giao dịch**; `AppStore.sync()` thành công, `currentEntitlements` vẫn có `ap-501`. Không tạo purchase mới, không cộng TOOLKIT hai lần. |
| T11 | 08:30 | Apple phát bằng chứng **refund/revoke `ap-501`**. Backend xác minh và cập nhật member-A **TOOLKIT_REVOKED**, nhưng **PREMIUM_ACTIVE** từ Play giữ nguyên. |
| T12 | 08:34 | I1 sync/refresh, không còn `ap-501` trong current entitlements; UI gỡ TOOLKIT của A theo backend. |
| T13 | 08:40 | Người dùng từ Play account play-X **hủy auto-renew** của `gp-101`, nhưng paid expiry vẫn **15/01/2027 00:00 UTC**. Backend vẫn **PREMIUM_ACTIVE** của member-A đến expiry. |
| T14 | 08:42 | Trên D1, user vẫn ở app member-B; Play 9.2.1 cho phép action RESTORE đối với `gp-101` đã hủy nhưng chưa hết hạn. **App B không hiển thị quyền quản lý giao dịch đã gắn A và không dùng action để chuyển Premium sang B**. |
| T15 | 08:45 | Người sở hữu Play account play-X bật lại auto-renew `gp-101` qua **Google Play subscriptions center** (ngoài app B); Play xác nhận RESTORE, **purchase token vẫn `gp-101`**. Backend reconcile: vẫn một Premium grant cho member-A, không grant B. |
| T16 | 08:50 | D1 member-B tiếp tục yêu cầu “Khôi phục quyền đã mua” với `gp-101`; backend vẫn 409 vì owner A. Hệ thống hướng user đăng nhập A hoặc support, không tiết lộ thông tin A. |
| T17 | 09:00 | Trên Android D2, member-A **logout**, member-B **login** với Play play-Y, sau đó khởi tạo mua `basic_addon` mới với token **`gp-202`**, trạng thái **PENDING**. Backend chưa cấp BASIC_ADDON. |
| T18 | 09:05 | Store báo `gp-202` chuyển **PURCHASED**; backend verify, thấy token mới chưa claim, atomically cấp **BASIC_ADDON** cho member-B **một lần** và acknowledge sau fulfillment. |
| T19 | 09:06 | D2 gửi lại `gp-202` do callback trùng. Backend trả idempotent success, **không** cấp BASIC lần hai. |
| T20 | 09:10 | Android D2 member-B logout, member-A login. Backend A có PREMIUM_ACTIVE và coins 130; cache/entitlement BASIC của B không được hiển thị cho A. |
| T21 | 09:15 | iPhone I2 Apple apple-Y: member-B logout rồi member-A login. StoreKit apple-Y **không thấy `ap-501`**; backend A vẫn có PREMIUM_ACTIVE từ Play nhưng TOOLKIT đã revoked. Không khôi phục `ap-501` đã hoàn tiền. |
| T22 | 09:20 | Kết luận backend: A **Premium active, Toolkit revoked, coins 130**; B **BASIC_ADDON active, không Premium**. `gp-101` chỉ grant A; `gp-202` chỉ grant B; không có transfer owner. |

### 48.3. Các ranh giới cần giữ

- T2 Play query không thấy `gp-coin-301` **vì consumable đã consume**; không suy balance = 0.
- T5 và T16 backend 409 là **owner conflict**, không phải thanh toán thất bại hoặc token invalid.
- T6/T8/T21 backend entitlement A cho phép Premium **không phụ thuộc** StoreKit/Play inventory trên OS mới, vì fixture đã cho cross-platform policy.
- T10 `AppStore.sync()` **không** tạo purchase mới.
- T11 Apple refund `ap-501` **không** hủy `gp-101` Google subscription.
- T13 user tắt auto-renew **không** đồng nghĩa mất Premium ngay.
- T14–T15 Play RESTORE **chỉ bật lại gia hạn**, không khôi phục inventory và không chuyển quyền B.
- T17 `PENDING` không grant BASIC_ADDON; T18 `PURCHASED` + backend verify mới grant.
- T19 trùng token không được cấp thêm.
- T20–T21 cache và owner được cô lập theo app account/session.

## 49. Câu hỏi thực hành

### A. Danh tính và khôi phục

1. T0 có những purchase evidences nào, thuộc các app accounts nào? `member-B` được Premium không?
2. T1–T3, việc Android D1 cài lại có làm `gp-101` mất hiệu lực không? Vì sao backend không cần tạo grant thứ hai?
3. T2, vì sao Play owned `INAPP` không thấy `gp-coin-301` nhưng backend balance của member-A vẫn bằng 130?
4. T4–T5, cùng Play account `play-X`, tại sao `member-B` không thể nhận Premium bằng `gp-101`?
5. T5, HTTP/backend status 409 nên được diễn giải là **invalid payment**, **store error** hay **owner conflict**?
6. T6, khi D2 dùng `play-Y` không có `gp-101`, nhưng app login `member-A`, có quyền Premium không trong fixture? Căn cứ nào?
7. T7–T8, iPhone I1 dùng `apple-X`, tại sao StoreKit thấy `ap-501` nhưng không thấy token Google `gp-101`, mà A vẫn dùng được Premium?
8. T9, iPhone I2 `apple-Y`, app `member-B`: có quyền nào tự phát sinh chỉ vì đã cài app không?
9. T10, `AppStore.sync()` có tạo một giao dịch tính tiền mới không? Vì sao không cộng lại TOOLKIT?
10. T11–T12, việc Apple refund/revoke `ap-501` làm thay đổi quyền nào? Có hủy Premium Play không?
11. T13, Google subscription `gp-101` bị hủy auto-renew nhưng còn paid expiry. User A nên nhìn thấy trạng thái quyền gì?
12. T14, tại sao app B **không nên** hiện nút quản lý `gp-101` dù Play account X có action RESTORE?
13. T15, action RESTORE trong Google Play subscriptions center nghĩa là gì và có đổi purchaseToken/owner không?
14. T16, khi backend vẫn 409 với B, thao tác khắc phục nào hợp lệ? Có thể tiết lộ email account A không?
15. T17–T18, trạng thái nào của `gp-202` mới đủ điều kiện cấp BASIC_ADDON? Vai trò backend verification?
16. T19, tại sao callback mua `gp-202` trùng không tạo BASIC_ADDON thứ hai?
17. T20, user A trên D2 có được dùng BASIC của B không? Có được xem coins của A không?
18. T21, StoreKit apple-Y trống; A có mất Premium Play không? TOOLKIT có được restore không?
19. T22, liệt kê các entitlement active/revoked cuối cùng của A và B. Có bao nhiêu grants Premium và BASIC_ADDON đang active?
20. Nêu hai ví dụ **restore quyền truy cập** khác với **chuyển ownership**, và một ví dụ **Family Sharing** mà không được gộp với ownership gốc.

### B. Phép tính và logic thời gian

21. Tính balance từ 200 coins đã credit, 70 đã dùng; nếu T2 xử lý duplicate transaction lần nữa thì balance **sai** sẽ thành bao nhiêu khi app cộng thêm 200?
22. Tính thời gian từ cài lại D1 **08:02** đến backend xác nhận restore **08:04**.
23. Tính khoảng từ Google auto-renew cancelled lúc **08:40** tới user bật lại auto-renew **08:45**.
24. Tính thời gian `gp-202` từ **PENDING 09:00** tới **PURCHASED + verified 09:05**.
25. Tính từ T0 **08:00** tới T22 **09:20**; có bao nhiêu **purchase tokens Google** khác nhau (bao gồm consumable đã consume) trong fixture?
26. Tại T22, tính số **app accounts** có PREMIUM_ACTIVE và số app accounts có BASIC_ADDON_ACTIVE; tại sao không được cộng số lượt query vào số entitlement owners?
27. Store owner conflict được quan sát **hai lần** với cùng `gp-101` ở T5/T16. Có phải **hai purchases** hay hai claim attempts? Nêu unique keys.

### C. Thiết kế, hỗ trợ và QA

28. Viết lại câu sai: “Cùng Google account nên dù login member-B vẫn chắc chắn được Premium của member-A”.
29. Viết lại câu sai: “Bấm Restore trên iOS sẽ luôn gọi AppStore.sync() ở mỗi lần app mở và trả lại coins đã dùng”.
30. Viết lại câu sai: “Play Billing RESTORE 9.2.1 giúp lấy lại mọi giao dịch sau đổi máy”.
31. Mô tả cách backend nhận một purchase token mới, kiểm status/product/owner, claim atomically, acknowledge sau fulfillment và bảo vệ qua retry.
32. Thiết kế lời nhắn UI cho 409 owner conflict không tiết lộ account A, có đường hỗ trợ.
33. Chọn tối thiểu **15** ca `IP-xx` cho quy trình QA, bắt buộc có: reinstall, restore iOS, Play query, PENDING, consume, owner mismatch, grace/hold, refund, `linkedPurchaseToken`, cross-platform và privacy.
34. Làm thế nào kiểm tra một cửa hàng báo “không có current purchases” mà không tự coi user đang nói dối hoặc đã mất quyền?
35. Nếu business cho phép chuyển quyền A→B, backend cần xác minh và ghi audit nào? Tại sao không thể lấy UUID `appAccountToken` mới để tự hợp thức chuyển?

### Bài cần nộp

1. Một bảng **T0–T22** có app account hiện tại, store account, token/transaction evidence, kết quả backend, entitlement cuối và UI message ngắn.
2. Một bảng ownership keys/lineage: `gp-101`, `gp-coin-301`, `ap-501`, `gp-202`.
3. Câu trả lời 35 câu, đặc biệt tách Play **RESTORE management** với **restore purchases inventory**.
4. Một runbook điều tra owner mismatch và test plan có trạng thái ban đầu **NOT RUN**; không gọi lỗi API là thất bại tài chính khi không đủ bằng chứng.

## 50. Đáp án tự đối chiếu

<details>
<summary>Mở đáp án sau khi đã tự giải timeline T0–T22 và tính các phép đếm</summary>

### A. Đáp án tình huống

**1.** T0 có `gp-101` subscription PREMIUM Play của A, `ap-501` non-consumable TOOLKIT Apple của A, `gp-coin-301` consumable đã consume thuộc A còn balance 130. B chưa có entitlement nào.

**2.** Cài lại D1 không revoke store purchase. Play trả `gp-101`; backend đã có unique purchase ownership A và entitlement A, nên xử lý restore **idempotent** và giữ một grant Premium. Không tạo `gp-101` mới hoặc subscription thứ hai.

**3.** `gp-coin-301` đã consume nên không còn trong owned inventory Play query; backend ledger ghi +200 một lần và -70, số dư **130**. Không lấy query rỗng làm số dư 0.

**4.** Store `play-X` có `gp-101`, nhưng **app account owner** đã là `member-A`. B không trở thành A chỉ vì cùng store account.

**5.** Đây là **owner conflict** (`OWNED_BY_OTHER_APP_ACCOUNT`), không phải store/charge failure. B không được grant Premium và không được nhận email A từ response.

**6.** Có, theo fixture. Backend member-A còn Premium active từ Play, cho dùng cross-platform/multi-device. Play-Y không thấy token gp-101 chỉ nói về inventory Play đang query, không làm backend A mất quyền.

**7.** StoreKit iOS đọc giao dịch Apple `ap-501`, không thể truy vấn một token Google. Backend member-A đã xác minh Premium từ `gp-101`, nên iOS có thể mở Premium theo chính sách cross-platform.

**8.** Không. member-B không có quyền, apple-Y current entitlements trống. Cài app không tạo entitlement.

**9.** Không. `AppStore.sync()` đồng bộ giao dịch App Store theo hành động chủ động. `ap-501` đã claim cho A; query lại không tạo purchase mới hoặc nhân đôi grant.

**10.** TOOLKIT của A bị revoke theo Apple `ap-501`; Premium vẫn active vì đến từ Google `gp-101`, là một giao dịch khác. Không có lý do thu hồi Premium Play chỉ vì refund Apple TOOLKIT.

**11.** A vẫn **PREMIUM_ACTIVE đến paid expiry**; label “Đã dừng gia hạn — dùng Premium đến ngày …” là phù hợp. Canceled auto-renew không đồng nghĩa expired/revoked.

**12.** App session B không phải owner entitlement. Dù `purchase.availableSubscriptionManagementActions` có RESTORE, app B không được cung cấp UI quản lý quyền A chỉ vì Play X đang login, trừ cơ chế được phép với authorization riêng.

**13.** Trong Play Billing 9.2.1, RESTORE management **bật lại auto-renew của subscription đã hủy nhưng còn hạn**. Token gp-101 vẫn giữ; backend owner A không đổi và không cấp grant cho B.

**14.** Hướng người dùng đăng nhập app account đã mua (A) nếu họ kiểm soát, hoặc support policy xác minh chuyển quyền. Không tiết lộ email/nickname owner A cho B khi chưa xác thực.

**15.** `PENDING` ở T17 không grant. T18 `PURCHASED`, server xác minh token/product/package/owner hợp lệ rồi cấp BASIC_ADDON cho B một lần và acknowledge sau fulfillment.

**16.** T19 là duplicate callback cùng `gp-202`; unique key store+purchaseToken đã tồn tại, server trả idempotent và không cộng thêm entitlement.

**17.** A không được dùng BASIC của B. A có thể xem **coins 130** của chính A từ backend ledger, đồng thời có Premium active. Client phải xóa/cô lập entitlement/cache B khi logout.

**18.** A **không mất Premium Play** vì StoreKit apple-Y trống; backend Premium A vẫn active. TOOLKIT `ap-501` đã refunded/revoked tại T11 nên **không** thể restore, kể cả user đổi lại apple-X nếu store đã revoke.

**19.** T22: `member-A`: PREMIUM_ACTIVE (gp-101), TOOLKIT_REVOKED (ap-501), coins 130 (gp-coin-301). `member-B`: BASIC_ADDON_ACTIVE (gp-202), **không Premium**. Tổng active Premium grants = **1**, active BASIC_ADDON grants = **1**. Không có transfer owner.

**20.** Restore 1: D1 cài lại và owner A dùng gp-101 đã claim; restore 2: iOS I1 lấy lại TOOLKIT từ ap-501 trước refund. Transfer sẽ là việc backend đổi owner gp-101 từ A sang B (bị chặn trong fixture). Family Sharing là một **grant chia sẻ bổ sung** của sản phẩm eligible, không phải việc B trở thành purchaser/owner của original transaction A.

### B. Đáp án tính toán

| Câu | Phép tính | Kết quả |
|---|---|---|
| 21 | 200 credit - 70 spent | **130 coins** |
| 21 sai nếu duplicate | 130 + 200 | **330 coins** (sai) |
| 22 | 08:04 - 08:02 | **2 phút** |
| 23 | 08:45 - 08:40 | **5 phút** |
| 24 | 09:05 - 09:00 | **5 phút** |
| 25 thời gian | 09:20 - 08:00 | **80 phút** |
| 25 tokens | gp-101, gp-coin-301, gp-202 | **3 tokens Play** |
| 26 | PREMIUM A; BASIC B | **1 account Premium, 1 account BASIC** |
| 27 | 409 T5 và T16 | **2 claim attempts**, 1 purchase `gp-101` |

**Các lượt Play query** T2, T5 hoặc T16 không phải các giao dịch tài chính mới, cũng không phải số grants. `gp-coin-301` đã consume vẫn là một purchase token lịch sử trong backend dù không nằm trong current query.

### C. Đáp án thiết kế

**28.** “Store đang có giao dịch này nhưng quyền dùng đã liên kết một tài khoản ứng dụng khác. Hãy đăng nhập tài khoản đã sử dụng khi mua hoặc liên hệ hỗ trợ để xác minh.”

**29.** “Ứng dụng tự đối chiếu `currentEntitlements` khi cần; nút Restore chủ động có thể gọi `AppStore.sync()`. Consumable đã sử dụng được quản lý theo số dư server, không tự hồi lại xu đã tiêu.”

**30.** “Play Billing 9.2.1 RESTORE management chỉ hoàn tác hủy auto-renew trước hạn. Khi đổi máy, app truy vấn owned purchases rồi backend xác minh và khôi phục quyền app account hợp lệ.”

**31.** Backend nhận authenticated request + token, verify Google/Apple, check product/package/bundle/environment/purchase status/expiry/revoke/lineage, đối chiếu owner/obfuscated hints, atomic unique claim+entitlement revision; acknowledge/consume khi fulfillment hợp lệ. Retry cùng key idempotent, không grant hai lần.

**32.** “Giao dịch đã được liên kết với tài khoản ứng dụng khác. Để bảo vệ quyền mua, chúng tôi chưa thể chuyển tự động. Bạn có thể đăng nhập tài khoản đã dùng khi mua hoặc yêu cầu hỗ trợ xác minh.” Không kèm email owner.

**33.** Một tập 15 ca: IP-01, IP-03, IP-05, IP-07, IP-11, IP-13, IP-15, IP-22, IP-35, IP-38, IP-39, IP-48, IP-51, IP-52, IP-65, IP-69, IP-74, IP-77. Đây là **18 gợi ý**, đáp ứng tối thiểu; mặc định **NOT RUN**.

**34.** Kiểm store account context, product type/consumed vs owned, trạng thái pending/expired/suspended, lỗi billing connection, permission/SDK configuration và backend entitlement A. Kết luận “không tìm thấy ở cửa hàng hiện dùng” chứ không “không tồn tại”.

**35.** Quy trình phải verify quyền kiểm soát A và B theo policy, purchase lineage chưa revoked, chống fraud, confirm consent, revoke A và grant B atomically, lưu audit, invalidate cached sessions. `appAccountToken` là correlation UUID; đổi UUID một mình không trao quyền hoặc xóa owner binding.

### Bảng ownership tổng kết

| Purchase key | Store | Bằng chứng/lifecycle | Backend owner | Quyền cuối |
|---|---|---|---|---|
| `gp-101` | Google Play / play-X | ACTIVE, canceled rồi RESTORE auto-renew, token không đổi | member-A | PREMIUM_ACTIVE A |
| `gp-coin-301` | Google Play / play-X | Consumable đã consume | member-A | Ledger A = 130 coins |
| `ap-501` | App Store / apple-X | Non-consumable bị refund/revoke | member-A (historical) | TOOLKIT_REVOKED |
| `gp-202` | Google Play / play-Y | PENDING → PURCHASED verified/acknowledged | member-B | BASIC_ADDON_ACTIVE B |

**Không có** bằng chứng nào để chuyển gp-101 sang B hoặc dùng gp-202 để mở Premium. App Store không trả Play token, và Google Play không trả original Apple transaction.

## 51. Unit tests cho ownership, idempotency và quyền truy cập

### Kotlin: reducer bảo vệ một store purchase chỉ có một owner

~~~kotlin
enum class StorePurchaseState {
    PENDING, PURCHASED, REVOKED, EXPIRED, UNKNOWN
}

data class PurchaseClaimEvidence(
    val purchaseKey: String,
    val verifiedByStoreBackend: Boolean,
    val storeState: StorePurchaseState,
    val alreadyBoundAppAccount: String?
)

enum class ClaimDecision {
    GRANT_TO_REQUESTER,
    ALREADY_GRANTED_TO_REQUESTER,
    OWNED_BY_DIFFERENT_APP_ACCOUNT,
    WAIT_FOR_COMPLETED_PAYMENT,
    NOT_CURRENTLY_ENTITLED,
    NEEDS_STORE_VERIFICATION
}

fun decideClaim(
    evidence: PurchaseClaimEvidence,
    requesterAppAccount: String
): ClaimDecision {
    if (!evidence.verifiedByStoreBackend) {
        return ClaimDecision.NEEDS_STORE_VERIFICATION
    }

    if (evidence.storeState ==
        StorePurchaseState.PENDING) {
        return ClaimDecision.WAIT_FOR_COMPLETED_PAYMENT
    }

    if (evidence.storeState !=
        StorePurchaseState.PURCHASED) {
        return ClaimDecision.NOT_CURRENTLY_ENTITLED
    }

    return when (evidence.alreadyBoundAppAccount) {
        null -> ClaimDecision.GRANT_TO_REQUESTER
        requesterAppAccount ->
            ClaimDecision.ALREADY_GRANTED_TO_REQUESTER
        else ->
            ClaimDecision.OWNED_BY_DIFFERENT_APP_ACCOUNT
    }
}
~~~

**Giới hạn lớn:** đây là reducer **giản lược cho một lần claim**, không phải entitlement policy cuối cùng. Trong thực tế `CANCELED_BUT_ACTIVE`/grace, refunds, family sharing, line items, multi-seat, prepaid, replacement lineage và expiry được backend diễn giải từ authoritative store state. `PURCHASED` trong ví dụ chỉ là **đủ điều kiện tiếp tục kiểm entitlement**, không thay thế việc kiểm subscription lifecycle. Mọi quyết định `GRANT_TO_REQUESTER` vẫn cần unique DB transaction tránh race, không chỉ dựa vào kiểm tra trong memory.

### JUnit 4 ví dụ

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class PurchaseClaimPolicyTest {

    @Test
    fun sameOwnerIsIdempotent() {
        val result = decideClaim(
            PurchaseClaimEvidence(
                purchaseKey = "gp-101",
                verifiedByStoreBackend = true,
                storeState = StorePurchaseState.PURCHASED,
                alreadyBoundAppAccount = "member-A"
            ),
            requesterAppAccount = "member-A"
        )
        assertEquals(
            ClaimDecision.ALREADY_GRANTED_TO_REQUESTER,
            result
        )
    }

    @Test
    fun playTokenMustNotBeClaimedByMemberB() {
        val result = decideClaim(
            PurchaseClaimEvidence(
                purchaseKey = "gp-101",
                verifiedByStoreBackend = true,
                storeState = StorePurchaseState.PURCHASED,
                alreadyBoundAppAccount = "member-A"
            ),
            requesterAppAccount = "member-B"
        )
        assertEquals(
            ClaimDecision.OWNED_BY_DIFFERENT_APP_ACCOUNT,
            result
        )
    }

    @Test
    fun pendingCannotGrant() {
        val result = decideClaim(
            PurchaseClaimEvidence(
                purchaseKey = "gp-202",
                verifiedByStoreBackend = true,
                storeState = StorePurchaseState.PENDING,
                alreadyBoundAppAccount = null
            ),
            requesterAppAccount = "member-B"
        )
        assertEquals(
            ClaimDecision.WAIT_FOR_COMPLETED_PAYMENT,
            result
        )
    }

    @Test
    fun revokedPurchaseCannotGrant() {
        val result = decideClaim(
            PurchaseClaimEvidence(
                purchaseKey = "ap-501",
                verifiedByStoreBackend = true,
                storeState = StorePurchaseState.REVOKED,
                alreadyBoundAppAccount = "member-A"
            ),
            requesterAppAccount = "member-A"
        )
        assertEquals(
            ClaimDecision.NOT_CURRENTLY_ENTITLED,
            result
        )
    }

    @Test
    fun unverifiedCannotGrantEvenIfNoOwner() {
        val result = decideClaim(
            PurchaseClaimEvidence(
                purchaseKey = "unverified-token",
                verifiedByStoreBackend = false,
                storeState = StorePurchaseState.PURCHASED,
                alreadyBoundAppAccount = null
            ),
            requesterAppAccount = "member-B"
        )
        assertEquals(
            ClaimDecision.NEEDS_STORE_VERIFICATION,
            result
        )
    }
}
~~~

Các ca này **chưa được chạy**. Chúng kiểm tra pure logic, không chứng minh StoreKit/Play Billing SDK đã hoạt động hoặc DB atomic claim đã chịu được truy cập đồng thời.

### Swift: policy tách khỏi StoreKit

~~~swift
enum RestoreEligibility: Equatable {
    case canClaim
    case alreadyOwnedHere
    case ownedElsewhere
    case awaitingVerification
    case noCurrentAccess
}

func classifyRestore(
    storeVerified: Bool,
    purchaseActive: Bool,
    existingOwner: String?,
    currentAppAccount: String
) -> RestoreEligibility {
    guard storeVerified else { return .awaitingVerification }
    guard purchaseActive else { return .noCurrentAccess }

    if existingOwner == nil { return .canClaim }

    return existingOwner == currentAppAccount
        ? .alreadyOwnedHere
        : .ownedElsewhere
}
~~~

~~~swift
// XCTest, nằm trong test target:
//
// XCTAssertEqual(
//     classifyRestore(
//         storeVerified: true,
//         purchaseActive: true,
//         existingOwner: "member-A",
//         currentAppAccount: "member-B"
//     ),
//     .ownedElsewhere
// )
~~~

Không nên đặt logic cấp quyền trong SwiftUI View `onAppear`: view có thể render nhiều lần và nhận result của phiên đăng nhập cũ. Đặt trong repository/use-case với session generation và backend verification.

### Test race cần backend thật hoặc integration DB

~~~text
T0: A và B cùng gửi claim(gp-101).
T1: Cả hai đã verify token valid.
T2: Unique constraint store+token chỉ cho một owner.
T3: A commit trước → grant Premium A.
T4: B nhận 409 → không grant, không leak A email.
T5: Retry của A → idempotent success, grant vẫn 1.
~~~

Kết quả race phải dựa vào **database transaction/unique index thật**, không một unit test thuần chọn thứ tự giả định.

## 52. Các phản mẫu phổ biến

| Phản mẫu | Tại sao sai | Hướng sửa |
|---|---|---|
| Restore = purchase flow mới | Có thể tính tiền lại | Query entitlements/owned purchases |
| StoreKit auto `AppStore.sync()` mỗi launch | Hộp thoại auth bất ngờ | Chỉ user-triggered |
| `currentEntitlements` trống = không mua bao giờ | Consumable/expired/refunded/account mismatch | Phân loại evidence |
| Không xem `.unverified` | Dễ grant sai | Chặn và điều tra verification |
| `.verified` = mọi app account đều được hưởng | Store verification khác backend ownership | Server claim policy |
| `originalTransactionId` mới mỗi renewal | Nhân đôi subscription | Stable lineage + per-event IDs |
| Dùng productID làm purchase identity | Người mua khác cũng có productID | Tx ID/token + owner |
| `appAccountToken` bằng email plaintext | Rò dữ liệu | Opaque UUID theo account |
| Đổi appAccountToken để claim account khác | Correlation không là transfer | Support ownership policy |
| Apple Family Sharing = chuyển owner | Là grant chia sẻ | OwnershipType + family policy |
| Consumable khôi phục bằng cộng lại mỗi purchase | Duplication currency | Idempotent server ledger |
| Dựa vào local `isPremium=true` vĩnh viễn | Refund/expiry/logout bị bỏ qua | Backend revision/TTL |
| `queryPurchaseHistoryAsync` trên Billing 9.x | API cũ đã removed | Query current + backend history |
| Query chỉ INAPP bỏ SUBS | Không thấy subscription | Query đúng cả hai types |
| Query lỗi rồi hiển thị “không có purchases” | Sai chẩn đoán | Retry/error state riêng |
| Google `purchaseState=PENDING` được mở Premium | Chưa thanh toán xong | Chờ PURCHASED |
| Acknowledge purchase pending | Sai lifecycle | Fulfill trước khi ack |
| Acknowledge = proof genuine | Acknowledge không verify owner | Server Developer API |
| `orderId` là unique key | Có thể null/không đúng renewal | Purchase token |
| Same token cấp cả A và B | Chiếm quyền/gian lận | Unique owner constraint |
| Ignore `linkedPurchaseToken` | Old/new grants trùng | Lineage migration |
| `obfuscatedAccountId` không set và đoán email | Không có account identity | Opaque hints + server history |
| Không bảo vệ raw purchaseToken | Token leakage/replay | Secure vault + redacted logs |
| Canceled auto-renew = expired tức thì | User mất access còn hạn | Respect expiry/entitlement |
| Grace period = mất quyền | Lỗi business rule | Giữ quyền theo policy |
| ON_HOLD = active | Cấp sai khi payment failed | Chặn benefit khi hold |
| Suspended purchase hiện ở query = active | Query có thể gồm suspended | Check isSuspended/backend |
| Restore Play 9.2.1 = tìm lại purchase sau đổi máy | Nhầm với cancel undo | Tách rõ quản lý và inventory |
| Google Play RESTORE management tạo token mới | Documentation nói token unchanged | Idempotent update |
| Apple purchase tự hiện trong Play query | Hai stores riêng | Cross-platform backend entitlement |
| Cross-platform entitlement không có policy | Rủi ro review/billing | Check storefront rules/product |
| Logout A không xóa cache premium A | B nhận quyền sai | Account-scoped cache |
| Support tự gán token sau ảnh hóa đơn | Có thể giả mạo | Verify store+both accounts+audit |
| Refund Apple toolkit làm thu hồi Google Premium | Hai dòng sản phẩm riêng | Source-aware entitlements |
| Không có entitlement là lỗi người dùng nói dối | Thiếu chứng cứ | Runbook, neutral UX |
| Log email owner khi conflict B | Lộ PII | Neutral “tài khoản khác” |
| Test sandbox Pass = production đã ổn hết | Sai môi trường | QA/monitoring riêng |

## 53. Checklist trước phát hành

### Kiến trúc/entitlement backend

- [ ] Tách app identity, store account, purchase transaction, device/installation.
- [ ] Có backend source-of-truth entitlement ledger theo account/feature/source.
- [ ] Có unique key cho Apple lineage và Google purchase tokens; không cấp trùng.
- [ ] Xác minh chữ ký/API, product, bundle/package, environment, expiry, revoke và quantity.
- [ ] Concurrency-safe claim bằng DB transaction/unique index, không check-then-insert.
- [ ] Owner conflict trả neutral error (409), không tiết lộ danh tính account khác.
- [ ] Cùng owner retry là idempotent; renewals và replacements nối đúng lineage.
- [ ] Consumable được credit một lần, debit vào server ledger, không khôi phục đã tiêu.
- [ ] Refund/revoke/cancel/expire/grace/hold/pause cập nhật quyền đúng thời điểm.
- [ ] Server notifications RTDN/App Store V2 có validation, dedup và reconciliation.
- [ ] `GET /me/entitlements` trả revision, source, verifiedAt và accessUntil.
- [ ] Policy cross-platform/multi-seat/Family Sharing/transfer được định nghĩa và công bố.
- [ ] Data retention/transfer audit đảm bảo quyền riêng tư.

### iOS/StoreKit 2

- [ ] `Transaction.currentEntitlements` được đọc trong initial/login flow phù hợp.
- [ ] Chỉ xử lý `.verified` thành candidate, backend owner check trước grant.
- [ ] `Transaction.updates` observer có lifecycle/cancellation đúng.
- [ ] Có nút Restore Purchases rõ ràng cho user.
- [ ] Chỉ gọi `AppStore.sync()` theo yêu cầu chủ động của user.
- [ ] `appAccountToken` UUID ổn định khi khởi tạo mua mới, không chứa PII.
- [ ] `originalID` nối renewal lineage; `id` dùng cho event idempotency.
- [ ] Family Sharing grant khác purchase owner, xử lý revoke.
- [ ] Non-consumable vs consumable vs non-renewing có restore path khác nhau.
- [ ] App Store Server API/JWS và Notifications V2 được đối chiếu.
- [ ] Sandbox/production, App Store account mismatch, TestFlight/StoreKit testing được kiểm.
- [ ] Transaction finish/fulfillment không xảy ra trước xử lý an toàn theo contract.

### Android/Google Play Billing

- [ ] Billing Library version tương thích; nếu 9.2.1, không dùng APIs đã removed.
- [ ] Một BillingClient hoạt động phù hợp lifecycle + auto reconnect hoặc retry.
- [ ] Query cả `SUBS` và `INAPP` khi khôi phục inventory.
- [ ] Phân biệt query error/empty/valid candidates.
- [ ] Cân nhắc query suspended theo điều kiện và **không** grant suspended.
- [ ] PENDING không grant/acknowledge; PURCHASED còn phải backend verify.
- [ ] Purchase token là key, không dùng orderId nullable làm primary.
- [ ] `getProductsList`/per-item quantities trên 9.2.1 được dùng đúng.
- [ ] `obfuscatedAccountId`/profile không có raw PII và không là authorization.
- [ ] `linkedPurchaseToken` xử lý upgrade/downgrade/resubscribe đúng owner.
- [ ] Acknowledge/consume đúng sau fulfillment; không lặp mù.
- [ ] RTDN + `subscriptionsv2.get`/products verify và Voided Purchases được triển khai.
- [ ] Google Play RESTORE management chỉ dùng khi action available trước expiry.
- [ ] Store account X khác app account A được hướng dẫn đúng, không tự transfer.
- [ ] Sandbox/license tester với payment pending, cancel, grace, hold, expired và revoked.

### UX/bảo mật/QA

- [ ] Restore không tạo thanh toán mới và không chạy purchase flow ngầm.
- [ ] Không nói “khôi phục thành công” nếu chỉ provider query success.
- [ ] Màn hình có đang kiểm tra, không tìm thấy, conflict, expired/revoked, retryable.
- [ ] Lỗi 409 không tiết lộ app account owner khác.
- [ ] Logout/user switch dọn cache entitlement riêng và chặn late callback.
- [ ] Trên đổi OS, backend entitlement được dùng theo policy, không tự đòi token store khác.
- [ ] Offline state có TTL/owner/verifiedAt, không giữ Premium vĩnh viễn khi chưa xác minh.
- [ ] Không log raw Google token, Apple JWS, app account email hoặc payment metadata PII.
- [ ] VoiceOver/TalkBack, font scale, đọc trạng thái/nhấn Restore/hỗ trợ accessible.
- [ ] Unit test idempotency + owner conflict; integration concurrent DB claim.
- [ ] Test A/B/X/Y store accounts cùng và khác thiết bị; reinstall, refund và transfer.
- [ ] Chưa chạy test thì **NOT RUN**, không báo PASS vì đã có code minh họa.
- [ ] Đối chiếu chính sách Apple/Google hiện tại theo từng storefront trước phát hành.

## 54. Tài liệu chính thức và nguồn tham khảo

**Thời điểm tra cứu:** 15/12/2026. Các API, chính sách thanh toán, Play Billing version và account linking có thể thay đổi. Đoạn Swift/Kotlin trong bài là **ví dụ đào tạo chưa build/chạy trong project được giao**. Nội dung policy chỉ là hướng dẫn kỹ thuật, không thay thế việc kiểm review/payment rules theo khu vực và loại sản phẩm.

### Apple — StoreKit, giao dịch, restore và backend

- [Apple StoreKit — Transaction.currentEntitlements](https://developer.apple.com/documentation/storekit/transaction/currententitlements): danh sách current entitlements, bao gồm non-consumables và subscription phù hợp, loại trừ refunded/revoked/consumables.
- [Apple StoreKit — AppStore.sync()](https://developer.apple.com/documentation/storekit/appstore/sync()): đồng bộ lại theo **user-initiated action**, không cần chạy tự động mỗi launch.
- [Apple StoreKit — Transaction](https://developer.apple.com/documentation/storekit/transaction): properties, `updates`, `unfinished`, `all`, verified transactions và `finish`.
- [Apple StoreKit — Transaction.originalID](https://developer.apple.com/documentation/storekit/transaction/originalid): original transaction lineage và renewal.
- [Apple StoreKit — appAccountToken](https://developer.apple.com/documentation/storekit/transaction/appaccounttoken): tương quan transaction với app account.
- [Apple StoreKit — PurchaseOption.appAccountToken](https://developer.apple.com/documentation/storekit/product/purchaseoption/appaccounttoken(_:)): UUID trong purchase flow mới.
- [Apple App Store Server API — Set App Account Token](https://developer.apple.com/documentation/appstoreserverapi/set-app-account-token): cập nhật correlation token trong trường hợp hợp lệ, không là chuyển owner vô điều kiện.
- [Apple App Store Server API](https://developer.apple.com/documentation/appstoreserverapi): transaction history, subscription status và server verify.
- [Apple App Store Server Notifications V2](https://developer.apple.com/documentation/appstoreservernotifications): renew/refund/expire/grace/revoke events.
- [Apple — Offering, completing and restoring in-app purchases](https://developer.apple.com/documentation/storekit): StoreKit flows và testing.
- [Apple — Family Sharing In-App Purchases](https://developer.apple.com/documentation/storekit/supporting-family-sharing-in-your-app): entitlement chia sẻ và ownership.
- [Apple — Testing In-App Purchases](https://developer.apple.com/documentation/storekit/testing-in-app-purchases-with-sandbox): Sandbox/TestFlight/StoreKit testing.
- [Apple — App Review Guidelines, 3.1.3(b) Multiplatform Services](https://developer.apple.com/app-store/review/guidelines/#multiplatform-services): điều kiện truy cập sản phẩm mua trên nền tảng khác.

### Google — Play Billing và trạng thái thuê bao

- [Google Play Billing — Release notes](https://developer.android.com/google/play/billing/release-notes): Play Billing Library **9.2.1 (08/12/2026)** và các breaking changes.
- [Google Play Billing — Integrate Library](https://developer.android.com/google/play/billing/integrate): BillingClient, query purchases, verification/acknowledgment, pending.
- [Google Play Billing — Security best practices](https://developer.android.com/google/play/billing/security): server verification, purchase token, owner hints, idempotency, ack/consume.
- [Google Play Billing — Subscriptions](https://developer.android.com/google/play/billing/subscriptions): plans, offers, upgrades/downgrades và linkedPurchaseToken.
- [Google Play Billing — Subscription lifecycle](https://developer.android.com/google/play/billing/lifecycle/subscriptions): cancel, grace, hold, pause, recover và expire.
- [Google Play Billing — Subscription management actions](https://developer.android.com/google/play/billing/subscription-management-actions): **RESTORE = undo cancellation before expiration** trên Play Billing 9.2.1+, khác restore inventory after reinstall.
- [Google Play Billing — QueryPurchasesParams.Builder](https://developer.android.com/reference/com/android/billingclient/api/QueryPurchasesParams.Builder): `includeSuspendedSubscriptions`.
- [Google Play Billing — Purchase API](https://developer.android.com/reference/com/android/billingclient/api/Purchase): purchaseToken, productsList, accountIdentifiers, suspended, management actions.
- [Google Play Developer API — Subscriptions v2](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.subscriptionsv2/get): xác minh subscription status server-side.
- [Google Play Billing — Real-time Developer Notifications](https://developer.android.com/google/play/billing/rtdn-reference): backend lifecycle events.
- [Google Play Billing — Test your integration](https://developer.android.com/google/play/billing/test): license testers, pending payments, renewal/refund scenarios.

### Security, policy và accessibility

- [OWASP MASVS](https://mas.owasp.org/MASVS/): lưu trữ bảo mật, quyền truy cập, authorization.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): kiểm thử mobile payment, sâu về token và race.
- [Apple — Accessibility](https://developer.apple.com/accessibility/): VoiceOver, Dynamic Type.
- [Android — Accessibility](https://developer.android.com/guide/topics/ui/accessibility): TalkBack và ngữ cảnh thao tác.
- [Google Play Developer Policy](https://support.google.com/googleplay/android-developer/answer/9858738): payments policy và các trường hợp áp dụng.

### Những điều cần xác minh khi nâng cấp

1. Play Billing version trên app đúng API reference; 9.2.1 khác 7.x/8.x ở methods/getProductsList/management actions.
2. StoreKit/iOS deployment target và điều kiện Sandbox/production.
3. Subscription lifecycle/grace/hold/renew/resubscribe theo sản phẩm đang bán.
4. Account linking, Family Sharing, seat licensing và transfer policy có được store/storefront cho phép không.
5. Backend token/JWS verification, retry/idempotency, audit và privacy.
6. Restore UX với tài khoản app A/B, store X/Y, cài lại và đổi hệ điều hành.

## 55. Kết luận

**Khôi phục quyền mua là khôi phục một entitlement hợp lệ cho đúng người sử dụng, không phải sao chép trạng thái “đã mua” giữa các tài khoản hoặc tạo giao dịch tính tiền mới.** Khi cài lại hay đổi thiết bị, store vẫn có thể lưu giao dịch, nhưng backend còn phải quyết định transaction đó thuộc app account nào và còn quyền gì.

Mười nguyên tắc cần nhớ:

1. **Tách app account, store account, purchase evidence và device.** Không coi đăng nhập một hệ thống là đăng nhập tất cả.
2. **StoreKit 2 tự khôi phục phần lớn current entitlements**; nút `AppStore.sync()` chỉ chạy theo yêu cầu rõ ràng của người dùng.
3. **Play Billing dùng `queryPurchasesAsync` cho owned INAPP/SUBS**, với backend verification; không dùng history API cũ hoặc query error để kết luận mất mua.
4. **Play 9.2.1 RESTORE management** là hoàn tác hủy gia hạn còn hiệu lực, không phải restore inventory sau cài lại.
5. **Backend kiểm owner và tình trạng store**, dùng JWS/original transaction lineage hoặc purchaseToken và unique constraints, không grant A/B từ cùng một evidence.
6. **Consumables phải có server ledger**, không tự cộng lại coin đã tiêu sau khi cài mới.
7. **Canceled chưa chắc expired**; grace, hold, pause, refunded/revoked đều có access rules khác nhau.
8. **Cross-platform access đến từ backend và policy sản phẩm**, không có phép chuyển trực tiếp giao dịch Apple thành Google hay ngược lại.
9. **Không chuyển quyền âm thầm:** khi owner khác, hướng đăng nhập account cũ hoặc hỗ trợ xác minh; Family Sharing/seats là cơ chế grant riêng.
10. **Chỉ báo khôi phục thành công khi quyền thực sự hợp lệ**, giữ `UNKNOWN`/retry khi thiếu bằng chứng, bảo vệ PII/token và test nhiều tài khoản thật sự bằng sandbox.

Một thiết kế tốt giúp người dùng hiểu: **đã thanh toán tại cửa hàng nào, đang đăng nhập tài khoản ứng dụng nào, vì sao quyền chưa xuất hiện, có thể khôi phục bằng đường nào và khi nào cần hỗ trợ**. Trên cả Android và iOS, trọng tâm không nằm ở nút Restore mà ở **quy trình xác minh giao dịch, giữ đúng owner, chống cấp trùng và duy trì entitlement chính xác theo vòng đời thanh toán**.

</details>
