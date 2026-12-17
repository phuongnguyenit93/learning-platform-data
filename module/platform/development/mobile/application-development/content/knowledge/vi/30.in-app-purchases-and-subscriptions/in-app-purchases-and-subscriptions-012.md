# Thực hành khôi phục giao dịch khi mất mạng hoặc ứng dụng bị kết thúc giữa thanh toán và cấp quyền

## 1. Tình huống: cửa hàng đã thu tiền, ứng dụng chưa kịp mở khóa

Người dùng **USER-A** đang mua gói **FieldNotes Pro** trong ứng dụng di động. Hệ thống thanh toán của Apple hoặc Google xác nhận giao dịch thành công; ngay sau đó, kết nối mạng giữa app và backend mất hoặc tiến trình bị hệ điều hành kết thúc. Khi khởi động lại, màn hình vẫn báo **Chưa có Pro** dù người dùng đã trả tiền. Nếu app tự yêu cầu mua lần nữa, người dùng có thể hoang mang hoặc tạo thêm đơn mua không mong muốn. Nếu app xử lý callback lặp rồi tăng quyền/credit hai lần, backend có thể ghi sai và khó đối soát.

Vấn đề không chỉ nằm ở thanh toán. Có **ít nhất ba hệ thống độc lập**: **Google Play Billing hoặc StoreKit**, **backend xác minh và lưu quyền (entitlement)** và **thiết bị chạy app**. Một transaction từ cửa hàng không đồng nghĩa app/server đã hoàn tất mọi bước cấp quyền. App có thể biến mất ở **bất kỳ ranh giới** nào giữa nhận giao dịch, xác minh, lưu quyền và xác nhận đã xử lý với cửa hàng.

Bài thuộc chương **Mua hàng và thuê bao** trong học phần **MOBILE_APPLICATION_DEVELOPMENT**, tập trung thiết kế, kiểm thử và phát hành Android/iOS với SDK native, vòng đời, quyền, offline storage và background work. Đây là bài **thực hành phục hồi sau sự cố**, không phải hướng dẫn tạo giá bán hoặc tối ưu chuyển đổi. Không có SPECIAL_NOTE hay PRACTICE_CONTEXT riêng; fixture kiểm thử sẽ được định nghĩa tại đây.

### 1.1. Mục tiêu sau bài

Người học sẽ:

1. Phân biệt **checkout, store-confirmed purchase, server verification, entitlement grant, store finalization** và **UI sync**.
2. Xây state machine có khả năng phục hồi khi **mất mạng, process death, app restart, callback lặp, backend ACK mất**.
3. Tích hợp Android **PurchasesUpdatedListener + queryPurchasesAsync + Google Play Developer API + acknowledge/consume** theo đúng thứ tự.
4. Tích hợp iOS **StoreKit 2 Transaction.updates, Transaction.unfinished, currentEntitlements, finish()**, và **AppStore.sync()** cho restore khi người dùng yêu cầu.
5. Dùng **server verification, unique purchase ledger, transaction nguyên tử và idempotency** để cấp quyền đúng một lần.
6. Phân biệt **PENDING** với **PURCHASED**, **cancellation** với **expiration**, **grace** với **hold**, **refunded/revoked** với **network unknown**.
7. Thực hiện **fault injection tại từng ranh giới COMMIT** mà không dùng sleep ngẫu nhiên.
8. Chứng minh quyền được phục hồi trên thiết bị thứ hai/cài lại app và **không rò quyền khi chuyển USER-A sang USER-B**.

## 2. Sáu thời điểm dễ bị nhầm trong một giao dịch

| Thời điểm | Được chứng minh bởi | Chưa được chứng minh |
|---|---|---|
| **Bắt đầu checkout** | Người dùng mở màn mua của Google/Apple | Chưa có giao dịch thành công. |
| **Store PURCHASED / StoreKit verified transaction** | Cửa hàng tạo record giao dịch hợp lệ | Backend chưa chắc nhận hoặc xác minh. |
| **Backend VERIFIED** | Server xác nhận với store / xác minh chữ ký, đúng app và product | Quyền có thể chưa được commit cho USER-A. |
| **GRANTED** | Entitlement được ghi bền vững và đọc được cho đúng account | Cửa hàng có thể chưa được acknowledge/finish. |
| **ACKNOWLEDGED / FINISHED** | Google/Apple biết app đã xử lý giao dịch theo cơ chế mỗi nền tảng | Không bảo đảm UI vừa repaint; quyền phải tồn tại độc lập. |
| **UI ACTIVE** | App đọc entitlement có thẩm quyền hiện hành | Không chứng minh giao dịch chưa bị revoke sau đó. |

**Quy tắc then chốt:** không cho người dùng Pro chỉ vì callback client nói SUCCESS; nhưng cũng **không làm mất quyền đã được server commit** chỉ vì app chưa nhận response. Và không gọi **acknowledge/consume/finish** sớm để che lỗi backend chưa cấp quyền.

### 2.1. Hai phép xác nhận thường được gọi giống nhau

- **Store finalization:** Google Play **acknowledge** hoặc **consume**; Apple StoreKit 2 **transaction.finish()**. Hợp đồng và deadline của hai cửa hàng **khác nhau**.
- **Backend entitlement ACK:** HTTP response của API ứng dụng xác nhận ledger/grant đã được lưu. HTTP ACK bị mất **không hủy transaction đã COMMIT**.

Không viết một hàm duy nhất **finishPayment()** vừa update UI vừa ghi quyền vào RAM rồi gọi SDK mà không có durable ordering.

### 2.2. Store purchase token khác token đăng nhập

**Google purchaseToken**, **Apple signed JWS/transaction ID** là bằng chứng/định danh giao dịch cần bảo vệ, không phải bearer token để gọi API USER-A. Server phải xác thực **account phiên hiện hành** và đối chiếu liên kết mua với user được phép. Không đưa purchase token/JWS đầy đủ vào logs, analytics hoặc deep link.

## 3. Fixture chuẩn cho bài thực hành

Ứng dụng giả định **FieldNotes** bán **gói thuê bao Pro theo tháng** với product ID **fieldnotes_pro_monthly**. Mỗi nền tảng có một **giao dịch giả lập riêng**; không cộng hai giao dịch vào cùng một tài khoản trong cùng test.

| Trường | Nhánh **G — Android/Google Play** | Nhánh **A — iOS/App Store** |
|---|---|---|
| Account ứng dụng | USER-A | USER-A |
| App ID | com.example.fieldnotes | com.example.fieldnotes |
| Product ID | fieldnotes_pro_monthly | fieldnotes_pro_monthly |
| Environment | PLAY_TEST | APP_STORE_SANDBOX |
| Store identity | **PLAY-TOK-A-001** (fake purchaseToken) | **APPLE-TX-A-001** (fake transaction ID) |
| Subscription chain ID | Token liên kết nếu Play trả linkedPurchaseToken | **APPLE-ORIG-A-001** (fake originalTransactionId) |
| Giao dịch trả về | PURCHASED (nhánh cơ bản) | Verified transaction (nhánh cơ bản) |
| Quyền ban đầu | **NONE** | **NONE** |
| Quyền sau phục hồi | **PRO_ACTIVE** | **PRO_ACTIVE** |
| Số grant mới tối đa cho giao dịch | **1** | **1** |
| Phép kết thúc store | Google **acknowledge** | StoreKit **finish()** |

**Tất cả thời điểm trong fixture dùng UTC, cùng ngày 10/12/2026**, trừ khi ca riêng nêu khác. Giá bán, tiền thật, thông tin thẻ và account Apple/Google thật không xuất hiện trong fixture; các ID chữ **PLAY-TOK-/APPLE-TX-** không phải giá trị hợp lệ để gọi store API.

### 3.1. Timeline: lỗi chính xảy ra trước grant

| Mốc UTC | Sự kiện | Store | Backend USER-A | Device |
|---|---|---|---|---|
| **09:00:00** | Người dùng bắt đầu mua Pro | Checkout in progress | **NONE** | Hiển thị màn thanh toán. |
| **09:01:00** | Cửa hàng hoàn thành giao dịch | **PURCHASED / verified** | **NONE** | Callback có thể tới hoặc chưa tới. |
| **09:01:05** | App chuẩn bị gửi bằng chứng mua lên backend | PURCHASED | NONE | Đang xử lý. |
| **09:01:07** | Mạng bị ngắt **trước khi server xác minh/cấp quyền** | PURCHASED | **NONE** | Không được báo mua thất bại. |
| **09:02:00** | Process bị kill | PURCHASED | NONE | Không chạy callback/finalizer. |
| **09:08:00** | Người dùng mở lại app có mạng | PURCHASED | NONE | Scan các giao dịch còn phải xử lý. |
| **09:08:05** | Backend xác minh và COMMIT grant | PURCHASED | **PRO_ACTIVE** | Nhận/đọc entitlement. |
| **09:08:08** | Store finalization | **ACKNOWLEDGED / FINISHED** | PRO_ACTIVE | UI Pro hoạt động. |

**Nhánh G và A độc lập, không đồng thời thu hai khoản phí.** Google Play và StoreKit 2 có cơ chế recovery khác nhau nhưng cùng đích: **một giao dịch store hợp lệ → một bản ghi quyền bền vững → không bị lặp khi chạy lại**.

### 3.2. Một nhánh khác phải giữ riêng: server đã commit, response mất

Trong nhánh **ACK-LOST** độc lập, mạng bị ngắt **sau** khi backend đã COMMIT **PRO_ACTIVE**, nhưng **trước khi app nhận HTTP 200**. Sau restart, app gửi lại bằng chứng mua, backend trả **ALREADY_GRANTED** và **không cấp thêm lần nào**. Đây là trạng thái khác với nhánh chính nơi backend chưa hề commit.

### 3.3. Quy tắc tính kết quả

Đối với subscription Pro, phép đo là **số grants mới (0 hoặc 1)** và **trạng thái quyền** chứ không cộng hai lần số tháng Pro. Với sản phẩm consumable sẽ có điểm/credit cụ thể trong một bài mở rộng; **không dùng cùng một test đồng thời như subscription và consumable**.

## 4. Sơ đồ trạng thái có thể khôi phục

~~~mermaid
stateDiagram-v2
    [*] --> CHECKOUT_STARTED
    CHECKOUT_STARTED --> STORE_PENDING: Payment delayed / approval pending
    CHECKOUT_STARTED --> STORE_PURCHASED: Store completed
    CHECKOUT_STARTED --> USER_CANCELLED: User cancels checkout
    STORE_PENDING --> STORE_PURCHASED: Store reports purchase complete
    STORE_PENDING --> PENDING_CANCELLED: Pending cancelled/declined
    STORE_PURCHASED --> VERIFY_WAIT: Queue evidence for backend
    VERIFY_WAIT --> VERIFY_WAIT: Offline / transient error / restart
    VERIFY_WAIT --> VERIFIED: Backend verifies with store
    VERIFY_WAIT --> REJECTED: Proven invalid / wrong product / fraud
    VERIFIED --> GRANTED_NOT_FINALIZED: DB transaction commit grant
    GRANTED_NOT_FINALIZED --> FINALIZED: Store acknowledge / consume / finish
    GRANTED_NOT_FINALIZED --> GRANTED_NOT_FINALIZED: Retry finalization
    FINALIZED --> EXPIRED_OR_REVOKED: Verified lifecycle state change
    FINALIZED --> FINALIZED: Replay same transaction, no new grant
    REJECTED --> [*]
    USER_CANCELLED --> [*]
    PENDING_CANCELLED --> [*]
~~~

**Sơ đồ là workflow ứng dụng**, không phải tên enum do Google/Apple cung cấp. Với backend, **VERIFIED → GRANTED_NOT_FINALIZED phải xảy ra trong một transaction hoặc được reconcile có kiểm soát**; không lưu tạm VERIFIED rồi để UI nghĩ đã cấp quyền mà chưa COMMIT.

### 4.1. Những state tuyệt đối không đồng nhất

- **STORE_PENDING:** tiền chưa hoàn tất theo store; **không cấp quyền, không acknowledge/finish**.
- **VERIFY_WAIT:** đã có bằng chứng giao dịch nhưng backend chưa xác thực do offline/timeout; **không nói người dùng phải mua lại**.
- **REJECTED:** store hoặc server xác nhận invalid/không đủ điều kiện; khác **NETWORK_UNKNOWN**.
- **GRANTED_NOT_FINALIZED:** entitlement đã tồn tại, còn nghĩa vụ finalization với store.
- **FINALIZED:** transaction được xử lý xong, **không có nghĩa gói Pro vĩnh viễn không hết hạn**.
- **EXPIRED_OR_REVOKED:** quyền hiện hành được cập nhật theo subscription lifecycle, refund/chargeback; không xóa ledger lịch sử.

### 4.2. Không retry checkout như retry network

Khi mất response từ backend, **retry verify/grant theo cùng transaction identity**, không tự gọi **launchBillingFlow** hoặc **product.purchase()** lần nữa. Một lượt checkout thứ hai có thể tạo giao dịch mới không mong muốn và không giúp sửa quyền của giao dịch đầu.

## 5. Những bất biến phải giữ cả khi app/process chết

1. **Store confirmation không tự tạo Pro:** mọi grant phải từ bản ghi store đã được server xác minh với provider, product/app/environment/owner phù hợp.
2. **Một store event chỉ tạo một ledger record unique:** Google khóa theo purchaseToken; Apple theo transactionID cho event, dùng originalTransactionID để theo dõi chuỗi thuê bao.
3. **Ledger và entitlement projection commit nguyên tử:** không thể có grant mới mà ledger không ghi hoặc ledger báo granted khi quyền chưa có.
4. **Replay là an toàn:** cùng transaction identity + cùng canonical evidence trả **ALREADY_GRANTED**, không cấp lần hai.
5. **Store finalize sau khi grant có chứng cứ:** không acknowledge/consume/finish khi chưa ghi quyền hoặc chưa hoàn thành content delivery.
6. **Offline không đồng nghĩa rejected:** giữ trạng thái chờ và chủ động khôi phục, không ép mua lại.
7. **Pending chưa có quyền:** chỉ chuyển khi store báo PURCHASED/verified và backend xác minh.
8. **Owner không đoán từ thiết bị:** A logout/B login không khiến giao dịch A bị tự gán sang B.
9. **Revocation làm thay đổi quyền tương lai:** không xóa ledger để rồi retry grant lại giao dịch đã refund.
10. **Deadline Google cần xử lý chủ động:** backend có đường xác minh/ack khi client không quay lại, không chỉ trông đợi UI mở.
11. **Entitlement phải khôi phục qua reinstall/multi-device:** nguồn sự thật ở server và store, không phải một Boolean trong SharedPreferences/UserDefaults.
12. **Không cho UI tuyên bố “đã mua thành công” trước khi lưu bền/đọc được quyền**, nhưng có thể nói “Thanh toán đã ghi nhận, đang khôi phục quyền”.

### 5.1. Một grant idempotent khác một callback exactly-once

Apple/Google có thể giao cùng bằng chứng qua listener, query, server notification và restore. Không cố ép **callback chỉ được gọi một lần**; chấp nhận delivery **at-least-once**, thiết kế **business entitlement effect một lần** theo unique constraints/transactions.

### 5.2. Định nghĩa “quyền” theo thời gian

Một **giao dịch mua đầu tiên** được ghi ledger một lần, nhưng thuê bao có thể **renew, upgrade, pause, enter grace, hold, expire hoặc revoke**. Quyền **PRO_ACTIVE hiện tại** là **projection của các transaction/event và store status gần nhất**, không phải một Boolean vĩnh viễn khi thanh toán đầu tiên thành công.

## 6. Kiến trúc: đường mua, đường phục hồi và đường server notification

~~~mermaid
flowchart TD
    A["User starts purchase"] --> S["Play Billing / StoreKit"]
    S --> C["Client callback (may be lost)"]
    S --> N["Provider-to-server event (may be delayed)"]
    C --> Q["Durable local pending evidence / retry"]
    Q --> V["Backend verification against store"]
    N --> V
    R["App restart: query purchases / unfinished / entitlement"] --> Q
    V --> D{"Verified, paid, correct app/product/account?"}
    D -- "No / pending" --> W["Pending / needs review / reject"]
    D -- "Yes" --> T["DB transaction: ledger + grant + owner"]
    T --> F["Finalize with store; retry if needed"]
    T --> U["Entitlement API for UI and other devices"]
    F --> U
    U --> E["User sees Pro ACTIVE"]
~~~

### 6.1. Hai độc lập quan trọng

**Store transaction** và **backend entitlement transaction** không có shared ACID transaction. Hệ thống không thể commit cả Google/Apple và database của app bằng một lệnh SQL. Thay vào đó, cần **durable reconciliation**, **unique ledger**, **store verification** và **finalization retry**. Khi thiết bị mất mạng nhưng server nhận server-to-server event, backend có thể tự tạo entitlement và acknowledge Play; khi server cũng chưa biết sự kiện, client khôi phục từ StoreKit/Play khi mở app.

### 6.2. Chọn account đích trước khi mở checkout

Nếu app cho nhiều tài khoản, lúc khởi tạo billing flow phải gắn **originUserId** và transaction correlation có kiểm soát. Google Play hỗ trợ **obfuscatedAccountId/obfuscatedProfileId**; Apple StoreKit 2 hỗ trợ **appAccountToken** (UUID) trên purchase options. Những giá trị này **gợi ý liên kết** để backend xác minh, **không thay authentication** và không bảo đảm có mặt với mua ngoài app, promo/restore.

### 6.3. Không đợi app restart để làm tất cả

**Google RTDN** và **App Store Server Notifications V2** cho phép server biết sự kiện khi app offline. Nhưng chúng là **tín hiệu cần kiểm chứng**, có thể đến lặp hoặc chậm. Với Play, RTDN không chứa toàn bộ trạng thái, server phải gọi **Google Play Developer API**. Với Apple, server phải xác minh **signedPayload/JWS**, kiểm môi trường/bundle, rồi cập nhật projection có version/order.

## 7. Mô hình dữ liệu phục hồi ở backend

Một schema quan hệ minh họa (gần PostgreSQL; điều chỉnh kiểu và index cho DB cụ thể):

~~~sql
CREATE TABLE store_purchase_events (
    purchase_event_id TEXT PRIMARY KEY,
    provider TEXT NOT NULL
        CHECK (provider IN ('GOOGLE_PLAY', 'APP_STORE')),
    environment TEXT NOT NULL,
    store_event_key TEXT NOT NULL,
    subscription_chain_key TEXT,
    product_id TEXT NOT NULL,
    application_id TEXT NOT NULL,
    bound_user_id TEXT,
    verified_state TEXT NOT NULL,
    evidence_fingerprint TEXT NOT NULL,
    store_revision TEXT,
    grant_state TEXT NOT NULL DEFAULT 'NOT_GRANTED',
    finalize_state TEXT NOT NULL DEFAULT 'NOT_FINALIZED',
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    verified_at TIMESTAMPTZ,
    granted_at TIMESTAMPTZ,
    finalized_at TIMESTAMPTZ,
    UNIQUE (provider, environment, store_event_key)
);

CREATE TABLE entitlement_sources (
    provider TEXT NOT NULL,
    environment TEXT NOT NULL,
    store_event_key TEXT NOT NULL,
    user_id TEXT NOT NULL,
    feature_code TEXT NOT NULL,
    source_state TEXT NOT NULL,
    valid_until TIMESTAMPTZ,
    last_reconciled_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (provider, environment, store_event_key, feature_code)
);

CREATE TABLE user_entitlements (
    user_id TEXT NOT NULL,
    feature_code TEXT NOT NULL,
    effective_state TEXT NOT NULL,
    valid_until TIMESTAMPTZ,
    revision BIGINT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, feature_code)
);

CREATE TABLE store_finalization_outbox (
    provider TEXT NOT NULL,
    environment TEXT NOT NULL,
    store_event_key TEXT NOT NULL,
    required_action TEXT NOT NULL,
    delivery_state TEXT NOT NULL DEFAULT 'PENDING',
    retry_after TIMESTAMPTZ,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (provider, environment, store_event_key, required_action)
);
~~~

**Schema phục vụ giải thích, không phải migration production.** Trong thực tế, có thêm quan hệ sản phẩm/offer/base plan, purchase group, account ownership proof, audit, refund/revocation, outbox lease, encryption và monotonic event ordering. Trường **store_event_key** có giá trị khác nhau:

- **Google Play:** purchaseToken dùng làm identity giao dịch mua theo hướng dẫn Google, kèm environment/app scope để giảm sai sót giữa hệ thống.
- **Apple:** **transactionId** cho sự kiện giao dịch cụ thể; **originalTransactionId** dùng nhóm chuỗi thuê bao, không thay transactionId làm khóa cho mọi renewal.
- **Consumable:** từng purchase event có một grant event/quantity có unique key; sau consume, không kỳ vọng query purchases còn trả lại token cũ.

### 7.1. Không dùng orderId như khóa chính Google

Google nêu rõ có mua **không có orderId**, ví dụ promotion/grants. Dùng purchaseToken, không dùng orderId để chống nhân đôi. Token và JWS là dữ liệu nhạy cảm; cột **evidence_fingerprint** chỉ để đối chiếu/log lookup an toàn, còn bằng chứng gốc nếu cần gửi store API phải giữ ở kho bảo vệ phù hợp.

**Canonical evidence không phải hash của toàn bộ bytes JWS hoặc snapshot store mutable.** Một Apple transaction có thể được cung cấp dưới signed representation khác, và trạng thái/thời hạn subscription Google có thể thay đổi mà **purchaseToken vẫn là token cũ**. Dedupe sự kiện bằng store identity; nếu cần phát hiện **same identity + conflicting immutable product/app/owner facts**, so các trường immutable đã verified. **Renewal, expiry, acknowledgment và refund** là state/lifecycle updates riêng có version/ordering policy, không tự coi mọi khác biệt của JWS bytes hoặc expiry là bằng chứng gian lận.

### 7.2. Quyền subscription không được cộng dồn số lần cấp

Nếu renewal tạo event mới, hệ thống thêm **entitlement source/event** mới và cập nhật effective access dựa trên **trạng thái, ngày hết hạn, grace/hold, linked token, upgrade**. Không tính một subscription renewal là “thêm một Pro khác” rồi cho hai account dùng chung. Với Google, **linkedPurchaseToken** trên subscription plan change/re-signup cần xử lý để không giữ entitlement cũ song song sai.

### 7.3. Unique ledger không ngăn owner hijack nếu thiếu auth

Chỉ thấy PLAY-TOK-A-001 chưa đủ để trao Pro cho B. Server phải kiểm **packageName/productId, purchase status, purchase origin correlation, current authenticated session và mapping đã bind**. Nếu store event chưa có proof để chọn account, đưa vào **NEEDS_ACCOUNT_RECONCILIATION** hoặc một luồng claim có xác minh, **không gắn vào người vừa login gần nhất**.

## 8. Backend transaction: ghi quyền và ledger cùng lúc

~~~text
grantVerifiedPurchase(evidence, authenticatedOwner):
    verified = storeVerifier.verifyOnline(evidence)
    require verified.storeState == PURCHASED_OR_VALID_APPLE_TX
    require verified.appID/productID/environment match product config
    require ownerBindingPolicy.allows(authenticatedOwner, verified)

    BEGIN DATABASE TRANSACTION
      existing = SELECT purchase_event FOR UPDATE by unique store key
      if existing has same verified identity, product, owner:
          result = ALREADY_GRANTED
      else if existing belongs to another owner or conflicts:
          result = NEEDS_REVIEW; do not grant
      else:
          INSERT purchase event with verified evidence reference
          INSERT/UPSERT one entitlement source for authenticatedOwner
          RECALCULATE user entitlement projection transactionally
          INSERT finalization-outbox row if action required
          result = GRANTED
    COMMIT
    return durable result and entitlement revision
~~~

Đây là **pseudo-code**, không phải một stored procedure hoàn chỉnh. Một request đang chờ mạng **không nên giữ DB transaction mở**: xác minh với Google/Apple bên ngoài transaction, sau đó kiểm **store snapshot revision/freshness và owner** một lần nữa trước commit. Khi có renewal/refund đến trong lúc xác minh, cập nhật theo event-order/freshness policy; tuyệt đối không dùng một response cũ để hồi sinh quyền vừa bị revoked.

### 8.1. Trình tự commit quan trọng hơn trình tự HTTP callback

**Không thể** atomically ghi SQLite trên client và PostgreSQL ở server. Hãy cho phép client gửi cùng purchase evidence nhiều lần; backend dùng **unique key + row lock** hoặc **INSERT ... ON CONFLICT** có kiểm định để chỉ một grant commit. Bản ghi outbox finalization được commit cùng grant để backend tiếp tục acknowledge ngay cả khi client chết.

### 8.2. Nếu backend COMMIT rồi HTTP 200 bị mất

~~~text
Attempt 1:
  verify PLAY-TOK-A-001 -> valid PURCHASED for USER-A
  DB TX: insert event + grant PRO_ACTIVE + ack outbox
  COMMIT
  HTTP response lost; app killed

Attempt 2:
  app queryPurchasesAsync / recover same token
  POST same token with same origin account
  unique ledger detects already granted
  return existing entitlement (no second grant)
  outbox may already have ACKED; if not, retry acknowledge
~~~

**Không rollback một server COMMIT chỉ vì client không thấy kết quả**. Khi app thấy lỗi mạng, trình bày **Đang kiểm tra giao dịch** và cho phép làm mới/quản lý đơn; không hiển thị **Thanh toán thất bại, hãy mua lại ngay**.

### 8.3. Server finalization phải chịu được retry

Google ack/consume được lặp khi chưa rõ response; trước khi thao tác lại kiểm trạng thái với Play/API phù hợp để phân biệt **đã acknowledged/consumed** với lỗi tạm thời. Với StoreKit 2, client **Transaction.finish()** chỉ gọi sau khi server xác nhận giao/ghi quyền; nếu app chết trước đó, transaction có thể xuất hiện trong **Transaction.unfinished** khi khởi động lại.

## 9. Backend authorization và account switch

Giả sử giao dịch đã được xác minh thuộc **USER-A**:

~~~text
09:01 Store confirms PLAY-TOK-A-001
09:02 USER-A session lost/offline, app terminates
09:05 USER-B logs in on same physical device
09:08 PurchasesUpdatedListener/query sees PLAY-TOK-A-001
~~~

**Không được** mặc định ghi Pro cho USER-B. Một thiết bị, Google Play account hoặc Apple ID có thể không trùng account của ứng dụng. Hệ thống cần mapping purchase với account origin, subscription ownership policy và cơ chế **Restore/Transfer** được xác thực nếu doanh nghiệp cho phép. Nếu thiếu proof: **NEEDS_REVIEW**, không silent claim.

### 9.1. Những identity cần tách

| ID | Do ai cấp | Vai trò | Không thay cho |
|---|---|---|---|
| USER-A/USER-B | Backend sản phẩm | Người được cấp quyền app | Store user, device ID. |
| Google purchaseToken | Play | Định danh bằng chứng mua | Access token của app. |
| Google obfuscatedAccountId | App đưa vào billing flow khi có | Tín hiệu liên kết account có chủ đích | Backend authentication. |
| Apple transactionId | App Store | Một giao dịch | Account ownership duy nhất. |
| Apple originalTransactionId | App Store | Chuỗi thuê bao | Event ID cho từng renewal. |
| Apple appAccountToken | App cung cấp UUID cho purchase | Tín hiệu liên kết app account trong transaction | Backend authentication. |
| Device installation ID | Client/backend | Phục hồi trạng thái trên một installation | Quyền sở hữu giao dịch. |

### 9.2. Điều kiện khôi phục sau đăng xuất

Nếu A mua nhưng B đang login, app có thể hiển thị **Có giao dịch cần khôi phục—hãy đăng nhập đúng tài khoản hoặc liên hệ hỗ trợ** mà không lộ product/price của A. Không tự gọi Finish/Acknowledge cho giao dịch chưa biết đã giao cho ai chỉ để xóa popup; đồng thời backend phải có **workflow giải quyết trước deadline Google** thay vì để mọi mua bị auto refund do một vấn đề mapping.

### 9.3. Một user sở hữu nhiều thiết bị

Nếu A mua Pro trên Android và sau đó mở iOS, backend có thể cấp **quyền cấp ứng dụng chung** theo policy khi đã xác minh giao dịch; nhưng **không tái diễn checkout trên iOS** hoặc tuyên bố Apple có thể acknowledge token Google. Cần kiểm **chính sách store về entitlement đa nền tảng** và phân biệt mua trên store nào với truy cập trong sản phẩm. Một user có thể có nhiều purchases hợp lệ; quyền effective phải được tổng hợp đúng mà không double-count hoặc double-revoke.

## 10. Cấp quyền thuê bao không phải cập nhật Boolean vĩnh viễn

| Store state/cause | Entitlement nên làm gì? | Recovery rule |
|---|---|---|
| Google PURCHASED, verified, hợp lệ | Grant theo thời hạn và plan | Acknowledge sau grant. |
| Google PENDING | **Không grant** | Chờ chuyển PURCHASED/RTDN; không ack. |
| Google subscription cancelled, chưa hết hạn | **Có thể còn access đến expiry** | Kiểm expiry/state thay vì revoke tức thì. |
| Google in grace period | Access theo quy tắc grace hiện hành | Theo dõi renewal/payment retry. |
| Google on hold/paused/suspended | Không grant access trong thời gian không đủ điều kiện | Store/API current state quyết định. |
| Google refunded/revoked/voided | Revoke theo bằng chứng mới | Giữ ledger để chống re-grant. |
| Apple verified active subscription | Grant nếu chưa expired/revoked | Entitlement từ transaction và server status. |
| Apple expired/revoked | Remove/adjust access | Reconcile App Store Notifications V2/status. |
| Apple Ask to Buy/pending | Không grant | Đợi approval/updated transaction. |
| Store/API unavailable | **Unknown**, không suy purchase invalid | Retry/backoff và UX minh bạch. |

### 10.1. Server snapshot phải có version và thời hạn

Tùy policy, quyền Pro có thể có **validUntil**, **store state**, **server entitlementRevision** và **lastVerifiedAt**. UI không chỉ dùng isPremium=true lưu một lần. Khi offline, có thể cho phép **grace truy cập có giới hạn** theo thiết kế sản phẩm, nhưng không dùng grace như chứng cứ đã xác minh giao dịch **mới**.

### 10.2. Không vô tình khóa quyền hợp lệ do một event cũ

Nếu renewal mới đã extend đến 2027-02 nhưng một callback expiration cũ của kỳ trước đến muộn, backend cần kiểm chain ID/transaction order/latest verified status để không revoke kỳ mới. Tương tự, refund có thể chỉ áp dụng một event; effective entitlement phải tính **các source hợp lệ còn lại**, không chạy **DELETE ALL PRO WHERE user=A** vô điều kiện.

## 11. Google Play Billing: các callback không phải nhật ký bền vững

Play Billing Library cung cấp hai cách chính phát hiện mua hàng:

1. **PurchasesUpdatedListener/onPurchasesUpdated** khi checkout hoặc thay đổi được Play gửi tới **một app đang chạy và có kết nối BillingClient**.
2. **queryPurchasesAsync** để tìm các giao dịch mua còn sở hữu/liên quan được Play trả về sau **reconnect/app resume/process restart**.

Google lưu ý rằng khi process không chạy hoặc BillingClient không kết nối, **listener sẽ không được gọi**. Do đó test chỉ dựa vào onPurchasesUpdated sẽ thất bại đúng tình huống trong tiêu đề: store PURCHASED lúc 09:01, app kill lúc 09:02, callback không bao giờ tới hoặc bị mất trước khi upload backend.

### 11.1. Cấu hình SDK nên gắn với phiên bản

Theo [Google Play Billing Library release notes](https://developer.android.com/google/play/billing/release-notes), bản **9.2.1** phát hành **08/12/2026**, với APIs của BillingClient mới. Ví dụ trong bài dùng cú pháp thông dụng của **Billing Library 8+/9.x**; các app trên SDK cũ phải điều chỉnh signatures và runtime policy đúng bản đang build.

~~~kotlin
import android.content.Context
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.PendingPurchasesParams
import com.android.billingclient.api.PurchasesUpdatedListener

interface PurchaseEventSink {
    fun enqueue(
        token: String,
        products: List<String>,
        state: Int,
        acknowledged: Boolean
    )
}

fun createBillingClient(
    context: Context,
    sink: PurchaseEventSink
): BillingClient {
    val listener = PurchasesUpdatedListener { result, purchases ->
        if (result.responseCode == BillingClient.BillingResponseCode.OK) {
            purchases.orEmpty().forEach { p ->
                // Sink phải giữ dữ liệu cần khôi phục bền vững.
                sink.enqueue(
                    token = p.purchaseToken,
                    products = p.products,
                    state = p.purchaseState,
                    acknowledged = p.isAcknowledged
                )
            }
        }
        // USER_CANCELED, SERVICE_DISCONNECTED, lỗi tạm...
        // cần phân loại và báo UI, không suy đã trả tiền.
    }

    return BillingClient.newBuilder(context)
        .setListener(listener)
        .enablePendingPurchases(
            PendingPurchasesParams.newBuilder()
                .enableOneTimeProducts()
                .build()
        )
        .enableAutoServiceReconnection()
        .build()
}
~~~

**Điều kiện code:** đây là factory minh họa, chưa kết nối **BillingClient.startConnection**, UI, owner binding hoặc backend. **PurchaseEventSink** trong sản phẩm phải lưu/persist minimal evidence trước khi tiến trình dừng hoặc gửi sang một worker/repository có durability, không chỉ append vào list RAM. Không log purchaseToken; không xem một int state như chứng cứ đã verify.

### 11.2. Không nhận callback trong lúc app chết là bình thường

Một lần mất kết nối giữa store và app **không phải chứng cứ giao dịch thất bại**. Khi kết nối lại, app phải **queryPurchasesAsync** và server phải sử dụng thông tin store/server notifications. Không tự tạo một giao dịch mới chỉ vì UI chưa nhận callback success.

## 12. Android: khôi phục qua queryPurchasesAsync khi connect/resume

Ví dụ nhận danh sách cho **SUBS** và **INAPP** như hai loại riêng:

~~~kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.QueryPurchasesParams

fun scanOwnedPurchases(
    billingClient: BillingClient,
    sink: PurchaseEventSink,
    onFailure: (String, Int) -> Unit
) {
    for (type in listOf(
        BillingClient.ProductType.SUBS,
        BillingClient.ProductType.INAPP
    )) {
        val params = QueryPurchasesParams.newBuilder()
            .setProductType(type)
            .build()
        billingClient.queryPurchasesAsync(params) { result, purchases ->
            if (result.responseCode !=
                BillingClient.BillingResponseCode.OK
            ) {
                onFailure(type, result.responseCode)
                return@queryPurchasesAsync
            }
            purchases.forEach { p ->
                sink.enqueue(
                    token = p.purchaseToken,
                    products = p.products,
                    state = p.purchaseState,
                    acknowledged = p.isAcknowledged
                )
            }
        }
    }
}
~~~

**Khi gọi:** sau khi **BillingClient connection setup OK**, khi app trở lại foreground/onResume theo policy, và sau khi mạng hoặc store service phục hồi. Không query liên tục mỗi vài giây; quản lý một BillingClient connection và dedupe token trong sink. Với subscription **suspended**, Billing Library 8.1+ có tùy chọn includeSuspendedSubscriptions; nếu truy vấn loại này, backend/UX **không được xem suspended là quyền active**.

### 12.1. Một hạn chế quan trọng của queryPurchasesAsync

Lệnh trả về **các giao dịch Play hiện còn sở hữu/được truy vấn theo API**, không phải lịch sử đầy đủ. **Consumables đã consume** có thể không còn xuất hiện; subscription đã hết hạn/thu hồi cũng có thể vắng mặt; mua qua các hình thức đặc biệt như cross-sell có đường phát hiện backend khác. Vì vậy **backend ledger + RTDN/Developer API** phải tiếp tục là nguồn sự thật cho quyền và lịch sử. Không xóa toàn bộ entitlement khi query trả danh sách rỗng mà chưa đối soát store state, kết nối và tình trạng account.

### 12.2. Phân biệt Query thất bại với Query rỗng

- **SERVICE_DISCONNECTED / SERVICE_UNAVAILABLE:** chưa có bằng chứng rằng user không mua; retry/backoff.
- **OK + empty list:** không thấy active purchases theo truy vấn này; vẫn kiểm backend entitlement/consumed history, cross-sell, suspended state.
- **OK + purchaseToken giống cũ:** xử lý qua cùng backend ledger; không double-grant.
- **OK + PENDING:** hiển thị đang chờ thanh toán; không cấp quyền/ack.
- **OK + PURCHASED:** gửi backend verify (trừ khi đã có authoritative grant), finalize nếu cần.

### 12.3. OnResume và multi-activity app

Nếu app có nhiều Activity, nên điều phối kết nối/scan tại một **application-scoped BillingRepository** và dùng lifecycle callbacks/hợp đồng foreground phù hợp. Tránh mỗi màn lập một BillingClient + listener và xử lý cùng token hai lần. Dù bị gọi hai lần, backend idempotency vẫn phải bảo vệ.

## 13. Android: từ Purchase.PURCHASED đến server entitlement

~~~kotlin
import com.android.billingclient.api.Purchase

enum class ClientPurchaseDecision {
    WAIT_FOR_PAYMENT,
    SEND_TO_BACKEND_VERIFY,
    DO_NOT_GRANT_OR_RETRY_AS_PURCHASE
}

fun classifyPlayPurchase(purchase: Purchase): ClientPurchaseDecision =
    when (purchase.purchaseState) {
        Purchase.PurchaseState.PENDING ->
            ClientPurchaseDecision.WAIT_FOR_PAYMENT
        Purchase.PurchaseState.PURCHASED ->
            ClientPurchaseDecision.SEND_TO_BACKEND_VERIFY
        else ->
            ClientPurchaseDecision.DO_NOT_GRANT_OR_RETRY_AS_PURCHASE
    }
~~~

**Không viết isAcknowledged → Premium=true.** isAcknowledged chỉ cho biết cửa hàng đã được báo app xử lý giao dịch; nó **không xác minh người đang đăng nhập là chủ được hưởng quyền**. Ngược lại, isAcknowledged=false không có nghĩa store chưa thu tiền.

### 13.1. Backend verification Google

Google khuyến nghị backend:

1. Nhận **purchaseToken** qua API đã xác thực, liên kết đúng owner.
2. Gọi **Google Play Developer API**: **purchases.products.get** cho one-time purchases hoặc **purchases.subscriptionsv2.get** cho subscriptions; dùng API version phù hợp sản phẩm, có thể có **productsV2** mới.
3. Kiểm package/app, product, purchase state, subscription line items/base plan, expiry, linkedPurchaseToken, fraud/eligibility.
4. Nếu **PURCHASED hợp lệ**, commit **ledger + entitlement + finalization outbox**.
5. **Sau grant**, acknowledge non-consumable/subscription mới hoặc consume consumable đúng policy.

**Không tin một JSON Purchase do client gửi tự khai báo status=PURCHASED**, hoặc một chữ ký không được kiểm. Credential Play Developer API phải ở backend, không nhúng service account key vào app.

### 13.2. Acknowledge cần kịp thời

Theo [Google: Integrate Billing](https://developer.android.com/google/play/billing/integrate), nếu mua hàng chưa được **acknowledged trong khoảng 3 ngày** sau khi đạt trạng thái PURCHASED, Google Play có thể **tự hoàn tiền và revoke**. Với PENDING, đồng hồ 3 ngày **chỉ bắt đầu khi chuyển thành PURCHASED**. Trong môi trường test, window có thể rút ngắn, nên không dùng mốc 3 ngày thật để viết UI retry scheduler. Server nên acknowledge **ngay sau khi grant có chứng cứ**.

### 13.3. Không acknowledge PENDING

Google yêu cầu **không grant và không acknowledge** khi purchaseState=PENDING. Khi một payment method chậm được approve sau lúc app bị kill, callback không nhất thiết tới; **queryPurchasesAsync + RTDN** sẽ giúp hệ thống phát hiện lần chuyển thành PURCHASED.

### 13.4. Phân biệt acknowledge và consume

| Loại mua Google | Hành động sau verified grant | Ý nghĩa |
|---|---|---|
| **Subscription initial/new token** | Acknowledge nếu chưa acknowledged | Xác nhận đã giao quyền. |
| **Subscription renewal** | Thường không cần acknowledge lại cùng purchase token | Cập nhật lifecycle/expiry. |
| **Non-consumable one-time** | Acknowledge | Không cho mua lại vật phẩm đã sở hữu. |
| **Consumable** | **Consume** sau khi grant có ledger bền | Cho phép mua lại và cũng đáp ứng xác nhận mua. |

Nếu **consume** thành công trước khi app/server ghi grant bền, token có thể biến mất khỏi query khiến credit bị mất. Với consumable, **transaction ledger và grant một lần trước consume** càng quan trọng.

## 14. Android: finalization chạy từ backend outbox

~~~text
App               Backend                 Google Play
 | callback          |                          |
 | POST token ------>| verify via Play API ------>|
 |                   |<---- PURCHASED valid -------|
 |                   | COMMIT entitlement + outbox |
 X app killed        |                          |
 |                   | dequeue ACK_PENDING        |
 |                   | acknowledge/consume ------>|
 |                   |<--------- success ----------|
 |                   | mark ACKED                  |
 |                                   (later)
 | app relaunch      |                          |
 | GET entitlement ->| PRO_ACTIVE                |
 |<------------------|                          |
~~~

**Server-side finalization** tránh phụ thuộc app phải mở lại trong khoảng 3 ngày. Cần kiểm trạng thái store trước khi retry, tôn trọng rate limits, backoff và không retry vô hạn một purchase bị xác minh invalid. Với Google **PENDING**, outbox **không được tạo ACK action** cho tới khi state chuyển PURCHASED.

### 14.1. Finalization error khác Grant error

- **COMMIT grant success, acknowledge timeout:** quyền đã tồn tại; retry ack, **không tạo grant mới**.
- **Verify timeout trước COMMIT:** chưa cấp quyền; retry verify.
- **Acknowledge trả already acknowledged:** reconcile store state, đánh dấu outbox done khi phù hợp.
- **Store phát hiện refunded/revoked trước ACK:** xử lý entitlement lifecycle/reconciliation, không mù quáng giữ PRO_ACTIVE.
- **Client callback duplicate:** chỉ tạo một ledger/outbox row cho cùng token.

### 14.2. Không bỏ việc refund/chargeback

Nếu mua không được hoàn tất hoặc bị hủy sau đó, backend có thể nhận **RTDN/Voided Purchases** hoặc kiểm Play API, rồi revoke quyền theo store status. Quyền đã từng grant không có nghĩa bất biến; ledger phải lưu dấu vết và đối soát refund thay vì xóa record mua rồi cho replay grant lại.

## 15. Android: lỗi Play Billing trả về không phải mọi thứ đều là không mua

| Billing response / điều kiện | Ý nghĩa | Hành động |
|---|---|---|
| **OK + PURCHASED** | SDK nhìn thấy giao dịch thành công | Verify backend, grant nếu hợp lệ. |
| **OK + PENDING** | Store chưa hoàn tất thanh toán | Chờ, không grant/ack. |
| **USER_CANCELED** | Người dùng hủy lượt checkout đó | Không tạo entitlement; không suy các giao dịch cũ thất bại. |
| **SERVICE_DISCONNECTED** | Billing service connection lỗi | Kết nối lại, query purchases; không bắt mua lại. |
| **SERVICE_UNAVAILABLE / NETWORK_ERROR** | Lỗi tạm | Retry có backoff; không mark Rejected. |
| **ITEM_ALREADY_OWNED** | Cửa hàng coi product đã sở hữu | Query + reconcile entitlement, tránh vòng checkout. |
| **DEVELOPER_ERROR** | Sai config/API contract | Sửa integration, không retry vô hạn với UI vô nghĩa. |
| **Query OK empty** | Không có items từ truy vấn hiện tại | Đối chiếu server/history/cross-sell, không tự xóa quyền. |

### 15.1. Khi user thấy Item already owned nhưng app chưa có Pro

Đây thường là tín hiệu phải **khôi phục một purchase đã được store ghi nhận**, không phải báo user bấm Mua lại. Dẫn tới queryPurchasesAsync, backend verification/entitlement. Nếu backend đã grant cho account khác, app cần hỗ trợ owner reconciliation đúng chính sách, không tự lấy lại purchase bằng cách xóa local cache hoặc đổi account.

### 15.2. Khi server không online, đừng finish cho sạch

Một Purchase.PURCHASED mà backend chưa verify/grant đang ở **VERIFY_WAIT**. App giữ token trong durable pending queue và cho user trạng thái rõ, không tự gọi acknowledge rồi bỏ mất quyền. Backend nhận RTDN có thể xử lý sau; nếu quá gần deadline Google, cần giám sát/hỗ trợ khẩn, không dùng cách báo thành công giả.

## 16. StoreKit 2: purchase success, verified và finish là ba bước khác nhau

Trên iOS, StoreKit 2 trả **Product.PurchaseResult** sau khi gọi **Product.purchase()**:

- **.success(VerificationResult<Transaction>):** StoreKit tạo giao dịch; phân biệt **.verified** và **.unverified**.
- **.pending:** giao dịch đang chờ tác động bên ngoài, ví dụ **Ask to Buy** hoặc xác thực khác; không cấp Pro.
- **.userCancelled:** người dùng hủy lượt checkout; không đồng nghĩa những giao dịch trước đều thất bại.

Theo Apple, **Transaction.finish()** báo App Store ứng dụng đã **giao nội dung/kích hoạt dịch vụ**; không gọi trước khi quyền được cấp bền vững. Những giao dịch chưa finish có thể được app lấy lại qua **Transaction.unfinished**.

### 16.1. Swift: phân luồng kết quả purchase

~~~swift
import Foundation
import StoreKit

enum CheckoutUIResult {
    case granted
    case pending
    case userCancelled
    case verificationPending
}

protocol VerifiedPurchaseGranter {
    func grantAndFinishIfDelivered(
        _ result: VerificationResult<Transaction>
    ) async -> Bool
}

func buyProduct(
    product: Product,
    granter: VerifiedPurchaseGranter
) async throws -> CheckoutUIResult {
    let outcome = try await product.purchase()

    switch outcome {
    case .success(let verification):
        switch verification {
        case .verified:
            let granted = await granter.grantAndFinishIfDelivered(
                verification
            )
            return granted ? .granted : .verificationPending
        case .unverified:
            // Không cấp quyền chỉ từ đối tượng chưa xác minh.
            return .verificationPending
        }
    case .pending:
        return .pending
    case .userCancelled:
        return .userCancelled
    @unknown default:
        return .verificationPending
    }
}
~~~

**Ghi chú:** Ví dụ không chỉ định **appAccountToken** hoặc offer vì không có product config thật. Trong app production, đặt correlation account khi mua theo chính sách (UUID), giới hạn việc gọi purchase bằng UI action và giữ **StoreKit listener từ lúc app startup** để bắt những giao dịch hoàn thành ngoài lượt checkout.

### 16.2. Khi thiết bị mất mạng đúng sau success

StoreKit trả .verified nhưng backend API không thể truy cập. App **không vội finish()**, ghi trạng thái **VERIFY_WAIT**, hiển thị **“Đã ghi nhận giao dịch, đang kết nối để mở khóa”**. Nếu app bị terminate, khi mở lại chạy **Transaction.unfinished** hoặc listener/restore reconciliation để gửi lại **signed JWS**.

### 16.3. Client verified khác backend authorization

VerificationResult.verified nghĩa chữ ký StoreKit đã được xác minh ở thiết bị; **chưa chứng minh giao dịch thuộc account USER-A trên backend** hoặc sản phẩm đang có quyền dưới chính sách của ứng dụng. Với hệ thống cấp quyền tập trung, server vẫn cần kiểm **signed JWS và account binding** trước khi COMMIT entitlement.

## 17. StoreKit 2: lắng nghe Transaction.updates từ lúc app khởi động

Apple khuyến nghị tạo Task lắng nghe **Transaction.updates** ngay khi app launch. Những giao dịch ngoài luồng purchase trực tiếp, chờ phê duyệt, offer code, mua trên thiết bị khác hoặc giao dịch chưa finish có thể được phát qua asynchronous sequence này.

~~~swift
import Foundation
import StoreKit

protocol PurchaseBackend: Sendable {
    // Server xác thực JWS, owner account, environment, product,
    // rồi commit entitlement + purchase ledger theo idempotency.
    func verifyAndGrant(
        signedTransaction: String,
        storeTransactionID: UInt64
    ) async throws -> Bool
}

actor StoreKitPurchaseRecovery: VerifiedPurchaseGranter {
    private let backend: PurchaseBackend
    private var inFlight = Set<UInt64>()

    init(backend: PurchaseBackend) {
        self.backend = backend
    }

    func grantAndFinishIfDelivered(
        _ result: VerificationResult<Transaction>
    ) async -> Bool {
        guard case .verified(let transaction) = result else {
            return false
        }
        // Hai nguồn updates/unfinished có thể thấy cùng transaction.
        guard inFlight.insert(transaction.id).inserted else {
            return false
        }
        defer { inFlight.remove(transaction.id) }

        do {
            let grantPersisted = try await backend.verifyAndGrant(
                signedTransaction: result.jwsRepresentation,
                storeTransactionID: transaction.id
            )
            guard grantPersisted else { return false }
            // Chỉ gọi khi server đã xác nhận giao quyền bền vững.
            await transaction.finish()
            return true
        } catch {
            // Network/server error: giữ chưa finish, retry khi có dịp.
            return false
        }
    }
}
~~~

**Điều kiện ví dụ:** backend là protocol do app cung cấp; **true phải có nghĩa entitlement đã thực sự COMMIT/available**, không chỉ “HTTP request đã gửi”. Actor chặn hai lần xử lý cùng transaction trên một process, nhưng **không thay backend unique ledger giữa nhiều thiết bị/process**. Hàm trả false cho một lần xử lý đang in-flight là “chờ lượt khác”, không phải purchase rejected.

### 17.1. Task lắng nghe và xử lý unfinished

~~~swift
import StoreKit

final class StoreKitListenerOwner {
    private var updatesTask: Task<Void, Never>?
    private var unfinishedTask: Task<Void, Never>?
    private let recovery: StoreKitPurchaseRecovery

    init(recovery: StoreKitPurchaseRecovery) {
        self.recovery = recovery
    }

    func start() {
        guard updatesTask == nil else { return }
        updatesTask = Task { [recovery] in
            for await verification in Transaction.updates {
                _ = await recovery.grantAndFinishIfDelivered(
                    verification
                )
            }
        }
        unfinishedTask = Task { [recovery] in
            for await verification in Transaction.unfinished {
                _ = await recovery.grantAndFinishIfDelivered(
                    verification
                )
            }
        }
    }

    // Có thể gọi khi kết nối/backend phục hồi hoặc app foreground.
    func retryUnfinishedNow() async {
        for await verification in Transaction.unfinished {
            _ = await recovery.grantAndFinishIfDelivered(
                verification
            )
        }
    }

    func stop() {
        updatesTask?.cancel()
        unfinishedTask?.cancel()
        updatesTask = nil
        unfinishedTask = nil
    }
}
~~~

**Phải giữ listener owner sống đủ lâu** trong lifecycle ứng dụng (ví dụ app-scoped), không tạo trong một màn paywall rồi hủy khi UI biến mất. Apple ghi **updates nhận unfinished một lần lúc app khởi chạy**, còn **Transaction.unfinished** có thể duyệt bất cứ lúc nào. Hai đường nhận có thể trùng, nên backend vẫn phải idempotent.

Khi backend vẫn offline trong lần quét đầu, người dùng không cần kill/restart app để retry: điều phối **retryUnfinishedNow()** sau khi mạng/phiên backend hoạt động trở lại với backoff phù hợp. Không chạy polling liên tục và không giả StoreKit tự phát lại cùng unfinished trên mỗi lần network đổi; ứng dụng chủ động reconcile khi cần.

### 17.2. Không finish trong đường .unverified

Với VerificationResult.unverified, **không cấp quyền hoặc finish như giao dịch đã giao thành công**. Ghi trạng thái và xử lý theo StoreKit/Apple verification policy, điều tra nguyên nhân; tránh vòng lặp vô hạn, không tự tin nội dung unverified là đủ để server chấp nhận. Khi lỗi tạm có thể thử reconcile khi StoreKit trả thông tin xác minh hợp lệ.

### 17.3. Actor inFlight không sống qua process death

App bị kill sẽ mất Set inFlight. Điều đó **không nguy hiểm** nếu server unique ledger; transaction unfinished xuất hiện lại, backend trả **ALREADY_GRANTED** rồi client có thể finish. Chính **backend transactional idempotency** mới bảo vệ quyền, không phải Set trong RAM.

## 18. StoreKit 2: currentEntitlements và khôi phục khi cài lại

**Transaction.currentEntitlements** cung cấp các giao dịch thể hiện quyền hiện hành của StoreKit, gồm **non-consumable** và **active subscription**. Nó **không phải** nguồn lịch sử đầy đủ của **consumables đã finish**, và không tự chứng minh quyền account nội bộ khi người dùng đổi đăng nhập.

~~~swift
import StoreKit

func collectCurrentAppleEntitlements(
    onVerified: (VerificationResult<Transaction>) async -> Void
) async {
    for await result in Transaction.currentEntitlements {
        guard case .verified = result else {
            continue
        }
        // Gửi chứng cứ transaction đến backend để reconcile,
        // không cấp Pro bằng một Boolean không có owner.
        await onVerified(result)
    }
}
~~~

**Điều quan trọng:** gọi currentEntitlements khi app launch/foreground hoặc vào màn quyền để reconciliation, nhưng **không gọi finish() bừa với mọi currentEntitlements**; transaction có thể đã được finish. Dùng **Transaction.unfinished** để giải quyết nghĩa vụ chưa hoàn tất, và **currentEntitlements** để đối chiếu quyền đang sở hữu với backend/UI.

### 18.1. AppStore.sync() chỉ khi người dùng yêu cầu

Theo [Apple AppStore.sync()](https://developer.apple.com/documentation/storekit/appstore/sync%28%29), phương thức này có thể yêu cầu người dùng **xác thực App Store**. Apple khuyến nghị gọi **chỉ khi user chủ động bấm Restore Purchases**, không tự gọi mỗi app launch:

~~~swift
import StoreKit

func restorePurchasesOnUserRequest() async throws {
    try await AppStore.sync()
    // Sau sync: chạy lại đối chiếu currentEntitlements
    // và server entitlement, kiểm owner account hiện hành.
}
~~~

**Không bắt user bấm Restore để app có quyền đã mua sau reinstall**: StoreKit 2 tự cung cấp transaction data khi app khởi chạy theo điều kiện hệ thống. Nút Restore là phương án hỗ trợ nếu người dùng thấy dữ liệu chưa đồng bộ.

### 18.2. Unfinished và currentEntitlements không phải hai khoản phí

Một transaction có thể xuất hiện ở **updates**, **unfinished** và **currentEntitlements** trong các thời điểm khác nhau. Đây là các **nguồn phát hiện cùng một identity**, không phải ba giao dịch độc lập. Unique ledger theo Apple transaction ID ngăn triple-grant.

### 18.3. Consumable đã finish

Apple lưu ý **finished consumables không nằm trong currentEntitlements**. Nếu bán 100 credits, backend phải lưu **ledger/delivery** trước finish; không hy vọng reinstall xong currentEntitlements sẽ trả lại mọi credit đã tiêu thụ. Recovery case cho consumable phải dựa vào **đã ghi credit bền vững** và đúng API transaction history/entitlement của sản phẩm.

## 19. App Store server verification, notification và subscription lifecycle

Khi nhận **VerificationResult.jwsRepresentation**, backend có thể dùng **App Store Server Library** xác minh **chữ ký JWS**, environment, bundleId, productId, transactionId, originalTransactionId, expiry/revocation và appAccountToken theo policy. Không chỉ decode Base64 payload mà không kiểm signature. Server có thể dùng **App Store Server API** để truy vấn trạng thái/history khi cần.

### 19.1. Server notification V2 giúp khôi phục khi app offline

**App Store Server Notifications V2** gửi **signedPayload** và các trường transaction/renewal có ký; server cần xác minh, phân loại subtype, kiểm timeline/revocation rồi đối soát entitlement. Notification có thể **lặp, đến muộn hoặc bị mất**; lưu notification ID cho dedupe, dùng API history/status để reconcile khi cần.

~~~mermaid
sequenceDiagram
    participant App as iOS app
    participant Store as App Store
    participant API as Backend
    participant DB as Entitlement DB
    App->>Store: product.purchase()
    Store-->>App: Verified transaction A1
    App-xAPI: POST JWS fails due to network
    Note over App: App terminated before grant/finish
    Store-->>API: Signed server notification V2
    API->>API: Verify JWS and account binding
    API->>DB: Atomic ledger + grant PRO
    Note over DB: Durable PRO_ACTIVE
    App->>Store: On relaunch, unfinished/updates
    Store-->>App: Same verified transaction A1
    App->>API: POST same signed transaction
    API-->>App: ALREADY_GRANTED + entitlement
    App->>Store: transaction.finish()
~~~

### 19.2. Canceled subscription chưa chắc đã mất quyền

Người dùng hủy **tự gia hạn** có thể vẫn được dùng Pro tới hết kỳ đã trả. **Revoked/refunded** có thể cần cắt quyền sớm. **Billing retry/grace** cần policy theo store. Không tự set PRO_INACTIVE khi nhận mọi notification chứa chữ CANCELLED; kiểm **expirationDate, revocationDate và subscription status** hợp lệ.

### 19.3. Renewals có nhiều transaction IDs

Apple **originalTransactionId** giúp nối các lần gia hạn trong một subscription chain; từng renewal có transactionId riêng. Dedupe event theo transactionId, rồi tính **effective entitlements theo chain/period**; không cho một chain mở Pro song song cho hai account nếu chính sách không cho. Nếu một refund cho kỳ cũ tới sau renewal mới, không tự xóa toàn bộ quyền nếu còn nguồn đang hợp lệ.

## 20. Khác biệt quan trọng giữa Play ACK và StoreKit finish

| Thuộc tính | Google Play Billing | StoreKit 2 |
|---|---|---|
| Bằng chứng chính trên client | **Purchase.purchaseToken** và state | **VerificationResult<Transaction>**, signed JWS |
| Khôi phục khi app chạy lại | **queryPurchasesAsync** sau connect/resume | **Transaction.updates, unfinished**, currentEntitlements |
| Xác minh server | Play Developer API | Verify signed JWS/App Store Server API |
| Hoàn tất store sau grant | **Acknowledge** subscription/non-consumable; **consume** consumable | **Transaction.finish()** |
| Deadline chung | Play ACK trong khoảng **3 ngày sau PURCHASED** (test có khác) | **Không áp đặt mốc 3 ngày Play lên Apple** |
| Server có thể finalization khi client chết? | Có thể **server acknowledge/consume** | StoreKit 2 **transaction.finish() là client workflow**; server có thể ghi grant và client finish khi chạy lại |
| Pending | PENDING không grant/ack | .pending không grant/finish |
| Manual restore | Query purchases và backend reconciliation, không trả tiền lại | **AppStore.sync()** khi user chủ động Restore |
| Finalized ≠ forever active | Renewals/refunds/expiry phải xử lý | Renewals/refunds/expiry phải xử lý |

**Không gộp APIs thành một hàm chung chỉ đổi tên.** Abstraction đa nền tảng nên định nghĩa **verified purchase → durable grant → provider-specific finalization**, trong khi Android và iOS adapter chịu trách nhiệm khôi phục và lifecycle của store tương ứng.

## 21. Ma trận crash: đặt lỗi chính xác ở từng ranh giới

Mỗi dòng **là một ca độc lập**, reset về USER-A, không có Pro, không có ledger trước khi thử. Với fixture subscription, số **grant mới kỳ vọng tối đa là 1**.

| Điểm ngắt | Store | Backend ledger/grant khi dừng | Khôi phục | Kết quả |
|---|---|---|---|---|
| **C0:** Trước khi checkout được duyệt | Chưa PURCHASED | 0/0 | Không báo đã mua; nếu PENDING thì chờ store | Không Pro cho tới store completed. |
| **C1:** Sau PURCHASED, trước callback | PURCHASED | 0/0 | Android query/RTDN; Apple updates/unfinished | Grant mới 1 khi verify. |
| **C2:** Callback nhận, trước ghi local inbox | PURCHASED | 0/0 | Không cần callback cũ, scan store/server | Grant mới 1. |
| **C3:** Local inbox đã ghi, trước POST backend | PURCHASED | 0/0 | Retry durable inbox và store scan | Grant mới 1. |
| **C4:** Backend verify xong, trước DB BEGIN | PURCHASED | 0/0 | Verify lại hoặc reconcile state mới | Grant mới 1 nếu vẫn valid. |
| **C5:** Đang DB transaction, trước COMMIT | PURCHASED | **rollback về 0/0** | Retry same store key | Grant mới 1. |
| **C6:** DB COMMIT, HTTP response chưa về | PURCHASED | **1/1** | Retry same identity → ALREADY_GRANTED | Grant mới **0 ở lượt 2**, total=1. |
| **C7:** Đã grant, chưa ACK/finish store | PURCHASED | **1/1** | Google outbox ACK; Apple unfinished finish | Total grants=1. |
| **C8:** Store ACK/finish thành công, trước local UI update | ACKED/FINISHED | **1/1** | GET backend entitlement | PRO_ACTIVE, không grant thêm. |
| **C9:** App đã hiển thị Pro nhưng bị kill | ACKED/FINISHED | **1/1** | Reopen, load backend state | PRO_ACTIVE, không cần checkout mới. |
| **C10:** Store trả revoked/refunded sau thời gian | REVOKED | Ledger vẫn 1 | Server-to-server reconciliation | Có thể PRO_INACTIVE; không tái grant từ replay cũ. |

### 21.1. Điều kiện đúng quan trọng nhất

Một lần **C6/C7** xảy ra không được khiến lần xử lý thứ hai tạo thêm grant. Với C5, không có tình huống hợp lệ **ledger báo GRANTED nhưng entitlement projection chưa có** nếu cả hai ghi trong cùng transaction; nếu gặp do dữ liệu cũ hoặc migration lỗi, vào **NEEDS_REVIEW** thay vì tự cộng lại.

### 21.2. Không dùng một cú kill để đại diện mọi điểm

App bị kill **trước** và **sau** COMMIT có các expected snapshots khác nhau. Test phải xác định **fault injection boundary**, chứ không chỉ chạy purchase rồi force-stop ngẫu nhiên, sau đó nhìn UI có Pro hay không.

## 22. Kế hoạch fault injection xác định

Các hook test nằm ở tầng domain/persistence:

~~~text
onStorePurchaseObserved
afterDurableLocalStaging
beforeBackendVerification
afterBackendVerification
insideDatabaseTransactionBeforeCommit
afterDatabaseCommitBeforeHttpResponse
beforeStoreFinalization
afterStoreFinalizationBeforeUi
onAppRelaunch
onServerNotification
~~~

**Hook chỉ để test**; không đưa API làm crash vào release build. Khi thử **insideDatabaseTransactionBeforeCommit**, giả exception/power failure để DB rollback thực, không gọi rollback thủ công sau khi COMMIT. Khi thử **afterDatabaseCommitBeforeHttpResponse**, kill simulated response chứ **không đảo ngược dữ liệu đã commit**.

### 22.1. Ba loại test cần tách

| Tầng | Có thể mô phỏng gì? | Không chứng minh gì? |
|---|---|---|
| **Unit fake** | Dedupe, owner guard, state machine, callback order | Không chứng minh file DB sống qua process death. |
| **Integration file-backed DB** | Atomicity, uniqueness, reopen, outbox durability | Không chứng minh Google/Apple thực giao callback. |
| **Store sandbox/device** | Purchase flows, pending approval, restart, renew/refund | Không tự chứng minh backend ledger chống race nếu không assert. |

### 22.2. Bốn biến đầu ra bắt buộc

Mỗi test phải ghi **store status**, **server purchase ledger count**, **entitlement status/number of new grants** và **store finalization status**. UI chỉ là một phép quan sát bổ sung. Nếu UI hiện Pro nhưng ledger chưa ghi và store đã finish, test phải coi là **FAIL**.

## 23. Kotlin: fake backend có kiểm tra unique, owner và trạng thái

Tạo dữ liệu đã được một **FakeStoreVerifier** xác minh; không dùng dữ liệu từ client làm VerifiedEvidence thật. Dưới đây là một kho giả **trong RAM cho unit test**, không thay transaction của PostgreSQL/SQLite:

~~~kotlin
data class VerifiedEvidence(
    val storeKey: String,
    val provider: String,
    val environment: String,
    val productId: String,
    val ownerId: String,
    val canonicalHash: String,
    val storePurchased: Boolean,
    val revoked: Boolean = false
)

data class LedgerRecord(
    val key: String,
    val owner: String,
    val product: String,
    val canonicalHash: String,
    val finalizePending: Boolean
)

enum class GrantDecision {
    GRANTED_NEW,
    ALREADY_GRANTED,
    PAYMENT_PENDING,
    REVOKED,
    OWNER_OR_PAYLOAD_CONFLICT
}

enum class CrashPoint {
    NONE,
    BEFORE_COMMIT,
    AFTER_COMMIT
}

class InjectedCrash : RuntimeException("SIMULATED_CRASH")

class FakePurchaseLedger {
    private val ledger = mutableMapOf<String, LedgerRecord>()
    private val activeSources = mutableSetOf<String>()
    private val revokedKeys = mutableSetOf<String>()
    var newGrants: Int = 0
        private set

    private fun id(e: VerifiedEvidence): String =
        listOf(e.provider, e.environment, e.storeKey)
            .joinToString("|")

    @Synchronized
    fun grant(
        e: VerifiedEvidence,
        crashAt: CrashPoint = CrashPoint.NONE
    ): GrantDecision {
        val key = id(e)
        val previous = ledger[key]
        if (e.revoked) {
            if (previous != null) {
                // Chỉ giả lập bằng chứng revocation đã xác minh.
                revokedKeys.add(key)
                activeSources.remove(key)
            }
            return GrantDecision.REVOKED
        }
        // Bằng chứng PURCHASED cũ không hồi sinh một key đã revoke.
        if (key in revokedKeys) {
            return GrantDecision.REVOKED
        }
        if (previous != null) {
            if (previous.owner != e.ownerId ||
                previous.product != e.productId ||
                previous.canonicalHash != e.canonicalHash) {
                return GrantDecision.OWNER_OR_PAYLOAD_CONFLICT
            }
            return GrantDecision.ALREADY_GRANTED
        }
        if (!e.storePurchased) {
            return GrantDecision.PAYMENT_PENDING
        }
        require(e.productId == "fieldnotes_pro_monthly")
        require(e.ownerId.isNotBlank())

        // Fake: đề xuất dữ liệu trước COMMIT.
        val proposed = LedgerRecord(
            key, e.ownerId, e.productId,
            e.canonicalHash, finalizePending = true
        )
        if (crashAt == CrashPoint.BEFORE_COMMIT) {
            throw InjectedCrash()
        }

        // Fake atomic update dưới cùng synchronized lock.
        ledger[key] = proposed
        activeSources.add(key)
        newGrants += 1
        if (crashAt == CrashPoint.AFTER_COMMIT) {
            throw InjectedCrash()
        }
        return GrantDecision.GRANTED_NEW
    }

    @Synchronized
    fun markFinalized(e: VerifiedEvidence) {
        val key = id(e)
        val row = requireNotNull(ledger[key])
        check(row.owner == e.ownerId)
        ledger[key] = row.copy(finalizePending = false)
    }

    @Synchronized
    fun ledgerCount(): Int = ledger.size

    @Synchronized
    fun hasProSource(e: VerifiedEvidence): Boolean =
        id(e) in activeSources

    @Synchronized
    fun needsFinalization(e: VerifiedEvidence): Boolean =
        ledger[id(e)]?.finalizePending ?: false
}
~~~

**Lưu ý giới hạn của fake:** tham số storePurchased/revoked/canonicalHash do **test harness** cung cấp, không phải bằng chứng store được server xác minh thực. Synchronized chỉ bảo vệ một process, không tạo transaction ACID trên đĩa và không bảo đảm nhiều server instances. Một backend thật phải **verify signed JWS hoặc gọi Play API, kiểm owner, unique constraint + DB transaction + outbox**. Fake chỉ cho một key bị revoked ngừng active và không được grant lại từ evidence cũ; production phải dùng store-verified temporal ordering, subscription chain, refund/renewal, và tính lại entitlement từ tất cả nguồn hợp lệ. **newGrants=1** ở đây là một lần ghi entitlement-source cho fixture đơn, không phải số lần user có thể mua trong tương lai.

### 23.1. Hai phạm vi duy nhất

**Idempotency key** của fake là **provider|environment|storeKey**, để giả lập identity purchase. Trong sản phẩm thật, cần thêm app/project context theo schema và xét store-specific uniqueness. Nếu e.ownerId của cùng token đổi A→B, trả conflict; không im lặng chuyển quyền.

Trong fake, **canonicalHash=HASH-PLAY-A-001** là hash giả định của **các thuộc tính immutable đã verified** cho sự kiện mua, **không phải** hash raw purchaseToken, raw Apple JWS hay expiry mutable. Khi sản phẩm thật nhận renewal/refund, nên cập nhật **event lifecycle state có version** chứ không truyền một canonicalHash khác vào hàm grant của giao dịch đầu rồi đánh dấu conflict sai.

### 23.2. Không đặt finalization trước grant

Fake chỉ tạo LedgerRecord với finalizePending=true **trong cùng cập nhật giả nguyên tử với grant**. Sau COMMIT, bước riêng **markFinalized** mới báo đã được store xác nhận. Test nếu force crash trước COMMIT phải không có cả ledger lẫn finalization; nếu crash sau COMMIT phải có ledger và pending finalization.

## 24. JUnit: mất mạng sau purchase và crash trước COMMIT

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

fun playFixture() = VerifiedEvidence(
    storeKey = "PLAY-TOK-A-001",
    provider = "GOOGLE_PLAY",
    environment = "PLAY_TEST",
    productId = "fieldnotes_pro_monthly",
    ownerId = "USER-A",
    canonicalHash = "HASH-PLAY-A-001",
    storePurchased = true
)

class PurchaseRecoveryUnitTest {
    @Test
    fun noEntitlementBeforeCommitThenResumeOnce() {
        val db = FakePurchaseLedger()
        val purchase = playFixture()
        try {
            db.grant(purchase, CrashPoint.BEFORE_COMMIT)
            throw AssertionError("Expected simulated crash")
        } catch (_: InjectedCrash) {
            // Chưa có durable effect trong fake.
        }
        assertEquals(0, db.ledgerCount())
        assertEquals(0, db.newGrants)
        assertFalse(db.hasProSource(purchase))

        assertEquals(
            GrantDecision.GRANTED_NEW,
            db.grant(purchase)
        )
        assertEquals(1, db.ledgerCount())
        assertEquals(1, db.newGrants)
        assertTrue(db.hasProSource(purchase))

        assertEquals(
            GrantDecision.ALREADY_GRANTED,
            db.grant(purchase)
        )
        assertEquals(1, db.newGrants)
    }
}
~~~

### 24.1. Vì sao không cần gọi launchBillingFlow lần thứ hai?

Trong test giả lập, **storePurchased=true** đã đại diện một purchase được Play xác minh, còn backend chưa commit. Lần phục hồi chỉ **lặp grant với cùng identity**, không tạo checkout mới. Trên Android thực, phát hiện lại từ **queryPurchasesAsync/RTDN**; trên iOS từ **unfinished/updates**.

### 24.2. Không gọi mã fake này là test Google Play thành công

Đây chỉ là test **idempotency của entitlement store**. Để kiểm chữ ký, purchase state, store account và acknowledgment thực, cần **integration với Play API** và license tester riêng. Điều này đặc biệt quan trọng với thanh toán vì một fake có storePurchased=true **không có tính bảo mật**.

## 25. JUnit: crash sau backend COMMIT, response mất

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class LostAckRecoveryTest {
    @Test
    fun commitSurvivesLostHttpResponse() {
        val db = FakePurchaseLedger()
        val purchase = playFixture()
        try {
            db.grant(purchase, CrashPoint.AFTER_COMMIT)
            throw AssertionError("Expected lost response")
        } catch (_: InjectedCrash) {
            // HTTP response bị mất nhưng cập nhật store đã xảy ra.
        }

        assertEquals(1, db.ledgerCount())
        assertEquals(1, db.newGrants)
        assertTrue(db.needsFinalization(purchase))

        val retry = db.grant(purchase)
        assertEquals(GrantDecision.ALREADY_GRANTED, retry)
        assertEquals(1, db.newGrants)

        // Mô phỏng Google đã ACK / Apple đã finish thật,
        // rồi mới phản ánh trạng thái outbox đã xử lý.
        db.markFinalized(purchase)
        assertTrue(db.hasProSource(purchase))
        assertEquals(1, db.ledgerCount())
        assertEquals(1, db.newGrants)
    }
}
~~~

**Điểm chốt:** sau server COMMIT, quyền đã tồn tại dù app không nhận HTTP 200. Lần retry phải trả một kết quả idempotent, **không chạy thêm một insert grant mới**. Trong sản phẩm thật, outbox finalization gọi store theo API thích hợp và ghi trạng thái sau khi **store xác nhận**, không tự gọi markFinalized như một tín hiệu giả ngoài test.

### 25.1. Test âm: bỏ unique-key check

Nếu sửa fake/DAO thành **mỗi lần nhận token đều tăng newGrants**, sau 2 lần xử lý cùng PLAY-TOK-A-001 giá trị sai là **2** (expected **1**). Đây là negative control: bộ test phải trượt khi cơ chế dedupe bị gỡ, tránh test chỉ xác nhận hàm không crash.

## 26. JUnit: Pending, xung đột owner và payload

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test

class PurchaseEdgeCaseTest {
    @Test
    fun pendingCannotGrantOrFinalize() {
        val db = FakePurchaseLedger()
        val pending = playFixture().copy(storePurchased = false)
        assertEquals(
            GrantDecision.PAYMENT_PENDING, db.grant(pending)
        )
        assertEquals(0, db.ledgerCount())
        assertEquals(0, db.newGrants)
        assertFalse(db.needsFinalization(pending))

        // Khi store xác nhận PURCHASED (cùng token), xử lý được.
        val purchased = pending.copy(storePurchased = true)
        assertEquals(
            GrantDecision.GRANTED_NEW, db.grant(purchased)
        )
        assertEquals(1, db.newGrants)
    }

    @Test
    fun samePurchaseCannotMoveSilentlyFromAtoB() {
        val db = FakePurchaseLedger()
        val a = playFixture()
        db.grant(a)
        val b = a.copy(ownerId = "USER-B")
        assertEquals(
            GrantDecision.OWNER_OR_PAYLOAD_CONFLICT,
            db.grant(b)
        )
        assertEquals(1, db.newGrants)
    }

    @Test
    fun conflictingEvidenceIsNotDuplicateSafe() {
        val db = FakePurchaseLedger()
        val a = playFixture()
        db.grant(a)
        val changed = a.copy(canonicalHash = "HASH-DIFFERENT")
        assertEquals(
            GrantDecision.OWNER_OR_PAYLOAD_CONFLICT,
            db.grant(changed)
        )
        assertEquals(1, db.newGrants)
    }

    @Test
    fun oldPurchaseReplayDoesNotRegrantAfterRevocation() {
        val db = FakePurchaseLedger()
        val a = playFixture()
        assertEquals(GrantDecision.GRANTED_NEW, db.grant(a))
        assertEquals(
            GrantDecision.REVOKED,
            db.grant(a.copy(revoked = true))
        )
        assertFalse(db.hasProSource(a))
        assertEquals(GrantDecision.REVOKED, db.grant(a))
        assertEquals(1, db.newGrants)
    }
}
~~~

### 26.1. Test pending approval trong thực tế

Trên Play, dùng **license testers** và **Slow test card, approves/declines after a few minutes** để thử khi app chưa chạy. Trước khi payment chuyển PURCHASED, không có Pro/ACK; sau approve, backend phải verify và grant một lần. Nếu pending bị decline/cancel, không grant và không chuyển thành “purchase failed vì mất mạng” khi user mở lại.

### 26.2. Trạng thái pending StoreKit

StoreKit 2 **.pending** có thể là **Ask to Buy** hoặc quy trình xác nhận của cửa hàng; không có verified transaction thành công để finish ngay. Khi được duyệt và Apple phát verified transaction qua updates/unfinished, app mới gửi backend verify/grant và finish. Không tự nâng PENDING thành PRO_ACTIVE bằng một timer giả.

## 27. Khôi phục ở phía server khi thiết bị không quay lại

### 27.1. Google Play RTDN và Developer API

Google Play gửi **Real-time Developer Notifications (RTDN)** qua Cloud Pub/Sub, cho server biết có biến động purchase/subscription. **RTDN chỉ là tín hiệu**, không chứa đầy đủ thông tin mua hàng; server phải **query Google Play Developer API** bằng purchaseToken và kiểm trạng thái thực.

~~~text
Google Play purchase completed
  -> Pub/Sub RTDN arrives at backend
  -> validate message/app, extract purchaseToken
  -> Google Developer API verify current state
  -> bind to verified USER-A / quarantined if unclear
  -> atomic ledger + entitlement + ACK outbox
  -> acknowledge on server independently of app
~~~

**RTDN có thể lặp, đảo thứ tự hoặc đến trễ**. Không tự cấp Pro chỉ từ một Pub/Sub message khai báo PURCHASED, và không revoke chỉ vì một notification CANCELED cũ đến sau renewal mới. Cần query current purchase/subscription state và lưu event ID/ordering policy.

### 27.2. Apple App Store Notifications V2

Apple gửi **signedPayload JWS** có thể chứa signed transaction/renewal information. Server cần **verify chữ ký và environment/bundle/product**, ghi event idempotent và cập nhật entitlement theo state hợp lệ. Server-to-server notification có thể grant cho USER-A khi app đã chết; sau khi app mở lại, **GET entitlement** cho thấy Pro, và nếu transaction StoreKit còn unfinished thì client finish sau khi server xác nhận grant.

### 27.3. Không coi webhook là exactly once

Các webhook/Pub/Sub có thể được gửi lại vì **timeout phản hồi hoặc retry policy**. Một event từng xử lý thành công mà vẫn tới lần hai phải trả kết quả idempotent; không tăng grantCount. Kết nối **notification ID dedupe** và **purchase identity ledger**: notification ID ngăn xử lý lại cùng message, purchase identity bảo vệ khi cùng giao dịch được phát qua **nhiều notification/message IDs**.

### 27.4. App offline lâu hơn hạn acknowledge Google

Nếu chỉ app có thể acknowledge và user không mở lại, Google có thể auto refund. **Server-side verification + ack outbox** là chiến lược quan trọng với hệ thống cấp quyền trên backend. Khi owner chưa được xác định, không được ack bừa mua chưa được giao; cần **reconciliation/support path** trước deadline và telemetry báo nguy cơ, không xóa lặng im một purchase hợp lệ.

## 28. Client retry queue và thông điệp phục hồi

Một bản ghi client **PendingPurchaseEvidence** nên có:

~~~json
{
  "provider": "GOOGLE_PLAY",
  "productId": "fieldnotes_pro_monthly",
  "opaquePurchaseKey": "PLAY-TOK-A-001",
  "originUserId": "USER-A",
  "originSessionGeneration": 1,
  "localState": "VERIFY_WAIT",
  "firstSeenAt": "2026-12-10T09:01:05Z",
  "attemptCount": 0
}
~~~

Đây là **dữ liệu giả, không chứa token thật**. Client thực cần lưu chứng cứ store nhạy cảm trong vùng dữ liệu ứng dụng **được bảo vệ**, hạn chế backup/telemetry; với token thật, không ghi nguyên token vào JSON log. Dùng DB có transaction và khóa duy nhất provider+purchase identity để callback trùng không thêm hai jobs. Nếu app bị kill **trước khi kịp stage**, **scan store/reconciliation** là đường cứu thứ hai.

### 28.1. Retry policy

| Lỗi | Có retry không? | Điều kiện |
|---|---|---|
| App → backend timeout/mạng mất | **Có** | Same evidence, same origin account, backoff. |
| Backend → store timeout/5xx | **Có** | Không mark invalid; retry hoặc server job. |
| Backend COMMIT nhưng response lost | **Có** | Trả ALREADY_GRANTED qua unique ledger. |
| Finalization store timeout | **Có** | Chỉ khi grant đã commit; kiểm trạng thái store. |
| PENDING | Chờ transition/store event | Không biến retry thành PURCHASED. |
| User canceled checkout | Không retry thanh toán tự động | Không suy giao dịch cũ thất bại. |
| Product/app ID mismatch chắc chắn | **Không retry vô hạn** | REJECTED/NEEDS_REVIEW, hỗ trợ người dùng. |
| Owner conflict A/B | **Không tự bind B** | Authentication/transfer flow rõ. |
| Store revoked/refunded | Không re-grant từ stale callback | Xử lý lifecycle, thông báo theo policy. |

### 28.2. Không retry mua hàng

**Retry backend verification** khác **retry Product.purchase()/launchBillingFlow**. App chỉ mở checkout mới khi người dùng chủ động yêu cầu và hệ thống đã kiểm không có giao dịch đang phục hồi. Một nút **Kiểm tra lại quyền mua** nên gọi **GET entitlement + store reconciliation**, không gọi checkout thêm lần nữa.

### 28.3. Khởi động lại worker nền không là cam kết thời gian

Android WorkManager có thể dùng để đẩy **pending evidence** lên backend khi có mạng; iOS BGTaskScheduler có thể hỗ trợ đồng bộ khi OS cho phép. Nhưng không hứa OS sẽ chạy ngay khi purchase hoàn thành hoặc ngay sau một khoảng retry. **Server notifications** và **app foreground reconciliation** phải bổ sung để giảm lệ thuộc scheduler.

## 29. Thuê bao, refund và cập nhật quyền không được nhầm là “cấp lần hai”

Các event khác nhau cần cách tính entitlement khác nhau:

| Event | Bản ghi mới | Effective Pro |
|---|---|---|
| Giao dịch mua đầu đã xác minh | Một purchase event/grant source | ACTIVE trong thời hạn hợp lệ. |
| Listener cùng giao dịch phát lại | Không thêm grant source | Giữ trạng thái. |
| Gia hạn subscription | Event/transaction mới hoặc cập nhật trạng thái token | Extend/refresh thời hạn và trạng thái. |
| User hủy auto-renew | Ghi trạng thái renewal/cancellation | Thường còn quyền tới expiry. |
| Payment grace period | Ghi state/timestamp | Có thể còn quyền theo store policy. |
| Account hold / suspended | Ghi state | Có thể tắt quyền cho tới khi restored. |
| Refund/revoke | Ghi revocation event/tombstone | Recompute effective source(s), có thể INACTIVE. |
| Replay purchase cũ sau revoke | Không tạo quyền mới | Giữ quyền đã revoke theo evidence mới hơn. |

### 29.1. Reducer phải nhìn trạng thái store có thẩm quyền

Không dùng một quy tắc **nhận notification nào sau cùng theo wall-clock của client thì ghi state đó**. Store server events có thể đảo thứ tự hoặc phát lại. Sau RTDN, Google khuyên query purchase current status; với Apple, verify signed transactions/renewal info và reconcile lịch sử/transaction chronology. Backend tính **effective access cho mỗi nguồn** rồi aggregate theo domain.

### 29.2. Linked Google purchase token

Khi subscription plan change/re-signup, Google có thể trả **linkedPurchaseToken**. Backend cần xử lý liên hệ và thu hồi quyền sai từ token cũ để **không tạo hai entitlement song song cho hai account**. Không chuyển owner tự động nếu token liên kết đang gắn với USER-A còn login USER-B; cần owner/reconciliation policy.

### 29.3. Grace không đồng nghĩa lỗi mạng của app

**Grace period** là một trạng thái billing/subscription do store quản lý, không phải “app không kết nối được backend nên tự cho Pro trong 3 ngày”. Thiết kế offline access grace (nếu có) phải ghi rõ quota/thời hạn/bằng chứng, không áp nhầm state của store.

## 30. Thử thiết bị thứ hai, cài lại và đổi account

| Ca | Hành động | Điều cần đúng |
|---|---|---|
| **Multi-device A** | A mua Pro trên phone; đăng nhập tablet A | Tablet đọc entitlement đã xác minh của A, không phải mua lại. |
| **Reinstall** | Gỡ app sau mua, cài lại, login A | Backend ledger không mất; app reconcile store và thấy Pro theo policy. |
| **Logout A → login B** | Cùng máy, store account vẫn có purchase của A | Không tự cấp Pro của A cho B. |
| **Apple Restore** | A bấm Restore Purchases | AppStore.sync() user-initiated, kiểm server account binding. |
| **Play ITEM_ALREADY_OWNED** | UI chưa có Pro nhưng Play báo đã sở hữu | Query/verify, không tự gọi checkout lặp. |
| **Apple consumable đã finish** | Gỡ/cài lại | Credits phải có ledger backend; currentEntitlements không cung cấp lịch sử consumables đã finish. |
| **Expired/refunded purchase** | Cài lại sau revoke | Không hồi sinh PRO_ACTIVE chỉ vì cache cũ còn Boolean true. |

### 30.1. Mất mạng trong cài lại

Nếu app mới chưa kết nối được server, không thể tự tuyên bố server đang có quyền mới chỉ từ **một marker local được restore**. Có thể hiển thị trạng thái **Đang xác minh** hoặc quyền offline có điều kiện đã được thiết kế rõ. Không tự trừ/cho thêm ngày thuê bao vì đồng hồ thiết bị đang sai.

### 30.2. Giao dịch mua ở store account khác

Trên máy dùng chung, một Apple ID/Google Play account có thể gắn với hai app accounts. Phải có chính sách **link, transfer, account recovery, support** được xác minh; không cung cấp cơ chế “đọc bất kỳ receipt trên máy và lấy Pro” cho tài khoản vừa đăng nhập.

## 31. Trải nghiệm người dùng trong lúc quyền đang được phục hồi

| Backend/client state | Thông điệp gợi ý | Action phù hợp |
|---|---|---|
| CHECKOUT_STARTED | “Đang chuyển sang cửa hàng để thanh toán.” | Không mở checkout khác cùng lúc. |
| STORE_PENDING | “Thanh toán đang chờ xác nhận từ cửa hàng.” | Xem trạng thái; không cấp quyền. |
| VERIFY_WAIT | “Giao dịch đã được cửa hàng ghi nhận; đang kiểm tra để mở khóa Pro.” | Thử kiểm tra lại, liên hệ hỗ trợ nếu lâu. |
| GRANTED_NOT_FINALIZED | “Pro đã được kích hoạt; đang hoàn tất xác nhận giao dịch.” | Sử dụng quyền đã commit, backend/StoreKit finalize. |
| FINALIZED + PRO_ACTIVE | “Pro đã sẵn sàng.” | Vào tính năng Pro. |
| ACCOUNT_CONFLICT | “Giao dịch có thể thuộc một tài khoản khác.” | Đăng nhập đúng tài khoản/khôi phục có xác minh. |
| REJECTED/REFUNDED | “Không thể xác nhận giao dịch/Quyền đã được điều chỉnh.” | Lý do phù hợp, không bắt trả tiền lại ngay. |
| NETWORK_UNKNOWN | “Chưa kết nối được để kiểm tra. Giao dịch sẽ được đối soát khi có mạng.” | Retry/backoff, vẫn có nút hỗ trợ. |

### 31.1. “Thanh toán thất bại” là thông điệp nguy hiểm khi chỉ có timeout

Trong tình huống chính, store đã PURCHASED nhưng app mất mạng trước grant; **không ghi payment failed**, không xóa pending evidence và không gọi checkout mới. Chỉ hiển thị thất bại khi store/provider xác nhận **purchase chưa hoàn tất, declined/cancelled hoặc invalid** với bằng chứng.

### 31.2. Không buộc user bấm Restore nếu hệ thống có thể tự phục hồi

Android query purchases và server notifications; StoreKit updates/unfinished/currentEntitlements giúp phát hiện lại mua thành công. Nút **Restore/Check purchase** là fallback để user chủ động đối soát, không thay cho lắng nghe và xử lý hồi phục tự động.

### 31.3. Quyền riêng tư và hỗ trợ

UI/support có thể hiển thị **mã yêu cầu hỗ trợ nội bộ** như CASE-42, provider và product không nhạy cảm. Không yêu cầu người dùng **gửi ảnh số thẻ, access token, purchaseToken hoặc JWS raw qua chat/email**. Nếu cần tra soát, support tra backend qua mã case và verified identity theo quy định.

## 32. Ma trận 60 ca nghiệm thu phục hồi mua hàng

**Mỗi ca là một fixture độc lập** nếu hàng không mô tả chuỗi sự kiện nội bộ. Mặc định dùng **USER-A, fieldnotes_pro_monthly**, entitlement ban đầu **NONE**, giao dịch fake **PLAY-TOK-A-001** hoặc **APPLE-TX-A-001** tùy provider; **không được tính hai provider làm cùng một đơn mua**. Với một giao dịch mua kỳ đầu hợp lệ, kỳ vọng **một new grant source**, dù callback/retry lặp.

| Mã | Đầu vào / điểm ngắt | Kết quả bắt buộc |
|---|---|---|
| **B01 — Initial** | Chưa mở checkout | 0 ledger, 0 grant, NONE. |
| **B02 — Checkout only** | User mới mở store sheet | Không grant/ack/finish. |
| **B03 — User canceled** | Cancel checkout trước PURCHASED | Không grant, không retry checkout tự động. |
| **B04 — Play PENDING** | Slow payment chưa approved | Không Pro, không acknowledge. |
| **B05 — Play PENDING cancelled** | Store hủy thanh toán chậm | Không grant, không gọi ack. |
| **B06 — Play PENDING → PURCHASED** | Store approve khi app đã chết | Query/RTDN phát hiện, grant 1, ack 1. |
| **B07 — Play callback lost** | Purchase thành công rồi process kill trước callback | Requery token, verify/grant 1. |
| **B08 — Play after callback** | Client nhận token nhưng chưa stage | Requery/RTDN cứu, grant 1. |
| **B09 — Play local inbox staged** | Crash trước POST backend | Retry same token, grant 1. |
| **B10 — Backend verification timeout** | Play API không phản hồi | VERIFY_WAIT, 0 grant cho tới verify. |
| **B11 — Before DB BEGIN** | Store verified nhưng chưa ghi DB | Restart reverify/commit 1. |
| **B12 — DB rollback** | Crash sau ledger insert, chưa COMMIT | Ledger/grant đều 0, retry thành 1. |
| **B13 — DB rollback after grant write** | Cập nhật grant chưa COMMIT | Không có state nửa vời. |
| **B14 — After DB COMMIT** | Response HTTP lost | Ledger1, grant1; retry ALREADY_GRANTED. |
| **B15 — Duplicate callback** | onPurchasesUpdated cùng token hai lần | New grant 1, not 2. |
| **B16 — Listener + query duplicate** | Cùng token từ hai nguồn client | New grant 1. |
| **B17 — Client + RTDN duplicate** | Backend xử lý cả hai | New grant 1, outbox không trùng. |
| **B18 — RTDN duplicate** | Pub/Sub gửi cùng message lại | Dedupe event/ledger, không grant thêm. |
| **B19 — Different RTDN same token** | Hai message IDs cho một token | Dedupe bằng token, không grant thêm. |
| **B20 — Grant before ACK** | Outbox ACK_PENDING sau DB COMMIT | Pro ACTIVE, store ACK còn pending, retry được. |
| **B21 — ACK timeout** | Google ack request gửi nhưng response mất | Recheck acknowledgment; không grant lần 2. |
| **B22 — Already acknowledged** | Play API báo đã acknowledged | Đánh dấu outbox done nếu hợp lệ, giữ ledger1. |
| **B23 — ACK deadline** | Play PURCHASED chưa ack gần hạn | Có alarm/server retry; không phụ thuộc user mở app. |
| **B24 — PENDING ack window** | PENDING kéo dài | Không đếm 3 ngày từ lúc bắt đầu PENDING. |
| **B25 — Play consumable** | Một purchase 100 credits hợp lệ | Credit +100 đúng một lần trước consume. |
| **B26 — Consumable replay** | Store callback token cũ sau consume | Không cộng lại 100 credits. |
| **B27 — Consume before grant negative** | Cố consume khi ledger chưa COMMIT | Test phải FAIL theo contract, không chấp nhận luồng. |
| **B28 — Play non-consumable** | Mua một lần, unconsumed | Acknowledge sau grant; không cho mua lặp sai. |
| **B29 — Play subscription renewal** | Store renew không tạo token mới | Cập nhật kỳ, không ack lại renewal không cần. |
| **B30 — Play plan change** | Có linkedPurchaseToken | Không giữ hai account/entitlements sai. |
| **B31 — StoreKit .pending** | Ask to Buy chưa duyệt | Không grant/finish. |
| **B32 — StoreKit .userCancelled** | User đóng sheet | Không grant, không tự mua lại. |
| **B33 — StoreKit .unverified** | VerificationResult unverified | Không cấp quyền theo client; xem xét server verification. |
| **B34 — StoreKit .verified** | Transaction được xác minh | Server grant 1 rồi finish. |
| **B35 — Apple crash before backend POST** | Verified nhưng mạng mất | Chờ; unfinished/updates xử lý lại. |
| **B36 — Apple crash after backend COMMIT** | Server grant1, response mất | Retry JWS → ALREADY_GRANTED; finish. |
| **B37 — Apple after finish** | App kill trước UI update | GET entitlement thấy Pro, không grant lại. |
| **B38 — Apple updates + unfinished** | Cùng transaction đến hai sequences | In-flight/client dedupe, backend grant 1. |
| **B39 — Apple currentEntitlements** | Reinstall, active subscription | Reconcile server owner/expiry; không finish mọi tx vô điều kiện. |
| **B40 — Apple consumable history** | Consumable đã finish | Backend ledger giữ delivery; không đợi currentEntitlements. |
| **B41 — Manual Restore** | User nhấn Restore Purchases | AppStore.sync() do user action, reconcile; không checkout mới. |
| **B42 — Auto sync negative** | App tự AppStore.sync() mỗi launch | Test UX chính sách FAIL, tránh prompt xác thực bất ngờ. |
| **B43 — Server V2 notification** | Apple server nhận signedPayload | Verify JWS/bundle/environment trước grant. |
| **B44 — V2 notification duplicate** | Cùng signed event gửi lại | Ledger/grant không tăng. |
| **B45 — Wrong bundle/product** | Evidence thuộc app hoặc product khác | REJECTED/NEEDS_REVIEW; không Pro. |
| **B46 — Wrong environment** | Sandbox proof gửi tới production config | Reject/config test; không grant nhầm. |
| **B47 — Same token different payload** | Identity cũ, canonical evidence không hợp | Conflict/reverify, không silently re-grant. |
| **B48 — Account A→B** | A mua, B login khi callback tới | Không gắn quyền A sang B. |
| **B49 — Late A response** | Backend response A tới sau login B | Client không ghi Pro A vào UI/cache B. |
| **B50 — Multi-device A** | A mua phone, mở tablet | Backend entitlement cho A, không checkout lại. |
| **B51 — Reinstall A** | App mới, cùng store account, A login | Store/backend reconcile, Pro vẫn đúng nếu active. |
| **B52 — Refund** | Store xác nhận hoàn tiền/voided | Revoke quyền theo policy; giữ ledger history. |
| **B53 — Replay after revoke** | Callback PURCHASED cũ đến sau refund | Không hồi sinh Pro. |
| **B54 — Subscription cancellation** | User tắt auto-renew nhưng chưa hết kỳ | Không revoke sớm nếu còn paid access. |
| **B55 — Grace period** | Store state grace | Quyền theo store policy, không nhầm offline retry grace. |
| **B56 — Account hold/suspended** | Play subscription suspended | Không grant access như active. |
| **B57 — Provider 503** | Play/Apple API tạm lỗi | Retry/backoff, không mark REJECTED. |
| **B58 — No account proof** | Purchase valid nhưng owner chưa rõ | Needs review/claim verified, không gán B gần nhất. |
| **B59 — Sensitive logging** | Purchase evidence đi qua API | Không log raw purchaseToken/JWS/auth, audit có scope. |
| **B60 — Cross-platform parity** | G1 Play và A1 Apple chạy **hai lần test riêng** | Mỗi nhánh one grant/one entitlement, finalization đúng platform. |

### 32.1. Acceptance set cần có trước phát hành

Ưu tiên **B01–B18, B20–B24, B31–B39, B43–B49, B51–B54, B57–B60**. Với payment, một test UI xanh mà backend grantCount tăng **2** phải FAIL; một test backend đúng mà Google không ACK đến hạn hoặc Apple đã finish trước khi grant cũng FAIL.

### 32.2. Bằng chứng cho từng case

~~~text
case_id
provider / environment
store_transaction_identity_fingerprint (not raw token)
origin_user_id (test fixture)
purchase_state_observed_at_store
server_ledger_count
new_grant_count
effective_entitlement
finalization_state
fault_injection_boundary
replay_result
~~~

### 32.3. Không gộp status “OK” ở nhiều hệ thống

**Play BillingResult.OK**, **StoreKit Verified**, **HTTP 200 backend** và **DB COMMIT** đại diện các điều kiện khác nhau. Test phải ghi store purchase verification, backend grant và finalization riêng; không đặt một Boolean success duy nhất cho cả quá trình.

## 33. 20 kịch bản Gherkin kiểm khôi phục

~~~gherkin
Feature: Khôi phục mua hàng giữa thanh toán và cấp quyền

  Scenario: Ban đầu chưa mua Pro
    Given USER-A chưa có giao dịch đã xác minh
    When app mở màn quyền Pro
    Then backend trả entitlement NONE
    And số purchase ledger và new grants đều bằng 0

  Scenario: Android mất callback sau khi store đã mua thành công
    Given Play xác nhận PLAY-TOK-A-001 ở PURCHASED
    And app bị kill trước khi nhận onPurchasesUpdated
    When app mở lại và queryPurchasesAsync trả cùng token
    Then backend xác minh Play và grant Pro đúng một lần
    And server acknowledge sau khi grant

  Scenario: Mạng ngắt trước khi server xác minh
    Given USER-A đã mua fieldnotes_pro_monthly
    And thiết bị mất mạng trước POST verify
    When ứng dụng bị kết thúc rồi mở lại có mạng
    Then app retry bằng chứng mua cũ
    And không tự mở checkout lần thứ hai
    And quyền Pro được cấp một lần sau xác minh

  Scenario: Crash trong DB transaction chưa COMMIT
    Given Play PURCHASED đã được server xác minh
    When backend ghi ledger và grant nhưng bị rollback trước COMMIT
    Then ledger và entitlement vẫn chưa có
    And lần retry có thể COMMIT cả hai nguyên tử

  Scenario: Server COMMIT rồi response bị mất
    Given server đã COMMIT ledger và Pro cho USER-A
    And HTTP 200 không đến app do mất mạng
    When app gửi lại cùng purchase token
    Then backend trả ALREADY_GRANTED
    And tổng new grants vẫn là 1

  Scenario: Hai callbacks cùng purchase token
    Given onPurchasesUpdated và queryPurchasesAsync cùng thấy PLAY-TOK-A-001
    When cả hai chuyển bằng chứng tới backend
    Then unique ledger chỉ nhận một transaction identity
    And USER-A chỉ được một grant mới

  Scenario: Google PENDING không cấp quyền
    Given Play trả PENDING cho một slow payment
    When app hoặc backend xem trạng thái
    Then Pro chưa được cấp
    And không acknowledge giao dịch pending

  Scenario: Pending được approve khi app không chạy
    Given Play purchase từng là PENDING
    When store chuyển giao dịch sang PURCHASED lúc app đã chết
    And server nhận RTDN hoặc app query lại sau khi mở
    Then backend verify trạng thái mới rồi grant đúng một lần
    And acknowledgement window tính từ PURCHASED

  Scenario: Pending bị declined
    Given Play payment chưa hoàn tất
    When store hủy pending purchase
    Then không có entitlement mới
    And UI không nói giao dịch đã được cấp quyền

  Scenario: Google ACK timeout sau grant
    Given backend đã COMMIT Pro và ACK outbox
    When Google acknowledge không trả response
    Then server retry theo state/backoff
    And không tạo grant thứ hai

  Scenario: Consumable đã consume không bị cộng lại
    Given USER-A có 0 credits và mua 100 credits hợp lệ
    When backend grant 100 credits rồi Play consume token
    And callback delivery cũ được phát lại
    Then credit từ cùng purchase chỉ được cộng 100 một lần

  Scenario: StoreKit verified transaction bị ngắt trước backend
    Given Apple đã xác minh APPLE-TX-A-001
    And app mất mạng trước khi backend grant
    When app relaunch và Transaction.unfinished trả transaction đó
    Then server verify signed JWS rồi grant Pro
    And app chỉ gọi finish sau khi server xác nhận quyền

  Scenario: StoreKit pending Ask to Buy
    Given Product.purchase trả pending
    When người giám hộ chưa approve
    Then app không grant hoặc finish
    And chờ StoreKit phát transaction hợp lệ khi approved

  Scenario: StoreKit updates và unfinished cùng thấy một transaction
    Given cùng APPLE-TX-A-001 xuất hiện ở hai sequences
    When cả hai đường gửi cùng JWS tới backend
    Then backend ledger chứa đúng một transaction event
    And entitlement Pro không nhân đôi

  Scenario: Apple restore được user chủ động chọn
    Given USER-A cài lại ứng dụng nhưng chưa thấy Pro
    When USER-A nhấn Restore Purchases
    Then ứng dụng có thể gọi AppStore.sync
    And đối soát currentEntitlements với backend account
    And không mở checkout mới

  Scenario: Server notification gửi trùng
    Given Google RTDN hoặc Apple signed V2 event đã được xử lý
    When provider gửi lại cùng hoặc một event mô tả cùng purchase
    Then purchase identity ledger chặn grant lặp
    And effective entitlement vẫn đúng

  Scenario: User B không lấy quyền mua của User A
    Given USER-A đã mua gói Pro trên máy dùng chung
    And USER-B đăng nhập sau khi A logout
    When app thấy lại purchase identity của A
    Then backend không gắn giao dịch A cho B tự động
    And yêu cầu account reconciliation khi cần

  Scenario: Refund không bị replay cũ hồi sinh
    Given backend đã revoke Pro sau refund được xác minh
    When callback PURCHASED cũ được phát lại
    Then replay không tạo grant mới
    And quyền giữ theo trạng thái store được xác minh gần nhất

  Scenario: Provider tạm không sẵn sàng không phải invalid
    Given server gọi Play hoặc Apple API để xác minh
    When provider trả timeout hoặc 503
    Then backend không đánh dấu giao dịch bị từ chối chắc chắn
    And hệ thống retry có giới hạn với cùng identity

  Scenario: Android và iOS cùng bảo đảm business invariant
    Given hai fixture độc lập Play G1 và Apple A1
    When mỗi fixture bị kill sau thanh toán và được chạy lại
    Then mỗi nhánh cấp đúng một quyền cho USER-A
    And Play ACK và StoreKit finish diễn ra sau grant
~~~

### 33.1. Không dùng sleep để tạo crash

Unit fake chèn hook **BEFORE_COMMIT/AFTER_COMMIT**; integration dùng transaction failpoint; network fake dùng **Deferred/CompletableDeferred** để giữ response. Store sandbox dùng phương tiện test chính thức để xác nhận lifecycle, nhưng không chờ một “thời điểm may mắn” để app chết đúng ranh giới.

### 33.2. Gherkin cũng phải assert điều không xảy ra

Không chỉ assert Pro ACTIVE. Cần xác nhận **newGrantCount=1**, không gửi **checkout thứ hai**, **no grant while PENDING**, **no ACK before grant**, **no cross-account entitlement** và **no re-grant after revoke**. Những assertion âm là lý do bài test phát hiện lỗi khôi phục thực.

## 34. Bài thực hành tổng hợp P1–P9

### 34.1. P1 — Dựng lại timeline giao dịch bị ngắt

**Nhánh G (Google Play) độc lập:** USER-A không có Pro; sản phẩm **fieldnotes_pro_monthly**; purchaseToken giả **PLAY-TOK-A-001**. Store xác nhận PURCHASED **09:01 UTC** ngày 10/12/2026. Mạng mất **09:01:07** trước POST verify; app bị kill **09:02**. App mở lại **09:08**, server COMMIT grant **09:08:05** và ACK Play **09:08:08**.

**Yêu cầu:** điền bảng với các mốc 09:00, 09:01, 09:01:07, 09:02, 09:08:05 và 09:08:08: **store state, ledger count, new grant count, effective Pro, acknowledged?**. Giải thích vì sao không thể nói thanh toán thất bại ở 09:02 và không nên gọi launchBillingFlow lần thứ hai lúc 09:08.

### 34.2. P2 — Hai điểm crash ở backend

**Hai ca độc lập**, cùng giả định store đã PURCHASED và server verification đã thành công cho PLAY-TOK-A-001:

- **P2-A:** process backend bị lỗi sau khi bắt đầu ghi ledger/grant nhưng **trước DB COMMIT**.
- **P2-B:** backend đã **COMMIT** ledger/grant, nhưng HTTP 200 bị mất trước khi client nhận.

**Yêu cầu:** chỉ rõ trạng thái ledger/grant sau crash và sau một retry cùng purchaseToken. Viết unit/integration test có **BEFORE_COMMIT** và **AFTER_COMMIT** fault injection. Chứng minh tổng grants của hai ca **riêng biệt** sau recover đều là **1**, nhưng P2-B ở lượt retry phải có **0 grants mới**.

### 34.3. P3 — Play PENDING được approve hoặc decline

**Hai nhánh tách biệt:**

- **P3-A:** Slow test payment bắt đầu **PENDING**. App bị kill; Play chuyển thành **PURCHASED** khi app không chạy.
- **P3-B:** Payment bắt đầu PENDING, cuối cùng **declined/cancelled**.

**Yêu cầu:** đưa ra expected Pro/ACK **trước** và **sau** chuyển state; mô tả cách client/backend phát hiện transition bằng **queryPurchasesAsync** hoặc **RTDN + Developer API**. Giải thích mốc bắt đầu hạn acknowledge **3 ngày** trên Play.

### 34.4. P4 — Apple verified transaction, app chết trước finish

**Nhánh A (Apple), độc lập với Google:** USER-A mua Pro. Apple trả transaction giả **APPLE-TX-A-001**, originalTransactionId **APPLE-ORIG-A-001**, verified; app mất mạng trước khi backend cấp Pro rồi bị kill.

**Yêu cầu:**

1. Khi app mở lại, sử dụng những StoreKit 2 sequences nào để phát hiện giao dịch?
2. Khi nào được gọi **transaction.finish()**?
3. Nếu server COMMIT rồi response mất, finish được phép sau điều kiện nào?
4. **Transaction.currentEntitlements** phục vụ mục đích nào?
5. Vì sao **AppStore.sync()** không được gọi tự động mỗi lần mở app?

**Nộp:** sơ đồ sequence client–App Store–backend–DB và XCTest cho chức năng grant/finalize adapter.

### 34.5. P5 — Consumable và credit không được nhân đôi

**Fixture riêng, không phải Pro subscription:** USER-A có **0 credits**. Mua consumable **fieldnotes_100_credits** một lần trên Google Play, store verified PURCHASED, key giả **CREDIT-TOK-001**, số lượng **1 đơn vị 100 credits**. Backend COMMIT tăng **+100** và ledger trước khi Play consume; app chết ngay sau COMMIT, lúc Play chưa consume.

**Yêu cầu:** khi callback phát lại và server consume sau đó, credit cuối và số grant events bao nhiêu? Nếu code sai consume trước khi ghi ledger và app bị kill, vì sao khó khôi phục từ queryPurchasesAsync? Trả lời vì sao không được biến một consumable đã mua thành quyền Pro theo tháng.

### 34.6. P6 — Subscription renewal, cancel, refund và owner

**Bốn ca độc lập:**

1. Giao dịch đầu đã grant Pro kỳ hiện tại, store phát **renewal hợp lệ cho kỳ tiếp theo**.
2. User **cancel auto-renew** nhưng vẫn đang ở trong kỳ đã trả.
3. Store xác nhận **refund/revocation** cho nguồn Pro hiện tại.
4. App nhận callback PURCHASED cũ sau khi refund đã được xử lý.

**Yêu cầu:** chọn effective entitlement và số new initial-grant sources; nêu vì sao **originalTransactionId** của Apple không thay được transactionId trong ledger renewal, và vì sao **linkedPurchaseToken** của Google có liên hệ đến chống quyền trùng trên account khác.

### 34.7. P7 — Đăng xuất A, đăng nhập B giữa hai callbacks

**Fixture độc lập:** Play đã có PLAY-TOK-A-001 xác minh được thuộc USER-A; app A bị kill trước grant. Cùng điện thoại, A logout rồi USER-B login. Khi B đang active, app query lại Play và thấy purchaseToken của A.

**Yêu cầu:**

1. Có được tự cấp Pro cho B không?
2. Nếu purchase còn chưa gắn owner chắc chắn, nên xử lý state gì?
3. Cần kiểm **originUserId/sessionGeneration**, obfuscatedAccountId hoặc appAccountToken như thế nào?
4. Khi response HTTP grant của A đến muộn, UI B phải làm gì?
5. Tạo fake test cố ý giữ response A rồi phát sau khi B login.

### 34.8. P8 — RTDN/Apple V2 và giao dịch được xử lý qua nhiều đường

**Hai nhánh độc lập:**

- **P8-G:** Android client phát PLAY-TOK-A-001 qua query; đồng thời server nhận **hai RTDN messages** cùng token, có message ID khác nhau.
- **P8-A:** iOS app nhận Apple transaction qua **updates** và **unfinished**; server cũng nhận signed App Store V2 event cùng transaction ID.

**Yêu cầu:** chỉ ra unique key dùng ở backend trong từng nhánh, ledger row count, new grant count và cách xác minh status. Tại sao chỉ dedupe bằng **notification message ID** hoặc **client callback ID** không đủ?

### 34.9. P9 — Lập kế hoạch kiểm thử end-to-end

Chọn ít nhất **15 ca trong B01–B60**, bắt buộc có **B04, B06, B07, B12, B14, B17, B20, B21, B25, B32, B35, B36, B43, B48 và B53**. Phân chia:

- **Unit:** state machine, ledger dedupe, owner conflict, fault injection.
- **Backend integration:** DB COMMIT/rollback, provider verification, ACK outbox, webhook duplicate.
- **Store sandbox/device:** Google license tester pending approve/decline, StoreKit 2 StoreKit Testing/Sandbox, restore và app force-stop/relaunch theo OS.

Mỗi case nộp **đầu vào, điểm crash, state store, ledger/grant count, finalization và UI**, kèm chứng cứ đo được. Không đưa raw purchaseToken/JWS/thông tin thanh toán thật vào biên bản.

### 34.10. Đầu ra thực hành bắt buộc

1. Một **state machine** có PENDING, VERIFY_WAIT, GRANTED_NOT_FINALIZED, FINALIZED và REVOKED.
2. Một schema **purchase ledger unique + entitlement source/projection + finalization outbox**.
3. Tối thiểu hai test **crash before/after COMMIT** và replay idempotent.
4. Một test **PENDING không grant/ack** rồi approve/decline.
5. Đường Android **queryPurchasesAsync** sau app relaunch.
6. Đường iOS **updates/unfinished + currentEntitlements**, finish sau grant.
7. Xử lý **USER-A → USER-B** và purchase owner conflict.
8. Một test **refund/revocation + stale replay**.
9. Bảng 15+ acceptance cases với expected outputs.

## 35. Đáp án P1–P9 và cách tự chấm

### 35.1. P1 — Timeline Google sau mất mạng

| Mốc UTC | Store | Ledger | New grants | Pro của A | Play ACK |
|---|---|---:|---:|---|---|
| **09:00** | Checkout | 0 | 0 | NONE | No |
| **09:01** | **PURCHASED** | 0 | 0 | NONE | No |
| **09:01:07** | PURCHASED | 0 | 0 | NONE/VERIFY_WAIT | No |
| **09:02** | PURCHASED | 0 | 0 | NONE/VERIFY_WAIT | No |
| **09:08:05** | PURCHASED | **1** | **1** | **PRO_ACTIVE** | Not yet |
| **09:08:08** | ACKNOWLEDGED | **1** | **1** | **PRO_ACTIVE** | **Yes** |

**Không gọi checkout lần nữa**; khi store đã PURCHASED, cần khôi phục từ **same purchaseToken** và backend verify. Số grants vẫn 1 dù có nhiều retries.

### 35.2. P2 — Rollback khác COMMIT rồi mất response

| Nhánh | Sau crash | Retry | Kết quả cuối |
|---|---|---|---|
| **P2-A trước COMMIT** | Ledger 0, grants 0 | Chạy lại verified grant, COMMIT 1 | Ledger1, newGrants1, Pro active. |
| **P2-B sau COMMIT** | Ledger1, grants1 | Dedupe trả ALREADY_GRANTED, **newGrants thêm 0** | Ledger1, newGrants1, Pro active. |

**Hai ca không cộng dồn** thành hai lượt thanh toán, và P2-B không được rollback server data chỉ vì HTTP ACK mất.

### 35.3. P3 — Pending có hai kết cục

- **P3-A:** trước approval **NONE, ACK=No**; sau Store **PURCHASED** → backend verify → **PRO_ACTIVE, grant1, ACK=Yes**.
- **P3-B:** trước và sau decline **NONE, grant0, ACK=No**; UI báo giao dịch chưa hoàn tất/đã hủy, không nói đã trừ tiền thành công nếu store không xác nhận.
- Hạn Play **3 ngày kể từ khi PURCHASED**, không phải khi bắt đầu PENDING; sandbox test có deadline/time scale riêng.

### 35.4. P4 — StoreKit recovery

Khi app mở lại: khởi tạo **Transaction.updates** sớm, duyệt **Transaction.unfinished**, đối chiếu **Transaction.currentEntitlements** và backend. Chỉ **transaction.finish() sau khi server xác minh JWS + commit entitlement/nhận ALREADY_GRANTED có căn cứ**. Nếu response mất, gửi lại cùng transactionID/JWS. **AppStore.sync()** có thể yêu cầu user xác thực nên **chỉ gọi khi người dùng chủ động Restore**, không dùng tự động mỗi launch.

### 35.5. P5 — Consumable +100 credits

Sau lần mua đầu **credits=100, ledger1, newGrantEvents1**. Retry callback/consume **credits vẫn 100**, không thành 200. Nếu consume trước COMMIT, token đã consume có thể không còn trong query owned purchases và dễ mất bằng chứng cấp 100 credits; phải **persist ledger+grant trước consume** và có lịch sử/backend recovery. Credits là consumable một lần, không phải thuê bao Pro.

### 35.6. P6 — Renewal và revocation

1. **Renewal:** có event/kỳ mới và entitlement được extend nếu store xác minh; không tạo một Pro song song cho tài khoản khác.
2. **Cancel auto-renew:** thông thường Pro vẫn active **tới expiry đã trả**, không revoke tức thì.
3. **Refund/revocation:** source có thể bị revoke, effective Pro cập nhật theo nguồn còn hợp lệ; giữ ledger lịch sử.
4. **Stale PURCHASED replay:** không hồi sinh source đã revoked, không tăng new grant count.

Apple **transactionId** định danh từng kỳ, **originalTransactionId** liên kết subscription chain. Google **linkedPurchaseToken** giúp nối chuyển plan/re-signup và ngăn giữ quyền cũ nhầm ở account khác. Không dùng “có renewal mới” như bằng chứng chủ sở hữu thay đổi.

### 35.7. P7 — Không chuyển quyền A sang B

**Không cấp Pro cho B.** Nếu account proof chưa rõ, cho giao dịch vào **NEEDS_ACCOUNT_RECONCILIATION**, yêu cầu xác thực account hoặc hỗ trợ. obfuscatedAccountId/appAccountToken là tín hiệu liên kết, **không thay session verification**. Response A đến khi B active bị bỏ ở UI theo **originUserId + sessionGeneration**, dù backend có thể đã cấp quyền hợp lệ cho A.

### 35.8. P8 — Nhiều nguồn giao cùng identity

| Nhánh | Unique key chính | Kết quả |
|---|---|---|
| **P8-G** | Google Play purchaseToken (+ provider/environment/app scope) | Ledger1, grant1, một ACK/outbox; RTDN/query lặp không nhân đôi. |
| **P8-A** | Apple transactionId (+ provider/environment/app scope) | Ledger1, grant1; updates/unfinished/V2 không nhân đôi, finish khi delivered. |

Notification message ID giúp dedupe **một message**, nhưng **một store transaction có thể xuất hiện qua nhiều message IDs/đường client**. Vì vậy phải dedupe theo **purchase identity**.

### 35.9. P9 — QA phân tầng

Ít nhất 15 ca bắt buộc ở mục 34.9, có bằng chứng từ từng tầng. **Unit test** có thể assert số grant; **backend integration** phải chứng minh DB rollback/unique trên file/process hoặc DB thật; **store sandbox** phải chứng minh callback/state/finalize trên thiết bị. Không ghi “đã test Apple StoreKit” nếu chỉ chạy fake Kotlin.

### 35.10. Rubric chấm thực hành gợi ý

| Trọng số | Tiêu chí | Dấu hiệu đạt |
|---:|---|---|
| **20%** | Crash recovery | C5 rollback, C6 retry idempotent, không checkout mới. |
| **20%** | Server integrity | Store verification + ledger/grant transaction + owner guard. |
| **15%** | Android Billing | PURCHASED/PENDING, queryPurchasesAsync, ack/consume đúng. |
| **15%** | iOS StoreKit 2 | updates/unfinished/currentEntitlements, finish sau delivered. |
| **10%** | Subscription lifecycle | Renewal/expiry/refund không re-grant stale. |
| **10%** | QA evidence | Store sandbox + backend + fake tách biệt, 15+ cases. |
| **10%** | UX và riêng tư | Không bắt mua lại khi timeout, account isolation, token an toàn. |

Rubric chỉ là **gợi ý của bài học**, không phải cấu hình chấm điểm chính thức của hệ thống.

## 36. Kiểm thử database thật, Play license tester và StoreKit Testing

### 36.1. Integration test file-backed/DB server

Một fake synchronized **không chứng minh crash-safety**. Cần các test chạy trên database có transaction thật, ví dụ PostgreSQL trong môi trường test hoặc SQLite file-backed nếu đó là tầng đang triển khai:

| Bước | Hành động | Chứng cứ cần assert |
|---|---|---|
| 1 | Reset schema test, USER-A chưa Pro | 0 ledger, 0 entitlement sources, 0 outbox. |
| 2 | Bắt đầu verified grant, inject exception trước COMMIT | Transaction rollback: cả ba bảng vẫn 0. |
| 3 | Gửi lại same store key | 1 ledger, 1 entitlement source, 1 finalization outbox. |
| 4 | Đóng DB connection/restart service | Mở lại vẫn thấy quyền và outbox. |
| 5 | Gửi lại same store key song song từ hai workers | Unique constraints/transaction chỉ có một grant. |
| 6 | Inject lỗi sau COMMIT trước HTTP response | Lần retry trả ALREADY_GRANTED, không thêm row. |
| 7 | Finalization outbox ACK timeout | Outbox còn pending; thử lại, grantCount vẫn 1. |
| 8 | Provider xác minh refund sau khi ACK | Entitlement projection chuyển đúng state, ledger audit vẫn tồn tại. |

Nếu source of truth là backend DB, **đóng/mở lại file SQLite trên client chỉ chứng minh client inbox durability**, không chứng minh PostgreSQL grant transaction. Test đúng tầng chịu trách nhiệm. Với multi-instance backend, chạy **hai concurrent requests từ connections khác nhau**, không chỉ hai coroutine trong một JVM.

### 36.2. Google Play test purchases

Google hướng dẫn dùng **license testers**, **Google Play Billing Lab** và **test tracks** để kiểm purchase flows, subscription renewals, offers, pending payments, refunds và error simulations. Các trường hợp bắt buộc:

1. **Slow test card, approves after a few minutes:** PENDING không grant, sau approve grant một lần kể cả app đang tắt.
2. **Slow test card, declines:** không grant và không ack.
3. **Successful purchase rồi force-stop/process kill:** app query purchases khi chạy lại, quyền khôi phục.
4. **Unacknowledged test purchase:** kiểm sandbox/test window được rút ngắn theo tài liệu; không đợi 3 ngày production để thử.
5. **Refund/revoke/chargeback:** backend nhận notification/state, quyền bị điều chỉnh theo policy.
6. **Subscription cancel/renew/grace/hold:** dùng Billing Lab/console để tạo trạng thái có chứng cứ.
7. **Consumable:** cộng credits một lần, consume sau grant, cho phép mua lại theo product semantics.

**Phân biệt force-stop với OS kill:** trên Android, force-stop thay đổi behavior scheduler/broadcast; đừng dùng nó làm phép thay thế duy nhất cho một process kill do OS. Dùng giả lập crash domain + DB integration để kiểm chính xác before/after COMMIT; thiết bị thật kiểm callback/Play behavior.

### 36.3. Apple StoreKit Testing/Xcode và Sandbox

Apple cung cấp **StoreKit Testing trong Xcode** và **App Store Sandbox/TestFlight** để mô phỏng mua, Ask to Buy, renewals, refunds, failed transactions và restore:

1. Gọi Product.purchase() trong cấu hình test, kiểm **.success(.verified)**.
2. Inject lỗi network trước backend grant; app chạy lại xử lý **Transaction.unfinished**.
3. Giữ StoreKitListenerOwner ngay khi app start để thu **Transaction.updates**.
4. Đối chiếu **Transaction.currentEntitlements** với entitlement server và current account.
5. Dùng Ask to Buy/pending để chứng minh **không finish/grant sớm**.
6. Dùng sandbox refund/revocation để kiểm **App Store Notifications V2** và ledger.
7. Cho user bấm **Restore Purchases**, gọi AppStore.sync() trong đúng user interaction.
8. Reinstall và đăng nhập lại USER-A, kiểm khôi phục quyền và ownership.

**Không dùng giao dịch thật** để cố ý gây lỗi production. StoreKit Testing configuration và Sandbox có khác biệt với App Store production (tốc độ renewals, khả năng thao tác, dữ liệu history); ghi rõ môi trường trong báo cáo.

### 36.4. Chứng cứ cần thu khi test

~~~text
TestCase=B14
Platform=Google Play test
StoreKeyFingerprint=PKEY-REDACTED
OriginAccount=USER-A
Stage=AFTER_DB_COMMIT_BEFORE_HTTP_RESPONSE
StorePurchaseState=PURCHASED
ServerLedgerRows=1
NewGrantRows=1
Entitlement=PRO_ACTIVE
Finalization=ACK_PENDING -> ACKED
ReplayResult=ALREADY_GRANTED
RawPurchaseTokenInLogs=NO
~~~

### 36.5. Bản ghi đối soát không chứa dữ liệu nhạy cảm

Trong log, dùng **correlation ID, fingerprint một chiều có salt/secret theo policy, product ID và reason code**. Nếu cần tra API provider bằng token/JWS gốc, chỉ backend service được phép đọc từ **bộ nhớ bí mật/kho lưu trữ đã bảo vệ**; không chia sẻ ra ticket/screenshots.

## 37. Sai lầm thường gặp trong khôi phục giao dịch

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Coi launchBillingFlow trả về nghĩa là mua xong | Cấp Pro trước khi trả tiền | Chờ store confirmation và verify. |
| Coi callback success là backend đã grant | UI báo thành công sai | Backend ledger/entitlement authoritative. |
| Coi mất mạng là payment failed | Người dùng bị thúc mua lần hai | VERIFY_WAIT, retry evidence. |
| Tự gọi checkout lần nữa khi HTTP timeout | Có thể có purchase mới | Reconcile store transaction cũ. |
| Không query purchases sau app restart | Bỏ sót mua khi listener không chạy | queryPurchasesAsync/RTDN. |
| Dùng RAM Boolean purchased=true | Process death mất quyền | Durable backend entitlement. |
| Dùng orderId để dedupe Google | Một số mua không có orderId | purchaseToken unique. |
| Coi purchaseToken là auth USER-A | Account B có thể chiếm quyền | Server session/owner binding. |
| Tin JSON Purchase status tự khai ở client | Dễ bị giả mạo | Google Developer API verification. |
| Chỉ decode Apple JWS mà không verify signature | Có thể cấp quyền giả | App Store Server Library/crypto verification. |
| Bỏ kiểm app ID/product/environment | Giao dịch app khác được nhận | Scope verification. |
| Cho Pro từ Google PENDING | Cấp trước khi tiền hoàn tất | Chờ PURCHASED và verify. |
| Acknowledge Google lúc PENDING | Sai thứ tự, nguy cơ refund/mất tiền | Ack sau PURCHASED + grant. |
| Acknowledge trước khi DB commit | Store nghĩ đã giao, user chưa có Pro | Commit grant/outbox trước ACK. |
| Consume consumable trước khi ledger | Query sau có thể không còn token | Ghi credit/ledger trước consume. |
| Coi isAcknowledged=true nghĩa user hiện tại sở hữu | Gắn sai account | Owner verification riêng. |
| Đếm deadline ACK từ lúc PENDING | Sai hạn xử lý | Từ khi PURCHASED. |
| Chỉ ACK khi user mở app lần sau | Có nguy cơ auto refund | Server ACK outbox/RTDN. |
| Retry cùng token nhưng INSERT không unique | Double grants/credits | Unique ledger + transaction. |
| Có unique ledger nhưng grant ở transaction khác | Crash tạo nửa dữ liệu | Atomic event + entitlement. |
| Backend COMMIT rồi response mất mà rollback bằng logic app | Thao tác bị lặp/sai | Idempotent replay, không tự rollback. |
| Mỗi response provider đều gọi grant lại | Subscription Pro bị nhân đôi | Stable transaction identity + reducer. |
| Lưu Apple originalTransactionId làm identity mọi renewal | Mất sự kiện kỳ mới | Dùng transactionId cho event, original để group. |
| Finish StoreKit ngay khi .verified trước delivery | Khó retry workflow chưa hoàn tất | Finish sau durable grant. |
| Không giữ Transaction.updates từ lúc launch | Bỏ transaction ngoài app | App-scoped listener. |
| Bỏ Transaction.unfinished | App kill trước finish mất đường phục hồi | Iterate unfinished/reconcile. |
| Gọi AppStore.sync mỗi lần mở | Auth prompt không mong muốn | Chỉ khi user chọn Restore. |
| Coi currentEntitlements là lịch sử consumables đã finish | Mất credits khi reinstall | Backend credit ledger. |
| Apple .pending được xem là mua thành công | Giao quyền trước Ask to Buy approval | Đợi verified transaction. |
| Apple .unverified vẫn grant | Sai bảo mật | Không cấp quyền cho proof chưa verified. |
| Chỉ dedupe webhook theo message ID | Cùng purchase xuất hiện qua nhiều IDs | Purchase identity ledger. |
| Coi RTDN là trạng thái đầy đủ | Grant/revoke sai khi events đảo | Query Play Developer API. |
| Nhận Apple server V2 nhưng bỏ verify signedPayload | Có thể giả webhook | Verify JWS + environment. |
| Revoke Pro ngay khi user cancel auto-renew | Mất paid access chưa hết kỳ | Kiểm expiry/period state. |
| Retry callback PURCHASED sau refund được grant lại | Hồi sinh quyền revoked | Verified timeline/revocation tombstone. |
| Đọc Play suspended subscription như active | Giao quyền khi payment hold | Check suspension/state. |
| Giữ linked token cũ active cho user khác | Double subscription entitlement | Reconcile linkedPurchaseToken. |
| Gán mọi purchase thấy trên máy vào current account | A mua, B nhận Pro | Verified origin account/claim policy. |
| Reinstall làm app tự xóa backend ledger | Mất quyền đã mua | Backend authoritative. |
| Không có support path cho owner conflict | Người dùng hợp lệ bị kẹt | Reconciliation/transfer có kiểm. |
| Không kiểm hai requests song song | Một JVM test xanh nhưng DB race | Concurrent DB integration test. |
| Dùng test fake như bằng chứng provider API đúng | Sai SDK/payment behavior | License tester/StoreKit Sandbox. |
| Log raw purchaseToken/JWS | Rò bằng chứng giao dịch | Mask/fingerprint/secure store. |
| Không phân biệt bản test và production | Debug nhầm deadline/state | Ghi provider environment và version. |
| Bỏ qua retry budget và cảnh báo deadline | Purchase bị auto refund bất ngờ | Monitored outbox, backoff, support. |
| Coi UI có Pro là toàn bộ QA | Ledger có thể sai, ACK chưa xong | Assert store/ledger/grant/finalization. |

## 38. Checklist trước khi phát hành

### 38.1. Store và điều kiện mua

- [ ] Product ID, app/package/bundle và environment được xác minh ở backend.
- [ ] Google Play Billing version/API phù hợp; theo dõi release notes.
- [ ] BillingClient được kết nối ở foreground và **queryPurchasesAsync sau connect/resume**.
- [ ] Play PURCHASED/PENDING/USER_CANCELED được xử lý khác nhau.
- [ ] StoreKit 2 listener **Transaction.updates** sống từ lúc app startup.
- [ ] Giao dịch **Transaction.unfinished** được reconcile khi app chạy lại.
- [ ] **Transaction.currentEntitlements** dùng đúng scope, không thay history consumables.
- [ ] **AppStore.sync** chỉ được gọi khi user chọn Restore.
- [ ] .unverified không được cấp quyền và .pending không được finish.

### 38.2. Backend verification và quyền

- [ ] Play token được verify bằng **Google Play Developer API**, không tin status client.
- [ ] Apple JWS được verify chữ ký + product/bundle/environment.
- [ ] Owner binding dùng authenticated account và correlation hợp lệ.
- [ ] Account B không thể claim giao dịch A chỉ bằng token trên cùng máy.
- [ ] Có **unique identity** Google token/Apple transaction ID đúng scope.
- [ ] Ledger + entitlement source + finalization outbox cùng DB transaction.
- [ ] Backend COMMIT thành công rồi HTTP ACK mất vẫn trả ALREADY_GRANTED.
- [ ] Có concurrency guard cho hai server requests xử lý cùng purchase.
- [ ] Entitlement projection tính theo expiry/renewal/refund/grace/hold đúng store.
- [ ] Replay PURCHASED sau revoke không hồi sinh quyền.
- [ ] Multi-device/reinstall không phụ thuộc Boolean local.

### 38.3. Finalization và tác vụ nền

- [ ] Google ack/consume chỉ khi PURCHASED và **đã grant**.
- [ ] Google acknowledge mới theo hạn, theo dõi khoảng **3 ngày** từ PURCHASED.
- [ ] Server ACK/consume outbox có retry/monitoring, không chờ app sống liên tục.
- [ ] Subscription renewals không bị ACK dư thừa khi store không yêu cầu.
- [ ] Apple transaction.finish chỉ sau khi backend xác nhận đã giao quyền.
- [ ] StoreKit unfinished transaction không bị xóa bỏ trước khi xử lý.
- [ ] Retry finalization không tạo grant mới.
- [ ] Lỗi provider 429/5xx/timeout không bị đánh dấu purchase invalid.
- [ ] RTDN/Apple V2 verified và dedupe, có cách query status khi events trễ.
- [ ] App background scheduling không được hứa chạy đúng một mốc cố định.

### 38.4. UX, quyền riêng tư và QA

- [ ] UI nói **Đang xác minh giao dịch** khi timeout; không khuyến khích mua lại.
- [ ] Restore/Check purchase không tự mở checkout mới.
- [ ] Có status pending/owner conflict/rejected/revoked phân biệt rõ.
- [ ] Người dùng nhận Pro từ backend entitlement, không chỉ từ callback RAM.
- [ ] Logout/session change không ghi quyền A vào UI/cache B.
- [ ] Không log token/JWS, auth credential, số thẻ hay dữ liệu cá nhân.
- [ ] Có negative tests bỏ unique/finish trước grant và test phải trượt.
- [ ] Có DB rollback/COMMIT fault injection và service restart.
- [ ] Có test Play license tester pending approve/decline, ACK/consume.
- [ ] Có test StoreKit Testing/Sandbox unfinished/restore/refund.
- [ ] Có test multi-device, reinstall, owner conflict và stale revocation.
- [ ] Báo cáo tách **unit fake / backend integration / provider device test**.

## 39. Tài liệu chính thức và kiểm phiên bản

### 39.1. Google Play

- [Android Developers — Integrate the Google Play Billing Library](https://developer.android.com/google/play/billing/integrate): lifecycle mua, onPurchasesUpdated, queryPurchasesAsync, pending, acknowledge/consume, subscription state.
- [Google Play Billing Library release notes](https://developer.android.com/google/play/billing/release-notes): xác định SDK hiện hành; **9.2.1 ngày 08/12/2026** trong tài liệu đã kiểm.
- [Android Developers — Fight fraud and abuse](https://developer.android.com/google/play/billing/security): verify purchaseToken trên backend, unique token, owner checks và grant trước ACK.
- [Android Developers — Real-time developer notifications reference](https://developer.android.com/google/play/billing/rtdn-reference): Pub/Sub RTDN là tín hiệu cần query Developer API.
- [Android Developers — Test your Billing Library integration](https://developer.android.com/google/play/billing/test): license testers, Billing Lab, renewals/refunds.
- [Android Developers — Test one-time products](https://developer.android.com/google/play/billing/test/one-time): slow test cards approve/decline và purchase recognition.
- [Google Play Developer API](https://developers.google.com/android-publisher): purchases.products, purchases.subscriptionsv2, acknowledge/consume, status.
- [Android Developers — Subscription lifecycle](https://developer.android.com/google/play/billing/subscriptions): renew, grace, hold, cancellations, linked tokens.

### 39.2. Apple StoreKit và App Store Server

- [Apple — StoreKit Transaction](https://developer.apple.com/documentation/storekit/transaction): transaction ID, finish, signed verification, currentEntitlements và unfinished.
- [Apple — Transaction.updates](https://developer.apple.com/documentation/storekit/transaction/updates): event listener từ lúc khởi chạy và giao dịch ngoài app.
- [Apple — Transaction.unfinished](https://developer.apple.com/documentation/storekit/transaction/unfinished): giao dịch chưa finish cần xử lý.
- [Apple — Transaction.currentEntitlements](https://developer.apple.com/documentation/storekit/transaction/currententitlements): quyền hiện hành, giới hạn consumable.
- [Apple — VerificationResult](https://developer.apple.com/documentation/storekit/verificationresult): verified/unverified và JWS representation.
- [Apple — Transaction.finish()](https://developer.apple.com/documentation/storekit/transaction/finish%28%29): finish sau khi giao nội dung/quyền.
- [Apple — AppStore.sync()](https://developer.apple.com/documentation/storekit/appstore/sync%28%29): Restore theo thao tác user, có thể yêu cầu xác thực.
- [Apple — App Store Server API](https://developer.apple.com/documentation/appstoreserverapi): xác minh và đối soát transaction history/status.
- [Apple — Receiving App Store Server Notifications](https://developer.apple.com/documentation/appstoreservernotifications/receiving-app-store-server-notifications): signedPayload V2.
- [Apple — StoreKit Testing in Xcode](https://developer.apple.com/documentation/xcode/setting-up-storekit-testing-in-xcode): chạy mua, subscription/Ask to Buy/refund tại môi trường test.
- [Apple — StoreKit](https://developer.apple.com/documentation/storekit): SDK native và StoreKit 2.

### 39.3. Bảo mật ứng dụng

- [OWASP MASVS](https://mas.owasp.org/MASVS/): xác thực, bảo vệ dữ liệu và kiểm việc ghi log.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): 409/412, conditional requests và ý nghĩa response khác nhau.

**Lưu ý thời điểm biên soạn (15/12/2026):** tài liệu Play/StoreKit có thể thay đổi theo SDK, loại sản phẩm và vùng phát hành. Ví dụ Kotlin/Swift trong bài là **mã minh họa contract**, cần nối dependency/DI và kiểm compile với phiên bản được chọn trước sản xuất. Việc ghi Markdown STEP 4 **không đồng nghĩa đã chạy Gradle/Xcode, test sandbox hoặc Content QA chuyên môn**; các thử nghiệm này thuộc vòng kiểm tra độc lập.

## 40. Kết luận

**Thanh toán hoàn tất và cấp quyền hoàn tất không phải một sự kiện nguyên tử.** Trong fixture, cửa hàng xác nhận USER-A đã mua Pro lúc **09:01 UTC**, mạng mất trước backend grant lúc **09:01:07**, app bị kill lúc **09:02** và mở lại lúc **09:08**. Khi phục hồi, Android lấy lại giao dịch qua **queryPurchasesAsync/RTDN**, iOS qua **StoreKit 2 updates/unfinished/currentEntitlements**; backend xác minh store, **COMMIT ledger + entitlement** rồi mới **Google acknowledge/consume hoặc Apple transaction.finish** theo nền tảng.

Nếu process chết **trước COMMIT**, server không có grant và retry tạo **đúng một**. Nếu server đã **COMMIT nhưng HTTP response mất**, retry phải trả **ALREADY_GRANTED**, tổng grant vẫn **một**, không tự checkout lại. Nếu finalization timeout, quyền đã có được giữ theo store status trong khi outbox/unfinished hoàn tất về sau. Nếu payment **PENDING, bị revoke hoặc chưa rõ owner**, không được gắn Pro tùy tiện. Đây là nền tảng để người dùng **không mất quyền đã mua, không bị cấp trùng và không lộ quyền sang tài khoản khác** khi thiết bị mất mạng, hệ điều hành kill app, callback đến chậm, cửa hàng gửi lại event hoặc ứng dụng được cài mới.
