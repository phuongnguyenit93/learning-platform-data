# Đồng bộ quyền sử dụng giữa máy chủ và thiết bị với thời hạn, trạng thái ngoại tuyến và quy tắc thu hồi rõ ràng

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **giao dịch mua hàng**, **trạng thái thuê bao do Apple/Google quản lý**, **quyền sử dụng (entitlement) do dịch vụ cấp** và **bản quyền tạm lưu trên thiết bị**; không coi một cờ `isPremium=true` trong UI là bằng chứng mua hàng.
2. Thiết kế mô hình backend làm điểm quyết định entitlement, dựa trên dữ liệu mua hàng **được xác minh với App Store/Google Play**, thông báo từ cửa hàng và cơ chế đối soát định kỳ.
3. Biểu diễn các trạng thái **ACTIVE, GRACE, BILLING_RETRY, ON_HOLD, PAUSED, EXPIRED, REVOKED, UNKNOWN**, cùng lý do và thời điểm chuyển; hiểu việc **tắt gia hạn tự động** không nhất thiết thu hồi quyền ngay.
4. Tách **hạn thanh toán của thuê bao**, **hạn quyết định quyền trên server**, **hạn bản cấp phép ngoại tuyến** và **thời hạn bộ nhớ cache**; không cộng gộp thành một timestamp thiếu ngữ nghĩa.
5. Thiết kế **offline lease** có scope thiết bị/tài khoản/tính năng, version, `issuedAt/notBefore/expiresAt`, policy giới hạn và xác minh chữ ký khi phù hợp; làm rõ **không thể bảo đảm thu hồi tức thời trên thiết bị đã mất mạng**.
6. Xử lý **refund/chargeback/revocation, cancel auto-renew, restore purchases, upgrade/downgrade, grace period, billing retry, account hold, pause, family sharing** mà không tự suy diễn từ một callback UI.
7. Tổ chức Android **Google Play Billing Library**, `PurchasesUpdatedListener`, `queryPurchasesAsync`, purchase token và Google Play Developer API/Real-time Developer Notifications; chỉ cấp quyền sau khi backend xác minh, xử lý acknowledgement theo chính sách.
8. Tổ chức iOS **StoreKit 2** với `Transaction.updates`, `Transaction.currentEntitlements`, verified transactions, App Store Server API/Notifications V2 và `Transaction.finish()`; phân biệt local evidence với quyết định server.
9. Thiết kế giao thức đồng bộ entitlement chống **webhook trùng, đến sai thứ tự, độ trễ khi renewal, nhiều thiết bị và nhiều tài khoản**, có idempotency, revision và cache invalidation.
10. Viết ví dụ Kotlin/Swift và pseudocode server cho **refresh entitlement, hợp đồng snapshot, truy cập offline có thời hạn, feature gating, xử lý 401/403 và UI khi lease đã hết hạn**.
11. Xây ma trận kiểm thử có **mạng bị ngắt đúng lúc thu hồi**, đồng hồ máy bị chỉnh, app reinstall, đổi account, webhook mất, cửa hàng chậm trả lời, restore trên thiết bị khác và server không liên lạc được.
12. Lập chính sách UX minh bạch: người dùng thấy **đã trả phí đến ngày nào, đang offline, quyền chưa được xác minh, cần khôi phục, hay đã bị thu hồi**, không xóa dữ liệu đã tạo chỉ vì premium feature bị khóa.

Trong module **MOBILE_APPLICATION_DEVELOPMENT**, ứng dụng Android và iOS phải được thiết kế, kiểm thử và phát hành cùng với các giới hạn vòng đời, quyền truy cập, lưu trữ ngoại tuyến, SDK gốc và tác vụ nền. Bài thuộc chương **Mua hàng và thuê bao**. Trọng tâm không chỉ là gọi API thanh toán mà là bảo đảm **máy chủ và mọi thiết bị cùng hiểu quyền sử dụng của một tài khoản**, đồng thời mô tả trung thực khoảng bất định khi thiết bị không có mạng.

**Nguyên tắc chính:** *“Đã thanh toán”, “đang có quyền” và “thiết bị cho phép dùng tính năng ở chế độ ngoại tuyến” là ba kết luận khác nhau.* Quyền nghiệp vụ được server cấp theo chứng cứ có thể xác minh và policy; thiết bị chỉ giữ một **bản snapshot/lease có thời hạn**. Không có giao thức nào giúp server ngay lập tức lấy lại mọi quyền trên một điện thoại đang hoàn toàn offline.

## 1. Tình huống mở đầu: thuê bao Pro trên hai thiết bị

Ứng dụng ghi chú **Mobile Notes Pro** hoạt động trên Android/iOS. Người dùng có thể xem/sửa ghi chú miễn phí; gói Pro mở **xuất PDF, tìm kiếm nâng cao và đồng bộ nhiều thiết bị**. Ghi chú bản thân thuộc tài khoản ứng dụng, không tự biến mất khi gói hết hạn.

Các giả định **chỉ dành cho tình huống xuyên suốt**:

| Thuộc tính | Giá trị minh họa |
| --- | --- |
| Tài khoản ứng dụng | `acct-42`; người dùng có một thiết bị Android và một iPhone. |
| Product/group | `pro_monthly` trong catalog riêng từng store, map vào entitlement `PRO`. |
| Server entitlement | `ACTIVE` theo mua hàng đã xác minh; `paidThroughUtc` do dữ liệu store/policy quyết định. |
| Android device | `device-A`; có mạng lúc mua nhưng có thể mất mạng khi đang đi công tác. |
| iPhone | `device-B`; tiếp tục online, nhận trạng thái mới khi server cập nhật. |
| Offline lease | Tối đa **24 giờ** và **không vượt hạn quyền đã biết**, theo policy giả định của sản phẩm. |
| Độ nhạy cảm | Xuất PDF offline là tiện ích có thể cho dùng tạm; tải dữ liệu cloud mới cần server auth trực tiếp. |
| Thu hồi | Store có thể báo refund/revocation trong khi Android đã offline. |

Giả sử lúc **09:00 UTC ngày 10/12/2026**, Android nhận một lease còn hiệu lực tới **09:00 UTC ngày 11/12/2026**. Lúc **12:00 UTC ngày 10/12/2026**, người dùng được hoàn tiền và server **thu hồi quyền ngay theo policy**. iPhone online cập nhật sau khi server đối soát; Android vẫn offline.

**Điều có thể bảo đảm:** server ngừng chấp nhận API Pro của `acct-42` theo quyết định mới; iPhone sau khi đồng bộ sẽ thấy `REVOKED`. **Điều không thể bảo đảm:** Android không mạng biết refund lúc 12:00 và khóa ngay tức thì trước hạn lease mà nó đã được cấp. Nếu yêu cầu nghiệp vụ là **“thu hồi trong vài giây không ngoại lệ”**, tính năng đó **không thể được phép hoạt động hoàn toàn offline**.

### 1.1. Ba câu hỏi không được gộp

1. **Cửa hàng nói gì?** Người dùng có giao dịch nào, trạng thái auto-renew, ngày hết kỳ trả phí, refund/revoke, grace/billing issue?
2. **Server cấp gì?** Tài khoản nào được phép dùng tính năng nào tại thời điểm nào, qua phép xác minh và chính sách sản phẩm?
3. **Thiết bị biết gì?** Snapshot mới nhất từ server, có chữ ký hay không, thời điểm hết offline lease, account/device binding và mức độ tin cậy của đồng hồ?

Chỉ khi tách bạch ba câu hỏi, ứng dụng mới không vô tình cấp quyền vô hạn khi offline hoặc khóa người dùng vừa trả tiền chỉ vì một sự kiện gia hạn đến chậm.

### 1.2. Phản mẫu ban đầu

```kotlin
// SAI: flag tự khai trên client không là chứng cứ thanh toán.
fun canExportPdf(): Boolean =
    preferences.getBoolean("isPremium", false)
```

Nếu app viết `isPremium=true` ngay khi màn hình mua hàng trả `success` rồi không đối soát nữa, một refund, chargeback, token bị vô hiệu, đổi tài khoản hoặc hết hạn sẽ không được phản ánh đúng. Một cờ local có thể hỗ trợ **UI cache**, nhưng không là nguồn sự thật bảo mật.

## 2. Bốn khái niệm cốt lõi và phạm vi trách nhiệm

### 2.1. Purchase, subscription, entitlement, lease

| Khái niệm | Ai quản lý/chứng thực? | Chứa thông tin gì? | Không đồng nghĩa |
| --- | --- | --- | --- |
| **Purchase/transaction** | Apple/Google và cơ chế xác minh tương ứng. | Product, transaction/token, ngày mua, trạng thái, renewal/revocation. | User hiện có quyền dùng mọi tính năng. |
| **Subscription lifecycle** | Store + chính sách sản phẩm. | Giai đoạn trả phí, auto-renew, grace, retry, paused/on-hold, expired... | Một boolean duy nhất. |
| **Server entitlement** | Backend cấp cho account/tenant theo store evidence và policy. | Grant `PRO_EXPORT`, scope, hiệu lực, lý do và revision. | Bất kỳ dữ liệu local nào client tự khai. |
| **Offline lease/snapshot** | Backend phát, app kiểm và sử dụng có giới hạn. | Bản quyền tạm trong phạm vi tính năng, thiết bị, account, thời hạn. | Có thể biết trạng thái server mới khi mất mạng. |

Ngoài ra cần phân biệt **entitlement** (có quyền) với **authorization** (quyền thực thi một thao tác cụ thể). Một người có `PRO` không nhất thiết được tải ghi chú của một tenant khác hoặc thao tác trên tài khoản đã logout.

### 2.2. Quy tắc feature gating hai tầng

Ví dụ:

```text
Local export to PDF:
  requires cached eligible PRO_EXPORT lease
  requires user access to current local note
  offline allowed only inside predefined policy

Cloud sync premium endpoint:
  requires authenticated API request
  server checks current entitlement + note authorization
  no "offline grace" lets an API bypass server check
```

**Một lease local không phải bearer token để bỏ qua authorization trên server**. Ngay cả khi UI đang hiển thị nút Pro, backend phải từ chối thao tác cloud khi entitlement bị thu hồi.

### 2.3. “Hết hạn thuê bao” khác “hết hạn chứng cứ đồng bộ”

Một snapshot được lấy lúc 08:00 và cache `maxAge=15 phút` có thể bị coi là **cần refresh** lúc 08:15, trong khi người dùng vẫn đã trả tiền đến cuối tháng. Ngược lại một thuê bao đã hết hạn có thể còn một bản cache client tồn tại về mặt bytes nhưng **không còn được dùng để unlock**.

Hãy lưu riêng:

- `storePeriodEndUtc`: thời điểm paid period/store status của subscription, theo dữ liệu store.
- `serverAccessUntilUtc`: thời điểm quyền server thực sự cho phép theo policy.
- `offlineLeaseExpiresUtc`: thời điểm cuối cùng thiết bị được phép tự quyết định offline.
- `snapshotFetchedAtUtc`/`refreshAfterUtc`: lịch refresh/cache freshness, **không phải quyền**.
- `revokedAtUtc`: thời điểm thu hồi được xác minh/hiệu lực theo chính sách.

### 2.4. Không phải mọi sản phẩm là subscription

| Product type | Ví dụ | Quy tắc entitlement |
| --- | --- | --- |
| **Non-consumable** | Mở khóa công cụ vĩnh viễn theo license. | Có thể không có hạn subscription, nhưng vẫn có refund/revoke, account mapping, restore. |
| **Auto-renewable subscription** | Pro tháng/năm. | Phụ thuộc expiry, renewal, grace, billing issues, refund, đổi gói. |
| **Consumable** | 100 lượt xuất ảnh. | Cần **sổ cái số dư/tiêu thụ ở server** và idempotency; không chỉ grant boolean. |
| **Non-renewing subscription** | Vé dùng 90 ngày theo hợp đồng product. | Tính thời hạn/renewal theo contract, không tự giả StoreKit/Google tự gia hạn. |

Bài tập trung vào **quyền sử dụng/thuê bao**, không thay hướng dẫn chi tiết về các loại sản phẩm, quy định thanh toán cho nội dung số hoặc các chính sách store có thể thay đổi.

## 3. Ranh giới tin cậy: client báo mua hàng, server phải xác minh

### 3.1. Không tin thông tin client tự khai

Các giá trị sau **không đủ** để backend cấp quyền:

- `isSubscribed=true` trong JSON từ app.
- Text “Payment successful” trên một màn hình.
- Product ID gửi từ client mà không có proof/transaction.
- Một screenshot hóa đơn.
- Một event listener được gọi nhưng chưa kiểm token/trạng thái.
- Bản cache quyền cũ không có hạn hoặc không ràng buộc account.

Một purchase **proof** có thể là **Google Play purchase token** hoặc thông tin **StoreKit 2 verified transaction/App Store signed transaction** theo contract. Server phải kiểm **app/package/bundle, product, purchase identity, trạng thái, thời điểm, refund/revoke, account mapping và chống replay** bằng API/chữ ký chính thức.

### 3.2. Trust flow minh họa

```mermaid
sequenceDiagram
    participant UI as Mobile UI
    participant SDK as Apple/Google Billing SDK
    participant API as Backend
    participant STORE as Store Server APIs
    participant DB as Entitlement Ledger
    UI->>SDK: User purchases eligible product
    SDK-->>UI: Transaction / purchase token
    UI->>API: Authenticated claim with store proof
    API->>STORE: Verify ownership, product and state
    STORE-->>API: Verified canonical purchase/status
    API->>DB: Upsert transaction + derive entitlement revision
    API-->>UI: Server entitlement snapshot / offline policy
    UI->>UI: Gate feature using verified snapshot
    Note over SDK,API: Client callback is evidence to investigate, not final authority
```

### 3.3. Backend không được tin purchase token thay cho login

Google purchase token hoặc StoreKit transaction ID liên quan một store purchase, **không tự chứng minh ai đang đăng nhập app**. Cần policy account binding:

- App claim thực hiện trong một **authenticated user session**.
- Server map store purchase identity sang account/tenant theo rule đã định.
- Ngăn **cùng một subscription bị claim đồng thời sang nhiều account không được phép**.
- Hỗ trợ restore/account recovery minh bạch mà không để user chiếm quyền chỉ bằng một ID họ đoán được.
- Nếu có family sharing, áp chính sách ownership và entitlement riêng đúng store semantics.

Không copy token hoặc signed transaction tùy tiện vào logs; token có thể là dữ liệu nhạy cảm dùng làm chứng cứ claim.

### 3.4. Store notification không tự là nguồn quyền cuối

Google **Real-time Developer Notifications (RTDN)** và Apple **App Store Server Notifications V2** là **tín hiệu** trạng thái purchase/renewal/refund thay đổi. Chúng có thể đến muộn, trùng hoặc sai thứ tự so với response khác. Backend phải xác minh event/payload theo contract và **đối soát trạng thái hiện tại với Store Server API khi cần**.

Nếu một webhook báo `RENEWED` rồi một webhook cũ báo `EXPIRED` đến sau, không được lấy “last message to arrive wins”. Cần identity của transaction/subscription, event time, version/state và current-state verification.

## 4. Kiến trúc: server ledger, policy engine, cache và offline gate

### 4.1. Sơ đồ toàn hệ thống

```mermaid
flowchart TB
    A["StoreKit 2 / Google Play Billing"] --> B["Mobile claim/restore"]
    B --> C["Authenticated purchase API"]
    D["App Store Server API / Google Play Developer API"] --> E["Verification/reconciliation"]
    C --> E
    F["App Store Notifications V2 / Google RTDN"] --> G["Event intake + dedupe"]
    G --> E
    E --> H["Verified purchase ledger"]
    H --> I["Entitlement policy engine"]
    I --> J["Versioned entitlements per account"]
    J --> K["Online API authorization"]
    J --> L["Signed/bounded offline lease"]
    L --> M["Device secure/local cache"]
    M --> N["Local feature gate"]
    N --> O["UI/exports available inside policy"]
    K --> P["Server-protected cloud features"]
```

### 4.2. Trách nhiệm từng lớp

| Thành phần | Trách nhiệm đúng | Không làm |
| --- | --- | --- |
| Platform billing adapter | Gọi SDK, nhận và chuyển proof, cập nhật UI purchase state, finish/acknowledge đúng quy trình. | Tự công bố quyền vĩnh viễn bằng preference. |
| Backend verification | Kiểm package/bundle, product, transaction token/JWS, trạng thái và owner. | Tin JSON `premium=true` từ client. |
| Entitlement ledger | Lưu purchase evidence/version/current status, audit và idempotent event handling. | Dùng notification arrival order làm lịch sử chuẩn tuyệt đối. |
| Policy engine | Derive grants cho từng account/tính năng, expiry, grace/revoke và offline max lease. | Mặc định mọi store state thành ACTIVE. |
| Server API guard | Kiểm auth, tenant, entitlement mới nhất mỗi request có quyền. | Tin local lease/feature flag làm chứng thực. |
| Device cache | Lưu last verified snapshot, account binding, offline timestamp/rules. | Tự kéo dài hạn không có server proof. |
| UI | Hiển thị quyền, trial/grace/retry/expired, nút restore/refresh, degrade an toàn. | Xóa user data khi thuê bao hết hạn. |

### 4.3. Một cửa hàng có nhiều notification; một account có nhiều thiết bị

Không tổ chức backend theo quy tắc **“mỗi thiết bị có một `isPremium` riêng”**. Device A và B có thể nhận tín hiệu khác thời điểm; cần một **entitlement revision của account** để đối soát. Nhưng offline leases đã cấp trước đó không biến mất khi server tăng revision.

```text
Account acct-42:
  serverEntitlementRevision = 18
  PRO_EXPORT status = REVOKED (effective 12:00 UTC)

Device B online:
  fetched revision 18, locks immediately

Device A offline:
  cached revision 17, lease until next day
  cannot learn revision 18 until network resumes
  never authorizes new server API requests from offline cache
```

Đó là hệ quả của **không có kênh truyền thông**, không phải một “bug synchronization” có thể sửa bằng polling nhanh hơn khi thiết bị thật sự mất mạng.

## 5. Thiết kế dữ liệu backend cho purchase và entitlement

### 5.1. Phân biệt lịch sử giao dịch và quyền hiện tại

Một kiến trúc tối thiểu cần **hai tập dữ liệu**:

1. **Verified purchase history/ledger:** những gì cửa hàng xác nhận: purchase identity, product, transaction, period, refund/revoke, account binding, event provenance.
2. **Derived entitlements:** tại thời điểm đánh giá, user được phép làm gì theo policy; đây là dữ liệu để API guard và thiết bị đồng bộ.

Không xóa purchase history khi một gói hết hạn, vì cần restore, support, audit, chống claim trùng và đối soát event. Ngược lại không nên bắt UI tính quyền bằng cách tự quét hàng trăm transactions rồi suy ra cách billing retry hoạt động.

### 5.2. Schema khái niệm

```text
StorePurchase:
  provider: APP_STORE | GOOGLE_PLAY
  applicationId: expected bundle/package
  environment: SANDBOX | PRODUCTION
  providerPurchaseIdentity: stable verified ID/token reference
  providerTransactionId?: latest transaction ID
  originalTransactionId?: Apple ownership/subscription chain ID
  purchaseTokenHash?: Google token reference/hash for lookup
  linkedAccountId: application user identity
  productId: catalog product
  basePlanId?: provider-specific plan identity
  offerId?: provider-specific offer identity
  status: provider status snapshot
  storePeriodEndUtc?: verified expiry timestamp
  autoRenewEnabled?: provider-confirmed value
  revokedAtUtc?: verified revoke/refund timestamp
  verifiedAtUtc: time from trusted backend
  rawEvidenceRef: restricted/audited evidence storage

Entitlement:
  accountId: application user identity
  grantKey: PRO_EXPORT | ADVANCED_SEARCH | CLOUD_SYNC
  decision: ALLOW | DENY | TEMPORARY_ALLOW
  reason: PAID | GRACE | TRIAL | REFUND | EXPIRED | ...
  accessUntilUtc?: server policy expiry
  sourcePurchaseIds: linked verified evidence
  revision: monotonically increasing per-account
  decidedAtUtc: backend decision time
  policyVersion: server policy version

DeviceLease:
  accountId
  installationId / device binding
  entitlementRevision
  grants and scope
  notBeforeUtc / issuedAtUtc / expiresAtUtc
  leaseId (jti), policyVersion, issuer, audience
  signature or authenticated token, according to threat model
```

Nếu product cần quota (ví dụ 100 lượt xuất PDF/tháng), không lưu chỉ `PRO_EXPORT=true`; cần **credit/quota ledger**, atomic reserve/consume và idempotency với thiết bị khi online. Nếu quota phải giảm chính xác **xuyên nhiều thiết bị offline**, bài toán không giải được chỉ bằng một entitlement boolean; phải phân bổ **offline budget theo device** hoặc buộc giao dịch quota online.

### 5.3. Khóa duy nhất và idempotency

| Khóa | Ý nghĩa | Rủi ro nếu bỏ |
| --- | --- | --- |
| `(provider, environment, applicationId, purchaseIdentity)` | Nhận diện một purchase thuộc đúng app/store. | Một token có thể bị claim lặp hoặc trộn sandbox/production. |
| `(provider, eventNotificationId)` | Dedupe Store Server Notification/RTDN khi có ID được provider hỗ trợ. | Event đến trùng làm cập nhật không idempotent. |
| `(accountId, grantKey)` | Snapshot quyền hiện tại cho một tính năng. | Hai “quyền mới nhất” không rõ cái nào đúng. |
| `(accountId, entitlementRevision)` | Theo dõi phiên bản đồng bộ. | Client không phân biệt snapshot cũ/mới. |
| `(installationId, accountId, leaseId)` | Theo dõi lease nếu cần audit/thu hồi online. | Không biết bản nào đã cấp và khi nào hết hạn. |

Khóa purchase cụ thể phụ thuộc semantics StoreKit/Google Play, đặc biệt **subscription replacement/linked purchase token** trên Google và **original transaction chain/Family Sharing** trên Apple. Không dùng một transaction ID bất kỳ làm khóa account toàn hệ thống mà chưa review provider contract.

### 5.4. JSON snapshot từ server cho client

Ví dụ payload qua `GET /v1/me/entitlements`, đây là **API do ứng dụng tự thiết kế**, không phải định dạng chuẩn của Apple/Google:

```json
{
  "accountId": "acct-42",
  "serverTimeUtc": "2026-12-10T09:00:00Z",
  "entitlementRevision": 17,
  "policyVersion": 3,
  "grants": [
    {
      "key": "PRO_EXPORT",
      "decision": "ALLOW",
      "reason": "PAID",
      "accessUntilUtc": "2027-01-01T00:00:00Z"
    },
    {
      "key": "CLOUD_SYNC",
      "decision": "ALLOW",
      "reason": "PAID",
      "accessUntilUtc": "2027-01-01T00:00:00Z"
    }
  ],
  "refreshAfterUtc": "2026-12-10T09:15:00Z",
  "offline": {
    "permitted": true,
    "grants": ["PRO_EXPORT"],
    "expiresAtUtc": "2026-12-11T09:00:00Z",
    "maxOfflineDurationSeconds": 86400,
    "leaseId": "lease-17-device-A"
  }
}
```

**Quan trọng:** JSON đơn thuần lấy từ HTTPS có thể là bản snapshot đáng tin khi app đang online, nhưng **nếu muốn xác minh chống sửa/giả offline** cần một **chữ ký/token có kiểm tra phù hợp** hoặc lưu trong mô hình trusted storage với threat model rõ ràng. Đừng coi JSON tự thân là cryptographic proof. Cũng không coi `refreshAfterUtc` là hạn quyền; nó chỉ khuyến nghị lúc nên làm mới.

### 5.5. Đừng xóa data nghiệp vụ khi entitlement hết hạn

Nếu người dùng đã tạo 200 ghi chú ở gói Pro, sau khi hết hạn app có thể:

- Khóa **nút xuất PDF Pro** hoặc advanced search theo policy.
- Cho xem/sao lưu/xuất dữ liệu cơ bản theo nghĩa vụ sản phẩm.
- Dừng **cloud sync premium** qua server authorization.
- Giữ bản ghi cục bộ/backup và hiển thị trạng thái cần gia hạn.

Không tự xóa 200 ghi chú khi `isPremium=false`; data retention/ownership là một policy riêng với subscription access.

## 6. State machine: ACTIVE, GRACE, HOLD, EXPIRED, REVOKED

### 6.1. Một bảng trạng thái dễ vận hành

| Trạng thái domain | Diễn giải | Quyền cần xem xét |
| --- | --- | --- |
| `ACTIVE` | Store xác nhận gói đang có hiệu lực, không bị thu hồi. | ALLOW theo phạm vi grant. |
| `TRIAL` | Đang trong trial/offer được store xác nhận. | ALLOW đúng tính năng và hạn trial. |
| `GRACE` | Store/policy cho phép tiếp tục quyền tạm trong giai đoạn xử lý billing. | TEMPORARY_ALLOW đến đúng hạn grace, nếu product cho phép. |
| `BILLING_RETRY` | Store đang thử thu tiền lại; khả năng có quyền tùy grace/status/policy. | **Không mặc định ALLOW** chỉ từ từ “retry”. |
| `ON_HOLD` | Gói bị giữ do vấn đề thanh toán theo semantics provider. | Thường DENY theo policy; đối chiếu provider state. |
| `PAUSED` | Tạm dừng subscription ở giai đoạn effective pause. | Theo current status/paid-through; không suy từ “pause scheduled”. |
| `CANCELLED_RENEWAL` | User tắt tự động gia hạn nhưng kỳ đã trả còn hiệu lực. | Vẫn ALLOW **đến paid-through** nếu không có revoke khác. |
| `EXPIRED` | Store/decision xác nhận quyền không còn hiệu lực. | DENY hoặc downgrade, không xóa dữ liệu. |
| `REVOKED` | Hoàn tiền/thu hồi/chargeback hoặc lý do chính sách. | DENY từ thời điểm thu hồi server quyết định; invalidate online. |
| `UNKNOWN` | Chưa xác minh được state/communication thiếu. | Không tự cấp mới; dùng offline lease cũ chỉ nếu vẫn hợp lệ. |

Đây là **enum nghiệp vụ tổng hợp**. Google Play và Apple có các trường/status khác nhau; không ép một tên `BILLING_RETRY` của Android thành chính xác trường Apple tương ứng. Dùng adapter chuyển store-state sang một quyết định quyền theo **policy được công bố và có test**.

### 6.2. Sơ đồ có giới hạn: không dùng arrival order như event truth

```mermaid
stateDiagram-v2
    [*] --> UNKNOWN: app account created/no verified purchase
    UNKNOWN --> ACTIVE: store proof verified
    UNKNOWN --> TRIAL: verified trial
    TRIAL --> ACTIVE: renewal/paid period verified
    TRIAL --> EXPIRED: trial ended without entitlement
    ACTIVE --> CANCELLED_RENEWAL: auto-renew off, paid period valid
    CANCELLED_RENEWAL --> EXPIRED: paid period ends without extension
    CANCELLED_RENEWAL --> ACTIVE: renewal re-enabled/verified
    ACTIVE --> GRACE: store confirms applicable grace
    GRACE --> ACTIVE: successful recovery/renewal
    GRACE --> ON_HOLD: grace ends, payment unresolved
    ON_HOLD --> ACTIVE: payment recovered
    ON_HOLD --> EXPIRED: store determines expiry
    ACTIVE --> EXPIRED: period ended/no renewal
    ACTIVE --> PAUSED: effective pause
    PAUSED --> ACTIVE: verified resumption
    EXPIRED --> ACTIVE: new purchase/renewal verified
    ACTIVE --> REVOKED: refund/revocation verified
    GRACE --> REVOKED: refund/revocation verified
    CANCELLED_RENEWAL --> REVOKED: refund/revocation verified
    REVOKED --> ACTIVE: separate valid purchase restores right
```

Sơ đồ cố tình đơn giản hóa; thực tế **status store có thể nhiều chiều** (subscription status, auto-renew preference, billing issue, current transaction, refunds). Không suy ra mọi chuyển trạng thái đều được báo theo đúng thứ tự. Luôn derive current entitlement từ **evidence đã xác minh**, không chỉ “event trước là GRACE, event sau là ACTIVE”.

### 6.3. Hủy gia hạn không phải thu hồi ngay

Ví dụ:

```text
Paid-through: 2027-01-01 00:00 UTC
2026-12-15: user turns auto-renew off
  -> status CANCELLED_RENEWAL, PRO still usable
2027-01-01: no renewal, store confirms expiry
  -> EXPIRED, PRO disabled
Exception: refund/revoke earlier
  -> REVOKED according to verified provider and policy
```

Nếu app khóa Pro ngay khi `autoRenewEnabled=false`, người dùng **mất quyền đã thanh toán**. Nếu app giữ Pro vô hạn vì chưa nhận webhook hết hạn, người không còn thuê bao vẫn có quyền. Cả hai là lỗi đồng bộ/chính sách.

### 6.4. Grace và billing retry không phải “cho thêm một tuần tùy ý”

Thời gian grace phụ thuộc cấu hình store và trạng thái subscription được xác minh. Policy server có thể tạm cho phép vài tính năng trong giai đoạn đã có bằng chứng store cho phép; **không tự cộng `+7 ngày` mỗi lần client offline**, vì sẽ tạo quyền vô hạn khi người dùng cứ bật tắt mạng.

Nếu payment recovery thất bại và provider chuyển account hold/expired, server phải cập nhật quyết định. Nếu notification đến chậm, đối soát store API giải quyết, thay vì để client đoán hạn bằng một status boolean.

### 6.5. Refund/revoke thắng một renewal cũ

Nếu một transaction bị revoke lúc 12:00, nhưng callback cũ về renewal lúc 11:58 đến sau, không được “last event wins” rồi khôi phục Pro. Chỉ **một giao dịch mua hợp lệ mới** hoặc provider reversal/current entitlement xác minh mới có thể tạo grant khác. Audit cần giữ **cả hai evidence** và quyết định mới nhất kèm lý do.

## 7. Thiết kế các thời hạn: paid-through, access-until, refresh-after, lease-expiry

### 7.1. Mỗi timestamp trả lời một câu hỏi

| Timestamp/giá trị | Câu hỏi | Nguồn |
| --- | --- | --- |
| `storePeriodEndUtc` | Giai đoạn store xác nhận đã trả phí/expiry đến khi nào? | Provider verified status. |
| `serverAccessUntilUtc` | Tính năng được server cho phép tối đa tới khi nào theo policy? | Policy engine. |
| `offlineLeaseExpiresUtc` | Thiết bị offline tự unlock cục bộ tối đa tới khi nào? | Server-minted lease policy. |
| `refreshAfterUtc` | Khi nào nên thử làm mới nếu có mạng? | Cache/performance policy. |
| `revokedAtUtc` | Quyền đã bị thu hồi từ khi nào theo chứng cứ/policy? | Provider + backend decision. |
| `snapshotIssuedAtUtc` | Server phát snapshot này lúc nào? | Backend trusted clock. |
| `lastSuccessfulSyncUtc` | App cuối cùng kết nối xác minh quyền khi nào? | Client/store với server-time anchor. |

Không được kết luận `refreshAfterUtc=09:15` nghĩa là người dùng mất quyền lúc 09:15. Cache có thể **stale về đồng bộ** nhưng offline lease vẫn hợp lệ đến hạn đã cấp. Ngược lại network online mà API trả `REVOKED` thì phải khóa ngay, không chờ `offlineLeaseExpiresUtc`.

### 7.2. Policy min-of-limits

Một offline lease cho tính năng local thường không nên vượt quá:

\[
T_{\mathrm{offline}} =
\min\left(
T_{\mathrm{serverAccessUntil}},
T_{\mathrm{issuedAt}} + D_{\mathrm{maxOffline}},
T_{\mathrm{additionalPolicyLimit}}
\right).
\]

Ví dụ:

- Server cấp lúc 10/12 09:00 UTC.
- `D_maxOffline=24 giờ`.
- Quyền server đã biết kết thúc 10/12 18:00 UTC.

Kết quả offline lease **không được đến ngày 11/12 09:00**; nó phải chấm dứt **muộn nhất 10/12 18:00 UTC**. Nếu còn một trial kết thúc sớm hơn, lấy min với trial limit phù hợp.

### 7.3. Không lấy giờ thiết bị làm nguồn sự thật duy nhất

Người dùng có thể chỉnh đồng hồ lùi 2 ngày. Nếu app chỉ so sánh `System.currentTimeMillis() <expiresAt` hoặc `Date()<expiresAt`, điều này có thể kéo dài quyền. Một hệ thống có rủi ro vừa/cao nên:

1. Lưu một **server-time anchor** tại lúc cấp lease, cùng giá trị **monotonic elapsed-time** ở thiết bị.
2. Trong cùng một lần boot, tính thời gian trôi bằng monotonic clock, tránh ảnh hưởng của user chỉnh wall clock.
3. Khi **reboot** hoặc anchor không còn kiểm chứng được, yêu cầu đồng bộ lại hoặc chính sách **giới hạn/fail-closed** tùy sản phẩm; monotonic counters thường không bền xuyên reboot.
4. Kiểm `issuedAt/notBefore/expiresAt`, account/device binding và signature nếu lease được ký.
5. Không mô tả bất kỳ kỹ thuật local nào là chống được mọi root/jailbreak, sửa clock, sửa binary hoặc replay.

### 7.4. Ví dụ kiểm tra không dựa duy nhất vào UTC trên máy

```text
At lease issue:
  trustedServerTime = 2026-12-10 09:00 UTC
  monotonicAtIssue = 1,000,000 ms
  signedLeaseExpiry = 2026-12-11 09:00 UTC
  bootIdentity = boot-123 (conceptual)

Later, same boot:
  currentMonotonic = 4,600,000 ms
  elapsed = 3,600,000 ms = 1 hour
  conservativeEstimatedServerTime = 2026-12-10 10:00 UTC

If clock wall time is manually moved backward:
  do NOT extend lease from original expiry

If reboot/anchor invalid:
  do NOT assume cached monotonic offset is still valid
  follow explicit refresh/limited-offline policy
```

**Nguồn clock phải có implementation/test theo nền tảng**: Android `SystemClock.elapsedRealtime()` và iOS monotonic clock API phù hợp giúp đo duration trong một boot, nhưng không tạo một nguồn thời gian chống giả mạo tuyệt đối. Với high-value assets, giới hạn chức năng offline hoặc yêu cầu server authorization khi nghi ngờ clock manipulation.

### 7.5. Thời gian của UI và thời gian của quyền

UI có thể ghi “Gia hạn tiếp theo ngày 01/01/2027” hoặc “Truy cập ngoại tuyến khả dụng đến 11/12/2026 09:00 UTC”, nhưng cần phân biệt:

- **Ngày thanh toán/gia hạn** do store định.
- **Ngày quyền hiện hành có thể chấm dứt** khi revoke.
- **Hạn offline lease** cho tính năng cục bộ.
- **Thời điểm thử refresh** không phải deadline quyền.

Hiển thị local timezone cho người dùng nhưng giữ UTC/instant trong dữ liệu. Không dùng string ngày địa phương cho so sánh entitlement. Nếu OS timezone đổi, quyền không được thêm/bớt giờ.

## 8. Offline lease: thiết kế hợp đồng và giới hạn thu hồi

### 8.1. Offline lease chỉ cho quyền đã được phân loại offline-safe

Không phải mọi grant Pro đều nên có offline mode:

| Grant | Có thể được cấp lease offline? | Điều kiện |
| --- | --- | --- |
| Xuất PDF từ ghi chú đã lưu cục bộ. | Có thể, trong lease có hạn. | Không yêu cầu server side effect, giới hạn quyền offline. |
| Tìm kiếm nội dung offline đã cache. | Có thể. | Không tiết lộ dữ liệu account/tenant đã logout. |
| Đồng bộ cloud mới. | **Không** thay server check. | Có mạng thì server luôn kiểm current entitlement. |
| Truy xuất dữ liệu doanh nghiệp đã bị thu hồi khẩn cấp. | Thường không nên offline nếu yêu cầu thu hồi ngay. | Phải có security policy thừa nhận bất khả thi offline. |
| Mở khóa tính năng có thể phát sinh chi phí/quota toàn hệ thống. | Rủi ro cao. | Cần budget preallocated hoặc online authorization. |

### 8.2. Mô hình lease được ký

Ví dụ các trường trong một **signed token do backend phát**, chỉ minh họa claim schema:

```json
{
  "iss": "notes-entitlement-service",
  "aud": "notes-mobile-offline",
  "sub": "acct-42",
  "installationId": "device-A",
  "jti": "lease-17-device-A",
  "iat": 1796893200,
  "nbf": 1796893200,
  "exp": 1796979600,
  "entitlementRevision": 17,
  "policyVersion": 3,
  "grants": ["PRO_EXPORT"]
}
```

**Các Unix timestamps ở đây là minh họa cấu trúc, cần được tính từ thời điểm thực tế và kiểm nhất quán khi triển khai.** Một token dạng JWT/JWS phải được ký bởi **khóa server**, client kiểm signature bằng **khóa verify được pin/bundle từ nguồn tin cậy** và xác nhận `alg/iss/aud/sub/installationId/nbf/exp/policyVersion`. Không tin header `alg=none`, không tải tùy ý khóa verify từ URL do token tự chỉ, không hardcode private signing key trong app.

Nếu chọn không dùng signed offline lease, phải ghi rõ threat model của local encrypted storage và hiểu rằng client code có thể bị sửa. Chữ ký giúp chống thay nội dung lease trong một số mô hình tấn công, **không bảo đảm app bị root/jailbreak không bị bypass kiểm quyền**.

### 8.3. Một quyết định offline có ba kết quả, không chỉ boolean

```text
OfflineEntitlementDecision:
  ALLOW_OFFLINE:
    valid lease, correct account/device/grant/time and local data scope

  NEEDS_ONLINE_CHECK:
    lease expired, clock/boot anchor uncertain, policy incompatible,
    no lease for grant, or account switch

  DENY:
    latest known decision revoked/denied, invalid signature,
    account mismatch, or unauthorized local note
```

Trường hợp `NEEDS_ONLINE_CHECK` nên có UX “Cần kết nối để xác minh gói Pro” thay vì nói “Bạn chưa từng mua gói Pro”. Khi server/Store API đang sự cố, thông báo này giúp tránh vu cáo người dùng không thanh toán.

### 8.4. Giới hạn không thể vượt

Giả sử:

```text
09:00 device A receives offline lease for 24 hours
12:00 store refund; backend revokes entitlement
12:01 device B (online) sees REVOKED
12:01 device A still fully offline

Server cannot push revoke to A over a nonexistent connection.
At best A stops at the previously bounded local lease expiry,
or earlier when it next contacts the server.
```

Không có polling, FCM, APNs, WorkManager, BGTaskScheduler hoặc “push priority cao” nào giúp vượt **mất kết nối hoàn toàn**. Để có **thu hồi tức thời với yêu cầu nghiêm ngặt**, chức năng đó phải yêu cầu online authorization, hoặc không cung cấp offline access.

### 8.5. Thu hồi sau reconnect phải thắng cache cũ

Khi có mạng trở lại:

1. App xác thực account hiện hành và yêu cầu **snapshot quyền mới**.
2. Backend trả revision mới và quyết định `REVOKED/EXPIRED`.
3. Client lưu quyết định mới **atomically**, invalidates cache lease cũ và cập nhật UI.
4. Bất kỳ callback purchase/restore cũ nào đến sau không được ghi đè revision mới.
5. Các API cloud tiếp tục do server kiểm entitlement; không cần đợi UI update.

Nếu backend chưa thể xác minh tình trạng store ngay (outage), dùng policy `UNKNOWN/NEEDS_ONLINE_CHECK` có **hạn và lý do rõ**, tránh tạo một grant không hạn chỉ vì exception network.

## 9. Thuật toán kiểm quyền trên thiết bị: online và offline là hai nhánh

### 9.1. Giao thức quyết định ở mức use case

```mermaid
flowchart TD
    A["User taps Pro feature"] --> B{"Current online API reachable?"}
    B -->|Có| C["Fetch/validate server snapshot or call protected API"]
    C --> D{"Server decision?"}
    D -->|ALLOW| E["Use allowed feature; cache bounded lease if issued"]
    D -->|DENY/REVOKED| F["Deny Pro; update UI and cache revision"]
    D -->|Unknown/retryable| G["Apply service outage policy"]
    B -->|Không| H["Evaluate cached offline lease"]
    H --> I{"Verified grant/account/device/time?"}
    I -->|Đúng và offline-safe| J["ALLOW_OFFLINE local feature"]
    I -->|Expired/uncertain| K["NEEDS_ONLINE_CHECK"]
    I -->|Invalid/revoked/account mismatch| F
    G --> H
```

Sơ đồ không nói backend GET phải chạy trước **mọi frame UI**. UI có thể hiển thị snapshot gần nhất và refresh theo background policy; nhưng **thao tác server-protected** vẫn phải được kiểm tại server. Nếu app đang online và biết server đã revoke, tuyệt đối không dùng lease offline cũ để bật lại feature.

### 9.2. Kotlin: một hợp đồng quyết định thuần

```kotlin
data class OfflineGrant(
    val accountId: String,
    val installationId: String,
    val grantKey: String,
    val revision: Long,
    val notBeforeEpochMs: Long,
    val expiresAtEpochMs: Long,
    val policyVersion: Int,
    val signatureVerified: Boolean
)

sealed interface EntitlementCheck {
    data object AllowedOffline : EntitlementCheck
    data object NeedsOnlineVerification : EntitlementCheck
    data object Denied : EntitlementCheck
}

fun decideOfflineGrant(
    grant: OfflineGrant?,
    currentAccountId: String?,
    currentInstallationId: String,
    requestedGrant: String,
    conservativeTrustedTimeMs: Long?,
    latestKnownRevocationRevision: Long?
): EntitlementCheck {
    if (grant == null) return EntitlementCheck.NeedsOnlineVerification
    if (!grant.signatureVerified ||
        grant.accountId != currentAccountId ||
        grant.installationId != currentInstallationId ||
        grant.grantKey != requestedGrant
    ) return EntitlementCheck.Denied

    if (latestKnownRevocationRevision != null &&
        grant.revision <= latestKnownRevocationRevision
    ) return EntitlementCheck.Denied

    val now = conservativeTrustedTimeMs
        ?: return EntitlementCheck.NeedsOnlineVerification
    if (now < grant.notBeforeEpochMs ||
        now >= grant.expiresAtEpochMs
    ) return EntitlementCheck.NeedsOnlineVerification

    return EntitlementCheck.AllowedOffline
}
```

**Giới hạn:** `OfflineGrant.signatureVerified` là kết quả **của một verifier cryptographic thực**, không phải boolean do JSON tự khai hoặc người dùng truyền vào. Mẫu trên minh họa **domain decision thuần** để unit test; production cần xử lý validation `issuer/audience/algorithm/key ID/policyVersion/clock tolerance`, monotonic time anchor, account logout, local note authorization và secure cache. Một app bị sửa binary vẫn có thể bypass check client; không dùng lease này để cấp quyền cho API server.

### 9.3. Không “fallback offline” khi đã biết DENY mới

Một phản mẫu nguy hiểm:

```text
try:
  online = fetchEntitlements()
  if online.restricted: throw Exception()
catch:
  return oldOfflineLease.allow
```

Ở đây `DENY` đã xác minh bị biến thành exception và app dùng cache cũ để **bật lại Pro**. Đúng hơn:

1. **Authenticated server DENY/REVOKED** cập nhật state ngay.
2. **Lỗi mạng/503** có thể kích hoạt offline policy **chỉ khi không có bằng chứng DENY mới**, và lease còn hạn.
3. **401/403** phân biệt login/session authorization với entitlement; không coi mọi 403 là offline network outage.
4. **Invalid signature/account mismatch** không bao giờ được fallback allow.
5. UI hiển thị reason cụ thể nhưng không lộ thông tin giao dịch nhạy cảm.

### 9.4. Kotlin: kiểm cloud API phải diễn ra ở backend

```text
POST /v1/notes/123/export-cloud:
  authenticated accountId = acct-42
  server verifies note ownership + current PRO_EXPORT grant
  if revoked/expired -> 403 with entitlement reason
  else -> perform authorized operation

Client request:
  may show Pro button from cache to reduce jank
  must handle server 403 gracefully
  must not repeat cloud operation under a different account
```

Nếu export PDF chỉ chạy **hoàn toàn trong máy**, server không thể trực tiếp chặn offline trước khi lease hết. Đây là **rủi ro được chấp nhận có chủ đích**, không được che giấu trong tài liệu sản phẩm.

### 9.5. Swift: hợp đồng quyết định tương đương

```swift
import Foundation

struct CachedGrant: Sendable {
    let accountID: String
    let installationID: String
    let key: String
    let revision: Int
    let notBefore: Date
    let expiresAt: Date
    let signatureVerified: Bool
}

enum AccessDecision: Equatable {
    case allowOffline
    case needsOnlineCheck
    case deny
}

func evaluateOfflineGrant(
    _ grant: CachedGrant?,
    accountID: String?,
    installationID: String,
    feature: String,
    estimatedTrustedTime: Date?,
    revokedRevision: Int?
) -> AccessDecision {
    guard let grant else { return .needsOnlineCheck }
    guard grant.signatureVerified,
          grant.accountID == accountID,
          grant.installationID == installationID,
          grant.key == feature else {
        return .deny
    }
    if let revokedRevision, grant.revision <= revokedRevision {
        return .deny
    }
    guard let now = estimatedTrustedTime,
          now >= grant.notBefore,
          now < grant.expiresAt else {
        return .needsOnlineCheck
    }
    return .allowOffline
}
```

Tương tự Kotlin, `signatureVerified` là cờ **nội bộ** chỉ do verifier tin cậy tính ra; không deserialize trực tiếp từ server response chưa kiểm. `estimatedTrustedTime` cần policy monotonic/boot/UTC như mục 7; code này không là bộ thư viện license chống jailbreak.

## 10. Chính sách thu hồi và chuyển trạng thái khi offline

### 10.1. Chính sách phải định nghĩa rõ thời điểm hiệu lực

Đối với mỗi sản phẩm/tính năng, hãy có:

| Tình huống | Backend | Thiết bị online | Thiết bị hoàn toàn offline |
| --- | --- | --- | --- |
| User tắt tự gia hạn, paid period còn. | ALLOW đến period end nếu không có revoke khác. | Vẫn dùng Pro, UI báo không gia hạn. | Theo lease và paid-through đã biết. |
| Store xác nhận renewal thành công. | Gia hạn `accessUntil`, revision mới. | Refresh snapshot, cấp lease mới. | Không tự dự đoán renewal nếu chưa có proof. |
| Billing grace hợp lệ. | TEMPORARY_ALLOW đến hạn grace theo policy. | UI báo cần cập nhật thanh toán. | Chỉ trong lease/grace đã được server cấp; không cộng thêm. |
| Account hold / expired. | DENY phù hợp provider state. | Gating cập nhật ngay khi biết. | Sau lease local hết thì NEEDS_ONLINE_CHECK/DENY theo policy. |
| Refund/revoke. | REVOKED từ effective time. | DENY và invalidation. | **Không thể tức thời** nếu lease cũ chưa hết. |
| User logout/switch account. | Không đổi purchase ownership chỉ vì đổi thiết bị. | Không hiển thị/allow grants của account cũ. | Cache theo account; không dùng lease của A cho B. |
| Server outage, Store API không xác minh được. | Không cấp grant mới từ dữ liệu chưa xác minh. | Snapshot cũ có thể dùng trong TTL chính sách. | Giới hạn bởi lease cũ đã cấp. |

### 10.2. Lựa chọn thời hạn offline theo mức rủi ro

Một **ma trận chính sách ví dụ**, không phải khuyến nghị mặc định cho mọi app:

| Tính năng | Rủi ro nếu server revoke mà device vẫn cho dùng | Ví dụ hạn offline | Ghi chú |
| --- | --- | --- | --- |
| Theme Pro đã tải | Thấp. | Vài ngày nếu phù hợp license. | Không làm mất dữ liệu khi hết lease. |
| Xuất PDF từ local note | Vừa. | **24 giờ** trong case study. | Kiểm paid-through, auth local, không vô hạn. |
| Giải mã nội dung giá trị cao cấp | Cao. | Không offline hoặc lease rất ngắn. | Server không thu hồi được key/content đã giao trước đó tuyệt đối. |
| Cloud storage vượt quota | Cao. | Không offline cho thao tác server. | API guard server bắt buộc. |
| Quota credits có giá trị tiền | Rất cao. | Preallocated per-device budget hoặc online only. | Tránh double spend nhiều thiết bị. |

Policy phải được Product/Security/Legal chấp thuận. **Không tự kéo dài offline lease chỉ vì người dùng bấm Restore Purchases khi không có mạng.**

### 10.3. Cơ chế giảm thiểu khi cần thu hồi nhanh

Nếu yêu cầu product “thu hồi quyền trong vòng 5 phút”:

1. Các chức năng nhạy cảm/chi phí lớn nên **yêu cầu server check** trước khi chạy.
2. Với chức năng offline ít rủi ro, chọn **short lease** và công bố maximum stale window.
3. Khi online, có thể dùng push/WebSocket như **hint invalidation** để refresh nhanh, nhưng không làm đường bắt buộc duy nhất.
4. Khi app resume, trước tác vụ nhạy cảm và theo lịch phù hợp, refresh entitlement.
5. Khi phát hiện revocation, lưu **revocation floor/revision** bền để lease cũ không được replay.
6. Với nội dung đã được tải/giải mã, không hứa có thể “thu hồi quyền xem mọi bản sao” khỏi máy đã bị can thiệp.

Nếu ngay cả 5 phút stale offline cũng không chấp nhận được, **ngừng cung cấp tính năng đó ở trạng thái offline**.

### 10.4. Chính sách khi người dùng đổi gói

Upgrade/downgrade có nhiều cách tính thời điểm có hiệu lực:

- Upgrade có thể được provider tính hiệu lực ngay hoặc theo policy đã xác minh.
- Downgrade có thể áp dụng **vào kỳ kế tiếp** thay vì ngay.
- Gói cũ và mới có thể có linked transaction/purchase identity, proration hoặc renewal semantics khác nhau.
- Server cần derive **grant set mới từ trạng thái provider hiện tại**, không cộng dồn hai gói để cấp quyền vượt mức.
- Offline lease cũ cần hết hạn theo bản đã cấp; online snapshot mới thắng local revision.

Không hardcode “mua gói lớn hơn luôn cấp ngay 365 ngày” hoặc “bấm Downgrade là khóa premium tức thì” mà không dựa store data.

### 10.5. Xóa dữ liệu, hủy thuê bao, hoàn tiền là ba thao tác khác nhau

| User action/event | Có thể ảnh hưởng | Không tự đồng nghĩa |
| --- | --- | --- |
| Hủy auto-renew | Subscription gia hạn tự động. | Hoàn tiền ngay. |
| Refund/revoke | Quyền với purchase cụ thể. | Xóa hết ghi chú user. |
| Delete account | Account/data retention theo pháp luật/policy. | Tự động hủy thuê bao trên App Store/Google Play nếu provider yêu cầu hành động riêng. |
| Uninstall app | Mất app local. | Store subscription hết hạn. |
| Restore purchases | Khôi phục evidence hợp lệ vào account. | Được quyền claim purchase của người khác. |

UX cần hướng người dùng tới **quy trình quản lý thuê bao của store** phù hợp; không hứa thao tác gỡ app hoặc xóa tài khoản ứng dụng tự hủy billing nếu hệ thống thực tế không thực hiện được.

## 11. iOS: StoreKit 2 nhận transaction, backend cấp entitlement

### 11.1. Phân biệt transaction được StoreKit xác minh và quyết định quyền server

StoreKit 2 có **verified transaction** qua `VerificationResult`, cung cấp bằng chứng từ App Store theo cơ chế hệ thống. Đây là cơ sở tốt để app tiếp nhận và gửi server xác minh/đối soát; nó **không tự ràng buộc transaction với một account ứng dụng bất kỳ** và không thay backend policy.

| API / dữ liệu | Vai trò |
| --- | --- |
| `Product.purchase()` | Người dùng thực hiện purchase flow; kết quả có thể success, pending, cancelled... |
| `VerificationResult` | Phân biệt transaction được StoreKit xác minh với không xác minh được. |
| `Transaction.updates` | AsyncSequence nhận updates của transactions; cần listener tồn tại phù hợp vòng đời app. |
| `Transaction.currentEntitlements` | Đọc các current verified entitlements do StoreKit thể hiện trên thiết bị theo contract. |
| `Transaction.jwsRepresentation` | Signed transaction representation có thể chuyển tới backend theo contract. |
| `Transaction.finish()` | Thông báo giao dịch đã được xử lý/đã giao sản phẩm theo quy trình StoreKit. |
| App Store Server API | Backend đối soát status/transaction history qua API/chữ ký hợp lệ. |
| App Store Server Notifications V2 | Tín hiệu server-side về renewal, billing issues, revoke/refund... |

**Không** lấy việc `currentEntitlements` có product ID là đủ để backend cấp quyền cloud không giới hạn. Tương tự, một App Store Server notification đến thành công không thay việc app cần update UI/restore sau cold start.

### 11.2. Swift: lắng nghe updates một cách có chủ sở hữu

```swift
import StoreKit
import Foundation

protocol PurchaseClaiming: Sendable {
    func submitStoreKitSignedTransaction(_ jws: String)
        async throws -> ServerEntitlementSnapshot
}

struct ServerEntitlementSnapshot: Sendable {
    let revision: Int
    let grants: Set<String>
}

actor StoreKitTransactionHandler {
    private let backend: any PurchaseClaiming

    init(backend: any PurchaseClaiming) {
        self.backend = backend
    }

    func process(
        _ result: VerificationResult<Transaction>
    ) async {
        switch result {
        case .unverified(_, let error):
            // Redacted telemetry; do not grant access.
            _ = error
        case .verified(let transaction):
            do {
                // Backend verifies transaction, app/account binding,
                // product status, refund/revoke and policy.
                _ = try await backend.submitStoreKitSignedTransaction(
                    transaction.jwsRepresentation
                )

                // Finish only after this app has durably accepted/
                // delivered the transaction according to policy.
                await transaction.finish()
            } catch {
                // Retry verification/processing via durable workflow.
                // Never unlock permanent Pro merely from this callback.
            }
        }
    }
}

final class StoreKitUpdateOwner {
    private var updatesTask: Task<Void, Never>?

    func start(handler: StoreKitTransactionHandler) {
        guard updatesTask == nil else { return }
        updatesTask = Task {
            for await result in Transaction.updates {
                await handler.process(result)
            }
        }
    }

    func stop() {
        updatesTask?.cancel()
        updatesTask = nil
    }
}
```

**Giới hạn của skeleton:**

- `StoreKitUpdateOwner` phải được sở hữu bởi app/service có vòng đời đủ dài, không phải một view paywall ngắn rồi bị hủy ngay.
- Ví dụ chưa chứa **durable retry queue cho signed transaction**. Nếu backend tạm offline, cần persist evidence theo storage/privacy policy và xử lý lại; nếu receipt đã được backend chấp nhận thì có thể finish theo contract. Không giữ transaction chưa finish vô hạn chỉ vì một phần UI không chạy.
- `Transaction.finish()` không phải lệnh “hủy thuê bao”; nó đánh dấu transaction đã được ứng dụng xử lý.
- `StoreKit 2 API/strict concurrency` có thể có khác biệt theo Swift/iOS SDK, cần biên dịch và kiểm tài liệu của version dự án trong vòng QA chuyên môn.
- Verified result từ thiết bị vẫn cần account mapping và server verification/policy; không gửi raw JWS lên analytics.

### 11.3. Khi app khởi chạy lại hoặc user chọn Restore

Một hướng triển khai:

```swift
import StoreKit

func refreshExistingStoreKitTransactions(
    handler: StoreKitTransactionHandler
) async {
    for await result in Transaction.currentEntitlements {
        await handler.process(result)
    }
}
```

Trong production, không nhất thiết gọi `finish` lại cho mọi current entitlement đã được xử lý; **phải tách bước nhận/restore và bước kết thúc transaction đang cần finish**, có idempotency theo transaction. Đoạn này minh họa cách đưa evidence qua một pipeline thống nhất. Với tính năng **Sync/Restore Purchases** do user khởi tạo, dùng StoreKit APIs phù hợp như `AppStore.sync()` khi có lý do và user intent, không gọi lặp trên mỗi frame màn hình.

### 11.4. Ask to Buy và pending transaction

Nếu purchase flow trả trạng thái **pending** (ví dụ chờ phê duyệt của gia đình), app không được cho `PRO=true` chỉ vì người dùng đã nhấn mua. UI nên hiển thị **“Giao dịch đang chờ xác nhận”**. Khi StoreKit phát update được xác minh và backend xác nhận, entitlement mới được cấp. **Không tự thúc ép user mua lại** khi transaction chưa hoàn tất.

### 11.5. Revocation, Family Sharing và account mapping

StoreKit transaction có thể có thông tin liên quan revocation/ownership type, Family Sharing và current status theo provider APIs. Backend phải:

- Kiểm bundle/app environment và transaction chain.
- Phân biệt gói do user trực tiếp mua với quyền được chia sẻ nếu sản phẩm/chính sách cho phép.
- Có chính sách khi Family Sharing bị rút quyền; không copy vĩnh viễn entitlement sang một account khác.
- Không khóa ngay chỉ vì user tắt auto-renew nếu paid-through còn hiệu lực.
- Không giữ quyền sau refund/revoke đã xác minh.

`appAccountToken` trên StoreKit 2 có thể hỗ trợ liên kết giao dịch với **opaque account UUID** theo contract, nhưng không thay xác thực backend và **không nên nhúng email/số điện thoại** vào token này.

### 11.6. App Store Server Notifications V2

Backend cần xác minh **signed payload/JWS** với chain/trust và application/environment phù hợp trước khi dùng như evidence. Sau đó:

1. Dedupe notification ID theo provider contract.
2. Đối chiếu original transaction chain, app và account binding.
3. Nếu event có thể bị trễ hoặc stale, gọi App Store Server API xác minh current status khi cần.
4. Upsert verified purchase ledger.
5. Derive entitlement revision mới và publish invalidation cho online clients.
6. Ghi audit/correlation IDs, không log signed payload chứa dữ liệu nhạy cảm không được phép.

Đừng thiết kế webhook handler chỉ cập nhật `isPremium=false` ngay khi nhận chữ `DID_FAIL_TO_RENEW`, vì thông tin về billing retry/grace/current entitlement phải được giải thích đầy đủ theo StoreKit/Server API contract.

## 12. Android: Google Play Billing và purchase token

### 12.1. SDK Billing không phải server cấp quyền

Google Play Billing Library quản lý purchase flow trong app Android và trả thông tin purchase, bao gồm **purchase token**. Backend cần dùng **Google Play Developer API** để xác minh purchase/product/subscription state, expiration, order, replacement và revoked/voided purchase khi phù hợp.

| Android API/khái niệm | Trách nhiệm |
| --- | --- |
| `BillingClient` | Kết nối tới Google Play Billing service. |
| `queryProductDetailsAsync` | Lấy thông tin sản phẩm/gói/offers theo API SDK phù hợp. |
| `launchBillingFlow` | Khởi chạy luồng mua hàng do Google Play quản lý. |
| `PurchasesUpdatedListener` | Nhận callback khi purchase flow có kết quả. |
| `queryPurchasesAsync` | Truy vấn purchases hiện tại khi app khởi chạy lại/restore. |
| `Purchase.purchaseToken` | Bằng chứng cần chuyển backend theo account-auth và store contract. |
| `Purchase.PurchaseState.PENDING` | Giao dịch chưa hoàn tất; chưa cấp Pro. |
| `acknowledgePurchase / consumeAsync` | Hoàn tất/ghi nhận purchase đúng loại sản phẩm và policy của Google. |
| Google Play Developer API | Xác minh current purchase/subscription lifecycle phía server. |
| Google Real-time Developer Notifications | Tín hiệu cập nhật state qua backend message pipeline, cần đối soát. |

Google có thể thay đổi Billing Library/API và policy bắt buộc nâng phiên bản theo thời gian. **Không hardcode bản BillingClient cũ vào production chỉ vì snippet trong bài học**; kiểm tài liệu chính thức theo version target lúc phát hành.

### 12.2. Kotlin: intake purchase callback, không cấp Pro trong listener

```kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.BillingResult
import com.android.billingclient.api.Purchase
import com.android.billingclient.api.PurchasesUpdatedListener

interface PlayPurchaseIntake {
    fun persistForBackendVerification(
        purchaseToken: String,
        productIds: List<String>,
        isAcknowledged: Boolean
    )
}

class AppPurchasesUpdatedListener(
    private val intake: PlayPurchaseIntake
) : PurchasesUpdatedListener {
    override fun onPurchasesUpdated(
        result: BillingResult,
        purchases: MutableList<Purchase>?
    ) {
        if (result.responseCode != BillingClient.BillingResponseCode.OK) {
            // Show cancelled/error/pending UI using typed result.
            return
        }

        purchases.orEmpty().forEach { purchase ->
            when (purchase.purchaseState) {
                Purchase.PurchaseState.PURCHASED ->
                    intake.persistForBackendVerification(
                        purchaseToken = purchase.purchaseToken,
                        productIds = purchase.products,
                        isAcknowledged = purchase.isAcknowledged
                    )
                Purchase.PurchaseState.PENDING -> {
                    // Wait for completion; do not grant premium.
                }
                else -> {
                    // Handle state per supported Billing version.
                }
            }
        }
    }
}
```

**Đây không phải một luồng thanh toán hoàn chỉnh:** `persistForBackendVerification` phải lưu durable request/account binding, đưa vào background verification/retry, bảo vệ purchase token và không thực hiện network blocking trong callback UI. `BillingClient` phải được khởi tạo đúng version và kết nối/quản lifecycle. `BillingResponseCode.USER_CANCELED` khác trạng thái PENDING; đừng hiển thị “Đã mua thành công” cho mọi response non-error.

### 12.3. Khi app khởi chạy lại, cần query purchases

Không được phụ thuộc duy nhất vào `PurchasesUpdatedListener` của phiên mua lúc user đang ở màn hình paywall. Ví dụ:

```kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.QueryPurchasesParams

fun refreshPlaySubscriptions(
    billingClient: BillingClient,
    intake: PlayPurchaseIntake
) {
    val params = QueryPurchasesParams.newBuilder()
        .setProductType(BillingClient.ProductType.SUBS)
        .build()

    billingClient.queryPurchasesAsync(params) { result, purchases ->
        if (result.responseCode != BillingClient.BillingResponseCode.OK) {
            return@queryPurchasesAsync
        }
        purchases.forEach { purchase ->
            if (purchase.purchaseState ==
                com.android.billingclient.api.Purchase.PurchaseState.PURCHASED
            ) {
                intake.persistForBackendVerification(
                    purchaseToken = purchase.purchaseToken,
                    productIds = purchase.products,
                    isAcknowledged = purchase.isAcknowledged
                )
            }
        }
    }
}
```

Đây là skeleton cho các bản Billing Library có API `QueryPurchasesParams`; app cần có BillingClient kết nối sẵn, lifecycle cleanup và xử lý cả **INAPP/non-consumable** nếu sản phẩm sử dụng. `queryPurchasesAsync` chỉ trả những purchases mà SDK coi là thuộc current query theo semantics provider; **không phải toàn bộ lịch sử hoàn tiền/hết hạn**. Backend Store API/RTDN/đối soát mới là nguồn cập nhật phù hợp cho các transitions này.

### 12.4. Acknowledge đúng lúc, đúng loại

Google Play yêu cầu xử lý **acknowledgement** cho purchases cần được ghi nhận trong thời hạn do Google quy định để tránh hoàn tiền tự động; consumables dùng **consumption flow** theo kiểu sản phẩm. Luồng tốt:

1. Chỉ xử lý khi purchase thực sự ở `PURCHASED`, không acknowledge một pending purchase như đã giao sản phẩm.
2. Persist purchase proof an toàn và gửi backend xác minh/idempotent grant.
3. Khi entitlement/delivery đã được chấp nhận theo contract, **acknowledge/consume đúng chính sách** và lưu kết quả.
4. Nếu network/backend gặp sự cố, dùng retry bền, không chỉ retry khi user mở paywall.
5. Hạn acknowledge là **quy định của Google**, không được chọn tùy ý theo thời hạn offline lease.

Đừng bỏ bước acknowledgement vì “mua xong nút Pro sáng rồi”. Ngược lại cũng đừng acknowledge một purchase chưa được xử lý đủ để giao sản phẩm theo policy. Các điểm chính xác của deadline/exception nên kiểm từ tài liệu Google Play mới nhất khi triển khai.

### 12.5. Google Play subscription lifecycle

Subscription có thể liên quan:

- Trạng thái active, grace period, account hold, pause, expiry, resubscribe.
- Base plan/offers và thời điểm effective change.
- Purchase tokens thay đổi khi upgrade/downgrade/replacement, liên kết với purchase cũ.
- Refund/revoke/voided purchases.
- RTDN event types và snapshot current status từ **subscriptionsv2** Developer API.

Backend phải map **line items, expiry, subscriptionState, linked tokens** theo phiên bản API, không coi mọi token cũ đã biến mất là user bị thu hồi ngay. Với **multiple base plans/offers**, product ID đơn lẻ có thể chưa đủ để xác định grant/giá/kỳ hạn.

### 12.6. RTDN chỉ là tín hiệu

RTDN được đưa vào backend (thường qua Pub/Sub) để biết cần đối soát purchase token, chứ không phải một payload tự nó xác thực account premium mới:

```text
RTDN arrives:
  verify transport/authenticity and developer project context
  dedupe message/event
  identify packageName/product/purchaseToken type
  call Google Play Developer API for current state
  update verified purchase ledger
  derive new entitlement revision
  invalidate online caches / notify connected devices
```

RTDN có thể đến trễ hoặc nhiều lần, và thông điệp có thể báo event cũ sau khi server đã biết một state mới. **Không cập nhật quyền dựa vào thứ tự queue** mà không truy vấn/đối chiếu Store state.

## 13. Backend verification và account linking bảo vệ chống gian lận

### 13.1. API claim có auth và idempotency

Ví dụ hợp đồng do app thiết kế:

```text
POST /v1/me/store-purchases/claim
Authorization: authenticated application session
Body:
  provider = APP_STORE | GOOGLE_PLAY
  environment = SANDBOX | PRODUCTION
  signedTransactionJws? (App Store)
  purchaseToken? (Google Play)
  productId? hint only; server verifies actual product
  idempotencyRequestId

Server:
  checks caller identity, expected app and environment
  validates proof with Store Server API/signature
  ensures purchase ownership/account-binding policy
  stores verified ledger upsert idempotently
  derives entitlement revision
  returns canonical entitlement snapshot
```

**Không chấp nhận yêu cầu mua hàng khi client chỉ gửi product ID hoặc order screenshot.** Nếu một valid purchase đã được claim bởi tài khoản khác, xử lý conflict/restore theo policy support thay vì im lặng nhân đôi grant.

### 13.2. Backend pseudocode

```text
claimPurchase(sessionUser, provider, proof):
  require authenticated session
  validate proof size/type and provider selection

  verified = storeVerifier(provider).resolveCurrentPurchase(proof)
  require verified.appId == configured app
  require verified.environment == allowed environment
  require verified.productId in serverCatalog
  require verified.status is recognized

  BEGIN TRANSACTION
    purchase = upsertStorePurchaseByStableIdentity(verified)
    enforceAccountBindingOrRecordedTransferPolicy(
      purchase, sessionUser.accountId
    )
    saveVerifiedEvidenceAndTimestamp(purchase, verified)
    current = deriveAccountEntitlements(
      sessionUser.accountId, allVerifiedPurchaseEvidence
    )
    bumpRevisionOnlyWhenEffectiveDecisionChanges(current)
    persistSnapshotAndAudit(current)
  COMMIT

  return latestCanonicalEntitlementSnapshot(sessionUser.accountId)
```

Các transaction khóa DB cần được thiết kế sao cho concurrent claims của **cùng purchase token/transaction chain** không thể cấp hai subscription dùng chung trái policy. Store API request thường **không nằm trong DB transaction dài**; verify trước và dùng compare-and-set/unique key/version, rồi có reconciliation để xử lý kết quả đến muộn.

### 13.3. Khóa chứng cứ theo scope

- App Store production transaction của bundle A không được đổi thành app B entitlement.
- Google Play token của package khác không được claim vào ứng dụng này.
- Sandbox purchase/test environment không được tạo quyền production nếu không có sandbox policy riêng.
- Gói `pro_monthly` của store A không tự map vào `enterprise_admin`; map quyền theo catalog trên server.
- Account/tenant khác nhau không được merge dữ liệu chỉ vì cùng Apple ID/Google account trên thiết bị.
- Một user có thể hợp pháp có **nhiều devices**; policy phải phân biệt multi-device access hợp lệ với purchase sharing trái quy định.

### 13.4. iOS appAccountToken và Android obfuscated account IDs

Hai nền tảng có các phương tiện gắn **opaque account identifiers** vào purchase flow (ví dụ StoreKit `appAccountToken` và Google Billing `obfuscatedAccountId`/`obfuscatedProfileId` theo SDK). Chúng hỗ trợ correlation/fraud/account linking nhưng:

- Không nên là email, số điện thoại, raw username/PII.
- Không phải access token và không thay backend login.
- Không được dùng như bằng chứng “user hiện tại = purchaser” nếu đã logout/đổi account.
- Phải có chính sách migration/restore khi account app bị xóa hoặc đổi ID.

### 13.5. Bảo vệ Apple/Google server credentials

Private keys, Google Play service account credentials và App Store Server API secrets **chỉ ở backend/secret manager**, không commit vào app bundle/Info.plist/Android assets. App có thể chứa **public verification keys/cert policy** cần thiết để xác minh offline lease, nhưng không chứa private signing key của entitlement service. Backend phải rotation/revocation credentials và giám sát quyền truy cập.

### 13.6. Tránh receipt replay và purchase spoof

Một attacker có thể gửi lại purchase proof hợp lệ của người khác hoặc từ sandbox:

1. Server verify provenance, app identifier, environment, product.
2. Enforce unique purchase ownership/account mapping theo policy.
3. Fetch current store state (kể cả refund/revoke).
4. Dedupe repeated claims.
5. Không cấp quyền dựa vào `purchaseTime` do client tự khai.
6. Với token có thể liên kết purchase replacement, resolve chain đúng.
7. Audit conflicts an toàn và cho user flow support/restore hợp pháp.

Chữ ký giao dịch xác minh chứng cứ từ store, **không tự xác minh người đang đăng nhập app được phép dùng nó**.

## 14. Webhook/RTDN, đối soát và chống race cập nhật quyền

### 14.1. Bốn nguồn tín hiệu có thể cùng xuất hiện

Một purchase có thể được backend biết qua:

1. **App claim** ngay sau giao dịch thành công.
2. **App restore/query** sau khi khởi động lại hoặc user đổi thiết bị.
3. **Apple Server Notifications V2 / Google RTDN** từ provider.
4. **Periodic/reconciliation job** chủ động hỏi server API của store.

Không nguồn nào trong bốn nguồn được giả là **luôn đến trước và chỉ đến một lần**. Entitlement reducer phải idempotent và dựa trên evidence verified.

### 14.2. Race thứ tự renewal và refund

```mermaid
sequenceDiagram
    participant STORE as App Store / Google Play
    participant Q as Notification Queue
    participant API as Verification Worker
    participant DB as Ledger / Entitlement DB
    STORE->>Q: EVENT-1 renewal at 11:55
    STORE->>Q: EVENT-2 refund at 12:00
    Q->>API: EVENT-2 arrives first
    API->>STORE: Fetch current transaction/subscription status
    STORE-->>API: Revoked / refunded state
    API->>DB: Persist verified REVOKED revision 18
    Q->>API: EVENT-1 arrives late
    API->>STORE: Reconcile current status, not blindly set ACTIVE
    STORE-->>API: Still revoked
    API->>DB: No downgrade to old ACTIVE revision
```

Nếu backend lưu `lastWebhookType` rồi ánh xạ trực tiếp thành quyền, một notification đến muộn có thể **mở khóa lại** người đã bị refund. Một reducer đúng cần **store current state, event provenance, account scope và quyết định có version**.

### 14.3. Thiết kế event inbox/outbox phía server

```text
StoreNotificationInbox:
  provider
  verifiedMessageId
  receivedAtUtc
  eventType
  purchaseIdentity
  verificationStatus
  processingStatus
  retryAtUtc
  attempts

EntitlementChangeOutbox:
  accountId
  newRevision
  changedGrantKeys
  reason
  createdAtUtc
  deliveryStatus
```

Hàng đợi server phải có **at-least-once processing + idempotent updates**. Ghi receipt provider rồi crash trước khi cập nhật ledger phải có retry/reconciliation. Nếu đã cập nhật ledger nhưng gửi invalidation lên WebSocket thất bại, client online vẫn có thể fetch snapshot qua HTTP/onResume; invalidation push chỉ là **tín hiệu nhanh hơn**.

### 14.4. Không lấy event timestamp làm một thứ tự tuyệt đối thiếu kiểm chứng

Provider event timestamps có thể:

- Biểu diễn thời gian gửi thông báo chứ không phải business effective time.
- Đến muộn so với lần gọi store API từ app.
- Cùng transaction có nhiều events lifecycle.
- Có sự khác biệt semantics giữa Apple/Google và sandbox/production.

Do đó cần giữ **verified status snapshot + effective time + revision riêng backend**. Khi có tranh chấp/phức tạp, fetch current Store API và **recompute quyền**. Đừng dùng chỉ `MAX(receivedAt)` để chọn trạng thái thật.

### 14.5. Event đến hai lần phải không làm tăng hạn hai lần

Ví dụ lỗi:

```text
onRenewedEvent():
  paidThrough += 30 days
```

Một notification renewal bị giao lại hai lần sẽ cộng **60 ngày** sai. Đúng hơn:

```text
onRenewalHint():
  verified = storeApi.getCurrentSubscription()
  storePeriodEndUtc = verified.expiry
  recomputeEntitlementFromVerifiedState()
```

**Không tính thời hạn mua hàng bằng cộng số ngày dựa trên số lần webhook**; chu kỳ tháng có ngày khác nhau, store có proration, grace, billing issue và promotional offers.

### 14.6. Reconciliation lịch trình và trigger

Một hệ thống có thể đối soát theo:

- Khi app claim mới.
- Khi Store notification/RTDN đến.
- Khi user bấm Restore/Refresh và có auth.
- Khi client đang online phát hiện quyền sắp hết/hết.
- Scheduled server reconciliation cho purchases gần hạn, ở trạng thái billing issue hoặc có events chưa hoàn tất.
- Khi support cần điều tra chênh lệch giữa ledger và provider.

Chu kỳ reconcile là quyết định vận hành theo API quota/chi phí và độ nhạy của sản phẩm; không hứa “mọi tài khoản đồng bộ chính xác mỗi 60 giây” nếu store/OS/network không bảo đảm.

### 14.7. Không phá quyền chỉ vì webhook mất

Một người dùng đã trả tiền, thuê bao vừa được gia hạn, nhưng Store notification đến muộn. Nếu server có last verified period end và chưa có proof mới:

- Không được **tự giả gia hạn thêm một tháng** vô điều kiện.
- Không nên hiển thị lời khẳng định **“bạn đã hủy thuê bao”** chỉ vì thiếu notification.
- Có thể hiện `NEEDS_VERIFICATION`/service issue trong thời gian đối soát; có policy grace hợp lệ nếu store cung cấp.
- Cho user kích hoạt Restore/Refresh để backend gọi provider API.
- Hỗ trợ khi API outage, không biến lỗi 503 thành mặc định “purchase gian lận”.

**Cân bằng:** tránh cấp sai quyền vô hạn, nhưng không đổ lỗi cho người dùng khi chứng cứ từ store đến chậm.

## 15. Giao thức đồng bộ server → thiết bị và cache có revision

### 15.1. Polling có giới hạn, invalidation là hint

Thiết bị có thể đồng bộ:

- Sau login/switch account.
- Sau purchase/restore claim backend thành công.
- Khi app foreground hoặc người dùng mở màn hình Pro.
- Trước feature nhạy cảm theo policy.
- Khi có **push/websocket invalidation** trong lúc online.
- Khi snapshot vượt `refreshAfterUtc`, với retry/backoff hợp lý.

Không bắt app gọi HTTP từng frame. Nhưng nếu backend đã trả một quyết định mới, client cần **persist/apply atomically** trước khi UI định mở feature.

### 15.2. API snapshot có version

```text
GET /v1/me/entitlements
Authorization: Bearer <app-session>
If-None-Match: "acct-42-entitlement-17" (optional)

200 OK:
  accountId, revision 18, serverTime, grants, offline lease, policyVersion
  ETag: "acct-42-entitlement-18"

304 Not Modified:
  only if server verified ETag/version actually unchanged

401:
  session invalid, require re-auth

403:
  account restricted / authorization denial as specified

503:
  temporary service issue, retry with bounded backoff
```

Nếu dùng `304`, phải có cache đã xác minh hợp lệ và biết request được authenticate cho đúng account; **không coi 304 là quyền được gia hạn**. Cache-control/ETag có thể tối ưu network, không thay `accessUntil` hoặc offline lease expiration.

### 15.3. Chống response đến muộn ghi đè revision mới

```text
T1: request A for entitlement rev 17 starts
T2: server revokes and commits rev 18
T3: request B for rev 18 finishes quickly, client saves rev 18
T4: response A arrives late with rev 17

Correct:
  client compare-and-set incoming revision
  reject rev 17 if current stored revision is 18
  never replace REVOKED with stale ACTIVE
```

Android Room hoặc iOS persistence phải dùng một giao dịch so sánh revision trong scope account, không chỉ hai callbacks set mutable `premiumState` không khóa.

### 15.4. Kotlin: reducer tránh stale response

```kotlin
data class EntitlementSnapshot(
    val accountId: String,
    val revision: Long,
    val policyVersion: Int,
    val grants: Map<String, Boolean>,
    val fetchedAtEpochMs: Long
)

fun chooseNewerSnapshot(
    stored: EntitlementSnapshot?,
    incoming: EntitlementSnapshot,
    activeAccountId: String
): EntitlementSnapshot? {
    if (incoming.accountId != activeAccountId) return null
    if (stored == null) return incoming
    if (stored.accountId != incoming.accountId) return null
    return when {
        incoming.revision > stored.revision -> incoming
        incoming.revision < stored.revision -> stored
        incoming.policyVersion == stored.policyVersion &&
            incoming.grants == stored.grants -> stored
        else -> null // Same revision with incompatible content.
    }
}
```

**Chú ý:** nếu incoming và stored có **cùng revision nhưng payload khác nhau**, đó là lỗi giao thức/caching cần báo, **không** mặc định lấy incoming. Ví dụ trả `null` để caller xử lý lỗi giao thức; production cần định nghĩa rõ khác biệt **không có quyền** với **conflict cần đối soát**, có hash/signature/version check và kiểm cả accessUntil/lease fields chứ không chỉ boolean grants. Revision chỉ tăng khi effective decision thay đổi; metadata refresh độc lập phải được định nghĩa nhất quán.

### 15.5. SQLite/Room CAS mang tính quyết định

Ví dụ pseudocode:

```sql
UPDATE entitlement_cache
SET revision = :incomingRevision,
    signedLease = :newSignedLease,
    decisionSnapshot = :newSnapshot
WHERE accountId = :accountId
  AND revision < :incomingRevision;
```

Việc **INSERT khi chưa có row** cần transaction/upsert với unique constraint, và giá trị null/ban đầu phải được xử lý. Không giữ snapshot mới trong RAM nhưng quên cập nhật DB khi process chết ngay sau response.

### 15.6. Invalidation revision và offline lease đã phát

Server có thể gửi:

```json
{
  "type": "ENTITLEMENTS_CHANGED",
  "accountId": "acct-42",
  "newRevision": 18
}
```

Thiết bị online nhận hint, thực hiện authenticated GET và biết revoke. **Không tin payload hint như quyết định grant** — nó có thể trễ, giả, thiếu. Thiết bị offline không nhận hint; **offline lease cũ vẫn chịu giới hạn đã cấp**. Khi reconnect, server revision cao hơn cắt quyền cũ.

### 15.7. Lịch refresh phải có jitter/backoff và không gây storm

Nếu 1 triệu thiết bị cùng có `refreshAfterUtc=00:00`, tất cả có thể gọi API đồng loạt. Sử dụng cache expiration với **jitter**, retry/backoff, coalesce concurrent requests và conditional GET khi phù hợp. Đừng biến mỗi màn hình Pro thành một network request độc lập trong một giây.

Tuy nhiên, giảm tần suất refresh không cho phép server bỏ authorization ở cloud endpoints; **policy cache chỉ tối ưu client UX**, không thay server-side entitlement checks.

## 16. Đa thiết bị, đa tài khoản, restore và thay đổi product

### 16.1. App account khác store account

Một iPhone có thể:

- Đăng nhập ứng dụng `acct-A`.
- Dùng Apple Account khác để thực hiện IAP.
- Đổi user ứng dụng sang `acct-B` sau đó.
- Có Family Sharing hoặc purchases từ trước.

Một Android có thể dùng Google Play account khác với email đăng nhập app. Vì vậy:

**Purchase thuộc store identity/transaction**, còn **quyền ứng dụng thuộc account theo policy backend**. Không suy ra tất cả purchases trên thiết bị được cấp cho user app đang mở lúc callback đến.

### 16.2. Khi A logout và B login trên cùng thiết bị

```text
Device A before logout:
  appAccount=acct-A
  leaseRevision=17 for acct-A, PRO_EXPORT allowed

After logout/login:
  appAccount=acct-B
  must NOT read lease acct-A to unlock Pro for B
  must NOT show cached Pro documents A to B
  must fetch/recover B entitlements

Late callback:
  purchase proof from A can arrive after B login
  claim must resolve correct account ownership or hold for review
```

Đừng dùng mutable global `currentAccountId` tại callback cuối để quyết định ownership của một purchase được bắt đầu bởi tài khoản khác. Gắn transaction attempt với **account intent/scope bất biến**, và backend account binding giải quyết conflicts.

### 16.3. Đổi thiết bị hoặc reinstall

Thiết bị mới không có lease cũ nhưng user có thể còn purchase hợp lệ:

1. User đăng nhập app account.
2. App query StoreKit/Play purchases hoặc dùng Restore theo user intent.
3. Backend kiểm store proof và account mapping.
4. Server trả entitlement snapshot/lease mới đúng installation.
5. App mở feature theo bản mới, không khôi phục cached boolean từ backup không kiểm.

Đối với user đã mua subscription nhưng subscription không hiển thị ở account hiện tại, **không tự yêu cầu mua lại ngay**; có Restore/Help flow để xử lý receipt/account mismatch.

### 16.4. Chuyển purchase giữa account app có thể là nghiệp vụ nhạy cảm

Một purchase có thể đã được claim bởi account cũ. Nếu user muốn chuyển qua account mới:

- Xác minh ownership phù hợp store.
- Tuân điều khoản dịch vụ, Family Sharing, khả năng recovery.
- Có support/audit để chống cùng proof mở khóa nhiều accounts trái policy.
- Không tự “unlink A và bind B” chỉ vì B gửi lại token cũ.
- Chỉ cấp quyền mới sau khi backend xác nhận được phép transfer, và cập nhật revision cả hai accounts.

### 16.5. Family Sharing không phải perpetual duplicate licenses

Một số products/subscriptions Apple có khả năng chia sẻ theo family khi được hỗ trợ/configured. Người được chia sẻ có thể nhận quyền hợp lệ **khi điều kiện chia sẻ còn hiệu lực**, và có thể mất quyền sau khi bị rời nhóm hoặc purchase không còn được chia sẻ. Backend cần policy nhận biết ownership/source và xử lý revoke riêng; không tạo một **permanent non-consumable local flag** không thể thu hồi.

### 16.6. Downgrade và “hủy app subscription” không tự xóa account

Một user có thể muốn:

- Hủy auto-renew nhưng vẫn dùng đến paid-through.
- Hạ gói Pro → Basic ở kỳ sau.
- Chuyển mua trên Android sang dùng iOS cùng app account (nếu policy/entitlement cho phép).
- Xóa app account nhưng store subscription vẫn có thể tiếp tục nếu không thực hiện hủy tại store.

App cần UX giải thích **mua hàng qua nhà cung cấp nào**, nơi quản lý subscription và cách khôi phục. Cross-platform access là quyền do backend cấp theo chính sách và chứng cứ store; không đồng nghĩa một giao dịch Android có thể sửa/cancel billing trực tiếp trong Apple App Store.

### 16.7. Tài khoản doanh nghiệp, tenant và license pool

Nếu Pro thuộc **organization license pool** chứ không phải cá nhân, entitlement là phép giao giữa:

```text
verified subscription/enterprise purchase
AND current organization's license allocation
AND user's membership/role
AND device/offline policy
AND current feature-specific permissions
```

Một người được cấp license ngày hôm qua nhưng đã rời tổ chức hôm nay **không được dùng data tenant cũ** chỉ vì offline lease Pro còn hạn. Điều này đòi hỏi app tách **quyền sử dụng tính năng** khỏi **quyền truy cập dữ liệu tenant**, và có offline revocation policy phù hợp dữ liệu nhạy cảm.

## 17. Bảo mật và các trường hợp lỗi khó: không tin client, không làm mất dữ liệu

### 17.1. Các vùng chứa chứng cứ có mức bảo vệ khác nhau

| Dữ liệu | Nơi lưu khuyến nghị | Lý do |
| --- | --- | --- |
| Store private keys/Google service credentials | Backend secret manager. | Không đưa private key vào mobile app binary. |
| Raw purchase token/signed transaction proof | Backend ledger hạn chế quyền; client transient/durable protected retry store khi cần. | Có thể bị lạm dụng để claim/replay, không log. |
| Server entitlement snapshot | App-private cache theo account/device, có kiểm revision. | Phục vụ UI và offline lease; không tự biến thành proof server. |
| Signed offline lease | App-private protected storage, verify signature khi dùng. | Hạn sử dụng và scope; không phải secret dùng thay auth. |
| Access/refresh tokens | Android secure storage/Keystore-backed scheme và iOS Keychain theo threat model. | Bảo vệ session credentials; không ghi vào Preferences plain text tùy tiện. |
| Ghi chú/tệp do người dùng tạo | Local DB/files, encryption/backup/account partition theo policy. | Dữ liệu không được xóa chỉ vì Pro expired. |
| Analytics/telemetry | Mã sự kiện/tình trạng đã giảm PII, retention phù hợp. | Không log raw receipt/transaction/purchase token. |

Signed lease **có thể chứa metadata nhận dạng account/device**, nên cũng cần bảo vệ về privacy; không gửi nguyên JWT/JWS lên crash report. Chữ ký xác thực issuer/claims, không **mã hóa** nội dung token. Nếu claims có thông tin nhạy cảm, nên giảm/minimize hoặc dùng encrypted representation phù hợp.

### 17.2. Client tampering và giới hạn bản cấp phép offline

Một app binary chạy trên thiết bị của người dùng có thể bị sửa, đặc biệt máy root/jailbreak hoặc binary repackaged. Vì vậy:

- Không thể coi offline local feature gate là biện pháp chống gian lận tuyệt đối.
- Không hardcode backend entitlement signing private key trong app.
- Không chỉ làm mờ nút Pro để bảo vệ API cloud; server phải kiểm.
- Có thể dùng platform integrity signals (Play Integrity/App Attest/DeviceCheck...) tùy threat model, nhưng **không coi tín hiệu đó là purchase proof**.
- Không dùng một `SharedPreferences.isPremium`/`UserDefaults.isPremium` không kiểm phiên bản làm quyền dài hạn.
- Nếu nhu cầu bảo vệ giá trị cao và thu hồi nhanh, thiết kế **server-mediated access** thay vì cố khóa mọi thứ trong offline client.

### 17.3. Session hết hạn trong lúc quyền Pro vẫn hiệu lực

App có thể có:

```text
Store subscription: ACTIVE
Server PRO entitlement: ALLOW
App access token/session: EXPIRED
Offline lease: valid for 6 hours
```

Với **local PDF export**, product có thể cho phép khi người dùng đã unlock dữ liệu local và offline lease có hiệu lực. Với **cloud sync**, user cần đăng nhập lại; server không cho phép dùng signed entitlement lease như một **access token**. Đừng thông báo “Bạn chưa mua Pro” khi vấn đề thật là **session cần xác thực lại**.

### 17.4. Lỗi do backend/store API và lỗi không có quyền phải khác UX

| Kết quả | Ý nghĩa | Hành động |
| --- | --- | --- |
| 200 + ALLOW verified | Có grant theo policy. | Cập nhật state/lease, mở tính năng hợp lệ. |
| 200 + REVOKED/EXPIRED verified | Không còn grant. | Khóa premium phù hợp, hiển thị hướng quản lý/restore. |
| 401 | Không có session hợp lệ. | Login/refresh auth đúng account. |
| 403 account/tenant unauthorized | Không có quyền thao tác với scope này. | Không fallback sang account khác hoặc lease cũ. |
| 404 purchase not found/unrecognized | Chưa xác minh purchase. | Khuyến khích Restore/Support, không tự cấp grant. |
| 409 purchase linked to other account | Account ownership conflict. | Không double claim; cho hỗ trợ/flow chuyển quyền được phép. |
| 429 | Rate limit. | Backoff có jitter/Retry-After khi áp dụng. |
| 502/503/timeout | Tạm thời chưa biết. | Giữ last verified state theo TTL/lease policy; retry, không khẳng định user không trả tiền. |
| Invalid signed lease | Chứng cứ không tin cậy. | Deny offline, xóa/đánh dấu cache lỗi và refresh an toàn. |
| Clock/boot anchor invalid | Không thể xác minh hạn offline. | Needs online check hoặc hạn chế theo explicit risk policy. |

Một server `403` có thể là **entitlement denial** hoặc **data authorization denial**, nên API trả reason code có cấu trúc và ứng dụng phân biệt mà không làm rò chi tiết bảo mật. Không cho user vào dữ liệu tenant A chỉ vì thuê bao Pro cá nhân còn hiệu lực.

### 17.5. Cache/lease bị sửa và replay

Một attacker có thể thử:

- Sửa JSON từ `"decision":"DENY"` thành `"ALLOW"`.
- Đổi `expiresAt` sang năm 2100.
- Copy lease của device A sang B.
- Replay lease cũ revision 17 sau khi đã nhận revocation revision 18.
- Chỉnh wall clock lùi thời gian.
- Thay package/bundle/store environment trong proof gửi backend.

Thiết kế đối phó:

1. Verify signature/algorithm/issuer/audience/subject/device claims.
2. Dùng trusted time anchor và bounded offline lifetime.
3. Lưu **max observed entitlement revision/revocation floor** bền theo account, không cho snapshot cũ hạ version.
4. Re-check server trên reconnect/feature quan trọng.
5. Backend giữ quyền bảo vệ cloud features và user data.
6. Chấp nhận rằng **rooted client có thể bypass local UI check**, vì vậy không hứa chống gian lận tuyệt đối offline.

### 17.6. App bị kill giữa transaction và cache update

```text
T1 StoreKit/Billing returns verified/purchased transaction
T2 client sends claim to backend
T3 backend verifies and commits PRO entitlement
T4 HTTP response to client is lost / process killed

Recovery:
  re-query StoreKit/current purchases if needed
  retry claim with same transaction/purchase identity
  backend upsert idempotently
  fetch canonical account entitlement revision
  no second billing charge, no duplicate grant
```

Không tạo purchase mới chỉ vì lần đầu backend ACK bị mất. Callback purchase và server entitlement sync có thể chạy nhiều lần; dùng **idempotent account/transaction binding**, không cộng thêm một tháng access khi claim lặp.

### 17.7. App offline hết lease nhưng còn dữ liệu người dùng

Nếu local lease hết lúc 09:00 và user không có mạng:

- Giữ nguyên ghi chú; không tự xóa/quét DB.
- Có thể khóa các thao tác **Pro-only mới** theo policy.
- Cho phép tiếp tục **xem dữ liệu cơ bản** khi account/local authentication hợp lệ.
- Hiển thị **“Cần kết nối để xác minh gói”**, kèm ngày đồng bộ cuối/hạn đã biết.
- Nếu user cần export dữ liệu theo nghĩa vụ sản phẩm, cung cấp đường xuất dữ liệu tối thiểu theo policy và luật liên quan, không bắt buộc trả phí để lấy dữ liệu của chính mình trong mọi trường hợp.

Đừng để app mất mạng gây data loss hoặc vòng login/in-app purchase không thể thoát.

### 17.8. Webhook security và secret rotation

Apple Server Notification signed JWS/Google Pub/Sub authenticated delivery phải được xác minh theo contract. Backend cần:

- Validate issuer/project/topic/app/environment.
- Dedupe message ID và lưu original evidence.
- Rate-limit và chống replay.
- Quản service credentials/private keys bằng secret manager, rotation policy.
- Không công khai endpoint có thể sửa quyền chỉ bằng một JSON tự nhận “REFUND”.
- Retry/backoff/monitor dead-letter queue cho events không xử lý được.

Ghi nhận **receipt notification thành công** không bằng đã **recompute entitlement** xong; cần lưu retry trạng thái xử lý bền.

## 18. Thiết kế UX: khi nào hiển thị Pro, hết hạn, offline, restore?

### 18.1. Một screen state phong phú hơn boolean

```text
UiEntitlementState:
  CHECKING
  ACTIVE
  ACTIVE_AUTO_RENEW_OFF
  IN_GRACE_PERIOD
  PAYMENT_ACTION_REQUIRED
  EXPIRED
  REVOKED
  OFFLINE_ALLOWED_UNTIL
  NEEDS_ONLINE_VERIFICATION
  PURCHASE_PENDING
  RESTORE_CONFLICT
  SERVICE_UNAVAILABLE
```

Mỗi state có thông điệp/ngữ cảnh riêng. Không gom mọi lỗi thành **“Bạn chưa mua gói Pro”**.

### 18.2. Mẫu nội dung UX cho từng state

| State | Gợi ý nội dung | Action phù hợp |
| --- | --- | --- |
| ACTIVE | “Gói Pro đang hoạt động.” | Xem gói/quyền được cấp. |
| ACTIVE_AUTO_RENEW_OFF | “Pro còn hiệu lực đến 01/01/2027. Tự gia hạn đã tắt.” | Quản lý thuê bao tại store. |
| IN_GRACE_PERIOD | “Quyền Pro tạm thời vẫn hoạt động; vui lòng kiểm tra phương thức thanh toán.” | Mở quản lý thanh toán/store. |
| PURCHASE_PENDING | “Giao dịch đang chờ xử lý/phê duyệt.” | Theo dõi/khôi phục, không tự mua lại liên tục. |
| OFFLINE_ALLOWED_UNTIL | “Bạn có thể dùng các tính năng Pro ngoại tuyến đến ...” | Tiếp tục local; đồng bộ khi có mạng. |
| NEEDS_ONLINE_VERIFICATION | “Cần kết nối để xác minh quyền Pro.” | Thử lại, nhập dữ liệu cơ bản tiếp tục. |
| EXPIRED | “Gói đã hết hiệu lực theo thông tin được xác minh.” | Gia hạn/mở quản lý/restore. |
| REVOKED | “Quyền sử dụng đã được thu hồi.” | Xem hỗ trợ/chi tiết theo policy. |
| RESTORE_CONFLICT | “Giao dịch đang liên kết với một tài khoản khác.” | Chọn đúng account/liên hệ hỗ trợ. |
| SERVICE_UNAVAILABLE | “Tạm chưa kiểm tra được trạng thái mua hàng.” | Thử lại, giữ dữ liệu, không buộc mua lại. |

Thời điểm hiển thị là dữ liệu sản phẩm **từ server/store**; không lấy string cũ trong UI làm sự thật vĩnh viễn. Với grace period, chỉ hiển thị “còn quyền” khi policy thực sự cấp, không tự hứa user chắc chắn còn X ngày nếu provider chưa xác nhận.

### 18.3. Paywall sau khi app offline

Nếu lease đã hết và user đang offline:

- Không tự mở màn hình thanh toán buộc trả tiền lần nữa để xử lý network outage.
- Hiển thị đúng **“Chưa thể xác minh”** và thời điểm cache cuối.
- Nút “Thử lại” hoạt động khi có mạng; có thể kiểm network trước khi gọi store.
- Cho user dùng những phần miễn phí và đọc dữ liệu của mình theo policy.
- Đừng tự sửa/đổi SKU hoặc chọn store khác để né trạng thái chưa xác minh.

### 18.4. Restore Purchases là một use case riêng

Restore nên:

1. Được user chủ động chọn hoặc được khởi chạy theo app startup policy không gây UX phiền.
2. Query current transactions/purchases theo Apple/Google SDK.
3. Gửi evidence backend, kiểm account linking.
4. Cập nhật entitlement snapshot sau server xác minh.
5. Báo rõ nếu không tìm thấy purchase, có ownership conflict hoặc store tạm không kết nối được.

Không gọi Restore là “mua lại” và không hứa giao dịch Google có thể được hoàn tiền qua app iOS. Nếu account được chia sẻ nhiều thiết bị khác store, backend policy cần giải thích người dùng được dùng quyền ở đâu.

### 18.5. Tính năng bị khóa khác dữ liệu bị mất

Đừng xoá file Pro đã tạo khi subscription hết. Ví dụ người dùng tạo 10 PDF lúc Pro còn hiệu lực:

- Access đến file đã tạo có thể khác quyền **tạo PDF mới**.
- Nếu PDF thuộc local data, cần chính sách sở hữu/backup/retention độc lập.
- Nếu feature liên quan dữ liệu cloud và server account authorization, không cho dữ liệu tenant không được phép dù local Pro cache còn hạn.
- Khi khóa một nút, cung cấp lời giải thích và đường phục hồi thay vì im lặng không phản hồi.

### 18.6. Accessibility, localization và privacy

- Status/grace/expiry phải có text có thể đọc bởi TalkBack/VoiceOver; không chỉ màu badge.
- Hiển thị ngày/hạn theo timezone địa phương nhưng giữ UTC/instant trong logic.
- Nêu rõ **đã trả phí đến ngày nào** khác **lease offline đến khi nào**.
- Không log/screenshot raw purchase tokens, order receipts hoặc các PII từ store trong support UI.
- Trong paywall nêu điều khoản, giá/cadence/trial/auto-renew/đường quản lý theo chính sách store áp dụng.
- Không dùng dark patterns khiến user tưởng đã hủy thuê bao khi chỉ tắt một nút local.
- Nếu user có trạng thái có thể phải trả phí nhưng chưa thể verify, có đường trợ giúp chứ không bắt mua lại ngay.

### 18.7. Telemetry trung thực

| Metric | Nghĩa | Không được coi là |
| --- | --- | --- |
| Paywall opened | User nhìn thấy màn hình mua. | Đã mua. |
| Purchase flow started | SDK flow được mở. | Giao dịch thành công. |
| Store purchase callback PURCHASED/verified | Có evidence local phù hợp. | Backend đã cấp grant cho account này. |
| Backend purchase claim verified | Server đã kiểm proof. | Lease đã đến mọi thiết bị. |
| Entitlement revision 18 issued | Server đã đổi quyết định. | Device offline đã nhận revision 18. |
| Device lease expires | Quyền local trong lease kết thúc. | Store subscription nhất thiết hết hạn cùng lúc. |
| Refund/revoke verified | Quyền bị server thu hồi. | Mọi bản sao local đã bị xóa. |
| API 403 after revoke | Server đã từ chối action cụ thể. | User đã được cảnh báo trên offline device. |

Tên metric nên phản ánh **bằng chứng thực tế**, không suy ra “exactly-once delivered to all devices” từ một provider webhook.

## 19. Kiểm thử: 60 tình huống entitlement, thời hạn, offline và revocation

### 19.1. Các tầng kiểm thử không được thay thế nhau

| Tầng | Kiểm được | Không thể kết luận |
| --- | --- | --- |
| **Domain/unit** | State machine, grants, offline policy, min-of-limits, account scope, revision ordering, clock anchor, validators. | Store thật sẽ trả dữ liệu chính xác trong mọi tình huống. |
| **Backend/integration** | Apple/Google verifier adapters, DB unique/CAS, idempotency, webhook/RTDN, concurrent claims, protected APIs. | Thiết bị offline thật sẽ tuân iOS/Android lifecycle. |
| **Store sandbox/test environment** | Purchase, renewal, pending, refund, restore, StoreKit test/Play license test theo công cụ. | Sandbox timing/behavior hoàn toàn bằng production. |
| **Device/end-to-end** | Cold start, background, network switching, clock change, reinstall, multi-account, offline PDF gate, UI/permissions. | App không thể bị sửa trên rooted/jailbroken device. |

Với Apple/Google test purchase, dùng **sandbox/test accounts và official StoreKit/Play Billing test tools**. Không dùng giao dịch thật của khách, raw store credentials hoặc purchase tokens thật trong log/screenshot.

### 19.2. Unit test hạn lease với fake trusted clock

```kotlin
data class LeaseBounds(
    val issuedAtMs: Long,
    val serverAccessUntilMs: Long,
    val productPolicyMaxOfflineMs: Long,
    val additionalPolicyLimitMs: Long
)

fun calculateOfflineExpiry(bounds: LeaseBounds): Long? {
    if (bounds.productPolicyMaxOfflineMs < 0) return null
    if (bounds.issuedAtMs >
        Long.MAX_VALUE - bounds.productPolicyMaxOfflineMs
    ) return null
    return minOf(
        bounds.serverAccessUntilMs,
        bounds.issuedAtMs + bounds.productPolicyMaxOfflineMs,
        bounds.additionalPolicyLimitMs
    )
}
```

Khi `issuedAt + maxOffline` tràn số, cần fail closed thay vì tạo thời hạn trong tương lai không xác định. **Thời hạn bằng đúng thời điểm now** nên được coi là hết hạn nếu policy dùng khoảng `[notBefore, expiresAt)`.

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class LeaseBoundsTests {
    @Test
    fun cannotPassKnownPaidThrough() {
        val start = 1_000_000L
        val expiry = calculateOfflineExpiry(
            LeaseBounds(
                issuedAtMs = start,
                serverAccessUntilMs = start + 2 * 60 * 60 * 1000L,
                productPolicyMaxOfflineMs = 24 * 60 * 60 * 1000L,
                additionalPolicyLimitMs = Long.MAX_VALUE
            )
        )
        assertEquals(start + 7_200_000L, expiry)
    }

    @Test
    fun overflowDoesNotMintInfiniteLease() {
        assertNull(calculateOfflineExpiry(
            LeaseBounds(
                issuedAtMs = Long.MAX_VALUE - 1L,
                serverAccessUntilMs = Long.MAX_VALUE,
                productPolicyMaxOfflineMs = 30_000L,
                additionalPolicyLimitMs = Long.MAX_VALUE
            )
        ))
    }
}
```

**Giới hạn:** function phải được gọi **ở backend** khi phát lease, trên trusted server time và policy; client không được tự gọi function để tự gia hạn entitlement. Unit test trên chỉ kiểm phép toán, không kiểm store proof, signature hoặc quyền tài khoản.

### 19.3. Unit test khi user B dùng lease account A

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class OfflineGateTests {
    @Test
    fun accountMismatchAlwaysDenies() {
        val grant = OfflineGrant(
            accountId = "acct-A",
            installationId = "device-1",
            grantKey = "PRO_EXPORT",
            revision = 17,
            notBeforeEpochMs = 100L,
            expiresAtEpochMs = 200L,
            policyVersion = 3,
            signatureVerified = true
        )

        assertEquals(
            EntitlementCheck.Denied,
            decideOfflineGrant(
                grant = grant,
                currentAccountId = "acct-B",
                currentInstallationId = "device-1",
                requestedGrant = "PRO_EXPORT",
                conservativeTrustedTimeMs = 150L,
                latestKnownRevocationRevision = null
            )
        )
    }

    @Test
    fun knownRevocationWinsOverOldLease() {
        val grant = OfflineGrant(
            accountId = "acct-A",
            installationId = "device-1",
            grantKey = "PRO_EXPORT",
            revision = 17,
            notBeforeEpochMs = 100L,
            expiresAtEpochMs = 200L,
            policyVersion = 3,
            signatureVerified = true
        )

        assertEquals(
            EntitlementCheck.Denied,
            decideOfflineGrant(
                grant, "acct-A", "device-1", "PRO_EXPORT",
                conservativeTrustedTimeMs = 150L,
                latestKnownRevocationRevision = 18L
            )
        )
    }

    @Test
    fun noTrustedTimeCannotExtendLease() {
        val grant = OfflineGrant(
            "acct-A", "device-1", "PRO_EXPORT", 17,
            100L, 200L, 3, true
        )
        assertEquals(
            EntitlementCheck.NeedsOnlineVerification,
            decideOfflineGrant(
                grant, "acct-A", "device-1", "PRO_EXPORT",
                conservativeTrustedTimeMs = null,
                latestKnownRevocationRevision = null
            )
        )
    }
}
```

Các unit tests này chỉ mô phỏng verification result. Production cần **test signature verifier thật, public key rotation, token tampering và account-scoped storage**.

### 19.4. Ma trận 60 ca kiểm thử

| ID | Tình huống | Kết quả mong đợi | Tầng |
| --- | --- | --- | --- |
| ENT-01 | iOS StoreKit 2 purchase verified, backend chưa claim. | UI chưa coi cloud Pro đã được server cấp. | iOS/integration. |
| ENT-02 | iOS purchase `.pending`/Ask to Buy. | Hiển thị pending, không cho Pro ngay. | iOS/sandbox. |
| ENT-03 | iOS purchase user cancelled. | Không cấp grant/không tạo lỗi “refund”. | iOS/sandbox. |
| ENT-04 | iOS Transaction.updates tới sau paywall bị đóng. | App-scoped listener tiếp nhận, không mất proof. | iOS/lifecycle. |
| ENT-05 | iOS verified transaction nhưng backend 503. | Durable retry/restore, không unlock cloud, không vứt proof. | iOS/backend. |
| ENT-06 | iOS signed JWS không verified/app ID sai. | Backend reject, không cấp entitlement. | Backend/security. |
| ENT-07 | iOS currentEntitlements sau reinstall. | Restore verified current status vào account hợp lệ. | iOS/restore. |
| ENT-08 | iOS AppStore.sync do user yêu cầu. | Restore flow rõ, không spam sync mỗi screen render. | iOS/UX. |
| ENT-09 | iOS Family Sharing granted rồi revoked. | Quyền thay đổi theo provider verification, không permanent flag. | iOS/provider. |
| ENT-10 | Apple Server Notification V2 gửi lặp. | Idempotent inbox/ledger, entitlement không cộng hai kỳ. | Backend/events. |
| ENT-11 | Apple notification refunded có signed payload giả. | Verification reject, không xóa entitlement hợp lệ. | Backend/security. |
| ENT-12 | Apple renewal notification cũ tới sau refund. | Store current state thắng event cũ; không reopen Pro. | Backend/order. |
| ENT-13 | Android Play purchase state PENDING. | Không grant Pro/không acknowledge như completed. | Android/sandbox. |
| ENT-14 | Android purchase state PURCHASED. | Backend verify token, then grant per policy. | Android/backend. |
| ENT-15 | BillingClient disconnected khi query. | Retry/reconnect có giới hạn, không đánh dấu không mua. | Android/lifecycle. |
| ENT-16 | App Android restart không có PurchasesUpdatedListener callback cũ. | queryPurchasesAsync/reconcile vẫn có thể khôi phục trạng thái. | Android/restore. |
| ENT-17 | Google purchaseToken từ package khác. | Backend reject app mismatch. | Backend/security. |
| ENT-18 | Google sandbox token gửi vào production. | Reject/cách ly environment, không cấp production Pro. | Backend/security. |
| ENT-19 | Google subscription upgrade, linked token đổi. | Resolve chain/base plan, không cấp trùng grant. | Backend/provider. |
| ENT-20 | Android acknowledge purchase sau backend delivery. | Ghi nhận theo deadline/policy, không để auto-refund do bỏ sót. | Android/billing. |
| ENT-21 | Consumable bị treat như auto-renew subscription. | Test phát hiện sai loại/consume/quota ledger. | Domain/billing. |
| ENT-22 | RTDN Pub/Sub message gửi lặp. | Dedupe, không tăng thêm accessUntil. | Backend/events. |
| ENT-23 | RTDN EXPIRED cũ tới sau verified renewal mới. | Current Store API/status/revision đúng, không revoke nhầm. | Backend/order. |
| ENT-24 | Google account hold sau grace. | Entitlement theo verified status, không auto allow vô hạn. | Backend/provider. |
| ENT-25 | Google subscription paused có future effective date. | Không khóa sai trước effective period theo provider semantics. | Backend/provider. |
| ENT-26 | User tắt auto-renew, còn 14 ngày đã trả. | Pro vẫn ALLOW đến paid-through trừ revoke riêng. | Domain. |
| ENT-27 | Grace period hợp lệ theo store. | TEMPORARY_ALLOW đúng scope/expiry, không tự cộng thêm ngày. | Domain. |
| ENT-28 | Billing retry không có grace. | Không tự suy ra PRO=ALLOW chỉ vì tên retry. | Domain. |
| ENT-29 | Refund/revoke verified lúc thiết bị online. | Server 403, client cập nhật REVOKED/revision mới. | E2E. |
| ENT-30 | Refund lúc thiết bị hoàn toàn offline. | Server revoke; client cũ có thể còn trong bounded lease, không hứa instant. | Offline/architecture. |
| ENT-31 | Lease 24h nhưng paid-through còn 2h. | Offline expiry ≤2h, không vượt store access. | Unit/time. |
| ENT-32 | Lease vừa đến expiresAt. | Deny/needs online; không thêm 1ms. | Unit/time. |
| ENT-33 | User chỉnh wall clock lùi 2 ngày. | Trusted monotonic anchor/policy không kéo dài lease. | Device/clock. |
| ENT-34 | Thiết bị reboot làm monotonic anchor mất. | Không giả duration qua reboot; fail/refresh theo policy. | Device/clock. |
| ENT-35 | Signed lease bị sửa `exp=2100`. | Signature verifier reject, không ALLOW offline. | Security. |
| ENT-36 | Lease acct-A copy sang acct-B. | Account binding reject. | Security/account. |
| ENT-37 | Lease device-A copy sang device-B. | Installation/device binding reject theo contract. | Security/device. |
| ENT-38 | Revocation revision 18 đã biết, replay lease rev 17. | Deny; revocation floor không được rollback. | Domain/security. |
| ENT-39 | Server GET snapshot rev 18 đến trước rev 17. | CAS tránh stale overwrite. | Integration/race. |
| ENT-40 | Hai responses cùng revision nhưng khác grants. | Conflict/diagnostics, không tự nhận ALLOW. | Domain/protocol. |
| ENT-41 | App offline nhưng server session đã hết. | Local feature chỉ nếu lease/local auth hợp lệ, cloud API không được bypass. | Auth/offline. |
| ENT-42 | App online API trả 403 entitlement. | Không fallback sang offline ALLOW cũ. | Security. |
| ENT-43 | App online API trả 503. | Retry/backoff, lease cũ chỉ trong policy, UX không buộc mua lại. | Resilience. |
| ENT-44 | User A logout/B login trên cùng Android. | Không dùng cached lease A cho B. | Security/account. |
| ENT-45 | User A logout/B login trên iPhone. | Không render data/grants A vào B; resolve account mapping. | Security/account. |
| ENT-46 | Restore purchase đã claim bởi account khác. | Conflict/supported transfer flow, không double grant. | Backend/ownership. |
| ENT-47 | Same purchase proof claim được gửi 3 lần. | Một verified ledger row/grant; idempotent. | Backend/idempotency. |
| ENT-48 | Backend commit grant, HTTP ACK mất. | Client retry claim, nhận cùng canonical entitlement. | Crash/network. |
| ENT-49 | DB commit rev 18, invalidation push mất. | Online client fetch/onResume/ETag thấy rev 18. | Backend/sync. |
| ENT-50 | Webhook delivery chậm 1 giờ. | Reconciliation job và verified status sửa state khi có chứng cứ. | Backend/ops. |
| ENT-51 | App Store API outage kéo dài. | UNKNOWN/bounded policy, không cấp grant mới từ proof chưa verify. | Resilience. |
| ENT-52 | Google Play Developer API 429. | Backoff/jitter, không spam hoặc cộng hạn. | Backend/rate. |
| ENT-53 | User downgrade Pro → Basic kỳ sau. | Feature gating theo effective date, không khóa ngay không có proof. | Billing/domain. |
| ENT-54 | User uninstall app. | Subscription không tự hủy; restore vẫn possible. | UX/restore. |
| ENT-55 | User xóa account app trong khi store billing còn. | Policy và hướng dẫn quản lý billing rõ, dữ liệu xử lý riêng. | UX/compliance. |
| ENT-56 | PRO_EXPORT lease còn nhưng tenant membership revoked. | Không cho xem dữ liệu tenant trái auth, dù Pro vẫn hợp lệ. | Security/tenant. |
| ENT-57 | Credit quota 100 bị tiêu trên hai devices offline. | Không double-spend; phải có preallocated budget hoặc online-only. | Architecture/quota. |
| ENT-58 | Lease offline hết hạn khi app không có mạng. | UI NEEDS_ONLINE_CHECK, giữ user notes; không xóa dữ liệu. | Offline/UX. |
| ENT-59 | FCM/APNs invalidation đến chậm hoặc bị bỏ. | Auth server API vẫn kiểm current revision; offline window minh bạch. | E2E/notifications. |
| ENT-60 | Release Android/iOS production-like configurations. | Store sandbox→prod separation, billing SDK, lease/security, restore, refunds QA đạt. | Release/E2E. |

### 19.5. Fault injection: làm server commit rồi mất ACK

```text
Fake store: purchase pro_monthly is verified ACTIVE.
Fake backend:
  first claim request:
    verifies purchase
    commits entitlement revision 17
    drops HTTP response

  second claim request:
    receives same provider purchase identity
    returns canonical revision 17

Assertions:
  exactly one verified purchase entry
  exactly one entitlement decision revision 17
  no fabricated extra month of paidThrough
  client eventually stores revision 17
  platform finish/acknowledge follows correct delivery policy
```

Nếu chỉ mock happy path `purchase.success → isPremium=true`, test không chứng minh được backend claim/idempotency hoặc offline cache logic.

### 19.6. Fault injection: server revoke khi device không có mạng

```text
Device A receives PRO_EXPORT lease revision 17 at 09:00.
Device A goes offline.
At 12:00 provider refund confirmed; backend commits REVOKED rev 18.
Device B online fetches rev 18, denies.
Device A (offline) still has old signed lease, bounded until expiry.
At reconnect:
  A fetches rev 18 and denies even if old lease time remains.
  A never lowers revocation floor to 17.
```

**Chứng cứ QA đúng:** server được bảo vệ ngay; client offline **không được hứa đã biết revoke**. Nếu product yêu cầu khóa trước hạn lease, phải thay architecture thành **online-only** cho feature đó.

### 19.7. Kiểm backend bằng store sandbox và state transitions thật

Khi test với các công cụ Apple/Google chính thức:

1. Tạo **test app, test product/base plan, test accounts**.
2. Xác nhận backend phân biệt sandbox/production và bundle/package.
3. Mô phỏng pending, renewal, expired, refund/revoke/restore theo khả năng công cụ.
4. Bắt store webhook/RTDN, kiểm signature/dedupe.
5. Gọi store API đối soát current state khi có race.
6. Kiểm current entitlement revision và server API guard.
7. Đối chiếu UI khi thiết bị online/offline.
8. Lưu **redacted correlation IDs**, không giữ raw private keys/purchase tokens trong log.

Thời lượng và hành vi gia hạn trong sandbox có thể được **rút ngắn hoặc khác production**; không suy ngược giá/cadence/schedule production từ một sandbox event.

### 19.8. Chỉ số vận hành và cảnh báo

| Số liệu | Dùng để phát hiện |
| --- | --- |
| Claim verification latency/error rate | Store API outage/permission/config. |
| Pending transactions lâu chưa được finish/acknowledge | Nguy cơ auto-refund hoặc user bị kẹt. |
| Entitlement revision skew giữa server và online devices | Cache/refresh bug. |
| Webhook/RTDN dead-letter/duplicate count | Event intake/reconciliation issues. |
| Subscription states distribution (ACTIVE/GRACE/HOLD/EXPIRED) | Product/billing incidents, không thay dữ liệu store. |
| Time since last verified store reconciliation | Stale ledger risk. |
| Offline leases issued and maximal stale window | Revocation delay upper bound theo policy. |
| 403 entitlement vs 401 auth vs 503 backend | UX/debug đúng loại lỗi. |
| Restore conflicts by product/account | Account linking và support load. |
| Suspicious clock rollback / invalid signature | Tampering/rủi ro device, tránh false positives. |

Không biến các metric này thành behavioral surveillance hoặc dùng raw store receipts làm nhãn analytics. Với quyền offline, **không có metric nào từ server quan sát được 100% mọi thao tác local khi thiết bị không có mạng**.

## 20. Tình huống tổng hợp: refund lúc một thiết bị offline

### 20.1. Hợp đồng và dữ kiện đầy đủ

Ứng dụng **Mobile Notes Pro** có hai loại chức năng:

- **Local Pro:** xuất PDF từ ghi chú đã lưu cục bộ, được phép theo signed offline lease.
- **Cloud Pro:** đồng bộ nhiều thiết bị, cần authenticated server request và server entitlement.

Một account có cả Android và iPhone. Mỗi thiết bị dùng **app account `acct-42`**, nhưng Store purchase có thể khởi phát từ một trong hai nền tảng; backend map từ verified purchase sang account entitlement theo policy sản phẩm. Đây là giả định của bài, không có nghĩa mọi ứng dụng phải cho cross-platform license hoặc cho bypass quy định store.

| Dữ kiện | Giá trị |
| --- | --- |
| Account | `acct-42`. |
| Thiết bị Android | `device-A`. |
| Thiết bị iPhone | `device-B`. |
| Entitlement grant | `PRO_EXPORT` và `CLOUD_SYNC`. |
| Purchase | Gói `pro_monthly`, đã verified, có hạn thanh toán **01/01/2027 00:00 UTC** tại thời điểm cấp lease. |
| Revision ban đầu | `17`, `ACTIVE`. |
| Lease Android | Issued **10/12/2026 09:00 UTC**; offline tối đa **24 giờ**; quyền đã biết còn đến 01/01/2027. |
| Lease expiry Android | **11/12/2026 09:00 UTC** nếu không có hạn policy ngắn hơn. |
| Refund/revoke | Store xác nhận **10/12/2026 12:00 UTC**; server cập nhật rev `18` và `REVOKED`. |
| iPhone | Online, fetch rev 18 sau khi backend cập nhật. |
| Android | Offline liên tục qua thời điểm refund. |
| Chính sách local | Android có thể dùng `PRO_EXPORT` trong lease cũ khi hoàn toàn offline; không được cloud sync qua server. |

**Lưu ý:** năm/tháng/ngày và thời gian nêu trên là dữ kiện case study, không phải quy định thời lượng lease chính thức của Apple/Google hoặc một SLA mặc định.

### 20.2. Tính hạn lease

Server cấp Android một offline lease lúc `10/12/2026 09:00 UTC`. Từ đó:

\[
T_{\mathrm{issued}} + 24\;\mathrm{giờ}
= 11/12/2026\ 09{:}00\ \mathrm{UTC}.
\]

Do kỳ paid-through đã biết hết lúc `01/01/2027 00:00 UTC`, nó **muộn hơn** hạn 24 giờ. Vậy lease kết thúc lúc **11/12/2026 09:00 UTC** (nếu không có một policy limit khác sớm hơn).

Store refund lúc **10/12/2026 12:00 UTC**. Trong điều kiện Android vẫn offline, khoảng thời gian tối đa còn lại của lease cũ tính từ refund là:

\[
11/12/2026\ 09{:}00
-
10/12/2026\ 12{:}00
= 21\;\mathrm{giờ}.
\]

**21 giờ là cửa sổ stale worst-case của dữ kiện này**, không phải thời lượng bắt buộc người dùng được phép làm mọi việc. Nếu app reconnect sớm, lease bị thay theo revision mới. Nếu tính năng không được phép có cửa sổ này vì rủi ro quá cao, sản phẩm phải **rút lease hoặc yêu cầu online-only**, chứ không hứa “thu hồi ngay khi refund” trong khi máy mất mạng.

### 20.3. Dòng thời gian

| Thời điểm UTC | Diễn biến | Server | Device-A Android | Device-B iPhone |
| --- | --- | --- | --- | --- |
| **10/12 09:00** | Cả hai có entitlement rev 17. | ACTIVE/ALLOW. | Nhận signed offline lease tới 11/12 09:00. | Online, ACTIVE. |
| **10/12 09:05** | Android mất mạng. | ACTIVE. | Có lease hợp lệ; local export có thể hoạt động. | Tiếp tục cloud sync theo server. |
| **10/12 12:00** | Store xác nhận refund/revoke. | Recompute rev 18 REVOKED. | Chưa thể biết vì offline. | Sắp nhận revision mới. |
| **10/12 12:03** | iPhone refresh. | Deny Pro cloud/local theo policy. | Chưa thay. | Cache rev 18, khóa Pro đúng và giữ ghi chú. |
| **10/12 16:00** | Android vẫn offline, người dùng xuất PDF local. | Server vẫn REVOKED. | Nếu lease còn valid, policy local có thể tạm cho phép. | Không liên quan. |
| **11/12 08:59** | Android chưa có mạng. | REVOKED. | Chỉ còn lease rất ngắn; không được gia hạn tự động. | REVOKED. |
| **11/12 09:00** | Lease Android hết hạn. | REVOKED. | NEEDS_ONLINE_CHECK/DENY theo policy, khóa export Pro mới. | REVOKED. |
| **11/12 09:15** | Android có mạng trở lại. | Trả rev 18 REVOKED. | Lưu rev 18, không replay lease rev 17. | REVOKED. |

Nếu thay giả định **Android reconnect lúc 10/12 13:00**, nó phải fetch rev 18 và khóa Pro **ngay khi biết** trạng thái này, không tiếp tục sử dụng lease còn đến hôm sau.

### 20.4. Sequence diagram

```mermaid
sequenceDiagram
    participant STORE as Store Provider
    participant API as Entitlement Server
    participant DB as Purchase/Entitlement Ledger
    participant A as Android device-A
    participant B as iPhone device-B
    A->>API: GET /me/entitlements at 09:00
    API-->>A: rev 17 + PRO_EXPORT lease to next day 09:00
    Note over A: Device A goes fully offline
    STORE-->>API: Verified refund/revoke at 12:00
    API->>DB: Reconcile, commit REVOKED rev 18
    API-->>B: Invalidation hint when online
    B->>API: GET current entitlement
    API-->>B: rev 18 REVOKED
    B->>B: Lock premium, retain notes
    Note over A: No network path to deliver rev 18
    A->>A: Evaluate bounded signed lease for local export
    Note over A: After 11/12 09:00 lease expired
    A->>A: NEEDS_ONLINE_CHECK, no auto-extension
    A->>API: Reconnect and fetch entitlement
    API-->>A: rev 18 REVOKED
    A->>A: Persist revocation floor; reject rev 17 replay
```

### 20.5. Phân biệt Local Pro và Cloud Pro trong từng mốc

Tại **10/12 16:00**:

| Action | Android offline | Vì sao |
| --- | --- | --- |
| Xuất PDF từ ghi chú đã lưu trên A | Có thể ALLOW theo lease trong chính sách ví dụ. | Tác vụ local đã được server ủy quyền tạm trước khi offline. |
| Đồng bộ ghi chú mới lên cloud | **Không được thực hiện offline**; queue nếu hợp lệ, server sẽ kiểm khi có mạng. | Server có thể đã REVOKED. |
| Gửi lệnh upload vượt quota Pro bằng offline lease | Không cho server bypass entitlement. | Quota và current grant do backend kiểm. |
| Đọc ghi chú cơ bản đã tạo | Theo local account/data access policy, không xóa. | Dữ liệu người dùng không mất vì thuê bao hết. |
| Đổi account sang acct-B rồi dùng lease A | DENY. | Lease bound với acct-42/device-A, không cấp cho B. |

Nếu một offline action tạo file cần upload sau này, việc file tồn tại cục bộ **không bảo đảm server chấp nhận cloud export khi đã revoke**. UI phải nói rõ thao tác được lưu **trên thiết bị**, chờ mạng/kiểm quyền trước khi dịch vụ cloud nhận.

### 20.6. Người dùng chỉnh đồng hồ để giữ Pro

Tại **11/12 09:01 UTC**, Android đã vượt hạn lease. Nếu user chỉnh wall clock về **10/12 08:00**:

- App không nên tin `System.currentTimeMillis()` duy nhất để kéo dài lease.
- Khi còn cùng một lần boot, sử dụng **monotonic elapsed time + server-time anchor** theo policy.
- Nếu reboot hoặc trusted time không còn xác minh được, chuyển `NEEDS_ONLINE_CHECK`, không tự cấp thêm 24 giờ.
- Nếu app binary bị can thiệp, không thể khẳng định local check sẽ bất khả xâm phạm; backend cloud vẫn phải bảo vệ.

### 20.7. Nếu refund webhook bị mất thì sao?

Nếu Apple/Google event không đến:

1. Backend chưa tự biết refund ngay chỉ bằng cách đọc suy đoán từ client cache.
2. Reconciliation job đối soát các purchases gần hạn/nhạy cảm qua Store API theo SLA vận hành.
3. Khi xác minh revoke, ledger cập nhật revision 18.
4. API guard server ngừng cấp cloud entitlement.
5. Clients online refresh; offline leases đã cấp vẫn có stale window.

Một hệ thống cần revocation SLA ngắn phải thiết kế **cả sự kiện provider lẫn reconciliation**, không chỉ hy vọng webhook không bao giờ mất.

### 20.8. Nếu auto-renew bị tắt thay vì refund?

Đổi dữ kiện:

```text
2026-12-10 12:00 UTC:
  user disabled auto-renew
  paid-through still 2027-01-01 00:00 UTC
  no refund/revoke

Correct:
  server status CANCELLED_RENEWAL
  Pro remains ALLOW through paid-through
  UI displays end date and renewal disabled
  offline lease remains bounded, cannot auto-extend at expiry
```

Không được áp lại logic refund để khóa ngay. **Cancel auto-renew và revoke là hai sự kiện khác nhau**.

### 20.9. Ma trận 16 tiêu chí nghiệm thu

| ID | Tiêu chí | Bằng chứng đạt |
| --- | --- | --- |
| CASE-01 | Mua hàng được verify với store và bind acct-42. | Backend ledger có expected app/environment/product/account. |
| CASE-02 | Server cấp rev 17 ACTIVE theo policy. | App có snapshot verified và grants. |
| CASE-03 | Lease Android không vượt 24h hoặc paid-through. | Expiry chính xác 11/12 09:00 UTC. |
| CASE-04 | Device-A offline trước refund. | Không yêu cầu/giả background callback sẽ nhận event. |
| CASE-05 | Store refund 10/12 12:00 được xác minh. | Ledger cập nhật REVOKED rev 18 với audit. |
| CASE-06 | Cloud API từ chối sau revocation. | Server authorization trả deny, không tin lease rev 17. |
| CASE-07 | Device-B online nhận rev 18. | UI khóa Pro, không xóa notes. |
| CASE-08 | Device-A offline không biết revoke ngay. | Tài liệu/QA thừa nhận stale window ≤21h trong giả định. |
| CASE-09 | Local export lúc 10/12 16:00. | Chỉ hoạt động nếu lease/policy offline-safe còn đúng. |
| CASE-10 | Lease hết 11/12 09:00. | Không tự gia hạn, NeedsOnlineCheck/Deny. |
| CASE-11 | Android reconnect nhận rev 18. | Persist revocation floor, không replay rev 17. |
| CASE-12 | User chỉnh clock lùi hoặc reboot. | Không tạo lease 24h mới; fail/refresh policy. |
| CASE-13 | Một webhook refund đến trùng/sai thứ tự. | Dedupe/Store verification, không reopen quyền. |
| CASE-14 | Auto-renew off nhưng không refund. | Pro vẫn ALLOW đến paid-through, không khóa sớm. |
| CASE-15 | Account B login trên device-A. | Lease acct-42 không mở quyền cho B; cache partition. |
| CASE-16 | Store/backend outage trong restore. | Không mất notes/không buộc mua lại; retry/Help UX rõ. |

**Kết luận tình huống:** hệ thống đáp ứng yêu cầu khi server có quyết định quyền **được xác minh, có version và có thể thu hồi ngay cho hoạt động online**; thiết bị offline có **quyền cục bộ hữu hạn và trung thực về độ trễ thu hồi**. Gói hết hạn/thu hồi không được làm mất dữ liệu do người dùng tạo, và mọi thao tác cloud vẫn phải qua authorization hiện hành.

## 21. Bài tập thực hành độc lập và tự đối chiếu

### 21.1. Đề bài: thuê bao Scan Pro và giới hạn ngoại tuyến

Thiết kế entitlement sync cho một ứng dụng quét hóa đơn **Scan Pro**, hoạt động trên Android và iOS, có local OCR Pro và lưu trữ cloud premium. Đây là **bài tập độc lập**, không dùng chung account, thời hạn hoặc sự kiện với `acct-42` trong mục 20.

**Dữ kiện bắt buộc:**

| Thuộc tính | Giá trị bài tập |
| --- | --- |
| Tài khoản app | `acct-77`. |
| Thiết bị iOS | `ios-77`. |
| Thiết bị Android | `android-77`. |
| Store product | `scan_pro_monthly`, current verified purchase. |
| Grants | `LOCAL_OCR_PRO` offline-safe; `CLOUD_ARCHIVE` online-only. |
| Entitlement ban đầu | `ACTIVE`, revision **41**, paid-through **01/03/2027 12:00 UTC**. |
| Thời điểm cấp lease Android | **28/02/2027 10:00 UTC**. |
| Max offline policy | **12 giờ**. |
| Giới hạn bổ sung cho local OCR | **28/02/2027 19:00 UTC**. |
| Store refund được xác minh | **28/02/2027 15:30 UTC**, server chuyển rev **42** REVOKED. |
| Android | Offline từ lúc cấp lease tới **28/02/2027 20:00 UTC**. |
| iOS | Online suốt thời gian, refresh sau khi server đổi rev. |
| Event pipeline | Có thể gửi webhook **trùng** hoặc renewal event **cũ** sau refund. |
| Account switch | User đăng xuất `acct-77`, đăng nhập `acct-88` trên Android khi offline. |
| Store API outage | Có thể trả 503 trong lần Restore Purchases. |

**Giả định kỹ thuật:** server được ủy quyền cấp offline lease cho `LOCAL_OCR_PRO`, ký lease theo account + installation + grant; backend cloud luôn kiểm current entitlement/authorization. Các timestamp ở trên là **dữ kiện học tập**, không phải mặc định của StoreKit/Play Billing.

### 21.2. Nhiệm vụ

1. Giải thích riêng **Store purchase state, entitlement server, offline lease**; chỉ ra bằng chứng xác minh của từng tầng.
2. Vẽ architecture diagram gồm Android Play Billing, iOS StoreKit 2, backend verifier, store API, purchase ledger, entitlement policy, mobile cache và server API guard.
3. Xây schema `StorePurchase`, `Entitlement` và `DeviceLease` có unique keys, revision, grant và effective timestamps.
4. Viết state machine cho ACTIVE, CANCELLED_RENEWAL, GRACE, BILLING_RETRY, ON_HOLD, EXPIRED, REVOKED và UNKNOWN.
5. Tính **offline lease expiry** bằng min giữa paid-through, max-offline 12 giờ và additional policy limit 19:00.
6. Tính **maximum stale window** từ refund 15:30 tới lúc lease hết nếu Android vẫn offline.
7. Mô tả điểm nào trong luồng có thể **revoke tức thời khi server online**, điểm nào không thể revoke tức thời khi Android hoàn toàn offline.
8. Viết pseudocode backend verify Google purchase token hoặc StoreKit signed transaction, kiểm app/environment/product/account mapping và derive revision.
9. Viết logic client chọn `ALLOW_OFFLINE/NEEDS_ONLINE_CHECK/DENY`, không lấy đồng hồ hệ thống làm nguồn sự thật duy nhất.
10. Định nghĩa behavior nếu user chỉnh clock lùi hoặc reboot lúc 18:00 trước khi lease hết.
11. Thiết kế callback xử lý Apple Server Notification V2/Google RTDN và một reconciliation worker chống webhook trùng/sai thứ tự.
12. Cho một renewal event cũ đến **sau refund**; chứng minh server không tự chuyển rev 42 REVOKED thành ACTIVE.
13. Thiết kế Android purchase flow callback/restore với token và acknowledge hợp lệ; không unlock Pro từ `PENDING`.
14. Thiết kế iOS `Transaction.updates/currentEntitlements`, xử lý verification result, backend claim và `finish`.
15. Thiết kế cách app server trả snapshot revision 41/42; client từ chối một response rev 41 đến trễ sau khi đã lưu rev 42.
16. Thiết kế dữ liệu local/cache khi `acct-88` login: không dùng lease của `acct-77`, không hiển thị hóa đơn 77.
17. Khi Store API 503, thiết kế UI phân biệt “không xác minh được” với “không có quyền”, có Restore/Retry và không xóa hóa đơn.
18. Viết tối thiểu **25 test cases**, bắt buộc gồm offline refund, account switch, webhook duplicate, stale revision, sandbox mismatch, refund, cancellation, grace, account hold, clock tamper, lost ACK và user data retention.
19. Viết ADR nêu rủi ro của offline OCR, lý do chọn lease max 12h nhưng bị policy giới hạn còn 9h, cùng phương án nếu business đòi revoke trong 1 phút.
20. Thiết kế thông báo dễ hiểu cho `ACTIVE, ACTIVE_AUTO_RENEW_OFF, OFFLINE_ALLOWED_UNTIL, NEEDS_ONLINE_CHECK, REVOKED`, có trợ giúp và accessibility.

### 21.3. Câu hỏi tính toán

Tính:

\[
T_{\mathrm{issued}} + 12\ \mathrm{giờ}
= 28/02/2027\ 22{:}00\ \mathrm{UTC}.
\]

Hạn store đã biết là `01/03/2027 12:00 UTC`. Giới hạn bổ sung là `28/02/2027 19:00 UTC`. Hỏi:

- Lease hết lúc nào?
- Refund lúc 15:30, Android offline đến 20:00: có khoảng tối đa bao nhiêu để thiết bị tiếp tục local OCR theo lease cũ?
- Nếu Android chuyển sang account 88 lúc 16:30, lease account 77 có dùng cho account 88 được không?
- Nếu Android reconnect **sớm lúc 18:00**, server đã biết rev 42 REVOKED và GET entitlement trả rev 42, Android có được giữ lease rev 41 dù lease vẫn còn đến 19:00 không?
- Nếu refund không xảy ra mà chỉ **auto-renew off**, paid-through còn: quyền nên xử lý thế nào?

### 21.4. Gợi ý tự đối chiếu

**Hạn lease:**

\[
\min(
28/02\ 22{:}00,\
01/03\ 12{:}00,\
28/02\ 19{:}00
)=28/02/2027\ 19{:}00\ \mathrm{UTC}.
\]

Vậy từ lúc cấp 10:00 đến 19:00 là **9 giờ** quyền offline theo case policy (mặc dù max allowed chung là 12 giờ). Refund được xác minh lúc 15:30, nên **maximum stale window = 3 giờ 30 phút** nếu Android hoàn toàn offline và giữ cùng account/grant hợp lệ đến 19:00. Nếu Android reconnect hoặc logout sớm, cửa sổ quyền cục bộ có thể kết thúc sớm hơn theo policy.

**Đổi account:** khi `acct-88` login, lease của `acct-77` **không thể cấp LOCAL_OCR_PRO cho acct-88** vì subject/account binding sai. Bản ghi hóa đơn 77 phải được cách ly theo local data policy. Không tự gắn purchase cũ vào 88 chỉ vì hai accounts dùng chung điện thoại.

**Sau refund:** iOS online nhận rev 42 và khóa entitlement. Android không thể biết khi offline, nhưng lease đã hết lúc 19:00; tới 20:00 app cần xác minh lại và nhận rev 42. **Nếu Android reconnect sớm hơn 19:00 và nhận REVOKED, quyền phải bị khóa ngay**, không đợi lease cũ hết.

**Chỉ tắt tự gia hạn:** nếu store xác minh paid-through còn hiệu lực và không có revoke, backend vẫn cấp quyền tới hạn đã trả. Không lẫn `CANCELLED_RENEWAL` với `REVOKED`.

**Webhook trùng/sai thứ tự:** verify current provider state, upsert ledger idempotently, không tăng hạn bằng phép cộng mỗi khi nhận renewal event; một renewal cũ đến sau refund không tự “xóa” revocation mới.

**Reconnect sớm:** nếu tại 18:00 Android nhận rev 42 REVOKED đã xác minh, phải **deny ngay**, không sử dụng nốt một giờ còn lại của lease rev 41. Lease offline được dùng khi thiết bị **chưa biết quyết định mới**, không có quyền phủ quyết server decision.

### 21.5. Câu hỏi tự kiểm tra

1. “Giao dịch được StoreKit xác minh” có tự cấp quyền cho mọi app account trên thiết bị không?
2. Tại sao `Google Play purchaseToken` cần verify qua backend/store API thay vì chỉ lưu vào Preferences?
3. Khi user tắt auto-renew, vì sao không được khóa ngay kỳ đã trả?
4. `billing retry` và `grace period` khác nhau về quyền có thể được cấp như thế nào?
5. Tại sao cần tách `storePeriodEnd`, `accessUntil`, `refreshAfter` và `offlineLeaseExpires`?
6. Tại sao offline lease **không thể bị thu hồi tức thời** khi client mất mạng hoàn toàn?
7. Để bảo đảm thu hồi trong 1 phút bất kể kết nối, sản phẩm cần thay đổi yêu cầu kiến trúc gì?
8. Vì sao không được lấy callback webhook đến cuối cùng làm current state?
9. Làm sao chống một event renewal được gửi trùng làm cộng thêm hai tháng?
10. Tại sao `Transaction.finish()` và Play `acknowledgePurchase` không phải hai hàm “cấp Pro” tự động?
11. Vì sao `Transaction.currentEntitlements` trên iPhone không đủ quyết định cloud authorization trên server?
12. Nếu session user hết hạn nhưng offline lease local còn, hành vi local/cloud phải khác nhau ra sao?
13. Nếu user logout A/login B, vì sao local lease A không được unlock cho B?
14. Device reboot làm mất time anchor: nên xử lý thế nào thay vì tin wall clock đã bị sửa?
15. Khi refund đã verified, server API guard phải làm gì dù client UI chưa cập nhật?
16. Vì sao mua mới, restore cũ, refund và xóa app không là cùng một sự kiện?
17. Nếu purchase proof bị claim nhiều lần, làm sao tránh cấp trùng?
18. Nếu Store API tạm không kết nối, tại sao không nên báo “bạn không trả tiền”?
19. Family Sharing ảnh hưởng đến ownership/revocation của entitlement như thế nào?
20. Người dùng mất Pro, có được tự động xóa dữ liệu đã tạo lúc Pro còn hiệu lực không?

## 22. Checklist thiết kế, triển khai và phát hành

### 22.1. Purchase evidence và backend trust boundary

- [ ] Mọi product có mapping **Apple/Google store ID → catalog product → account entitlement grant** rõ ràng; không map tùy tiện theo tên UI.
- [ ] Backend chỉ cấp quyền sau khi xác minh purchase/transaction từ store/API hoặc cơ chế chữ ký đáng tin phù hợp.
- [ ] Đã kiểm đúng **bundle/package/app identifier, environment, product/base plan/offer, store status, expiry và revoked/refund**.
- [ ] Không tin `isPremium=true`, screenshot hóa đơn, local preference hay productId tự khai để mở server API.
- [ ] Purchase proof được gửi qua authenticated claim endpoint, không dùng raw proof như thay thế user login.
- [ ] Purchase ownership/linked account mapping có rule rõ, chống cùng proof claim vào nhiều accounts trái policy.
- [ ] App Store `appAccountToken` và Google `obfuscatedAccountId` (nếu dùng) là opaque IDs, không chứa PII hoặc password.
- [ ] Backend private signing keys, Apple API credentials, Google service account secrets ở secret manager, không nằm trong app binary.
- [ ] Purchase ledger giữ verified evidence/historical status, current entitlement là dữ liệu **derive theo policy** riêng.
- [ ] Consumable/quota có transaction/credit ledger và atomic idempotent consumption; không chỉ boolean grant.
- [ ] Có cơ chế audit/reconciliation để support người dùng mua hợp lệ nhưng account mapping có conflict.

### 22.2. Subscription state và quyền theo thời hạn

- [ ] State machine có các trạng thái thực tế: ACTIVE/TRIAL/GRACE/BILLING_RETRY/ON_HOLD/PAUSED/CANCELLED_RENEWAL/EXPIRED/REVOKED/UNKNOWN.
- [ ] Adapter Apple/Google map **verified provider semantics** sang state domain, không dựa chỉ tên một event.
- [ ] **Cancel auto-renew** không khóa quyền kỳ đã trả nếu store chưa xác minh revoke.
- [ ] **Grace period** có giới hạn theo provider/policy; không tự cộng thêm số ngày khi offline.
- [ ] **Billing retry/account hold** không mặc định tiếp tục ALLOW, phải theo current verified state.
- [ ] Refund/revocation có effective time và lý do rõ, server denies online API theo policy.
- [ ] Upgrade/downgrade/replacement không vô tình cộng dồn hai plans hoặc chuyển quyền sớm/sai hạn.
- [ ] Paid-through, serverAccessUntil, offlineLeaseExpires, refreshAfter, revokedAt được lưu **tách trường**.
- [ ] Server entitlement revision tăng khi effective grant decision thay đổi, có policyVersion/audit.
- [ ] App Store/Play notifications được xử lý idempotently; không lấy “last webhook arrival wins”.
- [ ] Các timestamp dùng UTC/instants, UI hiển thị local timezone, không dùng string ngày cho authorization.
- [ ] Các business deadlines và Store state do backend/provid­er xác minh, không tính trực tiếp bằng client clock.

### 22.3. Android Google Play Billing

- [ ] Đã kiểm yêu cầu Billing Library version, target SDK và chính sách Play hiện hành lúc phát hành.
- [ ] BillingClient được khởi tạo, kết nối và cleanup theo lifecycle; không mở nhiều purchases flows trùng.
- [ ] App tải product/base plan/offer details bằng API SDK đúng version; thông tin paywall khớp store.
- [ ] `PurchasesUpdatedListener` phân biệt PURCHASED, PENDING, user cancelled và lỗi provider.
- [ ] Không cấp Pro từ purchase PENDING hoặc callback chưa verify.
- [ ] `queryPurchasesAsync` được dùng khi app restart/login/restore thích hợp, không phụ thuộc chỉ callback paywall.
- [ ] Purchase tokens được persist/claim an toàn, không log/đưa vào analytics/backup không bảo vệ.
- [ ] Backend dùng Google Play Developer API (ví dụ subscriptionsv2/appropriate endpoints) kiểm current status.
- [ ] Subscription replacement/linked token, base plans, offers và account hold/pause được xử lý theo contract.
- [ ] `acknowledgePurchase/consumeAsync` được gọi theo loại product và timing policy, có retry bền, không bỏ lỡ deadline bắt buộc.
- [ ] Google RTDN được xác minh transport/context, dedupe và đối soát qua Developer API.
- [ ] Không trộn sandbox/test purchases với production entitlement ngoài test policy rõ.
- [ ] Đã test Play Billing test accounts, pending/renewal/refund/restore/acknowledge theo công cụ chính thức.

### 22.4. iOS StoreKit 2 và App Store Server

- [ ] StoreKit 2 product IDs, app bundle, capability/provisioning và StoreKit/App Store environment được cấu hình đúng.
- [ ] `Product.purchase()` xử lý success, pending, userCancelled và error/unknown phù hợp.
- [ ] `VerificationResult.unverified` không cấp entitlement.
- [ ] `Transaction.updates` được lắng nghe bởi app-owned service có vòng đời đủ dài.
- [ ] `Transaction.currentEntitlements` được dùng trong restore/resume flow và vẫn đi qua server policy.
- [ ] Verified signed transaction/JWS được gửi backend an toàn, không log/analytics/raw UI.
- [ ] `Transaction.finish()` theo completion/delivery policy, không dùng làm phép “cấp Pro” hoặc hủy subscription.
- [ ] Backend xác minh App Store Server API/JWS/certificate chain/trust/app/environment.
- [ ] App Store Server Notifications V2 có verify, dedupe, retry và reconciliation khi thông điệp đến muộn.
- [ ] Account linking/`appAccountToken` (nếu dùng), Family Sharing, refund/revoke và ownership type được kiểm đúng.
- [ ] User có Restore/Sync Purchases có mục đích; không spam `AppStore.sync()` trên mỗi màn hình.
- [ ] Đã test StoreKit Testing/sandbox/TestFlight theo công cụ phù hợp, có lưu ý timing sandbox khác production.
- [ ] Nếu ứng dụng hỗ trợ OS quá cũ cho StoreKit 2, có adapter/compatibility policy rõ; không tự gọi API không tồn tại.

### 22.5. Offline lease và thiết bị

- [ ] Có bảng feature rõ: offline-safe local feature vs cloud/server-protected feature.
- [ ] Offline lease chứa subject/account, grant scope, installation/device, issuedAt, notBefore, expiresAt, revision, policyVersion.
- [ ] Nếu lease cần chống sửa, backend ký; client verify **signature/algorithm/issuer/audience/key trust**, không dùng field `signatureVerified` lấy thẳng từ JSON.
- [ ] Offline duration không vượt `min(paidThrough, serverAccessUntil, issuedAt+maxOffline, additionalLimits)` theo contract.
- [ ] Có conservative trusted server-time/monotonic anchor và chính sách khi wall clock bị chỉnh.
- [ ] Reboot/invalid clock anchor không cho tự tạo lease mới hoặc kéo dài hạn.
- [ ] Signed lease không chứa private signing key/PII không cần thiết; backup/secure-storage account partition được review.
- [ ] Client **không** dùng old lease sau khi đã nhận authenticated REVOKED/EXPIRED revision mới.
- [ ] Known revocation floor/highest revision được lưu bền để chống replay cache cũ.
- [ ] Logout A/login B không dùng cached lease/data của A cho B; late callback có account binding.
- [ ] Khi không có mạng và lease hết: NEEDS_ONLINE_CHECK, giữ dữ liệu user, chỉ khóa feature theo policy.
- [ ] Không hứa revocation tức thời trong khoảng device mất mạng; có **maximum stale window** minh bạch.
- [ ] Nếu nghiệp vụ cần revoke ngay/không chấp nhận offline stale window, tính năng phải yêu cầu server online.
- [ ] Cloud APIs kiểm current entitlement/tenant auth trên backend, không tin lease local hoặc nút UI.
- [ ] Quota/costly operations không được double-spend trên hai devices offline; dùng preallocation hoặc online-only.

### 22.6. Đồng bộ, đối soát và chống tranh chấp

- [ ] Entitlement API trả account scope, revision, reason, grants, serverTime, accessUntil, offline policy và refresh hint rõ.
- [ ] Client cache snapshot atomically và không để response revision cũ overwrite revision mới.
- [ ] **Cùng revision, nội dung khác** được coi là conflict cần xử lý, không tùy tiện nhận bản ALLOW.
- [ ] HTTP caching/ETag/304 không được dùng để tự gia hạn lease hoặc hiệu lực thuê bao.
- [ ] Purchase claim và server notifications xử lý idempotently; không tăng paid-through bằng cách cộng 30 ngày mỗi event.
- [ ] Webhook/RTDN verification, unique constraints, DB transactions/CAS và outbox retry đã được test.
- [ ] Có reconciliation khi event mất, hàng đợi lỗi/dead-letter, Store API 429/503 và status không rõ.
- [ ] Client refresh khi login/restore/foreground/lease gần hết hoặc nhận invalidation hint theo policy.
- [ ] Push/WebSocket chỉ là hint, không là chứng cứ quyền hay đường thu hồi bảo đảm.
- [ ] Retry/backoff/jitter có giới hạn, không yêu cầu mỗi thiết bị gọi API liên tục khi hết hạn.
- [ ] Backend API guard được test ngay cả khi client chưa nhận entitlement revision mới.
- [ ] Nếu transaction verify xong nhưng HTTP ACK mất, retry claim cùng identity không cấp trùng.
- [ ] Nếu server entitlement changed nhưng push invalidation mất, polling/onResume vẫn đối soát được.

### 22.7. UX, account recovery và dữ liệu người dùng

- [ ] Paywall nói rõ product/cadence/offer/trial/auto-renew và nơi quản lý theo chính sách store hiện hành.
- [ ] Hiển thị **ACTIVE, CANCELLED_RENEWAL, GRACE, PAYMENT_ACTION_REQUIRED, NEEDS_ONLINE_CHECK, EXPIRED, REVOKED** khác nhau.
- [ ] 401/session expiry khác purchase expired; user không bị buộc mua lại để đăng nhập.
- [ ] 503/outage không bị mô tả “user chưa thanh toán” hoặc auto-DENY không giải thích.
- [ ] Restore Purchases có feedback pending/success/no purchase/ownership conflict/server unavailable.
- [ ] Có hướng dẫn quản lý thuê bao Android qua Google Play và iOS qua App Store theo đúng provider.
- [ ] App uninstall/xóa account không bị giới thiệu sai là tự động hủy subscription tại store.
- [ ] User account A/B được tách UI/cache/entitlements, không lộ dữ liệu của nhau.
- [ ] Khi Pro hết hiệu lực, dữ liệu user đã tạo được giữ theo product/data retention policy; không tự xóa DB/files.
- [ ] Nút locked có giải thích accessible và action hợp lý; không đẩy user vào vòng paywall/login không kết thúc.
- [ ] Ngày/hạn được hiển thị timezone địa phương đúng nhưng logic dùng UTC; có status offline rõ.
- [ ] Analytics không chứa raw purchase tokens, JWT/JWS, private keys, email từ billing hoặc payload store đầy đủ.

### 22.8. Checklist QA trước khi phát hành

- [ ] Unit tests state machine, min-of-limits, expiry-boundary, trial/grace/renewal/refund và revoke precedence.
- [ ] Unit tests offline lease signature/claims/account/device binding, monotonic time và replay revision cũ.
- [ ] Integration tests backend Apple/Google verifier adapters với sandbox/test data và API responses giả.
- [ ] Concurrency tests khi hai accounts claim cùng purchase hoặc webhook race với app claim.
- [ ] Fault injection commit-then-drop-ACK và duplicate RTDN/Server Notifications.
- [ ] Test Google purchase pending, acknowledge/consume, restore và linked purchase tokens.
- [ ] Test iOS Transaction.updates/currentEntitlements, Ask to Buy, finish và Family Sharing khi phù hợp.
- [ ] Test offline refund khi một device online và một device không có mạng; ghi nhận stale window chấp nhận.
- [ ] Test clock rollback, reboot/boot anchor failure, lease tamper, account switch, reinstall.
- [ ] Test store outage 503, HTTP 429, API authorization 401/403, backend cache/Etag race.
- [ ] Test data retention sau EXPIRED/REVOKED, UI help/restore, accessibility và localization.
- [ ] Test trên Android/iOS versions/SDK/store environments được hỗ trợ, không dựa duy nhất vào emulator.
- [ ] Monitoring alerts cho purchase acknowledgement trễ, webhook dead-letter, verification failures, outdated entitlement snapshot.
- [ ] Security review cho offline mode: device tampering, key management, lease issuance, business cost/quota, cross-tenant data.
- [ ] Product sign-off về **maximum offline revocation delay** và những tính năng phải online-only.
- [ ] Release chưa được gọi là Content QA hoàn tất chỉ vì Markdown được ghi và YAML đổi status.

### 22.9. Tài liệu chính thức cần kiểm theo SDK và chính sách hiện hành

SDK, API field names, Store Server Notification event types, thử nghiệm subscription và yêu cầu policy/acknowledge có thể thay đổi theo thời gian. Khi triển khai/phát hành, đọc tài liệu chính thức cho **phiên bản Billing Library/StoreKit/iOS/Android và môi trường product cụ thể**, không lấy giá trị thời gian/enum minh họa trong bài làm hợp đồng provider:

- [Apple Developer — StoreKit](https://developer.apple.com/documentation/storekit)
- [Apple Developer — In-App Purchase](https://developer.apple.com/in-app-purchase/)
- [Apple Developer — Transaction (StoreKit 2)](https://developer.apple.com/documentation/storekit/transaction)
- [Apple Developer — App Store Server API](https://developer.apple.com/documentation/appstoreserverapi)
- [Apple Developer — App Store Server Notifications](https://developer.apple.com/documentation/appstoreservernotifications)
- [Apple Developer — Testing in-app purchases with sandbox](https://developer.apple.com/documentation/storekit/testing-in-app-purchases-with-sandbox)
- [Google Play Billing — Integration](https://developer.android.com/google/play/billing/integrate)
- [Google Play Billing — Subscriptions lifecycle](https://developer.android.com/google/play/billing/subscriptions)
- [Google Play Billing — Real-time developer notifications](https://developer.android.com/google/play/billing/rtdn-reference)
- [Google Play Developer API — purchases.subscriptionsv2.get](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.subscriptionsv2/get)
- [Google Play Developer API — Overview](https://developers.google.com/android-publisher)
- [Android Developers — Security and privacy](https://developer.android.com/privacy-and-security)
- [Apple Developer — Security / Keychain Services](https://developer.apple.com/documentation/security/keychain_services)

**Ghi nhớ:** StoreKit 2/Google Play Billing cung cấp **chứng cứ mua hàng**, backend xác minh rồi derive **entitlement có version, lý do, phạm vi và hạn**. Thiết bị chỉ được dùng **offline lease có giới hạn** cho những chức năng đã được sản phẩm phân loại an toàn để chạy ngoại tuyến; server vẫn quyết định mọi thao tác cloud và tenant authorization. **Tắt auto-renew không đồng nghĩa refund**, grace/hold/expired/revoked phải tuân trạng thái đã xác minh. Webhook có thể trùng hoặc sai thứ tự nên phải có ledger, idempotency và reconciliation; thiết bị offline có thể chưa biết một revocation mới cho đến lúc reconnect hoặc lease hết. Thiết kế đúng **không hứa thu hồi tức thời khi không có kết nối, không gia hạn quyền bằng cách chỉnh giờ máy, không dùng grant của account khác và không làm mất dữ liệu người dùng khi thuê bao chấm dứt**.









