# Phân biệt đang chờ, thành công, hủy và thất bại của giao dịch

Trong ứng dụng sổ tay Android, người dùng bấm **Mua gói Pro** để mở khả năng đồng bộ nhiều thiết bị, tăng giới hạn đính kèm hoặc mua một lượt **xuất PDF nâng cao**. Giao diện Google Play xuất hiện. Sau vài giây, ứng dụng nhận một callback với mã `BillingResponseCode.OK`. **Có được mở Pro ngay?** Chưa chắc: giao dịch có thể vẫn ở `Purchase.PurchaseState.PENDING`, nghĩa là chưa thanh toán hoàn tất. Ngược lại, nếu callback bị mất vì ứng dụng thoát trong lúc thanh toán, người dùng có thể đã trả tiền dù client không nhìn thấy kết quả.

Bài này tập trung một kỹ năng quan trọng của chương **Giao dịch mở rộng**: **phân biệt đang chờ, thành công, hủy và thất bại của giao dịch trên nhiều lớp thông tin**. Đây là một phần của lộ trình **ANDROID_APPLICATION_DEVELOPMENT** — xây dựng ứng dụng bằng **Kotlin và Jetpack Compose**, tổ chức UI bằng **ViewModel/StateFlow**, lưu lịch sử xử lý trong **Room**, dùng **WorkManager** khi cần gửi lại biên nhận/đối soát, kiểm thử thực tế và phát hành qua **Google Play**.

**Thông điệp quan trọng nhất:** `BillingResult.responseCode` cho biết **kết quả một thao tác với thư viện Play Billing**; `Purchase.purchaseState` cho biết **trạng thái thanh toán của bản ghi mua hàng**; **entitlement** trong hệ thống của bạn cho biết **người dùng thực sự được sử dụng tính năng gì** sau khi xác minh. **Không dùng ba thứ như một boolean “đã mua thành công”.**

> **Mốc API:** Tại thời điểm biên soạn **15/12/2026**, tài liệu phát hành Google Play Billing Library công bố **9.2.1 (08/12/2026)**. Những ví dụ sử dụng API phù hợp PBL 9.x ở mức minh họa; khi triển khai, phải kiểm tài liệu và chính sách phiên bản thực tế của dự án. Tham khảo [release notes](https://developer.android.com/google/play/billing/release-notes) và [hướng dẫn tích hợp](https://developer.android.com/google/play/billing/integrate). Không sao chép các đoạn học tập làm một hệ thống thanh toán production khi chưa thêm backend verification, DI và kiểm thử thiết bị.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **kết quả mở checkout**, **trạng thái Purchase**, **quyết định server** và **quyền Pro thực tế**.
2. Giải thích các trạng thái `PENDING`, `PURCHASED`, `UNSPECIFIED_STATE` cùng các mã `OK`, `USER_CANCELED` và nhóm lỗi `BillingResponseCode`.
3. Không nhầm **người dùng đóng màn thanh toán** với **một giao dịch thanh toán chậm sau đó bị hủy**.
4. Không nhầm **hủy gia hạn subscription** với **mất quyền sử dụng ngay**.
5. Thiết kế UI cho **đang khởi tạo, đang chờ thanh toán, đang xác minh, có quyền, đã hủy và chưa rõ kết quả**.
6. Sử dụng `PurchasesUpdatedListener.onPurchasesUpdated` đúng cách và phục hồi bằng `queryPurchasesAsync`.
7. Hiểu lý do `launchBillingFlow` trả `OK` không chứng minh đã có một purchase đã thanh toán.
8. Khởi tạo `BillingClient` với hỗ trợ pending purchases và quy tắc kết nối phiên bản mới.
9. Chuyển purchase token tới backend để **verify qua Google Play Developer API**; không cấp entitlement chỉ từ dữ liệu client.
10. Phân biệt **acknowledge**, **consume**, deadline và các trường hợp chưa được phép gọi.
11. Thiết kế đồng bộ hóa **idempotent** để callback, query, RTDN và WorkManager không cấp Pro nhiều lần.
12. Dùng Room lưu **trạng thái quan sát/đối soát**, không lưu dữ liệu thanh toán nhạy cảm tùy tiện.
13. Chặn giao dịch thuộc tài khoản A không bị gán sang tài khoản B sau logout/login.
14. Xử lý mất mạng, process death, pending→purchased trong khi app không chạy, refund, revoke và subscription lifecycle.
15. Kiểm thử bằng license testers, các **slow test cards** và Play Billing Lab, đồng thời có câu trả lời khi người dùng nói “Tôi đã trả tiền nhưng app chưa mở Pro”.

## 2. Tình huống xuyên suốt: mở gói Pro cho sổ tay

Ứng dụng có hai nhóm sản phẩm giả định:

| Loại | ID minh họa | Quyền cấp nếu hợp lệ |
| --- | --- | --- |
| One-time non-consumable | `notebook_pro_lifetime` | Quyền Pro vĩnh viễn theo chính sách sản phẩm, có thể bị revoke |
| One-time consumable | `export_pdf_credit` | Cộng số lượt xuất PDF theo số lượng đã mua |
| Subscription | `notebook_pro_monthly` | Pro trong khoảng thời gian quyền subscription còn hiệu lực |

Các ID là **dữ liệu ví dụ**, không phải Product IDs đã tồn tại trong Google Play Console.

### Bốn câu nói thường nghe nhưng không tương đương

- “Tôi vừa bấm nút mua”: mới là **ý định**.
- “Google Play trả OK”: một thao tác Play Billing vừa thành công; **chưa đủ** để nói thanh toán xong.
- “Purchase có `PURCHASED`”: Play Client báo mua hàng đã hoàn tất; **vẫn cần xác minh và gắn đúng account**.
- “Backend đã xác minh, ghi entitlement hợp lệ”: ứng dụng có thể mở quyền phù hợp với điều kiện server và chính sách sản phẩm.

### Mô hình ba tầng

```mermaid
flowchart TD
    U["Người dùng chọn Mua Pro"] --> UI["Compose purchase UI"]
    UI --> B["BillingClient / Google Play checkout"]
    B --> BR["BillingResult: OK / USER_CANCELED / ERROR..."]
    B --> P["Purchase.purchaseState: PENDING / PURCHASED / UNKNOWN"]
    P --> V["Backend verify purchaseToken qua Play API"]
    V --> DEC{"Payment hợp lệ, account đúng, entitlement hợp lệ?"}
    DEC -->|Có| ENT["Server entitlement được cấp/cập nhật"]
    DEC -->|Không| DENY["Không cấp quyền; hiển thị trạng thái phù hợp"]
    ENT --> ACK["Acknowledge/consume theo loại sản phẩm"]
    ENT --> VM["ViewModel / StateFlow phản ánh quyền"]
    VM --> UI
    BR -. "Không tự chứng minh đã thanh toán" .-> ENT
```

## 3. Phân biệt rõ bốn loại trạng thái

Một hệ thống hoàn chỉnh có **bốn chiều**, không phải một enum duy nhất:

| Chiều | Ví dụ trạng thái | Ai quyết định |
| --- | --- | --- |
| **Checkout attempt** | `LAUNCHING`, `FLOW_OPEN`, `CANCELED_BY_USER`, `LAUNCH_FAILED` | App + BillingResult |
| **Purchase payment** | `PENDING`, `PURCHASED`, `UNSPECIFIED_STATE` | Google Play |
| **Verification/provisioning** | `VERIFYING`, `VERIFIED`, `REJECTED`, `RETRY_REQUIRED` | Backend của app |
| **Entitlement** | `INACTIVE`, `ACTIVE`, `EXPIRED`, `REVOKED` | Backend theo purchase + sản phẩm + thời hạn |

### Vì sao không gộp thành `isSuccess`?

Một giao dịch có thể có:

```text
Checkout attempt:   FLOW_OPEN / callback OK
Payment:            PENDING
Verification:       chưa được phép cấp entitlement
Entitlement:        INACTIVE
UI:                 "Đang chờ thanh toán"
```

Hoặc:

```text
Checkout attempt:   callback không tới (app đã bị kill)
Payment:            PURCHASED trên Google Play
Verification:       VERIFIED trên backend
Entitlement:        ACTIVE
UI:                 cần sync lại khi mở app
```

Nếu chỉ lưu `wasPurchaseSuccessful = true/false`, bạn sẽ không thể biểu diễn hai trường hợp đó một cách chính xác.

## 4. Từ ngữ “thành công” có nhiều nghĩa

| Quan sát | Có nghĩa là gì? | Có thể mở Pro ngay? |
| --- | --- | --- |
| `launchBillingFlow` trả `BillingResponseCode.OK` | Flow được chấp nhận/khởi chạy theo kết quả trả về | **Không** |
| `onPurchasesUpdated(OK, purchases)` | Callback có thể chứa purchase để xử lý | **Phải kiểm từng Purchase** |
| `Purchase.purchaseState == PENDING` | Thanh toán chưa hoàn tất | **Không cấp mới** |
| `Purchase.purchaseState == PURCHASED` | Play client báo thanh toán hoàn tất | **Chưa, phải verify và kiểm account/quyền** |
| Backend verify và grant entitlement | Quyền được ghi bền vững theo policy | **Có, theo hiệu lực của entitlement** |
| Backend ACK Google Play thành công | Đã báo giao hàng được xử lý | **Không thay thế việc grant/verify** |
| Server đã ACK nhưng app UI chưa refresh | Quyền có thể đã tồn tại trên backend | Sync lại entitlement, tránh bắt trả tiền lần nữa |

Một callback có mã `OK` **không tự chứng minh** việc hàng hóa được thanh toán thành công. Đây là nguồn gốc của nhiều lỗi “người dùng chưa trả tiền nhưng đã mở Pro”.

## 5. PurchaseState thật của Google Play Billing Library

Trong `com.android.billingclient.api.Purchase.PurchaseState`, ba giá trị quan trọng là:

| Hằng | Ý nghĩa | Hành động |
| --- | --- | --- |
| `PENDING = 2` | Giao dịch đang chờ một bước thanh toán/hoàn tất khác | Lưu theo dõi, thông báo chờ, **không grant hoặc acknowledge** |
| `PURCHASED = 1` | Bản ghi mua hàng đã hoàn tất theo Google Play | Gửi backend verify; grant khi hợp lệ; sau đó acknowledge/consume |
| `UNSPECIFIED_STATE = 0` | Trạng thái không xác định | Không grant; kiểm lại qua Play/backend; báo chưa thể xác nhận |

**Đặc biệt: `PurchaseState` không có giá trị `CANCELED` hoặc `FAILED`.** Hai tình huống này được quan sát qua **mã kết quả thao tác**, trạng thái lifecycle từ backend/Google Play Developer API, RTDN hoặc kiểm tra thực tế khác.

Tham khảo [Purchase.PurchaseState API](https://developer.android.com/reference/com/android/billingclient/api/Purchase.PurchaseState).

### Sai lầm do lập trình theo dự đoán

```kotlin
// Sai: Purchase.PurchaseState.CANCELED không tồn tại.
// if (purchase.purchaseState == Purchase.PurchaseState.CANCELED) ...
```

Đúng là phân biệt:

- `BillingResponseCode.USER_CANCELED`: người dùng hủy/dismiss một checkout flow.
- Pending purchase bị hủy/expired về sau: kiểm thông tin phía server/RTDN/Developer API.
- Subscription cancellation: logic vòng đời riêng, **có thể vẫn còn entitlement tới expiry**.

## 6. BillingResponseCode là trạng thái thao tác, không phải mua hàng

`BillingResult.responseCode` mô tả kết quả một lời gọi/callback Billing Library.

| Code | Trường hợp điển hình | Cách xử lý UI |
| --- | --- | --- |
| `OK (0)` | Thao tác API thành công, có thể có purchases | Kiểm dữ liệu và purchase state |
| `USER_CANCELED (1)` | Người dùng đóng/hủy flow | Không báo đã thanh toán; trở lại màn lựa chọn |
| `SERVICE_UNAVAILABLE (2)` | Dịch vụ tạm chưa phục vụ được | Thử lại phù hợp sau khi kiểm trạng thái |
| `BILLING_UNAVAILABLE (3)` | Khả năng billing không khả dụng trên thiết bị/tài khoản | Thông báo rõ, không retry vô hạn |
| `ITEM_UNAVAILABLE (4)` | Product/offer không mua được trong hoàn cảnh đó | Làm mới ProductDetails, kiểm cấu hình/eligibility |
| `DEVELOPER_ERROR (5)` | Dùng API sai hoặc cấu hình sai | Sửa code/Play Console, không đổ lỗi người dùng |
| `ERROR (6)` | Lỗi chung của thao tác Billing | Ghi lỗi an toàn, đối soát trạng thái |
| `ITEM_ALREADY_OWNED (7)` | Người dùng đã sở hữu item được mua | Query purchases, restore entitlement |
| `ITEM_NOT_OWNED (8)` | Thao tác cần sở hữu item nhưng không sở hữu | Kiểm dữ liệu/chủ sở hữu, không grant |
| `SERVICE_DISCONNECTED (-1)` | Mất kết nối Billing service | Reconnect hoặc dùng auto-reconnection |
| `FEATURE_NOT_SUPPORTED (-2)` | Tính năng không được hỗ trợ | Fallback phù hợp |
| `NETWORK_ERROR (12)` | Lỗi mạng trong thao tác | Không đoán thanh toán thất bại; query/reconcile |

Các mã/ý nghĩa có thể thay đổi hoặc bổ sung theo thư viện. `SERVICE_TIMEOUT` là mã đã deprecated ở các bản mới; xem [BillingResponseCode API](https://developer.android.com/reference/com/android/billingclient/api/BillingClient.BillingResponseCode).

### Lỗi kỹ thuật không luôn là kết quả thanh toán cuối

Giả sử Google Play đã hoàn tất mua nhưng mạng đứt trước khi callback client nhận được. Một lỗi network/disconnect **không phải chứng cứ** rằng không có purchase. Luôn có đường đối soát lại.

## 7. Ba nghĩa rất khác nhau của “hủy”

| Người dùng nói “Tôi đã hủy” | Trạng thái thật | Có thể còn quyền? |
| --- | --- | --- |
| Đóng checkout khi chưa trả | `USER_CANCELED` của flow | Không có quyền **mới** từ lần thử đó |
| Thanh toán chậm `PENDING` bị hủy/expired về sau | Play backend báo canceled/pending expired | Không grant từ purchase đang chờ |
| Tắt **tự gia hạn subscription** | Subscription có thể canceled nhưng chưa hết thời hạn đã trả | **Có thể tiếp tục dùng đến expiry** |
| Hoàn tiền/thu hồi giao dịch đã mua | Refund/revocation do Play/backend xác nhận | Thường phải cập nhật/tước entitlement theo hiệu lực |
| Người dùng logout ứng dụng | Không phải hành động Play billing | Purchase có thể còn, chỉ đổi phiên UI |

**Không được dùng cùng một enum `CANCELED` cho mọi trường hợp và xóa quyền ngay lập tức.** Hủy một lần thử checkout khác bản chất với hủy chu kỳ gia hạn của một subscription còn đang có hiệu lực.

## 8. “Thất bại” cũng không chỉ có một nghĩa

Có ít nhất bốn nhóm lỗi:

1. **Không khởi chạy được checkout:** `launchBillingFlow` trả mã lỗi, chưa chắc có thao tác thanh toán.
2. **User không thanh toán được/không hoàn tất:** payment method bị từ chối, pending hết hạn hoặc hủy về sau.
3. **Client không xác minh được kết quả:** callback bị mất, mạng lỗi, `queryPurchasesAsync` không thành công, server verification chưa trả.
4. **Giao dịch đã mua nhưng provision không xong:** Play báo `PURCHASED`, backend lỗi hoặc chưa gắn account nên chưa cấp Pro.

### Chính sách UI

| Nhóm | Không nên nói | Nên nói |
| --- | --- | --- |
| Checkout chưa mở | “Thanh toán thất bại” khi API cấu hình sai | “Chưa thể mở thanh toán” |
| User dismiss | “Có lỗi thẻ thanh toán” | “Bạn đã đóng quá trình mua” |
| Pending | “Mua thành công” | “Đang chờ xác nhận thanh toán” |
| Verification timeout | “Bạn chưa trả tiền” | “Chưa thể xác nhận giao dịch; chúng tôi sẽ kiểm tra lại” |
| Provisioning lỗi | “Không tìm thấy giao dịch” nếu token đã mua | “Đang xử lý quyền truy cập sau thanh toán” |
| Server từ chối có căn cứ | “Ứng dụng lỗi, thử trả lần nữa” | “Giao dịch không hợp lệ/không thuộc tài khoản này” theo policy |

Cách diễn đạt trung thực giúp giảm việc người dùng bấm mua lần nữa khi giao dịch cũ đang chờ.

## 9. Quy trình chuẩn cho một lần mua

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant UI as Compose/ViewModel
    participant PLAY as Google Play Billing
    participant API as Backend của ứng dụng
    participant DB as Entitlement DB
    U->>UI: Nhấn Mua Pro
    UI->>PLAY: launchBillingFlow(ProductDetails/offer)
    PLAY-->>UI: BillingResult khởi chạy
    PLAY-->>UI: onPurchasesUpdated(result, purchases)
    alt Purchase PENDING
        UI->>UI: Hiển thị chờ, không cấp quyền
    else Purchase PURCHASED
        UI->>API: Gửi token để verify (không truyền secret Play)
        API->>PLAY: Google Play Developer API
        PLAY-->>API: Trạng thái có thẩm quyền
        API->>DB: Grant entitlement idempotent khi hợp lệ
        API->>PLAY: Acknowledge hoặc consume theo loại
        API-->>UI: Entitlement mới và trạng thái xử lý
        UI->>UI: Hiển thị Pro khi server cho phép
    else USER_CANCELED / lỗi
        UI->>UI: Thông báo kết quả flow, giữ khả năng restore
    end
```

### Bất biến phải giữ

- Không grant chỉ vì `launchBillingFlow` trả `OK`.
- Không grant chỉ vì `onPurchasesUpdated` có `BillingResponseCode.OK`.
- Không grant mới khi `PurchaseState.PENDING`.
- Không acknowledge/consume khi `PENDING`.
- Chỉ grant dựa trên purchase đã được verify và **gắn đúng principal/account**.
- Xử lý lại cùng token phải idempotent; không nhân đôi credit.
- Không coi response lỗi mạng là “không mua” khi chưa đối soát.

## 10. Pending purchase: giao dịch có thể kéo dài ngoài ứng dụng

Một người dùng chọn phương thức thanh toán cần hoàn tất sau, hoặc một lần mua còn cần xác nhận từ bên ngoài. Google Play có thể trả `PENDING`:

```text
09:00  Mở checkout.
09:01  Google Play trả Purchase(PENDING).
09:02  Người dùng đóng ứng dụng.
14:00  Thanh toán được hoàn tất ngoài ứng dụng.
14:01  Purchase chuyển PURCHASED trên hệ thống Play.
14:02  Backend RTDN và/hoặc lần client query sau phát hiện.
14:05  Backend verify, grant và acknowledge/consume.
```

Trong khoảng 09:01–14:00:

- UI ghi “Đang chờ thanh toán”.
- Gói Pro mới **chưa được mở**.
- App có thể cung cấp đường xem hướng dẫn hoàn tất payment.
- Không liên tục mở lại checkout để “kích hoạt” giao dịch chờ.
- Không gọi acknowledge vì chưa có quyền cần xác nhận đã giao.

### Khi thanh toán pending bị hủy

Nếu pending bị hủy hoặc expired, không grant. RTDN của one-time purchase có thể là `ONE_TIME_PRODUCT_CANCELED`; với pending subscription có event tương ứng. Khi xử lý thông báo, **gọi Play Developer API để lấy trạng thái mới nhất**, không suy từ một tên event đơn lẻ.

## 11. Khi nào ba ngày acknowledge bắt đầu?

Theo tài liệu Google Play:

- Với giao dịch `PENDING`, **chưa** acknowledge.
- Khi nó chuyển sang `PURCHASED`, cửa sổ acknowledge thông thường **ba ngày** mới bắt đầu.
- Nếu mua hàng đã hoàn tất mà ứng dụng không acknowledge theo quy định, có rủi ro **tự động hoàn tiền và thu hồi quyền**.
- License testers có thời gian thử nghiệm **rút ngắn**, phổ biến **ba phút** cho kịch bản không acknowledge, không phải ba ngày.

### Ví dụ

```text
Thứ Hai 09:00: PENDING
Thứ Tư 17:00: PURCHASED

Cửa sổ 3 ngày tính từ khi PURCHASED,
không phải từ lúc PENDING hôm thứ Hai.
```

### Acknowledge không phải một nút bấm UI

Đó là thông báo ứng dụng đã xử lý và cấp sản phẩm theo quy trình hợp lệ. Nên đặt ở backend hoặc nơi có thể thực thi lại an toàn; không phụ thuộc một Activity còn mở.

Tham khảo [Play Billing integration – handle pending/acknowledge](https://developer.android.com/google/play/billing/integrate).

## 12. Tạo BillingClient đúng yêu cầu pending

Ví dụ cho Play Billing Library 9.x, với one-time products:

```kotlin
import android.content.Context
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.PendingPurchasesParams
import com.android.billingclient.api.PurchasesUpdatedListener

fun buildBillingClient(
    appContext: Context,
    listener: PurchasesUpdatedListener
): BillingClient {
    val pendingParams =
        PendingPurchasesParams.newBuilder()
            .enableOneTimeProducts()
            .build()

    return BillingClient.newBuilder(
        appContext.applicationContext
    )
        .setListener(listener)
        .enablePendingPurchases(pendingParams)
        .enableAutoServiceReconnection()
        .build()
}
```

### Ghi chú quan trọng

- `enablePendingPurchases()` dạng **không có tham số** đã bị bỏ trong PBL 8.x; sử dụng `PendingPurchasesParams`.
- Có thể bật `enablePrepaidPlans()` khi app bán gói prepaid subscription và đã triển khai đúng lifecycle pending cho loại đó.
- `enableAutoServiceReconnection()` có ở PBL 8+; nó không có nghĩa mạng luôn sẵn sàng hoặc purchase luôn xác minh được.
- Dùng `applicationContext` cho billing service, còn `launchBillingFlow` phải nhận **Activity phù hợp**.
- Thiết lập `PurchasesUpdatedListener` là bắt buộc để nhận kết quả flow khi app có kết nối phù hợp.
- Không tạo nhiều BillingClient vô tội vạ mỗi lần Compose recomposition.

### Dependency Gradle minh họa

```kotlin
dependencies {
    implementation(
        "com.android.billingclient:billing:9.2.1"
    )
}
```

Đây là **mốc phiên bản đã được công bố ngày 08/12/2026**; dự án cần cập nhật version theo lịch hỗ trợ/các thay đổi API, không copy mù trong tương lai.

## 13. Kết nối BillingClient và đối soát ngay khi sẵn sàng

Một client có thể mất kết nối với Play Store, kể cả trong khi user đang dùng ứng dụng. Cần tạo kết nối khi app còn foreground và đối soát purchases sau khi kết nối thành công.

```kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.BillingClientStateListener
import com.android.billingclient.api.BillingResult

fun connectBilling(
    client: BillingClient,
    onConnected: () -> Unit,
    onNotConnected: (Int) -> Unit
) {
    client.startConnection(
        object : BillingClientStateListener {
            override fun onBillingSetupFinished(
                result: BillingResult
            ) {
                if (result.responseCode ==
                    BillingClient.BillingResponseCode.OK
                ) {
                    onConnected()
                } else {
                    onNotConnected(result.responseCode)
                }
            }

            override fun onBillingServiceDisconnected() {
                // Khi đã bật auto-reconnection, không
                // tự startConnection() lặp từ callback này.
                // Chỉ cập nhật trạng thái UI/telemetry nếu cần.
            }
        }
    )
}
```

### Vì sao phải query sau khi kết nối?

Listener có thể không nhận kết quả một purchase khi:

- App bị kill trong lúc thanh toán.
- Người dùng chuyển sang thiết bị khác.
- Purchase pending hoàn tất khi app không chạy.
- Người dùng đổi từ Play Store/khuyến mãi ngoài ứng dụng.
- Mạng đứt ngay trước callback.
- Backend đã nhận RTDN nhưng UI vẫn giữ cache cũ.

Sau khi kết nối, gọi `queryPurchasesAsync` cho những product types mà app có; khi quay lại foreground, đối soát lại theo policy.

**Không** xây hệ thống “chỉ xử lý callback `onPurchasesUpdated`, nếu app chết thì người dùng mất Pro”.

## 14. onPurchasesUpdated: phân loại result trước, rồi từng purchase

```kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.BillingResult
import com.android.billingclient.api.Purchase
import com.android.billingclient.api.PurchasesUpdatedListener

class SafePurchasesListener(
    private val sink: PurchaseEventSink
) : PurchasesUpdatedListener {

    override fun onPurchasesUpdated(
        result: BillingResult,
        purchases: List<Purchase>?
    ) {
        when (result.responseCode) {
            BillingClient.BillingResponseCode.OK -> {
                if (purchases.isNullOrEmpty()) {
                    sink.onUncertainResult(
                        "OK nhưng không có purchase để xử lý"
                    )
                } else {
                    purchases.forEach(sink::onPurchaseObserved)
                }
            }

            BillingClient.BillingResponseCode.USER_CANCELED ->
                sink.onCheckoutCanceled()

            else -> sink.onBillingOperationError(
                result.responseCode
            )
        }
    }
}

interface PurchaseEventSink {
    fun onPurchaseObserved(purchase: Purchase)
    fun onCheckoutCanceled()
    fun onUncertainResult(reason: String)
    fun onBillingOperationError(code: Int)
}
```

### Hành vi cần nhớ

- `OK` và list không rỗng: xử lý **từng Purchase** ở bước tiếp theo, không grant ngay.
- `OK` nhưng list null/rỗng: **chưa xác định**, query lại/đối soát theo chính sách; không giả định PURCHASED.
- `USER_CANCELED`: đánh dấu lần checkout vừa bị user đóng/hủy, không tự xóa entitlement đã có.
- Lỗi khác: phân loại mạng/dịch vụ/configuration. Không suy purchase cuối cùng thất bại nếu chưa kiểm nguồn sự thật.

### Không lưu raw debugMessage thành thông báo cho người dùng

`BillingResult.debugMessage` giúp chẩn đoán nhưng không nhất thiết là text ổn định/được bản địa hóa cho UX. Dùng mapping tới thông điệp tiếng Việt phù hợp và chỉ log metadata không nhạy cảm.

## 15. Tách phép phân loại purchase thành hàm thuần

Bước quyết định payment state nên được kiểm thử độc lập.

```kotlin
import com.android.billingclient.api.Purchase

sealed interface PaymentObservation {
    data object Pending : PaymentObservation
    data object PurchasedNeedsVerification :
        PaymentObservation
    data object Unknown : PaymentObservation
}

fun classifyPaymentState(
    purchaseState: Int
): PaymentObservation = when (purchaseState) {
    Purchase.PurchaseState.PENDING ->
        PaymentObservation.Pending

    Purchase.PurchaseState.PURCHASED ->
        PaymentObservation.PurchasedNeedsVerification

    else -> PaymentObservation.Unknown
}
```

### Điều hàm **không** được làm

Không có:

```kotlin
if (purchase.purchaseState ==
    Purchase.PurchaseState.PURCHASED
) {
    entitlementRepository.setProEnabled(true)
}
```

Nếu gọi thế này, dữ liệu từ client chưa được backend xác minh và chưa kiểm quyền tài khoản. Classifier chỉ định nghĩa **bước tiếp theo**, không quyết định quyền.

## 16. Phản ứng đúng với PENDING, PURCHASED và UNKNOWN

```kotlin
interface VerifiedPurchaseGateway {
    fun queueVerification(purchase: Purchase)
    fun rememberPending(purchase: Purchase)
    fun scheduleReconciliation()
}

fun handleObservedPurchase(
    purchase: Purchase,
    gateway: VerifiedPurchaseGateway
) {
    when (
        classifyPaymentState(purchase.purchaseState)
    ) {
        PaymentObservation.Pending -> {
            gateway.rememberPending(purchase)
            gateway.scheduleReconciliation()
        }

        PaymentObservation.PurchasedNeedsVerification -> {
            gateway.queueVerification(purchase)
        }

        PaymentObservation.Unknown -> {
            gateway.scheduleReconciliation()
        }
    }
}
```

### Không gọi network/DB synchronously trong callback UI

Ở ví dụ, `VerifiedPurchaseGateway` chỉ là contract. Implementation cần giao việc sang coroutine/repository để ghi Room và liên hệ backend, không thực hiện chờ network dài trực tiếp trong callback của BillingClient.

### Trạng thái không xác định

Nếu gặp `UNSPECIFIED_STATE`, không giả định “mua bị hủy” hoặc “mua thành công”. UI nên nói **“Chưa thể xác nhận giao dịch”** và có đường kiểm lại bằng query/Play Developer API. Các mã có thể mở rộng trong tương lai, vì thế `else` phải fail closed.

## 17. queryPurchasesAsync: khôi phục giao dịch khi callback bị mất

Sử dụng `QueryPurchasesParams` theo product type:

```kotlin
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.QueryPurchasesParams

fun queryActiveOneTimePurchases(
    client: BillingClient,
    sink: PurchaseEventSink
) {
    val params =
        QueryPurchasesParams.newBuilder()
            .setProductType(
                BillingClient.ProductType.INAPP
            )
            .build()

    client.queryPurchasesAsync(params) {
        result, purchases ->
        if (result.responseCode ==
            BillingClient.BillingResponseCode.OK
        ) {
            purchases.forEach(sink::onPurchaseObserved)
        } else {
            sink.onBillingOperationError(
                result.responseCode
            )
        }
    }
}
```

Với subscription, làm truy vấn riêng dùng `BillingClient.ProductType.SUBS`. Không coi danh sách từ one-time query là bao gồm subscriptions.

### Query là kênh quan sát bổ sung

Kênh 1: `onPurchasesUpdated` trong lúc app chạy và BillingClient còn nhận event.

Kênh 2: `queryPurchasesAsync` khi app kết nối/vào foreground để kiểm purchases đang được Play trả về.

Kênh 3: backend **RTDN + Google Play Developer API** để xử lý thay đổi ngay cả khi ứng dụng không mở.

### Không nhầm “query trả rỗng” với “chắc chắn không ai đã mua”

Tùy product type, trạng thái, account Play, các purchase đã consume, subscription expired/suspended hoặc tính năng như cross-sell, kết quả query không phải danh sách đầy đủ mọi giao dịch trong quá khứ. Dùng **backend authoritative entitlement + Play API** để đối soát, không tự xóa mọi quyền chỉ vì một query trả rỗng đơn lẻ.

## 18. Tài khoản Play khác tài khoản ứng dụng

Một thiết bị có thể có:

```text
Google Play account: play-user@example.test
App account A:       acct-A
App account B:       acct-B
```

Google Play quản lý purchase theo hệ thống của mình, còn backend ứng dụng có principal/account khác. Một purchase token được client nhìn thấy **không tự nói “bản này phải gán cho A”** nếu app không xây mapping đúng.

### Kịch bản nguy hiểm

1. A bấm mua Pro và Play trả `PENDING`.
2. A logout.
3. B login cùng thiết bị.
4. Pending của A chuyển `PURCHASED`.
5. Listener hoặc `queryPurchasesAsync` nhìn thấy token.
6. App gán token đó cho “account đang active” là B.

Điều này có thể cấp quyền sai người. Không dùng `currentUserId` vào thời điểm callback đến muộn như bằng chứng chủ sở hữu giao dịch.

### Hướng thiết kế

- Khi mở checkout, liên kết **billing attempt ID** với account A ở backend/app theo policy.
- Với giao thức hỗ trợ, truyền **obfuscated account ID** để giúp quy thuộc một cách bảo vệ riêng tư (không phải email/ID raw).
- Khi backend verify, kiểm mapping/token/product/package/scope/account trước khi grant.
- Nếu purchase diễn ra ngoài app không có liên kết trước, cần **quy trình account selection/recovery** rõ ràng.
- Giữ purchase token gắn với account đã được quyết định và không tự chuyển chủ trong các callback tiếp theo.

## 19. Obfuscated account ID không phải access token

Khi khởi tạo billing flow, có thể gắn một ID mờ hóa để hỗ trợ đối chiếu account. Dữ liệu này:

- Không nên là email, số điện thoại hoặc PII raw.
- Không nên chứa bí mật cho phép đăng nhập.
- Không tự thay cho việc backend xác minh principal đã mua.
- Có thể không hiện diện đối với một số purchase ngoài ứng dụng.

Ví dụ conceptual:

```kotlin
val flowParams = BillingFlowParams.newBuilder()
    .setProductDetailsParamsList(
        listOf(selectedProductDetailsParam)
    )
    .setObfuscatedAccountId(obfuscatedAccountId)
    .build()
```

`selectedProductDetailsParam` phải được tạo từ `ProductDetails`/offer hợp lệ; `obfuscatedAccountId` là giá trị do app tạo theo chính sách không lộ PII. Đoạn ví dụ tập trung ranh giới attribution, không phải flow mua đầy đủ.

### Quy tắc server

Server không được tin một `accountId` do client tự gửi mà bỏ qua session authentication. Nó cần đối chiếu purchase token đã verify với account được phép nhận entitlement theo quy tắc sản phẩm; ID mờ hóa là tín hiệu quy thuộc, không phải chữ ký ủy quyền hoàn chỉnh.

## 20. Không mở quyền Pro chỉ vì một trạng thái UI

Một anti-pattern:

```kotlin
@Composable
fun PurchaseButton(
    viewModel: PurchaseViewModel
) {
    Button(
        onClick = {
            viewModel.setProEnabled(true)
            viewModel.launchBilling()
        }
    ) {
        Text("Mua Pro")
    }
}
```

Đây là **mã sai có chủ đích**: người dùng chạm nút chưa nghĩa họ được cấp quyền. Mạng có thể lỗi, user có thể cancel hoặc purchase còn pending.

### Mô hình đúng

- Nút bấm: đặt `LaunchingCheckout`.
- Billing flow trả OK: chờ purchase event hoặc query.
- Purchase pending: hiển thị chờ thanh toán.
- Purchase purchased: chuyển trạng thái **Đang xác minh**.
- Backend entitlement active: hiển thị Pro.
- Backend từ chối: hiển thị lý do phù hợp, không tự bật Pro.
- Nếu kết quả chưa rõ: cho user **Kiểm tra lại** mà không ép họ mua lần nữa.

`isProEnabled` trong Compose nên được suy từ **entitlement repository đã được xác minh**, không từ `BillingResult` của màn mua.

## 21. UI StateFlow tách “mua hàng” khỏi “đang có quyền”

Với Jetpack Compose, không nên để một Boolean vừa thể hiện giao dịch đang mua vừa thể hiện tính năng Pro đã mở.

### Model UI

```kotlin
sealed interface CheckoutUiState {
    data object Idle : CheckoutUiState
    data object Launching : CheckoutUiState
    data object WaitingForPlay : CheckoutUiState

    data class PendingPayment(
        val productId: String
    ) : CheckoutUiState

    data class Verifying(
        val productId: String
    ) : CheckoutUiState

    data object UserCanceled : CheckoutUiState

    data class CannotCompleteNow(
        val reason: CheckoutIssue
    ) : CheckoutUiState

    data object CompletedAndProvisioned :
        CheckoutUiState
}

enum class CheckoutIssue {
    BILLING_UNAVAILABLE,
    SERVICE_TEMPORARILY_UNAVAILABLE,
    PRODUCT_NOT_AVAILABLE,
    CONFIGURATION_ERROR,
    PAYMENT_STATUS_UNKNOWN,
    BACKEND_VERIFICATION_WAITING,
    PURCHASE_REJECTED
}

data class ProEntitlementUi(
    val accountId: String?,
    val active: Boolean,
    val expiresAtMillis: Long?
)
```

`CheckoutUiState.CompletedAndProvisioned` chỉ nên đến **sau khi backend xác minh và trả entitlement hợp lệ**. Nếu client chỉ nhìn thấy `PurchaseState.PURCHASED`, trạng thái đúng là `Verifying`.

### Khi nào reset CheckoutUiState?

Một lần checkout mới có thể reset thông điệp riêng của **attempt**, nhưng không được xóa lịch sử purchase/entitlement. Nếu user đã có Pro do giao dịch trước, `UserCanceled` của một lần mua thử khác không được làm `ProEntitlementUi.active=false`.

## 22. ViewModel kết hợp hai luồng dữ liệu

Ứng dụng có thể có:

- `checkoutState: StateFlow<CheckoutUiState>`: các trạng thái của lần mua hiện tại.
- `entitlementState: StateFlow<ProEntitlementUi>`: trạng thái quyền đã đối soát theo tài khoản.
- `purchaseHistoryState`: lịch sử giao dịch từ repository theo chính sách hỗ trợ người dùng.

### Ví dụ ViewModel giản lược

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch

interface BillingCoordinator {
    suspend fun refreshEntitlement(accountId: String)
    fun requestPurchaseFromUi(productId: String)
}

class ProPurchaseViewModel(
    private val coordinator: BillingCoordinator,
    private val accountId: String
) : ViewModel() {
    private val _checkout =
        MutableStateFlow<CheckoutUiState>(
            CheckoutUiState.Idle
        )
    val checkout: StateFlow<CheckoutUiState> = _checkout

    fun onBuyClicked(productId: String) {
        _checkout.value = CheckoutUiState.Launching

        // Điều phối UI/Activity để mở flow ở tầng phù hợp.
        coordinator.requestPurchaseFromUi(productId)
    }

    fun onBillingEvent(event: CheckoutUiState) {
        _checkout.value = event
    }

    fun refreshPro() {
        viewModelScope.launch {
            coordinator.refreshEntitlement(accountId)
        }
    }
}
```

Đây là **skeleton kiến trúc**: coordinator phải quản lý `BillingClient`/Activity flow và bảo đảm event không bị gán nhầm attempt hoặc account. Để đơn giản, ví dụ chưa xử lý process death cho dữ liệu UI; entitlement/hàng chờ đối soát phải sống ngoài ViewModel.

### Không gọi launch Billing từ Worker

`launchBillingFlow` yêu cầu Activity phù hợp và thao tác mua được người dùng chủ động quyết định. WorkManager có thể **gửi dữ liệu verify tới backend**, không nên tự mở checkout lúc background.

## 23. Compose: thông báo khác nhau theo trạng thái

```kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun CheckoutStatusText(
    state: CheckoutUiState
) {
    val message = when (state) {
        CheckoutUiState.Idle ->
            "Chọn gói để tiếp tục"

        CheckoutUiState.Launching ->
            "Đang mở Google Play..."

        CheckoutUiState.WaitingForPlay ->
            "Đang chờ kết quả thanh toán"

        is CheckoutUiState.PendingPayment ->
            "Thanh toán đang chờ hoàn tất"

        is CheckoutUiState.Verifying ->
            "Đã nhận giao dịch, đang xác minh"

        CheckoutUiState.UserCanceled ->
            "Bạn đã đóng quá trình mua"

        is CheckoutUiState.CannotCompleteNow ->
            when (state.reason) {
                CheckoutIssue.PAYMENT_STATUS_UNKNOWN ->
                    "Chưa thể xác nhận. Hãy kiểm tra lại"
                CheckoutIssue.BACKEND_VERIFICATION_WAITING ->
                    "Đang kiểm tra quyền truy cập"
                CheckoutIssue.PRODUCT_NOT_AVAILABLE ->
                    "Gói hiện không khả dụng"
                CheckoutIssue.BILLING_UNAVAILABLE ->
                    "Thanh toán Google Play không khả dụng"
                CheckoutIssue.SERVICE_TEMPORARILY_UNAVAILABLE ->
                    "Dịch vụ tạm gián đoạn"
                CheckoutIssue.CONFIGURATION_ERROR ->
                    "Ứng dụng chưa thể mở thanh toán"
                CheckoutIssue.PURCHASE_REJECTED ->
                    "Giao dịch chưa được chấp nhận"
            }

        CheckoutUiState.CompletedAndProvisioned ->
            "Gói đã được kích hoạt"
    }

    Text(message)
}
```

### Khác biệt quan trọng

Giao diện `CompletedAndProvisioned` không được tự bật chỉ vì một callback trả `BillingResponseCode.OK`. Nó đợi kết quả **entitlement từ server** cho account hiện tại.

### Nút “Kiểm tra lại”

Một button có thể yêu cầu query Play + fetch entitlement backend, nhưng không nên tự phát một giao dịch thanh toán mới, và không được retry API/checkout vô hạn khi user hủy.

## 24. Mở Billing Flow từ Activity, không từ Compose recomposition

Một luồng mua cần `Activity` đang hiển thị. `launchBillingFlow(...)` không phải hàm suspend trả về một Purchase ngay lập tức.

Ví dụ khung gọi từ host:

```kotlin
import android.app.Activity
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.BillingFlowParams
import com.android.billingclient.api.ProductDetails

fun openPurchaseFlow(
    activity: Activity,
    client: BillingClient,
    productDetails: ProductDetails,
    offerToken: String,
    onLaunchResult: (Int) -> Unit
) {
    val productParam =
        BillingFlowParams.ProductDetailsParams.newBuilder()
            .setProductDetails(productDetails)
            .setOfferToken(offerToken)
            .build()

    val params = BillingFlowParams.newBuilder()
        .setProductDetailsParamsList(
            listOf(productParam)
        )
        .build()

    val launchResult =
        client.launchBillingFlow(activity, params)

    onLaunchResult(launchResult.responseCode)
}
```

### Lưu ý khi sử dụng

- `ProductDetails`/offer phải được **query hợp lệ** theo sản phẩm và tính đủ điều kiện của user, không hardcode offer token.
- Với PBL 8/9, one-time products có thể có nhiều purchase options/offers; subscription cũng có base plans/offers.
- `launchResult.responseCode==OK` chỉ cho biết kết quả **launch**, không được mở Pro.
- Event mua thật đến qua listener/query/backend.
- Nếu cần attribution tài khoản, gắn ID mờ hóa qua builder theo policy.
- Không tự chạy flow mới sau mỗi Compose recomposition hoặc callback lỗi không rõ.
- Trường hợp offer không có token tương ứng với cấu hình thực tế cần tuân đúng API hợp lệ; ví dụ dùng offer token đã chọn.

## 25. ProductDetails thay đổi khi offer không còn khả dụng

Có thể xuất hiện:

```text
User thấy gói ưu đãi.
App cache ProductDetails quá lâu.
Giá/eligibility/offer thay đổi.
Người dùng bấm Mua.
Play Billing trả ITEM_UNAVAILABLE hoặc sub-response liên quan.
```

### Hướng xử lý

- Query lại `ProductDetails` khi dữ liệu quá cũ.
- Xem `unfetchedProductList` trong kết quả query PBL 8+ thay vì bỏ qua.
- Phân biệt `ITEM_UNAVAILABLE` với lỗi thanh toán đã bị từ chối.
- Hiển thị giá/thông tin đúng dữ liệu Play trả về.
- Không hứa khuyến mãi hoặc giá mà user không đủ điều kiện.
- Khi lỗi cấu hình, dùng telemetry để sửa sản phẩm trong Play Console.

### Một Purchase không đồng nghĩa chỉ có một item

Phiên bản PBL 9.2.1 giới thiệu `Purchase.getProductsList()` để hỗ trợ thông tin theo từng item. Những accessor cũ như `getProducts()`/`getQuantity()` đã được đánh dấu deprecated. Code xử lý cần kiểm **danh sách sản phẩm và số lượng theo hợp đồng phiên bản**.

## 26. Xử lý nhiều sản phẩm và số lượng một cách idempotent

Với one-time consumables, purchase có thể có số lượng lớn hơn một nếu tính năng multi-quantity được bật và sản phẩm hỗ trợ.

Ví dụ:

```text
Purchase token: tok-123 (giá trị minh họa)
Line item: export_pdf_credit
Quantity: 3
Entitlement: cộng đúng 3 credit
```

Nếu callback xảy ra hai lần:

```text
Lần 1 → cộng 3
Lần 2 → KHÔNG cộng thêm 3
```

### Backend key đề xuất

Dùng idempotency theo purchase token + item identity/quantity được Play xác minh. Với subscription renewal hoặc thay đổi plan, thiết kế theo **transaction/event/version** phù hợp, không coi cùng subscription token là “chỉ xử lý một lần mãi mãi”.

### PBL 9.2.1 item API

```kotlin
// API đọc line items ở PBL 9.2.1.
// Mọi dữ liệu vẫn phải được backend xác minh.
val itemSummaries = purchase.productsList.map {
    item ->
    Triple(
        item.productId,
        item.quantity,
        item.isAutoRenewing
    )
}
```

Không gửi `quantity` client lên backend rồi tự cộng credit nếu Play API xác nhận một lượng khác. Client data là gợi ý để định tuyến, **server phải quyết định lượng và sản phẩm được cấp**.

## 27. Backend là nơi xác minh purchase

Với ứng dụng có tài khoản và đồng bộ nhiều thiết bị, việc xác minh chỉ trên client dễ bị giả mạo/tái sử dụng token. Backend an toàn nên gọi Google Play Developer API bằng **credential máy chủ**, không nhúng service-account private key trong APK.

### Luồng server

1. Client nhận purchase token cho giao dịch có thể xử lý.
2. Client gửi token qua HTTPS đến backend của app, kèm user session hợp lệ.
3. Backend xác thực principal và xác định account được phép quy thuộc.
4. Backend gọi **Google Play Developer API** phù hợp sản phẩm.
5. Kiểm package name, product ID/line items, purchase state, thông tin thời gian/expiry và khả năng revoke/refund.
6. Kiểm token chưa được gán cho account khác trái policy.
7. Trong database transaction, grant entitlement/credits **idempotent**.
8. Thực hiện acknowledge hoặc consume theo loại sau khi đã giao entitlement.
9. Trả entitlement thực tế và trạng thái công việc cho client.
10. Tiếp tục xử lý RTDN/reconciliation khi purchase thay đổi sau này.

### Cách kiểm theo loại

| Sản phẩm | API backend thường dùng |
| --- | --- |
| One-time purchase | `purchases.productsv2.getproductpurchasev2` |
| Subscription | `purchases.subscriptionsv2.get` |
| Acknowledge/consume | Các endpoint acknowledge/consume phù hợp sản phẩm/phiên API |
| Refund/revoke | Play Developer API và chính sách sản phẩm |
| Notification lifecycle | RTDN, sau đó query Play API |

Không copy các URL/field backend cố định của một phiên API cũ rồi bỏ qua những line items/trạng thái mới. Tham khảo [One-time purchase lifecycle](https://developer.android.com/google/play/billing/lifecycle/one-time), [Subscription lifecycle](https://developer.android.com/google/play/billing/lifecycle/subscriptions).

## 28. Ví dụ hợp đồng verify với backend của sổ tay

Client có thể gửi:

```http
POST /v1/billing/google-play/verify
Authorization: Bearer APP_SESSION_TOKEN_A
Content-Type: application/json

{
  "productType": "inapp",
  "purchaseToken": "<PLAY_PURCHASE_TOKEN>",
  "billingAttemptId": "attempt-A-203"
}
```

Đây là **API giả định do ứng dụng tự thiết kế**, không phải Google Play API endpoint. `Authorization` là token phiên **backend của app**; purchase token được gửi trong body chỉ để xác minh.

### Response domain minh họa

```json
{
  "status": "VERIFYING",
  "entitlement": {
    "feature": "notebook_pro",
    "active": false
  },
  "retryAllowed": true
}
```

Hoặc sau khi backend xác minh và grant:

```json
{
  "status": "PROVISIONED",
  "entitlement": {
    "feature": "notebook_pro",
    "active": true
  },
  "retryAllowed": false
}
```

Không tự coi HTTP `200 OK` từ endpoint verify là “đã cấp quyền”: **body/status domain** quyết định kết quả. Tương tự, backend có thể trả `202 Accepted` khi đã nhận việc nhưng chưa grant.

### Tính an toàn

- Không log purchase token/authorization header trong HTTP interceptors.
- Không gửi service-account credential Google Play từ Android.
- Không chấp nhận accountId client tự khai mà không auth.
- Backend tự đối chiếu trạng thái Play, không tin `purchaseState=PURCHASED` do client gửi.
- Trả mã domain giúp UI phân biệt **đang xử lý** và **đã cấp**.

## 29. PURCHASED nhưng verification chưa thành công là gì?

Đây là tình huống khiến người dùng tưởng “đã trả tiền mà chưa nhận hàng”:

```text
Google Play → PURCHASED
Backend verify API → timeout
App → không có entitlement mới
```

Không thể gộp thành “thanh toán thất bại”. Google Play có thể đã thu tiền; **chỉ phần xác minh/giao quyền bị chậm**.

### UI đúng

- “Đã ghi nhận giao dịch. Đang xác minh để kích hoạt.”
- “Bạn không cần mua lại; có thể chọn Kiểm tra lại.”
- Không hiện “Đã hoàn tất” khi backend chưa grant.
- Ghi trạng thái cần xử lý/retry an toàn.
- Nếu vấn đề kéo dài, hỗ trợ tra cứu theo thông tin được phép mà không yêu cầu gửi ảnh chụp chứa dữ liệu nhạy cảm trong chat.

### Backend đúng

- Retry Play API với backoff khi lỗi tạm.
- Lưu sự kiện verification pending bền vững.
- Đảm bảo idempotency nếu callback/RTDN đến đồng thời.
- Xem xét deadline acknowledge.
- Phân biệt lỗi fraud/verification rejected thật với timeout.
- Không tự acknowledge hoặc consume một purchase chưa provision như thể thành công.

## 30. Acknowledge: thông báo đã giao quyền, không phải xác minh

`acknowledge` là bước cho Google Play biết app đã xử lý và giao quyền phù hợp. Cần phân biệt:

| Bước | Chức năng |
| --- | --- |
| Verify | Xác minh purchase thật, trạng thái, chủ sở hữu |
| Grant entitlement | Cấp Pro/credit trong hệ thống của app |
| Notify user | Cho biết kết quả đã provision |
| Acknowledge | Báo Google Play đã xử lý đơn hàng |
| Reconcile | Khôi phục khi một bước trước chưa hoàn tất |

### Quy tắc

- **Chỉ acknowledge sau khi đã xử lý purchase `PURCHASED` hợp lệ**.
- Không acknowledge purchase `PENDING`.
- Non-consumable: acknowledge một lần; trước khi gọi, kiểm acknowledgement state phù hợp.
- Initial subscription purchase: cần acknowledge theo quy định; **subscription renewal không cần acknowledge lại**.
- Một lỗi acknowledge sau khi đã grant quyền cần **retry có kiểm soát**, không xóa entitlement ngay chỉ vì ack API tạm lỗi.
- Nếu backend xác minh một purchase không hợp lệ, không grant và không acknowledge; xử lý từ chối/refund/revoke theo tài liệu Play, không “đợi hết ba ngày” như phương án xử lý nghiệp vụ.

### Ví dụ client-only để hiểu API

```kotlin
import com.android.billingclient.api.AcknowledgePurchaseParams
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.Purchase

fun acknowledgeVerifiedNonConsumable(
    client: BillingClient,
    purchase: Purchase,
    hasServerProvisioned: Boolean
) {
    if (!hasServerProvisioned) return

    if (purchase.purchaseState !=
        Purchase.PurchaseState.PURCHASED
    ) return

    if (purchase.isAcknowledged) return

    val params =
        AcknowledgePurchaseParams.newBuilder()
            .setPurchaseToken(purchase.purchaseToken)
            .build()

    client.acknowledgePurchase(params) {
        result ->
        if (result.responseCode !=
            BillingClient.BillingResponseCode.OK
        ) {
            // Tạo nhiệm vụ đối soát/retry theo policy.
            // Không cấp lại entitlement vì callback lỗi.
        }
    }
}
```

**Đối với sản phẩm có backend, ưu tiên thực hiện verify và acknowledge/consume từ backend đáng tin**, không dùng `hasServerProvisioned` như một Boolean do UI tự đặt. Hàm trên chỉ minh họa điều kiện và API.

## 31. Consume: dành cho hàng tiêu hao, không đồng nghĩa cancel

Ví dụ `export_pdf_credit` là consumable. Sau khi purchase được verify và credit được cấp đúng một lần, app phải **consume** theo chính sách để sản phẩm có thể mua tiếp và hoàn thành yêu cầu acknowledgement.

### Sự khác biệt

| Đặc điểm | Acknowledge | Consume |
| --- | --- | --- |
| Đối tượng điển hình | Non-consumable, initial subscription | One-time consumable |
| Mục đích | Xác nhận đã xử lý delivery | Cho phép mua lại item đã tiêu thụ và xác nhận xử lý |
| Có xóa credit của user? | Không | **Không nên**: credit đã cấp trong hệ thống app còn theo policy |
| Có dùng cho pending? | Không | Không |
| Có tự cấp Pro/credit? | Không | Không: provision là bước riêng |

### Thứ tự tránh double credit

1. Verify token và item/quantity với Play.
2. Backend transaction ghi purchase token đã xử lý, cộng credit **đúng một lần**.
3. Thực hiện consume, retry nếu tạm thất bại.
4. Nếu RTDN/query trùng, backend đọc “token đã provision” và không cộng thêm.
5. Nếu consume hoàn tất nhưng client callback mất, backend vẫn có purchase/credit ledger.

### Không dùng consume để “hủy mua”

`consume` **không phải refund** hay “xóa quyền”. Nó là nghiệp vụ xử lý sản phẩm tiêu hao đã mua. Refund/revoke là luồng khác, cần điều chỉnh entitlement/credit theo chính sách.

## 32. Subscription: một trạng thái “CANCELED” chưa chắc đã hết quyền

Với `notebook_pro_monthly`, khi user chọn **Hủy gia hạn**, Play có thể đánh dấu subscription canceled nhưng thời hạn đã trả **vẫn còn**.

```text
01/12: user gia hạn thành công, Pro đến 01/01.
15/12: user tắt tự gia hạn.
15/12–01/01: có thể vẫn được dùng Pro.
Sau expiry: mất Pro nếu không có quyền khác.
```

### Không làm thế này

```kotlin
if (subscriptionWasCanceled) {
    entitlementRepository.disableProImmediately()
}
```

Nếu cancellation mới chỉ dừng **gia hạn kỳ sau**, code trên có thể tước quyền người dùng đã trả tiền.

### Phải kiểm

- `subscriptionState` mới nhất trên Play Developer API.
- `lineItems[].expiryTime` và các điều kiện entitlement.
- Grace period, account hold, pause, revoke.
- Plan type: auto-renew/prepaid/installment; cancellation semantics có thể khác.
- Các entitlement khác user đang có (ví dụ lifetime Pro).

## 33. Bảng subscription lifecycle để không nhầm “thất bại”

| Trạng thái server | Ý nghĩa sơ lược | Entitlement theo nguyên tắc |
| --- | --- | --- |
| `SUBSCRIPTION_STATE_PENDING` | Đang chờ thanh toán ban đầu | Chưa cấp quyền mới |
| `ACTIVE` | Gói đang hoạt động | Cấp nếu tất cả điều kiện đúng |
| `IN_GRACE_PERIOD` | Lỗi thu tiền gia hạn, còn khoảng gia hạn | **Thường tiếp tục cấp trong grace** |
| `ON_HOLD` | Đã vào account hold vì vấn đề thanh toán | Không có quyền subscription trong hold |
| `PAUSED` | Đang tạm dừng | Không có quyền trong thời gian pause |
| `CANCELED` | Dừng gia hạn, có thể còn tới expiry | **Giữ đến expiry** nếu còn hiệu lực |
| `EXPIRED` | Đã hết hiệu lực | Thu hồi quyền subscription nếu không có quyền khác |
| `PENDING_PURCHASE_CANCELED` | Một pending subscription transaction bị hủy | Không grant từ pending transaction đó |
| Revoke/chargeback | Giao dịch/quyền bị thu hồi | Điều chỉnh entitlement ngay theo trạng thái xác minh |

Đây là lược đồ hướng nghiệp vụ, không thay bảng trạng thái Play/API đầy đủ. Kiểm [Subscription lifecycle](https://developer.android.com/google/play/billing/lifecycle/subscriptions) và [purchases.subscriptionsv2](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.subscriptionsv2).

### Lỗi gia hạn không phải “người dùng hủy checkout”

Một khoản charge gia hạn bị từ chối có thể khiến subscription đi vào grace rồi hold. Không hiện “Bạn đã hủy giao dịch” khi thực tế là **phương thức thanh toán cần cập nhật**.

## 34. Pending prepaid subscription: không đè entitlement cũ

Với prepaid subscription plan hỗ trợ pending purchase, user có thể mua **top-up** khi gói hiện tại vẫn còn thời hạn:

```text
Gói prepaid hiện tại: Pro đến 31/12.
Người dùng mua top-up mới: PENDING.
Top-up chưa thanh toán xong.
```

**Điều phải giữ:**

- Gói hiện tại không bị tắt chỉ vì top-up mới pending.
- Không cộng thêm thời hạn từ top-up chưa `PURCHASED`.
- Nếu top-up pending bị hủy, quyền cũ vẫn theo expiry ban đầu.
- Nếu top-up hoàn tất, backend verify và cập nhật line items/expiry theo Play, không cộng ngày tháng bằng dự đoán client.
- Khi có `Purchase.PendingPurchaseUpdate` hoặc token liên kết, backend phải hiểu đúng transaction mới và quyền cũ.

### Cấu hình pending cho prepaid

```kotlin
val pendingForApp =
    PendingPurchasesParams.newBuilder()
        .enableOneTimeProducts()
        .enablePrepaidPlans()
        .build()
```

Chỉ bật/triển khai nếu sản phẩm thực sự có prepaid và app xử lý đầy đủ. Không coi tất cả subscription auto-renew renewals là `Purchase.PENDING` giống một lần mua prepaid ban đầu.

## 35. Suspended subscription: purchased nhưng chưa chắc usable

Các phiên PBL mới hỗ trợ quan sát suspended subscriptions. Khi `Purchase.isSuspended == true`, một subscription có thể đang bị pause hoặc hold, dù thông tin purchase vẫn tồn tại.

### Không áp dụng điều kiện sai

```kotlin
// Sai với subscription đang suspended:
if (purchase.purchaseState == Purchase.PurchaseState.PURCHASED) {
    openAllSubscriptionFeatures()
}
```

### Hướng đúng

- Với subscription, frontend nên dựa trên backend entitlement đã đối soát `subscriptionState`/expiry.
- Nếu dùng `queryPurchasesAsync`, cân nhắc tham số `includeSuspendedSubscriptions` ở phiên thư viện hỗ trợ để có thông tin khôi phục/quản lý; không grant suspended.
- `onPurchasesUpdated` không phải kênh báo đầy đủ các suspended subscription.
- Cho user đường quản lý phương thức thanh toán/subscription trong Google Play.

Một “purchase tồn tại” không tự chứng minh “đang có quyền” khi subscription lifecycle phức tạp.

## 36. Tách checkout attempt, purchase record và entitlement ledger

Đề xuất tối thiểu ba bảng trên backend:

```text
checkout_attempts
  attemptId
  appAccountId
  productId
  startedAt
  lastClientResponse
  state: LAUNCHED / USER_CANCELED / ERROR / UNKNOWN

play_purchases
  purchaseTokenHash (unique)
  encryptedPurchaseToken (nếu phải lưu để Play API)
  packageName
  productId / line items
  productType
  ownerAccountId
  verifiedPlayState
  verifiedAt
  acknowledgedOrConsumedState

entitlements
  appAccountId
  entitlementKey
  sourcePurchase / sourceLineItem
  activeFrom
  validUntil
  status
```

### Điều quan trọng

- `checkout_attempts` dùng để giải thích lần user nhấn mua, không quyết định quyền.
- `play_purchases` lưu các bằng chứng/trạng thái Play đã verify theo purchase token/line items.
- `entitlements` quyết định **được sử dụng tính năng**.
- Với consumables, có thêm **credit ledger** ghi số credit đã grant/spent để tránh cộng trùng.
- Với subscription, một token có thể trải qua nhiều renewal/trạng thái; phải cập nhật theo sự kiện/line item/expiry, không chỉ “đã từng thấy token này thì bỏ qua mọi cập nhật sau”.

## 37. Backend transaction idempotent để không cấp quyền trùng

Ví dụ pseudo-SQL:

```sql
BEGIN;

-- Giao dịch đã được verify từ Google Play.
-- Dùng unique key đúng purchase và entitlement source.
INSERT INTO processed_purchase_items (
    source_key,
    account_id,
    product_id,
    granted_quantity
)
VALUES (:verified_source_key, :verified_account,
        :verified_product, :verified_quantity)
ON CONFLICT (source_key) DO NOTHING;

-- Chỉ khi INSERT tạo mới một row thì
-- cộng credit theo quantity đã verify.
-- Với lifetime product: upsert entitlement ACTIVE.
-- Với subscription: cập nhật thời hạn/trạng thái
-- từ Play resource mới, không cộng cứng mỗi callback.

COMMIT;
```

Đoạn là **pseudocode thể hiện nguyên tắc**, không phải câu SQL đầy đủ đã nối điều kiện `rowsAffected`. Một hệ thống thật cần transaction và ràng buộc unique trong DB backend.

### Tại sao cần idempotency xuyên nguồn?

Cùng purchase có thể được phát hiện bởi:

- `onPurchasesUpdated`.
- `queryPurchasesAsync` khi app foreground.
- RTDN đến backend.
- Manual “Restore purchases”.
- Retry WorkManager gửi verify.
- Client khác đăng nhập cùng account.
- Cơ chế reconciliation định kỳ.

Nếu mỗi tín hiệu làm “cộng credit” hoặc “tạo gói mới” mà không dedup, người dùng có thể nhận hàng nhiều lần cho một giao dịch.

## 38. RTDN: tín hiệu thay đổi, không phải nguồn sự thật cuối cùng

**Real-time Developer Notifications (RTDN)** giúp server biết một giao dịch đã chuyển trạng thái ngay cả khi app không chạy. Nhưng RTDN chỉ cho biết có sự thay đổi; khi nhận, backend phải **gọi Google Play Developer API** để lấy trạng thái đầy đủ.

```mermaid
sequenceDiagram
    participant P as Google Play
    participant Q as Cloud Pub/Sub / RTDN
    participant S as Backend
    participant D as Purchase/Entitlement DB
    P->>Q: Transaction status changed
    Q->>S: RTDN(messageId, purchase token/event)
    S->>D: Deduplicate messageId
    S->>P: GET Play Developer API latest state
    P-->>S: Authoritative state/line items/expiry
    S->>D: Update verified purchase/entitlement
    S->>P: ACK / consume nếu hợp lệ và cần
    Note over S,D: Duplicate/late RTDN không nhân đôi quyền
```

### Hai lớp dedup

- `messageId` của hệ thống Pub/Sub để không xử lý cùng notification nhiều lần không cần thiết.
- `purchaseToken`/item/transaction source key để không cấp quyền trùng **dù các RTDN khác nhau cùng nói về một purchase**.

**Không** lấy loại sự kiện `SUBSCRIPTION_CANCELED` rồi lập tức xóa mọi Pro mà bỏ qua expiry hoặc tình trạng khác từ Play API.

Tham khảo [RTDN reference](https://developer.android.com/google/play/billing/rtdn-reference) và [Backend integration](https://developer.android.com/google/play/billing/backend).

## 39. Cancel pending one-time khác USER_CANCELED checkout

Hai dòng thời gian:

### A — user đóng cửa sổ mua

```text
T0: Mở checkout.
T1: User bấm Back/đóng cửa sổ.
T2: Callback: USER_CANCELED.
T3: App đóng trạng thái attempt; không có purchase mới từ flow.
```

### B — user chọn thanh toán chậm

```text
T0: Mở checkout.
T1: Purchase(PENDING) xuất hiện.
T2: App hiện "Đang chờ thanh toán".
T3: Vài giờ sau thanh toán bị hủy/expired.
T4: Backend thấy trạng thái canceled từ Play.
T5: App đóng pending record và không grant.
```

Nếu user nhìn UI giống nhau “Không còn giao dịch đang tiến hành” nhưng hệ thống lưu cùng status `USER_CANCELED` cho cả A và B, bạn sẽ mất khả năng xử lý khi Play gửi một event muộn hơn.

### Domain statuses đề xuất

```kotlin
enum class AttemptStatus {
    STARTED,
    USER_DISMISSED,
    LAUNCH_FAILED,
    RESULT_UNKNOWN
}

enum class PlayPaymentStatus {
    PENDING,
    PURCHASED,
    CANCELED_OR_EXPIRED,
    UNSPECIFIED
}
```

**PlayPaymentStatus** ở đây là **enum domain từ nhiều nguồn**, không phải `Purchase.PurchaseState`. Đừng viết code switch `PurchaseState.CANCELED_OR_EXPIRED` vì không tồn tại trong Billing Library.

## 40. Không hứa “mua thất bại” khi NETWORK_ERROR xuất hiện

Trường hợp mơ hồ:

```text
10:00:00 user xác nhận trả tiền.
10:00:01 Google Play hoàn tất charge.
10:00:02 app mất mạng.
10:00:03 client nhận NETWORK_ERROR hoặc callback không tới.
10:05:00 app online, queryPurchasesAsync thấy PURCHASED.
```

Nếu UI tại 10:00:03 nói “Thanh toán thất bại, hãy mua lại” thì có thể khiến user thử mua tiếp một cách không cần thiết.

### Chính sách xử lý

- Nêu **“Chưa thể xác nhận, vui lòng kiểm tra lại”**.
- Cho phép restore/query trước khi mở flow mới.
- Khi backend đã có RTDN, fetch entitlement account hiện tại.
- Không tạo purchase/credit mới chỉ từ retry của một kết quả chưa rõ.
- Theo dõi attempt để hỗ trợ, nhưng tuyệt đối không dùng attempt ID thay purchase token xác minh.

### Khi nào gọi là “thất bại thật”?

Khi một nguồn có thẩm quyền xác nhận purchase bị canceled/expired/rejected hoặc checkout hoàn toàn không được mở vì lỗi không thể tiếp tục. **Lỗi mạng đơn lẻ không là bằng chứng payment đã thất bại.**

## 41. Lỗi launchBillingFlow và lỗi verify backend là hai nhánh

Một hệ thống thường có hai retry policies:

| Lỗi | Retry hợp lệ | Không nên làm |
| --- | --- | --- |
| `SERVICE_DISCONNECTED` | Dùng auto-reconnect hoặc thử kết nối lại có backoff | Loop vô hạn trong callback |
| `SERVICE_UNAVAILABLE` | Thử lại sau; kiểm Play Store readiness | Hiển thị thành công |
| `NETWORK_ERROR` | Query/reconcile, tránh tạo payment trùng | Tự mở checkout liên tục |
| `ITEM_UNAVAILABLE` | Làm mới ProductDetails/offer | Retry cùng offer cũ vô hạn |
| `DEVELOPER_ERROR` | Sửa code/Console, telemetry | Đổ cho user không có tiền |
| Backend HTTP 503 | WorkManager retry verify với backoff | Acknowledge dù chưa grant |
| Backend HTTP 401 | Reauth đúng account hoặc refresh app session | Dùng token B cho purchase A |
| Backend HTTP 409 | Xung đột account ownership/purchase token | Tự gán purchase sang account mới |
| Backend xác nhận invalid/fraud | Không grant; chính sách refund/revoke | Retry vô hạn rồi mở quyền |

### Retry purchase flow khác retry verify

`launchBillingFlow` mở một checkout **mới** cần user quyết định. Gửi lại request verify **cùng token** là đối soát một purchase đã có. Hai hành vi không được dùng chung hàm `retry()` không phân biệt.

## 42. Backend từ chối: không chờ hết hạn acknowledge như kế hoạch

Nếu Play purchase đã mua nhưng backend xác minh thất bại do fraud, user eligibility hay không thể giao hàng, không nên để purchase lơ lửng đến hết ba ngày như một “cách refund tự động”.

Theo hướng dẫn Google Play, backend cần xử lý **refund/revoke** phù hợp:

- One-time: endpoint refund với revoke theo quy định.
- Subscription: revoke với refund context thích hợp.
- Không grant/acknowledge/consume một purchase đã bị quyết định từ chối.
- Phân biệt **từ chối có cơ sở** với **timeout API tạm**; timeout cần retry verification, không tự refund ngay.

Tham khảo [Handling rejected/unfulfilled purchases](https://developer.android.com/google/play/billing/integrate).

### Vì sao quy tắc này quan trọng?

Hệ thống cần cho Google Play và người dùng biết rõ rằng giao dịch không thể được hoàn tất. Chờ auto-refund chỉ tạo trạng thái mơ hồ và làm tổn hại quy trình hỗ trợ.

## 43. Nhìn từ người dùng: status purchase không phải ticket hỗ trợ

Người dùng hỏi: “Tôi đã mua gói Pro, sao vẫn là Free?”

Một màn hình hỗ trợ tốt có thể kiểm:

1. Người dùng hiện đang đăng nhập đúng app account chưa?
2. Play Billing kết nối/đối soát được chưa?
3. Có purchase `PENDING` hay `PURCHASED` tương ứng không?
4. Backend đã nhận và verify token chưa?
5. Entitlement account đã được grant chưa?
6. Subscription còn hạn/đang grace/hold/paused hay canceled chưa expired?
7. Acknowledge/consume đã xử lý chưa, có retry không?
8. Giao dịch có bị revoke/refund không?
9. Có vấn đề attribution A/B hoặc Play account không?
10. Màn hình local StateFlow đã fetch bản quyền mới nhất chưa?

Không yêu cầu user “mua lại ngay” trước khi đã kiểm các điểm quan trọng. Nếu cần chuyển tới support, dùng mã ticket/account/purchase ID ở mức được phép, **không yêu cầu đăng công khai full purchase token hoặc dữ liệu thanh toán**.

## 44. Room ghi dấu vết quan sát, không tự quyết định quyền

Với sổ tay offline-first, Room hữu ích để hiển thị “đang chờ”, “đang xác minh” và tránh mất thông tin sau process death. Nhưng một row trong Room không có nghĩa Google Play đã xác minh entitlement.

### Entity minh họa

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "purchase_observations",
    primaryKeys = ["appAccountId", "tokenFingerprint"],
    indices = [
        Index(value = ["appAccountId", "localStatus"]),
        Index(value = ["lastObservedAtMillis"])
    ]
)
data class PurchaseObservationEntity(
    val appAccountId: String,
    val tokenFingerprint: String,
    val productType: String,
    val productId: String,
    val localStatus: String,
    val lastObservedAtMillis: Long,
    val backendVerificationId: String?,
    val lastErrorCategory: String?
)
```

### Vì sao dùng token fingerprint?

Để tra cứu/dedup log local mà không lưu **purchase token gốc** lộ ra từ các query/telemetry thông thường. Fingerprint cần được tạo bằng thuật toán/encoding phù hợp, không được coi là một bằng chứng server có thể dùng để verify; backend vẫn cần token thật từ kênh được bảo vệ.

### Quy tắc lưu token thật

- Backend cần purchase token thật để hỏi Google Play, thường lưu an toàn theo chính sách/tuổi thọ cần thiết.
- Client gửi token ngay qua HTTPS được bảo vệ, không log trong interceptor.
- Nếu phải retry offline trước khi backend nhận token, thiết kế một **kho receipt được bảo vệ** hoặc dùng đối soát `queryPurchasesAsync` (nếu purchase vẫn được trả về), cộng RTDN.
- WorkManager `Data` chỉ nên chứa **ID tham chiếu nội bộ**, không chứa token thật.
- Không cho phép Room observation tự chuyển entitlement thành ACTIVE bằng cách đổi `localStatus`.

## 45. DAO idempotent cho một lần quan sát purchase

```kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query

@Dao
interface PurchaseObservationDao {
    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsert(
        value: PurchaseObservationEntity
    )

    @Query(
        """
        SELECT * FROM purchase_observations
        WHERE appAccountId = :accountId
        ORDER BY lastObservedAtMillis DESC
        """
    )
    suspend fun listForAccount(
        accountId: String
    ): List<PurchaseObservationEntity>

    @Query(
        """
        UPDATE purchase_observations
        SET localStatus = :nextStatus,
            lastObservedAtMillis = :timeMillis
        WHERE appAccountId = :accountId
          AND tokenFingerprint = :fingerprint
        """
    )
    suspend fun updateLocalStatus(
        accountId: String,
        fingerprint: String,
        nextStatus: String,
        timeMillis: Long
    ): Int
}
```

### Caveat của `OnConflictStrategy.REPLACE`

Mẫu `upsert` ở đây chỉ phục vụ trình bày lưu observation. Với trạng thái thực tế, một event **đến muộn** có thể ghi đè `VERIFIED` bằng `PENDING` nếu client dùng REPLACE mà không có **version/ordering rules**. Trong production nên:

- Dùng upsert có điều kiện theo timestamp/source version.
- Backend là nguồn authoritative cho verification/entitlement.
- Không “hạ cấp” state do event cũ.
- Giữ audit trail của RTDN và Play API result khi cần đối soát.
- Cân nhắc transaction khi update nhiều bảng local.

**Room không thể tự thay thế API Google Play Developer để xác minh purchase.**

## 46. WorkManager: retry backend verification thay vì mở checkout lại

Sau khi purchase `PURCHASED` và client đã gửi token đến backend, backend có thể tạo một **verification job ID**. WorkManager giúp hỏi lại trạng thái hoặc yêu cầu backend tiếp tục xử lý khi thiết bị có mạng; nhiệm vụ nền không cần một Activity.

```kotlin
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

fun scheduleVerificationCheck(
    workManager: WorkManager,
    accountId: String,
    verificationId: String
) {
    val request =
        OneTimeWorkRequestBuilder<VerifyPurchaseWorker>()
            .setInputData(
                workDataOf(
                    "accountId" to accountId,
                    "verificationId" to verificationId
                )
            )
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(
                        NetworkType.CONNECTED
                    )
                    .build()
            )
            .setBackoffCriteria(
                BackoffPolicy.EXPONENTIAL,
                30,
                TimeUnit.SECONDS
            )
            .build()

    workManager.enqueueUniqueWork(
        "billing-verify:$accountId:$verificationId",
        ExistingWorkPolicy.KEEP,
        request
    )
}
```

`VerifyPurchaseWorker` là class của app, cần triển khai. `verificationId` chỉ là selector **không chứa token hoặc secret**. Server phải xác minh nó thuộc authenticated principal hiện tại và đúng account.

### Nếu server **chưa từng nhận token** thì sao?

Một Worker chỉ cầm `verificationId` không thể tự tạo purchase token. Cần:

1. Client gửi lại token thật từ **kho được bảo vệ** đã được thiết kế; hoặc
2. Query Play purchases còn sở hữu khi app foreground; hoặc
3. Backend đã có RTDN token và xử lý độc lập; hoặc
4. Một quy trình phục hồi/mua hàng hỗ trợ phù hợp.

**Đừng ngụy tạo “đã enqueue WorkManager” là bảo đảm backend sẽ biết một token chưa từng được truyền.**

## 47. Worker quyết định retry/failure dựa trên kết quả domain

```kotlin
sealed interface VerifyJobResult {
    data object Provisioned : VerifyJobResult
    data object StillPending : VerifyJobResult
    data object TemporaryFailure : VerifyJobResult
    data object NeedsCorrectAccount : VerifyJobResult
    data object PermanentlyRejected : VerifyJobResult
}

interface BillingBackendRepository {
    suspend fun checkVerification(
        accountId: String,
        verificationId: String
    ): VerifyJobResult
}
```

### CoroutineWorker

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import androidx.work.ListenableWorker

class VerifyPurchaseWorker(
    appContext: Context,
    params: WorkerParameters,
    private val backend: BillingBackendRepository
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork():
        ListenableWorker.Result {
        val accountId =
            inputData.getString("accountId")
                ?: return Result.failure()

        val verificationId =
            inputData.getString("verificationId")
                ?: return Result.failure()

        return when (
            backend.checkVerification(
                accountId,
                verificationId
            )
        ) {
            VerifyJobResult.Provisioned ->
                Result.success()

            VerifyJobResult.StillPending ->
                // Không poll nhanh/vô hạn; chờ signal
                // hoặc lịch kiểm lại theo chính sách.
                Result.success()

            VerifyJobResult.TemporaryFailure ->
                Result.retry()

            VerifyJobResult.NeedsCorrectAccount ->
                // Chờ login đúng account rồi enqueue lại.
                Result.success()

            VerifyJobResult.PermanentlyRejected ->
                Result.failure()
        }
    }
}
```

### Giới hạn của ví dụ

- Vì Worker có tham số `backend`, app cần **WorkerFactory/Hilt Worker injection**. `WorkManager` không tự tạo class này với constructor custom.
- `Result.success()` ở nhánh `StillPending` chỉ kết thúc **lượt kiểm tra hiện tại**, không đánh dấu purchase đã thanh toán. Backend vẫn theo dõi pending và có RTDN/reconciliation.
- `Result.failure()` không xóa transaction history/purchase token phía backend.
- App cần state Room/server riêng để hiển thị pending, lỗi hay provisioned.
- Backend phải kiểm credential account trên mỗi request, không tin `accountId` trong WorkData.
- Khi server đã grant nhưng trả response bị mất, retry cùng `verificationId` phải idempotent.

## 48. Hạn chế retry khi user hủy hoặc sản phẩm không hợp lệ

Không phải trạng thái nào cũng nên tự thử lại:

| Status | Chính sách |
| --- | --- |
| Checkout `USER_CANCELED` | Không tự mở flow mới |
| `PENDING` | Chờ sự kiện/hợp đồng thanh toán chậm, không gửi verify poll liên tục |
| Play API tạm lỗi | Backend retry với backoff/quota |
| Network client lỗi | Re-query/reconcile khi có mạng/foreground |
| `ITEM_UNAVAILABLE` | Query product details mới hoặc hỗ trợ, không retry mã offer cũ vô hạn |
| `DEVELOPER_ERROR` | Sửa cấu hình/app, alert nội bộ |
| Backend verification rejected | Không grant, xử lý refund/revoke nếu phù hợp |
| Entitlement active | Dừng thông báo “đang mua”, tiếp tục monitor lifecycle |
| Entitlement expired/revoked | Khóa quyền theo policy, không tái grant từ event cũ |

### Đặc biệt: retry của WorkManager không phải “retry thanh toán”

WorkManager chỉ gọi backend để hỏi/xử lý một purchase đã tồn tại. User không được bất ngờ bị đưa vào checkout vì Worker chạy khi app không hiển thị.

## 49. Gap giữa Room commit và WorkManager enqueue

Tương tự outbox đồng bộ ghi chú:

```text
T0: onPurchasesUpdated thấy PURCHASED.
T1: Gửi token tới backend, backend tạo verify job.
T2: Room ghi verificationId, status=VERIFYING.
T3: Process chết trước enqueue WorkManager.
T4: Không có WorkRequest mới.
```

Room vẫn giữ job selector, backend vẫn có purchase token. **Không nên phụ thuộc enqueue chỉ tại T3.**

### Recovery

- Khi app mở lại, kiểm Room pending verification và enqueue.
- Backend RTDN/queue tiếp tục verify không phụ thuộc client.
- Sau login đúng account, refresh entitlement.
- Periodic reconciliation nếu thật sự cần, tuân quota và không poll quá dày.
- Nếu enqueue `KEEP` đụng Worker sắp kết thúc, có drain/reconcile lại pending.
- Đặt telemetry cho job quá hạn, nhất là gần thời hạn acknowledge.

**Không hứa một WorkRequest sẽ tồn tại sau T2 nếu process chết trước enqueue**, trừ khi backend đã sở hữu một queue durable hoặc một lịch recovery khác được đăng ký.

## 50. Mất mạng sau khi Play đã nhận thanh toán

Hai trường hợp trông giống nhau từ client:

### A — request chưa tới Play

```text
Mạng đứt trước khi mở checkout.
BillingResult = NETWORK_ERROR hoặc SERVICE_UNAVAILABLE.
Không có purchase được client xác nhận.
```

### B — giao dịch đã tới Play

```text
User xác nhận thanh toán.
Google Play tạo purchase PURCHASED.
Mạng đứt trước callback/verification.
Client chưa biết entitlement.
```

Không thể nhìn một exception client và phân biệt chắc chắn A/B. Cần **query, RTDN và backend verify**.

### Khi app offline

- Không hiển thị Pro mới chỉ từ bộ đếm bấm nút.
- Nếu user đã có quyền Pro được xác minh trước đó, chính sách cache/offline access riêng có thể cho phép một số tính năng trong thời hạn hợp lệ.
- Không tự bỏ qua expiry/revoke lâu dài chỉ vì điện thoại offline, đặc biệt với nội dung yêu cầu server authorization.
- Khi có mạng, đối soát lại trước khi user bị yêu cầu mua thêm.

## 51. Tắt app, đổi máy và Play Store purchase ngoài app

Một purchase có thể được tạo/cập nhật khi user không ở Activity mua:

- Người dùng redeem mã ở Play Store.
- Phương thức thanh toán chậm được xác nhận ở thiết bị khác.
- Subscription gia hạn, tạm dừng, tiếp tục hoặc bị thu hồi.
- User cài lại app sau khi từng mua non-consumable.
- User login cùng app account trên thiết bị mới.
- Backend nhận RTDN trong lúc client tắt.

### Khi mở app

1. Xác định app account đã authenticated.
2. Fetch entitlement từ backend.
3. Kết nối BillingClient khi cần và query `INAPP`, `SUBS` riêng.
4. Với purchases cần đối soát, gửi token qua đường backend verification hợp lệ.
5. Không tạo quyền bằng cách lấy “purchase đầu tiên tìm thấy” rồi gán cho current account.
6. Nếu chưa rõ account owner, hiển thị quy trình phục hồi/hỗ trợ, không chiếm purchase của account khác.
7. Không tự xóa quyền verified khi query Play tạm lỗi.

### Lưu ý PBL 9.2.1 cross-sell

Với **cross-sell** ở ứng dụng host, một số purchases không trả về qua `queryPurchasesAsync` của host; cần xử lý trên backend bằng RTDN và Google Play Developer API của ứng dụng sở hữu sản phẩm. Đây là ngoại lệ nhắc rằng **client query không phải database giao dịch đầy đủ**.

## 52. Entitlement trong sổ tay: offline-first không có nghĩa offline grant

App sổ tay dùng Room để truy cập ghi chú offline, nhưng giao dịch mới cần cơ chế nguồn sự thật rõ:

```text
Room note:     local data, offline CRUD
Room outbox:   local edits chờ sync
Server auth:   principal và quyền tài nguyên
Billing Play:  purchase state
Backend:       verified entitlement cho Pro
```

### Ví dụ chính sách

Nếu entitlement Pro đã được backend xác minh và còn hạn, app có thể cache **một snapshot quyền đã ký/được kiểm soát** hoặc dữ liệu status để dùng ngoại tuyến theo chính sách. Nhưng:

- Không nhận trạng thái `PENDING` là Pro.
- Không tạo Pro mới từ một Boolean local.
- Không dùng cached snapshot quá hạn trong một dịch vụ có quyền mạnh.
- Khi server yêu cầu Pro để upload attachments, server vẫn kiểm entitlement; client UI không thể tự mở quyền đó.
- Nếu có refund/chargeback khi user offline, app có thể chưa biết tức thời; cần policy khi kết nối lại và bảo vệ backend.

### Tách bốn câu hỏi

1. Đã lưu note cục bộ chưa?
2. Đã đồng bộ note chưa?
3. Đã thanh toán giao dịch Pro chưa?
4. Tài khoản có entitlement Pro đang hiệu lực trên server chưa?

Chúng không thể thay bằng một chung status `SUCCESS`.

## 53. Thao tác hủy/gỡ quyền khi có nhiều nguồn entitlement

Một user có thể vừa có lifetime Pro, vừa từng mua monthly subscription. Nếu monthly subscription hết hạn, không được tắt Pro **nếu lifetime Pro vẫn đang hợp lệ**.

### Entitlement aggregate

```text
source A: lifetime purchase → ACTIVE
source B: monthly subscription → EXPIRED

computed Pro entitlement = ACTIVE (nhờ source A)
```

Backend tính quyền trên **toàn bộ nguồn hợp lệ**, không đặt `isProEnabled=false` khi nhận bất kỳ event `SUBSCRIPTION_EXPIRED` nào.

### Refund/revoke riêng nguồn

Một lần refund cho non-consumable A có thể thu hồi nguồn A, nhưng user vẫn có subscription B đang active. Tương tự, xử lý chargeback credit consumable cần ledger và chính sách chống double spend/negative balance hoặc hạn chế chức năng phù hợp.

**“Giao dịch thất bại” không đồng nghĩa “mọi quyền của tài khoản đều bị hủy”.**

## 54. Phát hiện callback tới trễ sau khi đổi tài khoản A → B

Dòng thời gian:

```text
09:00  User A mở checkout mua Pro.
09:01  Purchase PENDING gắn attempt A.
09:10  User A logout.
09:11  User B login cùng máy.
10:00  Pending purchase trở thành PURCHASED.
10:01  Listener/query thấy purchase token.
```

### Những bất biến

- Không gửi token đó với `APP_SESSION_TOKEN_B` để tự xin Pro cho B.
- Không sửa `purchaseObservations(A)` thành owner B.
- Không dùng `obfuscatedAccountId` như chứng cứ duy nhất nếu chưa verify.
- Backend phải tra mapping attempt/purchase theo quy tắc quyền.
- Nếu A không còn active, backend có thể xử lý purchase độc lập bằng RTDN và gán cho A, hoặc chờ A xác thực lại.
- ViewModel B không được hiển thị “Bạn vừa mua Pro” dựa trên callback cho A.
- WorkManager verify job A nếu chạy phải có credential A hợp lệ hoặc chờ reauth.

### Unit boundary

```kotlin
data class PurchaseAttribution(
    val purchaseOwnerAccountId: String,
    val currentUiAccountId: String?
)

fun mayShowProvisionedForCurrentUser(
    attribution: PurchaseAttribution
): Boolean =
    attribution.purchaseOwnerAccountId ==
        attribution.currentUiAccountId
```

Hàm chỉ kiểm UI isolation; **không thay verify purchase**. Backend là nơi quyết định quyền thực tế.

## 55. Không log purchase token, billing account hoặc thông tin nhạy cảm

Một số dữ liệu không được xem là debug text vô hại:

- `purchase.purchaseToken`.
- App session bearer token.
- Raw obfuscated account mapping có thể liên kết hành vi user.
- Order identifiers có thể dùng trong quy trình hỗ trợ/đối soát.
- Email Google Play account, payment instrument details nếu app có luồng khác nhận được.
- Subscription details/giá nếu chính sách riêng tư yêu cầu hạn chế.

### Log an toàn

```text
billing_operation=onPurchasesUpdated
response_code=12
purchase_state=not_observed
product_type=inapp
account_session_present=true
verification_stage=not_started
latency_ms=420
```

Hoặc:

```text
purchase_fingerprint=non_reversible_redacted_id
verification_state=RETRYING
backend_http=503
ack_state=NOT_STARTED
```

Không ghi purchase token trần vào Logcat/Crashlytics/analytics; không in `Purchase.toString()` rồi hy vọng không có dữ liệu nhạy cảm.

## 56. Métrics cần đo, không chỉ số lần người dùng bấm mua

| Metric | Mục tiêu |
| --- | --- |
| `billing_flow_launch_attempts` | Theo dõi nút mua |
| `billing_flow_launch_errors_by_code` | Phân biệt cấu hình/mạng/tính năng |
| `checkout_user_canceled_count` | UX drop-off, không coi là chargeback |
| `purchase_pending_count` | Người dùng đang chờ payment |
| `pending_to_purchased_latency` | Độ trễ phương thức chậm |
| `pending_to_canceled_count` | Payment không hoàn tất |
| `purchase_to_backend_verification_latency` | Thời gian chưa cấp quyền sau khi thanh toán |
| `verification_retry_by_error` | Backend/Play API reliability |
| `duplicate_purchase_event_count` | Đo độ lặp RTDN/callback |
| `entitlement_provision_latency` | UX từ payment tới cấp quyền |
| `acknowledgement_lag` | Phát hiện nguy cơ quá hạn |
| `acknowledgement_failure_count` | Cảnh báo vận hành |
| `subscription_grace_onhold_counts` | Theo dõi lỗi gia hạn không nhầm cancel |
| `account_attribution_conflict_count` | Phát hiện token gán sai account |
| `restore_purchase_success_rate` | Người dùng cài lại app/đổi máy |
| `billing_refund_revoke_event_count` | Quyền cần cập nhật do hoàn tiền |

### Không tự tạo metric “revenue” bằng cộng số callback `OK`

Một callback có thể trùng, pending chưa thu tiền, subscription renewal có nghĩa khác one-time purchase. Doanh thu nên đối soát với Play Console/reporting và backend, không lấy số click hay callback để tính tiền.

## 57. Test unit: classifier không được tự grant

Hàm `classifyPaymentState` có thể kiểm tra bằng JUnit:

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test
import com.android.billingclient.api.Purchase

class PaymentObservationTest {

    @Test
    fun pendingDoesNotBecomePurchased() {
        assertEquals(
            PaymentObservation.Pending,
            classifyPaymentState(
                Purchase.PurchaseState.PENDING
            )
        )
    }

    @Test
    fun purchasedStillNeedsVerification() {
        assertEquals(
            PaymentObservation.PurchasedNeedsVerification,
            classifyPaymentState(
                Purchase.PurchaseState.PURCHASED
            )
        )
    }

    @Test
    fun unspecifiedFailsClosed() {
        assertEquals(
            PaymentObservation.Unknown,
            classifyPaymentState(
                Purchase.PurchaseState.UNSPECIFIED_STATE
            )
        )
    }
}
```

### Assertions quan trọng hơn UI text

- `PENDING` **không gọi grant entitlement**.
- `UNSPECIFIED_STATE` **không gọi grant**.
- `PURCHASED` chỉ phát yêu cầu verify, **không tự kích hoạt Pro**.
- Callback `USER_CANCELED` không xóa entitlement đã active.
- Callback lỗi network không được chuyển payment state thành “definitely canceled”.
- Callback lặp có cùng token không tạo credit hai lần.

## 58. Test bảng BillingResponseCode và UX

| Đầu vào | Kỳ vọng UI | Hành động tiếp theo |
| --- | --- | --- |
| `launchBillingFlow→OK` | Chờ checkout result | Không grant |
| `onPurchasesUpdated(OK,[PENDING])` | Đang chờ thanh toán | Không ack |
| `onPurchasesUpdated(OK,[PURCHASED])` | Đang xác minh | Backend verify |
| `onPurchasesUpdated(USER_CANCELED,null)` | Bạn đã đóng quá trình mua | Không tự mở lại |
| `NETWORK_ERROR` | Chưa thể xác nhận kết quả | Query/reconcile |
| `SERVICE_DISCONNECTED` | Dịch vụ tạm gián đoạn | Auto-reconnect |
| `ITEM_ALREADY_OWNED` | Có thể đã sở hữu | Query + backend restore |
| `ITEM_UNAVAILABLE` | Gói không mua được | Query details/eligibility |
| `DEVELOPER_ERROR` | Không thể mở thanh toán | Log safe, sửa cấu hình |
| `BILLING_UNAVAILABLE` | Thiết bị/tài khoản không hỗ trợ | Hướng dẫn phù hợp |
| `OK` nhưng list null | Chưa rõ, chờ đối soát | Không grant |
| Backend `VERIFYING` | Đang kiểm tra quyền | Không báo Pro active |
| Backend `PROVISIONED` | Đã kích hoạt gói | Update entitlement flow |

### Dùng fake để kiểm hành vi

Không cần gọi Play thật cho mỗi unit test. Tách BillingClient adapter và nghiệp vụ reducer để phát fake result/purchases. Nhưng phải có thêm test integration Play trên license tester, vì fake không kiểm việc thư viện thực gửi event thế nào.

## 59. Test pending bằng slow test cards

Google Play hỗ trợ license testers với phương thức thanh toán test chậm. Theo tài liệu kiểm thử one-time products, có hai tình huống đáng kiểm:

1. **Slow test card, approves after a few minutes**: giao dịch từ `PENDING` chuyển `PURCHASED` sau một khoảng mô phỏng.
2. **Slow test card, declines after a few minutes**: giao dịch từ `PENDING` kết thúc không thành công.

### Các bước test approve

```text
Given license tester + one-time product hợp lệ.
When user chọn slow card approves.
Then:
  Trước khi Play xác nhận: PENDING, Pro=false.
  Không acknowledge/consume trong thời gian PENDING.
  Sau khi Play xác nhận: PURCHASED.
  Backend verify, Pro=true cho đúng account.
  Acknowledge hoặc consume sau delivery.
  Không cấp hai lần nếu callback trùng/query lại.
```

### Các bước test decline

```text
Given license tester + one-time product hợp lệ.
When user chọn slow card declines.
Then:
  Ban đầu vẫn PENDING, Pro=false.
  Sau Play cancellation/expiration: Pro=false.
  Không acknowledge/consume purchase chưa mua.
  UI bỏ trạng thái chờ khi backend đã xác nhận canceled.
  Không gọi tình huống là USER_CANCELED nếu user không hủy flow.
```

### Test process death

Sau khi thấy pending, đóng/kết thúc process app bình thường. Chờ approve/decline. Khi mở lại, dùng query/backend reconciliation để cập nhật. Không đòi listener đã chạy trong một process không tồn tại.

Xem [Test one-time products](https://developer.android.com/google/play/billing/test/one-time).

## 60. Test các loại sản phẩm và acknowledgement

| Sản phẩm | Test | Tiêu chí |
| --- | --- | --- |
| Non-consumable Pro | Mua approved | Verify+grant đúng account, acknowledge |
| Non-consumable Pro | Mua lại khi đã sở hữu | Không charge mới bất ngờ; restore/query |
| Consumable credit | Mua 1 | Ledger +1 đúng một lần |
| Consumable credit | Mua nhiều quantity | Ledger theo quantity verify |
| Consumable credit | Callback 2 lần | Không cộng credit hai lần |
| Consumable credit | Consume lỗi | Giữ ledger và retry, không mất purchase |
| Monthly subscription | Mua mới | Verify, grant và acknowledge initial purchase |
| Monthly subscription | Renewal | Cập nhật expiry, không acknowledge lại như new initial |
| Monthly subscription | User cancel auto-renew | Giữ quyền đến expiry còn hợp lệ |
| Monthly subscription | Grace | Còn quyền trong grace theo Play |
| Monthly subscription | Hold | Quyền subscription tạm mất |
| Monthly subscription | Paused | Tạm mất quyền khi pause có hiệu lực |
| Monthly subscription | Revoke/refund | Backend cập nhật/tước quyền theo status |
| Prepaid subscription | Pending top-up | Không cấp thêm thời hạn trước khi PURCHASED |
| Prepaid subscription | Pending top-up canceled | Giữ entitlement cũ theo hiệu lực cũ |

### Test “ba phút” của license tester

Với test purchase không được acknowledge, Google Play có thể tự refund sau khoảng **3 phút**, không phải ba ngày production. Phải xác nhận backend phát hiện và xử lý revoke, thay vì chỉ kiểm màn success ngay sau thanh toán.

## 61. Test Play Billing Lab và môi trường phát hành

Các công cụ phục vụ mục đích khác nhau:

| Công cụ | Dùng để |
| --- | --- |
| Unit test + fake Billing adapter | Reducer, classifier, UI state logic, idempotency |
| License testers | Approved/declined/slow pending, non-consumable, consumable, trial |
| Play Billing Lab | Thử response simulator, tình huống lifecycle subscription, quốc gia/ưu đãi theo hỗ trợ |
| Google Play internal/closed test tracks | Luồng tích hợp app phát hành chưa public |
| Backend fake Play API | DB grant, RTDN dedup, refund/revoke, lỗi mạng |
| Device instrumentation | Mở flow từ Activity, process death, resume, account switch |
| Play Console reports | Đối chiếu giao dịch/acknowledgement/revenue theo hệ thống |

### Không test bằng thanh toán thật khi không cần

License testers/test cards được thiết kế để kiểm chức năng không phát sinh phí thật. Trước release cần QA trên test track và đánh giá giới hạn test-only; những đặc điểm “nhanh vài phút” của test không phải thời gian production.

### Test response simulator

Play Billing Lab có thể mô phỏng `BillingResult` error codes. Nó giúp xác nhận app hiển thị đúng thông báo và phân loại nhánh, nhưng **không thay** một test purchase pending thật hoặc server verification pipeline.

## 62. Test với process death và callback bị mất

Mô phỏng:

```text
T0  User A mở checkout.
T1  Google Play nhận giao dịch.
T2  App bị kill trước callback.
T3  Google Play xác nhận PURCHASED.
T4  Backend nhận RTDN (nếu đã cấu hình).
T5  App khởi chạy lại, account A login.
T6  Query purchases + fetch entitlement.
```

### Expected

- Không bắt user mua lại nếu server đã grant.
- Không bỏ qua token mà query trả về.
- Không grant Pro từ UI “success” cũ chưa verify.
- Nếu backend verify đang xử lý, UI hiển thị “Đang xác minh”.
- Nếu client vẫn offline, giữ trạng thái chưa xác nhận và không tạo giao dịch mới mù.
- Nếu account A logout và B login, entitlement A không được render như của B.
- Không phụ thuộc `onPurchasesUpdated` được gọi trong lúc process không tồn tại.

### Khi có hai thiết bị

Nếu A đã mua trên máy X, máy Y có thể nhận quyền qua backend account A, không cần “mua lại trên máy Y”. Tùy Play account/product rules, client query cũng có thể trả purchase; vẫn phải kiểm quyền owner backend.

## 63. Test refund/chargeback và điều chỉnh entitlement

Một purchase `PURCHASED` không bảo đảm quyền không bao giờ bị thu hồi. Một giao dịch có thể bị refund, chargeback hoặc revoke.

### Các trường hợp

1. User được grant lifetime Pro.
2. Google Play phát sự kiện refund/revoke.
3. Backend nhận RTDN/voided purchase data.
4. Backend truy Play API để xác minh kết quả.
5. Backend thu hồi **nguồn quyền liên quan**.
6. Nếu vẫn còn nguồn Pro khác hợp lệ, tổng quyền có thể tiếp tục ACTIVE.
7. Client fetch entitlement mới và cập nhật UI.

### Không chỉ xử lý “mua thành công”

Một app chỉ thêm logic grant trong `onPurchasesUpdated` nhưng không có server-side revoke handling có thể duy trì entitlement sai sau khi giao dịch bị hoàn tiền.

### Sự kiện đến muộn

RTDN có thể trùng/không đúng thứ tự quan sát ở client. Backend nên tính trạng thái mới từ Play API và dữ liệu version/time thích hợp, không replay event cũ để phục hồi một quyền đã bị revoke.

## 64. Ma trận quyết định tổng hợp: tín hiệu nào được tin?

| Client/Backend nhận | Payment có chắc thành công? | Có nên cấp quyền mới? | Bước tiếp theo |
| --- | --- | --- | --- |
| `launchBillingFlow → OK` | Chưa | Không | Đợi listener/query |
| `onPurchasesUpdated → USER_CANCELED` | Không có chứng cứ mua mới | Không | Kết thúc checkout attempt |
| `onPurchasesUpdated → OK, Purchase(PENDING)` | Chưa | Không | Lưu pending, đợi chuyển trạng thái |
| `onPurchasesUpdated → OK, Purchase(PURCHASED)` | Play client báo hoàn tất | **Chưa**, cần verify | Gửi backend |
| `Purchase(UNSPECIFIED_STATE)` | Không rõ | Không | Đối soát |
| `BillingResponseCode.NETWORK_ERROR` | Không rõ | Không từ lỗi này | Query/RTDN/server |
| `BillingResponseCode.ITEM_ALREADY_OWNED` | Có thể đã có purchase | Không từ mã này | Query + restore backend |
| Play backend verify PENDING | Chưa | Không | Tiếp tục theo dõi |
| Play backend verify PURCHASED + owner hợp lệ | Có | **Có**, theo sản phẩm | Grant idempotent, ack/consume |
| Backend verify timeout | Không xác định từ timeout | Chưa grant mới | Retry verify, không ép mua lại |
| Server entitlement ACTIVE | Theo quyền đang hiệu lực | Có | UI Pro/feature gates |
| Subscription canceled nhưng expiry tương lai | Đã dừng gia hạn, chưa hết kỳ | **Giữ quyền** theo policy | Hẹn ngừng quyền lúc expiry |
| Subscription expired | Hết hiệu lực gói này | Không từ gói đó | Tính lại các entitlement nguồn khác |
| Refund/revocation xác nhận | Quyền bị thu hồi theo nguồn | Thu hồi/cập nhật | Reconcile quyền tổng |
| Pending payment canceled | Thanh toán không hoàn tất | Không grant từ pending | Đóng trạng thái chờ |
| WorkManager `Result.success()` | Worker kết thúc không lỗi kỹ thuật | **Không suy ra** đã trả tiền | Kiểm backend entitlement |

**Bảng này là quy tắc lựa chọn hành vi**; khi sản phẩm có nhiều offer, nhiều item hoặc subscription đặc biệt, backend vẫn phải kiểm hợp đồng cụ thể.

## 65. Lỗi dễ bỏ qua: callback và kết quả query đến không đúng thứ tự

Giả sử:

```text
t0 onPurchasesUpdated nhận PENDING.
t1 pending chuyển PURCHASED.
t2 backend verify và grant Pro.
t3 callback cũ xử lý chậm, ghi PENDING vào Room.
t4 UI hiện "Đang chờ thanh toán" dù đã được grant.
```

### Khắc phục

- Không để client local status `PENDING` **ghi đè entitlement ACTIVE**.
- Dùng hai domain state riêng; UI ưu tiên entitlement từ backend khi quyền đã hợp lệ.
- Khi nhận sự kiện cũ, dùng source version/timestamp và Play API mới nhất để đối soát.
- Với token đã grant, callback pending muộn không đảo ngược trạng thái verified.
- Test event order bằng fake sink và fake backend; đảo thứ tự phát event để chứng minh reducer an toàn.

### Ví dụ reducer đúng về ý nghĩa

```kotlin
data class PurchaseScreenModel(
    val checkoutState: CheckoutUiState,
    val entitlement: ProEntitlementUi
)

fun isProUsable(
    model: PurchaseScreenModel,
    currentAccountId: String
): Boolean {
    val e = model.entitlement

    return e.accountId == currentAccountId &&
        e.active
}
```

Ví dụ chỉ check account và `active` đã được backend xác minh; với subscription time-bound/offline policy, cần kiểm `expiresAtMillis` và policy tương ứng, không dựa duy nhất vào Boolean khi server có thể thu hồi quyền.

## 66. Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| `launchBillingFlow(OK) → Pro` | Cấp quyền khi chưa mua | Chờ Purchase + backend verify |
| `onPurchasesUpdated(OK) → Pro` | PENDING cũng được Pro | Kiểm từng `Purchase.purchaseState` |
| Tự tạo `PurchaseState.CANCELED` | Code không có hằng đó | Phân biệt BillingResponseCode và backend lifecycle |
| `PENDING` bị coi là payment failed | UX sai, user mua trùng | Hiện chờ, đợi chuyển trạng thái |
| `USER_CANCELED` xóa Pro đang có | Tước quyền giao dịch cũ | Chỉ đóng checkout attempt |
| Subscription cancel làm mất quyền ngay | Tước quyền đã trả tiền | Giữ đến expiry nếu còn hiệu lực |
| Subscription hold vẫn cho Pro | Sai quyền khi payment lỗi | Backend subscription state check |
| Subscription grace bị coi như failed | Tước quyền trong grace | Giữ quyền theo Play lifecycle |
| `NETWORK_ERROR` = không mua | Bắt user trả lại | Query/reconcile |
| Backend 503 = tiền đã bị hoàn | Sai nguồn sự thật | Retry verification cùng token |
| Grant từ purchase token client chưa verify | Gian lận/nhầm chủ | Google Play Developer API server |
| Tin accountId đang active khi callback đến | Gán Pro A sang B | Attempt/owner binding + server verify |
| Token gắn email raw trong obfuscated ID | Lộ PII | ID mờ hóa an toàn |
| WorkManager `Data` chứa purchase token | Rủi ro lộ secret | Handle/secure receipt store |
| Log `purchase.toString()` | Có thể rò dữ liệu billing | Redact |
| Callback trùng làm cộng credit 2 lần | Gian lận/lỗi số dư | Ledger idempotent |
| WorkManager và RTDN cấp quyền song song | Race grant | Unique key + DB transaction |
| Acknowledge `PENDING` | Sai quy trình | Chỉ ack sau PURCHASED hợp lệ |
| Consume non-consumable | Sai loại sản phẩm | Chọn ack vs consume đúng |
| Consume xong rồi quên credit | Mất hàng của user | Provision ledger, retry/reconcile |
| Quên acknowledge sau delivery | Auto refund/revoke | Monitor deadline và retry |
| Tin `queryPurchasesAsync` là lịch sử đầy đủ | Mất quyền/không restore đúng | Backend authoritative + RTDN |
| Không query lại sau process death | Người đã mua không nhận Pro | Query khi kết nối/foreground |
| RTDN tự cấp quyền không gọi Play API | Tin tín hiệu chưa đủ | Query authoritative state |
| Refund chỉ cập nhật UI hiện tại | Thiết bị khác vẫn có quyền sai | Backend revoke + entitlement sync |
| Play account và app account bị coi là một | Gán quyền sai principal | Attribution rõ ràng |
| Widget/WorkManager hiển thị/đồng bộ Pro A với B | Rò/tự mở sai | Account-scoped data/credentials |
| Tính doanh thu bằng số callback OK | Sai số trùng/pending | Reconcile Play reports |
| Chỉ test fake callback success | Bỏ qua pending/decline/revoke | License testers + Play Billing Lab |
| Thiết kế lỗi chung “Thanh toán thất bại” | Không biết support/retry đúng | Domain statuses rõ |

## 67. Bài thực hành

Các bài sau dùng dữ liệu độc lập trừ khi có chỉ rõ kế thừa. **Không gộp các giao dịch khác nhau vào cùng một khoản tiền/quyền.** Trước khi xem phần tự đối chiếu, hãy viết bảng trạng thái riêng cho **checkout**, **payment**, **verification** và **entitlement**.

### Bài 1 — OK khi mở checkout

Ứng dụng gọi `launchBillingFlow` và nhận `BillingResponseCode.OK`. Không có `Purchase` nào được trả về lúc này.

**Yêu cầu:** Có được bật Pro? UI nên hiển thị gì và sự kiện nào cần chờ?

### Bài 2 — OK cùng PENDING

`onPurchasesUpdated` nhận `BillingResponseCode.OK` và `Purchase(PENDING)` của `notebook_pro_lifetime`.

**Yêu cầu:** Nêu trạng thái payment/entitlement, có acknowledge không và thông điệp phù hợp.

### Bài 3 — OK cùng PURCHASED nhưng backend lỗi

`onPurchasesUpdated` nhận `Purchase(PURCHASED)`; backend verify trả HTTP 503.

**Yêu cầu:** Có coi payment failed không? Có nên mở Pro/ack ngay không? Cần retry theo kiểu nào?

### Bài 4 — User đóng checkout

`onPurchasesUpdated` trả `USER_CANCELED`, list null. Người dùng đang có một Pro subscription hợp lệ được mua từ tháng trước.

**Yêu cầu:** Có được tắt Pro hiện tại không? Nêu state của lần checkout mới và entitlement cũ.

### Bài 5 — Pending sau vài giờ được thanh toán

Người dùng mua bằng phương thức chậm lúc 09:00, nhận `PENDING`, đóng app lúc 09:05. Thanh toán hoàn tất lúc 17:00 khi app không chạy.

**Yêu cầu:** Nêu các kênh phát hiện giao dịch mới và quy trình verify/grant/ack.

### Bài 6 — Pending bị hủy về sau

Một purchase đang `PENDING` rồi Play thông báo `ONE_TIME_PRODUCT_CANCELED`.

**Yêu cầu:** Có được gọi đó là `USER_CANCELED` của callback không? Backend nên làm gì trước khi đóng pending?

### Bài 7 — Lỗi mạng sau khi thanh toán

Google Play có thể đã thu tiền, nhưng client nhận `NETWORK_ERROR` và user bấm **Mua lại**.

**Yêu cầu:** Vì sao tự động mở flow mới có rủi ro? Nêu đường kiểm lại trước.

### Bài 8 — Nhầm PurchaseState

Một developer viết:

```kotlin
when (purchase.purchaseState) {
    Purchase.PurchaseState.PURCHASED -> success()
    Purchase.PurchaseState.PENDING -> pending()
    Purchase.PurchaseState.CANCELED -> cancel()
}
```

**Yêu cầu:** Phát hiện lỗi API và đề xuất chỗ lấy thông tin cancel.

### Bài 9 — Acknowledge ba ngày

Purchase `PENDING` vào thứ Hai 09:00, chuyển `PURCHASED` vào thứ Tư 17:00.

**Yêu cầu:** Cửa sổ acknowledge thông thường bắt đầu khi nào? Có được ack thứ Hai không?

### Bài 10 — Consumable double callback

Một purchase token cho `export_pdf_credit` có quantity=3. Callback `PURCHASED` đến **hai lần**.

**Yêu cầu:** Cần cộng tổng bao nhiêu credit? Thiết kế khóa idempotency ở backend.

### Bài 11 — Non-consumable và consumable

User mua lifetime Pro và ba lượt xuất PDF.

**Yêu cầu:** Phân biệt bước acknowledge/consume cho hai item, kèm điều kiện verify và provision.

### Bài 12 — Subscription cancel giữa kỳ

User có subscription Pro hợp lệ đến 31/12. Ngày 15/12 user tắt tự gia hạn.

**Yêu cầu:** Có tắt quyền ngày 15/12 không? Khi nào và dựa vào nguồn dữ liệu nào?

### Bài 13 — Renewal payment failed

Subscription vào grace period rồi account hold.

**Yêu cầu:** So sánh quyền user trong grace và hold; có đúng khi hiện “Bạn đã hủy mua” không?

### Bài 14 — Top-up prepaid đang chờ

Subscription prepaid hiện tại còn hiệu lực đến 31/12. User mua top-up nhưng mới `PENDING`.

**Yêu cầu:** Có được cộng thêm thời hạn mới? Nếu top-up bị canceled thì xử lý quyền cũ thế nào?

### Bài 15 — Play account khác account ứng dụng

Account A mua gói và còn pending. A logout, B login. Callback `PURCHASED` đến sau.

**Yêu cầu:** Backend xác định owner thế nào, có được dùng token/phiên B để gán Pro không?

### Bài 16 — RTDN duplicate

Backend nhận hai RTDN khác message ID nhưng cùng liên quan một purchase đã được xử lý; client cũng gửi verify lần nữa.

**Yêu cầu:** Làm sao tránh cộng credit và acknowledge/consume sai? Phân biệt dedup message ID với purchase ID.

### Bài 17 — Process death

User mua xong, app chết trước `onPurchasesUpdated`. Khi user mở lại, không còn trạng thái trong ViewModel.

**Yêu cầu:** Có phải mua lại không? Cần query và backend sync ở những điểm nào?

### Bài 18 — ITEM_ALREADY_OWNED

`launchBillingFlow` trả `ITEM_ALREADY_OWNED`.

**Yêu cầu:** Có nên báo “Thanh toán thất bại” rồi xóa Pro không? Đường restore đúng là gì?

### Bài 19 — Refund và nhiều nguồn Pro

Account có lifetime Pro A và subscription B. Subscription B expired, sau đó lifetime A bị revoke.

**Yêu cầu:** Quyền tổng ở từng thời điểm nên tính thế nào? Có được tắt Pro ngay khi B expired không?

### Bài 20 — Kiểm thử toàn diện

Lập ít nhất 12 test gồm:

- `launchBillingFlow→OK` nhưng chưa có purchase.
- Purchase `PENDING`.
- Pending approve bằng slow card.
- Pending decline/cancel bằng slow card.
- `USER_CANCELED` checkout.
- `NETWORK_ERROR` sau Play charge.
- Backend verify timeout.
- Backend purchase rejected.
- ACK deadline test nhanh ở license tester.
- Consumable quantity và callback lặp.
- Subscription canceled nhưng chưa expired.
- Subscription grace/hold/paused.
- Account A/B switch.
- RTDN duplicate/out-of-order.
- Process death trước callback.
- Refund/revocation.
- Query Play trả rỗng vì trạng thái sản phẩm.
- WorkManager enqueue gap sau Room commit.

Với mỗi test, ghi **dữ liệu nguồn sự thật**, UI text, entitlement sau xử lý, có được ack/consume hay không và hành động tiếp theo.

## 68. Tự đối chiếu và đáp án

**Bài 1:** `OK` là kết quả mở flow, không phải Purchase. Không bật Pro; UI chờ thông tin mới qua listener/query và server.

**Bài 2:** Payment=PENDING; entitlement mới INACTIVE; không acknowledge/consume. UI “Đang chờ xác nhận thanh toán”, giữ đường refresh khi Play chuyển trạng thái.

**Bài 3:** Đây là payment đã được Play client quan sát `PURCHASED` nhưng verification chưa xong. Không gọi là charge failed, chưa mở Pro/ack trước khi server provision. Backend retry cùng token với backoff, không mở checkout lại.

**Bài 4:** `USER_CANCELED` chỉ đóng lần checkout mới. Entitlement của subscription cũ vẫn ACTIVE nếu server xác minh còn hiệu lực.

**Bài 5:** Backend RTDN + Play API có thể xử lý khi app không chạy; khi mở lại, client `queryPurchasesAsync` cũng có thể phát hiện. Verify đúng token/account, grant idempotent, sau đó ack/consume theo loại.

**Bài 6:** Pending payment bị canceled về sau khác `USER_CANCELED` do user đóng checkout. Backend nhận RTDN, gọi Play Developer API để xác minh trạng thái mới nhất, đóng pending và không grant.

**Bài 7:** Có thể đã charge thật. Trước khi mở checkout mới, query purchases, fetch backend entitlement và kiểm RTDN/verification. UI nói “Chưa thể xác nhận” thay vì “Bạn chưa thanh toán”.

**Bài 8:** `Purchase.PurchaseState` không có `CANCELED`. Xem `BillingResponseCode.USER_CANCELED` của checkout, hoặc cancellation/expiration từ RTDN + Google Play Developer API.

**Bài 9:** Cửa sổ acknowledge thông thường bắt đầu khi trạng thái chuyển `PURCHASED` vào thứ Tư 17:00. Không acknowledge từ lúc PENDING thứ Hai.

**Bài 10:** Cộng **3 credit tổng cộng**, không phải 6. Backend verify quantity thật rồi dùng ledger/unique source key cho mỗi purchase item.

**Bài 11:** Non-consumable lifetime Pro cần verify, grant và **acknowledge**. Consumable export credit cần verify, cộng đúng quantity **một lần**, rồi **consume** theo hợp đồng. Không làm cả hai trên PENDING.

**Bài 12:** Không tắt Pro ngày 15/12 chỉ vì user hủy tự gia hạn. Giữ quyền tới `expiryTime` hợp lệ theo Play Developer API và policy; hết hạn/thu hồi thì tính lại quyền tổng.

**Bài 13:** Grace period: thường còn entitlement; account hold: không còn quyền subscription trong hold. Đây là lỗi thu tiền gia hạn, không nhất thiết user hủy checkout.

**Bài 14:** Không cộng thời hạn mới từ top-up PENDING. Nếu top-up bị hủy, subscription cũ vẫn theo expiry cũ. Nếu top-up PURCHASED, backend verify và dùng line items mới.

**Bài 15:** Giữ mapping attempt/token với A theo policy, có thể dùng obfuscated account ID và backend verify. Không gán token cho B chỉ vì B đang active; không dùng app session B để cấp Pro của A.

**Bài 16:** Dedup `messageId` để tránh xử lý RTDN lặp; dedup theo verified purchase/item/transaction source để không grant trùng khi message ID khác hoặc client verify cũng chạy. Mọi nhánh cập nhật cùng DB transaction/unique key.

**Bài 17:** Không phải mua lại. Sau khi app khởi động/kết nối billing, query INAPP/SUBS và fetch backend entitlement. Backend có thể đã xử lý RTDN ngay khi app tắt; UI phụ thuộc entitlement đã xác minh.

**Bài 18:** `ITEM_ALREADY_OWNED` gợi ý sản phẩm đang được sở hữu. Query purchases, verify/restore backend entitlement, không xóa quyền chỉ từ mã lỗi.

**Bài 19:** Sau khi B expired nhưng lifetime A còn active, Pro tổng vẫn ACTIVE. Sau khi A bị revoke và B expired, Pro không còn nguồn hợp lệ nên INACTIVE. Backend tính theo các nguồn, không dùng event B đơn lẻ để tắt toàn bộ.

**Bài 20:** Dùng fake Billing adapter cho reducer, license testers slow cards cho pending approve/decline, Play Billing Lab cho error/lifecycle, Play API mock và RTDN tests cho grant/revoke, test Room/WorkManager cho crash/gap và test thiết bị cho launch/resume. Assert không grant/ack PENDING, không nhân credit, không chuyển token A sang B, không tước quyền subscription canceled trước expiry và không báo paid khi server chưa verify.

## 69. Quy trình xử lý sự cố khi người dùng báo “đã trả tiền”

Một đội phát hành cần có runbook rõ để không bắt người dùng trả tiền lần thứ hai.

### Bước 1 — Kiểm danh tính/tài khoản

- App account nào đang đăng nhập?
- Có thể purchase đến từ Play account khác hoặc được gắn account ứng dụng khác?
- Có dấu hiệu đổi A→B trong khoảng checkout?
- Không yêu cầu user công khai purchase token/PII.

### Bước 2 — Kiểm tình trạng giao dịch

- Gói là one-time, consumable hay subscription?
- Có `PENDING` chưa thanh toán xong hay `PURCHASED`?
- Backend đã verify bằng Google Play Developer API chưa?
- Có canceled/refund/revoke/expiry/hold/paused?
- Có lỗi Play API cần retry không?

### Bước 3 — Kiểm delivery

- Entitlement có ACTIVE trong DB backend cho đúng account không?
- Credit ledger đã cộng đúng quantity/line item không?
- Acknowledge/consume đã xử lý chưa?
- Nếu chưa ack, còn bao lâu theo trạng thái `PURCHASED`?
- UI có đang giữ cache cũ hay chọn sai account?

### Bước 4 — Thông báo kết quả chính xác

| Tình trạng xác minh | Hướng trả lời người dùng |
| --- | --- |
| Play PENDING | “Thanh toán đang chờ hoàn tất; chưa bị trừ quyền Pro hiện có” |
| Play PURCHASED, provisioning pending | “Đã ghi nhận giao dịch; đang xử lý kích hoạt” |
| Backend Pro active nhưng UI chưa cập nhật | “Quyền đã được kích hoạt; hãy thử đồng bộ trạng thái” |
| User dismissed checkout | “Lần mua vừa rồi chưa được hoàn tất qua checkout” |
| Payment canceled/expired verified | “Giao dịch đang chờ đã bị hủy/hết hiệu lực” |
| Subscription canceled nhưng chưa expired | “Gói vẫn dùng được đến ngày hết hạn đã xác minh” |
| Subscription on hold | “Cần cập nhật phương thức thanh toán trong Google Play” |
| Refund/revoke verified | “Quyền từ giao dịch đã được hoàn tiền/thu hồi không còn hiệu lực” |

Tránh nói “Bạn chưa hề trả tiền” khi backend đang timeout hoặc client chỉ nhận `NETWORK_ERROR`; kết luận đó không được chứng minh.

## 70. Checklist kiểm tra trước khi phát hành qua Google Play

| Hạng mục | Câu hỏi cần trả lời |
| --- | --- |
| Billing dependency | Dùng phiên bản Play Billing Library được hỗ trợ; đã kiểm migration PBL 9? |
| Product catalog | Product IDs, offer tokens, eligibility và giá đúng Play? |
| Launcher | Gọi từ Activity hợp lệ, không chạy trong recomposition/Worker? |
| Client lifecycle | BillingClient kết nối và auto-reconnect/retry đúng? |
| Pending configuration | Đã bật `enablePendingPurchases(PendingPurchasesParams)`? |
| Response codes | Phân biệt OK, USER_CANCELED, NETWORK_ERROR và lỗi cấu hình? |
| Purchase state | Không nhầm PENDING và PURCHASED? |
| Unknown | `UNSPECIFIED_STATE` fail-closed và có recovery? |
| UI | Có Pending, Verifying, Provisioned, UserCanceled, Unknown? |
| Backend | Mọi grant từ verify Play Developer API? |
| Identity | Purchase token gắn đúng app account, không chuyển A→B? |
| Secrets | Không đưa service-account key vào APK/WorkData? |
| One-time product | Grant theo line item/quantity verified, ack hoặc consume phù hợp? |
| Subscription | Xử lý active, canceled, grace, hold, pause, expiry/revoke? |
| Acknowledge | Không ack pending; theo dõi deadline từ PURCHASED? |
| Rejection | Có refund/revoke đúng với purchase bị từ chối? |
| RTDN | Nhận thông báo + gọi Play API, có dedup? |
| Idempotency | Callback/query/Worker/RTDN không cấp trùng credit? |
| Room | Chỉ lưu state observation/selector, không coi là entitlement server? |
| WorkManager | Retry verify đúng token/account, không tự mở checkout mới? |
| Crash recovery | App killed trước callback vẫn đối soát được? |
| Offline | Không tự cấp Pro mới từ trạng thái chưa xác minh? |
| Cross-device | Máy thứ hai nhận entitlement qua backend đúng account? |
| Refund | Quyền được điều chỉnh khi refund/chargeback được xác minh? |
| Telemetry | Không log token/PII, có metric độ trễ verification/ack? |
| Tests | License testers pending approve/decline, canceled, replay, subscription lifecycle? |
| Play Billing Lab | Đã thử lỗi mạng, billing unavailable và tình huống subscription? |
| Play Console | Test tracks, policy và lịch ngừng hỗ trợ thư viện được rà soát? |
| Support | Có runbook cho “đã trả tiền nhưng chưa có quyền”? |

## 71. Tài liệu chính thức để tiếp tục học

Các tài liệu này là nguồn tham chiếu khi sửa API/policy hoặc triển khai production; vì Google Play Billing thay đổi theo thời gian, luôn kiểm phiên bản mới nhất trước khi cập nhật app:

1. [Google Play Billing Library – Integrate](https://developer.android.com/google/play/billing/integrate): callback, pending, query, verify, acknowledge/consume.
2. [Google Play Billing release notes](https://developer.android.com/google/play/billing/release-notes): API mới, version support và migration.
3. [BillingResponseCode API reference](https://developer.android.com/reference/com/android/billingclient/api/BillingClient.BillingResponseCode): mã kết quả thao tác.
4. [Purchase.PurchaseState API reference](https://developer.android.com/reference/com/android/billingclient/api/Purchase.PurchaseState): `PENDING`, `PURCHASED`, `UNSPECIFIED_STATE`.
5. [One-time purchase lifecycle](https://developer.android.com/google/play/billing/lifecycle/one-time): hoàn tất, hủy, revoke, giao entitlement.
6. [Subscription lifecycle](https://developer.android.com/google/play/billing/lifecycle/subscriptions): canceled, grace, hold, pause, expire và revoke.
7. [Backend integration](https://developer.android.com/google/play/billing/backend): RTDN, Google Play Developer API và phòng chống gian lận.
8. [Real-time developer notifications](https://developer.android.com/google/play/billing/rtdn-reference): thông báo event cần query API trạng thái mới nhất.
9. [Test Google Play Billing](https://developer.android.com/google/play/billing/test): license testers, test tracks và Play Billing Lab.
10. [Test one-time products](https://developer.android.com/google/play/billing/test/one-time): delayed-payment slow test cards, consumption/acknowledgement.
11. [Google Play Developer API – purchases.productsv2](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.productsv2): trạng thái purchase one-time trên backend.
12. [Google Play Developer API – purchases.subscriptionsv2](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.subscriptionsv2): trạng thái/line items subscription.

> **Lưu ý học thuật:** các trạng thái `AttemptStatus`, `CheckoutUiState`, `PlayPaymentStatus` và API `/v1/billing/google-play/verify` trong bài là **model minh họa do ứng dụng tự định nghĩa**, không phải enum hay endpoint của Google Play. Code có adapter/worker/repository chưa được triển khai đủ được ghi rõ là skeleton. Trước khi phát hành, phải làm bước Content QA/API QA và chạy kiểm thử trên phiên SDK/libraries của dự án.

## 72. Ghi nhớ

**Đừng gộp “đang chờ, thành công, hủy, thất bại” thành một mã trạng thái duy nhất.** Trong Google Play Billing, `BillingResult` chỉ phản ánh kết quả một thao tác; `Purchase.PurchaseState` chỉ có `PENDING`, `PURCHASED` và `UNSPECIFIED_STATE`; còn một **entitlement được backend xác minh** mới quyết định người dùng có được dùng Pro hay không.

**PENDING** nghĩa là chưa hoàn tất thanh toán: hiển thị chờ, **không cấp quyền/acknowledge/consume**. **PURCHASED** là lúc gửi purchase token để backend verify, kiểm đúng account/product/package, ghi entitlement idempotent và xử lý acknowledge/consume theo loại. **USER_CANCELED** là hủy lần checkout, không phải tước một subscription đã có. **Lỗi mạng/backend** có thể khiến kết quả tạm thời **chưa rõ**, không phải chứng cứ “chưa thanh toán”. Với subscription, **hủy tự gia hạn vẫn có thể còn quyền đến expiry**, trong khi grace, hold, pause, revoke và expired có quy tắc riêng.

Trong ứng dụng **Kotlin + Jetpack Compose + ViewModel/StateFlow + Room + WorkManager**, ViewModel chỉ trình bày trạng thái; Room lưu dấu vết đối soát; WorkManager retry kiểm tra hợp lệ; server dùng **Google Play Developer API + RTDN** và database transaction để quyết định quyền. Callback có thể trùng hoặc bị mất khi process chết. Người dùng có thể đổi tài khoản A→B trong lúc pending. Không vì bất kỳ điều đó mà cấp hai lần, lấy purchase A gán cho B, hoặc bắt người dùng trả tiền lần nữa trước khi đối soát.

**Bất biến cuối cùng cần kiểm thử:** một purchase chưa `PURCHASED` hoặc chưa được backend xác minh **không bao giờ cấp quyền mới**; một purchase hợp lệ cấp đúng quyền cho đúng account **không bị nhân đôi bởi callback/query/RTDN/retry**; và một subscription đã hủy gia hạn **không bị tước quyền trước thời điểm hết hiệu lực thực tế**.
