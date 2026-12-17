# Xử lý thông báo cửa hàng lặp hoặc sai thứ tự bằng định danh sự kiện và đối chiếu lại trạng thái giao dịch

Trong một ứng dụng di động bán gói thuê bao, việc người dùng vừa thanh toán thành công không có nghĩa hệ thống backend sẽ nhận được **đúng một thông báo**, theo **đúng thứ tự** hoặc ngay lúc ứng dụng còn mở. Google Play có thể gửi lại Real-time Developer Notifications (RTDN) qua Cloud Pub/Sub; App Store có thể gửi lại App Store Server Notifications V2. Một sự kiện “đã hủy gia hạn” đến sau “đã gia hạn” có thể thực ra được **phát trước** sự kiện gia hạn. Nếu server cứ gán `subscriptionStatus` theo thông báo nhận được sau cùng, người đã trả phí có thể bị mất quyền, còn giao dịch đã hoàn tiền có thể được mở quyền trở lại.

Giải pháp đúng là thiết kế **đường xử lý sự kiện có chống trùng, có lưu bền, có thể chạy lại**, đồng thời **đối chiếu nguồn dữ liệu có thẩm quyền từ cửa hàng** trước khi thay đổi quyền lợi. Bài học thuộc chương **Mua hàng và thuê bao** trong dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**: phát triển, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, hiểu vòng đời/quyền/lưu trữ ngoại tuyến/tác vụ nền, và biết phần nào có thể chia sẻ trong kiến trúc đa nền tảng.

Ví dụ xuyên suốt là ứng dụng ghi chép **FieldNotes** giả định có gói `pro_monthly` cho phép xuất PDF và đồng bộ nâng cao. Tài khoản thử `user-A` sở hữu một chuỗi thuê bao; hệ thống nhận thông báo gia hạn, hủy và hoàn tiền trong các thứ tự khác nhau. Các ID `evt-...`, `tx-...`, `tok-...`, thời điểm và kết quả API dùng trong bài đều là **dữ liệu học tập tổng hợp** chứ không phải giao dịch thật hay PRACTICE_CONTEXT được Prime giao.

> **Bất biến quan trọng:** “Đã nhận thông báo” khác “đã xử lý thông báo”; “đã xử lý thông báo” khác “đã xác minh giao dịch”; “đã xác minh giao dịch” khác “đã cấp quyền lợi cho đúng tài khoản”. **Thông báo chỉ là tín hiệu cần đối chiếu; quyền lợi cuối cùng phải dựa trên trạng thái giao dịch đã xác minh và chính sách sản phẩm.**

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích vì sao webhook/App Store Server Notifications/Google Play RTDN có thể **trùng, đến muộn, sai thứ tự, thiếu hoặc được retry**.
2. Phân biệt **event ID**, **purchase token/transaction ID**, **subscription lineage**, **resource key**, **store environment** và **tài khoản người dùng**.
3. Dùng `Pub/Sub messageId` trên Google Play và `notificationUUID` trên Apple để nhận diện các lần giao lại **cùng sự kiện**; không nhầm với khóa giao dịch.
4. Xây **inbox sự kiện có unique constraint**, xác thực người gửi, lưu bền và trả acknowledgment an toàn.
5. Thiết kế `reconciliation job` tra **Google Play Developer API `purchases.subscriptionsv2.get`** hoặc **App Store Server API `Get All Subscription Statuses`**, thay vì suy ra quyền lợi từ thứ tự webhook.
6. Phân biệt App Store `signedPayload`/JWS đã được xác thực với JSON chỉ được base64-decode; bảo vệ endpoint Google Pub/Sub push bằng xác thực OIDC JWT.
7. Áp dụng **serialize hoặc coalesce work theo khóa subscription**; xử lý hai worker cùng fetch hoặc cùng cập nhật quyền mà không ghi đè kết quả mới bằng trạng thái cũ.
8. Mô hình hóa entitlement cho `ACTIVE`, `GRACE`, `CANCELED_BUT_VALID`, `ON_HOLD`, `EXPIRED`, `REVOKED` và `UNKNOWN_REQUIRES_RECHECK`.
9. Hiểu vì sao **hủy gia hạn** không nhất thiết đồng nghĩa mất quyền ngay và vì sao **hoàn tiền/revocation** thường đòi cập nhật entitlement khác với cancellation.
10. Thiết kế account binding/restore purchases cho Android và iOS, không cấp quyền của tài khoản A cho B khi token hoặc transaction bị gửi lại.
11. Cài các cơ chế retry/backoff, dead-letter queue, periodic audit và điều tra notification gaps.
12. Viết unit tests/integration tests mô phỏng duplicate, out-of-order, concurrent delivery, lost ACK, API timeout, store sandbox và account switch.
13. Tách **logic quyền lợi chung ở backend** khỏi Android BillingClient/StoreKit 2 và từng adapter thông báo nền tảng.
14. Quan sát các chỉ số latency, unprocessed events, reconcile failures và entitlement drift mà không log raw purchase token/JWS/PII.
15. Giải thích được kết quả mong đợi của case study FieldNotes theo bằng chứng, không dựa vào thứ tự hàng đợi.

## 2. Một thông báo không phải một bản cập nhật trạng thái cuối cùng

Xét một chuỗi minh họa:

~~~text
09:00  Apple/Google phát event A: gia hạn bị hủy ở cuối kỳ
09:03  Cửa hàng gia hạn thành công: event B
09:03  Event B đến webhook backend trước
09:05  Event A (cũ hơn) đến backend sau do retry
~~~

Nếu code làm `if event.type == CANCELED { premium=false }` rồi xử lý theo **thứ tự nhận**, `premium` sẽ về `false` ở 09:05, dù cửa hàng có thể đang cho người dùng hưởng quyền trong kỳ mới. Cần kiểm trạng thái **current** của resource tại thời điểm xử lý, không áp trực tiếp event A như một lệnh “set false”.

### 2.1. Những nguyên nhân sai thứ tự

- HTTP webhook delivery là một cơ chế mạng phân tán: network delay, timeout, retry.
- Hàng đợi có nhiều workers, xử lý song song, batching và lock contention.
- Cùng sự kiện được phát lại khi cửa hàng không nhận được HTTP acknowledgment.
- Một sự kiện được publish hai lần với ID transport khác nhau hoặc được báo qua cả client lẫn server.
- Subscription có thay đổi nhanh: mua mới, gia hạn, hủy auto-renew, chuyển gói, billing retry, grace period, account hold, refund.
- Đồng hồ sender/client/backend và các trường `eventTime`/`signedDate` có semantics khác nhau.
- Một API store trả kết quả tại những thời điểm đọc khác nhau; response đến server không theo đúng thứ tự request.
- Lỗi xử lý sau khi side effect đã commit nhưng trước khi checkpoint được lưu.

### 2.2. Mục tiêu thiết kế

**Không cố làm transport trở thành exactly-once tuyệt đối.** Chọn mô hình:

- **At-least-once delivery:** event có thể đến nhiều lần.
- **Idempotent ingestion:** cùng ID/scope được lưu một lần.
- **At-least-once reconciliation:** có thể query cửa hàng lại khi lỗi hoặc có thêm event.
- **Single logical entitlement transition:** backend áp kết quả dưới transaction/uniqueness/owner checks.
- **Convergence:** sau nhiều event đảo thứ tự, hệ thống cuối cùng hội tụ về trạng thái đã xác minh.
- **Recoverability:** bỏ sót thông báo cũng có đường đối chiếu lại bằng API/lifecycle chính thức.

## 3. Năm loại định danh không được trộn vào nhau

| Khái niệm | Google Play | App Store | Dùng để làm gì? |
| --- | --- | --- | --- |
| **Delivery/event identity** | Pub/Sub `messageId` | V2 `notificationUUID` | Dedupe lần giao lại cùng thông báo |
| **Purchase identity** | `purchaseToken` | `transactionId` | Tra giao dịch/cửa hàng |
| **Subscription lineage** | Token chain với `linkedPurchaseToken` khi có | `originalTransactionId`/subscription group | Liên hệ thay đổi/gia hạn/chuyển gói |
| **Store/application scope** | `packageName`, product, Play app, environment | `bundleId`, `appAppleId` khi phù hợp, `environment` | Không trộn app/Sandbox/Production |
| **Your user identity** | Backend `accountId/tenantId` được gắn với token | Backend `accountId`, `appAccountToken` nếu cấu hình | Cấp quyền cho đúng chủ sở hữu |

**Event ID không phải purchase ID.** Cùng một thuê bao được gia hạn nhiều lần sẽ có nhiều notification IDs; cùng một notification có thể được delivery lại. Apple `transactionId` có thể thay đổi theo từng lần gia hạn; `originalTransactionId` giúp nhận diện chuỗi thuê bao, nhưng **không tự chứng minh một user account trong hệ thống của bạn sở hữu giao dịch đó**.

### 3.1. Ba mức chống trùng

1. **Transport dedupe:** `(provider, environment, eventId)` unique; xử lý retry của cùng notification.
2. **Resource-level coalescing:** `(provider, appId, environment, subscriptionResourceKey)` gom nhiều thông báo về một yêu cầu tra trạng thái hiện tại.
3. **Business idempotency:** `(accountId, entitlementName, resourceVersion/transitionId)` tránh double grant/refund/revoke side effects theo chính sách.

Nếu chỉ có mức (1), hai event hợp lệ khác ID cùng kích hoạt gửi hai email “gói Pro mới” hoặc hai lần cộng credit. Nếu chỉ có mức (3), backend có thể spam Store API vì mỗi delivery retry. Cần cả ba mức, không đánh đồng chúng.

## 4. Sơ đồ hệ thống: store, backend, database và mobile client

~~~mermaid
flowchart LR
    STORE["Google Play / App Store"] --> WEB["Authenticated webhook ingress"]
    WEB --> INBOX["Durable event inbox + unique event ID"]
    INBOX --> QUEUE["Reconciliation queue"]
    QUEUE --> LOCK["Per-resource worker / lease"]
    LOCK --> API["Official Store API"]
    API --> VERIFY["Verify product, app, environment and status"]
    VERIFY --> DB["Purchase ledger + entitlement projection"]
    DB --> APP["Android / iOS app entitlement API"]
    DB --> AUDIT["Outbox audit / notifications / analytics"]
    CLIENT["BillingClient / StoreKit 2"] --> CLAIM["Authenticated claim or restore request"]
    CLAIM --> QUEUE
    TIMER["Periodic reconciliation / history recovery"] --> QUEUE
~~~

Tuyến xử lý thực tế:

1. Mobile SDK phát hiện giao dịch hoặc người dùng bấm “Khôi phục mua hàng”.
2. App gửi purchase proof/token/transaction ID về backend qua HTTPS với user session đã xác thực.
3. Backend lưu claim `PENDING_VERIFICATION`, query Store API và gắn resource vào account theo policy.
4. Cửa hàng gửi server notification (kể cả khi app không chạy); ingress **xác thực, validate và lưu bền**.
5. Reconciliation worker **truy vấn trạng thái cửa hàng hiện tại**, cập nhật ledger và entitlement.
6. Client đọc entitlement từ backend; có thể dùng local verified StoreKit/Billing state làm tín hiệu hỗ trợ UX/offline policy, không thay business ledger server-side.
7. Nếu thông báo mất, reconciliation định kỳ hoặc purchase restore khôi phục bằng chứng.

### 4.1. Vì sao không xử lý trực tiếp trong webhook?

Một API query cửa hàng có thể mất vài giây, bị 429 hoặc outage. Nếu webhook handler giữ connection tới khi reconcile xong, cửa hàng timeout và gửi lại, tạo storm. Mẫu bền hơn là:

**Verify source → validate envelope → atomic insert inbox+work intent → HTTP success → xử lý async có retry.**

Chỉ trả success **sau khi công việc đã được ghi vào storage bền vững**, không phải sau khi đưa vào queue trong RAM. Nếu DB/queue không đảm bảo lưu được, trả lỗi retryable thay vì xác nhận và làm mất notification.

## 5. Mô hình dữ liệu: inbox, purchase ledger và entitlement

Một cơ sở dữ liệu backend tối thiểu gồm các bảng tách biệt:

~~~text
store_event_inbox
  provider, environment, event_id, received_at,
  resource_hint, payload_digest, verified_source,
  processing_status, attempt_count, last_error
  UNIQUE(provider, environment, event_id)

store_reconciliation
  provider, environment, app_id, resource_key,
  desired_generation, processed_generation,
  lease_owner, lease_until, next_eligible_at,
  last_store_check_at, last_error
  UNIQUE(provider, environment, app_id, resource_key)

store_purchase
  provider, environment, app_id, store_purchase_id,
  original_or_linked_purchase_id, owner_account_id,
  product_id, store_state, store_expiry_at,
  revoked_at, auto_renew_enabled, verified_at,
  raw_verified_record_ref
  UNIQUE(provider, environment, app_id, store_purchase_id)

entitlement
  account_id, entitlement_key, effective_status,
  valid_from, valid_until, source_purchase_ref,
  policy_version, reconciled_at, generation
  UNIQUE(account_id, entitlement_key)

entitlement_audit
  audit_id, account_id, entitlement_key,
  previous_state, next_state, cause,
  source_resource_ref, effective_at, recorded_at
  UNIQUE(audit_id)
~~~

Đây là **schema logic minh họa**, không phải cấu trúc bắt buộc từ Apple/Google. Hệ thống thật còn có tenant scope, nhiều sản phẩm, offer/base plan, revocation timeline, lịch sử nhiều nguồn cấp quyền, server API paging và lựa chọn index/retention. Không lưu access token hay raw purchase token trong logs; ledger có thể lưu token **mã hóa hoặc ở vùng restricted** để gọi Developer API, kèm fingerprint/hash riêng để lookup/observability. Hash không thay bản token gốc khi API đòi token.

### 5.1. Vì sao có cả inbox và ledger?

- Inbox lưu **dấu vết một notification đã đến**, tránh xử lý lại chỉ vì store gửi cùng ID.
- Ledger lưu **bằng chứng giao dịch và trạng thái đã xác minh**; một resource có thể có nhiều events.
- Entitlement là **projection về quyền truy cập** cho tài khoản; có thể kết hợp nhiều giao dịch/store grants và chính sách sản phẩm.
- Audit lưu vì sao quyền được cấp/thu hồi tại thời điểm nào; không lấy webhook receipt làm lý do duy nhất.

**Xóa inbox cũ quá sớm có thể khiến event lịch sử được xử lý lại**, còn giữ mọi raw signed payload mãi có thể vi phạm data minimization. Chọn retention phù hợp với khả năng retry/history và audit policy; unique key/tombstone có thể sống lâu hơn raw payload.

## 6. Apple V2: notificationUUID, signedPayload và transaction identity

App Store Server Notifications V2 gửi JSON bên ngoài chứa `signedPayload`, một chuỗi JWS. Sau khi **xác minh** payload, backend nhận `notificationUUID`, `notificationType`, `subtype`, `signedDate` và tùy loại event có thể có `data.signedTransactionInfo`, `data.signedRenewalInfo` hoặc cấu trúc khác.

~~~json
{
  "signedPayload": "HEADER.PAYLOAD.SIGNATURE"
}
~~~

**Lưu ý:** Đây là **placeholder JWS giả**, không phải signedPayload hợp lệ. Không thể suy người gửi bằng cách chỉ gọi Base64URL decode phần giữa; **chưa verify signature/chain thì mọi field đều untrusted**.

### 6.1. notificationUUID dùng để chống lặp

Apple ghi rõ `notificationUUID` là **định danh duy nhất của notification**, dùng để phát hiện duplicate. Ví dụ:

~~~text
notificationUUID=apple-evt-501
first POST -> server writes inbox -> response connection lost
Apple retries same notificationUUID
second POST -> UNIQUE key exists -> return success safely
reconciliation runs at most as necessary per resource
~~~

Nhưng `notificationUUID=apple-evt-502` có thể là một event khác cho cùng `originalTransactionId`. Không reject event mới chỉ vì transaction lineage giống nhau.

### 6.2. signedDate không thay Store API

Apple định nghĩa `signedDate` là **thời điểm hệ thống ký snapshot**, và giá trị này **không đổi khi retry cùng notification**. Apple hướng dẫn xét thông báo có `signedDate` mới nhất khi có nhiều notifications cho cùng transaction ID. Tuy nhiên:

- Không so sánh `signedDate` từ **hai subscription chains** như một global transaction version.
- Event type/subtype và eventTime không tạo ra một **total order có thể chứng minh cho mọi refund/upgrade/revocation**.
- Notification history là lịch sử *snapshot khi gửi*, không nhất thiết phản ánh **trạng thái hiện tại**.
- Cách chắc chắn để chốt entitlement auto-renewable: gọi `Get All Subscription Statuses` (và lịch sử/single transaction khi phù hợp).

Nguồn: [Apple notificationUUID](https://developer.apple.com/documentation/appstoreservernotifications/notificationuuid), [signedDate](https://developer.apple.com/documentation/appstoreservernotifications/signeddate), [Get Notification History](https://developer.apple.com/documentation/appstoreserverapi/get-notification-history).

### 6.3. Apple transactionId vs originalTransactionId

| Trường | Cách dùng |
| --- | --- |
| `transactionId` | Nhận diện **một giao dịch** (ví dụ một kỳ renew) |
| `originalTransactionId` | Liên hệ các giao dịch trong **cùng nguồn thuê bao gốc** |
| `webOrderLineItemId` khi có | Thông tin liên quan dòng mua hàng/gia hạn theo Apple |
| `subscriptionGroupIdentifier` | Nhóm sản phẩm auto-renewable; kiểm entitlement nếu có upgrade/downgrade |
| `appAccountToken` nếu app cấu hình | Gợi ý ràng buộc giao dịch với account của app, không thay server verification |
| `notificationUUID` | Một notification attempt logical event, không phải purchase owner |
| `environment` | Production/Sandbox phải được kiểm đúng |

**Không cấp Pro cho người dùng chỉ vì họ gửi lên một `originalTransactionId` tồn tại.** Backend phải query/verify giao dịch và áp dụng account ownership, chống token replay/claim một receipt cho nhiều accounts.

## 7. Google RTDN: Pub/Sub messageId khác purchaseToken

Google Play RTDN được publish tới Cloud Pub/Sub, thường đẩy HTTP đến backend qua push subscription. Envelope từ Pub/Sub có `message.messageId` và `message.data` base64-encoded; phần decoded `DeveloperNotification` chứa `packageName`, `eventTimeMillis`, và một loại thông báo (ví dụ `subscriptionNotification`) với `purchaseToken` và `notificationType`.

~~~json
{
  "message": {
    "messageId": "gpub-evt-701",
    "data": "BASE64_ENCODED_DEVELOPER_NOTIFICATION",
    "attributes": {}
  },
  "subscription": "projects/example/subscriptions/play-notifications"
}
~~~

Payload decoded minh họa **không hoàn toàn trùng với một event thực**:

~~~json
{
  "version": "1.0",
  "packageName": "com.example.fieldnotes",
  "eventTimeMillis": "1794301200000",
  "subscriptionNotification": {
    "version": "1.0",
    "notificationType": 2,
    "purchaseToken": "tok-android-chain-204"
  }
}
~~~

**Không đưa raw purchaseToken vào log hoặc screenshot** trong hệ thống thật; `tok-android-chain-204` chỉ là giá trị giả để dạy khái niệm.

### 7.1. Google Play chính thức yêu cầu tra Developer API

Theo tài liệu RTDN: sau khi nhận thông báo, **gọi Google Play Developer API** để lấy trạng thái mới nhất; message chỉ cho biết trạng thái đã thay đổi, không chứa đủ thông tin mua hàng. Với auto-renewable subscriptions, dùng `purchases.subscriptionsv2.get` trên secure backend thay cho legacy `purchases.subscriptions.get` trong tích hợp mới.

Một endpoint minh họa:

~~~http
GET https://androidpublisher.googleapis.com/androidpublisher/v3/applications/com.example.fieldnotes/purchases/subscriptionsv2/tokens/tok-android-chain-204
Authorization: Bearer SERVER_OAUTH_ACCESS_TOKEN
~~~

Google yêu cầu OAuth scope `https://www.googleapis.com/auth/androidpublisher` và service account có quyền tương ứng. **Không nhúng service account JSON key hoặc Android Publisher API credential vào app Android.**

Nguồn: [RTDN reference](https://developer.android.com/google/play/billing/rtdn-reference), [subscriptionsv2.get](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.subscriptionsv2/get).

### 7.2. MessageId không ngăn mọi duplicate logical event

Google mô tả `messageId` là duy nhất cho notification delivery ở Pub/Sub và khuyên kiểm uniqueness để tránh gọi API không cần thiết. Nhưng nếu một upstream event tương đương được publish lại thành **một Pub/Sub message mới**, messageId có thể khác. Do đó:

- Dedupe chính xác delivery bằng `(provider, environment, messageId)`.
- Coalesce theo `(packageName, purchaseToken)` và **token lineage** nếu có.
- Khi cùng một user/account có hai purchase tokens do upgrade/replacement, giải quyết theo linked token chain và ownership.
- Business side effects chỉ được tạo theo entitlement transition/verified transaction, không theo số events.

### 7.3. Không gộp RTDN cho subscriptions và one-time products

RTDN có thể chứa `subscriptionNotification`, `oneTimeProductNotification`, `voidedPurchaseNotification` và các loại khác theo cấu hình. Một event mua **consumable** (ví dụ 100 credits) không có cùng rule với auto-renewable subscription; một event **voided/refund** cần xử lý revocation, không phải chỉ refresh cờ auto-renew. Backend phải route theo đúng notification type và product ownership.

## 8. Định danh sự kiện vs trạng thái hiện tại: ví dụ chống “last write wins”

~~~mermaid
sequenceDiagram
    participant Play as Google Play
    participant P as Pub/Sub
    participant B as Backend
    participant DB as DB/Entitlement
    Play->>P: Event A CANCELED (older)
    Play->>P: Event B RENEWED (newer)
    P->>B: Deliver B first
    B->>DB: Inbox B + reconcile token
    B->>Play: subscriptionsv2.get(token)
    Play-->>B: Current state ACTIVE
    B->>DB: Persist verified ACTIVE
    P->>B: Deliver A late
    B->>DB: Inbox A + reconcile token
    B->>Play: subscriptionsv2.get(token)
    Play-->>B: Current state ACTIVE
    B->>DB: Keep verified ACTIVE
    Note over DB: Event A cannot revert entitlement blindly
~~~

**Không dùng `receivedAt` hay `eventTimeMillis` làm cách xác định final entitlement.** Đó là công cụ quan sát/correlation, không phải nguồn thẩm quyền thay thế Store API. Ngay cả một event “CANCELED” hợp lệ có thể có nghĩa **auto-renew đã tắt nhưng kỳ đã trả tiền vẫn còn hiệu lực**, trong khi refund/revoke có nghĩa khác.

### 8.1. Giới hạn của truy vấn “current”

Nếu backend gọi Store API vào đúng lúc store đang cập nhật trạng thái, response có thể phản ánh một snapshot **trước khi thay đổi mới nhất được hiển thị qua API**. Thiết kế cần retry/reconciliation kế tiếp, lưu verifiedAt/snapshot metadata và không coi một response cũ là chứng cứ cuối cùng vĩnh viễn. Một worker xử lý resource serially và đếm pending event generation giúp không bỏ lỡ event đến trong lúc API call đang thực hiện.

## 9. Bảo vệ webhook trước khi tin event ID

**Không thể chống trùng an toàn nếu đầu vào có thể giả mạo.** Một attacker gửi `notificationUUID=real-event-1` hoặc `messageId=real-message-1` giả đến endpoint trước store có thể chiếm unique key, làm webhook thật bị bỏ qua. Do đó phải **xác thực trước khi chấp nhận và ghi key idempotency**, đồng thời dùng resource/store verification khi cấp quyền.

### 9.1. Apple: xác minh JWS và phạm vi app

1. Endpoint nhận JSON có `signedPayload`.
2. Kiểm body size/TLS/content type, không log toàn bộ signedPayload.
3. Dùng Apple **App Store Server Library** phù hợp ngôn ngữ backend để verify JWS signature/certificate chain/trust theo hướng dẫn, thay vì chỉ Base64URL decode.
4. Kiểm `bundleId`, `appAppleId` khi thích hợp, `environment` (Sandbox/Production) và các giá trị app-specific dự kiến.
5. Xác minh riêng các JWS lồng nhau `signedTransactionInfo`/`signedRenewalInfo` trước khi đọc nội dung làm bằng chứng.
6. Kiểm `notificationUUID` có dạng/độ dài hợp lý và lưu cùng provider+environment trong unique key.
7. Không dùng một certificate bất kỳ do sender đưa trong JWS làm trust anchor. Thiết lập Apple root CA/public trust theo thư viện chính thức, có cơ chế cập nhật rotation.
8. Event có cấu trúc mới/unknown type: lưu hoặc quarantine có kiểm soát, không tự cấp quyền.

**Không chuyển kết quả `verifyAndDecode...` thành `trustedAccountId`**: chữ ký Store chứng minh dữ liệu do Store phát, không chứng minh giao dịch được gắn đúng user nội bộ.

Nguồn: [Apple — Receiving App Store Server Notifications](https://developer.apple.com/documentation/appstoreservernotifications/receiving-app-store-server-notifications), [App Store Server Library](https://developer.apple.com/documentation/appstoreserverapi/simplifying-app-store-server-api-and-app-store-server-notifications-integration).

### 9.2. Google Play: xác thực Pub/Sub push

Với **authenticated push subscription**, Google Cloud Pub/Sub gửi **OIDC JWT** trong `Authorization: Bearer ...`. Backend cần:

- Verify JWT signature và expiry, issuer/audience đúng endpoint hoặc audience được cấu hình.
- Xác minh service account identity/email dự kiến; đừng chấp nhận JWT của một account Google bất kỳ.
- Chỉ sau verification mới decode `message.data` và kiểm `packageName`/notification type.
- Kiểm push subscription/topic được cấu hình đúng với sản phẩm; không để mọi project có quyền publish vào topic.
- Store-side `purchases.subscriptionsv2.get` vẫn là bước xác minh giao dịch, không chỉ tin `purchaseToken` từ base64 JSON.
- Giới hạn body size, rate, schema, timeout và cách phản hồi để tránh DoS.

**Base64 không phải chữ ký.** Google RTDN data base64 chỉ là encoding; xác thực nguồn đến từ transport/push auth/IAM và xác minh server API, không phải ký của chuỗi base64.

Nguồn: [Google Cloud — Authenticate push requests](https://cloud.google.com/pubsub/docs/authenticate-push-subscriptions), [Pub/Sub push subscriptions](https://cloud.google.com/pubsub/docs/push).

### 9.3. Hai tầng kiểm tra khác nhau

| Tầng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Sender authentication | HTTP POST thực sự từ ai? | Apple signedPayload verified, Pub/Sub JWT |
| Store resource verification | Purchase có thực, thuộc app nào, trạng thái hiện tại? | Apple Get All Subscription Statuses; Google subscriptionsv2.get |
| Account binding | User nào được hưởng quyền? | DB owner + appAccountToken/account IDs đã verify |
| Entitlement policy | Trạng thái đó cấp Pro tới khi nào? | Grace, hold, canceled, refund/revoke |

Thành công một tầng **không miễn** ba tầng còn lại.

## 10. Tính bền của inbox: PostgreSQL unique key minh họa

Bảng có thể lưu **một receipt per logical notification**. Với hai providers, ID giống chuỗi tình cờ không được coi là cùng event.

~~~sql
-- Illustrative PostgreSQL schema, not a migration file
CREATE TABLE store_event_inbox (
    provider          TEXT NOT NULL,
    environment       TEXT NOT NULL,
    event_id          TEXT NOT NULL,
    app_id            TEXT NOT NULL,
    resource_key      TEXT,
    received_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    verified          BOOLEAN NOT NULL,
    payload_digest    TEXT NOT NULL,
    process_state     TEXT NOT NULL DEFAULT 'QUEUED',
    attempt_count     INTEGER NOT NULL DEFAULT 0,
    last_error_code   TEXT,
    PRIMARY KEY(provider, environment, event_id)
);

CREATE TABLE store_reconciliation (
    provider           TEXT NOT NULL,
    environment        TEXT NOT NULL,
    app_id             TEXT NOT NULL,
    resource_key       TEXT NOT NULL,
    desired_generation BIGINT NOT NULL DEFAULT 0,
    processed_generation BIGINT NOT NULL DEFAULT 0,
    lease_owner        TEXT,
    lease_until        TIMESTAMPTZ,
    next_eligible_at   TIMESTAMPTZ,
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (
        provider, environment, app_id, resource_key
    )
);
~~~

**Không lưu raw JWS/token trong `payload_digest`**; hash/digest giúp detect duplicate body inconsistency nhưng không thay verified record. Nếu cần raw envelope để điều tra, mã hóa/restrict theo retention và privacy. `verified=TRUE` chỉ sau verify source; không cho một row chưa verify chiếm same unique ID của row hợp lệ.

### 10.1. Insert idempotent

~~~sql
INSERT INTO store_event_inbox (
    provider, environment, event_id, app_id,
    resource_key, verified, payload_digest
)
VALUES (
    :provider, :environment, :eventId, :appId,
    :resourceKey, TRUE, :sha256Digest
)
ON CONFLICT (
    provider, environment, event_id
)
DO NOTHING;
~~~

Nếu affected rows = 0, đây là duplicate của **key**. Trước khi trả success, phải bảo đảm **receipt trước đã được commit và reconciliation work còn recoverable**, không chỉ nhận được một memory variable “seen”. Nếu duplicate event ID đi kèm payload digest khác, log security incident/quarantine; không tùy tiện gộp.

### 10.2. Inbox insert và dấu cần đối chiếu trong cùng transaction

~~~sql
-- Inside one DB transaction after authentication.
-- 1) Insert event row with ON CONFLICT DO NOTHING.
-- 2) If inserted, ensure per-resource work exists:
INSERT INTO store_reconciliation (
    provider, environment, app_id, resource_key,
    desired_generation, processed_generation
)
VALUES (
    :provider, :environment, :appId, :resourceKey,
    1, 0
)
ON CONFLICT (
    provider, environment, app_id, resource_key
)
DO UPDATE SET
    desired_generation =
        store_reconciliation.desired_generation + 1,
    updated_at = now();

-- 3) COMMIT transaction.
-- 4) Return a store-appropriate HTTP acknowledgment.
~~~

Nếu event bị insert trùng, **không nhất thiết tăng generation lại**. Một duplicate hợp lệ chỉ cần bảo đảm công việc đã tồn tại/được resume nếu stuck; nếu xung đột row có thể đang `QUEUED` nhưng worker chết, reconciliation sweep có trách nhiệm phục hồi.

**Không gắn transaction DB với HTTP call lên Store API**. Ingest nhanh, worker query sau commit. Nếu queue broker khác DB, dùng **transactional outbox** hoặc đánh dấu công việc trong DB rồi worker quét; không rơi vào khoảng trống “DB đã ghi nhưng queue publish thất bại” hoặc ngược lại.

## 11. HTTP acknowledgment: Google Pub/Sub và Apple khác nhau

| Nguồn | Response được coi là nhận thành công | Khi nào trả |
| --- | --- | --- |
| Google Cloud Pub/Sub push | `102`, `200`, `201`, `202` hoặc `204` theo Pub/Sub docs | Sau xác thực và commit inbox/work intent |
| Apple App Store Server Notifications | `200–206` theo Apple docs | Sau verify JWS và commit inbox/work intent |
| Các response khác | Có thể khiến retry theo cơ chế/provider | Chỉ khi không thể nhận bền hoặc request không hợp lệ, theo policy security |

Apple production V2 có **các lần retry theo lịch** khi không nhận success; Apple Sandbox có behavior khác. Google Pub/Sub có ack deadline/retry/backoff và có thể redeliver. **Không hardcode “mọi HTTP 2xx đều ack với Pub/Sub”**: danh sách Pub/Sub push success codes có quy định cụ thể, khác Apple.

Nguồn: [Apple — Responding to App Store Server Notifications](https://developer.apple.com/documentation/appstoreservernotifications/responding-to-app-store-server-notifications), [Google Pub/Sub — Push subscriptions](https://cloud.google.com/pubsub/docs/push).

### 11.1. Chọn 200/204 sau durable enqueue

Ví dụ:

~~~text
Receive verified Apple JWS event UUID-501
  -> DB insert inbox
  -> DB mark resource needing reconciliation
  -> COMMIT
  -> HTTP 200 with empty response

Background worker (later):
  -> Store API lookup
  -> entitlement transition
  -> audit/outbox event
~~~

Không trả HTTP 200 ngay khi HTTP request vừa được đọc vào RAM nhưng DB đang down; điều này có thể khiến store không gửi lại dù backend mất event khi process crash. Ngược lại, nếu server ACK đã commit nhưng network response mất, store retry → inbox unique key xử lý an toàn.

### 11.2. Webhook authentication thất bại

Nếu JWT/JWS không hợp lệ hoặc app ID không khớp, **không chấp nhận và không grant entitlement**. HTTP response mã nào trả về với invalid request phụ thuộc endpoint policy/WAF/anti-abuse, nhưng không nên cho phép kẻ tấn công lặp vô hạn mà không rate-limit và không ghi private input. Không ghi eventId giả vào inbox đã verified.

### 11.3. Khi Store API đang lỗi

Store API trả 429/5xx **sau khi inbox đã commit** không đòi webhook trả 5xx để store phát lại cùng event. Worker của mình retry/đợi theo budget; nếu cứ trả 5xx dù đã ghi bền, tạo duplicate delivery và tải thêm. Tách rõ **ack ingress** với **kết quả reconcile**.

## 12. Server ingress pseudocode: verify → insert → ack

Đoạn TypeScript dưới đây minh họa kiến trúc, **không phải server HTTP hoàn chỉnh**. `verifyAppleJWS`, `verifyPubSubOIDC` và `db.transaction` là adapters do dự án triển khai bằng SDK có chữ ký hợp lệ, auth, DB và secret management thực.

~~~typescript
type Provider = "APPLE" | "GOOGLE_PLAY";

type VerifiedEvent = {
  provider: Provider;
  environment: "PRODUCTION" | "SANDBOX";
  eventId: string;
  appId: string;
  resourceKey: string | null;
  payloadDigest: string;
  eventCategory: string;
};

type IngestResult =
  | { kind: "DURABLY_ACCEPTED" }
  | { kind: "AUTH_REJECTED" }
  | { kind: "RETRYABLE_STORAGE_FAILURE" };

async function ingestVerifiedEvent(
  verified: VerifiedEvent,
  db: DatabasePort
): Promise<IngestResult> {
  try {
    await db.transaction(async (tx) => {
      // insert returns false on the same unique event key
      const inserted = await tx.insertInboxIfAbsent(
        verified
      );

      if (inserted && verified.resourceKey !== null) {
        await tx.markResourceDirty({
          provider: verified.provider,
          environment: verified.environment,
          appId: verified.appId,
          resourceKey: verified.resourceKey
        });
      }
    });

    return { kind: "DURABLY_ACCEPTED" };
  } catch (error) {
    // No HTTP success if durable accept did not commit.
    return { kind: "RETRYABLE_STORAGE_FAILURE" };
  }
}
~~~

**Quan trọng:** nếu `resourceKey=null` vì event không chứa purchase reference đầy đủ (ví dụ loại test/special/unknown), thiết kế phải ghi riêng một **recoverable classification work item** hoặc event queue; không đánh `DONE` rồi làm mất event. Handler cần kiểm đúng application ID/environment trước khi gọi `ingestVerifiedEvent`.

### 12.1. Điều gì xảy ra khi hai HTTP requests trùng đến cùng lúc?

~~~text
Worker HTTP-1: INSERT event UUID-501 -> success
Worker HTTP-2: INSERT same UUID-501 -> conflicts
DB unique constraint ensures only one inserted
HTTP-1 transaction marks resource dirty -> COMMIT
HTTP-2 sees duplicate after commit
Both return store-appropriate success
Only one logical event admitted
~~~

Nếu HTTP-1 chưa commit và HTTP-2 đụng unique index, DB có thể chờ/abort transaction theo isolation. Dùng transaction ngắn và retry serialization/deadlock errors có giới hạn. **Không dùng check-then-insert ở hai lệnh riêng mà không unique constraint**, vì cả hai requests có thể đồng thời thấy “chưa có”.

## 13. Reconciliation worker: serial theo resource, coalesce theo generation

Một người dùng có thể renew rồi cancel rồi recover nhanh; 3 events đến gần nhau. Thay vì 3 worker gọi Store API song song rồi áp kết quả theo tốc độ response, dùng một **work key** cho subscription resource.

~~~text
ReconcileKey = (
    provider,
    appId,
    environment,
    purchaseToken or originalTransactionId lineage
)
~~~

- Google: tra theo purchase token; nếu có `linkedPurchaseToken`, lập mapping token chain để các trạng thái liên quan cùng user/product không bị tách sai.
- Apple: notification có transaction ID, liên hệ originalTransactionId; có thể query Get All Subscription Statuses và xử lý **các group/products** trong response, không mặc định một originalTransactionId là entitlement duy nhất trên mọi nhóm.

### 13.1. Thêm event đến trong lúc worker đang fetch

~~~text
desiredGeneration=5, processedGeneration=4
t0 Worker claims resource and remembers target=5
t1 Worker calls Store API (slow)
t2 New verified event inserted -> desiredGeneration=6
t3 Store API response arrives for target=5
t4 Worker commits verified snapshot under safe lock
t5 Worker sets processedGeneration at most 5
t6 desiredGeneration=6 still exceeds processed=5
t7 Worker schedules another reconciliation
~~~

Nếu worker ở t5 **set processedGeneration=desiredGeneration=6** chỉ vì đọc số mới từ DB, event t2 có thể bị bỏ sót mà chưa được kiểm Store API sau khi t2 tới. **Ghi nhận generation đã thực sự được cover bởi lần fetch**; không “đánh dấu sạch” cho events đến sau mốc fetch.

### 13.2. Lease/lock cần tồn tại qua crash

~~~text
store_reconciliation:
   leaseOwner = worker-abc
   leaseUntil = now + bounded duration
   targetGeneration = 5

Network call outside DB transaction
   -> Store API
   -> validate response

Commit under conditional owner check:
   if leaseOwner still worker-abc:
      update purchase ledger/entitlement
      processedGeneration = max(previous, targetGeneration)
      release lease
   else:
      reject stale worker write

Crash: lease expires -> another worker claims
~~~

Nên có **unique resource lease** hoặc locking queue bảo đảm không hai workers cùng apply, cộng **compare-and-swap/fencing token** ngăn worker cũ đến muộn ghi đè worker mới. Lease time chỉ là safety net: vẫn phải có server/store verification, idempotent transitions và audit.

### 13.3. Store API response race

Giả sử worker A fetch trạng thái `ACTIVE` lúc 10:00 nhưng bị chậm, worker B fetch trạng thái `REVOKED` lúc 10:01. Nếu B ghi trước và A ghi sau, “last database write wins” có thể mở quyền lại sai. Serial per-resource + fencing token + version/verified snapshot metadata giúp chống stale writes. Với revocation/late consistency, làm reconciliation thêm thay vì giả rằng local timestamp nào cũng là transaction version toàn cục.

## 14. Quyết định entitlement không phải một boolean từ webhook

Backend nên chuyển **verified store data** thành mô hình domain giàu thông tin:

~~~text
EntitlementProjection {
    accountId: opaque
    entitlementName: FIELDNOTES_PRO
    status: ACTIVE | GRACE | CANCELED_BUT_VALID |
            ON_HOLD | PAUSED | EXPIRED | REVOKED |
            PENDING_VERIFICATION | UNKNOWN
    accessAllowed: boolean
    validUntil: Instant?   // when meaningful
    autoRenewEnabled: boolean?
    sourceProvider: GOOGLE_PLAY | APP_STORE
    verifiedPurchaseRefs: [...]
    lastVerifiedAt: Instant
    policyVersion: "entitlement-rules-v3"
}
~~~

**Không suy `accessAllowed` trực tiếp từ thông báo type**. Ví dụ:

| Tình trạng đã xác minh | Ý nghĩa điển hình | Gợi ý access |
| --- | --- | --- |
| Active paid period | Đang trong kỳ có quyền | Cấp Pro |
| User canceled auto-renew | Kỳ đã mua có thể chưa hết | Giữ quyền đến `expiry` nếu không revoked |
| Grace period | Store cho phép tiếp tục trong giai đoạn grace | Theo Store lifecycle/chính sách |
| Billing retry không grace | Chưa thu tiền thành công, có thể mất quyền | Theo verified status, không tự cấp |
| Account hold | Thuê bao đang bị giữ do thanh toán | Thường không cấp paid entitlement |
| Paused | Thuê bao tạm dừng | Không coi active vô điều kiện |
| Expired | Quyền kỳ đã hết | Thu hồi nếu không có grant khác |
| Refund/revoked | Store đã thu hồi giao dịch | Thu hồi theo hiệu lực/nguồn grant |
| Pending purchase | Chưa hoàn tất thanh toán | Không cấp paid access trước verify |
| Store API timeout/unknown | Chưa xác minh được trạng thái mới | Không suy “active” hoặc “expired” chỉ từ event |

Đây là **bảng định hướng**, không thay tài liệu state machine của từng store/product. Một app có free trial, prepaid plans, family sharing, billing grace, crossgrade, discounts hoặc complimentary access sẽ cần chính sách phức tạp hơn.

### 14.1. CANCELED khác EXPIRED

Google `SUBSCRIPTION_STATE_CANCELED` có thể chỉ có nghĩa auto-renew đã tắt, subscription vẫn chưa hết `expiryTime`. Apple `DID_CHANGE_RENEWAL_STATUS`/tắt auto-renew tương tự: user có thể tiếp tục được dùng tới cuối kỳ. Nếu webhook `CANCELED` đến muộn sau `RENEWED`, càng không được set entitlement false một cách máy móc.

### 14.2. REVOKED khác CANCELED

Refund/chargeback/revocation có thể chấm dứt entitlement trong giai đoạn vốn đã thanh toán. Cần đọc transaction revocation time/status và quyết định hiệu lực theo policy, **không dùng ngày `expiresDate` cũ để giữ quyền của giao dịch đã revoked**. Nếu một tài khoản có **một grant độc lập khác** (ví dụ promo/admin grant), thu hồi store purchase không đương nhiên xóa toàn bộ quyền khác.

## 15. Android Google subscriptionsv2: đọc trạng thái đúng nghĩa

Google `SubscriptionPurchaseV2` có `subscriptionState` và `lineItems` cho từng loại subscription/item, có thể có `latestOrderId`, `linkedPurchaseToken`, account identifiers và expiry. Các state được tài liệu mô tả gồm:

| Google state (tên rút gọn) | Diễn giải |
| --- | --- |
| `SUBSCRIPTION_STATE_PENDING` | Chờ thanh toán ban đầu |
| `SUBSCRIPTION_STATE_ACTIVE` | Gói hiện có quyền theo items |
| `SUBSCRIPTION_STATE_IN_GRACE_PERIOD` | Trong grace khi thu tiền lỗi |
| `SUBSCRIPTION_STATE_ON_HOLD` | Account hold; truy cập thường bị dừng |
| `SUBSCRIPTION_STATE_PAUSED` | Tạm dừng subscription |
| `SUBSCRIPTION_STATE_CANCELED` | Đã hủy tự gia hạn, chưa chắc hết kỳ |
| `SUBSCRIPTION_STATE_EXPIRED` | Hết kỳ |
| `SUBSCRIPTION_STATE_PENDING_PURCHASE_CANCELED` | Một pending purchase bị hủy, có trường hợp phải tra linked token để biết subscription hiện tại |
| `SUBSCRIPTION_STATE_UNSPECIFIED` | Không đủ thông tin/unknown; không grant |

**Không code chỉ 3 state ACTIVE/CANCELED/EXPIRED** rồi mặc định các state khác thành ACTIVE. Ngoài state, phải xem `lineItems[].expiryTime`, `productId`, plans/offers và các trường liên quan; một canceled item có thể còn effective until expiration, một deferred plan transition chưa có hiệu lực ngay.

Nguồn: [Google SubscriptionPurchaseV2](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.subscriptionsv2), [Subscription lifecycle](https://developer.android.com/google/play/billing/lifecycle/subscriptions).

### 15.1. linkedPurchaseToken và upgrade/downgrade

Đổi gói, resubscription/replacement có thể tạo token mới và `linkedPurchaseToken`. Backend cần:

1. Verify token mới trên Store API.
2. Tìm account binding của token cũ qua linked token chain nếu có.
3. Xác minh token chain thuộc cùng app/user hợp lệ; không tự chuyển owner chỉ dựa vào client-supplied token.
4. Nếu policy cho phép chuyển gói, update ledger và entitlement **trong một transaction** để không giữ hai quyền trùng ngoài ý muốn.
5. Khi token cũ hết hạn API lookup/retention, dùng đã lưu verified evidence và quy trình recovery.
6. Không lấy purchaseToken là “ID bất biến cho toàn đời một subscription” trong mọi trường hợp.

### 15.2. Acknowledge purchase không phải acknowledge Pub/Sub

Đây là hai bước riêng:

- **Purchase acknowledgement** qua BillingClient hoặc Developer API là nghĩa vụ trong purchase lifecycle theo Google, sau khi xác minh/grant hợp lệ, tránh bị tự hoàn tiền nếu không xác nhận trong thời gian yêu cầu. **Không acknowledge pending purchase trước khi thanh toán hoàn tất.**
- **Pub/Sub push ack** là HTTP status từ webhook server cho biết đã nhận notification bền vững.

Dùng cùng chữ “ack” nhưng **không có quan hệ thay thế**. Không coi việc Pub/Sub HTTP 200 là đã acknowledge purchase và không coi `acknowledgePurchase` là đã cập nhật entitlement DB.

## 16. Apple Get All Subscription Statuses và state granularity

App Store Server API `Get All Subscription Statuses` trả trạng thái các **auto-renewable subscriptions** của khách hàng trong app, tổ chức theo subscription group. Trạng thái server API được định nghĩa (đối với status integer) gồm:

| Apple status | Diễn giải |
| --- | --- |
| `1` | Active |
| `2` | Expired |
| `3` | Billing retry period |
| `4` | Billing Grace Period |
| `5` | Revoked (refund hoặc bị thu hồi quyền Family Sharing) |

Nguồn: [Apple — Get All Subscription Statuses](https://developer.apple.com/documentation/appstoreserverapi/get-all-subscription-statuses), [status](https://developer.apple.com/documentation/appstoreserverapi/status).

### 16.1. Không dùng autoRenewStatus làm quyền đã thanh toán

`autoRenewStatus` nói về việc có tự gia hạn tiếp không, **không phải độc lập xác định hiện tại còn quyền**. Một subscription tắt auto-renew vẫn có thể active tới `expiresDate`; một subscription auto-renew enabled có thể đang trong billing retry hoặc account problem. Cần xét verified status, expiry, revocation, product entitlement và group.

### 16.2. App Store transaction history có nhiều product types

`Get Transaction History` hỗ trợ auto-renewable subscriptions và các loại in-app purchases khác, gồm consumable/non-consumable/non-renewing. `Get All Subscription Statuses` **không phải endpoint trạng thái duy nhất cho mọi loại mua hàng**. Đối với non-consumable refund, các bước có thể gồm `Get Transaction Info/History`, signed transaction JWS và revocation fields. Với consumable credits, cần sổ cái grant/consume riêng, không reset balance theo mỗi notification.

### 16.3. App Store Notifications History không phải current state

API `Get Notification History` trả những notification mà Apple đã cố gửi trong khoảng lịch sử, kèm thông tin delivery attempts. Apple nhấn mạnh history phản ánh state ở **thời điểm notification gốc**, có thể khác current state. Dùng history để tìm **missed events**, kiểm pipeline và khởi tạo reconciliation; dùng API transaction/subscription để **đối chiếu quyền hiện tại**. History còn có giới hạn thời gian lưu và pagination, nên không dùng thay ledger riêng.

## 17. Quy trình reconciliation end-to-end có thể chạy lại

Một worker đúng không “nhận một event và set một boolean”, mà **đọc một resource đang cần kiểm**, hỏi Store API, lưu verified purchase và tính lại projection.

~~~text
claimResource(resourceKey):
    acquire lease/fencing token
    targetGeneration = desiredGeneration at claim

resolveStoreResource:
    verify provider/environment/appId
    GOOGLE -> subscriptionsv2.get(purchaseToken)
    APPLE  -> Get All Subscription Statuses(anyTransactionId)
             and history/info for relevant product types
    retry throttling/rate-limit with budget
    parse verified product/state/period/revocation
    validate account binding
    derive effective entitlement policy

commitAtomically:
    verify lease/fencing token still current
    upsert verified purchase ledger
    recompute account entitlements from all valid grants
    append audit if effective status changed
    update processedGeneration up to targetGeneration
    release lease
    if desiredGeneration > processedGeneration:
        remain QUEUED and schedule another pass

onStoreError:
    keep previous verified ledger evidence
    mark nextEligibleAt/backoff
    release lease or let expire
    alert if error persists
~~~

### 17.1. Không gán false khi cửa hàng tạm lỗi

Google/Apple API trả timeout/429/5xx **không nói subscription đã hết hạn**. Cần trạng thái `RECHECK_PENDING`, retry và policy về sử dụng **last-known verified entitlement** trong khi mất khả năng kiểm. Chính sách bảo mật và kinh doanh phải rõ: có thể giữ quyền trong một khoảng grace nội bộ ngắn hoặc yêu cầu online cho thao tác đặc biệt nhạy cảm; không tự cấp quyền vĩnh viễn. Quy tắc này khác **grace period do Store cấp**.

### 17.2. Dừng tại validation failures

API trả purchase token của **ứng dụng khác**, environment không hợp lệ hoặc owner account khác thì **không update** entitlement theo resource đó. Ghi error category/alert, không ném raw payload vào log. Invalid proof không trở nên hợp lệ chỉ vì event đến nhiều lần.

### 17.3. Tái tính projection từ ledger

Khi có nhiều nguồn cấp quyền:

~~~text
User A:
  Play subscription: EXPIRED
  App Store subscription: ACTIVE
  Admin trial grant: active until date X

Effective FieldNotes Pro: ACTIVE from Apple/admin grant
~~~

Nếu chỉ set `account.pro = false` khi nhận Play `EXPIRED`, backend có thể thu hồi sai quyền của user đang có grant Apple. Thiết kế tập hợp **sources of entitlement** với thứ tự/ưu tiên và product plan policy, rồi derive result; không cho một webhook đơn lẻ overwrite quyền từ nguồn khác.

## 18. SQL điều phối generation và lease để ngăn stale writer

Một bản demo PostgreSQL bổ sung cột **fencing token**:

~~~sql
ALTER TABLE store_reconciliation
ADD COLUMN fencing_token BIGINT NOT NULL DEFAULT 0;

-- Claim one ready resource. In a short transaction,
-- use row-level locking / SKIP LOCKED if needed.
UPDATE store_reconciliation
SET lease_owner = :runId,
    lease_until = now() + interval '2 minutes',
    fencing_token = fencing_token + 1
WHERE provider = :provider
  AND environment = :environment
  AND app_id = :appId
  AND resource_key = :resourceKey
  AND (
      lease_owner IS NULL
      OR lease_until < now()
  )
RETURNING
    desired_generation AS target_generation,
    fencing_token;
~~~

Nếu query mất hơn hai phút, worker phải renew lease bằng cơ chế được kiểm soát hoặc chấp nhận lease hết hạn và **reject stale commit**; không để một lần query Store API chiếm lock DB xuyên network call. Đây là pseudocode SQL cần transaction/isolation, index và worker coordination theo database thực.

### 18.1. Commit có fence

~~~sql
-- In one transaction, lock resource row and check
-- leaseOwner/fencingToken before ledger updates.
-- If owner mismatch: ROLLBACK all entitlement effects.

UPDATE store_reconciliation
SET processed_generation =
        GREATEST(
            processed_generation,
            :claimedTargetGeneration
        ),
    lease_owner = NULL,
    lease_until = NULL,
    updated_at = now()
WHERE provider = :provider
  AND environment = :environment
  AND app_id = :appId
  AND resource_key = :resourceKey
  AND lease_owner = :runId
  AND fencing_token = :claimedFence;
~~~

**Chỉ thực hiện ledger/entitlement updates sau khi guard được xác minh trong cùng transaction.** `WHERE lease_owner...fencing_token...` trả 0 rows nghĩa là worker cũ đã mất quyền commit. Không được commit entitlement rồi mới phát hiện UPDATE guard fail và bỏ qua. Sau transaction, nếu còn desired > processed, yêu cầu lượt tiếp theo.

### 18.2. Event đến sau khi worker vừa kiểm “hết việc”

~~~text
t0 desired=5, processed=5; worker chuẩn bị exit.
t1 new event commits desired=6.
t2 worker exits based on stale snapshot t0.
~~~

Không chỉ dựa vào “worker sẽ tự loop tới hết”. Phải có **DB-backed pending query** hoặc event scheduler/outbox commit phát wake-up; periodic sweeper quét rows `desired > processed` để recovery nếu tín hiệu enqueue bị mất. Đây là dạng “lost wake-up race” phổ biến trong đồng bộ nền.

## 19. Account binding: purchase thực không đồng nghĩa tài khoản đúng

Định danh giao dịch store **không phải password** nhưng có thể bị dùng như proof/token trong backend claim flow. Kẻ tấn công có thể gửi lại transaction ID/purchaseToken của người khác hoặc app/environment khác. Không cấp quyền chỉ vì client gửi một chuỗi trông giống token.

### 19.1. Android: liên kết token với app user

- Billing flow có thể khai báo **obfuscated account/profile IDs** khi phù hợp; Google Play server API trả external account identifiers trong các trường hợp được hỗ trợ.
- Backend luôn xác minh `packageName`, product, token, purchase state trên Developer API.
- Khi token chưa gắn owner, chỉ cho phép **claim một lần theo chính sách** với user session đáng tin, dữ liệu liên kết hợp lệ và audit.
- Khi token đã gắn A, B không được claim lại trực tiếp chỉ vì có token; trường hợp restore/transfer phải có quy trình hỗ trợ, verification và xử lý abuse.
- Với `linkedPurchaseToken` phải kiểm chain/owner consistency, tránh tự chuyển token mới của B sang A do stale mapping.
- Không dùng `obfuscatedAccountId` như giấy phép bypass backend auth: đây là binding signal, không là credential bí mật.

### 19.2. iOS: appAccountToken, originalTransactionId và restore

- StoreKit 2 hỗ trợ `appAccountToken` khi app dùng để liên kết purchase với user account; cần kiểm token từ verified transaction.
- Original transaction ID là resource key hữu ích cho lineage nhưng **không tự chứng minh user nội bộ**.
- Khi user khôi phục purchase trên thiết bị mới, backend xác minh lịch sử/trạng thái rồi quyết định gắn vào account hiện tại theo policy, nhất là nếu đã gắn A.
- Family Sharing/revocation/upgrade và nhiều Apple IDs trên cùng thiết bị cần mô hình entitlement có ownership/scope.
- Không trả full JWS, raw transaction IDs hoặc thông tin Apple ID vào logs/analytics không cần thiết.

### 19.3. Không gán tự động theo “current mobile user”

~~~text
10:00 Account A logged in; purchase token P claimed.
10:01 A logs out, B logs in.
10:02 webhook P arrives, backend gets latest state.

Wrong: attach P to whichever mobile account is now
       in the foreground session (B).
Correct: lookup durable purchase owner=A;
         recompute entitlement for A only.
~~~

Webhook có thể chạy **khi app không mở**; nó không được phụ thuộc vào session hiện hành trên điện thoại. Owner binding phải sống ở backend DB, và mỗi thay đổi cần audit.

## 20. Android client: BillingClient là nguồn phát hiện, không phải nguồn trạng thái duy nhất

Google Play Billing Library báo kết quả giao dịch trong app qua `PurchasesUpdatedListener` và các API truy vấn purchases khi reconnect/foreground. Client nên gửi `purchaseToken` về backend đã được xác thực, nhưng **backend vẫn phải verify token**.

### 20.1. Luồng trên điện thoại Android

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Android BillingClient
    participant B as Backend
    participant P as Google Play API
    U->>C: Purchase pro_monthly
    C-->>U: Pending or success UI
    C-->>B: Authenticated purchaseToken claim
    B->>P: subscriptionsv2.get
    P-->>B: Verified state, product, token lineage
    B->>B: Bind owner and update entitlement
    B-->>C: Verified entitlement response
    C-->>U: Unlock Pro only if allowed
~~~

**PENDING** purchase chưa thanh toán: không cấp paid access chỉ vì BillingClient đã tạo token. Khi nhận `PURCHASED`, app/backend xử lý verify/acknowledge theo Google rules; chú ý khả năng app bị kill trước callback. Khi app foreground trở lại, truy vấn purchases/entitlement để restore; không đợi một callback duy nhất.

### 20.2. Kotlin: adapter gửi bằng chứng mua lên backend

Đây là **sườn ứng dụng Android**, không tự khởi tạo BillingClient, không mở billing flow và không compile nếu chưa có classes dự án. Để tránh phụ thuộc phiên bản SDK cụ thể, mẫu chỉ nhận `Purchase` đã có từ BillingClient listener/query.

~~~kotlin
import com.android.billingclient.api.Purchase

interface PurchaseClaimApi {
    suspend fun claimGooglePlay(
        purchaseToken: String,
        productIds: List<String>
    ): ClaimedEntitlement
}

data class ClaimedEntitlement(
    val verified: Boolean,
    val accessAllowed: Boolean,
    val validUntilIso: String?
)

suspend fun handlePurchasedFromBillingClient(
    purchase: Purchase,
    api: PurchaseClaimApi
): ClaimedEntitlement? {
    if (purchase.purchaseState !=
        Purchase.PurchaseState.PURCHASED
    ) {
        // Pending or unspecified: don't grant Pro.
        return null
    }

    // App session authenticates the request.
    // Backend must verify Store API and owner.
    return api.claimGooglePlay(
        purchaseToken = purchase.purchaseToken,
        productIds = purchase.products
    )
}
~~~

`purchase.products` và các BillingClient APIs phụ thuộc dependency version; kiểm release notes/min SDK khi build. **Không in token ra Logcat**, không set `isPremium=true` chỉ từ `purchaseState=PURCHASED`. Backend phải verify Store API, owner/product/environment và trả entitlement state.

### 20.3. App resume/reconnect và server notifications

Người dùng có thể gia hạn khi app không chạy, chuyển điện thoại, refund qua Play Console hoặc bị lỗi thanh toán. RTDN đến backend; client nên đọc **backend entitlement endpoint** khi foreground/resume và sau billing operation. Nếu offline, UI áp chính sách cache/expiry rõ thay vì giữ `isPremium=true` trong SharedPreferences vô hạn.

### 20.4. Acknowledge đúng lifecycle

Google yêu cầu acknowledge **purchase mới** theo lifecycle quy định sau khi xử lý hợp lệ; renewal không đồng nghĩa một purchase mới phải acknowledge từng kỳ như initial purchase. Consumable có cơ chế consume riêng. Không nhầm callback `PurchasesUpdatedListener`/`acknowledgePurchase` với HTTP acknowledgment của RTDN.

## 21. iOS client: StoreKit 2 lắng nghe và đối chiếu backend

StoreKit 2 trả các kết quả được StoreKit verify qua `Transaction` và có `Transaction.updates`/`Transaction.currentEntitlements`. Ứng dụng nên lắng nghe transaction updates trong **lifetime của app**, gửi bằng chứng lên backend, không coi đây là cơ chế duy nhất vì server notification vẫn đến khi app vắng mặt.

### 21.1. Swift: observer cho verified transactions

~~~swift
import Foundation
import StoreKit

protocol EntitlementBackend {
    func claimAppleTransaction(
        transactionID: UInt64,
        originalTransactionID: UInt64,
        productID: String
    ) async throws -> Bool
}

final class StoreKitTransactionObserver {
    private var task: Task<Void, Never>?
    private let backend: EntitlementBackend

    init(backend: EntitlementBackend) {
        self.backend = backend
    }

    func start() {
        guard task == nil else { return }

        task = Task { [backend] in
            for await result in Transaction.updates {
                if Task.isCancelled { break }

                switch result {
                case .verified(let transaction):
                    do {
                        let durablyAccepted =
                            try await backend.claimAppleTransaction(
                                transactionID: transaction.id,
                                originalTransactionID:
                                    transaction.originalID,
                                productID: transaction.productID
                            )
                        if durablyAccepted {
                            await transaction.finish()
                        }
                    } catch {
                        // Durable retry/foreground recovery
                        // belongs in the app's purchase flow.
                    }

                case .unverified:
                    // No purchase grant from unverified data.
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

**Sườn học thuật:** code giả định target StoreKit 2 phù hợp, `EntitlementBackend` do app triển khai, chưa có full signed transaction JWS transport, retry queue và UI. Với Swift 6 strict concurrency cần actor isolation/Sendable theo SDK thực. Backend **không được tin riêng transaction ID do client tự gửi**: phải query Apple Store Server API/verify signed transaction, bundle ID/environment, product và account ownership. `Transaction.finish()` báo StoreKit rằng transaction đã được app xử lý, **không phải** HTTP acknowledgment của App Store Server Notifications. Tùy thiết kế, app có thể finish sau khi đã durably bàn giao xử lý tới backend, không nhất thiết đợi backend đã cập nhật mọi UI; phải tránh vừa finish quá sớm gây mất recovery, vừa giữ transaction chưa finish vô thời hạn.

### 21.2. Current entitlements và Restore Purchases

`Transaction.currentEntitlements` cung cấp giao dịch còn hiệu lực mà StoreKit đang thấy trên thiết bị. App có thể dùng để phục hồi luồng client, gửi proof đã verify lên backend và đọc lại entitlement service. Khi user chủ động khôi phục, `AppStore.sync()` có mục đích thích hợp; không tự gọi liên tục trong background. Server notification/store API bảo vệ khi app không chạy; client currentEntitlements bảo vệ các lỗ hổng callback device.

### 21.3. Không trộn Apple ID và tài khoản FieldNotes

A đang đăng nhập FieldNotes, nhưng Apple ID trên máy có purchase từng gắn FieldNotes B. App không tự gán subscription sang A chỉ vì currentEntitlements trả về giao dịch đó. Backend cần quy tắc **account transfer/restore** có auth, audit và kiểm abuse.

## 22. Một Entitlement API chung cho Android và iOS

App di động có thể gọi endpoint nội bộ:

~~~http
GET /v1/me/entitlements
Authorization: Bearer USER_SESSION_TOKEN

200 OK
Content-Type: application/json

{
  "entitlements": [
    {
      "key": "FIELDNOTES_PRO",
      "status": "ACTIVE",
      "accessAllowed": true,
      "validUntil": "2027-01-10T09:00:00Z",
      "reconciledAt": "2026-12-15T11:00:00Z"
    }
  ]
}
~~~

Đây là **contract giả định FieldNotes**, không phải Google/Apple response. Backend là điểm bảo vệ thực sự cho tính năng server; client trình bày trạng thái/cache. Không dùng local Boolean `isPro` để authorize endpoint đồng bộ nâng cao nếu backend entitlement đã hết.

### 22.1. Offline entitlement policy

Khi không mạng:

- Có thể cho user **đọc ghi chú đã lưu local** dù Pro verification tạm thời lỗi, nếu product cho phép.
- Không dùng cached flag không có expiry để mở quyền server-side vô hạn.
- Dùng `validUntil`, `reconciledAt`, user session/account scope, policy version và clock-skew considerations.
- Nếu có offline grace nội bộ, nó khác **billing grace period do cửa hàng cấp**, có giới hạn/threat model và UX minh bạch.
- Khi app reconnect, đối chiếu backend; giao dịch mới có thể đang `PENDING_VERIFICATION` nếu Store API chưa cập nhật hoặc service tạm lỗi.

### 22.2. Event nội bộ chỉ phát sau transition thực

Nếu 2 RTDN khác nhau cùng dẫn tới current `ACTIVE`, backend phát tối đa **một logical ProGranted** khi trạng thái entitlement trước đó chưa active. Không gửi email hai lần, không cộng 2 tháng trial hoặc 2 gói export credits theo số notifications. Dùng **transactional outbox** cho downstream side effects và `transitionId`/dedupe key riêng.

### 22.3. Hiển thị đang xác minh không có nghĩa mua hàng thất bại

App đang chờ Store API vì network/server timeout: hiển thị “Giao dịch đang được xác minh” và có recovery. Không hiển thị “Thanh toán thất bại” nếu receipt/purchase chưa được xác định, cũng không hiển thị “Bạn đã là Pro” khi chưa có verified entitlement.

## 23. Refund, revocation và nhiều loại sản phẩm

| Loại | Entitlement model | Rủi ro duplicate |
| --- | --- | --- |
| Auto-renewable subscription | Kỳ quyền, auto-renew, grace, hold, revocation | Renew/expired out of order |
| Non-renewing subscription | Thời hạn theo verified purchase + app policy | Không cùng auto-renew state machine |
| Non-consumable | Sở hữu một sản phẩm, có thể refund/revoke | Late revoke sau grant, restore |
| Consumable | Sổ cái credit/grant/consume | Cộng credit hai lần |
| Prepaid subscription Google | Line items/expiry/pending top-up | Chuyển token/cancel pending |
| Apple Family Sharing | Ownership type/grant/revocation | Mất Family Sharing quyền đã được chia sẻ |

**Với consumables**, mỗi transaction/purchase grant cần **unique verified store transaction ID** trong ledger, và biến động credit có `operationId` riêng. Không cộng credit dựa vào số callbacks từ `PurchasesUpdatedListener`, số Pub/Sub messages hoặc số App Store notifications. Nếu một consumable đã tiêu rồi refund, nghiệp vụ nợ/negative balance cần chính sách riêng, không “thu credit” hai lần khi webhook lặp.

### 23.1. Voided Purchases Google

Google có `voidedPurchaseNotification`, `Voided Purchases API` và các revocation notifications theo loại giao dịch. Refund/chargeback có thể cần xác minh order/purchase token liên quan. Không dùng `eventTimeMillis` để tự đoán quyền bị thu hồi đối với mọi sản phẩm; query verified Store resources/voided records để đánh đúng transaction.

### 23.2. Revocation trong App Store

Verified signed transaction JWS có thông tin `revocationDate`/`revocationReason` khi applicable; `Get Transaction History/Info` cho phép điều tra. Một late `DID_RENEW` cũ không được cấp lại quyền của một transaction đã revoked. Nếu còn grant **khác độc lập**, projection phải tính từ các grant còn hợp lệ.

### 23.3. Refund không nên làm dữ liệu người dùng biến mất

Khi mất Pro, app có thể hạn chế **tính năng nâng cao** nhưng cần chính sách rõ về dữ liệu ghi chú/exports và khôi phục quyền. Không tự xóa tài liệu/offline draft chỉ vì một event `REFUND`. Quyền dùng dịch vụ và quyền sở hữu dữ liệu là hai vấn đề riêng; tuân chính sách cửa hàng và pháp luật áp dụng.

## 24. Lỗi pipeline và quyết định xử lý

| Lỗi | Nguồn | Hành động đúng |
| --- | --- | --- |
| Duplicate cùng event ID | Store/PubSub retry | Return success nếu inbox đã commit, không apply lại |
| Event mới, resource cũ | Lifecycle | Increment desired generation, coalesce |
| Out-of-order event | Queue/network | Không apply event type trực tiếp |
| Unknown resource key | Special event schema | Classify/quarantine/recover, không drop |
| Invalid Apple JWS | Forged/corrupt input | Reject, alert, no grant |
| Invalid Pub/Sub JWT | Forged push | Reject, alert, no grant |
| Wrong app/environment | Cross-app/sandbox mix | Reject binding |
| Store API 429 | Rate limit | Backoff/jitter/Retry-After |
| Store API 500/timeout | Upstream outage | Retry, retain last verified policy |
| Store API 404 | Token invalid/expired or not found | Inspect token/lineage; no blind grant |
| No matching account | Claim/restore pending | Bind only after policy verification |
| Owner mismatch | A purchase claimed by B | Deny/flag, no silent transfer |
| Conflicting upgrade | Multiple items | Recompute from verified API |
| Ingest DB down | Infrastructure | Return retryable HTTP; no false ACK |
| Queue publish lost | DB/broker gap | Transactional outbox/sweeper |
| Worker died mid-API | Async processing | Lease expiry/retry with fencing |
| Slow response arrived late | Concurrency | Reject stale fence; reconcile |
| Entitlement commit failed | DB | Worker retry; not marked processed |
| History endpoint not available | Retention/quota | Store current API + other recovery |
| User session expired | Mobile | Reauth, never bind to other account |
| Client offline | Mobile | Bounded cache, reconcile when online |

### 24.1. Lỗi vĩnh viễn khác lỗi tạm thời

Với HTTP 400 do malformed server request không thể sửa bằng retry ngay, nên alert kỹ thuật; với 401 Google Publisher OAuth scope/service account sai, cần rotate/fix credential chứ không đánh khách hàng “expired”. Với store API 429/5xx, giữ công việc pending, exponential backoff có jitter và metrics; không mở quyền từ event type khi API đang unavailable.

### 24.2. Unknown notification type không được map thành “mua mới”

Google/Apple mở rộng APIs và notification enums theo thời gian. Khi thấy enum mới, parser nên **forward-compatible**: lưu payload đã verified hoặc data tối thiểu, classify unknown, request reconciliation nếu tìm được purchase reference và alert nếu không. Không tự cho rằng mọi loại chưa biết là purchase thành công hoặc refund.

## 25. Khôi phục notification bị bỏ lỡ: lịch sử và đối chiếu định kỳ

**Một pipeline đúng không phụ thuộc hoàn toàn vào webhook.** Người dùng có thể mua khi Pub/Sub topic cấu hình sai, Apple endpoint outage, account claim chưa hoàn tất hoặc worker bị lỗi. Cần ít nhất ba triggers:

1. **Event-driven:** notification đã xác thực → inbox/desired generation → reconcile.
2. **Client-driven:** purchase claim, user restore, app reconnect/foreground → backend verify.
3. **Audit/recovery-driven:** kiểm các purchases còn active/grace/pending, inbox stuck/leases expired, missed history và những resource đang có entitlement chưa xác minh gần đây.

### 25.1. Apple Get Notification History

Apple `Get Notification History` trả các **V2 notifications Apple đã thử gửi**, có pagination và thông tin các lần delivery. Theo tài liệu chính thức được đối chiếu, production history có **180 ngày**, sandbox **30 ngày**, API trả **tối đa 20 records mỗi trang** và dùng `paginationToken` khi `hasMore=true`. Những giới hạn này có thể thay đổi theo phiên bản API; luôn kiểm docs khi vận hành.

Dùng history để:

- Tìm notification bị bỏ lỡ khi endpoint outage.
- So `notificationUUID` với inbox đã commit.
- Phát yêu cầu reconciliation cho các giao dịch liên quan.
- Kiểm delivery attempts, event type/subtype và thời điểm xảy ra sự cố.
- **Không** dùng notification history như nguồn “current subscription status”; Apple nhấn mạnh history phản ánh trạng thái tại thời điểm gửi notification gốc. Tra `Get All Subscription Statuses`/`Get Transaction History` để chốt hiện tại.

Nguồn: [Get Notification History](https://developer.apple.com/documentation/appstoreserverapi/get-notification-history).

### 25.2. Google Pub/Sub và Voided Purchases

Google không sử dụng App Store Notification History của Apple. Cần:

- Giám sát Pub/Sub topic, subscription, push auth, message delivery lag, nack/retry/dead-letter và retention.
- Khi còn message theo Pub/Sub retention, có thể replay qua cơ chế Pub/Sub thích hợp và vẫn dedupe.
- Khi event đã quá retention, audit **purchaseToken đã được ghi trong ledger** bằng `purchases.subscriptionsv2.get`.
- Với refund/chargeback/voided, sử dụng `Voided Purchases API` theo loại giao dịch/scope được hỗ trợ.
- Khi token cũ hết hợp lệ theo Store API lifecycle, dùng verified ledger/account recovery/restore, **không bịa trạng thái mới chỉ từ eventTimeMillis**.

### 25.3. Audit cadence là quyết định vận hành

| Resource | Trigger chính | Đối chiếu định kỳ minh họa |
| --- | --- | --- |
| Initial purchase đang pending verification | Client/server event | Retry sớm với backoff, giới hạn budget |
| Active auto-renew | Server notifications | Audit theo SLO/quota từng sản phẩm |
| Grace/hold | Notification/store state | Ưu tiên kiểm hơn active nếu access risk |
| Expired từ lâu | User restore/new purchase | Ít thường xuyên hơn |
| Refund/revocation | Event/voided API | Kiểm khi có dispute/audit |
| Inbox stuck hoặc DLQ | Queue monitoring | Sweeper định kỳ |
| Webhook outage | History/recovery events | Quét resource bị ảnh hưởng |

Chu kỳ quét là **chính sách riêng của sản phẩm**, không phải deadline Apple/Google bảo đảm. Tránh gọi Store API cho hàng triệu purchases mỗi phút, gây 429/quota/cost.

## 26. Dead-letter queue, retry và quy trình khôi phục

Một worker không nên retry vô hạn cùng lỗi schema hoặc credentials với tần suất cao. Sau một retry budget/threshold, chuyển trạng thái `NEEDS_OPERATOR_REVIEW` hoặc DLQ, nhưng **giữ source event/resource references** để phục hồi.

~~~text
Verified webhook -> INBOX_QUEUED
Reconcile job:
  FETCHING_STORE
  -> APPLIED / NO_CHANGE
  -> RETRYABLE (429, 5xx, timeout)
  -> BLOCKED_CONFIG (wrong credentials/app scope)
  -> NEEDS_ACCOUNT_BINDING
  -> SECURITY_QUARANTINE
  -> NEEDS_OPERATOR_REVIEW (repeated unknown failure)

Operator:
  read redacted metadata + verified ledger
  check current Store API state
  fix credentials/config/schema
  replay resource reconciliation, not blind grant
  inspect audit before/after
~~~

### 26.1. Retry policies phải phân loại rõ

- `429/5xx/timeout`: capped exponential backoff, jitter, `Retry-After` khi thích hợp.
- `401/403` do server credentials/scope: cảnh báo cấu hình/rotate key, không đánh user EXPIRED.
- `404`: có thể token không hợp lệ/đã hết thời gian tra hoặc resource không tồn tại; kiểm lineage/history, không tự grant.
- Unknown product/status: quarantine hoặc needs review, không map mặc định thành ACTIVE.
- DB transaction conflict: retry có bound với unique/lease CAS, không bypass constraints.
- Client/network offline: vẫn giữ backend ledger/outbox và UI pending/last verified.
- Store status không nhất quán theo thời gian: follow-up reconciliation, không set theo thứ tự arrival.

### 26.2. Admin replay nên từ authoritative resource

Nút quản trị có thể là “Reconcile purchase resource P” với role, MFA/audit và rate limits. Việc replay nguyên webhook tới HTTP ingress hữu ích cho điều tra pipeline, nhưng quyền lợi phải được tính từ Store API/verified ledger. Tránh một lệnh `markPremium(true)` không có expiry/source/audit.

### 26.3. Đừng gửi lại event vô hạn sau khi webhook đã ACK

Khi ingress đã durable-commit, sau đó Store API timeout là lỗi **worker**, không cần buộc Apple/Google retry cùng HTTP webhook. Worker nội bộ xử lý tiếp, giảm delivery storm. Nếu queue publish failed, transactional outbox/sweeper khôi phục từ DB.

## 27. Observability: đo hội tụ trạng thái, không chỉ đếm webhook 200

| Metric | Mục đích | Chú ý |
| --- | --- | --- |
| `ingressAcceptedTotal{provider}` | Valid notifications đã commit | Không token/PII label |
| `ingressDuplicateTotal` | Dedupe/retry rate | Duplicate có thể bình thường |
| `invalidSignatureTotal` | JWS/JWT security issues | Không log raw signedPayload |
| `notificationArrivalLag` | Độ chậm từ signedDate/eventTime | Đồng hồ/semantics khác nhau |
| `reconcileQueueDepth` | Resources còn dirty | Theo provider/app |
| `oldestUnprocessedAge` | Phát hiện stuck | Dùng SLO |
| `storeAPI429/5xx/timeout` | Quota/outage | Alert nếu diện rộng |
| `reconcileLatencyP95` | Tốc độ xử lý | Measure from received→verified |
| `staleFenceRejectedTotal` | Có stale worker writes bị chặn | Nếu nhiều, xem worker lease |
| `entitlementDriftDetected` | Audit phát hiện sai giữa ledger và current store | Priority incident |
| `accountOwnerConflictTotal` | Claim từ user khác | Không log email |
| `logicalTransitionsApplied` | Side effects thật | Khác số webhook |
| `historyGapCount` | Sự kiện bị thiếu | Điều tra recovery |
| `DLQDepthByReason` | Mức độ cần operator | Hạn chế raw payload access |

### 27.1. Trace một giao dịch mà không lộ token

Dùng `traceId`, provider/environment/appId, opaque `purchaseRef`, eventId fingerprint, generation, HTTP class, verifiedAt, previous/next domain status và reason code. Raw Google purchase token, Apple signed JWS, bearer token/email, payment data và order IDs nên hạn chế ACL/retention; không đặt chúng vào metric labels hoặc crash analytics.

### 27.2. Alert các lỗi nghiêm trọng

- Queue desired > processed tồn tại quá lâu hoặc DLQ tăng.
- API 401/403 đồng loạt do service account/Apple JWT signer lỗi.
- Resource verified REVOKED nhưng entitlement vẫn ACTIVE.
- Worker fencing rejects tăng bất thường do leases hết hạn.
- Mỗi renew dẫn đến 2 email/grant vì thiếu downstream idempotency.
- Sandbox event vào Production grant hoặc package/bundle mismatch.
- Token account ownership conflict bất thường.
- Notification history cho thấy thiếu events dù webhook 200.
- Người dùng mua thành công nhưng entitlement lâu không hội tụ sau SLO nội bộ.

## 28. Kiểm thử có kiểm soát: fake Store, sandbox và lỗi vận hành

Không cần thực hiện giao dịch tiền thật để kiểm thứ tự event. Chia các tầng:

| Tầng | Kiểm | Bằng chứng |
| --- | --- | --- |
| T1 — Pure/unit | Fake events/store states/clock/reducers | Thứ tự không đổi verified final state |
| T2 — Backend integration | HTTP ingress/JWS/JWT/unique DB/leases/queue | Concurrent POST/crash/retry |
| T3 — Store sandbox | Apple Sandbox/test notifications, Google license test/RTDN | Payload schema, store auth/lifecycle |
| T4 — Mobile integration | BillingClient/StoreKit 2 + authenticated backend | Purchase claim/restore/UI/account |
| T5 — Operational drill | Store outage, queue outage, key rotation, history recovery | Runbook/metrics/SLO |

**Sandbox khác production:** Apple docs nêu notification retries V2 production theo lịch, không có retry giống vậy ở sandbox. Vì thế dùng fault injection để mô phỏng lost ACK, duplicate và network disorder; không dựa vào việc sandbox tự gửi đủ mọi lần.

### 28.1. Fake Store phải thay đổi theo thời điểm query

~~~text
FakeStore resource P:
  ACTIVE at t0
  GRACE at t1
  ACTIVE again at t2
  REVOKED at t3

Delivery (unordered):
  event t2 arrives first
  event t1 arrives second
  event t0 arrives last

Expected:
  each distinct event stored once
  notification type does NOT directly set entitlement
  reconciliation queries current FakeStore state
  stale response cannot overwrite newer verified state
  after t3 final entitlement is REVOKED
~~~

Nếu fake store luôn trả ACTIVE cho mọi event, unit test dễ pass dù hệ thống không có fencing/lease và sẽ sai khi API response đến đảo thứ tự. Kết hợp fake clock, controlled HTTP response delay, DB concurrency tests.

### 28.2. Không tắt chữ ký cho bản Release chỉ để dễ test

- Unit có thể mock verifier trả verified/unverified, nhưng chỉ chứng minh code flow.
- Integration phải kiểm JWS signature/certificate chain, Apple app/environment và Pub/Sub JWT issuer/audience/service account.
- Test một attacker gửi fake `eventId` thật trước: verified inbox không được bị chiếm.
- Dùng test notification/sandbox và chính sách trust phù hợp, không ship `SKIP_JWS_VERIFY=true`.
- Khi Apple/Google thay certificate/key, có rotation/recovery test; không dùng một key cố định hardcode lâu dài.

## 29. Unit test tính không phụ thuộc thứ tự thông báo

Code TypeScript sau là **pure demonstrator**, không có mạng/Store API thật: từ fake current state, mỗi event chỉ là tín hiệu cần đọc lại.

~~~typescript
type TestEvent = {
  id: string;
  resource: string;
  kind: "RENEWED" | "CANCELED" | "ON_HOLD";
};

type VerifiedState =
  "ACTIVE" | "GRACE" | "ON_HOLD" | "EXPIRED";

function reconcileFromFakeStore(
  events: TestEvent[],
  fakeStore: Map<string, VerifiedState>
) {
  const seen = new Set<string>();
  const output = new Map<string, VerifiedState>();

  for (const e of events) {
    if (seen.has(e.id)) continue;
    seen.add(e.id);

    // The event type is not an assignment.
    const verified = fakeStore.get(e.resource);
    if (verified !== undefined) {
      output.set(e.resource, verified);
    }
  }

  return { distinctEventCount: seen.size, output };
}

const events: TestEvent[] = [
  { id: "e-cancel", resource: "P", kind: "CANCELED" },
  { id: "e-renew", resource: "P", kind: "RENEWED" },
  { id: "e-hold", resource: "P", kind: "ON_HOLD" }
];

const fakeStore = new Map<string, VerifiedState>([
  ["P", "ACTIVE"]
]);

const a = reconcileFromFakeStore(events, fakeStore);
const b = reconcileFromFakeStore(
  [...events].reverse(), fakeStore
);

if (a.output.get("P") !== "ACTIVE" ||
    b.output.get("P") !== "ACTIVE" ||
    a.distinctEventCount !== 3 ||
    b.distinctEventCount !== 3) {
  throw new Error("Event ordering changed verified state");
}
~~~

**Giới hạn:** đây chưa phải backend production: chưa verify webhook, Store API/network, DB transaction, account binding, lease/fencing hay downstream side effects. Tầng T2/T3 phải kiểm các phần đó.

### 29.1. Stale response race

~~~text
E1 commits: desiredGeneration=4.
W1 claims P fence=11, fetch returns ACTIVE.
W1 pauses before DB commit.
E2 commits: desiredGeneration=5.
W1 lease expires; W2 claims fence=12.
W2 fetch returns REVOKED and commits.
W1 resumes and tries ACTIVE under fence=11.

Expected:
  W1 conditional update affects zero rows.
  W1 cannot re-grant.
  P remains REVOKED.
~~~

Test cần database transaction/fencing hoặc test double CAS chính xác, không thể giải bằng `sort(events, eventTime)`.

### 29.2. Event mới giữa một API call

~~~text
t0 desired=5, W1 claims target=5.
t1 W1 calls Store API.
t2 new event commits desired=6.
t3 W1 response arrives.
t4 W1 commits processed=5 only.
t5 worker/sweeper sees desired=6 > processed=5.
t6 new Store API lookup covers event at t2.
~~~

Nếu worker ở t4 đánh `processed=6`, nó có thể bỏ sót một thay đổi chưa được Store query sau thời điểm event mới. Phải giữ dấu dirty cho tới khi lần đối chiếu phù hợp hoàn thành.

## 30. Ma trận regression cho webhook và entitlement

| ID | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| TC01 | Apple cùng notificationUUID POST hai lần | Inbox một row, các response an toàn |
| TC02 | Google cùng messageId redelivered | Inbox một row |
| TC03 | Google logical event duplicate với messageId mới | Resource-level coalesce, không double grant |
| TC04 | Hai POST đồng thời cùng event ID | Unique constraint ngăn race |
| TC05 | DB down trước inbox commit | HTTP retryable, không ACK giả |
| TC06 | Inbox commit nhưng response mất | Retry phát hiện duplicate |
| TC07 | DB commit nhưng broker enqueue fail | Transactional outbox/sweeper |
| TC08 | Apple JWS không verify | Không mutate verified inbox/entitlement |
| TC09 | Pub/Sub JWT audience sai | Reject, no grant |
| TC10 | Google packageName không khớp | Reject event/resource |
| TC11 | Apple Sandbox vào Prod | Không cấp quyền Prod |
| TC12 | Apple signedDate cũ đến sau | Không overwrite verified current state |
| TC13 | Google eventTimeMillis cũ đến sau | Query current state |
| TC14 | CANCELED vẫn trong paid period | Giữ quyền tới verified expiry |
| TC15 | Renew sau user re-enable | ACTIVE/current expiry từ store |
| TC16 | Grace period | Áp Store grace policy đúng |
| TC17 | Account hold | Không blind grant |
| TC18 | Refund/revoke | Thu hồi nguồn grant bị revocation |
| TC19 | Late renew sau refund | Không regrant từ event cũ |
| TC20 | Upgrade tạo linkedPurchaseToken | Kiểm chain và owner |
| TC21 | Apple transactionId mới, original cũ | Distinct tx, one lineage |
| TC22 | B claim purchase bound A | Deny/flag, no silent transfer |
| TC23 | A logout/B login, webhook A đến | Update account A only |
| TC24 | Play EXPIRED nhưng Apple ACTIVE | Giữ grant Apple nếu policy cho phép |
| TC25 | Store API HTTP 429 | Backoff, không false revoke |
| TC26 | Store API HTTP 500/timeout | Pending, bounded last-known policy |
| TC27 | Store API 404 token cũ | Investigate linkage/retention |
| TC28 | Unknown notification type | Quarantine/reconcile, no blind grant |
| TC29 | Worker crash sau claim | Lease expiry/reprocess |
| TC30 | Event mới giữa Store API fetch | Desired generation vẫn dirty |
| TC31 | Old worker commit sau worker mới | Fence rejects stale write |
| TC32 | API responses đảo thứ tự | Serial/CAS + recheck |
| TC33 | Restore purchase trên máy khác | Verify then account bind policy |
| TC34 | Android purchase PENDING | Không paid access |
| TC35 | Google purchase ack vs Pub/Sub ack | Hai bước độc lập |
| TC36 | iOS Transaction.finish vs webhook ACK | Hai bước độc lập |
| TC37 | Apple notification history có event thiếu | Trigger current-state reconciliation |
| TC38 | Google Pub/Sub retention gap | Audit known tokens |
| TC39 | Consumable event được gửi lại | Một credit grant/verified transaction |
| TC40 | Invalid JWS dùng event ID thật | Không poison inbox |
| TC41 | Same verified ID, khác payload digest | Integrity incident |
| TC42 | DLQ replay sau fix | Không double side effect |
| TC43 | 100 events cùng resource/phút | Coalesce, rate limit Store API |
| TC44 | Hết hạn nhưng thiếu notification | Periodic audit catches |
| TC45 | App offline khi renew | Backend vẫn chính xác, client sync lại |
| TC46 | Hủy auto-renew nhưng kỳ còn hiệu lực | Access vẫn còn đến verified expiry |
| TC47 | Store API query ở lúc eventual consistency | Retry/follow-up, no permanent false state |
| TC48 | Apple history 21 bản ghi | Pagination qua nhiều pages |
| TC49 | Google push 202 accepted then processing crash | Durable inbox recovery |
| TC50 | Token replay khác tenant | Không cấp quyền, audit |
| TC51 | Notification type đổi theo API version | Forward-compatible safe classification |
| TC52 | Subscription có nhiều line items | Entitlement theo product/expiry đúng |
| TC53 | Khách có hai grants độc lập | Recompute chứ không ghi đè boolean |
| TC54 | Outbox email replay | Transition side effect deduped |
| TC55 | Store API credentials hết hạn | Config alert, không đánh tất cả expired |

### 30.1. Mỗi ca E2E kiểm những gì?

Đừng chỉ assert “webhook trả HTTP 200”. Kiểm: nguồn đã xác thực, inbox có unique row, reconciliation generation/lease, Store API gọi đúng resource, verified ledger, owner account, entitlement projection/expiry, audit transition, downstream side effects và trạng thái UI Android/iOS. Với ca duplicate, kiểm **số lần grant/credit/email** chứ không chỉ số rows ở inbox.

### 30.2. Không cần thử mọi lỗi bằng thanh toán thật

T1/T2 có thể dựng duplicate/out-of-order/ACK lost/concurrency hoàn toàn bằng fixtures và fake Store. T3 dùng sandbox để kiểm schema/permissions/SDK thực. Các ca security/quota/large volume cần controlled environment; không gửi 100 giao dịch hoặc gọi thật vô hạn vào Google/Apple production để “stress test”.

## 31. Case study FieldNotes: hai luồng cửa hàng độc lập

Bối cảnh: user-A mua `FieldNotes Pro` qua một cửa hàng trên mỗi trace độc lập. Backend có quyền cấp chức năng `PDF_EXPORT`. User-B là tài khoản khác, **không được nhận quyền của user-A** khi restore/token được gửi lại.

**Hai trace Apple/Google dưới đây là hai bộ dữ liệu kiểm thử RIÊNG**, không cộng dồn giao dịch và không gộp số lần gia hạn giữa hai store. Mọi thời gian/tháng/ID đều giả định để luyện cách suy luận.

### 31.1. Trace Apple — các thông báo đảo thứ tự qua nhiều kỳ

| Event ID (`notificationUUID` giả) | Thời điểm sự kiện | Loại minh họa | Verified Store state tại sự kiện |
| --- | --- | --- | --- |
| `apple-e1` | 2027-01-01 09:00 | `SUBSCRIBED` | Active tới 2027-02-01 |
| `apple-e2` | 2027-01-10 10:00 | Auto-renew off | Active, auto-renew tắt |
| `apple-e3` | 2027-01-12 10:00 | Auto-renew on | Active, auto-renew bật |
| `apple-e4` | 2027-02-01 09:00 | `DID_RENEW` | Active tới 2027-03-01 |
| `apple-e5` | 2027-02-02 10:00 | `REFUND` kỳ hiện tại | Verified revoked; các kỳ trước đã hết |

Để đơn giản, tất cả thuộc chuỗi `originalTransactionId=ios-original-204`, trong khi renewal có `transactionId` riêng. Mẫu này mô tả **trạng thái cửa hàng giả**; không khẳng định tên mọi subtype hoặc ngày gia hạn được StoreKit Sandbox phát theo lịch trên.

**Thứ tự HTTP thực nhận tại backend**:

~~~text
2027-02-01 09:02  apple-e4 arrives (DID_RENEW).
2027-02-01 09:03  apple-e2 arrives late (auto-renew off).
2027-02-01 09:04  apple-e4 retry arrives again.
2027-02-01 09:05  apple-e3 arrives late (auto-renew on).
2027-02-02 10:01  apple-e5 arrives (REFUND/revocation).
2027-02-02 10:05  apple-e1 arrives extremely late.
~~~

**Kết quả mong đợi từng giai đoạn:**

- Ngay sau `apple-e4`, `Get All Subscription Statuses` xác minh active tới 2027-03-01 → entitlement `ACTIVE`.
- `apple-e2` đến sau không được tắt Pro, vì trạng thái đã xác minh ở thời điểm query vẫn active (event nói về auto-renew **lịch sử**, không phải lệnh revoke).
- `apple-e4` được giao lại với **cùng notificationUUID** → inbox unique key, không có transition thứ hai.
- `apple-e3` đến sau cũng chỉ yêu cầu kiểm current, không thay quyền nếu không có thay đổi mới.
- Sau `apple-e5`, API/verified transaction info cho thấy kỳ đang active đã bị revoked, kỳ trước đã hết → entitlement không còn `PDF_EXPORT` nếu không có grant khác.
- `apple-e1` muộn sau `apple-e5` không được cấp quyền trở lại từ snapshot cũ. Tra current Apple state/transaction revocation trước khi quyết định.

**Không dùng công thức “event nhận cuối thắng”.** Với sequence trên, nếu lấy HTTP arrival làm thứ tự business, bản ghi cuối `apple-e1` có thể khiến user nhận lại Pro dù kỳ đã bị hoàn tiền.

### 31.2. Trace Google — grace → hold → recovered, rồi auto-renew bị tắt

| Event ID (`messageId` giả) | Store event time | RTDN type | Verified status liên quan |
| --- | --- | --- | --- |
| `play-g1` | 2027-04-01 08:00 | `SUBSCRIPTION_IN_GRACE_PERIOD` | Grace trong giai đoạn thu tiền thất bại |
| `play-g2` | 2027-04-08 08:00 | `SUBSCRIPTION_ON_HOLD` | On hold sau grace |
| `play-g3` | 2027-04-12 08:00 | `SUBSCRIPTION_RECOVERED` | Active sau khi thanh toán phục hồi |
| `play-g4` | 2027-04-15 08:00 | `SUBSCRIPTION_CANCELED` | Auto-renew off, paid period còn hiệu lực |

Giả sử `purchaseToken=play-token-204` cho subscription chain, sau recovery current expiry được verified là `2027-05-12 08:00`. **Đây là giá trị giả định của fake Store**; không có công thức “recovered luôn thêm đúng 30 ngày” áp cho mọi base plan.

**Thứ tự giao nhận**:

~~~text
Apr 12 08:01 play-g3 (RECOVERED) arrives first.
Apr 12 08:03 play-g1 (GRACE) arrives late.
Apr 12 08:04 play-g2 (ON_HOLD) arrives late.
Apr 12 08:05 play-g3 same messageId retry.
Apr 15 08:01 play-g4 (CANCELED) arrives.
~~~

**Kỳ vọng:**

- Khi nhận `g3` và query `subscriptionsv2.get`, status current ACTIVE → cấp Pro.
- `g1`/`g2` đến muộn không làm backend chuyển `GRACE`/`ON_HOLD` nếu Store API vẫn trả ACTIVE.
- Retry `g3` không tạo logical grant thứ hai.
- `g4` sau đó xác minh `SUBSCRIPTION_STATE_CANCELED`, expiry 2027-05-12; đây là **tắt auto-renew**, nên `PDF_EXPORT` vẫn được cấp tới expiry khi không có refund/revoke.
- Nếu một **voided/revoked purchase** được xác minh sau đó, xử lý từ verified record, không dùng current CANCELED để bỏ qua revocation.

### 31.3. Mô hình ghi nhận dữ liệu sau hai traces

| Trường | Apple trace riêng | Google trace riêng |
| --- | --- | --- |
| Notification unique key | `APP_STORE/PROD/apple-eX` | `GOOGLE_PLAY/PROD/play-gX` |
| Resource key | `ios-original-204` và subscription group | `play-token-204` và linked token chain |
| Store query | `Get All Subscription Statuses` / transaction info | `purchases.subscriptionsv2.get` |
| Account owner | `user-A` | `user-A` |
| Duplicate count | Retry `apple-e4` là duplicate | Retry `play-g3` là duplicate |
| Late event effect | Không re-grant sau refund | Không đảo ACTIVE thành old HOLD |
| Final access | Denied sau verified revocation | Allowed tới paid expiry sau cancel |
| User-B | Không được claim cùng giao dịch | Không được claim token |

**Đừng cộng kết quả Apple “denied” với Google “allowed” thành một entitlement chung trong case này.** Hai trace là độc lập. Nếu một sản phẩm thật cho một account có **cả hai purchases hợp lệ**, aggregation policy sẽ tính tất cả grant sources theo ledger (mục 17).

### 31.4. Xử lý DB outage trong case

Giả sử `play-g3` tới lúc DB mất kết nối:

~~~text
08:01 Webhook authenticated; DB insert fails.
08:01 Server does NOT return a successful Pub/Sub ack.
08:10 Pub/Sub redelivers the same messageId.
08:10 DB recovers; inbox row + desired work commit.
08:10 HTTP 200 acknowledges durable acceptance.
08:11 Reconciliation queries current Store ACTIVE.
08:11 Entitlement owner user-A becomes ACTIVE.
~~~

Nếu response 200 của lần 08:10 bị mất, Pub/Sub có thể redeliver một lần nữa: unique key xử lý mà không đổi entitlement lần thứ hai. **Không có lúc nào worker sử dụng account B đang foreground trên điện thoại để gán chủ sở hữu**.

### 31.5. Acceptance cho bài case study

- Event IDs dedupe đúng provider/environment.
- JWS/JWT/source/app environment verified trước inbox.
- Ingress trả success sau durable commit, không cần đợi Store API.
- Event cũ đến sau không ghi đè current state.
- Google canceled nhưng chưa expired vẫn giữ access.
- Apple refund của grant cuối dẫn tới revoke entitlement.
- Account A/B không cross-bind/transfer tự động.
- Token/transaction renew/linked chain được xử lý hợp lệ.
- Lost HTTP ACK không mất event.
- Concurrent stale workers bị fence.
- Có audit reason, verifiedAt/expiry và UI đúng trên Android/iOS.
- Không tạo side effect kép khi retry.
- Không trộn hai traces hoặc cộng thời gian giữa các cửa hàng.

## 32. Bài tập thực hành

Các bài dưới đây dùng **đúng hai traces độc lập** ở mục 31, trừ nơi có ghi một tình huống giả định mới. Không cộng doanh thu, expiry hoặc số notification IDs giữa Apple và Google.

### Bài A — Ba loại định danh

Một Google RTDN có `messageId=play-g3`, `purchaseToken=play-token-204` và `packageName=com.example.fieldnotes`. Một Apple V2 notification có `notificationUUID=apple-e4`, `transactionId=ios-tx-505` và `originalTransactionId=ios-original-204`. Hãy chỉ ra key nào dùng cho event dedupe, key nào dùng Store API lookup và key nào liên hệ subscription chain.

### Bài B — Bao nhiêu thông báo Apple thực sự khác nhau?

Trace Apple nhận sáu HTTP POST theo thứ tự `e4,e2,e4,e3,e5,e1`. Có bao nhiêu **notificationUUID khác nhau** và bao nhiêu lần retry trùng ID? Có thể khẳng định đó là số lượng renewal transactions không?

### Bài C — Google có bao nhiêu unique message IDs?

Trace Google nhận `g3,g1,g2,g3,g4`. Tính số HTTP deliveries và unique Pub/Sub message IDs. Nếu một event giống g3 được publish với `messageId=g5`, unique transport IDs thay đổi thế nào? Có được cấp Pro thêm lần nữa không?

### Bài D — Apple event đến trễ sau refund

`apple-e5` xác minh refunded/revoked, sau đó `apple-e1` (SUBSCRIBED cũ) mới đến. Nếu current Store API vẫn xác minh revoked, final entitlement là gì? Vì sao sort nhận/`signedDate` không đủ thay Store API?

### Bài E — Google CANCELED nhưng chưa hết hạn

Store API trả `SUBSCRIPTION_STATE_CANCELED` và expiry `2027-05-12 08:00`, hiện thời gian là `2027-04-15 08:02`. Nếu không có refund/revocation/grant khác, user-A có còn quyền không? Auto-renew còn bật không?

### Bài F — Phân biệt webhook ACK và purchase ACK

Một endpoint Google Pub/Sub push trả HTTP 200, nhưng Android purchase mới chưa được acknowledged theo Billing Library. Có phải Google Play đã nhận purchase acknowledgment không? Hai bước nào cần kiểm riêng?

### Bài G — Apple JWS chỉ Base64URL decode

Một lập trình viên đọc `notificationUUID` từ phần payload JWS bằng Base64URL decode nhưng không verify signature/chain, rồi INSERT vào inbox unique. Nêu hậu quả nếu attacker gửi UUID trùng với event thật trước.

### Bài H — Pub/Sub JWT hợp chữ ký nhưng sai audience

Một HTTP request chứa JWT hợp lệ do Google ký nhưng `aud` không khớp endpoint FieldNotes. Backend có nên nhận event không? Cần kiểm thêm gì ngoài `aud`?

### Bài I — DB xuống giữa request

Endpoint đã verify nguồn, nhưng PostgreSQL transaction insert inbox thất bại. Có được trả `200 OK` rồi tự hy vọng xử lý sau không? Phân biệt tình huống DB commit rồi HTTP response mất.

### Bài J — Transaction atomicity

Worker insert inbox thành công, nhưng publish message lên broker thất bại. Nếu endpoint đã trả success, có thể mất event không? Thiết kế `transactional outbox` hoặc DB-backed dirty row thế nào?

### Bài K — Event mới khi đang fetch

Từ `desiredGeneration=5`, worker W1 đang query Store. Event mới commit `desiredGeneration=6`. Khi W1 trả về, nó nên đánh `processedGeneration` tối đa bao nhiêu? Ai sẽ xử lý generation 6?

### Bài L — Worker cũ ghi sau worker mới

W1 giữ `fence=11`, W2 sau lease expiry giữ `fence=12` và đã commit REVOKED. W1 muốn ghi ACTIVE. Điều kiện SQL nào phải từ chối W1, và vì sao chỉ dùng local mutex trong process chưa đủ?

### Bài M — CANCELED khác REVOKED

Một thuê bao Apple user tắt auto-renew nhưng còn paid period; một giao dịch khác bị refunded và revoked. Nêu sự khác nhau về quyền access, expiry và audit.

### Bài N — Grace, billing retry và account hold

So sánh Google `IN_GRACE_PERIOD`, `ON_HOLD` và Apple `Billing Grace Period`, `Billing Retry`. Vì sao không thể map mọi state này thành boolean “premium=true”?

### Bài O — Linked purchase tokens

Một Google upgrade tạo token mới `T2` với `linkedPurchaseToken=T1`; T1 đã gắn account A. B gửi T2 tới claim endpoint. Những bước verify/owner checks nào cần có trước khi quyết định gắn T2?

### Bài P — Restore từ thiết bị mới

User A mua trên iOS, sau đó user B đăng nhập FieldNotes trên iPhone và bấm Restore Purchases. StoreKit currentEntitlements thấy transaction cũ. Có được chuyển purchase sang B tự động không? Quy trình UX/backend ra sao?

### Bài Q — Consumable credits

Một consumable mua 100 credits gửi ba notifications hoặc callbacks lặp. Nếu app cộng 100 credits mỗi lần, còn bao nhiêu credits sau ba messages? Kết quả **đúng** theo unique verified transaction là bao nhiêu, chưa xét user tiêu?

### Bài R — Hai nguồn grant độc lập

Account A có Play expired, App Store active. Một RTDN Play expired đến muộn. Nếu product cho phép cả hai nguồn cấp Pro, entitlement cuối là gì? Vì sao cách `account.isPro=false` khi Play expires là sai?

### Bài S — API 429

Apple/Google Store API trả 429 trong khi webhook đã được lưu bền. Ingress nên trả HTTP gì cho webhook trước đó, worker nên làm gì? Có nên ghi `EXPIRED` vì không query được?

### Bài T — Notification history không phải current

Apple Get Notification History trả event từ ba tuần trước có status `ACTIVE`; Get All Subscription Statuses hiện trả `EXPIRED`. Backend phải dựa vào dữ liệu nào để cấp quyền? History còn hữu ích vào việc gì?

### Bài U — UI đang chờ xác minh

Android BillingClient báo PURCHASED nhưng backend API verify tạm timeout. UI nên hiện gì? Khi nào `Transaction.finish` của StoreKit 2 được gọi trong một luồng tương tự, và vì sao finish khác việc cấp quyền?

### Bài V — Notification unknown type

App nhận một notificationType Google/Apple mới chưa có trong enum. Có nên reject tất cả, bỏ qua vĩnh viễn hay tự coi như PURCHASED? Đề xuất forward-compatible flow an toàn.

### Bài W — Đo chất lượng vận hành

Webhook success 99,99% nhưng 5% entitlement sai so với Store API. Chỉ số nào cần ưu tiên sửa? Nêu ba metric khác ngoài ingress success rate để tìm lỗi.

### Bài X — Thiết kế test tổng hợp

Chọn ít nhất 12 ca từ ma trận mục 30 để kiểm dedupe, order, signed payload, token binding, API outages, stale workers, restore, refund, grace và customer UI; gán T1/T2/T3/T4/T5.

### Bài Y — Một event Apple V2 duy nhất hay nhiều deliveries?

Apple gửi lại cùng `notificationUUID` sau khi không nhận HTTP 200, nhưng `signedDate` trong payload không đổi. Backend có được tạo một entitlement transition mới vì `receivedAt` mới hơn không? Tại sao?

### Bài Z — Review kiến trúc “cập nhật theo notificationType”

Một đội đang triển khai ba lệnh: `RENEWED -> premium=true`, `CANCELED -> premium=false`, `REFUND -> premium=false`, không có inbox, Store API lookup hoặc account binding. Hãy viết **bốn cải tiến ưu tiên cao nhất** trước khi phát hành.

## 33. Đáp án gợi ý tự đối chiếu

<details>
<summary>Hiển thị đáp án và tiêu chí chấm A–Z</summary>

- **A:** Event dedupe: `play-g3` và `apple-e4` theo provider/environment; purchase lookup: Google `play-token-204`, Apple transaction ID; chain: Apple `ios-original-204`, Google linked tokens khi có. Package/bundle/environment và owner là phạm vi bắt buộc.
- **B:** Sáu HTTP deliveries, **5 unique notificationUUIDs** (e1–e5), một lần `e4` duplicate. Notification count không bằng renewal count vì notification có nhiều loại.
- **C:** Năm deliveries, **4 unique IDs** (g1–g4), g3 lặp. Nếu có g5, thành 5 unique transport IDs; resource-level coalescing/verified entitlement không tạo grant thứ hai.
- **D:** Final revoked/denied nếu không có grant khác. `e1` chỉ là historical event, Store API/transaction info hiện tại là nguồn xác minh; signedDate giúp so snapshot cùng transaction nhưng không là quyền cuối toàn hệ thống.
- **E:** Có quyền đến verified paid expiry `2027-05-12 08:00` nếu store/policy xác nhận và không revoked; auto-renew đã tắt.
- **F:** Không. HTTP 200 chỉ Pub/Sub ack. Purchase acknowledgement cần xử lý riêng qua BillingClient/Developer API đúng lifecycle sau verified purchase; không acknowledge pending.
- **G:** Attacker có thể pre-insert `notificationUUID` giả, khiến event thật gặp unique conflict và bị bỏ qua; verify JWS/source/app trước khi chiếm key.
- **H:** Reject; kiểm JWT signature, issuer, expiry, expected service account identity/email, subscription/topic authorization và packageName; vẫn phải verify purchase bằng Developer API.
- **I:** DB chưa commit → retryable HTTP response, không ACK giả. DB đã commit nhưng HTTP response mất → redelivery được dedupe, return success.
- **J:** Có thể mất wake-up nếu broker là nguồn duy nhất. Commit inbox + resource dirty/outbox trong **cùng transaction**; sweeper/worker scan DB và enqueue lại.
- **K:** W1 xử lý tối đa generation **5**. Generation 6 phải còn desired > processed và được một worker/sweeper khác đối chiếu.
- **L:** `WHERE lease_owner=:runId AND fencing_token=:fence` conditional update trong cùng transaction với ledger; local mutex không bảo vệ workers ở process/pod khác hoặc sau crash.
- **M:** Hủy auto-renew thường giữ quyền tới paid expiry; refunded/revoked thu hồi grant bị ảnh hưởng, dựa verified status/revocationDate; audit reason khác.
- **N:** Grace có thể được Store cho tiếp tục quyền; hold/billing retry không grace có thể không còn quyền. Cần state-specific policy/expiry, không map boolean mù.
- **O:** Verify T2 bằng subscriptionsv2.get, kiểm package/product/state, linked T1, owner A, consistency và transfer policy; không để B claim A token chỉ vì biết T2.
- **P:** Không tự transfer. Query Apple Store API/verified transaction, check binding A/B, hiển thị restore/account mismatch, dùng authorized transfer/support policy và audit nếu cho phép.
- **Q:** Code sai cộng **300 credits**; kết quả đúng của một verified consumable transaction là **100 credits**, không xét tiêu dùng.
- **R:** Pro vẫn ACTIVE nhờ App Store grant, nếu product aggregation policy cho phép. Không một event Play ghi đè toàn bộ entitlement từ nguồn khác.
- **S:** Ingress trả success sau durable accept theo provider; worker backoff/jitter/Retry-After và giữ pending, **không gán EXPIRED** khi API unavailable.
- **T:** Dùng current verified `Get All Subscription Statuses` là EXPIRED; history để tìm missed notifications/gaps/triage, không làm entitlement state hiện tại.
- **U:** UI “Đang xác minh/Đã ghi nhận giao dịch, chưa thể xác nhận quyền” và retry. `Transaction.finish` sau khi xử lý/bàn giao transaction bền vững theo StoreKit policy; không phải server notification ACK hoặc bằng chứng cấp Pro.
- **V:** Parse forward-compatible, verify source, lưu event, classify unknown và reconcile nếu có purchase reference; alert/quarantine nếu không xác định, không blind grant.
- **W:** Ưu tiên **entitlement correctness/convergence**, vì webhook 200 không đảm bảo quyền đúng. Theo dõi drift, oldestUnprocessedAge, queue depth, store API errors, account conflicts, stale fences.
- **X:** T1 event-order/entitlement, T2 unique DB/JWT/JWS/leases, T3 sandbox payload, T4 mobile restore/UX, T5 outages/history/DLQ. Chọn ít nhất 12 ca có kết quả cụ thể.
- **Y:** Không: retry giữ cùng notificationUUID và signedDate; receivedAt khác không phải transition mới. Unique event inbox + verified current state chặn replay.
- **Z:** (1) Xác thực source, (2) durable dedupe inbox+work in transaction, (3) query Store API và compute entitlement theo verified state, (4) account binding/ledger+retry/concurrency/audit. Bổ sung tests order/refund/grace trước release.

</details>

### 33.1. Tự chấm theo bất biến

Một lời giải đạt phải phân biệt được:

- **Cùng event ID**: không enqueue/grant vô ích lần thứ hai.
- **Event ID khác nhưng cùng resource**: có thể coalesce, song không được bỏ sót chuyển trạng thái.
- **Event đến sai thứ tự**: không ghi đè verified state từ nguồn cũ.
- **Store API unavailable**: chưa xác minh, không tự suy đã hủy/đã mua.
- **User binding conflict**: không tự chuyển quyền giữa các tài khoản.
- **Reconcile done**: có transaction/ledger/audit và UI đúng, không chỉ HTTP webhook 200.

## 34. Anti-patterns và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| `notificationType=CANCELED` thì `premium=false` | Thu hồi quyền kỳ đã thanh toán | Query current store state và expiry |
| `RENEWED` đến cuối thì luôn grant | Regrant sau refund vì event đến muộn | Verified current state, revocation checks |
| Dùng `receivedAt` quyết định latest transaction | Sai thứ tự mạng | Reconciliation theo nguồn Store |
| Dùng `eventTimeMillis` làm global version | Các lineage/fields khác semantics | Không coi timestamp là authoritative entitlement |
| Apple `signedDate` làm toàn bộ trạng thái quyền | Snapshot cũ/khác transaction | Store API status, ledger |
| Dùng Google `purchaseToken` làm event ID | Nhiều events bị bỏ | Pub/Sub messageId cho event; token cho resource |
| Dùng Apple `transactionId` làm notificationUUID | Bỏ events khác cùng giao dịch | notificationUUID chống delivery duplicate |
| Dùng `originalTransactionId` làm user identity | Purchase bị claim sai user | Backend binding/verify |
| Không có DB unique key cho event | Race duplicate concurrent POST | Composite UNIQUE + transaction |
| Chỉ check cache “seen” trong RAM | Restart mất dedupe | Persistent inbox |
| Accept ID trước verify JWS/JWT | Fake webhook poison event key | Authenticate before insert |
| Base64 Google data coi là ký | Có thể giả mạo | Pub/Sub OIDC JWT + Store API |
| Apple JWS chỉ decode, không verify | Fake signed payload được tin | Official verifier/trust chain |
| Bỏ qua appId/environment | Sandbox/prod hoặc app khác grant | Strict scope checks |
| Google RTDN tự có environment đáng tin giống Apple | Phân biệt test/prod sai | Dùng verified purchase + pipeline config |
| Trả webhook 200 khi DB không ghi được | Event mất vĩnh viễn | Durable commit then ACK |
| Store API 429 làm webhook 500 sau commit | Duplicate storm | Webhook ACK independent, worker backoff |
| Commit inbox rồi publish broker không transaction | Lost wake-up | Transactional outbox/dirty row + sweeper |
| Mỗi event tạo worker riêng không lock | Response race overwrite | Per-resource lease/fence |
| Worker cũ được ghi sau khi lease hết | Regrant stale state | Conditional fencing token check |
| Đánh processed tới desired mới nhất lúc commit | Mất event trong khi fetch | Processed ≤ claimed target generation |
| Event ID khác cùng resource đều gọi Store API ngay | Quota/429 | Coalescing + bounded work |
| Lấy “Store API timeout” là “expired” | Thu hồi quyền sai | Unknown/retry + last verified policy |
| Lấy “Store API timeout” là “active” | Mở quyền không bằng chứng | Bounded policy/retry, no blind grant |
| Không xử lý 401/403 Store credentials | Toàn bộ entitlement drift | Config alert, fix credentials |
| Không phân biệt canceled/expired/revoked | Hỏng business semantics | Domain state machine |
| Một `isPremium` boolean không nguồn | Grant độc lập bị overwrite | Source ledger + projection |
| Mua consumable event lặp thì cộng credit | Double credits | Unique verified transaction ID |
| Email gia hạn theo số webhook | Double emails | Transition outbox idempotency |
| Claim token thuộc A cho B khi logout | Cross-account entitlement leak | Owner binding, restore/transfer process |
| Client báo purchased thì unlock ngay | Pending/refunded/fake proof | Server verify Store API |
| Android quên purchase acknowledgement | Giao dịch có thể bị tự hoàn tiền | Acknowledge per Play lifecycle |
| Pub/Sub HTTP 200 coi là purchase acknowledgement | Sai API semantics | Tách hai ACKs |
| iOS `Transaction.finish()` coi là webhook ACK | Sai lifecycle | Tách StoreKit finish và server ingress |
| Lưu raw purchaseToken/JWS vào log | Lộ dữ liệu giao dịch | Encrypted ledger, fingerprints |
| Không lưu transaction history/receipt refs | Không giải thích được refund/dispute | Minimal audit ledger |
| Chỉ dựa Apple Notification History để kết luận current | History snapshot cũ | Get All Subscription Statuses |
| Chỉ dựa Store webhook, không restore/periodic audit | Thiếu event, drift kéo dài | Nhiều reconciliation triggers |
| Unknown notification type = PURCHASED | Grant sai do API mở rộng | Forward-compatible classification |
| Test chỉ theo thứ tự event “đúng” | Không thấy reordering bug | Permutations + concurrency |
| Test trên sandbox rồi hứa retry như production | False confidence | Fault injection + prod docs |
| Reprocess DLQ bằng `grantPremium(true)` | Side effect lặp/sai owner | Replay authoritative resource reconcile |
| Hủy Pro thì xóa luôn notes của user | Mất dữ liệu không liên quan | Tách data retention và access entitlement |

### 34.1. Không viết code “thắng theo timestamp” khi nguồn không có total order

Đôi khi nhóm thử giải bằng `if event.timestamp < lastTimestamp then ignore`. Đây là **một tối ưu phụ có thể hữu ích trong đúng phạm vi** (ví dụ Apple `signedDate` cho cùng transaction theo docs), nhưng không thay verified State API. Những sự kiện type khác, subscription lineage khác, refunds và eventual consistency có thể không cùng clock/version semantics. Nếu triển khai timestamp guard, phải mô tả rõ phạm vi, xử lý equal timestamp, clock skew và test.

### 34.2. Không lấy bản ghi receipt mới nhất theo arrival làm truth

Một `ORDER BY received_at DESC LIMIT 1` trên inbox không đại diện quyền hiện tại: inbox là **bảng transport**, không phải bảng verified purchases. Query account entitlements phải đọc **entitlement projection đã được server xác minh** hoặc chạy reconciliation nếu stale, không join trực tiếp notification types vào paywall.

## 35. Checklist trước khi phát hành

**Nguồn và xác thực**

- [ ] App Store V2 `signedPayload` được verify bằng thư viện/trust Apple phù hợp.
- [ ] JWS lồng nhau (transaction/renewal) chỉ dùng sau verify.
- [ ] Bundle ID, appAppleID khi cần, environment và product scope được kiểm.
- [ ] Google Pub/Sub push dùng authenticated JWT, kiểm signature/issuer/aud/expiry/service account.
- [ ] Google packageName/product/token được đối chiếu bằng Developer API.
- [ ] Sandbox và Production có routing, ownership và test policy riêng.
- [ ] Unknown notification type/version được xử lý forward-compatible, không blind grant.
- [ ] Không ghi purchase tokens, JWS, OAuth bearer hoặc PII vào logs.

**Idempotent inbox và delivery ACK**

- [ ] Có composite UNIQUE key trên `provider/environment/eventId`.
- [ ] Event ID không bị nhầm với purchase token/transaction ID.
- [ ] Dedupe chạy trong DB transaction; không chỉ Redis memory flag.
- [ ] Verify source trước khi chấp nhận event ID vào verified inbox.
- [ ] Duplicate same ID/digest không tạo work/side effects lần hai.
- [ ] Same ID/different digest được điều tra, không im lặng.
- [ ] Inbox + resource dirty/outbox intent commit atomically.
- [ ] Chỉ trả webhook success sau durable commit.
- [ ] Google Pub/Sub push success codes được hiểu riêng so với Apple 200–206.
- [ ] HTTP ACK lost/retry không tạo entitlement transition mới.
- [ ] Có recovery khi queue publish fail hoặc worker crash.
- [ ] Inbox payload/metadata retention và TTL có chính sách bảo mật.

**Reconciliation và concurrency**

- [ ] Google subscriptions query dùng `purchases.subscriptionsv2.get` cho tích hợp mới.
- [ ] Apple auto-renew status dùng `Get All Subscription Statuses` khi phù hợp.
- [ ] Non-subscription products dùng transaction/voided APIs thích hợp.
- [ ] App Store Notification History chỉ dùng hỗ trợ recovery/triage, không làm current state.
- [ ] Worker serial/coalesce theo resource key đúng scope/lineage.
- [ ] Có desiredGeneration/processedGeneration, xử lý event đến trong fetch.
- [ ] Có lease expiry và fencing token reject stale write.
- [ ] Store API query không giữ DB transaction xuyên network.
- [ ] Ledger+entitlement+audit commit trong một logical DB transaction.
- [ ] Worker chỉ mark processed cho event generation đã cover.
- [ ] Có scheduled sweeper cho lost wake-ups/stuck pending.
- [ ] Có backoff+jitter/rate limit cho 429/5xx.
- [ ] API unavailable không mặc định ACTIVE/EXPIRED.
- [ ] Có DLQ/operator runbook an toàn và audit replay.
- [ ] Có periodic reconciliation theo business SLO/quota.

**Entitlement và tài khoản**

- [ ] Canceled auto-renew khác expired/revoked trong domain model.
- [ ] Grace, on-hold, paused, pending purchase và billing retry có policy riêng.
- [ ] Expiry/line items/revocation được xem theo đúng product type.
- [ ] Google linkedPurchaseToken và Apple originalTransactionId được map hợp lệ.
- [ ] Một event không ghi đè các entitlement source khác.
- [ ] Refund/revocation chỉ thu hồi grant bị ảnh hưởng.
- [ ] Consumables có unique transaction ledger/credit grant.
- [ ] Purchase gắn account/tenant bằng verified proof và binding policy.
- [ ] Token của A không thể tự claim bởi B khi logout/login.
- [ ] Restore/account transfer có authentication, UX, audit, anti-abuse.
- [ ] Downstream notifications/email/credits có transition idempotency.
- [ ] User data retention độc lập với thời điểm quyền Pro hết.
- [ ] Account deletion/revocation tuân policy và không phục hồi quyền qua event cũ.

**Mobile Android/iOS**

- [ ] Android BillingClient phát hiện purchase, backend verify Store API.
- [ ] Pending purchase không cấp paid access trước khi thanh toán hoàn tất.
- [ ] Google purchase acknowledgement/consume theo lifecycle, không lẫn Pub/Sub ACK.
- [ ] iOS StoreKit 2 verified/unverified cases được xử lý.
- [ ] iOS Transaction.finish() có lifecycle riêng với App Store server notification ACK.
- [ ] Client gửi claim proof qua authenticated session, không chỉ tin transaction ID.
- [ ] Client đọc backend entitlement khi foreground/resume/restore.
- [ ] Cache offline có expiry/account scope/lastVerifiedAt.
- [ ] UI có “Đang xác minh”, “Đang hoạt động”, “Đã hủy gia hạn còn quyền”, “Hết hạn”, “Cần thanh toán”.
- [ ] Product/store policy hiện tại được đối chiếu khi phát hành; không hardcode pháp lý/cửa hàng cũ.

**Test/Release/Operations**

- [ ] Có test duplicate notificationUUID/messageId.
- [ ] Có test logical duplicates nhiều event IDs cùng resource.
- [ ] Có test event cũ đến sau renew/refund/recovered.
- [ ] Có concurrent POST/DB uniqueness, store API response race và stale fence.
- [ ] Có test DB commit failure vs lost HTTP ACK sau commit.
- [ ] Có test app/client account A/B binding và token replay.
- [ ] Có test 401/403/404/429/5xx từ Store API.
- [ ] Có test purchase PENDING, grace, hold, cancel, expire, revoke.
- [ ] Có test consumable double credit và entitlement đa nguồn.
- [ ] Có T3 sandbox/test notifications đúng cấu hình.
- [ ] Có T4 Android/iOS restore/foreground/offline UI tests.
- [ ] Có T5 outage/history recovery drill, không chỉ unit tests.
- [ ] Có metrics queue age, entitlement drift, API quota, signature rejects và owner conflicts.
- [ ] Alert/incident runbook cho webhook accepted nhưng entitlement chưa hội tụ.
- [ ] Kiểm Release configuration, production URLs, OAuth scopes, cert rotation và data retention.

## 36. Tổng kết

- **Notification là trigger, không phải business truth**. Google RTDN và App Store Server Notifications V2 có thể trùng, đến muộn, sai thứ tự hoặc bị bỏ sót.
- **Event identity khác purchase identity.** Dedupe bằng `messageId` của Pub/Sub và `notificationUUID` của Apple trong đúng provider/environment; purchaseToken/transactionId dùng để tra resource.
- **Xác thực nguồn trước chống trùng.** Apple JWS cần verify chữ ký và phạm vi app; Google Pub/Sub push cần verify OIDC JWT, sau đó xác minh giao dịch qua Developer API.
- **Lưu inbox bền trước webhook ACK.** Atomic inbox+dirty work intent giúp chịu được crash; 2xx HTTP thành công chỉ có nghĩa đã nhận bền, chưa có nghĩa đã cấp Pro.
- **Tra Store API để lấy trạng thái hiện tại.** Android `purchases.subscriptionsv2.get`, Apple `Get All Subscription Statuses`; transaction history/voided APIs khi loại sản phẩm đòi hỏi.
- **Không lấy event đến cuối làm final state.** Worker theo resource key, lease/fence và generation guards ngăn event cũ hoặc response cũ ghi đè trạng thái verified mới.
- **Hủy auto-renew khác hết hạn và thu hồi.** Access phải tính từ status/expiry/grace/revocation/line items cùng verified policy.
- **Entitlement nên là projection từ ledger nhiều nguồn**, không chỉ `isPremium` Boolean theo mỗi event.
- **Một giao dịch có đúng một chủ sở hữu theo binding policy.** A logout/B login không làm token A được gán sang B; restore cần verified ownership và audit.
- **Client SDK và webhook bổ sung cho nhau.** BillingClient/StoreKit 2 phát hiện purchase trong app; server notifications cập nhật khi app vắng mặt; periodic audit/restore phục hồi những event bị bỏ lỡ.
- **Retry có thể được phép, side effects không được nhân đôi.** Unique transaction keys, entitlement transition IDs và transactional outbox ngăn duplicate grants, credits, emails.
- **Đo sự hội tụ quyền lợi**, queue age, Store API errors, invalid signatures và account conflicts; không chỉ đo HTTP webhook 200.
- **Kiểm thử phải cố tình đảo thứ tự và làm hỏng network/DB**, gồm concurrency và lost ACK, rồi chứng minh final state bằng verified Store API.

Với FieldNotes, kết quả tốt không phải “webhook chạy nhanh” mà là: **mỗi giao dịch thật được gắn đúng tài khoản, quyền lợi đúng trạng thái hiện tại và không có thông báo cũ hay thông báo gửi lại nào làm hệ thống cấp/thu hồi sai quyền**.

## Tài liệu tham khảo chính thức

- Google Android Developers — [Real-time developer notifications reference](https://developer.android.com/google/play/billing/rtdn-reference).
- Google Android Developers — [Real-time developer notifications setup](https://developer.android.com/google/play/billing/getting-ready).
- Google Android Developers — [Subscription lifecycle](https://developer.android.com/google/play/billing/lifecycle/subscriptions).
- Google Android Developers — [Manage subscriptions and one-time purchases](https://developer.android.com/google/play/billing/manage-purchases).
- Google Android Developers — [Integrate the Google Play Billing Library](https://developer.android.com/google/play/billing/integrate).
- Google Android Developers — [One-time products lifecycle](https://developer.android.com/google/play/billing/lifecycle/one-time-products).
- Google Android Developers — [Test Google Play Billing integration](https://developer.android.com/google/play/billing/test).
- Google Android Developers — [Billing errors and response codes](https://developer.android.com/google/play/billing/errors).
- Google Android Developers — [Google Play Billing overview](https://developer.android.com/google/play/billing).
- Google Play Developer API — [purchases.subscriptionsv2.get](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.subscriptionsv2/get).
- Google Play Developer API — [SubscriptionPurchaseV2 resource and states](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.subscriptionsv2).
- Google Play Developer API — [Voided Purchases](https://developers.google.com/android-publisher/voided-purchases).
- Google Play Developer API — [REST API reference](https://developers.google.com/android-publisher/api-ref/rest).
- Google Cloud Pub/Sub — [Push subscriptions and acknowledgments](https://cloud.google.com/pubsub/docs/push).
- Google Cloud Pub/Sub — [Authenticate push requests](https://cloud.google.com/pubsub/docs/authenticate-push-subscriptions).
- Google Cloud Pub/Sub — [Dead-letter topics](https://cloud.google.com/pubsub/docs/dead-letter-topics).
- Google Cloud Pub/Sub — [Subscription retry policy](https://cloud.google.com/pubsub/docs/subscription-retry-policy).
- Google Cloud Pub/Sub — [Exactly-once delivery overview and limitations](https://cloud.google.com/pubsub/docs/exactly-once-delivery).
- Apple Developer — [App Store Server Notifications V2](https://developer.apple.com/documentation/appstoreservernotifications/app-store-server-notifications-v2).
- Apple Developer — [Receiving App Store Server Notifications](https://developer.apple.com/documentation/appstoreservernotifications/receiving-app-store-server-notifications).
- Apple Developer — [Responding to App Store Server Notifications](https://developer.apple.com/documentation/appstoreservernotifications/responding-to-app-store-server-notifications).
- Apple Developer — [Notification UUID](https://developer.apple.com/documentation/appstoreservernotifications/notificationuuid).
- Apple Developer — [signedDate](https://developer.apple.com/documentation/appstoreservernotifications/signeddate).
- Apple Developer — [responseBodyV2DecodedPayload](https://developer.apple.com/documentation/appstoreservernotifications/responsebodyv2decodedpayload).
- Apple Developer — [App Store Server API](https://developer.apple.com/documentation/appstoreserverapi).
- Apple Developer — [Get All Subscription Statuses](https://developer.apple.com/documentation/appstoreserverapi/get-all-subscription-statuses).
- Apple Developer — [App Store subscription status](https://developer.apple.com/documentation/appstoreserverapi/status).
- Apple Developer — [Get Transaction History](https://developer.apple.com/documentation/appstoreserverapi/get-transaction-history).
- Apple Developer — [Get Transaction Info](https://developer.apple.com/documentation/appstoreserverapi/get-transaction-info).
- Apple Developer — [Get Notification History](https://developer.apple.com/documentation/appstoreserverapi/get-notification-history).
- Apple Developer — [Request a Test Notification](https://developer.apple.com/documentation/appstoreserverapi/request-a-test-notification).
- Apple Developer — [App Store Server Library for Swift](https://github.com/apple/app-store-server-library-swift).
- Apple Developer — [StoreKit 2](https://developer.apple.com/documentation/storekit).
- Apple Developer — [Transaction](https://developer.apple.com/documentation/storekit/transaction).
- Apple Developer — [Transaction.updates](https://developer.apple.com/documentation/storekit/transaction/updates).
- Apple Developer — [AppStore.sync](https://developer.apple.com/documentation/storekit/appstore/sync).
- Apple Developer — [Auto-renewable subscriptions](https://developer.apple.com/app-store/subscriptions/).
- Apple Developer — [In-App Purchase overview](https://developer.apple.com/in-app-purchase/).
- OWASP — [Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/).
- IETF RFC Editor — [RFC 7515: JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515).
- IETF RFC Editor — [RFC 7519: JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519).
