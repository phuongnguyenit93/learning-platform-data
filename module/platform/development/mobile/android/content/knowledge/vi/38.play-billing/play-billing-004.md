# Xử lý nhận lại kết quả mà không cấp quyền lợi trùng

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao cùng một giao dịch Google Play Billing có thể xuất hiện nhiều lần qua `PurchasesUpdatedListener`, `queryPurchasesAsync()`, Real-time Developer Notifications (RTDN), retry mạng và khởi động lại ứng dụng.
2. Phân biệt **sự kiện được giao lại** với **một lần mua mới thực sự**; không tăng quyền lợi mỗi khi nhận callback `OK`.
3. Dùng `purchaseToken` làm định danh giao dịch để xử lý **idempotent**, thay vì dựa vào `orderId`, thời điểm callback hay số lần mở màn hình.
4. Xác minh giao dịch từ **backend** qua Google Play Developer API, kiểm package, product, trạng thái thanh toán và tài khoản sở hữu trước khi cấp quyền lợi.
5. Chỉ cấp quyền lợi khi trạng thái phù hợp, đặc biệt **không cấp khi PENDING**; hiểu trường hợp `PURCHASED`, bị hủy, hoàn tiền và bị thu hồi.
6. Thiết kế **transaction và unique constraint** cho ledger/entitlement để hai request đồng thời không cấp hai lần.
7. Xử lý riêng **non-consumable**, **consumable**, **subscription**, số lượng mua nhiều sản phẩm và các thay đổi vòng đời subscription.
8. Thực hiện `acknowledge` hoặc `consume` đúng loại sản phẩm, có retry và đối soát khi mạng lỗi mà **không thực hiện lại business grant**.
9. Khôi phục quyền lợi khi người dùng đổi thiết bị, app mất callback, đăng nhập lại hoặc mất mạng đúng thời điểm giao dịch.
10. Tạo luồng Kotlin/Jetpack Compose với ViewModel/StateFlow và Room cho trải nghiệm chờ xác minh, nhưng để **backend là nguồn chân lý của quyền lợi**.
11. Viết unit test, integration test và ma trận lỗi cạnh tranh để chứng minh **một token được giao nhiều lần vẫn chỉ tạo đúng một hiệu ứng cấp quyền lợi**.
12. Phân biệt phần hoàn thành STEP 4 là tài liệu kỹ thuật với việc thử nghiệm mua hàng thật trên Play test track và QA ở bước tiếp theo.

## 1. Tình huống: người dùng mua quyền xuất ghi chú Premium

Ứng dụng `ANDROID_APPLICATION_DEVELOPMENT` là sổ tay Android viết bằng Kotlin và Jetpack Compose. Người dùng quản lý ghi chú với ViewModel/StateFlow, lưu nội dung offline trong Room, đồng bộ thông qua WorkManager và phát hành bằng Google Play.

Sản phẩm bổ sung chức năng **xuất ghi chú Premium**.

Dữ kiện học tập:

| Thành phần | Giá trị minh họa |
| --- | --- |
| Tài khoản trong dịch vụ | **A** |
| Ghi chú đang mở | **N01** thuộc A |
| One-time non-consumable | `premium_lifetime` |
| Quyền lợi | `PREMIUM_EXPORT` không có hạn dùng theo chính sách của sản phẩm |
| Giao dịch Play | `T01` — tên giả; token thật dài/không được log |
| Purchase token giả | `TEST_PURCHASE_TOKEN_T01` |
| Trạng thái Play được xác minh | `PURCHASED` |
| Backend ban đầu | A **chưa có** quyền `PREMIUM_EXPORT` |
| App client | Có `PurchasesUpdatedListener` và gọi `queryPurchasesAsync()` khi kết nối |

Một giao dịch T01 có thể xuất hiện:

1. Google Play trả callback mua thành công.
2. App mất mạng trước khi gửi token lên backend.
3. App mở lại và `queryPurchasesAsync()` trả lại giao dịch đang sở hữu.
4. Người dùng bấm **Khôi phục giao dịch** làm ứng dụng truy vấn một lần nữa.
5. Backend nhận RTDN liên quan đến T01.
6. Hai request backend tới gần như cùng lúc, mỗi request đều mang token T01.

**Kết quả đúng:** A có `PREMIUM_EXPORT` **một lần**. Không tồn tại hai bản grant trùng, không cộng hai lượt credit và không gửi hai thông báo “Đã mua” làm người dùng hiểu sai.

### Thử sửa UI không phải giải pháp đủ

Nếu Compose disable nút Mua sau callback đầu, backend vẫn có thể nhận T01 từ query, RTDN và retry. Nếu dùng `distinctUntilChanged()` trên Flow để lọc event trùng, nó không bảo vệ khi app reinstall, chạy hai thiết bị hoặc server nhận song song.

**Ranh giới cần đảm bảo là trạng thái bền của server.**

## 2. Tại sao cùng một kết quả có thể được giao lại?

Google Play Billing không cam kết ứng dụng chỉ quan sát một giao dịch đúng một lần từ đúng một callback. Những đường quan sát là **độc lập và bổ sung** cho nhau.

| Nguồn | Khi nào xảy ra | Có thể thấy token cũ? |
| --- | --- | --- |
| `onPurchasesUpdated` | Mua trong app, hoàn tất pending khi client đang kết nối, các cập nhật được hỗ trợ | **Có** |
| `queryPurchasesAsync(INAPP)` | Sau kết nối, app vào foreground, người dùng bấm restore | **Có**, với mua một lần còn được sở hữu |
| `queryPurchasesAsync(SUBS)` | Tái kiểm tra subscription liên quan tài khoản Play | **Có**, tùy trạng thái và tham số query |
| RTDN đến backend | Google Play gửi sự kiện vòng đời, thay đổi trạng thái | **Có**, có thể giao lại/thứ tự thay đổi |
| Retry từ Android/WorkManager | HTTP timeout, app bị kill, server trả 5xx | **Có** |
| Retry từ message queue backend | Consumer lỗi sau khi database đã commit | **Có** |
| App đổi thiết bị/reinstall | Play trả giao dịch đang sở hữu | **Có** |
| Retry operator | Nhân viên chạy lại job đối soát | **Có** |

**Thiết kế đúng coi việc nhận lặp là bình thường.** Không phải cứ nhận T01 lần thứ hai là Google đã thu tiền lần thứ hai.

### At-least-once và exactly-once

- **At-least-once delivery**: một sự kiện có thể được gửi/quan sát nhiều lần để tránh bỏ sót.
- **At-most-once effect**: cùng một ID giao dịch không tạo hiệu ứng cộng quyền lợi quá một lần.
- **Exactly-once business effect**: khi có giao dịch hợp lệ, hệ thống cuối cùng thực hiện đúng một hiệu ứng bền vững và có thể khôi phục nếu tạm lỗi.

Không thể đạt mục tiêu chỉ bằng cách kiểm một Boolean trong RAM. Cần **idempotency key + transaction + kiểm tra lại trạng thái + retry/đối soát**.

## 3. Phân biệt mua mới, giao lại và thay đổi vòng đời

Ba khái niệm khác nhau:

**Mua mới:** Google Play phát hành một `purchaseToken` mới cho giao dịch đủ điều kiện.

**Giao lại:** callback/query/RTDN về **cùng purchaseToken** mà hệ thống từng xử lý. Đây là trọng tâm bài.

**Thay đổi vòng đời:** cùng subscription có thể chuyển ACTIVE, CANCELED, IN_GRACE_PERIOD, ON_HOLD, EXPIRED, REVOKED; hoặc có token mới liên kết token cũ trong upgrade/resubscribe. Không được suy luận “mọi lần nhận về token quen thuộc đều không cần làm gì”. Có thể **không cấp grant lần hai**, nhưng vẫn cần **reconcile trạng thái và thời hạn/quyền hiện hành**.

### Bảng quyết định

| Trường hợp | Có grant mới? | Có cập nhật trạng thái không? |
| --- | --- | --- |
| T01 PURCHASED chưa xử lý, hợp lệ | **Có, đúng một lần** | Ghi ledger |
| T01 PURCHASED được gửi lại | **Không cấp thêm** | Có thể xác minh/ACK lại nếu còn pending |
| T01 PENDING | **Không** | Ghi trạng thái chờ |
| T01 CANCELED trước khi thanh toán hoàn tất | **Không** | Đóng trạng thái chờ |
| T01 đã grant, sau đó refund/voided | **Không cộng** | Revoke/compensate theo chính sách |
| Subscription ACTIVE cùng token, RTDN trùng | **Không tạo grant trùng** | Đồng bộ status/expiry mới từ Google |
| Subscription upgrade với token mới liên kết cũ | Theo contract chuyển đổi | Reconcile token cũ, tránh hai quyền Premium độc lập |
| Consumable được mua lại thật với token T02 mới | Có nếu T02 hợp lệ | T02 là giao dịch khác T01 |

## 4. Kiến trúc: mọi nguồn đi chung vào một bộ xử lý backend

```mermaid
flowchart TD
    A["Android PurchasesUpdatedListener"] --> I["Backend purchase ingestion"]
    B["Android queryPurchasesAsync"] --> I
    C["WorkManager retry sau lỗi mạng"] --> I
    D["Google Play RTDN"] --> I
    I --> AUTH["Xác thực user / xác định account"]
    AUTH --> CHECK["Google Play Developer API verify"]
    CHECK --> DEC{"PURCHASED & product hợp lệ?"}
    DEC -->|"Không / PENDING"| WAIT["Giữ pending / deny / reconcile"]
    DEC -->|"Có"| TX["DB transaction: idempotency"]
    TX --> LEDGER[("Purchase ledger: UNIQUE purchaseToken")]
    TX --> ENT[("Entitlement của account")]
    TX --> JOB[("Ack/Consume outbox")]
    JOB --> PLAY["Google Play acknowledge/consume"]
    ENT --> READ["GET entitlements của A"]
    READ --> UI["Compose / ViewModel / StateFlow"]
```

**Tất cả đường ingress phải cùng gọi một use case** như `ProcessVerifiedPurchase`; không có logic cấp quyền riêng trong callback, retry job, RTDN hoặc màn Restore.

### Quy tắc về nguồn chân lý

- **Play**: nguồn xác thực việc mua/trạng thái giao dịch.
- **Backend**: nguồn chân lý quyền lợi **của tài khoản trong ứng dụng** và lịch sử xử lý.
- **Room**: cache UI/outbox hoặc snapshot có scope tài khoản, không phải nguồn cấp Premium.
- **Compose**: render trạng thái, không tự quyết `isPremium=true` sau callback.
- **WorkManager**: đưa token/event lên backend lại khi cần, không tự grant bền vững.

## 5. Trạng thái PURCHASED và PENDING quyết định thời điểm cấp quyền

Play Billing Library trả `Purchase.purchaseState`. Với one-time products, thông thường cần phân biệt:

| Trạng thái Play | Ý nghĩa | Hành động |
| --- | --- | --- |
| `Purchase.PurchaseState.PENDING` | Người dùng còn bước thanh toán/phê duyệt | **Không cấp quyền lợi**, hiển thị chờ |
| `Purchase.PurchaseState.PURCHASED` | Play báo đã mua trong client | Gửi token lên backend **để verify**, sau đó mới cấp |
| `Purchase.PurchaseState.UNSPECIFIED_STATE` | Chưa xác định hoặc trạng thái không thể xử lý | Không grant; retry/đối soát theo contract |
| Thanh toán bị hủy hoặc không hợp lệ | Không được hoàn tất | Không grant; cập nhật UI tương ứng |

**Lưu ý:** `PURCHASED` trong client là **tín hiệu gửi để xác minh**, không phải bằng chứng cuối cùng đối với backend. Backend phải gọi Google Play Developer API và kiểm các điều kiện giao dịch thực.

### Chậm thanh toán không phải lỗi hệ thống

Ví dụ một phương thức thanh toán chờ người dùng hoàn tất bên ngoài ứng dụng:

```text
T01: PENDING
  -> Compose "Đang chờ hoàn tất thanh toán"
  -> không bật PREMIUM_EXPORT
  -> Play cập nhật T01 thành PURCHASED
  -> query/RTDN đưa token về backend
  -> verify + transaction -> grant đúng một lần
```

Không acknowledge/consume một giao dịch PENDING để cố “chốt” quyền lợi. Theo hướng dẫn Play, thời hạn xử lý acknowledgement bắt đầu từ khi giao dịch chuyển sang trạng thái PURCHASED trong những trường hợp pending.

## 6. Tại sao purchaseToken là khóa idempotency phù hợp?

Google khuyến nghị lưu mọi `purchaseToken` và dùng nó để chống xử lý giao dịch trùng. **Không dùng `orderId` làm primary key**: một số giao dịch không có orderId; subscription cũng có mô hình chu kỳ và nhiều order liên quan.

| Trường | Dùng cho | Không dùng để |
| --- | --- | --- |
| `purchaseToken` | Nhận diện giao dịch/chuỗi mua cần kiểm | In công khai, log raw |
| `productId` | Kiểm product được mua, mapping quyền lợi | Phân biệt riêng từng giao dịch |
| `orderId` | Hỗ trợ tài chính/đối soát khi có | Khóa idempotency duy nhất |
| `purchaseTime` | Metadata lịch sử | Nhận diện chính xác giao dịch |
| `accountId` | Tài khoản dịch vụ nhận quyền theo policy | Chứng nhận token thật nếu client tự khai |
| `obfuscatedAccountId` | Tín hiệu đối chiếu account khi được cấu hình đúng | Mật khẩu/chứng thực độc lập |
| `RTDN messageId` | Deduplicate **delivery của message**, telemetry | Thay token khi grant quyền lợi |

### Một token có thể liên hệ nhiều lần với server

`T01` tới trước từ client, sau đó từ RTDN rồi từ restore. Server không “tăng thêm” bất kể nguồn nào. Tuy nhiên token hợp lệ có thể có **trạng thái mới** cần đọc lại từ Play (đặc biệt subscription/refund). Vì vậy “token đã thấy” không có nghĩa “bỏ qua mọi lần đối soát”.

### Nếu mua nhiều quantity

Một `purchaseToken` có thể đại diện **một giao dịch mua nhiều đơn vị consumable**. Khi đó grant quantity **một lần theo giá trị đã xác minh**, không mặc định “mỗi token chỉ có đúng một credit”. Các ví dụ quantity và partial refund có riêng ở mục sau.

## 7. Biên bảo mật: client không được tự quyết một quyền lợi

Client có thể bị chỉnh sửa, hook, replay hoặc gửi request giả:

```json
{
  "productId": "premium_lifetime",
  "purchaseToken": "FAKE_TOKEN",
  "purchaseState": "PURCHASED",
  "accountId": "A"
}
```

Nếu backend chỉ tin JSON này rồi bật Premium, kẻ tấn công có thể tự cấp quyền.

**Backend phải tự gọi Google Play Developer API** với credential server được quản lý an toàn, so khớp:

- Token và package/app tương ứng được xác minh với Play.
- Product/line item hợp lệ và thuộc catalog được phép.
- State thực sự đủ điều kiện PURCHASED/ACTIVE theo từng loại sản phẩm.
- Tài khoản/owner được liên kết theo chính sách (kể cả `obfuscatedAccountId` nếu có).
- Token chưa được gán quyền trái phép cho tài khoản khác.
- Điều kiện chống gian lận/refund/voided phù hợp.
- Nếu subscription, thời hạn, linked token, trạng thái hold/grace/cancel được xử lý riêng.

**Không truyền Google Play Developer API service-account credentials vào APK.** Client chỉ gửi token qua HTTPS có auth tới backend.

## 8. Các nguồn phát lặp và trách nhiệm của từng tầng

| Tầng | Cần làm | Không nên làm |
| --- | --- | --- |
| `PurchasesUpdatedListener` | Nhận update, báo đang xác minh, gửi token lên Repository | Bật quyền Premium trong callback |
| `queryPurchasesAsync` | Truy vấn khi kết nối/reconnect/foreground, restore giao dịch còn sở hữu | Cộng grant cho mỗi item query trả |
| `BillingClient` lifecycle | Giữ một kết nối active phù hợp, reconnect và query | Tạo nhiều client khiến callback lặp không kiểm soát |
| `Room` | Cache trạng thái để UI không mất ngữ cảnh | Là source of truth entitlement |
| `WorkManager` | Retry request có idempotency, constraints và backoff | Lưu token trong log/WorkData không kiểm soát |
| Backend endpoint | Auth request, rate-limit, verify Play | Tin `purchaseState` do client truyền |
| DB transaction | UNIQUE token + atomic grant ledger | `SELECT exists` rồi `INSERT` không lock |
| Backend ack worker | Ack/consume khi grant đã bền | Ack trước rồi quên grant vĩnh viễn |
| RTDN subscriber | Nhận event làm tín hiệu requery Google | Cấp quyền chỉ từ body RTDN |
| UI StateFlow | Render server entitlement và pending | Đặt `isPremium = true` ngay khi nhận `OK` |

## 9. Một sequence thực tế: callback + query + RTDN đến gần nhau

```mermaid
sequenceDiagram
    participant PLAY as Google Play
    participant APP as BillingClient Android
    participant API as Backend
    participant DB as Ledger / Entitlement
    participant RTDN as RTDN consumer

    PLAY-->>APP: onPurchasesUpdated(T01, PURCHASED)
    APP->>API: POST /billing/claim (token T01, auth A)
    APP->>APP: onResume -> queryPurchasesAsync
    APP->>API: POST /billing/claim (token T01, auth A)
    PLAY-->>RTDN: message cho T01
    RTDN->>API: Process token T01
    API->>PLAY: Verify T01 qua Developer API
    PLAY-->>API: Valid PURCHASED, premium_lifetime
    API->>DB: Transaction UNIQUE(T01)
    DB-->>API: Lần đầu: ghi grant A/PREMIUM_EXPORT
    API->>DB: Transaction UNIQUE(T01) từ request lặp
    DB-->>API: Đã xử lý: không tạo grant thứ hai
    API-->>APP: Trạng thái entitlement A đã xác nhận
    API->>PLAY: Acknowledge T01 (retry idempotent)
```

Cũng có thể RTDN đến **trước** client hoặc retry job đến sau khi ack đã thành công. Thuật toán cần giữ đúng trong mọi hoán vị.

## 10. Chọn đúng phiên bản Play Billing và cấu hình BillingClient

Theo hướng dẫn chính thức được kiểm tra trong quá trình soạn (tháng 12/2026), tài liệu Google Play Billing đang đề cập Library **9.2.1**. Khi triển khai thực, xác nhận lại version, Play SDK policy, API deprecations và tương thích dự án tại thời điểm build.

Ví dụ `app/build.gradle.kts`:

```kotlin
dependencies {
    val billingVersion = "9.2.1"
    implementation("com.android.billingclient:billing:$billingVersion")
    // Chỉ thêm billing-ktx nếu dùng tiện ích KTX cần thiết.
}
```

Khởi tạo một BillingClient, hỗ trợ pending purchases và auto reconnect:

```kotlin
import android.content.Context
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.PendingPurchasesParams
import com.android.billingclient.api.PurchasesUpdatedListener

fun createBillingClient(
    context: Context,
    listener: PurchasesUpdatedListener
): BillingClient =
    BillingClient.newBuilder(context.applicationContext)
        .setListener(listener)
        .enablePendingPurchases(
            PendingPurchasesParams.newBuilder()
                .enableOneTimeProducts()
                .build()
        )
        .enableAutoServiceReconnection()
        .build()
```

**Giải thích:**

- Không dùng `enablePendingPurchases()` phiên bản không tham số đã bị loại ở các version mới.
- Với subscription prepaid plan có pending, cấu hình riêng `enablePrepaidPlans()` theo sản phẩm và phiên bản Billing.
- `enableAutoServiceReconnection()` hỗ trợ reconnect khi gọi API; không đồng nghĩa bỏ việc xử lý lỗi/đối soát.
- Có **một BillingClient active** theo lifecycle phù hợp, tránh tạo một instance mới trên mọi Compose recomposition.
- Kết thúc kết nối khi lifecycle/owner ứng dụng chấm dứt; không tạo nhiều listener độc lập cùng cấp grant.

## 11. Listener: tập trung vào một đường xử lý token

`onPurchasesUpdated` là một **nguồn quan sát**, không phải hàm cấp Premium.

```kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.Purchase
import com.android.billingclient.api.PurchasesUpdatedListener
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch

interface PurchaseEventSink {
    suspend fun observePurchase(
        purchase: Purchase,
        source: PurchaseSource
    )
    suspend fun notifyUserCanceled()
    suspend fun notifyBillingUnavailable()
}

enum class PurchaseSource {
    CALLBACK, QUERY_INAPP, QUERY_SUBS
}

fun makePurchaseListener(
    scope: CoroutineScope,
    sink: PurchaseEventSink
): PurchasesUpdatedListener =
    PurchasesUpdatedListener { result, purchases ->
        when (result.responseCode) {
            BillingClient.BillingResponseCode.OK -> {
                purchases.orEmpty().forEach { purchase ->
                    scope.launch {
                        sink.observePurchase(
                            purchase,
                            PurchaseSource.CALLBACK
                        )
                    }
                }
            }

            BillingClient.BillingResponseCode.USER_CANCELED ->
                scope.launch { sink.notifyUserCanceled() }

            BillingClient.BillingResponseCode.ITEM_ALREADY_OWNED -> {
                // Trigger queryPurchasesAsync khi kết nối sẵn sàng.
                // Không tự bật Premium ở đây.
            }

            else -> scope.launch {
                sink.notifyBillingUnavailable()
            }
        }
    }
```

**Quan trọng:** `Purchase` ở callback là dữ liệu client. `sink.observePurchase()` phải phân nhánh PENDING vs PURCHASED rồi gửi token lên backend, không ghi local `isPremium=true`. Client có thể gửi cùng token nhiều lần; đây **không phải lỗi cần né tránh bằng mutex local**.

### Tránh log cả Purchase object

`purchase.toString()`, `purchase.originalJson` hoặc `purchase.purchaseToken` có thể chứa dữ liệu không nên đi vào Crashlytics/Logcat. Chỉ gửi event chẩn đoán theo enum, ví dụ `BILLING_VERIFY_RETRY`, không raw payload.

## 12. Query lại giao dịch khi kết nối và quay foreground

Play khuyến nghị gọi `queryPurchasesAsync()` khi BillingClient kết nối thành công để không bỏ lỡ giao dịch hoàn tất lúc app đóng/mất mạng. Có thể query thêm khi app quay foreground hoặc khi user chọn Restore, với cơ chế tránh spam request.

```kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.QueryPurchasesParams
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch

fun queryActivePurchases(
    billingClient: BillingClient,
    scope: CoroutineScope,
    sink: PurchaseEventSink,
    productType: String
) {
    val params = QueryPurchasesParams.newBuilder()
        .setProductType(productType)
        .build()

    billingClient.queryPurchasesAsync(params) { result, purchases ->
        if (
            result.responseCode ==
            BillingClient.BillingResponseCode.OK
        ) {
            purchases.forEach { purchase ->
                scope.launch {
                    sink.observePurchase(
                        purchase,
                        if (productType == BillingClient.ProductType.SUBS)
                            PurchaseSource.QUERY_SUBS
                        else
                            PurchaseSource.QUERY_INAPP
                    )
                }
            }
        } else {
            scope.launch { sink.notifyBillingUnavailable() }
        }
    }
}

fun reconcileWhenConnected(
    billingClient: BillingClient,
    scope: CoroutineScope,
    sink: PurchaseEventSink
) {
    queryActivePurchases(
        billingClient,
        scope,
        sink,
        BillingClient.ProductType.INAPP
    )
    queryActivePurchases(
        billingClient,
        scope,
        sink,
        BillingClient.ProductType.SUBS
    )
}
```

Phần gọi nên diễn ra **sau `onBillingSetupFinished(OK)`**, khi service sẵn sàng. Khi app foreground lại, có thể query theo chính sách và phiên đăng nhập.

### Hạn chế của query

- `queryPurchasesAsync` trả **giao dịch currently owned** theo loại, không phải toàn bộ lịch sử giao dịch từng xảy ra.
- Consumable **đã consume** thường không còn trong danh sách owned; backend phải giữ ledger đã xử lý.
- Subscription suspended có các tham số/trường hợp đặc biệt; không suy luận một lần query rỗng nghĩa quyền đã hết ngay lập tức.
- Một số chương trình cross-sell/ngoài app có thể cần **RTDN + backend verification** thay vì được trả qua query ở app đang host.
- Không dùng query để “mua lại” quyền nếu server đã có entitlement: nó chỉ cung cấp bằng chứng cần đối soát.

## 13. Client xử lý PENDING và PURCHASED

```kotlin
import com.android.billingclient.api.Purchase

sealed interface ClientPurchaseStatus {
    data object AwaitingPayment : ClientPurchaseStatus
    data object AwaitingServerVerification : ClientPurchaseStatus
    data object Unknown : ClientPurchaseStatus
}

fun classifyClientPurchase(
    purchase: Purchase
): ClientPurchaseStatus =
    when (purchase.purchaseState) {
        Purchase.PurchaseState.PENDING ->
            ClientPurchaseStatus.AwaitingPayment

        Purchase.PurchaseState.PURCHASED ->
            ClientPurchaseStatus.AwaitingServerVerification

        else -> ClientPurchaseStatus.Unknown
    }
```

Khi `PURCHASED`, gọi backend bằng token và session hiện hành. **Vẫn chưa cấp Premium**. Khi PENDING, hiển thị trạng thái chờ và query/reconcile khi có update; không acknowledge/consume.

Nếu client gửi token PENDING để backend lưu dấu/đối soát, backend cũng phải verify Play và ghi trạng thái chờ, **không cho người dùng dùng quyền trả phí**.

### Một contract HTTP đơn giản

```http
POST /v1/billing/claims HTTP/1.1
Authorization: Bearer <app-session-token>
Content-Type: application/json

{
  "purchaseToken": "TEST_PURCHASE_TOKEN_T01",
  "observedProductType": "INAPP",
  "source": "QUERY_INAPP"
}
```

Giá trị `observedProductType` và `source` là **hints**, không phải bằng chứng cấp quyền. Backend lấy account từ session được xác thực và lấy product/state từ Play. `purchaseToken` nên được xử lý như dữ liệu nhạy cảm: không đặt trong URL/log, bảo vệ đường truyền và quyền truy cập DB.

### Trả về kết quả idempotent

```json
{
  "status": "ENTITLEMENT_ACTIVE",
  "entitlement": "PREMIUM_EXPORT",
  "entitlementVersion": 17,
  "alreadyProcessed": true
}
```

`alreadyProcessed=true` là thông tin UI không cần thiết trong nhiều ứng dụng; nếu trả về, chỉ dùng để chẩn đoán an toàn. **Response không chứa purchaseToken hoặc tên/ID tài khoản khác**. Hai request hợp lệ cùng T01 nên có **cùng kết quả quyền lợi đã xác nhận**, không phải tạo hai bản grant.


## 14. Xác minh giao dịch từ backend với Google Play

Một endpoint của ứng dụng như `POST /v1/billing/claims` phải **xác thực session của người dùng**, rồi gọi Google Play Developer API từ server, không tin các field “đã thanh toán” mà Android gửi.

| Loại giao dịch | API server dùng để xác minh | Thông tin cần kiểm |
| --- | --- | --- |
| One-time product | `purchases.productsv2.getproductpurchasev2` | Trạng thái PURCHASED, product line items, quantity, ack |
| One-time theo API tương thích | `purchases.products.get` | Purchase state, product ID, trạng thái consume/ack |
| Subscription | `purchases.subscriptionsv2.get` | Subscription state, line items, expiry, linkedPurchaseToken |
| Giao dịch hoàn tiền | Voided Purchases API và API trạng thái liên quan | Quyền còn hiệu lực và adjustment |

Các API trên yêu cầu thông tin xác thực và quyền Google Play Developer API dành cho **backend**; không đặt service-account JSON trong APK.

```http
GET /androidpublisher/v3/applications/{packageName}/purchases/productsv2/tokens/{token}
Host: androidpublisher.googleapis.com
Authorization: Bearer <server-oauth-token>
```

```http
GET /androidpublisher/v3/applications/{packageName}/purchases/subscriptionsv2/tokens/{token}
Host: androidpublisher.googleapis.com
Authorization: Bearer <server-oauth-token>
```

Server phải đối chiếu **package, SKU, offer/quantity nếu có, trạng thái thực của Play, account được liên kết, quyền sở hữu token và điều kiện gian lận/refund**. `PURCHASED` do client khai chỉ là tín hiệu để server bắt đầu verify.

### Phân biệt chưa xác minh với giao dịch không hợp lệ

| Play verification | Hành động |
| --- | --- |
| PURCHASED và match tất cả điều kiện | Cho phép transaction cấp quyền |
| PENDING | Lưu/chờ, **không cấp** |
| Hủy/không hợp lệ/voided | Không cấp, cập nhật chính sách tương ứng |
| Google API timeout/5xx | Chưa rõ kết quả; retry có backoff, **không grant mù** |
| Service account thiếu quyền | Báo lỗi vận hành, không coi user gian lận |
| Token T01 đã gắn account A, request từ B | Từ chối hoặc quy trình hỗ trợ đã xác minh, không chuyển sang B |
| Package/product không khớp catalog | Từ chối và audit theo chính sách |

**Không lưu “verify failed” vĩnh viễn khi nguyên nhân chỉ là mạng.** Có thể xử lý lại một token PENDING khi nó chuyển sang PURCHASED.

## 15. Database: unique purchaseToken và ledger của hiệu ứng cấp quyền

Backend cần lưu một record **bền** để hàng chục callback không tạo thêm grant. Ví dụ PostgreSQL minh họa cho một one-time non-consumable:

```sql
CREATE TABLE play_purchases (
    id BIGSERIAL PRIMARY KEY,
    package_name TEXT NOT NULL,
    purchase_token TEXT NOT NULL,
    account_id TEXT NOT NULL,
    product_id TEXT NOT NULL,
    purchase_kind TEXT NOT NULL,
    play_state TEXT NOT NULL,
    processing_state TEXT NOT NULL,
    acknowledged BOOLEAN NOT NULL DEFAULT FALSE,
    last_verified_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT uq_play_token
        UNIQUE (package_name, purchase_token)
);

CREATE TABLE entitlement_grants (
    id BIGSERIAL PRIMARY KEY,
    purchase_id BIGINT NOT NULL REFERENCES play_purchases(id),
    account_id TEXT NOT NULL,
    entitlement_code TEXT NOT NULL,
    effect_kind TEXT NOT NULL DEFAULT 'INITIAL_GRANT',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT uq_grant_once
        UNIQUE (purchase_id, effect_kind)
);

CREATE TABLE account_entitlements (
    account_id TEXT NOT NULL,
    entitlement_code TEXT NOT NULL,
    active BOOLEAN NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (account_id, entitlement_code)
);

CREATE TABLE play_delivery_jobs (
    purchase_id BIGINT NOT NULL REFERENCES play_purchases(id),
    operation TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'PENDING',
    attempt_count INT NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ,
    last_error_code TEXT,
    PRIMARY KEY (purchase_id, operation)
);
```

**Hai lớp khóa:**

- `UNIQUE(package_name, purchase_token)` ngăn tạo hai purchase records cho cùng T01.
- `UNIQUE(purchase_id, effect_kind)` ngăn cấp `INITIAL_GRANT` hai lần.

`account_entitlements` có PK theo tài khoản và loại quyền để trạng thái Premium của A chỉ có một dòng, nhưng **không dùng riêng PK này thay purchase ledger**. Consumable mua mới token T02 cần cộng thêm credit hợp lệ.

**Giới hạn:** bảng minh họa chưa bao gồm quantity, từng line item, subscription periods, partial refund, encryption-at-rest, retention, dữ liệu tenant và trạng thái reconcile. Bản sản xuất cần schema phù hợp sản phẩm và review chuyên môn.

### Token là dữ liệu nhạy cảm

Token được lưu để verify/ack về sau; hạn chế quyền đọc, mã hóa nếu cần và **không ghi token/raw Purchase JSON vào log**. Nếu dùng token hash/HMAC làm khóa lookup, vẫn cần bảo quản giá trị gọi Play API theo thiết kế an toàn. `orderId` không thay thế token vì có những loại mua không có order ID.

## 16. Chống race trong transaction, không bằng SELECT ngoài transaction

Sai:

```text
Request #1 SELECT T01: not found
Request #2 SELECT T01: not found
Request #1: add 5 credits
Request #2: add 5 credits
Request #1 INSERT ledger
Request #2 INSERT ledger -> duplicate error (quá muộn)
```

Ngay cả khi INSERT thứ hai thất bại, **credit có thể đã được cộng** ở chỗ khác.

Đúng: sau xác minh Google, chạy **một database transaction** có ràng buộc unique và locking. Tất cả side effects của initial grant đều ở transaction đó.

```text
BEGIN TRANSACTION
  INSERT purchase T01 ON CONFLICT DO NOTHING
  SELECT purchase row FOR UPDATE
  CHECK ownerAccountId + package + productId
  CHECK Play state = PURCHASED
  INSERT INITIAL_GRANT with UNIQUE(purchaseId, effect)
  IF inserted:
      UPSERT entitlement for account A
  UPSERT durable ACK job for T01
COMMIT
```

Nếu chưa PURCHASED, ghi state chờ nhưng **không đặt cờ processed vĩnh viễn** cản việc chuyển sang PURCHASED. Nếu token đã có nhưng thuộc B, không đổi owner sang A bằng request sau; xử lý mismatch.

### SQL atomic grant ví dụ

Giả định record purchase đã bị khóa và verified cho đúng A/N01 service catalog:

```sql
WITH inserted AS (
    INSERT INTO entitlement_grants (
        purchase_id, account_id,
        entitlement_code, effect_kind
    )
    VALUES (
        :purchase_id, :verified_account_id,
        'PREMIUM_EXPORT', 'INITIAL_GRANT'
    )
    ON CONFLICT (purchase_id, effect_kind)
        DO NOTHING
    RETURNING account_id, entitlement_code
)
INSERT INTO account_entitlements (
    account_id, entitlement_code, active
)
SELECT account_id, entitlement_code, TRUE
FROM inserted
ON CONFLICT (account_id, entitlement_code)
DO UPDATE SET
    active = TRUE,
    updated_at = now();
```

**Cần transaction bao cả purchase state, owner check, grant effect, entitlement và ACK job.** SQL CTE ở đây chỉ minh họa phần atomic effect; không phải một endpoint có thể gọi mà bỏ verify/lock.

## 17. Pseudocode Kotlin cho server processor

```kotlin
data class VerifiedPurchase(
    val packageName: String,
    val purchaseToken: String,
    val productId: String,
    val resolvedAccountId: String,
    val playState: PlayPurchaseState,
    val acknowledgementDone: Boolean
)

enum class PlayPurchaseState {
    PENDING, PURCHASED, INVALID
}

enum class GrantOutcome {
    GRANTED_NOW,
    ALREADY_GRANTED,
    AWAITING_PAYMENT,
    ACCOUNT_MISMATCH,
    REJECTED
}

interface VerifiedPurchaseLedger {
    // Hiện thực bằng server DB transaction, có UNIQUE
    // purchaseToken và UNIQUE INITIAL_GRANT effect.
    suspend fun grantLifetimeOnce(
        verified: VerifiedPurchase
    ): GrantOutcome
}

suspend fun processPremiumLifetime(
    verified: VerifiedPurchase,
    ledger: VerifiedPurchaseLedger
): GrantOutcome {
    if (verified.playState == PlayPurchaseState.PENDING) {
        return GrantOutcome.AWAITING_PAYMENT
    }
    if (verified.playState != PlayPurchaseState.PURCHASED) {
        return GrantOutcome.REJECTED
    }
    if (verified.productId != "premium_lifetime") {
        return GrantOutcome.REJECTED
    }
    return ledger.grantLifetimeOnce(verified)
}
```

Lớp `VerifiedPurchaseLedger` là interface cho **server implementation**; tự gọi hàm này ở Android và ghi Room không chứng minh quyền hợp lệ.

### Trường hợp commit rồi mất HTTP response

Backend đã grant T01, nhưng client timeout:

- Client retry POST T01, không tạo token mới.
- Unique constraint tìm T01 đã có, không insert effect mới.
- Backend trả quyền `PREMIUM_EXPORT` đã active.
- ACK job cũ vẫn chạy hoặc được khôi phục.
- UI hiển thị Premium sau khi đọc entitlement từ server.

**Idempotency giải quyết cả không cấp trùng và không làm mất grant khi phản hồi bị thất lạc.**

## 18. Grant và Play acknowledge là hai công việc có trạng thái riêng

Google yêu cầu hoàn thành việc acknowledge/consume phù hợp sau khi người dùng đã được cấp quyền. Hướng dẫn Play thông thường nói giao dịch PURCHASED không ack đúng hạn có thể bị hoàn tiền (thường là **ba ngày**, trường hợp test có cửa sổ khác). Luôn xem tài liệu hiện hành và theo dõi deadline trong hệ thống.

| Loại | Sau verify + commit grant | Hành động Play |
| --- | --- | --- |
| Non-consumable `premium_lifetime` | Bật quyền Premium đúng một lần | `purchases.products.acknowledge` |
| Consumable `export_credits_5` | Cộng credit đúng một lần theo quantity | `purchases.products.consume` (bao gồm acknowledge) |
| Subscription mới `premium_monthly` | Ghi entitlement theo vòng đời | Ack initial purchase khi cần |
| Subscription renewal | Cập nhật expiry/trạng thái | **Không ack từng lần gia hạn** như initial purchase |

Thứ tự an toàn:

```text
Verify với Play
  -> DB transaction: grant + ledger + ACK/CONSUME job
  -> COMMIT
  -> Job gọi Play acknowledge/consume
  -> Mark job DONE khi Play xác nhận trạng thái
```

Nếu Play ack thành công nhưng server chưa ghi job DONE (crash đúng lúc), job retry nên **kiểm acknowledgement state** và coi “đã ack” là hoàn tất, không cấp thêm grant.

**Đừng dùng `purchase.isAcknowledged` làm cờ đã grant.** Play acknowledgement và quyền lợi trong DB là hai trạng thái độc lập. Ngược lại một lần ACK thất bại **không cho phép** gọi lại hàm cộng credit mà không qua ledger.

### Khi verify hợp lệ nhưng bị nghi gian lận

Không nên “ack cho xong” một purchase mà backend từ chối cấp quyền. Theo chính sách Play, cần xử lý refund/revoke rõ ràng và support, thay vì để đến deadline rồi xem tự động hoàn tiền là một cơ chế xử lý tốt.

## 19. Consumable: consume Play khác với tiêu credit trong sổ tay

Một sản phẩm consumable giả định:

- `export_credits_5` = 5 lượt xuất ghi chú.
- T10 mua quantity 1 → +5 credit.
- T11 mua quantity 1 → +5 credit mới.
- Người dùng xuất 1 ghi chú → -1 credit theo một **usage event** khác.

```text
T10 Play PURCHASED
   -> verify + credit_ledger(T10, INITIAL_CREDIT, +5)
   -> consume(T10) ở Google Play
   -> số dư app +5

T10 callback/query gửi lại
   -> ledger đã có INITIAL_CREDIT -> +0

T11 PURCHASED, token MỚI
   -> credit_ledger(T11, INITIAL_CREDIT, +5)
```

Một credit ledger nên có idempotency key riêng:

```sql
CREATE TABLE credit_ledger (
    id BIGSERIAL PRIMARY KEY,
    account_id TEXT NOT NULL,
    event_id TEXT NOT NULL UNIQUE,
    purchase_id BIGINT REFERENCES play_purchases(id),
    credit_type TEXT NOT NULL,
    delta BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Ví dụ `event_id = "GRANT:<purchaseId>:INITIAL"` cho grant, `"USE:<usageId>"` cho tiêu dùng. Event IDs cần được tạo/quản lý tin cậy ở backend, không đơn giản tin chuỗi eventId do client muốn gửi.

**Không dùng `consume(T10)` như tín hiệu cộng thêm 5 credit**: consume là xác nhận với Play rằng giao dịch đã xử lý để sản phẩm có thể được mua tiếp, không phải sự kiện business “cộng điểm”.

### Multi-quantity và partial refund

Nếu Play xác minh một giao dịch token T12 có `quantity=3` cho gói 5 lượt, grant **3 × 5 = 15 credit một lần**.

Khi một phần quantity được hoàn tiền/thu hồi, xử lý một **compensating ledger entry** duy nhất theo sự kiện/quantity đã xác minh; không xóa purchase record rồi cấp lại 15 credit khi token bị requery. Số lượng phải lấy từ phản hồi Play đáng tin, không từ `quantity` do Android request tự nhập.

## 20. Subscription: token quen thuộc vẫn phải được đối soát vòng đời

Cùng subscription token có thể trải qua gia hạn, ngừng tự gia hạn, grace, hold, expiry hoặc revoke. Token mới đôi khi liên kết token cũ qua `linkedPurchaseToken`.

| Sự kiện | Cách xử lý |
| --- | --- |
| Subscription ACTIVE lần đầu | Verify + tạo entitlement theo expiry đúng một lần |
| RTDN ACTIVE gửi lại | Không tăng số quyền; requery trạng thái khi cần |
| Renew | **Cập nhật expiry** hoặc trạng thái theo Play; không tạo hai Premium |
| User cancel, kỳ đã trả vẫn còn | Thường giữ quyền đến hết expiry theo policy/Play |
| Grace period | Cấp/giữ quyền theo trạng thái Play và chính sách sản phẩm |
| Account hold | Thông thường tạm ngừng quyền theo lifecycle tương ứng |
| Expired hoặc revoked | Thu hồi/quyết định entitlement hiệu lực |
| Upgrade có linked token | Reconcile entitlement của token cũ, tránh hai account hưởng cùng chain |

**Không viết `if (seenToken) return` ngay đầu subscription handler**. Nó ngăn cấp INITIAL_GRANT trùng nhưng cũng có thể bỏ qua thay đổi expiry/hold/refund. Đúng hơn: không cấp **initial effect** lần hai, nhưng **cập nhật snapshot trạng thái mới nhất đã xác minh**.

Với subscription có nhiều line items/offer/prepaid/đổi gói, tính quyền hiện hành từ `subscriptionsv2.get` và chính sách của sản phẩm. Đừng coi mọi `CANCELED` là đã mất quyền ngay lập tức, vì ngừng renew có thể vẫn còn thời gian sử dụng đã trả. Với `linkedPurchaseToken`, kiểm owner mapping và thu hồi quyền cũ khi chuyển đổi cần thiết.


## 21. RTDN: dùng thông báo làm tín hiệu đối soát, không làm lệnh cấp quyền

**Real-time Developer Notifications (RTDN)** giúp backend nhận sự kiện mua mới, pending hoàn tất, hoàn tiền, gia hạn và thay đổi vòng đời subscription ngay cả khi Android app không chạy.

Nhưng notification ở message broker có thể:

- Được giao lại vì consumer chưa ACK.
- Đến sau callback client hoặc đến trước nó.
- Đến không đúng thứ tự nghiệp vụ so với event khác.
- Chứa messageId mới nhưng vẫn trỏ cùng T01.
- Được xử lý lại khi một worker crash ngay sau khi DB đã commit.

### Luồng xử lý RTDN

```mermaid
flowchart TD
    PUB["Pub/Sub RTDN"] --> IN["Xác thực nguồn, parse message"]
    IN --> DEDUPE{"MessageId đã thấy?"}
    DEDUPE -->|"Có"| ACK["ACK message / bỏ qua delivery trùng"]
    DEDUPE -->|"Không"| ENQ["Ghi job đối soát bền, cùng token"]
    ENQ --> ACK
    ENQ --> V["Query Play Developer API"]
    V --> LOCK["Serialize/reconcile theo purchase token"]
    LOCK --> DB["Cập nhật purchase state / entitlement"]
    DB --> END["Hoàn tất job và audit an toàn"]
```

Chỉ ACK message khi đã có **một bước bền** bảo đảm job sẽ được xử lý tiếp, hoặc khi đã xử lý xong theo contract queue. Nếu ACK trước rồi crash mà không ghi job, có thể bỏ lỡ một trạng thái quan trọng.

### Không chỉ dedupe RTDN messageId

Một messageId bị giao lại → có thể bỏ xử lý lặp ở tầng transport. **Nhưng** Android callback và RTDN có messageId khác nhau hoặc không có, vẫn phải qua **purchaseToken ledger**. Dedupe transport chỉ giảm tải, không thực thi business idempotency.

### Tránh lỗi cập nhật trạng thái cũ đè mới

Ví dụ RTDN “ACTIVE” cũ được xử lý sau khi subscription đã EXPIRED. Handler nên gọi `subscriptionsv2.get` để lấy state hiện hành hoặc dùng cơ chế ordering/version phù hợp. Hai requests xác minh cùng token song song có thể thu về snapshots khác thời điểm: backend cần **serialize hiệu ứng** hoặc kiểm version/freshness khi ghi, không dùng “request đến sau luôn mới hơn”.

## 22. Tài khoản Google Play không tự đồng nghĩa tài khoản A trong app

Một điện thoại có thể sử dụng Google Play account P, nhưng ứng dụng sổ tay đã đăng nhập tài khoản A. Người khác có thể đăng nhập B trong **cùng app/cùng thiết bị** trong khi Play vẫn trả các purchases thuộc P.

Giả sử T01 đã được xác minh và backend gắn cho A. Khi B đăng nhập rồi `queryPurchasesAsync()` trả lại T01:

- **Không** tự bật PREMIUM_EXPORT cho B.
- Backend nhận token từ B và kiểm ledger hiện tại.
- Nếu token thuộc A, trả kết quả `ACCOUNT_MISMATCH` hoặc quy trình phục hồi account phù hợp, không chiếm quyền.
- Sau logout A → B, không render quyền Premium cached của A trong StateFlow B.
- Worker còn retry T01 dưới phiên A không được dùng token B một cách mù quáng.

### Obfuscated account ID

Khi khởi động luồng mua, Play Billing hỗ trợ `BillingFlowParams.Builder.setObfuscatedAccountId()`. Giá trị này là định danh **đã được làm mờ thích hợp**, không phải email, mật khẩu hoặc ID nội bộ thô.

Backend có thể dùng dữ liệu tương ứng do Play trả về như một **tín hiệu account binding**. Nó vẫn cần kiểm phiên người dùng, token, package, product và fraud policy; không xem một chuỗi từ client là chứng thực chống giả mạo tuyệt đối.

### Không cho hai tài khoản cùng claim một token

Ràng buộc UNIQUE token + owner check trong transaction phải ngăn trường hợp:

```text
A claim T01 -> Premium A
B claim T01 -> Premium B   // SAI
```

Với một sản phẩm hỗ trợ chuyển quyền giữa các tài khoản, phải có chính sách chuyển giao xác thực riêng. Không “sửa accountId theo request gần nhất” vì dễ bị đánh cắp entitlement.

## 23. Khôi phục mua hàng sau reinstall hoặc đổi thiết bị

Một người dùng có thể đã được Google Play thu tiền nhưng callback tới app thất lạc, hoặc có quyền Premium ở backend từ trước khi cài lại.

### Luồng restore an toàn

1. Người dùng đăng nhập **A** vào ứng dụng.
2. ViewModel gọi endpoint `GET /v1/me/entitlements` để lấy quyền lợi **server đã xác nhận**.
3. BillingClient kết nối và query `INAPP` cùng `SUBS` theo sản phẩm/capability; có thể query lại khi app vào foreground hoặc user chọn Restore.
4. Mỗi token quan sát được đi qua **cùng POST claim idempotent** như mua lần đầu.
5. Backend xác minh và trả về trạng thái hiện có; T01 đã grant **không được grant lần nữa**.
6. Nếu backend nhận RTDN trước, UI vẫn đọc được quyền A từ server dù app không từng nhận callback.
7. Nếu token thuộc account khác, hiển thị thông điệp hỗ trợ đăng nhập đúng tài khoản thay vì tự “chuyển quyền”.

### Consumable đã consume cần backend ledger

`queryPurchasesAsync()` thường không trả giao dịch consumable đã được consume. Vì vậy nếu người dùng đã mua 10 credits rồi tiêu 3, số dư **7** phải được khôi phục từ ledger backend (hoặc một kiến trúc đồng bộ an toàn tương đương), không “tính lại từ owned purchases”.

### Không xóa quyền chỉ vì query rỗng

Query client rỗng có thể do Play account trên máy khác, product type, service connection, trạng thái subscription, cross-sell hoặc dữ liệu không còn là currently owned. Để thu hồi quyền, backend nên dựa vào **trạng thái thực đã xác minh và chính sách của sản phẩm**, không chỉ dựa vào danh sách trống trên thiết bị.

## 24. Offline và WorkManager: retry yêu cầu claim, không tự cấp quyền

Tình huống:

```text
Play trả PURCHASED T01
  -> App gửi POST claim
  -> Mạng mất / timeout
  -> UI "Đang xác minh giao dịch"
  -> WorkManager retry cùng token / queue ID
  -> Backend verify + commit initial grant
  -> App nhận quyền PREMIUM_EXPORT từ backend
```

**Không bật Premium ngay ở đường timeout.** Nếu sản phẩm cho phép dùng quyền trả phí đã xác nhận trước đó khi offline, cần policy riêng về cache entitlement, expiry, logout và thu hồi. Một quyền **mới chưa được backend xác minh** không nên trở thành quyền bền chỉ vì Play callback trên client là OK.

### WorkData chỉ mang thông tin tối thiểu

Không đưa `purchaseToken`, account password, raw Purchase JSON hoặc server OAuth vào WorkManager input/progress/log khi không cần. Một phương án dùng ID work queue ngẫu nhiên để Repository đọc record từ storage được bảo vệ, xác minh owner rồi POST lên backend bằng đúng session A.

Nếu token thuộc A nhưng B đăng nhập khi Worker chạy:

- Không dùng token đăng nhập B để claim T01 của A.
- Có thể park job chờ A đăng nhập, hoặc để backend RTDN/queue của chính server xử lý.
- Giữ trạng thái phục hồi/ack phù hợp để không mất giao dịch sau crash.
- Không cấp entitlement B chỉ vì máy có token T01.

### Retry cũng phải hữu hạn và quan sát được

Dùng backoff, mạng khả dụng, chính sách chống spam và cảnh báo deadline acknowledgement. Một job chạy 20 lần **không tạo 20 grant**; nó có thể gọi endpoint nhiều lần, endpoint phải idempotent.

## 25. UI Kotlin/Compose: trạng thái từ backend, không từ callback

Dữ liệu UI nên phân biệt giao dịch Play đang chờ, giao dịch đang xác minh và quyền đã được server cấp.

```kotlin
sealed interface PremiumUiState {
    data object Loading : PremiumUiState
    data object NoEntitlement : PremiumUiState
    data object PaymentPending : PremiumUiState
    data object VerificationPending : PremiumUiState
    data object VerificationRetryableError : PremiumUiState
    data object AccountMismatch : PremiumUiState

    data class Active(
        val accountId: String,
        val entitlementVersion: Long
    ) : PremiumUiState
}
```

Một hàm mapper cho trạng thái claim backend:

```kotlin
enum class ClaimServerStatus {
    ACTIVE,
    PAYMENT_PENDING,
    VERIFYING,
    RETRYABLE_ERROR,
    ACCOUNT_MISMATCH,
    NOT_ENTITLED
}

fun toPremiumUiState(
    status: ClaimServerStatus,
    accountId: String,
    entitlementVersion: Long
): PremiumUiState =
    when (status) {
        ClaimServerStatus.ACTIVE ->
            PremiumUiState.Active(
                accountId,
                entitlementVersion
            )

        ClaimServerStatus.PAYMENT_PENDING ->
            PremiumUiState.PaymentPending

        ClaimServerStatus.VERIFYING ->
            PremiumUiState.VerificationPending

        ClaimServerStatus.RETRYABLE_ERROR ->
            PremiumUiState.VerificationRetryableError

        ClaimServerStatus.ACCOUNT_MISMATCH ->
            PremiumUiState.AccountMismatch

        ClaimServerStatus.NOT_ENTITLED ->
            PremiumUiState.NoEntitlement
    }
```

`ClaimServerStatus.ACTIVE` phải đến từ **backend verified entitlement**, không được client tự gửi lên UI như một bản ghi có thể tùy ý chỉnh sửa để mở khóa chức năng server.

### Composable mô tả trạng thái

```kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun PremiumStatusText(
    state: PremiumUiState,
    currentAccountId: String
) {
    when (state) {
        PremiumUiState.Loading ->
            Text("Đang kiểm tra quyền sử dụng…")

        PremiumUiState.NoEntitlement ->
            Text("Chưa có quyền xuất Premium.")

        PremiumUiState.PaymentPending ->
            Text("Thanh toán đang chờ hoàn tất.")

        PremiumUiState.VerificationPending ->
            Text("Thanh toán đã được ghi nhận; đang xác minh.")

        PremiumUiState.VerificationRetryableError ->
            Text("Chưa xác minh được. Vui lòng thử lại.")

        PremiumUiState.AccountMismatch ->
            Text("Giao dịch thuộc tài khoản khác.")

        is PremiumUiState.Active -> {
            if (state.accountId == currentAccountId) {
                Text("Premium đã kích hoạt.")
            } else {
                Text("Phiên đã thay đổi. Hãy kiểm tra lại.")
            }
        }
    }
}
```

Màn có thể dùng `collectAsStateWithLifecycle()` để observe `StateFlow`, nhưng phải **hủy/đổi scope theo session generation** khi A logout, B login. Một `MutableStateFlow(PremiumUiState.Active(...))` không phải bằng chứng server cấp quyền và không đủ bảo vệ thao tác xuất ghi chú nếu backend/Repository không kiểm.

### Thao tác thực tế vẫn phải kiểm quyền

Nút “Xuất Premium” trong Compose bị disable nếu chưa Active giúp UX rõ. Tuy nhiên backend xuất file vẫn phải kiểm entitlement A ở thời điểm request để tránh app chỉnh sửa gọi API trái quyền.

## 26. Error handling: cùng một token, nhưng lỗi khác nhau

| Kết quả | UI cho người dùng | Backend behavior |
| --- | --- | --- |
| `USER_CANCELED` khi mở flow | “Đã hủy giao dịch” | Không grant |
| `ITEM_ALREADY_OWNED` | “Đang kiểm tra quyền đang có” | Query/claim, không tạo mua mới |
| `SERVICE_DISCONNECTED` | “Không kết nối được Google Play” | Reconnect, retry an toàn |
| `Purchase.PENDING` | “Đang chờ thanh toán” | Không grant/ack |
| Play PURCHASED, HTTP backend timeout | “Đang xác minh” | Retry idempotent |
| Backend trả `ALREADY_GRANTED` | “Premium đã kích hoạt” | Không cộng quyền thêm |
| Backend token/account mismatch | “Giao dịch thuộc tài khoản khác” | Không chuyển owner |
| Backend 5xx khi DB transaction | “Tạm thời chưa xác minh được” | Retry; unique constraint chặn trùng |
| ACK/CONSUME Play thất bại sau grant | Quyền đã grant có thể hiển thị theo chính sách | Retry job bền, monitor deadline |
| Purchase refunded/voided | Thông báo quyền thay đổi theo chính sách | Revoke/compensation có audit |
| Subscription grace/hold/expiry | Thông điệp phù hợp từng trạng thái | Requery Play và cập nhật hiệu lực |

**Không đồng nhất `BillingResponseCode.OK` với “entitlement ACTIVE”**. OK là kết quả của một tác vụ Billing; quy trình verify + grant còn các bước khác.

## 27. Hoàn tiền và thu hồi: idempotency áp dụng cả chiều âm

Một lỗi tinh vi: backend chỉ giữ token trong ledger khi grant, nhưng khi refund lại **xóa dòng token**. Sau đó Android `queryPurchasesAsync()` hoặc job cũ retry T01, backend thấy “chưa có token” và cấp Premium lại.

### Quy tắc

- Giữ audit về token đã grant/refund/revoke theo retention và privacy policy.
- Với `VOIDED` hoặc refund đã xác minh, tạo trạng thái **REVOKED** và/hoặc compensating ledger effect duy nhất.
- Đừng coi cùng một token cũ thành “một lần mua mới” sau khi xóa entitlement.
- Với partial refund của consumable có multi-quantity, điều chỉnh **delta tương ứng** chứ không cộng lại hoặc xóa nhầm tất cả credit.
- Với subscription cancel auto-renew, không revoke sớm khi người dùng vẫn còn thời hạn đã thanh toán.
- Nếu có nhiều grant hợp lệ khác nhau cho cùng entitlement, revoke một grant không được vô hiệu hóa **quyền vẫn được hỗ trợ bởi grant khác**; tính entitlement từ tập nguồn hợp lệ.

### Ledger bù trừ đơn giản

```text
T10 PURCHASED, quantity=2, SKU export_credits_5
  => GRANT(T10): +10

Refund one unit:
  => REFUND(T10, adjustmentId=R1): -5

Cùng refund event R1 giao lại:
  => đã có R1 => 0 thêm

Balance purchase contribution cuối cùng: +5
```

Một `adjustmentId` duy nhất cho sự kiện hoàn tiền phải được quản lý từ nguồn xác minh/backend, không để client tùy ý yêu cầu trừ cộng với những ID mới. Cần bảo vệ việc user đã tiêu credit trước khi refund theo chính sách sản phẩm.

## 28. Audit, bảo vệ dữ liệu và khả năng hỗ trợ người mua

Một purchase token có thể cho biết thông tin quan trọng về giao dịch, không nên xuất:

- Không `Log.d("Billing", purchase.toString())`.
- Không ghi toàn bộ Play API response, purchaseToken, account email vào crash report.
- Không đưa token vào URL query, Intent extra, deep link, notification hoặc public support ticket.
- Không đặt `serviceAccountKey` trong APK.
- Không để telemetry nhận raw `BillingResult.debugMessage` nếu chưa kiểm rủi ro dữ liệu.
- Không cho nhân viên support xem/đổi owner ledger chỉ bằng cách gõ purchase token từ phía user, khi chưa xác minh quyền.

Chẩn đoán nên dùng mã an toàn:

```text
event=BILLING_CLAIM_REPLAY
productKind=ONE_TIME_NON_CONSUMABLE
outcome=ALREADY_GRANTED
playAckState=PENDING_RETRY
```

### Các chỉ số hữu ích

- Số callback và query events theo loại (không token raw).
- Số purchase tokens mới đã verify, số replay/duplicate.
- Latency từ PURCHASED tới GRANTED.
- Số transaction conflict được unique constraint bảo vệ.
- ACK/CONSUME jobs quá hạn, gần deadline.
- Chênh lệch trạng thái Play ↔ entitlement DB.
- Mismatch account, invalid product, refund/revoke.
- RTDN queue delay và retry count.

Alert khi tăng bất thường ở `ACK_PENDING`, `VERIFICATION_RETRY` hoặc xử lý RTDN trì hoãn. **Không tạo “thông báo mua hàng thành công” lần hai cho một replay bình thường**; user chỉ cần biết quyền sử dụng đã được kích hoạt.

## 29. Kiểm thử kỹ thuật theo từng tầng

### Unit test cho purchase policy

- PENDING → không gọi `grant`.
- PURCHASED được verify → grant logic được gọi.
- Token đã được xử lý → trả ALREADY_GRANTED.
- Token thuộc A, request B → ACCOUNT_MISMATCH.
- Product không trong catalog → REJECTED.
- Giao dịch bị hủy/voided → không được tái grant.
- Subscription ACTIVE lặp → không cộng initial effect, nhưng expiry vẫn cập nhật.
- Consumable qty=3, units=5 → 15 credits đúng một lần.

### Integration test với DB thật

Một test dùng PostgreSQL test transaction nên gửi **20 requests đồng thời** chứa cùng T01 đã verified. Kỳ vọng:

```text
play_purchases for T01              = 1
entitlement_grants INITIAL_GRANT T01 = 1
account_entitlements A/PREMIUM      = 1 row, active
play_delivery_jobs T01/ACK          = 1
HTTP results                        = GRANTED_NOW or ALREADY_GRANTED
```

Test này phải dùng DB có unique constraints thật; một fake Repository với `synchronized` trong một JVM không chứng minh behavior của nhiều backend instances.

### Kiểm định thứ tự/cố tình crash

1. Crash trước DB commit → không grant, retry làm đúng một lần.
2. Crash sau DB commit nhưng trước HTTP response → retry không cấp thêm.
3. Crash sau Play ACK nhưng trước đánh dấu job DONE → retry đối soát ACK mà không grant.
4. RTDN đến trước callback → grant đúng một lần.
5. Query đến trước RTDN → cũng đúng một lần.
6. Hai nguồn verify cùng lúc với trạng thái subscription khác nhau → không ghi state cũ đè state mới.
7. Refund event được giao nhiều lần → compensation đúng một lần.
8. T01 của A được B gửi lại → không chuyển account.
9. App reinstall, client query T01 lại → UI dùng quyền đã có.
10. Mạng offline ngay sau PURCHASED → claim retry, không có Premium giả.


## 30. Ví dụ unit test: phân biệt tín hiệu mới với grant thật

Trước khi test database concurrency, có thể test một hàm policy thuần để chắc chắn client/backend không coi PENDING là đã đủ điều kiện.

```kotlin
enum class VerifiedPaymentState {
    PENDING,
    PURCHASED,
    CANCELED
}

enum class GrantDecision {
    ELIGIBLE_FOR_TRANSACTION,
    WAIT_FOR_PAYMENT,
    DO_NOT_GRANT,
    ACCOUNT_MISMATCH
}

data class VerifiedClaimInput(
    val tokenOwnerAccountId: String,
    val requestingAccountId: String,
    val productId: String,
    val verifiedState: VerifiedPaymentState
)

fun decideBeforeGrant(
    value: VerifiedClaimInput
): GrantDecision {
    if (
        value.tokenOwnerAccountId !=
        value.requestingAccountId
    ) {
        return GrantDecision.ACCOUNT_MISMATCH
    }

    if (value.productId != "premium_lifetime") {
        return GrantDecision.DO_NOT_GRANT
    }

    return when (value.verifiedState) {
        VerifiedPaymentState.PENDING ->
            GrantDecision.WAIT_FOR_PAYMENT

        VerifiedPaymentState.PURCHASED ->
            GrantDecision.ELIGIBLE_FOR_TRANSACTION

        VerifiedPaymentState.CANCELED ->
            GrantDecision.DO_NOT_GRANT
    }
}
```

Test JUnit:

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class VerifiedClaimPolicyTest {
    private fun input(
        owner: String = "A",
        requester: String = "A",
        state: VerifiedPaymentState =
            VerifiedPaymentState.PURCHASED
    ) = VerifiedClaimInput(
        tokenOwnerAccountId = owner,
        requestingAccountId = requester,
        productId = "premium_lifetime",
        verifiedState = state
    )

    @Test
    fun purchasedByAIsEligibleForServerTransaction() {
        assertEquals(
            GrantDecision.ELIGIBLE_FOR_TRANSACTION,
            decideBeforeGrant(input())
        )
    }

    @Test
    fun pendingIsNotGranted() {
        assertEquals(
            GrantDecision.WAIT_FOR_PAYMENT,
            decideBeforeGrant(
                input(state = VerifiedPaymentState.PENDING)
            )
        )
    }

    @Test
    fun canceledIsNotGranted() {
        assertEquals(
            GrantDecision.DO_NOT_GRANT,
            decideBeforeGrant(
                input(state = VerifiedPaymentState.CANCELED)
            )
        )
    }

    @Test
    fun tokenOfAIsNotAutomaticallyClaimableByB() {
        assertEquals(
            GrantDecision.ACCOUNT_MISMATCH,
            decideBeforeGrant(input(requester = "B"))
        )
    }
}
```

**Điều kiện quan trọng:** `VerifiedClaimInput` trong test đại diện cho **kết quả Play đã được backend verify và resolve owner**, không phải dữ liệu do client tự khai. Hàm chỉ trả `ELIGIBLE_FOR_TRANSACTION`, **chưa cấp quyền lợi**. Mức idempotency thật phải được chứng minh bằng integration test với unique DB constraint/transaction.

### Một bài test lỗi client không đồng nghĩa lỗi server

MockPlay trả PURCHASED + token T01 rồi gọi listener hai lần chỉ chứng minh listener không crash. Nếu server grant cứ mỗi HTTP request thêm 5 credit, hệ thống vẫn lỗi. Test trên phải kết hợp **backend concurrent test** ở mục 29.

## 31. Bài thực hành: T01 được giao lại nhiều lần

### Dữ kiện chung

Ứng dụng sổ tay có sản phẩm sau:

| Thành phần | Giá trị |
| --- | --- |
| Tài khoản đã mua | **A** |
| Tài khoản khác cùng thiết bị | **B** |
| Note ví dụ | **N01** của A |
| Sản phẩm one-time | `premium_lifetime` |
| Quyền lợi one-time | `PREMIUM_EXPORT` |
| Token giao dịch ban đầu | **T01** (`TEST_PURCHASE_TOKEN_T01`, hoàn toàn giả) |
| T01 khi hoàn tất | Play xác minh **PURCHASED** |
| Ledger ban đầu | Chưa có T01 |
| Entitlement A ban đầu | Chưa bật Premium |
| Đồng bộ | Backend xử lý entitlement, Android hiển thị StateFlow |
| Subscription khác | `premium_monthly` để kiểm vòng đời ở câu riêng |
| Consumable khác | `export_credits_5`: mỗi đơn vị cấp 5 credits |

**Mỗi câu A–L là một tình huống độc lập**, quay về các dữ kiện chung trừ khi câu ghi rõ trạng thái mới. Không cộng dồn việc mua, refund, crash, account switch hoặc số credit từ câu trước.

### Câu A — callback lặp

Google Play gọi `onPurchasesUpdated(T01)` hai lần sau một giao dịch PURCHASED. Có nên chạy `grantPremium(A)` hai lần không? Khóa nào dùng để chống trùng?

### Câu B — query sau callback

Callback T01 đã được backend grant. App quay foreground, `queryPurchasesAsync(INAPP)` lại trả T01. Backend nên trả gì và có tạo thêm dòng grant không?

### Câu C — trạng thái PENDING

T01 xuất hiện trong `queryPurchasesAsync` nhưng Play xác minh vẫn PENDING. Có được cấp quyền Premium tạm hoặc acknowledge T01 không?

### Câu D — crash sau commit

Backend xử lý T01, transaction cấp Premium đã **commit**, nhưng process chết trước khi trả HTTP response. App retry cùng T01. Kết quả đúng là gì?

### Câu E — RTDN và client song song

RTDN consumer và HTTP client cùng gửi T01 vào hai backend instances. Cả hai đều vừa verify PURCHASED. Nếu chỉ dùng `synchronized` của từng process có đủ không? Cần constraint/transaction nào?

### Câu F — token T01 của A, B đăng nhập

A mua T01 và backend đã liên kết token với A. B đăng nhập trên cùng máy, query trả T01. Có thể gán `PREMIUM_EXPORT` cho B không?

### Câu G — ACK lỗi sau grant

Backend đã commit grant cho T01; gọi Google Play acknowledge timeout. Có được rollback entitlement đã commit hoặc chạy grant mới để retry ACK không? Nên lưu trạng thái gì?

### Câu H — consumable T10 với quantity=3

A mua `export_credits_5` với quantity **3**, token T10. Play xác minh PURCHASED; cùng T10 được giao **4 lần**. A phải nhận bao nhiêu credit? Có bao nhiêu lần ghi INITIAL_CREDIT vào ledger?

### Câu I — mua consumable lần thứ hai

Sau khi mua T10, A mua thêm một giao dịch hợp lệ **T11** cho 1 đơn vị `export_credits_5`. Đây là replay của T10 hay lần mua mới? Có được thêm credit không?

### Câu J — subscription gia hạn

A có `premium_monthly` token S01 đang ACTIVE. RTDN cho gia hạn gửi lại S01 cùng thông tin expiry mới. Có thể bỏ qua toàn bộ vì token đã thấy không?

### Câu K — hoàn tiền trùng

A đã có 10 credits từ T10. Google xác nhận refund 1 đơn vị (giá trị credit tương ứng -5), event refund R01 đến hai lần. Cần cập nhật ledger thế nào để số dư do giao dịch đó còn 5?

### Câu L — restore trên thiết bị mới

A cài lại app, Google Play trả T01 đang sở hữu. Backend đã grant Premium trước đó. Có cần cho A mua lại hoặc tạo grant thứ hai không? Nếu consumable đã consume, nguồn khôi phục credits là gì?

## 32. Đáp án tự đối chiếu

| Câu | Đáp án |
| --- | --- |
| **A** | **Không**. Cả hai callback cùng T01 phải đi qua backend Play verify và token ledger; chỉ một INITIAL_GRANT được commit. |
| **B** | Trả trạng thái Premium hiện có hoặc `ALREADY_GRANTED`, **không** tạo grant mới. Query là một đường khôi phục/đối soát, không phải giao dịch mới. |
| **C** | **Không** grant/ack/consume khi PENDING; hiển thị chờ, đối soát khi chuyển PURCHASED. |
| **D** | Retry idempotent: ledger T01 đã commit nên giữ Premium, không grant lần hai; nếu ACK job chưa xong thì tiếp tục. |
| **E** | **Không đủ**. Cần UNIQUE package+purchaseToken, UNIQUE grant effect, row lock/atomic transaction chung trong DB. |
| **F** | **Không**. Token gắn A không cấp quyền cho B chỉ vì Play trên máy trả T01; server check owner/account binding. |
| **G** | Giữ grant đã commit, lưu ACK job PENDING/RETRY, kiểm trạng thái ACK của Play và retry có backoff; không grant lần nữa. |
| **H** | **15 credits** (3 × 5), ghi **một** INITIAL_CREDIT effect (+15) cho T10, bất kể 4 delivery. |
| **I** | T11 là token **mới**, được verify thì có thể cấp thêm **5 credits** đúng một lần. |
| **J** | Không cấp initial Premium trùng, nhưng **phải requery và cập nhật expiry/trạng thái mới nhất** của subscription S01. |
| **K** | Ghi một compensating debit `REFUND:R01=-5` có unique event ID; replay R01 không trừ tiếp, contribution còn +5. |
| **L** | Không mua lại/cấp lần hai. Backend trả entitlement A. Consumable đã consume cần **credit ledger backend**, không suy số dư từ active purchases trên thiết bị. |

### Bài tập lập trình mở rộng

1. Tạo `PurchaseEventSink` để callback và query cùng gọi một ingestion use case.
2. Tạo BillingClient với `enablePendingPurchases(PendingPurchasesParams...)` và auto reconnection; query lại khi kết nối.
3. Viết fake Google verification trả PENDING, PURCHASED, canceled, 5xx; chắc chắn không grant ở các trường hợp chưa xác minh.
4. Thêm unique constraint cho `purchaseToken`, grant effects và ack jobs.
5. Viết integration test 20 request đồng thời T01; assert chỉ một grant.
6. Test crash trước/sau commit, sau Play ACK trước khi ghi job DONE.
7. Tạo consumable credit ledger idempotent, test quantity=3 và refund R01 giao hai lần.
8. Test account A → B với T01 đã bind A.
9. Test subscription S01 đổi expiry mà không tạo thêm initial grant.
10. Test UI restore mua hàng, app offline và server timeout bằng StateFlow.
11. Test Play license tester với pending purchases và test track phù hợp (không dùng tiền/người dùng thật ngoài quy trình).
12. Thêm dashboard cảnh báo ACK jobs trễ và chênh lệch Play/ledger.

**Tiêu chí đạt:** cùng một token được gửi 1, 2 hoặc 20 lần qua các đường khác nhau vẫn chỉ tạo đúng business effect hợp lệ; giao dịch mới với token mới vẫn được xử lý; refund/subscription state được đối soát chính xác.

## 33. Những lỗi triển khai thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Grant ngay khi Billing callback OK | Có thể chưa verify hoặc đang PENDING | Verify backend, cấp khi đủ điều kiện |
| Tạo grant trong từng `onPurchasesUpdated` | Callback lặp làm cấp trùng | Một ingestion use case chung |
| Query purchases = mua mới | Restore cộng lại credits | Idempotency bằng token |
| Dùng `orderId` làm PK | Có giao dịch không có order ID | Dùng purchaseToken |
| Dùng `productId` làm khóa giao dịch | Không phân biệt các lần mua consumable | Token theo purchase |
| `SELECT exists` rồi grant ngoài transaction | Race của hai requests | Unique + lock + transaction |
| Mutex trong một backend instance | Instance khác vẫn cộng thêm | Constraint ở DB chung |
| Xóa ledger sau khi xử lý | Token cũ có thể được grant lại | Giữ audit/retention theo policy |
| Client giữ `isPremium=true` vĩnh viễn trong Room | Quyền sai sau revoke/refund | Server là nguồn chân lý |
| Acknowledge trước khi ghi grant bền | Crash làm mất quyền lợi đã ack | Commit grant + job trước |
| Ack lỗi rồi grant lại | Cấp trùng | Retry riêng ACK job |
| Không ack/consume PURCHASED | Có thể auto-refund | Deadline monitoring/retry |
| Consume token là “cộng credit” | Replay làm cộng thêm | Credit ledger một lần |
| Bỏ qua quantity | Mua 3 chỉ nhận 1 hoặc bị cộng 3× sai | Lấy quantity đã verify |
| Refund lặp trừ nhiều lần | Số dư âm sai | Compensating event idempotent |
| Subscription tokenSeen → return | Bỏ lỡ renewal/hold/revoke | Reconcile status/expiry mỗi event cần |
| CANCELED subscription → revoke ngay | Cắt sớm kỳ đã trả | Kiểm expiry/lifecycle |
| B nhận token A rồi claim | Lộ quyền qua tài khoản | Bind token owner/obfuscatedAccountId |
| RTDN tự grant không verify | Có thể dùng event stale/không hợp lệ | Query Play Developer API |
| Dedupe chỉ messageId | Hai nguồn vẫn cấp trùng | Token + ledger |
| Offline tự mở Premium vì “Play OK” | Quyền chưa được xác minh | UI Verifying; retry |
| Chỉ test callback một lần | Không bắt lỗi replay | Test callback/query/RTDN/crash/concurrent |
| Log Purchase.toString/token | Lộ dữ liệu giao dịch | Safe diagnostic codes |
| Dùng service credentials trong APK | Lộ backend quyền Play | Chỉ lưu ở server |
| Không test bản phát hành Play | Sai integration/restore thật | License testers + test tracks |

## 34. Checklist nghiệm thu

- [ ] Mỗi luồng mua mới có account app đã được xác minh và product catalog hợp lệ.
- [ ] Client không cấp entitlement trực tiếp sau BillingResponseCode.OK.
- [ ] Có đường xử lý PENDING không grant/ack.
- [ ] Callback và query purchases dùng chung processor.
- [ ] Query purchases sau kết nối và khi cần restore/foreground theo policy.
- [ ] Có xử lý ITEM_ALREADY_OWNED, USER_CANCELED, service disconnected.
- [ ] Backend gọi Google Play Developer API để verify token trước khi grant.
- [ ] Package/product/state/quantity và account binding được kiểm.
- [ ] purchaseToken được lưu bền với unique constraint thích hợp.
- [ ] Initial grant effect có unique index và transaction chung với entitlement.
- [ ] Hai backend instances nhận cùng T01 không tạo hai grant.
- [ ] Transaction commit rồi HTTP timeout, retry không cấp trùng.
- [ ] Token B claim của A không được chuyển ownership.
- [ ] Non-consumable, consumable và subscription có policy riêng.
- [ ] Multi-quantity dùng lượng verified, một grant effect theo token.
- [ ] Usage credits có idempotency key độc lập.
- [ ] Refund/voided có compensating ledger và không cấp lại token cũ.
- [ ] Subscription expiry/grace/hold/cancel/revoke được map theo Play lifecycle.
- [ ] Linked purchase token được reconcile để tránh entitlement trùng giữa account.
- [ ] Ack/consume thực hiện khi có grant bền, với retry job có unique constraint.
- [ ] Có monitoring acknowledgement deadline và lỗi Google API.
- [ ] RTDN được xác thực, xử lý lại an toàn và không tự grant từ message.
- [ ] Replay RTDN không tạo grant, nhưng subscription state vẫn được cập nhật.
- [ ] Worker offline retry không dùng token/account sai và không grant local.
- [ ] Room cache Premium tách session A/B, có refresh từ backend.
- [ ] UI phân biệt PaymentPending, Verifying, Active và RetryableError.
- [ ] API thực hiện tính năng Premium kiểm entitlement phía server.
- [ ] Consumable credits khôi phục từ backend ledger sau reinstall.
- [ ] Không log purchaseToken, raw Purchase, Play service credentials.
- [ ] Unit tests cover PURCHASED/PENDING/mismatch, refund và quantity.
- [ ] Integration tests cover duplicate/concurrency và crash/retry.
- [ ] Test bằng license tester, Play testing track và pending purchase giả.
- [ ] Có runbook hỗ trợ mua hàng chưa kích hoạt, duplicate và refund.
- [ ] Không kết luận QA hoàn tất chỉ từ tài liệu STEP 4.

## 35. Ghi nhớ

- **Nhận lại kết quả giao dịch là hiện tượng bình thường**, không phải dấu hiệu người dùng mua thêm.
- **purchaseToken là định danh chống cấp trùng cốt lõi**, không phải orderId hoặc callback count.
- **Không cấp quyền từ client callback**: Play xác minh giao dịch, backend quyết định entitlement theo account và catalog.
- **PENDING không được grant**; PURCHASED là điều kiện để backend verify và tạo business effect.
- **Unique constraint + transaction chung** mới bảo vệ được hai request đồng thời, nhiều backend instances và retry sau crash.
- **Acknowledge/consume là việc riêng sau grant bền**, phải retry đúng hạn và không làm chạy lại initial grant.
- **Consumable có quantity và usage ledger**, còn subscription cần cập nhật vòng đời; không áp cùng một logic “bật Premium” cho mọi SKU.
- **Refund/revoke cũng idempotent**: dùng adjustment ledger, không xóa lịch sử khiến token cũ được grant lại.
- **RTDN, callback và query** phải hội tụ ở một pipeline; mỗi nguồn có thể đến trước hoặc sau.
- **App account A/B không phải Play account**, nên quyền lợi cần bind owner, không tự chuyển khi đổi đăng nhập.
- **Compose/Room chỉ phản ánh quyền server đã xác nhận**, không tự tạo quyền Premium để giải quyết lỗi offline.
- STEP 4 chỉ xác nhận Markdown đã được ghi đầy đủ và đọc lại; **kiểm thử chạy thật/QA nội dung chuyên môn** thuộc các bước sau.

### Tài liệu tham khảo chính thức

- [Android Developers — Integrate the Google Play Billing Library](https://developer.android.com/google/play/billing/integrate): kết nối BillingClient, listener, query, xử lý pending, acknowledgement và consumption.
- [Android Developers — Play Billing Library release notes](https://developer.android.com/google/play/billing/release-notes): phiên bản, thay đổi API và quy tắc tương thích (gồm 9.2.1 tại thời điểm soạn).
- [Android Developers — Fight fraud and abuse](https://developer.android.com/google/play/billing/security): verify server, purchaseToken uniqueness, account binding và phòng chống gian lận.
- [Android Developers — One-time product lifecycle](https://developer.android.com/google/play/billing/lifecycle/one-time): quá trình mua, grant, acknowledgement/consume, hoàn tiền.
- [Android Developers — Subscription lifecycle](https://developer.android.com/google/play/billing/lifecycle/subscriptions): subscriptionsv2, trạng thái, renewal/expiry và RTDN.
- [Google Play Developer API — purchases.productsv2.getproductpurchasev2](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.productsv2/getproductpurchasev2): kiểm trạng thái one-time product.
- [Google Play Developer API — purchases.subscriptionsv2.get](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.subscriptionsv2/get): kiểm subscription theo token.
- [Google Play Developer API — API reference](https://developers.google.com/android-publisher/api-ref/rest): verify, acknowledge, consume, revoke/voided purchases.
- [Google Play — Real-time developer notifications](https://developer.android.com/google/play/billing/rtdn-reference): thông báo backend và đối soát.
- [Android Developers — Test your Google Play Billing integration](https://developer.android.com/google/play/billing/test): license testers, test tracks và tình huống giao dịch chờ.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): retry có ràng buộc và xử lý nền.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): dữ liệu local, transaction và Flow.
